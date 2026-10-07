# W3-CONTRACT — R3 Wave 3: Ficha canónica (IDs, historia, procedencia) y compatibilidad legacy

- **Wave:** W3 del plan R3 (Task 5). **Ticket:** R3-01.
- **Base/worktree:** `c6ac7256d35b7148ff49f128ce0331489703cd1e` · `~/Lab/Workspace/dm-agent-r3-w3` · rama `r3-w3`.
- **Autoridad:** plan R3 §Wave 3 (Task 5); `H2-FROZEN.md`; `PLAN-CORRECTION-R3.md`
  (F-1/F-2/F-10); `TEST-MAP-R3.md` (G13/G14); `BUG-BOUNDARY-R3-R4.md` (B-1);
  `VERIFICACION-SOL-PLAN-R3-CLOSURE.md`.
- **Modo:** implementación W3. Sin commit, sin staging.

## 1. Propósito

Fijar la identidad canónica de personaje de R3 (`clase_id`/`especie_id`/`trasfondo_id`)
con un **único validador compartido**, integrarlo en `ficha.guardar`/`ficha.actualizar`, y
preservar la compatibilidad legacy (ficha v1 sin IDs, sin inferencia, sin migración).
No implementa creación (W4) ni tools nuevas (W5/W6).

## 2. Ficheros

**Producto (modificados):**
- `src/dm_agent/esquemas/ficha.py` — `ProcedenciaValor`, `ProcedenciaMecanica` y campos
  opcionales de `Ficha`.
- `src/dm_agent/esquemas/__init__.py` — reexporta `ProcedenciaMecanica`/`ProcedenciaValor`.
- `src/dm_agent/herramientas/ficha.py` — integración del validador y derivación de display.

**Producto (creado):**
- `src/dm_agent/personaje/identidad.py` — validador compartido.

**Tests:**
- `tests/test_esquemas_f3.py` (modificado; +5 tests, sin debilitar los existentes).
- `tests/test_personaje_identidad.py` (creado; 16 tests).

`compendio/` (H2) sin cambios. Sin dependencia de R2.

## 3. Campos de `Ficha`

`version_schema` **sigue en 1** (R3-A2, sin bump). Campos nuevos, todos aditivos/opcionales:

| Campo | Tipo | Default |
|---|---|---|
| `clase_id` | `str \| None` | `None` |
| `especie_id` | `str \| None` | `None` |
| `trasfondo_id` | `str \| None` | `None` |
| `historia` | `str` | `""` |
| `procedencia` | `ProcedenciaMecanica \| None` | `None` |

`ProcedenciaValor {fuente, metodo}` y `ProcedenciaMecanica {fuente, hp_max, ca,
bonificador_competencia: ProcedenciaValor}` (F-10: **sin** `componentes`/DSL).
**NO** se declara `competencias` (R3-A3 = R4-01); `extra="forbid"` la rechaza → G14.

## 4. Validador compartido

`src/dm_agent/personaje/identidad.py`:

- `PARES_IDENTIDAD = (("clase_id","clase"),("especie_id","raza"),("trasfondo_id","trasfondo"))`.
- `nombre_canonico(catalogo, id_field, id_valor) -> str | None`.
- `validar_identidad_canonica(ficha, catalogo) -> list[str]`:
  - `*_id` presente ⇒ debe existir en el catálogo y el display debe igualar su `nombre`.
  - `*_id` ausente ⇒ legacy, sin check (sin inferencia del display → ID).

El catálogo se toma del loader existente (W1/W2); **no** hay mapas hardcodeados en las tools.

## 5. Integración en tools

- **`ficha.guardar`:** tras validar el esquema, valida la identidad canónica. Mismatch o ID
  desconocido ⇒ `ok=False` y **0 persistencia**. Una ficha legacy sin IDs **no** carga el
  catálogo (no depende de su disponibilidad).
- **`ficha.actualizar`:**
  - Si `cambios` trae un `*_id` y **no** trae su display ⇒ el display se **deriva** del
    catálogo (`clase_id="wizard"` produce `clase="Mago"`).
  - Si `cambios` trae el display (o el par contradictorio) ⇒ no se deriva; el resultado se
    valida con el validador compartido y un par divergente **falla** sin persistir.
  - El evento `ficha_actualizada` lista los campos realmente escritos (incluido el display
    derivado).
- `ficha.validar` sigue siendo solo-schema (el plan asigna la validación de catálogo a
  guardar/actualizar).

## 6. Compatibilidad legacy

- Ficha v1 sin IDs: válida, `version_schema=1`, display libre intacto.
- Sin inferencia display → ID, sin fuzzy match, sin migración automática.
- Regresión tipo Tyr (`clase="Guerrero"`, `raza="Humano"`, sin IDs): `ficha.guardar` OK y
  **no** añade IDs (`test_guardar_legacy_tyr_sin_ids_ok_y_sin_inferencia`).

## 7. Non-goals

No creación/HP/CA/proficiencia (W4); no tools nuevas (W5/W6); no selección activa (W7); no
Markdown (W8); no conformance (W9). Sin `competencias`/hechizos; sin cambio de H2; sin
resolver la LOW de armadura pesada (W4, tracked).
