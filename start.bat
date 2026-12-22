@echo off
setlocal
cd /d "%~dp0"
call environment.bat
if not exist "%PY%" call setup.bat
if errorlevel 1 goto fail
"%PY%" launch.py
if not errorlevel 1 exit /b 0
:fail
echo Startup failed. Check setup.bat and port 8765.
pause
