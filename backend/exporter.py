import logging
from pathlib import Path
from music21 import pitch as m21_pitch
from backend.musicxml_parser import MusicXMLParser

logger = logging.getLogger(__name__)


class Exporter:
    """Combina les correccions de la BD amb el MusicXML i genera el fitxer final."""

    def __init__(self, parser: MusicXMLParser, db_manager):
        self.parser = parser
        self.db = db_manager

    def export_validated_score(self, session_id: int, output_path: str | Path) -> bool:
        """Aplica les correccions sobre el score music21 i exporta a disc."""
        if not self.parser.score:
            logger.error("No hi ha cap partitura carregada al parser.")
            return False

        # Obté les correccions: només elements marcats com a 'corregit' amb valor
        rows = self.db.fetch_all(
            """SELECT compas, pentagrama, veu, posicio, valor_corregit
               FROM elements
               WHERE id_sessio = ? AND estat = 'corregit'
                 AND valor_corregit IS NOT NULL AND valor_corregit != ''""",
            (session_id,))

        if rows:
            # Índex (compas, pentagrama, veu, posicio) → nou valor
            correction_map = {
                (r['compas'], r['pentagrama'], r['veu'], float(r['posicio'])): r['valor_corregit']
                for r in rows
            }
            self._apply_corrections(correction_map)
        else:
            logger.info("Cap correcció per aplicar; s'exporta la partitura original validada.")

        try:
            self.parser.score.write('musicxml', fp=str(output_path))
            logger.info(f"Partitura exportada a {output_path}")
            return True
        except Exception as e:
            logger.error(f"Error exportant: {e}")
            return False

    def _apply_corrections(self, correction_map: dict) -> None:
        """Modifica in-place els objectes music21 del score carregat."""
        applied = 0
        elements = self.parser.extract_elements()   # manté refs als objectes reals

        for el in elements:
            key = (el['compas'], el['pentagrama'], el['veu'], el['posicio'])
            if key not in correction_map:
                continue

            nou_valor = correction_map[key].strip()
            m21_obj   = el['music21_obj']
            cls       = m21_obj.classes[0]

            try:
                if cls == 'Note':
                    m21_obj.pitch = m21_pitch.Pitch(nou_valor)
                    applied += 1
                elif cls == 'Chord':
                    # Valor esperat: "C4/E4/G4"
                    parts = [p.strip() for p in nou_valor.split('/')]
                    for i, p_str in enumerate(parts):
                        if i < len(m21_obj.notes):
                            m21_obj.notes[i].pitch = m21_pitch.Pitch(p_str)
                    applied += 1
                # Rests: si l'usuari ha posat "Silenci" no hi ha res a canviar
            except Exception as exc:
                logger.warning(
                    f"No s'ha pogut aplicar '{nou_valor}' a {key}: {exc}")

        logger.info(f"Correccions aplicades: {applied}/{len(correction_map)}")
