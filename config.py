import os
from pathlib import Path

# Paths base del projecte
BASE_DIR = Path(__file__).resolve().parent
DB_DIR = BASE_DIR / 'db'
DB_PATH = DB_DIR / 'omr_validator.db'
SCHEMA_PATH = DB_DIR / 'schema.sql'

# Configuració de MuseScore
# Ruta per defecte en Windows
MUSESCORE_PATH = os.environ.get('MUSESCORE_PATH', r"C:\Program Files\MuseScore 4\bin\MuseScore4.exe")

# Còpies de treball per sessió (MuseScore edita aquí)
SESSION_FILES_DIR = DB_DIR / 'session_files'
SESSION_FILES_DIR.mkdir(exist_ok=True)

# Directoris temporals i de sortida per a la generació d'SVG
TEMP_DIR = BASE_DIR / 'temp'
TEMP_DIR.mkdir(exist_ok=True)
