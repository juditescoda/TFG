import subprocess
import logging
from pathlib import Path
from config import MUSESCORE_PATH

logger = logging.getLogger(__name__)

class MuseScoreService:
    """Servei per interactuar amb el CLI de MuseScore 4."""
    
    @staticmethod
    def export_to_svg(input_musicxml: str | Path, output_svg: str | Path) -> bool:
        """Exporta un fitxer MusicXML a format SVG utilitzant el CLI de MuseScore."""
        input_path = Path(input_musicxml).resolve()
        output_path = Path(output_svg).resolve()
        
        if not input_path.exists():
            logger.error(f"Fitxer d'entrada no trobat: {input_path}")
            return False

        output_path.parent.mkdir(parents=True, exist_ok=True)

        command = [MUSESCORE_PATH, "-o", str(output_path), str(input_path)]
        
        try:
            logger.info(f"Executant MuseScore: {' '.join(command)}")
            subprocess.run(command, capture_output=True, text=True, check=True)
            logger.info("Exportació completada correctament.")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"Error exportant a SVG amb MuseScore. Codi de retorn: {e.returncode}")
            logger.error(f"Stderr: {e.stderr}")
            return False
        except FileNotFoundError:
            logger.error(f"No s'ha trobat l'executable de MuseScore a: {MUSESCORE_PATH}")
            return False

    @staticmethod
    def open_in_musescore(input_musicxml: str | Path) -> bool:
        """Obre un fitxer MusicXML directament al GUI de MuseScore per a la seva edició."""
        input_path = Path(input_musicxml).resolve()
        
        if not input_path.exists():
            logger.error(f"Fitxer no trobat: {input_path}")
            return False
            
        command = [MUSESCORE_PATH, str(input_path)]
        
        try:
            subprocess.Popen(command)
            logger.info(f"S'ha obert el MuseScore per al fitxer: {input_path}")
            return True
        except Exception as e:
            logger.error(f"Error a l'obrir MuseScore: {e}")
            return False
