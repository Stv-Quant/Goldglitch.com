@echo off
chcp 65001 >nul
REM ENTRENA LA VOZ DE LOS VIDEOS CON TUS GRABACIONES, GRATIS EN KAGGLE (2 a 4 horas).
REM Sube redes_voz_entreno\voz.zip a un dataset PRIVADO de tu cuenta, entrena y deja modelos_ia\voz_lora.pt.
REM Para volver a la voz anterior: borra o renombra modelos_ia\voz_lora.pt
cd /d "%~dp0"
set PY=python
if exist .venv\Scripts\python.exe set PY=.venv\Scripts\python.exe
%PY% goldglitch_voz_entreno.py todo
echo.
if exist redes_salida\voz_muestras explorer redes_salida\voz_muestras
pause
