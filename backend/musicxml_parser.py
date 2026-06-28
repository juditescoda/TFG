import logging
from pathlib import Path
from typing import List, Dict, Any
from music21 import converter, stream, note, chord

logger = logging.getLogger(__name__)


def _valor_element(elem) -> str:
    """Retorna una descripció llegible de l'element musical."""
    cls = elem.classes[0]
    if cls == 'Note':
        return elem.nameWithOctave          # ex: "C4", "D#5"
    elif cls == 'Chord':
        return '/'.join(n.nameWithOctave for n in elem.notes)  # ex: "C4/E4/G4"
    else:
        return 'Silenci'


class MusicXMLParser:
    """Analitza fitxers MusicXML amb music21 i extreu elements musicals per veu."""

    def __init__(self, file_path: str | Path):
        self.file_path = Path(file_path)
        self.score: stream.Score | None = None

    def load(self) -> bool:
        try:
            if not self.file_path.exists():
                logger.error(f"Fitxer no trobat: {self.file_path}")
                return False
            self.score = converter.parse(self.file_path)
            logger.info(f"MusicXML carregat: {self.file_path}")
            return True
        except Exception as e:
            logger.error(f"Error parsejant el MusicXML: {e}")
            return False

    def extract_elements(self) -> List[Dict[str, Any]]:
        """
        Extreu notes, acords i silencis de cada veu, compàs i pentagrama.

        Cada element inclou el camp 'veu' (número de veu en music21, 1-based)
        per permetre una navegació precisa a MuseScore (la tecla Right avança
        dins d'una sola veu).
        """
        elements = []
        if not self.score:
            return elements

        for part_index, p in enumerate(self.score.parts):
            pentagrama = part_index + 1

            for m in p.getElementsByClass('Measure'):
                compas = m.number

                if m.hasVoices():
                    # Itera per veus explícites
                    for voice_obj in m.voices:
                        try:
                            veu = int(voice_obj.id)
                        except (ValueError, TypeError):
                            veu = 1
                        for elem in voice_obj.notesAndRests:
                            # Exclou notes de gràcia: MuseScore les salta amb Right
                            if hasattr(elem, 'duration') and elem.duration.isGrace:
                                continue
                            elements.append({
                                'tipus':          elem.classes[0],
                                'compas':         compas,
                                'pentagrama':     pentagrama,
                                'veu':            veu,
                                'posicio':        float(elem.offset),
                                'valor_original': _valor_element(elem),
                                'music21_obj':    elem,
                            })
                else:
                    # Mesura sense veus explícites → veu 1
                    for elem in m.notesAndRests:
                        # Exclou notes de gràcia: MuseScore les salta amb Right
                        if hasattr(elem, 'duration') and elem.duration.isGrace:
                            continue
                        elements.append({
                            'tipus':          elem.classes[0],
                            'compas':         compas,
                            'pentagrama':     pentagrama,
                            'veu':            1,
                            'posicio':        float(elem.offset),
                            'valor_original': _valor_element(elem),
                            'music21_obj':    elem,
                        })

        logger.info(f"Extrets {len(elements)} elements del MusicXML.")
        return elements
