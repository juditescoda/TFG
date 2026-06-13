import logging
from typing import List
from music21 import stream, note, clef, duration, layout
from config import TEMP_DIR
import os

logger = logging.getLogger(__name__)

class TokenToMusicXML:
    """Converteix els tokens visuals de l'OMR a un fitxer MusicXML."""
    
    # Mapeig de posicions visuals a notes per a la clau de sol (G-Clef)
    TREBLE_MAP = {
        'L1': 'E4', 'S1': 'F4', 'L2': 'G4', 'S2': 'A4',
        'L3': 'B4', 'S3': 'C5', 'L4': 'D5', 'S4': 'E5',
        'L5': 'F5', 'S5': 'G5'
    }
    
    # Mapeig per la clau de fa (F-Clef)
    BASS_MAP = {
        'L1': 'G2', 'S1': 'A2', 'L2': 'B2', 'S2': 'C3',
        'L3': 'D3', 'S3': 'E3', 'L4': 'F3', 'S4': 'G3',
        'L5': 'A3', 'S5': 'B3'
    }
    
    def __init__(self, tokens: List[str]):
        self.tokens = tokens
        self.score = stream.Score()
        self.part = stream.Part()
        self.current_measure = stream.Measure(number=1)
        self.current_clef = 'G'
        self._measure_number = 1
        
    def generate_musicxml(self, output_filename="generated.musicxml") -> str:
        """Processa els tokens i retorna la ruta al fitxer MusicXML generat."""
        
        for token in self.tokens:
            if "Clef" in token:
                if "G-Clef" in token:
                    self.current_clef = 'G'
                    self.current_measure.append(clef.TrebleClef())
                elif "F-Clef" in token:
                    self.current_clef = 'F'
                    self.current_measure.append(clef.BassClef())
                    
            elif "Rest" in token:
                r = note.Rest()
                if "eighth" in token.lower():
                    r.quarterLength = 0.5
                elif "quarter" in token.lower():
                    r.quarterLength = 1.0
                elif "half" in token.lower():
                    r.quarterLength = 2.0
                self.current_measure.append(r)
                
            elif "notehead" in token:
                parts = token.split('.')
                if len(parts) > 1:
                    pos = parts[1]
                    pitch_str = self.TREBLE_MAP.get(pos, 'C4') if self.current_clef == 'G' else self.BASS_MAP.get(pos, 'C3')
                    
                    n = note.Note(pitch_str)
                    n.quarterLength = 0.5 if "Black" in token else 1.0 
                    
                    self.current_measure.append(n)
                    
            elif "barline" in token:
                # Desa el compàs actual i en comença un de nou amb el número correcte
                self.part.append(self.current_measure)
                self._measure_number += 1
                self.current_measure = stream.Measure(number=self._measure_number)
                
        # Afegim l'últim compàs si té elements
        if len(self.current_measure.elements) > 0:
            self.part.append(self.current_measure)
            
        self.score.append(self.part)
        
        output_path = os.path.join(TEMP_DIR, output_filename)
        self.score.write('musicxml', fp=output_path)
        
        logger.info(f"MusicXML generat a {output_path} ({self._measure_number} compàsos)")
        return output_path

