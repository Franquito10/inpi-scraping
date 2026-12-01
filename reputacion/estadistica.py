"""Estadistica del analisis de reputacion (periodo 2025-2026).

Genera los datasets del dashboard en dashboard_data/ (CSV agregados y anonimizados).
Todos los numeros salen de datos_raw/ (scraping) y de la clasificacion en lotes/.
Intervalos de confianza: Wilson 95%. Tests: chi-cuadrado, z de dos proporciones,
regresion logistica para tendencia. Fiabilidad: kappa de Cohen (doble codificacion ciega).
"""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
from statsmodels.stats.proportion import proportion_confint, proportions_ztest

import normalizar as N

BASE = Path(__file__).parent
RAW = BASE / "datos_raw"
DATOS = BASE / "datos"
OUT = BASE / "dashboard_data"
INICIO = N.PERIODO[0]


def _load(n):
    f = RAW / f"{n}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def wilson(k, n):
    if n == 0:
        return (np.nan, np.nan)
    lo, hi = proportion_confint(k, n, alpha=0.05, method="wilson")
    return round(100 * lo, 1), round(100 * hi, 1)


def r1(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 1)


SEGMENTOS = {
    "ig_propio": "Su comunidad en Instagram",
    "fb_propio": "Su comunidad en Facebook",
    "ig_terceros": "Público de ACTC y APAT (Instagram)",
    "x": "Conversación pública en X",
    "ig_medios": "Instagram de medios (Carburando, Campeones…)",
    "youtube": "YouTube (videos de medios)",
    "tiktok": "TikTok (videos de terceros)",
}
MOTIVO_TXT = {
    "talento_manejo": "Talento y manejo", "aliento_apoyo": "Aliento y apoyo",
    "felicitacion_logro": "Felicitaciones por logros", "carisma_humor": "Carisma y humor",
    "respeto_valores": "Respeto y valores", "identidad_mendoza": "Orgullo mendocino",
    "admiracion_general": "Admiración general",
    "lloron_quejas": "\"Llorón\" / se queja", "declaraciones_boca": "Declaraciones / \"bocón\"",
    "maniobras_peligrosas": "Maniobras peligrosas", "antideportivo": "Antideportivo / mal perdedor",
    "soberbia_actitud": "Soberbia / actitud", "burla_chicana": "Burla y chicana",
    "insulto": "Insulto", "hincha_rival": "Hinchas de un rival",
    "critica_rendimiento": "Crítica al rendimiento",
    "informativo": "Informativo", "pregunta": "Pregunta", "etiqueta_amigo": "Etiqueta a un amigo",
    "critica_terceros": "Critica a terceros", "spam_bot": "Spam / bot", "otro": "Otro",
}


def segmento(r):
    if r["plataforma"] in ("youtube", "tiktok"):
        return r["plataforma"]
    if r.get("fuente") == "medios":
        return "ig_medios"
    if r["plataforma"] == "x":
        return "x"
    if r["origen"] == "tercero":
        return "ig_terceros"
    return "fb_propio" if r["plataforma"] == "facebook" else "ig_propio"


def cargar_items():
    it = pd.read_pickle(DATOS / "items_clasificados.pkl")
    it = it[it["fecha"] >= INICIO].copy()
    it["seg"] = it.apply(segmento, axis=1)
    it["valido"] = it["s"].notna() & (it["relevante"].fillna(True).astype(bool)) & (it["m"] != "spam_bot")
    return it


def anonimizar(t):
    t = re.sub(r"@[\w.]+", "@usuario", str(t))
    t = re.sub(r"https?://\S+", "[link]", t)
    return re.sub(r"\s+", " ", t).strip()


# ---------------------------------------------------------------- sentimiento
def tabla_segmentos(it):
    v = it[it["valido"]]
    filas = []
    for seg, nombre in SEGMENTOS.items():
        d = v[v["seg"] == seg]
        n = len(d)
        k = {s: int((d["s"] == s).sum()) for s in ("pos", "neg", "neu")}
        lo_p, hi_p = wilson(k["pos"], n)
        lo_n, hi_n = wilson(k["neg"], n)
        filas.append({"segmento": nombre, "clave": seg, "n": n, "pos": k["pos"], "neg": k["neg"], "neu": k["neu"],
                      "pct_pos": r1(100 * k["pos"] / n), "pct_neg": r1(100 * k["neg"] / n),
                      "pct_neu": r1(100 * k["neu"] / n), "ic_pos_lo": lo_p, "ic_pos_hi": hi_p,
                      "ic_neg_lo": lo_n, "ic_neg_hi": hi_n,
                      "neto": r1(100 * (k["pos"] - k["neg"]) / max(k["pos"] + k["neg"], 1))})
    df = pd.DataFrame(filas)
    chi2, p, dof, _ = stats.chi2_contingency(df[["pos", "neg", "neu"]].values)
    return df, {"chi2": round(chi2, 1), "gl": int(dof), "p": float(p)}


def comunidad_vs_externo(it):
    v = it[it["valido"]]
    a = v[v["seg"].isin(["ig_propio", "fb_propio"])]
    b = v[v["seg"].isin(["ig_terceros", "x"])]
    cnt = np.array([(a["s"] == "neg").sum(), (b["s"] == "neg").sum()])
    nobs = np.array([len(a), len(b)])
    z, p = proportions_ztest(cnt, nobs)
    return {"neg_comunidad": r1(100 * cnt[0] / nobs[0]), "n_comunidad": int(nobs[0]),
            "neg_externo": r1(100 * cnt[1] / nobs[1]), "n_externo": int(nobs[1]),
            "z_com_ext": round(float(z), 2), "p_com_ext": float(p)}


def serie_mensual(it, minimo=30):
    v = it[it["valido"]].copy()
    v["mes"] = v["fecha"].dt.strftime("%Y-%m")
    filas = []
    for mes, d in v.groupby("mes"):
        n = len(d)
        pos, neg = int((d["s"] == "pos").sum()), int((d["s"] == "neg").sum())
        lo, hi = wilson(neg, n)
        filas.append({"mes": mes, "n": n, "pos": pos, "neg": neg, "pct_pos": r1(100 * pos / n),
                      "pct_neg": r1(100 * neg / n), "ic_neg_lo": lo, "ic_neg_hi": hi,
                      "neto": r1(100 * (pos - neg) / max(pos + neg, 1)), "suficiente": n >= minimo})
    return pd.DataFrame(filas)


def tendencia(it):
    """Regresion logistica: P(comentario negativo) ~ meses desde ene-2025, comunidad propia vs externa."""
    v = it[it["valido"]].copy()
    v["t"] = (v["fecha"] - INICIO).dt.days / 30.44
    v["y"] = (v["s"] == "neg").astype(int)
    out = {}
    for nombre, d in (("comunidad", v[v["seg"].isin(["ig_propio", "fb_propio"])]),
                      ("externo", v[v["seg"].isin(["ig_terceros", "x"])]), ("total", v)):
        X = sm.add_constant(d[["t"]])
        m = sm.Logit(d["y"], X).fit(disp=0)
        out[f"or_mes_{nombre}"] = round(float(np.exp(m.params["t"])), 3)
        out[f"p_tend_{nombre}"] = float(m.pvalues["t"])
    a = v[v["fecha"].dt.year == 2025]
    b = v[v["fecha"].dt.year == 2026]
    z, p = proportions_ztest([a["y"].sum(), b["y"].sum()], [len(a), len(b)])
    out.update({"neg_2025": r1(100 * a["y"].mean()), "n_2025": len(a), "neg_2026": r1(100 * b["y"].mean()),
                "n_2026": len(b), "p_2025_2026": float(p)})
    return out


def tabla_motivos(it):
    v = it[it["valido"] & it["s"].isin(["pos", "neg"])]
    filas = []
    for s in ("pos", "neg"):
        d = v[v["s"] == s]
        tot = len(d)
        for m, g in d.groupby("m"):
            g = g.assign(largo=g["texto"].str.len())
            ej = g[(g["largo"] >= 30) & (g["largo"] <= 200)].sort_values(["likes", "largo"], ascending=False)
            ejemplos = [anonimizar(t) for t in ej["texto"].head(3)]
            lo, hi = wilson(len(g), tot)
            filas.append({"sentimiento": s, "motivo": m, "etiqueta": MOTIVO_TXT.get(m, m), "n": len(g),
                          "pct": r1(100 * len(g) / tot), "ic_lo": lo, "ic_hi": hi,
                          "ejemplo_1": ejemplos[0] if ejemplos else "",
                          "ejemplo_2": ejemplos[1] if len(ejemplos) > 1 else "",
                          "ejemplo_3": ejemplos[2] if len(ejemplos) > 2 else ""})
    return pd.DataFrame(filas).sort_values(["sentimiento", "n"], ascending=[False, False])


def kappa(nombre="fiabilidad"):
    """Acuerdo entre la codificacion principal y la doble codificacion ciega."""
    f = BASE / "lotes" / f"{nombre}.labels.jsonl"
    if not f.exists():
        return {}
    b = {}
    for l in f.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(l)
            b[str(d["id"])] = d["s"]
        except (json.JSONDecodeError, KeyError):
            pass
    a = {}
    for g in (BASE / "lotes").glob("lote_*.labels.jsonl"):
        for l in g.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(l)
                a[str(d["id"])] = d["s"]
            except (json.JSONDecodeError, KeyError):
                pass
    ids = [i for i in b if i in a]
    x = [a[i] for i in ids]
    y = [b[i] for i in ids]
    cats = ["pos", "neg", "neu"]
    n = len(ids)
    po = sum(i == j for i, j in zip(x, y)) / n
    pe = sum((x.count(c) / n) * (y.count(c) / n) for c in cats)
    k = (po - pe) / (1 - pe)
    # IC bootstrap del kappa
    rng = np.random.default_rng(2026)
    xs, ys = np.array(x), np.array(y)
    boots = []
    for _ in range(2000):
        idx = rng.integers(0, n, n)
        xa, ya = xs[idx], ys[idx]
        po_b = (xa == ya).mean()
        pe_b = sum((xa == c).mean() * (ya == c).mean() for c in cats)
        boots.append((po_b - pe_b) / (1 - pe_b))
    return {"kappa": round(k, 3), "kappa_lo": round(float(np.percentile(boots, 2.5)), 3),
            "kappa_hi": round(float(np.percentile(boots, 97.5)), 3), "acuerdo_pct": r1(100 * po), "n_fiab": n}


# ---------------------------------------------------------------- comunidad
def engagement():
    posts = N.filtrar_periodo(N.posts_instagram())
    seg = {p["username"]: p["followersCount"] for p in _load("ig_perfiles")}
    p = posts[(posts["origen"] == "propia") & (posts["cuenta"] == "santerojulian")].copy()
    p["er"] = (p["likes"].fillna(0) + p["comentarios"].fillna(0)) / seg["santerojulian"] * 100
    p["trimestre"] = p["fecha"].dt.year.astype(str) + "-T" + p["fecha"].dt.quarter.astype(str)
    return p, seg


def benchmark():
    validos = {"santerojulian": "Julián Santero", "mwernerok": "Mariano Werner", "facundoardusso": "Facundo Ardusso",
               "agustincanapino": "Agustín Canapino", "mauriciolambiris": "Mauricio Lambiris"}
    filas = []
    for p in _load("ig_perfiles") + _load("ig_pares_perfiles"):
        u = p.get("username")
        if u not in validos or not p.get("followersCount"):
            continue
        lp = [x for x in (p.get("latestPosts") or []) if (x.get("likesCount") or -1) >= 0][:12]
        if not lp:
            continue
        er = [((x.get("likesCount") or 0) + (x.get("commentsCount") or 0)) / p["followersCount"] * 100 for x in lp]
        filas.append({"cuenta": "@" + u, "piloto": validos[u], "seguidores": p["followersCount"],
                      "likes_mediana": int(np.median([x.get("likesCount") or 0 for x in lp])),
                      "comentarios_mediana": int(np.median([x.get("commentsCount") or 0 for x in lp])),
                      "er_mediana": round(float(np.median(er)), 2), "posts_medidos": len(lp),
                      "es_santero": u == "santerojulian"})
    return pd.DataFrame(filas).drop_duplicates("cuenta").sort_values("er_mediana", ascending=False)


# Avatar por defecto de Instagram: la misma imagen compartida por cuentas sin foto (verificado en los datos)
DEFAULT_PICS = ("573323465_1219825463302212", "44884218_345707102882519")


def calidad_audiencia():
    P = [p for p in _load("ig_perfiles_comentaristas") if p.get("followersCount") is not None]
    filas = []
    flags_por_cuenta = []
    for p in P:
        f, g, n = p["followersCount"], p.get("followsCount") or 0, p.get("postsCount") or 0
        fl = {
            "sin_publicaciones": n == 0,
            "menos_20_seguidores": f < 20,
            "sigue_masivo": g > 2000 and f / max(g, 1) < 0.1,
            "avatar_por_defecto": any(x in (p.get("profilePicUrl") or "") for x in DEFAULT_PICS),
            "usuario_generico": len(re.findall(r"\d", p["username"])) >= 4 and not (p.get("fullName") or "").strip(),
        }
        flags_por_cuenta.append(sum(fl.values()))
        filas.append(fl)
    df = pd.DataFrame(filas)
    nombres = {"sin_publicaciones": "Sin publicaciones", "menos_20_seguidores": "Menos de 20 seguidores",
               "sigue_masivo": "Sigue a +2.000 cuentas y casi nadie lo sigue",
               "avatar_por_defecto": "Foto de perfil por defecto",
               "usuario_generico": "Usuario numérico sin nombre"}
    out = []
    total = len(df)
    for c, nom in nombres.items():
        k = int(df[c].sum())
        lo, hi = wilson(k, total)
        out.append({"indicador": nom, "cuentas": k, "muestra": total, "pct": r1(100 * k / total), "ic_lo": lo, "ic_hi": hi})
    k = int(sum(x >= 2 for x in flags_por_cuenta))
    lo, hi = wilson(k, total)
    out.append({"indicador": "Sospechosa (2 o más señales)", "cuentas": k, "muestra": total,
                "pct": r1(100 * k / total), "ic_lo": lo, "ic_hi": hi})
    extra = {"cuentas_muestra": total,
             "mediana_seguidores_comentaristas": int(np.median([p["followersCount"] for p in P])),
             "mediana_posts_comentaristas": int(np.median([p.get("postsCount") or 0 for p in P])),
             "pct_privadas": r1(100 * np.mean([bool(p.get("private")) for p in P]))}
    return pd.DataFrame(out), extra


def senales_comentarios(it):
    """Patrones de interaccion artificial en los comentarios de sus propias cuentas."""
    d = it[it["seg"].isin(["ig_propio", "fb_propio"])].copy()
    d["norm"] = d["texto"].str.lower().str.replace(r"[^\w\s]", "", regex=True).str.strip()
    largos = d[d["norm"].str.len() >= 15]
    dup = largos.groupby("norm")["autor"].nunique()
    textos_copiados = int((dup >= 3).sum())
    com_copiados = int(largos[largos["norm"].isin(dup[dup >= 3].index)].shape[0])
    por_autor = d.groupby("autor").size().sort_values(ascending=False)
    top1 = max(1, int(round(len(por_autor) * 0.01)))
    spam = int((d["m"] == "spam_bot").sum())
    lo, hi = wilson(spam, len(d))
    return {"comentarios_propios": len(d), "autores_unicos": int(por_autor.size),
            "comentarios_por_autor": round(len(d) / por_autor.size, 2),
            "pct_top1_autores": r1(100 * por_autor.head(top1).sum() / len(d)),
            "textos_copiados_3mas_autores": textos_copiados, "comentarios_copiados": com_copiados,
            "pct_copiados": r1(100 * com_copiados / len(d)),
            "spam_bot": spam, "pct_spam_bot": r1(100 * spam / len(d)), "ic_spam_lo": lo, "ic_spam_hi": hi}


def fb_reacciones():
    pf = N.filtrar_periodo(N.posts_facebook())
    cols = {"r_like": "Me gusta", "r_love": "Me encanta", "r_care": "Me importa", "r_haha": "Me divierte",
            "r_wow": "Me asombra", "r_sad": "Me entristece", "r_angry": "Me enoja"}
    tot = {v: int(pd.to_numeric(pf[k], errors="coerce").fillna(0).sum()) for k, v in cols.items()}
    s = sum(tot.values())
    return pd.DataFrame([{"reaccion": k, "cantidad": v, "pct": round(100 * v / s, 2)} for k, v in tot.items()]), len(pf)


def marcas():
    posts = N.filtrar_periodo(N.posts_instagram())
    p = posts[(posts["origen"] == "propia")]
    c = {}
    for _, r in p.iterrows():
        for m in (r["menciones"] or "").split(","):
            m = m.strip().lower()
            if m and m != "santerojulian":
                c.setdefault(m, []).append(r["fecha"])
        if r["cuenta"] != "santerojulian":  # colaboraciones publicadas por la marca
            c.setdefault(str(r["cuenta"]).lower(), []).append(r["fecha"])
    return c


def muestra_seguidores():
    """Seguidores recientes visibles sin login (Instagram expone solo una parte)."""
    F = {}
    for f in _load("ig_seguidores_muestra") + _load("ig_seguidores_muestra2"):
        F[f.get("username")] = f
    F = list(F.values())
    n = len(F)
    def pic_def(f):
        return bool(f.get("has_anonymous_profile_picture")) or any(x in (f.get("profile_pic_url") or "") for x in DEFAULT_PICS)
    k = {"sin_foto": sum(pic_def(f) for f in F),
         "privadas": sum(bool(f.get("is_private")) for f in F),
         "sin_nombre": sum(not (f.get("full_name") or "").strip() for f in F),
         "usuario_numerico": sum(len(re.findall(r"\d", f.get("username") or "")) >= 4 for f in F)}
    out = {"seguidores_muestra": n}
    for c, v in k.items():
        lo, hi = wilson(v, n)
        out[f"seg_{c}"] = v
        out[f"seg_{c}_pct"] = r1(100 * v / n)
        out[f"seg_{c}_lo"], out[f"seg_{c}_hi"] = lo, hi
    return out


# ------------------------------------------------ estimacion robusta por publicacion
MIN_COM_POST = 5


def nivel_post(it):
    """Proporciones de sentimiento por publicacion propia (IG/FB) y por post de terceros."""
    v = it[it["valido"] & it["post_id"].notna()].copy()
    g = v.groupby(["seg", "post_id"])
    df = g.agg(n=("s", "size"), pos=("s", lambda s: (s == "pos").sum()), neg=("s", lambda s: (s == "neg").sum()),
               post_fecha=("post_fecha", "first"), cuenta=("cuenta_post", "first")).reset_index()
    df = df[df["n"] >= MIN_COM_POST].copy()
    df["p_pos"] = df["pos"] / df["n"]
    df["p_neg"] = df["neg"] / df["n"]
    df["p_neu"] = 1 - df["p_pos"] - df["p_neg"]
    df["post_fecha"] = pd.to_datetime(df["post_fecha"], utc=True)
    return df


def boot_media(vals, reps=4000, semilla=2026):
    vals = np.asarray(vals, dtype=float)
    rng = np.random.default_rng(semilla)
    m = rng.choice(vals, size=(reps, len(vals)), replace=True).mean(axis=1)
    return round(100 * vals.mean(), 1), round(100 * np.percentile(m, 2.5), 1), round(100 * np.percentile(m, 97.5), 1)


def segmentos_robusto(it):
    """Por segmento: promedio por publicacion (IG/FB/ACTC-APAT) o proporcion simple (X)."""
    P = nivel_post(it)
    filas = []
    for seg, nombre in SEGMENTOS.items():
        if seg == "x":
            d = it[it["valido"] & (it["seg"] == "x")]
            n = len(d)
            pos, neg = int((d["s"] == "pos").sum()), int((d["s"] == "neg").sum())
            lp, hp = wilson(pos, n)
            ln, hn = wilson(neg, n)
            fila = {"pct_pos": r1(100 * pos / n), "ic_pos_lo": lp, "ic_pos_hi": hp,
                    "pct_neg": r1(100 * neg / n), "ic_neg_lo": ln, "ic_neg_hi": hn,
                    "pct_neu": r1(100 * (n - pos - neg) / n), "unidades": n, "unidad": "tweets", "textos": n}
        else:
            d = P[P["seg"] == seg]
            mp, lp, hp = boot_media(d["p_pos"])
            mn, ln, hn = boot_media(d["p_neg"])
            fila = {"pct_pos": mp, "ic_pos_lo": lp, "ic_pos_hi": hp, "pct_neg": mn, "ic_neg_lo": ln,
                    "ic_neg_hi": hn, "pct_neu": r1(100 - mp - mn), "unidades": len(d),
                    "unidad": "publicaciones", "textos": int(d["n"].sum())}
        fila["neto"] = r1(fila["pct_pos"] - fila["pct_neg"])
        filas.append({"clave": seg, "segmento": nombre, **fila})
    return pd.DataFrame(filas)


def logit_cluster(it):
    """P(negativo) a nivel comentario con errores robustos por publicacion (cluster)."""
    v = it[it["valido"]].copy()
    v["cl"] = np.where(v["post_id"].notna(), v["post_id"].astype(str), "tw_" + v["comentario_id"].astype(str))
    v["y"] = (v["s"] == "neg").astype(int)
    v["t"] = (v["fecha"] - INICIO).dt.days / 365.25  # anios
    out = {}
    # tendencia en su comunidad (IG+FB propios)
    d = v[v["seg"].isin(["ig_propio", "fb_propio"])]
    m = sm.Logit(d["y"], sm.add_constant(d[["t"]])).fit(disp=0, cov_type="cluster", cov_kwds={"groups": d["cl"]})
    out["or_anual_comunidad"] = round(float(np.exp(m.params["t"])), 2)
    lo, hi = np.exp(m.conf_int().loc["t"])
    out["or_anual_lo"], out["or_anual_hi"] = round(float(lo), 2), round(float(hi), 2)
    out["p_tendencia_comunidad"] = float(m.pvalues["t"])
    # diferencias entre segmentos (referencia: su comunidad en Instagram)
    otros = [s for s in SEGMENTOS if s != "ig_propio" and s in set(v["seg"])]
    dummies = pd.get_dummies(v["seg"], drop_first=False)[otros].astype(float)
    m2 = sm.Logit(v["y"], sm.add_constant(dummies)).fit(disp=0, cov_type="cluster", cov_kwds={"groups": v["cl"]})
    for c in otros:
        out[f"or_neg_{c}_vs_ig"] = round(float(np.exp(m2.params[c])), 2)
        out[f"p_{c}_vs_ig"] = float(m2.pvalues[c])
    return out


def mensual_robusto(it, min_posts=3):
    """Respuesta del publico por mes de publicacion: promedio por post (IG+FB propios)."""
    P = nivel_post(it)
    P = P[P["seg"].isin(["ig_propio", "fb_propio"])].copy()
    P["mes"] = P["post_fecha"].dt.strftime("%Y-%m")
    filas = []
    for mes, d in P.groupby("mes"):
        mp, lp, hp = boot_media(d["p_pos"], reps=2000)
        mn, ln, hn = boot_media(d["p_neg"], reps=2000)
        filas.append({"mes": mes, "posts": len(d), "comentarios": int(d["n"].sum()), "pct_pos": mp, "pos_lo": lp,
                      "pos_hi": hp, "pct_neg": mn, "neg_lo": ln, "neg_hi": hn, "neto": r1(mp - mn),
                      "suficiente": len(d) >= min_posts})
    return pd.DataFrame(filas)


def sesgo_visibilidad(it, desde_hoy="2026-11-29"):
    """Por que una revision manual percibe mas negatividad que la medicion completa."""
    v = it[it["valido"]].copy()
    v["likes"] = pd.to_numeric(v["likes"], errors="coerce").fillna(0)
    v["largo"] = v["texto"].str.len()
    p = v[v["seg"].isin(["ig_propio", "fb_propio"])]
    pos, neg = p[p["s"] == "pos"], p[p["s"] == "neg"]
    out = {
        "largo_neg": int(neg["largo"].median()), "largo_pos": int(pos["largo"].median()),
        "pct_pos_cortos": r1(100 * (pos["largo"] <= 25).mean()), "pct_neg_cortos": r1(100 * (neg["largo"] <= 25).mean()),
        "p_largo": float(stats.mannwhitneyu(neg["largo"], pos["largo"], alternative="greater").pvalue),
        "likes_neg": round(float(neg["likes"].mean()), 2), "likes_pos": round(float(pos["likes"].mean()), 2),
        "pct_like_neg": r1(100 * (neg["likes"] > 0).mean()), "pct_like_pos": r1(100 * (pos["likes"] > 0).mean()),
        "p_likes": float(stats.mannwhitneyu(neg["likes"], pos["likes"], alternative="greater").pvalue),
    }
    out["ratio_likes"] = round(out["likes_neg"] / out["likes_pos"], 1)
    h = p[p["fecha"] >= pd.Timestamp(desde_hoy, tz="UTC")]
    k = int((h["s"] == "neg").sum())
    out.update({"hoy_n": len(h), "hoy_neg": r1(100 * k / len(h)), "hoy_pos": r1(100 * (h["s"] == "pos").mean())})
    out["hoy_lo"], out["hoy_hi"] = wilson(k, len(h))
    P = nivel_post(it)
    P = P[P["seg"].isin(["ig_propio", "fb_propio"])]
    q = P["n"].quantile(0.9)
    out.update({"top_neg": r1(100 * P[P["n"] >= q]["p_neg"].mean()), "top_posts": int((P["n"] >= q).sum()),
                "resto_neg": r1(100 * P[P["n"] < q]["p_neg"].mean()), "resto_posts": int((P["n"] < q).sum()),
                "crudo_neg": r1(100 * (p["s"] == "neg").mean())})
    return out


VENTANAS_CONFLICTO = [("2025-05-30", "2025-06-12"), ("2026-02-14", "2026-03-06"), ("2026-11-25", "2026-12-02")]


def externo_por_conflicto(it):
    """Publico externo (ACTC/APAT, medios, YouTube, TikTok): piezas en ventanas de conflicto vs el resto."""
    P = nivel_post(it)
    ext = P[P["seg"].isin(["ig_terceros", "ig_medios", "youtube", "tiktok"])].copy()
    f = ext["post_fecha"]
    ext["conflicto"] = False
    for a, b in VENTANAS_CONFLICTO:
        ext.loc[(f >= pd.Timestamp(a, tz="UTC")) & (f <= pd.Timestamp(b, tz="UTC")), "conflicto"] = True
    out = {}
    for k, d in ext.groupby("conflicto"):
        pre = "conf" if k else "normal"
        mp, lp, hp = boot_media(d["p_pos"])
        mn, ln, hn = boot_media(d["p_neg"])
        out.update({f"{pre}_piezas": len(d), f"{pre}_textos": int(d["n"].sum()), f"{pre}_pos": mp, f"{pre}_pos_lo": lp,
                    f"{pre}_pos_hi": hp, f"{pre}_neg": mn, f"{pre}_neg_lo": ln, f"{pre}_neg_hi": hn})
    return out


# ------------------------------------------------ correcciones de la auditoria
def cambio_anual(it, reps=4000):
    """Positivos/negativos por publicacion propia de Instagram, 2025 vs 2026."""
    P = nivel_post(it)
    ig = P[P["seg"] == "ig_propio"].copy()
    a = ig[ig["post_fecha"].dt.year == 2025]
    b = ig[ig["post_fecha"].dt.year == 2026]
    rng = np.random.default_rng(2026)
    out = {"posts_2025": len(a), "posts_2026": len(b)}
    for col, k in (("p_pos", "pos"), ("p_neg", "neg")):
        d = [rng.choice(b[col], len(b)).mean() - rng.choice(a[col], len(a)).mean() for _ in range(reps)]
        out.update({f"{k}_2025": r1(100 * a[col].mean()), f"{k}_2026": r1(100 * b[col].mean()),
                    f"{k}_diff": r1(100 * (b[col].mean() - a[col].mean())),
                    f"{k}_diff_lo": r1(100 * np.percentile(d, 2.5)), f"{k}_diff_hi": r1(100 * np.percentile(d, 97.5)),
                    f"{k}_p": float(stats.mannwhitneyu(a[col], b[col]).pvalue)})
    return out


def tendencia_post(it):
    """Tendencia con cada publicacion pesando 1 (GLM binomial sobre proporciones por post, errores robustos)."""
    P = nivel_post(it)
    c = P[P["seg"].isin(["ig_propio", "fb_propio"])].copy()
    c["t"] = (c["post_fecha"] - INICIO).dt.days / 365.25
    out = {"tend_posts": len(c)}
    for col, k in (("p_neg", "neg"), ("p_pos", "pos")):
        m = sm.GLM(c[col], sm.add_constant(c[["t"]]), family=sm.families.Binomial()).fit(cov_type="HC1")
        lo, hi = np.exp(m.conf_int().loc["t"])
        out.update({f"tend_or_{k}": round(float(np.exp(m.params["t"])), 2), f"tend_or_{k}_lo": round(float(lo), 2),
                    f"tend_or_{k}_hi": round(float(hi), 2), f"tend_p_{k}": float(m.pvalues["t"])})
    return out


def fb_vs_ig_pareado(it):
    """Mismos posts publicados en Facebook e Instagram (mismo dia y mismo inicio de texto)."""
    P = nivel_post(it)
    txt = pd.concat([N.posts_instagram(), N.posts_facebook()]).drop_duplicates("post_id").set_index("post_id")["texto"]
    P["cap"] = P["post_id"].map(lambda i: str(txt.get(i, ""))[:30].strip().lower())
    P["dia"] = P["post_fecha"].dt.strftime("%Y-%m-%d")
    pares = P[P["seg"] == "fb_propio"].merge(P[P["seg"] == "ig_propio"], on=["dia", "cap"], suffixes=("_fb", "_ig"))
    kf, nf = pares["neg_fb"].sum(), pares["n_fb"].sum()
    ki, ni = pares["neg_ig"].sum(), pares["n_ig"].sum()
    return {"par_n": len(pares), "par_fb_neg": r1(100 * pares["p_neg_fb"].mean()), "par_ig_neg": r1(100 * pares["p_neg_ig"].mean()),
            "par_or": round(float((kf / (nf - kf)) / (ki / (ni - ki))), 2),
            "par_p": float(stats.wilcoxon(pares["p_neg_fb"], pares["p_neg_ig"]).pvalue)}


def x_por_periodo(it, corte="2026-11-28"):
    x = it[it["valido"] & (it["seg"] == "x")]
    a = x[x["fecha"] < pd.Timestamp(corte, tz="UTC")]
    b = x[x["fecha"] >= pd.Timestamp(corte, tz="UTC")]
    return {"x_antes_n": len(a), "x_antes_pos": int((a["s"] == "pos").sum()), "x_antes_neg": int((a["s"] == "neg").sum()),
            "x_desde_n": len(b), "x_desde_pos": int((b["s"] == "pos").sum()), "x_desde_neg": int((b["s"] == "neg").sum())}


def benchmark_detalle(reps=4000):
    """Mediana de engagement de los ultimos 12 posts por piloto, con IC bootstrap, y los posts usados."""
    rng = np.random.default_rng(7)
    filas, posts = [], []
    nombres = {"santerojulian": "Julián Santero", "mwernerok": "Mariano Werner", "facundoardusso": "Facundo Ardusso",
               "agustincanapino": "Agustín Canapino", "mauriciolambiris": "Mauricio Lambiris"}
    vistos = set()
    for p in _load("ig_perfiles") + _load("ig_pares_perfiles"):
        u = p.get("username")
        if u not in nombres or u in vistos or not p.get("followersCount"):
            continue
        vistos.add(u)
        lp = [x for x in (p.get("latestPosts") or []) if (x.get("likesCount") or -1) >= 0][:12]
        er = np.array([((x.get("likesCount") or 0) + (x.get("commentsCount") or 0)) / p["followersCount"] * 100 for x in lp])
        b = [np.median(rng.choice(er, len(er))) for _ in range(reps)]
        fechas = sorted((x.get("timestamp") or "")[:10] for x in lp)
        filas.append({"cuenta": "@" + u, "piloto": nombres[u], "seguidores": p["followersCount"],
                      "er_mediana": round(float(np.median(er)), 2), "er_lo": round(float(np.percentile(b, 2.5)), 2),
                      "er_hi": round(float(np.percentile(b, 97.5)), 2), "posts_medidos": len(lp),
                      "desde": fechas[0], "hasta": fechas[-1], "es_santero": u == "santerojulian"})
        for x in lp:
            posts.append({"cuenta": "@" + u, "fecha": (x.get("timestamp") or "")[:10], "likes": x.get("likesCount"),
                          "comentarios": x.get("commentsCount"), "seguidores": p["followersCount"], "url": x.get("url")})
    return pd.DataFrame(filas).sort_values("er_mediana", ascending=False), pd.DataFrame(posts)


FAMILIAS_MARCA = {"fispacorse": "Fispa", "fispa.autopartes": "Fispa", "auxilio24com": "Auxilio24",
                  "auxilio24com_sport": "Auxilio24", "logitechglatam": "Logitech G", "logitechg": "Logitech G",
                  "gamingcityabasto": "Gaming City", "gamingcityunicenter": "Gaming City",
                  "bmw.argentina": "BMW", "trepatbmw": "BMW"}


PATRON_PAPELITO = re.compile(r"\bpapel(?:it[oa]s?|es)?\b", re.I)  # papel, papeles, papelito(s); excluye "papelon"


def estigma_papelito(it):
    """Chicana 'papelito' (final del TC 2024): busqueda de palabra sobre los comentarios negativos ya clasificados."""
    v = it[it["valido"]].copy()
    v["papel"] = v["texto"].str.contains(PATRON_PAPELITO)
    neg = v[v["s"] == "neg"]
    filas = []
    for seg, nombre in SEGMENTOS.items():
        d = neg[neg["seg"] == seg]
        if not len(d):
            continue
        k = int(d["papel"].sum())
        lo, hi = wilson(k, len(d))
        filas.append({"clave": seg, "segmento": nombre, "negativos": len(d), "con_papelito": k,
                      "pct": r1(100 * k / len(d)), "ic_lo": lo, "ic_hi": hi})
    k, n = int(neg["papel"].sum()), len(neg)
    lo, hi = wilson(k, n)
    burla = neg[neg["m"] == "burla_chicana"]
    resumen = {"pap_neg_total": n, "pap_con": k, "pap_pct": r1(100 * k / n), "pap_lo": lo, "pap_hi": hi,
               "pap_menciones": int(v["papel"].sum()), "pap_pct_de_burla": r1(100 * burla["papel"].mean()),
               "pap_burla_n": len(burla), "pap_neg_de_menciones": r1(100 * (v[v["papel"]]["s"] == "neg").mean())}
    return pd.DataFrame(filas).sort_values("pct", ascending=False), resumen
