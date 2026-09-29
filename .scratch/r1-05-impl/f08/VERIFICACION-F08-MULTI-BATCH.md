# VERIFICACIÓN — R1-05 F-08: MULTI-BATCH DURABLE EN UNA `U NORMAL`

> Arquitectura multi-batch. HEAD `9c68eee909dadd4765f325e657ff3f1604eadb29`. Sin commit.
> Autoridad: kernel R1-05 (NK1.4/NK3-ter/NK4.7-bis/NK4.7-ter/NK8.4/NK12.2 f-quater/A59/H5-H6);
> PLAN §W7/§W9. Cierra el blocker F-08; **no** cierra la W9 productiva.

## 1. Resultado

`R1-05 F-08 ARQUITECTURA MULTI-BATCH IMPLEMENTADA — PENDIENTE REVIEW SOL`.

- `pytest -q`: **2962 passed** (2952 baseline + 10 nuevos).
- focal F-08/W1b/W7/W9: **104 passed**.
- `ruff check`: All checks passed. `ruff format --check`: 272 files formatted.
- `mypy src/dm_agent`: Success (86 files).
- `check_linea_base.py` / `check_perfil.py`: ✓.

## 2. Decisión

Una `U NORMAL` abarca **todo** el turno conversacional hasta `S.assistant`; admite **0..N**
respuestas del LLM con `tool_calls`; cada respuesta produce **exactamente un** `LLMToolBatch`
durable. Modelo: `U.tool_batches: list[LLMToolBatch]` **append-only**. Ver
`ADJUDICACION-ARQUITECTURA-MULTI-BATCH.md`.

## 3. Schema (diff conceptual)

```
- tool_batch: LLMToolBatch | None = None
+ tool_batches: list[LLMToolBatch] = Field(default_factory=list)
```

- **Una sola autoridad**: no coexisten `tool_batch` y `tool_batches`.
- Empty semantics: sin respuesta con `tool_calls` ⇒ `[]` (no `null`).
- Orden = posición en la lista. **Sin** `batch_seq`/`batch_counter` persistido.

## 4. Identidad (NK4.7-ter, intacta)

- `batch_id = uuid5(NAMESPACE_R1_05, f"{campaña_id}:{turno_tx_id}:batch:{response_identity}")`.
- `invocation_id = uuid5(NAMESPACE_R1_05, f"{turno_tx_id}:{batch_id}:{ordinal}")`, ordinal
  **local** al batch.
- `effect_seq` **global** a `U` (nunca reiniciado por batch).
- Sin `uuid4`/reloj/`hash()`.

## 5. `validar_U` (f-quater)

Reescrito para plural: `batch_id` único; cada batch con ordinales de invocación contiguos desde 0;
`invocation_id` recomputable y distinto entre batches; cada plan resuelve a una invocación de **algún**
batch (sin plan huérfano); planes por batch con ordinales contiguos; `tool_plans` append-only, un plan
por `invocation_id`.

## 6. Coordinador

- `publicar_tool_batch`: apenda batch nuevo; retry del mismo `batch_id`+contenido idempotente;
  mismo `batch_id`+contenido distinto ⇒ fail-closed; no apenda un batch nuevo si algún batch previo
  tiene invocaciones sin plan.
- `publicar_invocacion_planificada`: resuelve el batch por `invocation_id`; contigüidad de ordinal
  **por batch**.
- `reanudar_invocaciones`: itera **todos** los batches (materializa resultados pendientes y continúa
  invocaciones sin plan), en orden de batch y ordinal local.

## 7. Recovery A/B (distinción F-08)

- **Caso A**: batch durable existe pero incompleto ⇒ recovery continúa **sin LLM**.
- **Caso B**: último batch completo, fase no terminal, siguiente respuesta LLM **aún no producida**
  ⇒ no hay replay del batch anterior; exige **nueva inferencia**. `reanudar_invocaciones` no la
  fabrica; documentado en su docstring y en kernel H17.

## 8. Tests

Nuevos: `tests/test_tool_multi_batch.py` (8) + 2 en `test_turno_pendiente_schema.py`.
Adaptados mecánicamente (`u.tool_batch` → `u.tool_batches[0]`): `test_tool_planning.py`,
`test_tool_plan_recovery.py`, `test_tool_plan_crash.py`, `test_mutabilidad_efectos_reales.py`,
`test_planificadores_reales.py`, `test_bucle_reanudacion.py`, `test_bucle_crash_stages.py`.

## 9. Sensibilidad (copia aislada `/tmp`; árbol intacto, sha256 verificado)

| # | mutación | test | resultado |
|---|---|---|---|
| S1 | rechazar el segundo batch | `test_dos_batches_append_only_y_effect_seq_global` | **RED** |
| S2 | permitir plan huérfano | `test_plan_huerfano_entre_batches_failclosed` | **RED** |
| S3 | ordinal global entre batches | `test_dos_batches_append_only_y_effect_seq_global` | **RED** |
| S4 | retry crea un batch nuevo | `test_retry_batch_idempotente_no_reañade` | **RED** |
| S5 | batch2 sobrescribe batch1 | `test_dos_batches_append_only_y_effect_seq_global` | **RED** |
| S6 | recovery sólo del primer batch | `test_recovery_cruzada_entre_batches_sin_llm` | **RED** |
| S7 | assistant final no requerido | (fuera de F-08; cubierto por commit/W9) | n/a |

## 10. Líneas F-08 vs W9 previa

- **F-08**: `esquemas/unidad.py`, `estado/validador_u.py`, `estado/coordinador.py` (multi-batch),
  `estado/planificacion.py` (wording), `nucleo/turno_durable.py` (retira el rechazo de 2.º batch,
  `tool_batches`), kernel doc, PLAN doc, `test_tool_multi_batch.py`, adaptaciones de tests.
- **W9 previa (no cerrada)**: `nucleo/bucle.py`, `test_auditoria_writers_directos.py`,
  `test_capacidad_internal.py`, `nucleo/turno_durable.py` (resto), tests `test_bucle_*`.

D-W9-01/02/03/04, F-06, F-07, F-12 siguen **OPEN**.

## 11. Residual

- El guard de `publicar_tool_batch` exige que los batches previos estén **planificados**, no
  necesariamente con efectos `APPLIED`. En el bucle productivo (`_bucle_llm`) cada batch se ejecuta
  antes de solicitar la siguiente respuesta, así que en la práctica no se apenda uno nuevo con un
  batch previo a medias. Documentado como nota.
- `reanudar_invocaciones` no fabrica la siguiente respuesta LLM (correcto): la continuación del turno
  multi-round productivo es de la W9 (aún abierta).

---

## POST-REVIEW SOL — CORRECCIÓN F1-F6 (sección añadida tras la review)

> Ver `.scratch/r1-05-impl/f08/ADJUDICACION-CORRECCION-SOL-F08.md`. HEAD
> `9c68eee909dadd4765f325e657ff3f1604eadb29`. **Sin commit.** W9 sigue OPEN.

**Estado tras la corrección post-review:**

- **F1 CLOSED** — `publicar_tool_batch` exige que TODOS los batches previos estén COMPLETOS
  (helper puro `_batch_completo`: cada invocación con plan y todos sus efectos `APPLIED`),
  no sólo planificados; 0 writes en reject; retry del mismo batch idempotente aunque esté
  incompleto. P1..P6 en `tests/test_tool_multi_batch.py`.
- **F2 CLOSED** — `validar_U` compara plan ↔ invocación (`ordinal`, `tool`, `args_canonicos`)
  resolviendo la invocación exacta en su batch.
- **F3 CLOSED** — H17 fija `fase PRODUCIENDO` (NK3-ter/K-A.1 fila 7); audit test permanente.
- **F4 CLOSED** — singular `tool_batch` eliminado de PLAN (425/928) y docstrings; audit test.
- **F5 CLOSED** — `validar_U` recomputa `batch_id` desde `response_identity` (NK4.7-ter).
- **F6 CLOSED** — `TurnoPendiente.version_schema` 1→2; gate `== 2`; v1/legado fail-closed;
  R1-06 owner de la migración.

**Schema (corregido):** `tool_batches: list[LLMToolBatch]` append-only; `version_schema == 2`.

**Gates (post-corrección):** `pytest -q` → **2984 passed** (antes 2962, +22); focal
F-08/W1b/W7 → 107 passed; smoke W0b..W8b + audit + baseline → 700 passed; `ruff check` /
`ruff format --check` / `mypy` / `check_linea_base` / `check_perfil` verdes.

**Sensibilidad S1-S8:** RED confirmadas (copia aislada `/tmp`, restore verificado).

**W9:** sin tocar; D-W9-01..04, F-06/F-07/F-12/F-09..F-14 siguen OPEN.
