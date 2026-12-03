"""Kiểm thử đơn vị toàn diện cho gói lõi `aec_dsp_core`."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import numpy as np

from aec_dsp_core import (
    ENGINE_NLMS,
    ENGINE_PBFDAF,
    POSTFILTER_NEURAL_TFLITE,
    POSTFILTER_WIENER_STFT,
    AECConfig,
    AECService,
    DemoGeneratorService,
    StreamingPBFDAFAEC,
    compute_erle_curve_db,
)


def test_demo_and_both_adaptive_engines_and_neural_postfilter() -> None:
    demo = DemoGeneratorService()
    x_far, d_mic, s_near = demo.generate(sample_rate=16000, duration_s=3.5, delay_ms=25.0)
    svc = AECService()

    res_nlms = svc.process(
        x_far,
        d_mic,
        AECConfig(engine=ENGINE_NLMS, step_size=0.30, postfilter_mode=POSTFILTER_WIENER_STFT),
    )
    assert abs(res_nlms.delay_samples - 400) <= 30
    assert res_nlms.erle_db > 10.0

    res_wiener = svc.process(
        x_far,
        d_mic,
        AECConfig(engine=ENGINE_PBFDAF, step_size=0.30, postfilter_mode=POSTFILTER_WIENER_STFT),
    )
    res_neural = svc.process(
        x_far,
        d_mic,
        AECConfig(engine=ENGINE_PBFDAF, step_size=0.30, postfilter_mode=POSTFILTER_NEURAL_TFLITE),
    )
    assert res_neural.erle_db > 12.0
    assert res_neural.erle_db > res_wiener.erle_db
    assert len(compute_erle_curve_db(d_mic, res_neural.e_out)) >= 32

    # Bảo toàn giọng nói gần trong đoạn Double-Talk (1.9s .. 2.7s)
    dt_slice = slice(int(1.9 * 16000), int(2.7 * 16000))
    assert float(np.sum(res_neural.e_out[dt_slice] ** 2)) > 0.25 * float(np.sum(s_near[dt_slice] ** 2))


def test_streaming_service_16ms_blocks() -> None:
    streamer = StreamingPBFDAFAEC(sample_rate=16000, block_size=256, filter_length=1024)
    rng = np.random.default_rng(123)
    for _ in range(30):
        x_blk = rng.uniform(-0.4, 0.4, size=256)
        d_blk = 0.65 * x_blk
        e_out, erle_db, _ = streamer.process_block(x_blk, d_blk)
        assert len(e_out) == 256
    assert erle_db > 5.0


def test_streaming_aec_auto_aligns_high_hardware_delay_and_loud_speaker() -> None:
    """Mô phỏng MacBook Pro thật: trễ phần cứng 320 ms (> L=128 ms) & độ lợi loa-mic 1.8x."""
    sr = 16000
    block_size = 256
    x_far, d_base, s_near = DemoGeneratorService().generate(
        sample_rate=sr, duration_s=4.0, delay_ms=25.0
    )
    # Dịch tiếng vang thuần sang trễ lớn 320 ms (5120 mẫu) và khuếch đại mic 1.8x (vượt ngưỡng Geigel cũ 0.95)
    pure_echo = d_base - s_near
    extra_delay = int(0.295 * sr)  # tổng trễ = 25 + 295 = 320 ms (5120 mẫu)
    d_delayed = np.zeros_like(pure_echo)
    d_delayed[extra_delay:] = 1.8 * pure_echo[:-extra_delay]

    streamer = StreamingPBFDAFAEC(
        sample_rate=sr,
        block_size=block_size,
        filter_length=2048,
        step_size=0.30,
        enable_aec=True,
        enable_highpass=True,
        enable_dtd=True,
        enable_postfilter=True,
    )
    out = np.zeros_like(d_delayed)
    live_erle = 0.0
    for idx in range(0, len(d_delayed), block_size):
        eb, live_erle, _ = streamer.process_block(
            x_far[idx : idx + block_size], d_delayed[idx : idx + block_size]
        )
        out[idx : idx + len(eb)] = eb

    # Tự khóa trễ quanh 320 ms và triệt vang mạnh sau giai đoạn hội tụ
    assert abs(streamer.estimated_delay_ms - 320.0) <= 25.0, (
        f"Ước lượng trễ sai: {streamer.estimated_delay_ms:.1f} ms"
    )
    assert streamer.bulk_delay_samples > 4000
    tail = slice(int(1.6 * sr), int(3.2 * sr))
    erle_tail = compute_erle_curve_db(d_delayed[tail], out[tail])
    assert float(np.median(erle_tail)) > 12.0, (
        f"ERLE trễ cao 320 ms quá thấp: median={float(np.median(erle_tail)):.2f} dB, live={live_erle:.2f} dB"
    )


def test_neural_postfilter_is_thread_safe() -> None:
    """Gọi đồng thời nhiều luồng trên cùng một `AECService` không làm crash LiteRT/TFLite."""
    demo = DemoGeneratorService()
    x_far, d_mic, _ = demo.generate(sample_rate=16000, duration_s=1.5, delay_ms=25.0)
    svc = AECService()
    cfg = AECConfig(engine=ENGINE_PBFDAF, step_size=0.30, postfilter_mode=POSTFILTER_NEURAL_TFLITE)

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: svc.process(x_far, d_mic, cfg), range(4)))

    assert all(res.erle_db > 10.0 for res in results)


def test_streaming_aec_no_divergence_after_quiet_farend_and_nearend_speech() -> None:
    """Không bị nhiễm trọng số (-10 dB ERLE) khi điện thoại im lặng (-51 dB) còn Desktop nói trước."""
    rng = np.random.default_rng(7)
    sr, block_size = 16000, 256
    n1, n2 = 2 * sr, 3 * sr

    def speech_like(n: int) -> np.ndarray:
        t = np.arange(n) / sr
        env = 0.5 * (1.0 + np.sin(2.0 * np.pi * 3.2 * t)) * (np.sin(2.0 * np.pi * 0.7 * t) > -0.2)
        sig = (
            0.5 * np.sin(2.0 * np.pi * 220.0 * t)
            + 0.3 * np.sin(2.0 * np.pi * 660.0 * t)
            + 0.2 * rng.standard_normal(n)
        ) * env
        return 0.25 * sig / (np.max(np.abs(sig)) + 1e-9)

    x_far = np.concatenate([0.0028 * rng.standard_normal(n1), speech_like(n2)])
    delay = int(0.025 * sr)
    rir = np.zeros(512)
    rir[0], rir[40], rir[110] = 0.75, -0.35, 0.22
    echo = np.convolve(np.concatenate([np.zeros(delay), x_far]), rir)[: len(x_far)]
    near = np.concatenate([speech_like(n1), np.zeros(n2)])
    d_mic = near + echo + 0.004 * rng.standard_normal(len(x_far))

    for filter_len, mu in ((1024, 0.43), (2048, 0.30)):
        streamer = StreamingPBFDAFAEC(
            sample_rate=sr,
            block_size=block_size,
            filter_length=filter_len,
            step_size=mu,
        )
        out = np.zeros_like(d_mic)
        tail_erles: list[float] = []
        for idx in range(0, len(d_mic) - block_size, block_size):
            eb, erle, _ = streamer.process_block(
                x_far[idx : idx + block_size], d_mic[idx : idx + block_size]
            )
            out[idx : idx + len(eb)] = eb
            if idx >= n1 + sr:
                tail_erles.append(erle)
        seg = slice(n1 + sr, len(d_mic) - block_size)
        true_erle = 10.0 * np.log10(
            (float(np.mean(d_mic[seg] ** 2)) + 1e-12) / (float(np.mean(out[seg] ** 2)) + 1e-12)
        )
        assert min(tail_erles) > 0.0, f"Phân kỳ âm ERLE ở L={filter_len}, mu={mu}: {min(tail_erles)}"
        assert true_erle > 10.0, f"ERLE thực tế quá thấp ở L={filter_len}, mu={mu}: {true_erle:.2f} dB"


def test_streaming_aec_never_injects_echo_when_mic_has_none() -> None:
    """Khử vang của OS/driver đã xóa tiếng vọng: bộ lọc mang trọng số cũ không được bơm vọng vào."""
    sr, block = 16000, 256
    rng = np.random.default_rng(11)
    n = 4 * sr // block * block
    t = np.arange(n) / sr
    far = 0.3 * np.sin(2 * np.pi * 220 * t) + 0.05 * rng.standard_normal(n)
    mic = 0.002 * rng.standard_normal(n)  # micro sạch tiếng vọng

    aec = StreamingPBFDAFAEC(sample_rate=sr, block_size=block, filter_length=2048,
                             enable_delay_align=False)
    aec._W[0] = 0.8  # trọng số cũ học từ lúc còn tiếng vọng (giả lập)
    out = np.zeros(n)
    for k in range(n // block):
        sl = slice(k * block, (k + 1) * block)
        out[sl], _, _ = aec.process_block(far[sl], mic[sl])

    for k in range(n // block):
        sl = slice(k * block, (k + 1) * block)
        assert np.mean(out[sl] ** 2) <= 1.2 * np.mean(mic[sl] ** 2) + 1e-9, f"khối {k}"
