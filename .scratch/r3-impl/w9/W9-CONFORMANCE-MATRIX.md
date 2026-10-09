# W9-CONFORMANCE-MATRIX — G1–G14 (R3)

- **Base:** `6e19ccdba4da6c7adcee80e54db62c8433e3a707`.
- **Fuente de definiciones:** `TEST-MAP-R3.md` (literal). Estado medido sobre el árbol final.
- **Nota:** G6/G10/G11/G12/G14 son de W9; el resto se apoya en sus tests de wave (evidencia
  revisada). Ninguna fila se da por buena sin test o inspección real.

| Gap | Autoridad (wave) | Test/evidencia real | Estado |
|---|---|---|---|
| **G1** licencia/catálogo | W0+W1+W2 | `tests/test_catalogo_licencia.py` (3), `tests/test_catalogo_esquema.py` (21), `tests/test_catalogo_contenido.py` (15); `compendio/LICENSE`+`ATTRIBUTION.md`; `Catalogo.fuente` | **PASS** |
| **G2** ID inválido | W4/W5/W6 | `tests/test_personaje_creacion.py` (validación), `tests/test_tools_personaje.py::test_crear_rechaza_clase_desconocida_sin_escribir`, `::test_validar_especie_desconocida`, `::test_validar_trasfondo_desconocido` | **PASS** |
| **G3** incompleto | W4/W5 | `tests/test_personaje_creacion.py::test_borrador_incompleto_lista_faltantes`, `tests/test_tools_personaje.py::test_proponer_incompleto_reporta_faltantes` | **PASS** |
| **G4** flujo rápido | W6 | `tests/test_tools_personaje.py::test_crear_quick_persiste_exactamente_una_ficha`, `::test_proponer_quick_fighter_rellena_desde_catalogo` | **PASS** |
| **G5** flujo completo | W6 | `tests/test_tools_personaje.py::test_crear_full_atributos_explicitos` | **PASS** |
| **G6** paridad | **W9** | `tests/test_conformance_r3.py::test_paridad_rapido_completo` | **PASS** |
| **G7** equipo inicial | W4/W6 | `tests/test_personaje_creacion.py::test_construir_ficha_inventario_desde_catalogo`, `::test_construir_ficha_paquete_exacto_mantiene_inventario_y_ca`; `tests/test_tools_personaje.py::test_crear_rechaza_equipo_subconjunto_sin_escribir` | **PASS** |
| **G8** Markdown drift | W8 | `tests/test_personaje_markdown.py` (37); owner model en `ARQUITECTURA §11.4` | **PASS** |
| **G9** asociación + selección | W6+W7 | `tests/test_seleccion_personaje.py::test_seleccion_a_luego_b_reinicio`; `tests/test_conformance_r3.py::test_g9_dos_fichas_seleccion_reinicio`, `::test_g9_seleccion_ajena_falla_sin_mutar_m` | **PASS** |
| **G10** marcial | **W9** | `tests/test_conformance_r3.py::test_caso_marcial_fighter_rogue` | **PASS** |
| **G11** caster identidad | W4+W6+**W9** | `tests/test_personaje_creacion.py::test_construir_ficha_lanzador_es_identidad_sin_conjuros`; `tests/test_conformance_r3.py::test_caso_lanzador_wizard_cleric` | **PASS** |
| **G12** persistencia/reinicio | W6+W7+**W9** | `tests/test_tools_personaje.py::test_crear_id_ocupado_no_sobrescribe`, `::test_crear_retry_interrumpido_converge_a_una_sola_ficha`; `tests/test_conformance_r3.py::test_persistencia_reinicio`, `::test_creacion_retry_no_duplica` | **PASS** |
| **G13** no-bump | W3 | `tests/test_esquemas_f3.py::test_ficha_v1_legacy_sin_ids_valida` | **PASS** |
| **G14** boundary competencias | W3+**W9** | `tests/test_esquemas_f3.py::test_ficha_rechaza_competencias`; `tests/test_conformance_r3.py::test_caso_marcial_fighter_rogue` | **PASS** |

**Resultado:** **14/14 PASS**, 0 gaps.

## R3-A1…A6 (decisiones congeladas) — matriz de propiedad

| Decisión | Contenido congelado | Superficie real | Test | Estado |
|---|---|---|---|---|
| **A1** IDs canónicos | `clase_id`/`especie_id`/`trasfondo_id` autoridad; display derivado; mismatch falla; legacy sin IDs libre; sin *fuzzy* | `esquemas/ficha.py`; `personaje/identidad.py`; writers de `ficha.py` | `test_personaje_identidad.py`, `test_esquemas_f3.py` | **CONFORME** |
| **A2** `Ficha` v1 sin bump | `version_schema == 1`; campos nuevos opcionales | `esquemas/ficha.py` | `test_ficha_v1_legacy_sin_ids_valida` | **CONFORME** |
| **A3** competencias diferidas | `Ficha` **no** declara `competencias` | `esquemas/ficha.py` (`extra="forbid"`) | `test_ficha_rechaza_competencias` | **CONFORME** |
| **A4** selección activa | `personaje.seleccionar` vía COMMIT; `M.personaje_activo_id` única autoridad; recovery idempotente | `estado/commit.py`, `coordinador.py`, `validador_u.py`, `herramientas/personaje.py` | `test_seleccion_personaje.py` (24) | **CONFORME** |
| **A5** caster identidad | `es_lanzador` identidad; sin conjuros/slots | `esquemas/catalogo.py`; `esquemas/ficha.py` | `test_construir_ficha_lanzador_es_identidad_sin_conjuros`, `test_caso_lanzador_wizard_cleric` | **CONFORME** |
| **A6** mecánica de creación | `hp_max=dado+mod(CON)`, `prof=2`, CA SRD mínima; `procedencia` fuente+método | `personaje/creacion.py` | `test_hp_max_es_dado_golpe_mas_mod_constitucion`, `test_bonificador_competencia_es_dos_a_nivel_uno`, tests CA, `test_procedencia_trazable_a_srd_y_corresponde_al_valor` | **CONFORME** |

**Resultado:** **6/6 CONFORME**.
