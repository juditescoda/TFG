"""
Servidor HTTP local per comunicar-se amb el plugin de MuseScore.

El plugin fa polling cada 400ms a http://127.0.0.1:7890/command.
Quan Python crida navigate(), el plugin rep el nou comandament i selecciona
l'element corresponent directament des de l'API interna de MuseScore,
sense cap simulació de teclat.
"""
import json
import threading
import logging
from http.server import HTTPServer, BaseHTTPRequestHandler

logger = logging.getLogger(__name__)

PORT = 7890
_current: dict = {"version": 0, "measure": 1, "staff": 1,
                  "offset": 0.0, "voice": 1, "first_measure": 1}
_lock = threading.Lock()
_server: HTTPServer | None = None


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/command":
            with _lock:
                body = json.dumps(_current).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, fmt, *args):
        pass  # silenci


def start() -> bool:
    """Inicia el servidor en un thread de fons. Retorna True si OK."""
    global _server
    if _server:
        return True
    try:
        _server = HTTPServer(("127.0.0.1", PORT), _Handler)
        t = threading.Thread(target=_server.serve_forever, daemon=True)
        t.start()
        logger.info(f"Nav server escoltant al port {PORT}")
        return True
    except OSError as e:
        logger.warning(f"Nav server no ha pogut iniciar (port {PORT}): {e}")
        return False


def navigate(measure: int, staff: int, offset: float,
             voice: int = 1, first_measure: int = 1) -> None:
    """Actualitza el comandament de navegació per al plugin de MuseScore."""
    global _current
    with _lock:
        _current = {
            "version": _current["version"] + 1,
            "measure": measure,
            "staff":   staff,
            "offset":  offset,
            "voice":   voice,
            "first_measure": first_measure,
        }
