from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QListWidget, QListWidgetItem, QSplitter, QTextBrowser,
    QMessageBox, QTableWidget, QTableWidgetItem, QAbstractItemView, QHeaderView,
    QStatusBar, QFileDialog, QToolBar, QComboBox, QSizePolicy, QScrollArea,
    QGridLayout, QFrame,QDialog
)
from PyQt6.QtGui import QPixmap, QIcon, QAction, QDesktopServices
from PyQt6.QtCore import Qt, QSize, pyqtSignal, QUrl
import os
import database as db
from .dialogs import BoxDialog, ItemDialog, ManageListDialog # Import local dialogs
import csv
import qrcode # For QR code generation
from PIL import Image # To handle QR code image saving with Pillow

# --- Helper Functions ---
def create_icon(icon_name):
    """Creates a QIcon, handling potential missing files."""
    # In a real app, you'd have proper icon files
    # For now, we just return an empty icon if not found
    # path = os.path.join("assets", "icons", icon_name)
    # if os.path.exists(path):
    #     return QIcon(path)
    # else:
    #     print(f"Warning: Icon not found - {icon_name}")
    #     return QIcon()
    return QIcon() # Placeholder

# --- Main Window Class ---
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.current_box_id = None
        self.current_item_id = None
        self.current_location_filter = None # None means 'All Locations'

        self.setWindowTitle("Home Inventory Manager")
        self.setWindowIcon(create_icon("app_icon.png"))
        self.setGeometry(100, 100, 1000, 700) # x, y, width, height

        # Initialize Database
        db.initialize_database()

        # --- Central Widget and Layout ---
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)

        # --- Search Bar ---
        search_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search items, boxes, locations, descriptions, tags...")
        self.search_input.textChanged.connect(self.handle_search)
        self.clear_search_button = QPushButton("Clear")
        self.clear_search_button.clicked.connect(self.clear_search)
        search_layout.addWidget(QLabel("Search:"))
        search_layout.addWidget(self.search_input)
        search_layout.addWidget(self.clear_search_button)
        self.main_layout.addLayout(search_layout)

        # --- Main Content Area (Splitter) ---
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.main_layout.addWidget(self.splitter, 1) # Give splitter stretch factor

        # --- Left Panel (Locations and Boxes) ---
        self.left_panel = QWidget()
        self.left_layout = QVBoxLayout(self.left_panel)
        self.left_layout.setContentsMargins(0,0,0,0)

        # Location Filter
        location_filter_layout = QHBoxLayout()
        location_filter_layout.addWidget(QLabel("Filter by Location:"))
        self.location_filter_combo = QComboBox()
        self.location_filter_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.location_filter_combo.currentIndexChanged.connect(self.filter_boxes_by_location)
        location_filter_layout.addWidget(self.location_filter_combo)
        self.manage_locations_button = QPushButton("Manage")
        self.manage_locations_button.setToolTip("Manage Predefined Locations")
        self.manage_locations_button.clicked.connect(self.open_manage_locations)
        location_filter_layout.addWidget(self.manage_locations_button)
        self.left_layout.addLayout(location_filter_layout)
        self.populate_location_filter() # Initial population

        # Box List
        self.box_list_widget = QListWidget()
        self.box_list_widget.itemSelectionChanged.connect(self.box_selected)
        self.box_list_widget.itemDoubleClicked.connect(self.edit_selected_box)
        self.left_layout.addWidget(self.box_list_widget)


        # Box Buttons
        box_button_layout = QHBoxLayout()
        self.add_box_button = QPushButton(create_icon("add.png"), " Add Box")
        self.add_box_button.clicked.connect(self.add_new_box)
        self.edit_box_button = QPushButton(create_icon("edit.png"), " Edit Box")
        self.edit_box_button.clicked.connect(self.edit_selected_box)
        self.edit_box_button.setEnabled(False)
        self.delete_box_button = QPushButton(create_icon("delete.png"), " Delete Box")
        self.delete_box_button.clicked.connect(self.delete_selected_box)
        self.delete_box_button.setEnabled(False)
        box_button_layout.addWidget(self.add_box_button)
        box_button_layout.addWidget(self.edit_box_button)
        box_button_layout.addWidget(self.delete_box_button)
        self.left_layout.addLayout(box_button_layout)

        self.splitter.addWidget(self.left_panel)


        # --- Right Panel (Items and Details) ---
        self.right_panel = QWidget()
        self.right_layout = QVBoxLayout(self.right_panel)
        self.right_layout.setContentsMargins(5,0,0,0) # Add slight margin

        # Currently Selected Box Info
        self.current_box_label = QLabel("Selected Box: None")
        # En MainWindow.__init__ (right_panel section)
        # ... después de current_box_label ...
        self.box_description_label = QLabel(self.tr("Box Description:")) # Etiqueta
        self.box_description_display = QTextBrowser()
        self.box_description_display.setReadOnly(True)
        self.box_description_display.setFixedHeight(60) # Ajusta altura
        self.box_description_display.setVisible(False) # Ocultar al inicio
        self.right_layout.addWidget(self.box_description_label)
        self.right_layout.addWidget(self.box_description_display)
        # ... antes de item_table_widget ...
        font = self.current_box_label.font()
        font.setBold(True)
        self.current_box_label.setFont(font)
        self.right_layout.addWidget(self.current_box_label)

        # Items Table / Search Results
        self.item_table_widget = QTableWidget()
        self.item_table_widget.setColumnCount(5) # Name, Desc, Qty, Tags, Updated
        self.item_table_widget.setHorizontalHeaderLabels(["Name", "Description", "Qty", "Tags", "Last Updated"])
        self.item_table_widget.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.item_table_widget.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.item_table_widget.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers) # Not editable directly
        self.item_table_widget.verticalHeader().setVisible(False) # Hide row numbers
        self.item_table_widget.horizontalHeader().setStretchLastSection(False)
        self.item_table_widget.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch) # Name
        self.item_table_widget.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch) # Description
        self.item_table_widget.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents) # Qty
        self.item_table_widget.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents) # Tags
        self.item_table_widget.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents) # Updated
        self.item_table_widget.itemSelectionChanged.connect(self.item_selected)
        self.item_table_widget.itemDoubleClicked.connect(self.edit_selected_item)
        self.right_layout.addWidget(self.item_table_widget)


        # Item Buttons
        item_button_layout = QHBoxLayout()
        self.add_item_button = QPushButton(create_icon("add.png"), " Add Item to Box")
        self.add_item_button.clicked.connect(self.add_new_item)
        self.add_item_button.setEnabled(False) # Enabled only when a box is selected
        self.edit_item_button = QPushButton(create_icon("edit.png"), " Edit Item")
        self.edit_item_button.clicked.connect(self.edit_selected_item)
        self.edit_item_button.setEnabled(False)
        self.delete_item_button = QPushButton(create_icon("delete.png"), " Delete Item")
        self.delete_item_button.clicked.connect(self.delete_selected_item)
        self.delete_item_button.setEnabled(False)
        item_button_layout.addWidget(self.add_item_button)
        item_button_layout.addWidget(self.edit_item_button)
        item_button_layout.addWidget(self.delete_item_button)
        item_button_layout.addStretch() # Push buttons left
        self.right_layout.addLayout(item_button_layout)

        # Item Details Area (for selected item) - Using a ScrollArea for potentially long descriptions/tags
        self.item_details_area = QScrollArea()
        self.item_details_area.setWidgetResizable(True)
        self.item_details_area.setFixedHeight(180) # Fixed height for details/image
        self.item_details_widget = QWidget()
        self.item_details_layout = QHBoxLayout(self.item_details_widget) # HBox for text | image
        self.item_details_area.setWidget(self.item_details_widget)
        self.item_details_widget.setVisible(False) # Hide initially

        # Item details text part
        self.item_details_text_widget = QWidget()
        item_details_form_layout = QGridLayout(self.item_details_text_widget) # Use grid for better label alignment

        item_details_form_layout.addWidget(QLabel("<b>Name:</b>"), 0, 0)
        self.detail_item_name = QLabel("N/A")
        item_details_form_layout.addWidget(self.detail_item_name, 0, 1)

        item_details_form_layout.addWidget(QLabel("<b>Quantity:</b>"), 1, 0)
        self.detail_item_quantity = QLabel("N/A")
        item_details_form_layout.addWidget(self.detail_item_quantity, 1, 1)

        item_details_form_layout.addWidget(QLabel("<b>Tags:</b>"), 2, 0)
        self.detail_item_tags = QLabel("N/A")
        self.detail_item_tags.setWordWrap(True)
        item_details_form_layout.addWidget(self.detail_item_tags, 2, 1)

        item_details_form_layout.addWidget(QLabel("<b>Description:</b>"), 3, 0, Qt.AlignmentFlag.AlignTop)
        self.detail_item_desc = QTextBrowser() # Use TextBrowser for potential rich text/links later
        self.detail_item_desc.setReadOnly(True)
        self.detail_item_desc.setOpenExternalLinks(True)
        self.detail_item_desc.setFixedHeight(80) # Limit height
        item_details_form_layout.addWidget(self.detail_item_desc, 3, 1)

        item_details_form_layout.setColumnStretch(1, 1) # Allow column 1 (values) to stretch

        self.item_details_layout.addWidget(self.item_details_text_widget, 2) # Text takes more space

        # Item details image part
        self.detail_item_image = QLabel("No Image")
        self.detail_item_image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.detail_item_image.setFixedSize(150, 150) # Fixed size for consistency
        self.detail_item_image.setStyleSheet("border: 1px solid #ccc; background-color: #f0f0f0;")
        self.item_details_layout.addWidget(self.detail_item_image, 1) # Image takes less space


        self.right_layout.addWidget(self.item_details_area)

        # Search Results Panel (alternative view when searching)
        self.search_results_widget = QWidget()
        self.search_results_layout = QVBoxLayout(self.search_results_widget)
        self.search_results_label = QLabel("Search Results:")
        self.search_results_table = QTableWidget()
        self.search_results_table.setColumnCount(4) # Item Name, Box Name, Location, Qty
        self.search_results_table.setHorizontalHeaderLabels(["Item Name", "Box Name", "Location", "Qty"])
        self.search_results_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.search_results_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.search_results_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.search_results_table.verticalHeader().setVisible(False)
        self.search_results_table.horizontalHeader().setStretchLastSection(False)
        self.search_results_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch) # Item Name
        self.search_results_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch) # Box Name
        self.search_results_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch) # Location
        self.search_results_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents) # Qty
        self.search_results_table.itemDoubleClicked.connect(self.go_to_search_result_item)

        self.search_results_layout.addWidget(self.search_results_label)
        self.search_results_layout.addWidget(self.search_results_table)
        self.search_results_widget.setVisible(False) # Hide initially

        # Add search results widget to the right panel, but manage visibility
        self.right_layout.addWidget(self.search_results_widget)


        self.splitter.addWidget(self.right_panel)
        self.splitter.setSizes([300, 700]) # Initial size ratio for left/right panels


        # --- Status Bar ---
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")

        # --- Menu Bar ---
        self.menu_bar = self.menuBar()
        # File Menu
        file_menu = self.menu_bar.addMenu("&File")
        export_action = QAction(create_icon("export.png"), "&Export Data (CSV)...", self)
        export_action.triggered.connect(self.export_data)
        file_menu.addAction(export_action)
        import_action = QAction(create_icon("import.png"), "&Import Data (CSV)...", self)
        import_action.triggered.connect(self.import_data)
        file_menu.addAction(import_action)
        file_menu.addSeparator()
        exit_action = QAction(create_icon("exit.png"), "E&xit", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # Edit Menu
        edit_menu = self.menu_bar.addMenu("&Edit")
        manage_loc_action = QAction(create_icon("location.png"), "Manage &Locations...", self)
        manage_loc_action.triggered.connect(self.open_manage_locations)
        edit_menu.addAction(manage_loc_action)
        manage_tag_action = QAction(create_icon("tag.png"), "Manage &Tags...", self)
        manage_tag_action.triggered.connect(self.open_manage_tags)
        edit_menu.addAction(manage_tag_action)

        # Tools Menu (for QR code)
        tools_menu = self.menu_bar.addMenu("&Tools")
        self.qr_action = QAction(create_icon("qr_code.png"), "Generate &QR Code for Box...", self)
        self.qr_action.triggered.connect(self.generate_qr_code)
        self.qr_action.setEnabled(False) # Enabled only when a box is selected
        tools_menu.addAction(self.qr_action)

        # Help Menu
        help_menu = self.menu_bar.addMenu("&Help")
        about_action = QAction("About", self)
        about_action.triggered.connect(self.show_about_dialog)
        help_menu.addAction(about_action)


        # Initial data load
        self.refresh_box_list()

    # --- Data Loading and Refreshing ---
    def populate_location_filter(self):
        """Populates the location filter dropdown."""
        self.location_filter_combo.blockSignals(True) # Prevent triggering refresh while populating
        self.location_filter_combo.clear()
        self.location_filter_combo.addItem("All Locations", None) # Special value for 'all'
        locations = db.get_locations()
        for loc in locations:
            self.location_filter_combo.addItem(loc['name'], loc['id'])
        self.location_filter_combo.blockSignals(False)

        # Try to restore previous selection if possible
        if self.current_location_filter is not None:
            index = self.location_filter_combo.findData(self.current_location_filter)
            if index >= 0:
                self.location_filter_combo.setCurrentIndex(index)
            else: # Previous selection might have been deleted
                self.current_location_filter = None # Reset to 'All'
                self.location_filter_combo.setCurrentIndex(0)
        else:
            self.location_filter_combo.setCurrentIndex(0) # Default to 'All'


    def refresh_box_list(self, select_box_id=None):
        """Reloads the list of boxes based on filter and search."""
        self.box_list_widget.clear()
        search_term = self.search_input.text().strip()
        location_id = self.current_location_filter # Use the stored filter

        # If searching, ignore location filter to show all potential matches
        if search_term:
            boxes = db.get_boxes(search_term=search_term)
            self.status_bar.showMessage(f"Showing boxes matching search '{search_term}'")
        else:
            boxes = db.get_boxes(location_id=location_id)
            loc_name = self.location_filter_combo.currentText()
            self.status_bar.showMessage(f"Showing boxes in location: {loc_name}")

        item_to_select = None
        for box in boxes:
            location_str = box['location_name'] or box['location_text'] or "Unassigned"
            display_text = f"{box['name']} ({location_str})"
            list_item = QListWidgetItem(display_text)
            list_item.setData(Qt.ItemDataRole.UserRole, box['id']) # Store box ID
            self.box_list_widget.addItem(list_item)
            if select_box_id and box['id'] == select_box_id:
                item_to_select = list_item

        if item_to_select:
            self.box_list_widget.setCurrentItem(item_to_select)
            # Programmatic selection might not trigger selectionChanged, so call manually
            self.box_selected()
        else:
            # Clear selection if no box is specified or found
            self.box_list_widget.setCurrentItem(None)
            self.box_selected() # Update UI state even with no selection


    def refresh_item_list(self, select_item_id=None):
        """Reloads the list of items for the currently selected box."""
        self.item_table_widget.setRowCount(0) # Clear existing rows
        self.clear_item_details() # Clear details panel
        self.item_details_widget.setVisible(False)

        if self.current_box_id is None:
            self.current_box_label.setText("Selected Box: None")
            self.add_item_button.setEnabled(False)
            self.edit_item_button.setEnabled(False)
            self.delete_item_button.setEnabled(False)
            return

        box = db.get_box_details(self.current_box_id)
        if not box:
            self.current_box_label.setText("Selected Box: Error - Not Found")
            self.add_item_button.setEnabled(False)
            return

        location_str = box['location_name'] or box['location_text'] or "Unassigned"
        self.current_box_label.setText(f"Items in Box: {box['name']} ({location_str})")
        self.add_item_button.setEnabled(True) # Can add items now

        search_term = self.search_input.text().strip()
        items = db.get_items(self.current_box_id, search_term=search_term if search_term else "")

        self.item_table_widget.setRowCount(len(items))
        row_to_select = -1
        for row_index, item in enumerate(items):
            name_item = QTableWidgetItem(item['name'])
            name_item.setData(Qt.ItemDataRole.UserRole, item['id']) # Store item ID

            desc_item = QTableWidgetItem(item['description'] or "")
            qty_item = QTableWidgetItem(str(item['quantity'] or 1))
            tags_item = QTableWidgetItem(item['tags'] or "None") # Display concatenated tags
            updated_item = QTableWidgetItem(item['updated_at'][:16].replace('T', ' ') if item['updated_at'] else 'N/A') # Format date nicely

            self.item_table_widget.setItem(row_index, 0, name_item)
            self.item_table_widget.setItem(row_index, 1, desc_item)
            self.item_table_widget.setItem(row_index, 2, qty_item)
            self.item_table_widget.setItem(row_index, 3, tags_item)
            self.item_table_widget.setItem(row_index, 4, updated_item)

            if select_item_id and item['id'] == select_item_id:
                row_to_select = row_index

        if row_to_select >= 0:
            self.item_table_widget.selectRow(row_to_select)
            # Selection should trigger item_selected via signal

    def clear_item_details(self):
        """Clears the item details panel."""
        self.detail_item_name.setText("N/A")
        self.detail_item_quantity.setText("N/A")
        self.detail_item_tags.setText("N/A")
        self.detail_item_desc.setPlainText("")
        self.detail_item_image.setText("No Image")
        self.detail_item_image.setPixmap(QPixmap()) # Clear image
        self.item_details_widget.setVisible(False)
        self.current_item_id = None
        self.edit_item_button.setEnabled(False)
        self.delete_item_button.setEnabled(False)


    # --- Event Handlers / Slots ---
    def filter_boxes_by_location(self, index):
        """Called when the location filter dropdown changes."""
        location_id = self.location_filter_combo.itemData(index)
        self.current_location_filter = location_id
        self.clear_search(refresh=False) # Clear search when changing filter
        self.refresh_box_list()


    def box_selected(self):
        """Called when a box is selected in the list."""
        selected_items = self.box_list_widget.selectedItems()
        if selected_items:
            self.current_box_id = selected_items[0].data(Qt.ItemDataRole.UserRole)
            self.edit_box_button.setEnabled(True)
            self.delete_box_button.setEnabled(True)
            self.qr_action.setEnabled(True)
            if not self.search_input.text().strip(): # Only refresh items if not in search mode
                self.show_item_view()
                self.refresh_item_list()
            else:
                # Keep search results visible, but enable box actions
                pass
        else:
            self.current_box_id = None
            self.edit_box_button.setEnabled(False)
            self.delete_box_button.setEnabled(False)
            self.qr_action.setEnabled(False)
            if not self.search_input.text().strip():
                self.show_item_view()
                self.refresh_item_list() # This will clear the item list

        # Clear item selection whenever the box changes
        self.item_table_widget.clearSelection()
        self.clear_item_details()


    def item_selected(self):
        """Called when an item is selected in the table."""
        selected_row_indexes = self.item_table_widget.selectionModel().selectedRows()
        if selected_row_indexes:
            selected_row = selected_row_indexes[0].row()
            item_id_widget = self.item_table_widget.item(selected_row, 0) # Name column has ID
            self.current_item_id = item_id_widget.data(Qt.ItemDataRole.UserRole)
            self.edit_item_button.setEnabled(True)
            self.delete_item_button.setEnabled(True)
            self.display_item_details(self.current_item_id)
        else:
            self.current_item_id = None
            self.edit_item_button.setEnabled(False)
            self.delete_item_button.setEnabled(False)
            self.clear_item_details()


    def display_item_details(self, item_id):
        """Fetches and displays details for the selected item."""
        item, tag_ids = db.get_item_details(item_id)
        if not item:
            self.clear_item_details()
            return

        self.detail_item_name.setText(item['name'] or "N/A")
        self.detail_item_quantity.setText(str(item['quantity'] or "1"))
        self.detail_item_desc.setPlainText(item['description'] or "")

        # Get tag names from IDs
        tag_names = []
        if tag_ids:
            all_tags = {tag['id']: tag['name'] for tag in db.get_tags()}
            tag_names = [all_tags.get(tid, f"Unknown Tag ID: {tid}") for tid in tag_ids]
        self.detail_item_tags.setText(", ".join(tag_names) if tag_names else "None")

        # Display image
        if item['image_path']:
            full_path = os.path.join(db.IMAGES_DIR, item['image_path'])
            if os.path.exists(full_path):
                pixmap = QPixmap(full_path)
                self.detail_item_image.setPixmap(pixmap.scaled(self.detail_item_image.size(),
                                                            Qt.AspectRatioMode.KeepAspectRatio,
                                                            Qt.TransformationMode.SmoothTransformation))
            else:
                self.detail_item_image.setText("Image Missing")
                self.detail_item_image.setPixmap(QPixmap())
        else:
            self.detail_item_image.setText("No Image")
            self.detail_item_image.setPixmap(QPixmap())

        self.item_details_widget.setVisible(True)


    def handle_search(self):
        """Performs search when text changes in the search input."""
        search_term = self.search_input.text().strip()
        if len(search_term) >= 1 or len(search_term) == 0: # Search on empty or >= 1 chars
            if search_term:
                self.perform_search(search_term)
            else:
                # Clear search results and refresh normal view
                self.show_item_view()
                # Refresh box list based on current location filter
                self.refresh_box_list()
                # Item list will refresh automatically if a box is selected

    def clear_search(self, refresh=True):
        self.search_input.blockSignals(True)
        self.search_input.clear()
        self.search_input.blockSignals(False)
        self.show_item_view()
        if refresh:
            self.refresh_box_list() # Refresh boxes based on location filter
            # Item list refresh happens via box_selected or lack thereof

    def perform_search(self, term):
        """Executes the search logic and updates the UI."""
        results = db.search_all(term)
        self.show_search_results_view()
        self.search_results_table.setRowCount(0) # Clear previous results

        if not results:
            self.search_results_label.setText(f"Search Results: No items found matching '{term}'")
            return

        self.search_results_label.setText(f"Search Results: {len(results)} item(s) found matching '{term}'")
        self.search_results_table.setRowCount(len(results))

        for row_index, result in enumerate(results):
            item_name_widget = QTableWidgetItem(result['item_name'])
            # Store item ID and box ID for quick navigation on double-click
            item_name_widget.setData(Qt.ItemDataRole.UserRole, {'item_id': result['item_id'], 'box_id': result['box_id']})

            box_name_widget = QTableWidgetItem(result['box_name'])
            location_str = result['location_name'] or result['box_location_text'] or "Unassigned"
            location_widget = QTableWidgetItem(location_str)
            qty_widget = QTableWidgetItem(str(result['quantity'] or 1))

            self.search_results_table.setItem(row_index, 0, item_name_widget)
            self.search_results_table.setItem(row_index, 1, box_name_widget)
            self.search_results_table.setItem(row_index, 2, location_widget)
            self.search_results_table.setItem(row_index, 3, qty_widget)

        # Also filter the box list based on search term
        self.refresh_box_list() # This will use the search term


    def go_to_search_result_item(self, item):
        """Navigates to the box/item when a search result is double-clicked."""
        data = item.data(Qt.ItemDataRole.UserRole)
        if data:
            box_id = data['box_id']
            item_id = data['item_id']

            # Clear search to return to normal view
            self.clear_search(refresh=False) # Don't refresh lists yet

            # Find and select the box in the (now unfiltered) box list
            self.refresh_box_list(select_box_id=box_id) # Refresh lists and select box

            # Box selection should trigger item list refresh, find and select the item
            # We might need to explicitly select the item after the item list refreshes
            # Let's try selecting it directly after refreshing items
            self.refresh_item_list(select_item_id=item_id) # Select item


    def show_item_view(self):
        """Shows the normal item list/details view, hides search results."""
        self.item_table_widget.setVisible(True)
        self.add_item_button.parentWidget().setVisible(True) # Show item buttons layout
        self.item_details_area.setVisible(True)
        self.search_results_widget.setVisible(False)
        self.current_box_label.setVisible(True)


    def show_search_results_view(self):
        """Shows the search results view, hides normal item list/details."""
        self.item_table_widget.setVisible(False)
        self.add_item_button.parentWidget().setVisible(False) # Hide item buttons layout
        self.item_details_area.setVisible(False)
        self.search_results_widget.setVisible(True)
        self.current_box_label.setVisible(False) # Hide 'Items in Box:' label


    # --- CRUD Operations ---
    def add_new_box(self):
        dialog = BoxDialog(parent=self)
        # Re-populate locations just before showing, in case they were managed
        dialog.location_combo.clear()
        dialog.location_combo.addItem("--- Select Predefined ---", None)
        dialog.locations = db.get_locations() # Refresh internal list
        for loc in dialog.locations:
            dialog.location_combo.addItem(loc['name'], loc['id'])
        dialog.location_combo.addItem("--- Other (Specify Below) ---", -1)

        if dialog.exec():
            data = dialog.get_box_data()
            new_box_id = db.add_box(data["name"], data["description"], data["location_id"], data["location_text"])
            self.status_bar.showMessage(f"Box '{data['name']}' added successfully.")
            self.refresh_box_list(select_box_id=new_box_id) # Refresh and select the new box
        else:
            self.status_bar.showMessage("Add box cancelled.")


    def edit_selected_box(self):
        if not self.current_box_id:
            return
        dialog = BoxDialog(box_id=self.current_box_id, parent=self)
        if dialog.exec():
            data = dialog.get_box_data()
            db.update_box(self.current_box_id, data["name"], data["description"], data["location_id"], data["location_text"])
            self.status_bar.showMessage(f"Box '{data['name']}' updated successfully.")
            self.refresh_box_list(select_box_id=self.current_box_id) # Re-select the edited box
        else:
            self.status_bar.showMessage("Edit box cancelled.")

    def delete_selected_box(self):
        if not self.current_box_id:
            return

        box = db.get_box_details(self.current_box_id)
        if not box:
            QMessageBox.critical(self, "Error", "Cannot find box details to delete.")
            return

        confirm = QMessageBox.question(
            self,
            "Confirm Deletion",
            f"Are you sure you want to delete the box '{box['name']}'?\n"
            "ALL items within this box will also be permanently deleted!",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No # Default to No
        )

        if confirm == QMessageBox.StandardButton.Yes:
            try:
                db.delete_box(self.current_box_id)
                self.status_bar.showMessage(f"Box '{box['name']}' and its contents deleted.")
                self.current_box_id = None # Reset selection
                self.refresh_box_list() # Refresh list (box will be gone)
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Could not delete box: {e}")
                self.status_bar.showMessage(f"Error deleting box '{box['name']}'.")


    def add_new_item(self):
        if not self.current_box_id:
            QMessageBox.warning(self, "Action Error", "Please select a box first.")
            return

        dialog = ItemDialog(box_id=self.current_box_id, parent=self)
        # Connect the signal to refresh the list *after* the item is saved
        dialog.item_saved.connect(lambda: self.refresh_item_list())
        dialog.exec() # exec_() is deprecated, use exec()
        # No need to check result, saving is handled inside dialog's accept()


    def edit_selected_item(self):
        if not self.current_item_id:
            # Check if triggered by double-click on table without selection
            selected_row_indexes = self.item_table_widget.selectionModel().selectedRows()
            if not selected_row_indexes:
                QMessageBox.warning(self, "Action Error", "Please select an item to edit.")
                return
            # If there's a selection, proceed using self.current_item_id (set by item_selected)

        if not self.current_box_id or not self.current_item_id:
            QMessageBox.warning(self, "Action Error", "Cannot determine item or box context.")
            return


        dialog = ItemDialog(box_id=self.current_box_id, item_id=self.current_item_id, parent=self)
        # Refresh list when saved, keeping the edited item selected
        dialog.item_saved.connect(lambda item_id=self.current_item_id: self.refresh_item_list(select_item_id=item_id))
        dialog.exec()

    def delete_selected_item(self):
        if not self.current_item_id:
            QMessageBox.warning(self, "Selection Error", "Please select an item to delete.")
            return

        # Get item name for confirmation message
        item_name = "this item"
        selected_row_indexes = self.item_table_widget.selectionModel().selectedRows()
        if selected_row_indexes:
            name_widget = self.item_table_widget.item(selected_row_indexes[0].row(), 0)
            if name_widget:
                item_name = f"item '{name_widget.text()}'"


        confirm = QMessageBox.question(
            self,
            "Confirm Deletion",
            f"Are you sure you want to permanently delete {item_name}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if confirm == QMessageBox.StandardButton.Yes:
            try:
                db.delete_item(self.current_item_id)
                self.status_bar.showMessage("Item deleted successfully.")
                self.current_item_id = None # Reset selection
                self.refresh_item_list() # Refresh list (item will be gone)
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Could not delete item: {e}")
                self.status_bar.showMessage("Error deleting item.")


    # --- Management Dialogs ---
    def open_manage_locations(self):
        dialog = ManageListDialog(
            "Location", "Locations",
            db.get_locations, db.add_location, db.update_location, db.delete_location,
            parent=self
        )
        # Connect signal to update the filter dropdown and box list when locations change
        dialog.list_updated.connect(self.handle_list_update)
        dialog.exec()

    def open_manage_tags(self):
        dialog = ManageListDialog(
            "Tag", "Tags",
            db.get_tags, db.add_tag, db.update_tag, db.delete_tag,
            parent=self
        )
        # Connect signal - might need to refresh item view if tags changed
        dialog.list_updated.connect(self.handle_list_update) # Can use same handler for now
        dialog.exec()

    def handle_list_update(self):
        """Generic handler for when locations or tags are updated."""
        # If locations updated, refresh filter and box list
        self.populate_location_filter()
        self.refresh_box_list(select_box_id=self.current_box_id)
        # If tags updated, potentially refresh item list and details
        if self.current_box_id:
            self.refresh_item_list(select_item_id=self.current_item_id) # Refresh items
            if self.current_item_id:
                self.display_item_details(self.current_item_id) # Refresh details

    # --- Import / Export ---
    def export_data(self):
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Export Inventory Data",
            "home_inventory_export.csv",
            "CSV Files (*.csv)"
        )
        if filename:
            success, message = db.export_to_csv(filename)
            if success:
                QMessageBox.information(self, "Export Successful", message)
                self.status_bar.showMessage("Data exported successfully.")
            else:
                QMessageBox.critical(self, "Export Failed", message)
                self.status_bar.showMessage("Data export failed.")

    def import_data(self):
        # filename, _ = QFileDialog.getOpenFileName(
        #     self,
        #     "Import Inventory Data",
        #     "",
        #     "CSV Files (*.csv)"
        # )
        # if filename:
        #     # !!! Placeholder - Actual import is complex !!!
        #     success, message = db.import_from_csv(filename)
        #     if success:
        #          QMessageBox.information(self, "Import Complete", message + "\nPlease refresh views as needed.")
        #          self.status_bar.showMessage("Data import attempted.")
        #          # Need full refresh
        #          self.handle_list_update()
        #     else:
        #          QMessageBox.warning(self, "Import Not Implemented", message)
        #          self.status_bar.showMessage("Data import skipped.")
        QMessageBox.warning(self,
            "Import Not Implemented",
            "Importing data from CSV is a complex operation and is not fully implemented in this version. "
            "Use the export feature for backups or viewing data externally."
        )


    # --- QR Code Generation ---
    def generate_qr_code(self):
        if not self.current_box_id:
            QMessageBox.warning(self, "No Box Selected", "Please select a box to generate a QR code for.")
            return

        box = db.get_box_details(self.current_box_id)
        if not box:
            QMessageBox.critical(self, "Error", "Could not find details for the selected box.")
            return

        # Data to encode: Simple identifier (e.g., "Box ID: 123 - Box Name")
        qr_data = f"Box ID: {box['id']} - Name: {box['name']}"
        location_str = box['location_name'] or box['location_text'] or "N/A"
        qr_data += f" - Location: {location_str}"

        try:
            qr_img = qrcode.make(qr_data)

            # Display the QR code in a dialog and offer saving
            qr_dialog = QDialog(self)
            qr_dialog.setWindowTitle(f"QR Code for Box: {box['name']}")
            layout = QVBoxLayout(qr_dialog)

            qr_label = QLabel("Scan this code")
            layout.addWidget(qr_label)

            img_temp_path = os.path.join(db.DATA_DIR, "temp_qr.png") # Temp file for display
            qr_img.save(img_temp_path)

            pixmap = QPixmap(img_temp_path)
            qr_image_label = QLabel()
            qr_image_label.setPixmap(pixmap.scaled(250, 250, Qt.AspectRatioMode.KeepAspectRatio))
            layout.addWidget(qr_image_label, alignment=Qt.AlignmentFlag.AlignCenter)

            qr_data_label = QLabel(f"Encoded data: {qr_data}")
            qr_data_label.setWordWrap(True)
            layout.addWidget(qr_data_label)

            save_button = QPushButton("Save QR Code as Image...")
            def save_qr():
                filename, _ = QFileDialog.getSaveFileName(
                    qr_dialog,
                    "Save QR Code",
                    f"box_{box['id']}_qr.png",
                    "PNG Image (*.png)"
                )
                if filename:
                    try:
                        # Use Pillow to save (more reliable formats)
                        pil_img = qr_img.convert("RGB") # Ensure compatibility
                        pil_img.save(filename, "PNG")
                        QMessageBox.information(qr_dialog, "Saved", f"QR Code saved to {filename}")
                    except Exception as e:
                        QMessageBox.critical(qr_dialog, "Save Error", f"Could not save QR code: {e}")

            save_button.clicked.connect(save_qr)
            layout.addWidget(save_button)

            close_button = QPushButton("Close")
            close_button.clicked.connect(qr_dialog.accept)
            layout.addWidget(close_button)

            qr_dialog.exec()

            # Clean up temp file
            if os.path.exists(img_temp_path):
                os.remove(img_temp_path)

        except Exception as e:
            QMessageBox.critical(self, "QR Generation Error", f"Could not generate QR code: {e}")


    # --- Help Dialog ---
    def show_about_dialog(self):
        QMessageBox.about(
            self,
            "About Home Inventory Manager",
            "<b>Home Inventory Manager</b><br>"
            "Version 1.0 (PyQt6)<br><br>"
            "A simple desktop application to manage your household items, "
            "stored locally on your computer.<br><br>"
            "Developed as an example." # Replace with your credits if desired
        )

    # --- Closing ---
    def closeEvent(self, event):
        """Handle application closing."""
        # You could add a confirmation dialog here if needed
        # reply = QMessageBox.question(self, 'Confirm Exit',
        #                              "Are you sure you want to exit?",
        #                              QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        #                              QMessageBox.StandardButton.No)
        # if reply == QMessageBox.StandardButton.Yes:
        #     event.accept()
        # else:
        #     event.ignore()
        event.accept() # Close directly for now