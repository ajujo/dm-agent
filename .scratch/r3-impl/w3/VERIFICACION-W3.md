# VERIFICACION-W3 — Evidencia de ejecución de la Wave 3 (R3)

- **Base:** `c6ac7256d35b7148ff49f128ce0331489703cd1e`.
- **Worktree:** `~/Lab/Workspace/dm-agent-r3-w3` · rama `r3-w3`.
- **Entorno:** conda `rpg`, Python 3.11.14, pytest 9.1.0.
- **Import provenance:** todas las corridas con `PYTHONPATH=src`; `dm_agent.__file__` =
  `.../dm-agent-r3-w3/src/dm_agent/__init__.py`.
- **Modo:** sin commit, sin staging.

## 1. Ciclo TDD

| Paso | Comando | Resultado |
|---|---|---|
| Baseline (Step 1) | `pytest -q tests/test_esquemas_f3.py tests/test_tools_ficha.py` | **41 passed** |
| RED | `pytest -q tests/test_esquemas_f3.py tests/test_tools_ficha.py tests/test_personaje_identidad.py` | **2 errores de colección** (`No module named 'dm_agent.personaje.identidad'`; `ProcedenciaMecanica/Valor` no exportados) |
| GREEN | idem | **62 passed** |

Evidencia: `.scratch/r3-plan/evidencia/wave-3/{red-identidad,verde-identidad}.txt`.

## 2. Corridas

| Suite | Comando | Resultado |
|---|---|---|
| Focal W3 | `pytest -q tests/test_esquemas_f3.py tests/test_tools_ficha.py tests/test_personaje_identidad.py` | **62 passed** (41 base + 21 nuevos: 5 en `test_esquemas_f3.py` + 16 en `test_personaje_identidad.py`) |
| R3-W0 | `tests/test_catalogo_licencia.py` | **3 passed** |
| R3-W1 | `tests/test_catalogo_esquema.py tests/test_catalogo_loader.py` | **38 passed** |
| R3-W2 | `tests/test_catalogo_contenido.py` | **15 passed** |
| R2 | `tests/test_guion_esquema.py tests/test_guion_loader.py tests/test_guion_validadores.py tests/test_render_guion.py` | **88 passed** |
| Suite completa | `PYTHONPATH=src pytest -q` | **3797 passed** (3776 base + 21) |

## 3. Calidad

| Gate | Resultado |
|---|---|
| `ruff check src tests scripts` | ✅ All checks passed |
| `ruff format --check src tests scripts` | ✅ 336 files already formatted (se aplicó `ruff format` a `herramientas/ficha.py`) |
| `mypy src/dm_agent` | ✅ 105 source files |
| `python scripts/check_perfil.py` | ✅ |
| `python scripts/check_linea_base.py` | ✅ |

## 4. Sensibilidad (copias aisladas `/tmp/w3-sens`, fuera del repo)

Control `base`: **62 passed**. Cada mutante altera UNA guarda:

| Mutante | Cambio | Resultado |
|---|---|---|
| m1 | desactivar la comparación display en `validar_identidad_canonica` | **6 failed** (mismatch clase/raza/trasfondo + guardar/actualizar) |
| m2 | quitar `_validar_identidad_ficha` de `_calcular_ficha_guardar` | **2 failed** (`guardar` mismatch/desconocido persiste) |
| m3 | quitar derivación + validación de `_calcular_ficha_actualizar` | **4 failed** (derivación y mismatch de actualizar) |
| m4 | inferir `clase_id` del display legacy en `guardar` | **1 failed** (`test_guardar_legacy_tyr_sin_ids_ok_y_sin_inferencia`) |
| m5 | `Ficha.version_schema` 1 → 2 | **3 failed** (legacy v1) |
| m6 | añadir `competencias` a `Ficha` | **1 failed** (`test_ficha_rechaza_competencias`) |

## 5. Límites verificados

- `compendio/` diff vs base = **0** (H2 4+4+4 intacto).
- Sin import de R2 (`guion`/`render`) en `personaje/identidad.py` ni en `herramientas/ficha.py`.
- `Ficha.version_schema` sigue en **1**; sin migración automática ni inferencia.
- Sin `competencias`/hechizos en `Ficha`.
- Sin lógica de creación/CA/HP/proficiencia; sin selección activa.
- **0 staged**.

## 6. Decisiones y notas

- **Derivación solo cuando el display no viaja en `cambios`.** Si el llamador manda el par
  contradictorio (`clase_id="wizard", clase="Guerrero"`), no se pisa su display: falla el
  validador (el plan Step 4 exige que el mismatch vía `actualizar` falle). Si solo manda
  `clase_id`, se deriva el display (Step 4).
- **Carga perezosa del catálogo.** Una ficha legacy sin IDs no carga el catálogo; con IDs,
  un catálogo indisponible es error tipado (`catálogo no disponible: ...`).
- **Evento `ficha_actualizada`** lista la unión de `cambios` y displays derivados.
- `ficha.validar` permanece solo-schema (owner de la validación de catálogo:
  `guardar`/`actualizar`, según plan).
- LOW de armadura pesada de W2 **no** tocada (owner R3-W4).

## 7. Veredicto

R3-W3 COMPLETE, PENDING SOL REVIEW. Cierra G13 (compat v1 sin IDs) y G14 (R3 no introduce
`competencias`), con identidad canónica compartida y compatibilidad legacy. Sin cambios en
H2, sin creación, sin R2.
