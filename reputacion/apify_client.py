"""Cliente minimo para la API de Apify con tope de gasto por corrida.

La autenticacion la inyecta el proxy del entorno; si se corre fuera de el,
definir APIFY_TOKEN en el entorno.
"""
import json
import os
import time
from pathlib import Path

import requests

API = "https://api.apify.com/v2"
RAW_DIR = Path(__file__).parent / "datos_raw"


def _headers():
    token = os.environ.get("APIFY_TOKEN")
    return {"Authorization": f"Bearer {token}"} if token else {}


def run_actor(actor_id: str, run_input: dict, max_usd: float, nombre: str,
              memory_mb: int = 1024, timeout_s: int = 900, usar_cache: bool = True):
    """Corre un actor, espera a que termine y guarda el dataset en datos_raw/<nombre>.json.

    max_usd limita el gasto de la corrida (maxTotalChargeUsd de Apify).
    Si ya existe el archivo y usar_cache=True, no vuelve a gastar.
    """
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    destino = RAW_DIR / f"{nombre}.json"
    if usar_cache and destino.exists():
        return json.loads(destino.read_text(encoding="utf-8"))

    actor = actor_id.replace("/", "~")
    r = requests.post(
        f"{API}/acts/{actor}/runs",
        params={"maxTotalChargeUsd": max_usd, "memory": memory_mb},
        json=run_input, headers=_headers(), timeout=60,
    )
    if not r.ok:
        raise RuntimeError(f"Apify {r.status_code}: {r.text[:400]}")
    run = r.json()["data"]
    run_id = run["id"]
    t0 = time.time()
    while run["status"] in ("READY", "RUNNING"):
        if time.time() - t0 > timeout_s:
            requests.post(f"{API}/actor-runs/{run_id}/abort", headers=_headers(), timeout=30)
            break
        time.sleep(8)
        run = requests.get(f"{API}/actor-runs/{run_id}", headers=_headers(), timeout=30).json()["data"]

    items = []
    offset = 0
    while True:
        resp = requests.get(
            f"{API}/datasets/{run['defaultDatasetId']}/items",
            params={"clean": "true", "format": "json", "offset": offset, "limit": 1000},
            headers=_headers(), timeout=120,
        )
        resp.raise_for_status()
        lote = resp.json()
        items.extend(lote)
        if len(lote) < 1000:
            break
        offset += 1000

    costo = run.get("usageTotalUsd")
    print(f"[apify] {nombre}: status={run['status']} items={len(items)} costo~{costo}")
    destino.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    return items


def gasto_mes():
    d = requests.get(f"{API}/users/me/limits", headers=_headers(), timeout=30).json()["data"]
    return d["current"]["monthlyUsageUsd"], d["limits"]["maxMonthlyUsageUsd"]
