@echo off
setlocal

REM Pastikan selalu berjalan dari folder root proyek tempat deploy.bat berada
cd /d "%~dp0"

set "PI_USER=irengberi"
set "PI_HOST=%~1"
if "%PI_HOST%"=="" set "PI_HOST=10.116.213.226"
set "PI_DIR=/home/%PI_USER%/Documents/embedded/smart-gesture-tetris"

echo Sync dimulai -^> %PI_USER%@%PI_HOST%:%PI_DIR%

tar ^
  --exclude=".git" ^
  --exclude="venv" ^
  --exclude=".venv" ^
  --exclude="__pycache__" ^
  --exclude="*.pyc" ^
  --exclude="logs/*.csv" ^
  --exclude="docs/assets/infer_*.jpg" ^
  --exclude="docs/assets/*_backup.csv" ^
  -czf - . | ssh %PI_USER%@%PI_HOST% "mkdir -p %PI_DIR% && tar -xzf - -C %PI_DIR%"

if errorlevel 1 (
    echo.
    echo [ERROR] Sync gagal. Cek koneksi Wi-Fi, IP Pi, atau OpenSSH Client di Windows.
    exit /b 1
)

echo Sync selesai -^> %PI_USER%@%PI_HOST%:%PI_DIR%
endlocal

