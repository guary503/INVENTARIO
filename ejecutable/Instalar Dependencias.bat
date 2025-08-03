@echo off
title Instalador de Dependencias - Inventario Hogar
setlocal

echo.
echo ==================================================================
echo  Instalador de Dependencias para Inventario Hogar
echo ==================================================================
echo.

REM --- Paso 1: Encontrar Python ---
echo Verificando que Python este disponible...
python --version >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo ERROR: El comando 'python' no funciona.
    echo.
    echo Por favor, instale Python desde https://www.python.org/downloads/
    echo y asegurese de marcar la opcion "Add Python to PATH".
    echo.
    pause
    exit /b 1
)
echo Python encontrado.
python --version
echo.

REM --- Paso 2: Navegar al directorio del proyecto ---
cd /d "%~dp0.."
echo Ubicado en el directorio del proyecto: %cd%
echo.

REM --- Paso 3: Limpiar entorno virtual antiguo (si existe) ---
if exist "venv" (
    echo Eliminando entorno virtual antiguo para una instalacion limpia...
    rmdir /s /q venv
    echo Entorno antiguo eliminado.
    echo.
)

REM --- Paso 4: Crear nuevo entorno virtual ---
echo Creando nuevo entorno virtual (venv)...
python -m venv venv
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo ERROR: No se pudo crear el entorno virtual.
    echo Verifique su instalacion de Python.
    echo.
    pause
    exit /b 1
)
echo Entorno virtual creado con exito.
echo.

REM --- Paso 5: Instalar dependencias en el nuevo entorno ---
echo Instalando dependencias desde requirements.txt...
call venv\Scripts\python.exe -m pip install --upgrade pip
call venv\Scripts\python.exe -m pip install -r requirements.txt
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo ERROR: Hubo un error al instalar las dependencias.
    echo.
    echo CAUSAS POSIBLES:
    echo 1. Su antivirus o firewall esta bloqueando la descarga.
    echo 2. Problemas con su conexion a internet.
    echo 3. Permisos de escritura insuficientes en la carpeta.
    echo.
    echo Intente ejecutar este script como administrador.
    echo.
    pause
    exit /b 1
)

echo.
echo ==================================================================
echo  Instalacion completada con exito.
echo ==================================================================
echo.
echo Ya puede ejecutar "Iniciar Inventario Hogar.bat".
echo.
pause