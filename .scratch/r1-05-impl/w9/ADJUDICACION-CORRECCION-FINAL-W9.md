# ADJUDICACIÓN — CORRECCIÓN FINAL W9 POST-F-08 (sin commit)

> Rol: implementación en modo corrección dirigida, sesión fresca.
> HEAD: `9c68eee909dadd4765f325e657ff3f1604eadb29` (sin avanzar).
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md`; PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W9 (19 waves; sin W9-bis).
> Reviews preservados: `VERIFICACION-SOL-MAIN-LOOP-ROUTING-REVIEW-W9.md` (RED),
> `ADJUDICACION-CORRECCION-REVIEW-W9.md`, y toda la evidencia F-08. **No** se edita
> evidencia histórica.
> Sin commit. Sin W10/W11/W12/W13-completo/W14.

## 0. Preflight

```
git rev-parse HEAD          → 9c68eee909dadd4765f325e657ff3f1604eadb29  ✓
git diff --cached --stat    → (vacío; nada staged)                      ✓
git diff --check            → limpio
F-08 / W9 preservados; sin reset/clean/stash/git add -A.
```

## 1. Gate D-W9-03 — orden normativo FASE 0 vs publicación del batch

**Cláusulas leídas.** NK4.7-bis flujo paso 0 («ANTES de la primera tool call: PUBLICAR
durablemente un `LLMToolBatch`») y regla 8 (`STOP` si una tool mutante real no es
separable); NK11.1 tabla (un `ToolCall` del modelo valida **bloque A** antes del INTENT de
esa tool); NK12.2 f-quater (`tool_plans` referencia **su** batch); F-08
(`ADJUDICACION-CORRECCION-SOL-F08.md`, `VERIFICACION-SOL-MICRO-CLOSURE-FINAL-F08.md` §9).

**Resolución adoptada (alternativa explícita del prompt §6).** Para cada respuesta del LLM
se ejecuta una **admisión atómica** *antes* de publicar su batch:

1. **FASE 0 read-only** por invocación (bloque A schema + B capacidad PUBLIC + C binding;
   lookup por el **mismo** registro), sin escrituras; y
2. **planabilidad**: la tool debe tener planificador puro registrado.

Si **todas** las invocaciones pasan, se publica el batch y se aplica. Si **alguna** falla,
se aplica **rechazo de la respuesta completa**: no se publica ningún batch, no se escribe
nada y se devuelve un resultado de error por `tool_call` (la inválida con su motivo; las
válidas con la nota de rechazo de respuesta). El LLM recibe esos resultados y el turno
continúa hasta el assistant final. Así **nunca** existe un batch durable con una invocación
sin plan que bloquee al siguiente (F-08 §9) ni un estado terminal de invocación rechazada
sin representación durable (prompt §5): se elige la semántica normativa de rechazo de
respuesta, no un marcador inventado.

`play` puro: durante la admisión **no** se ejecuta ninguna tool (la admisión sólo valida y
consulta el registro de planificadores).

**Tools read-only.** Tienen planificador puro (`TOOLS_LECTURA`, 16 tools): su plan es
`mutante=False` (`efectos_previstos == []`) y su `tool_result` se pre-sella con el resultado
de una lectura pura. Se prohíbe usar `modifica[]` como criterio (NK4.7-quater): la lista
está curada y un test de pureza verifica cero mutación (fixture congelado). Un planner que
reciba una tool que produzca `eventos` se rechaza (mutante disfrazada).

**Tools mutantes sin planner (39).** W9 las **rechaza** en la admisión (cero mutación, turno
intacto). **No se les inventa owner** (W9-bis eliminada): su migración queda **OPEN** como HARD STOP
de representación (§22/§23), ver §14 «D-W9-03 FINAL OWNERSHIP CLOSURE». No se usa un planner
generico que llame `tool.ejecutar()` (prompt §9/§13).

## 2. Cambios de producto

| fichero | cambio | findings |
|---|---|---|
| `nucleo/turno_durable.py` | admisión de respuesta antes del batch (`_admitir_respuesta`, `_join_fase_0(tool,args)`, `_tiene_planificador`); registro combinado W7+read-only; `despachador_interno` al coordinador; recovery F-09 traducida; F-10 continúa `NORMAL` sin `S.assistant` con **nueva inferencia**; invalidación de caché de `Sesion`. | D-W9-03, F-07, F-09, F-10 |
| `estado/coordinador.py` | `despachador_interno` inyectable y usado en `_despachar_confirmar`; avance de fase NK3-ter en `publicar_tool_batch`/`publicar_invocacion_planificada`/`publicar_efecto_aplicado`; guarda de forma en `cerrar_ejecucion` + idempotencia. | F-07, F-11, F-12 |
| `herramientas/planificadores_lectura.py` **(nuevo)** | planificador puro de las 16 tools read-only verificadas. | D-W9-03 |
| `herramientas/planificacion.py` (W7) | `RegistroPlanificadores.items()` (fusión de registros). | D-W9-03 |
| `nucleo/bucle.py` | `nueva_sesion` → `CONTROL_NUEVA` durable; `cerrar_sesion` → `CONTROL_CIERRE` durable; `_despachar_comando` (comandos cómodos) por `TOOL` durable; invalidación de caché. | D-W9-02, F-06 |
| `memoria/cierre_sesion.py` | `calcular_entradas_cierre` puro respecto a `N` (el cierre durable inscribe por el coordinador, no por `registrar_entrada`). | D-W9-02, F-06 |
| `persistencia/sesion.py` | `invalidar_cache()` (el camino durable apenda por el coordinador). | integración |
| `doc/plans/…md` | **sin cambio** (W9-bis eliminada; 19 waves restauradas). | D-W9-03/§9 |

**F-08 congelada.** No se cambia `tool_batches`, identidad (`batch_id`/`invocation_id`),
`effect_seq`, `previous-batch completeness`, `validar_U`, `version_schema=2`, ni recovery
multi-batch. Los cambios en `publicar_tool_batch`/`publicar_efecto_aplicado` son
**aditivos** (avance de fase) y no alteran esa semántica (suite F-08 verde).

## 3. Call graph productivo (una sola ruta M v2)

```
procesar
  → TurnoDurable.ejecutar_normal
      _recuperar_pendiente (JOIN INTERNO si hay U)
        └─ F-10: NORMAL con S.user y sin S.assistant ⇒ nueva inferencia + cierre + COMMIT
      BEGIN NORMAL (EXTERNO único) → ctx.tx
      producer S.user
      bucle: por respuesta LLM
        ├─ sin tool_calls → S.assistant
        └─ con tool_calls → ADMISIÓN (FASE 0 + planabilidad)   ← 0 escrituras si rechaza
             ├─ rechaza ⇒ resultados de error, NO batch, continúa el bucle
             └─ admite ⇒ publicar LLMToolBatch → por invocación:
                  JOIN-FASE-0 → PLAN puro → plan durable → APPLY idempotente
      cierre (COMPLETA, guardado) → COMMIT (R0-03 → turno.confirmar INTERNAL → unlink)
comando_* / /tool → _fase0_tool → TurnoDurable.ejecutar_tool (TOOL) → COMMIT (turno_base)
/nueva → TurnoDurable.ejecutar_control_nueva (CREATE + COMMIT)
/cerrar → calcular_entradas_cierre (puro) → TurnoDurable.ejecutar_control_cierre (2 N + COMMIT)
```

`AgenteDM.responder` queda como camino **legacy no alcanzable con M v2** (S1): con `M` v2 el
único bucle productivo es `TurnoDurable`; sin `M` (bootstrap = W11) se conserva el previo.

## 4. Inventario de writers

| writer | ruta | clasificación |
|---|---|---|
| `ejecutar_efecto_fisico` (S/N/E/CREATE) | coordinador (W6) | AUTHORIZED |
| `GestorTransiciones.guardar_estado` | `turno.confirmar` INTERNAL (vía `dispatch_interno`) | AUTHORIZED (F-07) |
| `Sesion.registrar_*` | `AgenteDM.responder` (sin `M` v2) | LEGACY-INACCESSIBLE con M v2 (S1/S7) |
| `_dispatch_y_formatear`/`comando_*` | bucle, sin `M` v2 | LEGACY-INACCESSIBLE con M v2 (F-06/S7) |
| `GestorMemoriaNarrativa.registrar_entrada` | `_cerrar_fallback` (LLM caído, sin M v2) | LEGACY-INACCESSIBLE con M v2 |
| `Sesion.crear` | `nueva_sesion` sin M v2 | LEGACY-INACCESSIBLE con M v2 |
| `TurnoDurable` | sólo producers/admisión | AUTHORIZED |

**0 BYPASS** en el camino M v2 productivo: `campaña_autoridad` + admisión + `dispatch_interno`
+ invalidación de caché. El inventario de tools por routing está en
`INVENTARIO-TOOLS-W9.md` (62 tools: 61 PUBLIC/1 INTERNAL; 16 read-only; 20 con planner;
41 rechazadas en admisión → **D-W9-03 OPEN / HARD STOP**).

## 5. Matriz E2E de producto (registro REAL, endpoint simulado)

Fichero `tests/test_bucle_producto_e2e.py` (`SesionInteractiva`+`AgenteDM`+`TurnoDurable`+
`RegistroHerramientas`+`CoordinadorUnidad`+`tmp_path` reales).

| test | cubre |
|---|---|
| `test_e2e_readonly_real_no_deja_pending` | read-only real (D-W9-03/§29) + fronteras medidas (F-14) |
| `test_e2e_mutante_sin_planificador_rechazo_no_rompe_turno` | rechazo de respuesta sin mutar (D-W9-03/§33/§61) |
| `test_e2e_mutante_migrada_aplica_una_vez` | plan antes de writer, APPLY/result/commit once (§30) |
| `test_e2e_comando_ficha_durable_sin_writer_legacy` | F-06 comando cómodo por TOOL durable |
| `test_e2e_commit_usa_seam_internal` | F-07 (`dispatch_interno==1`, `dispatch_api` 0, no ofrecida) |
| `test_e2e_control_nueva_durable` | D-W9-02 `/nueva` |
| `test_e2e_control_cierre_durable` | D-W9-02 `/cerrar` (2 N) |
| `test_e2e_recovery_normal_sin_assistant_continua` | F-10 recovery continúa + nueva inferencia |
| `test_s1_agente_legacy_no_es_camino_con_m_v2` | S1/D-W9-01 |
| `test_s7_bucle_no_usa_writers_legacy_con_m_v2` | S7/F-06 |
| `test_s13_recovery_de_batch_conocido_no_llama_llm` | S13/§50 |

## 6. Fase (F-12) y cierre (F-11)

- Trace `NORMAL` con una tool: `PRODUCIENDO → EN_ESPERA_DE_TOOL → PRODUCIENDO → COMPLETA`
  (`test_f12_trace_de_fase_normal`), exactamente NK3-ter.
- `cerrar_ejecucion` rechaza publicar `COMPLETA` si `validar_U` rechaza la forma (NORMAL sin
  `S.assistant`), e idempotente si ya está `COMPLETA` (`test_f11_*`).
- `TOOL`: `TOOL_PLAN` al sellar el plan; `COMPLETA` al persistir `S.tool_result`.

## 7. Recovery

- **Batch conocido** ⇒ `reanudar_invocaciones` materializa por `effect_seq` **sin** LLM y sin
  duplicar (S13, `test_crash_w9_plan_antes_apply_recovery_sin_llm`).
- **NORMAL sin `S.assistant`** ⇒ continuación con nueva inferencia (F-10), distinguida de la
  reconstrucción de batch.
- `ErrorPlanificacionUnidad` de recovery ⇒ traducida a `ErrorTurnoDurable` (F-09); el REPL la
  trata como recuperable, sin borrar el pending.

## 8. Crash harness W0b (F-13)

`scripts/r1_05/escenarios_w9.py::crash_w9_plan_antes_apply` (proceso hijo real) +
`tests/test_bucle_crash_w9_harness.py`: publica batch+plan durables y muere por `SIGKILL`
antes de cualquier APPLY; proceso nuevo recupera, aplica una vez y no repite. Sin `sleep`, sin
`subprocess` en `tests/**`.

## 9. Sensibilidad

| # | mutación (aplicada y restaurada) | test que se pone RED |
|---|---|---|
| S1 | `procesar` usa el camino legacy | `test_s1_agente_legacy_no_es_camino_con_m_v2` |
| S2 | COMMIT por `dispatch_api`/instancia directa | `test_e2e_commit_usa_seam_internal` |
| S3 | BEGIN por invocación | `test_begin_externo_unico_por_turno` |
| S4 | APPLY antes del plan durable | `test_e2e_mutante_migrada_aplica_una_vez` |
| S5 | retry re-ejecuta el result | `test_crash_dominio_applied_result_pendiente` |
| S6 | multi-tool reordenado | `test_multi_tool_orden_y_cardinalidad` |
| S7 | writer legacy en path M v2 | `test_s7_bucle_no_usa_writers_legacy_con_m_v2` |
| S8 | `turno.confirmar` directo/subida de capacidad | `test_capacidad_internal.py` |
| S9/S10 | saltar `PRODUCIENDO`/fase requerida | `test_f12_trace_de_fase_normal` |
| S11 | `cerrar_ejecucion` con efecto/forma pendiente | `test_f11_cerrar_ejecucion_rechaza_forma_incompleta` |
| S12 | recovery duplica assistant | `test_e2e_recovery_normal_sin_assistant_continua` |
| S13 | recovery de batch conocido llama LLM | `test_s13_recovery_de_batch_conocido_no_llama_llm` |

## 10. Boundaries

- **F-08:** congelada (F1-F6 verdes; semántica intacta).
- **W8a/W8b:** sin cambios (validator/capability/binding/external-internal gate).
- **W7/W6/W5/W4:** sin cambios salvo transición/guarda W9 y el `despachador_interno` (F-07).
- **W10:** 0 bitácora. **W11:** 0 scan/bootstrap. **R1-06:** 0 migración productiva.
  **W12/W13/W14:** 0 (el crash test es el mínimo de W9, no la matriz W13).

## 11. Gates (árbol real)

```
pytest -q                                      → 3003 passed
ruff check src tests scripts                   → All checks passed
ruff format --check src tests scripts          → 277 files already formatted
mypy src/dm_agent                              → Success (87 files)
python scripts/check_linea_base.py             → ✓
python scripts/check_perfil.py                 → ✓
```

Focales (counts reales, no históricos):

```
W9 focal (11 ficheros)                         → 39 passed
F-08/W1b/W7 (7 ficheros)                       → 98 passed
W8b/W8a/audit (4 ficheros)                     → 66 passed
```

## 12. Tabla de cierre

| finding | estado | evidencia |
|---|---|---|
| D-W9-01 | CLOSED | S1: `procesar` M v2 no alcanza `AgenteDM.responder`; una ruta productiva |
| D-W9-02 | CLOSED | E2E `/nueva` y `/cerrar` durables (Call graph §3) |
| D-W9-03 | **OPEN** | admisión + read-only planner; 41 mutantes sin routing → HARD STOP (§14) |
| D-W9-04 | CLOSED | E2E con registro real (`test_bucle_producto_e2e.py`) |
| F-06 | CLOSED | comandos cómodos por TOOL durable; S7 |
| F-07 | CLOSED | `dispatch_interno==1`, `dispatch_api` 0, no ofrecida |
| F-12 | CLOSED | trace exacto NK3-ter |
| F-09 | CLOSED | traducción a `ErrorTurnoDurable` + test |
| F-10 | CLOSED | continuación de `NORMAL` sin `S.assistant` |
| F-11 | CLOSED | guarda + idempotencia en `cerrar_ejecucion` |
| F-13 | CLOSED | escenario W0b real + test |
| F-14 | CLOSED | fronteras medidas en E2E (`sesion_bytes`/`narrativa_bytes` confirmados) |

## 13. Residual honesto

La migración de las 41 tools mutantes restantes **no** se ejecuta en W9 y **no** se le inventa
owner. Se detalla como HARD STOP en §14.

## 14. D-W9-03 FINAL OWNERSHIP CLOSURE

**Antes.** Las 41 tools mutantes se declaraban «deferred W9-bis» con una wave inventada.
**Eso se retira**: la wave `W9-bis` se eliminó del PLAN (19 waves exactas restauradas,
`W8b → W9 → W10` intacto; `grep W9-bis doc src tests scripts` = 0).

**Después (verificación real).** D-W9-03 queda **OPEN — HARD STOP**. Inventario real (registro
productivo, `INVENTARIO-TOOLS-W9.md`):

```
TOTAL=62  PUBLIC=61  INTERNAL=1
read-only=16   con_planner/routing=20
PUBLIC mutantes sin routing=39   future-owner tools=0   new wave=0
```

De las 61 `PUBLIC`: 4 con planner W7 + 16 read-only con planner W9 = **20 routed**; **41
mutantes sin routing** (ficha, hp_xp, inventario, condiciones, entidades, combate, aventura,
narrativa, resumen, sesion, dados).

**Bloqueo de representación (HARD STOP).** Migrar esas 41 tools exige representar la
transición de dominio como efecto durable del coordinador. El kernel la define (NK1.7-bis,
writer family `GestorTransiciones`, `ExpectedAfterState.discriminator ==
"DOMAIN_TRANSITION_STATE"`, clase `EVENT_BACKED`), y el schema `AfterStateDomainTransition`
existe en `esquemas/unidad.py`; **pero el camino productivo de W6 no la ejecuta ni la
adjudica**:

- `coordinador.ejecutar_efecto_fisico` para `EVENT_BACKED` **sólo** appenda `E`
  (`RegistroEventosEstado`); **no** escribe el estado de dominio (ficha/combate/entidad/aventura).
- `coordinador.clasificar_efecto`/`_clasificar_evento` **sólo** adjudica eventos; no verifica
  el `DOMAIN_TRANSITION_STATE`.
- `ContextoUnidad.publicar_invocacion_planificada` **rechaza** `plan.eventos` y soporta a lo sumo
  **un** efecto `APPEND_BACKED` sobre `N`; no inscribe una transición de dominio.
- `PlanInvocacion` no porta la transición de dominio ni `_mismo_plan_semantico`/`_batch_completo`
  la contemplan.

En consecuencia, un `ToolInvocationPlan` de una mutante de dominio **no puede sellarse ni
aplicarse** con el modelo actual sin extender el escritor físico y el adjudicador de W6, y sin
refactorizar cada una de las 41 tools en cálculo puro + planner (≈6.000 líneas de tools). Eso no
es una corrección de routing de W9: es ampliar una autoridad durable y reabrir W1a/W6. Disparador
explícito del prompt: §22 («el modelo actual NO puede representarlo ⇒ HARD STOP») y §23 («NO crear
nuevo effect container/protocolo sin adjudicación»).

**Qué SÍ queda cerrado en W9:** las 16 read-only tienen planner puro y routing normativo; el
resto se **rechaza limpiamente** en la admisión (cero mutación, turno intacto, sin batch planless,
sin `U` abierta). Ese rechazo es **fail-closed provisional**, no un owner ni una solución: por eso
D-W9-03 sigue **OPEN** y la declaración verde no se firma.

**Decisión requerida del humano antes de continuar:** adjudicar la extensión de W6 para
`DOMAIN_TRANSITION_STATE` (¿es de W9, o reabre W6 con su propia wave?) y el alcance del refactor de
las 41 tools. Hasta entonces, no se inventa owner y no se cambia la arquitectura congelada.
