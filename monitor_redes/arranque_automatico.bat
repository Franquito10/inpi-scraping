@echo off
chcp 65001 >nul
REM Hace que el bot arranque solo cada vez que se prende la PC (inicio de Windows).
set DESTINO=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\monitor_redes_bot.bat
(
  echo @echo off
  echo start "Monitor de Redes" /min "%~dp0iniciar_bot.bat"
) > "%DESTINO%"
echo [OK] Listo: el bot va a arrancar solo al iniciar Windows.
echo Para desactivarlo borra: %DESTINO%
pause
