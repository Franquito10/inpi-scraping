"""Recoleccion de datos publicos para el analisis de reputacion digital de Julian Santero.

Uso: python scrape.py <paso> [<paso> ...]
Pasos: ig_santero_posts, ig_terceros_posts, ig_comentarios, ig_comentarios_terceros,
       x_tweets, fb_posts, fb_comentarios
Cada paso guarda su dataset en datos_raw/ y no se re-ejecuta si ya existe (cache).
"""
import json
import sys

from apify_client import RAW_DIR, run_actor

PERFIL_IG = "https://www.instagram.com/santerojulian/"
CUENTAS_TERCEROS = ["https://www.instagram.com/actcargentina/", "https://www.instagram.com/apat_tn/"]
FB_PAGE = "https://www.facebook.com/JulianSanteroOficial/"
DESDE = "2023-01-01"  # se filtra a 2025-2026 en el analisis


def ig_santero_posts():
    # Incluye los ultimos ~12 comentarios de cada post (latestComments)
    return run_actor("apify/instagram-scraper", {
        "directUrls": [PERFIL_IG], "resultsType": "posts", "resultsLimit": 500,
        "onlyPostsNewerThan": DESDE, "addParentData": False,
    }, max_usd=1.5, nombre="ig_santero_posts", timeout_s=1800)


def ig_terceros_posts():
    return run_actor("apify/instagram-scraper", {
        "directUrls": CUENTAS_TERCEROS, "resultsType": "posts", "resultsLimit": 400,
        "onlyPostsNewerThan": "2026-03-01", "addParentData": False,
    }, max_usd=2.0, nombre="ig_terceros_posts", timeout_s=1800)


def _top_posts(nombre_dataset, filtro=None, n=12):
    posts = json.loads((RAW_DIR / f"{nombre_dataset}.json").read_text(encoding="utf-8"))
    posts = [p for p in posts if p.get("url") and (filtro is None or filtro(p))]
    posts.sort(key=lambda p: p.get("commentsCount") or 0, reverse=True)
    return posts[:n]


def ig_comentarios(urls=None, por_post=130):
    """Comentarios completos (hasta por_post) de los posts mas comentados + hitos elegidos."""
    if urls is None:
        en_periodo = lambda p: (p.get("timestamp") or "") >= "2025-01-01"
        top = _top_posts("ig_santero_posts", filtro=en_periodo, n=10)
        # hitos del periodo (titulo perdido, anuncio BMW, campeonato TN 2025, mensaje "paz mental", accidente)
        claves = ("no alcanzó", "correr con BMW", "Campeón Clase 3 2025", "paz mental", "se preocuparon")
        hitos = [p for p in _top_posts("ig_santero_posts", filtro=en_periodo, n=400)
                 if any(k.lower() in (p.get("caption") or "").lower() for k in claves)]
        urls = list(dict.fromkeys([p["url"] for p in top + hitos]))[:14]
    return run_actor("apify/instagram-comment-scraper", {
        "directUrls": urls, "resultsLimit": por_post, "includeNestedComments": False,
    }, max_usd=4.5, nombre="ig_comentarios_santero", timeout_s=2400)


def menciona_santero(p):
    txt = ((p.get("caption") or "") + " " + " ".join(p.get("mentions") or [])).lower()
    return "santero" in txt


def ig_comentarios_terceros(por_post=100):
    urls = [p["url"] for p in _top_posts("ig_terceros_posts", filtro=menciona_santero, n=5)]
    return run_actor("apify/instagram-comment-scraper", {
        "directUrls": urls, "resultsLimit": por_post, "includeNestedComments": False,
    }, max_usd=1.2, nombre="ig_comentarios_terceros", timeout_s=2400)


def x_tweets():
    busquedas = [
        "from:JulianSantero since:2023-01-01",
        "to:JulianSantero since:2024-01-01",
        '("Julián Santero" OR "Julian Santero" OR @JulianSantero) -from:JulianSantero since:2023-01-01',
        "Santero (TC OR Ford OR ACTC OR TN OR Canapino OR campeonato OR carrera OR piloto OR título OR Werner) "
        "-from:JulianSantero since:2025-01-01",
    ]
    return run_actor("kaitoeasyapi/twitter-x-data-tweet-scraper-pay-per-result-cheapest", {
        "searchTerms": busquedas, "maxItems": 2000, "queryType": "Latest",
    }, max_usd=1.5, nombre="x_tweets", timeout_s=2400)


def fb_posts():
    return run_actor("apify/facebook-posts-scraper", {
        "startUrls": [{"url": FB_PAGE}], "resultsLimit": 80, "onlyPostsNewerThan": "2024-01-01",
    }, max_usd=0.8, nombre="fb_posts", timeout_s=1800)


def fb_comentarios(n_posts=12, por_post=60):
    posts = json.loads((RAW_DIR / "fb_posts.json").read_text(encoding="utf-8"))
    posts = [p for p in posts if p.get("url")]
    posts.sort(key=lambda p: p.get("comments") or 0, reverse=True)
    urls = [{"url": p["url"]} for p in posts[:n_posts]]
    return run_actor("apify/facebook-comments-scraper", {
        "startUrls": urls, "resultsLimit": por_post, "includeNestedComments": False,
    }, max_usd=1.5, nombre="fb_comentarios", timeout_s=1800)


PASOS = {f.__name__: f for f in (ig_santero_posts, ig_terceros_posts, ig_comentarios,
                                 ig_comentarios_terceros, x_tweets, fb_posts, fb_comentarios)}



def socialblade():
    return run_actor("memo23/socialblade-scraper", {
        "startUrls": ["https://socialblade.com/instagram/user/santerojulian"],
        "includeHistory": True, "maxItems": 3,
    }, max_usd=0.1, nombre="socialblade", timeout_s=900)


def ig_seguidores_muestra(n=1000):
    """Muestra de seguidores (los mas recientes que expone Instagram) para estimar cuentas falsas."""
    return run_actor("scraping_solutions/instagram-scraper-followers-following-no-cookies", {
        "Account": ["santerojulian"], "resultsLimit": n, "dataToScrape": "Followers",
    }, max_usd=1.0, nombre="ig_seguidores_muestra", timeout_s=1800)


PASOS.update({f.__name__: f for f in (socialblade, ig_seguidores_muestra)})


def ig_seguidores_muestra2(n=1000):
    """Segunda fuente de seguidores (la primera devolvio pocos)."""
    return run_actor("datadoping/instagram-followers-scraper", {
        "usernames": ["santerojulian"], "max_count": n,
    }, max_usd=1.6, nombre="ig_seguidores_muestra2", timeout_s=1800)


PASOS[ig_seguidores_muestra2.__name__] = ig_seguidores_muestra2


def ig_menciones():
    """Publicaciones de terceros donde Santero aparece etiquetado/mencionado."""
    return run_actor("apify/instagram-scraper", {
        "directUrls": [PERFIL_IG], "resultsType": "mentions", "resultsLimit": 150,
    }, max_usd=0.6, nombre="ig_menciones", timeout_s=1800)


PARES = ["Agustin Canapino", "Mariano Werner", "Matias Rossi", "Facundo Ardusso",
         "Jose Manuel Urcera", "Leonel Pernia"]


def ig_pares_busqueda():
    """Busca las cuentas de otros pilotos para comparar engagement (benchmark)."""
    import concurrent.futures as cf
    def una(nombre):
        return run_actor("apify/instagram-scraper", {
            "search": nombre, "searchType": "user", "searchLimit": 1, "resultsType": "details",
        }, max_usd=0.05, nombre="ig_par_" + nombre.lower().replace(" ", "_"), timeout_s=900)
    with cf.ThreadPoolExecutor(6) as ex:
        return list(ex.map(una, PARES))


PASOS.update({f.__name__: f for f in (ig_menciones, ig_pares_busqueda)})


def fb_posts_2025():
    """Completa Facebook hacia atras: 2025-01-01 hasta donde empieza fb_posts."""
    return run_actor("apify/facebook-posts-scraper", {
        "startUrls": [{"url": FB_PAGE}], "resultsLimit": 300,
        "onlyPostsNewerThan": "2025-01-01", "onlyPostsOlderThan": "2026-04-27",
    }, max_usd=1.6, nombre="fb_posts_2025", timeout_s=2400)


PASOS[fb_posts_2025.__name__] = fb_posts_2025


def fb_comentarios_2(n_posts=5, por_post=80):
    posts = json.loads((RAW_DIR / "fb_posts_2025.json").read_text(encoding="utf-8"))
    posts = [p for p in posts if p.get("url")]
    posts.sort(key=lambda p: p.get("comments") or 0, reverse=True)
    return run_actor("apify/facebook-comments-scraper", {
        "startUrls": [{"url": p["url"]} for p in posts[:n_posts]], "resultsLimit": por_post,
        "includeNestedComments": False,
    }, max_usd=1.2, nombre="fb_comentarios_2", timeout_s=1800)


PASOS[fb_comentarios_2.__name__] = fb_comentarios_2


def ig_perfiles_comentaristas(n=200, semilla=7):
    """Muestra aleatoria de cuentas que comentaron en 2025-2026 para medir calidad de audiencia.
    Solo se usan indicadores agregados (posts, seguidores, seguidos, foto, privado)."""
    import random
    autores = set()
    for nombre in ("ig_santero_posts", "ig_comentarios_santero"):
        for x in json.loads((RAW_DIR / f"{nombre}.json").read_text(encoding="utf-8")):
            comentarios = x.get("latestComments") if "latestComments" in x else [x]
            for c in comentarios or []:
                u = c.get("ownerUsername")
                if u and u.lower() != "santerojulian" and (c.get("timestamp") or "") >= "2025-01-01":
                    autores.add(u)
    muestra = sorted(autores)
    random.Random(semilla).shuffle(muestra)
    return run_actor("apify/instagram-profile-scraper", {"usernames": muestra[:n]},
                     max_usd=0.5, nombre="ig_perfiles_comentaristas", timeout_s=1800)


PASOS[ig_perfiles_comentaristas.__name__] = ig_perfiles_comentaristas


if __name__ == "__main__":
    for paso in sys.argv[1:]:
        PASOS[paso]()
