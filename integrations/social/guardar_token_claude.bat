@echo off
REM Genera (opcional) y guarda el token de Claude Code en el .env, y prueba que funcione.
cd /d "%~dp0"
set "CL=%USERPROFILE%\.local\bin\claude.exe"
if not exist "%CL%" set "CL=%LOCALAPPDATA%\Programs\claude\claude.exe"
set /p GEN=Necesitas generar un token nuevo ahora? (s/n): 
if /i "%GEN%"=="s" (
  "%CL%" setup-token
  echo.
  echo Copia el token que salio arriba ^(empieza por sk-ant-^).
  echo.
)
set PY=python
if exist .venv\Scripts\python.exe set PY=.venv\Scripts\python.exe
%PY% guardar_token_claude.py
echo.
pause
