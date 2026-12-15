@echo off
chcp 65001 >nul
title Setuponks - Ingeniero de Pista iRacing
echo ============================================================
echo   SETUPONKS - Ingeniero de Pista Inteligente para iRacing
echo ============================================================
echo.

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] No se detecto Python instalado en este PC.
    echo Si solo quieres usar Setuponks sin instalar herramientas de desarrollo,
    echo descarga Setuponks-Instalador.exe o Setuponks-Portable.exe desde la seccion Releases de GitHub.
    pause
    exit /b 1
)

where node >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] No se detecto Node.js instalado en este PC.
    echo Si solo quieres usar Setuponks sin instalar herramientas de desarrollo,
    echo descarga Setuponks-Instalador.exe o Setuponks-Portable.exe desde la seccion Releases de GitHub.
    pause
    exit /b 1
)

if not exist "%~dp0backend\.venv\Scripts\python.exe" (
    echo [Primera vez 1/3] Creando entorno virtual de Python e instalando dependencias...
    python -m venv "%~dp0backend\.venv"
    "%~dp0backend\.venv\Scripts\pip.exe" install -r "%~dp0backend\requirements.txt"
)

if not exist "%~dp0frontend\node_modules" (
    echo [Primera vez 2/3] Instalando dependencias de interfaz y Electron...
    cd /d "%~dp0frontend"
    call npm install
)

if not exist "%~dp0frontend\dist\index.html" (
    echo [Primera vez 3/3] Compilando interfaz visual...
    cd /d "%~dp0frontend"
    call npm run build
)

echo Iniciando Setuponks...
cd /d "%~dp0frontend"
set SETUPONKS_PROD=1
call npx electron .
