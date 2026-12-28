@echo off
REM DiveDesk one-click start (Windows). Creates a venv once, installs
REM dependencies, then launches the voice UI. No admin rights needed.
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python not found. Install Python 3.10+ from https://www.python.org
  echo and tick "Add python.exe to PATH", then run this file again.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo First run: creating virtual environment...
  python -m venv .venv
  .venv\Scripts\python -m pip install --upgrade pip
  .venv\Scripts\python -m pip install pillow pyautogui sounddevice numpy pyttsx3
)
echo Starting DiveDesk... allow microphone access if Windows asks.
.venv\Scripts\python -m divedesk ui
pause
