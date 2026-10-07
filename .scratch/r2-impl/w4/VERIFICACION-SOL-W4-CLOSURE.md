# VERIFICACION-SOL-W4-CLOSURE — R2-W4 focused closure of W4-M01

> **REVIEW ONLY. NO corrections made.** No product/test/plan edits. No staging. No commit.
> Created only this document. `VERIFICACION-SOL-W4.md` remains unchanged (historical REJECT).
>
> Rol: ADVERSARIAL CLOSURE REVIEWER (Sol, contexto fresco). Worktree
> `~/Lab/Workspace/dm-agent-r2-w4`, branch `r2-w4`, base
> `17fe15b339d3ed1b345cebb57740dedff7cb55f0`.
>
> **Import provenance:** `PYTHONPATH=src python -c "import dm_agent; print(dm_agent.__file__)"`
> → `/home/ajujo/Lab/Workspace/dm-agent-r2-w4/src/dm_agent/__init__.py`. OK.

---

## 0 — Preflight

| comprobación | resultado |
|---|---|
| `git rev-parse HEAD` | `17fe15b339d3ed1b345cebb57740dedff7cb55f0` == base | PASS |
| `git branch --show-current` | `r2-w4` | PASS |
| `git diff --cached` | vacío (0 staged) | PASS |
| commit | ninguno | PASS |
| corrección en producto | solo `nucleo/disclosure.py` | PASS |
| `agente.py` / `bucle.py` | diffs vs base intactos (+23 / +2) | PASS |

## 1 — Evidencia histórica

`VERIFICACION-SOL-W4.md` conserva **R2-W4 SOL REVIEW: REJECT. 0 Critical, 1 Moderate** y el
bloque W4-M01 (líneas 29, 251, 253, 135). **PRESERVED.** No fue reescrito.

## 2 — Corrección exacta

Delta de producto: **solo** `src/dm_agent/nucleo/disclosure.py`. `agente.py`, `bucle.py` y
`contexto_guion.py` no fueron alterados por la corrección (diffs vs base idénticos a los de la
review original). `_CatalogoPermitido` + `_catalogo_permitido` derivan, dentro de una llamada a
`proyectar`, los ids proyectables (escenas/objetos/NPCs/tesoros/encuentros/flags); toda
referencia anidada se filtra contra él (fail-safe: no probado ⇒ omitido).

## 3 — Reproducción del bug original + cierre

Fixture adversarial `tests/_guion_decoy_w4.py` (validada `validar_guion == []`, sin bypass):

```
obj:hidden_nested  (OCULTO)   ← Acceso.requisito, Acceso.cerradura.requisito, Tesoro.objetos
npj:hidden_nested  (OCULTO)   ← Encuentro.enemigos
obj:dm_nested / npj:dm (visibles) ← control positivo selectivo
```

`proyectar(guion, escena_actual_id="escena_actual", audiencia="dm").model_dump_json()`:

```
obj:hidden_nested        present=False
npj:hidden_nested        present=False
CANARIO_OBJ_NESTED_OCULTO  present=False
CANARIO_NPC_NESTED_OCULTO  present=False
CANARIO_SECRETO_NPC_NESTED present=False
```

| superficie | original (RED) | ahora |
|---|---|---|
| `acc:jugador.cerradura` | `obj:hidden_nested` | `None` |
| `acc:req_oculto.requisito` | `obj:hidden_nested` | `None` |
| `enc:actual.enemigos` | `[npj:hidden_nested, npj:dm]` | `['npj:dm']` |
| `tes:actual.objetos` | `[obj:hidden_nested, obj:dm_nested]` | `['obj:dm_nested']` |

**CONTEXTODM HIDDEN NESTED IDS: 0. W4-M01 CLOSED.**

## 4 — Selectividad positiva (no borrado total)

En `ContextoDM.model_dump_json()` permanecen: `npj:dm`, `obj:dm`, `obj:dm_nested`,
`npj:jugador`, `obj:jugador`, `enc:actual`, `tes:actual`, el secreto DM
(`CANARIO_SECRETO_DM_ACTUAL`), el contenido JUGADOR actual y la iluminación. `DM_VISIBLES`
todos presentes. El filtro es selectivo, no un delete-everything.

## 5 — Alias

`AccesoContexto.model_fields` ya **no** contiene `alias`; `_proyectar_acceso` no lo emite.
`ALIAS_LOCAL` ausente de `ContextoDM` y `ContextoJugador`. No se movió la resolución de
compatibilidad de W5 (`resolver_destino`/`proyectar_escena_compatibilidad` siguen ausentes en
producto).

## 6 — Barrido de TODOS los campos con referencia anidada (§13)

| modelo | campos con posible referencia | tratamiento |
|---|---|---|
| `RequisitoContexto` | `ref` | `_proyectar_requisito` (ver §7) |
| `AccesoContexto` | `id`, `destino_escena_id`, `requisito`, `cerradura` | `id` propio visible; `destino` ∈ catálogo escenas; requisitos filtrados |
| `ObjetoContexto` | `id` | propio, visibilidad + escena permitida |
| `NpcContexto` | `id` | propio, visibilidad + ref de escena/encuentro |
| `EncuentroContexto` | `id`, `enemigos` | `id` propio; `enemigos` ∈ catálogo NPCs |
| `TesoroContexto` | `id`, `objetos` | `id` propio; `objetos` ∈ catálogo objetos |
| `EscenaContexto` | `id` + sub-entidades | id propio; sub-entidades proyectadas/filtradas |
| `ContextoGuion` | `capitulo_id`, `escena_actual_id` | punteros propios de la ventana |

Barrido regex de ids `obj:/npj:/enc:/tes:/acc:` en `ContextoDM` solo devuelve ids permitidos;
en `ContextoJugador` la lista es **vacía**. No queda una segunda fuga anidada.

## 7 — Tipos de requisito (§14)

`_proyectar_requisito` con catálogo controlado:

| tipo/ref | resultado |
|---|---|
| `OBJETO obj:dm_nested` (visible) | KEEP |
| `OBJETO obj:hidden_nested` (OCULTO) | OMIT |
| `ESCENA_VISITADA escena_actual` (en alcance) | KEEP |
| `ESCENA_VISITADA escena_futura` (fuera) | OMIT |
| `FLAG flag:ok` (declarada) | KEEP |
| `FLAG flag:nope` (no declarada) | OMIT |
| `CONDICION atado` (sin entidad) | KEEP (no se reescribe semántica) |

Sin reescritura semántica: cuando el destino no es demostrable, se omite el requisito entero;
no se sustituye por etiqueta adivinada.

## 8 — Player / prompt final / choke point

- `ContextoJugador.model_dump_json()`: sin refs anidadas, sin DM/OCULTO/futuro, sin ids
  internos (`obj:/npj:/enc:/tes:/acc:` = ∅). **PLAYER CLEAN.**
- `AgenteDM._messages_base()` end-to-end (gestor real + aventura activa + guion señuelo +
  `M.escena_actual`): `PROHIBIDOS` ausentes, `NESTED_HIDDEN_REFS` ausentes, `DM_VISIBLES` y
  `ACTUAL_JUGADOR` presentes. **FINAL PROMPT CLEAN.**
- `proyectar` solo se invoca desde `memoria/contexto_guion.py`; sin sanitizer posterior ni
  segunda ruta de disclosure. **CHOKE POINT UNIQUE.**

## 9 — Legacy / W5 / adjudicaciones

- `herramientas/escena.py`, `ESCENAS`, `ALIAS_DESTINO`: sin cambios. **LEGACY RUNTIME UNCHANGED.**
- Sin `proyectar_escena_compatibilidad`/`resolver_destino` productivos. **W5 NOT IMPLEMENTED.**
- R2-W4-A1 (ventana: escenas ≤ actual, capítulo inicial completo sin escena; fail-closed):
  sin regresión. R2-W4-A2 (puente de prompt autorizado; diffs agente/bucle intactos): sin
  regresión. R2-W4-A3 (denominador 4/4; matriz sin tocar): sin regresión.
- W4-L01 (`_escena_actual` captura `ErrorEstado` → `""` → capítulo inicial): **TRACKED**, no
  corregido; la corrección no lo empeoró.

## 10 — Sensibilidad (copia aislada, sin residuo)

| mutante | test | resultado |
|---|---|---|
| A `_proyectar_requisito` sin checks | `test_contextodm_nested_refs_filtradas`, `test_contextodm_requisito_oculto_omitido` | **RED** (2 failed) |
| B `enemigos` crudos | `test_contextodm_nested_refs_filtradas` | **RED** (1 failed) |
| C `tesoro.objetos` crudos | `test_contextodm_nested_refs_filtradas` | **RED** (1 failed) |

Los fallos son la aserción del canario anidado (no un error de recolección). Control sin mutar:
GREEN.

## 11 — Gates

| gate | resultado |
|---|---|
| W4 focal | **44 passed** (`test_anti_spoiler.py` 25 + `test_disclosure_boundary.py` 19) |
| R2 W0-W3 | **115 passed** |
| W2 renderer | **24 passed** |
| R3 smoke | **118 passed** |
| suite completa | **3868 passed** (317.75 s) |
| `ruff check` / `ruff format --check` | All checks passed / 344 files |
| `mypy src/dm_agent` | Success: 107 source files |
| `check_perfil` / `check_linea_base` | ✓ / ✓ |

## 12 — CLOSURE TABLE

| campo | valor |
|---|---|
| IMPORT SOURCE | `/home/ajujo/Lab/Workspace/dm-agent-r2-w4/src/dm_agent/__init__.py` |
| BASE | **PASS** |
| ORIGINAL REVIEW | **PRESERVED** |
| W4-M01 | **CLOSED** |
| CONTEXTODM HIDDEN NESTED IDS | **0** |
| ACCESS REQUISITO | **SAFE** (omitido el target OCULTO) |
| LOCK REQUISITO | **SAFE** (omitido el target OCULTO) |
| ENCOUNTER ENEMIES | **SAFE** (filtrado selectivo) |
| TREASURE OBJECTS | **SAFE** (filtrado selectivo) |
| ALIAS | **OMITTED / SOUND** |
| POSITIVE DM REFS | **PRESERVED** |
| OCULTO | **ABSENT** |
| FUTURE | **ABSENT** |
| PLAYER | **CLEAN** |
| FINAL PROMPT | **CLEAN** |
| CHOKE POINT | **UNIQUE** |
| LEGACY RUNTIME | **UNCHANGED** |
| W5 | **NOT IMPLEMENTED** |
| R2-W4-A1 | **NO REGRESSION** |
| R2-W4-A2 | **NO REGRESSION** |
| R2-W4-A3 | **NO REGRESSION** |
| W4-L01 | **TRACKED** |
| FOCAL | **44** |
| FULL | **3868** |
| QUALITY | **GREEN** |
| STAGED | **0** |

---

## Declaración

**R2-W4 SOL CLOSURE — APPROVED.**

- **0 Critical · 0 Moderate.**
- W4-M01: **CLOSED**.
- CONTEXTODM: **NESTED-SAFE**.
- OCULTO: **NO LEAK**. FUTURE: **NO LEAK**.
- POSITIVE DM CONTENT: **PRESERVED**.
- PLAYER: **CLEAN**. FINAL PROMPT: **CLEAN**.
- DISCLOSURE CHOKE POINT: **UNIQUE**.
- R2-W4-A1/A2/A3: **NO REGRESSION**.
- LEGACY RUNTIME: **UNCHANGED**. W5: **NOT IMPLEMENTED**.
- W4-L01: **TRACKED / NON-BLOCKING**.
- FOCAL: **44**. FULL: **3868**. QUALITY: **GREEN**.
- **READY TO COMMIT R2-W4.**

**NO corrections made.**

**Y PARA.**
