"""Utilidades comunes de las funciones de Vercel."""
import os
import sys
import json
import gzip

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def responder(h, codigo: int, cuerpo, tipo: str = "application/json; charset=utf-8", comprimir: bool = False):
    if not isinstance(cuerpo, (bytes, bytearray)):
        cuerpo = json.dumps(cuerpo, ensure_ascii=False).encode()
    h.send_response(codigo)
    h.send_header("Content-Type", tipo)
    h.send_header("Cache-Control", "no-store")
    h.send_header("X-Robots-Tag", "noindex, nofollow")
    if comprimir and "gzip" in (h.headers.get("accept-encoding") or ""):
        cuerpo = gzip.compress(cuerpo, 6)
        h.send_header("Content-Encoding", "gzip")
    h.send_header("Content-Length", str(len(cuerpo)))
    h.end_headers()
    h.wfile.write(cuerpo)
