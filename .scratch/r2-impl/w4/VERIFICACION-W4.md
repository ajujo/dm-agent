# VERIFICACION-W4 — R2 W4: progressive disclosure + anti-spoiler

> **Implementation artifact (not committed).** Base
> `17fe15b339d3ed1b345cebb57740dedff7cb55f0`. Worktree
> `~/Lab/Workspace/dm-agent-r2-w4`, branch `r2-w4`. Entorno conda `rpg`.
>
> **Import provenance:** todas las corridas con `PYTHONPATH=src`; `dm_agent.__file__` =
> `~/Lab/Workspace/dm-agent-r2-w4/src/dm_agent/__init__.py`.

---

## 0 — Preflight

```
HEAD   -> 17fe15b339d3ed1b345cebb57740dedff7cb55f0   OK
branch -> r2-w4                                      OK
staged -> 0
```

## 1 — Ficheros

**Producto (creados):**
- `src/dm_agent/nucleo/disclosure.py` — choke point `proyectar` + `ContextoGuion` +
  `ErrorDisclosure` + proyecciones por entidad.
- `src/dm_agent/memoria/contexto_guion.py` — `ConstructorContextoGuion`.

**Producto (modificados):**
- `src/dm_agent/nucleo/agente.py` — `constructor_guion`, `_bloque_guion()`,
  `construir_mensajes_llm(..., bloque_guion=)`.
- `src/dm_agent/nucleo/bucle.py` — inyección `ConstructorContextoGuion(self.gestor)`.

**Tests:**
- `tests/test_anti_spoiler.py` (25), `tests/test_disclosure_boundary.py` (19),
  `tests/_guion_decoy_w4.py` (señuelo, con refs anidadas W4-M01).

**Evidencia:** `.scratch/r2-impl/w4/{W4-CONTRACT,ANTI-SPOILER-MATRIX-W4,VERIFICACION-W4}.md`.

`git diff <base> -- src/`: solo 2 ficheros modificados (agente/bucle), **sin cutover W5**.
`ESCENAS`/`ALIAS_DESTINO`/`herramientas/escena.py`: intactos.

## 2 — Contrato implementado

- **Choke point único:** `proyectar(guion, *, escena_actual_id, audiencia) -> ContextoGuion`.
  Único punto que recibe `GuionAventura` y decide el alcance.
- **`ContextoDM`:** capítulo permitido + escenas con `orden <=` la actual; `Visibilidad.DM`
  de la escena actual; **excluye** OCULTO y capítulos/escenas futuras.
- **`ContextoJugador`:** solo `Visibilidad.JUGADOR`; sin ids/refs internas.
- **Entidades por entidad (LOW-10):** `_proyectar_npc`/`_proyectar_encuentro`/`_proyectar_tesoro`,
  filtradas por audiencia.
- **Fail-closed:** escena/capítulo inicial desconocidos ⇒ `ErrorDisclosure`; el constructor
  devuelve `None` (nada inyectado), nunca el guion completo.
- **Frontera LOW-3:** `construir_bloque_dm`/`construir_bloque_jugador` aceptan **solo**
  `ContextoGuion`; `construir_mensajes_llm` recibe un `str`.
- **LOW-4:** `guion.md` no es fuente (AST + conductual).

## 3 — Anti-spoiler 4/4

Denominador y matriz completa en `ANTI-SPOILER-MATRIX-W4.md`. Resultado: **4/4 superficies**
con test de ausencia byte a byte.

| control | resultado |
|---|---|
| DM current secret | **VISIBLE** (`test_dm_ve_secreto_actual_control_positivo`) |
| OCULTO to DM | **ABSENT** (`test_oculto_excluido`, `test_oculto_ni_dm_ni_jugador_control`) |
| DM to player | **ABSENT** (`test_campos_dm_no_jugador`, `test_npc_secreto_excluido`) |
| OCULTO to player | **ABSENT** (`test_oculto_excluido`) |
| future (chapter + scene, incl. same-chapter) | **ABSENT** (`test_capitulo_futuro_no_entra`, `test_escena_futura_no_entra`, `test_escena_futura_mismo_capitulo_no_entra`) |
| raw guion to prompt | **NO** (`test_contexto_guion_sin_guion_crudo`, `test_ast_messages_base_no_pasa_guion_crudo`, `test_constructor_solo_acepta_contexto_guion_*`) |
| full markdown to prompt | **NO** (`test_ast_disclosure_no_lee_markdown`, `test_guion_md_no_es_fuente_conductual`) |
| W2 nested leak | **still closed** (`test_renderer_sin_futuro`, `test_renderer_no_dm`, y W2 `test_render_guion.py` 24) |

## 4 — Gates

| gate | comando | resultado |
|---|---|---|
| W4 focal | `pytest -q tests/test_anti_spoiler.py tests/test_disclosure_boundary.py` | **44 passed** |
| R2 W0-W3 | `test_guion_{esquema,loader,validadores}.py test_render_guion.py test_fixture_8_escenas.py test_propiedad_equivalencia_r2.py` | **115 passed** |
| R3 W0-W2 | `test_catalogo_{licencia,esquema,loader,contenido}.py` | **56 passed** |
| R3 W3 focal | `test_esquemas_f3.py test_tools_ficha.py test_personaje_identidad.py` | **62 passed** (21 nuevos) |
| suite completa | `PYTHONPATH=src pytest -q` | **3868 passed** (318.87 s) |
| `ruff check src tests scripts` | — | All checks passed |
| `ruff format --check src tests scripts` | — | 344 files already formatted |
| `mypy src/dm_agent` | — | Success: 107 source files |
| `check_perfil` / `check_linea_base` | — | ✓ / ✓ |

**Baseline integrada:** 3824. **Final:** 3868 = 3824 + **44** tests W4. Delta exacto.

## 5 — Sensibilidad (copia aislada `/tmp/w4-sens`, restaurada/borrada)

| # | mutante | resultado |
|---|---|---|
| M1 | `OCULTO` visible al DM | **RED** (4 failed) |
| M2 | escenas futuras del mismo capítulo permitidas | **RED** (6 failed) |
| M3 | capítulos futuros permitidos | **RED** (10 failed) |
| M4 | `DM` visible al jugador | **RED** (5 failed) |
| M5 | bypass del check `isinstance(ContextoGuion)` | **RED** (5 failed) |
| M6 | fuga de refs anidadas (`id`/destino/alias) al jugador | **RED** (2 failed) |

## 6 — Fronteras / límites

- **LEGACY RUNTIME:** `herramientas/escena.py`, `ESCENAS`, `ALIAS_DESTINO` intactos;
  `escena.transicionar` sigue legacy-backed; W5 dueño del cutover.
- **NO W4 beyond scope:** sin `resolver_destino` productivo, sin proyección de compatibilidad
  productiva, sin `M` v3/`002`, sin conformance, sin R3.
- **WRITES:** 0 (`test_constructor_read_only`).
- **R2↔R3 coupling:** 0 (nuevos módulos no importan R3).
- `check_linea_base` verde: las defs nuevas cumplen `n_comprobaciones >= 1` (helpers locales
  con assert, reconocidos por la clausura del verificador).

## 7 — Observaciones

- Los tests W3 de equivalencia (`test_fixture_8_escenas.py`,
  `test_propiedad_equivalencia_r2.py`) siguen verdes: W4 no toca la fixture A ni `ESCENAS`.
- `ConstructorContextoGuion` lee la aventura activa + `M.escena_actual` (v2) existente; no
  lee `M.capitulo_id` (W6).
- La semántica de «escena futura» se implementó como **escenas con `orden` > actual dentro
  del capítulo permitido** (además de capítulos futuros), lectura que hace no redundante la
  cláusula «excluye capítulos/escenas futuras» del PLAN y es la opción conservadora.

## 8 — Veredicto

R2-W4 (post-corrección W4-M01) COMPLETE, PENDING SOL CLOSURE REVIEW. Anti-spoiler 4/4 en
bytes finales; refs anidadas a entidades OCULTO/futuras filtradas en `ContextoDM`; fronteras
cerradas; sin cutover ni couplings. Evidencia de corrección: `CORRECCION-W4-M01.md`.

## 9 — Corrección W4-M01 (nested OCULTO/future references)

- **Causa raíz:** `proyectar` filtraba entidades raíz por visibilidad, pero `Acceso.requisito`/
  `Acceso.cerradura.requisito`, `Encuentro.enemigos`, `Tesoro.objetos` y `Acceso.alias`
  retenían ids crudos hacia entidades `OCULTO`/fuera de alcance.
- **Corrección:** catálogo de ids proyectables por llamada (`_CatalogoPermitido`) y filtrado
  fail-safe de toda ref anidada; se elimina `AccesoContexto.alias` (W5-owned).
- **Nuevos canarios:** `obj:hidden_nested`, `npj:hidden_nested` con refs desde acceso/cerradura/
  encuentro/tesoro; `obj:dm_nested`/`npj:dm` como control positivo selectivo.
- **Nuevos tests:** `test_contextodm_nested_refs_filtradas`,
  `test_contextodm_requisito_oculto_omitido`, `test_contextojugador_nested_refs_absent`,
  `test_catalogo_nested_selectivo_positivo`.
- **Sensibilidad:** restaurar requisito crudo, `enemigos` crudos o `tesoro.objetos` crudos ⇒
  RED en los nuevos tests. La corrección pasa a W4 focal **44** y full **3868**.

**READY FOR SOL R2-W4 CLOSURE REVIEW.**
