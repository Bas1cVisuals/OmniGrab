@echo off
title OmniGrab Launcher
cd /d "%~dp0"

if exist "dist\OmniGrab.exe" (
    start "" "dist\OmniGrab.exe"
    exit /b 0
)

set "PYW=C:\Users\Ritesh\AppData\Local\Python\pythoncore-3.14-64\pythonw.exe"
if exist "%PYW%" (
    start "" "%PYW%" "%~dp0main.py"
    exit /b 0
)

set "PY=C:\Users\Ritesh\AppData\Local\Python\pythoncore-3.14-64\python.exe"
if exist "%PY%" (
    "%PY%" "%~dp0main.py"
    exit /b %ERRORLEVEL%
)

where pythonw >nul 2>nul && (
    start "" pythonw "%~dp0main.py"
    exit /b 0
)

python "%~dp0main.py"
