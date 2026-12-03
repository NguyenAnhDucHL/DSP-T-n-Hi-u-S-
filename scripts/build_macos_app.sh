#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
APP_DIR="${REPO_ROOT}/aec_desktop_app"
DIST_DIR="${APP_DIR}/dist"
BUILD_DIR="${APP_DIR}/build"
VENV_DIR="${APP_DIR}/.build_venv"
APP_NAME="AEC Desktop Studio.app"
APP_BUNDLE="${DIST_DIR}/${APP_NAME}"
DMG_STAGING="${BUILD_DIR}/dmg_staging"
DMG_PATH="${DIST_DIR}/AEC_Desktop_Studio_macOS_arm64.dmg"

if [[ -x "/opt/anaconda3/bin/python3" ]]; then
    BASE_PYTHON="/opt/anaconda3/bin/python3"
elif command -v python3 >/dev/null 2>&1; then
    BASE_PYTHON="$(command -v python3)"
else
    echo "Không tìm thấy python3." >&2
    exit 1
fi

echo "==> Chuẩn bị môi trường build sạch tại ${VENV_DIR}..."
if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
    "${BASE_PYTHON}" -m venv "${VENV_DIR}"
fi

"${VENV_DIR}/bin/pip" install -q --upgrade pip
"${VENV_DIR}/bin/pip" install -q \
    "numpy>=1.24.0,<2.0" \
    "scipy>=1.10.0" \
    "matplotlib>=3.7.0" \
    "PyQt5>=5.15.0" \
    "sounddevice>=0.4.6" \
    "httpx>=0.27.0" \
    "websockets>=12.0" \
    "opencv-python-headless" \
    "ai-edge-litert>=2.4.1" \
    "pyinstaller>=6.10.0"

echo "==> Dọn thư mục build/dist cũ..."
rm -rf "${BUILD_DIR}" "${APP_BUNDLE}" "${DIST_DIR}/AEC Desktop Studio" "${DMG_PATH}"

echo "==> Đóng gói ${APP_NAME} bằng PyInstaller (arm64)..."
cd "${APP_DIR}"
"${VENV_DIR}/bin/pyinstaller" --noconfirm --clean macos_app.spec

if [[ ! -d "${APP_BUNDLE}" ]]; then
    echo "Lỗi: Không tìm thấy bundle ${APP_BUNDLE}" >&2
    exit 1
fi

echo "==> Kiểm tra chữ ký ad-hoc trên ${APP_NAME}..."
codesign --force --deep --sign - "${APP_BUNDLE}"
codesign --verify --deep --strict --verbose=1 "${APP_BUNDLE}"

echo "==> Chuẩn bị nội dung file .dmg..."
rm -rf "${DMG_STAGING}"
mkdir -p "${DMG_STAGING}"
cp -R "${APP_BUNDLE}" "${DMG_STAGING}/"
ln -s /Applications "${DMG_STAGING}/Applications"

cat > "${DMG_STAGING}/HUONG_DAN_MO_APP.txt" <<'EOF'
AEC DESKTOP STUDIO (macOS Apple Silicon - arm64)
==================================================

CACH CAI DAT & MO APP LAN DAU (2 BUOC):

Buoc 1: Keo "AEC Desktop Studio.app" tha vao thu muc "Applications" (Ung dung).

Buoc 2: Mo app lan dau qua Gatekeeper (do app chua ky Developer ID Apple):
  - Cach de nhat: Mo thu muc Applications -> CHUOT PHAI (hoac Ctrl + Click)
    vao "AEC Desktop Studio.app" -> chon "Open" (Mo) -> bam "Open" xac nhan.
    (Tu lan thu 2 tro di chi can nhap dup binh thuong).
  - Neu macOS chan trong System Settings:
    Vao System Settings -> Privacy & Security -> keo xuong muc Security ->
    bam "Open Anyway" ben canh thong bao "AEC Desktop Studio.app".
  - Hoac mo Terminal chay 1 dong lenh:
    xattr -cr "/Applications/AEC Desktop Studio.app"

LUU Y KHI SU DUNG:
  - Khi macOS hoi quyen Micro, Camera va Local Network -> bam Allow (Cho phep).
  - Neu muon ket noi Backend Cloud DSP tu xa, nhap URL Server (va API Key neu co)
    o khung may chu phia tren cung trong giao dien ung dung.
  - Ban cai dat nay build cho may Mac dung chip Apple Silicon (M1 / M2 / M3 / M4).
EOF

echo "==> Tạo file ${DMG_PATH}..."
hdiutil create \
    -volname "AEC Desktop Studio" \
    -srcfolder "${DMG_STAGING}" \
    -ov \
    -format UDZO \
    "${DMG_PATH}"

rm -rf "${DMG_STAGING}"

echo "==> Hoàn tất:"
ls -lh "${DMG_PATH}"
shasum -a 256 "${DMG_PATH}"
