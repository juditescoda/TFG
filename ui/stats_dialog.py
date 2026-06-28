from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QFrame, QProgressBar)
from PyQt6.QtCore import Qt
from db.database import DatabaseManager

STATS_QSS = """
    QDialog { background-color: #F8F6FA; }
    QLabel#Title { font-size: 18px; font-weight: bold; color: #685785; }
    QLabel#StatNum { font-size: 28px; font-weight: bold; }
    QLabel#StatLbl { font-size: 11px; color: #777; }
    QFrame#Card {
        background-color: white;
        border-radius: 10px;
        border: 1px solid #DED8E6;
    }
    QPushButton {
        background-color: #685785; color: white;
        border-radius: 8px; padding: 7px 24px;
        font-size: 13px; font-weight: bold;
    }
    QPushButton:hover { background-color: #7B6899; }
"""


def _stat_card(num: int, label: str, color: str) -> QFrame:
    card = QFrame()
    card.setObjectName("Card")
    card.setFixedWidth(130)
    lay = QVBoxLayout(card)
    lay.setContentsMargins(12, 14, 12, 14)
    lay.setSpacing(4)

    lbl_num = QLabel(str(num))
    lbl_num.setObjectName("StatNum")
    lbl_num.setStyleSheet(f"font-size: 28px; font-weight: bold; color: {color};")
    lbl_num.setAlignment(Qt.AlignmentFlag.AlignCenter)

    lbl_txt = QLabel(label)
    lbl_txt.setObjectName("StatLbl")
    lbl_txt.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl_txt.setWordWrap(True)

    lay.addWidget(lbl_num)
    lay.addWidget(lbl_txt)
    return card


class StatsDialog(QDialog):
    def __init__(self, session_id: int, db_manager: DatabaseManager, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Estadístiques de la sessió")
        self.setMinimumWidth(480)
        self.setStyleSheet(STATS_QSS)

        stats = self._get_stats(db_manager, session_id)
        total    = stats.get('total', 0)
        pendent  = stats.get('pendent', 0)
        corregit = stats.get('corregit', 0)
        confirmat = stats.get('confirmat', 0)
        validat  = stats.get('validat', 0)
        revisats = corregit + confirmat + validat
        pct = int(revisats / total * 100) if total else 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(20)

        lbl_title = QLabel("Estadístiques de la sessió")
        lbl_title.setObjectName("Title")
        layout.addWidget(lbl_title)

        # Barra de progrés
        progress_bar = QProgressBar()
        progress_bar.setRange(0, 100)
        progress_bar.setValue(pct)
        progress_bar.setTextVisible(False)
        progress_bar.setFixedHeight(14)
        progress_bar.setStyleSheet("""
            QProgressBar { background-color: #EDE8F2; border-radius: 6px; border: none; }
            QProgressBar::chunk { background-color: #685785; border-radius: 6px; }
        """)
        layout.addWidget(progress_bar)

        lbl_pct = QLabel(f"{pct}% revisat  —  {revisats} de {total} elements")
        lbl_pct.setStyleSheet("font-size: 13px; color: #555;")
        layout.addWidget(lbl_pct)

        # Targetes de recompte
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(10)
        cards_layout.addWidget(_stat_card(total,    "Total",      "#685785"))
        cards_layout.addWidget(_stat_card(pendent,  "Pendents",   "#9A7ABB"))
        cards_layout.addWidget(_stat_card(corregit, "Corregits",  "#6495ED"))
        cards_layout.addWidget(_stat_card(confirmat,"Correctes",  "#3CA03C"))
        if validat:
            cards_layout.addWidget(_stat_card(validat, "Validats", "#888"))
        layout.addLayout(cards_layout)

        btn_close = QPushButton("Tancar")
        btn_close.clicked.connect(self.accept)
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_row.addWidget(btn_close)
        layout.addLayout(btn_row)

    @staticmethod
    def _get_stats(db: DatabaseManager, session_id: int) -> dict:
        rows = db.fetch_all(
            "SELECT estat, COUNT(*) as n FROM elements WHERE id_sessio = ? GROUP BY estat",
            (session_id,))
        counts = {r['estat']: r['n'] for r in rows}
        counts['total'] = sum(counts.values())
        return counts
