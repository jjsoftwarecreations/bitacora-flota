@echo off
rem Instala lo necesario la primera vez y abre el programa. Con "ejecutar demo" usa datos inventados.
cd /d "%~dp0"
if exist .venv\listo.txt goto abrir
python --version >nul 2>&1 || (echo Instala Python 3.11 o superior desde python.org y marca "Add Python to PATH". & pause & exit /b 1)
echo Preparando el programa. La primera vez tarda unos minutos...
python -m venv .venv || (pause & exit /b 1)
.venv\Scripts\python -m pip install -q --disable-pip-version-check -e . || (pause & exit /b 1)
echo listo> .venv\listo.txt
:abrir
if /i "%~1"=="demo" (start "" .venv\Scripts\pythonw -m bitacora --demo) else (start "" .venv\Scripts\pythonw -m bitacora)
