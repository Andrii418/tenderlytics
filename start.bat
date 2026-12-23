@echo off
setlocal
cd /d "%~dp0"
call "%~dp0database.bat" || exit /b 1
if not exist web\dist call :build || exit /b 1
start "" http://127.0.0.1:8010
.venv\Scripts\python -m uvicorn tenderlytics.api:app --port 8010
exit /b

:build
cd web
call npm install && call npm run build
cd ..
exit /b
