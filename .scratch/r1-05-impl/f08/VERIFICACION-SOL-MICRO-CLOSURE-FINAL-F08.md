# R1-05 F-08 — VERIFICACIÓN SOL / MICRO-CLOSURE FINAL

> Rol: reviewer final adversarial. **Read-only.** Sin editar producto ni tests, sin corregir
> findings, sin commit, sin continuar W9/W10/W11.
> Modelo: GPT-5.6 Sol, thinking high, contexto fresco.
> HEAD revisado: `9c68eee909dadd4765f325e657ff3f1604eadb29`.
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md`; PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`; review RED
> `.scratch/r1-05-impl/f08/VERIFICACION-SOL-MULTI-BATCH-ARCHITECTURE-REVIEW.md` (intacta);
> corrección `.scratch/r1-05-impl/f08/ADJUDICACION-CORRECCION-SOL-F08.md`.

---

## 1. RAW VERDICT

**R1-05 F-08 MICRO-CLOSURE FINAL APROBADA.**

**0 Critical. 0 Moderate. 2 Minor (hardening, sin impacto semántico).** F1–F6 **CLOSED**,
verificados con código + probes independientes sobre el coordinador real, no con la
evidencia del implementer.

- `pytest -q` → **2984 passed** (baseline pre-corrección 2962, +22).
- Focal F-08/W1b/W7 + `validar_U` + audit → **169 passed**.
- `ruff check` / `ruff format --check` (273) / `mypy` (86) / `check_linea_base` /
  `check_perfil` → verdes.
- Sensibilidad S1/S2/S3/S5/S7 reproducidas como RED en copia aislada `/tmp`; árbol
  restaurado y verificado.
- Review RED previa y adjudicaciones previas **intactas** (sha256 sin cambios).

---

## 2. HEAD / STATUS

```
git rev-parse HEAD            → 9c68eee909dadd4765f325e657ff3f1604eadb29  ✓
git diff --cached --stat      → (vacío)                                    ✓ nada staged
git diff --check              → (limpio)
git diff --stat               → 16 archivos, +501 −152
git status --short            → 16 M + untracked (W9, scratch, tests F-08)
```

- HEAD no avanzó. Nada staged.
- Review RED preservada: `VERIFICACION-SOL-MULTI-BATCH-ARCHITECTURE-REVIEW.md`
  sha256 `5aa00d4b0fd520ff97b25660b0a060ba71550eb94952c48e04adf07e2107eb1f`.
- `ADJUDICACION-ARQUITECTURA-MULTI-BATCH.md` sha256
  `b4901a16272251e3fe3684d4b0066674fa42d67b060c619db30875c5c260450b`.
- Sin `reset`/`clean`/`stash`; sin mutaciones del reviewer en el árbol.

---

## 3. DIFF POST-REVIEW — CLASIFICACIÓN

Diff (contra HEAD) mezcla W9 + F-08 + corrección. Aislado el delta de corrección:

| cambio | finding | clasificación |
|---|---|---|
| `coordinador.py`: `_batch_completo` + guard en `publicar_tool_batch` (`:1295-1301`) | F1 | corrección |
| `validador_u.py`: recompute `batch_id` (`:474-480`) | F5 | corrección |
| `validador_u.py`: comparación `ordinal`/`tool`/`args` (`:501-517`) | F2 | corrección |
| `validador_u.py`: gate `version_schema == 2` (`:553`) | F6 | corrección |
| `unidad.py`: `version_schema: int = 2` (`:859`) | F6 | corrección |
| kernel: H17 → `PRODUCIENDO` (`:4861`) | F3 | corrección |
| kernel/spec: refs exactas de versión `1`→`2` | F6 | propagación |
| kernel: flow + f-quater documentan F1/F2/F5 | F1/F2/F5 | coherencia normativa (parent) |
| kernel/PLAN: singular `tool_batch`→`tool_batches` | F4 | higiene |
| tests F-08/F1–F6 + audit | F1–F6 | tests |
| `bucle.py`, `turno_durable.py`, `test_bucle_*`, `test_auditoria_writers_directos.py`, `test_capacidad_internal.py`, `cerrar_ejecucion` | — | W9 preexistente (no F-08) |

**Sin scope creep semántico detectado.** No se tocó commit, clean-abort, binding, writer
ownership, startup, bitácora, R1-06 ni mecánicas. Hunks del kernel (§35): NK1.4 (342),
NK4.7-bis decisión/flow/regla 6 (1598-1685), BEGIN pseudocode versión (2359), gate
(3336), NK12.2 a (4008), f-quater (4171), A59 (4686), H5/H6/H17 (4856-4858). **NK3-ter
(1376) y K-A.1 filas 7/8 (4739-4740) intactos.**

---

## 4. F1 — PREVIOUS BATCH COMPLETE

**Código.** `coordinador.py::_batch_completo` (`:2821`):

```python
planes = {p.invocation_id: p for p in u.tool_plans}
estados = {e.effect_seq: str(e.estado) for e in _efectos_en_orden(u)}
for inv in batch.invocaciones:
    plan = planes.get(inv.invocation_id)
    if plan is None:
        return False
    seqs = {plan.effect_seq_base, *plan.efectos_previstos, plan.tool_result_effect_seq}
    if any(estados.get(seq) != "APPLIED" for seq in seqs):
        return False
return True
```

Cubre exactamente: invocación con plan; `S.tool_call` (`effect_seq_base`); dominio
requerido (`efectos_previstos`); `S.tool_result` (`tool_result_effect_seq`); todos
`APPLIED` (un `INTENT`/`UNDECIDABLE` o ausente ⇒ incompleto). No exige campos extra.

`publicar_tool_batch` (`:1295-1301`): para batch **nuevo**, si algún `previo` no es
completo ⇒ `ErrorPlanificacionUnidad` **antes** de `_publicar_unidad` (0 writes). El
retry del **mismo** `batch_id` se resuelve en el bloque `existente` previo
(`:1281-1291`) y retorna sin escribir, aunque el batch esté incompleto.

**Probes (P1–P6, `_pending_bytes` antes/después):**

| probe | resultado | 0 writes |
|---|---|---|
| P1 B1 sin planes | **REJECT**, nb=1 | ✓ |
| P2 B1 planificado, efectos `INTENT` | **REJECT**, nb=1 | ✓ |
| P3 `tool_call` APPLIED, dominio pendiente | **REJECT**, nb=1 | ✓ |
| P4 dominio APPLIED, `tool_result` pendiente | **REJECT**, nb=1 | ✓ |
| P5 B1 realmente completo | **ACCEPT**, nb=2 | (append esperado) |
| P6 retry B1 idéntico, B1 incompleto | **idempotente**, nb=1 | ✓ |

**§6 no false positive:** B1 con 2 invocaciones completas ⇒ B2 **ACCEPT** (nb=2).
**§7 append-only:** `model_dump_json()` de B1 idéntico antes/después de B2+apply ⇒
`True`. **§B3:** B3 con B2 incompleto ⇒ **REJECT**.

**§8 validar_U defense:** `validar_U` **no** rechaza «B1 incompleto + B2» (probe:
`ok=True`), ni el kernel lo declara `INVALID` en f-quater. Distinción documentada en la
adjudicación (`ADJUDICACION-CORRECCION-SOL-F08.md:64-66`): **el productor prohíbe crearlo;
`validar_U` tolera leerlo; recovery lo reconcilia en orden de batch.** Sin ambigüedad.
Test `test_f1_recovery_de_estado_ilegal_tolerado`.

**F1 = CLOSED.**

---

## 5. F2 — PLAN ↔ INVOCATION FULLY VALIDATED

`validador_u.py::_validar_tool_plans` (`:453`) construye `inv_a_batch` e `inv_por_id`
(poblados recorriendo **cada** batch y **su** invocación) y, para cada plan:

- `:503` `plan.ordinal != inv.ordinal` ⇒ motivo;
- `:508` `plan.tool != inv.tool_name` ⇒ motivo;
- `:513` `plan.args_canonicos != inv.args_canonicos` ⇒ motivo.

La invocación se resuelve por `plan.invocation_id` dentro de **su** batch (`inv_por_id`),
no por ordinal global ni first-match.

**Probe cross-batch (§11):** B1 ordinal 0 (`tool.A`), B2 ordinal 0 (`tool.B`), ambos
válidos. Mutar `m.tool_plans[1].tool = "tool.A"` (divergente de SU invocación `tool.B`,
coincidente con B1 por ordinal global) ⇒ `validar_U ok=False`. Un lookup por ordinal
global habría aceptado. **Rechazado.** Igual con `args`.

**Probe ordinal (§15):** 2 invocaciones, ordinales de plan `[0,1]` contiguos; intercambiar
`invocation_id` entre planes ⇒ `ok=False`.

**§12 args canónicos:** comparación por igualdad de `dict` del modelo (`!=`), sin
`str()`/`repr()`/JSON textual. Correcto.

**F2 = CLOSED.**

---

## 6. F3 — STATE MACHINE DOCUMENTATION

- `H17` (`doc/specs/...:4861`) fija **`fase PRODUCIENDO`** para «batch #1 completo, sin
  response #2», con aclaración «**no** `EN_ESPERA_DE_TOOL`: no hay `ToolCall` pendiente».
- `NK3-ter` (`:1376`) **intacto**: `EN_ESPERA_DE_TOOL ⇒ procesar el LLMToolBatch
  pendiente … volver a PRODUCIENDO`.
- `K-A.1` filas 7/8 (`:4739-4740`) **intactas**: fila 7 `PRODUCIENDO` (bucle del modelo,
  sin `S.assistant`); fila 8 `EN_ESPERA_DE_TOOL` con el `ToolCall` pendiente.

**§14 coherencia semántica:** tras completar B1 y producir sus `tool_result`, sin ToolCall
pendiente, el «próximo ítem normativo» es la **nueva inferencia** (bucle del modelo) ⇒
`PRODUCIENDO`. La siguiente transición `EN_ESPERA_DE_TOOL` sólo ocurre cuando llega una
nueva respuesta con `tool_calls` (nuevo batch). Recovery: lee la fase y exige nueva
inferencia; no fabrica B2. Legal y sin contradicción nueva.

**§15 audit test:** `tests/test_kernel_f08_consistency.py::test_f3_h17_fija_produciendo`
parsea la fila H17 del markdown real, toma la celda de forma durable y exige
`"fase \`PRODUCIENDO\`"` y ausencia de `"fase \`EN_ESPERA_DE_TOOL\`"`. **No es
tautológico** (lee autoridad externa). `test_f3_nk3ter_y_ka1_coherentes` reafirma la
coherencia con K-A.1 fila 7.

**F3 = CLOSED.**

---

## 7. F4 — SINGULAR CONTRACT CLEANUP

`rg -n '\btool_batch\b' src tests doc` — todos los hits:

| hit | clasificación |
|---|---|
| `kernel:342` «**NO** existe un campo singular `tool_batch`» | permitido (histórico/permanente) |
| `plan:1140` «no existe el campo singular `tool_batch`» | permitido (nota F-08) |
| `unidad.py:856,883` «campo singular `tool_batch`» | permitido (docstring histórico) |
| `test_tool_multi_batch.py:4,460,465` | permitido (describe el repair / legacy detection) |
| `test_kernel_f08_consistency.py:10,22,58,63` | permitido (el propio audit) |

**0 hits con contrato singular actual** (campo por U, PLAN normativo actual, docstring
stale, test de contrato viejo). PLAN 425/928 y docstrings de `test_tool_batch_schema.py` /
`test_tool_planning.py` corregidos.

**§17 allowlist:** `test_f4_sin_singular_stale_en_kernel_y_plan` escanea **solo**
kernel + PLAN y exige que toda línea con `tool_batch` contenga «singular». Es una
allowlist a nivel de línea, no «todo fichero»/regex vaga; suficiente para el contrato
actual. **Minor M1** (ver §12): podría endurecerse a lista explícita de excepciones y
ampliarse a docstrings de producto/tests (hoy limpios pero no regression-guarded).

**F4 = CLOSED.**

---

## 8. F5 — batch_id RECOMPUTATION

`validador_u.py` importa `dm_agent.nucleo.identidad.batch_id` (helper existente, sin
duplicar uuid5) y en `:474-480` compara
`batch.batch_id == batch_id(u.campaña_id, u.turno_tx_id, batch.response_identity)`.

**Probes:**
- B1/B2 multi-batch: ambos recomputan con **su** `response_identity` (`True`/`True`);
  no se recomputan todos con la del primer batch.
- Mutar `response_identity` de B2 sin `batch_id` ⇒ `validar_U ok=False`.
- Mutar `batch_id` de B2 a `"deadbeef"` ⇒ `INVALID` (cae además por `invocation_id`).
- Valores coherentes ⇒ válido.

**F5 = CLOSED.**

---

## 9. F6 — SCHEMA VERSION

`unidad.py:859` `version_schema: int = 2`; `validador_u.py:553` exige `== 2`.

**Probes:**
- `U` real: `version_schema == 2`; `validar_U ok=True`.
- `version_schema=1` ⇒ `ok=False` (incluso **sin** `tool_batch`: §24).
- `version_schema=3` / `99` ⇒ `ok=False` (exact version, no `>=2`; §22/§25).
- Legacy `version_schema=1` + `tool_batch` ⇒ `ValidationError` fail-closed por
  `extra="forbid"` (§23), sin drop silencioso, sin auto-migración.

**§21 coherencia:** el bump coincide con gate/loader/validator y con las referencias
exactas del kernel (`:323` NK1.4, `:2359` pseudocódigo BEGIN, `:3336`, `:4008` NK12.2 a)
y de la spec `2026-09-21`. **§26 R1-06 boundary:** `scripts/migraciones/` intacto; 0
migración productiva; solo detect/preserve/fail-closed.

**F6 = CLOSED.**

---

## 10. FREEZE / ROUNDTRIP / RECOVERY

- **§27 roundtrip 3 batches:** `serializar_turno_pendiente` → JSON →
  `model_validate_json` ⇒ `equal=True`, orden de `batch_id` preservado, 3 batches.
- **§28 identity freeze:** `src/dm_agent/nucleo/identidad.py` **no modificado**;
  `NAMESPACE_R1_05` intacto; sin contador de batch (`rg` → none). Fórmulas NK4.7-ter
  preservadas.
- **§29 effect_seq:** global por `U`; B1+B2+B3 contiguo, sin reinicio (`[0..N-1]`).
- **§30 recovery:** B1 completo + B2 parcial ⇒ recovery materializa B2, B1 congelado,
  0 duplicados, 0 LLM (`test_recovery_cruzada_entre_batches_sin_llm`).
- **§31 missing response:** B1 completo, sin B2 ⇒ recovery no inventa B2, no duplica B1,
  0 bytes nuevos.
- **§32 assistant final:** `COMPLETA` sin `S.assistant` ⇒ `validar_U ok=False` (e-ter).
- **§33 no nested units:** multi-round en una `U`/tx; `bucle.py` es W9 (sin cambios F-08).

---

## 11. KERNEL / PLAN CHANGE REVIEW

- **§35 kernel:** el parent añadió a NK4.7-bis flow la regla F1 (batch nuevo solo con
  previos COMPLETOS) y a f-quater la recomputación de `batch_id` (F5) y el match de
  `ordinal`/`tool`/`args` (F2). Todo **ya exigido** por F1/F2/F5 y **cumplido** por el
  código; no cambia semántica fuera de F-08; no introduce obligación incumplida. Sin
  retroactive design indebido.
- **§36 PLAN:** solo cleanup `tool_batch`→`tool_batches` (425/928) + nota F-08 existente;
  no mueve ownership de waves futuras ni el orden W10+.

---

## 12. NEW FINDINGS / SEVERITY

**Regresiones F-08 buscadas (§40):** false accept de batch futuro (§B3 → REJECT);
false reject de B2 válido (§6 → ACCEPT); plan mapeado a invocación equivocada (§5 → INVALID);
`batch_id` mal recomputado (§8 → INVALID); bypass de versión (§9 → INVALID); singular
stale (§7 → 0); contradicción de state machine (§6 → coherente); pérdida silenciosa de
legacy (§9 → fail-closed); regresión de recovery (§10 → OK).

**0 Critical. 0 Moderate. 2 Minor (hardening, no bloquean):**

- **M1 (Minor):** la allowlist del audit F4 es a nivel de línea («contiene `singular`») y
  cubre solo kernel+PLAN. Podría endurecerse a excepciones explícitas y extenderse a
  docstrings de producto/tests. No es una regresión; los hits actuales están limpios.
- **M2 (Minor):** el guard F1 y la documentación exigen plan para toda invocación previa;
  los docstrings/tests no cubren explícitamente el caso «invocación rechazada sin plan»
  más allá de la tolerancia de `validar_U`. Deuda W9 (ver §13), no F-08.

**§9 — RESIDUAL W9 (invocación rechazada sin plan): ADJUDICACIÓN A.**

- Un batch con una invocación **sin plan** es **representable y estructuralmente válido**
  (`validar_U ok=True`, probe directo) — el modelo multi-batch **sí expresa** el estado.
- El guard F1 (`_batch_completo`) exige plan para toda invocación previa. Por tanto, en el
  flujo W9 `_bucle_llm`, un rechazo en `_join_fase_0` (sin plan) bloquearía la publicación
  del siguiente batch. **Pero ese comportamiento ya existía** en la guarda F-08 previa,
  que requería que todas las invocaciones previas tuvieran plan (`pendientes`); F1 solo
  añadió el requisito `APPLIED`. **F-08 no lo introdujo ni lo empeoró.**
- La raíz es la ausencia de un **marcador durable de invocación terminalmente rechazada**
  y el tratamiento de tools no separables/rechazadas: **D-W9-03 / routing W9**, ya OPEN y
  fuera del scope F-08 (idéntico con una `U` por batch; no es un defecto de cardinalidad).

**F-08 permanece correcta.** El residual no invalida F-08; se documenta como deuda W9.

---

## 13. SENSITIVITY

Reproducción independiente en copia aislada `/tmp`, restaurada (`rm -rf`):

| probe | mutación | test | resultado |
|---|---|---|---|
| **S1** | omitir el chequeo `APPLIED` en `_batch_completo` | `f1_p2/f1_p3/f1_p4` | **3 RED** |
| **S2** | omitir `plan.ordinal != inv.ordinal` | `f2_plan_ordinal_divergente_invalid` | **RED** |
| **S3** | omitir `plan.tool != inv.tool_name` | `f2_plan_tool_divergente_invalid` | **RED** |
| **S5** | omitir recomputación de `batch_id` | `f5_response_identity_no_recomputable_invalid` | **RED** |
| **S7** | restaurar `version_schema = 1` | `f6_version_actual_2` | **RED** |

Cobertura inequívoca de: ordinal (`test_f2_plan_ordinal_*`), args
(`test_f2_plan_args_*`), versión de esquema (`test_f6_*`), H17
(`test_f3_h17_fija_produciendo`). S6/S8 (H17 y singular stale) tienen audit tests
deterministas por lectura de documento.

---

## 14. GATES

```
pytest -q                                      → 2984 passed in 193.48s   (EXIT=0)
focal F-08/W1b/W7 + validar_U + audit + begin  → 169 passed
ruff check src tests scripts                   → All checks passed!
ruff format --check src tests scripts          → 273 files already formatted
mypy src/dm_agent                              → Success: no issues found in 86 source files
python scripts/check_linea_base.py             → ✓
python scripts/check_perfil.py                 → ✓
```

Sondas de sensibilidad y micro-probes vivieron en `/tmp`; árbol de trabajo intacto
(HEAD exacto, nada staged, review RED y adjudicaciones previas sin modificar).

---

## 15. CLOSURE TABLE

| finding | estado | evidencia código | probe/test |
|---|---|---|---|
| **F1** | **CLOSED** | `coordinador.py::_batch_completo` (`:2821`) + guard (`:1295`) | P1–P6 (0 writes), no-false-reject, B3-reject, append-only, `test_f1_*` |
| **F2** | **CLOSED** | `validador_u.py:503/508/513` | cross-batch tool/args, ordinal swap, `test_f2_*` |
| **F3** | **CLOSED** | kernel H17 `:4861` = `PRODUCIENDO`; NK3-ter/K-A.1 intactos | `test_f3_*` |
| **F4** | **CLOSED** | 0 stale; PLAN 425/928 + docstrings | `test_f4_sin_singular_stale_en_kernel_y_plan` |
| **F5** | **CLOSED** | `validador_u.py:474-480` (helper existente) | B1/B2 recompute, mutaciones, `test_f5_*` |
| **F6** | **CLOSED** | `unidad.py:859` = 2; `validador_u.py:553` | v2 accept; v1/v3/v99 INVALID; legacy fail-closed; `test_f6_*` |

---

## 16. VEREDICTO FINAL

```
R1-05 F-08 MICRO-CLOSURE FINAL APROBADA

F1 CLOSED — PREVIOUS-BATCH COMPLETENESS APROBADA
F2 CLOSED — PLAN ↔ INVOCATION VALIDATION APROBADA
F3 CLOSED — STATE MACHINE COHERENTE
F4 CLOSED — 0 STALE SINGULAR CONTRACT
F5 CLOSED — batch_id RECOMPUTATION APROBADA
F6 CLOSED — SCHEMA VERSION v2 APROBADA

tool_batches ÚNICA AUTORIDAD
0..N BATCHES DURABLES
APPEND-ONLY APROBADO
IDENTIDAD NK4.7-ter PRESERVADA
ORDINAL LOCAL POR BATCH
effect_seq GLOBAL
RECOVERY MULTI-BATCH APROBADO
KNOWN BATCH NO REINVOCA LLM
MISSING RESPONSE NO SE FABRICA
ASSISTANT FINAL OBLIGATORIO
NO NESTED UNITS
R1-06 BOUNDARY INTACTO

0 Critical
0 Moderate
2 Minor (hardening; no bloquean)

F-08 CLOSED
W9 SIGUE OPEN
LISTO PARA CONTINUAR CORRECCIÓN W9
```

## 17. PARA

No se corrige ningún finding. No se commitea. No se continúa W9/W10/W11. Este documento
es el único artefacto creado por esta review.
