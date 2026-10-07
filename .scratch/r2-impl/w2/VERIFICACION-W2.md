# VERIFICACION-W2 — R2 W2: render Markdown derivado

> **Implementation artifact (not committed).** COMMON IMPLEMENTATION BASE
> `3faa9b587a350daff346e5248fb2fd83b28d9e60`. Worktree
> `~/Lab/Workspace/dm-agent-r2-w2`, branch `r2-w2`. Entorno conda `rpg`.
>
> **Import provenance:** el editable ambiental apunta a otro worktree, así que **toda** la
> verificación usa `PYTHONPATH=src`; se comprobó `dm_agent.__file__` =
> `~/Lab/Workspace/dm-agent-r2-w2/src/dm_agent/__init__.py`.

---

## 0 — Preflight

```
HEAD     -> 3faa9b587a350daff346e5248fb2fd83b28d9e60   OK
branch   -> r2-w2                                        OK
clean    -> 0 staged / 0 tracked modificado antes de editar   OK
```

## 1 — Cambios

```
?? src/dm_agent/render/__init__.py
?? src/dm_agent/render/guion_md.py
?? tests/test_render_guion.py
?? .scratch/r2-impl/w2/        (evidencia)
```

0 ficheros existentes modificados; 0 cambios en `herramientas/escena.py`, R1-05/R1-06, R3.
No se implementó el writer opcional `escribir_guion_md_por_texto` (ver W2-CONTRACT §2).

## 2 — Tests W2 (24)

`tests/test_render_guion.py` cubre: determinismo, orden semántico, salida Markdown, cobertura
completa del guion (metadatos, capítulos/escenas, secciones, NPC/secreto, encuentro, tesoro,
hito, final, flags, alias), `render_dm_incluye_capitulo_actual`, `render_no_futuro` (G9),
`render_jugador_excluye_dm_oculto` (AS-8), escena no-jugador vacía, salida oculta, opciones/
riesgos, `iluminacion=None` sin fabricar, `efectos_de_entrada` con `False` explícito, texto
especial/saltos, pureza (sin I/O), sin loader, no consumido por runtime, reexport, y los **4
negativos anidados de la corrección W2-01** (`test_render_jugador_omite_requisito_a_objeto_oculto`,
`..._cerradura_a_objeto_dm`, `..._omite_destino_escena`, `..._omite_alias`) con tokens únicos y
fixture **W1-válido** (`validar_guion == []`).

## 3 — Gates

| gate | comando | resultado |
|---|---|---|
| W2 focal | `PYTHONPATH=src pytest tests/test_render_guion.py -q` | **24 passed** |
| W0 regresión | `tests/test_guion_esquema.py` | 34 passed |
| W1 regresión | `tests/test_guion_loader.py tests/test_guion_validadores.py` | 30 passed |
| auditoría | `tests/test_auditoria_rutas_mutacion.py` | 70 passed |
| joint W0+W1+audit | 134 passed |
| R3 smoke | `test_catalogo_licencia/esquema/loader` | 41 passed |
| suite completa | `PYTHONPATH=src pytest -q` | **3761 passed** (290.72 s) |
| ruff check | `ruff check src tests scripts` | All checks passed |
| ruff format --check | `ruff format --check src tests scripts` | 333 files already formatted |
| mypy | `mypy src/dm_agent` | Success: no issues in 104 source files |
| check_perfil / check_linea_base | scripts | ✓ / ✓ |

- **Baseline integrada:** 3737.
- **Final (tras corrección W2-01):** **3761** = 3737 + **24** tests W2. Delta exacto; 0 tests
  retirados. (Pre-corrección: 3757 con 20 tests.)

## 4 — Sensitivities (copia aislada `/tmp/w2sens*`, borrada; restauración `diff -q` idéntica)

| # | mutación | test objetivo | resultado |
|---|---|---|---|
| S1 | timestamp aleatorio en la salida | `test_render_determinista` | **RED** |
| S2 | invertir el orden de capítulos | `test_render_orden_semantico` | **RED** |
| S3 | eliminar la sección «Accesos» (hecho presente) | `test_render_dm_incluye_todo_el_guion` | **RED** |
| S3b | eliminar la sección «Objetos» | `test_render_dm_incluye_todo_el_guion` | **RED** |
| S4 | fabricar «Iluminación: oscuridad» con `None` | `test_render_iluminacion_none_no_fabricada` | **RED** |
| S5 | importar el loader (`guion_validacion`) en el renderer | `test_render_no_usa_el_loader` | **RED** |
| S6 | un módulo runtime importa `dm_agent.render` | `test_render_no_es_consumido_por_runtime` | **RED** |
| S7 | restaurar el render anidado crudo (requisito/cerradura/alias/destino) | los 4 negativos anidados W2-01 | **4 RED** |

## 5 — Invariantes verificados

- **Canonical:** solo `GuionAventura`. **Markdown:** derivado/regenerable. **Parser MD:** NONE.
  **MD→MODEL:** NONE. **Runtime MD consumers:** 0.
- **Pureza:** el renderer no usa `open`/`Path`/`read_*`/`write_*` ni importa `pathlib`/`json`/
  `yaml`/`markdown`.
- **No dual truth:** el render no se carga; la guarda AST comprueba que ningún módulo de
  `src/` fuera de `dm_agent/render` lo consume.
- **LEGACY RUNTIME:** UNCHANGED; `ESCENAS` autoritativo hasta W5.
- **R3 COUPLING:** 0.
- **W0/W1:** intactos.

## 6 — Gaps cerrados

G9 (mitad W2: fuga por render), G12 (mitad render). Sin overclaim de W3+.

## 7 — Hallazgos

- **Product bugs encontrados:** 0.
- **Plan blockers:** 0. Ambigüedad de secuenciación de `render_escena_jugador_md` resuelta sin
  salir de W2 (W2-CONTRACT §3.1); no reabre H1 ni R2-A1…A5.
- L-01/L-02/L-03 y LOWs de W0/W1: no tocados.

## 8 — Estado

W2 focal 20; full 3757; quality GREEN; staged 0; commit NONE.
**READY FOR SOL R2-W2 REVIEW.**
