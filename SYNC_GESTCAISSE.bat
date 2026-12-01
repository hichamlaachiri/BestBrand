@echo off
title BestBrand - Synchronisation SmartBase GestCaisse
color 0B
cls
echo ========================================================
echo   BEST BRAND - SYNCHRONISATION SMARTBASE GESTCAISSE
echo ========================================================
echo.
echo  [1/4] Ajustement des stocks et tailles WooCommerce...
echo  [2/4] Detection et scraping automatique des nouveaux modeles...
echo  [3/4] Mise en brouillon automatique des articles vendus / rupture (0)...
echo  [4/4] Generation du rapport Excel officiel et sync caisse...
echo.
cd /d "%~dp0"
python tools\auto_sync_and_deploy_all.py

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ========================================================
    echo   [OK] SYNCHRONISATION REUSSIE AVEC SUCCES !
    echo ========================================================
    echo.
    echo  Le rapport Excel officiel a ete cree dans le dossier :
    echo  Rapports_Arrivages\
    echo.
    echo  Ouverture automatique du dernier rapport Excel...
    if exist "Rapports_Arrivages\DERNIER_ARRIVAGE.xlsx" (
        start "" "Rapports_Arrivages\DERNIER_ARRIVAGE.xlsx"
    )
) else (
    echo.
    echo ========================================================
    echo   [ERREUR] Un probleme est survenu pendant la synchronisation.
    echo ========================================================
)

echo.
pause

