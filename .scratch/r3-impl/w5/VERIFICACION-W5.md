# VERIFICACION-W5 — Evidencia de ejecución de la Wave 5 (R3)

- **Base:** `afdf333e83e2bc8a1c63ff53363c8eeba900c6b8`.
- **Worktree:** `~/Lab/Workspace/dm-agent-r3-w5` · rama `r3-w5`.
- **Entorno:** conda `rpg`, Python 3.11, pytest.
- **Import provenance:** todas las corridas con `PYTHONPATH=src`; `dm_agent.__file__` =
  `.../dm-agent-r3-w5/src/dm_agent/__init__.py`.
- **Modo:** sin commit, sin staging.

## 1. Ciclo TDD

| Paso | Comando | Resultado |
|---|---|---|
| RED | `pytest -q tests/test_tools_personaje.py` | `ModuleNotFoundError: No module named 'dm_agent.herramientas.personaje'` |
| GREEN | idem | **33 passed** |

Evidencia: `.scratch/r3-plan/evidencia/wave-5/{red-readtools,verde-readtools}.txt`.

## 2. Corridas

| Suite | Comando | Resultado |
|---|---|---|
| W5 focal | `tests/test_tools_personaje.py` | **33 passed** |
| R3 W0–W4 | catálogo + ficha + `personaje_identidad` + `personaje_creacion` | **168 passed** |
| R2 guion | `test_guion_*` + `test_render_guion` | **88 passed** |
| Suite completa | `PYTHONPATH=src pytest -q` | **3951 passed** (3918 base + 33) |

Auditorías relevantes: `test_auditoria_rutas_mutacion.py` **70 passed**,
`test_w9_tool_coverage.py` **3 passed**, `test_planificadores_reales.py` +
`test_fase0_readonly.py` **25 passed**.

## 3. Calidad

| Gate | Resultado |
|---|---|
| `ruff check src tests scripts` | ✅ All checks passed |
| `ruff format --check src tests scripts` | ✅ 349 files already formatted |
| `mypy src/dm_agent` | ✅ 110 source files |
| `python scripts/check_perfil.py` | ✅ |
| `python scripts/check_linea_base.py` | ✅ |

## 4. Pureza

Matriz completa en `READ-PURITY-MATRIX-W5.md`. Resumen de la sonda: las cuatro tools
`ok=True`, `eventos=0`, `bytes_delta=0`. Las guardas de test cubren además ficha/M/legacy
byte-idénticos y `mutante=False` en los cuatro planes.

## 5. Sensibilidad (copias aisladas `/tmp/w5-sens`)

Control base **33 passed**; control final **33 passed**, sin residuo.

| Mutante | Resultado |
|---|---|
| m1 `proponer` escribe borrador | **1 failed** |
| m2 `validar` escribe (guardar) | **1 failed** |
| m3 `obtener_activo` escribe selección | **1 failed** |
| m4 `catalogo` añade no-H2 | **3 failed** |
| m5 mapa de identidad hardcodeado | **1 failed** |
| m6 `proponer` ignora contrato de equipo W4 | **2 failed** |
| m7 tool omitida de `TOOLS_LECTURA` | **2 failed** |
| m8 tool clasificada mutante (eventos) | **3 failed** |

Evidencia: `.scratch/r3-plan/evidencia/wave-5/sensibilidad.txt`.

## 6. Límites verificados

- **0 escrituras / 0 eventos / 0 COMMIT**: sonda + tests.
- **H2 intacto**: `git diff <base> -- compendio/` vacío; 4+4+4; `paladin` ausente; `fuente`
  solo a nivel de catálogo (sin `fuente` por entrada).
- **Sin tools effectful**: no existen `personaje.crear`/`seleccionar`/`guardar`; solo
  menciones en docstrings.
- **`FAMILIAS_MUTANTES` intacto**: `test_auditoria_rutas_mutacion.py` verde y sin diff.
- **W5 no toca `nucleo/bucle.py`** ni el wiring productivo (W6).
- **Legacy Tyr intacto**: leer el activo no reescribe la ficha.
- **Reutiliza W4**: proponer/validar delegan; no se reabre el subconjunto de equipo (F1) y no
  hay mapas de identidad hardcodeados.
- **R2 coupling 0**.

## 7. Veredicto

**R3-W5 COMPLETE — PENDING SOL REVIEW.** Cuatro tools PUBLIC read-only registradas en
`TOOLS_LECTURA` y en el registro de planificadores read-only, con pureza verificada por
bytes y sin eventos. Frontera W5 (lectura) / W6 (creación) / W7 (selección) respetada.
