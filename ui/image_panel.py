from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QGraphicsView, QGraphicsScene, QGraphicsRectItem
from PyQt6.QtGui import QPixmap, QPen, QColor, QWheelEvent
from PyQt6.QtCore import Qt, QRectF

class CustomGraphicsView(QGraphicsView):
    def __init__(self, scene):
        super().__init__(scene)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setRenderHint(self.renderHints().Antialiasing)
        
    def wheelEvent(self, event: QWheelEvent):
        # Zoom amb la roda del ratolí (si fem Ctrl+Roda o simplement roda)
        zoom_in_factor = 1.15
        zoom_out_factor = 1 / zoom_in_factor
        
        if event.angleDelta().y() > 0:
            zoom_factor = zoom_in_factor
        else:
            zoom_factor = zoom_out_factor
            
        self.scale(zoom_factor, zoom_factor)

class ImagePanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        
        self.header_layout = QHBoxLayout()
        self.title_label = QLabel("Imatge")
        self.title_label.setStyleSheet("font-size: 24px; font-weight: bold; color: #766099;")
        
        self.btn_zoom_out = QPushButton("-")
        self.btn_reset = QPushButton("100%")
        self.btn_zoom_in = QPushButton("+")
        
        self.header_layout.addStretch()
        self.header_layout.addWidget(self.title_label)
        self.header_layout.addStretch()
        self.header_layout.addWidget(self.btn_zoom_out)
        self.header_layout.addWidget(self.btn_reset)
        self.header_layout.addWidget(self.btn_zoom_in)
        
        self.layout.addLayout(self.header_layout)
        
        self.scene = QGraphicsScene()
        self.view = CustomGraphicsView(self.scene)
        
        self.layout.addWidget(self.view, 1)
        
        self.current_pixmap = None
        self.pixmap_item = None
        self.rect_items = {}
        
        self.btn_zoom_in.clicked.connect(lambda: self.view.scale(1.2, 1.2))
        self.btn_zoom_out.clicked.connect(lambda: self.view.scale(0.8, 0.8))
        self.btn_reset.clicked.connect(self.reset_zoom)
        
    def reset_zoom(self):
        self.view.resetTransform()
        if self.current_pixmap:
            self.view.fitInView(self.scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
            
    def load_image(self, image_path: str):
        self.scene.clear()
        self.rect_items.clear()
        self.current_pixmap = QPixmap(image_path)
        if not self.current_pixmap.isNull():
            self.pixmap_item = self.scene.addPixmap(self.current_pixmap)
            self.scene.setSceneRect(QRectF(self.current_pixmap.rect()))
            self.view.fitInView(self.scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
            
    def draw_error_boxes(self, elements: list):
        for item in self.rect_items.values():
            self.scene.removeItem(item)
        self.rect_items.clear()
        
        if not self.pixmap_item: return
            
        pen = QPen(QColor(255, 0, 0, 180))
        pen.setWidth(2)
        for el in elements:
            if el['estat'] != 'validat':
                x, y = el.get('bbox_imatge_x', 0), el.get('bbox_imatge_y', 0)
                w, h = el.get('bbox_imatge_w', 0), el.get('bbox_imatge_h', 0)
                if w > 0 and h > 0:
                    rect = QGraphicsRectItem(x, y, w, h)
                    rect.setPen(pen)
                    self.scene.addItem(rect)
                    self.rect_items[el['id']] = rect
                    
    def highlight_error(self, element_id: int):
        base_pen = QPen(QColor(255, 0, 0, 180))
        base_pen.setWidth(2)
        for item in self.rect_items.values(): item.setPen(base_pen)
            
        if element_id in self.rect_items:
            highlight_pen = QPen(QColor(0, 255, 0, 255))
            highlight_pen.setWidth(4)
            item = self.rect_items[element_id]
            item.setPen(highlight_pen)
            self.view.ensureVisible(item)
