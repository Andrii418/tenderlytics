@echo off
rem Starts this project's own PostgreSQL database. Run it with "stop" to turn it off.
setlocal
cd /d "%~dp0"
for /d %%d in ("%ProgramFiles%\PostgreSQL\*") do set "PGBIN=%%d\bin"
if not defined PGBIN (
    echo PostgreSQL is not installed.
    exit /b 1
)
if "%1"=="stop" (
    "%PGBIN%\pg_ctl" -D data\postgres -m fast stop
    exit /b
)
"%PGBIN%\pg_ctl" -D data\postgres status >nul 2>&1
if not errorlevel 1 (
    echo The database is already running on port 5433.
    exit /b 0
)
"%PGBIN%\pg_ctl" -D data\postgres -l data\postgres.log -w start >nul
if errorlevel 1 (
    echo The database did not start. See data\postgres.log.
    exit /b 1
)
echo The database is running on port 5433.
