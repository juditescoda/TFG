import json
import logging
from pathlib import Path
from typing import List

logger = logging.getLogger(__name__)

class OMRJsonParser:
    """Parser per extreure les seqüències de tokens del JSON generat pel sistema OMR."""
    
    def __init__(self, file_path: str | Path):
        self.file_path = Path(file_path)
        self.raw_data = None
        
    def load(self) -> bool:
        try:
            if not self.file_path.exists():
                logger.error(f"Fitxer JSON no trobat: {self.file_path}")
                return False
                
            with open(self.file_path, 'r', encoding='utf-8') as f:
                self.raw_data = json.load(f)
            logger.info(f"JSON OMR carregat correctament: {self.file_path}")
            return True
        except Exception as e:
            logger.error(f"Error llegint el JSON OMR: {e}")
            return False

    def extract_tokens(self) -> List[str]:
        """Aplana el diccionari per extreure una única llista seqüencial de tokens, ignorant els epsilon."""
        tokens = []
        if not self.raw_data:
            return tokens
            
        # L'estructura esperada és: { "Obra": { "ruta_imatge": ["token1", "epsilon", "token2"] } }
        for obra, linies in self.raw_data.items():
            if isinstance(linies, dict):
                for ruta_linia, llista_tokens in linies.items():
                    if isinstance(llista_tokens, list):
                        for t in llista_tokens:
                            if t != "epsilon":
                                tokens.append(t)
                                
        logger.info(f"S'han extret {len(tokens)} tokens vàlids del JSON.")
        return tokens
