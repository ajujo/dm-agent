# VERIFICACIÓN W5 — Migración interrumpida + reanudación idempotente + mixed-schema (R1-06)

> Evidencia de implementación W5. **No commit, no stage.** Base:
> `41530f2753056b8272fb10b6071b2396c6dc1e04` (`main`, R1-06 W4 CLOSED AND COMMITTED).
> Contrato: `.scratch/r1-06-impl/w5/W5-CONTRACT.md`. Autoridad: PLAN R1-06 §5.1-§5.7/§6/§8-W5,
> ADJUDICACION D5/D6/D7, PLAN-FREEZE, LEGACY-MATRIX, TEST-GAP, cierres W0-W4.

---

## 1. Base y estado

```
git rev-parse HEAD        -> 41530f2753056b8272fb10b6071b2396c6dc1e04
git branch --show-current -> main
git diff --cached --stat  -> (vacío)  0 staged
```

Diff real (tracked + untracked W5):

```
M  src/dm_agent/estado/io.py          (+13: escribir_json_durable)
M  src/dm_agent/estado/migracion.py   (+791/-10: journal W5 + reanudación)
M  src/dm_agent/nucleo/arranque.py    (+58/-9: adjudicación read-only W5)
?? src/dm_agent/esquemas/migracion.py (JournalMigracion)
?? tests/test_migracion_interrumpida_r1_06.py
?? scripts/r1_06/ (escenarios_w5.py)
?? .scratch/r1-06-impl/w5/ (contrato + esta evidencia)
```

Sin `cli.py`, sin retirada de fallbacks FB-1/FB-2, sin W6/W7, sin `storage/` real tocado.

---

## 2. Contrato W5 (literal)

Objetivo (PLAN §8-W5): comportamiento definido ante crash en cada ventana; **adjudicación
física**; exactly-once; mixed-schema. `estado/migracion.py` (journal) + `nucleo/arranque.py`
(detección). Sin `mtime`; el journal **no** sustituye la inspección del disco. DoD: toda ventana
con acción determinista; retry idempotente; mixed-schema clasificado.

Reglas absolutas aplicadas: PHYSICAL > STALE JOURNAL; journal ≠ gameplay `U`; backup antes de
mutar; `U` R1-05 primero; no heuristic history; fail-closed; **W4-A1=A preservado** (startup
read-only).

---

## 3. Journal: schema, ruta, writer, durabilidad

- **Schema:** `src/dm_agent/esquemas/migracion.py` → `JournalMigracion` v1 con
  `version_journal` (gate estricto ==1), `migracion_id`, `campaign_id` (bound, nombre simple),
  `clase_origen`, `fase`, `backup_dir`, `backup_manifest_sha256`, `backup_verificado`,
  `artefactos: dict[str, EstadoArtefacto]`, `publicado`, `creado_en` (informativo),
  `motivo_fallo`. `extra="forbid"`.
- **Ruta exacta:** `storage/campañas/<c>/migracion/journal.json` (`ruta_journal`).
- **Writer único:** `estado/migracion.py` (`_publicar_journal` → `escribir_json_durable`).
  Guard `test_guard_journal_durable_writer_unico` (solo `estado/migracion.py` importa el
  writer durable) y `test_guard_journal_es_writer_de_migracion`.
- **Durabilidad:** `estado/io.py::escribir_json_durable` = `tmp + fsync(file) + os.replace +
  fsync_dir(parent)` (mismo primitive NK14 que el cierre W3 M-2). Un fallo de `fsync_dir` se
  propaga (nunca success falso); el journal queda adjudicable.

---

## 4. Fases y artefactos (vocabulario exacto del PLAN)

`FaseMigracion`: `AUSENTE`, `DETECTADO`, `BACKUP_PENDIENTE`, `BACKUP_VERIFICADO`, `ADOPTANDO`,
`ADOPTADO`, `RECONCILIANDO`, `APLICADO`, `PUBLICADO`, `DONE`, `FALLIDO_UNDECIDABLE`.

`EstadoArtefacto`: `INTENDED`, `PHYSICALLY_ABSENT`, `PHYSICALLY_PRESENT_VALID`,
`PHYSICALLY_PRESENT_INVALID`, `AMBIGUOUS`.

Artefactos adjudicados: `backup` (W0), `meta.json` (W2), `estado_partida.json` (W3),
`journal.json` (W5), selector (W2), `U` (R1-05, gate), eventos (byte-idénticos, no-touch).

---

## 5. Matriz fase × artefacto (materializada, data-driven)

`OutcomeMigracion`: `ALREADY_COMPLETE`, `RESUMABLE`, `ROLL_FORWARD`, `RESTORE_REQUIRED`,
`UNDECIDABLE`, `MIGRATION_REQUIRED`, `RECOVERY_REQUIRED`, `NOT_INTERRUPTED`.

| fase journal | backup físico | meta físico | M físico | U | outcome |
|---|---|---|---|---|---|
| (sin journal) L3 pristine | — | ausente | ausente | no | `MIGRATION_REQUIRED` |
| (sin journal) con backup/mixed | presente | ausente/parcial | — | no | `UNDECIDABLE` (no resumible) |
| (sin journal) con M | — | — | presente | no | `NOT_INTERRUPTED` |
| DETECTADO | ausente | ausente | ausente | no | `RESUMABLE` |
| BACKUP_PENDIENTE | válido | ausente | — | no | `ROLL_FORWARD` |
| BACKUP_PENDIENTE | inválido/tampered/ajeno | — | — | no | `RESTORE_REQUIRED` |
| BACKUP_VERIFICADO / ADOPTANDO | válido | válido | — | no | `ROLL_FORWARD` |
| BACKUP_VERIFICADO / ADOPTANDO | válido | ausente | — | no | `RESUMABLE` |
| ADOPTADO/RECONCILIANDO/APLICADO | — | válido | — | no | `ROLL_FORWARD` |
| ADOPTADO (journal adelantado) | — | ausente | — | no | `UNDECIDABLE` |
| PUBLICADO | — | válido | — | no | `ROLL_FORWARD` |
| DONE | — | válido | — | no | `ALREADY_COMPLETE` |
| DONE | — | ausente | — | no | `UNDECIDABLE` |
| FALLIDO_UNDECIDABLE | — | — | — | no | `UNDECIDABLE` (terminal) |
| cualquiera | — | — | — | **sí** | `RECOVERY_REQUIRED` (D6, U primero) |
| journal de otra campaña | — | — | — | no | `UNDECIDABLE` |
| journal corrupto / versión ≠1 | — | — | — | no | `ErrorJournal*` ⇒ fail-closed |

**Impossible combinations** (no previstas) ⇒ `UNDECIDABLE` fail-closed, sin nearest-match.

---

## 6. Physical > journal (prueba)

- `test_physical_outranks_stale_journal_backup_tampered`: journal `BACKUP_VERIFICADO` +
  backup tampered ⇒ `RESTORE_REQUIRED` (no `ROLL_FORWARD`).
- `test_physical_ahead_roll_forward_no_replay`: meta ya adoptado, journal `BACKUP_VERIFICADO`
  ⇒ `ROLL_FORWARD`; `adoptar_campaña_legacy` **no se invoca** (spy) y meta byte-idéntico.
- `test_journal_ahead_of_physical_undecidable`: journal `ADOPTADO`, meta ausente ⇒
  `UNDECIDABLE`; reanudar no muta.
- `test_matriz_tabla_fase_artefacto` (data-driven): la combinación física decide.

---

## 7. Interrupciones legales vs mixed ilegal

- **Legal (W2→W3):** journal con `migracion_id` + artefactos coherentes con la fase ⇒
  `ROLL_FORWARD`/`RESUMABLE`.
- **Ilegal (arbitrario):** sin journal (backup aislado) ⇒ `UNDECIDABLE`
  (`test_mixed_sin_journal_no_resumible`). No se convierte todo `MIXED_SCHEMA` en resumible.
- W1 `interrupted` (backup alone) resuelto desde el owner W5: backup aislado **no** basta.

---

## 8. Resume / restore / fail

`reanudar_migracion(raiz, campaña)` (identidad explícita):
- `ALREADY_COMPLETE` ⇒ no-op (sin writes salvo selector idempotente).
- `RECOVERY_REQUIRED` ⇒ `ErrorPendienteU` (U intacta, 0 meta).
- `UNDECIDABLE`/`RESTORE_REQUIRED`/`MIGRATION_REQUIRED`/`NOT_INTERRUPTED` ⇒
  `ErrorMigracionNoResumible` (0 mutación).
- `RESUMABLE`/`ROLL_FORWARD` ⇒ `_avanzar_hasta_done` step a step con postcondition física:
  `_asegurar_backup` (re-verifica en cada retry, reutiliza el backup existente, no segundo
  backup), `_asegurar_meta` (adopción idempotente; si ya está, no reescribe), `_asegurar_reconciliacion`
  (M condicional vía W3; L3 no publicable ⇒ completa sin M), `PUBLICADO` → `DONE`.
- **No blind replay:** postcondition física comprobada antes de cada efecto
  (`test_resume_desde_backup_pendiente_reutiliza_backup`, `test_physical_ahead_roll_forward_no_replay`).
- **Restore:** `RESTORE_REQUIRED` no auto-restaura (`test_restore_required_no_auto_restore`); la
  restauración es la operación administrativa W0 (`restaurar_backup`), no automática.
- **No second M writer/transform:** M se re-publica sólo vía W3 `transformar_estado_legacy`
  con el backup W5; L3 no fabrica M.

---

## 9. Crash windows / fault injection / hard-kill

- `scripts/r1_06/escenarios_w5.py` envuelve `_escribir_fase` y llama `ctx.ready()` antes de
  publicar la fase objetivo; el padre mata (SIGKILL real, harness R1-05, cero `subprocess` en
  `tests/**`).
- `test_hardkill_post_backup_resume_completa`: crash tras backup físico, journal
  `BACKUP_PENDIENTE`; restart reanuda a `DONE` sin segundo backup y con eventos byte-idénticos.
- `test_hardkill_post_meta_resume_completa`: crash tras `meta.json` físico, journal `ADOPTANDO`;
  restart completa.
- `test_journal_durabilidad_fault_dir_fsync`: fallo de `fsync_dir` se propaga; journal
  adjudicable. Cubre (a) before step, (b) after physical commit before journal advance,
  (c) journal advance/fsync incompleto.

---

## 10. Pending U (D6) y orden

- `adjudicar_migracion` y `reanudar_migracion` comprueban `U` física **primero**.
- `test_pending_u_precede_a_resume`: `U` intacta, 0 meta.
- `test_u_aparece_tras_journal_avanzado`: una `U` que aparece después no se ignora por snapshot
  stale del journal.

---

## 11. Backup binding / W2-W3 reuse

- `_estado_backup_fisico` exige `campaign_id` + `migracion_id` coincidentes y re-verifica el
  companion (W0 `leer_manifest_backup`/`clasificar_backup`). Backup ajeno/tampered ⇒
  `RESTORE_REQUIRED`; `test_backup_wrong_campaign_fail_closed`.
- `meta.json`: único writer `GestorEstado.escribir_meta_por_texto` vía `adoptar_campaña_legacy`
  (W2 reutilizado).
- `M`: `transformar_estado_legacy` (W3 reutilizado) con el manifest W5; no se duplica 15/15.

---

## 12. W4 integration (W4-A1=A preservado)

`reconciliar_arranque` sustituye el `DELEGATE_W5` ciego por adjudicación **read-only** W5 en el
caso `interrupted`/`mixed_schema`:
- `RESUMABLE`/`ROLL_FORWARD` ⇒ `MIGRATION_REQUIRED` accionable (resume admin).
- `RESTORE_REQUIRED`/`RECOVERY_REQUIRED` ⇒ `RECOVERY_REQUIRED`.
- `UNDECIDABLE` ⇒ `UNDECIDABLE`; journal inválido ⇒ `UNDECIDABLE`.
- `ALREADY_COMPLETE`/`NOT_INTERRUPTED` ⇒ `DELEGATE_W5` (contrato W4 conservado).
Sin mutación en startup; 0 sesión/gameplay. `test_startup_interrumpido_bloquea_sin_mutar`,
`test_startup_journal_done_delegate_w5`, `test_startup_corrupt_journal_undecidable`,
`test_startup_no_crea_journal`. W4 focal **21 passed**.

---

## 13. Pristine L3 (plan risk)

`test_l3_pristine_no_es_migracion_interrumpida`: sin journal ⇒ `MIGRATION_REQUIRED`, no se crea
journal, `reanudar` no-op falla cerrado. **No** se inventan los 13 campos de L3; no se añade
vía de continuidad. PLAN RISK W4 sigue **TRACKED / NOT SOLVED**.

---

## 14. Storage real (read-only)

```
BEFORE files=49 sha256=76a286bffde94eb45fd22ff37a449d30ad1b13fea8032370a6260c21144e5781
campana_bench_a  journal=None W5=MIGRATION_REQUIRED W4=MIGRATION_REQUIRED GAMEPLAY=NO
campana_demo     journal=None W5=MIGRATION_REQUIRED W4=MIGRATION_REQUIRED GAMEPLAY=NO
campana_qa_turno journal=None W5=MIGRATION_REQUIRED W4=MIGRATION_REQUIRED GAMEPLAY=NO
campana_tyr      journal=None W5=MIGRATION_REQUIRED W4=MIGRATION_REQUIRED GAMEPLAY=NO
AFTER  files=49 sha256=76a286bffde94eb45fd22ff37a449d30ad1b13fea8032370a6260c21144e5781
UNCHANGED: True   (0 journal creado)
```

---

## 15. Sensibilidades (copia aislada `/tmp/w5sens`, repo intacto)

| # | neutralización | test | resultado |
|---|---|---|---|
| 1 | ignorar backup inválido (trust journal) | `test_physical_outranks_stale_journal_backup_tampered` | **RED** |
| 2 | replay backup sin postcondition física | `test_resume_desde_backup_pendiente_reutiliza_backup` | **RED** |
| 3 | omitir chequeo de `U` | `test_pending_u_precede_a_resume` | **RED** |
| 4 | L3 pristine sin rama | `test_l3_pristine_no_es_migracion_interrumpida` | **RED** |
| 5 | omitir wrong-target | `test_wrong_campaign_journal_no_se_aplica` | **RED** |
| 6 | omitir `fsync_dir` del journal | `test_journal_durabilidad_fault_dir_fsync` | **RED** |
| 7 | replay stale-journal (sin physical-ahead) | `test_physical_ahead_roll_forward_no_replay` | **RED** |

Todas restauradas; repo byte-idéntico (las mutaciones se hicieron en copia `/tmp`).

---

## 16. Guards

- `test_guard_journal_durable_writer_unico`: solo `estado/migracion.py` importa el writer
  durable del journal (AST).
- `test_guard_journal_es_writer_de_migracion`: `escribir_journal` definido solo en el owner W5.
- `estado/io.py` sigue siendo el único dueño del primitive atómico (R4 audit verde; sin ampliar
  `ALLOWLIST_PRIMITIVOS`).
- Sin allowlists amplias; sin segundo writer de `meta.json`; sin eventos gameplay.

---

## 17. Gates (reales)

| gate | resultado |
|---|---|
| W0 `test_backup_r1_06.py` | **23 passed** |
| W1 `test_migracion_deteccion_r1_06.py` | **38 passed** |
| W2 `test_migracion_r1_06.py` | **39 passed** |
| W3 `test_migracion_transforms_r1_06.py` | **44 passed** |
| W4 `test_arranque_reconciliacion_r1_06.py` | **21 passed** |
| **W5 `test_migracion_interrumpida_r1_06.py`** | **71 passed** (56 pre-corrección + 15 F1/F2/F3) |
| `test_arranque_precedencia.py` | **15 passed** |
| `test_arranque_crash.py` / `test_arranque_producto_e2e.py` | 12 / 11 passed |
| guards `test_auditoria_rutas_mutacion.py` + `test_auditoria_guards_r1_05.py` | **95 passed** |
| R1-05 crash (`test_commit_crash.py` + `test_e2e_crash_matrix.py`) | **33 passed** |
| R1-05 conformance `test_conformance_r1_05.py` | **128 passed** |
| full `pytest -q` | **3586 passed** (baseline pre-corrección 3571 + 15 F1/F2/F3) |
| `ruff check src tests scripts` | All checks passed |
| `ruff format --check src tests scripts` | 316 files already formatted |
| `mypy src/dm_agent` | Success (97 files) |
| `check_perfil` / `check_linea_base` | ✓ / ✓ |
| staged | **0** |

---

## 18. Diff

```
M  src/dm_agent/estado/io.py          (+13)
M  src/dm_agent/estado/migracion.py   (+791/-10)
M  src/dm_agent/nucleo/arranque.py    (+58/-9)
?? src/dm_agent/esquemas/migracion.py
?? tests/test_migracion_interrumpida_r1_06.py
?? scripts/r1_06/escenarios_w5.py
```

---

## CHECKLIST

```
JOURNAL:                         ADMIN ONLY
GAMEPLAY U:                      SEPARATE
PHYSICAL STATE OUTRANKS JOURNAL: PROVEN
JOURNAL IDENTITY:                BOUND
JOURNAL DURABLE:                 YES (tmp+fsync+replace+fsync_dir)
MATRIX:                          EXHAUSTIVE + CLOSED-WORLD (adjudicadores explícitos; F1)
STALE JOURNAL:                   ADJUDICATED
PHYSICAL AHEAD:                  ROLL_FORWARD
JOURNAL AHEAD:                   UNDECIDABLE
PENDING U:                       R1-05 FIRST
BACKUP:                          REQUIRED/BOUND/RE-VERIFIED + CW2 RETRY (F2)
META:                            W2 REUSED
M:                               W3 REUSED
W3-I1=A:                         PRESERVED
EVENTS:                          BYTE-IDENTICAL
RESUME:                          IDEMPOTENT
RESTORE:                         W0 REUSED (no auto)
WRONG TARGET:                    BLOCKED
ARBITRARY MIXED:                 FAIL-CLOSED
PRISTINE L3:                     NOT INTERRUPTED
REAL STORAGE:                    UNTOUCHED
W4-A1:                           A PRESERVED
W6-W7:                           ABSENT
STAGED:                          0
```

---

## Corrección de cierre (parent, 2026-10-05)

- Se elimina `scripts/r1_06/__init__.py` (fichero vacío redundante: `scripts/` es namespace
  package y `scripts.r1_06.escenarios_w5` importa sin marcador; AGENTS §15 prohíbe ficheros vacíos
  decorativos). `scripts/r1_06/escenarios_w5.py` intacto. W5 focal **56 passed** tras la retirada.
- Sin cambios de producto ni de tests en esta corrección.

---

## Corrección F1-F2-F3 (Sol W5 review, rechazo — ronda 1)

> Ver detalle completo en `CORRECCION-W5-F1-F2-F3.md`. `VERIFICACION-SOL-W5.md` no se edita.

- **F1 (matriz no exhaustiva) — CLOSED.** La adjudicación pasa de if/elif con catch-all a una
  **matriz closed-world** `_ADJUDICADORES: dict[FaseMigracion, ...]` (una entrada por fase §5.2),
  `assert` de import `set(_ADJUDICADORES) == set(FaseMigracion)` y `fases_adjudicadas()`. Se
  elimina el default `UNDECIDABLE` para fases normativas. Tests: `test_f1_fases_normativas_adjudicadas`
  + filas `RECONCILIANDO`/`APLICADO`/`ADOPTANDO` en `test_matriz_tabla_fase_artefacto`. Sensibilidad:
  quitar `RECONCILIANDO` o `APLICADO` ⇒ import/collection ERROR; con el `assert` neutralizado, el
  test F1 falla.
- **F2 (CW2 backup parcial) — CLOSED.** `_estado_backup_fisico` distingue **residuo sin
  `manifest.json` publicado** (⇒ `PHYSICALLY_ABSENT`, descartable/reintentable por W0 `crear_backup`)
  de **backup publicado inválido/tampered/ajeno** (⇒ `PHYSICALLY_PRESENT_INVALID`, fail-closed).
  Crash point real nuevo `cw2_backup_parcial` en `scripts/r1_06/escenarios_w5.py`. Tests:
  `test_f2_residuo_sin_manifest_es_resumable_no_restore`,
  `test_f2_backup_publicado_fichero_perdido_sigue_invalid`,
  `test_hardkill_cw2_backup_parcial_resume_recrea`. Sensibilidad: clasificar el residuo como
  INVALID ⇒ 3 RED.
- **F3 (meta current sin preimage) — CLOSED.** En `DETECTADO`/`BACKUP_PENDIENTE`, `meta.json`
  `PRESENT_VALID` sin backup `VALID` ⇒ `UNDECIDABLE` (mixed-schema), sin crear backup
  post-adopción. Tests: `test_f3_ausente_current_meta_sin_backup_fail_closed`,
  `test_f3_detectado_current_meta_sin_backup_fail_closed`,
  `test_f3_legal_w2_w3_interruption_resumable`, `test_f3_current_meta_preimage_backup_roll_forward`,
  `test_f2_f3_residuo_parcial_no_es_preimage`. Sensibilidad: mixed→RESUMABLE ⇒ 2 RED.
- **F4 (LOW) — TRACKED, sin corregir.** `BACKUP_VERIFICADO`/`ADOPTANDO` con `meta` válido sigue
  devolviendo `ROLL_FORWARD` sin exigir backup (reproducido); F1/F2/F3 no lo modifican.
- Gates post-corrección: W5 **71**; full **3586**; W0-W4 y R1-05 startup/crash/guards/conformance
  sin regresión; ruff/format/mypy/check_perfil/check_linea_base verdes; 0 staged; `storage/` real
  intacto (49 ficheros, 0 journals).
