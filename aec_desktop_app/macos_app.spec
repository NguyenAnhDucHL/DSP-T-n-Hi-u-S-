# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec đóng gói `aec_desktop_app` thành `AEC Desktop Studio.app` cho macOS."""

from __future__ import annotations

from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules

_SPEC_DIR = Path(SPECPATH).resolve()
_REPO_ROOT = _SPEC_DIR.parent

datas: list[tuple[str, str]] = [
    (
        str(_REPO_ROOT / "aec_dsp_core" / "assets" / "neural_res_aec.tflite"),
        "aec_dsp_core/assets",
    ),
]
binaries: list[tuple[str, str]] = []
hiddenimports: list[str] = [
    *collect_submodules("aec_dsp_core"),
    "tflite_preload",
    "websockets.sync.client",
    "matplotlib.backends.backend_qt5agg",
]

for _pkg in ("_sounddevice_data", "ai_edge_litert", "cv2"):
    _d, _b, _h = collect_all(_pkg)
    datas.extend(_d)
    binaries.extend(_b)
    hiddenimports.extend(_h)

a = Analysis(
    [str(_SPEC_DIR / "app.py")],
    pathex=[str(_SPEC_DIR), str(_REPO_ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tensorflow",
        "tensorboard",
        "keras",
        "torch",
        "torchvision",
        "torchaudio",
        "IPython",
        "jupyter",
        "notebook",
        "pytest",
        "ruff",
        "pyrefly",
        "tkinter",
        "PyQt6",
        "PySide2",
        "PySide6",
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AEC Desktop Studio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch="arm64",
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="AEC Desktop Studio",
)

app = BUNDLE(
    coll,
    name="AEC Desktop Studio.app",
    icon=None,
    bundle_identifier="com.dgt501.aecdesktopstudio",
    info_plist={
        "CFBundleName": "AEC Desktop Studio",
        "CFBundleDisplayName": "AEC Desktop Studio",
        "CFBundleShortVersionString": "2.0.0",
        "CFBundleVersion": "2.0.0",
        "LSMinimumSystemVersion": "12.0",
        "NSHighResolutionCapable": True,
        "NSMicrophoneUsageDescription": (
            "AEC Desktop Studio cần quyền Micro để thu âm, thử nghiệm khử tiếng vang "
            "và gọi thoại/video."
        ),
        "NSCameraUsageDescription": (
            "AEC Desktop Studio cần quyền Camera để truyền hình ảnh trong cuộc gọi video."
        ),
        "NSLocalNetworkUsageDescription": (
            "AEC Desktop Studio cần quyền mạng cục bộ để dò Backend DSP và gọi video qua LAN."
        ),
    },
)
