# PROPERTY-EQUIVALENCE-W3 — ejecución del mapa de propiedades (R2 W3)

> **PLAN/evidence artifact.** Base `c6ac7256d35b7148ff49f128ce0331489703cd1e`.
> Ejecuta como checklist `PROPERTY-EQUIVALENCE-MAP-R2.md` (P-01…P-45) contra el oráculo vivo.
> `old` = `ESCENAS` + `normalizar_destino` + `_seleccionar_opciones_escena`; `new` = fixture A
> + `proyectar_escena_compatibilidad` + `resolver_destino` (soporte `tests/_guion_compat_w3.py`).

---

## Contabilidad

| métrica | valor |
|---|---|
| P_before | 45 |
| P_after | 45 |
| PRESERVED (same force) | 44 |
| CHANGED BY AUTHORITY | 1 (P-18) |
| RETIRED | 0 |
| UNEXPLAINED LOSS | 0 |

## Checklist P-01…P-45

| id | old | new | test (W3) | resultado |
|---|---|---|---|---|
| P-01 | 8 ids de `ESCENAS` | `capitulos[*].escenas` | `test_fixture_8_escenas_exactas` | SAME FORCE |
| P-02 | `nombre` | `Escena.titulo` | `test_equivalencia_8_escenas` | SAME FORCE |
| P-03 | `descripcion` | `Escena.descripcion` | `test_equivalencia_8_escenas` | SAME FORCE |
| P-04 | `opciones` | `opciones_sugeridas` | `test_equivalencia_8_escenas` | SAME FORCE |
| P-05 | `riesgos` | `riesgos` | `test_equivalencia_8_escenas` | SAME FORCE |
| P-06 | `condiciones_de_acceso` (clave+lista) | `Acceso.cerradura.requisito` | `test_condiciones_y_efectos_exactos` | SAME FORCE |
| P-07 | `efectos_de_entrada` (clave+dict) | `a_dict()` | `test_equivalencia_8_escenas` | SAME FORCE |
| P-08 | 3 escenas nuevas | 8 escenas | `test_fixture_8_escenas_exactas` | SAME FORCE |
| P-09 | destino conocido → id | `resolver_destino` | `test_equivalencia_8_escenas` | SAME FORCE |
| P-10 | `datos.escena.opciones` len≥2 | `proyección.opciones` | `test_proyeccion_compatibilidad_equivalente` | SAME FORCE |
| P-11 | `estado == "activa"` | `proyección.estado` | `test_proyeccion_compatibilidad_equivalente` | SAME FORCE |
| P-12 | `ruta`/`origen`/`enfoque`/`cambia_escena` | tool (KEEP) | — | SAME FORCE (KEEP) |
| P-13 | `ganchos = opciones[:3]` | `proyección.opciones[:3]` | `test_ganchos_son_opciones_cabeza` | SAME FORCE |
| P-14 | no cambia HP | tool (KEEP) | — | SAME FORCE (KEEP) |
| P-15 | no consume inventario | tool (KEEP) | — | SAME FORCE (KEEP) |
| P-16 | no inicia combate | tool (KEEP) | — | SAME FORCE (KEEP) |
| P-17 | no aplica daño/texto | tool+prosa (KEEP) | — | SAME FORCE (KEEP) |
| P-18 | unknown → ok=True + escena genérica + passthrough | `resolver_destino` → `None` | `test_p18_unknown_destino_cambio_por_autoridad` | **CHANGED BY AUTHORITY** |
| P-19 | `ALIAS_DESTINO` global | `aliases_destino` | `test_aliases_globales_exactos` | SAME FORCE |
| P-20 | `normalizar_destino` id/alias | `resolver_destino` | `test_normalizacion_id_exacto_y_passthrough` | SAME FORCE |
| P-21 | narrativa append | tool (KEEP) | — | SAME FORCE (KEEP) |
| P-22 | tipo `transicion_escena` | tool (KEEP) | — | SAME FORCE (KEEP) |
| P-23 | `tags[1] == destino` | tool (KEEP) | — | SAME FORCE (KEEP) |
| P-24 | `camara_sellada` bloquea/permite llave | `Cerradura.requisito` objeto | `test_condiciones_y_efectos_exactos` | SAME FORCE |
| P-25 | `biblioteca_derruida` bloquea/permite `atado` | `Requisito(CONDICION,"atado")` | `test_condiciones_y_efectos_exactos` | SAME FORCE |
| P-26 | `pozo_seco` sin condiciones | sin cerradura | `test_equivalencia_8_escenas` | SAME FORCE |
| P-27 | efectos exactos camara/pozo/biblioteca | `a_dict()` | `test_equivalencia_8_escenas` | SAME FORCE |
| P-28 | `cambia_hp is False` | `a_dict()` | `test_equivalencia_8_escenas` | SAME FORCE |
| P-29 | 5 escenas efectos `{}` | `a_dict()=={}` | `test_equivalencia_8_escenas` | SAME FORCE |
| P-30 | narrativa efectos | tool (KEEP) | — | SAME FORCE (KEEP) |
| P-31 | validación entrada | tool (KEEP) | — | SAME FORCE (KEEP) |
| P-32 | contrato de tool | tool (KEEP) | — | SAME FORCE (KEEP) |
| P-33 | prompt sección/tool | prompt (KEEP) | — | SAME FORCE (KEEP) |
| P-34 | prompt distinciones | prompt (KEEP) | — | SAME FORCE (KEEP) |
| P-35 | prompt no combate/opciones | prompt (KEEP) | — | SAME FORCE (KEEP) |
| P-36 | prompt condiciones/efectos | prompt (KEEP) | — | SAME FORCE (KEEP) |
| P-37 | prompt ejemplos | prompt (KEEP) | — | SAME FORCE (KEEP) |
| P-38 | selección expone transición | selección (KEEP) | — | SAME FORCE (KEEP) |
| P-39 | selección no sobre-expone | selección (KEEP) | — | SAME FORCE (KEEP) |
| P-40 | selección exploración | selección (KEEP) | — | SAME FORCE (KEEP) |
| P-41 | subop `APPEND_BACKED` | R1-05 (KEEP) | — | SAME FORCE (KEEP) |
| P-42 | APPLIED identidad/destino | R1-05 (KEEP) | — | SAME FORCE (KEEP) |
| P-43 | `escena_target` APPLIED/effect_seq | R1-05 (KEEP) | — | SAME FORCE (KEEP) |
| P-44 | COMMIT `M.escena_actual` | R1-05 (KEEP) | — | SAME FORCE (KEEP) |
| P-45 | crash recovery `M.escena` | R1-05 (KEEP) | — | SAME FORCE (KEEP) |

## Notas

- Las propiedades W3-testeables (datos de escena, proyección, alias, MD5, condiciones,
  efectos, P-18) se aseveran contra el oráculo vivo en `test_propiedad_equivalencia_r2.py`.
- Las propiedades de tool/prompt/selección/durable son **KEEP** (runtime legacy sin cambios en
  W3); no se reescriben ni se retiran. Su cobertura sigue en las suites existentes.
- `test_propiedad_sin_perdida` comprueba `P_before == P_after == 44 + 1` y que la única fila
  con `same force = NO` del mapa es P-18.
- TEST-RETIREMENT-MAP: KEEP 44 / MIGRATE 46 / REPLACE 22 / RETIRE 0 (W5 aplica MIGRATE/REPLACE).
