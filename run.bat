@echo off
cd /d "%~dp0"
echo Starting Subway Surfers 3D...
.venv\Scripts\python.exe main.py
if %errorlevel% neq 0 (
    echo.
    echo Game exited with error or failed to launch.
    echo Please make sure the virtual environment (.venv) is fully set up.
    pause
)
