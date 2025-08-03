import sqlite3
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, g, send_from_directory
import os
from werkzeug.utils import secure_filename
from .database import get_db, init_db, close_db, query_db

app = Flask(__name__)
app.config['SECRET_KEY'] = 'tu_clave_secreta_aqui' # ¡Cambia esto por una clave secreta real en producción!
app.config['DEBUG'] = True # Activado para depuración. ¡Desactívalo en producción!

# Calcular UPLOAD_FOLDER relativo a la raíz del proyecto
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app.config['UPLOAD_FOLDER'] = os.path.join(project_root, 'data', 'images')

# Asegurarse de que la carpeta de subida de imágenes exista
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Asegurarse de que la base de datos se inicialice cuando la app arranca
with app.app_context():
    init_db() # Esto ahora manejará las migraciones internamente

# Registrar la función close_db para que se ejecute al finalizar cada solicitud
@app.teardown_appcontext
def teardown_db(exception):
    close_db()

# Rutas de la aplicación
@app.route('/')
def index():
    search_query = request.args.get('search', '')
    selected_location = request.args.get('location', '')
    current_view = request.args.get('view', 'grid') # Default view is 'grid'

    query = """
        SELECT b.id, b.name, b.description, b.image_path,
               COALESCE(l.name, b.location_text) AS location_name
        FROM boxes b
        LEFT JOIN locations l ON b.location_id = l.id
        WHERE 1=1
    """
    params = []

    if search_query:
        query += " AND (b.name LIKE ? OR b.description LIKE ? OR COALESCE(l.name, b.location_text) LIKE ? OR b.id IN (SELECT box_id FROM items WHERE name LIKE ? OR description LIKE ?))"
        params.extend([f'%{search_query}%', f'%{search_query}%', f'%{search_query}%', f'%{search_query}%', f'%{search_query}%'])

    if selected_location:
        # Si se selecciona una ubicación, filtrar solo por su ID
        query += " AND b.location_id = ?"
        params.append(selected_location)

    query += " ORDER BY b.name" # Añadir ordenación por nombre

    boxes = query_db(query, params)
    locations = query_db('SELECT * FROM locations ORDER BY name')
    
    return render_template('index.html', boxes=boxes, locations=locations, 
                           selected_location=int(selected_location) if selected_location.isdigit() else '', 
                           search_query=search_query, current_view=current_view)

@app.route('/add_box', methods=('GET', 'POST'))
def add_box():
    locations = query_db('SELECT * FROM locations ORDER BY name')
    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        location_id = request.form['location_id']
        location_text = request.form['location_text'].strip() if location_id == 'other' else None
        image_file = request.files.get('image') # Obtener el archivo de imagen
        filename = None

        if not name:
            flash('El nombre de la caja es requerido.', 'error')
        else:
            try:
                final_location_id = None
                final_location_text = None

                if location_id == 'other' and location_text:
                    # Buscar si la ubicación personalizada ya existe
                    existing_location = query_db('SELECT id FROM locations WHERE name = ?', (location_text,), one=True)
                    if existing_location:
                        final_location_id = existing_location['id']
                    else:
                        # Si no existe, insertarla como nueva ubicación
                        cursor = get_db().cursor()
                        cursor.execute('INSERT INTO locations (name) VALUES (?)', (location_text,))
                        final_location_id = cursor.lastrowid
                        get_db().commit() # Commit inmediato para la nueva ubicación
                        flash(f'Nueva ubicación "{location_text}" añadida.', 'info')
                elif location_id and location_id != 'other':
                    final_location_id = location_id
                else:
                    final_location_text = location_text # Si 'other' pero sin texto, o si no se selecciona nada

                # Manejar la subida de la imagen
                if image_file and image_file.filename:
                    filename = secure_filename(image_file.filename)
                    image_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                    image_file.save(image_path)

                query_db('INSERT INTO boxes (name, description, location_id, location_text, image_path) VALUES (?, ?, ?, ?, ?)',
                         (name, description, final_location_id, final_location_text, filename))
                get_db().commit()
                flash('Caja añadida exitosamente!', 'success')
                return redirect(url_for('index'))
            except sqlite3.IntegrityError as e:
                print(f"DEBUG: SQLite Integrity Error adding box: {e}") # Añadido para depuración
                flash('Error: Ya existe una caja con ese nombre.', 'error')
            except Exception as e:
                flash(f'Error al añadir caja: {e}', 'error')

    return render_template('box_form.html', locations=locations)

@app.route('/edit_box/<int:box_id>', methods=('GET', 'POST'))
def edit_box(box_id):
    box = query_db('SELECT * FROM boxes WHERE id = ?', (box_id,), one=True)
    if not box:
        flash('Caja no encontrada.', 'error')
        return redirect(url_for('index'))

    locations = query_db('SELECT * FROM locations ORDER BY name')

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        location_id = request.form['location_id']
        location_text = request.form['location_text'].strip() if location_id == 'other' else None
        remove_image = 'remove_image' in request.form # Verificar si se marcó la casilla de eliminar imagen
        image_file = request.files.get('image') # Obtener el nuevo archivo de imagen
        
        current_image_path = box['image_path'] # Ruta de la imagen actual en la DB
        new_image_filename = None

        if not name:
            flash('El nombre de la caja es requerido.', 'error')
        else:
            try:
                final_location_id = None
                final_location_text = None

                if location_id == 'other' and location_text:
                    existing_location = query_db('SELECT id FROM locations WHERE name = ?', (location_text,), one=True)
                    if existing_location:
                        final_location_id = existing_location['id']
                    else:
                        cursor = get_db().cursor()
                        cursor.execute('INSERT INTO locations (name) VALUES (?)', (location_text,))
                        final_location_id = cursor.lastrowid
                        get_db().commit()
                        flash(f'Nueva ubicación "{location_text}" añadida.', 'info')
                elif location_id and location_id != 'other':
                    final_location_id = location_id
                else:
                    final_location_text = location_text

                # Lógica para manejar la imagen
                if remove_image and current_image_path:
                    # Eliminar la imagen actual si se marcó la casilla
                    old_image_full_path = os.path.join(app.config['UPLOAD_FOLDER'], current_image_path)
                    if os.path.exists(old_image_full_path):
                        os.remove(old_image_full_path)
                    current_image_path = None # Resetear la ruta en la DB

                if image_file and image_file.filename:
                    # Si se sube una nueva imagen, eliminar la anterior (si existe)
                    if current_image_path: # Si aún hay una imagen (no se eliminó antes)
                        old_image_full_path = os.path.join(app.config['UPLOAD_FOLDER'], current_image_path)
                        if os.path.exists(old_image_full_path):
                            os.remove(old_image_full_path)
                    
                    new_image_filename = secure_filename(image_file.filename)
                    image_full_path = os.path.join(app.config['UPLOAD_FOLDER'], new_image_filename)
                    image_file.save(image_full_path)
                    current_image_path = new_image_filename # Actualizar la ruta en la DB

                query_db('UPDATE boxes SET name = ?, description = ?, location_id = ?, location_text = ?, image_path = ? WHERE id = ?',
                         (name, description, final_location_id, final_location_text, current_image_path, box_id))
                get_db().commit()
                flash('Caja actualizada exitosamente!', 'success')
                return redirect(url_for('index'))
            except sqlite3.IntegrityError:
                flash('Error: Ya existe una caja con ese nombre.', 'error')
            except Exception as e:
                flash(f'Error al actualizar caja: {e}', 'error')

    # Si la caja tiene location_text, asegúrate de que 'other' esté seleccionado en el formulario
    if box['location_text'] and not box['location_id']:
        box = dict(box) # Convertir a dict para poder modificar
        box['location_id'] = 'other'

    return render_template('box_form.html', box=box, box_id=box_id, locations=locations)

@app.route('/delete_box/<int:box_id>', methods=('POST',))
def delete_box(box_id):
    box = query_db('SELECT * FROM boxes WHERE id = ?', (box_id,), one=True)
    if not box:
        flash('Caja no encontrada.', 'error')
    else:
        try:
            # Eliminar imagen de la caja si existe
            if box['image_path']:
                box_image_path = os.path.join(app.config['UPLOAD_FOLDER'], box['image_path'])
                if os.path.exists(box_image_path):
                    os.remove(box_image_path)

            # Eliminar imágenes de los ítems de esta caja
            items_in_box = query_db('SELECT image_path FROM items WHERE box_id = ? AND image_path IS NOT NULL', (box_id,))
            for item in items_in_box:
                if item['image_path']:
                    image_path = os.path.join(app.config['UPLOAD_FOLDER'], item['image_path'])
                    if os.path.exists(image_path):
                        os.remove(image_path)
            
            query_db('DELETE FROM boxes WHERE id = ?', (box_id,))
            get_db().commit()
            flash(f'Caja "{box["name"]}" y sus ítems eliminados exitosamente!', 'success')
        except Exception as e:
            flash(f'Error al eliminar caja: {e}', 'error')
    return redirect(url_for('index'))

@app.route('/box/<int:box_id>')
def box_detail(box_id):
    box = query_db('SELECT b.id, b.name, b.description, b.image_path, COALESCE(l.name, b.location_text) AS location_name FROM boxes b LEFT JOIN locations l ON b.location_id = l.id WHERE b.id = ?', (box_id,), one=True)
    if not box:
        flash('Caja no encontrada.', 'error')
        return redirect(url_for('index'))
    
    items = query_db('SELECT * FROM items WHERE box_id = ? ORDER BY name', (box_id,))
    current_view = request.args.get('view', 'grid') # Default view is 'grid'
    return render_template('box_detail.html', box=box, items=items, current_view=current_view)

@app.route('/add_item/<int:box_id>', methods=('GET', 'POST'))
def add_item(box_id):
    box = query_db('SELECT * FROM boxes WHERE id = ?', (box_id,), one=True)
    if not box:
        flash('Caja no encontrada.', 'error')
        return redirect(url_for('index'))

    tags = query_db('SELECT * FROM tags ORDER BY name')
    selected_tag_ids = []

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        quantity = request.form['quantity']
        selected_tags = request.form.getlist('tag_ids')
        image_file = request.files.get('image')
        filename = None
        force_add = request.form.get('force_add') == 'true'

        if not name:
            # Si es una solicitud AJAX, devolver JSON
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'error': 'El nombre del ítem es requerido.'}), 400
            flash('El nombre del ítem es requerido.', 'error')
        elif not quantity.isdigit() or int(quantity) < 1:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'error': 'La cantidad debe ser un número entero positivo.'}), 400
            flash('La cantidad debe ser un número entero positivo.', 'error')
        else:
            # 1. Verificar si el ítem ya existe en cualquier caja
            existing_item = query_db("""
                SELECT i.id, i.name, b.name AS box_name
                FROM items i
                JOIN boxes b ON i.box_id = b.id
                WHERE i.name = ?
            """, (name,), one=True)

            if existing_item and not force_add:
                # Si el ítem existe y no se ha forzado la adición, devolver JSON para el modal
                return jsonify({
                    'duplicate_found': True,
                    'item_name': name,
                    'existing_box_name': existing_item['box_name']
                })
            
            try:
                if image_file and image_file.filename:
                    filename = secure_filename(image_file.filename)
                    image_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                    image_file.save(image_path)
                
                cursor = get_db().cursor()
                cursor.execute('INSERT INTO items (box_id, name, description, quantity, image_path) VALUES (?, ?, ?, ?, ?)',
                               (box_id, name, description, int(quantity), filename))
                item_id = cursor.lastrowid

                for tag_id in selected_tags:
                    # CORRECCIÓN: Convertir tag_id a entero
                    cursor.execute('INSERT INTO item_tags (item_id, tag_id) VALUES (?, ?)', (item_id, int(tag_id)))
                
                get_db().commit()
                flash('Ítem añadido exitosamente!', 'success')
                # Si es una solicitud AJAX, devolver JSON de éxito
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify({'success': True, 'redirect_url': url_for('box_detail', box_id=box_id)})
                return redirect(url_for('box_detail', box_id=box_id))
            except sqlite3.IntegrityError as e:
                error_message = f'Error de base de datos: {e}. Asegúrate de que el nombre del ítem sea único si es una restricción.'
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify({'error': error_message}), 500
                flash(error_message, 'error')
            except Exception as e:
                error_message = f'Error al añadir ítem: {e}'
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify({'error': error_message}), 500
                flash(error_message, 'error')

    return render_template('item_form.html', box=box, tags=tags, selected_tag_ids=selected_tag_ids)

@app.route('/edit_item/<int:item_id>', methods=('GET', 'POST'))
def edit_item(item_id):
    item = query_db('SELECT * FROM items WHERE id = ?', (item_id,), one=True)
    if not item:
        flash('Ítem no encontrado.', 'error')
        return redirect(url_for('index'))

    # CORRECCIÓN: Asegurarse de que (item['box_id'],) sea una tupla de un solo elemento
    box = query_db('SELECT * FROM boxes WHERE id = ?', (item['box_id'],), one=True)
    if not box:
        flash('Caja asociada al ítem no encontrada.', 'error')
        return redirect(url_for('index'))

    tags = query_db('SELECT * FROM tags ORDER BY name')
    selected_tag_ids = [row['tag_id'] for row in query_db('SELECT tag_id FROM item_tags WHERE item_id = ?', (item_id,))]

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        quantity = request.form['quantity']
        new_selected_tags = request.form.getlist('tag_ids')
        remove_image = 'remove_image' in request.form
        image_file = request.files.get('image')
        
        current_image_path = item['image_path']
        new_image_filename = None

        if not name:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'error': 'El nombre del ítem es requerido.'}), 400
            flash('El nombre del ítem es requerido.', 'error')
        elif not quantity.isdigit() or int(quantity) < 1:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'error': 'La cantidad debe ser un número entero positivo.'}), 400
            flash('La cantidad debe ser un número entero positivo.', 'error')
        else:
            try:
                if remove_image and current_image_path:
                    old_image_full_path = os.path.join(app.config['UPLOAD_FOLDER'], current_image_path)
                    if os.path.exists(old_image_full_path):
                        os.remove(old_image_full_path)
                    current_image_path = None

                if image_file and image_file.filename:
                    if current_image_path:
                        old_image_full_path = os.path.join(app.config['UPLOAD_FOLDER'], current_image_path)
                        if os.path.exists(old_image_full_path):
                            os.remove(old_image_full_path)
                    
                    new_image_filename = secure_filename(image_file.filename)
                    image_full_path = os.path.join(app.config['UPLOAD_FOLDER'], new_image_filename)
                    image_file.save(image_full_path)
                    current_image_path = new_image_filename

                cursor = get_db().cursor()
                cursor.execute('UPDATE items SET name = ?, description = ?, quantity = ?, image_path = ? WHERE id = ?',
                               (name, description, int(quantity), current_image_path, item_id))

                cursor.execute('DELETE FROM item_tags WHERE item_id = ?', (item_id,))
                for tag_id in new_selected_tags:
                    # CORRECCIÓN: Convertir tag_id a entero
                    cursor.execute('INSERT INTO item_tags (item_id, tag_id) VALUES (?, ?)', (item_id, int(tag_id)))
                
                get_db().commit()
                flash('Ítem actualizado exitosamente!', 'success')
                # AÑADIDO: Si es una solicitud AJAX, devolver JSON de éxito
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify({'success': True, 'redirect_url': url_for('box_detail', box_id=item['box_id'])})
                return redirect(url_for('box_detail', box_id=item['box_id']))
            except sqlite3.IntegrityError as e:
                print(f"DEBUG: SQLite Integrity Error updating item: {e}")
                error_message = f'Error de base de datos: {e}. Asegúrate de que el nombre del ítem sea único si es una restricción.'
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify({'error': error_message}), 500
                flash(error_message, 'error')
            except Exception as e:
                print(f"DEBUG: General Error updating item: {e}")
                error_message = f'Error al actualizar ítem: {e}'
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify({'error': error_message}), 500
                flash(error_message, 'error')

    return render_template('item_form.html', item=item, item_id=item_id, box=box, tags=tags, selected_tag_ids=selected_tag_ids)

@app.route('/delete_item/<int:item_id>', methods=('POST',))
def delete_item(item_id):
    item = query_db('SELECT * FROM items WHERE id = ?', (item_id,), one=True)
    if not item:
        flash('Ítem no encontrado.', 'error')
    else:
        try:
            if item['image_path']:
                image_path = os.path.join(app.config['UPLOAD_FOLDER'], item['image_path'])
                if os.path.exists(image_path):
                    os.remove(image_path)

            query_db('DELETE FROM items WHERE id = ?', (item_id,))
            get_db().commit()
            flash(f'Ítem "{item["name"]}" eliminado exitosamente!', 'success')
        except Exception as e:
            flash(f'Error al eliminar ítem: {e}', 'error')
    return redirect(url_for('box_detail', box_id=item['box_id']))

@app.route('/manage_locations', methods=('GET', 'POST'))
def manage_locations():
    if request.method == 'POST':
        if 'delete' in request.args:
            loc_id = request.args['delete']
            try:
                query_db('DELETE FROM locations WHERE id = ?', (loc_id,))
                get_db().commit()
                flash('Ubicación eliminada.', 'success')
            except sqlite3.IntegrityError:
                flash('No se puede eliminar la ubicación porque está siendo usada por una caja.', 'error')
            except Exception as e:
                flash(f'Error al eliminar ubicación: {e}', 'error')
        elif 'edit' in request.args:
            loc_id = request.args['edit']
            new_name = request.form['new_name']
            if not new_name:
                flash('El nombre de la ubicación no puede estar vacío.', 'error')
            else:
                try:
                    query_db('UPDATE locations SET name = ? WHERE id = ?', (new_name, loc_id))
                    get_db().commit()
                    flash('Ubicación actualizada.', 'success')
                except sqlite3.IntegrityError:
                    flash('Error: Ya existe una ubicación con ese nombre.', 'error')
                except Exception as e:
                    flash(f'Error al actualizar ubicación: {e}', 'error')
        else: # Añadir nueva ubicación
            name = request.form['name']
            if not name:
                flash('El nombre de la ubicación es requerido.', 'error')
            else:
                try:
                    query_db('INSERT INTO locations (name) VALUES (?)', (name,))
                    get_db().commit()
                    flash('Ubicación añadida.', 'success')
                except sqlite3.IntegrityError:
                    flash('Error: Ya existe una ubicación con ese nombre.', 'error')
                except Exception as e:
                    flash(f'Error al añadir ubicación: {e}', 'error')
    
    locations = query_db('SELECT * FROM locations ORDER BY name')
    return render_template('manage_list.html', items=locations, item_type='Ubicación')

@app.route('/manage_tags', methods=('GET', 'POST'))
def manage_tags():
    if request.method == 'POST':
        if 'delete' in request.args:
            tag_id = request.args['delete']
            try:
                query_db('DELETE FROM tags WHERE id = ?', (tag_id,))
                get_db().commit()
                flash('Etiqueta eliminada.', 'success')
            except sqlite3.IntegrityError:
                flash('No se puede eliminar la etiqueta porque está siendo usada por un ítem.', 'error')
            except Exception as e:
                flash(f'Error al eliminar etiqueta: {e}', 'error')
        elif 'edit' in request.args:
            tag_id = request.args['edit']
            new_name = request.form['new_name']
            if not new_name:
                flash('El nombre de la etiqueta no puede estar vacío.', 'error')
            else:
                try:
                    query_db('UPDATE tags SET name = ? WHERE id = ?', (new_name, tag_id))
                    get_db().commit()
                    flash('Etiqueta actualizada.', 'success')
                except sqlite3.IntegrityError:
                    flash('Error: Ya existe una etiqueta con ese nombre.', 'error')
                except Exception as e:
                    flash(f'Error al actualizar etiqueta: {e}', 'error')
        else: # Añadir nueva etiqueta
            name = request.form['name']
            if not name:
                flash('El nombre de la etiqueta es requerido.', 'error')
            else:
                try:
                    query_db('INSERT INTO tags (name) VALUES (?)', (name,))
                    get_db().commit()
                    flash('Etiqueta añadida.', 'success')
                except sqlite3.IntegrityError:
                    flash('Error: Ya existe una etiqueta con ese nombre.', 'error')
                except Exception as e:
                    flash(f'Error al añadir etiqueta: {e}', 'error')
    
    tags = query_db('SELECT * FROM tags ORDER BY name')
    return render_template('manage_list.html', items=tags, item_type='Etiqueta')

# API Endpoint para añadir una nueva etiqueta desde el formulario de ítem
@app.route('/api/add_tag', methods=['POST'])
def api_add_tag():
    # Verificar si la solicitud es AJAX
    if request.headers.get('X-Requested-With') != 'XMLHttpRequest':
        return jsonify({'error': 'Solicitud no válida.'}), 400

    data = request.get_json()
    name = data.get('name', '').strip()

    if not name:
        return jsonify({'error': 'El nombre de la etiqueta es requerido.'}), 400

    try:
        cursor = get_db().cursor()
        cursor.execute('INSERT INTO tags (name) VALUES (?)', (name,))
        new_tag_id = cursor.lastrowid
        get_db().commit()
        return jsonify({'success': True, 'id': new_tag_id, 'name': name})
    except sqlite3.IntegrityError:
        return jsonify({'error': 'Ya existe una etiqueta con ese nombre.'}), 409 # 409 Conflict
    except Exception as e:
        return jsonify({'error': f'Error interno del servidor: {e}'}), 500


# NUEVA RUTA: Listar todos los ítems
@app.route('/all_items')
def all_items():
    search_query = request.args.get('search', '')
    selected_location = request.args.get('location', '')
    selected_tag = request.args.get('tag', '')
    current_view = request.args.get('view', 'grid') # Default view is 'grid'

    query = """
        SELECT i.id, i.name, i.description, i.quantity, i.image_path, i.box_id,
               b.name AS box_name, COALESCE(l.name, b.location_text) AS location_name,
               l.id AS location_id_from_db -- Obtener el ID de la ubicación para el filtro
        FROM items i
        JOIN boxes b ON i.box_id = b.id
        LEFT JOIN locations l ON b.location_id = l.id
        WHERE 1=1
    """
    params = []

    if search_query:
        query += " AND (i.name LIKE ? OR i.description LIKE ? OR b.name LIKE ? OR COALESCE(l.name, b.location_text) LIKE ? OR i.id IN (SELECT item_id FROM item_tags WHERE tag_id IN (SELECT id FROM tags WHERE name LIKE ?)))"
        params.extend([f'%{search_query}%', f'%{search_query}%', f'%{search_query}%', f'%{search_query}%', f'%{search_query}%'])

    if selected_location and selected_location.isdigit(): # Asegurarse de que sea un dígito antes de usar como ID
        query += " AND b.location_id = ?" # Simplificado para usar solo el ID de la ubicación
        params.append(selected_location)
    
    if selected_tag and selected_tag.isdigit(): # Asegurarse de que sea un dígito antes de usar como ID
        query += " AND i.id IN (SELECT item_id FROM item_tags WHERE tag_id = ?)"
        params.append(selected_tag)

    query += " ORDER BY i.name"

    raw_items = query_db(query, params)
    items = []
    for item_row in raw_items:
        item = dict(item_row) # Convertir sqlite3.Row a un diccionario mutable
        item_tags = query_db('SELECT t.name FROM tags t JOIN item_tags it ON t.id = it.tag_id WHERE it.item_id = ?', (item['id'],))
        item['tags_list'] = [t['name'] for t in item_tags]
        items.append(item)

    locations = query_db('SELECT * FROM locations ORDER BY name')
    tags = query_db('SELECT * FROM tags ORDER BY name')

    return render_template('all_items.html', items=items, locations=locations, tags=tags,
                           selected_location=int(selected_location) if selected_location.isdigit() else '',
                           selected_tag=int(selected_tag) if selected_tag.isdigit() else '',
                           search_query=search_query, current_view=current_view)


@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# API Endpoints para el modal
@app.route('/api/box_summary/<int:box_id>')
def api_box_summary(box_id):
    box = query_db('SELECT b.id, b.name, b.description, b.image_path, COALESCE(l.name, b.location_text) AS location FROM boxes b LEFT JOIN locations l ON b.location_id = l.id WHERE b.id = ?', (box_id,), one=True)
    if not box:
        return jsonify({'error': 'Caja no encontrada'}), 404
    
    items = query_db('SELECT id, name FROM items WHERE box_id = ? ORDER BY name', (box_id,))
    return jsonify({'box': dict(box), 'items': [dict(item) for item in items]})

@app.route('/api/item_details/<int:item_id>')
def api_item_details(item_id):
    # Modificado para obtener location_id y los IDs de las etiquetas
    item = query_db('SELECT i.id, i.name, i.description, i.quantity, i.image_path, i.box_id, COALESCE(l.name, b.location_text) AS location_name, l.id AS location_id FROM items i JOIN boxes b ON i.box_id = b.id LEFT JOIN locations l ON b.location_id = l.id WHERE i.id = ?', (item_id,), one=True)
    if not item:
        return jsonify({'error': 'Ítem no encontrado'}), 404
    
    # Modificado para obtener ID y nombre de las etiquetas
    tags = query_db('SELECT t.id, t.name FROM tags t JOIN item_tags it ON t.id = it.tag_id WHERE it.item_id = ?', (item_id,))
    
    item_dict = dict(item)
    item_dict['tags'] = [dict(tag) for tag in tags] # Convertir a lista de diccionarios
    return jsonify(item_dict)