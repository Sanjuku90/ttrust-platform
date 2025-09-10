@echo off
echo ========================================
echo    INSTALLATION AUTOMATIQUE TTRUST
echo ========================================
echo.

echo [1/4] Telechargement de Python...
powershell -Command "& {Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.11.8/python-3.11.8-amd64.exe' -OutFile 'python-installer.exe'}"

echo [2/4] Installation de Python...
python-installer.exe /quiet InstallAllUsers=1 PrependPath=1

echo [3/4] Attente de l'installation...
timeout /t 30 /nobreak

echo [4/4] Installation des dependances...
cd ttrust_export_package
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
