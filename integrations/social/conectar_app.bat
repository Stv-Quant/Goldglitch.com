@echo off
chcp 65001 >nul
REM Conecta la app de Goldglitch para que los videos muestren los datos reales de la app.
REM Se abre Brave con un perfil propio: inicia sesion TU (el sistema nunca escribe contrasenas). Una sola vez.
cd /d "%~dp0"
set PY=python
if exist .venv\Scripts\python.exe set PY=.venv\Scripts\python.exe
%PY% goldglitch_pantalla.py conectar
pause
