# TRACEABILITY R1-05 — matriz global (W14)

> Documento NO normativo. Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` y PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`. La matriz A1-A63 ejecutable es
> `tests/test_conformance_r1_05.py` (y PLAN §11.1). Aquí se añade la dimensión writer/recovery/wave.

## 1. Resumen de cobertura

- Criterios NK15 A1-A63: **63/63 COVERED**, 0 PARTIAL, 0 MISSING, 0 OUT-OF-SCOPE-R1-05.
- Cero «assumed covered»: cada fila apunta a nodeids reales verificados por AST en el test de conformidad.
- Waves: 18/19 cerradas y commiteadas; W14 = esta wave (conformidad/documentación, sin commit aún).

## 2. Matriz A1-A63 (kernel NK15)

| ID | requisito (abrev.) | wave | writer / dueño producto | reader / validator | recovery | tests focales | crash | guard | commit(s) | estado |
|---|---|---|---|---|---|---|---|---|---|---|
| **A1** | crear/elegir campaña y arrancar admite NORMAL/TOOL con M v2 válido | W9/W11 | turno_durable + CoordinadorUnidad | admitir_unidad / validar_U | arranque/RECUPERAR_UNIDAD | `test_f3_fresh_bootstrap_then_w9_turn`<br>`test_procesar_rutea_a_turno_durable_cuando_disponible`<br>`test_tool_abre_unidad_y_commitea_sin_avanzar_turno` | W13 e2e/matriz | W12 guards + AST | 5fa9e0d/1ef93b7/8f9c7b8 · 2ce7bda | **COVERED** |
| **A2** | continuación exacta: M == TARGET con fronteras medidas (round-trip por clase) | W5 | commit/TARGET | validar_commit / validar_U | preflight_commit | `test_target_es_estado_partida_completo`<br>`test_commit_event_datos_igual_a_target_campo_a_campo`<br>`test_commit_canonico_de_la_clase` | W13 e2e/matriz | W12 guards + AST | e1889e0 | **COVERED** |
| **A3** | unidad TOOL directa: abre y cierra exactamente una vez | W9/W8b | turno_durable (TOOL directo) | gate EXTERNAL + validar_U | admitir_unidad | `test_tool_abre_unidad_y_commitea_sin_avanzar_turno`<br>`test_begin_externo_unico_por_turno` | W13 e2e/matriz | W12 guards + AST | 5fa9e0d/1ef93b7/8f9c7b8 · ade871e | **COVERED** |
| **A4** | CONTROL_NUEVA crea la sesión objetivo y deja M.sesion_id y frontera medidas | W9/W4 | turno_durable CONTROL_NUEVA | validar_U / fold | arranque/reconciliación CREATE | `test_control_nueva_crea_sesion_objetivo`<br>`test_e2e_control_nueva_durable` | W13 e2e/matriz | W12 guards + AST | 5fa9e0d/1ef93b7/8f9c7b8 · 0be3114 | **COVERED** |
| **A5** | bootstrap sólo con storage nuevo; con historia ⇒ BOOTSTRAP_DELEGADO_A_R1_06 | W11/W2b | clasificacion_storage | es_storage_nuevo_bootstrapeable | bootstrap o DELEGADO_R1_06 | `test_m_ausente_clase_b_delegado`<br>`test_clase_b_no_bootstrapea`<br>`test_storage_nuevo_verdadero` | W13 e2e/matriz | W12 guards + AST | 2ce7bda · 76d4e4f | **COVERED** |
| **A6** | crash alrededor de cada frontera atómica NK14 ⇒ acción determinista | W13/W4-W5 | io.py + coordinador | primitivas durables / validador | RECOVER_EFFECT + preflight | `test_w13_n1_normal_s_pre_effect`<br>`test_w13_r1_second_restart_idempotente`<br>`test_dos_crashes_consecutivos_no_comparten_estado` | W13 e2e/matriz | W12 guards + AST | 032eafe · W4-W5 | **COVERED** |
| **A7** | rechazo cross-campaña: cero escrituras, sin redirección por ruta del llamador | W8b/W3 | binding_campana + validar_U | ContextoValidacion campaña | RECHAZO_IDENTIDAD (0 escrituras) | `test_cross_campana_fail_closed`<br>`test_w13_f3_cross_campaign_no_contamination`<br>`test_campana_distinta_invalid` | W13 e2e/matriz | W12 guards + AST | ade871e · 92db6c2 (+hotfix ff26f06) | **COVERED** |
| **A8** | validación estricta a EOF: cada detector de NK11.4 con su fixture negativa | W2b | validacion_estricta (lectura) | validar_*_estricto | gate 0.b (FAIL CLOSED) | `test_linea_truncada_al_eof`<br>`test_frontera_mayor_bytes_extra_medida`<br>`test_no_entrada_campo_extra` | W13 e2e/matriz | W12 guards + AST | 76d4e4f | **COVERED** |
| **A9** | sin efectos duplicados: ningún APPLIED se re-ejecuta; replay no duplica | W4/W6 | coordinador/producers | RECOVER_EFFECT | recovery exactly-once | `test_recover_applied_no_reejecuta`<br>`test_ningun_punto_duplica_el_commit_event`<br>`test_crash_efecto_antes_recovery_no_duplica` | W13 e2e/matriz | W12 guards + AST | 0be3114 · 1dc551f | **COVERED** |
| **A10** | sin commit parcial: con un efecto no-APPLIED no se escribe M | W5 | commit | gate PREPARE (NK6.4) | preflight_commit | `test_efecto_no_aplicado_no_hay_prepare`<br>`test_c2_a_normal_sin_cierre_no_commitea` | W13 e2e/matriz | W12 guards + AST | e1889e0 | **COVERED** |
| **A11** | residuo R1-05-104 determinista: declarar, no replayar, aborto o RECOVERY_REQUIRED | W4/W3 | coordinador + clasificadores | atribuir_tail / NK5.1 | aborto limpio o RECOVERY_REQUIRED | `test_residuo_not_applied_elegible_con_predicado_completo`<br>`test_residuo_undecidable_no_elegible`<br>`test_recover_residuo_not_applied_aborta_limpio_si_elegible` | W13 e2e/matriz | W12 guards + AST | 0be3114 · 92db6c2 (+hotfix ff26f06) | **COVERED** |
| **A12** | U discriminada: BEGIN omite las tres claves; parcial/null ⇒ INVALID | W1b | TurnoPendiente schema | validar_U a | validar_U | `test_clase_a_omite_las_tres_claves_en_serializacion`<br>`test_clase_b_parcial_es_invalida`<br>`test_claves_de_preparacion_con_null_explicito_es_presencia` | W13 e2e/matriz | W12 guards + AST | 74f9485 | **COVERED** |
| **A13** | round-trip de CLASE-A con nullable legítimos a null valida e iguala | W1b | TurnoPendiente schema | validar_U a | validar_U | `test_round_trip_clase_a_con_nullable_legitimos`<br>`test_u_normal_valida_clase_a` | W13 e2e/matriz | W12 guards + AST | 74f9485 | **COVERED** |
| **A14** | ninguna petición inválida de FASE 0 produce escrituras | W8a/W9 | FASE0 validacion_schema (puro) | validador dialecto | cero escrituras pre-BEGIN | `test_fase0_validos_e_invalidos_cero_escrituras`<br>`test_tool_schema_invalido_rechazado_pre_begin` | W13 e2e/matriz | W12 guards + AST | a4f6f1a · 5fa9e0d/1ef93b7/8f9c7b8 | **COVERED** |
| **A15** | ninguna tool INTERNAL es alcanzable desde /tool ni desde el LLM | W8b | registro gate EXTERNAL | capacidad_de / dispatch_api | n/a (gate) | `test_dispatch_api_externo_rechaza_internal`<br>`test_turno_confirmar_no_expuesta_al_llm`<br>`test_registro_productivo_rechaza_turno_confirmar_externo` | W13 e2e/matriz | W12 guards + AST | ade871e | **COVERED** |
| **A16** | cardinalidad de U ≤ 1 por campaña (O_EXCL / segundo BEGIN rechazado) | W4 | crear_pending_durable_exclusivo | cardinalidad U | RECOVERY_REQUIRED | `test_segundo_begin_externo_rechazado`<br>`test_begin_no_sobrescribe_pending_concurrente` | W13 e2e/matriz | W12 guards + AST | 0be3114 | **COVERED** |
| **A17** | operación contenedora pura construible y válida sin prueba inventada | W4/W1b | productor C (contenedora) | validar_U | sin recovery (pura) | `test_contenedora_pura_no_incrementa_effects_enrolled`<br>`test_operacion_contenedora_pura_es_valida` | W13 e2e/matriz | W12 guards + AST | 0be3114 · 74f9485 | **COVERED** |
| **A18** | subop CREATE_BACKED con forma serializada real, productor normativo y round-trip | W4/W6 | productor CREATE_BACKED | validar_U / binding | replay CREATE | `test_preparar_transicion_create_es_create_backed`<br>`test_suboperacion_con_efecto_real_es_valida` | W13 e2e/matriz | W12 guards + AST | 0be3114 · 1dc551f | **COVERED** |
| **A19** | la frontera objetivo de CONTROL_NUEVA es la del stream objetivo, no la predecesora | W4/W9 | begin_unidad / fold objetivo | frontier_objetivo_esperado | arranque/fold | `test_control_nueva_crea_sesion_objetivo`<br>`test_control_nueva_frontera_antes_de_create_invalid`<br>`test_begin_normal_frontera_objetivo_presente` | W13 e2e/matriz | W12 guards + AST | 0be3114 · 5fa9e0d/1ef93b7/8f9c7b8 | **COVERED** |
| **A20** | PREPARE rechaza un efecto INTENT/NOT_APPLIED/UNDECIDABLE | W5 | commit gate | NK6.4 | preflight_commit | `test_efecto_no_aplicado_no_hay_prepare`<br>`test_c2_b_reconciliation_sin_cierre_no_reconcilia` | W13 e2e/matriz | W12 guards + AST | e1889e0 | **COVERED** |
| **A21** | la reconciliación de una U existente vuelve al ciclo normal | W5 | reconciliacion | matriz J1-J6 | reconciliar_unidad_existente | `test_j1_reconcilia_unidad_que_cerro_su_efecto`<br>`test_j3_idempotente_rechaza_ya_reconciliado` | W13 e2e/matriz | W12 guards + AST | e1889e0 | **COVERED** |
| **A22** | aborto limpio determinista: mismo disco ⇒ una sola acción | W4/W2b | aborto.py | verificar_testigo | NK13 | `test_storage_limpio_con_testigo_identico`<br>`test_storage_no_limpio_misma_longitud_distintos_bytes`<br>`test_clean_abort_stale_no_borra_u_vigente` | W13 e2e/matriz | W12 guards + AST | 0be3114 · 76d4e4f | **COVERED** |
| **A23** | APPEND_BACKED sellado con el renderer del dueño real (S espaciado / N compacto) | W6 | producers S/N (renderer dueño) | clasificadores APPEND | replay exacto | `test_s_bytes_sellados_identicos_al_renderer_del_dueno`<br>`test_n_bytes_sellados_identicos_al_renderer`<br>`test_s_renderer_equivocado_binding_roto_fail_closed` | W13 e2e/matriz | W12 guards + AST | 1dc551f | **COVERED** |
| **A24** | una unidad sin suboperaciones produce un TARGET válido | W5 | TARGET | NK9.5 | preflight_commit | `test_ejes_vivos_escena_predecesora_sin_subops` | W13 e2e/matriz | W12 guards + AST | e1889e0 | **COVERED** |
| **A25** | sin commit parcial por composición incompleta (S.user APPLIED y fase != COMPLETA) | W5 | gate de composición | NK6.4/NK3-ter | preflight_commit | `test_c2_a_normal_sin_cierre_no_commitea`<br>`test_fase_no_completa_no_hay_prepare` | W13 e2e/matriz | W12 guards + AST | e1889e0 | **COVERED** |
| **A26** | frontera objetivo = fold; frontera obsoleta con APPLIED que exige F+n ⇒ INVALID | W3/W4 | fronteras/fold | validar_U c/e-bis | arranque + validar_U | `test_fold_avanza_con_append_aplicado`<br>`test_c13_frontera_obsoleta_invalid`<br>`test_publicacion_aplicada_avanza_frontera_en_la_misma_escritura` | W13 e2e/matriz | W12 guards + AST | 92db6c2 (+hotfix ff26f06) · 0be3114 | **COVERED** |
| **A27** | prueba y replay hablan del mismo target; prueba en A y sobre en B ⇒ INVALID | W3 | validar_U binding prueba↔sobre | NK1.5-ter | cero adjudicación/replay | `test_sobre_target_distinto_de_prueba_invalid`<br>`test_c9_prueba_en_a_sobre_en_b_invalid` | W13 e2e/matriz | W12 guards + AST | 92db6c2 (+hotfix ff26f06) | **COVERED** |
| **A28** | residuo 104 determinista: sin crecimiento NOT_APPLIED; con crecimiento UNDECIDABLE | W3/W4 | clasificadores residuo + aborto | NK5.1 FORMA B | NK13 / RECOVERY_REQUIRED | `test_residuo_sin_crecimiento_no_aplicado`<br>`test_residuo_crecimiento_undecidable`<br>`test_residuo_undecidable_no_elegible` | W13 e2e/matriz | W12 guards + AST | 92db6c2 (+hotfix ff26f06) · 0be3114 | **COVERED** |
| **A29** | validación estricta antes de la recuperación: E con línea corrupta ⇒ fail closed | W11/W2b | validacion_estricta | gate 0.b | RECOVERY_REQUIRED (0 escrituras) | `test_estructura_rota_fail_closed`<br>`test_json_invalido_en_medio` | W13 e2e/matriz | W12 guards + AST | 2ce7bda · 76d4e4f | **COVERED** |
| **A30** | multi-evento: todos ⇒ APPLIED; ausentes ⇒ NOT_APPLIED; subconjunto ⇒ UNDECIDABLE | W3/W6 | clasificadores + producer EVENT | NK1.5-bis | replay del lote exacto | `test_evento_todos_presentes_publica_aplicado`<br>`test_evento_ninguno_presente_replaya_todos`<br>`test_evento_subconjunto_es_undecidable` | W13 e2e/matriz | W12 guards + AST | 92db6c2 (+hotfix ff26f06) · 1dc551f | **COVERED** |
| **A31** | aborto limpio EXACTO: igual longitud/distinto hash no es limpio | W4/W2b | aborto.py + testigo | NK13(4.a)/NK8.5 | NK13 | `test_storage_no_limpio_misma_longitud_distintos_bytes`<br>`test_testigo_misma_longitud_distinto_sha256_roto` | W13 e2e/matriz | W12 guards + AST | 0be3114 · 76d4e4f | **COVERED** |
| **A32** | namespace estable: literal 7db4c14c-46af-5b81-a577-b220010a624c en código | W3 | identidad.py | literal namespace | n/a | `test_namespace_literal_del_kernel`<br>`test_commit_event_id_formula` | W13 e2e/matriz | W12 guards + AST | 92db6c2 (+hotfix ff26f06) | **COVERED** |
| **A33** | binding de campaña: campaña distinta en el sobre/U ⇒ INVALID, cero escrituras | W3/W8b | validar_U + binding | NK1.5-ter regla 5 | RECHAZO_IDENTIDAD | `test_campana_distinta_invalid`<br>`test_s_renderer_equivocado_binding_roto_fail_closed` | W13 e2e/matriz | W12 guards + AST | 92db6c2 (+hotfix ff26f06) · ade871e | **COVERED** |
| **A34** | contexto reconstruido con campos existentes: escena APPLIED aparece en el contexto | W9/W7/W6 | `turno_durable` (NORMAL) + `ConstructorContextoMemoria` + `coordinador` (producer N) | `ConstructorContextoMemoria.construir_bloque_memoria` / NK7.2 regla 2 | `INTENT` no se inyecta; `APPLIED` sí (NK7.2 regla 5) | `test_a34_escena_aplicada_aparece_en_contexto`<br>`test_a34_escena_intent_only_no_aparece_en_contexto`<br>`test_scene_durable_ownership.py::test_escena_transicionar_inscribe_subop_semantica`<br>`test_scene_durable_ownership.py::test_escena_target_solo_avanza_con_applied`<br>`test_scene_durable_ownership.py::test_commit_materializa_m_escena_actual` | W13 e2e/matriz | W12 guards + AST | 5fa9e0d/1ef93b7/8f9c7b8 · 1dc551f · **W14 F-W14-01** · **W9 F-W14-02 (C1 `ccd2e4e`, C2 `49d624b`)** | **COVERED** (observable + durable) |
| **A35** | bitácora proyectada/regenerada determinista y sin alterar clasificaciones | W10 | bitacora_proyeccion | NK8.4bis | regeneración idempotente | `test_regenerar_idempotente_bytes_y_cero_replace`<br>`test_render_determinista_mismo_input_mismos_bytes` | W13 e2e/matriz | W12 guards + AST | 296ce8a | **COVERED** |
| **A36** | progreso durable, no un booleano: fase_ejecucion es el único observable | W1b/W3 | TurnoPendiente + validador | NK1.3-quater/NK12.2 a | deriva de fase | `test_ejecucion_completa_derivada`<br>`test_no_existe_campo_booleano_de_completitud`<br>`test_no_existe_campo_booleano_de_completitud` | W13 e2e/matriz | W12 guards + AST | 74f9485 · 92db6c2 (+hotfix ff26f06) | **COVERED** |
| **A37** | toda unidad incompleta tiene trabajo siguiente derivado de fase_ejecucion | W4/W3 | coordinador (fase) | NK3-ter | NK8.3bis | `test_clase_a_fase_no_terminal_es_valida_y_recuperable`<br>`test_clase_a_produciendo_es_recuperable` | W13 e2e/matriz | W12 guards + AST | 0be3114 · 92db6c2 (+hotfix ff26f06) | **COVERED** |
| **A38** | orden TOTAL de efectos: effect_seq duplicado/hueco/desincronizado ⇒ INVALID | W4/W1b | coordinador effect_seq | NK1.5-bis-2 | validar_U | `test_effect_seq_contiguo_entre_varias_inscripciones`<br>`test_effect_seq_duplicado_se_rechaza`<br>`test_dos_batches_append_only_y_effect_seq_global` | W13 e2e/matriz | W12 guards + AST | 0be3114 · 74f9485 | **COVERED** |
| **A39** | validación estructural ≠ adjudicación: cola exacta/divergente/rota | W2b/W3 | validacion_estricta + atribuir_tail | NK11.4-bis | FAIL CLOSED / UNDECIDABLE | `test_ventana_correcta_mas_extra_inexplicado_undecidable`<br>`test_frontera_mayor_bytes_extra_medida`<br>`test_estructura_rota_fail_closed` | W13 e2e/matriz | W12 guards + AST | 76d4e4f · 92db6c2 (+hotfix ff26f06) | **COVERED** |
| **A40** | binding de campaña por layout REAL de sesiones | W2b/W3 | binding + validar_U | NK1.5-ter layout real | RECHAZO/INVALID | `test_sesion_ligada`<br>`test_artifact_ref_sesion_bajo_campanas_es_invalido`<br>`test_sesion_de_otra_campana_invalid` | W13 e2e/matriz | W12 guards + AST | 76d4e4f · 92db6c2 (+hotfix ff26f06) | **COVERED** |
| **A41** | REPLAYABLE vs residuo es OBJETIVO; residuo mal declarado ⇒ INVALID | W1b/W3 | clasificadores + validador | NK1.6/NK12.2 f.3 | residuo declarado | `test_forma_a_con_modo_replayable_es_valida`<br>`test_forma_b_residuo_append_es_valida`<br>`test_c21_residuo_con_bytes_presentes_rechazado_por_schema` | W13 e2e/matriz | W12 guards + AST | 74f9485 · 92db6c2 (+hotfix ff26f06) | **COVERED** |
| **A42** | TestigoStorage no es exclusivo del bootstrap: TOOL/CONTROL_CIERRE lo capturan | W4 | begin_unidad (testigo) | NK1.3-ter/NK8.5 | aborto limpio | `test_begin_tool_lleva_testigo`<br>`test_begin_control_cierre_lleva_testigo`<br>`test_storage_no_limpio_sin_testigo` | W13 e2e/matriz | W12 guards + AST | 0be3114 | **COVERED** |
| **A43** | bootstrap POR CAMPAÑA: una sesión de otra campaña no bloquea la campaña fresca | W11 | bootstrap + clasificacion_storage | P6′ por campaña | RECUPERAR_BOOTSTRAP_CLASE_A | `test_bootstrap_por_campana_otra_sesion_no_bloquea`<br>`test_bootstrap_por_campaña_con_otra_campaña_presente`<br>`test_w13_b4_bootstrap_otra_campana_existente` | W13 e2e/matriz | W12 guards + AST | 2ce7bda | **COVERED** |
| **A44** | precedencia ÚNICA de arranque: con U pendiente se recupera primero y luego se rechaza | W11 | arranque (precedencia) | NK11.2-bis | recuperar antes de rechazar | `test_pending_u_sana_sin_corrupcion_recupera`<br>`test_r0_03_recovery_bitacora_orden`<br>`test_f3_startup_recovery_required_bloquea_main_loop` | W13 e2e/matriz | W12 guards + AST | 2ce7bda | **COVERED** |
| **A45** | integridad del prefijo confirmado: sustitución de igual longitud ⇒ FAIL CLOSED | W2b/W11 | validacion prefijo | prefix_sha256 | FAIL CLOSED | `test_prefijo_sustituido_fail_closed`<br>`test_prefijo_sustituido_misma_longitud_falla_cerrado` | W13 e2e/matriz | W12 guards + AST | 76d4e4f · 2ce7bda | **COVERED** |
| **A46** | una sola función de atribución de tail; bytes extra inexplicados ⇒ UNDECIDABLE | W3 | atribuir_tail (única) | NK11.4-bis B | UNDECIDABLE (0 escrituras) | `test_determinismo_mismo_disco_mismo_mapa`<br>`test_cola_ajena_no_atribuible_undecidable`<br>`test_unclaimed_tail_no_se_acepta_por_skip_de_historicos` | W13 e2e/matriz | W12 guards + AST | 92db6c2 (+hotfix ff26f06) | **COVERED** |
| **A47** | CREATE lifecycle único: ausente ⇒ NOT_APPLIED; exacto ⇒ APPLIED; otra campaña ⇒ INVALID | W6/W3 | producer CREATE | NK11.4-ter | replay CREATE | `test_create_ausente_no_publica`<br>`test_create_existente_exacto_es_aplicado_sin_rewrite`<br>`test_create_cabecera_de_otra_campana_invalid` | W13 e2e/matriz | W12 guards + AST | 1dc551f · 92db6c2 (+hotfix ff26f06) | **COVERED** |
| **A48** | rotación ejecutable: tras CREATE+crash, frontier_objetivo_esperado da base del CREATE | W3/W4 | frontier_objetivo_esperado | NK7.4 rotación | recovery CREATE | `test_fold_rotacion_create_aplicado_deriva_base_de_la_cabecera`<br>`test_crash_create_recupera_frontier_objetivo` | W13 e2e/matriz | W12 guards + AST | 92db6c2 (+hotfix ff26f06) · 0be3114 | **COVERED** |
| **A49** | unidad incompleta recuperable: CLASE-A con fase legal no terminal es VALID RECOVERABLE | W4/W3 | coordinador + validador | NK8.3bis/NK12.5 | NK8.3bis | `test_clase_a_fase_no_terminal_es_valida_y_recuperable`<br>`test_clase_b_con_fase_no_completa_invalid` | W13 e2e/matriz | W12 guards + AST | 0be3114 · 92db6c2 (+hotfix ff26f06) | **COVERED** |
| **A50** | bootstrap por campaña B con sesión válida de campaña A es legal | W11 | bootstrap | NK11.3/NK12.3 P6′ | RECUPERAR_BOOTSTRAP_CLASE_A | `test_bootstrap_por_campaña_con_otra_campaña_presente`<br>`test_f2_bootstrap_otra_campana_con_sesion_no_bloquea` | W13 e2e/matriz | W12 guards + AST | 2ce7bda | **COVERED** |
| **A51** | Tool calls durables: dominio APPLIED + result pendiente continúa desde el plan, cero rerun | W7 | planificacion (tool_plans) | NK4.7-bis | reanuda desde el plan (0 rerun) | `test_recovery_persiste_tool_result_desde_el_plan`<br>`test_crash_dominio_applied_result_pendiente`<br>`test_recovery_sin_llm_ni_planificador` | W13 e2e/matriz | W12 guards + AST | 91386fb | **COVERED** |
| **A52** | testigo con una sola autoridad: current == inventario_productivo exacto | W2b | testigo.py | NK8.5/NK13 | NK13 | `test_autoridad_unica_de_inventario`<br>`test_testigo_ok_inventario_identico`<br>`test_testigo_misma_longitud_distinto_sha256_roto` | W13 e2e/matriz | W12 guards + AST | 76d4e4f | **COVERED** |
| **A53** | after-state tipado: combinación no interpretable ⇒ INVALID (unión discriminada) | W1b | schemas unión discriminada | NK1.7/1.7-bis | INVALID | `test_expected_after_state_discriminator_desconocido_se_rechaza`<br>`test_expected_after_state_familia_incoherente_se_rechaza`<br>`test_dueno_escritor_familia_invalida_se_rechaza` | W13 e2e/matriz | W12 guards + AST | 74f9485 | **COVERED** |
| **A54** | residuo104 explícito; hoy RESIDUE104_ALLOWED_WRITERS = ∅ | W1b/W3 | clasificadores residuo | RESIDUE104_ALLOWED_WRITERS=∅ | residuo declarado | `test_residue104_allowlist_es_vacia`<br>`test_forma_b_residuo_append_es_valida` | W13 e2e/matriz | W12 guards + AST | 74f9485 · 92db6c2 (+hotfix ff26f06) | **COVERED** |
| **A55** | prefijo de E con ancla durable (ConfirmedEventAnchor) sin autorreferencia | W3/W5 | ancla_commit | verificar_commit_event_confirmado | FAIL CLOSED | `test_ancla_verifica_con_m_y_e_tras_unlink`<br>`test_anti_autorreferencia_hash_excluye_c`<br>`test_prefijo_sustituido_misma_longitud_falla_cerrado` | W13 e2e/matriz | W12 guards + AST | 92db6c2 (+hotfix ff26f06) · e1889e0 | **COVERED** |
| **A56** | TARGET con offsets+hashes coherentes; offset de E = INICIO del commit event | W5/W3 | TARGET + validador | NK9.5/NK9.4 | preflight_commit | `test_target_offset_eventos_es_precommit_y_huella_excluye_c`<br>`test_eventos_offset_es_precommit_con_huella`<br>`test_wrong_event_at_o_es_invalid` | W13 e2e/matriz | W12 guards + AST | e1889e0 · 92db6c2 (+hotfix ff26f06) | **COVERED** |
| **A57** | APPLIED+frontier atómicos en recovery (una escritura) | W4 | publicar_efecto_aplicado | NK7.3/NK6.1 | PUBLICAR_EFECTO_APLICADO atómico | `test_crash_publicar_nunca_deja_aplicado_con_frontera_stale`<br>`test_publicacion_es_una_sola_escritura_atomica`<br>`test_publicacion_aplicada_avanza_frontera_en_la_misma_escritura` | W13 e2e/matriz | W12 guards + AST | 0be3114 | **COVERED** |
| **A58** | atribuir_tail autoridad única: exact A + extra no atribuible ⇒ UNDECIDABLE | W3 | atribuir_tail | NK11.4-bis B | UNDECIDABLE | `test_ventana_correcta_mas_extra_inexplicado_undecidable`<br>`test_determinismo_mismo_disco_mismo_mapa` | W13 e2e/matriz | W12 guards + AST | 92db6c2 (+hotfix ff26f06) | **COVERED** |
| **A59** | NORMAL con 0..N tool calls durables (multi-round F-08): tool_batches append-only | W7/W9 | tool_batches/tool_plans | NK4.7-bis/NK12.2 f-quater | continuación por effect_seq | `test_happy_path_tres_batches`<br>`test_round_trip_dos_batches_append_only`<br>`test_validar_u_acepta_dos_batches` | W13 e2e/matriz | W12 guards + AST | 91386fb · 5fa9e0d/1ef93b7/8f9c7b8 | **COVERED** |
| **A60** | reanudación de la 2.ª tool sin rerun: se persiste S.tool_result desde el plan | W7/W9 | plan de invocación | NK4.7-bis | reanudación sin rerun | `test_recovery_continua_tools_sin_nuevo_llm`<br>`test_batch_durable_permite_reanudar_segunda_tool`<br>`test_w13_t3_tool_two_calls` | W13 e2e/matriz | W12 guards + AST | 91386fb · 5fa9e0d/1ef93b7/8f9c7b8 | **COVERED** |
| **A61** | mutabilidad por efectos reales: modifica=[] con efecto real se clasifica mutante | W7 | mutabilidad por efectos reales | NK4.7-quater | plan real | `test_tool_modifica_vacio_con_efecto_real_es_mutante` | W13 e2e/matriz | W12 guards + AST | 91386fb | **COVERED** |
| **A62** | CREATE usa el header REAL: sin sesion_id con path/id/campaña correctos ⇒ VALID | W6/W3 | producer CREATE | NK11.4-ter header real | replay CREATE | `test_create_cabecera_sin_sesion_id`<br>`test_create_cabecera_de_otra_campana_invalid`<br>`test_cabecera_real_sin_sesion_id_valida` | W13 e2e/matriz | W12 guards + AST | 1dc551f · 92db6c2 (+hotfix ff26f06) | **COVERED** |
| **A63** | TestigoStorage en todo tipo abortable; unidad abortable sin testigo ⇒ INVALID | W1b/W4 | testigo + begin_unidad | NK1.4/NK8.5 | aborto limpio | `test_testigo_acepta_tipos_con_testigo`<br>`test_testigo_ausente_en_tool_invalid`<br>`test_tool_con_testigo_valida` | W13 e2e/matriz | W12 guards + AST | 74f9485 · 0be3114 | **COVERED** |

## 3. Matriz de invariantes NK → wave → evidencia

| invariante | cláusula NK | wave propietaria | módulo | tests | estado |
|---|---|---|---|---|---|
| M v2 + gate de versión | NK1.1/NK1.9 | W1a | esquemas/estado.py | `test_estado_partida_v2.py` | **COVERED** |
| PruebaManifest / SessionFrontier / ConfirmedPrefix / FronterasIniciales | NK1.2/1.3/K1.3-bis | W1a | esquemas/unidad.py | `test_unidad_schemas_fronteras.py` | **COVERED** |
| U TurnoPendiente (A/B), FaseEjecucion, EfectoPersistido, effect_seq, Operacion/Suboperacion | NK1.4-1.9/NK3-ter | W1b | esquemas/unidad.py | `test_turno_pendiente_schema.py · test_efecto_persistido.py · test_operacion_suboperacion.py` | **COVERED** |
| Pruebas Evento/Append/Create, replay_envelope, ExpectedAfterState/DueñoEscritor | NK1.5-bis/1.6/1.7/1.7-bis | W1b | esquemas/unidad.py | `test_efecto_persistido.py · test_unidad_schemas_fronteras.py` | **COVERED** |
| LLMToolBatch / ToolInvocationPlan (+ appends_diferidos v2) | NK4.7-bis/ter/quater | W1b/W7/W9 | esquemas/unidad.py · estado/planificacion.py | `test_tool_batch_schema.py · test_tool_multi_batch.py · test_w9_appends_diferidos.py` | **COVERED** |
| TestigoStorage / inventario | NK8.5 | W1b/W2b | esquemas/unidad.py · estado/testigo.py | `test_testigo_storage_schema.py · test_inventario_testigo.py` | **COVERED** |
| residuo R1-05-104 + allowlist ∅ | NK1.11/1.11-bis | W1b/W3 | esquemas/unidad.py · estado/clasificadores.py | `test_efecto_persistido.py · test_testigo_storage_schema.py` | **COVERED** |
| identidad / namespace | NK1.10 | W3 | nucleo/identidad.py | `test_identidad_r1_05.py` | **COVERED** |
| primitivas durables (tmp/link/replace/fsync_dir/unlink) | NK14 | W2a | estado/io.py | `test_io_durable.py · test_io_durable_crash.py` | **COVERED** |
| validadores estrictos (eventos/sesión/narrativa) | NK11.4 | W2b | estado/validacion_estricta.py | `test_validacion_estricta_*.py` | **COVERED** |
| clasificación de storage / bootstrap P1-P8 | NK12.3 | W2b/W11 | estado/clasificacion_storage.py | `test_clasificacion_storage.py` | **COVERED** |
| validar_U (9 checks) | NK12 | W3 | estado/validador_u.py | `test_validar_u.py · test_validar_u_matriz_ka.py` | **COVERED** |
| clasificadores por clase | NK5/NK5.1 | W3 | estado/clasificadores.py | `test_clasificadores.py` | **COVERED** |
| atribuir_tail (autoridad única) | NK11.4-bis B | W3 | estado/atribucion.py | `test_atribuir_tail.py` | **COVERED** |
| frontier_objetivo_esperado (fold) + snapshot APPLIED | NK7.3/NK7.4 | W3/W4 | estado/fronteras.py | `test_frontier_objetivo_esperado.py` | **COVERED** |
| ancla ConfirmedEventAnchor | NK1.3 r.1-bis | W3/W5 | estado/ancla_commit.py | `test_ancla_commit.py · test_ancla_commit_integration.py` | **COVERED** |
| coordinador BEGIN/productores/publicación atómica | NK4/NK6/NK7.3/NK8.1-8.3 | W4 | estado/coordinador.py | `test_coordinador_*.py` | **COVERED** |
| aborto limpio NK13 | NK13 | W4 | estado/aborto.py | `test_aborto_limpio.py` | **COVERED** |
| PREPARE/COMMIT/preflight/TARGET/idempotencia | NK9/NK6.4/NK7.2 | W5 | estado/commit.py · estado/coordinador.py | `test_commit_*.py` | **COVERED** |
| reconciliación | NK10 | W5 | estado/reconciliacion.py | `test_reconciliacion.py` | **COVERED** |
| turno.confirmar INTERNAL | NK11.8 | W5/W8b | herramientas/turno.py · registro.py | `test_turno_confirmar_no_expuesta.py · test_capacidad_internal.py` | **COVERED** |
| producers S/N/E/CREATE | NK4/NK6.2/NK7.3/NK11.4-ter | W6 | estado/coordinador.py · persistencia/sesion.py · memoria/narrativa.py | `test_producer_*.py` | **COVERED** |
| tool planning PLAN≠APPLY | NK4.7-bis/ter/quater | W7 | estado/planificacion.py · herramientas/planificadores*.py | `test_planificadores_reales.py · test_tool_planning.py` | **COVERED** |
| FASE 0 read-only / validador de schema | NK11.1/NK11.5 | W8a | herramientas/validacion_schema.py | `test_validacion_schema*.py · test_fase0_readonly.py` | **COVERED** |
| capacidad PUBLIC/INTERNAL + gate EXTERNAL + binding | NK11.1/NK11.6/NK11.8/NK11.9 | W8b | herramientas/base.py · registro.py · nucleo/binding_campana.py | `test_capacidad_internal.py · test_binding_campana.py` | **COVERED** |
| main loop NORMAL/TOOL/CONTROL_* | NK8.4/NK3-ter | W9 | nucleo/bucle.py · nucleo/agente.py · nucleo/turno_durable.py | `test_bucle_*.py · test_bucle_producto_e2e.py` | **COVERED** |
| bitácora proyección derivada | NK8.4bis | W10 | memoria/bitacora_proyeccion.py | `test_bitacora_proyeccion.py · test_bitacora_crash.py` | **COVERED** |
| precedencia arranque + bootstrap por campaña | NK11.2/11.2-bis/11.3/NK8.3 | W11 | nucleo/arranque.py · nucleo/bucle.py | `test_arranque_precedencia.py · test_bootstrap.py · test_arranque_producto_e2e.py · test_arranque_crash.py` | **COVERED** |
| guards producto + camino directo | NK4.8/NK11.1 | W12 | nucleo/bucle.py · tests/test_auditoria_* | `test_auditoria_rutas_mutacion.py · test_auditoria_guards_r1_05.py` | **COVERED** |
| migrador 001 v1→v2 (forma) | NK14.1 | W1a | scripts/migraciones/001_*.py | `test_migracion_001_v1_a_v2.py` | **COVERED** |
| crash matrix e2e | NK14 | W13 | scripts/r1_05/crash_harness.py | `test_e2e_crash_matrix.py` | **COVERED** |

## 4. Readiness / recovery antes o junto al writer (sin dependencia futura)

| boundary histórico | writer en wave | reader/validator/recovery ya disponible | veredicto |
|---|---|---|---|
| W3 → W4 | productores de U | validar_U/clasificadores/atribuir_tail/fold (W3) | **PASS** |
| W4 → W5 | commit PREPARE/COMMIT | RECOVER_EFFECT + publicación atómica + aborto (W4) | **PASS** |
| W5 → W6 | producers S/N/E/CREATE | clasificadores (W3) + recover_effect (W4) + commit (W5) | **PASS** |
| W7 → W8a | planes de tool | planificadores puros + recovery de plan (W7) | **PASS** |
| W8a → W8b | FASE 0 read-only | validador de schema (W8a) antes del gate (W8b) | **PASS** |
| W8b → W9 | main loop | FASE 0 y gate INTERNAL ya presentes (W8a/W8b) | **PASS** |
| W9 → W10 | turno productivo | coordinador/producers/recovery (W4-W9) | **PASS** |
| W10 → W11 | hook de bitácora | bitácora ya existe (W10); el startup sólo la invoca | **PASS** |
| W11 → W12 | guards | path funcional ya existe (W9/W8b) | **PASS** |
| W12 → W13 | crash matrix | harness W0b + recovery ya existen | **PASS** |

## 5. Estado por wave (0a-14)

| wave | commit | tests/evidencia | estado |
|---|---|---|---|
| W0a | 5747167 | BASELINE-R1-05-W0a.md; test_r1_05_baseline.py | **CLOSED** |
| W0b | 6baf461 | crash_harness + test_r1_05_harness_selfcheck.py | **CLOSED** |
| W1a | 419121b | test_estado_partida_v2.py · test_unidad_schemas_fronteras.py · test_migracion_001_v1_a_v2.py | **CLOSED** |
| W1b | 74f9485 | test_turno_pendiente_schema.py · test_efecto_persistido.py · test_operacion_suboperacion.py · test_tool_batch_schema.py · test_testigo_storage_schema.py | **CLOSED** |
| W2a | ad77afa | test_io_durable.py · test_io_durable_crash.py | **CLOSED** |
| W2b | 76d4e4f | test_validacion_estricta_*.py · test_inventario_testigo.py · test_clasificacion_storage.py | **CLOSED** |
| W3 | 92db6c2 + ff26f06 | test_validar_u*.py · test_clasificadores.py · test_atribuir_tail.py · test_frontier_objetivo_esperado.py · test_ancla_commit.py | **CLOSED** |
| W4 | 0be3114 | test_coordinador_*.py · test_aborto_limpio.py | **CLOSED** |
| W5 | e1889e0 | test_commit_*.py · test_reconciliacion.py · test_turno_confirmar_no_expuesta.py | **CLOSED** |
| W6 | 1dc551f | test_producer_*.py | **CLOSED** |
| W7 | 91386fb | test_tool_planning.py · test_tool_plan_recovery.py · test_mutabilidad_efectos_reales.py · test_auditoria_writers_directos.py | **CLOSED** |
| W8a | a4f6f1a | test_validacion_schema*.py · test_fase0_readonly.py · test_auditoria_dialecto_schema.py | **CLOSED** |
| W8b | ade871e | test_capacidad_internal.py · test_binding_campana.py | **CLOSED** |
| W9 | 5fa9e0d/1ef93b7/8f9c7b8 | test_bucle_*.py · test_w9_*.py · test_tool_multi_batch.py | **CLOSED** |
| W10 | 296ce8a | test_bitacora_proyeccion.py · test_bitacora_crash.py | **CLOSED** |
| W11 | 2ce7bda | test_arranque_*.py · test_bootstrap*.py | **CLOSED** |
| W12 | 18802a5 | test_auditoria_rutas_mutacion.py · test_auditoria_guards_r1_05.py | **CLOSED** |
| W13 | 032eafe | test_e2e_crash_matrix.py | **CLOSED** |
| W14 | (sin commit) | test_conformance_r1_05.py + ARQUITECTURA + evidencia w14 | **EN CURSO** |


## 6. Findings de conformidad y cierre (F-W14-01 / F-W14-02)

| finding | severidad | estado | authority | corrección | reviews | commits |
|---|---|---|---|---|---|---|
| **F-W14-01** | MODERATE (TRACEABILITY / test gap A34) | **CLOSED** | NK15 A34; NK7.2 reglas 2 y 5; R1-05-K1.10 | cobertura semántica observable de A34 en `test_bucle_normal_unit.py` | `.scratch/r1-05-impl/w14/VERIFICACION-SOL-W14-FINAL-CLOSURE.md` (ROJO, histórico) + `ADJUDICACION-CORRECCION-F-W14-01-A34.md` | W14 (sin commit) |
| **F-W14-02** | MODERATE (KERNEL/IMPLEMENTATION MISMATCH) | **CLOSED** | NK9.5; NK7.2; R1-05-K1.10/R1-05-153; G-23 | identidad durable de `escena.transicionar` + `escena_destino_normalizada`; owner **W9** | `.scratch/r1-05-impl/f-w14-02/VERIFICACION-SOL-F-W14-02-PRODUCT-CLOSURE-POST-REBOOT.md` (0C/0M) | C1 `ccd2e4e` · C2 `49d624b` |

- **A34 = COVERED (observable + durable):** observable `test_a34_escena_aplicada_aparece_en_contexto` /
  `test_a34_escena_intent_only_no_aparece_en_contexto`; durable
  `test_scene_durable_ownership.py::{test_escena_transicionar_inscribe_subop_semantica,
  test_escena_target_solo_avanza_con_applied, test_commit_materializa_m_escena_actual}`.
- **F-W14-02-INTEGRATION-01** (STALE W14 TEST COUPLING, no product bug): ver
  `ADJUDICACION-CIERRE-F-W14-02.md` §F-W14-02-INTEGRATION-01.
- Reproduce la subop durable correcta `escena.transicionar` (F-W14-02) sobre la que F-W14-01/A34
  observa el contexto.
