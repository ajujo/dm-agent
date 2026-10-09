# W9-LITERAL-CONTRACT — Extracción literal de Task 12/13 (plan R3 congelado)

- **Base:** `6e19ccdba4da6c7adcee80e54db62c8433e3a707` (main integrado tras R3-W8).
- **Fuente autoritativa:** `doc/plans/2026-10-06-r3-generador-personajes-asistido.md`
  §"Wave 9 — Integración, conformance y documentación" (líneas 531-572).
- **Regla:** este documento **no infiere**; cita literalmente el plan. Si el prompt de la
  tarea contradice el plan, manda el plan (no se detectó contradicción sustantiva).

## Wave 9 — Integración, conformance y documentación

> Documento: cierra G6/G10/G11/G12/G14. Es la última wave R3.

### Task 12: `tests/test_conformance_r3.py`

- **TDD scenario:** New feature — integración.
- **Authority:** `PLAN_FASES §R3.6`; `TEST-MAP-R3.md` G6/G10/G11/G12.
- **Files:** Create `tests/test_conformance_r3.py`.
- **Tests:** `pytest -q tests/test_conformance_r3.py`.
- **Step 1 — Casos:** flujo rápido y completo (paridad G6); marcial `fighter`/`rogue` sin
  competencias operativas (G10); lanzador `wizard`/`cleric` identidad sin conjuros (G11);
  persistencia + reinicio (G12); **G9**: dos fichas → `personaje.seleccionar` → reinicio
  conserva el activo; reintento de creación no duplica; `ficha.leer` válida.
- **Step 2 — Verde:** `wave-9/verde-conformance.txt`.
- **Step 3 — Formatear/lint + commit:**
  `test: casos integrados R3 marcial/lanzador rápido/completo (ref R3-06)`.

### Task 13: Documentación, ADR y bugs B-2/B-3/B-4

- **TDD scenario:** Trivial change — cierre documental.
- **Files:**
  - Create: `docs/esquemas/catalogo.md`, `docs/decisiones/00XX-personaje-srd-lite.md`.
  - Modify: `docs/esquemas/ficha.md` (B-2/B-3 + campos), `docs/ARQUITECTURA.md` §9/§11
    (toolset `personaje`, `fichas_md/`, B-4), `docs/PLAN_FASES.md`, `docs/BACKLOG.md`.
  - Test: `tests/test_catalogo_licencia.py`.
- **Tests:** `pytest -q tests/test_catalogo_licencia.py`.
- **Step 1 — Actualizar docs/ADR**, corrigiendo B-2/B-3/B-4. No resucitar
  `storage/personajes/`.
- **Step 2 — Gate completo:** `pytest && ruff check . && ruff format --check . &&
  mypy src/dm_agent && python scripts/check_linea_base.py`; `wave-9/linea-base.txt`.
- **Step 3 — Commit:**
  `docs: cierra documentación R3 y corrige desajustes B-2/B-3/B-4 (ref R3-01)`.

## Bugs documentales B-2/B-3/B-4 (de `.scratch/r3-plan/BUG-BOUNDARY-R3-R4.md`)

- **B-2:** `docs/esquemas/ficha.md` dice `bonificador_competencia ≥ 2`; el código permite
  `≥ 1`. Corregir el doc a `≥ 1`. **No** cambiar el esquema. Owner: W9.
- **B-3:** `docs/esquemas/ficha.md` omite `salvaciones_muerte_exitos`,
  `salvaciones_muerte_fallos`, `estabilizado`. Añadirlos. Owner: W9.
- **B-4:** `ARQUITECTURA §11` lista `personajes/<personaje_id>.json`; el código usa
  `fichas/<id>.json`. Corregir §11 a `fichas/` + documentar `fichas_md/`. **No** resucitar
  `storage/personajes/`; **no** borrar el directorio muerto. Owner: W9.

## Gaps de W9 (de `TEST-MAP-R3.md`)

| Gap | Descripción | Test previsto |
|---|---|---|
| **G6** | Paridad rápido ↔ completo | `test_conformance_r3.py::test_paridad_rapido_completo` |
| **G10** | Marcial sin competencias operativas | `test_conformance_r3.py::test_caso_marcial_fighter_rogue` |
| **G11** | Caster identidad sin conjuros | `test_conformance_r3.py::test_caso_lanzador_wizard_cleric` |
| **G12** | Persistencia / reinicio / idempotencia | `test_conformance_r3.py` (reinicio) |
| **G9** | Asociación + selección activa real (2 fichas → reinicio) | `test_conformance_r3.py` |
| **G14** | Boundary guard competencias | `test_esquemas_f3.py` + W9 |

## DoD R3 literal (`PLAN-VERIFICATION-R3.md §5`)

1. Flujo rápido → `Ficha` válida persistida en pocos pasos.
2. Flujo completo disponible y editable.
3. Sin material no-SRD; licencia documentada a nivel de catálogo.
4. Marcial y lanzador creados, persistidos, asociados y con **selección activa** sobreviven
   a reinicio (G9).
5. Markdown derivado determinista e idempotente; ninguna lectura de `.md` para construir
   `Ficha`.
6. Ninguna ruta no-tool modifica la ficha; auditoría de rutas verde.
7. `Ficha` v1 sigue cargando fichas legacy (Tyr) sin migración; sin `competencias`.

## Frontera de producto

Task 12/13 **no** autorizan cambios semánticos en `src/`. Delta `src/` esperado: **0**.
