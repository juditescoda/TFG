import os
import shutil
from pathlib import Path
from PyQt6.QtWidgets import (QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
                              QSplitter, QFileDialog, QMessageBox, QPushButton,
                              QLabel)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QCloseEvent
from config import SESSION_FILES_DIR
from ui.image_panel import ImagePanel
from ui.score_panel import ScorePanel
from ui.error_panel import ErrorPanel
from ui.session_dialog import SessionDialog
from ui.stats_dialog import StatsDialog
from backend.session_manager import SessionManager
from backend.musicxml_parser import MusicXMLParser
from backend.validation_engine import ValidationEngine
from backend.exporter import Exporter

GLOBAL_QSS = """
    QMainWindow { background-color: #F8F6FA; }
    #ToolBar { background-color: #685785; border-radius: 12px; margin: 10px; }
    QPushButton.ToolBarBtn { background: transparent; color: white; border: none; padding: 5px 15px; font-size: 14px; }
    QPushButton.ToolBarBtn:hover { background-color: #7B6899; border-radius: 8px; }
    QLabel.StatusLabel { color: white; font-size: 14px; margin-right: 20px; }
    QSplitter::handle { background-color: #DED8E6; width: 2px; }
    QWidget#LayoutSelector { background-color: rgba(255,255,255,0.12); border-radius: 8px; padding: 2px; }
    QPushButton.LayoutBtn {
        background: transparent;
        color: rgba(255,255,255,0.6);
        border: none;
        border-radius: 6px;
        padding: 4px 12px;
        font-size: 13px;
        font-weight: bold;
    }
    QPushButton.LayoutBtn:hover { background-color: rgba(255,255,255,0.15); color: white; }
    QPushButton.LayoutBtn[active="true"] {
        background-color: rgba(255,255,255,0.28);
        color: white;
    }
"""

# Layout 0 (DEFAULT): imatge dalt + partitura baix | errors a la dreta
# Layout 1: imatge | partitura | errors  (tres columnes horitzontals)
LAYOUT_SPLIT_RIGHT = 0
LAYOUT_THREE_COLS  = 1


class MainWindow(QMainWindow):
    def __init__(self, db_manager):
        super().__init__()
        self.setWindowTitle("Validació OMR")

        icon_path = os.path.join(os.path.dirname(__file__), '..', 'assets', 'logo.png')
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self.resize(1450, 900)
        self.setStyleSheet(GLOBAL_QSS)

        self.db_manager = db_manager
        self.session_manager = SessionManager(db_manager)
        self.validation_engine = ValidationEngine()
        self.current_layout = LAYOUT_SPLIT_RIGHT
        self.current_session_id: int | None = None
        self._current_xml_path: str | None = None

        self.setup_ui()

    # ------------------------------------------------------------------ #
    #  UI BUILD                                                            #
    # ------------------------------------------------------------------ #
    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        self.main_layout = QVBoxLayout(central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)

        # ── Toolbar ────────────────────────────────────────────────────
        toolbar_container = QWidget()
        toolbar_layout = QHBoxLayout(toolbar_container)
        toolbar_layout.setContentsMargins(20, 0, 20, 0)

        self.toolbar_widget = QWidget()
        self.toolbar_widget.setObjectName("ToolBar")
        tb_h_layout = QHBoxLayout(self.toolbar_widget)
        tb_h_layout.setContentsMargins(10, 5, 10, 5)

        btn_new   = QPushButton("Nova Sessió")
        btn_save  = QPushButton("Reanomenar")
        btn_load  = QPushButton("Reprendre Sessió")
        btn_stats = QPushButton("Estadístiques")
        btn_export = QPushButton("Exportar")

        for btn in [btn_new, btn_save, btn_load, btn_stats, btn_export]:
            btn.setProperty("class", "ToolBarBtn")
            tb_h_layout.addWidget(btn)

        btn_new.clicked.connect(self.new_session)
        btn_save.clicked.connect(self.save_session)
        btn_load.clicked.connect(self.resume_session)
        btn_stats.clicked.connect(self.show_stats)
        btn_export.clicked.connect(self.export_session)
        tb_h_layout.addStretch()

        # ── Layout selector ─────────────────────────────────────────────
        layout_selector = QWidget()
        layout_selector.setObjectName("LayoutSelector")
        ls_layout = QHBoxLayout(layout_selector)
        ls_layout.setContentsMargins(4, 2, 4, 2)
        ls_layout.setSpacing(2)

        lbl_layout = QLabel("Disposició:")
        lbl_layout.setStyleSheet("color: rgba(255,255,255,0.7); font-size: 12px; margin-right: 4px;")
        ls_layout.addWidget(lbl_layout)

        # Botó 1: layout per defecte — imatge+partitura apilades, errors a la dreta
        self.btn_layout_split = QPushButton("Vertical")
        self.btn_layout_cols  = QPushButton("3 Columnes")

        for btn in [self.btn_layout_split, self.btn_layout_cols]:
            btn.setProperty("class", "LayoutBtn")
            ls_layout.addWidget(btn)

        # Estat inicial: layout split és el default
        self._set_layout_btn_active(LAYOUT_SPLIT_RIGHT)

        self.btn_layout_split.clicked.connect(lambda: self.set_layout(LAYOUT_SPLIT_RIGHT))
        self.btn_layout_cols.clicked.connect(lambda: self.set_layout(LAYOUT_THREE_COLS))

        tb_h_layout.addWidget(layout_selector)
        tb_h_layout.addSpacing(12)

        # ── Status labels ───────────────────────────────────────────────
        self.lbl_partitura = QLabel("Partitura: NomPartitura")
        self.lbl_partitura.setProperty("class", "StatusLabel")
        self.lbl_estat = QLabel("Estat: 0% validat")
        self.lbl_estat.setProperty("class", "StatusLabel")

        tb_h_layout.addWidget(self.lbl_partitura)
        tb_h_layout.addWidget(self.lbl_estat)

        toolbar_layout.addWidget(self.toolbar_widget)
        self.main_layout.addWidget(toolbar_container)

        # ── Panels (creats aquí, mai destruïts) ─────────────────────────
        self.image_panel = ImagePanel()
        self.score_panel = ScorePanel()
        self.error_panel = ErrorPanel()

        # Contenidor de contingut
        self.content_container = QWidget()
        self.content_outer_layout = QVBoxLayout(self.content_container)
        self.content_outer_layout.setContentsMargins(20, 10, 20, 20)

        # Construïm el layout per defecte
        self._build_split_right_layout()

        self.main_layout.addWidget(self.content_container, 1)
        self.error_panel.error_selected.connect(self.on_error_selected)
        self.error_panel.estat_changed.connect(self.on_estat_changed)

    # ------------------------------------------------------------------ #
    #  LAYOUT SWITCH                                                       #
    # ------------------------------------------------------------------ #
    def _detach_panels(self):
        """
        CRÍTIC: Reparenta els tres panels a la finestra principal ABANS de
        destruir cap splitter. Això evita que PyQt6 els elimini en cascada
        quan el splitter pare es destrueix.
        """
        for panel in (self.image_panel, self.score_panel, self.error_panel):
            panel.setParent(self)   # el manté viu en memòria
            panel.hide()            # l'amaguem fins que el tornem a afegir

    def _clear_splitters(self):
        """Elimina del layout tots els splitters i els destrueix."""
        while self.content_outer_layout.count():
            item = self.content_outer_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)   # destrueix el splitter (no els panels!)

        # Per seguretat, netegem les referències als splitters intermedis
        for attr in ('_splitter_main', '_splitter_left', '_splitter_right'):
            if hasattr(self, attr):
                delattr(self, attr)

    def _build_split_right_layout(self):
        """
        Layout per defecte:
          ┌──────────────────────┬──────────┐
          │  Imatge              │          │
          ├──────────────────────┤  Errors  │
          │  Partitura           │          │
          └──────────────────────┴──────────┘
        """
        # Splitter principal horitzontal: esquerra | errors
        self._splitter_main = QSplitter(Qt.Orientation.Horizontal)

        # Columna esquerra: imatge dalt / partitura baix
        self._splitter_left = QSplitter(Qt.Orientation.Vertical)
        self._splitter_left.addWidget(self.image_panel)
        self._splitter_left.addWidget(self.score_panel)
        self._splitter_left.setSizes([350, 500])

        self._splitter_main.addWidget(self._splitter_left)
        self._splitter_main.addWidget(self.error_panel)
        self._splitter_main.setSizes([1100, 350])

        self.image_panel.show()
        self.score_panel.show()
        self.error_panel.show()

        self.content_outer_layout.addWidget(self._splitter_main)

    def _build_three_cols_layout(self):
        """
        Layout alternatiu:
          ┌──────────┬──────────────┬──────────┐
          │  Imatge  │   Partitura  │  Errors  │
          └──────────┴──────────────┴──────────┘
        """
        self._splitter_main = QSplitter(Qt.Orientation.Horizontal)
        self._splitter_main.addWidget(self.image_panel)
        self._splitter_main.addWidget(self.score_panel)
        self._splitter_main.addWidget(self.error_panel)
        self._splitter_main.setSizes([400, 750, 300])

        self.image_panel.show()
        self.score_panel.show()
        self.error_panel.show()

        self.content_outer_layout.addWidget(self._splitter_main)

    def _set_layout_btn_active(self, layout_mode: int):
        """Actualitza l'estat visual dels botons de disposició."""
        is_split = (layout_mode == LAYOUT_SPLIT_RIGHT)
        self.btn_layout_split.setProperty("active", "true" if is_split else "false")
        self.btn_layout_cols.setProperty("active",  "true" if not is_split else "false")
        for btn in (self.btn_layout_split, self.btn_layout_cols):
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            btn.update()

    def set_layout(self, layout_mode: int):
        if layout_mode == self.current_layout:
            return

        # 1. Salva els panels de la destrucció en cascada
        self._detach_panels()
        # 2. Elimina els splitters antics
        self._clear_splitters()
        # 3. Construeix el nou layout
        self.current_layout = layout_mode
        if layout_mode == LAYOUT_SPLIT_RIGHT:
            self._build_split_right_layout()
        else:
            self._build_three_cols_layout()
        # 4. Actualitza botons
        self._set_layout_btn_active(layout_mode)

    # ------------------------------------------------------------------ #
    #  SESSION                                                             #
    # ------------------------------------------------------------------ #
    def new_session(self):
        if self.current_session_id:
            reply = QMessageBox.question(
                self, "Nova sessió",
                "Ja tens una sessió oberta. En crear-ne una de nova la tancaràs.\n"
                "Els canvis ja marcats s'han desat automàticament.",
                QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel)
            if reply != QMessageBox.StandardButton.Ok:
                return
            self.score_panel.clear()
            self.current_session_id = None
            self._current_xml_path = None

        image_path, _ = QFileDialog.getOpenFileName(
            self, "1. Selecciona Imatge Original", "", "Images (*.png *.jpg *.jpeg)")
        if not image_path:
            return

        xml_path, _ = QFileDialog.getOpenFileName(
            self, "2. Selecciona Transcripció MusicXML", "",
            "MusicXML (*.xml *.musicxml *.mxl)")
        if not xml_path:
            return

        self.lbl_partitura.setText("Processant MusicXML...")
        self.image_panel.load_image(image_path)

        xml_parser = MusicXMLParser(xml_path)
        if xml_parser.load():
            raw_elements = xml_parser.extract_elements()
            elements = self.validation_engine.process_musicxml_elements(raw_elements)

            session_id = self.session_manager.create_session(
                os.path.splitext(os.path.basename(xml_path))[0],
                image_path, xml_path)
            self.session_manager.save_elements(session_id, elements)
            self.current_session_id = session_id

            db_elements = self.session_manager.get_session_elements(session_id)
            working_xml = self._get_working_xml(session_id, xml_path)
            self._load_panels(image_path, xml_path, db_elements, working_xml)
        else:
            QMessageBox.critical(self, "Error", "No s'ha pogut parsejar el fitxer MusicXML.")

    # ------------------------------------------------------------------ #
    #  HELPERS COMUNS DE SESSIÓ                                           #
    # ------------------------------------------------------------------ #
    def _get_working_xml(self, session_id: int, original_xml: str) -> str:
        """
        Copia el XML original a una carpeta de treball per sessió i retorna la ruta.
        Quan MuseScore fa Ctrl+S, el 'Save As' suggerirà la mateixa carpeta
        → el .mscz queda en un lloc predictible.
        """
        session_dir = SESSION_FILES_DIR / str(session_id)
        session_dir.mkdir(parents=True, exist_ok=True)
        ext = Path(original_xml).suffix
        working = session_dir / f"score{ext}"
        if not working.exists():
            shutil.copy2(original_xml, working)
        return str(working)

    def _resolve_score_path(self, working_xml: str) -> str:
        """Prefereix el .mscz (edicions de l'usuari) si existeix al costat del XML."""
        mscz = Path(working_xml).with_suffix('.mscz')
        if mscz.exists():
            return str(mscz)
        return working_xml

    def _load_panels(self, image_path: str, xml_path: str, elements: list,
                     score_path: str | None = None):
        """Omple els tres panells amb les dades d'una sessió."""
        self._current_xml_path = xml_path
        self.image_panel.load_image(image_path)
        self.error_panel.populate_errors(elements)
        self.score_panel.set_elements(elements)
        self.lbl_partitura.setText(os.path.basename(xml_path))
        self.score_panel.load_musescore(score_path or xml_path)
        self._update_progress()

    # ------------------------------------------------------------------ #
    #  DESAR SESSIÓ                                                        #
    # ------------------------------------------------------------------ #
    def save_session(self):
        if not self.current_session_id:
            QMessageBox.information(
                self, "Sense sessió",
                "Crea primer una sessió nova.")
            return

        sessions = self.session_manager.list_sessions()
        current = next((s for s in sessions if s['id'] == self.current_session_id), None)
        current_name = current['nom'] if current else "Sessió"

        from PyQt6.QtWidgets import QInputDialog
        new_name, ok = QInputDialog.getText(
            self, "Desar sessió",
            "Nom de la sessió:", text=current_name)
        if not ok:
            return

        new_name = new_name.strip() or current_name
        self.session_manager.rename_session(self.current_session_id, new_name)
        self.session_manager.touch_session(self.current_session_id)
        QMessageBox.information(
            self, "Desat",
            f"Sessió «{new_name}» desada correctament.")

    # ------------------------------------------------------------------ #
    #  REPRENDRE SESSIÓ                                                    #
    # ------------------------------------------------------------------ #
    def resume_session(self):
        sessions = self.session_manager.list_sessions()
        dialog = SessionDialog(sessions, self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return

        result_id = dialog.selected_session_id
        if result_id is None:
            return

        # ID negatiu → l'usuari ha eliminat una sessió
        if result_id < 0:
            deleted_id = -result_id
            self.session_manager.delete_session(deleted_id)
            if self.current_session_id == deleted_id:
                self.current_session_id = None
            # Reobre el diàleg perquè l'usuari pugui continuar
            self.resume_session()
            return

        session = self.session_manager.load_session(result_id)
        if not session:
            QMessageBox.critical(self, "Error", "No s'ha pogut carregar la sessió.")
            return

        image_path = session.get('ruta_imatge', '')
        xml_path   = session.get('ruta_musicxml', '')

        missing = [p for p in (image_path, xml_path) if not os.path.exists(p)]
        if missing:
            QMessageBox.critical(
                self, "Fitxers no trobats",
                "No s'han trobat els fitxers originals:\n" + "\n".join(missing))
            return

        self.current_session_id = result_id
        elements = self.session_manager.get_session_elements(result_id)
        working_xml  = self._get_working_xml(result_id, xml_path)
        score_path   = self._resolve_score_path(working_xml)
        self._load_panels(image_path, xml_path, elements, score_path)

    # ------------------------------------------------------------------ #
    #  ERROR SELECTION → Ressaltar a MuseScore                            #
    # ------------------------------------------------------------------ #
    def on_error_selected(self, element_id: int):
        """Quan es prem 'Veure'l' a un error, naveguem al compàs a MuseScore."""
        self.score_panel.highlight_element(element_id)

    def on_estat_changed(self, element_id: int, nou_estat: str, valor_corregit: str):
        """Quan l'usuari marca un element, desa l'estat (i el valor corregit si n'hi ha) a la BD."""
        if self.current_session_id:
            self.session_manager.update_element_estat(
                element_id, nou_estat,
                valor_corregit if valor_corregit else None)
        self._update_progress()

    def _update_progress(self):
        """Recalcula el percentatge validat i actualitza la barra d'estat."""
        if not self.current_session_id:
            return
        elements = self.session_manager.get_session_elements(self.current_session_id)
        total = len(elements)
        if total == 0:
            return
        revisats = sum(1 for e in elements
                       if e.get('estat') in ('corregit', 'confirmat', 'validat'))
        pct = int(revisats / total * 100)
        self.lbl_estat.setText(f"Estat: {pct}% revisat ({revisats}/{total})")

    # ------------------------------------------------------------------ #
    #  ESTADÍSTIQUES                                                       #
    # ------------------------------------------------------------------ #
    def show_stats(self):
        if not self.current_session_id:
            QMessageBox.information(self, "Sense sessió",
                                    "Obre o crea una sessió primer.")
            return
        dlg = StatsDialog(self.current_session_id, self.db_manager, self)
        dlg.exec()

    # ------------------------------------------------------------------ #
    #  EXPORTAR                                                            #
    # ------------------------------------------------------------------ #
    def export_session(self):
        if not self.current_session_id or not self._current_xml_path:
            QMessageBox.information(self, "Sense sessió",
                                    "Obre o crea una sessió primer.")
            return

        output_path, _ = QFileDialog.getSaveFileName(
            self, "Exportar partitura corregida",
            os.path.splitext(self._current_xml_path)[0] + "_corregit.xml",
            "MusicXML (*.xml *.musicxml)")
        if not output_path:
            return

        parser = MusicXMLParser(self._current_xml_path)
        if not parser.load():
            QMessageBox.critical(self, "Error",
                                 "No s'ha pogut carregar la partitura original.")
            return

        exporter = Exporter(parser, self.db_manager)
        if exporter.export_validated_score(self.current_session_id, output_path):
            QMessageBox.information(self, "Exportació completada",
                                    f"Partitura exportada a:\n{output_path}")
        else:
            QMessageBox.critical(self, "Error d'exportació",
                                 "No s'ha pogut exportar la partitura.")

    def closeEvent(self, event: QCloseEvent):
        """Tanca MuseScore en sortir de l'app per evitar processos orfes."""
        self.score_panel.clear()
        event.accept()
