@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo The app is not set up yet. Run setup.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m app.main
echo.
echo The app has closed.
pause
