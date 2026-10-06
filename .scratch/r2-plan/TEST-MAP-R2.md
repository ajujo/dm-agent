# TEST-MAP-R2 — G1–G20 → waves y matriz anti-spoiler (corregido)

> Deriva de `.scratch/r2-recon/TEST-GAPS-R2.md`. Base `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`.
> Corregido tras review Sol (`.scratch/r2-plan/VERIFICACION-SOL-PLAN-R2.md`).
> Ningún gap del DoD queda en «later».

---

## 1. G1–G20 → wave owner

| gap | propiedad | wave | test de cierre |
|---|---|---|---|
| G1 | IDs colgantes | W1 | `test_guion_validadores.py::test_accion_destino_desconocido_falla` |
| G2 | requisitos imposibles | W1 | `test_guion_validadores.py::test_requisito_objeto_inexistente_falla` |
| G3 | ventana inexistente | W1+W5 | `test_guion_validadores.py::test_acceso_destino_inexistente`; `test_escena_estructurada.py::test_ventana_inexistente_falla` |
| G4 | llave inexistente | W1+W5 | `test_guion_validadores.py::test_llave_inexistente_falla`; runtime en W5 |
| G5 | fuga capítulo futuro | W4 | `test_anti_spoiler.py::test_capitulo_futuro_no_entra` |
| G6 | fuga escena futura | W4 | `test_anti_spoiler.py::test_escena_futura_no_entra` |
| G7 | fuga campo oculto | W0+W4 | `test_guion_esquema.py::test_visibilidad`; `test_anti_spoiler.py::test_oculto_excluido` |
| G8 | fuga NPC/tesoro/final | W4 | `test_anti_spoiler.py::test_npc_secreto_tesoro_final_excluidos` |
| G9 | fuga por render | W2+W4 | `test_render_guion.py::test_render_no_futuro` |
| G10 | fuga tool-result | W5 | `test_escena_estructurada.py::test_datos_no_futuro` |
| G11 | migración de fixture (equivalencia estricta) | W3 | `test_fixture_8_escenas.py::test_equivalencia_8_escenas` + `test_no_hechos_nuevos` |
| G12 | loader/render | W1+W2 | `test_guion_loader.py`, `test_render_guion.py` |
| G13 | binding campaña/aventura | W1+W5 | `test_guion_loader.py::test_binding_y_aventura`; `test_escena_estructurada.py::test_aventura_activa` |
| G14 | capítulo en `M` | W6 | `test_migracion_002_v2_a_v3.py`, `test_commit_target.py::test_capitulo`, `test_coherencia_escena_capitulo.py` |
| G15 | timeline | W1 | `test_guion_validadores.py::test_timeline_orden_y_refs` |
| G16 | conexiones | W1 | `test_guion_validadores.py::test_conexion_y_alcance` |
| G17 | auth vs runtime | W0+W5 | `test_guion_esquema.py::test_script_sin_runtime`, `test_escena_estructurada.py` |
| G18 | suite anti-spoiler | W4 | `test_anti_spoiler.py` (matriz completa) |
| G19 | boundary disclosure | W4 | `test_disclosure_boundary.py`, `test_contexto_guion_sin_guion_crudo` |
| G20 | auditoría writers | W0+W1 | `test_auditoria_rutas_mutacion.py` (escritor registrado como permiso) |

---

## 2. Matriz anti-spoiler (DoD 100 %)

**Denominador (LOW-2):** el 100 % es el conjunto enumerado de superficies R2 que pueden
alcanzar al **usuario o al modelo runtime**:
1. contexto LLM (`bloque_guion` → `ContextoDM`);
2. salida de tool orientada a jugador (`escena.transicionar.datos` → `ContextoJugador`);
3. proyección de narración orientada a jugador (`render_escena_jugador_md`);
4. render usado por runtime (ninguno: `guion.md` no es fuente).
**No** es cobertura de código del 100 %.

| # | amenaza | superficie | test |
|---|---|---|---|
| AS-1 | capítulo futuro | 1 | `test_capitulo_futuro_no_entra` |
| AS-2 | escena futura | 1 | `test_escena_futura_no_entra` |
| AS-3 | objeto/oculto | 1,3 | `test_oculto_excluido` |
| AS-4 | salida oculta | 1,3 | `test_salida_oculta_excluida` |
| AS-5 | NPC secreto | 2,3 | `test_npc_secreto_excluido` |
| AS-6 | tesoro/final fuera de alcance | 1 | `test_tesoro_final_excluidos` |
| AS-7 | campos DM-only | 2,3 | `test_campos_dm_no_jugador` |
| AS-8 | renderer | 3 | `test_renderer_sin_futuro` |
| AS-9 | tool-result | 2 | `test_datos_sin_futuro` |
| AS-10 | context pipeline | 1 | `test_bloque_guion_sin_futuro` |
| AS-11 | log/narración (LOW-5) | 2 (proyectada) | `test_narrativa_sin_futuro` |

**Regla:** ningún test se resuelve con mock vacío; cada uno construye un guion señuelo con
marcadores únicos por capítulo/escena y asertan **ausencia byte a byte**; la normalización no
puede ocultar una fuga semántica.

---

## 3. Retirada de tests (M3)

Inventario completo en `.scratch/r2-plan/TEST-RETIREMENT-MAP-R2.md`:

| suite | defs | KEEP | MIGRATE | REPLACE | RETIRE |
|---|---|---|---|---|---|
| `test_escena_transicionar_f5101.py` | 68 | 31 | 23 | 14 | 0 |
| `test_escena_transicionar_f5102.py` | 38 | 7 | 23 | 8 | 0 |
| `test_scene_durable_ownership.py` | 6 | 6 | 0 | 0 | 0 |
| **total** | **112** | **44** | **46** | **22** | **0** |

Defs que usan `ESCENAS` directamente: **20** (corrige «106 atados» y «18»).
Pérdida de propiedad inexplicada: **0** (defs) — la contabilidad de **propiedades/asertos**
(P_before == P_after = 45) vive en `.scratch/r2-plan/PROPERTY-EQUIVALENCE-MAP-R2.md`.

W5 aplica MIGRATE/REPLACE y `retirar_prueba.py` por def. Prohibido borrado fuera del mapa.

---

## 4. Gates de wave

Cada wave corre: `pytest` completo, `ruff check .`, `ruff format --check .`,
`mypy src/dm_agent`, `python scripts/check_linea_base.py` (sin re-anclar),
`python scripts/check_perfil.py`, `make check`. W6 añade la suite R1-05 completa
(conformance, crash, recovery) verde.
