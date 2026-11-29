"""Partitioned Block Frequency-Domain Adaptive Filter (PBFDAF) using Overlap-Save FFT.

Conforms to NumPy/SciPy audio conventions.
"""

from __future__ import annotations

import numpy as np
from aec_core.base import BaseAdaptiveFilter


class PBFDAFFilter(BaseAdaptiveFilter):
    """Partitioned Block Frequency-Domain Adaptive Filter (PBFDAF).

    Divides an L-tap impulse response into P partitions of block size B.
    Performs fast circular convolution using 2B-point real-FFT with the Overlap-Save method.
    Achieves order-of-magnitude faster convergence and low CPU load for long room responses.

    Parameters
    ----------
    filter_length : int, default=1024
        Total effective impulse response length (L = P * B).
    step_size : float, default=0.30
        Normalized step size (mu).
    block_size : int, default=256
        Partition block length (B). FFT size is 2 * B = 512.
    eps : float, default=1e-5
        Power spectrum regularization constant.
    """

    def __init__(
        self,
        filter_length: int = 1024,
        step_size: float = 0.30,
        block_size: int = 256,
        eps: float = 1e-5,
    ) -> None:
        super().__init__(filter_length=filter_length, step_size=step_size)
        self.block_size = int(block_size)
        self.fft_size = 2 * self.block_size
        self.n_bins = self.fft_size // 2 + 1
        self.n_parts = max(1, int(np.ceil(self.filter_length / self.block_size)))
        self.eps = float(eps)

        self.W = np.zeros((self.n_parts, self.n_bins), dtype=np.complex128)
        self.X_fdl = np.zeros((self.n_parts, self.n_bins), dtype=np.complex128)
        self.x_hist = np.zeros(self.block_size, dtype=np.float64)
        self.p_est = np.full(self.n_bins, 1e-3, dtype=np.float64)

    def reset(self) -> None:
        """Reset internal frequency-domain filter weights and delay line."""
        super().reset()
        self.W.fill(0.0)
        self.X_fdl.fill(0.0)
        self.x_hist.fill(0.0)
        self.p_est.fill(1e-3)

    @property
    def weights(self) -> np.ndarray:
        """Synthesize equivalent time-domain impulse response taps from frequency partitions."""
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
        """Execute partitioned block frequency-domain adaptation.

        Parameters
        ----------
        x_far : np.ndarray
            Aligned far-end reference signal.
        d_mic : np.ndarray
            Microphone input signal.
        enable_dtd : bool, default=True
            Whether to freeze adaptation during double-talk.
        dtd_threshold : float, default=0.85
            Geigel DTD sensitivity threshold.

        Returns
        -------
        e_out : np.ndarray
            Output signal after echo removal.
        y_hat : np.ndarray
            Synthesized echo estimate.
        dtd_mask : np.ndarray
            Boolean array of double-talk flags.
        weights : np.ndarray
            Equivalent time-domain FIR filter taps.
        """
        n_samples = len(d_mic)
        n_blocks = int(np.ceil(n_samples / self.block_size))
        pad_len = n_blocks * self.block_size - n_samples
        x_pad = np.concatenate([x_far, np.zeros(pad_len, dtype=np.float64)])
        d_pad = np.concatenate([d_mic, np.zeros(pad_len, dtype=np.float64)])

        e_out = np.zeros_like(d_pad)
        y_hat_arr = np.zeros_like(d_pad)
        dtd_mask = np.zeros(len(d_pad), dtype=bool)

        for b in range(n_blocks):
            s_idx = b * self.block_size
            e_idx = s_idx + self.block_size
            x_blk = x_pad[s_idx:e_idx]
            d_blk = d_pad[s_idx:e_idx]

            # Shift frequency delay line (FDL) and compute Overlap-Save 2B FFT
            self.X_fdl[1:] = self.X_fdl[:-1]
            x_win = np.concatenate([self.x_hist, x_blk])
            self.X_fdl[0] = np.fft.rfft(x_win)
            self.x_hist = x_blk

            Y_fft = np.sum(self.W * self.X_fdl, axis=0)
            y_blk = np.fft.irfft(Y_fft, n=self.fft_size)[self.block_size :]
            e_blk = d_blk - y_blk

            y_hat_arr[s_idx:e_idx] = y_blk
            e_out[s_idx:e_idx] = e_blk

            # Block-level Geigel DTD against recent far-end amplitude
            far_peak = float(
                np.max(np.abs(x_pad[max(0, s_idx - self.filter_length) : e_idx]))
            )
            mic_peak = float(np.max(np.abs(d_blk)))
            is_dt = enable_dtd and (far_peak > 1e-4) and (mic_peak > dtd_threshold * far_peak)
            if is_dt:
                dtd_mask[s_idx:e_idx] = True
                continue

            # Update smoothed power spectrum per frequency bin
            inst_pow = np.sum(np.abs(self.X_fdl) ** 2, axis=0)
            self.p_est = 0.80 * self.p_est + 0.20 * inst_pow + self.eps

            E_fft = np.fft.rfft(
                np.concatenate([np.zeros(self.block_size, dtype=np.float64), e_blk])
            )
            norm_step = (1.5 * self.step_size) / self.p_est

            for p in range(self.n_parts):
                grad_freq = norm_step * np.conj(self.X_fdl[p]) * E_fft
                # Constrained gradient (zero out circular convolution tail)
                grad_time = np.fft.irfft(grad_freq, n=self.fft_size)[: self.block_size]
                self.W[p] += np.fft.rfft(
                    np.concatenate([grad_time, np.zeros(self.block_size, dtype=np.float64)])
                )

        w_time = self.weights
        self._weights = w_time
        return e_out[:n_samples], y_hat_arr[:n_samples], dtd_mask[:n_samples], w_time


def run_pbfdaf(
    x_far: np.ndarray,
    d_mic: np.ndarray,
    filter_length: int = 1024,
    step_size: float = 0.30,
    enable_dtd: bool = True,
    dtd_threshold: float = 0.85,
    block_size: int = 256,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Functional convenience wrapper for PBFDAF filtering."""
    flt = PBFDAFFilter(filter_length=filter_length, step_size=step_size, block_size=block_size)
    return flt.update(x_far, d_mic, enable_dtd=enable_dtd, dtd_threshold=dtd_threshold)
