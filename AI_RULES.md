# AI Assistant Rules for Home Inventory Manager (Web)

This document outlines the core technologies and guidelines for developing the web version of the Home Inventory Manager application.

## Tech Stack Overview

*   **Backend Language:** Python
*   **Web Framework:** Flask
*   **Templating Engine:** Jinja2
*   **Database:** SQLite (local file-based database)
*   **Frontend Styling Framework:** Pico.css
*   **Custom Styling:** Pure CSS (in `static/css/`)
*   **Frontend Interactivity:** Vanilla JavaScript (in `static/js/`)
*   **Image Processing:** Pillow (Python Imaging Library)
*   **QR Code Generation:** `qrcode` Python library
*   **Dependency Management:** `pip` and `requirements.txt`

## Library Usage Guidelines

*   **Flask:** Use Flask for all backend routing, request handling, and data processing.
*   **Jinja2:** All dynamic HTML content should be rendered using Jinja2 templates.
*   **Pico.css:** Leverage Pico.css for basic responsive layouts, typography, and common UI elements (buttons, forms, tables).
*   **Custom CSS:** For styling beyond what Pico.css provides, or for specific branding/theming, use custom CSS files in `static/css/`. Prioritize overriding Pico.css variables or classes where possible.
*   **Vanilla JavaScript:** Implement all frontend interactivity (e.g., dynamic form behavior, camera access, modal logic, dark mode toggle, toast notifications) using vanilla JavaScript. Avoid adding large frontend frameworks unless explicitly requested.
*   **Pillow:** Use the Pillow library for any image manipulation tasks, such as resizing or format conversion, before storing images.
*   **`qrcode`:** Utilize the `qrcode` library for generating QR codes based on box or item data.
*   **SQLite:** Interact with the SQLite database using Python's built-in `sqlite3` module or a lightweight ORM if one is introduced.
*   **Toasts:** The application already has a custom toast notification system implemented in `templates/base.html`. Use the `showToast()` JavaScript function for all user feedback.