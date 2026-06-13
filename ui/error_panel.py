from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QListWidget,
                              QListWidgetItem, QLabel, QPushButton, QSlider)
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
        self.element_id = element['id']
        self._estat = element['estat']
        self._confidence = element.get('confianca_omr', 0.5)
        self._is_active = False
        self._apply_style()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 10, 15, 10)

        lbl_subtitle = QLabel(
            f"Compàs {element.get('compas', '?')}, "
            f"pentagrama {element.get('pentagrama', '?')}, "
            f"posició {element.get('posicio', '?')}"
        )
        lbl_subtitle.setObjectName("CardText")

        lbl_title = QLabel(f"Nota detectada: {element.get('valor_original', '?')}")
        lbl_title.setObjectName("CardTitle")

        bot_layout = QHBoxLayout()
        lbl_conf = QLabel(f"Confiança: {int(self._confidence * 100)}%")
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

    def _apply_style(self):
        style = CARD_QSS
        if self._estat == 'corregit':
            style += "\nQWidget#ErrorCard { background-color: #90EE90; }"
        elif self._estat == 'confirmat':
            style += "\nQWidget#ErrorCard { background-color: #6495ED; }"
        else:
            style += "\nQWidget#ErrorCard { background-color: #F05A5A; }"

        if self._is_active:
            style += "\nQWidget#ErrorCard { border: 3px solid #FFD700; }"

        self.setStyleSheet(style)

    def set_active(self, active: bool):
        self._is_active = active
        self._apply_style()


class ErrorPanel(QWidget):
    error_selected = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._main_layout = QVBoxLayout(self)
        self._main_layout.setContentsMargins(0, 0, 0, 0)
        self._main_layout.setSpacing(4)

        # Títol centrat
        header_layout = QHBoxLayout()
        self.title_label = QLabel("Errors")
        self.title_label.setStyleSheet("font-size: 24px; font-weight: bold; color: #766099;")
        header_layout.addStretch()
        header_layout.addWidget(self.title_label)
        header_layout.addStretch()
        self._main_layout.addLayout(header_layout)

        # Slider de confiança
        slider_container = QWidget()
        slider_container.setStyleSheet(
            "background-color: #EDE8F2; border-radius: 8px; padding: 4px;")
        slider_layout = QHBoxLayout(slider_container)
        slider_layout.setContentsMargins(10, 4, 10, 4)
        slider_layout.setSpacing(8)

        lbl_slider = QLabel("Confiança màx.:")
        lbl_slider.setStyleSheet("font-size: 11px; color: #555; background: transparent;")

        self.confidence_slider = QSlider(Qt.Orientation.Horizontal)
        self.confidence_slider.setRange(0, 100)
        self.confidence_slider.setValue(50)
        self.confidence_slider.setStyleSheet(
            "QSlider::groove:horizontal { height: 4px; background: #C0B4D0; border-radius: 2px; }"
            "QSlider::handle:horizontal { background: #685785; width: 14px; height: 14px;"
            " margin: -5px 0; border-radius: 7px; }"
            "QSlider::sub-page:horizontal { background: #685785; border-radius: 2px; }"
        )

        self.lbl_pct = QLabel("50%")
        self.lbl_pct.setFixedWidth(32)
        self.lbl_pct.setStyleSheet("font-size: 11px; font-weight: bold; color: #685785; background: transparent;")

        slider_layout.addWidget(lbl_slider)
        slider_layout.addWidget(self.confidence_slider)
        slider_layout.addWidget(self.lbl_pct)
        self._main_layout.addWidget(slider_container)

        # Llista d'errors
        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet(
            "QListWidget { border: none; background-color: #DED8E6; border-radius: 5px; }"
            "QListWidget::item:selected { background: transparent; }"
        )
        self._main_layout.addWidget(self.list_widget, 1)

        self._all_elements: list = []
        self._card_widgets: dict[int, ErrorCardWidget] = {}
        self._active_element_id: int | None = None

        self.confidence_slider.valueChanged.connect(self._on_slider_changed)

    def populate_errors(self, elements: list):
        self._all_elements = elements
        self._active_element_id = None
        self._refresh_list()

    def _refresh_list(self):
        self.list_widget.clear()
        self._card_widgets.clear()
        self._active_element_id = None

        threshold = self.confidence_slider.value() / 100.0

        for el in self._all_elements:
            if el['estat'] == 'validat':
                continue
            if el.get('confianca_omr', 0) > threshold:
                continue

            card = ErrorCardWidget(el)
            card.view_clicked.connect(self._on_card_view_clicked)
            self._card_widgets[el['id']] = card

            item = QListWidgetItem()
            item.setSizeHint(card.sizeHint())
            self.list_widget.addItem(item)
            self.list_widget.setItemWidget(item, card)

    def _on_slider_changed(self, value: int):
        self.lbl_pct.setText(f"{value}%")
        self._refresh_list()

    def _on_card_view_clicked(self, element_id: int):
        if self._active_element_id is not None:
            prev = self._card_widgets.get(self._active_element_id)
            if prev:
                prev.set_active(False)

        self._active_element_id = element_id
        card = self._card_widgets.get(element_id)
        if card:
            card.set_active(True)

        self.error_selected.emit(element_id)
