# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec: đóng gói `aec_desktop_app` thành ứng dụng chạy độc lập cho Windows và macOS.

Chạy qua `packaging/build_desktop.ps1` (Windows) hoặc `packaging/build_desktop.sh` (macOS).
PyInstaller KHÔNG build chéo: bản Windows phải build trên Windows, bản macOS phải build trên Mac.
- Gói kèm `aec_dsp_core` (import từ gốc monorepo) và mô hình duy nhất `assets/neural_res_aec.tflite`.
- `.env` KHÔNG nằm trong gói: đặt cạnh file `.exe` (Windows) để cấu hình `DSP_API_URL` / `DSP_API_KEY`.
- macOS: tạo `DGT501_AEC_Desktop.app` kèm quyền Micro / Camera / Mạng LAN trong Info.plist.
"""

import importlib.util
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

APP_DIR = Path(SPECPATH).resolve().parent  # noqa: F821 (SPECPATH do PyInstaller cung cấp)
REPO_ROOT = APP_DIR.parent
IS_MAC = sys.platform == "darwin"

# LiteRT là tùy chọn: nếu máy build không có wheel (vd. một số bản macOS) thì app tự dùng Wiener dự phòng.
if importlib.util.find_spec("ai_edge_litert") is not None:
    litert_datas, litert_binaries, litert_hidden = collect_all("ai_edge_litert")
else:
    print("WARNING: ai_edge_litert chưa cài — bản build sẽ dùng hậu lọc Wiener dự phòng.")
    litert_datas, litert_binaries, litert_hidden = [], [], []

a = Analysis(  # noqa: F821
    [str(APP_DIR / "app.py")],
    pathex=[str(APP_DIR), str(REPO_ROOT)],
    binaries=litert_binaries,
    datas=[
        (str(REPO_ROOT / "aec_dsp_core" / "assets" / "neural_res_aec.tflite"), "aec_dsp_core/assets"),
        *litert_datas,
    ],
    hiddenimports=[*litert_hidden, "matplotlib.backends.backend_qt5agg"],
    excludes=["tkinter", "tensorflow", "fastapi", "uvicorn", "pytest", "PyQt6", "PySide2", "PySide6"],
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821

exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DGT501_AEC_Desktop",
    console=False,
    upx=False,
)
coll = COLLECT(  # noqa: F821
    exe,
    a.binaries,
    a.datas,
    upx=False,
    name="DGT501_AEC_Desktop",
)

if IS_MAC:
    app = BUNDLE(  # noqa: F821
        coll,
        name="DGT501_AEC_Desktop.app",
        bundle_identifier="edu.dgt501.aec-desktop",
        info_plist={
            "CFBundleDisplayName": "DGT501 AEC Desktop",
            "CFBundleShortVersionString": "2.0.0",
            "NSHighResolutionCapable": True,
            # Thiếu các khóa này macOS sẽ chặn hoặc tắt app ngay khi mở Micro / Camera / quét LAN.
            "NSMicrophoneUsageDescription": "Thu âm micro để khử tiếng vang và gọi thoại LAN.",
            "NSCameraUsageDescription": "Dùng camera cho cuộc gọi video LAN.",
            "NSLocalNetworkUsageDescription": "Tìm máy chủ DSP và thiết bị gọi LAN trong mạng nội bộ.",
        },
    )
