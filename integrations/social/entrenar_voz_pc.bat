@echo off
chcp 65001 >nul
REM ENTRENA LA VOZ DE LOS VIDEOS EN TU PC (tarjeta RTX 3050), SIN FILA DE KAGGLE. Tarda de 1 a 3 horas.
REM Puedes cerrarla y volver a abrirla: sigue desde la ultima vuelta terminada.
REM Resultado: modelos_ia\voz_lora.pt (los videos lo usan solos) y 3 muestras en redes_salida\voz_muestras
REM Para volver a la voz anterior: borra o renombra modelos_ia\voz_lora.pt
cd /d "%~dp0"
if not exist .venv_voz\Scripts\python.exe (
  echo No encuentro .venv_voz: primero corre instalar_voz_natural.bat
  pause
  exit /b 1
)
.venv_voz\Scripts\python.exe goldglitch_voz_entreno_local.py todo
echo.
if exist redes_salida\voz_muestras explorer redes_salida\voz_muestras
pause
