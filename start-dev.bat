@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Uruchamianie HarlekinMaker w trybie deweloperskim (Backend :8666 + Vite :5173)...

start "HarlekinMaker Backend" cmd /k "cd /d "%~dp0backend" && .venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8666"
start "HarlekinMaker Frontend" cmd /k "cd /d "%~dp0frontend" && npm.cmd run dev"
timeout /t 3 >nul
start "" http://localhost:5173
