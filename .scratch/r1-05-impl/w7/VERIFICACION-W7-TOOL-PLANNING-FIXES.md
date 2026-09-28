# VERIFICACIÓN W7 — CORRECCIONES POST-REVIEW (F-W7-01 / F-W7-03 / MINOR)

> HEAD: `31147b60824cdfb9f8afd1f77b4a4903d26531df` (W7 **sin commit**).
> Review origen: `.scratch/r1-05-impl/w7/VERIFICACION-SOL-TOOL-PLANNING-REVIEW-W7.md` (ROJO).
> Autoridad: kernel R1-05 + PLAN §W7. W1–W6 congelados.
> Objetivo: W7 aprobable con **0 Critical y 0 Moderate**.

## 1. Veredicto

**VERDE condicionado a la ratificación del re-scope de F-W7-02 (ver §4).**
- F-W7-01 (CRITICAL/BLOCKER): **corregido** (idempotencia física demostrada).
- F-W7-03 (MODERATE): **corregido** (continuación de recovery vía planners puros, sin LLM).
- F-W7-02 (MODERATE): **re-scopeado formalmente a W9** (prerequisito W7 entregado);
  ver `ADJUDICACION-RESCOPE-F-W7-02-W9.md`.
- MINOR priorizados: `_mismo_plan_semantico` y batch vacío **cerrados**.

## 2. F-W7-01 — `ejecutar_invocacion` idempotente/recovery-aware (corregido)

**Causa raíz.** `_producir_por_seq` llamaba `producir_efecto` (ejecuta el writer físico
**antes** de re-adjudicar), de modo que un segundo `ejecutar_invocacion` volvía a escribir
`S.tool_call`.

**Corrección mínima.** `_producir_por_seq` ahora delega en `recover_effect` (autoridad única
W3/W4): `APPLIED` ⇒ no escribe; `NOT_APPLIED` ⇒ replay exacto; `UNDECIDABLE`/`INTEGRITY_ERROR`/
`CORRUPTION` ⇒ fail-closed. `ejecutar_invocacion` sólo inscribe `S.tool_result` si aún no está
enclavado en `tool_result_effect_seq` (y exige que su `identidad` case). No se introduce una
autoridad paralela: se reutiliza la recuperación normativa.

**Reproducción antes/después** (probe read-only `/tmp/probe_blocker.py`):

```
ANTES  S1: S.tool_call 1 -> 2 al segundo ejecutar_invocacion (ErrorPublicacionUnidad tras escribir)
ANTES  S2: crash parcial + retry: S.tool_call 1 -> 2
DESPUÉS S1: S.tool_call 1 -> 1, sin excepción
DESPUÉS S2: S.tool_call 1 -> 1, N 1 -> 1, result 0 -> 1
```

**Tests añadidos** (`tests/test_tool_plan_crash.py`):
- `test_ejecutar_invocacion_doble_no_duplica`: segunda ejecución ⇒ 0 bytes nuevos en `S` y `N`.
- `test_ejecutar_invocacion_tras_crash_parcial_no_duplica`: tool_call+dominio APPLIED /
  result pendiente ⇒ el retry normal materializa sólo el resultado, sin duplicar.

## 3. F-W7-03 — recovery continúa las invocaciones sin plan (corregido)

`CoordinadorUnidad.reanudar_invocaciones(planificadores=None)`:
1. re-adjudica los efectos ya inscritos (idempotente);
2. persiste los resultados pendientes desde la receta del plan;
3. **si se aporta un `RegistroPlanificadores` puro**, continúa las invocaciones del batch sin
   plan, en orden de `ordinal`: planifica (sin LLM), publica y materializa.

No es un mini-loop de W9: no llama al LLM ni a tools de negocio; sólo materializa efectos
pre-sellados y usa el seam puro de W7. Sin registro, el paso 3 es no-op y el batch durable
conserva lista/orden (W9 lo continuará).

**Tests añadidos** (`tests/test_tool_plan_recovery.py`):
- `test_reanudar_con_planificadores_continua_batch`: batch de 3 sin plan ⇒ `[0,1,2]`, 3
  tool_call/3 tool_result/3 N, `effect_seq` contiguo, idempotente.
- `test_reanudar_sin_planificadores_no_continua`: sin registro no inventa planes; batch intacto.

## 4. F-W7-02 — re-scope a W9

Ver `ADJUDICACION-RESCOPE-F-W7-02-W9.md`. Motivo: el refactor «aplicación por el coordinator
cuando hay `ctx.tx`» y la auditoría «todos los writers reales pasan por el plan» dependen del
`ctx.tx`/JOIN que introduce W9 (`agente.py: responder recibe ctx.tx`; hoy `agente.py:270`
despacha con `ctx=None`). Implementarlo en W7 sería código muerto o adelanto de W9. W7 entrega
el prerequisito: seam puro + publicación/ejecución durables. Requiere ratificación y enmienda
del PLAN §W7→§W9.

## 5. MINOR cerrados / documentados

- **Cerrado** `_mismo_plan_semantico` (F-W7-04): ahora compara `model_tool_call_id`, los bytes
  exactos de `S.tool_call` y el contenido de los efectos de dominio ya enclavados. Un retry con
  dominio divergente ⇒ fail-closed (probe P5b antes «silent-success» → ahora fail-closed).
  Test: `test_plan_dominio_divergente_fail_closed`.
- **Cerrado** batch vacío (F-W7-07): `publicar_tool_batch` rechaza `invocaciones == []`.
  Test: `test_batch_vacio_fail_closed`.
- **Documentados** (no amplían W7): D-W7-02 (límite ≤1 N, fail-closed; capacidad general a
  W8/W9), `PlanInvocacion.bindings` muerto / `bindings` ausente en el schema W1b, D-W7-04
  (harness in-process), bypass del registry por la API de bajo nivel.

## 6. Ficheros tocados

- `src/dm_agent/estado/coordinador.py` (W7: `_producir_por_seq`, `ejecutar_invocacion`,
  `reanudar_invocaciones`, `publicar_tool_batch`, `_mismo_plan_semantico`, imports).
- `tests/test_tool_planning.py` (+2), `tests/test_tool_plan_recovery.py` (+2),
  `tests/test_tool_plan_crash.py` (+2).
- `.scratch/r1-05-impl/w7/*.md` (evidencia: este informe + adjudicación).
- **Sin tocar** `atribucion.py`, `commit.py`, `transicion.py`, `reconciliacion.py`,
  `tests/_regreso/linea_base.jsonl`, ni W1/W2/W3/W5 schemas/código.

## 7. Diffstat

```
src/dm_agent/estado/coordinador.py | 661 ++++++++++++++++++++++++++++++++++++-  (+652 / -9)
```

Nuevos (untracked): `src/dm_agent/estado/planificacion.py`, 5 ficheros de test, evidencia.

## 8. Gates (reales)

```
W7     45 passed
W6     85 passed
W5     85 passed
W4     72 passed
W3    144 passed
W2    116 passed
W1     56 passed
W0b    31 passed
audit   5 passed
ruff check src tests scripts        → All checks passed!
ruff format --check src tests scripts → 253 files already formatted
mypy src/dm_agent                   → Success: no issues found in 82 source files
check_linea_base                    → ✓ contrato de regresión válido
check_perfil                        → ✓ configuración válida
pytest -q                           → 2818 passed
```

## 9. Autorreview post-fix

| punto | resultado |
|---|---|
| idempotencia física | ✅ doble ejecución ⇒ 0 bytes; probe + test |
| no duplicación S.tool_call / N / S.tool_result | ✅ probes S1/S2 + tests |
| effect_seq | ✅ contiguo, una sola autoridad (`effects_enrolled`) |
| CURRENT/bindings | ✅ stale/wrong tx fail-closed |
| no future-prefix / no virtual stream | ✅ P10; receta sin `after_state` |
| PLAN≠APPLY | ✅ capa pura; seam; tool extraction re-scopeada a W9 |
| boundaries W8/W9/W10/W11 | ✅ 0 cambios fuera de W7 |

## 10. Veredicto de cierre

Con F-W7-01 y F-W7-03 corregidos, los MINOR priorizados cerrados y F-W7-02 formalmente
re-scopeado a W9 (prerequisito entregado), **W7 queda aprobable** una vez ratificado el
re-scope. **No se hace commit** hasta la aprobación del resumen final.
