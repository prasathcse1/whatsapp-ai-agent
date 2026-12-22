@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONNOUSERSITE=1
.venv\Scripts\python.exe whatsapp_test_server.py
pause
