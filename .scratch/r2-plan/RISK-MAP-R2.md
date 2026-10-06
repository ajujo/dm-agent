# RISK-MAP-R2 — mitigaciones de los 12 riesgos del RECON (corregido)

> Deriva de `.scratch/r2-recon/RECON-R2.md` §20. Clasificación C/M/LOW (riesgo, no finding).
> Corregido tras review Sol (M1/M2/M3). Cada riesgo tiene wave owner y test/guarda.

| id | riesgo | clase | mitigación en el PLAN | wave | evidencia |
|---|---|---|---|---|---|
| R-01 | Schema churn | M | `version_schema` con gate en el modelo + migrador numerado; una versión por R2 | W0/W6 | gate tests + `002_*` |
| R-02 | Doble verdad script↔MD | **C** | H1 FROZEN: JSON canónico, MD derivado, sin reverse; render determinista; guarda `guion.md` no-fuente (LOW-4) | W2/W4 | `test_render_guion::determinismo`; `test_disclosure_boundary` |
| R-13 | Salida legacy no representable → pérdida de propiedad | M | M2/M3-01: `riesgos`/`opciones_sugeridas`/`efectos_de_entrada`/`iluminación None`/`aliases_destino` en el esquema; **proyección de compatibilidad** §4.7; `PROPERTY-EQUIVALENCE-MAP-R2.md` (P_before==P_after) | W0/W3/W5 | `test_efectos_entrada_dict_vacio_y_exacto`; `test_propiedad_sin_perdida`; `test_equivalencia_8_escenas` |
| R-14 | Alias global reemplazado por local (cambio silencioso) | M | Precedencia exacta §4.7.2 (id → alias global context-free → alias local); `escena_actual==""` soportado | W0/W5 | `test_alias_global_sin_escena`; `test_alias_precedencia` |
| R-03 | Confusión script/runtime | **C** | tipos separados `Escena` (script) vs `M.escena_actual`/`M.capitulo_id` (punteros) vs `ContextoGuion` (proyección); sin owner de runtime de escena | W0/W5 | `test_guion_esquema::test_script_sin_runtime` |
| R-04 | Fuga anti-spoiler | **C** | filtro estructural antes del prompt + matriz AS-1…AS-11 + denominador declarado | W4 | `test_anti_spoiler.py` |
| R-05 | Romper recovery R1-05 | **C** | W6 aislada con contrato M1 (invariante, mismo efecto, atomicidad, crash A-D, divergencia fail-closed); no reinterpreta `U`; suite R1-05 verde | W5/W6 | conformance + crash matrix + `test_coherencia_escena_capitulo` |
| R-06 | Canonizar hardcodes legacy | M | R2-A5=A: equivalencia estricta; matriz property-by-property; no se inventan hechos; `unknown ⇒ ok=False` | W3/W5 | `test_fixture_8_escenas::test_equivalencia_8_escenas` + `test_no_hechos_nuevos` |
| R-07 | Migración de IDs | **C** | escenas conservan slugs; resto con prefijo; binding a `Aventura` (LOW-11); sin M real que migrar; 002 fail-closed | W0/W6 | `test_guion_esquema::ids`; `test_migracion_002` |
| R-08 | Context bloat | M | proyección `ContextoDM` mínima; nunca se inyecta el guion completo | W4 | `test_disclosure_boundary::no_inyecta_guion_completo` |
| R-09 | Acoplamiento R2/R3 | M | requisitos abstractos; `ContextoRuntime` de objetos/condiciones, no una `Ficha` en el modelo | W0/W5 | `test_guion_esquema`; sin import de `ficha` en `esquemas/guion.py` |
| R-10 | Conflicto con R5 | M | H1 FROZEN documentado; writer guard como permiso, no prohibición (LOW-8); R5 añadirá su writer | W7 | adjudicación H1-FROZEN + ADR |
| R-11 | Round-trip frágil | M | fuera de R2 por H1; no se promete byte-a-byte | W2 | H1-FROZEN non-goals |
| R-12 | Dependencias | M | sin dependencias nuevas (`pydantic`, `json`, `pyyaml` ya presentes) | todas | `pyproject.toml` sin cambios |

---

## Riesgos de ejecución de wave

| id | riesgo de ejecución | mitigación |
|---|---|---|
| X-01 | W4 (disclosure) esconde una fuga | tests con señuelos reales, ausencia byte a byte; guarda de `GuionAventura` crudo; review gate dedicado |
| X-02 | W5 rompe los 112 tests de escena | mapa test-por-test (KEEP/MIGRATE/REPLACE) + `retirar_prueba.py`; equivalencia primero en W3 |
| X-03 | W6 toca maquinaria frozen R1-05 | wave aislada, contrato M1 completo, migrador idempotente con backup, crash matrix, review Sol |
| X-04 | El fixture canoniza el bug «escena genérica» | `test_no_hechos_nuevos` + REPLACE de las 4 propiedades de unknown |
| X-05 | Discrepancia `ContextoDM`/`ContextoJugador` | una sola función `proyectar` con audiencia; proyección por entidad (LOW-10); tests de ambas |
| X-06 | `capitulo_id` divergente de `escena_actual` | invariante `I-M1` fail-closed (M1.1/M1.5) |
| X-07 | La proyección de compatibilidad se contamina con `ContextoDM`/anti-spoiler | proyecciones separadas (§4.7.1 vs §4.5); `datos["escena"]` no alimenta el prompt |

---

## Criterio de cierre de riesgo

- `R-02/R-03/R-04/R-05/R-07` (C) requieren test de cierre verde y review Sol explícito.
- Los M requieren test o ausencia justificada.
- Ningún riesgo del RECON queda sin owner.
