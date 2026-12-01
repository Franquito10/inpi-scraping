"""Resumen diario por Telegram (Vercel Cron)."""
import os as _os, sys as _sys
_aqui = _os.path.dirname(_os.path.abspath(__file__))
_sys.path[:0] = [_aqui, _os.path.dirname(_aqui)]
from http.server import BaseHTTPRequestHandler
from _base import responder
from monitor_redes import nube


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if not nube.autorizado_cron(self.headers.get("authorization")):
            return responder(self, 401, {"error": "no autorizado"})
        try:
            responder(self, 200, nube.resumen_diario())
        except Exception as e:
            nube.log.exception("resumen")
            responder(self, 500, {"error": str(e)[:300]})
