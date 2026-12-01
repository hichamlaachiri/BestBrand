@echo off
cd /d "%~dp0"
echo ========================================================
echo  🚀 BESTBRAND - Batch 200 Articles Image & AI Sync
echo  🌐 Adding 200 products to WooCommerce with Images, Sizes & Prices
echo ========================================================
if exist ".\venv\Scripts\python.exe" (
    .\venv\Scripts\python.exe main.py --batch-sync 200
) else (
    python main.py --batch-sync 200
)
pause
