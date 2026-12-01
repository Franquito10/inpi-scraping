@echo off
chcp 65001 >nul
REM Inicia el bot. Deja esta ventana abierta (podes minimizarla).
title Monitor de Redes - bot de Telegram
cd /d "%~dp0\.."
:loop
python -m monitor_redes bot
echo.
echo El bot se detuvo. Reintento en 30 segundos (cerra la ventana para salir)...
timeout /t 30 >nul
goto loop
