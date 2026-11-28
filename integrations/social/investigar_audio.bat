@echo off
REM El productor de audio investiga en la web que funciona hoy en house / tech house
REM y guarda sus conclusiones en redes_audio_notas.json (las usan todas las pistas).
cd /d "%~dp0"
python goldglitch_audio.py investigar
echo.
echo Listo. Para escuchar 3 pistas de prueba: python goldglitch_audio.py demo 3
pause
