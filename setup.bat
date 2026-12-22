@echo off
cd /d "%~dp0"
if exist portable\cpython-3.12.13-windows-x86_64-none\python.exe if exist packages\fastapi\__init__.py goto verify
py -3.12 -m venv .venv || exit /b 1
.venv\Scripts\python.exe -m pip install -r requirements.txt || exit /b 1
:verify
call environment.bat
"%PY%" -c "import app; print('ConvoScale AI dependencies ready')"
exit /b %errorlevel%
