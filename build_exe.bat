@echo off
title Build OmniGrab Standalone EXE and Installer
cd /d "%~dp0"

set "PY=C:\Users\Ritesh\AppData\Local\Python\pythoncore-3.14-64\python.exe"
if not exist "%PY%" set "PY=python"

echo Generating app icon and UI glyphs...
"%PY%" -c "from pathlib import Path; from PySide6.QtWidgets import QApplication; import sys; app=QApplication(sys.argv); from omnigrab.icons import save_icon_assets; save_icon_assets(Path('assets'))"

echo Building slim OmniGrab.exe with PyInstaller...
"%PY%" -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name "OmniGrab" ^
    --icon "assets\omnigrab.ico" ^
    --add-data "assets;assets" ^
    --exclude-module torch --exclude-module cv2 --exclude-module numpy ^
    --exclude-module scipy --exclude-module matplotlib --exclude-module faster_whisper ^
    --exclude-module whisper --exclude-module onnxruntime --exclude-module rapidocr_onnxruntime ^
    --exclude-module ctranslate2 --exclude-module numba --exclude-module sympy ^
    --exclude-module openpyxl --exclude-module pdfplumber --exclude-module moviepy ^
    --exclude-module av --exclude-module discord --exclude-module sqlalchemy ^
    --exclude-module fastapi --exclude-module uvicorn --exclude-module openai ^
    --exclude-module groq --exclude-module huggingface_hub --exclude-module tokenizers ^
    --exclude-module tiktoken --exclude-module pypdfium2 --exclude-module pdfminer ^
    --exclude-module shapely --exclude-module pyclipper --exclude-module networkx ^
    --exclude-module watchfiles --exclude-module websockets --exclude-module aiohttp ^
    main.py

if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] PyInstaller build failed with code %ERRORLEVEL%.
    pause
    exit /b %ERRORLEVEL%
)

echo [DONE] Standalone EXE created at: %~dp0dist\OmniGrab.exe

set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" (
    echo Building Windows Setup installer with Inno Setup 6...
    "%ISCC%" "installer\OmniGrab.iss"
    if %ERRORLEVEL% EQU 0 (
        echo [DONE] Installer created at: %~dp0installer\output\OmniGrab-Setup-v2.0.0.exe
    )
) else (
    echo [SKIP] Inno Setup 6 not found. Portable EXE is ready in dist\OmniGrab.exe.
)
pause
