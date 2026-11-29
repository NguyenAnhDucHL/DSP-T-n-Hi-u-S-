"""Synthetic test signal generator for room acoustics and double-talk scenarios.

Adheres to NumPy/SciPy audio conventions.
"""

from __future__ import annotations

import numpy as np
from aec_core.modules.delay import align_reference


def generate_demo_signals(
    sample_rate: int = 16000, duration_s: float = 4.0, delay_ms: float = 25.0, seed: int = 42
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generate realistic synthetic acoustic signals for testing AEC systems.

    Simulates:
    1. Far-end speaker voice envelope (active 0.0s .. 3.4s).
    2. Multi-reflection room impulse response (RIR) with physical acoustic latency.
    3. Near-end speaker double-talk segment (active 1.8s .. 3.0s).
    4. Ambient microphone room noise.

    Parameters
    ----------
    sample_rate : int, default=16000
        Sampling frequency in Hertz.
    duration_s : float, default=4.0
        Signal duration in seconds.
    delay_ms : float, default=25.0
        Acoustic propagation delay in milliseconds.
    seed : int, default=42
        Random number generator seed for reproducibility.

    Returns
    -------
    x_far : np.ndarray
        Far-end loudspeaker reference waveform.
    d_mic : np.ndarray
        Microphone input waveform containing echo + near-end voice + noise.
    s_near : np.ndarray
        Ground-truth clean near-end speech component.
    """
    rng = np.random.default_rng(seed)
    n = int(sample_rate * duration_s)
    t = np.arange(n, dtype=np.float64) / sample_rate

    # Far-end multi-harmonic voiced speech envelope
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

    # Multi-path Room Impulse Response (RIR)
    delay_samp = int(sample_rate * delay_ms / 1000.0)
    rir_len = 512
    h_room = np.zeros(rir_len, dtype=np.float64)
    reflections = [(0, 0.58), (22, 0.34), (58, -0.22), (110, 0.15), (185, -0.09), (290, 0.05)]
    for pos, amp in reflections:
        if pos < rir_len:
            h_room[pos] = amp

    echo = np.convolve(x_far, h_room)[:n]
    echo_delayed = align_reference(echo, delay_samp)

    # Near-end speaker (double-talk event between 1.8s and 3.0s)
    near_active = ((t >= 1.8) & (t <= 3.0)).astype(np.float64)
    f0_near = 250.0 + 30.0 * np.cos(2.0 * np.pi * 1.8 * t)
    phase_near = 2.0 * np.pi * np.cumsum(f0_near) / sample_rate
    s_near = near_active * (0.65 * np.sin(phase_near) + 0.30 * np.sin(2.0 * phase_near)) * (
        0.55 + 0.45 * np.sin(2.0 * np.pi * 3.5 * t)
    )

    noise = rng.normal(0.0, 0.004, size=n)
    d_mic = np.clip(echo_delayed + s_near + noise, -0.98, 0.98)
    return x_far, d_mic, s_near
