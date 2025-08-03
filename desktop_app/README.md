# Home Inventory Manager

A simple, intuitive, and visually clean desktop application for managing your household inventory. Keep track of items stored in boxes, containers, or different locations within your home. All data is stored **100% locally** on your computer.

**Built with Python and PyQt6.**

## Features

*   **Local Storage:** All inventory data (items, boxes, locations, tags, images) is stored in a local SQLite database (`data/inventory.db`) and image files (`data/images/`). No internet connection required.
*   **Hierarchical Structure:** Organize items within 'boxes' (any container or storage area).
*   **Boxes:** Create, name, describe, and assign locations to boxes.
*   **Items:** Add items to boxes with details like name, description, quantity, and an optional photo.
*   **Locations Management:** Define common locations (e.g., "Garage", "Attic", "Kitchen") for easy assignment and filtering, or use free-text descriptions.
*   **Tags/Categories:** Assign custom tags (e.g., "Electronics", "Winter Clothes", "Important Documents") to items for better organization and searching.
*   **Full CRUD:** Intuitive interface for Creating, Reading, Updating, and Deleting boxes, items, locations, and tags.
*   **Powerful Search:** Quickly find items or boxes by searching names, descriptions, locations, or tags.
*   **Image Support:** Associate photos with items (copies are stored locally).
*   **Data Export:** Export your inventory data to a CSV file for backup or external use.
*   **(Optional) QR Code Generation:** Generate a QR code for each box containing its ID, name, and location. Print and stick it on the physical box for easy identification (requires an external QR scanner app).

## Screenshots

*(Add screenshots of your application here once it's running)*

## Installation

**Prerequisites:**

*   **Python:** Ensure you have Python 3.7 or newer installed. You can download it from [python.org](https://www.python.org/).
*   **pip:** Python's package installer (usually comes with Python).

**Steps:**

1.  **Clone or Download:**
    *   Clone the repository: `git clone <repository-url>`
    *   Or download the source code ZIP and extract it.

2.  **Navigate to Directory:**
    Open a terminal or command prompt and change to the project directory:
    ```bash
    cd path/to/home_inventory
    ```

3.  **Create a Virtual Environment (Recommended):**
    This isolates the project's dependencies.
    ```bash
    python -m venv venv
    ```

4.  **Activate the Virtual Environment:**
    *   **Windows:** `.\venv\Scripts\activate`
    *   **macOS/Linux:** `source venv/bin/activate`
    You should see `(venv)` at the beginning of your terminal prompt.

5.  **Install Dependencies:**
    Install the required Python packages listed in `requirements.txt`:
    ```bash
    pip install -r requirements.txt
    ```

## Running the Application

Make sure your virtual environment is activated. Then, run the main script:

```bash
python main.py
```

The application window should appear. The database file (`inventory.db`) and the `images` folder will be created automatically inside a `data` sub-directory within the project folder upon first run if they don't exist.

## Usage Guide

1.  **Manage Locations (Optional but Recommended):** Go to `Edit -> Manage Locations...` to add common places where you store things (e.g., "Garage", "Kitchen Pantry", "Bedroom Closet").
2.  **Manage Tags (Optional):** Go to `Edit -> Manage Tags...` to create categories for your items (e.g., "Electronics", "Books", "Tools").
3.  **Add a Box:**
    *   Click the "Add Box" button.
    *   Enter a **Name** (required).
    *   Select a predefined **Location** or choose "--- Other ---" and type a specific location description.
    *   Add an optional **Description**.
    *   Click "OK".
4.  **Add an Item:**
    *   Select the box you want to add an item to from the list on the left.
    *   Click the "Add Item to Box" button.
    *   Enter the **Item Name** (required).
    *   Add optional **Description**, **Quantity**, and select **Tags**.
    *   Click "Select Image" to associate a photo (a copy will be saved locally).
    *   Click "OK".
5.  **View/Edit/Delete:**
    *   Select a box or item from the lists/tables.
    *   Use the "Edit" or "Delete" buttons below the respective list/table.
    *   Double-clicking a box or item also opens the edit dialog.
    *   Confirm deletions carefully! Deleting a box deletes all items inside it.
6.  **Search:** Type keywords into the search bar at the top. Results will appear in the right panel. Double-click a search result to jump to that item's box. Click "Clear" or empty the search bar to return to the normal view.
7.  **Filter by Location:** Use the dropdown above the box list to show only boxes in a specific predefined location.
8.  **Export Data:** Go to `File -> Export Data (CSV)...` to save your inventory.
9.  **QR Code:** Select a box and go to `Tools -> Generate QR Code for Box...` to view and save a QR code.

## Future Improvements / TODO

*   Full CSV Import functionality (currently placeholder due to complexity).
*   Thumbnail previews directly in the item list table.
*   More advanced search filtering options (e.g., by date range).
*   Customizable UI themes (Light/Dark).
*   Undo/Redo functionality.
*   Better error handling for file operations (image deletion/copying).
*   Packaging the application into a standalone executable (e.g., using PyInstaller).

## License

*(Choose a license if you wish, e.g., MIT License)*
This project is open source. Feel free to use and modify.