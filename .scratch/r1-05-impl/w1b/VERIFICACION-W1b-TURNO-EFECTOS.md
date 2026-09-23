# VERIFICACIÓN W1b — `TurnoPendiente` + efectos persistidos (schemas puros)

> Evidencia de la wave **W1b** del PLAN R1-05
> (`doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`). Autoridad
> semántica ÚNICA: `doc/specs/2026-09-22-r1-05-kernel-normativo.md`.
> **Sin commit**: HARD STOP pendiente de protocol schema review.
> La SPEC v9 (`2026-09-21-…`) es histórica y **no** se usó.

---

## 1. HEAD y preflight

- HEAD inicial: `09e429202a3042f46c2f2bf312052f943062aa10` (confirmado).
- Tracked modifications al abrir: **0**. Untracked preexistentes preservados.
- Baseline: `pytest -q` → 2118 passed.

## 2. Tabla kernel → símbolo → fichero → test

| cláusula | símbolo W1b | fichero | test |
|---|---|---|---|
| NK1.4 + R1-05-K1.3 + K1.3-quater | `TurnoPendiente` (partición A/B, `efecto`, `estado`) | `unidad.py` | `test_turno_pendiente_schema.py` |
| NK3-ter | `FaseEjecucion`, `FASES_POR_TIPO`, `TIPOS_CON_TESTIGO` | `unidad.py` | `test_turno_pendiente_schema.py` |
| NK1.5 | `EfectoPersistido`, `EstadoEfecto`, `ClaseEfecto` | `unidad.py` | `test_efecto_persistido.py` |
| NK1.5-bis | `PruebaEvento` | `unidad.py` | `test_efecto_persistido.py` |
| NK1.5-bis-2 | `effect_seq` (contiguo/único) | `unidad.py` | `test_turno_pendiente_schema.py` |
| NK1.6 | `PruebaAppendReplayable` / `PruebaAppendResiduo104` + `PruebaAppend` | `unidad.py` | `test_efecto_persistido.py` |
| NK1.7 / 1.7-bis | `ReplayEnvelope` (reutiliza `DueñoEscritor`/`ExpectedAfterState` de W1a) | `unidad.py` | `test_efecto_persistido.py` |
| NK1.8 | `Operacion` | `unidad.py` | `test_operacion_suboperacion.py` |
| NK1.9 | `Suboperacion` | `unidad.py` | `test_operacion_suboperacion.py` |
| NK1.10 | `TIPO_COMMIT_POR_CLASE`, `turno` vs `turno_tx_id` | `unidad.py` | `test_turno_pendiente_schema.py` |
| NK1.11 / bis | `RESIDUE104_ALLOWED_WRITERS = ∅` | `unidad.py` | `test_testigo_storage_schema.py` |
| NK4.7-bis | `LLMToolBatch`, `Invocacion`, `ToolInvocationPlan` | `unidad.py` | `test_tool_batch_schema.py` |
| NK4.7-ter (forma) | `invocation_id`/`batch_id` (campos tipados) | `unidad.py` | `test_tool_batch_schema.py` |
| NK4.7-quater (forma) | `ToolInvocationPlan.mutante` (por efectos REALES) | `unidad.py` | `test_tool_batch_schema.py` |
| NK8.5 | `TestigoStorage`, `EntradaInventario`, `MedidaEnBegin`, `FronterasConfirmadasTestigo` | `unidad.py` | `test_testigo_storage_schema.py` |

## 3. Archivos

Modificados:
- `src/dm_agent/esquemas/unidad.py`: **sólo adiciones** (la única línea eliminada es el
  import `typing`). Ninguna clase de W1a cambia de semántica.
- `tests/test_r1_05_baseline.py`: retira los 9 símbolos que W1b introduce, según su
  propio contrato documentado.

Nuevos:
- `tests/test_turno_pendiente_schema.py` (19)
- `tests/test_efecto_persistido.py` (21)
- `tests/test_operacion_suboperacion.py` (8)
- `tests/test_tool_batch_schema.py` (8)
- `tests/test_testigo_storage_schema.py` (10)

## 4. `TurnoPendiente`

Campos NK1.4 exactos: `version_schema`, `turno_tx_id`, `tipo_unidad`, `campaña_id`,
`sesion_predecesora_id`, `sesion_objetivo_id`, `turno_base`, `prueba_manifest`,
`fronteras_iniciales`, `sesion_predecesora_frontier`, `sesion_objetivo_frontier`,
`fase_ejecucion`, `clasificacion_storage`, `operaciones`, `suboperaciones`,
`effects_enrolled`, `commit_event_orden`, `commit_event`, `commit_target_sha256`,
`tool_batch`, `tool_plans`, `estado`.

- **`turno` (conversacional) vs `turno_tx_id` (identidad de unidad)** separados
  explícitamente (`turno_base` es el contador del predecesor; `turno_tx_id` la identidad).
- **Partición A/B por PRESENCIA** de `commit_event`/`commit_event_orden`/
  `commit_target_sha256` (`model_fields_set`), no por valor; `null` explícito = presencia
  ⇒ `INVALID`; una o dos claves ⇒ `INVALID`.
- **Serialización selectiva** (`serializar_turno_pendiente`): dump completo + `pop` de la
  tupla exacta en `CLASE-A`. **Nunca** `exclude_none` recursivo.
- **Sin segundo booleano de completitud** (K1.3-quater / C16): `ejecucion_completa` no
  existe; `COMPLETA` se deriva de la fase.

## 5. `EfectoPersistido`

`clase` (discriminante) ⇔ `prueba`; `estado` (enum cerrado, sin `"APPEND"`);
`effect_seq`; `replay_envelope` obligatorio; `artefactos`; `escena_origen`/
`escena_destino_normalizada`.

## 6. Fases / tipos

`FaseEjecucion` (7 valores, cerrado). `FASES_POR_TIPO` fija el conjunto legal por tipo
(NK3-ter regla 1). `TIPOS_CON_TESTIGO` = `{TOOL, CONTROL_CIERRE, CONTROL_BOOTSTRAP}`.

## 7. `effect_seq`

`int ≥ 0`, base `0`, único y contiguo sobre operaciones + suboperaciones; el validador
comprueba que el conjunto sea exactamente `0..effects_enrolled-1` (sin huecos, sin
duplicados, sin desincronización). Sólo **representación**: el productor lo garantiza.

## 8. Proof / intents

- `PruebaEvento`: lista no vacía, `id`s únicos (NK1.5-bis).
- `PruebaAppendReplayable` (FORMA A) / `PruebaAppendResiduo104` (FORMA B); el
  discriminante es `replay_envelope.modo_replay`, verificado por `EfectoPersistido`.
- `PruebaCreate`: `ruta`, `id_esperado`, `contenido_sha256`, `cabecera_bytes_hex`.
- Sin adjudicación física, sin hashing, sin lectura de logs (W3).

## 9. Validators

`EfectoPersistido` (clase⇔prueba, forma⇔modo), `ReplayEnvelope` (clase⇔modo,
residuo⇒campos null), `PruebaEvento` (ids únicos), `PruebaAppendReplayable` (aritmética
offset), `TurnoPendiente` (A/B, fase por tipo, `effect_seq`), `LLMToolBatch` (ordinales,
ids), `EntradaInventario` (`sha256` obligatoria si existe).

## 10. Reuse de tipos W1a

`ReplayEnvelope.dueño_escritor: DueñoEscritor` y `after_state_esperado:
ExpectedAfterState` (W1a). `TurnoPendiente` usa `PruebaManifest`, `FronterasIniciales`,
`SessionFrontier` (W1a). `EntradaInventario.kind: KindArtefacto` (W1a). **Sin
duplicación.**

## 11. Tests

66 nuevos (19+21+8+8+10). `tests/test_r1_05_baseline.py` actualizado (9 símbolos
retirados). W1a intacto (37 tests verdes).

## 12. Baseline W0a

Retirados por introducción real en W1b: `TurnoPendiente`, `turno_pendiente`,
`EfectoPersistido`, `effect_seq`, `fase_ejecucion`, `FaseEjecucion`, `replay_envelope`,
`TestigoStorage`, `clasificacion_storage`. Permanecen ausentes (W2b/W3/W8):
`NAMESPACE_R1_05`, `validar_U`, `atribuir_tail`, `inventario_productivo`,
`validar_argumentos_herramienta`.

## 13. Gates focales

`pytest test_turno_pendiente_schema + test_efecto_persistido +
test_operacion_suboperacion + test_tool_batch_schema + test_testigo_storage_schema -q`
→ **66 passed**. W1a (`test_estado_partida_v2` + `test_unidad_schemas_fronteras`) →
**37 passed**.

## 14. pytest full

`pytest -q` → **2175 passed** (2118 baseline + 66 W1b − 9 símbolos retirados del
inventario parametrizado de W0a).

## 15. ruff

`ruff check .` → **All checks passed**.

## 16. mypy

`mypy src/dm_agent` → **Success: 66 source files**.

## 17. check_linea_base

`python scripts/check_linea_base.py` → **verde** (I-3 intacta).

## 18. check_perfil

`python scripts/check_perfil.py` → **verde**.

## 19. ruff-format

`ruff format --check .` → **32** preexistentes (NO gate; el conteo **no** creció).

## 20. Writer activation = 0

`rg 'TurnoPendiente|EfectoPersistido' src/` fuera de `esquemas/unidad.py` → **0**. Sin
cambios en `nucleo/`, `gestor.py`, `transicion.py`. `unidad.py` no importa `os`/`Path`
ni hace E/S.

## 21. W2a/W2b/W3 boundaries

- **W2a**: sin primitivas durables (no `fsync`, `link`, `replace`, `unlink`).
- **W2b**: sin inventario físico (sólo el **esquema** `TestigoStorage`).
- **W3**: sin `validar_U`, `atribuir_tail`, clasificadores físicos ni ancla confirmada.

## 22. Evidencia

Este documento: `.scratch/r1-05-impl/w1b/VERIFICACION-W1b-TURNO-EFECTOS.md`.

## 23. git status

- Modificados: `esquemas/unidad.py`, `tests/test_r1_05_baseline.py`.
- Nuevos: 5 ficheros de test W1b.
- 0 cambios en `doc/specs/`, `doc/plans/`, `config/`.

## 24. Critical / Moderate conocidos

- **Critical: 0.** **Moderate: 0.**
- W0b I-1 y W1a M-1..M-4: **no tocados**.
- Minor (registrado, no bloqueante): `PruebaEfecto` es una unión por forma sin
  `discriminator` propio; la coherencia clase⇔prueba la impone `EfectoPersistido` (el
  kernel NK1.5 la describe como "unión DISCRIMINADA por `clase`" del efecto, no de la
  prueba). No afecta representación ni round-trip.
