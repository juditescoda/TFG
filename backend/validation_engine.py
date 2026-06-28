import logging
import random
from typing import List, Dict, Any

logger = logging.getLogger(__name__)


class ValidationEngine:
    """Motor de validació: prepara els elements del MusicXML per mostrar-los a l'app."""

    def __init__(self):
        pass

    def process_musicxml_elements(self, elements: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Rep els elements extrets pel parser i afegeix els camps necessaris per a la BD.
        La confiança OMR és aleatòria (placeholder fins que s'integri un motor OMR real).
        """
        processed = []
        for el in elements:
            # Filtrem la referència a l'objecte music21 (no és serialitzable a BD)
            clean = {k: v for k, v in el.items() if k != 'music21_obj'}
            clean.setdefault('confianca_omr', round(random.uniform(0.1, 0.99), 2))
            clean.setdefault('estat', 'pendent')
            clean.setdefault('bbox_imatge_x', 0)
            clean.setdefault('bbox_imatge_y', 0)
            clean.setdefault('bbox_imatge_w', 0)
            clean.setdefault('bbox_imatge_h', 0)
            processed.append(clean)
        logger.info(f"S'han processat {len(processed)} elements.")
        return processed
