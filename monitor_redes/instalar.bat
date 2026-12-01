@echo off
chcp 65001 >nul
REM Instalador del Monitor de Redes (Windows). Doble clic.
cd /d "%~dp0\.."
echo.
echo === Monitor de Redes: instalacion ===
echo.
python --version >nul 2>&1
if errorlevel 1 (
  echo [X] No encontre Python. Instalalo desde https://www.python.org/downloads/
  echo     IMPORTANTE: en el instalador tilda "Add python.exe to PATH". Despues volve a correr esto.
  pause
  exit /b 1
)
python -m pip install --upgrade pip >nul
python -m pip install -r monitor_redes\requirements.txt
if errorlevel 1 (
  echo [X] Fallo la instalacion de dependencias.
  pause
  exit /b 1
)
if not exist monitor_redes\.env (
  copy monitor_redes\.env.ejemplo monitor_redes\.env >nul
  echo.
  echo Se abre monitor_redes\.env: completa los tokens, guarda y cerra el Bloc de notas.
  notepad monitor_redes\.env
)
if not exist datos\redes mkdir datos\redes
echo.
echo [OK] Instalado. Ahora:
echo   - Si te pasaron redes.db, copialo a la carpeta datos\redes\
echo   - Doble clic en monitor_redes\iniciar_bot.bat para arrancar el bot
echo   - (opcional) monitor_redes\arranque_automatico.bat para que arranque solo al prender la PC
pause
