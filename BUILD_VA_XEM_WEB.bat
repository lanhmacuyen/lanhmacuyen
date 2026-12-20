@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo [1/2] Dang build web tinh Lanh Mac Uyen...
python scripts\build_site.py
if errorlevel 1 (
    echo [LOI] Build that bai. Kiem tra Python da duoc cai dat chua.
    pause
    exit /b 1
)

echo.
echo [2/2] Dang mo trinh duyet tai http://127.0.0.1:8000 ...
echo (Dong cua so nay khi ban muon tat web xem thu)
echo.
start "" "http://127.0.0.1:8000/"
python -m http.server 8000 -d dist --bind 127.0.0.1
