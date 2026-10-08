# R2-FINAL-CLOSURE-MATRIX — contabilidad final y disposición de LOWs

> **Conformance artifact (not committed).** Base
> `8b22eda84c0630ec593ce3e0a0cc2015b2541a84`. Worktree `~/Lab/Workspace/dm-agent-r2-w7`.

## 1 — Property accounting (`PROPERTY-EQUIVALENCE-MAP-R2.md`)

| métrica | valor |
|---|---|
| P_before | **45** (P-01…P-45 contiguos) |
| P_after | **45** |
| PRESERVED | **44** |
| CHANGED BY AUTHORITY | **1** (P-18) |
| RETIRED | **0** |
| UNEXPLAINED LOSS | **0** |
| única fila `same force = NO` | **P-18** |

P-18: destino desconocido → `ok=False`, `datos={}`, sin escena genérica. Único cambio
semántico por autoridad (DoD R2).

## 2 — Test-definition accounting (`TEST-RETIREMENT-MAP-R2.md`)

| acción | defs |
|---|---|
| KEEP | **44** |
| MIGRATE | **46** |
| REPLACE | **22** |
| RETIRE | **0** |
| **total** | **112** |

Las entradas de `tests/_regreso/retiradas.jsonl` son **disposición de nodos de test**
(4 P-18 REPLACE + 2 P-20 MIGRATE en W5), no retirada semántica de propiedades.

## 3 — Ocho escenas (`tests/fixtures/guion_8_escenas.json` vs `…_oracle.json`)

| superficie | resultado |
|---|---|
| 8 ids exactos | PASS |
| `riesgos` (texto/orden/cardinalidad) | PASS |
| `opciones_sugeridas` | PASS |
| `efectos_de_entrada` (3 no vacíos / 5 `{}`, 4 claves) | PASS |
| `condiciones_de_acceso` (2) | PASS |
| `estado="activa"` | PASS |
| `aliases_destino` (44) | PASS |
| `iluminacion=None` ×8 (NOT SPECIFIED) | PASS |
| MD5 rotación | EXACT |
| P-18 | único delta |

## 4 — Anti-spoiler (4 superficies)

`test_anti_spoiler.py` (21) + `test_disclosure_boundary.py` (19): contexto LLM,
tool-result/ContextoJugador, render de jugador, render de runtime (ninguno). ContextoDM
nested-safe; OCULTO y futuro ausentes; player/prompt clean.

## 5 — `M` v3 / migración

- `VERSION_ESQUEMA_ESTADO = 3`; `capitulo_id`; `I-M1` fail-closed en admisión.
- Productiva v2→v3 vía `migrar_campaña_legacy` (deriva capítulo autoritativo; ambiguo ⇒ `""`).
- Cadena v1→001→v2→002→v3; `001` emite v2; `002` v2→v3 / v3 idempotente.
- L3 preservado; L4/L5 `RECOVERY_REQUIRED`; crash A/B/C/D coherentes.

## 6 — Disposición de LOWs (no bloqueantes, tracked)

| id | descripción | disposición |
|---|---|---|
| W4-L01 | `_escena_actual` degrada `estado_partida.json` corrupto a capítulo inicial | tracked, no corregido (no hay leak futuro/OCULTO) |
| W4 L-01 | `obj:llave` (JUGADOR) visible en el render de jugador W2 | tracked; sin impacto en propiedad preservada |
| W4 L-02 | tests W3 no ejercitan precedencia de `Acceso.alias` local | cubierto por W5/producto |
| W4 L-03 | helper `resolver_destino` con `escena_actual_id` posicional | no semántico |
| W5 L-01 | `ref` de 2 retiradas P-20 dice «P-18 REPLACE» | bookkeeping; propiedades preservadas |
| W5 L-02 | `f5101`/`f5102` conservan alias local `ESCENAS = oracle["escenas"]` | oráculo test-only; `src/` = 0 |
| W6 LOW-01 | test M1.12 asierta estado en disco; el `M` sintético no alcanza `ADMITIDO` por sesión/ancla ortogonales | tracked; el capítulo sí se deriva y valida |

Ninguna LOW oculta un defecto de producto; no se "corrigen" aquí (W7 no cambia semántica).

## 7 — Fronteras

- **R3 coupling:** 0 (R2 product no importa dominio personaje).
- **R4 leak:** 0 (`Ficha` sin `competencias`/hechizos; sin motor de CA/equipo/daño/XP).
- **H1:** el modelo estructurado es la fuente canónica; Markdown derivado, sin round-trip.

## 8 — Historial de reviews (preservado)

- R2-W4: REJECT (W4-M01) → CORRECCION → CLOSURE APPROVED.
- R2-W5: REJECT (W5-M01) → CORRECCION → CLOSURE APPROVED.
- R2-W6: REJECT (W6-M1) → CORRECCION → CLOSURE APPROVED.
- R2-W0…W3: aprobados; W7 sólo añade evidencia de conformidad.
