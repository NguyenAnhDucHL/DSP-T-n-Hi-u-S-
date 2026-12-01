"""Dịch vụ điều phối pipeline Neural-Hybrid AEC (`services/aec_service.py`)."""

from __future__ import annotations

import threading
import time

import numpy as np

from aec_dsp_core.base import BaseAdaptiveFilter
from aec_dsp_core.constants import (
    ENGINE_PBFDAF,
    POSTFILTER_NEURAL_TFLITE,
    POSTFILTER_OFF,
)
from aec_dsp_core.filters import NLMSFilter, PBFDAFFilter
from aec_dsp_core.models import AECConfig, AECResult
from aec_dsp_core.processors import (
    ButterworthHighPass,
    DelayEstimator,
    NeuralResidualEchoSuppressor,
    WienerResidualSuppressor,
    align_reference,
    compute_erle_db,
)


class AECService:
    """Service thực thi toàn bộ pipeline Neural-Hybrid AEC (không phụ thuộc GUI hay Web)."""

    def __init__(self, neural_postfilter: NeuralResidualEchoSuppressor | None = None) -> None:
        self._neural_postfilter = neural_postfilter
        self._neural_lock = threading.Lock()

    def _get_neural_postfilter(self) -> NeuralResidualEchoSuppressor:
        if self._neural_postfilter is None:
            with self._neural_lock:
                if self._neural_postfilter is None:
                    self._neural_postfilter = NeuralResidualEchoSuppressor()
        return self._neural_postfilter

    def create_filter(self, config: AECConfig) -> BaseAdaptiveFilter:
        """Khởi tạo bộ lọc thích nghi tương ứng theo tên engine trong cấu hình."""
        engine = config.engine.upper()
        if engine == ENGINE_PBFDAF:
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

        if config.enable_highpass:
            highpass = ButterworthHighPass(sample_rate=config.sample_rate)
            x_proc = highpass.filter(x_proc)
            d_proc = highpass.filter(d_proc)

        delay_samples = 0
        x_aligned = x_proc
        if config.enable_delay_align and config.enable_aec:
            estimator = DelayEstimator(
                sample_rate=config.sample_rate,
                max_delay_ms=config.max_delay_ms,
            )
            delay_samples = estimator.estimate(x_proc, d_proc)
            x_aligned = align_reference(x_proc, delay_samples)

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
                postfilter_backend="AEC đang tắt (Bypass)",
                postfilter_ms=0.0,
            )

        adaptive_filter = custom_filter if custom_filter is not None else self.create_filter(config)
        e_out, y_hat, dtd_mask, weights = adaptive_filter.update(
            x_aligned,
            d_proc,
            enable_dtd=config.enable_dtd,
            dtd_threshold=config.dtd_threshold,
        )

        post_backend = "Tắt hậu lọc"
        post_ms = 0.0
        mode = (config.postfilter_mode or POSTFILTER_NEURAL_TFLITE).lower()
        if config.enable_postfilter and mode != POSTFILTER_OFF:
            t_pf = time.perf_counter()
            if mode == POSTFILTER_NEURAL_TFLITE:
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
            post_ms = (time.perf_counter() - t_pf) * 1000.0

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
            postfilter_ms=post_ms,
        )
