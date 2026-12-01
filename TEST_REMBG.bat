@echo off
title BestBrand - Test Manuel Rembg
cd /d "%~dp0"
if "%~1"=="" (
    python remove_bg_tool.py
) else (
    python remove_bg_tool.py "%~1"
)
pause
