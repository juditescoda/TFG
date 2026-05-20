import sys
import subprocess
import time
import win32gui
import win32process
import win32con
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QHBoxLayout, QPushButton, QMessageBox
from PyQt6.QtGui import QWindow
from config import MUSESCORE_PATH
import logging

logger = logging.getLogger(__name__)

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

class ScorePanel(QWidget):
    """Panell que incrusta l'aplicació nativa de MuseScore utilitzant Win32 API."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        
        self.header_layout = QHBoxLayout()
        self.title_label = QLabel("Partitura")
        self.title_label.setStyleSheet("font-size: 24px; font-weight: bold; color: #766099;")
        
        self.header_layout.addStretch()
        self.header_layout.addWidget(self.title_label)
        self.header_layout.addStretch()
        
        self.layout.addLayout(self.header_layout)
        
        self.musescore_container = EmbeddedContainer()
        self.musescore_container.setStyleSheet("background-color: white;")
        self.layout.addWidget(self.musescore_container, 1)
        
        self.ms_process = None
        self.ms_hwnd = None
        
    def load_musescore(self, musicxml_path: str):
        command = [MUSESCORE_PATH, musicxml_path]
        try:
            self.ms_process = subprocess.Popen(command)
        except Exception as e:
            logger.error(f"Error llançant MuseScore: {e}")
            QMessageBox.critical(self, "Error", f"No s'ha pogut iniciar MuseScore a la ruta:\n{MUSESCORE_PATH}\n\nDetall: {e}")
            return
            
        self.ms_hwnd = None
        attempts = 0
        while not self.ms_hwnd and attempts < 20:
            time.sleep(1.5) # Donem més temps perquè la Splash Screen desaparegui
            hwnd_candidate = self._find_musescore_hwnd()
            
            if hwnd_candidate:
                try:
                    style = win32gui.GetWindowLong(hwnd_candidate, win32con.GWL_STYLE)
                    style &= ~win32con.WS_POPUP
                    style &= ~win32con.WS_CAPTION
                    style &= ~win32con.WS_THICKFRAME
                    style |= win32con.WS_CHILD
                    win32gui.SetWindowLong(hwnd_candidate, win32con.GWL_STYLE, style)
                    
                    win32gui.SetParent(hwnd_candidate, int(self.musescore_container.winId()))
                    self.musescore_container.set_hwnd(hwnd_candidate)
                    win32gui.ShowWindow(hwnd_candidate, win32con.SW_SHOW)
                    
                    # Forçar el primer redimensionament
                    self.musescore_container._resize_hwnd()
                    
                    self.ms_hwnd = hwnd_candidate
                    logger.info(f"Finestra de MuseScore incrustada correctament: HWND {self.ms_hwnd}")
                    break
                except Exception as e:
                    logger.warning(f"Error incrustant (potser era l'Splash Screen, reintentant...): {e}")
            
            attempts += 1
            
        if not self.ms_hwnd:
            logger.error("No s'ha pogut trobar la finestra principal de MuseScore.")
            QMessageBox.warning(self, "Atenció", "MuseScore s'ha iniciat però no s'ha pogut incrustar a la finestra.")
            
    def _find_musescore_hwnd(self):
        hwnd_list = []
        def callback(hwnd, hwnds):
            title = win32gui.GetWindowText(hwnd)
            if win32gui.IsWindowVisible(hwnd) and "MuseScore" in title:
                # MuseScore 4 té una Splash Screen petita i després la finestra principal.
                # Filtrem per mida per assegurar-nos d'agafar la finestra de l'editor.
                rect = win32gui.GetWindowRect(hwnd)
                w = rect[2] - rect[0]
                h = rect[3] - rect[1]
                if w > 600 and h > 400: 
                    hwnds.append(hwnd)
            return True
            
        win32gui.EnumWindows(callback, hwnd_list)
        return hwnd_list[0] if hwnd_list else None

    def clear(self):
        if self.ms_process:
            self.ms_process.terminate()
            self.ms_process = None
        if self.musescore_container.layout():
            for i in reversed(range(self.musescore_container.layout().count())): 
                self.musescore_container.layout().itemAt(i).widget().setParent(None)
