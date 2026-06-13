import logging
import random
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

class ValidationEngine:
    """Motor per processar les dades OMR i mapejar-les per l'app."""
    
    def __init__(self):
        pass

    def identify_potential_errors(self, parsed_elements: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Antic mètode que simulava errors a partir del MusicXML."""
        pass 

    def process_musicxml_elements(self, elements: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Processa els elements extrets d'un MusicXML i afegeix els camps necessaris per a la BD."""
        processed = []
        for el in elements:
            # Filtrem la referència music21 (no serialitzable)
            clean = {k: v for k, v in el.items() if k != 'music21_obj'}
            clean.setdefault('confianca_omr', round(random.uniform(0.1, 0.99), 2))
            clean.setdefault('estat', 'pendent')
            clean.setdefault('bbox_imatge_x', 0)
            clean.setdefault('bbox_imatge_y', 0)
            clean.setdefault('bbox_imatge_w', 0)
            clean.setdefault('bbox_imatge_h', 0)
            processed.append(clean)
        logger.info(f"S'han processat {len(processed)} elements del MusicXML.")
        return processed

    def process_omr_tokens(self, tokens: List[str]) -> List[Dict[str, Any]]:
        """Converteix la llista de tokens JSON a elements per ser mostrats al panell."""
        elements = []
        
        compas_actual = 1
        posicio_actual = 0.0
        
        for idx, token in enumerate(tokens):
            confianca = random.uniform(0.1, 1.0)
            
            # Considerem 'error' o pendents de revisar aquells amb confiança baixa
            estat = 'pendent' if confianca < 0.6 else 'validat'
            
            posicio_actual += 1.0
            if "barline" in token.lower():
                compas_actual += 1
                posicio_actual = 0.0
                
            element_data = {
                'tipus': 'TokenOMR',
                'compas': compas_actual,
                'pentagrama': 1,
                'posicio': posicio_actual,
                'valor_original': token,
                'confianca_omr': round(confianca, 2),
                'estat': estat,
                # Coordenades i mides simulades temporals
                'bbox_imatge_x': random.randint(50, 400),
                'bbox_imatge_y': random.randint(50, 500),
                'bbox_imatge_w': random.randint(20, 40),
                'bbox_imatge_h': random.randint(30, 60)
            }
            elements.append(element_data)
                
        logger.info(f"S'han processat {len(elements)} elements a partir dels tokens OMR.")
        return elements
