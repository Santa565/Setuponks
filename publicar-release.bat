@echo off
chcp 65001 >nul
title Setuponks - Compilador de Release (.exe)
echo ============================================================
echo   Compilando Ejecutables .EXE de Setuponks para Releases
echo ============================================================
echo.

cd /d "%~dp0backend"
if not exist ".venv\Scripts\pyinstaller.exe" (
    ".venv\Scripts\pip.exe" install pyinstaller
)

echo [1/2] Empaquetando motor fisico Python (PyInstaller)...
".venv\Scripts\pyinstaller.exe" --noconfirm --clean --onedir --noconsole --name setuponks-backend ^
  --hidden-import uvicorn.logging ^
  --hidden-import uvicorn.loops.auto ^
  --hidden-import uvicorn.protocols.http.auto ^
  --hidden-import uvicorn.protocols.websockets.auto ^
  --hidden-import uvicorn.protocols.websockets.websockets_impl ^
  --hidden-import uvicorn.lifespan.on ^
  --hidden-import websockets ^
  --hidden-import irsdk ^
  --hidden-import yaml ^
  --hidden-import psutil ^
  main.py

echo.
echo [2/2] Empaquetando aplicacion Electron + Instalador y Portable...
cd /d "%~dp0frontend"
set CSC_IDENTITY_AUTO_DISCOVERY=false
call npm run dist:win

echo.
echo ============================================================
echo   Listo! Tus ejecutables estan en: frontend\release\
echo ============================================================
pause
