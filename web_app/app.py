from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_from_directory
import sqlite3
import os
from werkzeug.utils import secure_filename
from PIL import Image
import qrcode
import io

# Configuración de la aplicación
UPLOAD_FOLDER = 'data/images' # Ruta relativa a la raíz del proyecto
DATABASE = 'data/inventory.db' # Ruta relativa a la raíz del proyecto
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

app = Flask(__name__,
            static_folder='static', # Ruta relativa a web_app/
            template_folder='templates') # Ruta relativa a web_app/
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.secret_key = 'supersecretkey' # ¡Cambia esto por una clave segura en producción!

# Asegurarse de que la carpeta de subidas exista
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS boxes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            location_id INTEGER,
            location_text TEXT,
            FOREIGN KEY (location_id) REFERENCES locations(id)
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            box_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            description TEXT,
            quantity INTEGER DEFAULT 1,
            image_path TEXT,
            FOREIGN KEY (box_id) REFERENCES boxes(id) ON DELETE CASCADE
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS locations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS item_tags (
            item_id INTEGER NOT NULL,
            tag_id INTEGER NOT NULL,
            PRIMARY KEY (item_id, tag_id),
            FOREIGN KEY (item_id) REFERENCES items(id) ON DELETE CASCADE,
            FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
        )
    ''')
    conn.commit()
    conn.close()

# Inicializar la base de datos al iniciar la aplicación
with app.app_context():
    init_db()

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    conn = get_db_connection()
    search_query = request.args.get('search', '')
    selected_location_id = request.args.get('location', '')
    current_view = request.args.get('view', 'grid') # Default view is 'grid'

    query = "SELECT b.*, COALESCE(l.name, b.location_text) AS location_name FROM boxes b LEFT JOIN locations l ON b.location_id = l.id WHERE 1=1"
    params = []

    if search_query:
        query += " AND (b.name LIKE ? OR b.description LIKE ? OR COALESCE(l.name, b.location_text) LIKE ? OR b.id IN (SELECT box_id FROM items WHERE name LIKE ? OR description LIKE ?))"
        params.extend([f'%{search_query}%', f'%{search_query}%', f'%{search_query}%', f'%{search_query}%', f'%{search_query}%'])

    if selected_location_id:
        if selected_location_id == 'other': # This case might not be directly filterable by location_id
            query += " AND b.location_text IS NOT NULL AND b.location_id IS NULL"
        else:
            query += " AND b.location_id = ?"
            params.append(selected_location_id)

    boxes = conn.execute(query, params).fetchall()
    locations = conn.execute("SELECT * FROM locations").fetchall()
    conn.close()
    return render_template('index.html', boxes=boxes, locations=locations, selected_location=selected_location_id, search_query=search_query, current_view=current_view)

@app.route('/box/<int:box_id>')
def box_detail(box_id):
    conn = get_db_connection()
    box = conn.execute('SELECT b.*, COALESCE(l.name, b.location_text) AS location_name FROM boxes b LEFT JOIN locations l ON b.location_id = l.id WHERE b.id = ?', (box_id,)).fetchone()
    items = conn.execute('SELECT * FROM items WHERE box_id = ?', (box_id,)).fetchall()
    conn.close()
    if box is None:
        flash('Caja no encontrada.', 'error')
        return redirect(url_for('index'))
    
    current_view = request.args.get('view', 'grid') # Default view is 'grid'
    return render_template('box_detail.html', box=box, items=items, current_view=current_view)

@app.route('/add_box', methods=('GET', 'POST'))
def add_box():
    conn = get_db_connection()
    locations = conn.execute('SELECT * FROM locations').fetchall()
    conn.close()

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        location_id = request.form.get('location_id')
        location_text = request.form.get('location_text')

        if not name:
            flash('El nombre de la caja es requerido.', 'error')
        else:
            conn = get_db_connection()
            if location_id == 'other':
                if not location_text:
                    flash('Debes especificar la ubicación si seleccionas "Otra ubicación".', 'error')
                    conn.close()
                    return render_template('box_form.html', locations=locations)
                conn.execute('INSERT INTO boxes (name, description, location_text) VALUES (?, ?, ?)',
                             (name, description, location_text))
            else:
                conn.execute('INSERT INTO boxes (name, description, location_id) VALUES (?, ?, ?)',
                             (name, description, location_id if location_id else None))
            conn.commit()
            conn.close()
            flash('Caja añadida exitosamente!', 'success')
            return redirect(url_for('index'))
    return render_template('box_form.html', locations=locations)

@app.route('/edit_box/<int:box_id>', methods=('GET', 'POST'))
def edit_box(box_id):
    conn = get_db_connection()
    box = conn.execute('SELECT * FROM boxes WHERE id = ?', (box_id,)).fetchone()
    locations = conn.execute('SELECT * FROM locations').fetchall()
    conn.close()

    if box is None:
        flash('Caja no encontrada.', 'error')
        return redirect(url_for('index'))

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        location_id = request.form.get('location_id')
        location_text = request.form.get('location_text')

        if not name:
            flash('El nombre de la caja es requerido.', 'error')
        else:
            conn = get_db_connection()
            if location_id == 'other':
                if not location_text:
                    flash('Debes especificar la ubicación si seleccionas "Otra ubicación".', 'error')
                    conn.close()
                    return render_template('box_form.html', box=box, locations=locations, box_id=box_id)
                conn.execute('UPDATE boxes SET name = ?, description = ?, location_id = NULL, location_text = ? WHERE id = ?',
                             (name, description, location_text, box_id))
            else:
                conn.execute('UPDATE boxes SET name = ?, description = ?, location_id = ?, location_text = NULL WHERE id = ?',
                             (name, description, location_id if location_id else None, box_id))
            conn.commit()
            conn.close()
            flash('Caja actualizada exitosamente!', 'success')
            return redirect(url_for('box_detail', box_id=box_id))
    return render_template('box_form.html', box=box, locations=locations, box_id=box_id)

@app.route('/delete_box/<int:box_id>', methods=('POST',))
def delete_box(box_id):
    conn = get_db_connection()
    box = conn.execute('SELECT * FROM boxes WHERE id = ?', (box_id,)).fetchone()
    if box is None:
        flash('Caja no encontrada.', 'error')
        conn.close()
        return redirect(url_for('index'))

    # Eliminar imágenes de los ítems dentro de la caja
    items_to_delete = conn.execute('SELECT image_path FROM items WHERE box_id = ?', (box_id,)).fetchall()
    for item in items_to_delete:
        if item['image_path']:
            try:
                os.remove(os.path.join(app.config['UPLOAD_FOLDER'], item['image_path']))
            except OSError as e:
                print(f"Error al eliminar imagen: {e}") # Log the error, but don't stop deletion

    conn.execute('DELETE FROM boxes WHERE id = ?', (box_id,))
    conn.commit()
    conn.close()
    flash(f'Caja "{box["name"]}" y sus ítems eliminados exitosamente.', 'success')
    return redirect(url_for('index'))

@app.route('/add_item/<int:box_id>', methods=('GET', 'POST'))
def add_item(box_id):
    conn = get_db_connection()
    box = conn.execute('SELECT * FROM boxes WHERE id = ?', (box_id,)).fetchone()
    tags = conn.execute('SELECT * FROM tags').fetchall()
    conn.close()

    if box is None:
        flash('Caja no encontrada.', 'error')
        return redirect(url_for('index'))

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        quantity = request.form['quantity']
        selected_tag_ids = request.form.getlist('tag_ids')
        image_file = request.files.get('image')
        image_path = None

        if not name or not quantity:
            flash('El nombre y la cantidad del ítem son requeridos.', 'error')
        else:
            if image_file and allowed_file(image_file.filename):
                filename = secure_filename(image_file.filename)
                unique_filename = f"{os.urandom(8).hex()}_{filename}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
                
                # Guardar la imagen y redimensionar si es necesario
                img = Image.open(image_file.stream)
                img.thumbnail((800, 800)) # Redimensionar para no guardar imágenes enormes
                img.save(filepath)
                image_path = unique_filename
            
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('INSERT INTO items (box_id, name, description, quantity, image_path) VALUES (?, ?, ?, ?, ?)',
                           (box_id, name, description, quantity, image_path))
            item_id = cursor.lastrowid

            for tag_id in selected_tag_ids:
                cursor.execute('INSERT INTO item_tags (item_id, tag_id) VALUES (?, ?)', (item_id, tag_id))
            
            conn.commit()
            conn.close()
            flash('Ítem añadido exitosamente!', 'success')
            return redirect(url_for('box_detail', box_id=box_id))
    return render_template('item_form.html', box=box, tags=tags, selected_tag_ids=[])

@app.route('/edit_item/<int:item_id>', methods=('GET', 'POST'))
def edit_item(item_id):
    conn = get_db_connection()
    item = conn.execute('SELECT * FROM items WHERE id = ?', (item_id,)).fetchone()
    
    if item is None:
        flash('Ítem no encontrado.', 'error')
        conn.close()
        return redirect(url_for('index'))

    box = conn.execute('SELECT * FROM boxes WHERE id = ?', (item['box_id'],)).fetchone()
    tags = conn.execute('SELECT * FROM tags').fetchall()
    selected_tag_ids = [row['tag_id'] for row in conn.execute('SELECT tag_id FROM item_tags WHERE item_id = ?', (item_id,)).fetchall()]
    conn.close()

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        quantity = request.form['quantity']
        new_selected_tag_ids = request.form.getlist('tag_ids')
        remove_image = 'remove_image' in request.form
        image_file = request.files.get('image')
        
        image_path = item['image_path'] # Mantener la imagen existente por defecto

        if not name or not quantity:
            flash('El nombre y la cantidad del ítem son requeridos.', 'error')
        else:
            conn = get_db_connection()
            cursor = conn.cursor()

            # Manejo de eliminación de imagen
            if remove_image and image_path:
                try:
                    os.remove(os.path.join(app.config['UPLOAD_FOLDER'], image_path))
                    image_path = None
                except OSError as e:
                    print(f"Error al eliminar imagen: {e}")
                    flash('Error al eliminar la imagen anterior.', 'warning')
            
            # Manejo de nueva imagen
            if image_file and allowed_file(image_file.filename):
                # Si ya había una imagen y no se marcó para eliminar, eliminar la antigua antes de guardar la nueva
                if item['image_path'] and not remove_image:
                    try:
                        os.remove(os.path.join(app.config['UPLOAD_FOLDER'], item['image_path']))
                    except OSError as e:
                        print(f"Error al reemplazar imagen: {e}")
                        flash('Error al reemplazar la imagen anterior.', 'warning')

                filename = secure_filename(image_file.filename)
                unique_filename = f"{os.urandom(8).hex()}_{filename}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
                
                img = Image.open(image_file.stream)
                img.thumbnail((800, 800))
                img.save(filepath)
                image_path = unique_filename
            
            cursor.execute('UPDATE items SET name = ?, description = ?, quantity = ?, image_path = ? WHERE id = ?',
                           (name, description, quantity, image_path, item_id))
            
            # Actualizar tags
            cursor.execute('DELETE FROM item_tags WHERE item_id = ?', (item_id,))
            for tag_id in new_selected_tag_ids:
                cursor.execute('INSERT INTO item_tags (item_id, tag_id) VALUES (?, ?)', (item_id, tag_id))
            
            conn.commit()
            conn.close()
            flash('Ítem actualizado exitosamente!', 'success')
            return redirect(url_for('box_detail', box_id=item['box_id']))
    return render_template('item_form.html', item=item, box=box, tags=tags, selected_tag_ids=selected_tag_ids, item_id=item_id)

@app.route('/delete_item/<int:item_id>', methods=('POST',))
def delete_item(item_id):
    conn = get_db_connection()
    item = conn.execute('SELECT * FROM items WHERE id = ?', (item_id,)).fetchone()
    
    if item is None:
        flash('Ítem no encontrado.', 'error')
        conn.close()
        return redirect(url_for('index'))

    box_id = item['box_id']
    
    # Eliminar la imagen asociada si existe
    if item['image_path']:
        try:
            os.remove(os.path.join(app.config['UPLOAD_FOLDER'], item['image_path']))
        except OSError as e:
            print(f"Error al eliminar imagen: {e}") # Log the error, but don't stop deletion

    conn.execute('DELETE FROM items WHERE id = ?', (item_id,))
    conn.commit()
    conn.close()
    flash(f'Ítem "{item["name"]}" eliminado exitosamente.', 'success')
    return redirect(url_for('box_detail', box_id=box_id))

@app.route('/manage_locations', methods=('GET', 'POST'))
def manage_locations():
    conn = get_db_connection()
    if request.method == 'POST':
        if 'delete' in request.args:
            loc_id = request.args['delete']
            # Verificar si la ubicación está en uso
            boxes_using_location = conn.execute('SELECT COUNT(*) FROM boxes WHERE location_id = ?', (loc_id,)).fetchone()[0]
            if boxes_using_location > 0:
                flash('No se puede eliminar la ubicación porque está siendo utilizada por una o más cajas.', 'error')
            else:
                conn.execute('DELETE FROM locations WHERE id = ?', (loc_id,))
                conn.commit()
                flash('Ubicación eliminada exitosamente.', 'success')
        elif 'edit' in request.args:
            loc_id = request.args['edit']
            new_name = request.form['new_name']
            if not new_name:
                flash('El nombre de la ubicación no puede estar vacío.', 'error')
            else:
                try:
                    conn.execute('UPDATE locations SET name = ? WHERE id = ?', (new_name, loc_id))
                    conn.commit()
                    flash('Ubicación actualizada exitosamente.', 'success')
                except sqlite3.IntegrityError:
                    flash('Ya existe una ubicación con ese nombre.', 'error')
        else:
            name = request.form['name']
            if not name:
                flash('El nombre de la ubicación es requerido.', 'error')
            else:
                try:
                    conn.execute('INSERT INTO locations (name) VALUES (?)', (name,))
                    conn.commit()
                    flash('Ubicación añadida exitosamente.', 'success')
                except sqlite3.IntegrityError:
                    flash('Ya existe una ubicación con ese nombre.', 'error')
        return redirect(url_for('manage_locations'))
    
    locations = conn.execute('SELECT * FROM locations ORDER BY name').fetchall()
    conn.close()
    return render_template('manage_list.html', items=locations, item_type='Ubicación')

@app.route('/manage_tags', methods=('GET', 'POST'))
def manage_tags():
    conn = get_db_connection()
    if request.method == 'POST':
        if 'delete' in request.args:
            tag_id = request.args['delete']
            # Verificar si el tag está en uso
            items_using_tag = conn.execute('SELECT COUNT(*) FROM item_tags WHERE tag_id = ?', (tag_id,)).fetchone()[0]
            if items_using_tag > 0:
                flash('No se puede eliminar la etiqueta porque está siendo utilizada por uno o más ítems.', 'error')
            else:
                conn.execute('DELETE FROM tags WHERE id = ?', (tag_id,))
                conn.commit()
                flash('Etiqueta eliminada exitosamente.', 'success')
        elif 'edit' in request.args:
            tag_id = request.args['edit']
            new_name = request.form['new_name']
            if not new_name:
                flash('El nombre de la etiqueta no puede estar vacío.', 'error')
            else:
                try:
                    conn.execute('UPDATE tags SET name = ? WHERE id = ?', (new_name, tag_id))
                    conn.commit()
                    flash('Etiqueta actualizada exitosamente.', 'success')
                except sqlite3.IntegrityError:
                    flash('Ya existe una etiqueta con ese nombre.', 'error')
        else:
            name = request.form['name']
            if not name:
                flash('El nombre de la etiqueta es requerido.', 'error')
            else:
                try:
                    conn.execute('INSERT INTO tags (name) VALUES (?)', (name,))
                    conn.commit()
                    flash('Etiqueta añadida exitosamente.', 'success')
                except sqlite3.IntegrityError:
                    flash('Ya existe una etiqueta con ese nombre.', 'error')
        return redirect(url_for('manage_tags'))
    
    tags = conn.execute('SELECT * FROM tags ORDER BY name').fetchall()
    conn.close()
    return render_template('manage_list.html', items=tags, item_type='Etiqueta')

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(os.path.abspath(app.config['UPLOAD_FOLDER']), filename)

@app.route('/generate_qr/<int:box_id>')
def generate_qr(box_id):
    conn = get_db_connection()
    box = conn.execute('SELECT b.name, COALESCE(l.name, b.location_text) AS location_name FROM boxes b LEFT JOIN locations l ON b.location_id = l.id WHERE b.id = ?', (box_id,)).fetchone()
    conn.close()

    if box is None:
        flash('Caja no encontrada para generar QR.', 'error')
        return redirect(url_for('index'))

    qr_data = f"ID Caja: {box_id}\nNombre: {box['name']}\nUbicación: {box['location_name']}"
    
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(qr_data)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")
    
    # Guardar la imagen QR en un buffer para enviarla como respuesta
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)

    return send_from_directory(buffer, "qr_code.png", mimetype="image/png")

# API Endpoints para el modal
@app.route('/api/box_summary/<int:box_id>')
def api_box_summary(box_id):
    conn = get_db_connection()
    box = conn.execute('SELECT b.id, b.name, b.description, COALESCE(l.name, b.location_text) AS location_name FROM boxes b LEFT JOIN locations l ON b.location_id = l.id WHERE b.id = ?', (box_id,)).fetchone()
    if not box:
        conn.close()
        return jsonify({'error': 'Caja no encontrada'}), 404
    
    items = conn.execute('SELECT id, name FROM items WHERE box_id = ?', (box_id,)).fetchall()
    conn.close()
    
    return jsonify({
        'box': dict(box),
        'items': [dict(item) for item in items]
    })

@app.route('/api/item_details/<int:item_id>')
def api_item_details(item_id):
    conn = get_db_connection()
    item = conn.execute('SELECT i.*, b.location_text, l.name as location_name FROM items i JOIN boxes b ON i.box_id = b.id LEFT JOIN locations l ON b.location_id = l.id WHERE i.id = ?', (item_id,)).fetchone()
    if not item:
        conn.close()
        return jsonify({'error': 'Ítem no encontrado'}), 404
    
    tags = conn.execute('SELECT t.name FROM tags t JOIN item_tags it ON t.id = it.tag_id WHERE it.item_id = ?', (item_id,)).fetchall()
    conn.close()

    item_dict = dict(item)
    item_dict['tags'] = [tag['name'] for tag in tags]
    item_dict['image_path'] = item_dict['image_path'] if item_dict['image_path'] else None
    item_dict['location'] = item_dict['location_name'] if item_dict['location_name'] else item_dict['location_text']
    
    return jsonify(item_dict)

if __name__ == '__main__':
    app.run(debug=True)