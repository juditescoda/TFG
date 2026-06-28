import sqlite3
import logging
from pathlib import Path
from config import DB_PATH, SCHEMA_PATH

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DatabaseManager:
    """Gestor de connexions i operacions amb la base de dades SQLite."""
    
    def __init__(self, db_path: str | Path = DB_PATH):
        self.db_path = Path(db_path)
        # Assegurar que el directori de la bd existeix
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
    
    def get_connection(self) -> sqlite3.Connection:
        """Retorna una connexió a la base de dades SQLite."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Per accedir als resultats com diccionaris
        conn.execute("PRAGMA foreign_keys = 1") # Activar claus foranes
        return conn

    def initialize_db(self, schema_path: str | Path = SCHEMA_PATH) -> None:
        """Inicialitza l'esquema de la base de dades a partir del fitxer SQL."""
        if not Path(schema_path).exists():
            logger.error(f"No s'ha trobat el fitxer d'esquema: {schema_path}")
            raise FileNotFoundError(f"No s'ha trobat el fitxer d'esquema: {schema_path}")
            
        with open(schema_path, 'r', encoding='utf-8') as f:
            schema_script = f.read()
            
        with self.get_connection() as conn:
            try:
                conn.executescript(schema_script)
                logger.info("Base de dades inicialitzada correctament.")
            except sqlite3.Error as e:
                logger.error(f"Error a l'inicialitzar la base de dades: {e}")
                raise

        # Migració: afegeix la columna 'veu' si no existeix (BD creades abans)
        with self.get_connection() as conn:
            try:
                conn.execute("ALTER TABLE elements ADD COLUMN veu INTEGER DEFAULT 1")
                conn.commit()
                logger.info("Migració: columna 'veu' afegida a elements.")
            except sqlite3.OperationalError:
                pass  # La columna ja existeix

    def execute_query(self, query: str, params: tuple = ()) -> int:
        """Executa una consulta de modificació (INSERT, UPDATE, DELETE) i retorna l'ID inserit o les files afectades."""
        with self.get_connection() as conn:
            try:
                cursor = conn.cursor()
                cursor.execute(query, params)
                conn.commit()
                return cursor.lastrowid if cursor.lastrowid else cursor.rowcount
            except sqlite3.Error as e:
                logger.error(f"Error executant consulta '{query}': {e}")
                conn.rollback()
                raise

    def fetch_all(self, query: str, params: tuple = ()) -> list[sqlite3.Row]:
        """Executa una consulta i retorna tots els resultats."""
        with self.get_connection() as conn:
            try:
                cursor = conn.cursor()
                cursor.execute(query, params)
                return cursor.fetchall()
            except sqlite3.Error as e:
                logger.error(f"Error fent fetch per '{query}': {e}")
                raise

    def fetch_one(self, query: str, params: tuple = ()) -> sqlite3.Row | None:
        """Executa una consulta i retorna un únic resultat o None."""
        with self.get_connection() as conn:
            try:
                cursor = conn.cursor()
                cursor.execute(query, params)
                return cursor.fetchone()
            except sqlite3.Error as e:
                logger.error(f"Error fent fetch_one per '{query}': {e}")
                raise
