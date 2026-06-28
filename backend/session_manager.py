import logging
from pathlib import Path
from typing import List, Dict, Any
from db.database import DatabaseManager

logger = logging.getLogger(__name__)

class SessionManager:
    """Gestor per crear, desar i reprendre sessions de validació."""
    
    def __init__(self, db: DatabaseManager):
        self.db = db
        self.current_session_id = None
        
    def create_session(self, nom: str, ruta_imatge: str | Path, ruta_musicxml: str | Path) -> int:
        """Crea una nova sessió a la base de dades i retorna el seu ID."""
        query = """
            INSERT INTO sessions (nom, ruta_imatge, ruta_musicxml)
            VALUES (?, ?, ?)
        """
        self.current_session_id = self.db.execute_query(query, (nom, str(ruta_imatge), str(ruta_musicxml)))
        logger.info(f"Sessió creada amb ID: {self.current_session_id}")
        return self.current_session_id
        
    def load_session(self, session_id: int) -> Dict[str, Any] | None:
        """Carrega la informació d'una sessió existent."""
        query = "SELECT * FROM sessions WHERE id = ?"
        row = self.db.fetch_one(query, (session_id,))
        
        if row:
            self.current_session_id = session_id
            return dict(row)
        return None

    def save_elements(self, session_id: int, elements: List[Dict[str, Any]]) -> None:
        """Desa els elements a la base de dades associats a la sessió."""
        query = """
            INSERT INTO elements (
                id_sessio, tipus, compas, pentagrama, veu, posicio,
                valor_original, confianca_omr, estat,
                bbox_imatge_x, bbox_imatge_y, bbox_imatge_w, bbox_imatge_h
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """

        for el in elements:
            params = (
                session_id,
                el['tipus'], el['compas'], el['pentagrama'],
                el.get('veu', 1), el['posicio'],
                el['valor_original'],
                el.get('confianca_omr', 1.0), el.get('estat', 'pendent'),
                el.get('bbox_imatge_x', 0), el.get('bbox_imatge_y', 0),
                el.get('bbox_imatge_w', 0), el.get('bbox_imatge_h', 0),
            )
            self.db.execute_query(query, params)
            
        logger.info(f"S'han desat {len(elements)} elements per a la sessió {session_id}.")
        
    def get_session_elements(self, session_id: int) -> List[Dict[str, Any]]:
        """Recupera tots els elements d'una sessió."""
        query = "SELECT * FROM elements WHERE id_sessio = ?"
        rows = self.db.fetch_all(query, (session_id,))
        return [dict(row) for row in rows]

    def list_sessions(self) -> List[Dict[str, Any]]:
        """Retorna totes les sessions amb recompte d'elements i progrés."""
        query = """
            SELECT s.id, s.nom, s.data_creacio, s.data_modificacio,
                   s.estat_global, s.ruta_imatge, s.ruta_musicxml,
                   COUNT(e.id) AS total_elements,
                   SUM(CASE WHEN e.estat IN ('corregit','confirmat','validat')
                            THEN 1 ELSE 0 END) AS elements_revisats
            FROM sessions s
            LEFT JOIN elements e ON e.id_sessio = s.id
            GROUP BY s.id
            ORDER BY s.data_modificacio DESC
        """
        rows = self.db.fetch_all(query)
        return [dict(row) for row in rows]

    def rename_session(self, session_id: int, new_name: str) -> None:
        """Canvia el nom d'una sessió i actualitza la data de modificació."""
        self.db.execute_query(
            "UPDATE sessions SET nom = ?, data_modificacio = CURRENT_TIMESTAMP WHERE id = ?",
            (new_name, session_id)
        )

    def touch_session(self, session_id: int) -> None:
        """Actualitza la data de modificació d'una sessió."""
        self.db.execute_query(
            "UPDATE sessions SET data_modificacio = CURRENT_TIMESTAMP WHERE id = ?",
            (session_id,)
        )

    def update_element_estat(self, element_id: int, nou_estat: str,
                             valor_corregit: str | None = None) -> None:
        """Actualitza l'estat (i opcionalment el valor corregit) d'un element."""
        if valor_corregit is not None:
            self.db.execute_query(
                "UPDATE elements SET estat = ?, valor_corregit = ? WHERE id = ?",
                (nou_estat, valor_corregit, element_id)
            )
        else:
            self.db.execute_query(
                "UPDATE elements SET estat = ? WHERE id = ?",
                (nou_estat, element_id)
            )
        self.db.execute_query("""
            UPDATE sessions SET data_modificacio = CURRENT_TIMESTAMP
            WHERE id = (SELECT id_sessio FROM elements WHERE id = ?)
        """, (element_id,))

    def delete_session(self, session_id: int) -> None:
        """Elimina una sessió i tots els seus elements (CASCADE)."""
        self.db.execute_query("DELETE FROM sessions WHERE id = ?", (session_id,))
