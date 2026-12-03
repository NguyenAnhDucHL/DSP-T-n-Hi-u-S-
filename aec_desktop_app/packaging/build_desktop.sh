#!/usr/bin/env bash
# Đóng gói Desktop App thành DGT501_AEC_Desktop.app cho macOS (chạy TRÊN MÁY MAC).
#
# Cách dùng (từ gốc monorepo):
#   bash aec_desktop_app/packaging/build_desktop.sh
#
# Kết quả: aec_desktop_app/dist/DGT501_AEC_Desktop.app và aec_desktop_app/dist/DGT501_AEC_Desktop-macos-<arch>.zip
# Bản build chỉ chạy trên Mac cùng kiến trúc CPU (arm64 = Apple Silicon M1/M2/M3..., x86_64 = Mac Intel).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(dirname "$SCRIPT_DIR")"
REPO_ROOT="$(dirname "$APP_DIR")"
VENV_DIR="${VENV_DIR:-$HOME/.venvs/dgt501}"
PYTHON_BIN="${PYTHON_BIN:-python3}"
ARCH="$(uname -m)"

if [ ! -x "$VENV_DIR/bin/python" ]; then
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi
PY="$VENV_DIR/bin/python"

"$PY" -m pip install -q --upgrade pip
"$PY" -m pip install -q "numpy>=1.24,<3" scipy matplotlib PyQt5 sounddevice httpx websockets opencv-python pyinstaller
# LiteRT (Neural RES) là tùy chọn: nếu không có wheel cho máy này thì app dùng Wiener dự phòng.
"$PY" -m pip install -q ai-edge-litert || echo "WARNING: không cài được ai-edge-litert — dùng Wiener dự phòng."

"$PY" -m PyInstaller --noconfirm --clean \
  --distpath "$APP_DIR/dist" --workpath "$APP_DIR/build" \
  "$SCRIPT_DIR/aec_desktop.spec"

APP_BUNDLE="$APP_DIR/dist/DGT501_AEC_Desktop.app"
# Ký ad-hoc để macOS (nhất là Apple Silicon) cho phép chạy; không thay cho chứng chỉ Developer ID.
codesign --force --deep --sign - "$APP_BUNDLE"

ZIP="$APP_DIR/dist/DGT501_AEC_Desktop-macos-$ARCH.zip"
rm -f "$ZIP"
# ditto giữ nguyên symlink & quyền thực thi bên trong .app (zip thường làm hỏng bundle).
ditto -c -k --keepParent "$APP_BUNDLE" "$ZIP"

echo "Xong: $APP_BUNDLE"
echo "Gói mang sang Mac khác: $ZIP"
