"""Tầng xử lý thuật toán DSP chuyên biệt viết bằng Python (FastAPI + WebSocket).

Tách hoàn toàn phần xử lý tín hiệu số (PBFDAF, NLMS, Geigel DTD, Neural RES TFLite,
Wiener STFT, Streaming PBFDAF) ra khỏi Flutter Mobile UI để Flutter hoạt động như
Thin Client thuần giao diện và thu/phát phần cứng.
"""

from __future__ import annotations

__version__ = "1.0.0"
