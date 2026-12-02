@echo off
set "DATA_ROOT=D:\ShadowLab"
if not exist D:\ set "DATA_ROOT=%~dp0data"
if exist "D:\LocalVoiceStudio" if not exist "D:\ShadowLab" set "DATA_ROOT=D:\LocalVoiceStudio"
if not exist "%DATA_ROOT%\Logs" mkdir "%DATA_ROOT%\Logs"
start "" explorer "%DATA_ROOT%\Logs"
