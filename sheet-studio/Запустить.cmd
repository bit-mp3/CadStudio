@echo off
setlocal
set "STUDIO_PY=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not exist "%STUDIO_PY%" set "STUDIO_PY=python"
start "Sheet Studio" /min "%STUDIO_PY%" "%~dp0server.py" --open
