import subprocess
import time
import ctypes
import ctypes.wintypes
import win32gui
import win32con
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QHBoxLayout, QMessageBox)
from PyQt6.QtCore import QThread, pyqtSignal, QTimer
from config import MUSESCORE_PATH
import logging

logger = logging.getLogger(__name__)

# ── SendInput (per tancar diàlegs d'inici de MuseScore) ────────────────────
PUL = ctypes.POINTER(ctypes.c_ulong)

class KeyBdInput(ctypes.Structure):
    _fields_ = [("wVk", ctypes.c_ushort), ("wScan", ctypes.c_ushort),
                 ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong),
                 ("dwExtraInfo", PUL)]

class _InputUnion(ctypes.Union):
    _fields_ = [("ki", KeyBdInput)]

class Input(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("ii", _InputUnion)]

def _send_input_key(vk: int, key_up: bool = False):
    inp = Input()
    inp.type = 1
    inp.ii.ki.wVk     = vk
    inp.ii.ki.dwFlags = 0x0002 if key_up else 0
    inp.ii.ki.dwExtraInfo = ctypes.pointer(ctypes.c_ulong(0))
    ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))


def _find_musescore_hwnd():
    main_hwnd = None
    dialog_hwnd = None
    def callback(hwnd, _):
        nonlocal main_hwnd, dialog_hwnd
        title = win32gui.GetWindowText(hwnd)
        if win32gui.IsWindowVisible(hwnd) and "MuseScore" in title:
            rect = win32gui.GetWindowRect(hwnd)
            w, h = rect[2] - rect[0], rect[3] - rect[1]
            if w > 600 and h > 400:
                main_hwnd = hwnd
            elif w > 0 and h > 0:
                dialog_hwnd = hwnd
        return True
    win32gui.EnumWindows(callback, None)
    return main_hwnd, dialog_hwnd


# ── MuseScoreLoaderThread ───────────────────────────────────────────────────

class MuseScoreLoaderThread(QThread):
    window_found = pyqtSignal(int)

    def __init__(self, process):
        super().__init__()
        self.process = process

    def run(self):
        attempts = 0
        while attempts < 20:
            time.sleep(1.5)
            main_hwnd, dialog_hwnd = _find_musescore_hwnd()
            if not main_hwnd and dialog_hwnd:
                try:
                    win32gui.SetForegroundWindow(dialog_hwnd)
                    _send_input_key(win32con.VK_ESCAPE)
                    time.sleep(0.05)
                    _send_input_key(win32con.VK_ESCAPE, key_up=True)
                except Exception:
                    pass
                attempts += 1
                continue
            if main_hwnd:
                self.window_found.emit(main_hwnd)
                return
            attempts += 1


# ── NavigationThread ────────────────────────────────────────────────────────

class NavigationThread(QThread):
    """
    Envia PostMessage WM_KEYDOWN/WM_KEYUP a la finestra de MuseScore per
    moure el cursor de selecció a una nota concreta sense modificar el fitxer.

    Seqüència:
      Ctrl+Home → primera nota del primer compàs
      Ctrl+Right × (compas - 1) → primer temps del compàs objectiu
      Right × (posicio - 1) → nota exacta dins del compàs
    """

    # lParam per a WM_KEYDOWN / WM_KEYUP (repeat=1, scan, extended, flags)
    _LD = {
        'ctrl':  0x001D0001,   # VK_CONTROL  down  (scan 0x1D, no extended)
        'home':  0x01470001,   # VK_HOME     down  (scan 0x47, extended)
        'right': 0x014D0001,   # VK_RIGHT    down  (scan 0x4D, extended)
    }
    _LU = {
        'ctrl':  0xC01D0001,   # VK_CONTROL  up
        'home':  0xC1470001,   # VK_HOME     up
        'right': 0xC14D0001,   # VK_RIGHT    up
    }

    def __init__(self, hwnd: int, measure: int, position: int):
        super().__init__()
        self.hwnd     = hwnd
        self.measure  = max(1, measure)
        self.position = max(1, position)

    def run(self):
        hwnd = self.hwnd
        if not hwnd:
            return

        WM_KEYDOWN = 0x0100
        WM_KEYUP   = 0x0101
        VK_CTRL    = 0x11
        VK_HOME    = 0x24
        VK_RIGHT   = 0x27

        ld, lu = self._LD, self._LU

        try:
            # Ctrl+Home → primera nota de la partitura
            win32gui.PostMessage(hwnd, WM_KEYDOWN, VK_CTRL,  ld['ctrl'])
            win32gui.PostMessage(hwnd, WM_KEYDOWN, VK_HOME,  ld['home'])
            win32gui.PostMessage(hwnd, WM_KEYUP,   VK_HOME,  lu['home'])
            win32gui.PostMessage(hwnd, WM_KEYUP,   VK_CTRL,  lu['ctrl'])

            # Petit interval perquè MuseScore processi el Home
            time.sleep(0.12)

            # Ctrl+Right × (compàs - 1) → primer temps del compàs objectiu
            for _ in range(self.measure - 1):
                win32gui.PostMessage(hwnd, WM_KEYDOWN, VK_CTRL,  ld['ctrl'])
                win32gui.PostMessage(hwnd, WM_KEYDOWN, VK_RIGHT, ld['right'])
                win32gui.PostMessage(hwnd, WM_KEYUP,   VK_RIGHT, lu['right'])
                win32gui.PostMessage(hwnd, WM_KEYUP,   VK_CTRL,  lu['ctrl'])

            # Right × (posició - 1) → nota concreta dins del compàs
            if self.position > 1:
                time.sleep(0.06)
                for _ in range(self.position - 1):
                    win32gui.PostMessage(hwnd, WM_KEYDOWN, VK_RIGHT, ld['right'])
                    win32gui.PostMessage(hwnd, WM_KEYUP,   VK_RIGHT, lu['right'])

        except Exception as e:
            logger.debug(f"NavigationThread: error enviant tecles: {e}")


# ── EmbeddedContainer ───────────────────────────────────────────────────────

class EmbeddedContainer(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.hwnd = None

    def set_hwnd(self, hwnd):
        self.hwnd = hwnd
        self._resize_hwnd()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._resize_hwnd()

    def _resize_hwnd(self):
        if self.hwnd:
            rect = self.rect()
            win32gui.MoveWindow(self.hwnd, 0, 0, rect.width(), rect.height(), True)


# ── ScorePanel ──────────────────────────────────────────────────────────────

class ScorePanel(QWidget):
    """
    Panell que incrusta MuseScore amb el fitxer original sempre obert.
    'Veure'l' mou el cursor de selecció de MuseScore a la nota indicada
    via PostMessage sense modificar el fitxer.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

        # ── Capçalera ──────────────────────────────────────────────────────
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 6)

        self.title_label = QLabel("Partitura")
        self.title_label.setStyleSheet(
            "font-size: 24px; font-weight: bold; color: #766099;")

        # Badge informatiu: compàs/posició de l'element seleccionat
        self.lbl_hint = QLabel("")
        self.lbl_hint.setStyleSheet(
            "background-color: #C82828; color: white; font-size: 12px; "
            "font-weight: bold; padding: 4px 12px; border-radius: 8px;")
        self.lbl_hint.setVisible(False)

        header.addWidget(self.title_label)
        header.addSpacing(14)
        header.addWidget(self.lbl_hint)
        header.addStretch()
        self._layout.addLayout(header)

        # ── Contenidor MuseScore ───────────────────────────────────────────
        self.musescore_container = EmbeddedContainer()
        self.musescore_container.setStyleSheet("background-color: white;")
        self._layout.addWidget(self.musescore_container, 1)

        self.ms_process: subprocess.Popen | None = None
        self.ms_hwnd: int | None = None
        self._original_xml_path: str | None = None
        self._elements_map: dict = {}
        self._loader_thread:    MuseScoreLoaderThread | None = None
        self._nav_thread:       NavigationThread | None = None
        self._pending_nav:      tuple | None = None   # (measure, position) pending

    # ── Incrustació ────────────────────────────────────────────────────────

    def _on_window_found(self, hwnd: int):
        try:
            style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
            style &= ~win32con.WS_POPUP
            style &= ~win32con.WS_CAPTION
            style &= ~win32con.WS_THICKFRAME
            style |= win32con.WS_CHILD
            win32gui.SetWindowLong(hwnd, win32con.GWL_STYLE, style)
            win32gui.SetParent(hwnd, int(self.musescore_container.winId()))
            self.musescore_container.set_hwnd(hwnd)
            win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
            self.musescore_container._resize_hwnd()
            self.ms_hwnd = hwnd
            logger.info(f"MuseScore incrustat: HWND {hwnd}")

            # Si hi havia una navegació pendent, l'executem ara
            if self._pending_nav:
                measure, position = self._pending_nav
                self._pending_nav = None
                # Esperem un moment extra perquè la partitura estigui renderitzada
                QTimer.singleShot(800, lambda: self._start_navigation(measure, position))

        except Exception as e:
            logger.warning(f"Error incrustant MuseScore: {e}")

    def _start_musescore(self, path: str):
        if self.ms_process:
            try:
                self.ms_process.terminate()
            except Exception:
                pass
            self.ms_process = None
            self.ms_hwnd = None
            self.musescore_container.set_hwnd(None)

        try:
            self.ms_process = subprocess.Popen([MUSESCORE_PATH, path])
        except Exception as e:
            logger.error(f"Error llançant MuseScore: {e}")
            QMessageBox.critical(self, "Error", f"No s'ha pogut iniciar MuseScore:\n{e}")
            return

        self._loader_thread = MuseScoreLoaderThread(self.ms_process)
        self._loader_thread.window_found.connect(self._on_window_found)
        self._loader_thread.start()

    def load_musescore(self, musicxml_path: str):
        self._original_xml_path = musicxml_path
        self._pending_nav = None
        self.lbl_hint.setVisible(False)
        self._start_musescore(musicxml_path)

    # ── Elements i navegació ───────────────────────────────────────────────

    def set_elements(self, elements: list):
        self._elements_map = {el['id']: el for el in elements}

    def highlight_element(self, element_id: int):
        """
        Mou el cursor de selecció de MuseScore a la nota corresponent
        via PostMessage (Ctrl+Home → Ctrl+Right × N → Right × M).
        El badge de la capçalera confirma la posició.
        """
        if not self._original_xml_path:
            return

        element = self._elements_map.get(element_id)
        if not element:
            return

        measure    = element.get('compas', 1) or 1
        pentagrama = element.get('pentagrama', '?')
        posicio    = element.get('posicio', 1) or 1

        self.lbl_hint.setText(
            f"► Compàs {measure}  ·  Pentagrama {pentagrama}  ·  Posició {int(posicio)}")
        self.lbl_hint.setVisible(True)

        if self.ms_hwnd:
            self._start_navigation(measure, int(posicio))
        else:
            # MuseScore encara carregant — desa navegació pendent
            self._pending_nav = (measure, int(posicio))

    def _start_navigation(self, measure: int, position: int):
        if not self.ms_hwnd:
            return
        if self._nav_thread and self._nav_thread.isRunning():
            self._nav_thread.terminate()
        self._nav_thread = NavigationThread(self.ms_hwnd, measure, position)
        self._nav_thread.start()

    # ── Neteja ──────────────────────────────────────────────────────────────

    def clear(self):
        self.lbl_hint.setVisible(False)
        self._pending_nav = None
        if self._nav_thread and self._nav_thread.isRunning():
            self._nav_thread.terminate()
        if self.ms_process:
            self.ms_process.terminate()
            self.ms_process = None
        self.ms_hwnd = None
        self.musescore_container.set_hwnd(None)
