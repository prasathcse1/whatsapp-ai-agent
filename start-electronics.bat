@echo off
setlocal
cd /d "%~dp0"
call environment.bat
if not exist "%PY%" (
    echo Create the virtual environment first. See ELECTRONICS.md.
    pause
    exit /b 1
)
echo Open http://127.0.0.1:18765/ and select Circuit Corner ^(Demo^).
"%PY%" electronics.py
if errorlevel 1 pause
