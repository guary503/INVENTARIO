import sqlite3
from flask import g
import os

# Obtener la ruta del directorio raíz del proyecto
project_root = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(project_root) # Subir un nivel para llegar a la raíz del proyecto

DATABASE = os.path.join(project_root, 'data', 'inventory.db')
SCHEMA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schema.sql')

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(
            DATABASE,
            detect_types=sqlite3.PARSE_DECLTYPES
        )
        g.db.row_factory = sqlite3.Row
    return g.db

def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()

def init_db():
    db = get_db()
    cursor = db.cursor()

    # Verificar si la base de datos existe y si está vacía
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()

    if not tables: # Si no hay tablas, la DB está vacía o no existe, inicializar desde schema.sql
        print("DEBUG: Base de datos vacía o no existente. Inicializando desde schema.sql...")
        with open(SCHEMA, 'r') as f:
            db.executescript(f.read())
        db.commit()
        print("DEBUG: Base de datos inicializada.")
    else:
        # Lógica de migración para añadir la columna 'created_at' si no existe
        tables_to_check = ['boxes', 'items', 'locations', 'tags']
        for table_name in tables_to_check:
            cursor.execute(f"PRAGMA table_info({table_name});")
            columns = cursor.fetchall()
            column_names = [col[1] for col in columns]

            if 'created_at' not in column_names:
                print(f"DEBUG: Añadiendo columna 'created_at' a la tabla '{table_name}'...")
                try:
                    # SQLite permite añadir columnas NOT NULL si se proporciona un valor DEFAULT
                    # para las filas existentes. CURRENT_TIMESTAMP es perfecto para esto.
                    cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN created_at TEXT DEFAULT CURRENT_TIMESTAMP NOT NULL;")
                    db.commit()
                    print(f"DEBUG: Columna 'created_at' añadida a '{table_name}'.")
                except sqlite3.Error as e:
                    print(f"ERROR: No se pudo añadir 'created_at' a '{table_name}': {e}")
                    # Si falla, podría ser por datos existentes que no cumplen la restricción
                    # En un entorno de producción, esto requeriría una estrategia de migración más robusta.
                    # Para este caso, si falla, la aplicación podría seguir funcionando pero con errores
                    # si se intenta insertar sin el campo.
                    pass # Continuar aunque falle la migración de una tabla

def query_db(query, args=(), one=False):
    cur = get_db().execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv