"""Guarda las bases SQLite en la nube (para correr en Vercel, donde el disco no persiste).

Hay dos archivos:
  - redes.db: publicaciones, personas, resumenes, estado. Lo escriben SOLO las revisiones
    automaticas (un proceso por vez).
  - bot.db: suscriptores, alertas y accesos. Lo escribe SOLO el bot de Telegram.
Asi el bot y las revisiones nunca se pisan.

Dos opciones: Vercel Blob (si hay BLOB_READ_WRITE_TOKEN) o un key-value store de Apify
(con APIFY_TOKEN, comprimido con gzip). `crear()` elige solo.
"""

import os
import gzip
import logging
from pathlib import Path

import requests

log = logging.getLogger("redes.almacen")

API = os.environ.get("VERCEL_BLOB_API_URL", "https://vercel.com/api/blob")
VERSION_API = "11"


class Blob:
    def __init__(self, token: str | None = None, prefijo: str | None = None, sesion=None):
        self.token = token or os.environ.get("BLOB_READ_WRITE_TOKEN", "")
        if not self.token:
            raise RuntimeError("Falta BLOB_READ_WRITE_TOKEN")
        # el prefijo secreto hace que las URLs publicas del store no se puedan adivinar
        self.prefijo = (prefijo or os.environ.get("BLOB_PREFIJO", "monitor")).strip("/")
        self.http = sesion or requests.Session()
        self.h = {"authorization": f"Bearer {self.token}", "x-api-version": VERSION_API}

    def _ruta(self, nombre: str) -> str:
        return f"{self.prefijo}/{nombre}"

    def url_de(self, nombre: str) -> str | None:
        r = self.http.get(API, params={"prefix": self._ruta(nombre), "limit": 10}, headers=self.h, timeout=30)
        r.raise_for_status()
        for b in r.json().get("blobs", []):
            if b["pathname"] == self._ruta(nombre):
                return b["url"]
        return None

    def bajar(self, nombre: str, destino: Path) -> bool:
        url = self.url_de(nombre)
        if not url:
            return False
        # el parametro evita servir una copia vieja del CDN
        r = self.http.get(url, params={"v": os.urandom(4).hex()}, headers={"authorization": self.h["authorization"]},
                          timeout=60)
        r.raise_for_status()
        Path(destino).write_bytes(r.content)
        log.info("Bajado %s (%d KB)", nombre, len(r.content) // 1024)
        return True

    def subir(self, nombre: str, origen: Path) -> str:
        data = Path(origen).read_bytes()
        r = self.http.put(API, params={"pathname": self._ruta(nombre)}, data=data, timeout=120, headers={
            **self.h, "x-content-type": "application/octet-stream", "x-add-random-suffix": "0",
            "x-allow-overwrite": "1", "x-cache-control-max-age": "60"})
        if r.status_code >= 400:
            raise RuntimeError(f"Blob (subir {nombre}): HTTP {r.status_code} {r.text[:200]}")
        log.info("Subido %s (%d KB)", nombre, len(data) // 1024)
        return r.json().get("url", "")


class ApifyKV:
    """Key-value store de Apify con nombre fijo; los archivos se guardan comprimidos."""
    API = "https://api.apify.com/v2/key-value-stores"

    def __init__(self, token: str | None = None, nombre: str | None = None, sesion=None):
        self.token = token or os.environ.get("APIFY_TOKEN", "")
        if not self.token:
            raise RuntimeError("Falta APIFY_TOKEN")
        self.nombre = nombre or os.environ.get("ALMACEN_NOMBRE", "monitor-redes-tucuman")
        self.http = sesion or requests.Session()
        self.h = {"authorization": f"Bearer {self.token}"}
        self._id = None

    @property
    def id(self) -> str:
        if not self._id:   # crea el store la primera vez; despues devuelve el existente
            r = self.http.post(self.API, params={"name": self.nombre}, headers=self.h, timeout=30)
            r.raise_for_status()
            self._id = r.json()["data"]["id"]
        return self._id

    def bajar(self, nombre: str, destino: Path) -> bool:
        r = self.http.get(f"{self.API}/{self.id}/records/{nombre}.gz", headers=self.h, timeout=60)
        if r.status_code == 404:
            return False
        r.raise_for_status()
        data = r.content
        try:
            data = gzip.decompress(data)
        except OSError:
            pass   # ya venia descomprimido
        Path(destino).write_bytes(data)
        log.info("Bajado %s (%d KB)", nombre, len(data) // 1024)
        return True

    def subir(self, nombre: str, origen: Path) -> str:
        data = gzip.compress(Path(origen).read_bytes(), 6)
        r = self.http.put(f"{self.API}/{self.id}/records/{nombre}.gz", data=data, timeout=120,
                          headers={**self.h, "content-type": "application/gzip"})
        if r.status_code >= 400:
            raise RuntimeError(f"Apify KV (subir {nombre}): HTTP {r.status_code} {r.text[:200]}")
        log.info("Subido %s (%d KB comprimido)", nombre, len(data) // 1024)
        return nombre


def crear():
    return Blob() if os.environ.get("BLOB_READ_WRITE_TOKEN") else ApifyKV()
