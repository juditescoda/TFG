import os
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QTableWidget, QTableWidgetItem,
                              QHeaderView, QAbstractItemView, QMessageBox)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont

DIALOG_QSS = """
    QDialog { background-color: #F8F6FA; }
    QTableWidget {
        background-color: white;
        border: 1px solid #DED8E6;
        border-radius: 8px;
        gridline-color: #EDE8F2;
        font-size: 13px;
    }
    QTableWidget::item { padding: 6px 10px; }
    QTableWidget::item:selected {
        background-color: #685785;
        color: white;
    }
    QHeaderView::section {
        background-color: #EDE8F2;
        color: #555;
        font-weight: bold;
        font-size: 12px;
        padding: 6px 10px;
        border: none;
        border-bottom: 1px solid #DED8E6;
    }
    QPushButton {
        border-radius: 8px;
        padding: 7px 18px;
        font-size: 13px;
        font-weight: bold;
    }
    QPushButton#BtnOpen {
        background-color: #685785;
        color: white;
    }
    QPushButton#BtnOpen:hover { background-color: #7B6899; }
    QPushButton#BtnOpen:disabled { background-color: #CCCCCC; color: #999; }
    QPushButton#BtnDelete {
        background-color: #C82828;
        color: white;
    }
    QPushButton#BtnDelete:hover { background-color: #E03030; }
    QPushButton#BtnDelete:disabled { background-color: #CCCCCC; color: #999; }
    QPushButton#BtnCancel {
        background-color: #EDE8F2;
        color: #555;
    }
    QPushButton#BtnCancel:hover { background-color: #DED8E6; }
"""

_COLS = ["Nom", "Última modificació", "Partitura", "Progrés"]


class SessionDialog(QDialog):
    """
    Diàleg per seleccionar o eliminar sessions existents.
    Retorna l'ID de la sessió seleccionada en `selected_session_id`.
    """

    def __init__(self, sessions: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Reprendre Sessió")
        self.setMinimumSize(680, 420)
        self.setStyleSheet(DIALOG_QSS)
        self._sessions = sessions          # llista de dicts de BD
        self.selected_session_id: int | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # Títol
        lbl_title = QLabel("Sessions desades")
        lbl_title.setStyleSheet("font-size: 18px; font-weight: bold; color: #685785;")
        layout.addWidget(lbl_title)

        if not sessions:
            lbl_empty = QLabel("No hi ha cap sessió desada.")
            lbl_empty.setStyleSheet("color: #888; font-size: 13px;")
            lbl_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(lbl_empty, 1)
        else:
            # Taula de sessions
            self.table = QTableWidget(len(sessions), len(_COLS))
            self.table.setHorizontalHeaderLabels(_COLS)
            self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
            self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
            self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
            self.table.verticalHeader().setVisible(False)
            self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
            self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            self.table.setAlternatingRowColors(True)
            self.table.setStyleSheet(self.table.styleSheet() +
                "QTableWidget { alternate-background-color: #F5F2F9; }")

            self._populate_table()

            self.table.cellDoubleClicked.connect(self._on_double_click)
            self.table.itemSelectionChanged.connect(self._on_selection_changed)
            layout.addWidget(self.table, 1)

        # Botons
        btn_row = QHBoxLayout()

        self.btn_delete = QPushButton("Eliminar")
        self.btn_delete.setObjectName("BtnDelete")
        self.btn_delete.setEnabled(False)
        self.btn_delete.clicked.connect(self._on_delete)

        btn_cancel = QPushButton("Cancel·lar")
        btn_cancel.setObjectName("BtnCancel")
        btn_cancel.clicked.connect(self.reject)

        self.btn_open = QPushButton("Obrir sessió")
        self.btn_open.setObjectName("BtnOpen")
        self.btn_open.setEnabled(False)
        self.btn_open.clicked.connect(self._on_open)

        btn_row.addWidget(self.btn_delete)
        btn_row.addStretch()
        btn_row.addWidget(btn_cancel)
        btn_row.addSpacing(8)
        btn_row.addWidget(self.btn_open)
        layout.addLayout(btn_row)

    def _populate_table(self):
        for row, s in enumerate(self._sessions):
            nom  = QTableWidgetItem(s.get('nom', '—'))
            nom.setFont(QFont("", -1, QFont.Weight.Bold))

            data_raw = s.get('data_modificacio') or s.get('data_creacio', '')
            data = QTableWidgetItem(str(data_raw)[:16])
            data.setForeground(QColor("#666"))

            xml_path = s.get('ruta_musicxml', '')
            xml_name = QTableWidgetItem(os.path.basename(xml_path) if xml_path else '—')
            xml_name.setToolTip(xml_path)

            total    = s.get('total_elements', 0) or 0
            revisats = s.get('elements_revisats', 0) or 0
            if total > 0:
                pct = int(revisats / total * 100)
                progres_text = f"{pct}%  ({revisats}/{total})"
            else:
                progres_text = "—"
            progres = QTableWidgetItem(progres_text)
            progres.setForeground(QColor("#1A7A1A" if total and revisats == total else "#555"))

            for col, item in enumerate([nom, data, xml_name, progres]):
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
                self.table.setItem(row, col, item)

        self.table.resizeRowsToContents()

    def _selected_row(self) -> int | None:
        rows = self.table.selectedItems()
        if not rows:
            return None
        return self.table.currentRow()

    def _on_selection_changed(self):
        has_sel = self._selected_row() is not None
        self.btn_open.setEnabled(has_sel)
        self.btn_delete.setEnabled(has_sel)

    def _on_double_click(self, row: int, _col: int):
        self._accept_row(row)

    def _on_open(self):
        row = self._selected_row()
        if row is not None:
            self._accept_row(row)

    def _accept_row(self, row: int):
        self.selected_session_id = self._sessions[row]['id']
        self.accept()

    def _on_delete(self):
        row = self._selected_row()
        if row is None:
            return
        s = self._sessions[row]
        reply = QMessageBox.question(
            self, "Eliminar sessió",
            f"Vols eliminar la sessió «{s.get('nom', '')}»?\n"
            "Aquesta acció no es pot desfer.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            # Emetem un flag especial: ID negatiu per indicar eliminació
            self.selected_session_id = -(s['id'])
            self.accept()
