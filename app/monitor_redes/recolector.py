"""Corrida de scraping: recorre plataformas, asigna cada publicacion a su persona,
la clasifica y la guarda. Devuelve las publicaciones nuevas."""

import os
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta

from .config import PLATAFORMAS, NOMBRE_RED, normalizar
from .db import DB
from .analisis import clasificar
from .scrapers import ApifyBackend, DemoBackend, ErrorScraping

log = logging.getLogger("redes.recolector")


def crear_backend(cfg: dict):
    sc = cfg.get("scraping") or {}
    nombre = sc.get("backend", "apify")
    if nombre == "demo":
        return DemoBackend()
    return ApifyBackend(os.environ.get("APIFY_TOKEN", ""), sc.get("actores") or {},
                        sc.get("timeout_minutos", 15),
                        tope_usd_por_corrida=sc.get("tope_usd_por_red_y_corrida"))


class SinPresupuesto(ErrorScraping):
    pass


def _mes() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def gasto_propio(db: DB) -> float:
    """USD que gasto ESTE monitor en el mes (la cuenta de Apify puede ser compartida)."""
    return float(db.get_estado(f"gasto:{_mes()}", "0") or 0)


def controlar_presupuesto(cfg: dict, db: DB, backend) -> tuple[float, float] | None:
    """Frena el scraping si este monitor llego a su tope mensual, o si a la cuenta de Apify
    (compartida con otros proyectos) le queda menos de `reserva_cuenta_usd`."""
    if not hasattr(backend, "uso_mensual"):
        return None
    sc = cfg.get("scraping") or {}
    propio, tope = gasto_propio(db), float(sc.get("presupuesto_usd_mes") or 1e9)
    if propio >= tope:
        raise SinPresupuesto(f"Este monitor ya gastó {propio:.2f} USD de su tope de {tope:.2f} USD del mes. "
                             f"Scraping pausado hasta el mes que viene (o subí presupuesto_usd_mes).")
    try:
        usado, limite = backend.uso_mensual()
    except Exception as e:
        log.warning("No pude consultar el gasto de Apify: %s", e)
        return propio, tope
    reserva = float(sc.get("reserva_cuenta_usd", 0.5))
    if usado >= limite - reserva:
        raise SinPresupuesto(f"La cuenta de Apify (compartida) ya usó {usado:.2f} de {limite:.2f} USD del mes. "
                             f"Scraping pausado para no dejar sin crédito a los otros proyectos.")
    db.set_estado("apify_cuenta", f"{usado:.4f}/{limite:.2f}")
    return propio, tope


def _claves(texto: str) -> set[str]:
    t = normalizar(texto or "").strip().rstrip("/")
    if not t:
        return set()
    out = {t}
    for pref in ("https://", "http://", "www.", "m.", "mobile."):
        if t.startswith(pref):
            t = t[len(pref):]
    out.add(t)
    # usuario final de la URL
    ult = t.split("?")[0].rstrip("/").split("/")[-1].lstrip("@")
    if ult:
        out.add(ult)
    if "id=" in t:
        out.add(t.split("id=")[1].split("&")[0])
    return out


def _indice(cuentas: list[dict]) -> dict[str, dict]:
    idx = {}
    for c in cuentas:
        for k in _claves(c["usuario"]) | _claves(c["url"]):
            idx[k] = c
    return idx


def _asignar(pub: dict, idx: dict, cuentas: list[dict]) -> dict | None:
    for campo in ("usuario", "entrada"):
        for k in _claves(str(pub.get(campo) or "")):
            if k in idx:
                return idx[k]
    if len(cuentas) == 1:
        return cuentas[0]
    return None


def recolectar(cfg: dict, db: DB, backend=None, plataformas=None, solo_persona: str | None = None,
               dias: int | None = None) -> dict:
    """Scrapea. Sin `dias`, cada red trae solo lo publicado desde su ultima corrida exitosa
    (con 2 h de margen); la primera vez trae `dias_iniciales`. Con `dias`, fuerza ese rango."""
    sc = cfg.get("scraping") or {}
    backend = backend or crear_backend(cfg)
    maximo = sc.get("max_por_cuenta", 10)
    plataformas = plataformas or sc.get("plataformas") or list(PLATAFORMAS)
    inicio = datetime.now(timezone.utc)
    nuevas, actualizadas, errores = [], 0, []
    presupuesto = controlar_presupuesto(cfg, db, backend)
    gasto_inicial = getattr(backend, "gasto", 0.0)

    personas = db.personas()
    if solo_persona:
        personas = [p for p in personas if p["slug"] == solo_persona]

    # 1) armar el pedido de cada red
    planes = []
    for red in plataformas:
        cuentas = [dict(p["cuentas"][red], persona_id=p["id"], nombre=p["nombre"])
                   for p in personas if red in p["cuentas"]]
        if not cuentas:
            continue
        ultimo = db.get_estado(f"ultimo_ok:{red}")
        if dias is None and ultimo and not solo_persona:
            desde = datetime.fromisoformat(ultimo) - timedelta(hours=2)
            desde = max(desde, inicio - timedelta(days=sc.get("dias_iniciales", 7)))
        else:
            desde = inicio - timedelta(days=dias or sc.get("dias_iniciales", 7))
            if not solo_persona:
                previo = db.get_estado("cobertura_desde")
                if not previo or desde.isoformat() < previo:
                    db.set_estado("cobertura_desde", desde.isoformat())
        log.info("%s: %d cuentas, desde %s", NOMBRE_RED[red], len(cuentas), desde.strftime("%d/%m %H:%M UTC"))
        planes.append((red, cuentas, desde))

    # 2) scrapear todas las redes en paralelo (Apify hace el trabajo; aca solo se espera)
    def _scrapear(plan):
        red, cuentas, desde = plan
        try:
            return backend.scrapear(red, cuentas, desde, maximo), None
        except Exception as e:  # una red caida no frena las otras
            return None, e
    with ThreadPoolExecutor(max_workers=max(1, len(planes))) as ex:
        resultados = list(ex.map(_scrapear, planes))

    # 3) guardar (en un solo hilo: SQLite)
    for (red, cuentas, desde), (pubs, error) in zip(planes, resultados):
        corte = desde - timedelta(days=1)
        if error is not None:
            log.error("%s fallo: %s", NOMBRE_RED[red], error)
            errores.append(f"{NOMBRE_RED[red]}: {error}")
            for c in cuentas:
                db.marcar_cuenta(c["persona_id"], red, str(error)[:300])
            continue
        idx = _indice(cuentas)
        sin_asignar = 0
        for pub in pubs:
            cuenta = _asignar(pub, idx, cuentas)
            if not cuenta:
                sin_asignar += 1
                continue
            if pub.get("fecha") and pub["fecha"] < corte:
                continue
            cl = clasificar(pub["texto"], pub.get("hashtags"))
            fila = dict(pub, **cl, persona_id=cuenta["persona_id"])
            fila["fecha"] = (pub["fecha"] or inicio).strftime("%Y-%m-%dT%H:%M:%SZ")
            fila.pop("usuario", None)
            fila.pop("entrada", None)
            if db.guardar_publicacion(fila):
                nuevas.append(fila)
            else:
                actualizadas += 1
        if sin_asignar:
            log.warning("%s: %d publicaciones sin persona asignada", NOMBRE_RED[red], sin_asignar)
        for c in cuentas:
            db.marcar_cuenta(c["persona_id"], red, None)
        if not solo_persona:
            db.set_estado(f"ultimo_ok:{red}", inicio.isoformat())

    fin = datetime.now(timezone.utc)
    db.registrar_corrida(inicio, fin, getattr(backend, "nombre", "?"), len(nuevas), actualizadas, errores)
    log.info("Corrida terminada: %d nuevas, %d actualizadas, %d errores", len(nuevas), actualizadas, len(errores))
    if presupuesto:
        gastado = getattr(backend, "gasto", 0.0) - gasto_inicial
        total = gasto_propio(db) + gastado
        db.set_estado(f"gasto:{_mes()}", f"{total:.4f}")
        db.set_estado("apify_uso", f"{total:.4f}/{presupuesto[1]:.2f}")
        log.info("Corrida: %.3f USD · este monitor lleva %.2f de %.2f USD en el mes", gastado, total, presupuesto[1])
    return {"nuevas": nuevas, "actualizadas": actualizadas, "errores": errores}


def reclasificar(db: DB) -> int:
    """Vuelve a clasificar todo (util si se editan los diccionarios de analisis.py)."""
    n = 0
    for p in db.publicaciones():
        cl = clasificar(p["texto"] or "", p["hashtags"])
        db.actualizar_clasificacion(p["id"], cl["temas"], cl["actividades"], cl["lugares"])
        n += 1
    return n
