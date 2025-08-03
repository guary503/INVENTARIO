from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, g, send_from_directory
import os
from werkzeug.utils import secure_filename
from PIL import Image
import qrcode
import qrcode.image.pil
import sqlite3
from dotenv import load_dotenv

# Cargar variables de entorno desde .env
load_dotenv()

# Asegurar que los directorios de datos e imágenes existan
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
IMAGES_DIR = os.path.join(DATA_DIR, 'images')
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(IMAGES_DIR, exist_ok=True)

app = Flask(__name__, static_folder='static', template_folder='templates')
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'your_secret_key')
app.config['UPLOAD_FOLDER'] = IMAGES_DIR
app.config['DATABASE_PATH'] = os.path.join(DATA_DIR, 'inventory.db')

# Inicialización de la base de datos
from . import database
database.init_app(app)

# Función auxiliar para obtener la conexión a la base de datos
def get_db():
    return database.get_db()

# Función auxiliar para ejecutar consultas a la base de datos
def query_db(query, args=(), one=False):
    cur = get_db().execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv

# Ruta para servir archivos subidos (imágenes)
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# Rutas principales
@app.route('/')
def index():
    search_query = request.args.get('search', '')
    selected_location = request.args.get('location', type=int)
    current_view = request.args.get('view', 'grid')

    query = """
        SELECT b.id, b.name, b.description, b.image_path,
               l.name AS location_name, b.location_text
        FROM boxes b
        LEFT JOIN locations l ON b.location_id = l.id
        WHERE 1=1
    """
    params = []

    if search_query:
        query += " AND (b.name LIKE ? OR b.description LIKE ? OR b.location_text LIKE ? OR l.name LIKE ?)"
        params.extend([f"%{search_query}%", f"%{search_query}%", f"%{search_query}%", f"%{search_query}%"])
    
    if selected_location:
        query += " AND (b.location_id = ? OR (b.location_id IS NULL AND b.location_text IN (SELECT name FROM locations WHERE id = ?)))"
        params.extend([selected_location, selected_location])

    boxes = query_db(query, params)

    # Manejar location_name para ubicaciones personalizadas
    for box in boxes:
        if box['location_name'] is None:
            box['location_name'] = box['location_text'] if box['location_text'] else 'Sin ubicación'

    locations = query_db("SELECT id, name FROM locations")
    return render_template('index.html', 
                           boxes=boxes, 
                           locations=locations, 
                           selected_location=selected_location, 
                           search_query=search_query,
                           current_view=current_view)

@app.route('/add_box', methods=['GET', 'POST'])
def add_box():
    db = get_db()
    locations = query_db("SELECT id, name FROM locations")
    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        location_id = request.form.get('location_id')
        location_text = request.form.get('location_text')
        
        image_file = request.files.get('image')
        image_path = None

        if image_file and image_file.filename:
            filename = secure_filename(image_file.filename)
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image_file.save(image_path)
            img = Image.open(image_path)
            img.thumbnail((800, 800))
            img.save(image_path)
            image_path = os.path.basename(image_path)

        if location_id == 'other':
            location_id = None
        else:
            location_text = None

        try:
            db.execute(
                "INSERT INTO boxes (name, description, location_id, location_text, image_path) VALUES (?, ?, ?, ?, ?)",
                (name, description, location_id, location_text, image_path)
            )
            db.commit()
            flash('Caja añadida exitosamente!', 'success')
            return redirect(url_for('index'))
        except Exception as e:
            db.rollback()
            flash(f'Error al añadir caja: {e}', 'error')

    return render_template('box_form.html', locations=locations)

@app.route('/edit_box/<int:box_id>', methods=['GET', 'POST'])
def edit_box(box_id):
    db = get_db()
    box = query_db("SELECT * FROM boxes WHERE id = ?", (box_id,), one=True)
    if not box:
        flash('Caja no encontrada.', 'error')
        return redirect(url_for('index'))

    locations = query_db("SELECT id, name FROM locations")

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        location_id = request.form.get('location_id')
        location_text = request.form.get('location_text')
        remove_image = 'remove_image' in request.form
        
        image_file = request.files.get('image')
        image_path = box['image_path']

        if remove_image:
            if image_path and os.path.exists(os.path.join(app.config['UPLOAD_FOLDER'], image_path)):
                os.remove(os.path.join(app.config['UPLOAD_FOLDER'], image_path))
            image_path = None
        
        if image_file and image_file.filename:
            if box['image_path'] and os.path.exists(os.path.join(app.config['UPLOAD_FOLDER'], box['image_path'])):
                os.remove(os.path.join(app.config['UPLOAD_FOLDER'], box['image_path']))
            filename = secure_filename(image_file.filename)
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image_file.save(image_path)
            img = Image.open(image_path)
            img.thumbnail((800, 800))
            img.save(image_path)
            image_path = os.path.basename(image_path)

        if location_id == 'other':
            location_id = None
        else:
            location_text = None

        try:
            db.execute(
                "UPDATE boxes SET name = ?, description = ?, location_id = ?, location_text = ?, image_path = ? WHERE id = ?",
                (name, description, location_id, location_text, image_path, box_id)
            )
            db.commit()
            flash('Caja actualizada exitosamente!', 'success')
            return redirect(url_for('index'))
        except Exception as e:
            db.rollback()
            flash(f'Error al actualizar caja: {e}', 'error')

    if box['location_id']:
        box_location_id = box['location_id']
    elif box['location_text']:
        box_location_id = 'other'
    else:
        box_location_id = ''
    
    return render_template('box_form.html', box=box, box_id=box_id, locations=locations, box_location_id=box_location_id)

@app.route('/delete_box/<int:box_id>', methods=['POST'])
def delete_box(box_id):
    db = get_db()
    try:
        items_images = query_db("SELECT image_path FROM items WHERE box_id = ?", (box_id,))
        for item_img in items_images:
            if item_img['image_path'] and os.path.exists(os.path.join(app.config['UPLOAD_FOLDER'], item_img['image_path'])):
                os.remove(os.path.join(app.config['UPLOAD_FOLDER'], item_img['image_path']))
        
        box_image = query_db("SELECT image_path FROM boxes WHERE id = ?", (box_id,), one=True)
        if box_image and box_image['image_path'] and os.path.exists(os.path.join(app.config['UPLOAD_FOLDER'], box_image['image_path'])):
            os.remove(os.path.join(app.config['UPLOAD_FOLDER'], box_image['image_path']))

        db.execute("DELETE FROM boxes WHERE id = ?", (box_id,))
        db.commit()
        flash('Caja y sus ítems eliminados exitosamente!', 'success')
    except Exception as e:
        db.rollback()
        flash(f'Error al eliminar caja: {e}', 'error')
    return redirect(url_for('index'))

@app.route('/box/<int:box_id>')
def box_detail(box_id):
    db = get_db()
    box = query_db("""
        SELECT b.id, b.name, b.description, b.image_path,
               l.name AS location_name, b.location_text
        FROM boxes b
        LEFT JOIN locations l ON b.location_id = l.id
        WHERE b.id = ?
    """, (box_id,), one=True)

    if not box:
        flash('Caja no encontrada.', 'error')
        return redirect(url_for('index'))

    items = query_db("SELECT * FROM items WHERE box_id = ?", (box_id,))
    
    current_view = request.args.get('view', 'grid')

    box_dict = dict(box)
    if box_dict['location_name'] is None:
        box_dict['location_name'] = box_dict['location_text'] if box_dict['location_text'] else 'Sin ubicación'

    return render_template('box_detail.html', box=box_dict, items=items, current_view=current_view)

@app.route('/add_item/<int:box_id>', methods=['GET', 'POST'])
def add_item(box_id):
    db = get_db()
    box = query_db("SELECT id, name FROM boxes WHERE id = ?", (box_id,), one=True)
    if not box:
        flash('Caja no encontrada.', 'error')
        return redirect(url_for('index'))

    tags = query_db("SELECT id, name FROM tags")
    selected_tag_ids = []

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        quantity = int(request.form['quantity'])
        selected_tag_ids = [int(tag_id) for tag_id in request.form.getlist('tag_ids')]
        force_add = request.form.get('force_add') == 'true'

        existing_item = query_db(
            "SELECT i.name, b.name AS box_name FROM items i JOIN boxes b ON i.box_id = b.id WHERE i.box_id = ? AND i.name = ?",
            (box_id, name), one=True
        )
        if existing_item and not force_add:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({
                    'duplicate_found': True,
                    'item_name': existing_item['name'],
                    'existing_box_name': existing_item['box_name']
                })
            else:
                flash(f'Ya existe un ítem llamado "{existing_item["name"]}" en esta caja. Si deseas añadirlo de todos modos, haz clic en "Añadir Ítem" de nuevo.', 'warning')
                return render_template('item_form.html', box=box, tags=tags, selected_tag_ids=selected_tag_ids, item={'name': name, 'description': description, 'quantity': quantity})

        image_file = request.files.get('image')
        image_path = None

        if image_file and image_file.filename:
            filename = secure_filename(image_file.filename)
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image_file.save(image_path)
            img = Image.open(image_path)
            img.thumbnail((800, 800))
            img.save(image_path)
            image_path = os.path.basename(image_path)

        try:
            cursor = db.execute(
                "INSERT INTO items (box_id, name, description, quantity, image_path) VALUES (?, ?, ?, ?, ?)",
                (box_id, name, description, quantity, image_path)
            )
            item_id = cursor.lastrowid

            for tag_id in selected_tag_ids:
                db.execute("INSERT INTO item_tags (item_id, tag_id) VALUES (?, ?)", (item_id, tag_id))
            
            db.commit()
            
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'success': True, 'redirect_url': url_for('box_detail', box_id=box_id)})
            else:
                flash('Ítem añadido exitosamente!', 'success')
                return redirect(url_for('box_detail', box_id=box_id))
        except Exception as e:
            db.rollback()
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'success': False, 'error': str(e)}), 500
            else:
                flash(f'Error al añadir ítem: {e}', 'error')

    return render_template('item_form.html', box=box, tags=tags, selected_tag_ids=selected_tag_ids)

@app.route('/edit_item/<int:item_id>', methods=['GET', 'POST'])
def edit_item(item_id):
    db = get_db()
    item = query_db("SELECT * FROM items WHERE id = ?", (item_id,), one=True)
    if not item:
        flash('Ítem no encontrado.', 'error')
        return redirect(url_for('index'))

    box = query_db("SELECT id, name FROM boxes WHERE id = ?", (item['box_id'],), one=True)
    if not box:
        flash('Caja asociada no encontrada.', 'error')
        return redirect(url_for('index'))

    tags = query_db("SELECT id, name FROM tags")
    selected_tag_ids = [t['tag_id'] for t in query_db("SELECT tag_id FROM item_tags WHERE item_id = ?", (item_id,))]

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        quantity = int(request.form['quantity'])
        new_selected_tag_ids = [int(tag_id) for tag_id in request.form.getlist('tag_ids')]
        remove_image = 'remove_image' in request.form
        
        image_file = request.files.get('image')
        image_path = item['image_path']

        if remove_image:
            if image_path and os.path.exists(os.path.join(app.config['UPLOAD_FOLDER'], image_path)):
                os.remove(os.path.join(app.config['UPLOAD_FOLDER'], image_path))
            image_path = None
        
        if image_file and image_file.filename:
            if item['image_path'] and os.path.exists(os.path.join(app.config['UPLOAD_FOLDER'], item['image_path'])):
                os.remove(os.path.join(app.config['UPLOAD_FOLDER'], item['image_path']))
            filename = secure_filename(image_file.filename)
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image_file.save(image_path)
            img = Image.open(image_path)
            img.thumbnail((800, 800))
            img.save(image_path)
            image_path = os.path.basename(image_path)

        try:
            db.execute(
                "UPDATE items SET name = ?, description = ?, quantity = ?, image_path = ? WHERE id = ?",
                (name, description, quantity, image_path, item_id)
            )
            
            db.execute("DELETE FROM item_tags WHERE item_id = ?", (item_id,))
            for tag_id in new_selected_tag_ids:
                db.execute("INSERT INTO item_tags (item_id, tag_id) VALUES (?, ?)", (item_id, tag_id))
            
            db.commit()
            flash('Ítem actualizado exitosamente!', 'success')
            return redirect(url_for('box_detail', box_id=item['box_id']))
        except Exception as e:
            db.rollback()
            flash(f'Error al actualizar ítem: {e}', 'error')

    return render_template('item_form.html', item=item, item_id=item_id, box=box, tags=tags, selected_tag_ids=selected_tag_ids)

@app.route('/delete_item/<int:item_id>', methods=['POST'])
def delete_item(item_id):
    db = get_db()
    try:
        item = query_db("SELECT box_id, image_path FROM items WHERE id = ?", (item_id,), one=True)
        if not item:
            flash('Ítem no encontrado.', 'error')
            return redirect(url_for('index'))

        if item['image_path'] and os.path.exists(os.path.join(app.config['UPLOAD_FOLDER'], item['image_path'])):
            os.remove(os.path.join(app.config['UPLOAD_FOLDER'], item['image_path']))

        db.execute("DELETE FROM items WHERE id = ?", (item_id,))
        db.commit()
        flash('Ítem eliminado exitosamente!', 'success')
        return redirect(url_for('box_detail', box_id=item['box_id']))
    except Exception as e:
        db.rollback()
        flash(f'Error al eliminar ítem: {e}', 'error')
    return redirect(url_for('index'))

@app.route('/manage_locations', methods=['GET', 'POST'])
def manage_locations():
    db = get_db()
    if request.method == 'POST':
        if 'delete' in request.args:
            location_id = request.args.get('delete')
            try:
                db.execute("DELETE FROM locations WHERE id = ?", (location_id,))
                db.commit()
                flash('Ubicación eliminada exitosamente!', 'success')
            except sqlite3.IntegrityError:
                flash('No se puede eliminar la ubicación porque está siendo utilizada por una o más cajas.', 'error')
            except Exception as e:
                db.rollback()
                flash(f'Error al eliminar ubicación: {e}', 'error')
        elif 'edit' in request.args:
            location_id = request.args.get('edit')
            new_name = request.form['new_name']
            try:
                db.execute("UPDATE locations SET name = ? WHERE id = ?", (new_name, location_id))
                db.commit()
                flash('Ubicación actualizada exitosamente!', 'success')
            except Exception as e:
                db.rollback()
                flash(f'Error al actualizar ubicación: {e}', 'error')
        else:
            name = request.form['name']
            try:
                db.execute("INSERT INTO locations (name) VALUES (?)", (name,))
                db.commit()
                flash('Ubicación añadida exitosamente!', 'success')
            except Exception as e:
                db.rollback()
                flash(f'Error al añadir ubicación: {e}', 'error')
        return redirect(url_for('manage_locations'))
    
    locations = query_db("SELECT * FROM locations")
    return render_template('manage_list.html', items=locations, item_type='Ubicación')

@app.route('/manage_tags', methods=['GET', 'POST'])
def manage_tags():
    db = get_db()
    if request.method == 'POST':
        if 'delete' in request.args:
            tag_id = request.args.get('delete')
            try:
                db.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
                db.commit()
                flash('Etiqueta eliminada exitosamente!', 'success')
            except sqlite3.IntegrityError:
                flash('No se puede eliminar la etiqueta porque está siendo utilizada por uno o más ítems.', 'error')
            except Exception as e:
                db.rollback()
                flash(f'Error al eliminar etiqueta: {e}', 'error')
        elif 'edit' in request.args:
            tag_id = request.args.get('edit')
            new_name = request.form['new_name']
            try:
                db.execute("UPDATE tags SET name = ? WHERE id = ?", (new_name, tag_id))
                db.commit()
                flash('Etiqueta actualizada exitosamente!', 'success')
            except Exception as e:
                db.rollback()
                flash(f'Error al actualizar etiqueta: {e}', 'error')
        else:
            name = request.form['name']
            try:
                db.execute("INSERT INTO tags (name) VALUES (?)", (name,))
                db.commit()
                flash('Etiqueta añadida exitosamente!', 'success')
            except Exception as e:
                db.rollback()
                flash(f'Error al añadir etiqueta: {e}', 'error')
        return redirect(url_for('manage_tags'))
    
    tags = query_db("SELECT * FROM tags")
    return render_template('manage_list.html', items=tags, item_type='Etiqueta')

@app.route('/all_items')
def all_items():
    db = get_db()
    search_query = request.args.get('search', '')
    selected_location = request.args.get('location', type=int)
    selected_tag = request.args.get('tag', type=int)
    current_view = request.args.get('view', 'grid')

    query = """
        SELECT i.id, i.name, i.description, i.quantity, i.image_path,
               b.id AS box_id, b.name AS box_name,
               l.id AS location_id, l.name AS location_name, b.location_text
        FROM items i
        JOIN boxes b ON i.box_id = b.id
        LEFT JOIN locations l ON b.location_id = l.id
        WHERE 1=1
    """
    params = []

    if search_query:
        query += " AND (i.name LIKE ? OR i.description LIKE ?)"
        params.extend([f"%{search_query}%", f"%{search_query}%"])
    
    if selected_location:
        query += " AND (b.location_id = ? OR (b.location_id IS NULL AND b.location_text IN (SELECT name FROM locations WHERE id = ?)))"
        params.extend([selected_location, selected_location])
    
    if selected_tag:
        query += " AND i.id IN (SELECT item_id FROM item_tags WHERE tag_id = ?)"
        params.append(selected_tag)

    items = query_db(query, params)

    for item in items:
        item_tags = query_db("""
            SELECT t.name FROM tags t
            JOIN item_tags it ON t.id = it.tag_id
            WHERE it.item_id = ?
        """, (item['id'],))
        item['tags_list'] = [t['name'] for t in item_tags]
        
        if item['location_name'] is None:
            item['location_name'] = item['location_text'] if item['location_text'] else 'Sin ubicación'

    locations = query_db("SELECT id, name FROM locations")
    tags = query_db("SELECT id, name FROM tags")

    return render_template('all_items.html', 
                           items=items, 
                           locations=locations, 
                           tags=tags,
                           selected_location=selected_location,
                           selected_tag=selected_tag,
                           search_query=search_query,
                           current_view=current_view)

# Rutas de la API para interacciones AJAX
@app.route('/api/add_tag', methods=['POST'])
def api_add_tag():
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        data = request.get_json()
        tag_name = data.get('name')
        if not tag_name:
            return jsonify({'success': False, 'error': 'El nombre de la etiqueta no puede estar vacío.'}), 400
        
        db = get_db()
        try:
            existing_tag = query_db("SELECT id, name FROM tags WHERE name = ?", (tag_name,), one=True)
            if existing_tag:
                return jsonify({'success': False, 'error': f'La etiqueta "{tag_name}" ya existe.'}), 409
            
            cursor = db.execute("INSERT INTO tags (name) VALUES (?)", (tag_name,))
            db.commit()
            new_tag_id = cursor.lastrowid
            return jsonify({'success': True, 'id': new_tag_id, 'name': tag_name}), 201
        except Exception as e:
            db.rollback()
            return jsonify({'success': False, 'error': str(e)}), 500
    return jsonify({'success': False, 'error': 'Invalid request'}), 400

@app.route('/api/item_details/<int:item_id>')
def api_item_details(item_id):
    item = query_db("""
        SELECT i.id, i.name, i.description, i.quantity, i.image_path,
               b.id AS box_id, b.name AS box_name,
               l.id AS location_id, l.name AS location_name, b.location_text
        FROM items i
        JOIN boxes b ON i.box_id = b.id
        LEFT JOIN locations l ON b.location_id = l.id
        WHERE i.id = ?
    """, (item_id,), one=True)

    if not item:
        return jsonify({'error': 'Ítem no encontrado.'}), 404

    tags = query_db("""
        SELECT t.id, t.name FROM tags t
        JOIN item_tags it ON t.id = it.tag_id
        WHERE it.item_id = ?
    """, (item_id,))
    
    item_dict = dict(item)
    item_dict['tags'] = [dict(tag) for tag in tags]
    
    if item_dict['location_name'] is None:
        item_dict['location_name'] = item_dict['location_text']

    return jsonify(item_dict)

@app.route('/api/box_summary/<int:box_id>')
def api_box_summary(box_id):
    box = query_db("SELECT id, name FROM boxes WHERE id = ?", (box_id,), one=True)
    if not box:
        return jsonify({'error': 'Caja no encontrada.'}), 404

    items = query_db("SELECT id, name FROM items WHERE box_id = ?", (box_id,))
    
    return jsonify({
        'box': dict(box),
        'items': [dict(item) for item in items]
    })

# Rutas de autenticación (marcadores de posición)
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        # Lógica de autenticación real iría aquí
        if email == 'test@example.com' and password == 'password':
            session['user_id'] = 'test_user_id'
            flash('Inicio de sesión exitoso!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Email o contraseña incorrectos.', 'error')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        email = request.form['email']
        password = request.form['password']
        # Lógica de registro real iría aquí
        flash('Registro exitoso! Ahora puedes iniciar sesión.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    flash('Has cerrado sesión.', 'info')
    return redirect(url_for('login'))

# Procesador de contexto para inyectar el usuario en todas las plantillas
@app.context_processor
def inject_user():
    user_id = session.get('user_id')
    if user_id:
        return {'current_user': {'id': user_id, 'email': 'test@example.com'}}
    return {'current_user': None}

# Asegurar que la base de datos se inicialice si no existe
@app.before_first_request
def create_db_if_not_exists():
    if not os.path.exists(app.config['DATABASE_PATH']):
        with app.app_context():
            database.init_db()

if __name__ == '__main__':
    app.run(debug=True)