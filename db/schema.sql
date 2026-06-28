-- Crear taules si no existeixen (preserva les dades entre execucions)

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL,
    data_creacio DATETIME DEFAULT CURRENT_TIMESTAMP,
    data_modificacio DATETIME DEFAULT CURRENT_TIMESTAMP,
    estat_global TEXT DEFAULT 'en proces',
    ruta_imatge TEXT,
    ruta_musicxml TEXT,
    ruta_json TEXT
);

CREATE TABLE IF NOT EXISTS elements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    id_sessio INTEGER NOT NULL,
    tipus TEXT NOT NULL,
    compas INTEGER,
    pentagrama INTEGER,
    posicio REAL,
    veu INTEGER DEFAULT 1,
    valor_original TEXT,
    valor_corregit TEXT,
    confianca_omr REAL,
    estat TEXT CHECK(estat IN ('pendent', 'corregit', 'confirmat', 'validat')) DEFAULT 'pendent',
    bbox_imatge_x REAL,
    bbox_imatge_y REAL,
    bbox_imatge_w REAL,
    bbox_imatge_h REAL,
    FOREIGN KEY (id_sessio) REFERENCES sessions (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS canvis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    id_element INTEGER NOT NULL,
    data DATETIME DEFAULT CURRENT_TIMESTAMP,
    camp_modificat TEXT,
    valor_anterior TEXT,
    valor_nou TEXT,
    FOREIGN KEY (id_element) REFERENCES elements (id) ON DELETE CASCADE
);
