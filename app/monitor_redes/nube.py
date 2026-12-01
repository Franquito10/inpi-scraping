"""Modo nube (Vercel): cada funcion baja las bases de Vercel Blob a /tmp, hace su trabajo
y sube lo que cambio.

  ciclo()          -> cron: scrapea lo nuevo, avisa por Telegram, guarda resumenes (sube redes.db)
  resumen_diario() -> cron: manda el resumen del dia
  telegram(update) -> webhook del bot (sube bot.db si cambio algo)
  datos(clave)     -> JSON del dashboard (solo lectura)
"""

import os
import hmac
import json
import logging
from pathlib import Path

import requests

from .config import cargar_settings, cargar_personas
from .db import DB
from .almacen import crear as Blob

log = logging.getLogger("redes.nube")
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

TMP = Path(os.environ.get("MR_TMP", "/tmp/monitor"))


def _cfg() -> dict:
    cfg = cargar_settings()
    cfg["rutas"]["db"] = str(TMP / "redes.db")
    cfg["rutas"]["dashboard"] = str(TMP / "dashboard.html")
    return cfg


def _abrir(blob: Blob, cfg: dict) -> DB:
    TMP.mkdir(parents=True, exist_ok=True)
    for nombre in ("redes.db", "bot.db"):
        destino = TMP / nombre
        if destino.exists():
            destino.unlink()
        blob.bajar(nombre, destino)
    db = DB(TMP / "redes.db", TMP / "bot.db")
    db.sincronizar_personas(cargar_personas(cfg))
    return db


def url_base() -> str:
    host = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL") or os.environ.get("VERCEL_URL", "")
    return f"https://{host}" if host else ""


def url_dashboard() -> str:
    clave = os.environ.get("DASHBOARD_CLAVE", "")
    return url_base() + "/" + (f"#k={clave}" if clave else "")


def disparar_ciclo() -> None:
    """Lanza una revision en otra invocacion (para /actualizar) sin esperar el resultado."""
    try:
        requests.get(url_base() + "/api/cron", timeout=3,
                     headers={"authorization": f"Bearer {os.environ.get('CRON_SECRET', '')}"})
    except requests.RequestException:
        pass   # el timeout es esperado: la revision sigue corriendo en su propia funcion


def _bot(cfg, db):
    from .bot import Bot, TelegramAPI
    return Bot(cfg, db, api=TelegramAPI(os.environ.get("TELEGRAM_BOT_TOKEN", "")),
               al_actualizar=disparar_ciclo, url_dashboard=url_dashboard())


def autorizado_cron(cabecera: str | None) -> bool:
    secreto = os.environ.get("CRON_SECRET", "")
    return bool(secreto) and hmac.compare_digest((cabecera or "").encode(), f"Bearer {secreto}".encode())


def ciclo() -> dict:
    cfg, blob = _cfg(), Blob()
    db = _abrir(blob, cfg)
    bot = _bot(cfg, db)
    res = bot.ciclo_scraping(generar=False) or {}
    # precalcular resumenes (con IA si hay ANTHROPIC_API_KEY) para que el dashboard los muestre
    from .dashboard import datos_dashboard
    datos_dashboard(cfg, db, bot.resumidor)
    blob.subir("redes.db", TMP / "redes.db")
    return {"nuevas": len(res.get("nuevas", [])), "errores": res.get("errores", [])}


def resumen_diario() -> dict:
    cfg, blob = _cfg(), Blob()
    db = _abrir(blob, cfg)
    bot = _bot(cfg, db)
    bot.difundir(bot.reporte_periodo(1))
    return {"ok": True}


def telegram(update: dict) -> None:
    msg = update.get("message") or {}
    chat = msg.get("chat") or {}
    if not msg.get("text") or "id" not in chat:
        return
    cfg, blob = _cfg(), Blob()
    db = _abrir(blob, cfg)
    bot = _bot(cfg, db)
    try:
        resp = bot.manejar(chat["id"], msg["text"], chat.get("first_name") or chat.get("title") or "")
    except Exception as e:
        log.exception("Error manejando %r", msg.get("text"))
        resp = f"⚠️ Error: {e}"
    if resp:
        bot.enviar(chat["id"], resp)
    if db.bot_modificado:
        blob.subir("bot.db", TMP / "bot.db")


def clave_valida(clave: str | None) -> bool:
    real = os.environ.get("DASHBOARD_CLAVE", "")
    return bool(real) and bool(clave) and hmac.compare_digest(clave.encode(), real.encode())


def datos() -> bytes:
    from .dashboard import datos_dashboard
    from .analisis import Resumidor
    cfg, blob = _cfg(), Blob()
    db = _abrir(blob, cfg)
    d = datos_dashboard(cfg, db, Resumidor({"analisis": {"ia": {"habilitada": False}}}))
    return json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode()
