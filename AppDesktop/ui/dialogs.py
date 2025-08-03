from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QTextEdit, QPushButton,
    QFormLayout, QComboBox, QSpinBox, QFileDialog, QMessageBox, QCheckBox,
    QListWidget, QListWidgetItem, QAbstractItemView, QDialogButtonBox, QWidget
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPixmap, QIcon  # Assuming you have icons
import os
import database as db

# --- Location Dialog ---
class LocationDialog(QDialog):
    """Dialog for adding or editing a location."""
    def __init__(self, location_id=None, parent=None):
        super().__init__(parent)
        self.location_id = location_id
        self.setWindowTitle("Edit Location" if location_id else "Add Location")
        # self.setWindowIcon(QIcon("assets/icons/location_icon.png")) # Add icon path

        layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.name_edit = QLineEdit()
        form_layout.addRow("Location Name:", self.name_edit)

        layout.addLayout(form_layout)

        # Buttons
        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

        if self.location_id:
            self.load_location_data()

    def load_location_data(self):
        # In a real app, you'd fetch the location name by ID here if needed
        # For simplicity, we assume the main window passes the current name if editing
        # This dialog is primarily for adding or renaming (if called with existing name)
        pass # No loading needed if name is passed or it's new

    def get_location_name(self):
        return self.name_edit.text().strip()

    def accept(self):
        name = self.get_location_name()
        if not name:
            QMessageBox.warning(self, "Input Error", "Location name cannot be empty.")
            return

        # Check for duplicates (case-insensitive) before saving
        existing_locations = db.get_locations()
        for loc in existing_locations:
            # If editing, allow saving with the same name if it's the current item's name
            is_current_item = self.location_id and self.location_id == loc['id']
            if loc['name'].lower() == name.lower() and not is_current_item:
                QMessageBox.warning(self, "Duplicate Name", f"A location named '{name}' already exists.")
                return

        super().accept()

# --- Box Dialog ---
class BoxDialog(QDialog):
    """Dialog for adding or editing a box."""
    def __init__(self, box_id=None, parent=None):
        super().__init__(parent)
        self.box_id = box_id
        self.setWindowTitle("Edit Box" if box_id else "Add Box")
        # self.setWindowIcon(QIcon("assets/icons/box_icon.png")) # Add icon path
        self.setMinimumWidth(400)

        self.locations = db.get_locations() # Fetch predefined locations

        layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.name_edit = QLineEdit()
        form_layout.addRow("Box Name*:", self.name_edit)

        # Location Selection
        location_layout = QHBoxLayout()
        self.location_combo = QComboBox()
        self.location_combo.addItem("--- Select Predefined ---", None) # Placeholder
        for loc in self.locations:
            self.location_combo.addItem(loc['name'], loc['id']) # Display name, store ID
        self.location_combo.addItem("--- Other (Specify Below) ---", -1) # Indicator for free text
        self.location_combo.currentIndexChanged.connect(self.toggle_location_text)

        self.location_text_edit = QLineEdit()
        self.location_text_edit.setPlaceholderText("E.g., Garage Shelf Top Left")
        self.location_text_edit.setEnabled(False) # Disabled by default

        location_layout.addWidget(self.location_combo)
        location_layout.addWidget(self.location_text_edit)
        form_layout.addRow("Location:", location_layout)


        self.description_edit = QTextEdit()
        self.description_edit.setPlaceholderText("Optional notes about the box...")
        self.description_edit.setFixedHeight(80)
        form_layout.addRow("Description:", self.description_edit)


        layout.addLayout(form_layout)

        # Buttons
        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

        if self.box_id:
            self.load_box_data()

    def toggle_location_text(self, index):
        """Enable free text location only if 'Other' is selected."""
        selected_data = self.location_combo.itemData(index)
        self.location_text_edit.setEnabled(selected_data == -1)
        if selected_data != -1:
            self.location_text_edit.clear() # Clear free text if predefined is chosen

    def load_box_data(self):
        box = db.get_box_details(self.box_id)
        if box:
            self.name_edit.setText(box['name'])
            self.description_edit.setPlainText(box['description'] or "")

            # Set location
            if box['location_id'] is not None:
                index = self.location_combo.findData(box['location_id'])
                if index >= 0:
                    self.location_combo.setCurrentIndex(index)
                else: # Location might have been deleted, fall back to 'Other'
                    self.location_combo.setCurrentIndex(self.location_combo.findData(-1))
                    self.location_text_edit.setText(box['location_text'] or f"Unknown (ID: {box['location_id']})")
                    self.location_text_edit.setEnabled(True)
            elif box['location_text']:
                self.location_combo.setCurrentIndex(self.location_combo.findData(-1))
                self.location_text_edit.setText(box['location_text'])
                self.location_text_edit.setEnabled(True)
            else:
                self.location_combo.setCurrentIndex(0) # Default to "Select"
                self.location_text_edit.setEnabled(False)
                self.location_text_edit.clear()

    def get_box_data(self):
        name = self.name_edit.text().strip()
        description = self.description_edit.toPlainText().strip()
        location_id = self.location_combo.currentData()
        location_text = self.location_text_edit.text().strip() if self.location_text_edit.isEnabled() else None

        if location_id == -1: # If 'Other' was chosen
            location_id = None # Store NULL in DB for predefined location ID
        elif location_id is None and self.location_combo.currentIndex() == 0: # If "--- Select ---" is chosen
            location_id = None # Treat as no predefined location selected
            location_text = None # And no free text either

        return {
            "name": name,
            "description": description,
            "location_id": location_id,
            "location_text": location_text
        }

    def accept(self):
        data = self.get_box_data()
        if not data["name"]:
            QMessageBox.warning(self, "Input Error", "Box name cannot be empty.")
            return
        # Optional: Add check if location_id is None and location_text is empty
        if data["location_id"] is None and not data["location_text"] and self.location_combo.currentIndex() != 0:
            QMessageBox.warning(self, "Input Error", "Please specify a location name if selecting 'Other'.")
            return

        super().accept()


# --- Item Dialog ---
class ItemDialog(QDialog):
    """Dialog for adding or editing an item."""
    item_saved = pyqtSignal() # Signal emitted when item is saved

    def __init__(self, box_id, item_id=None, parent=None):
        super().__init__(parent)
        self.box_id = box_id
        self.item_id = item_id
        self.current_image_path = None # Store original path from DB
        self.selected_image_path = None # Store path if user selects a NEW file
        self.remove_image_flag = False
        self.all_tags = db.get_tags() # Get all available tags

        self.setWindowTitle(f"Edit Item in Box {box_id}" if item_id else f"Add Item to Box {box_id}")
        # self.setWindowIcon(QIcon("assets/icons/item_icon.png")) # Add icon path
        self.setMinimumWidth(500)

        # Main Layout
        main_layout = QHBoxLayout(self)

        # Left side (Form)
        left_vbox = QVBoxLayout()
        form_layout = QFormLayout()

        self.name_edit = QLineEdit()
        form_layout.addRow("Item Name*:", self.name_edit)

        self.description_edit = QTextEdit()
        self.description_edit.setPlaceholderText("Optional notes, condition, etc.")
        self.description_edit.setFixedHeight(80)
        form_layout.addRow("Description:", self.description_edit)

        self.quantity_spinbox = QSpinBox()
        self.quantity_spinbox.setRange(1, 9999)
        self.quantity_spinbox.setValue(1)
        form_layout.addRow("Quantity:", self.quantity_spinbox)

        # Tags Section
        self.tags_label = QLabel("Tags:")
        self.tags_list_widget = QListWidget()
        self.tags_list_widget.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        self.tags_list_widget.setFixedHeight(100)
        self.populate_tags_list() # Populate with available tags

        tags_button_layout = QHBoxLayout()
        # In a full app, add buttons here to manage tags (add new, edit, delete)
        # which would open another dialog (ManageTagsDialog)

        form_layout.addRow(self.tags_label, self.tags_list_widget)
        form_layout.addRow("", tags_button_layout) # Placeholder for buttons

        left_vbox.addLayout(form_layout)
        main_layout.addLayout(left_vbox, 2) # Give form more space initially

        # Right side (Image)
        right_vbox = QVBoxLayout()
        right_vbox.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.image_label = QLabel("No Image")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setMinimumSize(150, 150)
        self.image_label.setStyleSheet("border: 1px solid #ccc; background-color: #f0f0f0;")
        right_vbox.addWidget(self.image_label)

        image_buttons_layout = QHBoxLayout()
        self.select_image_button = QPushButton("Select Image")
        self.select_image_button.clicked.connect(self.select_image)
        self.remove_image_button = QPushButton("Remove Image")
        self.remove_image_button.clicked.connect(self.remove_image)
        self.remove_image_button.setEnabled(False) # Enabled only if there's an image

        image_buttons_layout.addWidget(self.select_image_button)
        image_buttons_layout.addWidget(self.remove_image_button)
        right_vbox.addLayout(image_buttons_layout)

        main_layout.addLayout(right_vbox, 1) # Give image less space

        # Dialog Buttons (at the bottom, below both columns)
        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)

        # Need to add the main HBox layout first, then the button box below it
        container_widget = QWidget()
        container_widget.setLayout(main_layout)

        final_layout = QVBoxLayout(self)
        final_layout.addWidget(container_widget)
        final_layout.addWidget(self.button_box)


        if self.item_id:
            self.load_item_data()

    def populate_tags_list(self, selected_tag_ids=None):
        """Fills the QListWidget with available tags and selects relevant ones."""
        self.tags_list_widget.clear()
        selected_tag_ids = selected_tag_ids or []
        for tag in self.all_tags:
            item = QListWidgetItem(tag['name'])
            item.setData(Qt.ItemDataRole.UserRole, tag['id']) # Store tag ID
            # Use CheckStateRole for multi-selection behavior
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            if tag['id'] in selected_tag_ids:
                item.setCheckState(Qt.CheckState.Checked)
            else:
                item.setCheckState(Qt.CheckState.Unchecked)
            self.tags_list_widget.addItem(item)

    def get_selected_tag_ids(self):
        """Gets the IDs of the tags checked in the list."""
        selected_ids = []
        for i in range(self.tags_list_widget.count()):
            item = self.tags_list_widget.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                selected_ids.append(item.data(Qt.ItemDataRole.UserRole))
        return selected_ids


    def load_item_data(self):
        item, tag_ids = db.get_item_details(self.item_id)
        if item:
            self.name_edit.setText(item['name'])
            self.description_edit.setPlainText(item['description'] or "")
            self.quantity_spinbox.setValue(item['quantity'] or 1)
            self.current_image_path = item['image_path'] # Store the relative path from DB

            if self.current_image_path:
                full_path = os.path.join(db.IMAGES_DIR, self.current_image_path)
                if os.path.exists(full_path):
                    pixmap = QPixmap(full_path)
                    self.image_label.setPixmap(pixmap.scaled(150, 150,
                                                            Qt.AspectRatioMode.KeepAspectRatio,
                                                            Qt.TransformationMode.SmoothTransformation))
                    self.remove_image_button.setEnabled(True)
                else:
                    self.image_label.setText("Image Missing")
                    self.remove_image_button.setEnabled(False)
                    self.current_image_path = None # Clear if file doesn't exist
            else:
                self.image_label.setText("No Image")
                self.remove_image_button.setEnabled(False)

            # Repopulate tags list and select the correct ones
            self.populate_tags_list(tag_ids)


    def select_image(self):
        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "Select Item Image",
            "", # Start directory (empty means default)
            "Image Files (*.png *.jpg *.jpeg *.bmp *.gif)"
        )
        if filepath:
            self.selected_image_path = filepath # Store the full path of the selected file
            self.remove_image_flag = False # If selecting new, don't remove unless explicit
            pixmap = QPixmap(filepath)
            self.image_label.setPixmap(pixmap.scaled(150, 150, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            self.remove_image_button.setEnabled(True) # Can now remove this selected/displayed image

    def remove_image(self):
        self.image_label.setText("No Image")
        self.image_label.setPixmap(QPixmap()) # Clear pixmap
        self.remove_image_flag = True
        self.selected_image_path = None # Clear any newly selected path
        self.remove_image_button.setEnabled(False)

    def get_item_data(self):
        name = self.name_edit.text().strip()
        description = self.description_edit.toPlainText().strip()
        quantity = self.quantity_spinbox.value()
        tag_ids = self.get_selected_tag_ids()

        return {
            "name": name,
            "description": description,
            "quantity": quantity,
            "image_source_path": self.selected_image_path, # Full path of *new* selection
            "remove_image": self.remove_image_flag,
            "tag_ids": tag_ids
        }

    def accept(self):
        data = self.get_item_data()
        if not data["name"]:
            QMessageBox.warning(self, "Input Error", "Item name cannot be empty.")
            return

        try:
            if self.item_id: # Editing existing item
                db.update_item(
                    self.item_id, data["name"], data["description"], data["quantity"],
                    data["image_source_path"], data["remove_image"], data["tag_ids"]
                )
            else: # Adding new item
                db.add_item(
                    self.box_id, data["name"], data["description"], data["quantity"],
                    data["image_source_path"], data["tag_ids"]
                )
            self.item_saved.emit() # Notify main window to refresh
            super().accept()
        except Exception as e:
             QMessageBox.critical(self, "Database Error", f"Could not save item: {e}")


# --- Manage Locations/Tags Dialog (Generic) ---
class ManageListDialog(QDialog):
    """Generic dialog to manage a list (Locations or Tags)."""
    list_updated = pyqtSignal()

    def __init__(self, item_name_singular, item_name_plural, get_func, add_func, update_func, delete_func, parent=None):
        super().__init__(parent)
        self.item_name_singular = item_name_singular
        self.get_func = get_func
        self.add_func = add_func
        self.update_func = update_func
        self.delete_func = delete_func

        self.setWindowTitle(f"Manage {item_name_plural}")
        # self.setWindowIcon(QIcon(f"assets/icons/{item_name_singular.lower()}_icon.png"))
        self.setMinimumWidth(350)

        layout = QVBoxLayout(self)

        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(self.edit_item)
        layout.addWidget(self.list_widget)

        button_layout = QHBoxLayout()
        self.add_button = QPushButton(f"Add {item_name_singular}")
        self.edit_button = QPushButton(f"Edit Selected")
        self.delete_button = QPushButton(f"Delete Selected")

        self.add_button.clicked.connect(self.add_item)
        self.edit_button.clicked.connect(self.edit_item)
        self.delete_button.clicked.connect(self.delete_item)

        button_layout.addWidget(self.add_button)
        button_layout.addWidget(self.edit_button)
        button_layout.addWidget(self.delete_button)
        layout.addLayout(button_layout)

        self.close_button = QPushButton("Close")
        self.close_button.clicked.connect(self.accept) # Use accept to close
        layout.addWidget(self.close_button)

        self.refresh_list()

    def refresh_list(self):
        self.list_widget.clear()
        items = self.get_func()
        for item in items:
            list_item = QListWidgetItem(item['name'])
            list_item.setData(Qt.ItemDataRole.UserRole, item['id']) # Store ID
            self.list_widget.addItem(list_item)

    def add_item(self):
        # Use the generic LocationDialog structure for input
        dialog = LocationDialog(parent=self) # Re-use this simple dialog
        dialog.setWindowTitle(f"Add New {self.item_name_singular}")
        if dialog.exec():
            name = dialog.get_location_name()
            if name:
                new_id = self.add_func(name)
                if new_id:
                    self.refresh_list()
                    self.list_updated.emit() # Signal that the list changed
                else:
                    QMessageBox.warning(self, "Error", f"Could not add {self.item_name_singular}. It might already exist.")

    def edit_item(self):
        selected_item = self.list_widget.currentItem()
        if not selected_item:
            QMessageBox.warning(self, "Selection Error", f"Please select a {self.item_name_singular} to edit.")
            return

        item_id = selected_item.data(Qt.ItemDataRole.UserRole)
        current_name = selected_item.text()

        dialog = LocationDialog(location_id=item_id, parent=self) # Pass ID for context
        dialog.setWindowTitle(f"Edit {self.item_name_singular}")
        dialog.name_edit.setText(current_name) # Pre-fill current name

        if dialog.exec():
            new_name = dialog.get_location_name()
            if new_name and new_name != current_name:
                success = self.update_func(item_id, new_name)
                if success:
                    self.refresh_list()
                    self.list_updated.emit() # Signal that the list changed
                else:
                    QMessageBox.warning(self, "Error", f"Could not update {self.item_name_singular}. The new name might already exist.")

    def delete_item(self):
        selected_item = self.list_widget.currentItem()
        if not selected_item:
            QMessageBox.warning(self, "Selection Error", f"Please select a {self.item_name_singular} to delete.")
            return

        item_id = selected_item.data(Qt.ItemDataRole.UserRole)
        item_name = selected_item.text()

        confirm = QMessageBox.question(
            self,
            "Confirm Deletion",
            f"Are you sure you want to delete '{item_name}'?\n"
            f"(Boxes using this {self.item_name_singular} will be unassigned."
            f" Items with this {self.item_name_singular} tag will lose the tag.)", # Adjust msg based on type
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if confirm == QMessageBox.StandardButton.Yes:
            self.delete_func(item_id)
            self.refresh_list()
            self.list_updated.emit() # Signal that the list changed