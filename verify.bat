@echo off
setlocal
cd /d "%~dp0"
call environment.bat
"%PY%" -m pytest -q test_app.py || exit /b 1
set "DB=verification.db"
set "WORKERS=12"
"%PY%" bench.py
