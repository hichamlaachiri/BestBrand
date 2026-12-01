@echo off
title BestBrand - Generateur Nouveau Lien Online
cd /d "%~dp0"
color 0B
cls
echo ========================================================
echo   CREATION D'UN NOUVEAU LIEN ONLINE BEST BRAND...
echo ========================================================
echo.
python start_online.py --fresh
pause
