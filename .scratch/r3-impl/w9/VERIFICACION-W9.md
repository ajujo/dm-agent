# VERIFICACION-W9 — Evidencia de ejecución (R3 conformance/docs)

- **Base:** `6e19ccdba4da6c7adcee80e54db62c8433e3a707` · **Worktree:** `~/Lab/Workspace/dm-agent-r3-w9` · rama `r3-w9`.
- **Import:** `PYTHONPATH=src`; `dm_agent.__file__` = `.../dm-agent-r3-w9/src/dm_agent/__init__.py`.
- **Modo:** sin commit, sin staging.

## 1. Contrato literal W9

Task 12 (`tests/test_conformance_r3.py`) y Task 13 (docs/ADR, B-2/B-3/B-4) extraídos en
`.scratch/r3-impl/w9/W9-LITERAL-CONTRACT.md`. No se detectó contradicción con el prompt.

## 2. Producto

`src/` delta vs base: **vacío** (`git diff <base> -- src` sin salida). No hay cambio semántico;
W9 es conformance + docs.

## 3. Task 12 — conformance

`tests/test_conformance_r3.py` (nuevo): 8 tests, GREEN.

| Test | Gap |
|---|---|
| `test_paridad_rapido_completo` | G6 |
| `test_caso_marcial_fighter_rogue` | G10/G14 |
| `test_caso_lanzador_wizard_cleric` | G11 |
| `test_persistencia_reinicio` | G12 |
| `test_g9_dos_fichas_seleccion_reinicio` | G9 |
| `test_g9_seleccion_ajena_falla_sin_mutar_m` | G9 |
| `test_creacion_retry_no_duplica` | G12 |
| `test_ficha_leer_valida` | DoD |

Evidencia: `.scratch/r3-plan/evidencia/wave-9/verde-conformance.txt` (`8 passed`).

## 4. Task 13 — documentación

| Archivo | Cambio |
|---|---|
| `docs/esquemas/catalogo.md` | NUEVO: forma del catálogo, fuente única, H2 4+4+4, frontera R4 |
| `docs/decisiones/0019-personaje-srd-lite.md` | NUEVO ADR: H2, IDs canónicos, `Ficha` v1, sin competencias, caster identidad, selección, Markdown derivado |
| `docs/decisiones/README.md` | índice ADR-0019 |
| `docs/esquemas/ficha.md` | **B-2**: `bonificador_competencia ≥ 1`; **B-3**: `salvaciones_muerte_exitos`/`_fallos`/`estabilizado`; campos R3 (`*_id`, `historia`, `procedencia`) + `ProcedenciaValor/Mecanica` |
| `docs/ARQUITECTURA.md` | §9 toolset `personaje` implementado; **B-4** §11 `fichas/` + `fichas_md/`; §11.4 owner model (A/B/C) |
| `docs/PLAN_FASES.md` | R3 CERRADA, subfases ✅, conformance |
| `docs/BACKLOG.md` | R3-01…R3-06 ✅ + estado CERRADA |

`storage/personajes/` **no** se resucita (B-4). Test de licencia: `tests/test_catalogo_licencia.py` (3 GREEN).

## 5. Gate completo (Task 13 Step 2)

Evidencia: `.scratch/r3-plan/evidencia/wave-9/linea-base.txt`.

| Comando | Resultado |
|---|---|
| `PYTHONPATH=src pytest -q` | **4104 passed** (4096 base + 8 W9) |
| `ruff check src tests scripts` | ✅ |
| `ruff format --check src tests scripts` | ✅ 361 files |
| `mypy src/dm_agent` | ✅ 113 source files |
| `scripts/check_linea_base.py` | ✅ |

Focales relevantes: W8 focal 37 · W7 24 · selector 111 · W6 48 · W4 50 · R1 101 · R2 138 · auditorías 73.

## 6. Walkthrough final (producto real)

1. **catálogo** — `personaje.catalogo` → H2 4+4+4 exacto (G1).
2. **elegir/ajustar** — `personaje.proponer` rellena atributos + equipo; `personaje.validar` (G3).
3. **crear** — `personaje.crear` (marcial `fighter`, lanzador `wizard`) (G4/G5/G10/G11).
4. **persistir `Ficha`** — `campañas/<c>/fichas/<id>.json` (G12).
5. **producir Markdown** — `campañas/<c>/fichas_md/<id>.md` == render(`Ficha`); divergencia `False` (G8).
6. **seleccionar** — `personaje.seleccionar` vía COMMIT → `M.personaje_activo_id` (G9).
7. **leer activo** — `personaje.obtener_activo` lee `M` confirmada.
8. **reinicio/recovery** — nueva lectura de `M` conserva el activo (G9/G12).
9. **Markdown current** — regenerable/idempotente tras mutación/recovery (W8).

## 7. Sensibilidad

W9 es conformance/docs; no introduce una campaña nueva de mutantes. Se conservan las
sensibilidades load-bearing revisadas de W0–W8 (A–E renderer; F–I normal; J–M arranque;
N–Q live durable; R/S gap durable limpio), todas RED y sin residuo. No se debilita ninguna.

## 8. Estado

Product semantic delta **0** · `src/` delta **0** · CONFORMANCE **GREEN** · FULL **4104** · QUALITY **GREEN**.
