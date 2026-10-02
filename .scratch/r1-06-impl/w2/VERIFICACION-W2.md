# VERIFICACIÓN W2 — Adopción legacy + entry point + selector (R1-06)

> Implementación de W2 (una sola wave, tres subcontratos W2.a/W2.b/W2.c). **No** commit,
> **no** staging: pendiente de review Sol independiente. Fuente ejecutiva: PLAN R1-06
> congelado + `ADJUDICACION-R1-06.md`. Contrato extraído: `.scratch/r1-06-impl/w2/W2-CONTRACT.md`.

---

## 1. Base

- **W2 IMPLEMENTATION BASE:** `59c81ebd5ca926525dcebb2d8e70b2f8d1497cb0` (W1 CLOSED AND
  COMMITTED).
- R1-05 FROZEN. W0/W1 CLOSED. W3-W7 no implementado.

## 2. Product paths

- **Nuevo** `src/dm_agent/estado/adopcion_legacy.py` — W2.a capability (no writer).
- **Nuevo** `src/dm_agent/estado/migracion.py` — W2.b orquestador (sin journal).
- **Modificado** `src/dm_agent/cli.py` — subcomando `migrar-storage`.
- **Test guard** `tests/test_auditoria_rutas_mutacion.py` — `AUTORIZADOS_A_ESCRIBIR` +
  `estado/adopcion_legacy.py` (G-L admin caller) y el universal derivado.

## 3. Test paths

- **Nuevo** `tests/test_migracion_r1_06.py` (**39 tests**).

## 4. W2.a — adopción

- `adoptar_campaña_legacy(raiz_storage, campaign_id, diagnostico, manifest)`.
- Exige clase **L3**, `tiene_u=False`, sin mixed/unknown/corrupt.
- Deriva `Campaña` (§5.4.1): `id`=directorio, `nombre`=id, `version_schema`=1,
  `creado_en`=min timestamp atribuible.
- Idempotencia: `resultado_si_ya_registrada` compara bytes de `meta.json` con el texto
  esperado; idéntico ⇒ no-op, distinto ⇒ `ErrorMetaConflicto` (no reescribe).

## 5. Backup-before-mutation (proof)

- Orden en `migrar_campaña_legacy`: diagnóstico → gate U → (idempotencia) → precheck
  selector → `crear_backup` → re-diagnóstico TOCTOU → `adoptar_campaña_legacy`
  (re-verifica backup) → escritura → selector.
- `_exigir_backup_verificado` **no** confía en el flag: re-ejecuta `verificar_backup` sobre
  el directorio (manifest + companion + hashes).
- Test `test_w2a_backup_precede_mutation`: espía `escribir_meta_por_texto` y exige que el
  manifest del backup exista **en el momento** de la escritura.
- Test `test_w2a_backup_not_verified_blocks`: con `verificado=True` pero copia tampered ⇒
  `ErrorBackupNoVerificado`, 0 meta.

## 6. Backup identity

- `_exigir_backup_verificado` exige `manifest.campaign_id == campaign_id` y re-verifica
  desde `ruta_backup(raiz, campaign_id, manifest.migracion_id)`.
- Test `test_w2a_backup_identity_mismatch`: manifest de otra campaña ⇒ fail-closed, 0 meta.

## 7. Single meta writer / G-E1

- La adopción llama `GestorEstado.escribir_meta_por_texto` (único writer físico). No importa
  `_escribir_json_atomico`, no crea writer nuevo, no amplía `PRIMITIVOS_ATOMICOS`.
- G-E1 intacto: `_escritores_sin_evento_por_escritor()` ⇒
  `"meta.json" -> {"escribir_meta_por_texto"}` (audit W2 no modifica la tabla).
- Test `test_w2a_meta_written_by_single_writer`: espía el writer (1 llamada) y prohíbe
  `transicion.guardar_campaña`.

## 8. G-L

- `estado/adopcion_legacy.py` añadido a `AUTORIZADOS_A_ESCRIBIR` **solo** como caller
  administrativo. El universal derivado del árbol pasa de 6 a 7 módulos
  (`test_gl_los_escalones_del_dueño_reconocen_al_escritor_del_contenedor`).
- `test_gl2`: ningún permitidor vive en `herramientas/`.

## 9. Zero-event

- Adopción no toca `eventos.jsonl`. Test `test_w2a_zero_event_bytes_size_sha256`: tupla
  `(bytes, size, sha256)` before == after.
- Test `test_w2a_zero_event_absent_stays_absent`: si ausente, sigue ausente.
- 0 `campaña_creada`, 0 append, 0 rewrite.

## 10. Campos derivados y `creado_en`

- `test_w2a_creado_en_lower_bound`: evento 2026-06-20 < narrativa 2026-06-23 ⇒
  `creado_en = 2026-06-20T17:25:08+00:00` (cota inferior, no `now()`/`mtime`).
- `test_w2a_derivar_creado_en_ignora_no_atribuible`: registros con `campaña_id`/`datos.campaña_id`
  ajenos no cuentan ⇒ `ErrorCreadoEnNoDerivable`; un atribuible sí deriva.
- `test_w2a_creado_en_no_derivable_fail_closed`: sin timestamps atribuibles ⇒ 0 meta.
- `test_w2a_no_partial_m_created`: W2 nunca crea `estado_partida.json`.

## 11. W2.b — entry point

- `dm-agent migrar-storage [--campaña ID | --todas] [--seleccionar] [--dry-run] [--storage]`.
- `main()` despacha `migrar-storage` **antes** de `SesionInteractiva` (resolver normal).
- Test `test_w2b_cli_reaches_unregistered_legacy`: `validar_registrada` falla antes y el
  CLI registra la campaña (exit 0).
- `test_w2b_cli_explicit_target_only`: migrar A no toca B.
- `test_w2b_cli_todas`: migra todas, sin autoseleccionar.
- `test_w2b_cli_path_traversal` (`../evil`) y `test_w2b_cli_campaign_inexistente`: exit 2.
- `test_w2b_cli_dry_run_no_mutation`: 0 backup, 0 meta.
- `test_w2b_cli_list_without_target`: enumera legacy, no muta.
- `test_w2b_no_config_mutation`: `config/proyecto.json` byte-identical.

## 12. D6 — pending U

- `test_w2b_pending_u_blocks`: `turno_pendiente.json` presente ⇒ exit 2, 0 meta, U
  byte-identical. W2 no recupera, no borra, no interpreta.

## 13. TOCTOU

- Tras `crear_backup`, `migrar_campaña_legacy` re-ejecuta el diagnóstico; si cambia de L3 o
  aparece U ⇒ `ErrorNoAdoptable` sin mutar meta.
- Test `test_w2a_toctou_revalidation` (diagnóstico mutado en la 2ª llamada) ⇒ 0 meta.

## 14. Crash/failure windows (sin journal, W5)

- Backup falla (ENOSPC simulado) ⇒ 0 meta, 0 selector (`test_w2a_backup_failure_no_mutation`).
- Backup OK, meta ausente (crash antes de escribir) ⇒ el árbol sigue L3 (W1) y el retry
  crea un `migracion_id` nuevo sin destruir el backup anterior.
- Meta OK, selector falla: `meta` queda físicamente confirmado antes de cualquier
  publicación; retry idempotente. Cada estado es interpretable por evidencia física. No se
  implementa journal (W5).

## 15. W2.c — selector (§5.3)

- `clasificar_selector`: S0/S1/S2/S3 con registro real (`validar_registrada`).
- Publica si S0 o `--seleccionar`; **no** reescribe un S1 distinto sin `--seleccionar`.
- S2/S3 + `--seleccionar` ⇒ `ErrorSelectorContradictorio` **antes** de mutar.
- Antes de un reemplazo con cambio de valor: backup en
  `storage/_backups/_selector/<timestamp>/seleccion_campana.json`.
- `campaña_activa` no se lee ni se convierte en autoridad; no se toca `config/proyecto.json`.
- Tests: `test_w2c_selector_absent_publishes`,
  `test_w2c_selector_current_not_overwritten`,
  `test_w2c_selector_seleccionar_overwrites_with_backup`,
  `test_w2c_selector_corrupto_seleccionar_fail_closed`,
  `test_w2c_selector_corrupto_sin_seleccionar_no_bloquea`,
  `test_w2c_selector_dangling_not_rescued`,
  `test_w2c_clasificar_selector_s0_s1_s2_s3`,
  `test_w2c_selector_isolation_migrate_a_keeps_b`.

## 16. Orden meta → selector

- Test `test_w2c_meta_before_selector`: espía `guardar_seleccion_de_campaña` y exige que
  `meta.json` exista físicamente en la llamada.

## 17. Sensitivities (mutación temporal; restaurada)

| sensibilidad | mutación | test | resultado |
|---|---|---|---|
| skip backup verification | `_exigir_backup_verificado` ⇒ `return manifest` | `test_w2a_backup_not_verified_blocks` | **RED** |
| write meta directly | writer ⇒ `ruta_meta.write_text` | `test_w2a_meta_written_by_single_writer` | **RED** |
| append event | añadir byte a `eventos.jsonl` | `test_w2a_zero_event_bytes_size_sha256` | **RED** |
| registered-only resolver | `validar_registrada` antes de migrar | `test_w2b_cli_reaches_unregistered_legacy` | **RED** |
| target redirect | forzar `campaign_id="otra"` | `test_w2a_l3_adoption_happy` | **RED** |
| publish selector before meta | `_publicar_selector` antes de backup | `test_w2c_meta_before_selector` | **RED** |

Restauración verificada byte a byte (`diff -q` OK); 0 mutación residual
(`rg "MUT|if False"` ⇒ NONE); W2 focal verde tras restaurar.

## 18. W0 / W1 / real storage

- W0: **23 passed** (backup contract intacto).
- W1: **38 passed**; no se modificó `migracion_deteccion.py`.
- Real storage: 4× L3, `TREE UNCHANGED: True` (49 ficheros). **No se ejecutó
  `migrar-storage` sobre storage real** (W2 no muta las 4 reales).

## 19. Gates

```
pytest -q tests/test_backup_r1_06.py                 -> 23 passed
pytest -q tests/test_migracion_deteccion_r1_06.py    -> 38 passed
pytest -q tests/test_migracion_r1_06.py              -> 39 passed
focal CLI/resolver                                   -> 112 passed
audit guards (6 ficheros)                            -> 141 passed
pytest -q                                            -> 3450 passed in 255.97s
ruff check src tests                                 -> All checks passed!
ruff format --check src tests                        -> 279 files already formatted
mypy src/dm_agent                                    -> Success: no issues found (95 files)
check_perfil / check_linea_base                      -> ✓ / ✓
```

## 20. Diff boundary

- Modificados: `src/dm_agent/cli.py`, `tests/test_auditoria_rutas_mutacion.py`.
- Nuevos: `src/dm_agent/estado/adopcion_legacy.py`, `src/dm_agent/estado/migracion.py`,
  `tests/test_migracion_r1_06.py`, `.scratch/r1-06-impl/w2/`.
- **0 staged**, **0 commit**.
- W3+ ausente: `esquemas/migracion.py`, `migracion_transforms.py`, `migracion_journal.py`
  no existen. Sin transform `M`, sin `estado_partida.json`, sin startup integration, sin
  retirada de fallbacks.

## 21. Limitaciones / LOW no bloqueantes

- **Journal/crash-recovery**: fuera de W2 por instrucción de wave (W5). El estado
  «backup OK + meta ausente» se recupera por re-ejecución (nuevo `migracion_id`), sin
  marcador durable; W5 añadirá el journal y la adjudicación física.
- **L-1 (W1, LOW tracked, owner W5)**: tras la adopción, W1 (sin journal) clasifica el
  estado «meta current + M ausente + backup» como `unknown`/`mixed`/`interrupted`. W2 es
  idempotente por comparación física de bytes, no por la clase W1; no se modificó W1.
- **L-2 (LOW tracked)**: sin cambios.
- `--todas` no autoselecciona (ambigüedad de múltiples targets).
