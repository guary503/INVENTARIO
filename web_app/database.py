import sqlite3
import os
from flask import current_app, g

# Obtener la ruta absoluta al directorio que contiene este script (web_app/)
current_script_dir = os.path.dirname(os.path.abspath(__file__))
# Subir un nivel para llegar a la raíz del proyecto
project_root_dir = os.path.dirname(current_script_dir)
# Construir la ruta al archivo de la base de datos dentro de la carpeta 'data' en la raíz
DATABASE_PATH = os.path.join(project_root_dir, 'data', 'inventory.db')

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(
            DATABASE_PATH,
            detect_types=sqlite3.PARSE_DECLTYPES
        )
        g.db.row_factory = sqlite3.Row
    return g.db

def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()

def init_db():
    # Asegurarse de que el directorio 'data' exista
    data_dir = os.path.dirname(DATABASE_PATH)
    if not os.path.exists(data_dir):
        os.makedirs(data_dir)
    
    # Asegurarse de que el directorio 'images' dentro de 'data' exista
    images_dir = os.path.join(data_dir, 'images')
    if not os.path.exists(images_dir):
        os.makedirs(images_dir)

    db = get_db()
    with current_app.open_resource('schema.sql', mode='r') as f:
        db.executescript(f.read())

def query_db(query, args=(), one=False):
    cur = get_db().execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv

# No es necesario registrar close_db aquí, se hará en app.py