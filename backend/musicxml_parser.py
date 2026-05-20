import logging
from pathlib import Path
from typing import List, Dict, Any
from music21 import converter, stream

logger = logging.getLogger(__name__)

class MusicXMLParser:
    """Lògica per analitzar i extraure informació d'un fitxer MusicXML utilitzant music21."""
    
    def __init__(self, file_path: str | Path):
        self.file_path = Path(file_path)
        self.score: stream.Score | None = None
        
    def load(self) -> bool:
        """Carrega el fitxer MusicXML a memòria."""
        try:
            if not self.file_path.exists():
                logger.error(f"Fitxer no trobat: {self.file_path}")
                return False
                
            self.score = converter.parse(self.file_path)
            logger.info(f"MusicXML carregat correctament: {self.file_path}")
            return True
        except Exception as e:
            logger.error(f"Error parsejant el MusicXML: {e}")
            return False

    def extract_elements(self) -> List[Dict[str, Any]]:
        """Extreu elements musicals clau (notes, silencis, etc.) amb la seva ubicació."""
        elements = []
        if not self.score:
            return elements
            
        for part_index, p in enumerate(self.score.parts):
            for measure_index, m in enumerate(p.getElementsByClass('Measure')):
                for elem in m.notesAndRests:
                    element_data = {
                        'tipus': elem.classes[0], # e.g. 'Note', 'Rest', 'Chord'
                        'compas': m.number,
                        'pentagrama': part_index + 1,
                        'posicio': float(elem.offset),
                        'valor_original': str(elem.name) if hasattr(elem, 'name') else 'Rest',
                        'music21_obj': elem # Referència a l'objecte intern per poder modificar-lo després
                    }
                    elements.append(element_data)
                    
        return elements
