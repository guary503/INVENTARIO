@echo off
echo Activando entorno virtual y ejecutando la aplicacion web...

REM Cambia al directorio donde se encuentra este script
cd /d "%~dp0"

REM Activa el entorno virtual
call venv\Scripts\activate.bat

REM Navega a la carpeta de la aplicacion web
cd web_app

REM Ejecuta la aplicacion Flask
python app.py

REM Opcional: Mantener la ventana abierta despues de ejecutar (descomentar si es necesario)
REM pause