# CONFORMANCE-MATRIX R1-06 — criterio → autoridad → test/probe → estado

> Matriz final de conformidad R1-06. Base: `e389bbf6bc2410f0039503748312ddaf028fba71`.
> **No es self-attestation:** cada fila mapea a comportamiento de producto y a un test/probe real.
> Los nodeids se validan por existencia (fichero+funcion); la suite completa los ejecuta.
> `BLOCKED` = propiedad exigida por el PLAN sin camino productivo (finding W7-F1).

---

## A. G1-G13 (PLAN §9)

| ID | requisito | autoridad | wave | test/probe | clase | estado |
|---|---|---|---|---|---|---|
| G1 | registro L3: `eventos.jsonl` inmutable + `meta.json` adoptado | PLAN §9; ADJUDICACION C-1 | W2 | `test_migracion_r1_06.py::test_w2a_l3_adoption_happy`; `::test_w2a_zero_event_bytes_size_sha256`; `::test_w2a_zero_event_absent_stays_absent` | sintético (tmp_path) | PASS |
| G2 | backup reusable: manifest VERIFIED + restore a temp + ENOSPC | PLAN §9; §6 | W0 | `test_backup_r1_06.py::test_restore_a_temp_reproduce_y_reverifica`; `::test_enospc_falla_cerrado_y_source_intacto` | sintético | PASS |
| G3 | reconciliación L4/L5 por evidencia + fail-closed | PLAN §5.7/§9; W3-I1=A | W3 | `test_migracion_transforms_r1_06.py::test_l3_no_m_recovery_required`; `::test_frontera_unknown_blocks_candidate`; `::test_v1_happy_publishes_form` | sintético | PASS (primitivo) / **BLOCKED (orquestación, W7-F1)** |
| G4 | reconciliación clase B: `M` reconciliado o fail-closed (sin vacío) | PLAN §9; W4-A1=A | W4 | `test_arranque_reconciliacion_r1_06.py::test_l3_insuficiente_migration_required_sin_writes`; `::test_meta_adoptado_m_ausente_no_fabrica_m` | sintético | PASS |
| G5 | E2E recuperación producto: kill → continue exacto | PLAN §9; spec R1-05 `:5121-5125` | W7 (matriz) / R1-05 W13 | `test_e2e_crash_matrix.py::test_w13_n1_normal_s_pre_effect` (+22 filas W13) | hard-kill real (subproceso) | PASS |
| G6 | retirada `Sesion.ultima`: sin `mtime` en current | PLAN §9; W6-A1=B | W6 | `test_retiro_fallbacks_r1_06.py::test_fb1_continuar_usa_m_sesion_id_no_mtime` | sintético | PASS |
| G7 | retirada `campaña_activa`: selector S1 gana; legacy no sobreescribe | PLAN §9; W6-A1=B | W6 | `test_retiro_fallbacks_r1_06.py::test_fb2_campana_activa_no_decide_el_arranque`; `test_migracion_r1_06.py::test_w2c_campana_activa_no_autoridad` | sintético | PASS |
| G8 | migración interrumpida: resume exactly-once + mixed-schema | PLAN §9; §5.5/§5.6 | W5 | `test_migracion_interrumpida_r1_06.py::test_hardkill_post_backup_resume_completa`; `::test_matriz_tabla_fase_artefacto` | hard-kill + data-driven | PASS |
| G9 | aislamiento cross-campaña + selector aislado | PLAN §9; §5.3 | W2/W5 | `test_migracion_r1_06.py::test_w2c_selector_isolation_migrate_a_keeps_b`; `test_migracion_interrumpida_r1_06.py::test_aislamiento_migrar_a_no_toca_b` | sintético | PASS |
| G10 | consumo/restore backups: verificado/restaurable | PLAN §9; §6 | W0 | `test_backup_r1_06.py::test_verificar_backup_marca_verificado_y_es_idempotente`; `::test_restore_verification_es_load_bearing` | sintético | PASS |
| G11 | marcador/versión migrada: idempotencia multi-fichero | PLAN §9; W2/W5 | W2/W5 | `test_migracion_r1_06.py::test_w2a_idempotent_retry`; `test_migracion_interrumpida_r1_06.py::test_resume_idempotente_bytes_estables` | sintético | PASS |
| G12 | `meta.json` corrupto: reparación/fail-closed | PLAN §9; D4 | W3/W6 | `test_migracion_r1_06.py::test_w2a_conflicting_meta_fail_closed`; `test_migracion_transforms_r1_06.py::test_corrupt_m_no_overwrite` | sintético | PASS |
| G13 | política/UX reanudación: entry point + mensaje + acción | PLAN §9; §7.1 | W2/W4/W7 | `test_migracion_r1_06.py::test_w2b_cli_reaches_unregistered_legacy`; `test_arranque_reconciliacion_r1_06.py::test_cli_target_legacy_no_registrado_returns_2_sin_traceback` | producto (CLI) | PASS |

## B. Casos E2E del PLAN §8-W7

| fila | caso | test/probe | real/sintético | estado |
|---|---|---|---|---|
| E-L3 | L3→current (registro) + C-1 + startup fail-closed | `test_e2e_r1_06.py` (W7) / probes W2-W6 | sintético | PASS |
| E-FRESH | fresh bootstrap | `test_arranque_producto_e2e.py::test_f3_fresh_bootstrap_then_w9_turn` | sintético | PASS |
| E-CLEAN | current clean | `test_arranque_reconciliacion_r1_06.py::test_arrancar_current_ready_byte_stable` | sintético | PASS |
| E-U | pending U precede migración | `test_migracion_r1_06.py::test_w2b_pending_u_blocks`; `test_migracion_interrumpida_r1_06.py::test_pending_u_precede_a_resume` | sintético | PASS |
| E-MLEG | M legacy v1→v2 (producto) | primitivo: `test_migracion_transforms_r1_06.py::test_v1_happy_publishes_form`; **producto: sin camino** | sintético | **BLOCKED (W7-F1)** |
| E-CORRUPT | corrupt fail-closed | `test_arranque_reconciliacion_r1_06.py::test_meta_corrupto_corrupt_sin_writes` | sintético | PASS |
| E-RESUME | interrupted resume (hard-kill) | `test_migracion_interrumpida_r1_06.py::test_hardkill_post_backup_resume_completa` | hard-kill | PASS |
| E-RESTART2 | second restart | `test_migracion_interrumpida_r1_06.py::test_journal_done_rerun_no_segundo_backup` | sintético | PASS |
| E-WRONG | wrong campaign | `test_migracion_interrumpida_r1_06.py::test_wrong_campaign_journal_no_se_aplica` | sintético | PASS |
| E-ISO | isolation cross-campaign | G9 arriba | sintético | PASS |
| E-BACKUP | backup verified/restorable/ENOSPC | G2/G10 arriba | sintético | PASS |
| E-FB | fallbacks retirados | G6/G7 arriba | sintético | PASS |
| E-STARTUP | startup usable / fail-closed accionable | `test_arranque_reconciliacion_r1_06.py::test_arrancar_current_ready_byte_stable`; `test_retiro_fallbacks_r1_06.py::test_continuar_con_autoridad_moderna` | sintético | PASS |
| E-M2 | campo `M` UNKNOWN ⇒ fail-closed | `test_migracion_transforms_r1_06.py::test_frontera_unknown_blocks_candidate`; `::test_default_fabrication_never_used` | sintético | PASS |
| E-M3 | contradicción de selector S2/S3 | `test_migracion_r1_06.py::test_w2c_selector_corrupto_seleccionar_fail_closed`; `::test_w2c_selector_dangling_not_rescued` | sintético | PASS |
| E-M5 | crash-safe M migration | **sin camino productivo** | — | **BLOCKED (W7-F1)** |
| E-M6 | physical write before journal | `test_migracion_interrumpida_r1_06.py::test_physical_ahead_roll_forward_no_replay`; `::test_hardkill_post_meta_resume_completa` | hard-kill | PASS |

## C. DoD real (AUTORIDAD A0/A0b/A11)

| fila | requisito | autoridad | test/probe | estado |
|---|---|---|---|---|
| D1 | migrar storage real (4 L3) sin pérdida = registro + `M` sólo si evidencia | PLAN §1/§5.7; A0b | probe read-only real (§W7) | PASS (L3: meta; `M` no publicable) |
| D2 | `M` UNKNOWN ⇒ nunca se publica `M` | W3-I1=A | `test_migracion_transforms_r1_06.py::test_l3_no_m_recovery_required` | PASS |
| D3 | backup VERIFIED antes de mutar | A15 | `test_migracion_r1_06.py::test_w2a_backup_precede_mutation` | PASS |
| D4 | 0 eventos de gameplay en migración | C-1 | `test_migracion_r1_06.py::test_w2a_zero_event_bytes_size_sha256` | PASS |
| D5 | storage real untouched | AGENTS §16 | probe read-only real (§W7) | PASS |
| D6 | crash de producto → continue exacto | spec R1-05 `:5121-5125` | W13 `test_e2e_crash_matrix.py` | PASS |

## D. Resumen

- G1-G13: 12 PASS, 1 con primitivo PASS pero orquestación **BLOCKED** (G3/E-MLEG/E-M5).
- E2E §8-W7: 14 PASS, 2 BLOCKED (E-MLEG, E-M5).
- DoD real: PASS.
- **Finding abierto: W7-F1 (MODERATE)** — `M` legacy L4/L5 no alcanzable por el entry point;
  `_resolver_m` transform branch muerta. Owner W2/W5. No parcheado por W7.
