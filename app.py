import os
import database as db # Reutilizamos nuestro módulo!
import webbrowser
from threading import Timer
from flask import (Flask, render_template, request, redirect, url_for,
                flash, send_from_directory, abort, jsonify)
from werkzeug.utils import secure_filename # Para nombres de archivo seguros

# --- Configuracion ---
UPLOAD_FOLDER = db.IMAGES_DIR # Usamos la ruta definida en database.py
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'bmp'}

app = Flask(__name__) # Crea la instancia de la aplicacion Flask
# MUY IMPORTANTE! Necesitas una clave secreta para usar 'flash' (mensajes)
# Cambia esto por una cadena aleatoria y segura en una aplicacion real
app.config['SECRET_KEY'] = 'osalasi123'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Crear directorio de subida si no existe
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# --- Funciones Auxiliares ---
def allowed_file(filename):
    """Verifica si la extensión del archivo es permitida."""
    return '.' in filename and \
        filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def open_browser():
    """Abre el navegador web en la página de inicio."""
    webbrowser.open_new('http://127.0.0.1:5000')

# --- Rutas (Endpoints) ---

# Ruta principal: Muestra las cajas (agrupadas por ubicación si es posible)
@app.route('/')
def index():
    search_query = request.args.get('search', '')  # Cambiado a 'search' para coincidir con el template
    selected_location = request.args.get('location', None)
    # Añadir manejo para el modo de vista, con 'grid' (cajas) como predeterminado
    current_view = request.args.get('view', 'grid')
    if current_view not in ['grid', 'list', 'images']:
        current_view = 'grid'
    if selected_location == '' or selected_location == 'all':
        selected_location = None
    elif selected_location is not None:
        try:
            selected_location = int(selected_location)
        except ValueError:
            selected_location = None

    boxes = db.get_boxes(location_id=selected_location, search_term=search_query)
    locations = db.get_locations()

    return render_template('index.html',
                          boxes=boxes,
                          locations=locations,
                          selected_location=selected_location,
                          search_query=search_query,
                          current_view=current_view)

# Ruta para ver los detalles de una caja y sus ítems
@app.route('/box/<int:box_id>')
def box_detail(box_id):
    # Añadir manejo para el modo de vista, con 'grid' (cajas) como predeterminado
    current_view = request.args.get('view', 'grid')
    if current_view not in ['grid', 'list', 'images']:
        current_view = 'grid'

    box = db.get_box_details(box_id)
    if not box:
        flash(f'Caja con ID {box_id} no encontrada.', 'error')
        return redirect(url_for('index'))
    items = db.get_items(box_id)
    location_name = box['location_name'] or box['location_text'] or "Sin asignar"
    return render_template('box_detail.html', box=box, items=items,
                           location_name=location_name, current_view=current_view)

# Ruta para servir las imágenes subidas (¡Necesario!)
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    # ¡IMPORTANTE! Añadir validación/seguridad aquí en una app real
    # para evitar que se acceda a archivos fuera de UPLOAD_FOLDER (Directory Traversal)
    try:
        # send_from_directory es más seguro que construir la ruta manualmente
        return send_from_directory(app.config['UPLOAD_FOLDER'], filename)
    except FileNotFoundError:
        abort(404)

# --- Rutas para Cajas (Añadir/Editar/Borrar) ---
@app.route('/box/add', methods=['GET', 'POST'])
def add_box():
    locations = db.get_locations()
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description', '')
        location_id = request.form.get('location_id')
        location_text = request.form.get('location_text', '')

        if not name:
            flash('El nombre de la caja es obligatorio.', 'error')
            # Volver a renderizar el form con los datos y ubicaciones
            return render_template('box_form.html', locations=locations, box={'name': name, 'description': description, 'location_id': location_id, 'location_text': location_text}), 400

        # Convertir ID de ubicación
        db_location_id = None
        if location_id == 'other':
            db_location_id = None
            if not location_text:
                flash('Debe especificar una ubicación si selecciona "Otra".', 'error')
                return render_template('box_form.html', locations=locations, box={'name': name, 'description': description, 'location_id': location_id, 'location_text': location_text}), 400
        elif location_id:
            try:
                db_location_id = int(location_id)
                location_text = None # Borrar texto si se eligió predefinida
            except ValueError:
                db_location_id = None # Ignorar si no es válido

        new_id = db.add_box(name, description, db_location_id, location_text)
        flash(f'Caja "{name}" añadida con éxito.', 'success')
        return redirect(url_for('box_detail', box_id=new_id))

    # Método GET: Mostrar el formulario
    return render_template('box_form.html', locations=locations, box=None)

@app.route('/box/edit/<int:box_id>', methods=['GET', 'POST'])
def edit_box(box_id):
    box = db.get_box_details(box_id)
    if not box:
        flash(f'Caja con ID {box_id} no encontrada.', 'error')
        return redirect(url_for('index'))

    locations = db.get_locations()

    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description', '')
        location_id = request.form.get('location_id')
        location_text = request.form.get('location_text', '')

        if not name:
            flash('El nombre de la caja es obligatorio.', 'error')
            # Pasar el 'box' con datos actuales para repoblar el form
            return render_template('box_form.html', locations=locations, box=box, box_id=box_id), 400

        # Convertir ID de ubicación (similar a add_box)
        db_location_id = None
        if location_id == 'other':
            db_location_id = None
            if not location_text:
                flash('Debe especificar una ubicación si selecciona "Otra".', 'error')
                return render_template('box_form.html', locations=locations, box=box, box_id=box_id), 400
        elif location_id:
            try:
                db_location_id = int(location_id)
                location_text = None
            except ValueError:
                # Mantener el original si la selección no es válida? O poner a None?
                # Por ahora, mantenemos lo que había si la selección es inválida
                db_location_id = box['location_id']
                location_text = box['location_text']

        db.update_box(box_id, name, description, db_location_id, location_text)
        flash(f'Caja "{name}" actualizada con éxito.', 'success')
        return redirect(url_for('box_detail', box_id=box_id))

    # Método GET: Mostrar el formulario con datos existentes
    return render_template('box_form.html', locations=locations, box=box, box_id=box_id)

@app.route('/box/delete/<int:box_id>', methods=['POST']) # Usar POST para acciones destructivas
def delete_box(box_id):
    box = db.get_box_details(box_id) # Para el mensaje flash
    if box:
        try:
            db.delete_box(box_id)
            flash(f'Caja "{box["name"]}" y su contenido eliminados.', 'success')
        except Exception as e:
            flash(f'Error al eliminar la caja: {e}', 'error')
    else:
        flash(f'Caja con ID {box_id} no encontrada para eliminar.', 'error')
    return redirect(url_for('index'))

# --- Rutas para Items (Añadir/Editar/Borrar) ---
@app.route('/item/add/<int:box_id>', methods=['GET', 'POST'])
def add_item(box_id):
    box = db.get_box_details(box_id)
    if not box:
        flash(f'Caja con ID {box_id} no encontrada para añadir ítem.', 'error')
        return redirect(url_for('index'))

    tags = db.get_tags() # Para el selector de tags

    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description', '')
        quantity = request.form.get('quantity', 1, type=int)
        tag_ids = request.form.getlist('tag_ids', type=int) # Obtiene lista de IDs de tags seleccionados

        if not name:
            flash('El nombre del ítem es obligatorio.', 'error')
            # Re-renderizar con datos, caja y tags
            return render_template('item_form.html', box=box, tags=tags, item={'name': name, 'description': description, 'quantity': quantity}, selected_tag_ids=tag_ids), 400

        # Manejo de la subida de imagen
        image_file = request.files.get('image')
        try:
            db.add_item(box_id, name, description, quantity, tag_ids, image_file)
            flash(f'Ítem "{name}" añadido con éxito a la caja "{box["name"]}".', 'success')
        except Exception as e:
            flash(f'Error al añadir ítem: {e}', 'error')

        return redirect(url_for('box_detail', box_id=box_id))

    # Método GET
    return render_template('item_form.html', box=box, tags=tags, item=None, selected_tag_ids=[])


@app.route('/item/edit/<int:item_id>', methods=['GET', 'POST'])
def edit_item(item_id):
    # Obtener detalles actuales del ítem y sus tags
    item, selected_tag_ids = db.get_item_details(item_id)
    if not item:
        flash(f'Ítem con ID {item_id} no encontrado.', 'error')
        return redirect(url_for('index'))

    # Obtener detalles de la caja a la que pertenece (para contexto y volver)
    box = db.get_box_details(item['box_id'])
    # Manejar caso donde la caja ya no exista (opcional, pero bueno)
    if not box:
         flash(f'Advertencia: La caja original del ítem (ID: {item["box_id"]}) no fue encontrada.', 'warning')
         # Puedes decidir si continuar o redirigir. Continuaremos por ahora.

    # Obtener todos los tags disponibles para el formulario
    tags = db.get_tags()

    # --- Procesar el envío del formulario (Método POST) ---
    if request.method == 'POST':
        # Recoger datos del formulario
        name = request.form.get('name')
        description = request.form.get('description', '')
        quantity = request.form.get('quantity', 1, type=int)
        tag_ids = request.form.getlist('tag_ids', type=int) # IDs de tags seleccionados
        remove_image = request.form.get('remove_image') == 'yes' # Si el checkbox fue marcado

        # Validación básica (nombre obligatorio)
        if not name:
            flash('El nombre del ítem es obligatorio.', 'error')
            # Volver a mostrar el formulario con los datos ingresados si falla la validación
            return render_template('item_form.html', box=box, tags=tags, item=item, item_id=item_id, selected_tag_ids=selected_tag_ids), 400 # 400 = Bad Request

        # --- Manejo de la imagen ---
        # Obtener el objeto FileStorage si se subió un archivo nuevo
        image_file = request.files.get('image') # Será None si no se subió archivo

        # --- Intentar actualizar en la Base de Datos ---
        try:
            # Llamar a la función de base de datos MODIFICADA
            # Pasamos el objeto 'image_file' directamente a 'image_file_storage'
            db.update_item(
                item_id,
                name,
                description,
                quantity,
                remove_image, # Pasar el booleano para saber si borrar
                tag_ids,
                image_file_storage=image_file # <--- ¡Aquí pasamos el objeto!
            )
            flash(f'Ítem "{name}" actualizado con éxito.', 'success')
        except Exception as e:
            # Es buena idea loggear el error real en una app de producción
            print(f"Error updating item {item_id}: {e}") # Imprimir error para depuración
            flash(f'Error al actualizar ítem: {e}', 'error')
            # Decidimos redirigir igualmente, pero con mensaje de error

        # --- Redirección ---
        # Siempre redirigir de vuelta a la vista de detalle de la caja
        # después de intentar la actualización (sea exitosa o no).
        # Ya no hay limpieza de archivos temporales que hacer aquí.
        return redirect(url_for('box_detail', box_id=item['box_id']))

    # --- Mostrar el Formulario (Método GET) ---
    # Si no es POST, es GET, entonces mostramos el formulario precargado
    return render_template('item_form.html',
                        box=box,
                        tags=tags,
                        item=item, # Datos actuales del ítem
                        item_id=item_id,
                        selected_tag_ids=selected_tag_ids) # IDs de los tags actuales

@app.route('/item/delete/<int:item_id>', methods=['POST'])
def delete_item(item_id):
    item, _ = db.get_item_details(item_id) # Para obtener el box_id y el nombre
    if item:
        box_id = item['box_id']
        item_name = item['name']
        try:
            db.delete_item(item_id)
            flash(f'Ítem "{item_name}" eliminado.', 'success')
        except Exception as e:
            flash(f'Error al eliminar ítem: {e}', 'error')
        # Redirigir a la caja a la que pertenecía
        return redirect(url_for('box_detail', box_id=box_id))
    else:
        flash(f'Ítem con ID {item_id} no encontrado para eliminar.', 'error')
        return redirect(url_for('index')) # O a donde tenga sentido


# --- Rutas para Ubicaciones y Tags (Ejemplo básico) ---
# Se podrían crear rutas similares a las de cajas/items para gestionarlas
@app.route('/manage/locations', methods=['GET', 'POST'])
def manage_locations():
    if request.method == 'POST':
        # Añadir nueva ubicación
        name = request.form.get('name')
        if name:
            db.add_location(name)
            flash(f'Ubicación "{name}" añadida.', 'success')
            return redirect(url_for('manage_locations'))
        
        # Eliminar ubicación
        delete_id = request.args.get('delete', type=int)
        if delete_id:
            db.delete_location(delete_id)
            flash('Ubicación eliminada.', 'success')
            return redirect(url_for('manage_locations'))
        
        # Modificar ubicación
        edit_id = request.args.get('edit', type=int)
        new_name = request.form.get('new_name')
        if edit_id and new_name:
            db.update_location(edit_id, new_name)
            flash('Ubicación modificada.', 'success')
            return redirect(url_for('manage_locations'))
    
    # GET
    locations = db.get_locations()
    return render_template('manage_list.html', items=locations, item_type='Ubicación')

@app.route('/manage/tags', methods=['GET', 'POST'])
def manage_tags():
    if request.method == 'POST':
        # Añadir nuevo tag
        name = request.form.get('name')
        if name:
            db.add_tag(name)
            flash(f'Tag "{name}" añadido.', 'success')
            return redirect(url_for('manage_tags'))
        
        # Eliminar tag
        delete_id = request.args.get('delete', type=int)
        if delete_id:
            db.delete_tag(delete_id)
            flash('Tag eliminado.', 'success')
            return redirect(url_for('manage_tags'))
        
        # Modificar tag
        edit_id = request.args.get('edit', type=int)
        new_name = request.form.get('new_name')
        if edit_id and new_name:
            db.update_tag(edit_id, new_name)
            flash('Tag modificado.', 'success')
            return redirect(url_for('manage_tags'))
    
    # GET
    tags = db.get_tags()
    return render_template('manage_list.html', items=tags, item_type='Tag')

# Endpoint para resumen rápido de caja
@app.route('/api/box_summary/<int:box_id>')
def api_box_summary(box_id):
    box = db.get_box_details(box_id)
    if not box:
        return jsonify({'error': 'Caja no encontrada'}), 404
    items = db.get_items_in_box(box_id)
    return jsonify({
        'box': {'id': box['id'], 'name': box['name']},
        'items': [{'id': item['id'], 'name': item['name']} for item in items]
    })

# Endpoint para detalles rápidos de ítem
@app.route('/api/item_details/<int:item_id>')
def api_item_details(item_id):
    item, tag_ids = db.get_item_details(item_id)
    if not item:
        return jsonify({'error': 'Ítem no encontrado'}), 404
    tags = db.get_tags_by_ids(tag_ids)
    # Obtener ubicación del ítem
    location_name = None
    box_id = None
    if item['box_id']:
        box = db.get_box_details(item['box_id'])
        if box:
            location_name = box['location_name'] or box['location_text'] or None
            box_id = box['id']
    return jsonify({
        'id': item['id'],
        'name': item['name'],
        'description': item['description'],
        'image_path': item['image_path'],
        'tags': [tag['name'] for tag in tags],
        'location': location_name,
        'box_id': box_id
    })

# --- Punto de Entrada ---
if __name__ == '__main__':
    print("Database initialization check:")
    db.initialize_database() # Asegurarse de que la BD y carpetas existen
    print(f"Serving images from: {os.path.abspath(app.config['UPLOAD_FOLDER'])}")
    
    # Abrir el navegador solo en el proceso principal, no en el del reloader de Flask.
    # Esto evita que se abra una segunda pestaña al recargar por cambios.
    if not os.environ.get('WERKZEUG_RUN_MAIN'):
        Timer(1, open_browser).start()

    # Ejecutar en modo debug para desarrollo (recarga automática, mensajes de error detallados)
    # Para acceso desde el teléfono, usa host='0.0.0.0'
    # ¡ADVERTENCIA! '0.0.0.0' hace el servidor accesible desde CUALQUIER IP en tu red.
    # Asegúrate de que tu red es segura si usas esto.
    app.run(debug=True, host='0.0.0.0', port=5000)
    # Para solo local: app.run(debug=True, port=5000)