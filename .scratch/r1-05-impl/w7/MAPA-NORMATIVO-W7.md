# MAPA NORMATIVO W7 — R1-05: `LLMToolBatch` + `ToolInvocationPlan`

> HEAD de partida: `31147b60824cdfb9f8afd1f77b4a4903d26531df`
> Baseline: `pytest -q` → 2773 passed (medido al abrir W7).
> Autoridad: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (kernel) +
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W7 (PLAN).
> SPEC histórica (`2026-09-21-…`) **no** normativa.

## 0. Extracción literal (W7)

**Objetivo (PLAN §W7).** Batching/planning de tools: `LLMToolBatch` durable antes de la
primera tool call; `ToolInvocationPlan` por invocación antes de su primer efecto; PLAN puro
separado de APPLY; mutabilidad por efectos reales.

**Cláusulas kernel.** NK4.7-bis (estructuras, flujo, recovery), NK4.7-ter (identidad
determinista), NK4.7-quater (mutabilidad por efectos reales), NK12.2 f-quater (`validar_U`),
N35/N39, A51/A59/A60, H5-H8, K13-K15.

**Boundaries.** W7 **no** implementa W8a (FASE 0 read-only), ni W8b (capability gate/registry
exposure), ni W9 (main-loop), ni W10 (`bitacora.md`), ni W11 (startup). W7 **no** registra
`turno.confirmar` ni ejecuta el flujo productivo del bucle.

## 1. Tabla concepto → schema → identidad → binding → lifecycle → crash → recovery

Se separan **capas** para no mezclarlas (A-G).

| capa | concepto | schema | identidad | parent binding | creation point | campos inmutables | campos append-only | transición | crash point | recovery | tests |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | `LLMToolBatch` | `esquemas/unidad.py:LLMToolBatch` | `batch_id = uuid5(NS, "c:tx:batch:response_identity")` (NK4.7-ter) | `U` (dentro de `TurnoPendiente`), no un 6.º `tipo_unidad` | `CoordinadorUnidad.publicar_tool_batch`, al recibir la respuesta del LLM, **antes** de la 1.ª tool call | `batch_id`, `response_identity`, lista y orden de `invocaciones` | — (inmutable desde su publicación) | — | antes de batch durable ⇒ nada (P0) | el batch durable prueba qué invocaciones y en qué orden | `test_tool_planning.py::test_batch_*`, `test_publicar_batch_*` |
| A | `Invocacion` | `esquemas/unidad.py:Invocacion` | `invocation_id = uuid5(NS, "tx:batch_id:ordinal")` (función pura del ordinal; **nunca** del `id` del modelo) | `batch_id` + `ordinal` | dentro del batch | `ordinal`, `invocation_id`, `tool_name`, `args_canonicos` | — | — | — | `model_tool_call_id` se conserva como info adicional | `test_tool_batch_schema.py`, `test_identidad_r1_05.py` |
| B | `ToolInvocationPlan` | `esquemas/unidad.py:ToolInvocationPlan` | `invocation_id` == la de su `Invocacion` | `invocation_id` ↔ `batch_id`; `effect_seq_base` | `ContextoUnidad.publicar_invocacion_planificada`; **una** escritura atómica | `invocation_id`, `ordinal`, `tool`, `args_canonicos`, `mutante`, `efectos_previstos`, `effect_seq_base`, `tool_result_canonico`, `tool_result_effect_seq`, `append_tool_call` | `estado`/progreso de sus efectos (los del plan) | publicar → ejecutar efectos por `effect_seq` → inscribir `S.tool_result` | crash tras publicar el plan (P2/P3) | `reanudar_invocaciones` continúa desde el plan | `test_tool_plan_recovery.py`, `test_tool_plan_crash.py` |
| C | tool call original del LLM | `llm/cliente.py:ToolCall` (pre-existente) | `id` del proveedor (`model_tool_call_id`) | — | fuera del protocolo | — | — | — | — | — | no normativo en W7 |
| D | ejecución futura W8/W9 | — (bucle) | — | — | W9 | — | — | — | — | — | **fuera de W7** |
| E | `S.tool_call` | `EfectoPersistido` `APPEND_BACKED` | `op_id = "tool_call:{invocation_id}"` == `replay_envelope.identidad` | ligado por `argumentos_normalizados.invocation_id` + `append_tool_call` del plan | `publicar_invocacion_planificada` (INTENT) | bytes/prueba/sobre sellados | `estado` (INTENT→APPLIED) | INTENT → ejecutar → APPLIED + frontera (W4/W6) | crash INTENT sin efecto (P1/P2) | `recover_effect` replaya sin repetir | `test_tool_planning.py`, `test_tool_plan_crash.py` |
| F | `S.tool_result` | `EfectoPersistido` `APPEND_BACKED` (receta) | `op_id = "tool_result:{invocation_id}"` == `identidad` | ligado por `argumentos_normalizados.invocation_id` + `append_tool_result` del plan | **receta** al publicar el plan; **INTENT** al ejecutar (`inscribir_tool_result`), ya `APPLIED` el tool_call | `tool_result_canonico` (ok/resultado/timestamp) | `estado` | INTENT → ejecutar → APPLIED | crash antes de inscribirlo (P2/P3) | `reanudar_invocaciones` lo inscribe desde la receta | `test_tool_plan_recovery.py` |
| G | efectos W6 (dominio N) | `EfectoPersistido` `APPEND_BACKED` | `subop_id = "tx:subop_seq"` == `identidad` | `efectos_previstos` (seqs) + contenedora `tool:{invocation_id}` | `publicar_invocacion_planificada` (INTENT, stream `N` distinto de `S`) | bytes/prueba/sobre sellados | `estado` | INTENT → ejecutar → APPLIED | crash INTENT sin efecto | `recover_effect` replaya | `test_mutabilidad_efectos_reales.py`, `test_tool_plan_recovery.py` |

## 2. Lifecycle normativo aplicado (NK4.7-bis)

```
RESPUESTA DEL LLM con tool_calls [T0..Tk]:
 0. publicar_tool_batch(LLMToolBatch[T0..Tk])        # UNA escritura atómica
 para cada Ti, en orden:
 1. planificar_invocacion_herramienta(Ti) -> PlanInvocacion   # PURA (PLAN ≠ APPLY)
 2. publicar_invocacion_planificada(Ti, plan)        # UNA escritura atómica:
       - S.tool_call  INTENT  (primer append de la invocación sobre S)
       - efectos de dominio N INTENT (stream distinto de S)
       - append del ToolInvocationPlan (con la receta de S.tool_result)
 3. ejecutar_invocacion(Ti):
       S.tool_call APPLIED -> dominio APPLIED -> inscribir+ejecutar S.tool_result APPLIED
```

**Cardinalidad.** Un `ToolInvocationPlan` **por invocación**, en orden de `ordinal`
(contiguo desde 0). No se puede publicar el plan del ordinal 1 sin el 0.

**Identidad estable.** `batch_id`/`invocation_id` son `uuid5` del namespace canónico
`NAMESPACE_R1_05`; reintentar la misma respuesta produce los mismos ids.

**Append-only.** `U.tool_plans` es una lista append-only: mismo `invocation_id` + mismo
contenido ⇒ idempotente; mismo `invocation_id` + contenido distinto ⇒ fail-closed (no se
sobrescribe). El batch también es inmutable (mismo contenido idempotente, distinto fail-closed).

**Argumentos.** `args_canonicos` se preservan en la `Invocacion` y en el plan; el
planificador debe devolverlos sin alterarlos (fail-closed si no).

**JSON inválido.** W7 **no** parsea ni "arregla" argumentos: el cliente LLM ya rechaza JSON
inválido aguas arriba (`ErrorRespuestaLLM`); el planificador es fail-closed (no hay
planificador ⇒ no hay plan). 0 args inventados.

**Duplicate `tool_call_id` / same content different ids.** Se preservan la cardinalidad y el
orden; `invocation_id` deriva del ordinal, no del `id` del modelo.

## 3. Adjudicación de W7 sobre prefijo futuro (NO PREFIX FUTURE / NO VIRTUAL STREAM)

El kernel (NK4.7-bis paso 2) dice «publicar el plan + TODOS sus effects determinables». El
encargo de W7 congela: **intents físicos secuenciales; prohibido un segundo `INTENT` APPEND
sobre un stream cuyo primero no está `APPLIED`**.

Adjudicación implementada (registrada aquí y en la verificación):

- `S.tool_call` y los efectos de dominio `N` se inscriben como `INTENT` al publicar el plan.
  El dominio vive en `N`, **otro** stream, y no anticipa bytes de `S`.
- `S.tool_result` **no** se inscribe al publicar el plan: se guarda como **receta pre-sellada**
  (`append_tool_result`, bytes conocidos, `after_state_esperado=None`) y su `after_state`
  físico se sella **al inscribirlo**, ya `APPLIED` el `S.tool_call`.
- Así nunca coexisten dos `INTENT` APPEND sobre `S`, y no se construye `after_state` de un
  prefijo futuro. El guard W6-m-02 (`offset_inicial > longitud física`) se aplica de forma
  natural: publicar el plan de la 2.ª invocación con el `S.tool_call` de la 1.ª sin `APPLIED`
  ⇒ `ErrorPrepareIlegal` (test explícito).

Límite W7 documentado: a lo sumo **un** efecto de dominio `APPEND_BACKED` (N) por invocación
(las tres tools reales del RECON §1.9 producen exactamente uno). Más de uno, o un `Evento`
de dominio, exigiría sellar offsets encadenados y se difiere a W8/W9.

## 4. Legacy `ToolPlan`

No existe un `ToolPlan` viejo en el árbol (el RECON §1.9 no lo registra; sólo el protocolo
`Herramienta`). La arquitectura `LLMToolBatch` + `ToolInvocationPlan` se introduce **sólo**
en W1b (schemas) y se integra en W7 (productores). No hay que borrar/migrar nada.

## 5. Dependencias

```
W7 (planificación)
  → W1b (Invocacion/LLMToolBatch/ToolInvocationPlan)
  → W1b/W4 (TurnoPendiente, CURRENT authority, persistencia atómica)
  → W6 (productores S/N, clasificadores, recover_effect)  [reutilizados, no modificados]
W8/W9 → W7 (planes) → W6 (productores)
W6 NO depende de W7.
```
