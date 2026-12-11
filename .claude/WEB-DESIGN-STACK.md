# Stack para webs cinematográficas

Todo esto se carga solo en cualquier sesión de Claude Code abierta en este repo.
Para llevarlo a otro proyecto, copiá la carpeta `.claude/` entera (o solo
`settings.json` si no querés las skills copiadas).

## Plugins (declarados en `settings.json`, se descargan de GitHub)

| Capa | Plugin | Para qué |
|---|---|---|
| Dirección de arte | `frontend-design` (Anthropic) | Base anti-"AI slop" |
| Dirección de arte | `impeccable` (Paul Bakaus) | `/impeccable critique`, `polish`, `audit`… Tiene hooks: revisa la UI después de cada edición |
| Dirección de arte | `taste-skill` | Webs de empresa de nivel premium, chequeadas en navegador real |
| Dirección de arte | `superdesign` | Explorar variantes en un canvas (necesita cuenta Superdesign) |
| Motion | `gsap-skills` (GreenSock oficial) | Timelines, ScrollTrigger, SplitText, React |
| Motion | `cinematic-scroll` (W230) | Capítulos fijados, parallax, 3D; incluye `scroll-audit` |
| Motion | `modern-web-guidance` (Google Chrome) | View Transitions, scroll-driven animations nativas |
| 3D / shaders | `webgl-animation-skills` | Three.js, GLSL, partículas |
| 3D / shaders | `shader-skills` | Librería GLSL procedural, raymarching |
| 3D / shaders | `webgpu-threejs-tsl` | WebGPU + TSL |
| Video | `hyperframes` (HeyGen) | HTML + GSAP → video renderizado |
| Video | `runway-api` | Generar video/imagen/audio con Runway (necesita cuenta Runway Dev) |
| QA visual | `playwright`, `chrome-devtools-mcp` | Que Claude vea la página, mida FPS y perfomance |

## Skills copiadas en `skills/` y agentes en `agents/`

- **Meng To (Design+Code):** `no-ai-design-slop`, `audit-ai-design-slop`,
  `cinematic-scroll-storytelling`, `cinematic-gsap-lenis-motion-system`,
  `scroll-world-storytelling`, `build-threejs-scroll-worlds`,
  `horizontal-scroll-scenes`, `paper-cinder-transition`, `video-to-superprompt`,
  y más.
- **3d-web-pack:** skills `scaffold-3d-site`, `scroll-3d-scene`,
  `add-postprocessing`, `optimize-3d-assets` + 6 agentes (motion-choreographer,
  shader-artist, threejs-architect, r3f-engineer, webgl-perf-auditor,
  asset-pipeline-engineer).
- **threejs-skills (13)**, **motion-design** (LottieFiles), **scroll-cinema**.

Fuentes y licencias: `skills/THIRD_PARTY.md`.

## Para sacarle el máximo

Pedile a Claude: 2–3 sitios de referencia, un mood concreto
("noir, grano de film, serif editorial"), y video/imagen propios o generados.
Después: `/impeccable critique` y `scroll-audit` antes de dar algo por terminado.
