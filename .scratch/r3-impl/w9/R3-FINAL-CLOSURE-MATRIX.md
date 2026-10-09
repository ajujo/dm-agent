# R3-FINAL-CLOSURE-MATRIX — R3-01…R3-06, DoD y fronteras

- **Base:** `6e19ccdba4da6c7adcee80e54db62c8433e3a707` · **Wave:** R3-W9 (conformance/docs).
- **Product semantic delta:** 0 (`git diff <base> -- src` vacío).

## R3-01…R3-06 (backlog)

| ID | Tarea | Aceptación | Evidencia | Estado |
|---|---|---|---|---|
| **R3-01** | Catálogos SRD-lite | Datos validados, licencia documentada | `test_catalogo_licencia.py` (3), `test_catalogo_esquema.py` (21), `test_catalogo_contenido.py` (15); `compendio/LICENSE` CC-BY-4.0 + `ATTRIBUTION.md` + `Catalogo.fuente` | **PASS** |
| **R3-02** | Flujo rápido asistido | Propuesta→ajuste→ficha/equipo válidos | `test_tools_personaje.py::test_crear_quick_persiste_exactamente_una_ficha`; `test_conformance_r3.py::test_paridad_rapido_completo` | **PASS** |
| **R3-03** | Flujo completo | Todas las elecciones válidas editables | `test_tools_personaje.py::test_crear_full_atributos_explicitos`; `test_conformance_r3.py::test_paridad_rapido_completo` | **PASS** |
| **R3-04** | Trasfondo y ficha Markdown | Persistidos y disponibles al DM | `test_personaje_markdown.py` (37); owner model en `ARQUITECTURA §11.4` | **PASS** |
| **R3-05** | Integración campaña | Personaje asociado y seleccionable | `test_seleccion_personaje.py` (24); `test_conformance_r3.py::test_g9_dos_fichas_seleccion_reinicio` | **PASS** |
| **R3-06** | Casos integrados | Marcial, lanzador, rápido y completo | `test_conformance_r3.py` (8: G6/G9/G10/G11/G12) | **PASS** |

**Resultado: 6/6 PASS.**

## Definition of Done R3 (literal, `PLAN-VERIFICATION-R3.md §5`)

| # | Criterio | Evidencia | Estado |
|---|---|---|---|
| 1 | Flujo rápido → `Ficha` válida persistida en pocos pasos | `test_conformance_r3.py::test_paridad_rapido_completo`, `test_tools_personaje.py::test_crear_quick_persiste_exactamente_una_ficha` | **PASS** |
| 2 | Flujo completo disponible y editable | `test_tools_personaje.py::test_crear_full_atributos_explicitos` | **PASS** |
| 3 | Sin material no-SRD; licencia a nivel de catálogo | `test_catalogo_licencia.py`, `test_catalogo_contenido.py` | **PASS** |
| 4 | Marcial y lanzador con selección activa sobreviven a reinicio | `test_conformance_r3.py::test_caso_marcial_fighter_rogue`, `::test_caso_lanzador_wizard_cleric`, `::test_g9_dos_fichas_seleccion_reinicio` | **PASS** |
| 5 | Markdown derivado determinista/idempotente; sin MD→`Ficha` | `test_personaje_markdown.py` (20 render + F1/F2/F3) | **PASS** |
| 6 | Ninguna ruta no-tool modifica la ficha; auditoría verde | `tests/test_auditoria_rutas_mutacion.py` (73 con coverage) | **PASS** |
| 7 | `Ficha` v1 legacy sin migración; sin `competencias` | `test_esquemas_f3.py::test_ficha_v1_legacy_sin_ids_valida`, `::test_ficha_rechaza_competencias` | **PASS** |

**DoD R3: PASS (7/7).**

## Casos integrados R3-06

| Caso | Camino productivo | Evidencia | Estado |
|---|---|---|---|
| Marcial | `personaje.crear(fighter/rogue)` | `test_caso_marcial_fighter_rogue` | **PASS** |
| Lanzador | `personaje.crear(wizard/cleric)` | `test_caso_lanzador_wizard_cleric` | **PASS** |
| Rápido | `personaje.proponer` → `personaje.crear` | `test_paridad_rapido_completo` | **PASS** |
| Completo | `personaje.crear` con atributos explícitos | `test_paridad_rapido_completo`, `test_crear_full_atributos_explicitos` | **PASS** |

## Fronteras

| Frontera | Comprobación | Estado |
|---|---|---|
| **R3/R2** | 0 imports de `esquemas.guion`/`esquemas.escena` en módulos R3 | **0 acoplamiento** |
| **R3/R4** | 0 campos/mecánica de `competencias`, conjuros, daño, economía, progresión en `Ficha`/catálogo | **0 leak** |
| **H2** | 4 clases + 4 especies + 4 trasfondos exactos; `paladin` ausente | **4+4+4 EXACTO** |
| **No-SRD** | Solo SRD 5.2.1/CC-BY-4.0; licencia/atribución presentes | **0 material no-SRD** |
| **R0-03/R1** | `estado/transicion.py` y el COMMIT R1-05 sin cambios semánticos durante R3 | **UNCHANGED** |
| **Autoridad activa** | `M.personaje_activo_id` única autoridad durable | **M ONLY** |
| **Create retry** | Interrumpido → R0-03 converge a 1 ficha/1 evento; completado → `personaje_id_ocupado` | **SOUND** |
| **Colisión** | No sobrescribe; no añade sufijo aleatorio | **SOUND** |
| **Selección recovery** | COMMIT idempotente; `obtener_activo` lee `M` confirmada | **SOUND** |
| **Markdown recovery** | Seams A/B/C (directo/arranque/durable) | **SOUND** |
| **Legacy** | Ficha sin IDs válida; sin inferencia/migración | **SOUND** |
| **Aislamiento de campaña** | create/read/select/Markdown por campaña; cross-campaña fail-closed | **SOUND** |

## Veredicto parcial

**R3 CLOSED CANDIDATE** — 0 Critical, 0 Moderate; R3-01…R3-06 6/6; G1–G14 14/14; A1–A6 6/6;
DoD 7/7; H2 4+4+4; fronteras R3/R2 y R3/R4 limpias.
