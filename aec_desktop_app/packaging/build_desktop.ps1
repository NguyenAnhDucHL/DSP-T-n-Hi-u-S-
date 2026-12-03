# Đóng gói Desktop App thành thư mục chạy độc lập + file .zip để mang sang máy Windows khác.
#
# Cách dùng (từ bất kỳ thư mục nào):
#   powershell -ExecutionPolicy Bypass -File aec_desktop_app\packaging\build_desktop.ps1
#   powershell -ExecutionPolicy Bypass -File aec_desktop_app\packaging\build_desktop.ps1 -Python C:\path\python.exe
#
# Kết quả: aec_desktop_app\dist\DGT501_AEC_Desktop\DGT501_AEC_Desktop.exe và aec_desktop_app\dist\DGT501_AEC_Desktop.zip
# Lưu ý: PyQt5 không nạp được plugin từ đường dẫn có dấu, nên venv build phải nằm ở đường dẫn không dấu.
param(
    [string]$Python = "$env:USERPROFILE\.venvs\dgt501\Scripts\python.exe",
    [switch]$IncludeEnv
)
$ErrorActionPreference = "Stop"

$AppDir = Split-Path -Parent $PSScriptRoot
$RepoRoot = Split-Path -Parent $AppDir
$DistDir = Join-Path $AppDir "dist"
$WorkDir = Join-Path $AppDir "build"
$Spec = Join-Path $PSScriptRoot "aec_desktop.spec"
$OutDir = Join-Path $DistDir "DGT501_AEC_Desktop"

if (-not (Test-Path $Python)) { throw "Không tìm thấy Python tại $Python (truyền -Python <đường dẫn python.exe>)." }

& $Python -m pip install -q pyinstaller
& $Python -m PyInstaller --noconfirm --clean --distpath $DistDir --workpath $WorkDir $Spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build thất bại." }

# .env chứa cấu hình máy chủ riêng: chỉ chép vào gói khi chủ động yêu cầu (-IncludeEnv).
$EnvFile = Join-Path $RepoRoot ".env"
if ($IncludeEnv -and (Test-Path $EnvFile)) {
    Copy-Item $EnvFile (Join-Path $OutDir ".env") -Force
    Write-Host "Đã chép .env vào gói."
}

$Zip = Join-Path $DistDir "DGT501_AEC_Desktop.zip"
if (Test-Path $Zip) { Remove-Item $Zip -Force }
# Dùng .NET ZipFile thay Compress-Archive (Compress-Archive lỗi quyền truy cập với base_library.zip).
Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.IO.Compression.ZipFile]::CreateFromDirectory($OutDir, $Zip, [System.IO.Compression.CompressionLevel]::Optimal, $true)
Write-Host "Xong: $OutDir\DGT501_AEC_Desktop.exe"
Write-Host "Gói mang sang máy khác: $Zip"
