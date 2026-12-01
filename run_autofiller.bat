@echo off
title SMART GestCaisse - Auto-Filler Assistant
color 0b
cd /d "%~dp0"

echo ========================================================
echo    SMART GESTCAISSE - AUTO-FILLER ASSISTANT
echo ========================================================
echo.

if exist ".\venv\Scripts\python.exe" (
    .\venv\Scripts\python.exe backend\gestcaisse_autofiller.py %*
) else (
    python backend\gestcaisse_autofiller.py %*
)

pause
