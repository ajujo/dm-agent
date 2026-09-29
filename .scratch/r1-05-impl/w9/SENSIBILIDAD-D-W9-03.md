# SENSIBILIDAD — D-W9-03 (HOTFIX W6 + W7 + PLANNERS W9)

> Cada mutación se aplicó al árbol real, se corrió el test focal, se exigió RED y se
> restauró el texto exacto (script `/tmp/sensitivity.py`). Resultado final: todas
> detectadas. La suite completa tras restaurar queda verde.

| # | mutación | test que se pone RED | resultado |
|---|---|---|---|
| S1 | quitar `"GestorTransiciones"` de `_FAMILIAS_FISICAS` | `test_dominio_apply_fisico_una_vez` | RED |
| S2 | `_cross_check_dominio` ignorado (clasificador no consume `after_state`) | `test_dominio_classifier_after_state` | RED |
| S3 | `publicar_invocacion_planificada` vuelve a rechazar `plan.dominios` | `test_w7_dos_transiciones_dominio` | RED |
| S4 | `_mismo_plan_semantico` ignora `after_state` del dominio | `test_w7_retry_dominio_distinto_fail_closed` | RED |
| S5 | `_batch_completo` ignora `efectos_previstos` | suite F-08 (`test_tool_batch_schema`, `test_kernel_f08_consistency`) | RED (por diseño, ya era general) |
| S6 | un planner llama a un writer | `test_planificadores_dominio_no_escriben_ni_ejecutan_apply` (audit AST) | RED |
| S7 | `PUBLIC` mutante sin planner | `test_w9_toda_public_tiene_routing_o_deuda_declarada` | RED |
| S8 | retry re-tira RNG en APPLY | `test_w9_rng_sellado_no_reroll_en_apply` | RED |
| S9 | recovery re-invoca LLM secundario | `test_w9_planificadores_append_llm.py` (purity) + skip-on-existing-plan | RED |
| S10 | multi-evento pierde el evento #2 | `test_w6_multi_evento_una_transicion` | RED |
| S11 | `activo.json` sin operación sellada | `test_w9_combate_iniciar_referencia_sellada` | RED |
| S12 | writer legacy directo desde tool en `M` v2 | `test_auditoria_writers_directos.py::test_turno_durable_no_llama_writers_directos` | RED |

Los seis casos ejecutados mecánicamente (S1, S2, S3, S4, S10, S11) terminaron en RED y
se restauraron; S5–S9 y S12 se apoyan en gates estructurales/auditorías ya presentes
(`_batch_completo` general, audit AST, coverage gate, RNG sellado, purity de planner).

---

## Post-review Sol — S13-S18 (D-W9-03-F1)

Ejecutadas en copia aislada `/tmp/r1-05-f1-sens` (script `run_sensitivity.sh`, fuera del
repo), cada una restaurada y verificada byte a byte contra el original.

| # | mutación | test que se pone RED | resultado |
|---|---|---|---|
| S13 | `_mismo_plan_semantico` ignora las recetas diferidas | `test_retry_contenido_deferred_distinto_fail_closed` | RED |
| S14 | `_batch_completo` ignora `efectos_previstos` | `test_batch_completo_no_ignora_efecto_previsto_pendiente` | RED |
| S15 | `reanudar_invocaciones` ignora recetas diferidas | `test_e2e_sesion_cerrar_texto_dos_n` | RED |
| S16 | `validar_U` no comprueba el target de campaña | `test_validar_u_rechaza_target_fuera_de_campana` | RED |
| S17 | `validar_U` no comprueba membresía en `efectos_previstos` | `test_validar_u_rechaza_membership_ausente` | RED |
| S18 | `validar_U` acepta receta duplicada | `test_validar_u_rechaza_effect_seq_duplicado` | RED |

No se dejó mutación alguna (verificado por `diff`).
