"""Datos del dashboard (requiere la clave en la cabecera x-clave)."""
import os as _os, sys as _sys
_aqui = _os.path.dirname(_os.path.abspath(__file__))
_sys.path[:0] = [_aqui, _os.path.dirname(_aqui)]
from http.server import BaseHTTPRequestHandler
from _base import responder
from monitor_redes import nube


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if not nube.clave_valida(self.headers.get("x-clave")):
            return responder(self, 401, {"error": "clave incorrecta"})
        try:
            responder(self, 200, nube.datos(), comprimir=True)
        except Exception as e:
            nube.log.exception("datos")
            responder(self, 500, {"error": str(e)[:300]})
