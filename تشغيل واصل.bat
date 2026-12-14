@echo off
setlocal
cd /d "%~dp0"

call :check_server
if not errorlevel 1 goto open_app

set "attempt=0"
where py >nul 2>&1
if errorlevel 1 goto use_python
py -3 -c "import sys; raise SystemExit(sys.version_info < (3, 10))" >nul 2>&1
if errorlevel 1 goto use_python
start "Wasel server" /D "%~dp0" py -3 app.py
goto wait_for_server

:use_python
where python >nul 2>&1
if errorlevel 1 goto missing_python
python -c "import sys; raise SystemExit(sys.version_info < (3, 10))" >nul 2>&1
if errorlevel 1 goto missing_python
start "Wasel server" /D "%~dp0" python app.py

:wait_for_server
call :check_server
if not errorlevel 1 goto open_app
set /a attempt+=1
if %attempt% geq 20 goto server_timeout
ping -n 2 127.0.0.1 >nul
goto wait_for_server

:check_server
curl.exe --silent --fail --output NUL http://127.0.0.1:8765/api/summary
exit /b %errorlevel%

:open_app
start "" "http://127.0.0.1:8765/"
exit /b 0

:missing_python
echo Python 3.10 or later was not found. Install Python, then run this file again.
pause
exit /b 1

:server_timeout
echo The server did not start. Check the Wasel server window for the error.
pause
exit /b 1
