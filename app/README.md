# Monitor de Redes · Tucumán

Monitorea lo que publican en **Facebook, X, Instagram y TikTok** las 18 personas de la planilla
y avisa por Telegram qué publican y qué hacen. **Corre entero en Vercel**: no hay que instalar nada.

| Qué | Dónde |
|---|---|
| Dashboard | https://monitor-redes-tucuman.vercel.app (pide clave) |
| Bot de Telegram | [@Redestucmk_bot](https://t.me/Redestucmk_bot) |
| Datos | key-value store de Apify `monitor-redes-tucuman` (bases SQLite comprimidas) |
| Scraping | Apify (cuenta compartida: este monitor se frena solo a los 6 USD/mes) |

```
Vercel Cron (4 por día) ─► /api/cron ─► Apify (4 redes en paralelo) ─► análisis ─► avisos Telegram
Telegram ─► /api/telegram (webhook) ─► responde comandos
Navegador ─► / (clave) ─► /api/datos ─► dashboard
```

## Uso diario

- **Dar acceso al bot:** la persona le manda `/start CLAVE` a @Redestucmk_bot (CLAVE = `TELEGRAM_CLAVE`).
- **Comandos:** `/hoy`, `/semana`, `/persona seleme 3`, `/ultimas`, `/buscar jaldo`, `/temas`,
  `/ranking 30`, `/alerta palabra`, `/actualizar` (revisar ya), `/estado` (gasto y errores), `/dashboard`.
- **Revisiones:** 09, 13, 17 y 20:30 h (Tucumán). Resumen del día a las 21 h. En el plan gratis de
  Vercel cada cron puede demorar hasta una hora dentro de su horario.

## Configuración (Vercel → proyecto → Settings → Environment Variables)

| Variable | Para qué |
|---|---|
| `APIFY_TOKEN` | Scraping y almacenamiento |
| `TELEGRAM_BOT_TOKEN` | Bot |
| `TELEGRAM_CLAVE` | Clave para entrar al bot |
| `DASHBOARD_CLAVE` | Clave del dashboard (el link `/#k=CLAVE` la trae puesta) |
| `CRON_SECRET`, `TELEGRAM_WEBHOOK_SECRET` | Protegen los endpoints |
| `ANTHROPIC_API_KEY` | Opcional: resúmenes escritos por IA |

Después de cambiar una variable hay que **redeployar** (Deployments → ⋯ → Redeploy).
Horarios, presupuesto y actores de Apify: `vercel.json` y `monitor_redes/config.yaml`.
Personas y cuentas: `monitor_redes/personas.yaml` (o `python -m monitor_redes importar planilla.xlsx`).

## Desarrollo

```bash
cd app
pip install -r monitor_redes/requirements.txt
python -m pytest tests -q          # Apify, Telegram y almacenamiento simulados
python -m monitor_redes demo --abrir   # dashboard con datos ficticios
python -m monitor_redes pagina     # regenera public/index.html si se cambia la plantilla
```

La versión de escritorio (bot local con `python -m monitor_redes bot`) sigue funcionando con un
`monitor_redes/.env` (ver `.env.ejemplo`), pero no hace falta: todo corre en Vercel.
