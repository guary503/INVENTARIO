# Reglas del Asistente de IA para el Gestor de Inventario del Hogar (Web)

Este documento describe las tecnologías principales y las directrices para el desarrollo de la versión web de la aplicación Gestor de Inventario del Hogar.

## Resumen de la Pila Tecnológica

*   **Lenguaje Backend:** Python
*   **Framework Web:** Flask
*   **Motor de Plantillas:** Jinja2
*   **Base de Datos:** SQLite (base de datos local basada en archivos)
*   **Framework de Estilos Frontend:** Pico.css
*   **Estilos Personalizados:** CSS puro (en `static/css/`)
*   **Interactividad Frontend:** JavaScript Vanilla (en `static/js/`)
*   **Procesamiento de Imágenes:** Librería Pillow (Python Imaging Library)
*   **Generación de Códigos QR:** Librería `qrcode` de Python
*   **Gestión de Dependencias:** `pip` y `requirements.txt`

## Directrices de Uso de Librerías

*   **Flask:** Utiliza Flask para todo el enrutamiento del backend, manejo de solicitudes y procesamiento de datos.
*   **Jinja2:** Todo el contenido HTML dinámico debe ser renderizado usando plantillas Jinja2.
*   **Pico.css:** Aprovecha Pico.css para diseños responsivos básicos, tipografía y elementos comunes de la interfaz de usuario (botones, formularios, tablas).
*   **CSS Personalizado:** Para estilos que van más allá de lo que Pico.css proporciona, o para branding/temas específicos, utiliza archivos CSS personalizados en `static/css/`. Prioriza la sobrescritura de variables o clases de Pico.css cuando sea posible.
*   **JavaScript Vanilla:** Implementa toda la interactividad del frontend (por ejemplo, comportamiento dinámico de formularios, acceso a la cámara, lógica de modales, alternancia de modo oscuro, notificaciones toast) usando JavaScript vanilla. Evita añadir grandes frameworks de frontend a menos que se solicite explícitamente.
*   **Pillow:** Usa la librería Pillow para cualquier tarea de manipulación de imágenes, como redimensionar o convertir formatos, antes de almacenar las imágenes.
*   **`qrcode`:** Utiliza la librería `qrcode` para generar códigos QR basados en datos de cajas o ítems.
*   **SQLite:** Interactúa con la base de datos SQLite usando el módulo `sqlite3` incorporado de Python o un ORM ligero si se introduce uno.
*   **Toasts:** La aplicación ya tiene un sistema de notificación toast personalizado implementado en `templates/base.html`. Usa la función JavaScript `showToast()` para toda la retroalimentación al usuario.