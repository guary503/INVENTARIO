import os
import sqlite3 # Mantener para compatibilidad con secure_filename si es necesario, pero la DB será PG
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, g, session, abort
from werkzeug.utils import secure_filename
from functools import wraps
import psycopg2.extras # Necesario para DictCursor

from .database import get_db, close_db, query_db, init_app
from .supabase_client import supabase

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('FLASK_SECRET_KEY', 'tu_clave_secreta_muy_segura_aqui') # ¡Usa una variable de entorno!
app.config['DEBUG'] = True # Desactívalo en producción

# Configuración de la carpeta de subida de imágenes (local por ahora, se puede migrar a Supabase Storage)
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app.config['UPLOAD_FOLDER'] = os.path.join(project_root, 'data', 'images')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Inicializar la app con la configuración de la base de datos
init_app(app)

# Decorador para rutas protegidas
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Necesitas iniciar sesión para acceder a esta página.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Rutas de autenticación
@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('index'))

    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        try:
            response = supabase.auth.sign_in_with_password({"email": email, "password": password})
            session['user_id'] = response.user.id
            session['access_token'] = response.session.access_token
            flash('Inicio de sesión exitoso!', 'success')
            return redirect(url_for('index'))
        except Exception as e:
            flash(f'Error al iniciar sesión: {e}', 'error')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('index'))

    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        try:
            # Supabase automáticamente llama al trigger handle_new_user para crear el perfil
            response = supabase.auth.sign_up({"email": email, "password": password, "data": {"first_name": first_name, "last_name": last_name}})
            
            # Si la confirmación por email está activada en Supabase, el usuario no estará autenticado inmediatamente
            if response.user and response.user.confirmed_at:
                session['user_id'] = response.user.id
                session['access_token'] = response.session.access_token
                flash('Registro exitoso! Has iniciado sesión.', 'success')
                return redirect(url_for('index'))
            else:
                flash('Registro exitoso! Por favor, revisa tu email para confirmar tu cuenta.', 'info')
                return redirect(url_for('login'))
        except Exception as e:
            flash(f'Error al registrar: {e}', 'error')
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    try:
        supabase.auth.sign_out()
        session.pop('user_id', None)
        session.pop('access_token', None)
        flash('Has cerrado sesión.', 'info')
    except Exception as e:
        flash(f'Error al cerrar sesión: {e}', 'error')
    return redirect(url_for('login'))

# Rutas de la aplicación (modificadas para usar Supabase y autenticación)
@app.route('/')
@login_required
def index():
    user_id = session['user_id']
    search_query = request.args.get('search', '')
    selected_location = request.args.get('location', '')
    current_view = request.args.get('view', 'grid')

    query = """
        SELECT b.id, b.name, b.description, b.image_path,
               COALESCE(l.name, b.location_text) AS location_name
        FROM boxes b
        LEFT JOIN locations l ON b.location_id = l.id
        WHERE b.user_id = %s
    """
    params = [user_id]

    if search_query:
        query += " AND (b.name ILIKE %s OR b.description ILIKE %s OR COALESCE(l.name, b.location_text) ILIKE %s OR b.id IN (SELECT box_id FROM items WHERE name ILIKE %s OR description ILIKE %s))"
        params.extend([f'%{search_query}%', f'%{search_query}%', f'%{search_query}%', f'%{search_query}%', f'%{search_query}%'])

    if selected_location:
        query += " AND b.location_id = %s"
        params.append(selected_location)

    query += " ORDER BY b.name"

    boxes = query_db(query, params)
    locations = query_db('SELECT id, name FROM locations ORDER BY name')
    
    return render_template('index.html', boxes=boxes, locations=locations, 
                           selected_location=int(selected_location) if selected_location.isdigit() else '', 
                           search_query=search_query, current_view=current_view)

@app.route('/add_box', methods=('GET', 'POST'))
@login_required
def add_box():
    user_id = session['user_id']
    locations = query_db('SELECT id, name FROM locations ORDER BY name')
    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        location_id = request.form['location_id']
        location_text = request.form['location_text'].strip() if location_id == 'other' else None
        image_file = request.files.get('image')
        filename = None

        if not name:
            flash('El nombre de la caja es requerido.', 'error')
        else:
            try:
                final_location_id = None
                final_location_text = None

                if location_id == 'other' and location_text:
                    existing_location = query_db('SELECT id FROM locations WHERE name = %s', (location_text,), one=True)
                    if existing_location:
                        final_location_id = existing_location['id']
                    else:
                        cursor = get_db().cursor()
                        cursor.execute('INSERT INTO locations (name) VALUES (%s) RETURNING id', (location_text,))
                        final_location_id = cursor.fetchone()[0]
                        get_db().commit()
                        flash(f'Nueva ubicación "{location_text}" añadida.', 'info')
                elif location_id and location_id != 'other':
                    final_location_id = int(location_id) # Convertir a int
                else:
                    final_location_text = location_text

                if image_file and image_file.filename:
                    filename = secure_filename(image_file.filename)
                    image_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                    image_file.save(image_path)

                query_db('INSERT INTO boxes (user_id, name, description, location_id, location_text, image_path) VALUES (%s, %s, %s, %s, %s, %s)',
                         (user_id, name, description, final_location_id, final_location_text, filename))
                get_db().commit()
                flash('Caja añadida exitosamente!', 'success')
                return redirect(url_for('index'))
            except psycopg2.IntegrityError as e:
                if "unique_name_per_user" in str(e): # Asumiendo un nombre de restricción para el UNIQUE (user_id, name)
                    flash('Error: Ya existe una caja con ese nombre para tu usuario.', 'error')
                else:
                    flash(f'Error de base de datos: {e}', 'error')
                get_db().rollback() # Rollback en caso de error
            except Exception as e:
                flash(f'Error al añadir caja: {e}', 'error')

    return render_template('box_form.html', locations=locations)

@app.route('/edit_box/<int:box_id>', methods=('GET', 'POST'))
@login_required
def edit_box(box_id):
    user_id = session['user_id']
    box = query_db('SELECT * FROM boxes WHERE id = %s AND user_id = %s', (box_id, user_id), one=True)
    if not box:
        flash('Caja no encontrada o no tienes permiso para editarla.', 'error')
        return redirect(url_for('index'))

    locations = query_db('SELECT id, name FROM locations ORDER BY name')

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        location_id = request.form['location_id']
        location_text = request.form['location_text'].strip() if location_id == 'other' else None
        remove_image = 'remove_image' in request.form
        image_file = request.files.get('image')
        
        current_image_path = box['image_path']
        
        if not name:
            flash('El nombre de la caja es requerido.', 'error')
        else:
            try:
                final_location_id = None
                final_location_text = None

                if location_id == 'other' and location_text:
                    existing_location = query_db('SELECT id FROM locations WHERE name = %s', (location_text,), one=True)
                    if existing_location:
                        final_location_id = existing_location['id']
                    else:
                        cursor = get_db().cursor()
                        cursor.execute('INSERT INTO locations (name) VALUES (%s) RETURNING id', (location_text,))
                        final_location_id = cursor.fetchone()[0]
                        get_db().commit()
                        flash(f'Nueva ubicación "{location_text}" añadida.', 'info')
                elif location_id and location_id != 'other':
                    final_location_id = int(location_id)
                else:
                    final_location_text = location_text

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

                query_db('UPDATE boxes SET name = %s, description = %s, location_id = %s, location_text = %s, image_path = %s WHERE id = %s AND user_id = %s',
                         (name, description, final_location_id, final_location_text, current_image_path, box_id, user_id))
                get_db().commit()
                flash('Caja actualizada exitosamente!', 'success')
                return redirect(url_for('index'))
            except psycopg2.IntegrityError as e:
                if "unique_name_per_user" in str(e):
                    flash('Error: Ya existe una caja con ese nombre para tu usuario.', 'error')
                else:
                    flash(f'Error de base de datos: {e}', 'error')
                get_db().rollback()
            except Exception as e:
                flash(f'Error al actualizar caja: {e}', 'error')

    if box['location_text'] and not box['location_id']:
        box = dict(box)
        box['location_id'] = 'other'

    return render_template('box_form.html', box=box, box_id=box_id, locations=locations)

@app.route('/delete_box/<int:box_id>', methods=('POST',))
@login_required
def delete_box(box_id):
    user_id = session['user_id']
    box = query_db('SELECT * FROM boxes WHERE id = %s AND user_id = %s', (box_id, user_id), one=True)
    if not box:
        flash('Caja no encontrada o no tienes permiso para eliminarla.', 'error')
    else:
        try:
            if box['image_path']:
                box_image_path = os.path.join(app.config['UPLOAD_FOLDER'], box['image_path'])
                if os.path.exists(box_image_path):
                    os.remove(box_image_path)

            items_in_box = query_db('SELECT image_path FROM items WHERE box_id = %s AND image_path IS NOT NULL', (box_id,))
            for item in items_in_box:
                if item['image_path']:
                    image_path = os.path.join(app.config['UPLOAD_FOLDER'], item['image_path'])
                    if os.path.exists(image_path):
                        os.remove(image_path)
            
            query_db('DELETE FROM boxes WHERE id = %s AND user_id = %s', (box_id, user_id))
            get_db().commit()
            flash(f'Caja "{box["name"]}" y sus ítems eliminados exitosamente!', 'success')
        except Exception as e:
            flash(f'Error al eliminar caja: {e}', 'error')
            get_db().rollback()
    return redirect(url_for('index'))

@app.route('/box/<int:box_id>')
@login_required
def box_detail(box_id):
    user_id = session['user_id']
    box = query_db('SELECT b.id, b.name, b.description, b.image_path, COALESCE(l.name, b.location_text) AS location_name FROM boxes b LEFT JOIN locations l ON b.location_id = l.id WHERE b.id = %s AND b.user_id = %s', (box_id, user_id), one=True)
    if not box:
        flash('Caja no encontrada o no tienes permiso para verla.', 'error')
        return redirect(url_for('index'))
    
    items = query_db('SELECT * FROM items WHERE box_id = %s ORDER BY name', (box_id,))
    current_view = request.args.get('view', 'grid')
    return render_template('box_detail.html', box=box, items=items, current_view=current_view)

@app.route('/add_item/<int:box_id>', methods=('GET', 'POST'))
@login_required
def add_item(box_id):
    user_id = session['user_id']
    box = query_db('SELECT * FROM boxes WHERE id = %s AND user_id = %s', (box_id, user_id), one=True)
    if not box:
        flash('Caja no encontrada o no tienes permiso para añadir ítems aquí.', 'error')
        return redirect(url_for('index'))

    tags = query_db('SELECT id, name FROM tags ORDER BY name')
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
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'error': 'El nombre del ítem es requerido.'}), 400
            flash('El nombre del ítem es requerido.', 'error')
        elif not quantity.isdigit() or int(quantity) < 1:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'error': 'La cantidad debe ser un número entero positivo.'}), 400
            flash('La cantidad debe ser un número entero positivo.', 'error')
        else:
            existing_item = query_db("""
                SELECT i.id, i.name, b.name AS box_name
                FROM items i
                JOIN boxes b ON i.box_id = b.id
                WHERE i.name = %s AND b.user_id = %s
            """, (name, user_id), one=True)

            if existing_item and not force_add:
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
                cursor.execute('INSERT INTO items (box_id, name, description, quantity, image_path) VALUES (%s, %s, %s, %s, %s) RETURNING id',
                               (box_id, name, description, int(quantity), filename))
                item_id = cursor.fetchone()[0]

                for tag_id in selected_tags:
                    cursor.execute('INSERT INTO item_tags (item_id, tag_id) VALUES (%s, %s)', (item_id, int(tag_id)))
                
                get_db().commit()
                flash('Ítem añadido exitosamente!', 'success')
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify({'success': True, 'redirect_url': url_for('box_detail', box_id=box_id)})
                return redirect(url_for('box_detail', box_id=box_id))
            except psycopg2.IntegrityError as e:
                if "items_box_id_name_key" in str(e): # Nombre de la restricción UNIQUE (box_id, name)
                    error_message = 'Error: Ya existe un ítem con ese nombre en esta caja.'
                else:
                    error_message = f'Error de base de datos: {e}'
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify({'error': error_message}), 500
                flash(error_message, 'error')
                get_db().rollback()
            except Exception as e:
                error_message = f'Error al añadir ítem: {e}'
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify({'error': error_message}), 500
                flash(error_message, 'error')

    return render_template('item_form.html', box=box, tags=tags, selected_tag_ids=selected_tag_ids)

@app.route('/edit_item/<int:item_id>', methods=('GET', 'POST'))
@login_required
def edit_item(item_id):
    user_id = session['user_id']
    item = query_db('SELECT i.*, b.user_id FROM items i JOIN boxes b ON i.box_id = b.id WHERE i.id = %s AND b.user_id = %s', (item_id, user_id), one=True)
    if not item:
        flash('Ítem no encontrado o no tienes permiso para editarlo.', 'error')
        return redirect(url_for('index'))

    box = query_db('SELECT * FROM boxes WHERE id = %s', (item['box_id'],), one=True)
    if not box:
        flash('Caja asociada al ítem no encontrada.', 'error')
        return redirect(url_for('index'))

    tags = query_db('SELECT id, name FROM tags ORDER BY name')
    selected_tag_ids = [row['tag_id'] for row in query_db('SELECT tag_id FROM item_tags WHERE item_id = %s', (item_id,))]

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        quantity = request.form['quantity']
        new_selected_tags = request.form.getlist('tag_ids')
        remove_image = 'remove_image' in request.form
        image_file = request.files.get('image')
        
        current_image_path = item['image_path']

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
                cursor.execute('UPDATE items SET name = %s, description = %s, quantity = %s, image_path = %s WHERE id = %s',
                               (name, description, int(quantity), current_image_path, item_id))

                cursor.execute('DELETE FROM item_tags WHERE item_id = %s', (item_id,))
                for tag_id in new_selected_tags:
                    cursor.execute('INSERT INTO item_tags (item_id, tag_id) VALUES (%s, %s)', (item_id, int(tag_id)))
                
                get_db().commit()
                flash('Ítem actualizado exitosamente!', 'success')
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify({'success': True, 'redirect_url': url_for('box_detail', box_id=item['box_id'])})
                return redirect(url_for('box_detail', box_id=item['box_id']))
            except psycopg2.IntegrityError as e:
                if "items_box_id_name_key" in str(e):
                    error_message = 'Error: Ya existe un ítem con ese nombre en esta caja.'
                else:
                    error_message = f'Error de base de datos: {e}'
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify({'error': error_message}), 500
                flash(error_message, 'error')
                get_db().rollback()
            except Exception as e:
                error_message = f'Error al actualizar ítem: {e}'
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify({'error': error_message}), 500
                flash(error_message, 'error')

    return render_template('item_form.html', item=item, item_id=item_id, box=box, tags=tags, selected_tag_ids=selected_tag_ids)

@app.route('/delete_item/<int:item_id>', methods=('POST',))
@login_required
def delete_item(item_id):
    user_id = session['user_id']
    item = query_db('SELECT i.*, b.user_id FROM items i JOIN boxes b ON i.box_id = b.id WHERE i.id = %s AND b.user_id = %s', (item_id, user_id), one=True)
    if not item:
        flash('Ítem no encontrado o no tienes permiso para eliminarlo.', 'error')
    else:
        try:
            if item['image_path']:
                image_path = os.path.join(app.config['UPLOAD_FOLDER'], item['image_path'])
                if os.path.exists(image_path):
                    os.remove(image_path)

            query_db('DELETE FROM items WHERE id = %s', (item_id,))
            get_db().commit()
            flash(f'Ítem "{item["name"]}" eliminado exitosamente!', 'success')
        except Exception as e:
            flash(f'Error al eliminar ítem: {e}', 'error')
            get_db().rollback()
    return redirect(url_for('box_detail', box_id=item['box_id']))

@app.route('/manage_locations', methods=('GET', 'POST'))
@login_required
def manage_locations():
    user_id = session['user_id'] # Aunque locations no tiene user_id, las cajas sí
    if request.method == 'POST':
        if 'delete' in request.args:
            loc_id = request.args['delete']
            try:
                # Verificar si la ubicación está siendo usada por alguna caja del usuario
                boxes_using_location = query_db('SELECT id FROM boxes WHERE location_id = %s AND user_id = %s', (loc_id, user_id))
                if boxes_using_location:
                    flash('No se puede eliminar la ubicación porque está siendo usada por una o más de tus cajas.', 'error')
                else:
                    query_db('DELETE FROM locations WHERE id = %s', (loc_id,))
                    get_db().commit()
                    flash('Ubicación eliminada.', 'success')
            except psycopg2.IntegrityError:
                flash('No se puede eliminar la ubicación porque está siendo usada por una caja.', 'error')
                get_db().rollback()
            except Exception as e:
                flash(f'Error al eliminar ubicación: {e}', 'error')
                get_db().rollback()
        elif 'edit' in request.args:
            loc_id = request.args['edit']
            new_name = request.form['new_name']
            if not new_name:
                flash('El nombre de la ubicación no puede estar vacío.', 'error')
            else:
                try:
                    query_db('UPDATE locations SET name = %s WHERE id = %s', (new_name, loc_id))
                    get_db().commit()
                    flash('Ubicación actualizada.', 'success')
                except psycopg2.IntegrityError:
                    flash('Error: Ya existe una ubicación con ese nombre.', 'error')
                    get_db().rollback()
                except Exception as e:
                    flash(f'Error al actualizar ubicación: {e}', 'error')
                    get_db().rollback()
        else: # Añadir nueva ubicación
            name = request.form['name']
            if not name:
                flash('El nombre de la ubicación es requerido.', 'error')
            else:
                try:
                    query_db('INSERT INTO locations (name) VALUES (%s)', (name,))
                    get_db().commit()
                    flash('Ubicación añadida.', 'success')
                except psycopg2.IntegrityError:
                    flash('Error: Ya existe una ubicación con ese nombre.', 'error')
                    get_db().rollback()
                except Exception as e:
                    flash(f'Error al añadir ubicación: {e}', 'error')
                    get_db().rollback()
    
    locations = query_db('SELECT id, name FROM locations ORDER BY name')
    return render_template('manage_list.html', items=locations, item_type='Ubicación')

@app.route('/manage_tags', methods=('GET', 'POST'))
@login_required
def manage_tags():
    user_id = session['user_id'] # Aunque tags no tiene user_id, los items sí
    if request.method == 'POST':
        if 'delete' in request.args:
            tag_id = request.args['delete']
            try:
                # Verificar si la etiqueta está siendo usada por algún ítem del usuario
                items_using_tag = query_db("""
                    SELECT it.item_id FROM item_tags it
                    JOIN items i ON it.item_id = i.id
                    JOIN boxes b ON i.box_id = b.id
                    WHERE it.tag_id = %s AND b.user_id = %s
                """, (tag_id, user_id))
                if items_using_tag:
                    flash('No se puede eliminar la etiqueta porque está siendo usada por uno o más de tus ítems.', 'error')
                else:
                    query_db('DELETE FROM tags WHERE id = %s', (tag_id,))
                    get_db().commit()
                    flash('Etiqueta eliminada.', 'success')
            except psycopg2.IntegrityError:
                flash('No se puede eliminar la etiqueta porque está siendo usada por un ítem.', 'error')
                get_db().rollback()
            except Exception as e:
                flash(f'Error al eliminar etiqueta: {e}', 'error')
                get_db().rollback()
        elif 'edit' in request.args:
            tag_id = request.args['edit']
            new_name = request.form['new_name']
            if not new_name:
                flash('El nombre de la etiqueta no puede estar vacío.', 'error')
            else:
                try:
                    query_db('UPDATE tags SET name = %s WHERE id = %s', (new_name, tag_id))
                    get_db().commit()
                    flash('Etiqueta actualizada.', 'success')
                except psycopg2.IntegrityError:
                    flash('Error: Ya existe una etiqueta con ese nombre.', 'error')
                    get_db().rollback()
                except Exception as e:
                    flash(f'Error al actualizar etiqueta: {e}', 'error')
                    get_db().rollback()
        else: # Añadir nueva etiqueta
            name = request.form['name']
            if not name:
                flash('El nombre de la etiqueta es requerido.', 'error')
            else:
                try:
                    query_db('INSERT INTO tags (name) VALUES (%s)', (name,))
                    get_db().commit()
                    flash('Etiqueta añadida.', 'success')
                except psycopg2.IntegrityError:
                    flash('Error: Ya existe una etiqueta con ese nombre.', 'error')
                    get_db().rollback()
                except Exception as e:
                    flash(f'Error al añadir etiqueta: {e}', 'error')
                    get_db().rollback()
    
    tags = query_db('SELECT id, name FROM tags ORDER BY name')
    return render_template('manage_list.html', items=tags, item_type='Etiqueta')

@app.route('/api/add_tag', methods=['POST'])
@login_required
def api_add_tag():
    if request.headers.get('X-Requested-With') != 'XMLHttpRequest':
        return jsonify({'error': 'Solicitud no válida.'}), 400

    data = request.get_json()
    name = data.get('name', '').strip()

    if not name:
        return jsonify({'error': 'El nombre de la etiqueta es requerido.'}), 400

    try:
        cursor = get_db().cursor()
        cursor.execute('INSERT INTO tags (name) VALUES (%s) RETURNING id', (name,))
        new_tag_id = cursor.fetchone()[0]
        get_db().commit()
        return jsonify({'success': True, 'id': new_tag_id, 'name': name})
    except psycopg2.IntegrityError:
        get_db().rollback()
        return jsonify({'error': 'Ya existe una etiqueta con ese nombre.'}), 409
    except Exception as e:
        get_db().rollback()
        return jsonify({'error': f'Error interno del servidor: {e}'}), 500

@app.route('/all_items')
@login_required
def all_items():
    user_id = session['user_id']
    search_query = request.args.get('search', '')
    selected_location = request.args.get('location', '')
    selected_tag = request.args.get('tag', '')
    current_view = request.args.get('view', 'grid')

    query = """
        SELECT i.id, i.name, i.description, i.quantity, i.image_path, i.box_id,
               b.name AS box_name, COALESCE(l.name, b.location_text) AS location_name,
               l.id AS location_id_from_db
        FROM items i
        JOIN boxes b ON i.box_id = b.id
        LEFT JOIN locations l ON b.location_id = l.id
        WHERE b.user_id = %s
    """
    params = [user_id]

    if search_query:
        query += " AND (i.name ILIKE %s OR i.description ILIKE %s OR b.name ILIKE %s OR COALESCE(l.name, b.location_text) ILIKE %s OR i.id IN (SELECT item_id FROM item_tags WHERE tag_id IN (SELECT id FROM tags WHERE name ILIKE %s)))"
        params.extend([f'%{search_query}%', f'%{search_query}%', f'%{search_query}%', f'%{search_query}%', f'%{search_query}%'])

    if selected_location and selected_location.isdigit():
        query += " AND b.location_id = %s"
        params.append(selected_location)
    
    if selected_tag and selected_tag.isdigit():
        query += " AND i.id IN (SELECT item_id FROM item_tags WHERE tag_id = %s)"
        params.append(selected_tag)

    query += " ORDER BY i.name"

    raw_items = query_db(query, params)
    items = []
    for item_row in raw_items:
        item = dict(item_row)
        item_tags = query_db('SELECT t.name FROM tags t JOIN item_tags it ON t.id = it.tag_id WHERE it.item_id = %s', (item['id'],))
        item['tags_list'] = [t['name'] for t in item_tags]
        items.append(item)

    locations = query_db('SELECT id, name FROM locations ORDER BY name')
    tags = query_db('SELECT id, name FROM tags ORDER BY name')

    return render_template('all_items.html', items=items, locations=locations, tags=tags,
                           selected_location=int(selected_location) if selected_location.isdigit() else '',
                           selected_tag=int(selected_tag) if selected_tag.isdigit() else '',
                           search_query=search_query, current_view=current_view)

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/api/box_summary/<int:box_id>')
@login_required
def api_box_summary(box_id):
    user_id = session['user_id']
    box = query_db('SELECT b.id, b.name, b.description, b.image_path, COALESCE(l.name, b.location_text) AS location FROM boxes b LEFT JOIN locations l ON b.location_id = l.id WHERE b.id = %s AND b.user_id = %s', (box_id, user_id), one=True)
    if not box:
        return jsonify({'error': 'Caja no encontrada o no tienes permiso para verla'}), 404
    
    items = query_db('SELECT id, name FROM items WHERE box_id = %s ORDER BY name', (box_id,))
    return jsonify({'box': dict(box), 'items': [dict(item) for item in items]})

@app.route('/api/item_details/<int:item_id>')
@login_required
def api_item_details(item_id):
    user_id = session['user_id']
    item = query_db('SELECT i.id, i.name, i.description, i.quantity, i.image_path, i.box_id, COALESCE(l.name, b.location_text) AS location_name, l.id AS location_id FROM items i JOIN boxes b ON i.box_id = b.id LEFT JOIN locations l ON b.location_id = l.id WHERE i.id = %s AND b.user_id = %s', (item_id, user_id), one=True)
    if not item:
        return jsonify({'error': 'Ítem no encontrado o no tienes permiso para verlo'}), 404
    
    tags = query_db('SELECT t.id, t.name FROM tags t JOIN item_tags it ON t.id = it.tag_id WHERE it.item_id = %s', (item_id,))
    
    item_dict = dict(item)
    item_dict['tags'] = [dict(tag) for tag in tags]
    return jsonify(item_dict)