# VERIFICACION-W1 — R2 W1: loader + validadores estructurales

> **Implementation artifact (not committed).** COMMON IMPLEMENTATION BASE
> `3e742d7cd02761723cc4ffe312fbce7d17a4e6e2`. Worktree
> `~/Lab/Workspace/dm-agent-r2-w1`, branch `r2-w1`. Entorno conda `rpg`.
>
> **Aislamiento:** el paquete editable instalado apunta al worktree de `main`, así que toda
> la suite se ejecuta con `PYTHONPATH=src` para que gane el árbol de `r2-w1`.

---

## 0 — Preflight

```
worktree -> ~/Lab/Workspace/dm-agent-r2-w1   OK (creado con git worktree add)
branch   -> r2-w1                            OK
HEAD     -> 3e742d7cd02761723cc4ffe312fbce7d17a4e6e2   OK (== COMMON BASE)
clean    -> 0 staged antes de editar         OK
```

## 1 — Cambios

```
 M src/dm_agent/estado/gestor.py
 M tests/test_auditoria_rutas_mutacion.py
 M tests/test_guion_esquema.py
?? src/dm_agent/esquemas/guion_validacion.py
?? tests/test_guion_loader.py
?? tests/test_guion_validadores.py
?? .scratch/r2-impl/w1/                 (evidencia)
```

0 cambios runtime fuera del guion; `ESCENAS`/R1-05/R1-06 intactos; 0 R3.

## 2 — Tests W1 (30 nuevos)

- `tests/test_guion_loader.py` — **11** tests.
- `tests/test_guion_validadores.py` — **19** tests.

Cubren: happy path, pureza/determinismo, version incorrecta, JSON malformado, binding
cruzado (campaña y aventura), ausencia de `Aventura`, ausencia de guion, lectura pura,
no-fallback Markdown, referencias colgantes (acceso/objeto/flag/escena visitada/NPC/
encuentro/tesoro/final), timeline, conexiones/alcance, duplicados, orden, capítulo inicial.

## 3 — Gates

| gate | comando | resultado |
|---|---|---|
| W1 focal | `PYTHONPATH=src pytest tests/test_guion_loader.py tests/test_guion_validadores.py -q` | **30 passed** |
| W0 regresión | `PYTHONPATH=src pytest tests/test_guion_esquema.py -q` | **34 passed** |
| auditoría writers | `PYTHONPATH=src pytest tests/test_auditoria_rutas_mutacion.py -q` | **70 passed** |
| joint focal | loader+validadores+W0+audit | **134 passed** |
| suite completa | `PYTHONPATH=src pytest -q` | **3699 passed** (301.17 s) |
| ruff check | `ruff check src tests scripts` | All checks passed |
| ruff format --check | `ruff format --check src tests scripts` | limpio |
| mypy | `mypy src/dm_agent` | Success: no issues in 99 source files |
| check_perfil | `PYTHONPATH=src python scripts/check_perfil.py` | ✓ rc=0 |
| check_linea_base | `PYTHONPATH=src python scripts/check_linea_base.py` | ✓ rc=0 |

- **Baseline integrada:** 3669 (W0+R3).
- **Final:** **3699** = 3669 + **30** tests W1. Delta exacto; 0 tests existentes retirados
  (las dos modificaciones conservan su número de defs).

## 4 — Sensitivities (reproducidas en copia aislada `/tmp/w1sens`, borrada)

| # | mutación | test objetivo | resultado |
|---|---|---|---|
| S1 | gate de versión desactivado | `test_version_incorrecta_falla` | **RED** |
| S2 | binding no se comprueba | `test_binding_y_aventura`, `test_binding_cruzado_en_disco_falla` | **2 RED** |
| S3 | `_validar_referencias` no se ejecuta | `test_llave_inexistente_falla`, `test_accion_destino_desconocido_falla` | **2 RED** |
| S4 | `_validar_duplicados` no se ejecuta | `test_id_duplicado_falla`, `test_escena_en_dos_capitulos_falla` | **2 RED** |
| S5 | `cargar_guion` escribe un fichero lateral | `test_loader_es_lectura_pura` | **RED** |
| S6 | fallback a `guion.md` | `test_no_hay_fallback_markdown` | **RED** (`ErrorGuionInvalido` en vez de `ErrorGuionNoEncontrado`) |
| S7 | writer de guion no autorizado | `test_writer_guard_sin_writer_productivo` | **RED** |

Restauración verificada (`diff -q` idéntico) y copia temporal eliminada.

## 5 — Gaps cerrados (porciones W1)

G1, G2, G3 (W1), G4 (W1), G12 (loader), G13 (W1), G15, G16, G20 (W1). Ver `W1-CONTRACT.md` §6.

## 6 — Invariantes

- **Loader read-only / validators puros:** no hay write/update/repair en el camino de
  lectura; 0 escrituras fuera del escritor crudo.
- **PRODUCTIVE WRITER:** NONE (el escritor es crudo, sin evento; autoría R5).
- **LEGACY RUNTIME:** UNCHANGED; `ESCENAS` sigue autoritativo hasta W5.
- **CANONICAL INPUT:** STRUCTURED ONLY; **MARKDOWN INPUT:** NONE.
- **R3 COUPLING:** 0.
- **W0 REGRESSION:** 34 passed.

## 7 — Hallazgos

- **Product bugs encontrados:** 0.
- **Plan blockers:** 0. La única ambigüedad (error de esquema: `ErrorEstadoInvalido` §4.3 vs
  `ErrorGuionInvalido` §4.4) se resuelve a favor de §4.4, documentada en `W1-CONTRACT.md` §3;
  no reabre H1 ni R2-A1…A5.
- **LOWs de plan (L-01/L-02/L-03):** no tocados.

## 8 — Estado

- W0 regresión: 34. W1 focal: 30. Full: 3699. Quality: GREEN.
- Staged: 0. Commit: NONE. Producto R1/R3 intacto.
- Estado: **READY FOR SOL R2-W1 REVIEW**.
