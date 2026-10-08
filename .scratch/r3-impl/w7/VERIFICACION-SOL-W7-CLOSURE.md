# VERIFICACION-SOL-W7-CLOSURE — Revisión de cierre de F1 (APPLIED-only)

- **Rol:** reviewer adversarial de cierre · **Modelo:** GPT-5.6 Sol (thinking high) · **Contexto:** fresco, sin fallback.
- **Modo:** CLOSURE REVIEW ONLY. 0 ediciones de producto/tests/plan, 0 correcciones, 0 staging, 0 commit. Único artefacto: este fichero.
- **Base:** `8b22eda84c0630ec593ce3e0a0cc2015b2541a84` · `~/Lab/Workspace/dm-agent-r3-w7` · rama `r3-w7`.
- **Objeto:** cierre de F1 (MODERATE) tras `CORRECCION-W7-F1.md`.

---

## 0 — Preflight

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `8b22eda84c0630ec593ce3e0a0cc2015b2541a84` (== base) ✅ |
| branch | `r3-w7` ✅ |
| staged | 0 ✅ |
| commit | ninguno ✅ |
| `PYTHONPATH=src`; `dm_agent.__file__` | `.../dm-agent-r3-w7/src/dm_agent/__init__.py` ✅ |
| `VERIFICACION-SOL-W7.md` | intacto; contiene `R3-W7 SOL REVIEW — REJECT` ✅ |

## 1 — Pregunta primaria

**¿El helper exige APPLIED en la MISMA invocación, sin tocar `gate_completitud`, la autoridad
única, el escritor del COMMIT ni la recuperación R1? → SÍ.**

`personaje_seleccionado_aplicado(u)` construye `effect_seq → estado` con `efectos_de(u)`
(estado normativo de `U`, sin bandera paralela), y acepta un plan `personaje.seleccionar` solo
si **sus** efectos —`S.tool_call` en `effect_seq_base`, `efectos_previstos` y `S.tool_result` en
`tool_result_effect_seq`— están `APPLIED`. Entre elegibles elige el de mayor `effect_seq_base`.
`gate_completitud` no se tocó.

## 2 — Alcance de la corrección

- Producto: `src/dm_agent/estado/coordinador.py` (`personaje_seleccionado_aplicado` +
  `efectos_de` import). Sin cambios en `personaje.seleccionar`, planner, routing, precedencia,
  `M`, `obtener_activo`, `gate_completitud`, tablas de escritores ni `FAMILIAS_MUTANTES`.
- Tests: `tests/test_seleccion_personaje.py` (17 → 24). Docs: `CORRECCION-W7-F1.md`,
  `ACTIVE-PRECEDENCE-MATRIX.md`, `SELECTION-RECOVERY-MATRIX.md`. `VERIFICACION-SOL-W7.md`
  preservado.

## 3 — Elegibilidad (sonda real)

| Estado | Helper | Esperado |
|---|---|---|
| Plan durable, sin APPLIED | `None` | `None` ✅ |
| `S.tool_call` INTENT | `None` | `None` ✅ |
| APPLIED antigua + INTENT nueva | `pj_a` | APPLIED antigua ✅ |
| APPLIED antigua + APPLIED nueva | `pj_b` | nueva ✅ |
| Sin selección | `None` | `None` ✅ |
| APPLIED completa | `personaje_id` | ✅ |

- **Misma invocación:** los `effect_seq` comprobados se toman del propio `plan`; no hay
  combinación de args de A con estado de B.
- **Invocación parcial** (`S.tool_call` APPLIED, `S.tool_result` INTENT/ausente, o un
  `efectos_previstos` INTENT) ⇒ no elegible (`all(...)` sobre los tres conjuntos del mismo plan).
- **Clave de orden:** `effect_seq_base` entre elegibles; es el orden total de efectos de `U`, no
  el orden de lista/mtime/resultado.
- **Malformado:** `personaje_id` ausente/vacío en un plan elegible ⇒ `ErrorTargetIncoherente`.

## 4 — Distinción con `gate_completitud`

El helper deriva de la operación APPLIED. Que `preparar_commit` siga **bloqueando** el COMMIT
cuando existe una invocación INTENT (plan B incompleto) es correcto y **no se ha "arreglado"**:
`gate_completitud` sigue siendo load-bearing e independiente. La corrección solo evita que el
plan INTENT se trate como fuente de selección.

## 5 — Sin regresión en lo aprobado

- Precedencia `APPLIED selection > combat > predecessor > unique > None` intacta.
- Autoridad durable única `M.personaje_activo_id`; sin fichero/caché/bandera nueva.
- Sin escritor directo de `M` (corrección no añadió ninguno); `gate_completitud` sin diff.
- `obtener_activo` sigue `M` confirmado only: `None` con plan pendiente, `None` con selección
  APPLIED sin COMMIT, `pj_b` tras COMMIT.
- M v3 (`version_schema=3`, `escena_actual`/`capitulo_id`, I-M1) preservado; Ficha byte-estable;
  wrong-campaign/missing fallan pre-APPLIED; H2 4+4+4; R2 sin acoplamiento.
- `FAMILIAS_MUTANTES`/tablas de escritores UNCHANGED.

## 6 — Recuperación

- `test_recuperacion_seleccion_converge_una_vez`: selección APPLIED + PREPARE (CLASE-B) sin
  confirmar ⇒ `commit_unidad` recupera y escribe `pj_a`; **un** evento `turno.confirmar`; segunda
  `reparar_r0_03` no-op. Una sola transición lógica, sin duplicado.
- `test_commit_ignora_plan_intent`: plan INTENT ⇒ `ErrorPrepareIlegal`, `M` intacta.
- Reutiliza `turno_pendiente.json`/`transicion_pendiente.json`; sin journal de selección.
- Sensibilidad F (duplicar el evento de recovery) ⇒ RED.

## 7 — Sensibilidad (A–H, copias aisladas `/tmp/w7f-sens`)

Control base **24 passed**; control final **24 passed**, sin residuo.

| A | B | C | D | E | F | G | H |
|---|---|---|---|---|---|---|---|
| 1F | 1F | 2F (auditoría) | 2F | 2F | 2F | 1 error | 2F |

## 8 — Corridas y calidad

| Suite | Resultado |
|---|---|
| W7 focal | **24 passed** |
| Selector | **111 passed** |
| W6 (`test_tools_personaje`) | **48 passed** |
| W4 focal | **50 passed** |
| R1 recovery | **101 passed** |
| R2 | **138 passed** |
| Auditoría + coverage | **73 passed** |
| Full (`PYTHONPATH=src pytest -q`) | **4054 passed** |

| Gate | Resultado |
|---|---|
| `ruff check` / `ruff format --check` | ✅ / ✅ 358 |
| `mypy src/dm_agent` | ✅ 112 |
| `check_perfil` / `check_linea_base` | ✅ / ✅ |

## 9 — Tabla de cierre

| Punto | Veredicto |
|---|---|
| IMPORT SOURCE | `…/dm-agent-r3-w7/src/dm_agent/__init__.py` |
| BASE | PASS |
| ORIGINAL REVIEW | PRESERVED |
| F1 | **CLOSED** |
| APPLIED-ONLY | **ENFORCED** |
| PLAN DURABLE | NOT SUFFICIENT |
| TOOL_CALL INTENT | NOT SUFFICIENT |
| PARTIAL INVOCATION | NOT SUFFICIENT |
| FULL APPLIED | ELIGIBLE |
| SAME INVOCATION | ENFORCED |
| OLDER APPLIED + NEWER INTENT | OLDER APPLIED |
| NEWER APPLIED | NEWER APPLIED |
| ORDER | SOUND |
| PRECEDENCE | S>C>P>U>None |
| ACTIVE AUTHORITY | M ONLY |
| DIRECT M WRITE | NO |
| gate_completitud | UNCHANGED |
| RECOVERY BEFORE APPLIED | SOUND |
| RECOVERY AFTER APPLIED | SOUND |
| SECOND RECOVERY | IDEMPOTENT |
| SAME EFFECT RETRY | IDEMPOTENT |
| obtener_activo PLAN | CONFIRMED M ONLY |
| obtener_activo INTENT | CONFIRMED M ONLY |
| obtener_activo APPLIED UNCOMMITTED | CONFIRMED M ONLY |
| AFTER COMMIT | NEW M ACTIVE |
| M VERSION | 3 |
| SCENE/CHAPTER | PRESERVED |
| I-M1 | PRESERVED |
| SENS A–H | ALL RED |
| W6 | NO REGRESSION |
| R2 | NO REGRESSION |
| FOCAL | 24 |
| FULL | 4054 |
| QUALITY | GREEN |
| STAGED | 0 |

## 10 — Veredicto

**R3-W7 SOL CLOSURE — APPROVED**

- **0 Critical · 0 Moderate**
- **F1: CLOSED** — la derivación exige APPLIED en la misma invocación; un plan durable/INTENT
  no es fuente de selección y no eclipsa a una APPLIED anterior.

```
APPLIED-ONLY: ENFORCED
PLAN DURABLE / S.tool_call INTENT / PARTIAL INVOCATION: NOT SUFFICIENT
FULL APPLIED: ELIGIBLE
SAME INVOCATION: ENFORCED
OLDER APPLIED + NEWER INTENT: OLDER APPLIED WINS
NEWER APPLIED: NEWER APPLIED WINS
PRECEDENCE: APPLIED selection > combat > predecessor > unique ficha > None
ACTIVE AUTHORITY: M.personaje_activo_id ONLY
DIRECT M WRITE: NO
gate_completitud: UNCHANGED
RECOVERY: SOUND   SECOND RECOVERY: IDEMPOTENT   SAME EFFECT RETRY: IDEMPOTENT
obtener_activo: CONFIRMED M ONLY UNTIL COMMIT
M VERSION: 3 PRESERVED   I-M1: PRESERVED
SENSITIVITY A-H: ALL RED
W6: NO REGRESSION   R2: NO REGRESSION
FOCAL: 24   FULL: 4054   QUALITY: GREEN
```

**READY TO COMMIT R3-W7.**

NO corrections made. Y PARA.
