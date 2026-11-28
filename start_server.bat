@echo off
setlocal enabledelayedexpansion
title NexusTrack Backend Server
cd /d "%~dp0backend"

set "PY_EXE="
set "PY_FLAG="

if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" (
    set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
) else if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
) else if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" (
    set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
) else (
    py -3 --version >nul 2>&1
    if not errorlevel 1 (
        set "PY_EXE=py"
        set "PY_FLAG=-3"
    ) else (
        python -c "import sys" >nul 2>&1
        if not errorlevel 1 (
            set "PY_EXE=python"
        )
    )
)

if "%PY_EXE%"=="" (
    echo [NexusTrack] ERROR: Python 3.11+ not found. Please install Python from python.org.
    pause
    exit /b 1
)

echo [NexusTrack] Using Python: %PY_EXE% %PY_FLAG%
"%PY_EXE%" %PY_FLAG% -c "import fastapi, uvicorn, requests, pydantic" >nul 2>&1
if errorlevel 1 (
    echo [NexusTrack] Installing Python dependencies...
    "%PY_EXE%" %PY_FLAG% -m pip install -r requirements.txt
)

echo [NexusTrack] Starting FastAPI server on http://127.0.0.1:8000 ...
"%PY_EXE%" %PY_FLAG% -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
pause
