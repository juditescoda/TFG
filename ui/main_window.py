import os
from PyQt6.QtWidgets import QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QSplitter, QFileDialog, QMessageBox, QPushButton, QLabel
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from ui.image_panel import ImagePanel
from ui.score_panel import ScorePanel
from ui.error_panel import ErrorPanel
from backend.session_manager import SessionManager
from backend.omr_json_parser import OMRJsonParser
from backend.validation_engine import ValidationEngine
from backend.token_converter import TokenToMusicXML

GLOBAL_QSS = """
    QMainWindow { background-color: #F8F6FA; }
    #HeaderBar { background-color: #ECE8F0; border-bottom: 2px solid #DED8E6; }
    #ToolBar { background-color: #685785; border-radius: 12px; margin: 10px; }
    QPushButton.ToolBarBtn { background: transparent; color: white; border: none; padding: 5px 15px; font-size: 14px; }
    QPushButton.ToolBarBtn:hover { background-color: #7B6899; border-radius: 8px; }
    QLabel.StatusLabel { color: white; font-size: 14px; margin-right: 20px; }
    QLabel.TitleLabel { color: #4A3B69; font-size: 24px; font-weight: bold; padding: 10px; }
    QSplitter::handle { background-color: #DED8E6; width: 2px; }
"""

class MainWindow(QMainWindow):
    def __init__(self, db_manager):
        super().__init__()
        self.setWindowTitle("Validació OMR")
        
        # Carregar l'icona (logo personalitzat)
        icon_path = os.path.join(os.path.dirname(__file__), '..', 'assets', 'logo.png')
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
            
        self.resize(1450, 900)
        self.setStyleSheet(GLOBAL_QSS)
        
        self.db_manager = db_manager
        self.session_manager = SessionManager(db_manager)
        self.validation_engine = ValidationEngine()
        
        self.setup_ui()
        
    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        # Eliminat el HeaderBar redundant (ja apareix a la barra de Windows)
        
        toolbar_container = QWidget()
        toolbar_layout = QHBoxLayout(toolbar_container)
        toolbar_layout.setContentsMargins(20, 0, 20, 0)
        
        self.toolbar_widget = QWidget()
        self.toolbar_widget.setObjectName("ToolBar")
        tb_h_layout = QHBoxLayout(self.toolbar_widget)
        tb_h_layout.setContentsMargins(10, 5, 10, 5)
        
        btn_new = QPushButton("Nova Sessió")
        btn_save = QPushButton("Desar Sessió")
        btn_load = QPushButton("Reprendre Sessió")
        
        for btn in [btn_new, btn_save, btn_load]:
            btn.setProperty("class", "ToolBarBtn")
            tb_h_layout.addWidget(btn)
            
        btn_new.clicked.connect(self.new_session) 
            
        tb_h_layout.addStretch()
        
        self.lbl_partitura = QLabel("Partitura: NomPartitura")
        self.lbl_partitura.setProperty("class", "StatusLabel")
        self.lbl_estat = QLabel("Estat: 0% validat")
        self.lbl_estat.setProperty("class", "StatusLabel")
        
        tb_h_layout.addWidget(self.lbl_partitura)
        tb_h_layout.addWidget(self.lbl_estat)
        
        toolbar_layout.addWidget(self.toolbar_widget)
        main_layout.addWidget(toolbar_container)
        
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.image_panel = ImagePanel()
        self.score_panel = ScorePanel()
        self.error_panel = ErrorPanel()
        
        self.splitter.addWidget(self.image_panel)
        self.splitter.addWidget(self.score_panel)
        self.splitter.addWidget(self.error_panel)
        self.splitter.setSizes([400, 750, 300])
        
        columns_container = QWidget()
        cols_layout = QVBoxLayout(columns_container)
        cols_layout.setContentsMargins(20, 10, 20, 20)
        cols_layout.addWidget(self.splitter)
        
        main_layout.addWidget(columns_container, 1)
        self.error_panel.error_selected.connect(self.on_error_selected)
        
    def new_session(self):
        image_path, _ = QFileDialog.getOpenFileName(self, "1. Selecciona Imatge Original", "", "Images (*.png *.jpg *.jpeg)")
        if not image_path: return
            
        json_path, _ = QFileDialog.getOpenFileName(self, "2. Selecciona Sortida OMR (JSON)", "", "JSON (*.json)")
        if not json_path: return
            
        self.lbl_partitura.setText(f"Processant JSON...")
        self.image_panel.load_image(image_path)
        
        json_parser = OMRJsonParser(json_path)
        if json_parser.load():
            tokens = json_parser.extract_tokens()
            
            converter = TokenToMusicXML(tokens)
            generated_xml_path = converter.generate_musicxml("score_session.musicxml")
            
            errors = self.validation_engine.process_omr_tokens(tokens)
            
            session_id = self.session_manager.create_session("Sessió Nova", image_path, generated_xml_path)
            self.session_manager.save_elements(session_id, errors)
            
            db_elements = self.session_manager.get_session_elements(session_id)
            
            self.error_panel.populate_errors(db_elements)
            self.image_panel.draw_error_boxes(db_elements)
            
            self.lbl_partitura.setText("Partitura Generada")
            self.score_panel.load_musescore(generated_xml_path)
            
        else:
            QMessageBox.critical(self, "Error", "No s'ha pogut parsejar el fitxer JSON OMR.")
            
    def on_error_selected(self, element_id: int):
        self.image_panel.highlight_error(element_id)
