"""Các khối xử lý tín hiệu số (DSP) bổ trợ cho tầng Service.

Bao gồm:
- ButterworthHighPass: Tiền lọc thông cao (< 85 Hz).
- DelayEstimator & align_reference: Căn trễ bằng tương quan chéo FFT.
- GeigelDTD: Phát hiện nói đè (Double-Talk Detector).
- WienerResidualSuppressor: Hậu lọc phi tuyến miền STFT.
- compute_erle_db: Đo chỉ số ERLE (dB) theo chuẩn ITU-T G.168.
"""

from __future__ import annotations

import numpy as np
from scipy import signal


def align_reference(x_far: np.ndarray, delay_samples: int) -> np.ndarray:
    """Dịch phải tín hiệu loa tham chiếu theo `delay_samples` để đồng bộ nhân quả với micro."""
    if delay_samples <= 0:
        return x_far.copy()
    aligned = np.zeros_like(x_far)
    if delay_samples < len(x_far):
        aligned[delay_samples:] = x_far[:-delay_samples]
    return aligned


class ButterworthHighPass:
    """Bộ lọc thông cao Butterworth bậc 2 loại bỏ thành phần DC và ù rung tần số thấp."""

    def __init__(self, sample_rate: int = 16000, cutoff_hz: float = 85.0, order: int = 2) -> None:
        self.sample_rate = sample_rate
        self.cutoff_hz = float(cutoff_hz)
        self.order = order
        self._sos = self._design_filter()

    def _design_filter(self) -> np.ndarray | None:
        if self.cutoff_hz <= 0 or self.cutoff_hz >= self.sample_rate * 0.45:
            return None
        return signal.butter(
            self.order, self.cutoff_hz, btype="highpass", fs=self.sample_rate, output="sos"
        )

    def filter(self, x: np.ndarray) -> np.ndarray:
        """Áp dụng bộ lọc thông cao lên mảng tín hiệu 1 chiều."""
        x_arr = np.asarray(x, dtype=np.float64)
        if self._sos is None or len(x_arr) < 16:
            return x_arr.copy()
        return np.asarray(signal.sosfilt(self._sos, x_arr), dtype=np.float64)


class DelayEstimator:
    """Bộ ước lượng độ trễ truyền âm Loa–Micro bằng tương quan chéo FFT."""

    def __init__(self, sample_rate: int = 16000, max_delay_ms: float = 150.0) -> None:
        self.sample_rate = sample_rate
        self.max_delay_ms = float(max_delay_ms)
        self.max_lag = int(self.sample_rate * self.max_delay_ms / 1000.0)

    def estimate(self, x_far: np.ndarray, d_mic: np.ndarray) -> int:
        """Ước lượng độ trễ nhân quả (số mẫu) của `d_mic` so với `x_far`."""
        n = min(len(x_far), len(d_mic), self.sample_rate * 4)
        if n < 64:
            return 0
        x_seg = x_far[:n] - np.mean(x_far[:n])
        d_seg = d_mic[:n] - np.mean(d_mic[:n])
        if np.max(np.abs(x_seg)) < 1e-9 or np.max(np.abs(d_seg)) < 1e-9:
            return 0

        corr = signal.correlate(d_seg, x_seg, mode="full", method="fft")
        lags = signal.correlation_lags(n, n, mode="full")
        mask = (lags >= 0) & (lags <= self.max_lag)
        if not np.any(mask):
            return 0

        valid_corr = np.abs(corr[mask])
        valid_lags = lags[mask]
        best_idx = int(np.argmax(valid_corr))
        return int(valid_lags[best_idx])


class GeigelDTD:
    """Bộ phát hiện nói đè Geigel (Double-Talk Detector)."""

    def __init__(self, threshold: float = 0.85) -> None:
        self.threshold = float(threshold)

    def is_double_talk(self, mic_val: float, far_peak: float) -> bool:
        """Trả về True nếu biên độ micro vượt ngưỡng so với biên độ đỉnh loa tham chiếu."""
        return (far_peak > 1e-4) and (abs(mic_val) > self.threshold * far_peak)


class WienerResidualSuppressor:
    """Bộ hậu lọc phi tuyến dập tiếng vang dư trên miền STFT theo độ lợi Wiener."""

    def __init__(
        self,
        sample_rate: int = 16000,
        alpha: float = 0.90,
        g_min: float = 0.08,
        nperseg: int = 512,
        noverlap: int = 256,
    ) -> None:
        self.sample_rate = sample_rate
        self.alpha = float(alpha)
        self.g_min = float(g_min)
        self.nperseg = nperseg
        self.noverlap = noverlap

    def suppress(self, e_out: np.ndarray, y_hat: np.ndarray) -> np.ndarray:
        """Giảm nhiễu và tiếng vang dư phi tuyến từ tín hiệu lỗi tuyến tính `e_out`."""
        if len(e_out) < self.nperseg:
            return e_out.copy()

        _, _, E_stft = signal.stft(
            e_out, fs=self.sample_rate, nperseg=self.nperseg, noverlap=self.noverlap
        )
        _, _, Y_stft = signal.stft(
            y_hat, fs=self.sample_rate, nperseg=self.nperseg, noverlap=self.noverlap
        )

        p_e = np.abs(E_stft) ** 2 + 1e-12
        p_y = np.abs(Y_stft) ** 2
        gain = np.maximum(self.g_min, 1.0 - self.alpha * (p_y / (p_e + p_y)))

        for t in range(1, gain.shape[1]):
            gain[:, t] = 0.4 * gain[:, t - 1] + 0.6 * gain[:, t]

        _, cleaned = signal.istft(
            E_stft * gain, fs=self.sample_rate, nperseg=self.nperseg, noverlap=self.noverlap
        )
        cleaned_arr = np.asarray(cleaned, dtype=np.float64)
        if len(cleaned_arr) >= len(e_out):
            return cleaned_arr[: len(e_out)]
        out = e_out.copy()
        out[: len(cleaned_arr)] = cleaned_arr
        return out


def compute_erle_db(
    d_mic: np.ndarray, e_out: np.ndarray, active_mask: np.ndarray | None = None
) -> float:
    """Tính chỉ số suy giảm tiếng vang ERLE (dB) = 10 * log10(E[d^2] / E[e^2])."""
    eps = 1e-12
    if active_mask is not None and np.any(active_mask):
        d_sel = d_mic[active_mask]
        e_sel = e_out[active_mask]
    else:
        d_sel = d_mic
        e_sel = e_out

    p_in = float(np.mean(d_sel ** 2)) + eps
    p_out = float(np.mean(e_sel ** 2)) + eps
    return float(10.0 * np.log10(p_in / p_out))


class NeuralResidualEchoSuppressor:
    """Hậu lọc phi tuyến Neural Residual Echo Suppressor (TFLite) cho Neural-Hybrid AEC.

    Đồng bộ 100% kiến trúc [1, 5, 32, 6] -> [1, 1, 32, 1] và 32 dải tần ERB với bản Flutter Mobile.
    """

    FRAME_SIZE = 512
    HOP_SIZE = 256
    N_BINS = FRAME_SIZE // 2 + 1  # 257
    CONTEXT_FRAMES = 5
    N_BANDS = 32
    N_FEATURES = 6
    ERB_BAND_EDGES = np.array(
        [
            0, 2, 4, 6, 8, 10, 12, 14, 16, 19, 22, 25, 29, 33, 38, 43,
            49, 55, 62, 70, 79, 89, 100, 112, 125, 139, 154, 170, 187, 206, 227, 248, 257,
        ],
        dtype=np.int32,
    )

    def __init__(
        self,
        model_path: str | None = None,
        g_min: float = 0.04,
        temporal_smooth: float = 0.35,
    ) -> None:
        import os

        if model_path is None:
            app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            model_path = os.path.join(app_dir, "models", "assets", "neural_res_aec.tflite")

        self.model_path = model_path
        self.g_min = float(g_min)
        self.temporal_smooth = float(temporal_smooth)
        self._interpreter: object | None = None
        self._in_index = 0
        self._out_index = 0
        self.backend_label = "Chưa nạp TFLite"

        idx = np.arange(self.FRAME_SIZE, dtype=np.float64)
        self._hann = 0.5 * (1.0 - np.cos(2.0 * np.pi * idx / self.FRAME_SIZE))
        self._band_centers = 0.5 * (self.ERB_BAND_EDGES[:-1] + self.ERB_BAND_EDGES[1:] - 1.0)
        self._bin_indices = np.arange(self.N_BINS, dtype=np.float64)
        self._load_model()

    @property
    def is_ready(self) -> bool:
        return self._interpreter is not None

    def _load_model(self) -> None:
        import os

        if not os.path.isfile(self.model_path):
            self.backend_label = "Thiếu file neural_res_aec.tflite"
            return

        # Ưu tiên LiteRT / TensorFlow Lite Interpreter chuẩn
        interp_cls = None
        label = "TFLite CPU"
        try:
            from ai_edge_litert.interpreter import Interpreter as LiteRTInterpreter

            interp_cls = LiteRTInterpreter
            label = "Neural TFLite · LiteRT"
        except Exception:
            try:
                import tensorflow as tf

                interp_cls = getattr(tf.lite, "Interpreter")
                label = "Neural TFLite · TensorFlow Lite"
            except Exception:
                self.backend_label = "Chưa cài TFLite runtime"
                return

        try:
            interp = interp_cls(model_path=self.model_path)
            interp.allocate_tensors()
            self._interpreter = interp
            self._in_index = interp.get_input_details()[0]["index"]
            self._out_index = interp.get_output_details()[0]["index"]
            self.backend_label = label
        except Exception as exc:
            self._interpreter: object | None = None
            self.backend_label = f"Lỗi nạp TFLite ({exc})"

    @classmethod
    def extract_band_features(
        cls,
        e_spec: np.ndarray,
        y_spec: np.ndarray,
        x_spec: np.ndarray,
    ) -> np.ndarray:
        """Trích xuất 6 đặc trưng âm học chuẩn hóa trên 32 dải tần ERB."""
        feats = np.zeros((cls.N_BANDS, cls.N_FEATURES), dtype=np.float32)
        eps = 1e-10
        for b in range(cls.N_BANDS):
            lo = int(cls.ERB_BAND_EDGES[b])
            hi = int(cls.ERB_BAND_EDGES[b + 1])
            width = float(hi - lo)

            e_b = e_spec[lo:hi]
            y_b = y_spec[lo:hi]
            x_b = x_spec[lo:hi]

            sum_pe = float(np.sum(e_b.real * e_b.real + e_b.imag * e_b.imag))
            sum_py = float(np.sum(y_b.real * y_b.real + y_b.imag * y_b.imag))
            sum_px = float(np.sum(x_b.real * x_b.real + x_b.imag * x_b.imag))

            p_e = sum_pe / width
            p_y = sum_py / width
            p_x = sum_px / width

            feats[b, 0] = np.clip((np.log10(p_e + eps) + 6.0) / 6.0, -1.0, 1.5)
            feats[b, 1] = np.clip((np.log10(p_y + eps) + 6.0) / 6.0, -1.0, 1.5)
            feats[b, 2] = np.clip((np.log10(p_x + eps) + 6.0) / 6.0, -1.0, 1.5)
            feats[b, 3] = p_y / (p_e + p_y + eps)
            feats[b, 4] = p_x / (p_e + p_x + eps)

            cross_re = float(np.sum(e_b.real * x_b.real + e_b.imag * x_b.imag))
            cross_im = float(np.sum(e_b.imag * x_b.real - e_b.real * x_b.imag))
            coh = np.sqrt(cross_re * cross_re + cross_im * cross_im) / (
                np.sqrt(sum_pe * sum_px) + eps
            )
            feats[b, 5] = float(np.clip(coh, 0.0, 1.0))
        return feats

    def suppress(
        self,
        e_out: np.ndarray,
        y_hat: np.ndarray,
        x_aligned: np.ndarray,
    ) -> np.ndarray:
        """Triệt tiếng vang dư (tuyến tính & phi tuyến) bằng suy luận TFLite từng khung STFT."""
        interp = self._interpreter
        n = len(e_out)
        if n < self.FRAME_SIZE or interp is None:
            return e_out.copy()

        set_tensor = getattr(interp, "set_tensor")
        invoke = getattr(interp, "invoke")
        get_tensor = getattr(interp, "get_tensor")

        out = np.zeros(n, dtype=np.float64)
        norm = np.zeros(n, dtype=np.float64)
        ring = np.zeros((self.CONTEXT_FRAMES, self.N_BANDS, self.N_FEATURES), dtype=np.float32)
        prev_gains = np.ones(self.N_BANDS, dtype=np.float64)
        first_frame = True

        for start in range(0, n - self.FRAME_SIZE + 1, self.HOP_SIZE):
            e_spec = np.fft.rfft(e_out[start : start + self.FRAME_SIZE] * self._hann)
            y_spec = np.fft.rfft(y_hat[start : start + self.FRAME_SIZE] * self._hann)
            x_spec = np.fft.rfft(x_aligned[start : start + self.FRAME_SIZE] * self._hann)

            feats = self.extract_band_features(e_spec, y_spec, x_spec)
            if first_frame:
                ring[:] = feats
                first_frame = False
            else:
                ring[:-1] = ring[1:]
                ring[-1] = feats

            set_tensor(self._in_index, ring[np.newaxis, ...])
            invoke()
            raw_gains = get_tensor(self._out_index).reshape(self.N_BANDS).astype(np.float64)

            clipped = np.clip(raw_gains, self.g_min, 1.0)
            smooth = self.temporal_smooth * prev_gains + (1.0 - self.temporal_smooth) * clipped
            prev_gains = smooth

            bin_gains = np.interp(self._bin_indices, self._band_centers, smooth)
            e_clean = np.fft.irfft(e_spec * bin_gains, n=self.FRAME_SIZE)

            out[start : start + self.FRAME_SIZE] += e_clean * self._hann
            norm[start : start + self.FRAME_SIZE] += self._hann * self._hann

        valid = norm > 1e-8
        out[valid] /= norm[valid]
        out[~valid] = e_out[~valid]
        return out
