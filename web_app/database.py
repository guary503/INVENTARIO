import sqlite3
import os

DATABASE = 'data/inventory.db'
SCHEMA_FILE = 'web_app/schema.sql'

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), DATABASE)
        db = g._database = sqlite3.connect(db_path)
        db.row_factory = sqlite3.Row
    return db

def close_db(e=None):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def init_db():
    db = get_db()
    cursor = db.cursor()

    # Verificar si la tabla 'boxes' existe
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='boxes';")
    boxes_table_exists = cursor.fetchone()

    if not boxes_table_exists:
        # Si la tabla 'boxes' no existe, es la primera vez que se inicializa la DB
        with open(SCHEMA_FILE, 'r') as f:
            db.executescript(f.read())
        print("Base de datos inicializada con el esquema completo.")
    else:
        # Si la tabla 'boxes' ya existe, verificar si necesita migración
        cursor.execute("PRAGMA table_info(boxes);")
        columns = [col[1] for col in cursor.fetchall()]
        
        if 'image_path' not in columns:
            print("Realizando migración: Añadiendo columna 'image_path' a la tabla 'boxes'.")
            db.execute("ALTER TABLE boxes ADD COLUMN image_path TEXT;")
            db.commit()
            print("Migración completada.")
        else:
            print("La base de datos ya está actualizada.")

    db.commit()

def query_db(query, args=(), one=False):
    cur = get_db().execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv