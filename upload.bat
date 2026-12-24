@echo off
setlocal
cd /d "%~dp0"
call "%~dp0database.bat" || exit /b 1
for /d %%d in ("%ProgramFiles%\PostgreSQL\*") do set "PGBIN=%%d\bin"
if not defined TARGET set /p "TARGET=Paste the connection string of the online database: "
if not defined TARGET echo No connection string was given.& exit /b 1
echo Saving a copy of the local database...
"%PGBIN%\pg_dump" -h 127.0.0.1 -p 5433 -U tenderlytics -Fc -O -x --exclude-table=forecasts --exclude-table=models --exclude-table=reasons --exclude-table=prices -f data\upload.dump tenderlytics || exit /b 1
echo Sending it to the online database. This can take a few minutes...
"%PGBIN%\pg_restore" -d "%TARGET%" --clean --if-exists -O -x --single-transaction data\upload.dump || exit /b 1
"%PGBIN%\psql" -d "%TARGET%" -q -c "ANALYZE" || exit /b 1
del data\upload.dump
echo Done. Forecasts and models saved online were left as they are.
