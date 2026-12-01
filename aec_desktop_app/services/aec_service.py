"""Dịch vụ xử lý nghiệp vụ khử tiếng vang âm học (AEC Service).

Điều phối chuỗi xử lý DSP hoàn chỉnh:
1. Tiền lọc High-Pass Butterworth (< 85 Hz).
2. Tự động căn trễ Loa–Micro bằng FFT Cross-Correlation.
3. Lọc thích nghi tuyến tính (NLMS hoặc PBFDAF) kèm Geigel DTD.
4. Hậu lọc phi tuyến triệt tiếng vang dư (STFT + Wiener).
5. Tính toán chỉ số ERLE (dB) và thời gian thực thi.
"""

from __future__ import annotations

import time
import numpy as np

from models.aec_models import AECConfig, AECResult
from services.adaptive_filters import BaseAdaptiveFilter, NLMSFilter, PBFDAFFilter
from services.dsp_modules import (
    ButterworthHighPass,
    DelayEstimator,
    NeuralResidualEchoSuppressor,
    WienerResidualSuppressor,
    align_reference,
    compute_erle_db,
)


class AECService:
    """Service thực thi toàn bộ pipeline Neural-Hybrid AEC (không phụ thuộc GUI)."""

    def __init__(self, neural_postfilter: NeuralResidualEchoSuppressor | None = None) -> None:
        self._neural_postfilter = neural_postfilter

    def _get_neural_postfilter(self) -> NeuralResidualEchoSuppressor:
        if self._neural_postfilter is None:
            self._neural_postfilter = NeuralResidualEchoSuppressor()
        return self._neural_postfilter

    def create_filter(self, config: AECConfig) -> BaseAdaptiveFilter:
        """Khởi tạo bộ lọc thích nghi tương ứng theo tên engine trong cấu hình."""
        engine = config.engine.upper()
        if engine == "PBFDAF":
            return PBFDAFFilter(
                filter_length=config.filter_length,
                step_size=config.step_size,
            )
        return NLMSFilter(
            filter_length=config.filter_length,
            step_size=config.step_size,
        )

    def process(
        self,
        x_far: np.ndarray,
        d_mic: np.ndarray,
        config: AECConfig,
        custom_filter: BaseAdaptiveFilter | None = None,
    ) -> AECResult:
        """Thực thi pipeline AEC đầu-cuối và trả về đối tượng `AECResult`."""
        t0 = time.perf_counter()

        x_proc = np.asarray(x_far, dtype=np.float64).ravel()
        d_proc = np.asarray(d_mic, dtype=np.float64).ravel()
        n = min(len(x_proc), len(d_proc))
        x_proc = x_proc[:n]
        d_proc = d_proc[:n]

        # 1. Tiền lọc thông cao
        if config.enable_highpass:
            highpass = ButterworthHighPass(sample_rate=config.sample_rate)
            x_proc = highpass.filter(x_proc)
            d_proc = highpass.filter(d_proc)

        # 2. Ước lượng độ trễ và căn chỉnh tín hiệu tham chiếu
        delay_samples = 0
        x_aligned = x_proc
        if config.enable_delay_align and config.enable_aec:
            estimator = DelayEstimator(
                sample_rate=config.sample_rate, max_delay_ms=config.max_delay_ms
            )
            delay_samples = estimator.estimate(x_proc, d_proc)
            x_aligned = align_reference(x_proc, delay_samples)

        # Chế độ bỏ qua (Bypass) khi tắt AEC
        if not config.enable_aec:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return AECResult(
                x_far=x_proc,
                d_mic=d_proc,
                e_out=d_proc.copy(),
                y_hat=np.zeros_like(d_proc),
                dtd_mask=np.zeros(n, dtype=bool),
                weights=np.zeros(config.filter_length, dtype=np.float64),
                delay_samples=0,
                erle_db=0.0,
                dtd_ratio_pct=0.0,
                elapsed_ms=elapsed,
            )

        # 3. Chạy bộ lọc thích nghi (NLMS / PBFDAF / bộ lọc mở rộng)
        adaptive_filter = custom_filter if custom_filter is not None else self.create_filter(config)
        e_out, y_hat, dtd_mask, weights = adaptive_filter.update(
            x_aligned,
            d_proc,
            enable_dtd=config.enable_dtd,
            dtd_threshold=config.dtd_threshold,
        )

        # 4. Hậu xử lý vang dư: Neural RES (TFLite) hoặc Wiener STFT cổ điển
        post_backend = "Tắt hậu lọc"
        mode = (config.postfilter_mode or "neural_tflite").lower()
        if config.enable_postfilter and mode != "off":
            if mode == "neural_tflite":
                neural = self._get_neural_postfilter()
                if neural.is_ready:
                    e_out = neural.suppress(e_out, y_hat, x_aligned)
                    post_backend = neural.backend_label
                else:
                    e_out = WienerResidualSuppressor(sample_rate=config.sample_rate).suppress(e_out, y_hat)
                    post_backend = "Wiener STFT (Dự phòng)"
            else:
                e_out = WienerResidualSuppressor(sample_rate=config.sample_rate).suppress(e_out, y_hat)
                post_backend = "Wiener STFT (Cổ điển)"

        # 5. Đánh giá chỉ số ERLE (bỏ qua 0.3s đầu đang hội tụ và các khung nói đè)
        skip = min(n // 4, int(0.3 * config.sample_rate))
        eval_mask = np.zeros(n, dtype=bool)
        eval_mask[skip:] = (np.abs(x_aligned[skip:]) > 0.02) & (~dtd_mask[skip:])
        erle_db = compute_erle_db(d_proc, e_out, eval_mask if np.any(eval_mask) else None)
        dtd_pct = float(100.0 * np.mean(dtd_mask)) if n > 0 else 0.0
        elapsed = (time.perf_counter() - t0) * 1000.0

        return AECResult(
            x_far=x_proc,
            d_mic=d_proc,
            e_out=e_out,
            y_hat=y_hat,
            dtd_mask=dtd_mask,
            weights=weights,
            delay_samples=delay_samples,
            erle_db=erle_db,
            dtd_ratio_pct=dtd_pct,
            elapsed_ms=elapsed,
            postfilter_backend=post_backend,
        )
