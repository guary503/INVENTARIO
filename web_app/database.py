import sqlite3
from flask import g
import os
import datetime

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
        # Recrear tablas para añadir DEFAULT CURRENT_TIMESTAMP correctamente
        tables_to_migrate = {
            'boxes': {
                'columns_to_copy': 'id, name, description, location_id, location_text',
                'create_stmt': """
                    CREATE TABLE boxes (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name TEXT NOT NULL UNIQUE,
                        description TEXT,
                        location_id INTEGER,
                        location_text TEXT,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (location_id) REFERENCES locations (id)
                    );
                """
            },
            'items': {
                'columns_to_copy': 'id, box_id, name, description, quantity, image_path',
                'create_stmt': """
                    CREATE TABLE items (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        box_id INTEGER NOT NULL,
                        name TEXT NOT NULL,
                        description TEXT,
                        quantity INTEGER NOT NULL,
                        image_path TEXT,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (box_id) REFERENCES boxes (id) ON DELETE CASCADE
                    );
                """
            },
            'locations': {
                'columns_to_copy': 'id, name',
                'create_stmt': """
                    CREATE TABLE locations (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name TEXT NOT NULL UNIQUE,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP
                    );
                """
            },
            'tags': {
                'columns_to_copy': 'id, name',
                'create_stmt': """
                    CREATE TABLE tags (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name TEXT NOT NULL UNIQUE,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP
                    );
                """
            }
        }
        
        for table_name, config in tables_to_migrate.items():
            cursor.execute(f"PRAGMA table_info({table_name});")
            current_columns = [col[1] for col in cursor.fetchall()]

            if 'created_at' not in current_columns:
                print(f"DEBUG: Migrando tabla '{table_name}' para añadir 'created_at'...")
                try:
                    # 1. Renombrar la tabla antigua
                    cursor.execute(f"ALTER TABLE {table_name} RENAME TO old_{table_name};")

                    # 2. Crear la nueva tabla con la definición correcta
                    cursor.execute(config['create_stmt'])

                    # 3. Copiar datos de la tabla antigua a la nueva, asignando created_at
                    # Usamos STRFTIME('%Y-%m-%d %H:%M:%S', 'now') para asegurar un valor para las filas existentes
                    cursor.execute(f"""
                        INSERT INTO {table_name} ({config['columns_to_copy']}, created_at)
                        SELECT {config['columns_to_copy']}, STRFTIME('%Y-%m-%d %H:%M:%S', 'now')
                        FROM old_{table_name};
                    """)

                    # 4. Eliminar la tabla antigua
                    cursor.execute(f"DROP TABLE old_{table_name};")
                    db.commit()
                    print(f"DEBUG: Tabla '{table_name}' migrada exitosamente con 'created_at'.")
                except sqlite3.Error as e:
                    print(f"ERROR: No se pudo migrar la tabla '{table_name}': {e}")
                    # Intentar revertir si la migración falla
                    try:
                        cursor.execute(f"ALTER TABLE old_{table_name} RENAME TO {table_name};")
                        db.commit()
                        print(f"DEBUG: Revertida la migración para '{table_name}'.")
                    except sqlite3.Error as revert_e:
                        print(f"ERROR: No se pudo revertir la migración para '{table_name}': {revert_e}")
                    # No lanzar la excepción para permitir que la aplicación intente iniciar
                    # aunque la migración de una tabla falle.
                    pass 
        
        # Asegurarse de que la tabla item_tags exista (no tiene created_at, así que no necesita migración compleja)
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='item_tags';")
        if not cursor.fetchone():
            print("DEBUG: Creando tabla 'item_tags' si no existe...")
            cursor.execute("""
                CREATE TABLE item_tags (
                    item_id INTEGER NOT NULL,
                    tag_id INTEGER NOT NULL,
                    PRIMARY KEY (item_id, tag_id),
                    FOREIGN KEY (item_id) REFERENCES items (id) ON DELETE CASCADE,
                    FOREIGN KEY (tag_id) REFERENCES tags (id) ON DELETE CASCADE
                );
            """)
            db.commit()
            print("DEBUG: Tabla 'item_tags' creada.")

def query_db(query, args=(), one=False):
    cur = get_db().execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv