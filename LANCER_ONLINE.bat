@echo off
title BestBrand - Lancer Online
cd /d "%~dp0"
color 0B
cls
echo ========================================================
echo   LANCEMENT DU SYSTEME ONLINE BEST BRAND...
echo ========================================================
echo.
python start_online.py --fresh
pause
