# D-VISION-08 — Interfaz, latencia y robustez

- **Estado:** Aceptada (visión validada, 2026-09-07)
- **Implementación:** pendiente; ver [`../VISION.md`](../VISION.md).

## Contexto

El jugador quiere una tarde fluida, sin corregir a mano, con sensación de
respuesta rápida y sin perder progreso.

## Decisión

> v1 CLI, TUI ligera después; **streaming con efecto "typing"** y
> **prefix-cache**; **recuperación automática y silenciosa**; latencia como
> **objetivo de UX**, no requisito duro.

- **v1 CLI**; **TUI ligera** (colores, formato) como mejora de comodidad
  posterior.
- **Autosave continuo** + **punto de reanudación a media aventura** (requisito
  del motor; ver D-VISION-05).
- **Streaming con efecto "typing"** (el texto aparece progresivamente; da
  sensación de que aparece antes) — requisito de primera clase.
- **Prefill / prefix-cache**: contexto estable y cacheable entre turnos (el
  primer turno algo más lento, el resto fluye mejor).
- **Objetivos de latencia** <10 s / ideal <5 s / excelente <3 s por turno:
  son **objetivos de UX, no requisitos duros universales** (dependen de la
  máquina y el modelo).
- **Recuperación automática y silenciosa**: el motor detecta incoherencia y
  reintenta; **avisa solo si es grave**. La corrección manual casi desaparece.
- **Skills internas al agente** (el DM las selecciona y aplica solo; el
  jugador no las administra); solo un comando manual de emergencia como
  respaldo.

## Consecuencias

- El streaming (hoy `NotImplementedError` desde F2.1) sube a prioridad; el
  diseño de mensaje system único (F6.5.1) ya favorece el prefix-cache.
- **Antes del runtime autónomo** se fijan el contrato de contexto estable/
  cache-friendly y el contrato de streaming compatible con tool-calling. La
  optimización, métricas, certificación por backend y UX quedan para una fase
  posterior.
- El contexto debe mantenerse estable y cacheable entre turnos.
- La robustez del agent loop se orienta a validación + re-intento del
  jugador (D-VISION-01/D-VISION-04), no a corregir al modelo.
