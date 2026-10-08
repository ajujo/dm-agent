# VERIFICACION-W7 — Evidencia de ejecución de la Wave 7 (R3)

- **Base:** `8b22eda84c0630ec593ce3e0a0cc2015b2541a84`.
- **Worktree:** `~/Lab/Workspace/dm-agent-r3-w7` · rama `r3-w7`.
- **Import provenance:** `PYTHONPATH=src`; `dm_agent.__file__` =
  `.../dm-agent-r3-w7/src/dm_agent/__init__.py`.
- **Modo:** sin commit, sin staging.

## 1. Ciclo TDD

| Paso | Comando | Resultado |
|---|---|---|
| RED | `pytest -q tests/test_seleccion_personaje.py` contra el producto base | `ImportError: cannot import name 'planificar_personaje_seleccionar'` |
| GREEN | idem contra el producto W7 | **17 passed** |

Evidencia: `.scratch/r3-plan/evidencia/wave-7/{red-seleccion,verde-seleccion}.txt`.

## 2. Corridas

| Suite | Resultado |
|---|---|
| W7 focal (`tests/test_seleccion_personaje.py`) | **17 passed** |
| Selector (`tests/test_tool_selection.py`) | **111 passed** (107 + 4 de selección) |
| W4 focal | **50 passed** |
| R1 recovery (`test_commit_crash`/`test_transicion_estado`/`test_transicion_tools`/`test_ancla_commit_integration`) | **101 passed** |
| R2 (`guion` + `test_migracion_r1_06`) | **138 passed** |
| Auditoría de rutas + tool coverage | **73 passed** |
| Suite completa | **4047 passed** (4026 base + 21) |

## 3. Calidad

| Gate | Resultado |
|---|---|
| `ruff check src tests scripts` | ✅ |
| `ruff format --check src tests scripts` | ✅ 358 files |
| `mypy src/dm_agent` | ✅ 112 source files |
| `scripts/check_perfil.py` / `scripts/check_linea_base.py` | ✅ / ✅ |

## 4. Sensibilidad (copias aisladas)

Control base **17 passed**; control final **17 passed**, sin residuo.

| Mutante | Resultado |
|---|---|
| A: selección baja de combate | **1 failed** |
| B: única ficha sobre predecesor | **1 failed** |
| C: `personaje.seleccionar` escribe `M` directo | **2 failed** (auditoría de rutas) |
| D: sin validación de pertenencia a `fichas` | **2 failed** |
| G: COMMIT emite `version_schema=2` | **1 error** (gate de esquema) |

Evidencia: `.scratch/r3-plan/evidencia/wave-7/sensibilidad.txt`.

## 5. Límites verificados

- **Autoridad única:** `M.personaje_activo_id`; sin fichero/sidecar/caché.
- **Sin writer directo de `M`:** solo `turno.confirmar`/`guardar_estado_confirmado`.
- **M v3 preservado:** `version_schema=3`, `escena_actual`/`capitulo_id` intactos (test
  `test_seleccion_preserva_escena_y_capitulo_m_v3`).
- **Wrong-campaign/missing:** fail-closed en el planner, 0 escrituras.
- **W5 `obtener_activo`:** lee `M` confirmado; tras COMMIT devuelve el seleccionado.
- **W6 creación:** sin regresión (el factory añade `personaje.seleccionar`; creación no
  selecciona).
- **`FAMILIAS_MUTANTES`:** sin nueva familia (ya `crear_tools_personaje`); tablas de
  escritores intactas.
- **H2** 4+4+4; sin competencias/hechizos; R2 coupling 0.

## 6. Veredicto

**R3-W7 COMPLETE — PENDING SOL HIGH-RISK REVIEW.** Selección explícita por COMMIT, precedencia
determinista con selección máxima, representación por contenedora pura + `ToolInvocationPlan`,
sin segunda autoridad y con `M` v3 preservado.
