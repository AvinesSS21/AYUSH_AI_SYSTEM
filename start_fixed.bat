@echo off
title AYUSH AI System
color 0A

echo ========================================
echo    AYUSH AI System - Launcher
echo ========================================
echo.

REM Activate virtual environment
call venv\Scripts\activate.bat

if errorlevel 1 (
    echo [ERROR] Failed to activate virtual environment
    echo Make sure you're in the correct directory
    pause
    exit /b 1
)

echo [OK] Virtual environment activated
echo.

REM Create directories
if not exist "static\audio" mkdir static\audio
if not exist "data" mkdir data
if not exist "logs" mkdir logs

echo [OK] Directories created
echo.

REM Check if port 8000 is in use
netstat -ano | findstr :8000 > nul
if errorlevel 1 (
    echo [OK] Port 8000 is available
) else (
    echo [WARNING] Port 8000 might be in use
    echo Attempting to free port...
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8000') do (
        taskkill /F /PID %%a 2>nul
    )
    timeout /t 2 /nobreak > nul
)

echo.
echo ========================================
echo Choose startup option:
echo 1. Start main application
echo 2. Run test server first
echo 3. Exit
echo ========================================
echo.

set /p choice="Enter choice (1-3): "

if "%choice%"=="1" goto start_app
if "%choice%"=="2" goto test_server
if "%choice%"=="3" exit /b

:start_app
echo.
echo Starting main application...
echo.
echo Try these URLs in your browser:
echo - http://localhost:8000
echo - http://127.0.0.1:8000
echo.
echo Press Ctrl+C to stop
echo.
python run.py
goto end

:test_server
echo.
echo Starting test server...
echo.
echo If this works, you should see JSON at:
echo - http://localhost:8000
echo - http://127.0.0.1:8000
echo.
python test_server.py
goto end

:end
pause