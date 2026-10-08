# VERIFICACION-SOL-W7 — Revisión adversarial HIGH-RISK de la Wave 7 (R3)

- **Rol:** reviewer adversarial de implementación · **Modelo:** GPT-5.6 Sol (thinking high) · **Contexto:** fresco, sin fallback.
- **Modo:** REVIEW ONLY. 0 ediciones de producto/tests/plan, 0 correcciones, 0 staging, 0 commit. Único artefacto: este fichero.
- **Base:** `8b22eda84c0630ec593ce3e0a0cc2015b2541a84` · `~/Lab/Workspace/dm-agent-r3-w7` · rama `r3-w7`.

---

## 0 — Preflight

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `8b22eda84c0630ec593ce3e0a0cc2015b2541a84` (== base) ✅ |
| branch | `r3-w7` ✅ |
| staged | 0 ✅ |
| commit | ninguno ✅ |
| `PYTHONPATH=src`; `dm_agent.__file__` | `/home/ajujo/Lab/Workspace/dm-agent-r3-w7/src/dm_agent/__init__.py` ✅ |
| diff real | `estado/{commit,coordinador,validador_u}.py`, `herramientas/{personaje,planificadores}.py`, `nucleo/seleccion_tools.py`, 2 test files, `tests/test_seleccion_personaje.py` (nuevo) |

## 1 — Hallazgo

### F1 · MODERATE · La derivación no exige APPLIED (solo el plan durable)

**Autoridad.** `ACTIVE-CHARACTER-CONTRACT-R3.md` §3.1: `personaje_seleccionado` proviene de
«la operación **APPLIED** de la unidad». Cierre del plan: la representación concreta queda a
W7, pero la elegibilidad debe ser APPLIED. Prompt de revisión: «Do not accept … plan durable /
S.tool_call merely INTENT».

**Fichero/línea.** `src/dm_agent/estado/coordinador.py:3412`
(`personaje_seleccionado_aplicado`): selecciona entre `u.tool_plans` por `tool` y
`max(effect_seq_base)` **sin comprobar el estado APPLIED** de la invocación.

**Reproducción** (read-only, `PYTHONPATH=src:.`): unidad con `M.personaje_activo_id="pj_old"`,
fichas `pj_old`/`pj_new`, plan `personaje.seleccionar→pj_new` publicado pero **sin ejecutar**
(S.tool_call INTENT):

```
manual/helper personaje_seleccionado_aplicado (plan solo, sin APPLIED): pj_new
gate_completitud(COMPLETA + INTENT): False | efecto effect_seq=0 en 'INTENT' != APPLIED
preparar_commit: bloqueado (ErrorPrepareIlegal)
M.personaje_activo_id: pj_old
```

**Impacto.** El helper devuelve una selección **no APPLIED**. El contrato exige derivar de la
operación APPLIED. Consecuencias:
- Un plan **INTENT** más nuevo **eclipsa** a uno APPLIED más antiguo (item 15 del prompt): el
  COMMIT se **bloquea** en vez de usar el APPLIED anterior.
- La protección durable real no está en la derivación sino en `gate_completitud` (todos los
  efectos APPLIED) de `preparar_commit`/`commit_unidad`. La sonda confirma que **no se altera
  `M`** (no CRITICAL), pero la semántica APPLIED-only **no se aplica donde el contrato la
  ubica**.
- **Sensibilidad E ausente:** ningún test construye el estado INTENT para pinar que no gana.
  Tampoco hay tests específicos de recuperación de selección (F) ni de `obtener_activo` con
  selección pendiente (H); el prompt los marca como GAP.

**Corrección mínima.** En `personaje_seleccionado_aplicado`, considerar solo planes cuya
invocación esté APPLIED: localizar el efecto en `effect_seq_base` (S.tool_call) y
`tool_result_effect_seq`, exigir `estado == APPLIED`, y elegir el de mayor `effect_seq` entre
los APPLIED. Añadir tests: plan-INTENT no gana (E), recuperación idempotente (F),
`obtener_activo` con selección pendiente (H).

### LOW

- **L1 · orden por `effect_seq_base`.** Entre planes APPLIED, `max(effect_seq_base)` = última
  invocación publicada, que en `U` es el orden total de efectos; aceptable, pero el contrato
  hablaría del efecto APPLIED. Con F1 corregido (filtrar APPLIED) queda sound.
- **L2 · test gaps E/F/H** (parte de F1).
- **L3 · costura plan vs código.** El plan lista `nucleo/bucle.py`; el llamador real del
  COMMIT es `nucleo/turno_durable.py`, y el coordinador deriva la selección de `U`. No es
  defecto (contrato §4), pero se documenta.

## 2 — Resto de verificaciones

| # | Punto | Resultado |
|---|---|---|
| 3 | Tool `personaje.seleccionar` PUBLIC, schema `{campaña_id, personaje_id}`, `modifica=["estado_partida.json"]` | ✅ |
| 4 | Selector + `AgenteDM`: "selecciona a pj_a"/"usa a pj_a como personaje activo" exponen `personaje_seleccionar`; selector no-None | ✅ |
| 5 | Negativos (ficha/combate/narración/genérico) sin fuga; creación sigue exponiendo `personaje_crear` | ✅ |
| 6 | `crear_tools_personaje` extendida; sin segunda familia | ✅ |
| 7 | `FAMILIAS_MUTANTES`/tablas de escritores sin diff | ✅ |
| 8 | Planner puro (no escribe; `mutante=False`) | ✅ |
| 9/10 | Same-campaign/existencia validadas; ajeno/inexistente falla en el planner sin escritura | ✅ |
| 11/12 | **Plan-only/INTENT no debe ganar** | ❌ F1 |
| 13 | Estado parcial: el helper no lo distingue | ❌ F1 |
| 14 | APPLIED genuino ⇒ selección correcta | ✅ |
| 15 | Plan viejo APPLIED + nuevo INTENT: gana el nuevo (shadow) y bloquea | ❌ F1 |
| 16 | Dos APPLIED: `max(effect_seq_base)` = orden de publicación | ✅ (con L1) |
| 17 | Identidad de invocación: plan↔invocación validado en `validar_U` | ✅ |
| 18-23 | Precedencia selection>combat>predecessor>unique>None; multi ⇒ None | ✅ |
| 24 | Fichas ajenas no entran (la selección se valida contra `fichas` de la campaña) | ✅ |
| 25/26 | Predecesor desde `U.prueba_manifest`; combate existente; sin campos nuevos | ✅ |
| 27 | Antes del COMMIT: `M` sin cambiar (sonda) | ✅ |
| 28 | Después del COMMIT: `M.personaje_activo_id` actualizado (sonda `pj_b`) | ✅ |
| 29 | Ficha byte-idéntica (no se muta) | ✅ |
| 30 | Sin segunda autoridad durable; sin sidecar/caché | ✅ |
| 31 | M v3: `version_schema=3`, `escena_actual`/`capitulo_id` preservados; I-M1 válido | ✅ |
| 32 | No hay construcción de M v2 en el camino de selección | ✅ |
| 33 | Crash antes de APPLIED: sin confirmación (gate) | ✅ (durable) / test específico ausente (F1) |
| 34/35 | Recovery R1-05 (PREPARE/CLASE-B/COMMIT_PENDIENTE) reutilizada; sin journal W7 | ✅ (R1 suites) |
| 36/37 | Retry/idempotencia R1-05 | ✅ (R1 suites) |
| 39 | `obtener_activo` lee solo `M`; con selección pendiente no devuelve pj_new | ✅ (comportamiento) / test H ausente (F1) |
| 40 | Tras COMMIT devuelve el seleccionado | ✅ |
| 41 | `obtener_activo` vs único-ficha del COMMIT: superficies distintas | ✅ |
| 42/43 | Create no selecciona; select no acopla a create | ✅ |
| 44 | Reachability real `AgenteDM` | ✅ |
| 45 | `validador_u.py`: exige `personaje_id` de texto en el plan; no debilita R1 | ✅ |
| 46 | Contenedora pura: sin efecto de dominio, sin mutación escondida | ✅ |
| 47 | `effect_seq_base` solo ordena; **no** se exige APPLIED por separado | ❌ F1 |
| 48 | `personaje_id` y estado APPLIED de la **misma** invocación | ✅ |
| 49 | Wrong-campaign falla pre-APPLIED; `U`/`M` intactos | ✅ |
| 50 | Audit: sin nueva familia; tablas intactas; mutante M-directo RED | ✅ |

## 3 — Corridas, calidad y sensibilidad

| Suite | Resultado |
|---|---|
| W7 focal | **17 passed** |
| Selector | **111 passed** |
| W4 focal | **50 passed** |
| W6 | **48 passed** |
| R1 recovery (`commit_crash`/`transicion_estado`/`transicion_tools`/`ancla`) | **101 passed** |
| R2 (`guion` + `migracion_r1_06`) | **138 passed** |
| Auditoría de rutas + coverage | **73 passed** |
| Full (`PYTHONPATH=src pytest -q`) | **4047 passed** |

| Gate | Resultado |
|---|---|
| `ruff check` / `ruff format --check` | ✅ / ✅ 358 |
| `mypy src/dm_agent` | ✅ 112 |
| `check_perfil` / `check_linea_base` | ✅ / ✅ |

Sensibilidad reportada: A 1F · B 1F · C 2F (auditoría) · D 2F · G 1 error. **E/F/H sin test
dedicado** (parte de F1).

## 4 — Tabla de cierre

| Punto | Veredicto |
|---|---|
| IMPORT SOURCE | `…/dm-agent-r3-w7/src/dm_agent/__init__.py` |
| BASE | PASS |
| PUBLIC TOOL | SOUND |
| REACHABILITY | SOUND |
| FACTORY | EXISTING |
| NEW MUTATION FAMILY | NO |
| WRITER TABLES | UNCHANGED |
| PLANNER | PURE |
| WRONG CAMPAIGN | PRE-APPLIED FAIL CLOSED |
| MISSING CHARACTER | FAIL CLOSED |
| REPRESENTATION | SOUND (contenedora pura) |
| PLAN PRESENCE | NOT SUFFICIENT (gate) |
| INTENT | NOT SUFFICIENT (gate) |
| APPLIED | **NOT ENFORCED en la derivación** |
| MULTIPLE PLANS | **GAP** (plan INTENT eclipsa APPLIED) |
| ACTIVE AUTHORITY | M ONLY |
| DIRECT M WRITE | NO |
| PRECEDENCE | S>C>P>U>None |
| BEFORE COMMIT | M UNCHANGED |
| AFTER COMMIT | M UPDATED |
| obtener_activo PENDING | CONFIRMED M ONLY (test H ausente) |
| M VERSION | 3 |
| SCENE/CHAPTER | PRESERVED |
| I-M1 | PRESERVED |
| FICHA BYTES | UNCHANGED |
| RECOVERY BEFORE APPLIED | SOUND (durable) / test ausente |
| RECOVERY AFTER APPLIED | SOUND (R1) |
| RECOVERY DURING COMMIT | SOUND (R1) |
| SAME EFFECT RETRY | IDEMPOTENT (R1) |
| SECOND RECOVERY | IDEMPOTENT (R1) |
| SELECTION JOURNAL | NONE |
| W6 CREATE | NO REGRESSION |
| R2-W6 | NO REGRESSION |
| SENS E/F/H | **GAP** |
| FOCAL | 17 |
| SELECTOR | 111 |
| FULL | 4047 |
| QUALITY | GREEN |
| STAGED | 0 |

## 5 — Veredicto

**R3-W7 SOL REVIEW — REJECT.**

- **0 Critical · 1 Moderate (F1).** 3 LOW.
- **F1 (MODERATE).** `personaje_seleccionado_aplicado` deriva la selección del mero plan
  durable sin exigir APPLIED; un plan INTENT eclipsa a uno APPLIED y el COMMIT se bloquea en
  vez de usar el APPLIED. La protección durable real es `gate_completitud`, así que **no se
  altera `M`** (no CRITICAL), pero la semántica APPLIED-only no se aplica donde el contrato la
  ubica, y faltan los tests E/F/H.
  - **Reproducción:** helper devuelve `pj_new` con la invocación en INTENT; `gate_completitud`
    bloquea; `M` sigue `pj_old`.
  - **Corrección mínima:** filtrar por APPLIED en la derivación y añadir tests INTENT/recuperación/obtener_activo.

El resto de W7 es sólido: tool y planner puros/validados, precedencia correcta con selección
máxima, `M` única autoridad y único escritor, M v3 preservado, reachability productiva, sin
segunda autoridad ni nueva familia mutante. 0 Critical.

NO corrections made. Y PARA.
