"""Orchestrator pipeline connecting front-end pre-filters, adaptive engines, and post-filters.

Conforms to NumPy/SciPy audio conventions.
"""

from __future__ import annotations

import time
import numpy as np

from aec_core.base import AECConfig, AECResult, BaseAdaptiveFilter
from aec_core.filters.nlms import NLMSFilter
from aec_core.filters.pbfdaf import PBFDAFFilter
from aec_core.modules.prefilter import ButterworthHighPass
from aec_core.modules.delay import DelayEstimator, align_reference
from aec_core.modules.postfilter import WienerResidualSuppressor
from aec_core.metrics import compute_erle_db


class AECPipeline:
    """Modular Acoustic Echo Cancellation processing pipeline.

    Connects modular DSP blocks following the Pipeline Pattern:
    1. Pre-filtering: Butterworth High-Pass (< 85 Hz).
    2. Alignment: FFT Cross-correlation delay estimation.
    3. Adaptive Linear Cancellation: NLMS or PBFDAF with Geigel DTD.
    4. Post-filtering: STFT Wiener residual echo suppression.

    Parameters
    ----------
    config : AECConfig or None, default=None
        Configuration instance specifying algorithmic parameters.
    adaptive_filter : BaseAdaptiveFilter or None, default=None
        Custom adaptive filter instance. If None, instantiated from `config.engine`.
    """

    def __init__(
        self,
        config: AECConfig | None = None,
        adaptive_filter: BaseAdaptiveFilter | None = None,
    ) -> None:
        self.config = config if config is not None else AECConfig()
        self.prefilter = ButterworthHighPass(sample_rate=self.config.sample_rate)
        self.delay_estimator = DelayEstimator(
            sample_rate=self.config.sample_rate, max_delay_ms=self.config.max_delay_ms
        )
        self.postfilter = WienerResidualSuppressor(sample_rate=self.config.sample_rate)

        if adaptive_filter is not None:
            self.filter = adaptive_filter
        else:
            self.filter = self._create_filter(self.config)

    def _create_filter(self, cfg: AECConfig) -> BaseAdaptiveFilter:
        engine = cfg.engine.upper()
        if engine == "PBFDAF":
            return PBFDAFFilter(
                filter_length=cfg.filter_length,
                step_size=cfg.step_size,
            )
        return NLMSFilter(
            filter_length=cfg.filter_length,
            step_size=cfg.step_size,
        )

    def process(
        self, x_far: np.ndarray, d_mic: np.ndarray, override_config: AECConfig | None = None
    ) -> AECResult:
        """Run the end-to-end pipeline on audio buffers.

        Parameters
        ----------
        x_far : np.ndarray
            Far-end speaker waveform.
        d_mic : np.ndarray
            Near-end microphone waveform.
        override_config : AECConfig or None, default=None
            Optional runtime config parameters.

        Returns
        -------
        result : AECResult
            Complete diagnostic results and quantitative metrics.
        """
        cfg = override_config if override_config is not None else self.config
        t0 = time.perf_counter()

        x_proc = np.asarray(x_far, dtype=np.float64).ravel()
        d_proc = np.asarray(d_mic, dtype=np.float64).ravel()
        n = min(len(x_proc), len(d_proc))
        x_proc = x_proc[:n]
        d_proc = d_proc[:n]

        # 1. High-pass pre-filtering
        if cfg.enable_highpass:
            x_proc = self.prefilter.filter(x_proc)
            d_proc = self.prefilter.filter(d_proc)

        # 2. Delay estimation & reference alignment
        delay_samples = 0
        x_aligned = x_proc
        if cfg.enable_delay_align and cfg.enable_aec:
            delay_samples = self.delay_estimator.estimate(x_proc, d_proc)
            x_aligned = align_reference(x_proc, delay_samples)

        # Bypass mode if AEC is disabled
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

        # 3. Linear Adaptive Filter
        if override_config is not None:
            flt = self._create_filter(override_config)
        else:
            flt = self.filter

        e_out, y_hat, dtd_mask, weights = flt.update(
            x_aligned,
            d_proc,
            enable_dtd=cfg.enable_dtd,
            dtd_threshold=cfg.dtd_threshold,
        )

        # 4. Nonlinear STFT Wiener post-filter
        if cfg.enable_postfilter:
            e_out = self.postfilter.suppress(e_out, y_hat)

        # Compute ERLE during active far-end single-talk periods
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


def process_aec(x_far: np.ndarray, d_mic: np.ndarray, cfg: AECConfig) -> AECResult:
    """Functional convenience wrapper executing the AEC processing pipeline."""
    pipeline = AECPipeline(config=cfg)
    return pipeline.process(x_far, d_mic)
