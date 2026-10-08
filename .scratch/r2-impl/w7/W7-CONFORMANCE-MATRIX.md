# W7-CONFORMANCE-MATRIX — R2 W0–W6 end-to-end conformance

> **Conformance artifact (not committed; W7 = docs/conformance only).** Base
> `8b22eda84c0630ec593ce3e0a0cc2015b2541a84`. Worktree `~/Lab/Workspace/dm-agent-r2-w7`,
> branch `r2-w7`. Autoridad: `doc/plans/2026-10-06-r2-script-escena-verdad.md`;
> `.scratch/r2-plan/TEST-MAP-R2.md` §1 (G1–G20).
>
> **Import provenance:** `PYTHONPATH=src`; `dm_agent.__file__` =
> `~/Lab/Workspace/dm-agent-r2-w7/src/dm_agent/__init__.py`. **Product semantic delta: 0**
> (`git diff HEAD -- src/ scripts/migraciones/` = ∅; tree `src/dm_agent` =
> `b4c5d7e47b4cb82da44e6a4f66e8b99663f8eed8`).

## 1 — G1–G20 → wave, test, result

| gap | propiedad | wave | test (nodeid) | resultado |
|---|---|---|---|---|
| G1 | IDs colgantes | W1 | `test_guion_validadores.py::test_accion_destino_desconocido_falla` | PASS |
| G2 | requisitos imposibles | W1 | `test_guion_validadores.py::test_requisito_objeto_inexistente_falla` | PASS |
| G3 | ventana inexistente | W1+W5 | `test_guion_validadores.py::test_acceso_destino_inexistente`; `test_escena_estructurada.py::test_destino_desconocido_falla` | PASS |
| G4 | llave inexistente | W1+W5 | `test_guion_validadores.py::test_llave_inexistente_falla`; runtime W5 | PASS |
| G5 | fuga capítulo futuro | W4 | `test_anti_spoiler.py::test_capitulo_futuro_no_entra` | PASS |
| G6 | fuga escena futura | W4 | `test_anti_spoiler.py::test_escena_futura_no_entra`, `::test_escena_futura_mismo_capitulo_no_entra` | PASS |
| G7 | fuga campo oculto | W0+W4 | `test_guion_esquema.py::test_visibilidad`; `test_anti_spoiler.py::test_oculto_excluido` | PASS |
| G8 | fuga NPC/tesoro/final | W4 | `test_anti_spoiler.py::test_npc_secreto_excluido`, `::test_tesoro_final_excluidos` | PASS |
| G9 | fuga por render | W2+W4 | `test_render_guion.py::test_render_no_futuro` | PASS |
| G10 | fuga tool-result | W5 | `test_escena_estructurada.py::test_datos_sin_futuro_ni_oculto` | PASS |
| G11 | migración de fixture (equivalencia estricta) | W3 | `test_fixture_8_escenas.py::test_equivalencia_8_escenas` + `test_no_hechos_nuevos` | PASS |
| G12 | loader/render | W1+W2 | `test_guion_loader.py`, `test_render_guion.py` | PASS |
| G13 | binding campaña/aventura | W1+W5 | `test_guion_loader.py::test_binding_y_aventura`; `test_escena_estructurada.py::test_aventura_activa_inexistente_falla` | PASS |
| G14 | capítulo en `M` | W6 | `test_migracion_002_v2_a_v3.py`, `test_coherencia_escena_capitulo.py`, `test_commit_target.py` | PASS |
| G15 | timeline | W1 | `test_guion_validadores.py::test_timeline_orden_y_refs` | PASS |
| G16 | conexiones | W1 | `test_guion_validadores.py::test_conexion_y_alcance` | PASS |
| G17 | auth vs runtime | W0+W5 | `test_guion_esquema.py::test_script_sin_runtime`; `test_escena_estructurada.py::test_ast_sin_dependencia_de_escenas` | PASS |
| G18 | suite anti-spoiler | W4 | `test_anti_spoiler.py` (matriz AS-1…AS-11) | PASS |
| G19 | boundary disclosure | W4 | `test_disclosure_boundary.py`, `test_contexto_guion_sin_guion_crudo` | PASS |
| G20 | auditoría writers | W0+W1 | `test_auditoria_rutas_mutacion.py` | PASS |

## 2 — Commands and results

| gate | comando | resultado |
|---|---|---|
| W0–W3 | `pytest test_guion_{esquema,loader,validadores}.py test_render_guion.py` | 88 passed |
| W3 equivalence | `pytest test_fixture_8_escenas.py test_propiedad_equivalencia_r2.py` | (incl. en 55) |
| W4 | `pytest test_anti_spoiler.py test_disclosure_boundary.py` | 44 passed |
| W5 | `pytest test_escena_estructurada.py test_propiedad_equivalencia_r2.py test_fixture_8_escenas.py` | 55 passed |
| W6 | `pytest test_migracion_002_v2_a_v3.py test_coherencia_escena_capitulo.py test_migracion_v3_produccion.py` | 26 passed |
| R1-05/R1-06 + crash | `pytest test_conformance_r1_0{5,6}.py test_scene_durable_ownership.py test_producer_crash.py test_commit_crash.py test_coordinador_crash_boundaries.py test_e2e_crash_matrix.py test_arranque_crash.py` | 238 passed |
| validadores/loader/render | `pytest test_guion_validadores.py test_guion_loader.py test_render_guion.py` | 54 passed |
| auditoría + cobertura | `pytest test_auditoria_rutas_mutacion.py test_w9_tool_coverage.py` | 73 passed |
| FULL | `PYTHONPATH=src pytest -q` | **4026 passed** |

## 3 — DoD R2

| requisito DoD | evidencia | resultado |
|---|---|---|
| la aventura fixture se carga | `test_fixture_carga_valida_renderiza`, `test_guion_loader.py` | PASS |
| se valida | `validar_guion(fixture A) == []`; `test_guion_validadores.py` | PASS |
| se renderiza | `render_guion_md`, `render_escena_jugador_md` (`test_render_guion.py`) | PASS |
| llave/ventana inexistente rechazada | G3/G4 nodeids | PASS |
| anti-spoiler 100 % (4 superficies) | `test_anti_spoiler.py` + `ANTI-SPOILER-MATRIX-W4.md` | PASS |
| render Markdown derivado, regenerable | `test_render_determinista`, round-trip en `test_render_guion.py` | PASS |
| sin Markdown como fuente | `test_no_hay_fallback_markdown`, `test_guion_md_no_es_fuente_conductual` | PASS |
