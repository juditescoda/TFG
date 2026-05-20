from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem, QLabel, QPushButton
from PyQt6.QtGui import QColor, QBrush
from PyQt6.QtCore import Qt, pyqtSignal

CARD_QSS = """
    QWidget#ErrorCard {
        border-radius: 10px;
        margin: 5px;
        padding: 10px;
    }
    QLabel#CardTitle {
        font-weight: bold;
        font-size: 14px;
        color: #333333;
    }
    QLabel#CardText {
        font-size: 12px;
        color: #555555;
    }
    QPushButton#ViewBtn {
        background-color: rgba(0, 0, 0, 0.4);
        color: white;
        border-radius: 12px;
        padding: 5px 15px;
        font-weight: bold;
        border: none;
    }
    QPushButton#ViewBtn:hover {
        background-color: rgba(0, 0, 0, 0.6);
    }
"""

class ErrorCardWidget(QWidget):
    view_clicked = pyqtSignal(int)
    
    def __init__(self, element, parent=None):
        super().__init__(parent)
        self.setObjectName("ErrorCard")
        self.setStyleSheet(CARD_QSS)
        self.element_id = element['id']
        
        if element['estat'] == 'corregit':
            self.setStyleSheet(self.styleSheet() + "\nQWidget#ErrorCard { background-color: #90EE90; }") 
        elif element['estat'] == 'confirmat':
            self.setStyleSheet(self.styleSheet() + "\nQWidget#ErrorCard { background-color: #6495ED; }") 
        else:
            self.setStyleSheet(self.styleSheet() + "\nQWidget#ErrorCard { background-color: #F05A5A; }") 
            
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 10, 15, 10)
        
        lbl_subtitle = QLabel(f"Compàs {element.get('compas', '?')}, pentagrama {element.get('pentagrama', '?')}, posició {element.get('posicio', '?')}")
        lbl_subtitle.setObjectName("CardText")
        
        lbl_title = QLabel(f"Nota detectada: {element.get('valor_original', '?')}")
        lbl_title.setObjectName("CardTitle")
        
        bot_layout = QHBoxLayout()
        lbl_conf = QLabel(f"Confiança: {int(element.get('confianca_omr', 0)*100)}%")
        lbl_conf.setObjectName("CardText")
        
        btn_view = QPushButton("Veure'l")
        btn_view.setObjectName("ViewBtn")
        btn_view.clicked.connect(lambda: self.view_clicked.emit(self.element_id))
        
        bot_layout.addWidget(lbl_conf)
        bot_layout.addStretch()
        bot_layout.addWidget(btn_view)
        
        layout.addWidget(lbl_subtitle)
        layout.addWidget(lbl_title)
        layout.addLayout(bot_layout)

class ErrorPanel(QWidget):
    error_selected = pyqtSignal(int)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        
        self.header_layout = QHBoxLayout()
        self.title_label = QLabel("Errors")
        self.title_label.setStyleSheet("font-size: 24px; font-weight: bold; color: #766099;")
        self.header_layout.addStretch()
        self.header_layout.addWidget(self.title_label)
        self.header_layout.addStretch()
        
        self.layout.addLayout(self.header_layout)
        
        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet("QListWidget { border: none; background-color: #DED8E6; border-radius: 5px; } QListWidget::item:selected { background: transparent; }")
        self.layout.addWidget(self.list_widget, 1)
        
    def populate_errors(self, elements: list):
        self.list_widget.clear()
        
        for el in elements:
            if el['estat'] != 'validat':
                card = ErrorCardWidget(el)
                card.view_clicked.connect(self.error_selected.emit)
                
                item = QListWidgetItem()
                item.setSizeHint(card.sizeHint())
                self.list_widget.addItem(item)
                self.list_widget.setItemWidget(item, card)
