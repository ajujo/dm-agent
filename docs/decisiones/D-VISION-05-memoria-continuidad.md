# D-VISION-05 — Memoria y continuidad: dos documentos y campaña-contenedor

- **Estado:** Aceptada (visión validada, 2026-09-07)
- **Implementación:** pendiente; ver [`../VISION.md`](../VISION.md).

## Contexto

La campaña debe continuar entre tardes con memoria compacta, mundo/PNJ que
evolucionan, y parada/reanudación a media aventura sin perder progreso.

## Decisión

> **Campaña = contenedor persistente**; **aventura = episodio**; **dos
> documentos de memoria** por campaña, mantenidos por el agente al cierre.

- **Memoria reciente** — bitácora + resumen, **inyectada compacta** en la
  siguiente sesión.
- **Biblia de campaña** — referencia grande de consulta (mundo, PNJ,
  facciones, lugares) que **evoluciona**, **separada de los scripts de
  aventura**, consultada **bajo demanda**, **no inyectada entera**.
- El agente recuerda lo importante y **olvida lo trivial**.
- **Campaña = contenedor** (personaje, mundo, facciones, PNJ, frentes,
  progreso); **aventura = episodio** con script propio que se consume y al
  terminar deja ganchos/estado en la campaña; el script de aventura se
  archiva.
- **Autosave continuo** (nunca pierdes progreso al cerrar) + **punto de
  reanudación a media aventura** (ver D-VISION-08).

## Consecuencias

- El autosave + reanudación son requisitos del **motor**, no solo del CLI.
- La biblia de campaña y la memoria reciente son dos documentos distintos con
  roles distintos; la biblia no se inyecta entera.
- Los frentes abiertos viven en la campaña y alimentan aventuras futuras.
