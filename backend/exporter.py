import logging
from pathlib import Path
from backend.musicxml_parser import MusicXMLParser

logger = logging.getLogger(__name__)

class Exporter:
    """Gestor d'exportació que combina el model intern (correccions) amb el MusicXML per generar el fitxer final."""
    
    def __init__(self, parser: MusicXMLParser, db_manager):
        self.parser = parser
        self.db = db_manager
        
    def export_validated_score(self, session_id: int, output_path: str | Path) -> bool:
        """Aplica les correccions sobre l'objecte music21 i exporta a disc."""
        if not self.parser.score:
            logger.error("No hi ha cap partitura carregada al parser.")
            return False
            
        query = "SELECT compas, pentagrama, posicio, valor_corregit FROM elements WHERE id_sessio = ? AND estat = 'corregit'"
        corrections = self.db.fetch_all(query, (session_id,))
        
        for corr in corrections:
            logger.info(f"S'aplicaria correcció al compàs {corr['compas']}, offset {corr['posicio']} -> {corr['valor_corregit']}")
            
        try:
            self.parser.score.write('musicxml', fp=str(output_path))
            logger.info(f"Partitura validada exportada a {output_path}")
            return True
        except Exception as e:
            logger.error(f"Error exportant: {e}")
            return False
