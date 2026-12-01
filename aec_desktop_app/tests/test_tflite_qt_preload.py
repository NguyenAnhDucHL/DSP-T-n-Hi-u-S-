"""Hồi quy: hậu lọc Neural cục bộ không được crash khi chạy trong app PyQt5 (Windows msvcp140).

Chạy trong tiến trình con vì lỗi gốc là "access violation" giết cả tiến trình, pytest không bắt được.
Kịch bản giống hệt app thật: import `app` (kéo theo PyQt5) -> chạy `AECService` Neural trong `QThread`.
"""

from __future__ import annotations

import os
import subprocess
import sys

_APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_SCRIPT = r"""
import sys
sys.path.insert(0, ".")
import app  # noqa: F401  (nạp LiteRT trước rồi mới tới PyQt5, đúng thứ tự của app thật)
from PyQt5.QtCore import QCoreApplication, QThread
from aec_dsp_core import AECConfig, AECService, DemoGeneratorService

qapp = QCoreApplication(sys.argv)
x, d, _ = DemoGeneratorService().generate()
labels = []

class Worker(QThread):
    def run(self):
        res = AECService().process(x, d, AECConfig(engine="PBFDAF", postfilter_mode="neural_tflite"))
        labels.append(res.postfilter_backend)

w = Worker()
w.start()
w.wait()
print("POSTFILTER=" + labels[0], flush=True)
"""


def test_local_neural_postfilter_in_qthread_does_not_crash() -> None:
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONIOENCODING="utf-8")
    proc = subprocess.run(
        [sys.executable, "-c", _SCRIPT],
        cwd=_APP_DIR,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    assert proc.returncode == 0, f"Tiến trình con thoát mã {proc.returncode}:\n{proc.stderr[-2000:]}"
    assert "POSTFILTER=" in proc.stdout
