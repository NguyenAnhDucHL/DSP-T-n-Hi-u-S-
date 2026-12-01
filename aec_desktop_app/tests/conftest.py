"""Cấu hình pytest chung: nạp LiteRT trước PyQt5 để kết quả không phụ thuộc thứ tự chạy test (Windows)."""

from __future__ import annotations

import os
import sys

_APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)

from tflite_preload import preload_tflite_runtime  # noqa: E402

preload_tflite_runtime()
