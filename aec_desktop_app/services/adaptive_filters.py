"""Các lớp bộ lọc thích nghi (Adaptive Filters) hướng đối tượng cho tầng Service.

Gồm lớp cơ sở trừu tượng BaseAdaptiveFilter và 2 thuật toán lõi:
- NLMSFilter: Miền thời gian (Normalized Least Mean Squares + Geigel DTD).
- PBFDAFFilter: Miền tần số phân đoạn (Partitioned Block Frequency-Domain Adaptive Filter).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
import numpy as np

from services.dsp_modules import GeigelDTD


class BaseAdaptiveFilter(ABC):
    """Lớp cơ sở trừu tượng quy định giao diện chung cho mọi bộ lọc thích nghi AEC."""

    def __init__(self, filter_length: int = 1024, step_size: float = 0.25) -> None:
        self.filter_length = filter_length
        self.step_size = float(step_size)
        self._weights = np.zeros(self.filter_length, dtype=np.float64)

    @property
    def weights(self) -> np.ndarray:
        """Trả về bản sao bộ trọng số đáp ứng xung FIR hiện tại."""
        return self._weights.copy()

    @abstractmethod
    def update(
        self,
        x_far: np.ndarray,
        d_mic: np.ndarray,
        enable_dtd: bool = True,
        dtd_threshold: float = 0.85,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Chạy bộ lọc thích nghi và trả về (e_out, y_hat, dtd_mask, weights)."""
        pass

    @abstractmethod
    def reset(self) -> None:
        """Đưa bộ trọng số và bộ đệm bên trong về trạng thái ban đầu (0)."""
        self._weights.fill(0.0)


class NLMSFilter(BaseAdaptiveFilter):
    """Bộ lọc thích nghi miền thời gian NLMS tích hợp Geigel DTD."""

    def __init__(
        self, filter_length: int = 1024, step_size: float = 0.25, eps: float = 1e-6
    ) -> None:
        super().__init__(filter_length=filter_length, step_size=step_size)
        self.eps = float(eps)
        self.x_buf = np.zeros(self.filter_length, dtype=np.float64)

    def reset(self) -> None:
        """Xóa sạch trọng số và bộ đệm trễ tham chiếu."""
        super().reset()
        self.x_buf.fill(0.0)

    def update(
        self,
        x_far: np.ndarray,
        d_mic: np.ndarray,
        enable_dtd: bool = True,
        dtd_threshold: float = 0.85,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Cập nhật thích nghi từng mẫu theo công thức NLMS chuẩn hóa."""
        n_samples = len(d_mic)
        e_out = np.zeros(n_samples, dtype=np.float64)
        y_hat_arr = np.zeros(n_samples, dtype=np.float64)
        dtd_mask = np.zeros(n_samples, dtype=bool)

        dtd = GeigelDTD(threshold=dtd_threshold)
        w = self._weights
        x_buf = self.x_buf

        for n in range(n_samples):
            x_buf[1:] = x_buf[:-1]
            x_buf[0] = x_far[n]

            y_hat = float(np.dot(w, x_buf))
            y_hat_arr[n] = y_hat
            e = float(d_mic[n]) - y_hat
            e_out[n] = e

            far_peak = float(np.max(np.abs(x_buf)))
            if enable_dtd and dtd.is_double_talk(float(d_mic[n]), far_peak):
                dtd_mask[n] = True
                continue

            energy = float(np.dot(x_buf, x_buf)) + self.eps
            if far_peak > 1e-5:
                w += (self.step_size / energy) * e * x_buf

        return e_out, y_hat_arr, dtd_mask, self.weights


class PBFDAFFilter(BaseAdaptiveFilter):
    """Bộ lọc thích nghi miền tần số phân đoạn PBFDAF (Overlap-Save FFT)."""

    def __init__(
        self,
        filter_length: int = 1024,
        step_size: float = 0.30,
        block_size: int = 256,
        eps: float = 1e-5,
    ) -> None:
        super().__init__(filter_length=filter_length, step_size=step_size)
        self.block_size = block_size
        self.fft_size = 2 * self.block_size
        self.n_bins = self.fft_size // 2 + 1
        self.n_parts = max(1, int(np.ceil(self.filter_length / self.block_size)))
        self.eps = float(eps)

        self.W = np.zeros((self.n_parts, self.n_bins), dtype=np.complex128)
        self.X_fdl = np.zeros((self.n_parts, self.n_bins), dtype=np.complex128)
        self.x_hist = np.zeros(self.block_size, dtype=np.float64)
        self.p_est = np.full(self.n_bins, 1e-3, dtype=np.float64)

    def reset(self) -> None:
        """Xóa sạch trọng số miền tần số và hàng đợi trễ FDL."""
        super().reset()
        self.W.fill(0.0)
        self.X_fdl.fill(0.0)
        self.x_hist.fill(0.0)
        self.p_est.fill(1e-3)

    @property
    def weights(self) -> np.ndarray:
        """Chuyển đổi ngược trọng số từ các phân đoạn tần số về đáp ứng xung miền thời gian."""
        taps_list = [
            np.fft.irfft(self.W[p], n=self.fft_size)[: self.block_size]
            for p in range(self.n_parts)
        ]
        w_time = np.concatenate(taps_list)
        return w_time[: self.filter_length].copy()

    def update(
        self,
        x_far: np.ndarray,
        d_mic: np.ndarray,
        enable_dtd: bool = True,
        dtd_threshold: float = 0.85,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Thực thi lọc tích chập nhanh Overlap-Save theo từng khối phân đoạn."""
        n_samples = len(d_mic)
        n_blocks = int(np.ceil(n_samples / self.block_size))
        pad_len = n_blocks * self.block_size - n_samples
        x_pad = np.concatenate([x_far, np.zeros(pad_len, dtype=np.float64)])
        d_pad = np.concatenate([d_mic, np.zeros(pad_len, dtype=np.float64)])

        e_out = np.zeros_like(d_pad)
        y_hat_arr = np.zeros_like(d_pad)
        dtd_mask = np.zeros(len(d_pad), dtype=bool)
        dtd = GeigelDTD(threshold=dtd_threshold)

        for b in range(n_blocks):
            s_idx = b * self.block_size
            e_idx = s_idx + self.block_size
            x_blk = x_pad[s_idx:e_idx]
            d_blk = d_pad[s_idx:e_idx]

            self.X_fdl[1:] = self.X_fdl[:-1]
            x_win = np.concatenate([self.x_hist, x_blk])
            self.X_fdl[0] = np.fft.rfft(x_win)
            self.x_hist = x_blk

            Y_fft = np.sum(self.W * self.X_fdl, axis=0)
            y_blk = np.fft.irfft(Y_fft, n=self.fft_size)[self.block_size :]
            e_blk = d_blk - y_blk

            y_hat_arr[s_idx:e_idx] = y_blk
            e_out[s_idx:e_idx] = e_blk

            far_peak = float(
                np.max(np.abs(x_pad[max(0, s_idx - self.filter_length) : e_idx]))
            )
            mic_peak = float(np.max(np.abs(d_blk)))
            if enable_dtd and dtd.is_double_talk(mic_peak, far_peak):
                dtd_mask[s_idx:e_idx] = True
                continue

            inst_pow = np.sum(np.abs(self.X_fdl) ** 2, axis=0)
            self.p_est = 0.80 * self.p_est + 0.20 * inst_pow + self.eps
            reg_floor = max(self.eps, 1e-4 * float(np.mean(inst_pow)))

            E_fft = np.fft.rfft(
                np.concatenate([np.zeros(self.block_size, dtype=np.float64), e_blk])
            )
            eff_step = min(0.75, 1.4 * float(np.clip(self.step_size, 0.02, 0.80)))
            norm_step = eff_step / (np.maximum(self.p_est, inst_pow) + reg_floor)

            for p in range(self.n_parts):
                grad_freq = norm_step * np.conj(self.X_fdl[p]) * E_fft
                grad_time = np.fft.irfft(grad_freq, n=self.fft_size)[: self.block_size]
                self.W[p] += np.fft.rfft(
                    np.concatenate([grad_time, np.zeros(self.block_size, dtype=np.float64)])
                )

        w_time = self.weights
        self._weights = w_time
        return e_out[:n_samples], y_hat_arr[:n_samples], dtd_mask[:n_samples], w_time
