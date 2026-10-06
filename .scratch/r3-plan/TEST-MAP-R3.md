# TEST-MAP-R3 — Gaps G1–G14 → waves → tests (remapeado tras Sol)

- **Base:** `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`
- Resuelve F-1…F-11; adjudicaciones R3-A1…A6 congeladas.
- Sin tests productivos editados en PLAN. Toda fila tiene **owner wave**.

| Gap | Descripción | Wave owner | Test previsto |
|---|---|---|---|
| **G1** | Catálogo SRD-lite + licencia (`compendio/LICENSE`), metadata a nivel de catálogo | **W0+W1+W2** | `test_catalogo_licencia.py`, `test_catalogo_esquema.py`, `test_catalogo_contenido.py` |
| **G2** | ID de catálogo inválido | **W4, W5, W6** | `test_personaje_creacion.py` (clase/especie/trasfondo desconocidos); `test_tools_personaje.py` |
| **G3** | Personaje incompleto / required choices | **W4, W5** | `test_personaje_creacion.py::test_borrador_incompleto_lista_faltantes` |
| **G4** | Flujo rápido asistido | **W6** | `test_tools_personaje.py::test_flujo_rapido_propone_confirma_persiste` |
| **G5** | Flujo completo editable | **W6** | `test_tools_personaje.py::test_flujo_completo_edita_elecciones` |
| **G6** | Paridad rápido ↔ completo | **W9** | `test_conformance_r3.py::test_paridad_rapido_completo` |
| **G7** | Equipo inicial desde catálogo | **W4, W6** | `test_personaje_creacion.py::test_equipo_inicial_persiste` (refs válidas) |
| **G8** | Markdown ficha + trasfondo sin drift | **W8** | `test_personaje_markdown.py` (determinista, idempotente, divergencia) |
| **G9** | Asociación + **selección activa real** | **W6 (asoc.) + W7 (selección)** | `test_seleccion_personaje.py`: 2 fichas → seleccionar A → seleccionar B → reinicio = B; wrong-campaign falla |
| **G10** | Caso marcial sin competencias operativas | **W9** | `test_conformance_r3.py::test_caso_marcial_fighter_rogue` |
| **G11** | Caster identidad sin conjuros | **W4, W6, W9** | `test_personaje_creacion.py` (sin campos de hechizo); `test_conformance_r3.py::test_caso_lanzador_wizard_cleric` |
| **G12** | Persistencia / reinicio / idempotencia | **W6, W7, W9** | `test_tools_personaje.py` (id ocupado, no parcial); `test_seleccion_personaje.py` (recovery); `test_conformance_r3.py` (reinicio) |
| **G13** | No-bump compatible con `Ficha` v1 | **W3 (documental)** | Sin test de gate; `test_esquemas_f3.py::test_ficha_v1_legacy_sin_ids_valida`; reetiquetado |
| **G14** | Boundary guard competencias | **W3, W9** | `test_esquemas_f3.py::test_ficha_rechaza_competencias`; B-1 R4-owned |

## Cambios respecto al mapa rechazado

- **G9** ahora exige selección de 2 fichas + reinicio (W7), no solo asociación.
- **G14** ya no es «competencias activas»: es la guarda de que R3 **no** introduce
  `competencias`; B-1 queda en R4-01.
- **G13** deja de fingir un gate: se documenta la compatibilidad por presencia/ausencia.
- **G11** caster = identidad, se testea la ausencia de requisitos de conjuros en R3.
- F-1 añade tests de mismatch ID↔display en `ficha.guardar` y `ficha.actualizar`.

## Reglas de test (heredadas)

- Sin `parametrize`, `xfail`, `skip`, `# noqa`, `subprocess.*` (AGENTS §15, R0-04).
- Suite mono-tona (ADR-0007); tests con `tmp_path`, nunca `storage/` real.
- Tests de catálogo no copian contenido reglamentario más allá de IDs/facts mínimos.
