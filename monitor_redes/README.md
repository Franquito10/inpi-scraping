# Monitor de Redes

Monitorea lo que publican en **Facebook, X, Instagram y TikTok** las 18 personas de la
planilla `Redes c rech.xlsx` (legisladores, concejales SMT, diputados y militantes LLA, etc.):

1. **Scraping** de las publicaciones de las 58 cuentas → base SQLite.
2. **Análisis**: temas (seguridad, economía, labor legislativa, críticas/oposición…), **qué hacen**
   (recorridas, reuniones, sesiones, entrevistas, actos, reclamos…), lugares de Tucumán mencionados,
   hashtags, horarios, interacciones, y un resumen por persona (con Claude si hay API key).
3. **Dashboard** HTML (un solo archivo, funciona offline, modo claro/oscuro, celular).
4. **Bot de Telegram** que avisa las publicaciones nuevas, manda un resumen diario y responde consultas.

```
planilla.xlsx ─► personas.yaml ─► scraping (Apify) ─► SQLite ─► análisis ─┬─► dashboard.html
                                       ▲ 4 veces/día                      └─► bot de Telegram
```

## Instalación en Windows (tu PC)

1. **Python**: instalalo desde [python.org](https://www.python.org/downloads/). En el instalador
   tildá **"Add python.exe to PATH"**.
2. **Bajá el proyecto**: en GitHub, repo `inpi-scraping`, rama `claude/upbeat-volta-6of5nw`,
   botón **Code → Download ZIP**. Descomprimilo, por ejemplo en `C:\monitor`.
3. **Doble clic en `monitor_redes\instalar.bat`**. Instala todo y abre `monitor_redes\.env`
   para que pegues los tokens (o copiá ahí el `.env` que ya viene armado).
4. **Base con la carga inicial**: copiá `redes.db` a la carpeta `datos\redes\`, así no se paga
   de nuevo el último mes.
5. **Doble clic en `monitor_redes\iniciar_bot.bat`**. Dejá la ventana abierta (se puede
   minimizar). Si se corta internet, reintenta solo.
6. Opcional: **`monitor_redes\arranque_automatico.bat`** hace que arranque solo al prender la PC.
   Configurá Windows para que **no entre en suspensión**: si la PC duerme, el bot no avisa.

El dashboard queda en `datos\redes\dashboard.html` (se actualiza en cada revisión), y también
se pide desde Telegram con `/dashboard`.

## Dashboard web (Vercel)

Publicado en **https://monitor-redes-tucuman.vercel.app**. Los datos van **cifrados** dentro de la
página: sin la clave (`DASHBOARD_CLAVE` en `.env`) no se puede ver nada. Se puede entrar con un link
que ya trae la clave (`https://monitor-redes-tucuman.vercel.app/#k=LA_CLAVE`). El navegador nunca
envía esa parte del link al servidor, y la clave queda recordada en ese dispositivo.

Para que se **actualice solo** después de cada revisión, creá un token en
[vercel.com/account/tokens](https://vercel.com/account/tokens) y ponelo en `VERCEL_TOKEN=` del
`.env` de la PC. Para publicar a mano: `python -m monitor_redes publicar`.

## Dar acceso a otra persona

En `monitor_redes\.env` está `TELEGRAM_CLAVE`. La persona busca el bot en Telegram
(**@Redestucmk_bot**) y le manda:

```
/start LA_CLAVE
```

Desde ese momento recibe los avisos y puede usar todos los comandos. Sin la clave, el bot no le
responde nada útil a nadie.

## Apify y gasto

Facebook, Instagram, X y TikTok bloquean a los scripts. [Apify](https://apify.com) mantiene scrapers
para cada red y **cobra por publicación devuelta**. Para gastar lo mínimo:

- La primera carga trae 30 días. Después, **cada revisión pide solo lo publicado desde la anterior**,
  así no se paga dos veces lo mismo.
- Revisa 4 veces por día (`horarios_scraping` en `config.yaml`, hora de Tucumán).
- **La cuenta de Apify es compartida** con el proyecto de análisis de reputación digital. Por eso
  este monitor **cuenta solo lo que gasta él** y se frena solo al llegar a `presupuesto_usd_mes`
  (6 USD). Tampoco arranca si a la cuenta le quedan menos de 0,50 USD. En los dos casos avisa
  por Telegram. El gasto se ve con `/estado`.
- Ninguna corrida puede gastar más de 1 USD (`tope_usd_por_red_y_corrida`).

## Instalación en Linux/Mac (o servidor)

Requiere Python 3.10+.

```bash
pip install -r monitor_redes/requirements.txt
```

Copiá `monitor_redes/.env.ejemplo` a `monitor_redes/.env` y completá:

| Variable | De dónde sale |
|---|---|
| `APIFY_TOKEN` | apify.com → Settings → API & Integrations |
| `TELEGRAM_BOT_TOKEN` | En Telegram hablale a **@BotFather** → `/newbot` |
| `TELEGRAM_CLAVE` | Una clave cualquiera: quien le mande `/start CLAVE` al bot recibe los avisos |
| `TELEGRAM_CHAT_IDS` | Opcional: chats con acceso fijo, separados por coma |
| `ANTHROPIC_API_KEY` | Opcional. console.anthropic.com. Sin esto los resúmenes se arman por reglas |

## Uso

Todo se corre desde la raíz del repo:

```bash
# 1. Cargar la planilla (ya está hecho: monitor_redes/personas.yaml). Repetir si cambia el Excel
python -m monitor_redes importar "Redes c rech.xlsx"

# 2. Scrapear: la primera vez trae 30 días; después, solo lo nuevo (+ genera el dashboard)
python -m monitor_redes scrapear

# 3. Ver el dashboard
python -m monitor_redes dashboard --abrir

# 4. Dejar corriendo el bot: revisa 4 veces por día, avisa lo nuevo y resume a las 21:00
python -m monitor_redes bot
```

Otros comandos:

```bash
python -m monitor_redes scrapear --red instagram --persona "Pepe Seleme" --dias 7
python -m monitor_redes estado          # cuentas, último scraping, errores por cuenta
python -m monitor_redes reclasificar    # si editás los diccionarios de analisis.py
python -m monitor_redes demo --abrir    # prueba todo con personas y datos FICTICIOS, sin tokens
```

En Windows podés hacer doble clic en `monitor_redes/iniciar_bot.bat`. Para que el bot corra 24/7
tiene que quedar prendido en una PC o en un servidor chico (un VPS de los más baratos alcanza).

## Bot de Telegram

| Comando | Qué hace |
|---|---|
| `/hoy` · `/semana` | Resumen: cuántas publicaciones, temas, qué hicieron, lugares, y un párrafo por persona |
| `/persona seleme 3` | Qué publicó y qué hizo esa persona en los últimos 3 días + sus últimas publicaciones (tolera errores de tipeo; también podés mandar solo el nombre) |
| `/ultimas 10` | Últimas publicaciones de todos |
| `/buscar jaldo` | Busca en los textos |
| `/temas` · `/ranking 30` | De qué se habla / quién publica más y quién tiene más interacción |
| `/alerta inseguridad` | Te avisa cuando alguien publique esa palabra (`/alertas`, `/quitar`) |
| `/silenciar` · `/activar` | Pausa o reanuda los avisos automáticos |
| `/actualizar` · `/estado` | Scrapear ya / ver último scraping y cuentas con error |
| `/dashboard` | Te manda el dashboard como archivo HTML para abrir en el celular |

Avisos automáticos: después de cada revisión llegan las publicaciones nuevas agrupadas por persona.
Si alguien sube lo mismo a varias redes, llega un solo aviso ("también en Instagram, TikTok").
La primera carga no se envía completa, para no inundar el chat. A la hora de `resumen_diario_hora`
llega el resumen del día. Solo responde a quien entró con la clave (o a los chats de `TELEGRAM_CHAT_IDS`).

## Dashboard

`datos/redes/dashboard.html` se regenera después de cada scraping. Filtros por período, persona,
cargo, red, tema, actividad y texto. Incluye:

- KPIs: publicaciones, personas activas, publicaciones por día, interacciones y reproducciones.
- Quién publica más, por red.
- Publicaciones por día.
- De qué hablan y qué hacen.
- Mapa de calor de día y hora.
- Lugares y hashtags.
- Resumen por persona, con estado de cada cuenta (⚠ si falló el scraping).
- El feed completo, con link a cada publicación.

## Ajustes

- **Personas/cuentas**: editá `monitor_redes/personas.yaml` o reimportá el Excel.
- **Temas, actividades y lugares**: diccionarios al principio de `monitor_redes/analisis.py`.
  Después de editarlos, corré `reclasificar`.
- **Horarios, hora del resumen, presupuesto, modelo de IA y actores de Apify**: `monitor_redes/config.yaml`.

## Tests

```bash
python -m pytest tests/test_monitor_redes.py -q
```

Simulan Apify y Telegram: prueban los normalizadores de cada red, la asignación de publicaciones a
personas, la deduplicación, la clasificación, el dashboard y los comandos y avisos del bot.

## Limitaciones

- Solo se lee contenido **público**. Perfiles privados o cuentas suspendidas aparecen con error
  en `/estado`.
- Las historias de Instagram/Facebook (24 h) no se capturan.
- La clasificación por diccionario es orientativa. El resumen con IA es más fino, pero solo resume
  lo que está escrito en las publicaciones.
- Los formatos de salida de los actores de Apify pueden cambiar. Los normalizadores de
  `scrapers.py` aceptan varios nombres de campo, pero si una red deja de traer datos, mirá
  `/estado` y el log (`-v`).
