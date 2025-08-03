import sys
import os
from PyQt6.QtWidgets import QApplication, QPushButton, QToolBar
from PyQt6.QtGui import QFont, QIcon
from PyQt6.QtCore import Qt
# Import the main window class from its module
from ui.main_windows import MainWindow
import database # Ensure database initialization runs

class DarkModeButton(QPushButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("darkModeButton")
        self.setCheckable(True)
        self.setIcon(QIcon("assets/moon.svg"))
        self.setToolTip("Alternar modo oscuro")
        self.clicked.connect(self.toggle_dark_mode)
        
    def toggle_dark_mode(self, checked):
        if checked:
            self.setIcon(QIcon("assets/sun.svg"))
            self.parent().setProperty("dark-mode", "true")
        else:
            self.setIcon(QIcon("assets/moon.svg"))
            self.parent().setProperty("dark-mode", "false")
        self.parent().style().unpolish(self.parent())
        self.parent().style().polish(self.parent())

def main():
    """Main function to run the application."""
    # Ensure the data directory exists (database module does this, but belt-and-suspenders)
    os.makedirs(database.DATA_DIR, exist_ok=True)
    os.makedirs(database.IMAGES_DIR, exist_ok=True)

    # Create the application instance
    app = QApplication(sys.argv)
    
    try:
        with open("style.qss", "r") as f:
            app.setStyleSheet(f.read())
            print("Stylesheet loaded.")
    except FileNotFoundError:
        print("Stylesheet (Style.qss) not found, using default style.")
        pass
    
    # Create and show the main window
    window = MainWindow()
    
    # Create a toolbar for the dark mode button
    toolbar = QToolBar("Modo Oscuro")
    toolbar.setMovable(False)
    window.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)
    
    # Add dark mode button to the toolbar
    dark_mode_button = DarkModeButton(window)
    toolbar.addWidget(dark_mode_button)
    
    window.show()

    # Start the event loop
    sys.exit(app.exec())

if __name__ == "__main__":
    main()