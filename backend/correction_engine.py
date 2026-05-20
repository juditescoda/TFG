import logging

logger = logging.getLogger(__name__)

class CorrectionEngine:
    """Motor per aplicar correccions als elements musicals un cop validats per l'usuari."""
    
    def __init__(self, db_manager):
        self.db = db_manager
        
    def mark_as_confirmed(self, element_id: int):
        """Marca un element de la BD com a 'confirmat' (no era un error en realitat)."""
        query = "UPDATE elements SET estat = 'confirmat' WHERE id = ?"
        self.db.execute_query(query, (element_id,))
        logger.info(f"Element {element_id} confirmat com a correcte.")
        
    def apply_correction(self, element_id: int, new_value: str, field_modified: str = 'valor_original'):
        """Aplica una correcció, desa el nou valor i canvia l'estat a 'corregit'."""
        
        old_val_query = "SELECT valor_original FROM elements WHERE id = ?"
        row = self.db.fetch_one(old_val_query, (element_id,))
        old_val = row['valor_original'] if row else ""
        
        update_query = """
            UPDATE elements 
            SET valor_corregit = ?, estat = 'corregit' 
            WHERE id = ?
        """
        self.db.execute_query(update_query, (new_value, element_id))
        
        history_query = """
            INSERT INTO canvis (id_element, camp_modificat, valor_anterior, valor_nou)
            VALUES (?, ?, ?, ?)
        """
        self.db.execute_query(history_query, (element_id, field_modified, old_val, new_value))
        
        logger.info(f"Element {element_id} corregit: {old_val} -> {new_value}")
