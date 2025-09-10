@echo off
echo ========================================
echo    LANCEMENT RAPIDE TTRUST
echo ========================================
echo.

cd ttrust_export_package

echo Verification de Python...
python --version
if %errorlevel% neq 0 (
    echo Python non trouve. Lancement de l'installation...
    call ..\install_and_run.bat
    exit
)

echo Installation des dependances...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo.
echo ========================================
echo    LANCEMENT DU SITE TTRUST
echo ========================================
echo.
echo Votre site sera accessible sur: http://localhost:5000
echo Appuyez sur Ctrl+C pour arreter le serveur
echo.

python main.py

pause
