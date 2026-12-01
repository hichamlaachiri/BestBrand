@echo off
title BestBrand All-in-One Online Link Launcher
color 0A
echo ======================================================================
echo    DEMARRAGE COMPLET BESTBRAND : BACKEND + FRONTEND + TUNNEL
echo ======================================================================
echo.

set ROOT_DIR=%~dp0
cd /d "%ROOT_DIR%"

if not exist "cloudflared.exe" (
    echo [!] Erreur: cloudflared.exe introuvable dans ce dossier.
    pause
    exit /b
)

:: 1. Verifier et demarrer le Backend Python (Port 5001)
powershell -Command "$c = Get-NetTCPConnection -LocalPort 5001 -ErrorAction SilentlyContinue; if ($c) { exit 0 } else { exit 1 }"
if %ERRORLEVEL% neq 0 (
    echo [*] Lancement du Backend QA Python (Port 5001)...
    start "QA Backend 5001" /min cmd /c "python qa_backend_service.py"
    timeout /t 3 /nobreak > nul
) else (
    echo [OK] Backend Python deja en cours d'execution sur le Port 5001.
)

:: 2. Verifier et demarrer le Frontend Vite (Port 3000)
powershell -Command "$c = Get-NetTCPConnection -LocalPort 3000 -ErrorAction SilentlyContinue; if ($c) { exit 0 } else { exit 1 }"
if %ERRORLEVEL% neq 0 (
    echo [*] Lancement du Frontend Production Vite (Port 3000)...
    start "Vite Frontend 3000" /min cmd /c "cd frontend && npm run preview -- --host 0.0.0.0 --port 3000"
    timeout /t 4 /nobreak > nul
) else (
    echo [OK] Frontend Vite deja en cours d'execution sur le Port 3000.
)

:: 3. Lancer le tunnel Cloudflare
echo [*] Generation du lien public Cloudflare...
del /f /q "%TEMP%\cloudflared_bestbrand.log" > nul 2>&1
start "Cloudflare Tunnel" /B .\cloudflared.exe tunnel --protocol http2 --url http://localhost:3000 > "%TEMP%\cloudflared_bestbrand.log" 2>&1

timeout /t 5 /nobreak > nul

for /f "tokens=*" %%a in ('powershell -Command "$log = Get-Content \"$env:TEMP\cloudflared_bestbrand.log\" -Raw; if ($log -match 'https://[a-zA-Z0-9-]+\.trycloudflare\.com') { $matches[0] }"') do set TUNNEL_URL=%%a

if "%TUNNEL_URL%"=="" (
    timeout /t 3 /nobreak > nul
    for /f "tokens=*" %%a in ('powershell -Command "$log = Get-Content \"$env:TEMP\cloudflared_bestbrand.log\" -Raw; if ($log -match 'https://[a-zA-Z0-9-]+\.trycloudflare\.com') { $matches[0] }"') do set TUNNEL_URL=%%a
)

echo.
echo ======================================================================
echo    VOTRE LIEN EN LIGNE EST PRET ET ACTIF :
echo.
echo    %TUNNEL_URL%/?admin=true
echo.
echo ======================================================================
echo.
echo [>] Ouverture automatique dans votre navigateur...
if not "%TUNNEL_URL%"=="" (
    start "" "%TUNNEL_URL%/?admin=true"
)
echo.
echo Gardez cette fenetre ouverte tant que vous travaillez.
echo Appuyez sur n'importe quelle touche pour fermer le tunnel quand vous avez fini.
pause > nul
taskkill /F /IM cloudflared.exe > nul 2>&1
