@echo off
cd /d "%~dp0"
set "PY=portable\cpython-3.12.13-windows-x86_64-none\python.exe"
set "PYTHONPATH=%CD%\packages"
if not exist "%PY%" set "PY=.venv\Scripts\python.exe"
set PYTHONUTF8=1
set PYTHONNOUSERSITE=1
