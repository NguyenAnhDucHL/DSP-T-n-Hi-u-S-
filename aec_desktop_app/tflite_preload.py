"""Nạp sẵn runtime LiteRT/TFLite TRƯỚC PyQt5 (bắt buộc trên Windows).

PyQt5 5.15 mang theo `Qt5/bin/msvcp140.dll` bản cũ (14.26). Nếu Qt được import trước, Windows dùng
bản DLL cũ đó cho cả LiteRT (biên dịch bằng MSVC mới, cần msvcp140 >= 14.40) và
`Interpreter.allocate_tensors()` bị crash "access violation" ngay khi chạy hậu lọc Neural cục bộ.
Import LiteRT trước để runtime C++ hệ thống được nạp đúng phiên bản.

Module này không import PyQt5; phải được gọi trước mọi `import PyQt5` (app.py, tests/conftest.py).
"""

from __future__ import annotations


def preload_tflite_runtime() -> str:
    """Import sẵn LiteRT (hoặc TensorFlow Lite); trả về tên runtime đã nạp, rỗng nếu máy không có."""
    try:
        import ai_edge_litert.interpreter  # noqa: F401

        return "ai_edge_litert"
    except Exception:
        pass
    try:
        import tensorflow.lite  # noqa: F401

        return "tensorflow.lite"
    except Exception:
        return ""
