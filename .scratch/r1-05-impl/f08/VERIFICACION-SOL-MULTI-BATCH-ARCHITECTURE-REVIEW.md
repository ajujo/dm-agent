# R1-05 F-08 — VERIFICACIÓN SOL / MULTI-BATCH DURABLE ARCHITECTURE REVIEW

> Rol: reviewer adversarial arquitectónico. **Read-only.** Sin editar producto ni tests,
> sin corregir findings, sin commit, sin W10, sin continuar W9.
> Modelo: GPT-5.6 Sol, thinking high, contexto fresco.
> HEAD revisado: `9c68eee909dadd4765f325e657ff3f1604eadb29`.
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md`; PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`; adjudicación
> `.scratch/r1-05-impl/f08/ADJUDICACION-ARQUITECTURA-MULTI-BATCH.md`; evidencia
> `.scratch/r1-05-impl/f08/VERIFICACION-F08-MULTI-BATCH.md`; blocker
> `.scratch/r1-05-impl/w9/VERIFICACION-SOL-MAIN-LOOP-ROUTING-REVIEW-W9.md` (F-08).

---

## 1. RAW VERDICT

**ROJO — NO APROBADO.**

La dirección arquitectónica de F-08 (una `U NORMAL` = todo el turno; `0..N` batches;
`tool_batches` única autoridad; ordinal local; `effect_seq` global; NK4.7-ter intacta) es
**correcta** y la reparación es real, no cosmética: la suite sube a **2962 passed**, el
QA focal multi-batch pasa, el round-trip canónico es lossless y la sensibilidad S3/S4/S5
se reproduce de forma independiente.

Pero quedan **3 Moderate** (uno de ellos explícitamente el «HARD FOCUS» residual):

- **F1 (Moderate)** — `publicar_tool_batch` sólo exige que los batches previos estén
  **planificados**, no `APPLIED`; la API durable acepta un estado que el flujo normativo
  no produce y que ninguna cláusula del kernel autoriza.
- **F2 (Moderate)** — `validar_U` (f-quater) **no** verifica la consistencia de contenido
  plan ↔ invocación (`ordinal`, `tool`, `args`): un payload corrupto pasa.
- **F3 (Moderate)** — la fila **H17** del kernel (introducida por F-08) fija
  `fase EN_ESPERA_DE_TOOL` para el estado «batch #1 completo, esperando la respuesta
  LLM #2», contradiciendo NK3-ter y K-A.1 fila 7 (`PRODUCIENDO`).

**0 Critical. 3 Moderate. 3 Minor.** La W9 permanece OPEN (D-W9-01..04, F-06, F-07,
F-12 no se reabren aquí).

---

## 2. HEAD / STATUS

```
git rev-parse HEAD            → 9c68eee909dadd4765f325e657ff3f1604eadb29   ✓ (exacto)
git diff --cached --stat      → (vacío)                                     ✓ nada staged
git diff --check              → (limpio)
git diff --stat               → 14 archivos, +413 −134
git status --short            → 14 M + untracked (scratch/recon, W9, f08)
```

- HEAD **no** avanzó. Nada staged.
- No hay archivos W10/W11/bootstrap/bitácora tocados.
- Sin paths de producto inesperados.

---

## 3. SCOPE INVENTORY (clasificación A–E, sin atribuir W9 a F-08)

| clase | paths | evidencia |
|---|---|---|
| **A. W9 preexistente (no F-08)** | `src/dm_agent/nucleo/bucle.py` (+77); `src/dm_agent/nucleo/turno_durable.py` (untracked, W9); `coordinador.py::cerrar_ejecucion` (W9, `F-11`); `tests/test_auditoria_writers_directos.py`; `tests/test_capacidad_internal.py`; `tests/test_bucle_*` (untracked) | El review W9 y la adjudicación W9 ya nombran `bucle.py`, `turno_durable.py` y `cerrar_ejecucion` **antes** de F-08 (W9 review: `coordinador.py +21`; `cerrar_ejecucion` = F-11). |
| **B. F-08 producto** | `esquemas/unidad.py`; `estado/coordinador.py` (parte multi-batch); `estado/planificacion.py` (wording); `estado/validador_u.py`; `nucleo/turno_durable.py` (parte multi-batch: `_bucle_llm`, `tool_batches`, retirada del rechazo del 2.º batch) | diff semántico §4. |
| **C. kernel/PLAN F-08** | `doc/specs/2026-09-22-r1-05-kernel-normativo.md`; `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` | diff §4. |
| **D. tests F-08** | `tests/test_tool_multi_batch.py` (nuevo, 8); adaptaciones mecánicas `test_tool_planning.py`, `test_tool_plan_recovery.py`, `test_tool_plan_crash.py`, `test_mutabilidad_efectos_reales.py`, `test_turno_pendiente_schema.py` (+2); `test_planificadores_reales.py`, `test_bucle_*` (W9) | `git diff` de tests. |
| **E. evidence** | `.scratch/r1-05-impl/f08/*` | solo lectura. |

**No** se atribuye a F-08: `bucle.py`, el resto de `turno_durable.py`, `cerrar_ejecucion`,
`test_auditoria_writers_directos.py`, `test_capacidad_internal.py`.

---

## 4. DIFF NORMATIVO (todas las líneas semánticas)

### 4.1 Kernel

| línea | cambio | clasificación |
|---|---|---|
| NK1.4 tabla (342) | `tool_batch: LLMToolBatch\|None` → `tool_batches: list[LLMToolBatch]`, append-only, `[]` ⇔ sin tool_calls; «NO existe un campo singular `tool_batch`» | **NECESARIA PARA F-08** |
| NK4.7-bis (1598-1605) | `U.tool_batch` → `U.tool_batches`; `NORMAL` abarca el turno, `0..N` batches, orden = posición, sin contador de batch | **NECESARIA** |
| NK4.7-bis flujo (1639-1645) | «RESPUESTA #r» publica **un** batch apendido; `batch_id` distingue cada respuesta; retry reusa `batch_id` | **NECESARIA** |
| NK4.7-bis regla 6 (1678) | `tool_batch` → `tool_batches` | **ACLARACIÓN NO SEMÁNTICA** (rename) |
| NK12.2 f-quater (4170-4186) | plural; `batch_id` único; ordinal local contiguo por batch; `invocation_id` recomputado desde `batch_id`; plan a **algún** batch; planes contiguos **por batch**; `effect_seq` global; sin plan huérfano | **NECESARIA** |
| A59 (4681) | plural + multi-round + H17 | **NECESARIA** |
| H5/H6 (4851-4852) | `tool_batches[0]`; H6 aclara «en UNA respuesta» | **ACLARACIÓN NO SEMÁNTICA** |
| H17 (4853) | fila nueva multi-round | **NECESARIA, pero incoherente (F3)** |

No se tocó: commit, clean-abort, binding, writer ownership, startup, bitácora, R1-06,
mecánicas. **Sin scope creep** en el kernel salvo H17 (F3).

### 4.2 PLAN

| línea | cambio | clasificación |
|---|---|---|
| ~1133-1143 | nota F-08 (una `U NORMAL`, `0..N`, `tool_batches` append-only, NK4.7-ter intacta, recovery conocido no re-LLM, respuesta futura = nueva inferencia) | **NECESARIA** |
| 425 (`test_tool_batch_schema.py` … `tool_batch válido en NORMAL`) | **no actualizada**: sigue en singular | **OMISIÓN (F4, Minor)** |
| 928 (`resolución de tool_batch/tool_plans en recovery`) | **no actualizada**: sigue en singular | **OMISIÓN (F4, Minor)** |

No se movió el orden de waves; no se declaró W10+.

### 4.3 Producto

| archivo | cambio | clasificación |
|---|---|---|
| `unidad.py` | `tool_batch` → `tool_batches: list[...] = Field(default_factory=list)`; docstrings | F-08 |
| `validador_u.py` | `_validar_tool_plans` reescrito a plural (F-08) | F-08; **incompleto → F2** |
| `coordinador.py` | `publicar_tool_batch` append+retry+guard; `publicar_invocacion_planificada` resuelve batch por `invocation_id` y contigüidad local; `reanudar_invocaciones` itera batches | F-08 |
| `planificacion.py` | docstring + mensaje de error | **ACLARACIÓN NO SEMÁNTICA** |
| `turno_durable.py` | bucle multi-batch (W9 + F-08) | F-08 (multi-batch) + W9 |

---

## 5. CONTRADICCIÓN ORIGINAL — CIERRE

**Confirmada independientemente.** Antes de F-08:

- NK1.4/NK12.2 f-quater: **un** `LLMToolBatch` (`tool_batch` singular, inmutable).
- NK3-ter (1376): `NORMAL: PREPARANDO → PRODUCIENDO → [EN_ESPERA_DE_TOOL → (TOOL_PLAN)
  → PRODUCIENDO]* → COMPLETA` (ciclo repetible).
- NK8.4 (2539): «fase `PRODUCIENDO ↔ EN_ESPERA_DE_TOOL`».

El esquema admitía un batch; la máquina de estados describía varios rounds. Y las
opciones A (una `U` por round) y C (regla explícita) se descartan (NK1.10 `turno+1`,
NK12.2 e-ter `COMPLETA` sin `S.assistant`, NK3 sin unidades anidadas). La opción B es la
única representable. F-08 la implementa.

**Pregunta expresa — ¿una `U NORMAL` puede ahora representar todo flujo legal de NK3-ter
hasta `S.assistant`?**

**SÍ.** `tool_batches` lista append-only + `tool_plans` global + ordinal local por batch +
`effect_seq` global representan `[B1]`, `[B1,B2]`, … hasta `S.assistant` dentro de la
misma `U`/tx, sin abrir una segunda unidad. La contradicción esquema↔máquina-de-estados
queda cerrada.

---

## 6. UNA SOLA AUTORIDAD

`rg -n '\btool_batch\b' src tests doc scripts` (líneas semánticas de producto):

- `esquemas/unidad.py:879` — comentario «**No** existe un campo singular `tool_batch`»
  (intencional).
- `test_tool_planning.py:146,297,321` — docstrings **stale** (F4).
- `test_tool_batch_schema.py:4` — docstring **stale** (F4).
- `doc/plans/…:425,928` — **stale** (F4).
- `test_tool_multi_batch.py:4` — describe el *antes* (intencional).

**Producto canónico: sólo `tool_batches`.** No hay `@property tool_batch`, ni campo
derivado mutable, ni doble representación. La única autoridad es la lista. **CONFORME.**

---

## 7. SCHEMA

`TurnoPendiente.tool_batches: list[LLMToolBatch] = Field(default_factory=list)`:

- lista durable canónica, default `[]` (coherente con NK1.4: `[]` ⇔ sin tool_calls);
- `default_factory` (no mutable default compartido);
- `extra="forbid"` en todos los modelos;
- serialización canónica `serializar_turno_pendiente` (pop selectivo de las 3 claves de
  preparación; no `exclude_none` recursivo);
- **round-trip lossless** (probado: 2 batches, planes, `effect_seq` globales →
  `equal == True`, orden preservado);
- orden = posición en la lista; sin contador durable.

**CONFORME.**

---

## 8. CARDINALIDAD

Probado empíricamente: 0 → 1 → 2 → 3 batches con el coordinador real. **Sin límite
artificial.** Cada batch = una respuesta LLM con `tool_calls` (`construir_llm_tool_batch`
rechaza 0 llamadas; dos respuestas ⇒ dos `batch_id` distintos). Sin mezcla de
invocaciones de respuestas distintas en un batch: `LLMToolBatch._validar_ordinales` exige
ordinales contiguos desde 0 dentro del batch y `batch_id` se deriva de
`response_identity`. **CONFORME.**

---

## 9. APPEND-ONLY

Snapshots `[] → [B1] → [B1,B2] → [B1,B2,B3]`:

- **prefix preservation**: `u2.tool_batches[0]` byte/semánticamente idéntico a
  `u1.tool_batches[0]` (probado `model_dump_json` congelado);
- `publicar_tool_batch` **sólo** `append` (`nuevo.tool_batches.append(...)`), nunca
  reorder/replace/delete;
- cada batch `model_copy(deep=True)` al apendar (no alias mutable);
- retry idéntico devuelve `actual` **sin escritura**;
- mismo `batch_id` + contenido distinto ⇒ `ErrorPlanificacionUnidad` fail-closed.

**CONFORME.**

---

## 10. BATCH IDENTITY

`batch_id = uuid5(NAMESPACE_R1_05, f"{campaña_id}:{turno_tx_id}:batch:{response_identity}")`
(NK4.7-ter) **preservada** en `nucleo/identidad.py::batch_id`, sin `uuid4`/reloj/`hash()`.
`publicar_tool_batch` recomputa `esperado_batch` y exige igualdad (fail-closed). Retry
idempotente. `validar_U` **no** recomputa `batch_id` desde `response_identity` (F5,
Minor; el productor sí). **CONFORME con reserva F5.**

---

## 11. INVOCATION IDENTITY

`invocation_id = uuid5(NAMESPACE_R1_05, f"{turno_tx_id}:{batch_id}:{ordinal}")`
(NK4.7-ter) **preservada**, ordinal **local** al batch. `publicar_tool_batch` la
recomputa; `validar_U` la recomputa. **CONFORME.**

---

## 12. ORDINAL LOCAL

`tool_batches[0].invocaciones[0].ordinal == tool_batches[1].invocaciones[0].ordinal == 0`
válido; `invocation_id` distintos porque `batch_id` desambigua. No se exige ordinal
global `2,3`. `validar_U` comprueba contigüidad por batch. **CONFORME.**

---

## 13. effect_seq GLOBAL

`effect_seq` es global a `U` (`effects_enrolled` compartido; operaciones +
suboperaciones). Probado `[0..5]` con dos batches (`test_dos_batches…`) y `{0,1,2}` en
recovery cruzado. **Nunca reiniciado por batch.** El plan resuelve por `effect_seq`
global. **CONFORME.**

---

## 14. TOOL PLANS

Única lista global `U.tool_plans` **append-only**; no hay segunda lista por batch. El
plan no porta un campo `batch_id`, pero la pertenencia es derivable por `invocation_id`
(función de `(turno_tx_id, batch_id, ordinal)`), y `validar_U` construye el mapa
`invocation_id → batch_id`. **No hace falta segunda lista.** **CONFORME** (con la reserva
de contenido de F2).

---

## 15. PLAN OWNERSHIP

`validar_U._validar_tool_plans` comprueba:

- `batch_id` único entre batches;
- `invocation_id` recomputable y **único entre batches**;
- cada plan resuelve a una invocación de **algún** batch (sin huérfano);
- ordinales de plan contiguos desde 0 **por batch**;
- sin `invocation_id` de plan duplicado.

**NO comprueba** (F2, Moderate): `plan.ordinal == invocation.ordinal`;
`plan.tool == invocation.tool_name`; `plan.args_canonicos == invocation.args_canonicos`.
El **productor** sí lo exige (`publicar_invocacion_planificada`,
`_construir_tool_invocation_plan`), pero `validar_U` —la puerta de corrupción— no.
**INCONFORME.**

---

## 16. PLAN ORDER

Regla del kernel actualizado: `publicar_tool_batch` **no** apenda un batch nuevo si algún
batch previo tiene invocaciones sin plan. Por tanto, «plan de B2 antes de terminar los
planes de B1» es imposible: B2 no existe hasta que B1 esté completamente planificado. En
`publicar_invocacion_planificada` la contigüidad se exige **dentro de su batch**. **Orden
determinista. CONFORME** (con la reserva de F1 sobre *planned* vs *APPLIED*).

---

## 17. validar_U f-quater (auditoría línea a línea)

`validador_u.py::_validar_tool_plans` (451-493):

1. `batch_ids` únicos → OK.
2. por batch/invocación: `invocation_id == uuid5(turno_tx_id, batch_id, ordinal)` → OK;
   detección de `invocation_id` repetido entre batches → OK.
3. por plan: duplicado de `invocation_id` → OK; resolución a batch vía `inv_a_batch`;
   huérfano → OK; acumula `plan.ordinal` por batch.
4. por batch: ordinales de plan == `range(len)` (contigüidad en orden de lista) → OK.

**No** comprueba: match de `ordinal`/`tool`/`args` plan↔invocación (F2); derivación de
`batch_id` (F5). **Incompleto.**

---

## 18. MATRIZ DE INVÁLIDOS (probes reales sobre `validar_U`)

| caso | resultado |
|---|---|
| `batch_id` duplicado | **rechazado** ✓ |
| `invocation_id` erróneo | **rechazado** ✓ |
| plan huérfano (`invocation_id` inexistente) | **rechazado** ✓ |
| ordinal de plan no contiguo | **rechazado** ✓ |
| hueco de ordinal en batch (rompe `invocation_id`) | **rechazado** ✓ |
| `tool_name` vacío en payload crudo | **rechazado** en deserialización ✓ |
| `turno_tx_id`/campaña erróneos | **rechazado** (binding `c`/f.3-bis/contexto) ✓ |
| **`plan.tool` ≠ `invocation.tool_name`** | **ACEPTADO ✗ (F2)** |
| **`plan.args` ≠ `invocation.args_canonicos`** | **ACEPTADO ✗ (F2)** |
| **`plan.ordinal`/`invocation_id` intercambiados (ordinales [0,1] contiguos)** | **ACEPTADO ✗ (F2)** |
| **`batch_id` arbitrario con `invocation_id` coherente** | **ACEPTADO ✗ (F5, Minor)** |

---

## 19. PUBLICAR BATCH #2

Probe real: publicar B1 → planificar B1 (sin aplicar) → publicar B2 ⇒ **ACEPTADO**,
`len(tool_batches) == 2`, B1 intacto. Con B1 aplicado → también. **La mecánica de
publicación de B2 funciona y no sobrescribe B1.** El problema es el *state* que permite
(F1).

---

## 20. RESIDUAL «PREVIOUS PLANNED VS APPLIED» (HARD FOCUS)

Implementer declara: `publicar_tool_batch` exige batches previos **PLANIFICADOS**, no
`APPLIED`. **Confirmado por código** (`coordinador.py:1290-1298`: `planes_inv` y
`pendientes`).

**Probe determinante (F1):** B1 durable; **todos** los planes de B1 publicados; **0
`ejecutar_invocacion`** (efectos B1 en `INTENT`); publicar B2 ⇒ **ACEPTADO**
(`nbatches=2`); `validar_U` sobre la `U` resultante ⇒ **`ok=True`**.

**Adjudicación contra kernel literal:**

- NK4.7-bis §Flujo: la respuesta `#r` publica **su** batch; no condiciona la publicación
  a que el batch previo haya aplicado sus efectos.
- NK12.2 f-quater (F-08): **no** exige `APPLIED` previo; sólo append-only, unicidad,
  ordinal local y planes por batch.
- NK3-ter/K-A.1: el flujo normativo produce B2 **sólo** después de que B1 haya producido
  sus `tool_result` (el bucle alimenta los resultados al LLM antes de pedir otra
  respuesta); K-A.1 fila 7/8 fijan las fases asociadas.

**No existe cláusula que autorice explícitamente «sólo planes previos».** La guarda
elegida es una decisión de implementación. El estado resultante:

- es **legal** para `validar_U` (f-quater no lo marca INVALID);
- es **recuperable** de forma determinista (`reanudar_invocaciones` completa B1 desde sus
  planes pre-sellados y luego B2);
- **no** commitea prematuramente (COMMIT exige `COMPLETA` + efectos `APPLIED`);
- pero **es inalcanzable por el flujo normativo** y permite una respuesta futura durable
  antes de que los resultados precedentes estén `APPLIED`. La seguridad depende de que
  cada plan pre-sella su resultado (NK4.7-bis regla 4), suposición **no declarada** en la
  guarda ni en el kernel.

Conforme al prompt §25 (`guard previous planned/APPLIED permite estado semánticamente
imposible` ⇒ Moderate mínimo, y no se acepta «el caller actual no lo hace» como única
defensa): **F1 = Moderate.**

---

## 21. RESIDUAL — STATE MACHINE

Adjudicado con NK3-ter (1376), NK4.7-bis, NK8.4 (2539) y recovery:

- NK3-ter: `EN_ESPERA_DE_TOOL ⇒ falta procesar el LLMToolBatch pendiente … y volver a
  PRODUCIENDO`. Con B1 **completo** no hay batch pendiente ⇒ la fase debe ser
  `PRODUCIENDO` (trabajo siguiente: «falta el bucle del modelo / `S.assistant`»).
- K-A.1 fila 7: «NORMAL en **PRODUCIENDO** (bucle del modelo) … efectos del bucle
  inscritos, sin `S.assistant` ⇒ `CLASE_A`».
- K-A.1 fila 8: «NORMAL en **EN_ESPERA_DE_TOOL** … **el efecto del ToolCall pendiente**».

Por tanto, el estado «B1 completo, sin B2, sin `S.assistant`» es un `PRODUCIENDO`, no un
`EN_ESPERA_DE_TOOL`. Esto produce la incoherencia de H17 (F3).

---

## 22. RECOVERY MULTI-BATCH

Probe: B1 completo; B2 durable con sólo su 1.ª invocación planificada; `reanudar_invocaciones`:

- B1 byte/forma **congelados** (`frozen == True`, prefijo intacto);
- materializa el `S.tool_result` de B2 desde el plan y ejecuta;
- `n tool_call == 2`, `n tool_result == 2`, todos `APPLIED`, `nbatches == 2`;
- **idempotente** (segundo recovery no duplica bytes);
- **cero LLM** (sin `RegistroPlanificadores`).

**CONFORME.**

---

## 23. RECOVERY ORDER

`reanudar_invocaciones`:

1. re-adjudica **todos** los efectos en orden `effect_seq` (global) vía `recover_effect`;
2. materializa `tool_result` pendiente iterando `tool_batches` **en orden** y `tool_plans`;
3. continúa invocaciones sin plan iterando batches en orden y `ordinal` local.

Orden **determinista** (lista de batches + `effect_seq` global). Un batch previo
incompleto no puede coexistir con un B2 durable (lo impide el guard), así que el orden no
es ambiguo. **CONFORME.**

---

## 24. NO RE-LLM PARA BATCH CONOCIDO

`reanudar_invocaciones` no recibe cliente LLM; usa el `RegistroPlanificadores` puro
(opcional) o la receta del plan. `_recuperar_pendiente` no pide LLM. Instrumentación: no
hay llamada a `cliente.chat` en las rutas de recovery de `coordinador.py` /
`turno_durable.py`. **CONFORME.**

---

## 25. NUEVA RESPONSE NO EXISTENTE

Probe: B1 completo, sin B2; `reanudar_invocaciones` ⇒ **0 bytes nuevos**, `nbatches == 1`.
`turno_durable._recuperar_pendiente` falla cerrado si la fase no es `COMPLETA` (no
fabrica B2). El docstring/kernel H17 lo declaran: «el avance exige una **nueva
inferencia**». **No se inventa, no se copia B1, no se deriva response. CONFORME.**

---

## 26. ASSISTANT FINAL

Probe: `fase COMPLETA` con B1 aplicado **sin** `S.assistant` ⇒ `validar_U ok=False` con
`"NORMAL COMPLETA sin el efecto de cierre 'assistant' inscrito"` (e-ter). Un batch
completo ≠ unidad completa. `B1+B2` completos sin assistant → igual. **CONFORME.**

---

## 27. STATE MACHINE COMPATIBILITY

Trazado: `PREPARANDO → PRODUCIENDO → [EN_ESPERA_DE_TOOL → (TOOL_PLAN) → PRODUCIENDO]* →
COMPLETA`. La pluralidad de batches encaja **sin fase nueva**: cada respuesta con
`tool_calls` entra en `EN_ESPERA_DE_TOOL`; al agotar sus invocaciones vuelve a
`PRODUCIENDO`; el cierre publica `COMPLETA` con `S.assistant`. **No se inventa fase.**
(La implementación de las transiciones es F-12, fuera de alcance; H17 las describe mal:
F3.)

---

## 28. NO NESTED UNITS

`_bucle_llm` itera dentro de **la misma** `U`/`turno_tx_id`; no hay segundo `begin_unidad`
por round; no se abre `TOOL` interna por cada tool call. `TOOL` queda para `/tool` directo.
**CONFORME.**

---

## 29. TURN VS TX

`ejecutar_normal` hace **un** `begin_unidad` y **un** `commit_unidad`
(`turno := turno_base + 1`). Ni por batch, ni por response, ni por invocation.
**CONFORME.**

---

## 30. SERIALIZATION ROUNDTRIP

Probe: `U` con 2 batches, 2 planes, `effect_seq` globales → `serializar_turno_pendiente`
→ JSON → `TurnoPendiente.model_validate_json` ⇒ **igualdad exacta**, orden de batch
preservado, `tool_batches` presente y `tool_batch` ausente. La igualdad canónica que usa
`_cargar_actual_exigiendo` (`serializar_turno_pendiente`) también es estable.
**CONFORME.**

---

## 31. SCHEMA VERSION

Política general (AGENTS.md §7/§10): un cambio estructural incompatible incrementa
`version_schema` y exige migración. F-08 renombra `tool_batch` → `tool_batches`
(incompatible) **sin** bump (sigue `1`).

- El kernel fija `TurnoPendiente.version_schema == 1` como gate (`≠ 1 ⇒
  RECOVERY_REQUIRED`, NK1.4) y **no** define una política de bump intra-R1-05.
- El formato previo (`tool_batch: null/objeto`) y el nuevo (`tool_batches: []/lista`) son
  distinguibles por **presencia de campo**; `extra="forbid"` rechaza el antiguo.
- No hay storage real con `tool_batch` (`find storage` → vacío) y W9 (que escribiría el
  pending) no está commit/wired.

**Respuesta: NO es imprescindible un bump en el estado actual; SÍ es una omisión
adjudicable** (F6, Minor): si un `turno_pendiente.json` v1 con `tool_batch` pudiera
existir, se rechaza fail-closed pero sin clasificación de versión. R1-06 es el owner de
migraciones.

---

## 32. PRIOR PENDING COMPATIBILITY + LEGACY FIELD

Probe: tomar un pending real, renombrar `tool_batches` → `tool_batch`, releer.

- `TurnoPendiente` es `extra="forbid"` ⇒ `ValidationError: tool_batch Extra inputs are
  not permitted`.
- **No hay drop silencioso.** El batch durable antiguo **no** se pierde en silencio: se
  rechaza explícitamente (fail-closed).
- La política normativa («rechazo explícito / detección / conducta autorizada») se
  cumple por rechazo explícito.

**CONFORME** (con F6 Minor sobre el bump).

---

## 33. R1-06 BOUNDARY

No se exige migración productiva (R1-06 es owner). F-08 asegura el mínimo fail-closed:
`extra="forbid"` + `_cargar_actual_exigiendo` mapea el `ValidationError` a
`ErrorUnidadDesincronizada` (fail-closed, cero escrituras). **Boundary intacto.**
**CONFORME.**

---

## 34. KERNEL CONSISTENCY SEARCH

Expresiones singulares «por cada response» (correctas): NK1.4 (una respuesta ⇒ un batch),
NK4.7-bis (receta de UNA respuesta), H6 (`LLMToolBatch[T0,T1]` = una respuesta).

Expresiones singulares «por U» **stale**: **ninguna** en reglas del kernel.
Regla contradictoria: **H17** (F3) — fase `EN_ESPERA_DE_TOOL` para un estado completo, vs
NK3-ter (1376) y K-A.1 fila 7 (4731). Fuera de eso, el kernel es coherente con plural.

---

## 35. PLAN CONSISTENCY SEARCH

- §W1b (425): «`tool_batch` válido en `NORMAL`» — **stale** (F4).
- §W4 (928): «resolución de `tool_batch`/`tool_plans` en recovery» — **stale** (F4).
- Nota F-08 (~1133): correcta y autorizada; prohíbe el singular.
- W7/W9/rollback/DoD: sin instrucciones que reintroduzcan el singular salvo las dos
  anteriores.

F4 es un riesgo real de que una wave futura relea el PLAN y reimplemente el singular, pero
es documental. **Minor.**

---

## 36. W7 FREEZE

`estado/planificacion.py`: diff = docstring + mensaje de error (`U.tool_batch` →
`U.tool_batches`). No cambian: planner semantics, effect recipes, physical APPLY,
tool_call/result encoding, business logic. Sólo cardinalidad/traversal. **CONFORME.**

---

## 37. W8 FREEZE

`validacion_schema.py`, `binding_campana.py`, capability semantics, dispatch gate: **no
aparecen en `git status`**. F-08 no los toca. **CONFORME.**

---

## 38. W6/W5/W4 FREEZE

`commit.py`, productores W6, `ConfirmedEventAnchor`, classifier, CURRENT, clean-abort:
**no modificados** por F-08. `coordinador.py` recibe sólo la parte multi-batch (y
`cerrar_ejecucion`, que es W9). `planificacion.py` sólo wording. **CONFORME.**

---

## 39. TEST QUALITY

`tests/test_tool_multi_batch.py` (8 tests) usa el **coordinador real** sobre `tmp_path`:
`construir_llm_tool_batch`, `publicar_tool_batch`, `publicar_invocacion_planificada`,
`ejecutar_invocacion`, `reanudar_invocaciones`, `validar_U` real, y `w6.ruta_s` para los
bytes físicos. No hay modelos imposibles validados sólo por Pydantic salvo los tests de
schema de `test_turno_pendiente_schema.py` (esperados) y `test_tool_batch_schema.py`
(schema puro, correcto).

Cobertura: `0/1/2` batches, ordinal local, identidad, append-only, retry, huérfano,
recovery cruzado, `validar_U` multi-batch. **CONFORME.**

---

## 40. SENSITIVITY S1-S6 (+ S7)

Reproducción independiente en copia aislada `/tmp/sens` (árbol intacto):

| # | mutación | test objetivo | resultado |
|---|---|---|---|
| S3 (independiente, verificada) | `len(planes_del_batch)` → `len(base.tool_plans)` (ordinal global) | `test_dos_batches_append_only_y_effect_seq_global` | **RED** ✓ |
| S4 (independiente, verificada) | retry idempotente desactivado (`existente = None`) | `test_retry_batch_idempotente_no_reañade` | **RED** ✓ |
| S5 (independiente, verificada) | `append` → `= [batch]` (B2 sobrescribe B1) | `test_dos_batches_append_only_y_effect_seq_global` | **RED** ✓ |
| S1 | rechazar el 2.º batch | `test_dos_batches…` | RED (auditado por código) |
| S2 | permitir plan huérfano | `test_plan_huerfano_entre_batches_failclosed` | RED (auditado por código) |
| S6 | recovery sólo del primer batch | `test_recovery_cruzada_entre_batches_sin_llm` | RED (auditado por código) |

**S7 (residual, F1):** no existe test que ejercite «B1 planificado pero no `APPLIED` +
publicar B2». El guard actual se prueba sólo en su frontera débil
(`test_batch2_antes_de_planear_batch1_failclosed`, B1 **sin** plan). Endurecerlo a
`APPLIED` no rompe ningún test normativo existente: **el residual no está especificado ni
cubierto** ⇒ F1.

---

## 41. GATES

```
pytest -q                                   → 2962 passed in 150.33s  (baseline 2952, +10)
pytest focal F-08/W1b/W7 (8 archivos)       → 86 passed
ruff check src tests scripts                → All checks passed!
ruff format --check src tests scripts       → 272 files already formatted
mypy src/dm_agent                           → Success: no issues found in 86 source files
python scripts/check_linea_base.py          → ✓
python scripts/check_perfil.py              → ✓
```

`pytest --co` no deja mutaciones; las sondas S vivieron en `/tmp/sens` (árbol intacto).
Suite verde **no** exonera los Moderate (raw verdict por encima de la suite).

---

## 42. CRITICAL

**Ninguno.** No se halló: multi-batch que pierda/reescriba batch anterior; colisión de
identidad; retry que duplique durable; plan aplicado al batch equivocado; recovery que
ejecute el efecto de otro batch; pérdida silenciosa de pending durable; corrupción de
state que commitee.

---

## 43. MODERATE (findings)

### F1 — Guard «planned, not APPLIED» permite estado no normativo

- **Cláusula:** NK4.7-bis §Flujo + NK12.2 f-quater (no autorizan publicar B2 con B1 sin
  `APPLIED`); NK3-ter/K-A.1 (fase/orden).
- **Path/línea:** `src/dm_agent/estado/coordinador.py:1290-1298` (`planes_inv`,
  `pendientes`, guard); `:1302` (`append`).
- **Reproducción:** publicar B1; `publicar_invocacion_planificada` de todas sus
  invocaciones **sin** `ejecutar_invocacion` (efectos `INTENT`); `publicar_tool_batch(B2)`
  ⇒ aceptado (`len==2`); `validar_U` ⇒ `ok=True`. (Probe `/tmp/f08_probe.py` caso A.)
- **Consecuencia:** estado durable **inalcanzable por el flujo normativo** (response
  futura antes de resultados precedentes `APPLIED`); la seguridad depende de que el plan
  pre-sella el resultado (suposición no declarada). Habilita «response futura antes de
  resultados precedentes» sin cláusula de autoridad.
- **Corrección mínima:** o bien el kernel declara explícitamente que basta «batch previo
  completamente planificado» (y por qué es seguro por el pre-sellado), o bien el guard
  exige que cada plan de los batches previos tenga su `tool_result_effect_seq` inscrito
  (`APPLIED`). Añadir el test S7 (B1 planned-not-APPLIED + B2 ⇒ fail-closed) para fijar
  la frontera.

### F2 — `validar_U` no verifica consistencia de contenido plan ↔ invocación

- **Cláusula:** NK12.2 f-quater (F-08) + NK4.7-bis regla 3/4 + prompt §17/§19/§20.
- **Path/línea:** `src/dm_agent/estado/validador_u.py:451-493`, ausencia de
  `plan.ordinal == invocation.ordinal`, `plan.tool == invocation.tool_name`,
  `plan.args_canonicos == invocation.args_canonicos`.
- **Reproducción:** partiendo de una `U` válida, `m.tool_plans[0].tool = "otra.tool"` ⇒
  `validar_U ok=True`; `m.tool_plans[0].args_canonicos = {"x":999}` ⇒ `ok=True`; con dos
  invocaciones, intercambiar los `invocation_id` de los planes (ordinales siguen `[0,1]`)
  ⇒ `ok=True`. (Probe `/tmp/f08_probe4.py`.)
- **Consecuencia:** un pending corrupto pasa la puerta de `validar_U`; el recovery
  persistiría el `S.tool_result` **pre-sellado en el plan** aunque el plan no corresponda
  a la `tool_name`/args de la invocación ⇒ resultado de una tool bajo la receta de otra.
  El productor sí lo impide, pero `validar_U` es la defensa ante corrupción.
- **Corrección mínima:** en `_validar_tool_plans`, resolver la invocación y comprobar
  `plan.ordinal == inv.ordinal and plan.tool == inv.tool_name and
  plan.args_canonicos == inv.args_canonicos`; test de matriz que lo fije.

### F3 — H17 contradice NK3-ter y K-A.1 fila 7 (kernel incoherente)

- **Cláusula:** NK3-ter (1376) `EN_ESPERA_DE_TOOL ⇒ procesar el `LLMToolBatch` pendiente …
  volver a `PRODUCIENDO``; K-A.1 fila 7 (4731) `NORMAL en PRODUCIENDO … sin S.assistant`;
  K-A.1 fila 8 (4732) `EN_ESPERA_DE_TOOL … el efecto del ToolCall pendiente`.
- **Path/línea:** `doc/specs/2026-09-22-r1-05-kernel-normativo.md:4853` (H17, fila nueva
  de F-08): «batch #1 completo … fase `EN_ESPERA_DE_TOOL`».
- **Reproducción:** lectura cruzada de 4853 vs 1376/4731/4732. Con B1 **completo** no hay
  `ToolCall` pendiente ⇒ no casa con fila 8; y por NK3-ter la fase es `PRODUCIENDO`.
- **Consecuencia:** una fila normativa obligatoria de recovery describe una fase que el
  propio kernel declara ilegal para ese estado; si el recovery deriva «qué falta» de la
  fase (N26), `EN_ESPERA_DE_TOOL` apunta a un batch inexistente y añade ambigüedad.
- **Corrección mínima:** H17 debe fijar `fase PRODUCIENDO` (o el estado real de la fase en
  el instante del crash), alineado con NK3-ter y K-A.1 fila 7.

---

## 44. MINOR

### F4 — Referencias singulares `tool_batch` stale (PLAN + docstrings de test)

- **Cláusula:** prompt §39/§40 (ninguna instrucción stale puede reintroducir el singular);
  nota F-08 del PLAN.
- **Path/línea:** `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md:425,928`;
  `tests/test_tool_batch_schema.py:4`; `tests/test_tool_planning.py:146,297,321`.
- **Consecuencia:** un implementador futuro que lea §W1b/§W4 puede reimplementar el
  singular; documentación incoherente con la única autoridad.
- **Corrección mínima:** sustituir por `tool_batches` (o marcar como histórico).

### F5 — `validar_U` no recomputa `batch_id` desde `response_identity` (NK4.7-ter)

- **Cláusula:** NK4.7-ter (`batch_id = uuid5(campaña, turno_tx, batch:response_identity)`);
  NK12.2 f-quater sólo exige `invocation_id` recomputable desde `batch_id`.
- **Path/línea:** `src/dm_agent/estado/validador_u.py:455-463`.
- **Reproducción:** `batch_id = "deadbeef"` con `invocation_id` coherente ⇒
  `validar_U ok=True`. (Probe `/tmp/f08_probe3.py`.)
- **Consecuencia:** defensa en profundidad ausente ante corrupción; el productor sí
  recomputa (`coordinador.py:1273-1276`). Riesgo de duplicado si un retry construye el
  `batch_id` correcto sobre una `U` corrupta.
- **Corrección mínima:** recomputar `batch_id` desde `response_identity` en `validar_U`
  (o dejar constancia de que la derivación es responsabilidad exclusiva del productor).

### F6 — `version_schema` sin bump ante rename incompatible

- **Cláusula:** AGENTS.md §7/§10; kernel NK1.4 (gate de versión).
- **Path/línea:** `src/dm_agent/esquemas/unidad.py:881` (`version_schema: int = 1`).
- **Reproducción:** se conserva `1` pese al rename; un pending legado se rechaza por
  `extra="forbid"`, no por versión.
- **Consecuencia:** la versión no identifica de forma unívoca la forma; el rechazo es
  fail-closed y no silencioso, pero no hay detección por versión ni migración (R1-06).
- **Corrección mínima:** adjudicar explícitamente que no procede bump por no existir
  storage v1 con `tool_batch`, o bump+detect si R1-06 lo exige.

---

## 45. VEREDICTO FINAL

```
R1-05 F-08 MULTI-BATCH ARCHITECTURE REVIEW
ROJO — NO APROBADO

0 Critical
3 Moderate   (F1 planned-vs-APPLIED; F2 validar_U content; F3 H17 phase)
3 Minor      (F4 stale singular; F5 batch_id derivation; F6 version bump)

tool_batches ÚNICA AUTORIDAD ................ SÍ
0..N BATCHES DURABLES ....................... SÍ
APPEND-ONLY REAL ............................ SÍ
batch_id NK4.7-ter PRESERVADO ............... SÍ
invocation_id NK4.7-ter PRESERVADO .......... SÍ
ORDINAL LOCAL POR BATCH ..................... SÍ
effect_seq GLOBAL POR U ..................... SÍ
PLAN OWNERSHIP .............................. PARCIAL (contenido no verificado: F2)
validar_U MULTI-BATCH ....................... PARCIAL (F2/F5)
RECOVERY MULTI-BATCH DETERMINISTA ........... SÍ
KNOWN BATCH NO REINVOCA LLM ................. SÍ
MISSING FUTURE RESPONSE NO SE FABRICA ....... SÍ
ASSISTANT FINAL OBLIGATORIO ................. SÍ
STATE MACHINE COMPATIBLE .................... SÍ (H17 incoherente: F3)
NO NESTED UNITS ............................. SÍ
KERNEL COHERENTE ............................ NO (F3)
PLAN COHERENTE .............................. NO (F4)
R1-06 BOUNDARY INTACTO ...................... SÍ
RESIDUAL PLANNED-VS-APPLIED ................. MODERATE (F1)

LA CONTRADICCIÓN F-08 (esquema singular ↔ ciclo NK3-ter) QUEDA CERRADA POR LA DIRECCIÓN.
LA REPARACIÓN NO ES APROBABLE COMO ESTÁ.
W9 SIGUE OPEN.
```

## 46. PARA

No se corrige ningún finding. No se commitea. No se continúa W9 ni W10. Este documento es
el único artefacto creado por esta review.
