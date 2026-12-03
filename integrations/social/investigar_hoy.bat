@echo off
REM Investiga ahora: estudia el nicho (videos mas vistos y como estan hechos) y arma la pauta del dia.
cd /d "%~dp0"
set PY=python
if exist .venv\Scripts\python.exe set PY=.venv\Scripts\python.exe
%PY% goldglitch_nicho.py --forzar
%PY% goldglitch_pauta.py --forzar
pause
