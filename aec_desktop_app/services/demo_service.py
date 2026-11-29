"""Dịch vụ tạo dữ liệu âm thanh giả lập phòng vang & nói đè (Demo Generator Service)."""

from __future__ import annotations

import numpy as np

from services.dsp_modules import align_reference


class DemoGeneratorService:
    """Sinh tín hiệu loa tham chiếu, tiếng vang qua đáp ứng xung phòng RIR và đoạn nói đè."""

    def generate(
        self,
        sample_rate: int = 16000,
        duration_s: float = 4.0,
        delay_ms: float = 25.0,
        seed: int = 42,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Trả về bộ ba tín hiệu `(x_far, d_mic, s_near_ground_truth)`."""
        rng = np.random.default_rng(seed)
        n = int(sample_rate * duration_s)
        t = np.arange(n, dtype=np.float64) / sample_rate

        # Tín hiệu loa đầu xa (đa họa âm mô phỏng giọng nói hoạt động 0.0s .. 3.4s)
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

        # Đáp ứng xung phòng đa phản xạ (Room Impulse Response - RIR)
        delay_samp = int(sample_rate * delay_ms / 1000.0)
        rir_len = 512
        h_room = np.zeros(rir_len, dtype=np.float64)
        reflections = [(0, 0.58), (22, 0.34), (58, -0.22), (110, 0.15), (185, -0.09), (290, 0.05)]
        for pos, amp in reflections:
            if pos < rir_len:
                h_room[pos] = amp

        echo = np.convolve(x_far, h_room)[:n]
        echo_delayed = align_reference(echo, delay_samp)

        # Giọng người nói đầu gần (tạo tình huống nói đè Double-Talk đoạn 1.8s .. 3.0s)
        near_active = ((t >= 1.8) & (t <= 3.0)).astype(np.float64)
        f0_near = 250.0 + 30.0 * np.cos(2.0 * np.pi * 1.8 * t)
        phase_near = 2.0 * np.pi * np.cumsum(f0_near) / sample_rate
        s_near = near_active * (0.65 * np.sin(phase_near) + 0.30 * np.sin(2.0 * phase_near)) * (
            0.55 + 0.45 * np.sin(2.0 * np.pi * 3.5 * t)
        )

        noise = rng.normal(0.0, 0.004, size=n)
        d_mic = np.clip(echo_delayed + s_near + noise, -0.98, 0.98)
        return x_far, d_mic, s_near
