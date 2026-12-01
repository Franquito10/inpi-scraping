"""Clasificacion de sentimiento de comentarios/menciones.

1) Reglas deterministas para casos triviales (solo emojis, solo etiquetas, ruido).
2) El resto se exporta en lotes (lotes/lote_XX.txt) para clasificacion con LLM.
   Cada lote se devuelve como lotes/lote_XX.labels.jsonl con una linea por item:
   {"id": "...", "s": "pos|neg|neu", "m": "<motivo>", "r": 1|0}
3) unir_etiquetas() combina todo en datos/items_clasificados.parquet
"""
import json
import re
import sys
from pathlib import Path

import pandas as pd

import normalizar as N

BASE = Path(__file__).parent
LOTES = BASE / "lotes"
DATOS = BASE / "datos"

MOTIVOS_POS = ["talento_manejo", "aliento_apoyo", "felicitacion_logro", "carisma_humor",
               "respeto_valores", "identidad_mendoza", "admiracion_general"]
MOTIVOS_NEG = ["lloron_quejas", "declaraciones_boca", "maniobras_peligrosas", "antideportivo",
               "soberbia_actitud", "burla_chicana", "insulto", "hincha_rival", "critica_rendimiento"]
MOTIVOS_NEU = ["informativo", "pregunta", "etiqueta_amigo", "critica_terceros", "spam_bot", "otro"]

EMOJI_POS = set("❤🧡💛💚💙💜🖤🤍🤎💖💗💓💞💕♥😍🥰😘🤩😎🔥👏💪🏆🙌👍🏁⭐🌟🥇💯🫶🙏✨👊🤘👌😊☺🥹🫡🎉🎊💥🚀")
EMOJI_NEG = set("🤡💩👎🤮🤢😡🤬🖕🐀🐍😒🙄😤🥱🐷")
EMOJI_RISA = set("😂🤣😅😆😹")

RE_EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿️‍\U0001F3FB-\U0001F3FF]")
RE_MENCION = re.compile(r"@[\w.]+")


def regla(texto: str):
    """Devuelve (sentimiento, motivo) si se puede resolver por regla; si no, None."""
    t = (texto or "").strip()
    if not t:
        return ("neu", "otro")
    sin_menc = RE_MENCION.sub("", t).strip()
    if not sin_menc:
        return ("neu", "etiqueta_amigo")
    letras = re.sub(r"[^A-Za-zÁÉÍÓÚáéíóúÑñÜü0-9]", "", sin_menc)
    if not letras:  # solo emojis / signos
        chars = set(sin_menc)
        pos, neg, risa = chars & EMOJI_POS, chars & EMOJI_NEG, chars & EMOJI_RISA
        if neg and not pos:
            return ("neg", "burla_chicana")
        if pos and not neg:
            return ("pos", "aliento_apoyo")
        if risa and not pos and not neg:
            return None  # risa sola: depende del contexto (humor vs burla)
        return ("neu", "otro")
    if len(letras) <= 4 and not re.search(r"[aeiouáéíóú]{1}", letras.lower()):
        return ("neu", "spam_bot")  # "M", "Jn", "Jl8o": ruido
    return None


def construir_items():
    pi = N.posts_instagram()
    ci = N.comentarios_instagram(pi)
    pf = N.posts_facebook()
    cf = N.comentarios_facebook(pf)
    tw = N.tweets()
    tw["cuenta_post"] = None
    tw["post_id"] = None
    pe, ce = N.externos()
    ce = ce.drop(columns=["seg"])
    items = pd.concat([ci, cf, tw, ce], ignore_index=True)
    items = items[~items["autor_es_santero"].fillna(False).astype(bool)]
    # periodo de analisis 2025-2026: fecha del comentario y, si aplica, del post
    items = N.filtrar_periodo(items)
    items = items[items["post_fecha"].isna() | (pd.to_datetime(items["post_fecha"], utc=True) >= N.PERIODO[0])]
    items["texto"] = items["texto"].fillna("").astype(str)
    posts = N.filtrar_periodo(pd.concat([pi, pf, pe], ignore_index=True))
    return items, posts


def preparar_lotes(tam=650):
    DATOS.mkdir(exist_ok=True)
    LOTES.mkdir(exist_ok=True)
    items, posts = construir_items()
    reglas = items["texto"].map(regla)
    items["s"] = reglas.map(lambda r: r[0] if r else None)
    items["m"] = reglas.map(lambda r: r[1] if r else None)
    items["metodo"] = reglas.map(lambda r: "regla" if r else "llm")
    items.to_pickle(DATOS / "items_base.pkl")
    posts.to_pickle(DATOS / "posts.pkl")

    pend = items[items["metodo"] == "llm"].copy()
    # dedup por texto identico dentro del mismo post (se etiqueta una vez)
    pend["clave"] = pend["texto"].str.lower().str.strip()
    capt = posts.set_index("post_id")["texto"].fillna("").to_dict()
    pend["ctx"] = pend.apply(
        lambda r: ("X/Twitter (" + str(r["fuente"]) + ")") if r["plataforma"] == "x" else
        f'{r["plataforma"]} @{r["cuenta_post"]} {str(r["post_fecha"])[:10]}: ' +
        re.sub(r"\s+", " ", capt.get(r["post_id"], ""))[:160], axis=1)
    pend = pend.sort_values(["ctx", "fecha"])
    # textos identicos en el mismo contexto se etiquetan una sola vez (representante)
    pend["rep"] = pend.groupby(["ctx", "clave"])["comentario_id"].transform("first")
    pend[["comentario_id", "rep"]].to_csv(DATOS / "representantes.csv", index=False)
    pend = pend[pend["comentario_id"] == pend["rep"]]
    lotes = []
    for i in range(0, len(pend), tam):
        trozo = pend.iloc[i:i + tam]
        lineas, ctx_prev = [], None
        for _, r in trozo.iterrows():
            if r["ctx"] != ctx_prev:
                lineas.append(f"\n## CONTEXTO: {r['ctx']}")
                ctx_prev = r["ctx"]
            txt = re.sub(r"\s+", " ", r["texto"])[:400]
            lineas.append(f"{r['comentario_id']}\t{txt}")
        f = LOTES / f"lote_{len(lotes):02d}.txt"
        f.write_text("\n".join(lineas).strip() + "\n", encoding="utf-8")
        lotes.append(f)
    print(f"items={len(items)} por_regla={int((items['metodo']=='regla').sum())} "
          f"para_llm={len(pend)} lotes={len(lotes)}")
    return lotes


def preparar_lotes_ext(tam=560):
    """Solo los textos nuevos (publico externo ampliado) que no tienen etiqueta todavia."""
    items, posts = construir_items()
    reglas = items["texto"].map(regla)
    items["s"] = reglas.map(lambda r: r[0] if r else None)
    items["m"] = reglas.map(lambda r: r[1] if r else None)
    items["metodo"] = reglas.map(lambda r: "regla" if r else "llm")
    items.to_pickle(DATOS / "items_base.pkl")
    previos = set(pd.read_csv(DATOS / "representantes.csv", dtype=str)["comentario_id"])
    pend = items[(items["metodo"] == "llm") & ~items["comentario_id"].astype(str).isin(previos)].copy()
    capt = posts.set_index("post_id")["texto"].fillna("").to_dict()
    pend["ctx"] = pend.apply(lambda r: f'{r["plataforma"]} @{r["cuenta_post"]} {str(r["post_fecha"])[:10]}: ' +
                             re.sub(r"\s+", " ", capt.get(r["post_id"], ""))[:160], axis=1)
    pend = pend.sort_values(["ctx", "fecha"])
    pend["rep"] = pend["comentario_id"]
    pend[["comentario_id", "rep"]].to_csv(DATOS / "representantes.csv", mode="a", header=False, index=False)
    lotes = []
    for i in range(0, len(pend), tam):
        trozo = pend.iloc[i:i + tam]
        lineas, prev = [], None
        for _, r in trozo.iterrows():
            if r["ctx"] != prev:
                lineas.append(f"\n## CONTEXTO: {r['ctx']}")
                prev = r["ctx"]
            lineas.append(f"{r['comentario_id']}\t" + re.sub(r"\s+", " ", r["texto"])[:400])
        f = LOTES / f"lote_ext_{len(lotes):02d}.txt"
        f.write_text("\n".join(lineas).strip() + "\n", encoding="utf-8")
        lotes.append(f)
    print(f"nuevos para llm={len(pend)} lotes={len(lotes)} (regla={int(((items['metodo']=='regla') & ~items['comentario_id'].astype(str).isin(previos)).sum())})")


def unir_etiquetas():
    items = pd.read_pickle(DATOS / "items_base.pkl")
    etiquetas = {}
    for f in sorted(LOTES.glob("lote_*.labels.jsonl")):
        for linea in f.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if not linea:
                continue
            try:
                d = json.loads(linea)
            except json.JSONDecodeError:
                continue
            etiquetas[str(d.get("id"))] = d
    reps = pd.read_csv(DATOS / "representantes.csv", dtype=str).set_index("comentario_id")["rep"].to_dict()

    def aplicar(r):
        if r["metodo"] != "llm":
            return pd.Series({"s": r["s"], "m": r["m"], "relevante": True})
        d = etiquetas.get(reps.get(str(r["comentario_id"]), str(r["comentario_id"])))
        if not d:
            return pd.Series({"s": None, "m": None, "relevante": None})
        return pd.Series({"s": d.get("s"), "m": d.get("m"), "relevante": bool(d.get("r", 1))})
    items[["s", "m", "relevante"]] = items.apply(aplicar, axis=1)
    faltan = items[(items["metodo"] == "llm") & items["s"].isna()]
    print(f"etiquetados={len(etiquetas)} sin_etiqueta={len(faltan)}")
    items.to_pickle(DATOS / "items_clasificados.pkl")
    return items


if __name__ == "__main__":
    {"preparar": preparar_lotes, "preparar_ext": preparar_lotes_ext, "unir": unir_etiquetas}[sys.argv[1]]()
