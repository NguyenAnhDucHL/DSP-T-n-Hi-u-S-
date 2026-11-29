"""Comprehensive unit and integration test suite for AEC core and PyQt5 Desktop App.

Tests OOP filter interfaces, DSP modules, pipeline orchestrator, and backward compatibility.
"""

from __future__ import annotations

import os
import sys
import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Test both modular aec_core package and legacy dsp_aec facade
import aec_core
from aec_core import (
    AECConfig,
    AECPipeline,
    AECResult,
    ButterworthHighPass,
    DelayEstimator,
    NLMSFilter,
    PBFDAFFilter,
    generate_demo_signals,
    process_aec,
)
import dsp_aec


def test_oop_filters_and_modules() -> None:
    """Verify OOP filter classes, reset state, and individual DSP modules."""
    sr = 16000
    x_far, d_mic, s_near = generate_demo_signals(sample_rate=sr, duration_s=1.0)

    # 1. High-pass filter
    hp = ButterworthHighPass(sample_rate=sr, cutoff_hz=85.0)
    x_hp = hp.filter(x_far)
    assert len(x_hp) == len(x_far)

    # 2. Delay estimator
    estimator = DelayEstimator(sample_rate=sr, max_delay_ms=100.0)
    delay = estimator.estimate(x_far, d_mic)
    assert delay >= 0

    # 3. NLMS OOP filter
    nlms = NLMSFilter(filter_length=512, step_size=0.25)
    e_nlms, y_nlms, dtd_nlms, w_nlms = nlms.update(x_far, d_mic)
    assert len(e_nlms) == len(d_mic)
    assert np.any(nlms.weights != 0.0)
    nlms.reset()
    assert np.all(nlms.weights == 0.0)

    # 4. PBFDAF OOP filter
    pbfdaf = PBFDAFFilter(filter_length=512, step_size=0.30, block_size=128)
    e_pb, y_pb, dtd_pb, w_pb = pbfdaf.update(x_far, d_mic)
    assert len(e_pb) == len(d_mic)
    assert np.any(pbfdaf.weights != 0.0)
    pbfdaf.reset()
    assert np.all(pbfdaf.weights == 0.0)

    print("[PASS] OOP Filters (NLMS, PBFDAF) & DSP Modules (HighPass, Delay) verified.")


def test_pipeline_and_benchmark() -> None:
    """Verify AECPipeline end-to-end convergence and ERLE benchmark."""
    sr = 16000
    x_far, d_mic, s_near = generate_demo_signals(sample_rate=sr, duration_s=4.0, delay_ms=25.0)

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
        pipeline = AECPipeline(config=cfg)
        res = pipeline.process(x_far, d_mic)

        assert res.erle_db > 10.0, f"{engine} ERLE too low: {res.erle_db:.2f} dB"
        assert abs(res.delay_samples - 400) <= 25, f"Delay estimate off: {res.delay_samples}"

        # Double-talk speech protection
        dt_slice = slice(int(1.9 * sr), int(2.8 * sr))
        near_energy = float(np.mean(s_near[dt_slice] ** 2))
        out_energy = float(np.mean(res.e_out[dt_slice] ** 2))
        assert out_energy > 0.25 * near_energy, f"{engine} destroyed double-talk speech!"

        print(
            f"[PASS] AECPipeline [{engine}]: delay={res.delay_samples} samp, "
            f"ERLE={res.erle_db:.2f} dB, DTD={res.dtd_ratio_pct:.1f}%, time={res.elapsed_ms:.1f} ms"
        )


def test_facade_backward_compatibility() -> None:
    """Ensure dsp_aec module facade works identically for legacy code."""
    assert dsp_aec.AECConfig is aec_core.AECConfig
    assert dsp_aec.process_aec is aec_core.process_aec
    assert dsp_aec.NLMSFilter is aec_core.NLMSFilter
    assert dsp_aec.PBFDAFFilter is aec_core.PBFDAFFilter
    print("[PASS] 100% Backward compatibility via dsp_aec facade verified.")


def test_pyqt5_window_renders() -> None:
    """Verify GUI window initializes and toggles DSP engines without crashing."""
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
    test_oop_filters_and_modules()
    test_pipeline_and_benchmark()
    test_facade_backward_compatibility()
    test_pyqt5_window_renders()
