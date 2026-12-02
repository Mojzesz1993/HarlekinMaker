@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================================
echo   HarlekinMaker — Studio Powieści AI (250-600 stron)
echo ============================================================

if not exist "backend\.venv\Scripts\python.exe" (
    echo Tworzenie środowiska Python...
    python -m venv backend\.venv
    backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
)

if not exist "frontend\dist\index.html" (
    echo Budowanie interfejsu aplikacji...
    pushd frontend
    call npm.cmd install
    call npm.cmd run build
    popd
)

echo.
echo Uruchamianie serwera HarlekinMaker pod adresem: http://127.0.0.1:8666
start "" http://127.0.0.1:8666
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8666
pause
