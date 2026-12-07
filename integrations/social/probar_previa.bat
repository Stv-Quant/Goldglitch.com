@echo off
chcp 65001 >nul
REM PRUEBA DE LA PREVIA COMPLETA con voz: arma el video del partido mas famoso de hoy y lo abre. No publica nada.
REM Otro partido: probar_previa.bat "Barcelona" "Manchester City"   ·   corte de TikTok: probar_previa.bat --tiktok
cd /d "%~dp0"
set PY=python
if exist .venv\Scripts\python.exe set PY=.venv\Scripts\python.exe
%PY% goldglitch_previa.py --prueba %*
echo.
pause
