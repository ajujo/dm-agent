# VERIFICACIÓN SOL — MICRO-CLOSURE FINAL W7 (post F-W7-01 / F-W7-02 split / F-W7-03)

> Reviewer: GPT-5.6 Sol · thinking high · contexto fresco · sin fallback · read-only.
> HEAD: `31147b60824cdfb9f8afd1f77b4a4903d26531df` (W7 **sin commit**).
> Baseline W6: 2773. Reportado: 2827. Medido: **2827 passed**.
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` + PLAN §W7/§W9
> (enmendado). SPEC histórica NO normativa. W1–W6 congelados.
> **0 ediciones. 0 commits. 0 W8.**

## 1. Raw verdict

**VERDE.** F-W7-01, F-W7-02 (por split) y F-W7-03 cerrados. Planners reales puros y
registrados; `PLAN≠APPLY` real; APPLY legacy sin drift semántico; reanudación A/B/C sin LLM
ni APPLY de negocio. 0 Critical, 0 Moderate. Minor preservados (hardening/metodología).

## 2. F-W7-01 — retry idempotente (CLOSED)

`_producir_por_seq` usa `recover_effect` (autoridad única W3/W4): `APPLIED`⇒no escribe;
`NOT_APPLIED`⇒replay; `UNDECIDABLE/INTEGRITY/CORRUPTION`⇒fail-closed. `ejecutar_invocacion`
sólo inscribe `S.tool_result` si no está enclavado en su `tool_result_effect_seq` (y verifica
su `identidad`). No usa `producir_efecto` ciego.

Probe A (éxito + retry):

```
S.tool_call 1 → 1 · S.tool_result 1 → 1 · N 1 → 1 · bytes iguales · sin excepción post-escritura
```

## 3. F-W7-02 — split W7/W9 (CLOSED)

Ver §5–§10 (planners/registro) y §23 (PLAN). W7 posee extracción PLAN≠APPLY + planners puros +
registro interno + tests de pureza/determinismo. W9 posee routing productivo `ctx.tx`/JOIN,
APPLY por coordinator, migración legacy y auditoría final de writers. **No** queda como
re-scope pendiente: la parte PLAN está implementada y probada.

## 4. F-W7-03 — reanudación (CLOSED)

`reanudar_invocaciones(planificadores)` continúa las invocaciones del batch sin plan, en orden
de ordinal, con el planner puro, sin LLM. Probe O: batch de 3, sólo plan A durable ⇒
`reanudar_invocaciones(reg)` deja planes `[0,1,2]` y 3 `tool_call`/3 `tool_result`/3 `N`.
Sin registro (probe P): `tool_plans=[]`, batch intacto (1 invocación), `effects_enrolled=0`.

## 5. Consecuencia planner

`consecuencia.py::planificar_consecuencia` + `_calcular_resolver_caida`. Puro (AST sin
writers/APPLY; probe D árbol intacto). Determinista (probe E: `p1==p2`). Registrado como
`consecuencia.resolver_caida`.

## 6. Exploración planner

`exploracion.py::planificar_exploracion` + `_calcular_resolver_accion`. Puro y determinista.
Con ficha a 0 HP la tool correctamente devuelve `ok=False` sin efecto de dominio (probe E:
`ok=False`, 0 entradas) — comportamiento heredado, no un fallo del planner.

## 7. Tirada de habilidad planner

`exploracion.py::planificar_tirada_habilidad` + `_calcular_tirada_habilidad`. Inclusión
justificada: es la segunda tool real de `exploracion.py` extraída por el mismo refactor, no
scope creep. Determinista con `semilla` explícita (contrato de la tool de dados): misma
semilla ⇒ mismo plan; semilla distinta ⇒ distinto resultado (probe `E_seed_differs=true`).
Sin `random` global ajeno al contrato: usa `dados`/`_tirar_d20_con_modificador(semilla=...)`.

## 8. Escena planner

`escena.py::planificar_escena` + `_calcular_transicionar`. Puro y determinista. Con 0 HP
`ok=False` sin efecto (probe E). El guard W6 de `transicion_escena` vive en `narrativa.py`
(no tocado); su ownership no se reabre.

## 9. RegistroPlanificadores real

`herramientas/planificadores.py::crear_registro_planificadores(gestor_estado)` registra las
cuatro tools en el `RegistroPlanificadores` **interno**. No usa `RegistroHerramientas` ni
`seleccion_tools` (audit `test_registro_interno_no_es_capability_gate`). Unknown ⇒
fail-closed (probe Q). No es registry público W8b.

## 10. Pureza

Auditoría AST (`test_planificadores_reales_no_escriben_ni_ejecutan_apply`): para
`planificar_*` y `_calcular_*` reales prohíbe `registrar_entrada`, `escribir_bytes_*`,
`write_text/bytes`, `open`, `publicar/producir/ejecutar_efecto*`, `guardar_*`, `uuid4`.
Probe D: ejecutar los 4 planners no altera el árbol de ficheros (0 writes; 0 S/N/E/CREATE).
0 productores W6; 0 APPLY de negocio.

## 11. Determinismo

Probe E: misma `Invocacion` + mismo `ContextoPlanificacion` (con `timestamp` determinista) ⇒
`p1 == p2` para los cuatro. El `id`/`timestamp`/`sesion_id` de la entrada se derivan de
`invocation_id`+`ctx` (`plan_desde_calculo`), nunca de `uuid4`/reloj.

## 12. PLAN ≠ APPLY

Cada `ejecutar` legacy delega en `_calcular_*` puro y luego aplica (escribe la `N`). El
planner llama al mismo `_calcular_*` sin escribir. `planificar_*` no llama a `ejecutar`;
`ejecutar` productivo no se ha redirigido al coordinator (W9).

## 13. APPLY equivalence / refactor

Diff semántico AST `git show HEAD:<tool>.ejecutar` vs `_calcular_*` (normalizando
`self.gestor_estado`→`gestor_estado`, quitando la llamada `registrar_entrada`, y deshaciendo
el envoltorio de retorno): **cuerpo idéntico** salvo esas tres transformaciones. Sin cambios
de decisiones, cálculos, mensajes, orden de efectos ni errores. Tests históricos de las tools:
400 verdes (consecuencia/exploracion/tirada/escena).

## 14. Recovery A/B/C

Probe O (ver §4). Planes finales `[0,1,2]`; orden y cardinalidad intactos.

## 15. No LLM

`reanudar_invocaciones` y los planners no importan/us an el cliente LLM; la planificación usa
`RegistroPlanificadores` puro. `test_reanudar_usa_planner_real_sin_llm_y_sin_ejecutar_tool`.

## 16. No APPLY

El planner no construye/ejecuta la tool; la recovery materializa los efectos pre-sellados por
el coordinator (W6), no `Tool.ejecutar`. Test monkeypatchea `_ToolResolverCaida.ejecutar` para
lanzar si se llamara.

## 17. Semantic divergence

Probe R: mismo `invocation_id`/args/resultado con dominio distinto ⇒ fail-closed; el plan
durable no se sobrescribe (`_mismo_plan_semantico` compara dominio, `model_tool_call_id` y
bytes de `S.tool_call`).

## 18. Empty batch

Probe S: `publicar_tool_batch` con `invocaciones=[]` ⇒ fail-closed, sin batch durable.

## 19. Result recipe

La receta de `S.tool_result` se preserva (bytes pre-sellados, `after_state=None`); se inscribe
sólo tras el `APPLIED` del `S.tool_call` y se materializa exactamente una vez. Probe B:
crash con tool_call+dominio APPLIED / result ausente ⇒ retry produce result 0→1 sin duplicar
tool_call (1→1) ni N (1→1).

## 20. No prefix future / no virtual stream

Guard W6-m-02 vigente: publicar el plan de la 2.ª invocación con el `S.tool_call` de la 1.ª sin
`APPLIED` ⇒ `ErrorPrepareIlegal` (`test_no_segundo_intent_s_antes_de_applied`). La receta no
construye `after_state` de prefijo futuro; no hay concatenación especulativa.

## 21. effect_seq

W7 no crea autoridad paralela: `effect_seq` sale de `U.effects_enrolled` (W4); el plan sólo
anticipa `effect_seq_base`/`efectos_previstos`/`tool_result_effect_seq` y la inscripción real
viene del coordinator. Probe O: efectos contiguos. `validar_U` verde sobre el estado con plan.

## 22. CURRENT

`_publicar_unidad` exige el durable vigente; snapshot stale ⇒ `ErrorUnidadDesincronizada`, 0
writes (`test_publicacion_stale_no_escribe`). Sin regresión.

## 23. PLAN amendment

`doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`: +17 líneas, dos bloques
«Split W7/W9 (clarificación de ownership, NO cambio del kernel)» en §W7 y §W9. §W7 = extracción
PLAN≠APPLY + registry + pureza/determinismo. §W9 = conexión al flujo real, `ctx.tx`/JOIN,
APPLY por coordinator, migración/eliminación del bypass legacy, auditoría final de writers.
No reordena waves; no cambia kernel; no mueve W8a/W8b.

## 24. W8/W9 boundaries

0 W8a (sin FASE 0/`validar_argumentos_herramienta`). 0 W8b (`PUBLIC`/`INTERNAL`/capacidad
sólo en docstrings; sin registry de exposición). 0 `agente.py`/`bucle.py` (siguen
`ctx=None`; `agente.py:270` intacto). 0 main-loop. 0 startup. 0 W10. W3/W5
(`atribucion.py`, `commit.py`, `reconciliacion.py`, `transicion.py`) sin cambios.

## 25. Remaining Minors (preservados)

1. ≤1 efecto de dominio `APPEND_BACKED` (N) por invocación — fail-closed (capacidad general
   de la lista kernel a W8/W9).
2. `PlanInvocacion.bindings` muerto / schema W1b sin `bindings` directos.
3. Crash harness in-process (el externo W0b se reserva a W13).
4. Bypass del registry por la API de bajo nivel (`publicar_invocacion_planificada` acepta un
   `PlanInvocacion` construido a mano).

Ninguno es Critical/Moderate; sin churn.

## 26. Gates (reales)

```
W7     54 passed
W6     85 passed
W5     85 passed
W4     72 passed
W3    144 passed
W2    116 passed
W1     56 passed
W0b    31 passed
audit   7 passed
ruff check src tests scripts        → All checks passed!
ruff format --check src tests scripts → 255 files already formatted
mypy src/dm_agent                   → Success: no issues found in 83 source files
check_linea_base / check_perfil     → ✓ / ✓
pytest -q                           → 2827 passed
```

## 27. Critical

Ninguno.

## 28. Moderate

Ninguno.

## 29. Minor

Los cuatro de §25.

## 30. Final verdict

**APROBADO.** F-W7-01 CLOSED; F-W7-02 CLOSED por split W7/W9; F-W7-03 CLOSED. Planners reales
puros y registrados; `PLAN≠APPLY` real; APPLY legacy sin drift; reanudación A/B/C sin LLM;
0 duplicate effect; 0 future-prefix/virtual-stream; 0 W8a/W8b/main-loop/startup; 0 Critical;
0 Moderate. Listo para commit W7 (que el operador decidirá).
