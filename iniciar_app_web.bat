@echo off
echo Activando entorno virtual y ejecutando la aplicacion web...

REM Cambia al directorio donde se encuentra este script (la raiz del proyecto)
cd /d "%~dp0"

REM Activa el entorno virtual
call venv\Scripts\activate.bat

REM Establece la variable de entorno FLASK_APP para indicar a Flask donde esta tu aplicacion
set FLASK_APP=web_app.app

REM Ejecuta la aplicacion Flask usando el comando 'flask run'
REM --host=0.0.0.0 permite el acceso desde otras IPs en la red
REM --debug habilita el modo de depuracion
flask run --host=0.0.0.0 --debug

REM Opcional: Mantener la ventana abierta despues de ejecutar (descomentar si es necesario)
pause