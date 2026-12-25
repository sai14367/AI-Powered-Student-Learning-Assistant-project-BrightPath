@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" --version >nul 2>&1
    if errorlevel 1 (
        echo Existing virtual environment is invalid. Recreating...
        rmdir /s /q ".venv"
    )
)
if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    py -3.12 -m venv .venv
    if errorlevel 1 python -m venv .venv
    if not exist ".venv\Scripts\python.exe" (
        echo Install Python 3.12 from python.org and try again.
        pause
        exit /b 1
    )
)
echo Installing project dependencies...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo Dependency installation failed. Check your internet connection.
    pause
    exit /b 1
)
if not exist ".env" copy ".env.example" ".env" >nul
echo.
echo Open http://127.0.0.1:5000 in your browser.
echo For real AI, set AI_MODE=gemini and GEMINI_API_KEY in .env before running.
echo Press Ctrl+C to stop the server.
".venv\Scripts\python.exe" app.py
pause
