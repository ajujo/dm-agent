# CORRECCION-W4-M01 — nested OCULTO/future references leak into ContextoDM

> **Correction artifact.** Base `17fe15b339d3ed1b345cebb57740dedff7cb55f0`. Worktree
> `~/Lab/Workspace/dm-agent-r2-w4`, branch `r2-w4`. La review original
> `.scratch/r2-impl/w4/VERIFICACION-SOL-W4.md` se conserva **sin editar** (evidencia RED).
>
> Finding: **W4-M01**, MODERATE, R2-W4 SOL REJECT (0 Critical / 1 Moderate).

---

## 1 — Reproducción original (pre-corrección)

Fixture adversarial con una escena actual y un acceso/encuentro/tesoro visibles que
referencian entidades `OCULTO`:

```
objeto  obj:hidden_nested  (Visibilidad.OCULTO)
NPC     npj:future_nested  (Visibilidad.OCULTO)
Acceso.requisito        → obj:hidden_nested
Acceso.cerradura.requisito → obj:hidden_nested
Encuentro.enemigos      → npj:future_nested
Tesoro.objetos          → obj:hidden_nested
```

`proyectar(guion, escena_actual_id="cur", audiencia="dm").model_dump_json()` contenía
`obj:hidden_nested` y `npj:future_nested`. El jugador (`audiencia="jugador"`) no. El prompt
LLM final no los renderizaba (el bloque no pinta requisitos/cerraduras/enemigos/objetos), por
eso no era Critical; pero el resultado del choke point incumplía «excluye … todo
`Visibilidad.OCULTO`» (PLAN §4.5). Los tests eran ciegos: el señuelo no declaraba refs
anidadas.

## 2 — Causa raíz

`nucleo/disclosure.py` filtraba la **entidad raíz** por visibilidad, pero las **referencias
anidadas** se copiaban crudas:

- `_proyectar_acceso`: `requisito=…ref…`, `cerradura=…ref…`, `alias=list(...)`.
- `_proyectar_encuentro`: `enemigos=list(encuentro.enemigos)`.
- `_proyectar_tesoro`: `objetos=list(tesoro.objetos)`.

Ninguna comprobaba que el destino fuera proyectable para la misma audiencia/ventana.

## 3 — Corrección exacta

**Un único sitio:** `src/dm_agent/nucleo/disclosure.py` (sin sanitizer posterior, sin segunda
autoridad). Se añade `_CatalogoPermitido` (ids proyectables por llamada a `proyectar`) y se
filtra **toda** referencia anidada contra él. Regla fail-safe: si no se puede probar que el
destino es seguro, la referencia se omite.

`_catalogo_permitido(guion, escenas_permitidas, escenas_visibles, audiencia)`:

- `escenas` = escenas permitidas.
- `objetos` = objetos de escenas permitidas con `_visible`.
- `encuentros` = encuentros visibles referenciados por escenas permitidas.
- `npcs` = NPCs visibles referenciados por `Escena.npcs` de escenas permitidas o por
  `enemigos` de encuentros permitidos.
- `tesoros` = tesoros visibles referenciados por escenas permitidas.
- `flags` = `flags_declaradas`.

Aplicación:

| campo | corrección |
|---|---|
| `Acceso.requisito` / `Acceso.cerradura.requisito` | `_proyectar_requisito`: `OBJETO` ⇒ en `objetos`; `ESCENA_VISITADA` ⇒ en `escenas`; `FLAG` ⇒ en `flags`; `CONDICION` se conserva. Si no, se omite el requisito entero (no queda id colgante). |
| `Encuentro.enemigos` | solo refs en `catalogo.npcs` (DM); `[]` para jugador. |
| `Tesoro.objetos` | solo refs en `catalogo.objetos` (DM); `[]` para jugador. |
| `Acceso.alias` | **campo eliminado** de `AccesoContexto`: resolución de compatibilidad W5, no prompt-facing W4. |
| `Acceso.destino_escena_id` | ya filtrado a `catalogo.escenas`. |

Sin cambios de esquema (`Visibilidad`, `M`), sin H1, sin cutover, sin writer.

## 4 — Nuevos canarios (fixture `tests/_guion_decoy_w4.py`)

- `NESTED_HIDDEN_OBJ_ID = "obj:hidden_nested"` (`OCULTO`) + `NESTED_HIDDEN_OBJ` (nombre).
- `NESTED_HIDDEN_NPC_ID = "npj:hidden_nested"` (`OCULTO`) + nombre/secreto.
- Refs desde: `acc:jugador.cerradura`, `acc:req_oculto.requisito`, `enc:actual.enemigos`,
  `tes:actual.objetos`.
- Control positivo selectivo: `obj:dm_nested`/`npj:dm` (visibles) referenciados por los mismos
  campos. El fixture valida (`validar_guion == []`), sin bypass.

## 5 — Tests nuevos

| test | aserción |
|---|---|
| `test_contextodm_nested_refs_filtradas` | `ContextoDM.model_dump_json()` sin `obj:hidden_nested`/`npj:hidden_nested` ni tokens prohibidos |
| `test_contextodm_requisito_oculto_omitido` | ningún `requisito`/`cerradura` de `ContextoDM` apunta al objeto OCULTO |
| `test_contextojugador_nested_refs_absent` | `ContextoJugador` sin refs anidadas ocultas |
| `test_catalogo_nested_selectivo_positivo` | `Encuentro.enemigos` conserva `npj:dm` y `Tesoro.objetos` conserva `obj:dm_nested` (filtro selectivo, no borrado total) |

Además, `PROHIBIDOS` incluye los tokens nuevos, de modo que los tests byte-a-byte existentes
(`test_bloque_guion_sin_futuro`, `test_datos_sin_futuro`, `test_renderer_sin_futuro`, …) los
cubren también.

## 6 — Sensibilidad (copia aislada, sin residuo)

Mutantes que restauran UNA ref cruda (pre-corrección) ⇒ **RED** en los tests nuevos:

| mutante | resultado |
|---|---|
| M1 requisito crudo (`_proyectar_requisito` sin checks) | RED (2 failed) |
| M2 `Encuentro.enemigos` crudos | RED (1 failed) |
| M3 `Tesoro.objetos` crudos | RED (2 failed) |

## 7 — Gates (post-corrección)

| gate | resultado |
|---|---|
| W4 focal | **44 passed** (`test_anti_spoiler.py` 25 + `test_disclosure_boundary.py` 19) |
| R2 W0-W3 | **115 passed** |
| W2 | **24 passed** |
| R3 smoke | **118 passed** |
| suite completa | **3868 passed** (318.87 s) = 3824 base + 44 W4 |
| `ruff check` / `ruff format --check` | All checks passed / 344 files |
| `mypy src/dm_agent` | Success: 107 source files |
| `check_perfil` / `check_linea_base` | ✓ / ✓ |

## 8 — Invariantes tras la corrección

- `ContextoDM` nested OCULTO/future ids: **0**.
- Requisito de acceso a objeto `OCULTO`: **OMITIDO**; cerradura: **OMITIDA**.
- `Encuentro.enemigos`: **FILTRADO**; `Tesoro.objetos`: **FILTRADO**.
- `Acceso.alias`: **eliminado** del modelo W4.
- Positivo DM actual (secretos DM, objetos/NPCs DM visibles): **PRESENTE**.
- `ContextoJugador` y prompt final: **LIMPios** (sin regresión).
- Choke point: sigue **único**. W4-L01: tracked, **no tocado**.
- Legacy runtime/`ESCENAS`: **sin cambios**. W5/W6: **no implementados**.
- 0 staged, 0 commit.
