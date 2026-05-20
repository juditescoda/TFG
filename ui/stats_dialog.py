from PyQt6.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton
from db.database import DatabaseManager

class StatsDialog(QDialog):
    def __init__(self, session_id: int, db_manager: DatabaseManager, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Estadístiques de Validació")
        self.setMinimumWidth(300)
        
        self.session_id = session_id
        self.db = db_manager
        
        layout = QVBoxLayout(self)
        
        stats = self.get_stats()
        total = sum(stats.values())
        
        layout.addWidget(QLabel(f"<b>Total d'elements detectats per revisar:</b> {total}"))
        layout.addWidget(QLabel(f"- Pendents: {stats.get('pendent', 0)}"))
        layout.addWidget(QLabel(f"- Confirmats (falsos errors): {stats.get('confirmat', 0)}"))
        layout.addWidget(QLabel(f"- Corregits: {stats.get('corregit', 0)}"))
        
        btn_close = QPushButton("Tancar")
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close)
        
    def get_stats(self) -> dict:
        query = "SELECT estat, COUNT(*) as count FROM elements WHERE id_sessio = ? GROUP BY estat"
        rows = self.db.fetch_all(query, (self.session_id,))
        return {r['estat']: r['count'] for r in rows}
