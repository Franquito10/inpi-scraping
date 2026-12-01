# Libro de códigos: sentimiento hacia Julián Santero

Cada ítem es un comentario (Instagram/Facebook) o un tweet (X) publicado entre 2025 y 2026.
Julián Santero es piloto argentino (Turismo Carretera con BMW desde 2026, Turismo Nacional Clase 3).
En noviembre de 2026 disputó el título de TN con Agustín Canapino ("Canapa", "el Titán") y lo perdió;
en la Copa de Oro del TC llega como líder a la última fecha. Apodos: "Juli", "el volador", "el mendocino".

Clasificá el **sentimiento del autor hacia Santero** (no hacia el post en general, ni hacia terceros).
Usá el CONTEXTO (post donde se comentó) para interpretar ironía, burlas y referencias.

## s: sentimiento
- `pos`: apoyo, elogio, felicitación, cariño, admiración, defensa de Santero.
- `neg`: crítica, burla, ironía en su contra, insulto, reproche a su conducta o rendimiento.
- `neu`: sin postura clara hacia él: preguntas, información, etiquetar amigos, comentarios sobre otra cosa,
  críticas dirigidas solo a terceros (comisarios, reglamento, otro piloto) sin juicio sobre Santero.
Si mezcla elogio y crítica, elegí la postura dominante; si es realmente 50/50, `neu`.

## m: motivo principal (uno solo)
Si s=pos: `talento_manejo` (habilidad, velocidad, maniobras) · `aliento_apoyo` (vamos, fuerza, te banco) ·
`felicitacion_logro` (felicitaciones por victoria/título/podio) · `carisma_humor` (le festeja la gracia, simpatía, contenido divertido) ·
`respeto_valores` (humildad, caballerosidad, profesionalismo, buena persona) · `identidad_mendoza` (orgullo mendocino/regional) ·
`admiracion_general` (ídolo, crack, el mejor, sin motivo específico).
Si s=neg: `lloron_quejas` (llorón, se queja, echa culpas) · `declaraciones_boca` (bocón, habla de más, declaraciones polémicas) ·
`maniobras_peligrosas` (choca, sucio en pista, peligroso) · `antideportivo` (sin códigos, mal perdedor, falta de respeto a rivales) ·
`soberbia_actitud` (agrandado, soberbio, caradura) · `burla_chicana` (burla, ironía, cargada sin argumento) ·
`insulto` (insulto o agresión explícita) · `hincha_rival` (hinchada de otro piloto/marca que lo ataca por rivalidad) ·
`critica_rendimiento` (perdió, no le alcanza, mal resultado).
Si s=neu: `informativo` · `pregunta` · `etiqueta_amigo` · `critica_terceros` · `spam_bot` (spam, promoción, texto sin sentido, cripto) · `otro`.

## r: relevancia (solo importa en X)
`r=1` si el ítem habla de Julián Santero el piloto. `r=0` si "Santero" refiere a otra persona o a la religión/santería.

## Formato de salida
Un JSON por línea, en el mismo orden, uno por cada ítem del lote, sin omitir ninguno:
{"id": "<id>", "s": "pos|neg|neu", "m": "<motivo>", "r": 1}

## Indicador aparte: chicana "papelito"
No es un motivo del libro de códigos (las etiquetas ya asignadas no cambian). Se calcula por búsqueda de palabra
(`papel`, `papeles`, `papelito`, `papelitos`; no `papelón`) sobre los comentarios ya clasificados como negativos.
Alude a la final del TC 2024 (sabotaje de hinchas al auto de Werner). Para una próxima corrida conviene sumarlo
como motivo propio: `estigma_papelito`.
