# CONFORMANCE-MATRIX R1-06 — FINAL (W7 restart)

> **Matriz final de conformidad R1-06.** No es self-attestation: cada fila mapea a comportamiento
> de producto y a un test/probe real. Sustituye **conceptualmente** a la matriz histórica
> `CONFORMANCE-MATRIX-R1-06.md` (que queda intacta como registro del primer intento BLOCKED).
>
> Base: `038c1860869a275517bd0b03a5f9aac41f0f2b12` (W0-W6 + W7-F1 OWNER CORRECTION).
> Autoridad: PLAN R1-06 §5.7/§7.1/§8-W2/W3/W5/W7/§9; AUTORIDAD A3/A4; ADJUDICACION; LEGACY-MATRIX;
> TEST-GAP; W7-CONTRACT; cierres Sol W0-W6 + W7-F1.
> `BLOCKED` = propiedad exigida por el PLAN sin camino productivo. **Ninguna fila final puede ser
> BLOCKED para aprobar.**

---

## A. G1-G13 (PLAN §9) — estado final

| ID | requisito | autoridad | wave | test/probe | tipo | estado |
|---|---|---|---|---|---|---|
| G1 | registro L3: `eventos.jsonl` inmutable + `meta.json` adoptado | PLAN §9 | W2 | `test_migracion_r1_06.py::test_w2a_l3_adoption_happy`; `::test_w2a_zero_event_bytes_size_sha256`; `::test_w2a_zero_event_absent_stays_absent` | sintético | **PASS** |
| G2 | backup reusable: manifest VERIFIED + restore a temp + ENOSPC | PLAN §9/§6 | W0 | `test_backup_r1_06.py::test_restore_a_temp_reproduce_y_reverifica`; `::test_enospc_falla_cerrado_y_source_intacto` | sintético | **PASS** |
| G3 | reconciliación L4/L5 por evidencia + fail-closed | PLAN §5.7/§9 | W3 + W2/W5 | primitive: `test_migracion_transforms_r1_06.py::test_v1_happy_publishes_form`, `::test_frontera_unknown_blocks_candidate`, `::test_l3_no_m_recovery_required`; integración producto: `test_migracion_r1_06.py::test_w7f1_l4_fresh_cli_transforma_m_v2` | sintético | **PASS (primitive + integración)** |
| G4 | reconciliación clase B: `M` reconciliado o fail-closed (sin vacío) | PLAN §9; W4-A1=A | W4 | `test_arranque_reconciliacion_r1_06.py::test_l3_insuficiente_migration_required_sin_writes`; `::test_meta_adoptado_m_ausente_no_fabrica_m` | sintético | **PASS** |
| G5 | E2E recuperación producto: kill → continue exacto | PLAN §9; spec R1-05 | W7/R1-05 | `test_e2e_crash_matrix.py::test_w13_n1_normal_s_pre_effect` (+22 filas); `test_e2e_r1_06.py::test_e2e_l3_admin_migration_then_startup_fail_closed` | hard-kill real + producto | **PASS** |
| G6 | retirada `Sesion.ultima`: sin `mtime` en current | PLAN §9; W6-A1=B | W6 | `test_retiro_fallbacks_r1_06.py::test_fb1_continuar_usa_m_sesion_id_no_mtime` | sintético | **PASS** |
| G7 | retirada `campaña_activa`: selector S1 gana; legacy no sobreescribe | PLAN §9; W6-A1=B | W6 | `test_retiro_fallbacks_r1_06.py::test_fb2_campana_activa_no_decide_el_arranque`; `test_migracion_r1_06.py::test_w2c_campana_activa_no_autoridad` | sintético | **PASS** |
| G8 | migración interrumpida: resume exactly-once + mixed-schema | PLAN §9/§5.5/§5.6 | W5 | `test_migracion_interrumpida_r1_06.py::test_hardkill_post_backup_resume_completa`; `::test_matriz_tabla_fase_artefacto`; `::test_w7f1_hardkill_publicacion_m_legacy_resume` | hard-kill + data-driven | **PASS** |
| G9 | aislamiento cross-campaña + selector aislado | PLAN §9/§5.3 | W2/W5 | `test_migracion_r1_06.py::test_w2c_selector_isolation_migrate_a_keeps_b`; `test_migracion_interrumpida_r1_06.py::test_aislamiento_migrar_a_no_toca_b`; `test_e2e_r1_06.py::test_e2e_migrate_a_keeps_current_b_and_l3_c` | sintético + producto | **PASS** |
| G10 | consumo/restore backups: verificado/restaurable | PLAN §9/§6 | W0 | `test_backup_r1_06.py::test_verificar_backup_marca_verificado_y_es_idempotente`; `::test_restore_verification_es_load_bearing` | sintético | **PASS** |
| G11 | marcador/versión migrada: idempotencia multi-fichero | PLAN §9; W2/W5 | W2/W5 | `test_migracion_r1_06.py::test_w2a_idempotent_retry`; `test_migracion_interrumpida_r1_06.py::test_resume_idempotente_bytes_estables` | sintético | **PASS** |
| G12 | `meta.json` corrupto: reparación/fail-closed | PLAN §9; D4 | W3/W6 | `test_migracion_r1_06.py::test_w2a_conflicting_meta_fail_closed`; `test_migracion_transforms_r1_06.py::test_corrupt_m_no_overwrite` | sintético | **PASS** |
| G13 | política/UX reanudación: entry point + mensaje + acción | PLAN §9/§7.1 | W2/W4/W7 | `test_migracion_r1_06.py::test_w2b_cli_reaches_unregistered_legacy`; `test_arranque_reconciliacion_r1_06.py::test_cli_target_legacy_no_registrado_returns_2_sin_traceback` | producto (CLI) | **PASS** |

**G1-G13: 13/13 PASS. 0 BLOCKED.** Verificado además por
`tests/test_conformance_r1_06.py` (29 tests: matriz exacta G1-G13 + cada nodeid existe +
G3 exige primitive **y** integración productiva).

---

## B. Casos E2E del PLAN §8-W7 — estado final

| fila | caso | test/probe | tipo | estado |
|---|---|---|---|---|
| E-L3 | L3→registro + C-1 + startup fail-closed | `test_e2e_r1_06.py::test_e2e_l3_admin_migration_then_startup_fail_closed` | producto (CLI + arranque) | **PASS** |
| E-FRESH | fresh bootstrap | `test_arranque_producto_e2e.py::test_f3_fresh_bootstrap_then_w9_turn` | producto | **PASS** |
| E-CLEAN | current clean | `test_arranque_reconciliacion_r1_06.py::test_arrancar_current_ready_byte_stable` | producto | **PASS** |
| E-U | pending U precede migración | `test_migracion_r1_06.py::test_w2b_pending_u_blocks`; `test_migracion_interrumpida_r1_06.py::test_pending_u_precede_a_resume`; `test_e2e_r1_06.py::test_e2e_pending_u_blocks_before_any_write` | producto | **PASS** |
| E-MLEG | M legacy v1→v2 (producto) | `test_e2e_r1_06.py::test_e2e_mleg_admin_migration_then_startup_recovery_required`; `test_migracion_r1_06.py::test_w7f1_l4_fresh_cli_transforma_m_v2` | producto (CLI) | **PASS** |
| E-CORRUPT | corrupt fail-closed | `test_arranque_reconciliacion_r1_06.py::test_meta_corrupto_corrupt_sin_writes`; `test_e2e_r1_06.py::test_e2e_todas_l3_l4_isolates_current_and_corrupt` | producto | **PASS** |
| E-RESUME | interrupted resume (hard-kill) | `test_migracion_interrumpida_r1_06.py::test_hardkill_post_backup_resume_completa` | hard-kill | **PASS** |
| E-RESTART2 | second restart | `test_migracion_interrumpida_r1_06.py::test_journal_done_rerun_no_segundo_backup` | sintético | **PASS** |
| E-WRONG | wrong campaign | `test_migracion_interrumpida_r1_06.py::test_wrong_campaign_journal_no_se_aplica` | sintético | **PASS** |
| E-ISO | isolation cross-campaign | G9 arriba + `test_e2e_r1_06.py::test_e2e_migrate_a_keeps_current_b_and_l3_c` | producto | **PASS** |
| E-BACKUP | backup verified/restorable/ENOSPC | G2/G10 arriba | sintético | **PASS** |
| E-FB | fallbacks retirados | G6/G7 arriba | sintético | **PASS** |
| E-STARTUP | startup usable / fail-closed accionable | `test_arranque_reconciliacion_r1_06.py::test_arrancar_current_ready_byte_stable`; `test_retiro_fallbacks_r1_06.py::test_continuar_con_autoridad_moderna` | producto | **PASS** |
| E-M2 | campo `M` UNKNOWN ⇒ fail-closed | `test_migracion_transforms_r1_06.py::test_frontera_unknown_blocks_candidate`; `::test_default_fabrication_never_used` | sintético | **PASS** |
| E-M3 | contradicción de selector S2/S3 | `test_migracion_r1_06.py::test_w2c_selector_corrupto_seleccionar_fail_closed`; `::test_w2c_selector_dangling_not_rescued` | sintético | **PASS** |
| E-M5 | crash-safe M migration | `test_migracion_interrumpida_r1_06.py::test_w7f1_hardkill_publicacion_m_legacy_resume` + `scripts/r1_06/escenarios_w7.py` | hard-kill real | **PASS** |
| E-M6 | physical write before journal | `test_migracion_interrumpida_r1_06.py::test_physical_ahead_roll_forward_no_replay`; `::test_hardkill_post_meta_resume_completa` | hard-kill | **PASS** |
| `--todas` | eligible set exacto + aislamiento | `test_e2e_r1_06.py::test_e2e_todas_l3_l4_isolates_current_and_corrupt`; `test_migracion_r1_06.py::test_w7f1_cli_todas_l3_l4_no_toca_registrada` | producto (CLI) | **PASS** |

**E2E §8-W7: 18/18 PASS. 0 BLOCKED.**

---

## C. Real storage — auditoría read-only (4 campañas)

| campaña | clase | files | meta | M | selector | journal | U | bloqueantes | fingerprint |
|---|---|---|---|---|---|---|---|---|---|
| `campana_bench_a` | L3 | 3 | no | no | no | — | no | 13 UNKNOWN | idem |
| `campana_demo` | L3 | 9 | no | no | no | — | no | 13 UNKNOWN | idem |
| `campana_qa_turno` | L3 | 4 | no | no | no | — | no | 13 UNKNOWN | idem |
| `campana_tyr` | L3 | 3 | no | no | no | — | no | 13 UNKNOWN | idem |

- Fingerprint `76a286bffde94eb45fd22ff37a449d30ad1b13fea8032370a6260c21144e5781`
  **before == after**; 49 ficheros; 0 `meta`/`M`/selector/journal/`U`.
- `enumerar_legacy` ⇒ las 4 (alcanzables por admin, read-only).
- **No se migró ninguna real.** Real-copy L3 (`campana_demo` copiada a `tmp`): `migrar-storage` ⇒
  rc 0, `meta` adoptado, **0 `M`**, `eventos.jsonl` byte-idéntico, arranque `ErrorArranque`
  fail-closed accionable; la copia fuente del storage real no se toca.

### C.1 Disposición final por campaña real

| campaña | ¿migrable (registro)? | ¿`M` publicable? | ¿jugable? | acción esperada | veredicto |
|---|---|---|---|---|---|
| `campana_bench_a` | SÍ | NO | NO | `migrar-storage --campaña campana_bench_a` | CONFORME (W7-A1=B) |
| `campana_demo` | SÍ | NO | NO | idem | CONFORME |
| `campana_qa_turno` | SÍ | NO | NO | idem | CONFORME |
| `campana_tyr` | SÍ | NO | NO | idem | CONFORME |

Fail-closed accionable (`MIGRATION_REQUIRED`/`DELEGATE_W5`) = **comportamiento final deliberado**
por W7-A1=B, no implementación inacabada. **PLAN RISK L3: RESOLVED BY AUTHORITY (W7-A1=B).**

---

## D. L0-L9 — matriz de clases (revalidada)

| clase | forma física | acción migración | meta | M | arranque | fail-closed | test |
|---|---|---|---|---|---|---|---|
| L0 fresh | sin `M`/`U`/historia, clase A | bootstrap (no migración) | n/a | v2 nuevo | READY | n/a | `test_arranque_producto_e2e.py::test_f3_fresh_bootstrap_then_w9_turn` |
| L1 current clean | v2 + fronteras, `U` ausente, casan | no-op | ya | v2 (no rewrite) | READY | si prefijo roto | `test_arranque_reconciliacion_r1_06.py::test_arrancar_current_ready_byte_stable` |
| L2 current + U | v2 + `U` válida | no migra | ya | v2 | recovery R1-05 | si `U` INVALID | `test_migracion_interrumpida_r1_06.py::test_pending_u_precede_a_resume` |
| L3 legacy sin meta | sin `M`/meta, con historia | registro `meta` (W2) | **SÍ** | **NO** | MIGRATION_REQUIRED/DELEGATE_W5 | sí | `test_e2e_r1_06.py::test_e2e_l3_admin_migration_then_startup_fail_closed` |
| L4 `M` v1 | `version_schema=1` | v1→v2 vía W3 | SÍ | **v2 forma** (FORMA_V2_NULL) | RECOVERY_REQUIRED | sí | `test_migracion_r1_06.py::test_w7f1_l4_fresh_cli_transforma_m_v2` |
| L5 `M` v2 migrado | v2 + 7 fronteras `null` | conduce a W3 | SÍ (si faltaba) | **no rewrite** (YA_ACTUAL) | RECOVERY_REQUIRED | sí | `test_migracion_r1_06.py::test_w7f1_l5_v2_null_no_reescribe` |
| L6 selector legacy | sin selector, `campaña_activa` | no migra | n/a | n/a | selector/ERROR | si no es id | `test_retiro_fallbacks_r1_06.py::test_fb2_campana_activa_no_decide_el_arranque` |
| L7 sesión histórica | `.jsonl` sin cabecera | no migra | n/a | n/a | aviso | no | `test_sesion_campana.py` |
| L8 corrupto | `E`/`N`/`S`/`M` inválido | **no** | no | no | fail-closed | **SÍ** | `test_migracion_r1_06.py::test_w7f1_corrupt_m_fail_closed` |
| L9 interrumpida | backup + árbol parcial | resume por adjudicación física | según fase | según fase | fail-closed/resume | sí | `test_migracion_interrumpida_r1_06.py::test_hardkill_post_backup_resume_completa` |

---

## E. Final DoD — respuestas explícitas

| Q | pregunta | respuesta | evidencia |
|---|---|---|---|
| Q1 | ¿legacy demostrable se migra con seguridad? | **SÍ** | E-MLEG producto; backup VERIFIED antes de mutar; eventos byte-idénticos |
| Q2 | ¿`M` legacy v1 se migra productivamente? | **SÍ** | `test_w7f1_l4_fresh_cli_transforma_m_v2` (CLI) |
| Q3 | ¿L3 no demostrable se maneja sin fabricar historia? | **SÍ** | 13 UNKNOWN ⇒ 0 `M`; E-L3/real-copy |
| Q4 | ¿el arranque falla cerrado cuando toca? | **SÍ** | `ErrorArranque` accionable post-L3/L4; 0 mutación |
| Q5 | ¿las campañas current arrancan normal? | **SÍ** | `test_arrancar_current_ready_byte_stable` |
| Q6 | ¿el gameplay committed sobrevive al cierre abrupto sin pérdida/duplicación? | **SÍ** | R1-05 crash matrix (33) + W13 kill→continue |
| Q7 | ¿FB-1/FB-2 retirados como autoridades? | **SÍ** | 0 callers runtime; G6/G7 |
| Q8 | ¿todo estado durable R1-06 es recuperable hoy? | **SÍ** | matriz W0-W6 + W5 crash windows; sin handoff a R2/R3 |

---

## F. Resumen

```
G1-G13:                  13/13 PASS
E2E §8-W7:               18/18 PASS
E-MLEG:                  PASS
E-M5:                    PASS
G3:                      CLOSED (primitive + integración)
L0-L9:                   CONFORMANTE
REAL STORAGE:            4× L3, fingerprint idéntico, UNTOUCHED
REAL-COPY L3:            meta sí / M no / startup fail-closed
--todas:                 {L3,L4,L5} EXACT
PLAN RISK L3:            RESOLVED BY AUTHORITY (W7-A1=B)
BLOCKED ROWS:            0
```
