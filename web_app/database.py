import sqlite3
from flask import current_app, g
import click
from flask.cli import with_appcontext

def get_db():
    """Establece una conexión a la base de datos SQLite."""
    if 'db' not in g:
        g.db = sqlite3.connect(
            current_app.config['DATABASE_PATH'],
            detect_types=sqlite3.PARSE_DECLTYPES
        )
        g.db.row_factory = sqlite3.Row # Permite acceder a las columnas por nombre
    return g.db

def close_db(e=None):
    """Cierra la conexión a la base de datos si existe."""
    db = g.pop('db', None)
    if db is not None:
        db.close()

def init_db():
    """Inicializa la base de datos desde el esquema SQL."""
    db = get_db()
    with current_app.open_resource('schema.sql') as f:
        db.executescript(f.read().decode('utf8'))

@click.command('init-db')
@with_appcontext
def init_db_command():
    """Comando CLI para inicializar la base de datos."""
    init_db()
    click.echo('Initialized the database.')

def init_app(app):
    """Registra funciones de base de datos con la aplicación Flask."""
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)