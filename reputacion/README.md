# Reputación digital — Julián Santero (2025–2026)

Pipeline de scraping, clasificación y estadística detrás del dashboard publicado en Vercel (`site/`).

## Flujo

1. `scrape.py <paso>`: recolecta datos públicos vía Apify (Instagram, Facebook, X, perfiles, SocialBlade).
   Cada paso guarda `datos_raw/<paso>.json` y no se re-ejecuta si ya existe. `apify_client.py` limita el gasto por corrida.
2. `clasificar.py preparar`: aplica reglas triviales (solo emojis, etiquetas, ruido) y arma lotes para clasificación con LLM
   según `codebook.md`. `clasificar.py unir` integra las etiquetas (`lotes/*.labels.jsonl`).
3. `estadistica.py`: estimaciones por publicación con IC bootstrap, Wilson para proporciones, regresión logística con errores
   agrupados por publicación, kappa de Cohen (doble codificación ciega), calidad de audiencia.
4. `exportar.py`: genera `site/data.json` (agregados y comentarios anonimizados).
5. `site/`: dashboard estático (HTML + D3), desplegado en Vercel con root `reputacion/site`.

Período: 01/01/2025 – 01/12/2026. `investigacion/medios_santero.md` reúne el relevamiento de prensa con fuentes.

`datos_raw/`, `datos/`, `logs/` y los textos de `lotes/` no se versionan (contienen usuarios reales).
