# ADJUDICACIÓN — CORRECCIÓN POST SOL REVIEW (R1-05 F-08)

> Rol: implementación en modo corrección dirigida. HEAD
> `9c68eee909dadd4765f325e657ff3f1604eadb29`. **Sin commit.** Sin W10/W11. Sin continuar
> W9. Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md`; PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`; review Sol
> `.scratch/r1-05-impl/f08/VERIFICACION-SOL-MULTI-BATCH-ARCHITECTURE-REVIEW.md` (F1-F6).
> Este documento cierra F1-F6; W9 sigue **OPEN**.

## 0. Preflight

```
git rev-parse HEAD          → 9c68eee909dadd4765f325e657ff3f1604eadb29  ✓
git diff --cached --stat    → (vacío, nada staged)                      ✓
git diff --check            → limpio
```

Working tree conservado (W9 + F-08). Sin `reset`/`clean`/`stash`/`git add -A`.

---

## 1. TABLA finding → cláusula → causa → corrección → paths → tests → estado

| finding | cláusula | causa | corrección mínima | paths | tests | estado |
|---|---|---|---|---|---|---|
| **F1** | NK4.7-bis §Flujo + NK12.2 f-quater; NK3-ter/K-A.1 | `publicar_tool_batch` sólo exigía batches previos **planificados**; aceptaba B2 con B1 en `INTENT` | helper puro `_batch_completo(u, batch)` (cada invocación con plan y TODOS los efectos del plan `APPLIED`); el append de un batch NUEVO exige todos los previos completos; el retry del mismo batch queda idempotente antes del guard | `src/dm_agent/estado/coordinador.py` (`_batch_completo`, `publicar_tool_batch`) | `tests/test_tool_multi_batch.py::test_f1_p1..p6`, `test_f1_recovery_de_estado_ilegal_tolerado` | **CLOSED** |
| **F2** | NK12.2 f-quater + NK4.7-bis regla 3/4 | `validar_U` no comparaba plan ↔ invocación (`ordinal`/`tool`/`args`) | `_validar_tool_plans` resuelve la invocación exacta en SU batch y compara los tres campos | `src/dm_agent/estado/validador_u.py` | `tests/test_tool_multi_batch.py::test_f2_*` | **CLOSED** |
| **F3** | NK3-ter (1376) + K-A.1 fila 7 (4731) | H17 (fila nueva F-08) fijaba `EN_ESPERA_DE_TOOL` para «batch completo, esperando response» | se corrige **sólo H17** a `PRODUCIENDO`; NK3-ter y K-A.1 no se tocan | `doc/specs/2026-09-22-r1-05-kernel-normativo.md` | `tests/test_kernel_f08_consistency.py::test_f3_*` | **CLOSED** |
| **F4** | prompt §39/§40; nota F-08 del PLAN | referencias singulares `tool_batch` stale en PLAN y docstrings | `tool_batch`→`tool_batches` en PLAN 425/928 y docstrings de tests; seed de audit | `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`, `tests/test_tool_batch_schema.py`, `tests/test_tool_planning.py` | `tests/test_kernel_f08_consistency.py::test_f4_*` | **CLOSED** |
| **F5** | NK4.7-ter + NK12.2 f-quater | `validar_U` no recomputaba `batch_id` desde `response_identity` | `_validar_tool_plans` compara `batch.batch_id` con `nucleo.identidad.batch_id(campaña, tx, response_identity)` (helper existente) | `src/dm_agent/estado/validador_u.py` | `tests/test_tool_multi_batch.py::test_f5_*` | **CLOSED** |
| **F6** | AGENTS.md §7/§10; NK1.4; NK12.2 a | `version_schema` seguía `1` tras el rename incompatible | **bump 1→2**; gate exige `== 2`; kernel/PLAN/spec actualizados en las apariciones exactas | `src/dm_agent/esquemas/unidad.py`, `src/dm_agent/estado/validador_u.py`, kernel, PLAN, `doc/specs/2026-09-21-…` | `tests/test_tool_multi_batch.py::test_f6_*` | **CLOSED** |

---

## 2. F3 — fase multi-round (autoridad)

Autoridad canónica confirmada: **NK3-ter** + **K-A.1 filas 7/8** son coherentes entre sí
(`EN_ESPERA_DE_TOOL` exige «el efecto del `ToolCall` pendiente»; sin pendiente ⇒
`PRODUCIENDO`, bucle del modelo). H17 era el **único** contradictor. Se corrige H17 (fase
`PRODUCIENDO`), no las cláusulas de mayor autoridad.

Semántica exacta tras F3: completado B1 y producidos sus `tool_result`, **antes** de la
respuesta #2, la `U` está en **`PRODUCIENDO`** (trabajo siguiente: el bucle del modelo /
`S.assistant`). La respuesta #2 con `tool_calls` entra en `EN_ESPERA_DE_TOOL` y publica B2.
No se creó fase nueva.

---

## 3. F1 — «batch previo COMPLETO»

`_batch_completo(u, batch)` (puro, sin booleano persistido): para cada invocación del
batch existe su `ToolInvocationPlan`, y el conjunto
`{plan.effect_seq_base} ∪ set(plan.efectos_previstos) ∪ {plan.tool_result_effect_seq}`
está **inscrito** en `U` y en estado `APPLIED`. Cualquier ausencia o `INTENT`/`UNDECIDABLE`
⇒ incompleto.

`publicar_tool_batch`:
1. **retry** del MISMO `batch_id` (+ contenido idéntico) ⇒ idempotente, 0 writes, **aunque
   el batch esté incompleto** (el guard se aplica sólo al append de un batch NUEVO);
2. batch NUEVO ⇒ todos los previos deben cumplir `_batch_completo`; si no, `ErrorPlanificacionUnidad`,
   **0 writes**.

**Publication vs validation (#12/#28).** El kernel (f-quater) **no** declara INVALID el
estado «B1 incompleto + B2»; es el **productor** quien no puede crearlo. `validar_U` lo
**tolera** (recovery lo lee para reconciliar, en orden de batch). Distinción documentada y
cubierta por `test_f1_recovery_de_estado_ilegal_tolerado` (se fabrica por modelo, no por API).

**Interacción con W9 (no corregida aquí).** Una invocación rechazada en `JOIN-FASE-0` no
publica plan (`D-W9-03`); el guard la trata como batch previo incompleto. Esto **no** es una
regresión de F1: el guard anterior ya exigía plan para toda invocación previa. Queda como
deuda de W9.

---

## 4. F2 / F5 — `validar_U` f-quater

`_validar_tool_plans`:
- `batch_id` único; **F5**: `batch_id == uuid5(campaña, tx, response_identity)`;
- por invocación: `invocation_id == uuid5(tx, batch_id, ordinal)`; sin repetidos entre batches;
- por plan: sin `invocation_id` duplicado, resuelve a **su** batch y a **su** `Invocacion`
  exacta; **F2**: `plan.ordinal == inv.ordinal`, `plan.tool == inv.tool_name`,
  `plan.args_canonicos == inv.args_canonicos`; nada de primer-match ni de ordinal global;
- planes contiguos desde 0 **por batch**; sin huérfanos.

Igualdad de args: comparación directa de `dict` (misma semántica canónica que W7), sin
`str(dict)` ni coerción.

---

## 5. F6 — adjudicación de versión

**Decisión: bump `TurnoPendiente.version_schema` 1→2.** `tool_batch` singular →
`tool_batches` (append-only) es un cambio **estructural incompatible** (AGENTS.md §7). El
gate pasa a `≠ 2 ⇒ INVALID/RECOVERY_REQUIRED` (fail-closed). Un durable **v1** (o con el
campo singular `tool_batch`) se **rechaza explícitamente** (por la puerta de versión y por
`extra="forbid"`): no se pierde en silencio ni se convierte automáticamente a `tool_batches`
(la migración es de **R1-06**). Versión desconocida/futura ⇒ fail-closed igual.

Propagación exacta: `esquemas/unidad.py` (default `2`), `validador_u` (gate `== 2`), kernel
NK1.4 (323), pseudocódigo BEGIN (2358), paso *validar U* (3335), NK12.2 a (4007-4008);
spec de diseño `2026-09-21` §7.2 (478), BEGIN (2148), `validar_U` (3321), recovery (3656);
PLAN (no nombraba la versión de `U`). **No** se tocaron las versiones de otros esquemas
(`TestigoStorage`, `EstadoPartida`, `Evento`, `Campaña`). Sin migración (R1-06).

---

## 6. SENSIBILIDAD (copia aislada `/tmp`, árbol intacto, restore verificado)

| # | mutación | test | resultado |
|---|---|---|---|
| S1 | guard F1 vuelve a «sólo planificado» (quitar exigencia `APPLIED`) | `test_f1_p2_batch_planificado_sin_aplicar_bloquea_b2` | **RED** |
| S2 | quitar comparación de `ordinal` | `test_f2_plan_ordinal_divergente_invalid` | **RED** |
| S3 | quitar comparación de `tool` | `test_f2_plan_tool_divergente_invalid` | **RED** |
| S4 | quitar comparación de `args` | `test_f2_plan_args_divergentes_invalid` | **RED** |
| S5 | no recomputar `batch_id` | `test_f5_response_identity_no_recomputable_invalid` | **RED** |
| S6 | H17 vuelve a `EN_ESPERA_DE_TOOL` | `test_f3_h17_fija_produciendo` | **RED** |
| S7 | restaurar `version_schema = 1` | `test_f6_version_actual_2` | **RED** |
| S8 | introducir singular stale en PLAN | `test_f4_sin_singular_stale_en_kernel_y_plan` | **RED** |

Restauración de docs verificada por `sha256sum` (before == after). Sin mutaciones en el árbol.

---

## 7. RECOVERY REGRESSION + HAPPY PATH

- B1 completo + B2 con plan parcial ⇒ `reanudar_invocaciones` cierra B2, **0** duplicados de
  B1 (bytes congelados), **0** LLM (FK1 cross-batch existente en verde).
- B1 completo sin B2 ⇒ no se fabrica B2 (`test_...` de la suite multi-batch).
- Happy path 3 batches (B1: 2 invocaciones, B2: 1, B3: 2) cubierto por
  `test_happy_path_tres_batches` (3 batches preservados, `effect_seq` global contiguo,
  ordinal local por batch, IDs NK4.7-ter recomputables).
- Assistant final: `fase COMPLETA` sin `S.assistant` ⇒ INVALID (e-ter) intacto.

---

## 8. FREEZE

Sin cambios semánticos en: fórmula `batch_id`, fórmula `invocation_id`, semántica
`effect_seq`, W7 planner semantics, W6 producers, W5 commit, W8a/W8b. W4 coordinador: sólo
el guard F1. `cerrar_ejecucion` (W9) intacto. Routing W9 intacto.

---

## 9. GATES

```
pytest -q (antes)               → 2962 passed
pytest -q (después)             → 2984 passed  (+22 nuevos)  EXIT=0
focal F-08/W1b/W7               → 107 passed
smoke W0b..W8b + audit + baseline → 700 passed
ruff check src tests scripts    → All checks passed!
ruff format --check src tests scripts → 273 files already formatted
mypy src/dm_agent               → Success: no issues found in 86 source files
python scripts/check_linea_base.py → ✓
python scripts/check_perfil.py  → ✓
```

---

## 10. VEREDICTO

```
R1-05 F-08 CORREGIDA Y VERDE — PENDIENTE MICRO-CLOSURE SOL

F1 CLOSED   (batch previo COMPLETO; 0 writes en reject; retry idempotente)
F2 CLOSED   (plan ↔ invocación: ordinal/tool/args)
F3 CLOSED   (H17 = PRODUCIENDO; NK3-ter/K-A.1 sin tocar)
F4 CLOSED   (sin singular stale en kernel/PLAN; audit test)
F5 CLOSED   (batch_id recomputado por validar_U)
F6 CLOSED   (version_schema 1→2, gate == 2, fail-closed, R1-06 boundary)

0 Critical · 0 Moderate abiertos.
W9 SIGUE OPEN (D-W9-01..04, F-06/F-07/F-12/F-09..F-14 sin tocar).
NO commit.
```
