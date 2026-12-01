"""Facade tương thích ngược — tái xuất `StreamingPBFDAFAEC` và `rms_db` từ `aec_dsp_core`."""

from __future__ import annotations

from pathlib import Path
import sys

_REPO_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from aec_dsp_core.realtime_aec_service import StreamingPBFDAFAEC, rms_db  # noqa: E402

__all__ = ["StreamingPBFDAFAEC", "rms_db"]
