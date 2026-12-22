@echo off
setlocal
cd /d "%~dp0"
call environment.bat
"%PY%" mysql_launch.py
if errorlevel 1 pause
