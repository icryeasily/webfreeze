@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m playwright install chromium
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m webfreeze.server
if errorlevel 1 goto fail
exit /b 0
:fail
echo Webfreeze could not start. Check the error above and ensure Python 3 is installed.
pause
exit /b 1
