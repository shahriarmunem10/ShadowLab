@echo off
setlocal enableextensions
cd /d "%~dp0"
title ShadowLab - Build EXE
if not exist ".venv\Scripts\python.exe" (
  echo Run setup.bat first.
  pause
  exit /b 1
)
echo Installing the packaging tool...
".venv\Scripts\python.exe" -m uv pip install --python ".venv\Scripts\python.exe" pyinstaller
if errorlevel 1 goto fail
echo.
echo Building ShadowLab.exe, this takes a few minutes...
".venv\Scripts\python.exe" -m PyInstaller ShadowLab.spec --noconfirm
if errorlevel 1 goto fail
echo.
echo Testing the packaged app...
set "QT_QPA_PLATFORM=offscreen"
set "LVS_NO_AUDIO=1"
"dist\ShadowLab\ShadowLab.exe" --selftest
echo.
echo Done. Your app is in dist\ShadowLab\ShadowLab.exe
echo The self-test result is saved in %TEMP%\shadowlab_selftest.log
pause
exit /b 0
:fail
echo.
echo The build failed. Copy the text above and send it to the developer.
pause
exit /b 1
