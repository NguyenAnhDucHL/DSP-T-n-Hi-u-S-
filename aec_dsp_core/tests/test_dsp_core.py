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


def test_neural_postfilter_is_thread_safe() -> None:
    """Gọi đồng thời nhiều luồng trên cùng một `AECService` không làm crash LiteRT/TFLite."""
    demo = DemoGeneratorService()
    x_far, d_mic, _ = demo.generate(sample_rate=16000, duration_s=1.5, delay_ms=25.0)
    svc = AECService()
    cfg = AECConfig(engine=ENGINE_PBFDAF, step_size=0.30, postfilter_mode=POSTFILTER_NEURAL_TFLITE)

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: svc.process(x_far, d_mic, cfg), range(4)))

    assert all(res.erle_db > 10.0 for res in results)
