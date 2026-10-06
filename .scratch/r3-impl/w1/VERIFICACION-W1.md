# VERIFICACION-W1 — Evidencia de ejecución de la Wave 1 (R3)

- **Base:** `3e742d7cd02761723cc4ffe312fbce7d17a4e6e2`.
- **Worktree:** `~/Lab/Workspace/dm-agent-r3-w1` · rama `r3-w1`.
- **Entorno:** conda `rpg`, Python 3.11.14, pytest 9.1.0.
- **Modo:** sin commit, sin staging.

## 1. Ciclo TDD

| Paso | Comando | Resultado |
|---|---|---|
| RED esquema | `pytest -q tests/test_catalogo_esquema.py` | **error de colección**: `No module named 'dm_agent.esquemas.catalogo'` |
| GREEN esquema | idem | **21 passed** |
| RED loader | `pytest -q tests/test_catalogo_loader.py` | **error de colección**: `No module named 'dm_agent.personaje'` |
| GREEN loader | idem | **17 passed** |

Evidencia literal: `.scratch/r3-plan/evidencia/wave-1/{red-esquema,verde-esquema,red-loader,verde-loader}.txt`.

## 2. Conteos de test

| Suite | Resultado |
|---|---|
| W1 focal (`test_catalogo_esquema.py` + `test_catalogo_loader.py`) | **38 passed** |
| Regresión W0 (`test_catalogo_licencia.py`) | **3 passed** |
| Regresión R2-W0 (`test_guion_esquema.py`) | **34 passed** |
| Suite completa `pytest -q` | **3707 passed** (3669 base + 38 W1) |

`full.txt` archivado tras `ruff format` (bytes finales): **3707 passed** en 287 s.

## 3. Calidad

| Gate | Comando | Resultado |
|---|---|---|
| Ruff lint | `ruff check src tests scripts` | ✅ All checks passed |
| Ruff format | `ruff format --check src tests scripts` | ✅ 327 files already formatted |
| mypy | `mypy src/dm_agent` | ✅ no issues in 101 source files |
| Perfil | `python scripts/check_perfil.py` | ✅ |
| Regresión baseline | `python scripts/check_linea_base.py` | ✅ |

`ruff format` se aplicó a `src/dm_agent/personaje/catalogo.py` y
`tests/test_catalogo_esquema.py` (solo formato); focal re-verificado después (38 passed).

## 4. Sensibilidad (copias aisladas fuera del repo)

Probes en `/tmp/w1-sens/<mutante>` (copia de `src/` con **una** guarda desactivada;
`PYTHONPATH` al mutante). Cada mutante debe tumbar exactamente el test que lo cubre:

| Mutante | Guarda desactivada | Test | Resultado |
|---|---|---|---|
| control | ninguna (`src-base`) | 5 tests | 5 passed |
| m1 | `extra="forbid"` → `"ignore"` | `test_entrada_clase_rechaza_fuente_por_entrada` | **1 failed** ✅ |
| m2 | unicidad de id de entrada | `test_id_duplicado_en_clases_rechazado` | **1 failed** ✅ |
| m3 | gate de `version_schema` | `test_version_schema_dos_rechazado` | **1 failed** ✅ |
| m4 | validador de slug | `test_id_con_mayusculas_rechazado` | **1 failed** ✅ |
| m5 | `validar_referencias_equipo` en el loader | `test_objeto_id_duplicado` | **1 failed** ✅ |

Evidencia literal: `.scratch/r3-plan/evidencia/wave-1/sensibilidad.txt`. El worktree no se
mutó en ningún mutante (0 staging, 0 tracked modificado salvo los ficheros W1).

## 5. Límites verificados

- `src/dm_agent/esquemas/ficha.py`: **0 cambios**.
- `compendio/srd_5.2.1/`: solo `README.md` (**0 contenido W2**).
- Sin import de R2 (`dm_agent.esquemas.guion`) en los módulos nuevos.
- Sin tools (`herramientas`) en `personaje/`.
- `git diff --stat`: solo `src/dm_agent/esquemas/__init__.py` (+19).
- **0 staged**.

## 6. Desviaciones y notas

- **Unicidad de `objeto_id` solo en el loader.** El encargo del subagente pedía un
  `model_validator` en `PaqueteCreacion` que rechazara `objeto_id` repetido *y* que
  `validar_referencias_equipo` lo detectara. Se implementó **solo** en el loader
  (`validar_referencias_equipo`), porque el plan separa Task 2 (esquema: "unicidad de IDs"
  de entrada) de Task 3 (loader: `validar_referencias_equipo`). Si estuviera en el esquema,
  el loader no podría producir nunca un catálogo con duplicados y la función quedaría sin
  caso observable. Un solo dueño, ejercitable.
- **Metadata de fuente en `clases.json`.** Punto bajo-especificado por el plan (ver
  `W1-CONTRACT.md §4`): se eligió el fichero raíz para que la fuente exista una sola vez.
- **Editable install.** Para que `pytest`/`mypy` resolvieran el código del worktree
  (el `.pth` editable apuntaba al repo principal), se ejecutó `pip install -e .` desde
  `~/Lab/Workspace/dm-agent-r3-w1` (flujo canónico por wave, AGENTS §4). Efecto lateral:
  el entorno `rpg` queda apuntando a este worktree hasta que se reinstale desde otra ruta.
- **LOW de W0 no tocado:** `compendio/README.md` sigue desactualizado (fuera de W0/W1).

## 7. Veredicto

R3-W1 COMPLETE, PENDING SOL REVIEW. Cierra el tramo **forma** de G1 (esquema + loader).
W2 conserva el contenido H2 y el `Catalogo.fuente` real.
