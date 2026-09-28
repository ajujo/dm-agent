# VERIFICACIÓN W7 — F-W7-02 RESUELTO POR SPLIT W7/W9 (micro-review)

> HEAD: `31147b60824cdfb9f8afd1f77b4a4903d26531df` (W7 **sin commit**).
> Review origen: ROJO; correcciones F-W7-01/F-W7-03 + split parcial F-W7-02.
> Autoridad: kernel R1-05 + PLAN §W7/§W9 (enmendado). W1–W6 congelados.
> Alcance: micro-review de pure planners, registro, PLAN≠APPLY, recovery con planners,
> split, 0 side effects y 0 W9.

## 1. Veredicto

**VERDE.** F-W7-01 cerrado, F-W7-02 cerrado por split W7/W9, F-W7-03 cerrado.
0 Critical / 0 Moderate conocidos. 0 W8a/W8b/main-loop/startup. Pendiente tu aprobación
para commit.

## 2. Micro-review (7 puntos)

| punto | resultado |
|---|---|
| pure planners reales | ✅ `planificar_consecuencia`, `planificar_exploracion`, `planificar_tirada_habilidad`, `planificar_escena` + `_calcular_*` verificados puros por AST (sin writes/APPLY/uuid4/reloj) |
| RegistroPlanificadores real | ✅ `herramientas/planificadores.py::crear_registro_planificadores(gestor_estado)` registra las 4 tools; unknown fail-closed; no usa el registry público ni expone tools |
| PLAN ≠ APPLY | ✅ `ejecutar` delega en `_calcular_*` puro y aplica; el planner usa el mismo cálculo sin escribir (legacy behavior preservado: tool tests 400 verdes) |
| recovery parcial con planners | ✅ `reanudar_invocaciones(reg)` continúa el batch sin plan, sin LLM; `test_reanudar_usa_planner_real_sin_llm_y_sin_ejecutar_tool` |
| split W7/W9 | ✅ PLAN §W7/§W9 enmendado (ownership); `ADJUDICACION-RESCOPE-F-W7-02-W9.md` actualizado a split parcial |
| 0 side effects | ✅ `test_planificadores_no_escriben_en_disco` (árbol intacto) + AST audit |
| 0 W9 integration | ✅ `agente.py`/`bucle.py` sin cambios; `agente.py:270` sigue `ctx=None`; las tools no importan `estado.coordinador` |

## 3. F-W7-02 — resolución por split

- **W7 (implementado):** extracción PLAN≠APPLY de las tools reales, planners puros,
  registro interno, tests de pureza/determinismo, y recovery capaz de continuar el batch
  con esos planners sin LLM ni APPLY de negocio.
- **W9 (diferido, explícito):** conexión de los planners al flujo real, `agente.py`
  `ctx.tx`/JOIN, routing del APPLY por el coordinator, migración/eliminación del bypass
  legacy, auditoría final de writers productivos conectados.

## 4. Ficheros tocados

Modificados (rastreados):
- `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (plan amendment §W7/§W9).
- `src/dm_agent/estado/coordinador.py` (F-W7-01 idempotencia + F-W7-03 continuación).
- `src/dm_agent/herramientas/consecuencia.py`, `exploracion.py`, `escena.py` (extracción PLAN≠APPLY).

Nuevos:
- `src/dm_agent/estado/planificacion.py` (seam puro W7, ya existente; `plan_desde_calculo` + `timestamp`).
- `src/dm_agent/herramientas/planificadores.py` (registro interno real).
- `tests/test_planificadores_reales.py` (nuevo, 7 tests).
- `tests/test_auditoria_writers_directos.py` (+2 tests W7).
- `tests/test_tool_planning.py`, `test_tool_plan_recovery.py`, `test_tool_plan_crash.py`
  (correcciones F-W7-01/F-W7-03 y minors).

Sin tocar: `agente.py`, `bucle.py`, `atribucion.py`, `commit.py`, `transicion.py`,
`reconciliacion.py`, `tests/_regreso/linea_base.jsonl`.

## 5. Tests añadidos/actualizados

- `test_planificadores_reales.py`: pureza+determinismo de los 4 planners; 0 escrituras;
  registro de las 4 tools; unknown fail-closed; recovery con planner real sin LLM ni
  ejecución de la tool.
- `test_auditoria_writers_directos.py`: AST de que `planificar_*`/`_calcular_*` reales no
  escriben ni llaman a APPLY; el registro interno no usa el registry público.
- `test_tool_plan_crash.py`: doble `ejecutar_invocacion` (0 bytes nuevos) y crash parcial
  + retry sin duplicación.
- `test_tool_planning.py`: dominio divergente fail-closed; batch vacío fail-closed.
- `test_tool_plan_recovery.py`: `reanudar_invocaciones(reg)` continúa el batch; sin registro
  no inventa planes.

## 6. Diffstat

```
 doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md |  17 +
 src/dm_agent/estado/coordinador.py                          | 664 +++++++++-
 src/dm_agent/herramientas/consecuencia.py                   | 278 +++--
 src/dm_agent/herramientas/escena.py                         | 322 +++--
 src/dm_agent/herramientas/exploracion.py                    | 473 ++++---
 5 files changed, 1290 insertions(+), 464 deletions(-)
```

(El gran diff de las tools es el movimiento del cuerpo de `ejecutar` a `_calcular_*` +
delegación; comportamiento legacy preservado y verificado por sus tests.)

## 7. Gates (reales)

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

## 8. Deviations / notas

- El split W7/W9 queda documentado en el PLAN como **clarificación de ownership** (no kernel).
- `planificar_tirada_habilidad` es determinista sólo con `semilla` (contrato propio de la
  tool de dados); sin semilla el plan captura el roll una vez, como exige el kernel.
- Sin nuevas autoridades paralelas: `_producir_por_seq` reutiliza `recover_effect`; los
  planners reutilizan el cálculo existente.

## 9. Cierre

W7 queda verde y listo para micro-closure final. **No commit** hasta tu aprobación.
