# CORRECCION-W7-F1 — Cierre del blocker APPLIED-only (R3 W7)

- **Finding origen:** F1 (MODERATE) de `.scratch/r3-impl/w7/VERIFICACION-SOL-W7.md`
  (preservado sin editar).
- **Base/worktree:** `8b22eda84c0630ec593ce3e0a0cc2015b2541a84` · `~/Lab/Workspace/dm-agent-r3-w7` · rama `r3-w7`.
- **Modo:** corrección. Sin staging, sin commit. Revisión de cierre Sol a continuación.

## 1. Reproducción original (pre-corrección)

`personaje_seleccionado_aplicado(u)` filtraba `u.tool_plans` por `tool` y elegía
`max(effect_seq_base)` **sin comprobar el estado APPLIED**:

```
plan personaje.seleccionar→pj_new publicado (S.tool_call INTENT)
helper: pj_new                       # NO autorizado
```

El contrato (`ACTIVE-CHARACTER-CONTRACT-R3.md` §3.1) exige que la selección provenga de la
**operación APPLIED**.

## 2. Causa raíz

La derivación trataba la **durabilidad del plan** como elegibilidad. Un plan es durable desde
su publicación; sus efectos pueden seguir `INTENT`. `gate_completitud` bloqueaba el COMMIT
(por eso el impacto durable era nulo), pero la derivación no aplicaba la semántica APPLIED-only
que el contrato ubica en ella, y un plan `INTENT` más nuevo eclipsaba a uno `APPLIED` anterior.

## 3. Corrección

En `src/dm_agent/estado/coordinador.py::personaje_seleccionado_aplicado`:

- Se construye `effect_seq → estado` con `efectos_de(u)`.
- Un plan `personaje.seleccionar` es **elegible solo si** sus efectos de invocación
  —`S.tool_call` en `effect_seq_base`, `efectos_previstos` y `S.tool_result` en
  `tool_result_effect_seq`— están `APPLIED`.
- Entre elegibles se elige el de mayor `effect_seq_base` (orden total de efectos).
- Sin elegibles ⇒ `None` (la precedencia cae a combate/predecesor/única/`None`).
- `personaje_id` ausente/vacío en un plan elegible ⇒ `ErrorTargetIncoherente`.

No se crea estado paralelo ni bandera nueva: se usan los estados de efecto de R1-05. No se
relaja `gate_completitud`. No se toca la tool, el planner, la precedencia ni `obtener_activo`.

## 4. Contrato de elegibilidad

| Estado de la invocación de selección | Elegible | Resultado |
|---|---|---|
| Plan durable, `S.tool_call` INTENT | No | `None` (fallback) |
| `S.tool_call` APPLIED, `S.tool_result` no APPLIED | No | `None` |
| `efectos_previstos` no APPLIED | No | `None` |
| Invocación completa APPLIED | Sí | `personaje_id` |
| Varias APPLIED | — | la de mayor `effect_seq_base` |
| APPLIED antigua + INTENT nueva | — | gana la APPLIED antigua |
| APPLIED antigua + APPLIED nueva | — | gana la nueva |

## 5. Casos (tests)

| Caso | Test | Resultado |
|---|---|---|
| A/B plan-only/INTENT | `test_helper_plan_intent_no_es_elegible` | helper `None` |
| C APPLIED antigua + INTENT nueva | `test_helper_applied_anterior_gana_a_intent_nueva` | `pj_a` |
| D nueva APPLIED | `test_helper_applied_nueva_gana` | `pj_b` |
| E sin APPLIED | `test_helper_plan_intent_no_es_elegible` | `None` |
| COMMIT con INTENT | `test_commit_ignora_plan_intent` | `ErrorPrepareIlegal`, `M` intacta |
| H `obtener_activo` pendiente | `test_obtener_activo_no_ve_seleccion_pendiente` / `..._applied_sin_commit` | `None` antes, `pj_b` tras COMMIT |
| F recovery | `test_recuperacion_seleccion_converge_una_vez` | `M=pj_a`, 1 evento `turno.confirmar`, 2.ª recuperación no-op |

## 6. Sensibilidad (copias aisladas `/tmp/w7f-sens`)

Control base **24 passed**; control final **24 passed**, sin residuo.

| Mutante | Resultado |
|---|---|
| A selección baja de combate | **1 failed** |
| B única ficha sobre predecesor | **1 failed** |
| C `personaje.seleccionar` escribe `M` directo | **2 failed** (auditoría) |
| D sin check same-campaign | **2 failed** |
| E plan/INTENT tratado APPLIED | **2 failed** |
| F duplica evento de recovery | **2 failed** |
| G COMMIT emite v2 | **1 error** |
| H `obtener_activo` lee pendiente | **2 failed** |

Evidencia: `.scratch/r3-plan/evidencia/wave-7/sensibilidad.txt`.

## 7. Gates

| Suite | Resultado |
|---|---|
| W7 focal | **24 passed** |
| Selector | **111 passed** |
| W6/W5 `test_tools_personaje` | **48 passed** |
| W4 focal | **50 passed** |
| R1 recovery | **101 passed** |
| R2 (`guion` + `migracion_r1_06`) | **138 passed** |
| Auditoría + coverage | **73 passed** |
| Full (`PYTHONPATH=src pytest -q`) | **4054 passed** |

| Gate | Resultado |
|---|---|
| `ruff check` / `ruff format --check` | ✅ / ✅ 358 |
| `mypy src/dm_agent` | ✅ 112 |
| `check_perfil` / `check_linea_base` | ✅ / ✅ |
| `FAMILIAS_MUTANTES` / tablas de escritores | UNCHANGED |
| H2 | UNCHANGED |

## 8. Sin regresión en lo aprobado

Tool/planner, same-campaign, missing-character, precedencia, autoridad única `M`, sin escritor
directo, M v3, Ficha byte-estable, sin segunda familia, writer tables, H2, R2. `obtener_activo`
sigue siendo `M` confirmado only. `gate_completitud` intacto. `VERIFICACION-SOL-W7.md`
preservado como historia RED.
