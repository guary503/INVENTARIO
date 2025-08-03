@echo off
setlocal enabledelayedexpansion

title Servidor de Inventario Hogar

REM ==================================================================
REM  Paso 1: Verificar si Python está disponible en el sistema
REM ==================================================================
echo Verificando la instalacion de Python...
where python >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo ERROR: Python no se encuentra en el PATH del sistema.
    echo.
    echo Por favor, asegurese de que Python este instalado y que la opcion
    echo "Add Python to PATH" estuviera marcada durante la instalacion.
    echo.
    goto :end
)
echo Python encontrado.
python --version
echo.

REM ==================================================================
REM  Paso 2: Navegar al directorio del proyecto y activar venv
REM ==================================================================
REM Cambia al directorio raíz del proyecto (un nivel arriba de 'ejecutable')
cd /d "%~dp0.."
 
REM --- Localizar el Python del entorno virtual ---
set "VENV_PYTHON=%cd%\venv\Scripts\python.exe"
echo Verificando el ejecutable de Python en el entorno virtual...
if not exist "%VENV_PYTHON%" (
    echo.
    echo ERROR: No se encontro python.exe en la carpeta venv.
    echo Por favor, ejecute el script de instalacion de dependencias.
    echo.
    goto :end
)

REM ==================================================================
REM  Paso 3: Iniciar la aplicacion Flask en modo de red
REM ==================================================================
echo Lanzando la aplicacion Flask en modo de red...
echo Podras acceder desde tu PC en http://127.0.0.1:5000
echo Y desde otros dispositivos en tu red (como tu telefono).
echo La aplicacion se abrira automaticamente en tu navegador...
echo.

REM Ejecuta el script de Python directamente para usar la configuracion del host='0.0.0.0'
call "%VENV_PYTHON%" app.py
set APP_ERROR=%ERRORLEVEL%

REM ==================================================================
REM  Paso 4: Mensaje de salida
REM ==================================================================
echo.
if %APP_ERROR% NEQ 0 (
    echo Hubo un error al ejecutar la aplicacion (Codigo: %APP_ERROR%).
) else (
    echo La aplicacion se ha cerrado correctamente.
)

:end
echo.
echo Presione cualquier tecla para salir...
pause >nul