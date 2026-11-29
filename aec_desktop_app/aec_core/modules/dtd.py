"""Double-Talk Detection (DTD) module using the Geigel algorithm.

Adheres to NumPy/SciPy audio conventions.
"""

from __future__ import annotations

import numpy as np


class GeigelDTD:
    """Geigel Double-Talk Detector.

    Monitors microphone amplitude against the recent far-end peak envelope.
    When a near-end speaker talks concurrently with the far-end loudspeaker
    (double-talk), this detector flags the frame to freeze adaptive filter weight
    adaptation, preventing filter divergence and distortion.

    Parameters
    ----------
    threshold : float, default=0.85
        Threshold ratio. Double-talk is declared when |d(n)| > threshold * max(|x_buf|).
    """

    def __init__(self, threshold: float = 0.85) -> None:
        self.threshold = float(threshold)

    def is_double_talk(self, mic_val: float, far_peak: float) -> bool:
        """Check if an individual sample or block meets double-talk criteria.

        Parameters
        ----------
        mic_val : float
            Instantaneous microphone absolute amplitude or block peak.
        far_peak : float
            Peak envelope of the loudspeaker buffer over the filter length.

        Returns
        -------
        declared : bool
            True if double-talk is detected.
        """
        return (far_peak > 1e-4) and (abs(mic_val) > self.threshold * far_peak)
