# D-VISION-09 — Prioridades del roadmap

- **Estado:** Aceptada (visión 2026-09-07; roadmap corregido y aprobado
  2026-09-08).
- **Implementación documental:** aplicada en `PLAN_FASES.md`, `BACKLOG.md` y
  `ARQUITECTURA.md`.

## Contexto

La visión (ver [`../VISION.md`](../VISION.md)) reencuadra el roadmap: varias
fases existentes son sobre-ingeniería para el objetivo ("pasar una tarde con
D&D simplificado"), y faltan capacidades centrales mal priorizadas.

## Decisión

> **Máxima prioridad (falta o está mal priorizado):** autoría de aventuras
> con timeline/evolución · combate autónomo + IA enemiga + balance héroe
> solitario · progresión/XP + subida semi-automática · objetos reales +
> economía simple + tipo de daño desde arma · hechizos simplificados +
> cantrip · modelo de escena como verdad · NPCs/frentes/arcos → aventuras
> futuras · autosave + reanudación + recuperación automática · streaming +
> prefix-cache.

> **Se mantiene:** multi-endpoint local (**llama.cpp, vLLM, LM Studio, MLX**
> + resto incremental) · entidades · memoria narrativa/estructurada · robustez
> del agent loop. **Codex/cloud es opcional y nunca gate de v1.**

> **Se recorta:** RAG anti-spoiler de PDFs importados → **anti-spoiler del
> script propio** (progressive disclosure) · TUI rica → **TUI ligera** después
> · memoria vectorial (D6) → no necesaria · economía compleja/peso · router
> de skills → **interno y simplificado**.

## Consecuencias

- El anti-spoiler (F7) se reencuadra al script propio; la importación de
  PDFs/MD baja a opcional/futuro.
- El multi-endpoint local **no** se recorta: llama.cpp, vLLM, LM Studio y MLX
  se mantienen; Codex/cloud es opcional y no bloquea el producto local.
- Tras R4 se añade un vertical slice manual de 20–30 minutos (R4.5) para
  validar "yo solo juego, el DM dirige" antes de la autoría generativa.
- Antes del runtime R6 se fijan contratos de contexto cache-friendly y
  streaming tool-safe (R4.6); R9 conserva optimización, métricas,
  certificación y UX.
- Las capacidades se descomponen en issues verificables en `BACKLOG.md` y en
  fases R0–R10 en `PLAN_FASES.md`.
