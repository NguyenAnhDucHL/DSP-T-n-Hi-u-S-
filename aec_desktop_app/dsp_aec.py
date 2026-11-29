"""Core Digital Signal Processing algorithms for Acoustic Echo Cancellation (AEC).

Implements the DGT501 DSP pipeline in pure NumPy / SciPy:
1. High-pass Butterworth IIR pre-filter (removes DC / < 85 Hz hum).
2. FFT Cross-Correlation delay estimator & buffer alignment.
3. Adaptive linear echo cancellers:
   - NLMS (Normalized Least Mean Squares) with Geigel Double-Talk Detector (DTD)
   - PBFDAF (Partitioned Block Frequency-Domain Adaptive Filter, Overlap-Save)
4. STFT + Wiener-style residual echo suppression post-filter.
5. Synthetic room-echo + double-talk demo generator and ERLE evaluation.
"""

from __future__ import annotations

from dataclasses import dataclass
import time
import numpy as np
from scipy import signal


@dataclass
class AECConfig:
    """Configuration parameters for the AEC processing pipeline."""

    sample_rate: int = 16000
    engine: str = "NLMS"  # "NLMS" or "PBFDAF"
    filter_length: int = 1024
    step_size: float = 0.25
    enable_aec: bool = True
    enable_highpass: bool = True
    enable_delay_align: bool = True
    enable_dtd: bool = True
    enable_postfilter: bool = False
    dtd_threshold: float = 0.85
    max_delay_ms: float = 150.0


@dataclass
class AECResult:
    """Outputs and diagnostic metrics from an AEC run."""

    x_far: np.ndarray
    d_mic: np.ndarray
    e_out: np.ndarray
    y_hat: np.ndarray
    dtd_mask: np.ndarray
    weights: np.ndarray
    delay_samples: int
    erle_db: float
    dtd_ratio_pct: float
    elapsed_ms: float


def apply_highpass(sig: np.ndarray, sample_rate: int, cutoff_hz: float = 85.0) -> np.ndarray:
    """Apply a 2nd-order Butterworth high-pass filter to remove DC and low-frequency hum."""
    if len(sig) < 16 or cutoff_hz <= 0 or cutoff_hz >= sample_rate * 0.45:
        return sig.astype(np.float64, copy=True)
    sos = signal.butter(2, cutoff_hz, btype="highpass", fs=sample_rate, output="sos")
    return signal.sosfilt(sos, sig.astype(np.float64, copy=False))


def estimate_delay_samples(
    x_far: np.ndarray, d_mic: np.ndarray, sample_rate: int, max_delay_ms: float = 150.0
) -> int:
    """Estimate causal lag (samples) of d_mic relative to x_far via FFT cross-correlation."""
    n = min(len(x_far), len(d_mic), sample_rate * 4)
    if n < 64:
        return 0
    x_seg = x_far[:n] - np.mean(x_far[:n])
    d_seg = d_mic[:n] - np.mean(d_mic[:n])
    if np.max(np.abs(x_seg)) < 1e-9 or np.max(np.abs(d_seg)) < 1e-9:
        return 0

    corr = signal.correlate(d_seg, x_seg, mode="full", method="fft")
    lags = signal.correlation_lags(n, n, mode="full")
    max_lag = int(sample_rate * max_delay_ms / 1000.0)
    mask = (lags >= 0) & (lags <= max_lag)
    if not np.any(mask):
        return 0

    valid_corr = np.abs(corr[mask])
    valid_lags = lags[mask]
    best_idx = int(np.argmax(valid_corr))
    return int(valid_lags[best_idx])


def align_reference(x_far: np.ndarray, delay_samples: int) -> np.ndarray:
    """Shift far-end reference right by delay_samples so causal FIR taps align with mic."""
    if delay_samples <= 0:
        return x_far.copy()
    aligned = np.zeros_like(x_far)
    if delay_samples < len(x_far):
        aligned[delay_samples:] = x_far[:-delay_samples]
    return aligned


def compute_erle_db(d_mic: np.ndarray, e_out: np.ndarray, active_mask: np.ndarray | None = None) -> float:
    """Compute Echo Return Loss Enhancement (dB): 10*log10(E[d^2] / E[e^2])."""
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


def run_nlms(
    x_far: np.ndarray,
    d_mic: np.ndarray,
    filter_length: int = 1024,
    step_size: float = 0.25,
    enable_dtd: bool = True,
    dtd_threshold: float = 0.85,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Run sample-by-sample Normalized LMS adaptive filter with Geigel DTD."""
    n_samples = len(d_mic)
    w = np.zeros(filter_length, dtype=np.float64)
    e_out = np.zeros(n_samples, dtype=np.float64)
    y_hat_arr = np.zeros(n_samples, dtype=np.float64)
    dtd_mask = np.zeros(n_samples, dtype=bool)
    x_buf = np.zeros(filter_length, dtype=np.float64)
    eps = 1e-6

    for n in range(n_samples):
        x_buf[1:] = x_buf[:-1]
        x_buf[0] = x_far[n]

        y_hat = float(np.dot(w, x_buf))
        y_hat_arr[n] = y_hat
        e = d_mic[n] - y_hat
        e_out[n] = e

        far_peak = float(np.max(np.abs(x_buf)))
        is_double_talk = enable_dtd and (far_peak > 1e-4) and (abs(d_mic[n]) > dtd_threshold * far_peak)
        if is_double_talk:
            dtd_mask[n] = True
            continue

        energy = float(np.dot(x_buf, x_buf)) + eps
        if far_peak > 1e-5:
            w += (step_size / energy) * e * x_buf

    return e_out, y_hat_arr, dtd_mask, w


def run_pbfdaf(
    x_far: np.ndarray,
    d_mic: np.ndarray,
    filter_length: int = 1024,
    step_size: float = 0.30,
    enable_dtd: bool = True,
    dtd_threshold: float = 0.85,
    block_size: int = 256,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Run Partitioned Block Frequency-Domain Adaptive Filter (Overlap-Save + FFT)."""
    n_samples = len(d_mic)
    fft_size = 2 * block_size
    n_bins = fft_size // 2 + 1
    n_parts = max(1, int(np.ceil(filter_length / block_size)))

    n_blocks = int(np.ceil(n_samples / block_size))
    pad_len = n_blocks * block_size - n_samples
    x_pad = np.concatenate([x_far, np.zeros(pad_len, dtype=np.float64)])
    d_pad = np.concatenate([d_mic, np.zeros(pad_len, dtype=np.float64)])

    e_out = np.zeros_like(d_pad)
    y_hat_arr = np.zeros_like(d_pad)
    dtd_mask = np.zeros(len(d_pad), dtype=bool)

    W = np.zeros((n_parts, n_bins), dtype=np.complex128)
    X_fdl = np.zeros((n_parts, n_bins), dtype=np.complex128)
    x_hist = np.zeros(block_size, dtype=np.float64)
    p_est = np.full(n_bins, 1e-3, dtype=np.float64)
    eps = 1e-5

    for b in range(n_blocks):
        s_idx = b * block_size
        e_idx = s_idx + block_size
        x_blk = x_pad[s_idx:e_idx]
        d_blk = d_pad[s_idx:e_idx]

        # Shift frequency delay line and compute 2B-point FFT for Overlap-Save
        X_fdl[1:] = X_fdl[:-1]
        x_win = np.concatenate([x_hist, x_blk])
        X_fdl[0] = np.fft.rfft(x_win)
        x_hist = x_blk

        Y_fft = np.sum(W * X_fdl, axis=0)
        y_blk = np.fft.irfft(Y_fft, n=fft_size)[block_size:]
        e_blk = d_blk - y_blk

        y_hat_arr[s_idx:e_idx] = y_blk
        e_out[s_idx:e_idx] = e_blk

        # Block-level Geigel DTD against recent far-end amplitude (matches NLMS window)
        far_peak = float(np.max(np.abs(x_pad[max(0, s_idx - filter_length) : e_idx])))
        mic_peak = float(np.max(np.abs(d_blk)))
        is_dt = enable_dtd and (far_peak > 1e-4) and (mic_peak > dtd_threshold * far_peak)
        if is_dt:
            dtd_mask[s_idx:e_idx] = True
            continue

        # Update smoothed power spectrum per frequency bin
        inst_pow = np.sum(np.abs(X_fdl) ** 2, axis=0)
        p_est = 0.80 * p_est + 0.20 * inst_pow + eps

        E_fft = np.fft.rfft(np.concatenate([np.zeros(block_size, dtype=np.float64), e_blk]))
        norm_step = (1.5 * step_size) / p_est

        for p in range(n_parts):
            grad_freq = norm_step * np.conj(X_fdl[p]) * E_fft
            # Constrained frequency-domain gradient (zero tail to avoid circular wrap)
            grad_time = np.fft.irfft(grad_freq, n=fft_size)[:block_size]
            W[p] += np.fft.rfft(np.concatenate([grad_time, np.zeros(block_size, dtype=np.float64)]))

    # Recover equivalent time-domain impulse weights for visualization
    w_time = np.concatenate([np.fft.irfft(W[p], n=fft_size)[:block_size] for p in range(n_parts)])
    return e_out[:n_samples], y_hat_arr[:n_samples], dtd_mask[:n_samples], w_time[:filter_length]


def apply_wiener_postfilter(
    e_out: np.ndarray, y_hat: np.ndarray, sample_rate: int, alpha: float = 0.9, g_min: float = 0.08
) -> np.ndarray:
    """Suppress nonlinear residual echo in the STFT domain using a Wiener-style spectral gain."""
    if len(e_out) < 512:
        return e_out
    nperseg = 512
    noverlap = 256
    _, _, E_stft = signal.stft(e_out, fs=sample_rate, nperseg=nperseg, noverlap=noverlap)
    _, _, Y_stft = signal.stft(y_hat, fs=sample_rate, nperseg=nperseg, noverlap=noverlap)

    p_e = np.abs(E_stft) ** 2 + 1e-12
    p_y = np.abs(Y_stft) ** 2
    gain = np.maximum(g_min, 1.0 - alpha * (p_y / (p_e + p_y)))

    # Smooth gain slightly across time frames to prevent musical artifacts
    for t in range(1, gain.shape[1]):
        gain[:, t] = 0.4 * gain[:, t - 1] + 0.6 * gain[:, t]

    _, cleaned = signal.istft(E_stft * gain, fs=sample_rate, nperseg=nperseg, noverlap=noverlap)
    if len(cleaned) >= len(e_out):
        return cleaned[: len(e_out)]
    out = e_out.copy()
    out[: len(cleaned)] = cleaned
    return out


def process_aec(x_far: np.ndarray, d_mic: np.ndarray, cfg: AECConfig) -> AECResult:
    """Execute the full AEC DSP pipeline with timing and quality metrics."""
    t0 = time.perf_counter()
    x_proc = np.asarray(x_far, dtype=np.float64).ravel()
    d_proc = np.asarray(d_mic, dtype=np.float64).ravel()
    n = min(len(x_proc), len(d_proc))
    x_proc = x_proc[:n]
    d_proc = d_proc[:n]

    if cfg.enable_highpass:
        x_proc = apply_highpass(x_proc, cfg.sample_rate)
        d_proc = apply_highpass(d_proc, cfg.sample_rate)

    delay_samples = 0
    x_aligned = x_proc
    if cfg.enable_delay_align and cfg.enable_aec:
        delay_samples = estimate_delay_samples(x_proc, d_proc, cfg.sample_rate, cfg.max_delay_ms)
        x_aligned = align_reference(x_proc, delay_samples)

    if not cfg.enable_aec:
        elapsed = (time.perf_counter() - t0) * 1000.0
        return AECResult(
            x_far=x_proc,
            d_mic=d_proc,
            e_out=d_proc.copy(),
            y_hat=np.zeros_like(d_proc),
            dtd_mask=np.zeros(n, dtype=bool),
            weights=np.zeros(cfg.filter_length, dtype=np.float64),
            delay_samples=0,
            erle_db=0.0,
            dtd_ratio_pct=0.0,
            elapsed_ms=elapsed,
        )

    engine = cfg.engine.upper()
    if engine == "PBFDAF":
        e_out, y_hat, dtd_mask, weights = run_pbfdaf(
            x_aligned,
            d_proc,
            filter_length=cfg.filter_length,
            step_size=cfg.step_size,
            enable_dtd=cfg.enable_dtd,
            dtd_threshold=cfg.dtd_threshold,
        )
    else:
        e_out, y_hat, dtd_mask, weights = run_nlms(
            x_aligned,
            d_proc,
            filter_length=cfg.filter_length,
            step_size=cfg.step_size,
            enable_dtd=cfg.enable_dtd,
            dtd_threshold=cfg.dtd_threshold,
        )

    if cfg.enable_postfilter:
        e_out = apply_wiener_postfilter(e_out, y_hat, cfg.sample_rate)

    # Evaluate ERLE after initial convergence (skip first 0.3s) during single-talk far-end intervals
    skip = min(n // 4, int(0.3 * cfg.sample_rate))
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
    )


def generate_demo_signals(
    sample_rate: int = 16000, duration_s: float = 4.0, delay_ms: float = 25.0, seed: int = 42
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generate synthetic far-end speech-like audio, room echo + near-end double-talk mic audio.

    Returns (x_far, d_mic, s_near_ground_truth).
    """
    rng = np.random.default_rng(seed)
    n = int(sample_rate * duration_s)
    t = np.arange(n, dtype=np.float64) / sample_rate

    # Far-end multi-harmonic voiced envelope (active 0.0s .. 3.4s)
    f0_far = 145.0 + 25.0 * np.sin(2.0 * np.pi * 1.2 * t)
    phase_far = 2.0 * np.pi * np.cumsum(f0_far) / sample_rate
    env_far = 0.5 * (1.0 + np.sin(2.0 * np.pi * 2.3 * t)) * (t < 3.4)
    x_far = env_far * (
        0.55 * np.sin(phase_far)
        + 0.30 * np.sin(2.0 * phase_far)
        + 0.15 * np.sin(3.0 * phase_far)
        + 0.08 * rng.normal(0.0, 0.25, size=n)
    )
    x_far = 0.55 * x_far / (np.max(np.abs(x_far)) + 1e-9)

    # Multi-reflection room impulse response
    delay_samp = int(sample_rate * delay_ms / 1000.0)
    rir_len = 512
    h_room = np.zeros(rir_len, dtype=np.float64)
    reflections = [(0, 0.58), (22, 0.34), (58, -0.22), (110, 0.15), (185, -0.09), (290, 0.05)]
    for pos, amp in reflections:
        if pos < rir_len:
            h_room[pos] = amp

    echo = np.convolve(x_far, h_room)[:n]
    echo_delayed = align_reference(echo, delay_samp)

    # Near-end speaker talks during 1.8s .. 3.0s (double-talk segment)
    near_active = ((t >= 1.8) & (t <= 3.0)).astype(np.float64)
    f0_near = 250.0 + 30.0 * np.cos(2.0 * np.pi * 1.8 * t)
    phase_near = 2.0 * np.pi * np.cumsum(f0_near) / sample_rate
    s_near = near_active * (0.65 * np.sin(phase_near) + 0.30 * np.sin(2.0 * phase_near)) * (
        0.55 + 0.45 * np.sin(2.0 * np.pi * 3.5 * t)
    )

    noise = rng.normal(0.0, 0.004, size=n)
    d_mic = np.clip(echo_delayed + s_near + noise, -0.98, 0.98)
    return x_far, d_mic, s_near
