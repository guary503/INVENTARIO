import sqlite3
import os
import shutil
from datetime import datetime
# Importa el tipo FileStorage para type hinting (opcional pero bueno)
from werkzeug.datastructures import FileStorage # Necesitas werkzeug (Flask lo instala)

DATABASE_NAME = "inventory.db"
DATA_DIR = "data"
DB_PATH = os.path.join(DATA_DIR, DATABASE_NAME)
IMAGES_DIR = os.path.join(DATA_DIR, "images")

def get_db_connection():
    """Establishes a connection to the SQLite database."""
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(IMAGES_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row # Access columns by name
    conn.execute("PRAGMA foreign_keys = ON;") # Enforce foreign key constraints
    return conn

def initialize_database():
    """Creates the necessary tables if they don't exist."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # Locations Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS locations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE COLLATE NOCASE
        );
    """)

    # Boxes Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS boxes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL COLLATE NOCASE,
            location_id INTEGER,
            location_text TEXT COLLATE NOCASE, -- For free-text location if no predefined location_id
            description TEXT COLLATE NOCASE,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (location_id) REFERENCES locations (id) ON DELETE SET NULL
        );
    """)

    # Items Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            box_id INTEGER NOT NULL,
            name TEXT NOT NULL COLLATE NOCASE,
            description TEXT COLLATE NOCASE,
            quantity INTEGER DEFAULT 1,
            image_path TEXT, -- Path relative to IMAGES_DIR
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (box_id) REFERENCES boxes (id) ON DELETE CASCADE -- If box is deleted, delete items
        );
    """)

    # Tags Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE COLLATE NOCASE
        );
    """)

    # Item_Tags Junction Table (Many-to-Many)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS item_tags (
            item_id INTEGER NOT NULL,
            tag_id INTEGER NOT NULL,
            PRIMARY KEY (item_id, tag_id),
            FOREIGN KEY (item_id) REFERENCES items (id) ON DELETE CASCADE,
            FOREIGN KEY (tag_id) REFERENCES tags (id) ON DELETE CASCADE
        );
    """)

    conn.commit()
    conn.close()
    print("Database initialized successfully.")

# --- Location Functions ---
def get_locations():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM locations ORDER BY name")
    locations = cursor.fetchall()
    conn.close()
    return locations

def add_location(name):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO locations (name) VALUES (?)", (name,))
        conn.commit()
        return cursor.lastrowid
    except sqlite3.IntegrityError: # Handle unique constraint violation
        return None
    finally:
        conn.close()

def update_location(location_id, name):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE locations SET name = ? WHERE id = ?", (name, location_id))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def delete_location(location_id):
    # Note: Deleting a location sets location_id to NULL in boxes
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM locations WHERE id = ?", (location_id,))
    conn.commit()
    conn.close()

# --- Box Functions ---
def get_boxes(location_id=None, search_term=""):
    conn = get_db_connection()
    cursor = conn.cursor()
    query = """
    SELECT
        b.id,
        b.name,
        b.description,
        b.location_id,  -- <--- AÑADE ESTA LÍNEA
        b.location_text,
        b.updated_at,
        l.name as location_name
    FROM boxes b
    LEFT JOIN locations l ON b.location_id = l.id
"""
    params = []
    conditions = []

    if location_id is not None:
        conditions.append("b.location_id = ?")
        params.append(location_id)

    if search_term:
        st = f"%{search_term}%"
        search_condition = """
            (b.name LIKE ? OR b.description LIKE ? OR b.location_text LIKE ? OR l.name LIKE ?)
        """
        # Check if the search term could be related to items inside the box
        item_search_condition = """
            EXISTS (
                SELECT 1 FROM items i
                WHERE i.box_id = b.id AND (i.name LIKE ? OR i.description LIKE ?)
            )
        """
        conditions.append(f"({search_condition} OR {item_search_condition})")
        params.extend([st] * 6) # Add search term for each LIKE

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY COALESCE(l.name, b.location_text, ''), b.name"

    # print(f"Box Query: {query}") # Debugging
    # print(f"Box Params: {params}") # Debugging
    cursor.execute(query, params)
    boxes = cursor.fetchall()
    conn.close()
    return boxes

def get_box_details(box_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT b.id, b.name, b.description, b.location_id, b.location_text, l.name as location_name
        FROM boxes b
        LEFT JOIN locations l ON b.location_id = l.id
        WHERE b.id = ?
    """, (box_id,))
    box = cursor.fetchone()
    conn.close()
    return box

def add_box(name, description, location_id, location_text):
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute("""
        INSERT INTO boxes (name, description, location_id, location_text, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (name, description, location_id, location_text, now, now))
    conn.commit()
    box_id = cursor.lastrowid
    conn.close()
    return box_id

def update_box(box_id, name, description, location_id, location_text):
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute("""
        UPDATE boxes
        SET name = ?, description = ?, location_id = ?, location_text = ?, updated_at = ?
        WHERE id = ?
    """, (name, description, location_id, location_text, now, box_id))
    conn.commit()
    conn.close()

def delete_box(box_id):
    # First, delete associated item images physically
    items = get_items(box_id)
    for item in items:
        if item['image_path']:
            full_image_path = os.path.join(IMAGES_DIR, item['image_path'])
            if os.path.exists(full_image_path):
                try:
                    os.remove(full_image_path)
                except OSError as e:
                    print(f"Error deleting image file {full_image_path}: {e}")

    # Now delete the box (items and item_tags will cascade delete due to FOREIGN KEY ON DELETE CASCADE)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM boxes WHERE id = ?", (box_id,))
    conn.commit()
    conn.close()


# --- Item Functions ---
def get_items(box_id, search_term=""):
    conn = get_db_connection()
    cursor = conn.cursor()
    query = """
        SELECT i.id, i.name, i.description, i.quantity, i.image_path, i.updated_at,
            GROUP_CONCAT(t.name) as tags -- Concatenate tag names
        FROM items i
        LEFT JOIN item_tags it ON i.id = it.item_id
        LEFT JOIN tags t ON it.tag_id = t.id
        WHERE i.box_id = ?
    """
    params = [box_id]

    if search_term:
        st = f"%{search_term}%"
        query += " AND (i.name LIKE ? OR i.description LIKE ? OR EXISTS (SELECT 1 FROM item_tags itj JOIN tags tj ON itj.tag_id = tj.id WHERE itj.item_id = i.id AND tj.name LIKE ?))"
        params.extend([st] * 3)

    query += " GROUP BY i.id ORDER BY i.name" # Group to handle GROUP_CONCAT

    cursor.execute(query, params)
    items = cursor.fetchall()
    conn.close()
    return items

def get_item_details(item_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    # Get item details
    cursor.execute("""
        SELECT id, box_id, name, description, quantity, image_path
        FROM items WHERE id = ?
    """, (item_id,))
    item = cursor.fetchone()

    # Get associated tag IDs
    tag_ids = []
    if item:
        cursor.execute("SELECT tag_id FROM item_tags WHERE item_id = ?", (item_id,))
        tag_ids = [row['tag_id'] for row in cursor.fetchall()]

    conn.close()
    return item, tag_ids

def add_item(box_id, name, description, quantity, tag_ids, image_file_storage: FileStorage = None):
    """
    Añade un nuevo ítem a la base de datos.

    Args:
        box_id: ID de la caja a la que pertenece.
        name: Nombre del ítem.
        description: Descripción del ítem.
        quantity: Cantidad del ítem.
        tag_ids: Lista de IDs de tags a asociar.
        image_file_storage: Objeto FileStorage de Flask/Werkzeug (opcional).
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    relative_image_path = None

    # === Inicio: Nueva lógica para manejar FileStorage ===
    if image_file_storage and image_file_storage.filename: # Verifica que se subió un archivo
        try:
            # Obtener extensión del nombre original (el nombre en sí no es seguro)
            _, ext = os.path.splitext(image_file_storage.filename)
            # Crear un nombre único y seguro para guardar
            unique_filename = f"item_{datetime.now().strftime('%Y%m%d%H%M%S%f')}{ext.lower()}"
            destination_path = os.path.join(IMAGES_DIR, unique_filename)

            # Guardar el archivo directamente usando el método save() de FileStorage
            image_file_storage.save(destination_path)
            print(f"Image saved to: {destination_path}")

            relative_image_path = unique_filename # Guardamos el nombre relativo en la BD
        except Exception as e:
            print(f"Error saving uploaded image: {e}")
            relative_image_path = None # No guardar ruta si hubo error
    # === Fin: Nueva lógica ===


    cursor.execute("""
        INSERT INTO items (box_id, name, description, quantity, image_path, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (box_id, name, description, quantity, relative_image_path, now, now))
    item_id = cursor.lastrowid

    # Add tags
    if item_id and tag_ids:
        tag_data = [(item_id, tag_id) for tag_id in tag_ids]
        cursor.executemany("INSERT OR IGNORE INTO item_tags (item_id, tag_id) VALUES (?, ?)", tag_data)

    conn.commit()
    conn.close()
    return item_id

def update_item(item_id, name, description, quantity, remove_image, tag_ids, image_file_storage: FileStorage = None):
    """
    Actualiza un ítem existente.

    Args:
        item_id: ID del ítem a actualizar.
        name: Nuevo nombre.
        description: Nueva descripción.
        quantity: Nueva cantidad.
        remove_image: Booleano indicando si eliminar la imagen actual.
        tag_ids: Nueva lista de IDs de tags.
        image_file_storage: Nuevo objeto FileStorage de Flask/Werkzeug (opcional).
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now().isoformat()

    # Obtener ruta actual para posible borrado
    cursor.execute("SELECT image_path FROM items WHERE id = ?", (item_id,))
    current_image_path_row = cursor.fetchone()
    current_relative_path = current_image_path_row['image_path'] if current_image_path_row else None
    new_relative_path = current_relative_path # Asumir sin cambios inicialmente

    image_path_to_update = None # Centinela para saber si actualizar la ruta en BD

    # 1. Manejar eliminación
    if remove_image and current_relative_path:
        old_full_path = os.path.join(IMAGES_DIR, current_relative_path)
        if os.path.exists(old_full_path):
            try:
                os.remove(old_full_path)
                print(f"Removed old image: {old_full_path}")
            except OSError as e:
                print(f"Error removing old image {old_full_path}: {e}")
        new_relative_path = None
        image_path_to_update = new_relative_path # Marcar para actualizar DB a NULL

    # 2. Manejar nueva imagen subida (SOLO si no se pidió eliminar)
    # === Inicio: Nueva lógica para manejar FileStorage ===
    elif not remove_image and image_file_storage and image_file_storage.filename:
        try:
            # Borrar la imagen anterior si existe
            if current_relative_path:
                old_full_path = os.path.join(IMAGES_DIR, current_relative_path)
                if os.path.exists(old_full_path):
                    try:
                        os.remove(old_full_path)
                        print(f"Removed old image before update: {old_full_path}")
                    except OSError as e:
                        print(f"Error removing old image before update {old_full_path}: {e}")

            # Guardar la nueva imagen
            _, ext = os.path.splitext(image_file_storage.filename)
            unique_filename = f"item_{datetime.now().strftime('%Y%m%d%H%M%S%f')}{ext.lower()}"
            destination_path = os.path.join(IMAGES_DIR, unique_filename)

            image_file_storage.save(destination_path)
            print(f"New image saved to: {destination_path}")

            new_relative_path = unique_filename
            image_path_to_update = new_relative_path # Marcar para actualizar DB

        except Exception as e:
            print(f"Error saving uploaded image during update: {e}")
            # Decisión: ¿Qué hacer si falla el guardado? ¿Mantener la vieja? ¿Poner a NULL?
            # Por ahora, no cambiamos new_relative_path si falla, manteniendo la ruta antigua en la BD.
            pass
    # === Fin: Nueva lógica ===


    # Update item details
    if image_path_to_update is not None: # Only update image_path if explicitly changed
        cursor.execute("""
            UPDATE items
            SET name = ?, description = ?, quantity = ?, image_path = ?, updated_at = ?
            WHERE id = ?
        """, (name, description, quantity, image_path_to_update, now, item_id))
    else:
        cursor.execute("""
            UPDATE items
            SET name = ?, description = ?, quantity = ?, updated_at = ?
            WHERE id = ?
        """, (name, description, quantity, now, item_id))


    # Update tags: Remove existing, add selected
    cursor.execute("DELETE FROM item_tags WHERE item_id = ?", (item_id,))
    if tag_ids:
        tag_data = [(item_id, tag_id) for tag_id in tag_ids]
        cursor.executemany("INSERT OR IGNORE INTO item_tags (item_id, tag_id) VALUES (?, ?)", tag_data)

    conn.commit()
    conn.close()

def delete_item(item_id):
    conn = get_db_connection()
    cursor = conn.cursor()

    # Get image path to delete the file
    cursor.execute("SELECT image_path FROM items WHERE id = ?", (item_id,))
    image_row = cursor.fetchone()
    relative_image_path = image_row['image_path'] if image_row else None

    # Delete item from DB (item_tags will cascade delete)
    cursor.execute("DELETE FROM items WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()

    # Delete the image file *after* successful DB deletion
    if relative_image_path:
        full_image_path = os.path.join(IMAGES_DIR, relative_image_path)
        if os.path.exists(full_image_path):
            try:
                os.remove(full_image_path)
            except OSError as e:
                print(f"Error deleting image file {full_image_path}: {e}")

# --- Tag Functions ---
def get_tags():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM tags ORDER BY name")
    tags = cursor.fetchall()
    conn.close()
    return tags

def add_tag(name):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO tags (name) VALUES (?)", (name,))
        conn.commit()
        return cursor.lastrowid
    except sqlite3.IntegrityError:
        return None # Tag already exists
    finally:
        conn.close()

def update_tag(tag_id, name):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE tags SET name = ? WHERE id = ?", (name, tag_id))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False # New name conflicts with another existing tag
    finally:
        conn.close()

def delete_tag(tag_id):
    # Note: Deleting a tag automatically removes associations from item_tags due to CASCADE
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
    conn.commit()
    conn.close()


# --- Search Function ---
def search_all(search_term):
    """Searches across items, boxes, locations, tags."""
    conn = get_db_connection()
    cursor = conn.cursor()
    st = f"%{search_term}%"
    # Search primarily for items, joining box and location info
    query = """
        SELECT
            i.id as item_id, i.name as item_name, i.description as item_description, i.quantity,
            b.id as box_id, b.name as box_name, b.location_text as box_location_text,
            l.name as location_name,
            GROUP_CONCAT(t.name) as tags
        FROM items i
        JOIN boxes b ON i.box_id = b.id
        LEFT JOIN locations l ON b.location_id = l.id
        LEFT JOIN item_tags it ON i.id = it.item_id
        LEFT JOIN tags t ON it.tag_id = t.id
        WHERE
            i.name LIKE :term OR
            i.description LIKE :term OR
            b.name LIKE :term OR
            b.description LIKE :term OR
            b.location_text LIKE :term OR
            l.name LIKE :term OR
            t.name LIKE :term
        GROUP BY i.id -- Group by item to avoid duplicate rows due to tags/locations
        ORDER BY b.name, i.name;
    """
    cursor.execute(query, {'term': st})
    results = cursor.fetchall()
    conn.close()
    return results

# --- Data Export/Import ---
import csv

def export_to_csv(filepath):
    """Exports inventory data to a CSV file."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Combine data into one structure for export
        cursor.execute("""
            SELECT
                i.id as item_id, i.name as item_name, i.description as item_description,
                i.quantity, i.image_path, i.created_at as item_created, i.updated_at as item_updated,
                b.id as box_id, b.name as box_name, b.description as box_description,
                b.location_text as box_location_free, b.created_at as box_created, b.updated_at as box_updated,
                loc.name as location_predefined,
                GROUP_CONCAT(t.name) as tags
            FROM items i
            JOIN boxes b ON i.box_id = b.id
            LEFT JOIN locations loc ON b.location_id = loc.id
            LEFT JOIN item_tags it ON i.id = it.item_id
            LEFT JOIN tags t ON it.tag_id = t.id
            GROUP BY i.id
            ORDER BY b.id, i.id;
        """)
        rows = cursor.fetchall()
        conn.close()

        if not rows:
            print("No data to export.")
            return False, "No data available to export."

        headers = list(rows[0].keys())

        with open(filepath, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=headers)
            writer.writeheader()
            for row in rows:
                writer.writerow(dict(row)) # Convert sqlite3.Row to dict

        return True, f"Data successfully exported to {filepath}"

    except Exception as e:
        print(f"Error exporting to CSV: {e}")
        return False, f"Error exporting data: {e}"

def import_from_csv(filepath):
    """Imports inventory data from a CSV file. WARNING: This is complex and needs careful handling of IDs, locations, tags, and images."""
    # !!! --- THIS IS A SIMPLISTIC PLACEHOLDER --- !!!
    # A robust CSV import requires significant logic:
    # 1. Read CSV rows.
    # 2. For each row:
    #    - Handle Locations: Find existing by name or create new?
    #    - Handle Boxes: Find existing by name/location or create new? Use exported box_id? (Risky if DB changed). Need a mapping from CSV box ID/name to new DB box ID.
    #    - Handle Items: Similar logic as boxes. Need mapping from CSV item ID to new DB item ID.
    #    - Handle Tags: Find existing by name or create new? Associate with the *new* item ID.
    #    - Handle Images: The exported `image_path` refers to the *old* structure. Import needs a way to locate these original images or assumes they are not imported via CSV.
    #    - Handle potential duplicates and conflicts.
    #    - Handle date formats.
    #
    # Due to this complexity, a simple CSV import isn't provided here.
    # It's often better to use CSV export mainly for backup/external viewing.
    # A true import might require a more structured format (like JSON) or significant user interaction.
    # For now, we just print a warning.
    print("WARNING: CSV Import is complex and not fully implemented in this version.")
    print("Export is primarily for backup and external viewing.")
    return False, "CSV Import feature is not fully implemented due to complexity."
    # If you were to implement, you'd use the 'csv' module to read
    # and then call the add_location, add_box, add_item, add_tag functions carefully.

def get_items_in_box(box_id):
    """Devuelve los ítems de una caja por su id (solo id y nombre)."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM items WHERE box_id = ? ORDER BY name", (box_id,))
    items = cursor.fetchall()
    conn.close()
    return items

def get_tags_by_ids(tag_ids):
    if not tag_ids:
        return []
    conn = get_db_connection()
    cursor = conn.cursor()
    q_marks = ','.join(['?'] * len(tag_ids))
    cursor.execute(f"SELECT id, name FROM tags WHERE id IN ({q_marks}) ORDER BY name", tag_ids)
    tags = cursor.fetchall()
    conn.close()
    return tags

# Initialize the database when the module is loaded
if __name__ != "__main__": # Only initialize if imported, not run directly
    initialize_database()