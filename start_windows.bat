@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto setup
if not exist ".venv\trustnet-ready" goto setup
".venv\Scripts\python.exe" app.py
goto done
:setup
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\setup_windows.ps1"
:done
pause
