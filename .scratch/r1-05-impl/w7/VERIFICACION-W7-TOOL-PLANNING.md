# VERIFICACIÓN W7 — R1-05: Tool Planning (`LLMToolBatch` + `ToolInvocationPlan`)

> HEAD: `31147b60824cdfb9f8afd1f77b4a4903d26531df` (sin commit; W7 pendiente de review).
> Baseline W7: `2773 passed`. Resultado W7: **2812 passed** (39 tests nuevos W7).
> Autoridad: kernel R1-05 (NK4.7-bis/ter/quater, NK12.2 f-quater, N35/N39, A51/A59/A60,
> H5-H8, K13-K15) + PLAN §W7. SPEC histórica no normativa.

## 1. Entregables

| artefacto | estado |
|---|---|
| `src/dm_agent/estado/planificacion.py` (nuevo, capa pura) | creado |
| `src/dm_agent/estado/coordinador.py` (ampliado) | `publicar_tool_batch`, `publicar_invocacion_planificada`, `ejecutar_invocacion`, `reanudar_invocaciones`; `_calcular_append` extraído de `_preparar_append` (mismo comportamiento) |
| `tests/test_tool_planning.py` | 24 tests |
| `tests/test_tool_plan_recovery.py` | 6 tests |
| `tests/test_mutabilidad_efectos_reales.py` | 3 tests |
| `tests/test_auditoria_writers_directos.py` | 3 tests |
| `tests/test_tool_plan_crash.py` | 3 tests |

## 2. Mapa de conceptos

Ver `.scratch/r1-05-impl/w7/MAPA-NORMATIVO-W7.md` (tabla A-G).

- **LLMToolBatch** (`A`): `batch_id`/`invocation_id` deterministas (`uuid5(NAMESPACE_R1_05)`),
  orden y cardinalidad preservados, lista inmutable durable.
- **ToolInvocationPlan** (`B`): uno por invocación, ordinal contiguo, `append_tool_call` y
  `append_tool_result` pre-sellados, `efectos_previstos` con `effect_seq`, `effect_seq_base`,
  `bindings` vía `argumentos_normalizados`.
- **tool call original del LLM** (`C`): pre-existente (`llm/cliente.ToolCall`), fuera de W7.
- **ejecución futura W8/W9** (`D`): fuera de W7.
- **S.tool_call** (`E`) / **S.tool_result** (`F`): ligados a la receta por identidad
  (`op_id`) + `argumentos_normalizados.invocation_id`.
- **efectos W6** (`G`): dominio N como `APPEND_BACKED` suboperación; mutabilidad por efectos
  reales.

## 3. Identidad / orden / cardinalidad

- **Identidad batch**: `construir_llm_tool_batch` usa `nucleo.identidad.batch_id`/
  `invocation_id`. `uuid4`/reloj prohibidos (auditoría AST). Reintento ⇒ mismos ids.
- **Identidad invocation**: función pura de `(turno_tx_id, batch_id, ordinal)`; conserva
  `model_tool_call_id` sin depender de él. `validar_U` f-quater lo recomprueba.
- **Orden**: preservado literalmente (`A,B,C`); invertir cambia el modelo del batch.
- **Cardinalidad**: 3 calls ⇒ 3 invocaciones/planes; duplicados de `model_tool_call_id` no se
  colapsan; same content/distintos ids se conservan.

## 4. Append-only

- `U.tool_plans` append-only: retry mismo contenido idempotente; mismo `invocation_id` con
  contenido distinto ⇒ `ErrorPlanificacionUnidad` (cero overwrite).
- `U.tool_batch` inmutable: mismo contenido idempotente; distinto ⇒ fail-closed.
- Ordinales contiguos desde 0; publicar el 1 sin el 0 ⇒ fail-closed.
- Nada de reescribir historial: el plan publicado **no** se muta.

## 5. `effect_seq` y relación con W6

- `effect_seq` sigue siendo globalmente contiguo y con **una sola** autoridad (W4/W6): W7 no
  introduce una numeración paralela; el plan anticipa `effect_seq_base`/`efectos_previstos` y
  la inscripción real usa `U.effects_enrolled`.
- **NO PREFIX FUTURE**: al publicar el plan sólo hay **un** `INTENT` APPEND sobre `S`
  (`S.tool_call`) y el de dominio en `N`. El `S.tool_result` es receta y se inscribe tras el
  `APPLIED` del tool_call. Test explícito: publicar la 2.ª invocación con la 1.ª sin `APPLIED`
  ⇒ `ErrorPrepareIlegal` (guard W6-m-02).
- **NO VIRTUAL STREAM**: no se concatena payload futuro para `after_state`; la receta del
  tool_result no tiene `after_state` y no es un `INTENT`.

## 6. `S.tool_call` / `S.tool_result`

- `S.tool_call`: `INTENT` al publicar el plan (primer efecto de la invocación), `APPLIED` al
  ejecutar. Ligado por `replay_envelope.identidad == op_id` y
  `argumentos_normalizados.invocation_id`.
- `S.tool_result`: receta pre-sellada (`tool_result_canonico`: `ok`/`resultado`/`timestamp`);
  se inscribe (`inscribir_tool_result`) y persiste **sólo** tras el `APPLIED` del tool_call.
  `ToolInvocationPlan` **no** es un `tool_result`: planificar no produce `S.tool_result`.

## 7. Retry / crash / recovery

- **Retry**: 3× el mismo plan ⇒ 1 batch, N planes exactos, sin duplicados.
- **Crash matrix** (in-process, determinista):
  - P0 antes de batch ⇒ nada;
  - P1 batch durable, sin invocación ⇒ 0 planes/0 efectos;
  - P2 invocation 1 durable (plan+INTENT), crash antes de la 2.ª;
  - P3 todas durables, crash antes de aplicar ⇒ `reanudar_invocaciones` completa;
  - P4 retry completo idempotente.
- **Writer aplica y lanza** (patrón W6) sobre `S.tool_call` y sobre el dominio N: recovery
  re-adjudica `APPLIED` sin duplicar; `reanudar_invocaciones` persiste el `S.tool_result`
  desde el plan, sin rerun de la mutación y sin volver a llamar al LLM.
- **Batch durable** prueba qué invocaciones existían y en qué orden.

## 8. Bindings / CURRENT W4

- `publicar_tool_batch` exige `batch_id`/`invocation_id` == `uuid5` esperado del `U` vigente;
  otro `turno_tx_id` ⇒ fail-closed, 0 writes.
- Cross-campaña: el pending de otra campaña no existe / no es autoridad ⇒ fail-closed, 0 writes.
- CURRENT: `_publicar_unidad` exige que el durable sea el snapshot base (`CURRENT`); un snapshot
  stale ⇒ `ErrorUnidadDesincronizada`, 0 writes. Toda planificación parte de `CURRENT`
  (`leer_unidad` en cada operación).

## 9. Mutabilidad por efectos reales

- Una tool con `modifica=[]` declarativo pero con efecto real sobre `N` produce
  `PlanInvocacion.mutante=True` y `ToolInvocationPlan.mutante=True`.
- Sin efecto de dominio ⇒ `mutante=False`, `efectos_previstos=[]`, `tool_result_effect_seq =
  effect_seq_base+1`.

## 10. Boundaries

- **0 W8a**: no hay FASE 0 read-only ni `validar_argumentos_herramienta`.
- **0 W8b**: no hay capability gate/registry exposure (`Herramienta` sin `capacidad`).
- **0 main-loop (W9)**: la ejecución es por API directa; no se toca `nucleo/agente.py`.
- **0 startup (W11)** y **0 W10** (`bitacora.md`).
- **0 tool execution accidental**: planificar no escribe `S`/`N` físicamente; `ejecutar_invocacion`
  es una llamada explícita.
- **W6 congelado**: `_preparar_append` extrae `_calcular_append` (refactor sin cambio de
  comportamiento); los productores W6 y sus tests siguen verdes. No se corrige W6-m-01/m-03.

## 11. Baseline

`tests/test_r1_05_baseline.py`: no había símbolos asignados a W7 (el inventario sólo tenía el de
W8a). No se retiró nada; no se tocó el test.

## 12. Gates (resultado real)

```
pytest -q                                              → 2812 passed
ruff check src tests scripts                           → All checks passed!
ruff format --check src tests scripts                  → 253 files already formatted
mypy src/dm_agent                                      → Success: no issues found in 82 files
python scripts/check_linea_base.py                     → ✓ contrato de regresión válido
python scripts/check_perfil.py                         → ✓ configuración válida
```

Subsets W7 (focal): `test_tool_planning.py test_tool_plan_recovery.py
test_mutabilidad_efectos_reales.py test_auditoria_writers_directos.py test_tool_plan_crash.py`
⇒ **39 passed**.

## 13. Autorreview (20 puntos)

| # | punto | resultado |
|---|---|---|
| 1 | batch identity estable | ✅ `uuid5` determinista + test |
| 2 | invocation identity estable | ✅ función pura del ordinal + `validar_U` |
| 3 | order preservado | ✅ test A,B,C |
| 4 | cardinalidad preservada | ✅ 3⇒3; duplicados de id no se colapsan |
| 5 | append-only real | ✅ idempotente / fail-closed divergente |
| 6 | retry no duplica | ✅ test 3× |
| 7 | crash parcial recuperable | ✅ P0-P4 + write-and-throw |
| 8 | duplicate ID fail-closed | ✅ same `invocation_id` distinto contenido / batch divergente |
| 9 | same content/different ids no se colapsa | ✅ test |
| 10 | raw/canonical args según norma | ✅ `args_canonicos` preservados; sin parseo/arreglo |
| 11 | wrong bindings bloqueados | ✅ wrong tx/campaña |
| 12 | CURRENT W4 respetado | ✅ stale ⇒ 0 writes |
| 13 | effect_seq sin autoridad paralela | ✅ usa `effects_enrolled` de W4 |
| 14 | no prefix futuro W6 | ✅ test `ErrorPrepareIlegal` |
| 15 | no virtual stream | ✅ receta sin `after_state` |
| 16 | 0 execution accidental | ✅ planning no escribe S/N |
| 17 | 0 W8a | ✅ |
| 18 | 0 W8b | ✅ |
| 19 | 0 main-loop | ✅ |
| 20 | 0 startup | ✅ |

## 14. Deviatión / puntos abiertos para review

1. **`S.tool_result` como receta (adjudicación de prefijo futuro).** El kernel lo quiere
   pre-sellado en el plan; el encargo W7 prohíbe un segundo `INTENT` APPEND sobre un stream
   cuyo primero no está `APPLIED`. Se resolvió guardándolo como receta (`after_state=None`) y
   sellando su `after_state` al inscribirlo. Punto explícito a ratificar por el reviewer.
2. **Un solo efecto de dominio `APPEND_BACKED` (N) por invocación.** Suficiente para las tres
   tools reales del RECON §1.9 (`consecuencia.resolver_caida`, `exploracion.resolver_accion`,
   `exploracion.tirada_habilidad`, `escena.transicionar`, que producen una sola entrada N).
   Los `Evento` de dominio y el encadenado de offsets del mismo stream se difieren (W8/W9).
3. **Refactor PLAN≠APPLY de las tools reales.** W7 entrega la capa/seam de planificación pura
   (`RegistroPlanificadores`, `PlanInvocacion`) y une dominio N a través del coordinador. La
   extracción del cálculo puro de las tres tools (dejar de escribir directo a `N` en
   `ejecutar` para emitir `PlanInvocacion`) es un trabajo acoplado al bucle y se difiere a W9,
   donde se integra el main-loop; W7 no las ejecuta.
4. **Crash harness.** La matriz P0-P4 y los casos «writer aplica y lanza» son **in-process**;
   no se añadieron escenarios al harness externo W0b (`scripts/r1_05/escenarios_*_w7.py`)
   porque W7 no integra el flujo productivo y el harness W6 sigue cubriendo S/N/E/CREATE.
   El encargo pedía reusar W0b; se documenta como deuda explícita para la review.

## 15. Uso

```
conda activate rpg
cd /home/ajujo/Lab/Workspace/dm-agent
pytest -q
ruff check src tests scripts && ruff format --check src tests scripts
mypy src/dm_agent
python scripts/check_linea_base.py && python scripts/check_perfil.py
```

**NO commit. NO W8. HARD STOP para review de tool-batch / invocation-plan / identity / crash.**
