# ADJUDICACIÓN CORRECCIÓN — D-W9-03-F1 + M1-M4 (post Closure Review Sol)

> Foco único: D-W9-03-F1 (`appends_diferidos`) + Minor M1-M4. Sin reabrir arquitectura,
> sin commit, sin W9 final closure, sin W10. HEAD `9c68eee909dadd4765f325e657ff3f1604eadb29`.
> Review de partida (no editado): `VERIFICACION-SOL-D-W9-03-CLOSURE-REVIEW.md` (ROJO, 1 Moderate, 4 Minor).

## 0. Decisión de contrato

`appends_diferidos` se **formaliza** como parte del contrato durable **v2** de
`ToolInvocationPlan`. No se elimina: no existe otra autoridad durable reutilizable
(detalle en `ADJUDICACION-APPENDS-DIFERIDOS.md`). No hay segundo schema object, journal,
`version_schema`, identidad de efecto ni contador. `version_schema` permanece **2**.

## 1. Cambios aplicados

### Kernel (`doc/specs/2026-09-22-r1-05-kernel-normativo.md`)

- NK4.7-bis: el schema de `ToolInvocationPlan` incluye `appends_diferidos:
  list[EfectoPersistido]`; el flujo normativo define la materialización una-a-una sin
  recomputar; regla dura 9 (NO FUTURE PREFIX, una sola autoridad por fase).
- NK12.2 f-quater: cláusula de validación de `appends_diferidos` (membresía, unicidad,
  writer, binding, target/campaña, bytes, orden, huérfanos, coincidencia con materializado).

### PLAN (`doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`)

- §W9: nota **D-W9-03 — APPEND diferido** (efectos_previstos = TODOS los efectos;
  `appends_diferidos` sólo para los que no pueden inscribir INTENT; recovery sin
  recomputar; 19 waves, 0 W9-bis).

### Producto

- `src/dm_agent/estado/validador_u.py`: `_validar_appends_diferidos` (validación completa
  A-N) y `_mismatch_receta_efecto` (receta vs efecto materializado); reclamación global de
  `effect_seq` entre invocaciones; `WRITER_APPEND_N`.
- `src/dm_agent/estado/coordinador.py` (`_mismo_plan_semantico`): comparación campo a campo
  de la receta diferida (writer, target/artefacto dentro de `campañas/<campaña>/`, bytes,
  payload, orden, pertenencia a `efectos_previstos`, unicidad).
- `src/dm_agent/esquemas/unidad.py`: docstring del campo referido a NK4.7-bis regla 9.
- `src/dm_agent/nucleo/turno_durable.py` (M1): textos obsoletos corregidos (ya no dicen
  «W7 sólo migró cuatro tools» ni «D-W9-03 OPEN»).

### Tests

- `tests/test_w9_appends_diferidos.py` (nuevo, 23): roundtrip v2, default `[]`, probes de
  `validar_U` (duplicado, fuera de rango, cross-campaña, membership, colisión entre
  invocaciones, receta materializada divergente, orden), mutaciones de retry (writer/target/
  payload/bytes/effect_seq y contenido distinto), `_batch_completo`, E2E real
  `sesion.cerrar_texto` (normal + recovery + ventanas de crash A/B), UNDECIDABLE de dominio.
- `tests/test_auditoria_writers_directos.py` (M3): audit AST ampliado a
  `planificadores_dominio.py` y a funciones `plan_*`/`transicion_*`; prohibidas `ejecutar`/
  `dispatch`.

## 2. Probes de la Closure Review (reproducidos)

```
BASELINE                                    validar_U: True  CLASE_A
recipe duplicada (effect_seq repetido)       validar_U: False
recipe effect_seq=9999                       validar_U: False
recipe target → otra campaña                 validar_U: False
efectos_previstos sin el seq diferido        validar_U: False
```

Tests permanentes en `tests/test_w9_appends_diferidos.py`.

## 3. Sensibilidad S13-S18 (copia aislada `/tmp/r1-05-f1-sens`, restaurada y verificada)

| id | mutación | test | resultado |
|---|---|---|---|
| S13 | `_mismo_plan_semantico` ignora recetas diferidas | `test_retry_contenido_deferred_distinto_fail_closed` | **1 failed** |
| S14 | `_batch_completo` ignora `efectos_previstos` | `test_batch_completo_no_ignora_efecto_previsto_pendiente` | **1 failed** |
| S15 | `reanudar_invocaciones` ignora recetas diferidas | `test_e2e_sesion_cerrar_texto_dos_n` | **1 failed** |
| S16 | `validar_U` no comprueba campaign target | `test_validar_u_rechaza_target_fuera_de_campana` | **1 failed** |
| S17 | `validar_U` no comprueba membership | `test_validar_u_rechaza_membership_ausente` | **1 failed** |
| S18 | `validar_U` acepta receta duplicada | `test_validar_u_rechaza_effect_seq_duplicado` | **1 failed** |

Cada caso: `RESTAURADO_OK` (fichero idéntico al original del repo tras la mutación).
Script: `/tmp/r1-05-f1-sens/run_sensitivity.sh` (fuera del repo).

## 4. Gates (reales)

```
ruff check src tests scripts           → All checks passed!
ruff format --check src tests scripts  → 283 files already formatted
mypy src/dm_agent                      → Success: no issues found in 88 source files
python scripts/check_linea_base.py     → ✓
python scripts/check_perfil.py         → ✓
pytest -q                              → 3050 passed (baseline 3027 + 23 nuevos)
```

## 5. Focal

```
tests/test_w9_appends_diferidos.py                23 passed
tests/test_w6_domain_transition.py               15 passed
tests/test_w9_tool_coverage.py                    3 passed
tests/test_w9_planificadores_append_llm.py         8 passed
tests/test_auditoria_writers_directos.py           8 passed
tests/test_kernel_f08_consistency.py               3 passed
tests/test_tool_multi_batch.py                    27 passed
```

## 6. Finding table

| finding | estado | evidencia |
|---|---|---|
| **D-W9-03-F1** `appends_diferidos` durable fuera de contrato/`validar_U` | **CLOSED** | kernel/PLAN + `_validar_appends_diferidos` + probes y S13-S18 |
| **M1** textos obsoletos | **CLOSED** | `turno_durable.py` corregido |
| **M2** E2E + UNDECIDABLE | **CLOSED** | `test_e2e_sesion_cerrar_texto_dos_n`, `test_e2e_normal_deferred_materializa_y_result`, `test_recovery_inscribe_deferred_tras_primer_aplicado`, `test_dominio_undecidable_no_escribe` |
| **M3** alcance audit AST de pureza | **CLOSED** | audit ampliado a `planificadores_dominio.py` + `plan_*`/`transicion_*` |
| **M4** sensibilidad S14/S15 (+S13/S16/S17/S18) | **CLOSED** | tabla §3, RED y restaurado |
## 7. Conservación de evidencia

`VERIFICACION-SOL-D-W9-03-CLOSURE-REVIEW.md` **no** se editó (queda como registro ROJO).
Sin commit.
