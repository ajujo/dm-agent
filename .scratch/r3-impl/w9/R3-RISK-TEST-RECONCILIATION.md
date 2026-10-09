# R3-RISK-TEST-RECONCILIATION — RISK-MAP y TEST-MAP finales

- **Base:** `6e19ccdba4da6c7adcee80e54db62c8433e3a707`.
- **Modo:** reconciliación de solo lectura; el mapa congelado no se edita (W9 produce este
  documento aparte, como pide el plan).

## RISK-MAP-R3

| # | Riesgo | Clasificación final | Evidencia |
|---|---|---|---|
| R1 | Doble fuente de verdad (JSON vs MD) | **CLOSED** | `Ficha` canónica; `.md` derivado (W8); validación ID↔display compartida (W3/W4) |
| R2 | Leakage R4 (HP/CA/hechizos/competencias) | **CLOSED** | `Ficha` sin `competencias`/conjuros; CA SRD mínima; caster identidad (W3/W4/W9) |
| R3 | Licencia de catálogo | **CLOSED** | `compendio/LICENSE` + `ATTRIBUTION.md` + `Catalogo.fuente`; `test_catalogo_licencia` |
| R4 | Fórmulas hardcodeadas | **CLOSED** | `procedencia` fuente+método; `test_procedencia_trazable_a_srd_y_corresponde_al_valor` |
| R5 | Cardinalidad ambigua | **CLOSED** | N fichas, ≤1 activa; `test_seleccion_personaje` |
| R6 | Markdown drift | **CLOSED** | renderer único + detección + regeneración idempotente (W8) |
| R7 | Creación no idempotente | **CLOSED** | `personaje_id` determinista + colisión tipada; sin sufijo aleatorio |
| R8 | Persistencia parcial | **CLOSED** | borrador no publicado; solo confirmación llama a `MutadorFicha` |
| R9 | Crash durante creación/selección | **CLOSED** | R0-03 pending/huella/dedupe + COMMIT R1-05; `test_creacion_retry_no_duplica` |
| R10 | Binding personaje/sesión | **CLOSED** | `binding_campana`; `personaje_activo_id` en COMMIT |
| R11 | IDs de catálogo inestables | **CLOSED** | IDs ASCII H2 + validador de catálogo + conjunto exacto |
| R12 | `competencias` inerte (B-1) | **DEFERRED BY DESIGN** | Owner R4-01; R3 la rechaza (`test_ficha_rechaza_competencias`) |
| N1 | Extensión R1-05 (selección) | **CLOSED** | W7 aceptada por Sol; contrato acotado; sin writer nuevo |
| N2 | Cargar catálogo cambia writers de ficha | **CLOSED** | validación solo con `*_id`; legacy sin ID intacto |
| N3 | Colisión de `personaje_id` | **CLOSED** | colisión tipada que exige id explícito |
| O-1 | Métodos de atributos | **DEFERRED BY DESIGN** | R3 = seis valores validados + `sugerencia_atributos`; sin point-buy |
| O-2 | Aceptación extensión W7 | **CLOSED** | Sol aprobó W7 (R3-A4 = A) |

**0 riesgos ocultos Critical/Moderate.**

## TEST-MAP-R3

| Gap | Test previsto (plan) | Test real | Estado |
|---|---|---|---|
| G1 | `test_catalogo_licencia.py`, `_esquema`, `_contenido` | presentes (3/21/15) | CUBIERTO |
| G2 | `test_personaje_creacion.py`, `test_tools_personaje.py` | presentes | CUBIERTO |
| G3 | `test_borrador_incompleto_lista_faltantes` | presente | CUBIERTO |
| G4 | `test_flujo_rapido_propone_confirma_persiste` | `test_crear_quick_persiste_exactamente_una_ficha` + `test_paridad_rapido_completo` | CUBIERTO |
| G5 | `test_flujo_completo_edita_elecciones` | `test_crear_full_atributos_explicitos` + `test_paridad_rapido_completo` | CUBIERTO |
| G6 | `test_conformance_r3.py::test_paridad_rapido_completo` | presente | CUBIERTO |
| G7 | `test_equipo_inicial_persiste` | `test_construir_ficha_inventario_desde_catalogo`, `test_construir_ficha_paquete_exacto...` | CUBIERTO |
| G8 | `test_personaje_markdown.py` | presente (37) | CUBIERTO |
| G9 | `test_seleccion_personaje.py` + conformance | presentes | CUBIERTO |
| G10 | `test_conformance_r3.py::test_caso_marcial_fighter_rogue` | presente | CUBIERTO |
| G11 | `test_personaje_creacion.py` + `test_caso_lanzador_wizard_cleric` | presentes | CUBIERTO |
| G12 | `test_tools_personaje.py` + `test_seleccion_personaje.py` + conformance | presentes | CUBIERTO |
| G13 | `test_esquemas_f3.py::test_ficha_v1_legacy_sin_ids_valida` | presente | CUBIERTO |
| G14 | `test_esquemas_f3.py::test_ficha_rechaza_competencias` | presente | CUBIERTO |

**Gaps inesperados: 0.** El nombre previsto `test_flujo_rapido_propone_confirma_persiste`
se materializó como `test_crear_quick_persiste_exactamente_una_ficha` (misma cobertura;
sin editar el mapa congelado).
