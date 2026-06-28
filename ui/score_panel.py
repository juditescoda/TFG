import subprocess
import time
import ctypes
import ctypes.wintypes
import win32gui
import win32con
import win32process
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QHBoxLayout, QMessageBox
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


def _find_musescore_hwnd(target_pid: int | None = None):
    """Cerca la finestra principal de MuseScore (opcionalment filtrada per PID)."""
    main_hwnd   = None
    dialog_hwnd = None

    def callback(hwnd, _):
        nonlocal main_hwnd, dialog_hwnd
        if not win32gui.IsWindowVisible(hwnd):
            return True
        title = win32gui.GetWindowText(hwnd)
        if "MuseScore" not in title:
            return True
        if target_pid is not None:
            try:
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                if pid != target_pid:
                    return True
            except Exception:
                return True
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
    """
    Thread de fons que:
      1. Espera que MuseScore carregui la finestra principal.
      2. Fa SetWindowLong + SetParent (amb retry si l'HWND s'invalida).
      3. Emet window_found(hwnd) NOMÉS quan la incrustació ha tingut èxit.

    Executar SetParent en background és segur: Win32 és cross-thread.
    Passar container_hwnd com a paràmetre evita accedir a Qt des del thread.
    """
    window_found = pyqtSignal(int)

    def __init__(self, process, container_hwnd: int):
        super().__init__()
        self.process        = process
        self.container_hwnd = container_hwnd

    def run(self):
        target_pid = self.process.pid if self.process else None
        attempts   = 0

        while attempts < 20:
            time.sleep(1.5)
            main_hwnd, dialog_hwnd = _find_musescore_hwnd(target_pid)

            # Descarta SEMPRE qualsevol diàleg (crash recovery, "Desa?", etc.)
            if dialog_hwnd:
                try:
                    win32gui.SetForegroundWindow(dialog_hwnd)
                    _send_input_key(win32con.VK_ESCAPE)
                    time.sleep(0.05)
                    _send_input_key(win32con.VK_ESCAPE, key_up=True)
                except Exception:
                    pass
                if not main_hwnd:
                    attempts += 1
                    continue   # espera que MuseScore carregui el fitxer

            if not main_hwnd:
                attempts += 1
                continue

            embedded = self._embed(main_hwnd, target_pid)
            if embedded:
                self.window_found.emit(embedded)
                return

            attempts += 1

    def _embed(self, hwnd: int, target_pid: int | None) -> int | None:
        """
        Intenta SetWindowLong + SetParent amb fins a 3 reintents.

        Si SetWindowLong invalida l'HWND (MuseScore recrea la seva finestra
        en rebre el canvi d'estil WS_POPUP→WS_CHILD), espera 0.5 s i cerca
        la nova finestra del mateix PID.

        Retorna l'HWND final si tot ha anat bé, None si ha fallat.
        """
        container = self.container_hwnd
        if not container or not win32gui.IsWindow(container):
            return None

        user32 = ctypes.windll.user32
        user32.GetWindowDpiAwarenessContext.restype  = ctypes.c_void_p
        user32.GetWindowDpiAwarenessContext.argtypes = [ctypes.wintypes.HWND]
        user32.SetThreadDpiAwarenessContext.restype  = ctypes.c_void_p
        user32.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]

        for retry in range(3):
            if not win32gui.IsWindow(hwnd):
                return None

            # ── 1. Canvia estil ───────────────────────────────────────────
            try:
                style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
                style &= ~(win32con.WS_POPUP      | win32con.WS_CAPTION    |
                           win32con.WS_THICKFRAME  | win32con.WS_SYSMENU   |
                           win32con.WS_MINIMIZEBOX | win32con.WS_MAXIMIZEBOX)
                style |= win32con.WS_CHILD
                win32gui.SetWindowLong(hwnd, win32con.GWL_STYLE, style)
            except Exception as e:
                logger.debug(f"SetWindowLong retry {retry}: {e}")
                time.sleep(0.3)
                continue

            # ── 2. Si l'HWND s'ha invalidat, busca la nova finestra ───────
            if not win32gui.IsWindow(hwnd):
                logger.debug(f"HWND invalidat per SetWindowLong (retry {retry}); cercant nova finestra...")
                time.sleep(0.5)
                new_hwnd, _ = _find_musescore_hwnd(target_pid)
                if not new_hwnd:
                    continue
                hwnd = new_hwnd

            # ── 3. SetParent amb DPI context igualat ──────────────────────
            # Windows 10 1703+: SetParent cross-process falla (err. 87) si el
            # DPI_AWARENESS_CONTEXT del thread no coincideix amb el de hwnd.
            old_ctx = None
            try:
                ms_ctx  = user32.GetWindowDpiAwarenessContext(hwnd)
                old_ctx = user32.SetThreadDpiAwarenessContext(ms_ctx)
            except Exception:
                pass

            try:
                win32gui.SetParent(hwnd, container)
                logger.debug(f"SetParent OK (retry {retry}): HWND {hwnd}")
                return hwnd
            except Exception as e:
                logger.debug(f"SetParent retry {retry}: {e}")
                time.sleep(0.5)
            finally:
                if old_ctx:
                    try:
                        user32.SetThreadDpiAwarenessContext(old_ctx)
                    except Exception:
                        pass

        return None


# ── NavigationThread ────────────────────────────────────────────────────────

class NavigationThread(QThread):
    """
    Navega a un element de MuseScore sense modificar notes.
    Alt+Up/Down MOVIA les notes d'un pentagrama a un altre → prohibit.
    En comptes: clic a l'alçada estimada del pentagrama objectiu,
    després Ctrl+Left×N → Ctrl+Right×compàs → Right×offset.
    """

    def __init__(self, hwnd: int, measure: int, pentagrama: int,
                 posicio: float, veu: int, first_measure: int,
                 elements_map: dict):
        super().__init__()
        self.hwnd          = hwnd
        self.measure       = measure
        self.pentagrama    = pentagrama
        self.posicio       = posicio
        self.veu           = veu
        self.first_measure = first_measure
        self.elements_map  = elements_map
        self._cancelled    = False

    def cancel(self):
        self._cancelled = True

    def _sleep(self, secs: float):
        end = time.time() + secs
        while time.time() < end and not self._cancelled:
            time.sleep(0.01)

    def run(self):
        hwnd = self.hwnd
        if not hwnd:
            return

        WM_KEYDOWN     = 0x0100
        WM_KEYUP       = 0x0101
        WM_LBUTTONDOWN = 0x0201
        WM_LBUTTONUP   = 0x0202
        MK_LBUTTON     = 0x0001

        VK_ESCAPE = 0x1B
        VK_CTRL   = 0x11
        VK_ALT    = 0x12
        VK_LEFT   = 0x25
        VK_RIGHT  = 0x27

        LD = {
            'escape': 0x00010001,
            'ctrl':   0x001D0001,
            'left':   0x014B0001,
            'right':  0x014D0001,
            'alt':    0x00380001,
        }
        LU = {
            'escape': 0xC0010001,
            'ctrl':   0xC01D0001,
            'left':   0xC14B0001,
            'right':  0xC14D0001,
            'alt':    0xC0380001,
        }

        def kd(vk, key): win32gui.SendMessage(hwnd, WM_KEYDOWN, vk, LD[key])
        def ku(vk, key): win32gui.SendMessage(hwnd, WM_KEYUP,   vk, LU[key])

        try:
            # ── Focus ───────────────────────────────────────────────────────
            user32   = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            try:
                tid_ms, _ = win32process.GetWindowThreadProcessId(hwnd)
                tid_my    = kernel32.GetCurrentThreadId()
                user32.AttachThreadInput(tid_my, tid_ms, True)
                user32.SetFocus(hwnd)
                self._sleep(0.05)
            except Exception:
                pass

            if self._cancelled:
                return

            # ── Escape: surt del mode d'entrada de notes ─────────────────
            kd(VK_ESCAPE, 'escape')
            ku(VK_ESCAPE, 'escape')
            self._sleep(0.1)

            if self._cancelled:
                return

            # ── Clic a l'alçada estimada del pentagrama objectiu ──────────
            # Alt+Up/Down MOVIA les notes entre pentagrames (modificació!).
            # En comptes, estimem la Y del pentagrama i cliquem allà.
            # Ctrl+Left/Right mantenen el cursor al pentagrama clicat.
            #   - barra d'eines ≈ 15% de l'alçada
            #   - àrea de partitura ≈ 78% de l'alçada
            rect = win32gui.GetWindowRect(hwnd)
            w = rect[2] - rect[0]
            h = rect[3] - rect[1]
            max_staves = max(
                (el.get('pentagrama', 1) for el in self.elements_map.values()),
                default=1)
            toolbar_h = int(h * 0.15)
            score_h   = int(h * 0.78)
            cx = w // 2
            cy = toolbar_h + int((self.pentagrama - 0.5) / max_staves * score_h)
            lp = (cy << 16) | (cx & 0xFFFF)
            win32gui.SendMessage(hwnd, WM_LBUTTONDOWN, MK_LBUTTON, lp)
            win32gui.SendMessage(hwnd, WM_LBUTTONUP,   0,           lp)
            self._sleep(0.2)

            if self._cancelled:
                return

            # Allibera modificadors residuals
            ku(VK_CTRL, 'ctrl')
            ku(VK_ALT,  'alt')

            # ── Ctrl+Left × go_back: torna fins al primer compàs ─────────
            all_measures = [el.get('compas', 1) for el in self.elements_map.values()
                            if el.get('compas') is not None]
            max_measure  = max(all_measures) if all_measures else self.first_measure
            go_back      = max_measure - self.first_measure + 5
            for _ in range(go_back):
                if self._cancelled:
                    return
                kd(VK_CTRL, 'ctrl'); kd(VK_LEFT, 'left')
                ku(VK_LEFT, 'left'); ku(VK_CTRL, 'ctrl')
                self._sleep(0.03)

            if self._cancelled:
                return

            # ── Ctrl+Right × (measure - first_measure): compàs objectiu ──
            for _ in range(max(0, self.measure - self.first_measure)):
                if self._cancelled:
                    return
                kd(VK_CTRL, 'ctrl'); kd(VK_RIGHT, 'right')
                ku(VK_RIGHT, 'right'); ku(VK_CTRL, 'ctrl')
                self._sleep(0.03)

            if self._cancelled:
                return

            # ── Right × right_presses: posició objectiu dins el compàs ───
            # Comptem posicions temporals distintes a tot el pentagrama
            # (totes les veus), perquè Right navega per temps, no per veu.
            prior_offsets = {
                el.get('posicio', 0.0)
                for el in self.elements_map.values()
                if (el.get('compas') == self.measure
                    and el.get('pentagrama') == self.pentagrama
                    and el.get('posicio', 0.0) < self.posicio)
            }
            for _ in range(len(prior_offsets)):
                if self._cancelled:
                    return
                kd(VK_RIGHT, 'right')
                ku(VK_RIGHT, 'right')
                self._sleep(0.03)

        except Exception as e:
            logger.debug(f"NavigationThread error: {e}")
        finally:
            try:
                tid_ms, _ = win32process.GetWindowThreadProcessId(hwnd)
                tid_my    = ctypes.windll.kernel32.GetCurrentThreadId()
                ctypes.windll.user32.AttachThreadInput(tid_my, tid_ms, False)
            except Exception:
                pass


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
    Panell amb MuseScore 4 incrustada.

    El MuseScoreLoaderThread fa SetWindowLong + SetParent en background
    (amb retry si l'HWND s'invalida) i emet window_found un cop incrustada.
    El main thread rep la senyal i fa ShowWindow + MoveWindow.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 6)

        self.title_label = QLabel("Partitura")
        self.title_label.setStyleSheet(
            "font-size: 24px; font-weight: bold; color: #766099;")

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

        self.musescore_container = EmbeddedContainer()
        self.musescore_container.setStyleSheet("background-color: white;")
        self._layout.addWidget(self.musescore_container, 1)

        self.ms_process: subprocess.Popen | None = None
        self.ms_hwnd: int | None = None
        self._original_xml_path: str | None = None
        self._elements_map: dict = {}
        self._loader_thread: MuseScoreLoaderThread | None = None
        self._nav_thread: NavigationThread | None = None
        self._pending_nav: tuple | None = None

    # ── Incrustació ────────────────────────────────────────────────────────

    def _on_window_found(self, hwnd: int):
        """
        Cridat des del main thread quan el background thread ha ja fet
        SetWindowLong + SetParent correctament.
        Només cal ShowWindow + set_hwnd (MoveWindow).
        """
        if not win32gui.IsWindow(hwnd):
            logger.warning(f"HWND {hwnd} no vàlid en arribar al slot")
            return

        try:
            SWP_FRAMECHANGED = 0x0020
            win32gui.SetWindowPos(
                hwnd, None, 0, 0, 0, 0,
                SWP_FRAMECHANGED | win32con.SWP_NOMOVE |
                win32con.SWP_NOSIZE | win32con.SWP_NOZORDER)

            win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
            self.musescore_container.set_hwnd(hwnd)
            self.musescore_container._resize_hwnd()
            self.ms_hwnd = hwnd
            logger.info(f"MuseScore incrustat: HWND {hwnd}")

            if self._pending_nav:
                args = self._pending_nav
                self._pending_nav = None
                QTimer.singleShot(800, lambda: self._start_navigation(*args))

        except Exception as e:
            logger.warning(f"Error post-incrustació: {e}")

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

        # Obté l'HWND del contenidor al main thread i el passa al thread
        container_hwnd = int(self.musescore_container.winId())
        self._loader_thread = MuseScoreLoaderThread(self.ms_process, container_hwnd)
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
        """Navega a l'element via simulació de teclat (Ctrl+F + Alt+Down + Ctrl+Right)."""
        if not self._original_xml_path:
            return

        element = self._elements_map.get(element_id)
        if not element:
            return

        measure    = element.get('compas')    or 1
        pentagrama = element.get('pentagrama') or 1
        posicio    = element.get('posicio')
        if posicio is None:
            posicio = 0.0
        veu        = element.get('veu', 1)

        all_measures  = [el.get('compas', 1) for el in self._elements_map.values()
                         if el.get('compas') is not None]
        first_measure = min(all_measures) if all_measures else 1

        self.lbl_hint.setText(
            f"► Compàs {measure}  ·  Pentagrama {pentagrama}  ·  Offset {posicio:.2f}")
        self.lbl_hint.setVisible(True)

        logger.debug(
            f"Navegació → compas={measure}, pentagrama={pentagrama}, "
            f"offset={posicio:.2f}, veu={veu}, first_measure={first_measure}")

        nav_args = (measure, pentagrama, posicio, veu, first_measure)
        if self.ms_hwnd:
            self._start_navigation(*nav_args)
        else:
            self._pending_nav = nav_args

    def _start_navigation(self, measure: int, pentagrama: int,
                          posicio: float, veu: int, first_measure: int):
        if not self.ms_hwnd:
            return
        if self._nav_thread and self._nav_thread.isRunning():
            self._nav_thread.cancel()
            self._nav_thread.wait(1000)
        self._nav_thread = NavigationThread(
            self.ms_hwnd, measure, pentagrama, posicio,
            veu, first_measure, self._elements_map)
        self._nav_thread.start()

    # ── Neteja ──────────────────────────────────────────────────────────────

    def clear(self):
        self.lbl_hint.setVisible(False)
        self._pending_nav = None

        if self._loader_thread and self._loader_thread.isRunning():
            self._loader_thread.quit()
            self._loader_thread.wait(500)

        if self._nav_thread and self._nav_thread.isRunning():
            self._nav_thread.cancel()
            self._nav_thread.wait(600)

        if self.ms_process:
            # Tanca de forma neta (WM_CLOSE) per evitar que MuseScore
            # generi fitxers de crash recovery i mostri el diàleg de recuperació
            # la propera vegada que s'obri.
            if self.ms_hwnd and win32gui.IsWindow(self.ms_hwnd):
                try:
                    win32gui.PostMessage(self.ms_hwnd, win32con.WM_CLOSE, 0, 0)
                    for _ in range(15):
                        if self.ms_process.poll() is not None:
                            break
                        # Si apareix el diàleg "Vols desar?", descarta'l
                        _, dlg = _find_musescore_hwnd(self.ms_process.pid)
                        if dlg:
                            try:
                                win32gui.PostMessage(dlg, win32con.WM_CLOSE, 0, 0)
                            except Exception:
                                pass
                        time.sleep(0.1)
                except Exception:
                    pass

            if self.ms_process.poll() is None:
                self.ms_process.terminate()
            self.ms_process = None

        self.ms_hwnd = None
        self.musescore_container.set_hwnd(None)
