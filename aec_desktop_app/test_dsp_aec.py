"""Automated verification tests for AEC DSP core and PyQt5 Desktop App."""

import os
import sys
import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from dsp_aec import (
    AECConfig,
    align_reference,
    estimate_delay_samples,
    generate_demo_signals,
    process_aec,
)


def test_delay_and_both_engines() -> None:
    sr = 16000
    x_far, d_mic, s_near = generate_demo_signals(sample_rate=sr, duration_s=4.0, delay_ms=25.0)
    est_delay = estimate_delay_samples(x_far, d_mic, sr, max_delay_ms=150.0)
    assert abs(est_delay - 400) <= 25, f"Delay estimate off: {est_delay}"

    for engine in ("NLMS", "PBFDAF"):
        cfg = AECConfig(
            sample_rate=sr,
            engine=engine,
            filter_length=1024,
            step_size=0.30,
            enable_aec=True,
            enable_highpass=True,
            enable_delay_align=True,
            enable_dtd=True,
            enable_postfilter=True,
        )
        res = process_aec(x_far, d_mic, cfg)
        assert res.erle_db > 10.0, f"{engine} ERLE too low: {res.erle_db:.2f} dB"

        # Verify near-end speech during double-talk (1.8s..3.0s) is preserved, not destroyed
        dt_slice = slice(int(1.9 * sr), int(2.8 * sr))
        near_energy = float(np.mean(s_near[dt_slice] ** 2))
        out_energy = float(np.mean(res.e_out[dt_slice] ** 2))
        assert out_energy > 0.25 * near_energy, f"{engine} suppressed double-talk speech!"
        print(
            f"[PASS] {engine}: delay={res.delay_samples} samp, "
            f"ERLE={res.erle_db:.2f} dB, DTD={res.dtd_ratio_pct:.1f}%, time={res.elapsed_ms:.1f} ms"
        )


def test_pyqt5_window_renders() -> None:
    from PyQt5.QtWidgets import QApplication
    from app import AECMainWindow

    qapp = QApplication.instance() or QApplication(sys.argv)
    win = AECMainWindow()
    assert win.last_result is not None
    assert win.last_result.erle_db > 8.0
    win.engine_combo.setCurrentText("PBFDAF")
    win.run_aec_processing()
    assert win.last_result.erle_db > 8.0
    win.close()
    print("[PASS] PyQt5 Desktop App offscreen initialization & engine switch verified.")


if __name__ == "__main__":
    test_delay_and_both_engines()
    test_pyqt5_window_renders()
