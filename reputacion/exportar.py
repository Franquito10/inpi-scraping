"""Compila todos los resultados en site/data.json (agregados y comentarios anonimizados)."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import estadistica as E
import normalizar as N
from hitos import HITOS

SITE = Path(__file__).parent / "site"
GRUPO = {"ig_propio": "comunidad", "fb_propio": "comunidad", "ig_terceros": "externo", "x": "externo",
         "ig_medios": "externo", "youtube": "externo", "tiktok": "externo"}


def limpiar(o):
    if isinstance(o, dict):
        return {k: limpiar(v) for k, v in o.items()}
    if isinstance(o, list):
        return [limpiar(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if np.isnan(o) else round(float(o), 4)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.strftime("%Y-%m-%d")
    return o


def registros(df):
    return limpiar(df.to_dict("records"))


def main():
    SITE.mkdir(exist_ok=True)
    it = E.cargar_items()
    it["grupo"] = it["seg"].map(GRUPO)
    v = it[it["valido"]]

    seg = E.segmentos_robusto(it)
    Pall = E.nivel_post(it)
    ext = Pall[Pall["seg"].isin(["ig_terceros", "ig_medios", "youtube", "tiktok"])]
    mp, lp, hp = E.boot_media(ext["p_pos"])
    mn, ln, hn = E.boot_media(ext["p_neg"])
    ext_agg = {"ext_pct_pos": mp, "ext_pos_lo": lp, "ext_pos_hi": hp, "ext_pct_neg": mn, "ext_neg_lo": ln,
               "ext_neg_hi": hn, "ext_piezas_total": int(len(ext)), "ext_textos_total": int(ext["n"].sum())}
    lg = E.logit_cluster(it)
    kap = E.kappa()
    kap_ext = E.kappa("fiabilidad_ext")
    vis = E.sesgo_visibilidad(it)
    men = E.mensual_robusto(it)
    P = E.nivel_post(it)

    # --- X: tono entre tweets con opinion
    x = v[v["seg"] == "x"]
    xo = x[x["s"].isin(["pos", "neg"])]
    x_op = {"tweets": len(x), "con_opinion": len(xo), "pct_con_opinion": E.r1(100 * len(xo) / len(x)),
            "pos_de_opinion": E.r1(100 * (xo["s"] == "pos").mean()),
            "neg_de_opinion": E.r1(100 * (xo["s"] == "neg").mean())}
    x_op["ic_neg_op_lo"], x_op["ic_neg_op_hi"] = E.wilson(int((xo["s"] == "neg").sum()), len(xo))
    xm = x.assign(mes=x["fecha"].dt.strftime("%Y-%m")).groupby("mes").agg(
        tweets=("s", "size"), pos=("s", lambda s: (s == "pos").sum()), neg=("s", lambda s: (s == "neg").sum())).reset_index()

    # --- motivos por grupo
    mot = []
    for g in ("comunidad", "externo", "todos"):
        d = v if g == "todos" else v[v["grupo"] == g]
        t = E.tabla_motivos(d)
        t.insert(0, "grupo", g)
        mot.append(t)
    motivos = pd.concat(mot)

    # --- publicaciones propias IG: engagement + sentimiento de sus comentarios
    p_ig, seguidores = E.engagement()
    sent = P.set_index("post_id")[["n", "p_pos", "p_neg"]]
    p_ig = p_ig.join(sent, on="post_id")
    pub = p_ig[["post_id", "fecha", "tipo", "likes", "comentarios", "vistas", "er", "n", "p_pos", "p_neg", "texto", "url"]].copy()
    pub["texto"] = pub["texto"].map(lambda t: E.anonimizar(t)[:140])
    pub["p_pos"] = (100 * pub["p_pos"]).round(1)
    pub["p_neg"] = (100 * pub["p_neg"]).round(1)
    pub["er"] = pub["er"].round(2)
    pub = pub.rename(columns={"n": "coment_clasif"}).sort_values("fecha")
    rho, p_rho = stats.spearmanr((p_ig["fecha"] - E.INICIO).dt.days, p_ig["er"])
    trim = p_ig.groupby("trimestre").agg(posts=("er", "size"), er_mediana=("er", "median"),
                                         likes_mediana=("likes", "median"), com_mediana=("comentarios", "median"),
                                         vistas_mediana=("vistas", "median")).reset_index()

    # --- posts con conversacion profunda (comentarios completos)
    prof = P[P["n"] >= 40].copy()
    posts_all = pd.concat([N.posts_instagram(), N.posts_facebook()], ignore_index=True).set_index("post_id")
    prof["texto"] = prof["post_id"].map(lambda i: E.anonimizar(posts_all["texto"].get(i, ""))[:120])
    prof["url"] = prof["post_id"].map(lambda i: posts_all["url"].get(i, ""))
    prof = prof[prof["seg"].isin(["ig_propio", "fb_propio", "ig_terceros"])]
    prof["plataforma"] = prof["seg"].map({"ig_propio": "Instagram", "fb_propio": "Facebook", "ig_terceros": "Instagram"})
    prof["cuenta"] = prof["cuenta"].fillna("JulianSanteroOficial")
    prof = prof.assign(p_pos=(100 * prof["p_pos"]).round(1), p_neg=(100 * prof["p_neg"]).round(1))
    prof = prof[["post_fecha", "seg", "plataforma", "cuenta", "n", "p_pos", "p_neg", "texto", "url"]].sort_values("post_fecha")

    # --- audiencia
    cal, cal_extra = E.calidad_audiencia()
    seg_muestra = E.muestra_seguidores()
    senales = E.senales_comentarios(it)
    reac, n_fb = E.fb_reacciones()
    bench = E.benchmark()
    fb_pag = (E._load("fb_pagina") or [{}])[0]
    xperf = (E._load("x_perfil") or [{}])[0].get("user", {})
    sb = (E._load("socialblade") or [{}])[0]
    plataformas = [
        {"red": "Instagram", "cuenta": "@santerojulian", "seguidores": seguidores["santerojulian"], "estado": "Pública, verificada",
         "publicaciones_periodo": int(len(p_ig))},
        {"red": "Facebook", "cuenta": "JulianSanteroOficial", "seguidores": fb_pag.get("followers"), "estado": "Pública, sin anuncios activos",
         "publicaciones_periodo": int(n_fb)},
        {"red": "X", "cuenta": "@JulianSantero", "seguidores": xperf.get("followers_count"), "estado": "Protegida (privada)",
         "publicaciones_periodo": None},
    ]

    # --- marcas etiquetadas (cuentas comerciales, regla: cuenta de empresa o categoria comercial)
    perfiles = {p["username"]: p for p in E._load("ig_cuentas_mencionadas") if p.get("username")}
    excluir_cat = {"Public figure", "Athlete"}
    excluir = {"actcargentina", "apat_tn"}
    marcas = []
    for u, fechas in E.marcas().items():
        p = perfiles.get(u)
        if not p or len(fechas) < 2 or u in excluir:
            continue
        cat = p.get("businessCategoryName")
        if cat in excluir_cat:
            continue
        if not (p.get("isBusinessAccount") or cat):
            continue
        marcas.append({"cuenta": "@" + u, "nombre": p.get("fullName"), "posts": len(fechas),
                       "seguidores": p.get("followersCount"), "verificada": bool(p.get("verified")),
                       "primera": min(fechas), "ultima": max(fechas)})
    marcas = sorted(marcas, key=lambda m: -m["posts"])

    # --- comentarios para el explorador (anonimizados, muestra estratificada)
    c = v[(v["texto"].str.len() >= 15) & (v["texto"].str.len() <= 260)].copy()
    c = pd.concat([d.sample(min(len(d), 260), random_state=2026) for _, d in c.groupby(["seg", "s"])])
    c["texto"] = c["texto"].map(E.anonimizar)
    coment = c[["seg", "grupo", "plataforma", "fecha", "s", "m", "texto", "likes"]].sort_values("fecha", ascending=False)
    coment["motivo"] = coment["m"].map(E.MOTIVO_TXT)

    resumen = {
        "fecha_corte": "2026-12-01", "periodo": "01/01/2025 – 01/12/2026",
        "textos_recolectados": int(len(it)), "textos_validos": int(len(v)), "spam_descartado": int((it["m"] == "spam_bot").sum()),
        "posts_propios_analizados": int(len(p_ig)), "er_mediana": round(float(p_ig["er"].median()), 2),
        "er_socialblade": sb.get("engagementRate"), "grado_socialblade": sb.get("grade"),
        "er_rho_tiempo": round(float(rho), 3), "er_p_tiempo": float(p_rho),
        "vistas_mediana_video": int(p_ig["vistas"].median()), "videos": int(p_ig["vistas"].notna().sum()),
        "seguidores_total": int(sum(p["seguidores"] or 0 for p in plataformas)),
        "posts_con_sentimiento": int((P["seg"] == "ig_propio").sum()),
        **{f"x_{k}": val for k, val in x_op.items()}, **lg, **kap, **cal_extra, **seg_muestra, **senales,
        **{f"ext_{k}": val for k, val in kap_ext.items()}, **{f"vis_{k}": val for k, val in vis.items()},
        **ext_agg, **{f"ext_{k}": val for k, val in E.externo_por_conflicto(it).items()},
        "ext_textos": int(it["seg"].isin(["ig_medios", "youtube", "tiktok"]).sum()),
        "ext_piezas": int(it[it["seg"].isin(["ig_medios", "youtube", "tiktok"])]["post_id"].nunique()),
    }
    data = {"resumen": resumen, "segmentos": registros(seg), "mensual": registros(men),
            "x_mensual": registros(xm), "motivos": registros(motivos), "publicaciones": registros(pub),
            "trimestres": registros(trim), "conversaciones": registros(prof), "calidad": registros(cal),
            "reacciones_fb": registros(reac), "benchmark": registros(bench), "plataformas": limpiar(plataformas),
            "marcas": limpiar(marcas), "hitos": HITOS, "comentarios": registros(coment),
            "generado": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
    (SITE / "data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(json.dumps(limpiar(resumen), ensure_ascii=False, indent=0)[:3000])
    print({k: (len(v) if isinstance(v, list) else "") for k, v in data.items()})
    print("bytes", (SITE / "data.json").stat().st_size)


if __name__ == "__main__":
    main()
