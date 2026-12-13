@echo off
setlocal
set "VENT_RUNTIME=%LOCALAPPDATA%\Programs\Python\Python313\pythonw.exe"
if not exist "%VENT_RUNTIME%" exit /b 1
start "" "%VENT_RUNTIME%" -B "%~dp0vent_window.py" --balance
