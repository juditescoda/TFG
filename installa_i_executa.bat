@echo off
chcp 65001 >nul
title TFG - Validador OMR

echo ============================================================
echo    Validador OMR - Configuració inicial
echo ============================================================
echo.

:: Comprova Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python no esta instal·lat.
    echo.
    echo Baixa Python 3.11 o superior de: https://www.python.org/downloads/
    echo Durant la instal·lació, marca "Add Python to PATH".
    echo.
    pause
    exit /b 1
)

:: Comprova MuseScore 4
set MS_PATH=C:\Program Files\MuseScore 4\bin\MuseScore4.exe
if not exist "%MS_PATH%" (
    echo AVÍS: MuseScore 4 no s'ha trobat a la ruta per defecte.
    echo Ruta esperada: %MS_PATH%
    echo.
    echo Si tens MuseScore instal·lat en una altra ubicació, edita aquest
    echo fitxer i canvia la variable MS_PATH a la ruta correcta.
    echo.
    pause
    exit /b 1
)

set MUSESCORE_PATH=%MS_PATH%

:: Crea entorn virtual si no existeix
if not exist "venv" (
    echo Creant entorn virtual...
    python -m venv venv
    if errorlevel 1 (
        echo ERROR: No s'ha pogut crear l'entorn virtual.
        pause
        exit /b 1
    )
)

:: Activa entorn virtual i instal·la dependències
echo Instal·lant dependències (pot trigar uns minuts la primera vegada)...
call venv\Scripts\activate.bat
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

if errorlevel 1 (
    echo ERROR: No s'han pogut instal·lar les dependències.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo    Iniciant l'aplicació...
echo ============================================================
echo.

python main.py

pause
