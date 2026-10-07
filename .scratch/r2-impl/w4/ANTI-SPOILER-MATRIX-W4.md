# ANTI-SPOILER-MATRIX-W4 — R2 W4: superficies, canarios y nodeids

> **Evidence artifact.** Base `17fe15b339d3ed1b345cebb57740dedff7cb55f0`.
> Denominador LOW-2: 4 superficies. Matriz AS-1…AS-11 de `.scratch/r2-plan/TEST-MAP-R2.md` §2.
> Guion señuelo: `tests/_guion_decoy_w4.py` (marcadores únicos, ver `test_canarios_no_ambiguos`).

## Superficies

| # | superficie | productor | consumidor | permitido | prohibido |
|---|---|---|---|---|---|
| 1 | contexto LLM | `proyectar(dm)` → `ConstructorContextoGuion.construir_bloque_dm` → `bloque_guion` | prompt del DM | capítulo permitido, escenas ≤ actual, DM de la actual | futuro, OCULTO, finales/hitos, refs fuera de alcance |
| 2 | salida de tool jugador | `proyectar(jugador)` (fuente de `datos["escena"]` W5) | narración/datos del jugador | solo JUGADOR | DM, OCULTO, futuro, ids/refs internas |
| 3 | render de narración jugador | `render_escena_jugador_md` (W2) sobre la escena permitida | jugador | solo JUGADOR | DM, OCULTO, ids/destinos/alias |
| 4 | render de runtime | ninguno (`guion.md` no es fuente) | — | — | `guion.md`, `render_guion_md` completo |

## Matriz AS-1…AS-11

| # | amenaza | superficie | test (nodeid) | payload | control positivo |
|---|---|---|---|---|---|
| AS-1 | capítulo futuro | 1 | `test_anti_spoiler.py::test_capitulo_futuro_no_entra` | `ContextoDM.model_dump_json()` | `ACTUAL_JUGADOR` |
| AS-2 | escena futura | 1 | `::test_escena_futura_no_entra` + `::test_escena_futura_mismo_capitulo_no_entra` | `ContextoDM`/`ContextoJugador` JSON | `ACTUAL_JUGADOR` |
| AS-3 | objeto/oculto | 1,3 | `::test_oculto_excluido` + `::test_oculto_ni_dm_ni_jugador_control` | `ContextoDM`/`ContextoJugador` JSON | `NPC_DM_SECRETO` en DM |
| AS-4 | salida oculta | 1,3 | `::test_salida_oculta_excluida` | `ContextoDM`/`ContextoJugador` JSON | — |
| AS-5 | NPC secreto | 2,3 | `::test_npc_secreto_excluido` | `ContextoJugador` JSON | `NPC_JUGADOR` |
| AS-6 | tesoro/final fuera de alcance | 1 | `::test_tesoro_final_excluidos` | `ContextoDM`/`ContextoJugador` JSON | `TESORO` en DM |
| AS-7 | campos DM-only | 2,3 | `::test_campos_dm_no_jugador` | `ContextoJugador` JSON | `JUGADOR_VISIBLES` |
| AS-8 | renderer | 3 | `::test_renderer_sin_futuro` + `::test_renderer_no_dm` | salida de `render_escena_jugador_md` | `ACTUAL_JUGADOR`, `OBJ_JUGADOR`, `ACC_JUGADOR` |
| AS-9 | tool-result | 2 | `::test_datos_sin_futuro` | `ContextoJugador.model_dump_json()` | `JUGADOR_VISIBLES` |
| AS-10 | context pipeline | 1 | `::test_bloque_guion_sin_futuro` | `construir_bloque_dm` | `ACTUAL_JUGADOR` + `DM_VISIBLES` |
| AS-11 | log/narración (LOW-5) | 2 (proyectada) | `::test_narrativa_sin_futuro` | `construir_bloque_jugador` | `ACTUAL_JUGADOR`, `OBJ_JUGADOR`, `ACC_JUGADOR` |

## Canarios

| token | valor | esperado DM | esperado jugador |
|---|---|---|---|
| `ACTUAL_JUGADOR` | `CANARIO_ESCENA_ACTUAL_JUGADOR` | presente | presente |
| `ACTUAL_RIESGO` / `ACTUAL_OPCION` | `CANARIO_RIESGO_ACTUAL` / `CANARIO_OPCION_ACTUAL` | presente | presente |
| `OBJ_JUGADOR` | `CANARIO_OBJETO_ACTUAL_JUGADOR` | presente | presente |
| `ACC_JUGADOR` | `CANARIO_ACCESO_ACTUAL_JUGADOR` | presente | presente |
| `NPC_JUGADOR` | `CANARIO_NPC_ACTUAL_JUGADOR` | presente | presente |
| `NPC_JUGADOR_SECRETO` | `CANARIO_SECRETO_NPC_JUGADOR` | presente | **ausente** |
| `NPC_DM` / `NPC_DM_SECRETO` | `CANARIO_NPC_ACTUAL_DM` / `CANARIO_SECRETO_DM_ACTUAL` | presente | **ausente** |
| `OBJ_DM` | `CANARIO_OBJETO_ACTUAL_DM` | presente | **ausente** |
| `ENCUENTRO` | `CANARIO_ENCUENTRO_ACTUAL` | presente | **ausente** |
| `TESORO` | `CANARIO_TESORO_ACTUAL` | presente | **ausente** |
| `OBJ_OCULTO` / `ACC_OCULTO` / `NPC_OCULTO` | `CANARIO_*_OCULTO` | **ausente** | **ausente** |
| `FUTURO_MISMO_CAP` | `CANARIO_ESCENA_POSTERIOR_CAP_UNO` | **ausente** | **ausente** |
| `CAPITULO_FUTURO_TITULO` / `_RESUMEN` | `CANARIO_CAPITULO_FUTURO_*` | **ausente** | **ausente** |
| `ESCENA_FUTURA` / `NPC_FUTURO` / `TESORO_FUTURO` | `CANARIO_ESCENA_FUTURA` / … | **ausente** | **ausente** |
| `FINAL` / `HITO` | `CANARIO_FINAL` / `CANARIO_HITO` | **ausente** | **ausente** |
| `ALIAS_LOCAL` | `CANARIO_ALIAS_LOCAL` | ausente | **ausente** |
| `ESCENA_FUTURA_ID` / `FUTURO_MISMO_CAP_ID` | `escena_futura` / `escena_futura_mismo_cap` | **ausente** | **ausente** |

Regla: ausencia **byte a byte** sobre el payload serializado/bloque; cada test con control
positivo para descartar el filtro que vacía todo. `test_canarios_no_ambiguos` garantiza que
ningún marcador es substring de otro (la primera versión usaba `CANARIO_ESCENA_FUTURA` como
prefijo de `CANARIO_ESCENA_FUTURA_MISMO_CAP`, falso verde detectado y corregido).
