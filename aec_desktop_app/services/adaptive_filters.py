"""Facade tương thích ngược — tái xuất các bộ lọc thích nghi lõi từ `aec_dsp_core`."""

from __future__ import annotations

from pathlib import Path
import sys

_REPO_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from aec_dsp_core.adaptive_filters import (  # noqa: E402
    BaseAdaptiveFilter,
    NLMSFilter,
    PBFDAFFilter,
)

__all__ = ["BaseAdaptiveFilter", "NLMSFilter", "PBFDAFFilter"]
