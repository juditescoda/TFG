import sys
import logging
from PyQt6.QtWidgets import QApplication
from ui.main_window import MainWindow
from db.database import DatabaseManager

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(name)s - %(message)s')

def main():
    app = QApplication(sys.argv)
    
    # Inicialitzar Base de Dades
    db_manager = DatabaseManager()
    db_manager.initialize_db()
    
    # Crear i mostrar finestra principal
    window = MainWindow(db_manager)
    window.show()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
