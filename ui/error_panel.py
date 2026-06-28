from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QListWidget,
                              QListWidgetItem, QLabel, QPushButton, QSlider,
                              QAbstractItemView, QInputDialog)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPainterPath, QPen

# Estils ONLY per a etiquetes i botons — el fons de la targeta el pinta paintEvent
CARD_QSS = """
    QLabel#CardTitle {
        font-weight: bold;
        font-size: 14px;
        background: transparent;
    }
    QLabel#CardText {
        font-size: 12px;
        color: #555555;
        background: transparent;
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

_BG = {
    'active':    QColor('#FFE000'),
    'corregit':  QColor('#90EE90'),
    'confirmat': QColor('#6495ED'),
    'pendent':   QColor('#C0A8D8'),   # lila suau, harmònic amb el tema de l'app
}
_BORDER_ACTIVE = QColor('#CC9900')


class ErrorCardWidget(QWidget):
    view_clicked   = pyqtSignal(int)
    estat_changed  = pyqtSignal(int, str, str)   # (element_id, nou_estat, valor_corregit)

    def __init__(self, element, parent=None):
        super().__init__(parent)
        self.setObjectName("ErrorCard")
        self.element_id = element['id']
        self._estat      = element['estat']
        self._confidence = element.get('confianca_omr', 0.5)
        self._is_active  = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 12, 15, 10)
        layout.setSpacing(3)

        veu     = element.get('veu', 1)
        veu_str = f", veu {veu}" if veu and veu > 1 else ""
        lbl_subtitle = QLabel(
            f"Compàs {element.get('compas', '?')}, "
            f"pentagrama {element.get('pentagrama', '?')}"
            f"{veu_str}, "
            f"pos. {element.get('posicio', '?')}"
        )
        lbl_subtitle.setObjectName("CardText")

        _TIPUS = {'Note': 'Nota', 'Rest': 'Silenci', 'Chord': 'Acord'}
        tipus  = element.get('tipus', '')
        if tipus == 'Rest':
            title_text = "Silenci"
        else:
            title_text = f"{_TIPUS.get(tipus, tipus)}: {element.get('valor_original', '?')}"
        self.lbl_title = QLabel(title_text)
        self.lbl_title.setObjectName("CardTitle")

        if veu and veu > 1:
            lbl_veu = QLabel(f"Navegació aproximada (veu {veu})")
            lbl_veu.setStyleSheet(
                "font-size: 10px; color: #8B6914; background-color: #FFF3CD; "
                "border-radius: 4px; padding: 1px 6px;"
            )
            layout.addWidget(lbl_subtitle)
            layout.addWidget(self.lbl_title)
            layout.addWidget(lbl_veu)
        else:
            layout.addWidget(lbl_subtitle)
            layout.addWidget(self.lbl_title)

        # ── Fila inferior: confiança + botons d'acció ──────────────────
        bot_layout = QHBoxLayout()
        lbl_conf = QLabel(f"Confiança: {int(self._confidence * 100)}%")
        lbl_conf.setObjectName("CardText")

        btn_view = QPushButton("Veure'l")
        btn_view.setObjectName("ViewBtn")
        btn_view.clicked.connect(lambda: self.view_clicked.emit(self.element_id))

        self.btn_confirm = QPushButton("✓ Correcte")
        self.btn_confirm.setObjectName("BtnConfirm")
        self.btn_confirm.setFixedHeight(28)
        self.btn_confirm.clicked.connect(self._on_confirmar)

        self.btn_fix = QPushButton("✎ Corregit")
        self.btn_fix.setObjectName("BtnFix")
        self.btn_fix.setFixedHeight(28)
        self.btn_fix.clicked.connect(self._on_corregit)

        self.btn_undo = QPushButton("↩")
        self.btn_undo.setObjectName("BtnUndo")
        self.btn_undo.setFixedHeight(28)
        self.btn_undo.setFixedWidth(30)
        self.btn_undo.setToolTip("Tornar a pendent")
        self.btn_undo.clicked.connect(self._on_desfer)

        bot_layout.addWidget(lbl_conf)
        bot_layout.addStretch()
        bot_layout.addWidget(self.btn_undo)
        bot_layout.addSpacing(4)
        bot_layout.addWidget(self.btn_fix)
        bot_layout.addSpacing(4)
        bot_layout.addWidget(self.btn_confirm)
        bot_layout.addSpacing(6)
        bot_layout.addWidget(btn_view)

        layout.addLayout(bot_layout)

        self.setStyleSheet(CARD_QSS + """
            QPushButton#BtnConfirm {
                background-color: rgba(60,160,60,0.18);
                color: #1A7A1A;
                border: 1px solid rgba(60,160,60,0.4);
                border-radius: 10px;
                padding: 2px 10px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton#BtnConfirm:hover { background-color: rgba(60,160,60,0.32); }
            QPushButton#BtnFix {
                background-color: rgba(100,149,237,0.18);
                color: #2A4A9A;
                border: 1px solid rgba(100,149,237,0.4);
                border-radius: 10px;
                padding: 2px 10px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton#BtnFix:hover { background-color: rgba(100,149,237,0.32); }
            QPushButton#BtnUndo {
                background-color: rgba(0,0,0,0.06);
                color: #666;
                border: 1px solid rgba(0,0,0,0.15);
                border-radius: 10px;
                font-size: 13px;
            }
            QPushButton#BtnUndo:hover { background-color: rgba(0,0,0,0.14); }
        """)
        self._update_action_buttons()

    def _on_confirmar(self):
        self._estat = 'confirmat'
        self._update_action_buttons()
        self.update(); self.repaint()
        self.estat_changed.emit(self.element_id, 'confirmat', '')

    def _on_corregit(self):
        valor_actual = ''
        valor, ok = QInputDialog.getText(
            self, "Valor corregit",
            "Introdueix el valor correcte de l'element:",
            text=valor_actual)
        if not ok:
            return
        self._estat = 'corregit'
        self._update_action_buttons()
        self.update(); self.repaint()
        self.estat_changed.emit(self.element_id, 'corregit', valor.strip())

    def _on_desfer(self):
        self._estat = 'pendent'
        self._update_action_buttons()
        self.update(); self.repaint()
        self.estat_changed.emit(self.element_id, 'pendent', '')

    def _update_action_buttons(self):
        """Mostra/amaga botons segons l'estat actual."""
        pendent = self._estat == 'pendent'
        self.btn_confirm.setVisible(self._estat not in ('confirmat', 'validat'))
        self.btn_fix.setVisible(self._estat not in ('corregit', 'confirmat', 'validat'))
        self.btn_undo.setVisible(not pendent)

    # ── Pintat del fons (bypassa completament les limitacions del stylesheet) ──

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if self._is_active:
            bg = _BG['active']
        else:
            bg = _BG.get(self._estat, _BG['pendent'])

        # Marge de 5 px per deixar espai visual entre targetes
        r = self.rect().adjusted(5, 5, -5, -5)
        path = QPainterPath()
        path.addRoundedRect(r.x(), r.y(), r.width(), r.height(), 10.0, 10.0)
        painter.fillPath(path, bg)

        if self._is_active:
            pen = QPen(_BORDER_ACTIVE, 3)
            painter.setPen(pen)
            painter.drawPath(path)

        painter.end()
        super().paintEvent(event)

    # ── Color del títol segons estat actiu ──

    def _update_title_color(self):
        color = "#2A1800" if self._is_active else "#333333"
        self.lbl_title.setStyleSheet(
            f"font-weight: bold; font-size: 14px; color: {color}; background: transparent;"
        )

    def set_active(self, active: bool):
        self._is_active = active
        self._update_title_color()
        self.update()    # schedula repaint
        self.repaint()   # força repaint immediat


class ErrorPanel(QWidget):
    error_selected = pyqtSignal(int)
    estat_changed  = pyqtSignal(int, str, str)   # (element_id, nou_estat, valor_corregit)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._main_layout = QVBoxLayout(self)
        self._main_layout.setContentsMargins(0, 0, 0, 0)
        self._main_layout.setSpacing(4)

        header_layout = QHBoxLayout()
        self.title_label = QLabel("Errors")
        self.title_label.setStyleSheet("font-size: 24px; font-weight: bold; color: #766099;")
        header_layout.addStretch()
        header_layout.addWidget(self.title_label)
        header_layout.addStretch()
        self._main_layout.addLayout(header_layout)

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
        self.lbl_pct.setStyleSheet(
            "font-size: 11px; font-weight: bold; color: #685785; background: transparent;")

        slider_layout.addWidget(lbl_slider)
        slider_layout.addWidget(self.confidence_slider)
        slider_layout.addWidget(self.lbl_pct)
        self._main_layout.addWidget(slider_container)

        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet(
            "QListWidget { border: none; background-color: #DED8E6; border-radius: 5px; }"
            "QListWidget::item { background: transparent; }"
            "QListWidget::item:selected { background: transparent; }"
        )
        self._main_layout.addWidget(self.list_widget, 1)

        self._all_elements: list = []
        self._card_widgets: dict[int, ErrorCardWidget] = {}
        self._list_items:   dict[int, QListWidgetItem] = {}
        self._active_element_id: int | None = None

        self.confidence_slider.valueChanged.connect(self._on_slider_changed)

    def populate_errors(self, elements: list):
        self._all_elements = elements
        self._active_element_id = None
        self._refresh_list()

    def _refresh_list(self):
        self.list_widget.clear()
        self._card_widgets.clear()
        self._list_items.clear()
        self._active_element_id = None

        threshold = self.confidence_slider.value() / 100.0

        for el in self._all_elements:
            if el['estat'] == 'validat':
                continue
            if el.get('confianca_omr', 0) > threshold:
                continue

            card = ErrorCardWidget(el)
            card.view_clicked.connect(self._on_card_view_clicked)
            card.estat_changed.connect(self._on_card_estat_changed)
            self._card_widgets[el['id']] = card

            item = QListWidgetItem()
            item.setSizeHint(card.sizeHint())
            self.list_widget.addItem(item)
            self.list_widget.setItemWidget(item, card)
            self._list_items[el['id']] = item

    def _on_card_estat_changed(self, element_id: int, nou_estat: str, valor: str):
        """Actualitza _all_elements perquè _refresh_list mantingui l'estat correcte."""
        for el in self._all_elements:
            if el['id'] == element_id:
                el['estat'] = nou_estat
                if valor:
                    el['valor_corregit'] = valor
                break
        self.estat_changed.emit(element_id, nou_estat, valor)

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

        item = self._list_items.get(element_id)
        if item:
            self.list_widget.scrollToItem(
                item, QAbstractItemView.ScrollHint.EnsureVisible)

        self.list_widget.viewport().update()
        self.error_selected.emit(element_id)
