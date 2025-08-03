import psycopg2
import os
from flask import g, current_app

# Asegúrate de que esta variable de entorno esté configurada en tu entorno de despliegue
# Por ejemplo: DATABASE_URL="postgresql://postgres:your_password@db.your_supabase_project_id.supabase.co:5432/postgres"
DATABASE_URL = os.environ.get("DATABASE_URL")

def get_db():
    if 'db' not in g:
        g.db = psycopg2.connect(DATABASE_URL)
    return g.db

def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()

def query_db(query, args=(), one=False):
    db = get_db()
    cur = db.cursor(cursor_factory=psycopg2.extras.DictCursor) # Para acceder a columnas por nombre
    cur.execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv

def init_app(app):
    app.teardown_appcontext(close_db)