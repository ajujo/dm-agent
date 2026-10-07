# VERIFICACION-W5 — R2 W5: cutover estructurado + compatibilidad legacy

> **Implementation artifact (not committed).** Base
> `afdf333e83e2bc8a1c63ff53363c8eeba900c6b8`. Worktree
> `~/Lab/Workspace/dm-agent-r2-w5`, branch `r2-w5`. Entorno conda `rpg`.
>
> **Import provenance:** todas las corridas con `PYTHONPATH=src`; `dm_agent.__file__` =
> `~/Lab/Workspace/dm-agent-r2-w5/src/dm_agent/__init__.py`.

---

## 0 — Preflight

```
HEAD   -> afdf333e83e2bc8a1c63ff53363c8eeba900c6b8   OK
branch -> r2-w5                                      OK
staged -> 0
```

## 1 — Cutover

- **Autoridad:** `GuionAventura` de la aventura activa única (fixture A en tests,
  `cargar_guion` en producción). `ESCENAS`/`ALIAS_DESTINO` retirados del runtime
  (`src/` = 0 símbolos; ver `RUNTIME-DEPENDENCY-W5.md`).
- **Unknown ⇒ fail closed** (P-18): `resolver_destino(...) is None` ⇒ `ok=False`, sin
  escena genérica. `datos == {}`.
- **`datos["escena"]`** = `proyectar_escena_compatibilidad` con **exactamente** `id`,
  `nombre`, `descripcion`, `estado="activa"`, `opciones`, `riesgos`,
  `condiciones_de_acceso`, `efectos_de_entrada`; `ganchos = opciones[:3]`.
- **Condiciones (ruta L-02):** escena **destino** vía `Acceso.cerradura.requisito`
  (`OBJETO`/`CONDICION` bloquean). No se lee la cerradura de la escena actual.
- **MD5:** `md5(f"{personaje_id}:{escena_id}")` base16, `% len`, rotación izquierda, `[]`
  si vacío.
- **Aliases:** fixture A = **44** exactos al oráculo; precedencia ID → global → local →
  fail. Sin escena actual: ID y global resuelven; local falla cerrado.

## 2 — Property map / def map

- P_before = P_after = **45**; PRESERVED **44**; CHANGED BY AUTHORITY **1** (P-18);
  RETIRED **0**; UNEXPLAINED **0**.
- TEST DEF MAP **112** = KEEP 44 / MIGRATE 46 / REPLACE 22 / RETIRE 0. 6 defs P-18
  REPLACE registradas en `tests/_regreso/retiradas.jsonl` con `retirar_prueba.py`
  (nota: el script usa el esquema `{id, ref}` de `retiradas.jsonl`, no el de la línea
  base; se anexó con ese esquema y el gate quedó verde).
- `test_propiedad_equivalencia_r2.py` re-point al oráculo congelado + PRODUCT.

## 3 — Gates

| gate | comando | resultado |
|---|---|---|
| W5 focal | `pytest -q tests/test_escena_estructurada.py` | **28 passed** |
| W5 + migradas | `test_escena_estructurada + f5101 + f5102 + durable + fixture + equivalencia + anti_spoiler + boundary + bucle + planificadores` | **225 passed** |
| W4 anti-spoiler | `test_anti_spoiler.py test_disclosure_boundary.py` | **44 passed** |
| R2 W0-W3 | `test_guion_{esquema,loader,validadores} test_render_guion test_fixture_8_escenas test_propiedad_equivalencia_r2` | **115 passed** |
| suite completa | `PYTHONPATH=src pytest -q` | **3946 passed** (325.44 s) |
| `ruff check` / `ruff format --check` | — | All checks passed / 349 files |
| `mypy src/dm_agent` | — | Success: 109 source files |
| `check_perfil` / `check_linea_base` | — | ✓ / ✓ |

**Baseline integrada:** 3918. **Final:** 3946 = 3918 + **28** tests W5.

## 4 — Sensibilidad (copia aislada `/tmp/w5-sens`, restaurada/borrada)

| # | mutante | test | resultado |
|---|---|---|---|
| 1 | fallback a `ESCENAS` (símbolo + consulta) | `test_ast_sin_dependencia_de_escenas`, `test_modulo_no_expone_escenas_ni_alias_destino` | **RED** |
| 2 | prioridad local antes que global | `test_resolver_destino_global_gana_a_local` | **RED** |
| 3 | unknown ⇒ escena genérica (éxito) | `test_destino_desconocido_falla` | **RED** |
| 4 | semilla MD5 invertida | `test_md5_productiva_exacta_multiples` | **RED** |
| 5 | `False` omitido de `efectos_de_entrada` | `test_efectos_exactos` | **RED** |
| 6 | condición evaluada desde la escena actual | `test_condicion_no_se_lee_de_escena_actual` | **RED** |
| 7 | proyección de compatibilidad con campos estructurados | `test_proyeccion_no_tiene_campos_estructurados`, `test_datos_sin_futuro_ni_oculto` | **RED** |

Control sin mutar: GREEN. Sin residuo.

## 5 — Fronteras

- **W4 anti-spoiler:** sin regresión (44 passed); `ContextoDM` nested-safe; player/prompt
  clean.
- **W6:** no implementado. `M` sigue v2; sin `capitulo_id`, sin `002`, sin tocar recovery
  R1-05.
- **R3 coupling:** 0 (`escena.py` no importa R3).
- **H1:** el modelo estructurado es autoridad; el Markdown no es fuente.
- **Writes:** `escena.transicionar` no muta estado fuera de su subop durable; `_calcular_*`
  es lectura pura.

## 6 — Decisiones y límites

- **Selección de escena:** `_calcular_transicionar` usa `M.escena_actual` (pre-W6) solo
  para el alias local; no lee `capitulo_id`.
- **Condiciones `ESCENA_VISITADA`/`FLAG`:** sin contexto runtime en R2, se tratan como
  informativas (no bloquean), igual que el `else` legacy para tipos no soportados.
- **Migración de tests:** los tests legacy usan un mock-gestor con `listar_aventuras`/
  `cargar_guion`/`cargar_estado_partida`; los durable/bucle montan un guion con
  `cripta_a34`/`cripta_b`. Cambio de setup (MIGRATE), sin borrar aserciones.
- **`retirar_prueba.py`:** el script aborta sobre `retiradas.jsonl` por usar el esquema de
  la línea base; se anexaron las 6 retiradas con el esquema real `{id, ref}` que consume
  `_cargar_retiradas`.

## 7 — Veredicto

R2-W5 COMPLETE, PENDING SOL REVIEW. Runtime estructurado, 0 dependencia de `ESCENAS`,
P-18 fail-closed, W4 intacto. **READY FOR SOL R2-W5 REVIEW.**
