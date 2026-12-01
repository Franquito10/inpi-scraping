"""Version web del dashboard para publicar (Vercel u otro hosting estatico).

Los datos van CIFRADOS dentro del HTML (AES-256-GCM, clave derivada con PBKDF2-SHA256):
la pagina es publica, pero sin la clave no se puede leer nada. La clave se ingresa en
la pagina o viaja en el link (#k=CLAVE), que el navegador nunca envia al servidor.

  python -m monitor_redes web        -> genera web/index.html (para subir al repo / hosting)
  python -m monitor_redes publicar   -> ademas lo sube a Vercel si hay VERCEL_TOKEN en .env
"""

import os
import gzip
import json
import base64
import hashlib
import logging
import secrets
from pathlib import Path

import requests
from jinja2 import Environment, FileSystemLoader

from .config import PAQUETE, RAIZ
from .dashboard import datos_dashboard

log = logging.getLogger("redes.publicar")

ITERACIONES = 310_000
VERCEL_JSON = {
    "cleanUrls": True,
    "headers": [{"source": "/(.*)", "headers": [
        {"key": "X-Robots-Tag", "value": "noindex, nofollow"},
        {"key": "Referrer-Policy", "value": "no-referrer"},
        {"key": "Cache-Control", "value": "no-cache"},
    ]}],
}


def cifrar(datos: dict, clave: str) -> dict:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if len(clave) < 12:
        raise ValueError("La clave del dashboard web tiene que tener al menos 12 caracteres")
    sal, iv = secrets.token_bytes(16), secrets.token_bytes(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=sal, iterations=ITERACIONES).derive(clave.encode())
    plano = gzip.compress(json.dumps(datos, ensure_ascii=False, separators=(",", ":")).encode(), 9)
    b = lambda x: base64.b64encode(x).decode()
    return {"v": 1, "iter": ITERACIONES, "salt": b(sal), "iv": b(iv), "datos": b(AESGCM(key).encrypt(iv, plano, None))}


def descifrar(paquete: dict, clave: str) -> dict:
    """Inversa de cifrar (para tests)."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    d = lambda x: base64.b64decode(x)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=d(paquete["salt"]),
                     iterations=paquete["iter"]).derive(clave.encode())
    return json.loads(gzip.decompress(AESGCM(key).decrypt(d(paquete["iv"]), d(paquete["datos"]), None)))


def generar_web(cfg: dict, db, clave: str, salida: Path | None = None, resumidor=None,
                titulo: str = "Monitor de Redes · Tucumán") -> Path:
    salida = Path(salida or RAIZ / "web")
    salida.mkdir(parents=True, exist_ok=True)
    env = Environment(loader=FileSystemLoader(PAQUETE / "plantillas"), autoescape=True)
    paquete = cifrar(datos_dashboard(cfg, db, resumidor), clave)
    html = env.get_template("dashboard.html").render(cifrado=paquete, datos=None, titulo=titulo)
    (salida / "index.html").write_text(html, encoding="utf-8")
    (salida / "vercel.json").write_text(json.dumps(VERCEL_JSON, indent=2), encoding="utf-8")
    log.info("Web cifrada generada en %s", salida)
    return salida


def publicar_vercel(carpeta: Path, token: str, proyecto: str, equipo: str | None = None,
                    sesion=None) -> str:
    """Sube los archivos de `carpeta` como deployment de produccion. Devuelve la URL."""
    http = sesion or requests.Session()
    h = {"Authorization": f"Bearer {token}"}
    params = {"teamId": equipo} if equipo else {}
    archivos = []
    for f in sorted(Path(carpeta).iterdir()):
        if not f.is_file():
            continue
        data = f.read_bytes()
        sha = hashlib.sha1(data).hexdigest()
        r = http.post("https://api.vercel.com/v2/files", params=params, data=data, timeout=120,
                      headers={**h, "x-vercel-digest": sha, "Content-Type": "application/octet-stream"})
        if r.status_code >= 400:
            raise RuntimeError(f"Vercel (subir {f.name}): HTTP {r.status_code} {r.text[:200]}")
        archivos.append({"file": f.name, "sha": sha, "size": len(data)})
    r = http.post("https://api.vercel.com/v13/deployments", params={**params, "skipAutoDetectionConfirmation": "1"},
                  headers=h, timeout=120,
                  json={"name": proyecto, "project": proyecto, "files": archivos, "target": "production",
                        "projectSettings": {"framework": None, "buildCommand": None, "outputDirectory": None}})
    if r.status_code >= 400:
        raise RuntimeError(f"Vercel (deploy): HTTP {r.status_code} {r.text[:300]}")
    return "https://" + r.json().get("url", "")


def publicar(cfg: dict, db, resumidor=None) -> str | None:
    """Genera la web cifrada y, si hay VERCEL_TOKEN, la publica. Devuelve la URL o None."""
    wcfg = cfg.get("web") or {}
    clave = os.environ.get("DASHBOARD_CLAVE", "")
    if not clave:
        log.info("Sin DASHBOARD_CLAVE: no se genera la version web")
        return None
    carpeta = generar_web(cfg, db, clave, resumidor=resumidor)
    token = os.environ.get("VERCEL_TOKEN", "")
    if not token:
        return None
    url = publicar_vercel(carpeta, token, wcfg.get("proyecto_vercel", "monitor-redes-tucuman"), wcfg.get("equipo_vercel"))
    log.info("Publicado en Vercel: %s", url)
    return url
