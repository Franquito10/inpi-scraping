"""Unifica los datasets crudos en tablas homogeneas (posts y comentarios).

Los autores de comentarios se seudonimizan (hash) para no exponer usuarios particulares
en los entregables; el usuario original queda solo en datos_raw/ (fuera de git).
"""
import hashlib
import json
import re
from pathlib import Path

import pandas as pd

RAW = Path(__file__).parent / "datos_raw"
OUT = Path(__file__).parent / "datos"
SANTERO_IG = "santerojulian"
SANTERO_X = "juliansantero"


def _load(nombre):
    f = RAW / f"{nombre}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def seudonimo(usuario):
    if not usuario:
        return None
    return "u_" + hashlib.sha1(str(usuario).lower().encode()).hexdigest()[:10]


def posts_instagram():
    filas = []
    for nombre, origen in (("ig_santero_posts", "propia"), ("ig_terceros_posts", "tercero")):
        for p in _load(nombre):
            if not p.get("timestamp"):
                continue
            filas.append({
                "plataforma": "instagram", "origen": origen, "cuenta": p.get("ownerUsername"),
                "post_id": p.get("shortCode"), "url": p.get("url"), "fecha": p.get("timestamp"),
                "tipo": p.get("type"), "texto": p.get("caption") or "",
                "likes": p.get("likesCount"), "comentarios": p.get("commentsCount"),
                "vistas": p.get("videoPlayCount") or p.get("videoViewCount"),
                "patrocinado": bool(p.get("paidPartnership")),
                "menciones": ",".join(p.get("mentions") or []),
                "hashtags": ",".join(p.get("hashtags") or []),
                "fijado": bool(p.get("isPinned")),
                "menciona_santero": "santero" in ((p.get("caption") or "") + " " +
                                                  " ".join(p.get("mentions") or [])).lower(),
            })
    df = pd.DataFrame(filas).drop_duplicates(["post_id"])
    df["fecha"] = pd.to_datetime(df["fecha"], utc=True)
    if not df.empty:
        df["likes"] = pd.to_numeric(df["likes"], errors="coerce")
        df.loc[df["likes"] < 0, "likes"] = pd.NA  # likes ocultos
    return df


def comentarios_instagram(posts):
    relevantes = posts[(posts["origen"] == "propia") | posts["menciona_santero"]]
    meta = relevantes.set_index("post_id")[["origen", "cuenta", "fecha", "url"]].to_dict("index")
    filas = []

    def add(c, post_id, fuente):
        if post_id not in meta:
            return  # post de tercero que no habla de Santero
        m = meta[post_id]
        autor = c.get("ownerUsername") or (c.get("owner") or {}).get("username")
        filas.append({
            "plataforma": "instagram", "fuente": fuente, "origen": m.get("origen"),
            "cuenta_post": m.get("cuenta"), "post_id": post_id, "post_fecha": m.get("fecha"),
            "comentario_id": str(c.get("id")), "fecha": c.get("timestamp"),
            "texto": c.get("text") or "", "likes": c.get("likesCount") or 0,
            "autor": seudonimo(autor), "autor_es_santero": (autor or "").lower() == SANTERO_IG,
            "_autor_raw": autor,
        })

    for nombre in ("ig_santero_posts", "ig_terceros_posts"):
        for p in _load(nombre):
            for c in p.get("latestComments") or []:
                add(c, p.get("shortCode"), "inline")
    for nombre in ("ig_comentarios_santero", "ig_comentarios_terceros"):
        for c in _load(nombre):
            url = c.get("postUrl") or c.get("inputUrl") or ""
            m = re.search(r"/(?:p|reel|tv)/([^/?#]+)", url)
            add(c, m.group(1) if m else None, "completo")
    df = pd.DataFrame(filas)
    if df.empty:
        return df
    df = df.drop_duplicates("comentario_id")
    df["fecha"] = pd.to_datetime(df["fecha"], utc=True, errors="coerce")
    return df


def posts_facebook():
    filas = []
    for p in _load("fb_posts") + _load("fb_posts_2025"):
        filas.append({
            "plataforma": "facebook", "origen": "propia", "cuenta": "JulianSanteroOficial",
            "post_id": p.get("postId"), "url": p.get("url"), "fecha": p.get("time"),
            "tipo": "reel" if "/reel/" in (p.get("url") or "") else "post", "texto": p.get("text") or "",
            "likes": p.get("likes"), "comentarios": p.get("comments"), "compartidos": p.get("shares"),
            "r_like": p.get("reactionLikeCount"), "r_love": p.get("reactionLoveCount"),
            "r_care": p.get("reactionCareCount"), "r_haha": p.get("reactionHahaCount"),
            "r_wow": p.get("reactionWowCount"), "r_sad": p.get("reactionSadCount"),
            "r_angry": p.get("reactionAngryCount"), "patrocinado": bool(p.get("paidPartnership")),
        })
    df = pd.DataFrame(filas).drop_duplicates("post_id")
    if not df.empty:
        df["fecha"] = pd.to_datetime(df["fecha"], utc=True)
    return df


def comentarios_facebook(posts_fb):
    por_url = {}
    for _, p in posts_fb.iterrows():
        por_url[p["url"]] = p
    filas = []

    def add(c, url, fuente):
        p = por_url.get(url)
        autor = (c.get("author") or {}).get("name") or c.get("profileName")
        filas.append({
            "plataforma": "facebook", "fuente": fuente, "origen": "propia",
            "cuenta_post": "JulianSanteroOficial",
            "post_id": None if p is None else p["post_id"],
            "post_fecha": None if p is None else p["fecha"],
            "comentario_id": str(c.get("commentId") or c.get("id")), "fecha": c.get("date"),
            "texto": c.get("text") or "", "likes": c.get("likesCount") or 0,
            "autor": seudonimo(autor), "autor_es_santero": "santero" in (autor or "").lower(),
            "_autor_raw": autor,
        })

    for p in _load("fb_posts") + _load("fb_posts_2025"):
        for c in p.get("topComments") or []:
            add(c, p.get("url"), "inline")
    for c in _load("fb_comentarios") + _load("fb_comentarios_2"):
        add(c, c.get("facebookUrl"), "completo")
    df = pd.DataFrame(filas)
    if df.empty:
        return df
    df = df.drop_duplicates("comentario_id")
    df["fecha"] = pd.to_datetime(df["fecha"], utc=True, errors="coerce")
    return df


BUSQUEDAS_X = {0: "propios", 1: "respuestas_a_santero", 2: "menciona_nombre", 3: "menciona_apellido_contexto"}


def tweets():
    filas = []
    for t in _load("x_tweets"):
        a = t.get("author") or {}
        if not t.get("id") or not t.get("text"):
            continue
        filas.append({
            "plataforma": "x", "fuente": BUSQUEDAS_X.get(t.get("searchTermIndex"), "?"),
            "origen": "tercero", "comentario_id": str(t.get("id")), "fecha": t.get("createdAt"),
            "texto": t.get("text"), "likes": t.get("likeCount") or 0,
            "retweets": t.get("retweetCount") or 0, "respuestas": t.get("replyCount") or 0,
            "vistas": t.get("viewCount") or 0, "es_respuesta": bool(t.get("isReply")),
            "url": t.get("url"), "autor": seudonimo(a.get("userName")),
            "autor_seguidores": a.get("followers"), "autor_siguiendo": a.get("following"),
            "autor_verificado": bool(a.get("isBlueVerified") or a.get("isVerified")),
            "autor_es_medio": False, "_autor_raw": a.get("userName"), "_autor_nombre": a.get("name"),
            "_autor_bio": (a.get("description") or a.get("profile_bio", {}) or "") if isinstance(a.get("description"), str) else "",
        })
    df = pd.DataFrame(filas).drop_duplicates("comentario_id")
    df["fecha"] = pd.to_datetime(df["fecha"], format="%a %b %d %H:%M:%S %z %Y", utc=True, errors="coerce")
    return df


PERIODO = (pd.Timestamp("2025-01-01", tz="UTC"), pd.Timestamp("2026-12-31 23:59", tz="UTC"))


def filtrar_periodo(df, col="fecha"):
    return df[(df[col] >= PERIODO[0]) & (df[col] <= PERIODO[1])].copy()


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    p = posts_instagram()
    c = comentarios_instagram(p)
    print(p.groupby(["cuenta"]).size(), len(c))
