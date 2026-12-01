"""Facade tương thích ngược — tái xuất `DemoGeneratorService` từ gói lõi độc lập `aec_dsp_core`."""

from __future__ import annotations

from pathlib import Path
import sys

_REPO_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from aec_dsp_core.demo_service import DemoGeneratorService  # noqa: E402

__all__ = ["DemoGeneratorService"]
