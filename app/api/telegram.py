"""Webhook del bot de Telegram."""
import os
import hmac
import json
import os as _os, sys as _sys
_aqui = _os.path.dirname(_os.path.abspath(__file__))
_sys.path[:0] = [_aqui, _os.path.dirname(_aqui)]
from http.server import BaseHTTPRequestHandler
from _base import responder
from monitor_redes import nube


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        secreto = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")
        llegado = self.headers.get("x-telegram-bot-api-secret-token") or ""
        if not secreto or not hmac.compare_digest(llegado.encode(), secreto.encode()):
            return responder(self, 401, {"error": "no autorizado"})
        try:
            largo = int(self.headers.get("content-length") or 0)
            nube.telegram(json.loads(self.rfile.read(largo) or b"{}"))
        except Exception:
            nube.log.exception("telegram")   # igual respondemos 200 para que Telegram no reintente
        responder(self, 200, {"ok": True})

    def do_GET(self):
        responder(self, 200, {"ok": True, "bot": "monitor de redes"})
