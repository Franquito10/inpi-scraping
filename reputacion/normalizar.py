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


# ------------------------------------------------------------ publico externo ampliado
HOY = pd.Timestamp("2026-12-01", tz="UTC")


def _fecha_relativa(txt):
    """'2 weeks ago' -> fecha aproximada respecto del dia de corte (YouTube no da fecha exacta)."""
    m = re.match(r"(\d+)\s+(second|minute|hour|day|week|month|year)s?\s+ago", str(txt or ""))
    if not m:
        return pd.NaT
    n, u = int(m.group(1)), m.group(2)
    dias = {"second": 0, "minute": 0, "hour": 0, "day": 1, "week": 7, "month": 30.44, "year": 365.25}[u] * n
    return HOY - pd.Timedelta(days=dias)


def externos():
    """Posts/videos de terceros (medios en IG, YouTube, TikTok) y sus comentarios."""
    posts, coms = [], []
    for p in _load("ig_medios_posts"):
        posts.append({"plataforma": "instagram", "origen": "medios", "cuenta": p.get("ownerUsername"),
                      "post_id": p.get("shortCode"), "url": p.get("url"), "fecha": p.get("timestamp"),
                      "texto": p.get("caption") or "", "comentarios": p.get("commentsCount")})
    meta_ig = {p["post_id"]: p for p in posts}
    for c in _load("ig_medios_comentarios"):
        m = re.search(r"/(?:p|reel)/([^/?#]+)", c.get("postUrl") or "")
        pid = m.group(1) if m else None
        if pid not in meta_ig:
            continue
        coms.append({"plataforma": "instagram", "fuente": "medios", "seg": "ig_medios", "origen": "tercero",
                     "cuenta_post": meta_ig[pid]["cuenta"], "post_id": pid, "post_fecha": meta_ig[pid]["fecha"],
                     "comentario_id": "igm_" + str(c.get("id")), "fecha": c.get("timestamp"), "texto": c.get("text") or "",
                     "likes": c.get("likesCount") or 0, "autor": seudonimo(c.get("ownerUsername")),
                     "autor_es_santero": (c.get("ownerUsername") or "").lower() == SANTERO_IG})
    vids = {v.get("id"): v for v in _load("yt_busqueda") if v.get("id")}
    for vid, v in vids.items():
        posts.append({"plataforma": "youtube", "origen": "medios", "cuenta": v.get("channelName"), "post_id": vid,
                      "url": v.get("url"), "fecha": v.get("date"), "texto": v.get("title") or "",
                      "comentarios": v.get("commentsCount")})
    for c in _load("yt_comentarios"):
        v = vids.get(c.get("videoId"), {})
        autor = c.get("author") or ""
        coms.append({"plataforma": "youtube", "fuente": "videos", "seg": "youtube", "origen": "tercero",
                     "cuenta_post": v.get("channelName"), "post_id": c.get("videoId"), "post_fecha": v.get("date"),
                     "comentario_id": "yt_" + str(c.get("cid")), "fecha": _fecha_relativa(c.get("publishedTimeText")),
                     "texto": c.get("comment") or "", "likes": c.get("voteCount") or 0, "autor": seudonimo(autor),
                     "autor_es_santero": "santero" in autor.lower() or bool(c.get("authorIsChannelOwner") and "santero" in str(v.get("channelName", "")).lower())})
    tts = {}
    for v in _load("tt_busqueda"):
        tts[str(v.get("webVideoUrl"))] = v
        posts.append({"plataforma": "tiktok", "origen": "medios", "cuenta": (v.get("authorMeta") or {}).get("name"),
                      "post_id": str(v.get("id")), "url": v.get("webVideoUrl"), "fecha": v.get("createTimeISO"),
                      "texto": v.get("text") or "", "comentarios": v.get("commentCount")})
    for c in _load("tt_comentarios"):
        v = tts.get(str(c.get("videoWebUrl")), {})
        coms.append({"plataforma": "tiktok", "fuente": "videos", "seg": "tiktok", "origen": "tercero",
                     "cuenta_post": (v.get("authorMeta") or {}).get("name"), "post_id": str(v.get("id")),
                     "post_fecha": v.get("createTimeISO"), "comentario_id": "tt_" + str(c.get("cid")),
                     "fecha": c.get("createTimeISO"), "texto": c.get("text") or "", "likes": c.get("diggCount") or 0,
                     "autor": seudonimo(c.get("uniqueId")), "autor_es_santero": False})
    P = pd.DataFrame(posts).drop_duplicates("post_id")
    P["fecha"] = pd.to_datetime(P["fecha"], utc=True, errors="coerce")
    C = pd.DataFrame(coms).drop_duplicates("comentario_id")
    C["fecha"] = pd.to_datetime(C["fecha"], utc=True, errors="coerce")
    return P, C
