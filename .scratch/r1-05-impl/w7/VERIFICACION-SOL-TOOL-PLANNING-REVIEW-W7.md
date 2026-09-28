# VERIFICACIÓN SOL — W7 TOOL-BATCH / INVOCATION-PLAN / IDENTITY / CRASH REVIEW

> Reviewer: GPT-5.6 Sol · thinking high · contexto fresco · sin fallback.
> HEAD: `31147b60824cdfb9f8afd1f77b4a4903d26531df` (W7 **sin commit**).
> Baseline W6: 2773 passed. Reportado W7: 2812 passed. W7 focal: 39 passed.
> Autoridad: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (kernel) +
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W7 (PLAN).
> SPEC histórica NO normativa. W1-W6 congelados.
> **Modo: read-only. 0 ediciones de producto. 0 commits.**

---

## 1. Raw verdict

**ROJO.** La W7 no se aprueba. Existe **1 finding CRITICAL/BLOCKER** de duplicación
física de efectos en reintento de la API de ejecución de planes (`ejecutar_invocacion`),
**1 finding MODERATE** de alcance (extracción PLAN≠APPLY de tools reales + auditoría
de writers reales ausentes) y **1 finding MODERATE** de completitud de recovery
(`reanudar_invocaciones` no reanuda invocaciones no planificadas del batch).
El resto de los criterios de aprobación se cumplen y todos los gates están verdes.

Aprobación exigida: 0 Critical + 0 Moderate ⇒ **NO APROBADO**.

---

## 2. Normative map (código real)

```
respuesta LLM (fuera de W7; llm/cliente.ToolCall)
  → planificacion.construir_llm_tool_batch()            # puro, uuid5 NK4.7-ter
  → CoordinadorUnidad.publicar_tool_batch()             # U.tool_batch durable (1 escritura)
  → planificacion.RegistroPlanificadores.planificar()   # seam puro (sin planners reales)
  → ContextoUnidad.publicar_invocacion_planificada()    # 1 escritura atómica:
        · S.tool_call INTENT            (efecto op)
        · 0..1 dominio N INTENT          (subop; APPEND_BACKED)
        · ToolInvocationPlan append      (con receta de S.tool_result, after_state=None)
  → CoordinadorUnidad.ejecutar_invocacion()             # materializa INTENT → APPLIED
        · _producir_por_seq(tool_call)
        · _producir_por_seq(dominio N)
        · ContextoUnidad.inscribir_tool_result() → _producir_por_seq(result)
  → CoordinadorUnidad.reanudar_invocaciones()           # recovery: recover_effect + result desde plan
```

| objeto | identidad | parent | mutable | append-only | durable | lifecycle | crash state | retry |
|---|---|---|---|---|---|---|---|---|
| `LLMToolBatch` | `batch_id=uuid5(NS, c:tx:batch:rid)` | `U` | — | inmutable | `U.tool_batch` | publicado 1 vez | ausente / presente | mismo contenido idem; distinto fail-closed |
| `Invocacion` | `invocation_id=uuid5(NS, tx:batch:ordinal)` | `batch_id` | — | inmutable | dentro de batch | — | — | identidad por ordinal |
| `ToolInvocationPlan` | `invocation_id` | batch + ordinal | `estado` de sus efectos | lista append-only | `U.tool_plans` | publicado → efectos → result | plan durable / efectos INTENT | mismo id+contenido idem; distinto fail-closed |
| `S.tool_call` | `op_id=tool_call:{invocation_id}` | plan (args_normalizados) | `estado` | efecto | `U.operaciones` | INTENT→APPLIED | INTENT sin efecto / APPLIED | `recover_effect` replay |
| dominio `N` | `subop_id=tx:seq` | plan (`efectos_previstos`) | `estado` | efecto | `U.suboperaciones` | INTENT→APPLIED | INTENT sin efecto / APPLIED | `recover_effect` replay |
| `S.tool_result` | `op_id=tool_result:{invocation_id}` | receta del plan | `estado` | efecto | INTENT en `U` tras tool_call APPLIED | receta→INTENT→APPLIED | ausente / INTENT / APPLIED | inscribe desde plan + `recover_effect` |

---

## 3. Batch identity — **CONFORME**

- `construir_llm_tool_batch` (planificacion.py:139-173): `batch_id(campaña_id, turno_tx_id,
  response_identity)` y `invocation_id(turno_tx_id, bid, ordinal)` (NK4.7-ter, namespace
  literal `NAMESPACE_R1_05`). Sin `uuid4`, `hash()`, reloj, cwd ni orden de `dict`.
- `publicar_tool_batch` (coordinador.py:1233) recomputa ambos contra `actual.campaña_id`/
  `actual.turno_tx_id` y fail-closed si divergen. Orden y ordinal derivan del `enumerate`,
  no del contenido. Mismo input normativo ⇒ misma identidad; cambio de `response_identity`
  o de `turno_tx_id` cambia el `batch_id`.
- Probe P2: invertir `A,B,C` produce el mismo `invocation_id` por ordinal (correcto: la
  identidad es por ordinal, no por tool) y `model_dump` distinto (el contenido load-bearing
  sí difiere). **CONFORME.**

---

## 4. Invocation identity — **CONFORME**

- `invocation_id` es función pura de `(turno_tx_id, batch_id, ordinal)`; `model_tool_call_id`
  se conserva como información adicional (no identidad). `validar_U` f-quater lo recomprueba.
- Retry misma invocación ⇒ misma identidad (probe P1/P6). Same identity + tool/args distintos
  ⇒ fail-closed (probe P5). **CONFORME.**
- MINOR: `_mismo_plan_semantico` (coordinador.py:2710) no compara `model_tool_call_id`; un
  retry con distinto `model_tool_call_id` y mismos args se acepta idempotente (ver §30).

---

## 5. Order — **CONFORME**

`enumerate` preserva el orden emitido. Probe P2: `z,a,m` permanece `z,a,m`; `m,a,z` no es
equivalente. No se ordena por nombre/id/uuid/dict. **CONFORME.**

## 6. Cardinality — **CONFORME**

`N` llamadas ⇒ `N` invocaciones y `N` planes (probes P1/P4/P6). Duplicados de
`model_tool_call_id` conservan cardinalidad con `invocation_id` distintos (probe P3).
Sin dedupe por contenido. **CONFORME** (ver D-W7-02 para la capacidad de dominio).

## 7. Raw vs canonical args — **CONFORME**

`Invocacion.args_canonicos` (unión canónica, schema W1b) es lo único que viaja en el batch;
el kernel no define un campo raw en `Invocacion`. `S.tool_call` se sella desde
`args_canonicos`. No hay pérdida de representación exigida por kernel. El raw string del
proveedor vive en `llm/cliente.ToolCall` (capa C, fuera de W7). **CONFORME.**

## 8. Append-only — **CONFORME**

`U.tool_plans` append-only semántico sobre `U` republicado por replace atómico:
- mismo `invocation_id` + mismo contenido ⇒ idempotente (probe P1 ×3);
- mismo `invocation_id` + distinto contenido ⇒ fail-closed (probe P5);
- ordinales contiguos (publicar el 1 sin el 0 ⇒ fail-closed, test existente);
- `U.tool_batch` inmutable (mismo idem / distinto fail-closed).
Snapshots P0⊂P1⊂P2: el plan previo nunca se reescribe. **CONFORME.**
MINOR: la comparación de idempotencia no cubre el contenido de dominio (ver §30).

## 9. Retry — **CONFORME** para plan/batch; **BLOCKER** para ejecución

- Retry de `publicar_tool_batch`/`publicar_invocacion_planificada`: 1 batch, N planes,
  0 duplicados (probe P1).
- **Retry de `ejecutar_invocacion`: DUPLICA bytes físicos** (probe F-W7-01). No conforme.

## 10. Crash partial — **CONFORME** para la ventana de resultado

Probe P11: crash tras `S.tool_call APPLIED` + dominio `APPLIED`, antes del INTENT de
`S.tool_result` ⇒ `reanudar_invocaciones` persiste el resultado una sola vez, sin repetir
dominio, idempotente. Batch de 3 con solo el plan #0 durable ⇒ el batch conserva #1/#2
(probe §28); ver F-W7-03 sobre reanudar los no planificados.

## 11. CURRENT / bindings — **CONFORME**

`_publicar_unidad` exige `CURRENT` (stale ⇒ `ErrorUnidadDesincronizada`, 0 writes; probe P7).
Wrong `turno_tx_id` ⇒ fail-closed (probe P8). Cross-campaña aislado por ruta.
`publicar_invocacion_planificada` exige que la invocación pertenezca al batch durable y que
ordinal/tool/args casen. **CONFORME.**

## 12. effect_seq — **CONFORME**

W7 usa `U.effects_enrolled` como única autoridad (no crea numeración paralela). El plan
almacena `effect_seq_base`, `efectos_previstos` y `tool_result_effect_seq` como
anticipación, pero la inscripción real ocurre en `U` y `inscribir_tool_result` exige
`effects_enrolled == plan.tool_result_effect_seq` (fail-closed). No hay gaps fantasma ni
reserva de `effect_seq` de efectos que no se materialicen. **CONFORME.**

## 13. S.tool_call — **CONFORME**

`publicar_invocacion_planificada` inscribe `S.tool_call` como `INTENT` (primer append de la
invocación) usando el builder compartido con W6 (`_calcular_append`), que conserva el guard
de prefijo futuro (`offset_inicial > longitud física` ⇒ `ErrorPrepareIlegal`). La ejecución
lo materializa por `producir_efecto` (APPLIED). **CONFORME.** (El fallo de idempotencia de
la ejecución es F-W7-01, no del contrato del INTENT.)

## 14. S.tool_result — adjudicación D-W7-01 — **CONFORME**

Ver §23. El resultado queda como **receta** pre-sellada (bytes+prueba en el plan) y su
`INTENT` se inscribe tras el APPLIED del tool_call. Respuestas a las 5 preguntas de R:

1. ¿El kernel exige INTENT durante la planificación? El kernel pide «todos sus effects
   determinables» y «pre-sellados», no literalmente el `INTENT` físico simultáneo.
2. ¿Permite receta + materialización posterior? Sí, si el plan se publica antes y la
   recuperación lo persiste desde el plan; el freeze W7 (NO PREFIX FUTURE/NO VIRTUAL STREAM)
   obliga a diferir el `INTENT` del resultado para no preparar un segundo APPEND sobre `S`.
3. ¿La receta contiene todo lo load-bearing? Sí: bytes (`prueba.bytes_canonicos_hex`),
   `payload_destino`, `identidad=tool_result:{invocation_id}`, `effect_seq` anticipado,
   `tool_result_canonico` (ok/resultado/timestamp). `inscribir_tool_result` reconstruye el
   registro desde `tool_result_canonico` y **verifica** `efecto.prueba == plan.append_tool_result.prueba`;
   el `after_state` se sella al materializar contra el prefijo ya APPLIED.
4. ¿El retraso cambia identidad/effect_seq/bytes/binding? No: probe P11 + comparación
   `efecto.prueba == recipe.prueba`. El único campo que difiere es `after_state_esperado`
   (None en la receta), que se deriva determinísticamente del prefijo físico.
5. ¿Es recuperable determinísticamente el crash entre tool_call APPLIED y el INTENT del
   result? Sí (probe P11): `reanudar_invocaciones` lo inscribe y persiste una sola vez.

**D-W7-01 CONFORME.** Observación MINOR: la rule 4 dice «no los reconstruye»; W7 lo
reconstruye desde `tool_result_canonico` + verifica contra la receta. La autoridad de bytes
es la receta (la igualdad es fail-closed), así que el resultado es equivalente.

## 15. Recipe crash window

Cubierta por `test_tool_plan_recovery.py` y por el probe P11. Estado: tool_call APPLIED +
dominio APPLIED + result ausente ⇒ recovery persiste result exactamente una vez; `N` no
crece; `ejecutar_invocacion` no es necesario. **CONFORME.**

## 16. ejecutar_invocacion — **FINDING CRITICAL (F-W7-01)**

No llama a ninguna tool de negocio: materializa los efectos W6 ya pre-sellados (`S.tool_call`,
dominio N, `S.tool_result`). Ese boundary es correcto. **Pero no es idempotente**: para cada
efecto llama `producir_efecto` (que ejecuta el writer físico **antes** de re-adjudicar), en
lugar de `recover_effect`. Reinvocarlo duplica bytes físicos.

## 17. reanudar_invocaciones — **MODERATE (F-W7-03)**

Solo completa los planes ya publicados (re-adjudica efectos + persiste el resultado desde el
plan). **No** planifica/materializa las invocaciones del batch que aún no tienen plan. El
kernel NK4.7-bis dice que la recuperación «**reanuda la siguiente invocación del batch** sin
volver a llamar al LLM». Probe: batch de 3, solo plan #0 ⇒ `reanudar_invocaciones` termina
con `[0]`, no `[0,1,2]`.

## 18. RegistroPlanificadores — **CONFORME** (no invade W8b)

Registro interno `tool_name → Callable` de planificadores puros. No expone tools al LLM, no
define `PUBLIC`/`INTERNAL`, no gate de capacidad. Unknown ⇒ fail-closed. **CONFORME.**

## 19. PLAN≠APPLY — **CONFORME** en la capa pura; **FINDING MODERATE** en el alcance

`planificacion.py` no toca disco (auditoría AST `test_auditoria_writers_directos.py`), no
importa persistencia/memoria/estado, no usa `uuid4`/reloj. Probes P9/P14: publicar batch/plan
no cambia `S`/`N`; planificador determinista. La frontera pura está intacta.
**FINDING D-W7-03**: el PLAN §W7 asigna la extracción PLAN≠APPLY de `consecuencia.py`,
`exploracion.py`, `escena.py` y una auditoría AST de writers reales; no se hizo (ver §23/§30).

## 20. No tool execution — **CONFORME**

Probe P9: publicar `batch` + `plan` deja `S` y `N` byte-idénticos. `ejecutar_invocacion`
materializa efectos pre-sellados, no ejecuta la tool de negocio (no hay planner real
registrado ni llamada a `consecuencia/exploracion/escena`). F-W7-01 es duplicación en
reintento de materialización, no ejecución de la tool.

## 21. No future prefix / No virtual stream — **CONFORME**

Probe P10: tras publicar el plan #0, hay exactamente 1 INTENT APPEND sobre `S`; publicar el
plan #1 con el tool_call #0 sin APPLIED ⇒ `ErrorPrepareIlegal` (guard W6-m-02). El resultado
es receta sin `after_state`; no se concatena payload futuro. **CONFORME.**

## 22. Coordinator diff/refactor — **CONFORME**

`git diff`: +564/−9, solo `coordinador.py`. Las 9 bajas son la extracción de
`_preparar_append → _calcular_append` (misma lógica; el guard de prefijo futuro, el cálculo
de bytes y `after_state` se conservan). Cambio pasivo en `_construir_efecto`:
`argumentos_normalizados=datos.get(...)` (default `{}`, no altera W6). W6 (85), W5 (85),
W4 (72), W3 (144), W2 (116), W1 (56), W0b (31) verdes. `atribucion.py`, `commit.py`,
`transicion.py`, `reconciliacion.py` sin cambios. **CONFORME.**

## 23. Deviations D-W7-01..04

| id | contenido | veredicto |
|---|---|---|
| D-W7-01 | `S.tool_result` como receta, INTENT diferido | **CONFORME** (bytes/identidad/effect_seq/recovery preservados; ver §14) |
| D-W7-02 | ≤1 efecto de dominio `APPEND_BACKED` (N) por invocación | **FINDING (MINOR)**: fail-closed, pero el kernel define `efectos_previstos` como lista general; no representar >1 reduce capacidad |
| D-W7-03 | extracción PLAN≠APPLY de las 3 tools reales diferida | **FINDING (MODERATE)**: ver F-W7-02 |
| D-W7-04 | crash harness solo in-process | **CONFORME (MINOR)**: las ventanas semánticas están cubiertas; el harness externo es metodología |

## 24. W8a boundary — **CONFORME**

No hay FASE 0 read-only, ni validación de `h.schema`, ni `validar_argumentos_herramienta`.
`construir_llm_tool_batch` toma `args_canonicos` ya validados por el borde. La ausencia de
validación en W7 es correcta (pertenece a W8a). **0 W8a.**

## 25. W8b boundary — **CONFORME**

No hay `PUBLIC`/`INTERNAL`, ni `capacidad`, ni registry de exposición. `RegistroPlanificadores`
es un seam interno de funciones puras. **0 W8b.**

## 26. W9 / W10 / W11 boundaries — **CONFORME**

Sin integración en `nucleo/agente.py` ni bucle, sin `bitacora.md` (W10), sin startup (W11).
`rg` no encuentra usos de los símbolos W7 fuera de `coordinador.py`/`planificacion.py`/
`esquemas/unidad.py`. **0 W9/W10/W11.**

## 27. Empirical probes (sin editar producto)

| probe | resultado |
|---|---|
| P1 same batch retry ×3 | 1 batch, 1 plan, 2 efectos, 0 duplicados |
| P2 reordered calls | orden preservado; ids por ordinal; `model_dump` distinto |
| P3 duplicate `tool_call_id` | 2 invocaciones, ids distintos, `model_tool_call_id` conservado |
| P4 same content/different ids | 2 invocaciones |
| P5 invocation divergence (tool/args) | fail-closed |
| P5b same args/divergent domain | **silent-success** (MINOR F-W7-04) |
| P6 partial batch (#1 durable) | publicar #2 sin LLM ⇒ [0,1] |
| P7 stale CURRENT | `ErrorUnidadDesincronizada`, 0 writes |
| P8 wrong tx | fail-closed |
| P9 planning side-effects | `S`/`N` sin cambios |
| P10 second future S APPEND | 1 INTENT; 2.º plan ⇒ `ErrorPrepareIlegal` |
| P11 crash call APPLIED→result | resultado una vez; `N` no crece; idempotente |
| P12 ejecutar_invocacion trace | materializa efectos sellados, no tool real |
| P13 reanudar trace | recovery de planes publicados; no planifica los siguientes |
| P14 planner determinism | mismo plan |
| P15 W6 guard regression | W6 85 verdes; `_calcular_append` conserva guard |
| **PX retry `ejecutar_invocacion`** | **`S.tool_call` 1→2 (duplicado físico)** |

## 28. Sensitivity

Los tests W7 cubren identidad, orden, cardinalidad, append-only, retry de plan, stale,
bindings, no-ejecución y no-prefix-future. **No** cubren: retry de `ejecutar_invocacion`
(duplica), divergencia de dominio en idempotencia, ni reanudación de invocaciones no
planificadas. Los probes PX/P5b/P13 cubren esos huecos.

## 29. Gates (reales)

```
W7 39 · W6 85 · W5 85 · W4 72 · W3 144 · W2 116 · W1 56 · W0b 31 · audit 5
ruff check src tests scripts        → All checks passed!
ruff format --check src tests scripts → 253 files already formatted
mypy src/dm_agent                   → Success: no issues found in 82 source files
check_linea_base                    → ✓ contrato de regresión válido
check_perfil                        → ✓ configuración válida
pytest -q                           → 2812 passed
```

`tests/_regreso/linea_base.jsonl` sin cambios. Símbolos W8+ siguen pendientes en el baseline.

## 30. Findings

### 31. CRITICAL / BLOCKER

**F-W7-01 — `ejecutar_invocacion` no es idempotente y duplica efectos físicos al reintentar.**

- **Reproducción** (`/tmp/probe_blocker.py`, sin editar producto):
  1. publicar batch + plan (`S.tool_call` INTENT + dominio N INTENT);
  2. `co.ejecutar_invocacion(inv)` (éxito);
  3. `co.ejecutar_invocacion(inv)` de nuevo.
  Resultado: `S` pasa de 1 a 2 líneas `tool_call` (109 bytes extra); la segunda llamada
  lanza `ErrorPublicacionUnidad` **después** de escribir. Idéntico si el segundo intento
  ocurre tras un crash parcial (tool_call+dominio APPLIED, result pendiente).
- **Causa**: `_producir_por_seq` (coordinador.py:2106) llama `producir_efecto`
  (coordinador.py:2099), que ejecuta `ejecutar_efecto_fisico` (append incondicional vía
  `Sesion.escribir_bytes_exactos` / `GestorMemoriaNarrativa.escribir_bytes_entrada`) y solo
  después re-adjudica en `publicar_efecto`. No hay guard de `APPLIED`.
- **Cláusula**: NK4.7-bis recovery («**Nunca** rerun de la mutación»), N15, NK6.1/NK7.3
  (la publicación no debe re-ejecutar un efecto ya aplicado).
- **Consecuencia**: duplicación de `S.tool_call` (y del dominio N si el fallo no abortara
  antes) ⇒ estado físico divergente del durable, `UNDECIDABLE`, recovery requerido. Afecta
  exactamente al criterio de aprobación «crash puede duplicar tool APPLY».
- **Corrección mínima**: `ejecutar_invocacion` debe re-adjudicar cada efecto antes de actuar
  (usar `recover_effect`/`clasificar_efecto`: si `APPLIED`, saltar; si `NOT_APPLIED`
  replay; solo entonces publicar), o delegar por completo en `reanudar_invocaciones`. Añadir
  test de doble `ejecutar_invocacion` que exija 0 bytes nuevos y/o fail-closed sin escritura.

### 32. MODERATE

**F-W7-02 — PLAN §W7 asigna la extracción PLAN≠APPLY de las tools reales y la auditoría AST
de writers reales; ninguna está implementada (D-W7-03).**
- `consecuencia.py`, `exploracion.py`, `escena.py` sin cambios. `RegistroPlanificadores` no
  tiene ningún planner real. La auditoría `test_auditoria_writers_directos.py` audita la
  pureza de `planificacion.py`, no que los writers reales pasen por el plan (lo que el PLAN
  pide literalmente).
- Cláusula: NK4.7-bis regla 5 (extraer/refactorizar la lógica existente), NK4.7-quater
  (auditoría de writers directos), PLAN §W7 (ficheros y test previstos).
- Consecuencia: el contrato de planificación pura no se ejerce sobre ninguna tool real; la
  auditoría de writers ocultos no existe. No hay pérdida de seguridad en W7 (no ejecuta),
  pero la definición de hecho de la wave no se cumple.
- Corrección mínima: extraer `planificar_<tool>` puro y registrar los planners; implementar
  la auditoría AST de writers reales o re-scopear el PLAN §W7 por escrito.

**F-W7-03 — `reanudar_invocaciones` no reanuda invocaciones del batch todavía sin plan.**
- Reproducción: batch de 3 llamadas, solo el plan #0 durable; `reanudar_invocaciones()` deja
  `tool_plans == [0]`, no `[0,1,2]`.
- Cláusula: NK4.7-bis recovery («reanuda la siguiente invocación del batch sin volver a
  llamar al LLM»), H6.
- Consecuencia: la recuperación exige que un caller externo vuelva a planificar/publicar
  cada invocación; el método no es autosuficiente. El batch durable evita pérdida de la
  lista/orden, pero la continuación no está implementada.
- Corrección mínima: tras persistir resultados, recorrer las invocaciones del batch sin plan
  en orden de ordinal, planificar con el planner puro y publicar/materializar (o re-scopear
  explícitamente a W9).

### 33. MINOR

- **F-W7-04**: `_mismo_plan_semantico` (coordinador.py:2710) no compara contenido de dominio
  ni `model_tool_call_id`; un retry con mismos args y distinto dominio devuelve éxito
  silencioso (probe P5b). Bajo pureza del planner es inalcanzable, pero el coordinador no la
  verifica. Corrección: comparar `append_tool_call`/`append_tool_result`/dominio o fail-closed.
- **F-W7-05** (D-W7-02): capacidad ≤1 dominio N por invocación; fail-closed, pero el kernel
  define `efectos_previstos` como lista general.
- **F-W7-06**: `PlanInvocacion.bindings` es un campo muerto; `ToolInvocationPlan` (W1b) no
  tiene el campo `bindings` que el kernel describe. Campaña/tx/targets quedan indirectamente
  en el sobre del efecto. Heredado de W1b.
- **F-W7-07**: `publicar_tool_batch` acepta un `LLMToolBatch` vacío si el `batch_id` es
  válido (probe `/tmp/probe_empty.py`); `construir_llm_tool_batch` sí lo rechaza. El kernel
  usa `null`⇔sin batch.
- **F-W7-08** (D-W7-04): crash harness in-process; el PLAN pide el harness externo W0b.
- **F-W7-09**: `ejecutar_invocacion`/`publicar_invocacion_planificada` no exigen que el
  `tool_name` tenga planner registrado (el registry es el camino previsto, pero la API lo
  elude).

## 34. Adjudicated verdict

| criterio | estado |
|---|---|
| batch identity correcta | ✅ |
| invocation identity correcta | ✅ |
| order preservado | ✅ |
| cardinalidad preservada | ✅ |
| append-only real | ✅ |
| retries idempotentes (plan/batch) | ✅ |
| **retry de ejecución no duplica** | ❌ **F-W7-01** |
| partial crash recoverable (result) | ✅ |
| CURRENT/bindings correctos | ✅ |
| effect_seq sin autoridad paralela | ✅ |
| S.tool_call conforme | ✅ |
| S.tool_result recipe adjudicada | ✅ D-W7-01 |
| crash call→result no pierde/duplica | ✅ (recovery) |
| ejecutar_invocacion no adelanta APPLY W9 | ✅ (no tool real) / ❌ idempotencia |
| reanudar_invocaciones no adelanta loop W9 | ✅ (no loop) / ⚠️ incompleto F-W7-03 |
| RegistroPlanificadores no invade W8b | ✅ |
| no future-prefix APPEND | ✅ |
| no virtual stream | ✅ |
| coordinator W6 behavior intacto | ✅ |
| D-W7-01 cerrada | ✅ CONFORME |
| D-W7-02 adjudicada | ⚠️ FINDING MINOR |
| D-W7-03 adjudicada | ❌ FINDING MODERATE |
| D-W7-04 adjudicada | ⚠️ CONFORME MINOR |
| 0 W8a / 0 W8b / 0 main-loop / 0 startup | ✅ |
| 0 Critical / 0 Moderate | ❌ |

**VERDICT: ROJO.**

```
R1-05 W7 TOOL-PLANNING REVIEW — NO APROBADO

Reason: F-W7-01 (CRITICAL/BLOCKER): retry de CoordinadorUnidad.ejecutar_invocacion
duplica bytes físicos de S.tool_call (y podría duplicar dominio N) al reutilizar
producir_efecto en vez de re-adjudicar/recover_effect. Cláusula NK4.7-bis/N15/NK7.3.
Mínimo: ejecutar_invocacion debe ser idempotente (recover_effect/clasificar antes de
escribir) + test de doble ejecución.

Also: F-W7-02 (MODERATE, D-W7-03) extracción PLAN≠APPLY de tools reales + auditoría
AST de writers reales ausentes; F-W7-03 (MODERATE) reanudar_invocaciones no continúa
las invocaciones sin plan del batch durable.

NO editado. NO commit. NO W8.
```

Y PARA.
