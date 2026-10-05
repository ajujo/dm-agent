# VERIFICACIÓN SOL W5 — R1-06 (migración interrumpida + journal + adjudicación física + resume)

> **Reviewer adversarial independiente.** Review only. No se modificó producto, tests ni
> evidencia. Todas las sensibilidades se ejecutaron sobre copia temporal del árbol y se
> restauraron byte a byte (`diff -q` limpio, `git diff --stat` idéntico al inicio).
> Modelo: GPT-5.6 Sol, thinking high, contexto fresco.
>
> **Veredicto: RECHAZAR W5 — 3 Moderate / 1 Low.**
> La reconstrucción desde el PLAN no casa con la implementación en la matriz fase × artefacto
> (fila `AUSENTE/DETECTADO` con `current`), en la recuperación de la ventana CW2 (backup parcial)
> y en la exhaustividad/cobertura de la matriz.

---

## 0 — PREFLIGHT

```
git rev-parse HEAD        -> 41530f2753056b8272fb10b6071b2396c6dc1e04   ✔
git branch --show-current -> main                                        ✔
git status --short        -> W5 sin trackear + M en io.py/migracion.py/arranque.py; sin staged
git diff --cached --stat  -> (vacío)  0 staged                           ✔
```

`storage/` real: 49 ficheros, 0 `journal.json`, 0 selector, `git status storage/` vacío.
Sin tocar. ✔

## 1 — DIFF BOUNDARY

```
M  src/dm_agent/estado/io.py          (+13)
M  src/dm_agent/estado/migracion.py   (+791/-10)
M  src/dm_agent/nucleo/arranque.py    (+58/-9)
?? src/dm_agent/esquemas/migracion.py
?? tests/test_migracion_interrumpida_r1_06.py
?? scripts/r1_06/escenarios_w5.py
?? .scratch/r1-06-impl/w5/
```

Confirmado: **sin** `cli.py`, **sin** `bucle.py`, **sin** `resolucion_campana.py`, **sin**
retirada de fallbacks, **sin** W6/W7. `campaña_activa`/`Sesion.ultima` siguen presentes. ✔

## 2 — PHASE SET (reconstruido del PLAN §5.2)

Literal del PLAN: `AUSENTE`, `DETECTADO`, `BACKUP_PENDIENTE`, `BACKUP_VERIFICADO`, `ADOPTANDO`,
`ADOPTADO`, `RECONCILIANDO`, `APLICADO`, `PUBLICADO`, `DONE`, `FALLIDO_UNDECIDABLE`.
`FaseMigracion` (StrEnum) coincide **exactamente** y `test_schema_fases_exactas` protege igualdad
de conjunto, no sólo count. **PHASE SET: EXACT.** ✔

## 3 — ARTIFACT VERDICTS (PLAN §5.5)

`INTENDED`, `PHYSICALLY_ABSENT`, `PHYSICALLY_PRESENT_VALID`, `PHYSICALLY_PRESENT_INVALID`,
`AMBIGUOUS`. `EstadoArtefacto` coincide literal; `test_schema_artefactos_exactos` protege
igualdad. Semántica respetada (`INTENDED` en journal al iniciar adopción; `VALID` para
meta/backup/M). **ARTIFACT VERDICTS: EXACT.** ✔

## 4 — ARTIFACT SET + POSTCONDITIONS

Artefactos inspeccionados por W5: `backup` (W0: `manifest.json` + `manifest.sha256` + `files/`),
`meta.json` (W2), `estado_partida.json` (`M`, W3), `journal.json` (W5), selector (W2),
`eventos.jsonl` (R1-05, read-only), `U` (gate D6), legacy sources.

- `backup`: `_estado_backup_fisico` re-lee manifest, comprueba `campaign_id`/`migracion_id`
  (binding real) y re-verifica hashes/companion vía `clasificar_backup`/`leer_manifest_backup`.
  No es `exists()`. ✔
- `meta.json`: `resultado_si_ya_registrada` compara **bytes exactos** contra el texto derivado;
  conflicto ⇒ `PRESENT_INVALID`. No es `exists()`. ✔
- `M`: `_estado_m_fisico` usa `diagnosticar_storage`; `corrupto`/`registro_corrupto` ⇒ `INVALID`.
  **No** valida que `M` sea la salida esperada de la transform (ver OBS-2). Parcial.
- `journal`: gate de `version_journal`, `extra=forbid`, `campaign_id` simple y bound. ✔

## 5 — MATRIX PARITY (PLAN §5.6 vs implementación)

| macrofila PLAN | física esperada | acción PLAN | implementación (adjudicar) |
|---|---|---|---|
| AUSENTE/DETECTADO | meta legacy, **hay current ⇒ mixed** | fail-closed/mixed | `backup VALID`→ROLL_FORWARD; else RESUMABLE. **NO mira `meta`.** ← **F3** |
| BACKUP_* | coherente **si backup existe** | resume/verify | `meta VALID`→ROLL_FORWARD; else RESUMABLE. No exige backup. ← OBS-1 |
| ADOPTANDO/ADOPTADO | meta current | roll-forward | cubierto |
| RECONCILIANDO/APLICADO | meta current, M v2/ausente | roll-forward | cubierto en código (línea 553), **sin test** ← **F1** |
| PUBLICADO/DONE | current | done/roll-forward | cubierto |
| FALLIDO_UNDECIDABLE | terminal | fail-closed | cubierto (lectura) |
| BACKUP parcial (W0 CW2) | descartable + reintento | retry | `PRESENT_INVALID`⇒RESTORE_REQUIRED ← **F2** |

## 6 — EXHAUSTIVENESS (ataque real)

`test_matriz_tabla_fase_artefacto` es data-driven, pero **no** contiene ninguna fila con
`RECONCILIANDO` ni `APLICADO`; en todo `tests/` esas fases sólo aparecen como strings en
`test_schema_fases_exactas`.

**Sensibilidad de fila (task §7/§12):** se eliminaron temporalmente `RECONCILIANDO` y `APLICADO`
de `migracion.py:553-557` (dejando sólo `ADOPTADO`). Resultado: **`56 passed`** — ninguna row
load-bearing se puso roja. El `_res(UNDECIDABLE, "combinación de fase no prevista")` de la línea
578 actúa de **catch-all** y enmascara la omisión, exactamente el modo de fallo que la task
prohíbe. **MATRIZ: GAP.**

## 7/8/9/10/11 — PHYSICAL > JOURNAL, PHYSICAL AHEAD, DIR FSYNC

- **S1 trust-journal:** forzar `meta`/`backup` a `PRESENT_VALID` →
  **11 failed** (incl. `test_matriz_adoptado_sin_meta_undecidable`, `test_backup_wrong_campaign_fail_closed`,
  `test_restore_required_no_auto_restore`). RED. ✔
- **S2 replay:** anular el early-return de `_asegurar_meta` cuando `meta` ya es válido →
  **4 failed** incl. `test_physical_ahead_roll_forward_no_replay` (spy `adoptar_campaña_legacy`
  detecta la llamada) y `test_resume_idempotente_bytes_estables`. RED. ✔
- **Physical ahead:** `test_physical_ahead_roll_forward_no_replay` verifica 0 llamadas al writer
  de adopción. `test_resume_desde_backup_pendiente_reutiliza_backup` verifica 0 llamadas a
  `crear_backup`. **NO REPLAY: 0.** ✔
- **S6 dir-fsync:** quitar `fsync_dir` de `escribir_json_durable` →
  `test_journal_durabilidad_fault_dir_fsync` RED. ✔
- **Fault real:** `fsync_dir` falla tras `replace` ⇒ `OSError` se propaga, no hay success falso y
  el journal queda adjudicable (test verde). ✔

## 12/13 — JOURNAL AHEAD

Para `ADOPTADO/RECONCILIANDO/APLICADO` con `meta` ausente/ inválido ⇒ `UNDECIDABLE`
(fail-closed). Dado que el orden del PLAN es **artefacto físico antes de avanzar el journal**
(§5.5), un journal adelantado es estado incoherente; colapsarlo a `UNDECIDABLE` es **SOUND**.
Sensibilidad S7 (cambiar esa fila por `RESUMABLE`) → **2 failed**. RED. ✔

## 14/15/16/17 — POSTCONDICIÓN, SCHEMA, `creado_en`, TIME HEURISTICS

- `meta`/`backup` se validan por contenido/hash/schema/binding, no por `exists()`. ✔
- `JournalMigracion` v1: `version_journal` strict (`≠1` fail-closed), `extra=forbid`,
  `campaign_id` simple/bound, fase del enum. Sin defaults load-bearing silenciosos
  (`backup_verificado=False`, `artefactos={}`, `publicado=False` son explícitos y fail-closed).
- `creado_en`: sólo se **escribe** (`migracion.py:598`); **nunca** se lee para ordering/identidad/
  latest/recovery/adjudicación. Cambiarlo no altera ninguna decisión. **INFORMATIVE ONLY.** ✔
- Sin `mtime`/`ctime`/datetime sorting/latest/newest en W5 (sólo un comentario en `:341`). ✔

## 18/19/20/21 — IDENTIDAD, WRONG TARGET, PATH, WRITER ÚNICO

- `journal.campaign_id != campaign_id` ⇒ `UNDECIDABLE`; `escribir_journal` lo re-rechaza.
  Sensibilidad S5 → `test_wrong_campaign_journal_no_se_aplica` RED. ✔
- Path exacto `storage/campañas/<c>/migracion/journal.json`. ✔
- **Un único writer:** `estado/migracion.py` → `estado/io.py::escribir_json_durable`.
  Guard AST (`test_guard_journal_durable_writer_unico`) exige que sólo `estado/migracion.py`
  importe el primitive; `test_guard_journal_es_writer_de_migracion` exige un único
  `def escribir_journal`. **SINGLE.** ✔

## 22/23/24/25 — PRIMITIVE IO

`escribir_json_durable` = `_escribir_json_atomico` (tmp en el mismo dir + `fsync(file)` +
`os.replace`) + `fsync_dir(parent)`. No hay success antes del `fsync_dir`; el fallo de
`fsync_dir` propaga. Callers del primitive en todo el árbol: **sólo `estado/migracion.py`**
(guard). No amplía `PRIMITIVOS_ATOMICOS` ni la superficie de forma observable. ✔

## 26/27/28/29/30/31/32 — JOURNAL CORRUPTO/VERSIÓN/EXTRA/TERMINAL/RETENCIÓN/DONE

- Corrupto/symlink/JSON inválido ⇒ `ErrorJournalCorrupto` fail-closed (no ignora, no borra, no
  inicia otra). ✔
- `version_journal != 1` ⇒ `ErrorJournalVersionDesconocida`; no parsea como v1. ✔
- Campo extra ⇒ `ValidationError` (`extra=forbid`). ✔
- `FALLIDO_UNDECIDABLE`: es terminal de lectura; **nunca lo escribe el producto** (ver OBS-4).
- Retención: el journal permanece tras `DONE`; el PLAN no exige borrado. ✔
- `DONE` rerun: `ALREADY_COMPLETE` ⇒ no-op; 0 backup, 0 meta, 0 M, 0 journal rewrite
  (`test_done_rerun_noop`). ✔ (el selector sólo se publica si S0, autorizado por §5.3 regla 2).

## 33/34 — FRESH MIGRATION JOURNALIZED

Se siguió el flujo productivo real: `migrar-storage --campaña A` → `cli.main` →
`migrar_campaña_legacy` → journal `DETECTADO`→`BACKUP_PENDIENTE`→`crear_backup`→`BACKUP_VERIFICADO`
→`ADOPTANDO`→`adoptar_campaña_legacy`→`ADOPTADO`→`RECONCILIANDO`→`APLICADO`→`PUBLICADO`→`DONE`.
Una migración fresca **pasa por el journal W5** en todos los puntos. ✔
El journal nace **antes** del backup (`DETECTADO`/`BACKUP_PENDIENTE`), que es el orden del PLAN
§5.2; y el backup incluye `migracion/journal.json` (evidencia, no destructivo). ✔

## 35/36/37/38/39 — BACKUP

- Re-verificación: `_estado_backup_fisico` recomputa hashes y companion en cada adjudicación;
  `_asegurar_backup` vuelve a llamar `verificar_backup`. Tamper → `RESTORE_REQUIRED`; wrong
  campaign → fail-closed. Sensibilidad `test_physical_outranks_stale_journal_backup_tampered` /
  `test_backup_wrong_campaign_fail_closed` RED al neutralizar. ✔
- **Ventana CW2 (parcial):** ver **F2**.

## 40/41 — W0 RESTORE

`RESTORE_REQUIRED` no se confunde con `UNDECIDABLE`/`RESUMABLE`/`MIGRATION_REQUIRED`; el restore
es **manual** (no auto), conforme a PLAN §6 y D5. `test_restore_required_no_auto_restore` verde.
**PASS.** ✔

## 42/43/44 — PENDING U

`adjudicar_migracion` consulta `U` física **antes** del journal (`exists() or is_symlink()`), y
`migrar_campaña_legacy` lo re-chequea antes de mutar. S3a (fresh path) → `test_skip_u_no_migra`
RED; S3b (resume path) → 2 RED. Malformed U (dir/symlink) cuentan como presentes. ✔

## 45/46/47/48 — W2/W3 REUSE

- `meta`: `_asegurar_meta` → `adoptar_campaña_legacy` (W2), que delega en el writer único
  `escribir_meta_por_texto`. No hay segundo writer. ✔
- `M`: `_resolver_m` → `transformar_estado_legacy` (W3). No se copia la lógica 15/15. ✔
- W3-I1=A preservado (no se toca `migracion_transforms.py`). ✔
- El journal **no** se usa como evidencia de M: `_resolver_m` no lee `journal`. ✔ (sin test
  explícito → OBS-3).

## 49/50/51/52/53/54/55 — PRISTINE L3, LEGAL vs ARBITRARY MIXED

- Pristine L3 sin backup → `MIGRATION_REQUIRED` (no crea journal). ✔
- Pristine L3 + backup aislado (probado) → `MIGRATION_REQUIRED`; backup solo **no** basta. ✔
  (`test_mixed_sin_journal_no_resumible` y probe directo).
- Interrupción legal W2→W3 (`BACKUP_VERIFICADO`/`ADOPTANDO` + meta + `U` ausente) → `RESUMABLE`/
  `ROLL_FORWARD` y resume idempotente. ✔
- Backup + meta sin journal → `UNDECIDABLE` fail-closed, sin nearest-match. ✔
- S4 (pristine L3 como interrumpido) → RED. ✔

## 56/57/58/59/60/61 — STALE JOURNAL, IDEMPOTENCIA, REPLAY

- Journal atrás + artefacto válido → ROLL_FORWARD sin replay (S2). ✔
- Journal atrás + artefacto inválido → `RESTORE_REQUIRED`/fail-closed. ✔
- Journal adelantado → `UNDECIDABLE` (S7). ✔
- Resume repetido: bytes estables (`test_resume_idempotente_bytes_estables`), sin doble backup,
  sin duplicar meta/M/eventos. ✔
- S2 replay → 0 llamadas al writer. ✔

## 62 — EVENTS

`eventos.jsonl` byte-idéntico en la migración fresca (`test_migracion_fresca_eventos_byte_identico`)
y en las dos hard-kill. W5 no importa ningún writer de eventos. En el resto de ramas la
propiedad se sigue por ausencia de imports, pero sólo hay aserción explícita en una rama
(OBS-5). **BYTE-IDENTICAL en las ramas asertadas.**

## 63 — R1-05 FROZEN

`migracion.py`/`arranque.py` no importan `TurnoPendiente`, `effect_seq`, proofs ni
`ConfirmedEventAnchor`. `git diff` confirma 0 cambios semánticos R1-05. ✔

## 64/65/66/67/68 — HARD-KILL

`scripts/r1_06/escenarios_w5.py` envuelve `mig._escribir_fase` y llama `ctx.ready()` **antes** de
publicar la fase objetivo, sobre `mig.migrar_campaña_legacy` real (flujo productivo, no estado
fabricado). Kill points: `post_backup_pre_journal_verificado` (journal `BACKUP_PENDIENTE`, backup
físico VERIFIED) y `post_meta_pre_journal_adoptado` (journal `ADOPTANDO`, meta físico). Ambos
cubren *artifact before journal* y resumen a `DONE`. ✔
Cobertura parcial: no hay kill point dentro de `crear_backup` (CW2) ni en la publicación
tmp/fsync/replace del journal. Ver F2/OBS-6.

## 69/70/71/72/73/74/75 — STARTUP / COMPLETE

- Startup read-only: `reconciliar_arranque` no muta (tests de firma). `RESUMABLE`/`ROLL_FORWARD`
  → `MIGRATION_REQUIRED`; `RESTORE`/`RECOVERY` → fail-closed; `DONE` con M ausente →
  `DELEGATE_W5`. S9 (delegar a `READY`) → `test_startup_journal_done_delegate_w5` RED. ✔
- Campaña físicamente current con M current: W1 la clasifica `L1_CURRENT_CLEAN` y **no** entra al
  bloque W5 ⇒ arranca sin consultar el journal (physical > journal). Correcto.
- W4-A1=A intacta; el resume mutador queda en el entry point administrativo. ✔

## 76/77/78 — ADMIN ENTRYPOINT / UX

`cli.main` intercepta `migrar-storage` antes del resolver; `--campaña` reanuda una migración no
`DONE` automáticamente. Sin flags inventados (`--resume`/`--recover` no existen). Errores
operativos → mensaje + exit 2, sin traceback. `test_cli_migrar_storage_reanuda_interrumpida`
verde. ✔

## 79/80/81/82/83 — CROSS-CAMPAIGN, SYMLINK, TRAVERSAL, RESIDUO

- Aislamiento: `test_aislamiento_migrar_a_no_toca_b`. ✔
- `campaign_id` validado por `diagnosticar_storage` → `_validar_campana_id` (nombre simple) antes
  de `leer_journal` en el entry productivo; journal con `campaign_id` ajeno fail-closed.
  `ruta_journal`/`reanudar_migracion` no revalidan por sí mismos (reuse upstream). ✔
- Journal/residuo `.tmp`: `_escribir_json_atomico` limpia el tmp en fallo; no hay selección
  `latest-wins`. ✔

## 84/85/86/87/88 — GUARDS, CALLERS, R1-05, W6/W7

- Guard AST de writer único + guard de `escribir_json_durable`. No hay allowlists amplias.
  El primitive no da bypass silencioso (callers: sólo `migracion.py`). ✔
- R1-05 frozen; W6/W7 ausentes (`campaña_activa`/`Sesion.ultima` presentes). ✔

## 89/90 — STORAGE REAL

49 ficheros, 0 journals, 0 selector, fingerprint sin cambios. Las 4 campañas reales:
`journal=None`, W5=`MIGRATION_REQUIRED`, W4=`MIGRATION_REQUIRED`, gameplay=NO. Pristine L3, no
resumible. ✔

## 91/92/93 — TEST QUALITY

- Hay tests reales de flujo productivo (fresca + 2 hard-kill), no sólo fixtures sintéticos de
  `journal.json`/`meta.json`/`M`. **No** es synthetic-only. ✔
- Matriz data-driven con outcome exacto por fila. Pero **incompleta** (F1).
- Guard AST real (no tautología). Sensibilidades load-bearing presentes y rojas.

## 94/95/96/97 — SENSITIVITIES (registro real)

| # | sensibilidad | test RED | resultado |
|---|---|---|---|
| 1 | trust-journal | 11 tests | RED ✔ |
| 2 | replay (adopción) | `test_physical_ahead_roll_forward_no_replay` +3 | RED ✔ |
| 3 | skip-U fresh | `test_skip_u_no_migra` | RED ✔ |
| 4 | skip-U resume | `test_pending_u_precede_a_resume`, `test_u_aparece_tras_journal_avanzado` | RED ✔ |
| 5 | pristine-L3 interrumpido | `test_l3_pristine_no_es_migracion_interrumpida` | RED ✔ |
| 6 | wrong-target | `test_wrong_campaign_journal_no_se_aplica` | RED ✔ |
| 7 | no-dir-fsync | `test_journal_durabilidad_fault_dir_fsync` | RED ✔ |
| + | complete startup contrario | `test_startup_journal_done_delegate_w5` | RED ✔ |
| + | journal-ahead → RESUME | `test_matriz_adoptado_sin_meta_undecidable` +1 | RED ✔ |
| + | physical-ahead conflict → VALID | 3 tests backup | RED ✔ |
| + | **quitar RECONCILIANDO/APLICADO** | **ninguno** | **GREEN ✘** |

## 98-108 — GATES (medidos)

| gate | real |
|---|---|
| W0 `test_backup_r1_06.py` | 23 passed |
| W1 `test_migracion_deteccion_r1_06.py` | 38 passed |
| W2 `test_migracion_r1_06.py` | 39 passed |
| W3 `test_migracion_transforms_r1_06.py` | 44 passed |
| W4 `test_arranque_reconciliacion_r1_06.py` | 21 passed |
| **W5 `test_migracion_interrumpida_r1_06.py`** | **56 passed** |
| `test_arranque_precedencia.py` | 15 passed |
| startup/binding (`arranque_precedencia` 15 + `arranque_crash` 12 + `arranque_producto_e2e` 11) | 38 passed |
| guards (`auditoria_rutas_mutacion` 70 + `auditoria_guards_r1_05` 25) | 95 passed |
| R1-05 crash (`commit_crash` 11 + `e2e_crash_matrix` 22) | 33 passed |
| R1-05 conformance | 128 passed |
| **full `pytest -q`** | **3571 passed** |

## 109/110 — QUALITY / STAGED

`ruff check src tests scripts` → All checks passed. `ruff format --check` → 315 files already
formatted (W5 afirma 316; diferencia de conteo de ficheros, no de bytes). `mypy src/dm_agent` →
Success (97 files). `check_perfil` ✓, `check_linea_base` ✓.
**0 staged. storage fingerprint unchanged.**

---

# FINDINGS

## F1 — MODERATE — Matriz fase × artefacto no exhaustiva: `RECONCILIANDO`/`APLICADO` sin protección load-bearing

- **Autoridad:** PLAN §5.6 (la tabla incluye la macrofila `RECONCILIANDO/APLICADO`); task §6/§7/§92;
  W5-CONTRACT §6 (“W5 materializa la matriz exhaustiva”).
- **Ficheros:** `src/dm_agent/estado/migracion.py:553-557`; `tests/test_migracion_interrumpida_r1_06.py`
  (`test_matriz_tabla_fase_artefacto`, sin filas `RECONCILIANDO`/`APLICADO`).
- **Reproducción:** en copia aislada, eliminar `FaseMigracion.RECONCILIANDO` y
  `FaseMigracion.APLICADO` del tuple de la línea 553. Ejecutar
  `pytest tests/test_migracion_interrumpida_r1_06.py -q`.
- **Estado del journal:** `RECONCILIANDO` o `APLICADO` (fases reales que el propio
  `migrar_campaña_legacy` escribe en `migracion.py:797`).
- **Estado físico:** `meta.json` current válido.
- **Esperado:** test RED por adjudicación faltante (la fila es load-bearing).
- **Actual:** **56 passed**. El fallback `_res(OutcomeMigracion.UNDECIDABLE, "combinación de fase
  no prevista")` (`:577-579`, marcado `# pragma: no cover - cubierto por igualdad de enum`)
  absorbe las dos fases y mantiene todo verde.
- **Impacto:** la matriz no es exacta+exhaustiva; una regresión que colapse `RECONCILIANDO`/
  `APLICADO` a `UNDECIDABLE` pasaría desapercibida. `test_schema_fases_exactas` sólo protege el
  enum, no la adjudicación.
- **Corrección mínima:** añadir a `test_matriz_tabla_fase_artefacto` las filas
  `(RECONCILIANDO, meta válido → ROLL_FORWARD)` y `(APLICADO, meta válido → ROLL_FORWARD)`, y un
  caso `meta` ausente → `UNDECIDABLE`; retirar o corregir el `pragma: no cover` del default.

## F2 — MODERATE — Ventana CW2: backup parcial no es descartable/reintentable

- **Autoridad:** PLAN §8-W0 (“`Crash windows: CW2 (backup parcial = descartable); reintento`”),
  §5.2, §6 (“ENOSPC ⇒ source intacto; journal interpretable; restart seguro”), DoD W5 (“toda
  ventana tiene acción determinista; retry idempotente”).
- **Ficheros:** `src/dm_agent/estado/migracion.py:335-360` (`_estado_backup_fisico`) y `:655-658`
  (`_asegurar_backup`).
- **Reproducción:** campaña L3; escribir journal `BACKUP_PENDIENTE` (`migracion_id="m1"`); crear
  residuo parcial `_backups/<c>/m1/files/…` **sin** `manifest.json` (simula hard-kill dentro de
  `crear_backup`); llamar `adjudicar_migracion` y luego `migrar_campaña_legacy`.
- **Estado del journal:** `BACKUP_PENDIENTE`.
- **Estado físico:** directorio de backup con copias parciales y sin manifest.
- **Esperado (PLAN):** residuo parcial descartable ⇒ `RESUMABLE`; el retry descarta y recrea el
  backup (`crear_backup` ya sabe descartar residuos sin manifest).
- **Actual:** `adjudicar` → `RESTORE_REQUIRED`; `migrar_campaña_legacy` →
  `ErrorMigracionNoResumible("backup inválido, tampered o de otra migración…")`. Un backup a
  medias se trata igual que uno manipulado. Igual con manifest `COMPLETE` y un fichero perdido.
- **Impacto:** un corte real (SIGKILL/pérdida de energía) durante la copia deja la migración **no
  reanudable** por el producto; exige intervención manual (`rm` del residuo) incompatible con
  “reintento”. Rompe la recuperación automática de una ventana de crash explícita del PLAN.
- **Corrección mínima:** en `_asegurar_backup`/adjudicación, distinguir el residuo parcial
  (`EstadoBackup.CREATED`/sin manifest, o hash mismatch con `completo=False`) del backup
  tampered/ajeno: descartar (`_descartar_backup_parcial`, ya existente en W0) y recrear;
  reservar `RESTORE_REQUIRED` para backup ajeno, symlink, o manipulado ya VERIFIED/COMPLETE.

## F3 — MODERATE — Fila `AUSENTE/DETECTADO` con `meta.json` current no se clasifica mixed-schema

- **Autoridad:** PLAN §5.6 (“`AUSENTE/DETECTADO` | `meta.json`: legacy (sin current) | … | si no
  casa: **hay current ⇒ mixed-schema**”); ADJUDICACION D9/M-6; W5-CONTRACT §6.
- **Ficheros:** `src/dm_agent/estado/migracion.py:531-540` (no consulta `meta` en
  `DETECTADO`/`BACKUP_PENDIENTE`) y `_adjudicar_sin_journal`.
- **Reproducción:** campaña L3; migrar a `DONE` (meta current); rebobinar el journal a
  `DETECTADO` con `backup_dir=""`; eliminar el directorio de backup; `adjudicar_migracion` y
  `reanudar_migracion`.
- **Estado del journal:** `DETECTADO` (o `BACKUP_PENDIENTE`), `backup_dir` vacío.
- **Estado físico:** `meta.json` current válido; backup ausente.
- **Esperado (PLAN):** `current` con fase `DETECTADO` ⇒ `MIXED_SCHEMA` ⇒ fail-closed
  (`UNDECIDABLE`/`RESTORE_REQUIRED`), sin crear un backup nuevo.
- **Actual:** `adjudicar` → `RESUMABLE`; `reanudar_migracion` → `DONE`, y crea un backup del
  estado **post-adopción** (el `meta.json` ya existe dentro de `campañas/<c>`), no del estado
  legacy pre-migración que exige D5.
- **Impacto:** violación de la detección de mixed-schema (RM-1/M-6) y del “backup original
  pre-migración” (D5). El artefacto de recuperación queda con provenance incorrecta. Requiere
  manipulación/borrado externo, pero el contrato de recovery debe ser fail-closed ante estados
  incoherentes, no converger.
- **Corrección mínima:** en la fila `DETECTADO/BACKUP_PENDIENTE`, si `meta` es
  `PRESENT_VALID` con backup no-VALID ⇒ `UNDECIDABLE` (mixed-schema), sin crear backup.

## F4 — LOW — ROLL_FORWARD tardío no exige backup VERIFIED; el journal puede afirmar `backup_verificado=True` sin backup

- **Autoridad:** PLAN §6 (“Un backup sin `VERIFIED` no autoriza mutación”); W5-CONTRACT §10.7
  (“Backup no VERIFIED / tampered / wrong campaign ⇒ no se reanuda, no se muta”).
- **Ficheros:** `src/dm_agent/estado/migracion.py:542-551` (fila `BACKUP_VERIFICADO/ADOPTANDO` con
  `meta` válido no consulta `backup`), `:553-575`.
- **Reproducción:** campaña migrada a `DONE`; rebobinar journal a `BACKUP_VERIFICADO`
  (`backup_verificado=True`); eliminar el directorio de backup; `adjudicar`/`reanudar`.
- **Estado físico:** backup **ausente**; `meta` current válido.
- **Esperado:** no se reanuda sin backup VERIFIED (fail-closed accionable).
- **Actual:** `ROLL_FORWARD`; el resume completa a `DONE` con `backup_verificado=True` y
  `backup_dir` inexistente; la adjudicación final da `ALREADY_COMPLETE`.
- **Impacto:** aserción de durabilidad falsa en el journal administrativo; se pierde el punto de
  restauración sin que el sistema lo señale. No hay mutación de gameplay, de ahí LOW.
- **Corrección mínima:** exigir `backup is VALID` en las filas `BACKUP_*`/`ADOPTANDO` (y en la
  finalización) antes de avanzar el journal, o degradar a `UNDECIDABLE`.

## OBSERVACIONES (LOW / no bloqueantes)

- **OBS-1:** `BACKUP_VERIFICADO/ADOPTANDO` con `meta` válido no re-verifica el backup (sólo lo
  re-verifica `_asegurar_backup` cuando crea/avanza). Relacionado con F4.
- **OBS-2:** `_estado_m_fisico` acepta cualquier `M` no corrupto como `PRESENT_VALID` (no valida
  que sea la salida esperada de la transform W3). Para L3 es irrelevante; para L4/L5 el resume
  saltaría la transform si `M` ya existe. La ruta L4/L5 no es alcanzable por el entry point actual
  (sólo L3), por eso LOW.
- **OBS-3:** no hay test explícito de “journal no es evidencia de M” (task §48), aunque el código
  no lee el journal en `_resolver_m`.
- **OBS-4:** `FALLIDO_UNDECIDABLE` nunca se persiste (sólo se lee). Es la opción conservadora
  (escribirlo sobrescribiría la fase previa y destruiría evidencia de recovery, task §30); se
  registra como gap de máquina de estados, no como defecto.
- **OBS-5:** la propiedad “eventos byte-idénticos” sólo se asevera en la rama fresca; las demás
  ramas la preservan por ausencia de imports.
- **OBS-6:** el hard-kill cubre 2 de los durable steps (backup→journal, meta→journal); no hay
  kill point dentro de `crear_backup` ni en la publicación del journal.

---

# CLOSURE TABLE

```
PHASE SET:                       EXACT
ARTIFACT VERDICTS:               EXACT
MATRIZ:                          GAP (F1: RECONCILIANDO/APLICADO sin test; F3 fila DETECTADO+current)
PHYSICAL > JOURNAL:              PASS
PHYSICAL AHEAD:                  SOUND
PHYSICAL-AHEAD REPLAY:           0
JOURNAL AHEAD:                   SOUND (UNDECIDABLE fail-closed, coherente con orden artifact→journal)
JOURNAL IDENTITY:                BOUND
JOURNAL WRITER:                  SINGLE
JOURNAL DURABILITY:              SOUND
JOURNAL CORRUPT:                 FAIL-CLOSED
UNKNOWN VERSION:                 FAIL-CLOSED
creado_en:                       INFORMATIVE ONLY
FRESH MIGRATION:                 JOURNALIZED
BACKUP:                          REQUIRED + REVERIFIED — GAP en CW2 parcial (F2) y en ROLL_FORWARD tardío (F4)
PENDING U:                       R1-05 FIRST
META:                            W2 REUSED
M:                               W3 REUSED
JOURNAL AS M EVIDENCE:           NO
W3-I1:                           A PRESERVED
LEGAL W2→W3 INTERRUPTION:        ADJUDICATED
ARBITRARY MIXED:                 FAIL-CLOSED
PRISTINE L3:                     NOT INTERRUPTED
RESUME:                          IDEMPOTENT
RESTORE POLICY:                  MATCH PLAN (manual, no auto)
DONE:                            MATCH PLAN (no-op)
DONE STARTUP:                    MATCH PLAN (DELEGATE_W5 para M ausente; current+M arranca sin journal)
STALE JOURNAL:                   SOUND
HARD-KILL:                       PRODUCT FLOW (2 puntos reales; cobertura parcial)
EVENTS:                          BYTE-IDENTICAL en ramas asertadas
R1-05:                           FROZEN
W4-A1:                           A PRESERVED
W6:                              ABSENT
W7:                              ABSENT
REAL STORAGE:                    UNTOUCHED
W0:                              23
W1:                              38
W2:                              39
W3:                              44
W4:                              21
W5:                              56
FULL:                            3571
QUALITY:                         GREEN
STAGED:                          0
```

**Critical: 0. Moderate: 3 (F1, F2, F3). Low: 1 (F4).**

---

# VEREDICTO

**RECHAZAR W5.**

Motivo: la matriz fase × artefacto **no** es exacta ni exhaustiva — la fila `AUSENTE/DETECTADO`
con `current` se adjudica `RESUMABLE` y crea un backup post-adopción (F3); las filas
`RECONCILIANDO`/`APLICADO` no están protegidas por ningún test y el `catch-all` mantiene la suite
verde al eliminarlas (F1); y la ventana CW2 de backup parcial no se descarta/reintenta (F2), en
contra del PLAN §8-W0. Dos de ellas violan explícitamente la matriz normativa que W5 debía
materializar; la tercera rompe la recuperación automática de una ventana de crash.

No se corrigió producto, no se modificaron tests ni evidencia, no se hizo staging ni commit.
El árbol quedó restaurado byte a byte tras las sensibilidades (verificado con `diff -q` contra la
copia temporal y `git diff --stat` idéntico).

**NO commit. Se para aquí.**
