@echo off
setlocal
cd /d "%~dp0"
call "%~dp0database.bat" || exit /b 1
.venv\Scripts\python -m tenderlytics.refresh
