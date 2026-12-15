@echo off
cd /d "%~dp0"
echo.
echo Iniciando servidor...
echo.
python app.py
if errorlevel 1 (
  echo.
  echo Python no encontrado o hubo un error.
  echo Instala Python 3 desde https://www.python.org/downloads/
  pause
)
