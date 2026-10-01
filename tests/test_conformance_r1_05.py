"""Conformidad NK15 (A1-A63) — matriz criterio → test de la suite R1-05.

Wave W14 del PLAN aprobado (`doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`):
«Mapear cada criterio de aceptación A1-A63 del kernel a un test concreto […]
con un test que aserta que **todos** los criterios tienen cobertura».

Este módulo es **sólo la matriz de conformidad**: no ejecuta de nuevo los tests referenciados
(la suite completa ya los ejecuta). Su carga útil es doble:

1. ``test_matriz_cubre_exactamente_a1_a63`` — el conjunto de criterios es exactamente NK15.
2. ``test_cada_criterio_apunta_a_un_test_existente`` — cada nodeid referenciado existe de verdad
   en el árbol (fichero + función), de modo que renombrar o borrar un test rompe la conformidad
   en vez de dejar una referencia muerta.

Cuando un criterio se cubre por **equivalencia semántica** (no literal), la justificación se
documenta en ``.scratch/r1-05-impl/w14/TRACEABILITY-R1-05.md``.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Criterio:
    """Un criterio de NK15 y los nodeids de la suite que lo cubren."""

    descripcion: str
    tests: tuple[str, ...]


# Matriz NK15 A1-A63 -> nodeid(s). Nodeids en formato ``ruta::funcion`` (sin parámetros).
CONFORMIDAD: dict[str, Criterio] = {
    "A1": Criterio(
        "crear/elegir campaña y arrancar admite NORMAL/TOOL con M v2 válido",
        (
            "tests/test_arranque_producto_e2e.py::test_f3_fresh_bootstrap_then_w9_turn",
            "tests/test_bucle_normal_unit.py::test_procesar_rutea_a_turno_durable_cuando_disponible",
            "tests/test_bucle_tool_unit.py::test_tool_abre_unidad_y_commitea_sin_avanzar_turno",
        ),
    ),
    "A2": Criterio(
        "continuación exacta: M == TARGET con fronteras medidas (round-trip por clase)",
        (
            "tests/test_commit_target.py::test_target_es_estado_partida_completo",
            "tests/test_commit_target.py::test_commit_event_datos_igual_a_target_campo_a_campo",
            "tests/test_reconciliacion.py::test_commit_canonico_de_la_clase",
        ),
    ),
    "A3": Criterio(
        "unidad TOOL directa: abre y cierra exactamente una vez",
        (
            "tests/test_bucle_tool_unit.py::test_tool_abre_unidad_y_commitea_sin_avanzar_turno",
            "tests/test_bucle_normal_unit.py::test_begin_externo_unico_por_turno",
        ),
    ),
    "A4": Criterio(
        "CONTROL_NUEVA crea la sesión objetivo y deja M.sesion_id y frontera medidas",
        (
            "tests/test_bucle_control_nueva.py::test_control_nueva_crea_sesion_objetivo",
            "tests/test_bucle_producto_e2e.py::test_e2e_control_nueva_durable",
        ),
    ),
    "A5": Criterio(
        "bootstrap sólo con storage nuevo; con historia ⇒ BOOTSTRAP_DELEGADO_A_R1_06",
        (
            "tests/test_arranque_precedencia.py::test_m_ausente_clase_b_delegado",
            "tests/test_bootstrap.py::test_clase_b_no_bootstrapea",
            "tests/test_clasificacion_storage.py::test_storage_nuevo_verdadero",
        ),
    ),
    "A6": Criterio(
        "crash alrededor de cada frontera atómica NK14 ⇒ acción determinista",
        (
            "tests/test_e2e_crash_matrix.py::test_w13_n1_normal_s_pre_effect",
            "tests/test_e2e_crash_matrix.py::test_w13_r1_second_restart_idempotente",
            "tests/test_io_durable_crash.py::test_dos_crashes_consecutivos_no_comparten_estado",
        ),
    ),
    "A7": Criterio(
        "rechazo cross-campaña: cero escrituras, sin redirección por ruta del llamador",
        (
            "tests/test_binding_campana.py::test_cross_campana_fail_closed",
            "tests/test_e2e_crash_matrix.py::test_w13_f3_cross_campaign_no_contamination",
            "tests/test_validar_u.py::test_campana_distinta_invalid",
        ),
    ),
    "A8": Criterio(
        "validación estricta a EOF: cada detector de NK11.4 con su fixture negativa",
        (
            "tests/test_validacion_estricta_eventos.py::test_linea_truncada_al_eof",
            "tests/test_validacion_estricta_sesion.py::test_frontera_mayor_bytes_extra_medida",
            "tests/test_validacion_estricta_narrativa.py::test_no_entrada_campo_extra",
        ),
    ),
    "A9": Criterio(
        "sin efectos duplicados: ningún APPLIED se re-ejecuta; replay no duplica",
        (
            "tests/test_coordinador_recover_effect.py::test_recover_applied_no_reejecuta",
            "tests/test_commit_crash.py::test_ningun_punto_duplica_el_commit_event",
            "tests/test_producer_crash.py::test_crash_efecto_antes_recovery_no_duplica",
        ),
    ),
    "A10": Criterio(
        "sin commit parcial: con un efecto no-APPLIED no se escribe M",
        (
            "tests/test_commit_prepare.py::test_efecto_no_aplicado_no_hay_prepare",
            "tests/test_commit_gates.py::test_c2_a_normal_sin_cierre_no_commitea",
        ),
    ),
    "A11": Criterio(
        "residuo R1-05-104 determinista: declarar, no replayar, aborto o RECOVERY_REQUIRED",
        (
            "tests/test_aborto_limpio.py::test_residuo_not_applied_elegible_con_predicado_completo",
            "tests/test_aborto_limpio.py::test_residuo_undecidable_no_elegible",
            "tests/test_coordinador_recover_effect.py::test_recover_residuo_not_applied_aborta_limpio_si_elegible",
        ),
    ),
    "A12": Criterio(
        "U discriminada: BEGIN omite las tres claves; parcial/null ⇒ INVALID",
        (
            "tests/test_turno_pendiente_schema.py::test_clase_a_omite_las_tres_claves_en_serializacion",
            "tests/test_turno_pendiente_schema.py::test_clase_b_parcial_es_invalida",
            "tests/test_turno_pendiente_schema.py::test_claves_de_preparacion_con_null_explicito_es_presencia",
        ),
    ),
    "A13": Criterio(
        "round-trip de CLASE-A con nullable legítimos a null valida e iguala",
        (
            "tests/test_turno_pendiente_schema.py::test_round_trip_clase_a_con_nullable_legitimos",
            "tests/test_validar_u.py::test_u_normal_valida_clase_a",
        ),
    ),
    "A14": Criterio(
        "ninguna petición inválida de FASE 0 produce escrituras",
        (
            "tests/test_fase0_readonly.py::test_fase0_validos_e_invalidos_cero_escrituras",
            "tests/test_bucle_tool_unit.py::test_tool_schema_invalido_rechazado_pre_begin",
        ),
    ),
    "A15": Criterio(
        "ninguna tool INTERNAL es alcanzable desde /tool ni desde el LLM",
        (
            "tests/test_capacidad_internal.py::test_dispatch_api_externo_rechaza_internal",
            "tests/test_bucle_turno_confirmar_interno.py::test_turno_confirmar_no_expuesta_al_llm",
            "tests/test_turno_confirmar_no_expuesta.py::test_registro_productivo_rechaza_turno_confirmar_externo",
        ),
    ),
    "A16": Criterio(
        "cardinalidad de U ≤ 1 por campaña (O_EXCL / segundo BEGIN rechazado)",
        (
            "tests/test_coordinador_begin.py::test_segundo_begin_externo_rechazado",
            "tests/test_coordinador_begin.py::test_begin_no_sobrescribe_pending_concurrente",
        ),
    ),
    "A17": Criterio(
        "operación contenedora pura construible y válida sin prueba inventada",
        (
            "tests/test_coordinador_producers.py::test_contenedora_pura_no_incrementa_effects_enrolled",
            "tests/test_operacion_suboperacion.py::test_operacion_contenedora_pura_es_valida",
        ),
    ),
    "A18": Criterio(
        "subop CREATE_BACKED con forma serializada real, productor normativo y round-trip",
        (
            "tests/test_coordinador_producers.py::test_preparar_transicion_create_es_create_backed",
            "tests/test_operacion_suboperacion.py::test_suboperacion_con_efecto_real_es_valida",
        ),
    ),
    "A19": Criterio(
        "la frontera objetivo de CONTROL_NUEVA es la del stream objetivo, no la predecesora",
        (
            "tests/test_bucle_control_nueva.py::test_control_nueva_crea_sesion_objetivo",
            "tests/test_validar_u.py::test_control_nueva_frontera_antes_de_create_invalid",
            "tests/test_coordinador_begin.py::test_begin_normal_frontera_objetivo_presente",
        ),
    ),
    "A20": Criterio(
        "PREPARE rechaza un efecto INTENT/NOT_APPLIED/UNDECIDABLE",
        (
            "tests/test_commit_prepare.py::test_efecto_no_aplicado_no_hay_prepare",
            "tests/test_commit_gates.py::test_c2_b_reconciliation_sin_cierre_no_reconcilia",
        ),
    ),
    "A21": Criterio(
        "la reconciliación de una U existente vuelve al ciclo normal",
        (
            "tests/test_reconciliacion.py::test_j1_reconcilia_unidad_que_cerro_su_efecto",
            "tests/test_reconciliacion.py::test_j3_idempotente_rechaza_ya_reconciliado",
        ),
    ),
    "A22": Criterio(
        "aborto limpio determinista: mismo disco ⇒ una sola acción",
        (
            "tests/test_aborto_limpio.py::test_storage_limpio_con_testigo_identico",
            "tests/test_aborto_limpio.py::test_storage_no_limpio_misma_longitud_distintos_bytes",
            "tests/test_coordinador_stale_binding.py::test_clean_abort_stale_no_borra_u_vigente",
        ),
    ),
    "A23": Criterio(
        "APPEND_BACKED sellado con el renderer del dueño real (S espaciado / N compacto)",
        (
            "tests/test_producer_sesion.py::test_s_bytes_sellados_identicos_al_renderer_del_dueno",
            "tests/test_producer_narrativa.py::test_n_bytes_sellados_identicos_al_renderer",
            "tests/test_producer_sesion.py::test_s_renderer_equivocado_binding_roto_fail_closed",
        ),
    ),
    "A24": Criterio(
        "una unidad sin suboperaciones produce un TARGET válido",
        ("tests/test_commit_target.py::test_ejes_vivos_escena_predecesora_sin_subops",),
    ),
    "A25": Criterio(
        "sin commit parcial por composición incompleta (S.user APPLIED y fase != COMPLETA)",
        (
            "tests/test_commit_gates.py::test_c2_a_normal_sin_cierre_no_commitea",
            "tests/test_commit_prepare.py::test_fase_no_completa_no_hay_prepare",
        ),
    ),
    "A26": Criterio(
        "frontera objetivo = fold; frontera obsoleta con APPLIED que exige F+n ⇒ INVALID",
        (
            "tests/test_frontier_objetivo_esperado.py::test_fold_avanza_con_append_aplicado",
            "tests/test_validar_u_matriz_ka.py::test_c13_frontera_obsoleta_invalid",
            "tests/test_coordinador_publicar_aplicado.py::test_publicacion_aplicada_avanza_frontera_en_la_misma_escritura",
        ),
    ),
    "A27": Criterio(
        "prueba y replay hablan del mismo target; prueba en A y sobre en B ⇒ INVALID",
        (
            "tests/test_validar_u.py::test_sobre_target_distinto_de_prueba_invalid",
            "tests/test_validar_u_matriz_ka.py::test_c9_prueba_en_a_sobre_en_b_invalid",
        ),
    ),
    "A28": Criterio(
        "residuo 104 determinista: sin crecimiento NOT_APPLIED; con crecimiento UNDECIDABLE",
        (
            "tests/test_clasificadores.py::test_residuo_sin_crecimiento_no_aplicado",
            "tests/test_clasificadores.py::test_residuo_crecimiento_undecidable",
            "tests/test_aborto_limpio.py::test_residuo_undecidable_no_elegible",
        ),
    ),
    "A29": Criterio(
        "validación estricta antes de la recuperación: E con línea corrupta ⇒ fail closed",
        (
            "tests/test_arranque_precedencia.py::test_estructura_rota_fail_closed",
            "tests/test_validacion_estricta_eventos.py::test_json_invalido_en_medio",
        ),
    ),
    "A30": Criterio(
        "multi-evento: todos ⇒ APPLIED; ausentes ⇒ NOT_APPLIED; subconjunto ⇒ UNDECIDABLE",
        (
            "tests/test_producer_evento.py::test_evento_todos_presentes_publica_aplicado",
            "tests/test_producer_evento.py::test_evento_ninguno_presente_replaya_todos",
            "tests/test_producer_evento.py::test_evento_subconjunto_es_undecidable",
        ),
    ),
    "A31": Criterio(
        "aborto limpio EXACTO: igual longitud/distinto hash no es limpio",
        (
            "tests/test_aborto_limpio.py::test_storage_no_limpio_misma_longitud_distintos_bytes",
            "tests/test_inventario_testigo.py::test_testigo_misma_longitud_distinto_sha256_roto",
        ),
    ),
    "A32": Criterio(
        "namespace estable: literal 7db4c14c-46af-5b81-a577-b220010a624c en código",
        (
            "tests/test_identidad_r1_05.py::test_namespace_literal_del_kernel",
            "tests/test_identidad_r1_05.py::test_commit_event_id_formula",
        ),
    ),
    "A33": Criterio(
        "binding de campaña: campaña distinta en el sobre/U ⇒ INVALID, cero escrituras",
        (
            "tests/test_validar_u.py::test_campana_distinta_invalid",
            "tests/test_producer_sesion.py::test_s_renderer_equivocado_binding_roto_fail_closed",
        ),
    ),
    "A34": Criterio(
        "contexto reconstruido con campos existentes: escena APPLIED aparece en el contexto",
        (
            "tests/test_bucle_normal_unit.py::test_a34_escena_aplicada_aparece_en_contexto",
            "tests/test_bucle_normal_unit.py::test_a34_escena_intent_only_no_aparece_en_contexto",
            "tests/test_scene_durable_ownership.py::test_escena_transicionar_inscribe_subop_semantica",
            "tests/test_scene_durable_ownership.py::test_escena_target_solo_avanza_con_applied",
            "tests/test_scene_durable_ownership.py::test_commit_materializa_m_escena_actual",
        ),
    ),
    "A35": Criterio(
        "bitácora proyectada/regenerada determinista y sin alterar clasificaciones",
        (
            "tests/test_bitacora_proyeccion.py::test_regenerar_idempotente_bytes_y_cero_replace",
            "tests/test_bitacora_proyeccion.py::test_render_determinista_mismo_input_mismos_bytes",
        ),
    ),
    "A36": Criterio(
        "progreso durable, no un booleano: fase_ejecucion es el único observable",
        (
            "tests/test_validar_u.py::test_ejecucion_completa_derivada",
            "tests/test_turno_pendiente_schema.py::test_no_existe_campo_booleano_de_completitud",
            "tests/test_validar_u.py::test_no_existe_campo_booleano_de_completitud",
        ),
    ),
    "A37": Criterio(
        "toda unidad incompleta tiene trabajo siguiente derivado de fase_ejecucion",
        (
            "tests/test_coordinador_incompleta.py::test_clase_a_fase_no_terminal_es_valida_y_recuperable",
            "tests/test_coordinador_incompleta.py::test_clase_a_produciendo_es_recuperable",
        ),
    ),
    "A38": Criterio(
        "orden TOTAL de efectos: effect_seq duplicado/hueco/desincronizado ⇒ INVALID",
        (
            "tests/test_coordinador_producers.py::test_effect_seq_contiguo_entre_varias_inscripciones",
            "tests/test_turno_pendiente_schema.py::test_effect_seq_duplicado_se_rechaza",
            "tests/test_tool_multi_batch.py::test_dos_batches_append_only_y_effect_seq_global",
        ),
    ),
    "A39": Criterio(
        "validación estructural ≠ adjudicación: cola exacta/divergente/rota",
        (
            "tests/test_atribuir_tail.py::test_ventana_correcta_mas_extra_inexplicado_undecidable",
            "tests/test_validacion_estricta_sesion.py::test_frontera_mayor_bytes_extra_medida",
            "tests/test_arranque_precedencia.py::test_estructura_rota_fail_closed",
        ),
    ),
    "A40": Criterio(
        "binding de campaña por layout REAL de sesiones",
        (
            "tests/test_binding_campana.py::test_sesion_ligada",
            "tests/test_unidad_schemas_fronteras.py::test_artifact_ref_sesion_bajo_campanas_es_invalido",
            "tests/test_validar_u.py::test_sesion_de_otra_campana_invalid",
        ),
    ),
    "A41": Criterio(
        "REPLAYABLE vs residuo es OBJETIVO; residuo mal declarado ⇒ INVALID",
        (
            "tests/test_efecto_persistido.py::test_forma_a_con_modo_replayable_es_valida",
            "tests/test_efecto_persistido.py::test_forma_b_residuo_append_es_valida",
            "tests/test_validar_u_matriz_ka.py::test_c21_residuo_con_bytes_presentes_rechazado_por_schema",
        ),
    ),
    "A42": Criterio(
        "TestigoStorage no es exclusivo del bootstrap: TOOL/CONTROL_CIERRE lo capturan",
        (
            "tests/test_coordinador_begin.py::test_begin_tool_lleva_testigo",
            "tests/test_coordinador_begin.py::test_begin_control_cierre_lleva_testigo",
            "tests/test_aborto_limpio.py::test_storage_no_limpio_sin_testigo",
        ),
    ),
    "A43": Criterio(
        "bootstrap POR CAMPAÑA: una sesión de otra campaña no bloquea la campaña fresca",
        (
            "tests/test_bootstrap.py::test_bootstrap_por_campana_otra_sesion_no_bloquea",
            "tests/test_clasificacion_storage.py::test_bootstrap_por_campaña_con_otra_campaña_presente",
            "tests/test_e2e_crash_matrix.py::test_w13_b4_bootstrap_otra_campana_existente",
        ),
    ),
    "A44": Criterio(
        "precedencia ÚNICA de arranque: con U pendiente se recupera primero y luego se rechaza",
        (
            "tests/test_arranque_precedencia.py::test_pending_u_sana_sin_corrupcion_recupera",
            "tests/test_arranque_precedencia.py::test_r0_03_recovery_bitacora_orden",
            "tests/test_arranque_producto_e2e.py::test_f3_startup_recovery_required_bloquea_main_loop",
        ),
    ),
    "A45": Criterio(
        "integridad del prefijo confirmado: sustitución de igual longitud ⇒ FAIL CLOSED",
        (
            "tests/test_arranque_precedencia.py::test_prefijo_sustituido_fail_closed",
            "tests/test_ancla_commit_integration.py::test_prefijo_sustituido_misma_longitud_falla_cerrado",
        ),
    ),
    "A46": Criterio(
        "una sola función de atribución de tail; bytes extra inexplicados ⇒ UNDECIDABLE",
        (
            "tests/test_atribuir_tail.py::test_determinismo_mismo_disco_mismo_mapa",
            "tests/test_atribuir_tail.py::test_cola_ajena_no_atribuible_undecidable",
            "tests/test_atribuir_tail.py::test_unclaimed_tail_no_se_acepta_por_skip_de_historicos",
        ),
    ),
    "A47": Criterio(
        "CREATE lifecycle único: ausente ⇒ NOT_APPLIED; exacto ⇒ APPLIED; otra campaña ⇒ INVALID",
        (
            "tests/test_producer_create.py::test_create_ausente_no_publica",
            "tests/test_producer_create.py::test_create_existente_exacto_es_aplicado_sin_rewrite",
            "tests/test_producer_create.py::test_create_cabecera_de_otra_campana_invalid",
        ),
    ),
    "A48": Criterio(
        "rotación ejecutable: tras CREATE+crash, frontier_objetivo_esperado da base del CREATE",
        (
            "tests/test_frontier_objetivo_esperado.py::test_fold_rotacion_create_aplicado_deriva_base_de_la_cabecera",
            "tests/test_producer_crash.py::test_crash_create_recupera_frontier_objetivo",
        ),
    ),
    "A49": Criterio(
        "unidad incompleta recuperable: CLASE-A con fase legal no terminal es VALID RECOVERABLE",
        (
            "tests/test_coordinador_incompleta.py::test_clase_a_fase_no_terminal_es_valida_y_recuperable",
            "tests/test_validar_u.py::test_clase_b_con_fase_no_completa_invalid",
        ),
    ),
    "A50": Criterio(
        "bootstrap por campaña B con sesión válida de campaña A es legal",
        (
            "tests/test_clasificacion_storage.py::test_bootstrap_por_campaña_con_otra_campaña_presente",
            "tests/test_arranque_producto_e2e.py::test_f2_bootstrap_otra_campana_con_sesion_no_bloquea",
        ),
    ),
    "A51": Criterio(
        "Tool calls durables: dominio APPLIED + result pendiente continúa desde el plan, cero rerun",
        (
            "tests/test_tool_plan_recovery.py::test_recovery_persiste_tool_result_desde_el_plan",
            "tests/test_bucle_crash_stages.py::test_crash_dominio_applied_result_pendiente",
            "tests/test_tool_plan_recovery.py::test_recovery_sin_llm_ni_planificador",
        ),
    ),
    "A52": Criterio(
        "testigo con una sola autoridad: current == inventario_productivo exacto",
        (
            "tests/test_inventario_testigo.py::test_autoridad_unica_de_inventario",
            "tests/test_inventario_testigo.py::test_testigo_ok_inventario_identico",
            "tests/test_inventario_testigo.py::test_testigo_misma_longitud_distinto_sha256_roto",
        ),
    ),
    "A53": Criterio(
        "after-state tipado: combinación no interpretable ⇒ INVALID (unión discriminada)",
        (
            "tests/test_unidad_schemas_fronteras.py::test_expected_after_state_discriminator_desconocido_se_rechaza",
            "tests/test_unidad_schemas_fronteras.py::test_expected_after_state_familia_incoherente_se_rechaza",
            "tests/test_unidad_schemas_fronteras.py::test_dueno_escritor_familia_invalida_se_rechaza",
        ),
    ),
    "A54": Criterio(
        "residuo104 explícito; hoy RESIDUE104_ALLOWED_WRITERS = ∅",
        (
            "tests/test_testigo_storage_schema.py::test_residue104_allowlist_es_vacia",
            "tests/test_efecto_persistido.py::test_forma_b_residuo_append_es_valida",
        ),
    ),
    "A55": Criterio(
        "prefijo de E con ancla durable (ConfirmedEventAnchor) sin autorreferencia",
        (
            "tests/test_ancla_commit_integration.py::test_ancla_verifica_con_m_y_e_tras_unlink",
            "tests/test_ancla_commit.py::test_anti_autorreferencia_hash_excluye_c",
            "tests/test_ancla_commit_integration.py::test_prefijo_sustituido_misma_longitud_falla_cerrado",
        ),
    ),
    "A56": Criterio(
        "TARGET con offsets+hashes coherentes; offset de E = INICIO del commit event",
        (
            "tests/test_commit_target.py::test_target_offset_eventos_es_precommit_y_huella_excluye_c",
            "tests/test_estado_partida_v2.py::test_eventos_offset_es_precommit_con_huella",
            "tests/test_commit_preflight.py::test_wrong_event_at_o_es_invalid",
        ),
    ),
    "A57": Criterio(
        "APPLIED+frontier atómicos en recovery (una escritura)",
        (
            "tests/test_coordinador_crash_boundaries.py::test_crash_publicar_nunca_deja_aplicado_con_frontera_stale",
            "tests/test_coordinador_publicar_aplicado.py::test_publicacion_es_una_sola_escritura_atomica",
            "tests/test_coordinador_publicar_aplicado.py::test_publicacion_aplicada_avanza_frontera_en_la_misma_escritura",
        ),
    ),
    "A58": Criterio(
        "atribuir_tail autoridad única: exact A + extra no atribuible ⇒ UNDECIDABLE",
        (
            "tests/test_atribuir_tail.py::test_ventana_correcta_mas_extra_inexplicado_undecidable",
            "tests/test_atribuir_tail.py::test_determinismo_mismo_disco_mismo_mapa",
        ),
    ),
    "A59": Criterio(
        "NORMAL con 0..N tool calls durables (multi-round F-08): tool_batches append-only",
        (
            "tests/test_tool_multi_batch.py::test_happy_path_tres_batches",
            "tests/test_turno_pendiente_schema.py::test_round_trip_dos_batches_append_only",
            "tests/test_tool_multi_batch.py::test_validar_u_acepta_dos_batches",
        ),
    ),
    "A60": Criterio(
        "reanudación de la 2.ª tool sin rerun: se persiste S.tool_result desde el plan",
        (
            "tests/test_bucle_reanudacion.py::test_recovery_continua_tools_sin_nuevo_llm",
            "tests/test_tool_plan_recovery.py::test_batch_durable_permite_reanudar_segunda_tool",
            "tests/test_e2e_crash_matrix.py::test_w13_t3_tool_two_calls",
        ),
    ),
    "A61": Criterio(
        "mutabilidad por efectos reales: modifica=[] con efecto real se clasifica mutante",
        (
            "tests/test_mutabilidad_efectos_reales.py::test_tool_modifica_vacio_con_efecto_real_es_mutante",
        ),
    ),
    "A62": Criterio(
        "CREATE usa el header REAL: sin sesion_id con path/id/campaña correctos ⇒ VALID",
        (
            "tests/test_producer_create.py::test_create_cabecera_sin_sesion_id",
            "tests/test_producer_create.py::test_create_cabecera_de_otra_campana_invalid",
            "tests/test_validacion_estricta_sesion.py::test_cabecera_real_sin_sesion_id_valida",
        ),
    ),
    "A63": Criterio(
        "TestigoStorage en todo tipo abortable; unidad abortable sin testigo ⇒ INVALID",
        (
            "tests/test_testigo_storage_schema.py::test_testigo_acepta_tipos_con_testigo",
            "tests/test_validar_u.py::test_testigo_ausente_en_tool_invalid",
            "tests/test_validar_u.py::test_tool_con_testigo_valida",
        ),
    ),
}

_ESPERADOS = {f"A{i}" for i in range(1, 64)}


def _nombres_de_funciones(ruta: Path) -> set[str]:
    """Devuelve los nombres de funciones de nivel superior definidos en ``ruta``."""
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    nombres: set[str] = set()
    for nodo in arbol.body:
        if isinstance(nodo, ast.FunctionDef | ast.AsyncFunctionDef):
            nombres.add(nodo.name)
    return nombres


def _existe_nodeid(nodeid: str, cache: dict[Path, set[str]]) -> bool:
    """True si ``ruta::func`` referencia un test existente en el árbol."""
    ruta_txt, _, funcion = nodeid.partition("::")
    if not funcion:
        return False
    funcion = funcion.split("[", 1)[0]
    ruta = RAIZ / ruta_txt
    if ruta not in cache:
        if not ruta.is_file():
            cache[ruta] = set()
        else:
            cache[ruta] = _nombres_de_funciones(ruta)
    return funcion in cache[ruta]


def test_matriz_cubre_exactamente_a1_a63() -> None:
    """Los criterios de la matriz son exactamente los A1-A63 de NK15."""
    assert set(CONFORMIDAD) == _ESPERADOS


@pytest.mark.parametrize("criterio", sorted(CONFORMIDAD))
def test_cada_criterio_tiene_descripcion_y_tests(criterio: str) -> None:
    """Ningún criterio queda sin descripción ni sin al menos un test."""
    entrada = CONFORMIDAD[criterio]
    assert entrada.descripcion.strip(), f"{criterio} sin descripción"
    assert entrada.tests, f"{criterio} sin tests referenciados"


@pytest.mark.parametrize("criterio", sorted(CONFORMIDAD))
def test_cada_criterio_apunta_a_un_test_existente(criterio: str) -> None:
    """Cada nodeid referenciado existe (fichero + función) en el árbol real."""
    cache: dict[Path, set[str]] = {}
    faltantes = [
        nodeid for nodeid in CONFORMIDAD[criterio].tests if not _existe_nodeid(nodeid, cache)
    ]
    assert not faltantes, f"{criterio} apunta a tests inexistentes: {faltantes}"


def test_ningun_nodeid_referenciado_es_duplicado_dentro_de_un_criterio() -> None:
    """Un criterio no lista dos veces el mismo test."""
    for criterio, entrada in CONFORMIDAD.items():
        assert len(set(entrada.tests)) == len(entrada.tests), f"{criterio} duplica nodeids"
