"""Trình chạy kiểm thử tương thích ngược — gọi trực tiếp bộ test chuẩn trong `tests/`."""

from __future__ import annotations

import os
import sys

_APP_DIR = os.path.dirname(os.path.abspath(__file__))
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)

from tests.test_aec_architecture import run_all_tests  # noqa: E402

if __name__ == "__main__":
    run_all_tests()
