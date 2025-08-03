import os
import sys
import webbrowser
from threading import Timer

# Añadir el directorio padre al path para poder importar la aplicación
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(parent_dir)

import app

def open_browser():
    """Abrir el navegador después de que el servidor haya iniciado"""
    webbrowser.open('http://127.0.0.1:5000/')

if __name__ == '__main__':
    print("Iniciando Inventario Hogar...")
    print("La aplicación se abrirá en tu navegador predeterminado...")
    
    # Abrir el navegador después de 1.5 segundos
    Timer(1.5, open_browser).start()
    
    # Iniciar la aplicación
    app.app.run(debug=False, port=5000) 