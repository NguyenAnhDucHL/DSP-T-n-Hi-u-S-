"""Hậu lọc phi tuyến Neural Residual Echo Suppressor (LiteRT / TFLite — `processors/neural_res.py`)."""

from __future__ import annotations

import threading
from pathlib import Path

import numpy as np

from aec_dsp_core.constants import (
    ERB_BAND_EDGES as _ERB_BAND_EDGES,
)
from aec_dsp_core.constants import (
    NEURAL_CONTEXT_FRAMES,
    NEURAL_N_BANDS,
    NEURAL_N_FEATURES,
    STFT_FRAME_SIZE,
    STFT_HOP_SIZE,
    STFT_N_BINS,
)


class NeuralResidualEchoSuppressor:
    """Hậu lọc phi tuyến Neural Residual Echo Suppressor (TFLite / LiteRT) cho Neural-Hybrid AEC.

    Kiến trúc 4D NHWC `[1, 5, 32, 6] -> [1, 1, 32, 1]` trên 32 dải tần cảm nhận ERB.
    """

    FRAME_SIZE = STFT_FRAME_SIZE
    HOP_SIZE = STFT_HOP_SIZE
    N_BINS = STFT_N_BINS
    CONTEXT_FRAMES = NEURAL_CONTEXT_FRAMES
    N_BANDS = NEURAL_N_BANDS
    N_FEATURES = NEURAL_N_FEATURES
    ERB_BAND_EDGES = _ERB_BAND_EDGES

    def __init__(
        self,
        model_path: str | None = None,
        g_min: float = 0.04,
        temporal_smooth: float = 0.35,
    ) -> None:
        if model_path is None:
            core_root = Path(__file__).resolve().parent.parent
            model_path = str(core_root / "assets" / "neural_res_aec.tflite")

        self.model_path = model_path
        self.g_min = float(g_min)
        self.temporal_smooth = float(temporal_smooth)
        self._interpreter: object | None = None
        self._infer_lock = threading.Lock()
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
        if not Path(self.model_path).is_file():
            self.backend_label = "Thiếu file neural_res_aec.tflite"
            return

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
            # Nạp mô hình qua bytes (`model_content`) thay vì `model_path`: runtime C++ của LiteRT
            # trên Windows không mở được đường dẫn chứa ký tự Unicode (ví dụ thư mục "thạc sĩ").
            model_bytes = Path(self.model_path).read_bytes()
            interp = interp_cls(model_content=model_bytes)
            interp.allocate_tensors()
            self._interpreter = interp
            self._in_index = interp.get_input_details()[0]["index"]
            self._out_index = interp.get_output_details()[0]["index"]
            self.backend_label = label
        except Exception as exc:
            self._interpreter = None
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

            with self._infer_lock:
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
