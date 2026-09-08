# Riesgos técnicos

> Registro reconciliado con `VISION.md` y el roadmap R0–R10. PDF, memoria
> vectorial, SQLite y subagentes quedan fuera del camino crítico v1.

| # | Riesgo | Impacto | Probabilidad | Mitigación |
|---|---|---|---|---|
| R1 | El LLM intenta resolver mecánica por su cuenta | Estado corrupto, inmersión rota | Alta | System prompt férreo + validador rechaza cambios de HP/XP/inventario sin `tool_call`. Tests verifican intentos directos. |
| R2 | Tool-calling poco fiable con modelos locales pequeños | Loops, errores de schema | Alta | Perfil "pequeño" reservado a parsing; perfil "rápido" 14B+ para juego; reintentos con corrección de schema. |
| R3 | Fugas desde secciones futuras del script | Rompe la aventura | Alta | Progressive disclosure antes de contexto; visibilidad estructurada; tests adversariales P0. |
| R4 | Crecimiento de contexto descontrolado | Latencia, coste tokens | Media | Memoria tipada, resúmenes periódicos, inyección selectiva. |
| R5 | Guión generado incoherente o inaccesible | Aventura injugable | Alta | Pipeline por etapas; schemas; validadores de referencias/timeline/alcance; reparación y revisión humana. |
| R6 | Cambios de esquema rompen partidas viejas | Pérdida de campañas | Media | Versionado de esquemas + migraciones en `scripts/migraciones/`. |
| R7 | Dependencia de un único conda env | Conflictos al instalar deps nuevas | Baja | `pyproject.toml` con upper bounds; documentar en `AGENTS.md`. |
| R8 | Mezcla pip/conda | Entorno irreproducible | Media | Política: `conda` solo para Python base; resto `pip install -e .[dev]`. |
| R9 | Persistencia JSON no escala a campañas largas | I/O lento, conflictos | Media | Medir volumen; SQLite solo en futuro y con evidencia, migración/backup obligatorios. |
| R10 | Sobreingeniería con subagentes | Coste tokens, complejidad | Media-Baja | Subagentes fuera de v1; agente único hasta demostrar necesidad. |
| R11 | Inclusión accidental de copyright (PHB, MM…) | Legal | Alta si ocurre | Solo SRD 5.1 (OGL/CC-BY 4.0) en `compendio/`. Material importado por el usuario nunca se redistribuye. |
| R12 | Logs con info sensible del jugador | Privacidad | Baja | Política: nada de PII en logs; `redact_secrets` heredado de Hermes idea. |
| R13 | Determinismo roto entre versiones | Tests frágiles | Media | Semillas fijas en tests, congelar versiones de deps clave. |
| R14 | Sobreingeniería temprana | Atascamos en infra antes de jugar | Alta | SQLite/vector/MCP fuera de v1 salvo evidencia y decisión explícita. |
| R15 | Skills internas no se seleccionan bien | Procedimiento omitido | Media | Integrarlas por capacidad; tests de selección/fallback solo cuando exista router. |
