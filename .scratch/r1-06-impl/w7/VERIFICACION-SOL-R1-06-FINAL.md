# VERIFICACIÓN SOL R1-06 — FINAL ADVERSARIAL (W7 + cierre global)

> **Review final adversarial de todo R1-06.** No corrige producto, no modifica tests, no toca
> evidencia existente, no stagea, no commitea. Sólo crea este documento.
> Rol: REVIEWER FINAL. Contexto fresco. Base: `038c1860869a275517bd0b03a5f9aac41f0f2b12` (`main`).
>
> Autoridad leída completa: PLAN R1-06 congelado (`doc/plans/2026-10-01-r1-06-…md`, 758 líneas),
> `PLAN-FREEZE-R1-06`, `ADJUDICACION-R1-06`, `AUTORIDAD-R1-06`, `LEGACY-MATRIX-R1-06`,
> `TEST-GAP-R1-06`, `docs/PLAN_FASES.md` R1/R1-06 DoD, cierres Sol W0-W6, W7-F1 Sol closure,
> `W7-CONTRACT.md`, `W7-FINDING-F1-…md`, `CONFORMANCE-MATRIX-R1-06.md` (BLOCKED histórica),
> `VERIFICACION-W7.md` (BLOCKED histórica), `W7-RESTART.md`, `CONFORMANCE-MATRIX-R1-06-FINAL.md`,
> `VERIFICACION-W7-FINAL.md`, y los 35 tests W7.

---

## 0 — PREFLIGHT

```
git rev-parse HEAD        -> 038c1860869a275517bd0b03a5f9aac41f0f2b12   OK
git branch --show-current -> main                                      OK
git diff --cached         -> vacío                                      OK (0 staged)
git diff -- src/          -> vacío                                      OK (0 producto)
git diff (tracked)        -> vacío                                      OK
```

Inventario del working tree (nuevo W7 final, no tracked):

```
?? tests/test_conformance_r1_06.py
?? tests/test_e2e_r1_06.py
?? .scratch/r1-06-impl/w7/W7-RESTART.md
?? .scratch/r1-06-impl/w7/CONFORMANCE-MATRIX-R1-06-FINAL.md
?? .scratch/r1-06-impl/w7/VERIFICACION-W7-FINAL.md
```

Además, evidencia **histórica** del primer intento (ya existente, no nueva) preservada:
`W7-CONTRACT.md`, `W7-FINDING-F1-M-LEGACY-ORCHESTRATION.md`, `CONFORMANCE-MATRIX-R1-06.md`,
`VERIFICACION-W7.md`, `probes/sonda_f1_m_legacy.{py,out,repro.out}`. Exacto: 2 tests + 3 ficheros
finales nuevos. **0 producto.**

## 1 — NO PRODUCT DIFF

`git diff -- src/` vacío y `git diff --cached -- src/` vacío. W7 final no esconde ningún fix de
producto. Confirmado.

## 2 — HISTORICAL EVIDENCE INTACTA

- `CONFORMANCE-MATRIX-R1-06.md` (histórica) conserva G3/E-MLEG/E-M5 **BLOCKED** y el finding W7-F1
  MODERATE; `VERIFICACION-W7.md` conserva la base `e389bbf6…`.
- Sondas **pre-fix** conservan el hecho: `sonda_f1_m_legacy.out` y `.repro.out` muestran
  `caso1 L4-sin-meta: rc=2 M.version=1`, `caso2/3 rc=0 M.version=1`, `caso4 primitivo M.version=2`.
  Es decir: la rama de transform era **dead code** en el path productivo.
- `sonda_f1_m_legacy.post.out` (commiteada en `038c186`) muestra `M.version=2` en los 4 casos.
- La historia demuestra el ciclo completo: **conformance encontró bug → owner corrigió → W7
  reinició**. Nada fue reescrito.

## 3 — W7-F1 BASE (commit 038c186)

`git show --stat 038c186` confirma el fix de owner:
`src/dm_agent/estado/migracion.py` (+86), `adopcion_legacy.py` (+8), tests W7-F1
(`test_migracion_r1_06.py` +250, `test_migracion_interrumpida_r1_06.py` +44),
`scripts/r1_06/escenarios_w7.py` (+104), evidencia Sol (2 docs) y `sonda_f1_m_legacy.post.out`.
No se re-adjudica el fix; sólo se comprueba no-regresión (abajo).

**E-MLEG PASS** por producto: reproducción independiente de la sonda post-fix →
`caso1 L4-sin-meta rc=0 M.version=2`; `caso2 L4-con-meta rc=0 M.version=2`;
`caso3 resume-L4 rc=0 M.version=2`; `caso4 primitivo-W3 PUBLICADO M.version=2`.
**E-M5 PASS**: `test_w7f1_hardkill_publicacion_m_legacy_resume` usa hard-kill real
(`scripts/r1_05/crash_harness.arrancar_escenario` + `esc.matar()`), resume exactly-once.

---

## ADJUDICACIÓN OBLIGATORIA 1 — W7-A2 (L4 POST-MIGRATION)

### Derivación desde autoridad (no desde el test W7)

1. **`001` (transform de referencia, NK14.1)** — `scripts/migraciones/001_estado_partida_v1_a_v2.py`:
   «sube `version_schema` de `1` a `2` e introduce a **`null` (UNKNOWN)** las fronteras
   confirmadas de `M` v2 (NK1.1). **No** crea fronteras históricas y **no** reconcilia nada …
   Un `M` v2 migrado no puede probar sus fronteras ⇒ su [admisión es `RECOVERY_REQUIRED`]».
   `CAMPOS_NUEVOS_NULL` = las **7 fronteras** (`sesion_bytes_confirmados`,
   `sesion_prefix_sha256`, `evento_confirmado_id`, `eventos_byte_offset`, `eventos_prefix_sha256`,
   `narrativa_bytes_confirmados`, `narrativa_prefix_sha256`).
2. **W3-CONTRACT §3 (literal):** «Las 7 fronteras no existían en v1: el form autorizado 001 las
   introduce a `null` ⇒ `FORMA_V2_NULL` … El resultado es un `M` v2 de **forma** (L5):
   `admitir_unidad` devolverá `RECOVERY_REQUIRED`. **W3 no afirma fronteras.**»
3. **PLAN §5.7:** `M` publication all-or-nothing semántico; `UNKNOWN required ⇒ no M`; ningún
   default convierte `UNKNOWN` en current. **PLAN §1:** «migrar = … cuando la evidencia lo permita,
   un `M` reconciliado».
4. **LEGACY-MATRIX §2, L5:** `admitir_unidad → RECOVERY_REQUIRED`; `reconciliar_unidad_existente →
   RECHAZADO(legado)`.
5. **W4 admission contract:** `MIGRATION_REQUIRED` es NO-ADMISSION; `RECOVERY_REQUIRED` para `M`
   con frontera nula.

### Hechos físicos verificados en código

- `transformar_estado_legacy` (L4): conserva **verbatim** los 7 campos de v1 y publica las 7
  fronteras como `FORMA_V2_NULL` (`migracion_transforms.py:392-396`, `:606`).
- `admitir_unidad` exige fronteras no-nulas/probadas; `narrativa_bytes_confirmados`/`sesion_bytes…`
  `null` ⇒ `RECOVERY_REQUIRED` (`arranque.py:363-506`).
- `reconciliar_arranque` L5 ⇒ `RECOVERY_REQUIRED` (`arranque.py:749-755`).

### Decisión

**W7-A2 = B.** Tras una migración **legal y completa** de L4 (backup VERIFIED → meta current →
W3 transform → `M` v2 → journal DONE), la clase física es **L5 (forma v2 con 7 fronteras `null`)**;
la clase normativa **no es CURRENT/ADMITIDA**: los 7 campos de frontera siguen sin prueba porque
**no existían en v1** y W3 explícitamente no los afirma. La disposición final es
**fail-closed / `RECOVERY_REQUIRED`**, y **no** la impone W7-A1=B (que se adjudicó sobre L3): la
impone la autoridad de `001`/W3/§5.7/LEGACY-MATRIX-L5 de forma independiente.

Por tanto:
- Pre-migración: L4 (`M` v1).
- Post-migración física: `M` v2 `FORMA_V2_NULL` = L5.
- Post-migración normativa: NO current; `RECOVERY_REQUIRED`.
- Startup esperado: `ErrorArranque` accionable, **0 rewrite**.
- Startup actual (reproducido en `test_e2e_mleg_admin_migration_then_startup_recovery_required` y
  por sonda): `admitir_unidad → RECOVERY_REQUIRED`, `reconciliar_arranque → RECOVERY_REQUIRED`,
  `arrancar → ErrorArranque`, bytes de `M` estables. **COINCIDE.**

**No hay finding W7-A2.** La frase de `VERIFICACION-W7-FINAL` «ningún legacy L3/L4 es jugable por
W7-A1=B» es **imprecisa en la atribución** (L4 no deriva de A1=B, deriva de 001/W3), pero su
conclusión operativa —L4 queda fail-closed accionable— es **correcta y authority-backed**.
Se registra como observación LOW (redacción), no como defecto.

---

## ADJUDICACIÓN OBLIGATORIA 2 — W7-A3 (NODEID ORACLE)

`tests/test_conformance_r1_06.py` tiene **29** tests: matriz exacta G1-G13 (1), por criterio
descripción/tests (13 parametrizados), por criterio nodeid existente (13 parametrizados),
no-duplicados (1), G3 primitive+integración (1). El propio docstring lo declara: «**no re-ejecuta**
los tests referenciados». Es, por tanto, un **oracle estructural de nodeids** por AST.

### Comprobaciones adversariales

1. **Sensibilidad a rename**: en copia aislada, renombrar `test_w2a_l3_adoption_happy` ⇒
   `test_cada_criterio_apunta_a_un_test_existente[G1]` **RED**. El oracle no es decorativo.
2. **Behavioral real**: los 29 nodeids referenciados (28 únicos; `test_hardkill_post_backup_resume_completa`
   cubre G5 y G8) **se recolectan y ejecutan**; todos verdes en la suite completa (3632).
3. **False-green nodeid** (neutralizar la propiedad del owner conservando el nombre): las
   mutaciones de producto (§41) hacen RED a **otras** pruebas reales, no sólo al oracle. El oracle
   **no** es la defensa: la defensa son los tests comportamentales referenciados.

### Decisión

**W7-A3 = A.** El nodeid oracle es **guard estructural secundaria** (matriz exacta + existencia de
nodeid + no-duplicados + exigencia de integración en G3), y **cada G1-G13 tiene evidencia
comportamental real e independiente** ejecutada por la suite. No hay ningún G declarado cerrado
sólo por existir un nombre de test.

---

## 4 — G1-G13: requisito literal, owner, prueba comportamental, resultado

| G | requisito (PLAN §9) | owner | prueba comportamental | resultado |
|---|---|---|---|---|
| G1 | registro L3: `eventos.jsonl` inmutable + `meta.json` adoptado | W2 | `test_w2a_l3_adoption_happy`, `test_w2a_zero_event_{bytes_size_sha256,absent_stays_absent}` | PASS |
| G2 | backup reusable: VERIFIED + restore temp + ENOSPC | W0 | `test_restore_a_temp_reproduce_y_reverifica`, `test_enospc_falla_cerrado_y_source_intacto` | PASS |
| G3 | reconciliación L4/L5 + fail-closed | W3 + W2/W5 | primitive `test_v1_happy_publishes_form`, `test_frontera_unknown_blocks_candidate`, `test_l3_no_m_recovery_required`; integración `test_w7f1_l4_fresh_cli_transforma_m_v2` | PASS (primitive+integración) |
| G4 | reconciliación clase B: `M` o fail-closed (sin vacío) | W4 | `test_l3_insuficiente_migration_required_sin_writes`, `test_meta_adoptado_m_ausente_no_fabrica_m` | PASS |
| G5 | E2E recuperación: kill → continue exacto | W7/R1-05 | `test_e2e_crash_matrix.py::test_w13_n1_normal_s_pre_effect` (+22) + `test_hardkill_post_backup_resume_completa` | PASS |
| G6 | retirada `Sesion.ultima`: sin `mtime` | W6 | `test_fb1_continuar_usa_m_sesion_id_no_mtime` | PASS |
| G7 | retirada `campaña_activa`: S1 gana | W6 | `test_fb2_campana_activa_no_decide_el_arranque`, `test_w2c_campana_activa_no_autoridad` | PASS |
| G8 | migración interrumpida: resume exactly-once + mixed-schema | W5 | `test_hardkill_post_backup_resume_completa`, `test_matriz_tabla_fase_artefacto`, `test_w7f1_hardkill_publicacion_m_legacy_resume` | PASS |
| G9 | aislamiento cross-campaña + selector aislado | W2/W5 | `test_w2c_selector_isolation_migrate_a_keeps_b`, `test_aislamiento_migrar_a_no_toca_b` | PASS |
| G10 | consumo/restore backups | W0 | `test_verificar_backup_marca_verificado_y_es_idempotente`, `test_restore_verification_es_load_bearing` | PASS |
| G11 | marcador/versión: idempotencia multi-fichero | W2/W5 | `test_w2a_idempotent_retry`, `test_resume_idempotente_bytes_estables` | PASS |
| G12 | `meta.json` corrupto: reparación/fail-closed | W3/W6 | `test_w2a_conflicting_meta_fail_closed`, `test_corrupt_m_no_overwrite` | PASS |
| G13 | política/UX reanudación: entry point + mensaje + acción | W2/W4/W7 | `test_w2b_cli_reaches_unregistered_legacy`, `test_cli_target_legacy_no_registrado_returns_2_sin_traceback` | PASS |

**G1-G13: 13/13 PASS comportamental. 0 BLOCKED.**

## 5 — NODEID SENSITIVITY

Comprobadas **ambas capas** por separado:
- *coverage presence*: rename de un nodeid referenciado ⇒ conformance RED (§W7-A3 prueba 1).
- *behavior*: mutaciones de producto ⇒ RED de la prueba comportamental correspondiente (§42).

## 6 — FALSE GREEN NODEID

Se mantuvo el nodeid y se neutralizó la propiedad del owner en copia aislada (§42). El sistema
detecta el bug por pruebas reales; el oracle no es la única defensa. **Sin finding.**

---

## 7 — L0-L9 RECONSTRUIDO DESDE AUTORIDAD

| clase | input shape | admin behavior | M/meta | startup | disposición final |
|---|---|---|---|---|---|
| L0 fresh | vacío demostrable (P1-P8) | bootstrap clase A | `M` v2 nuevo | READY | conforme |
| L1 current clean | `M` v2 + fronteras, `U` ausente | no-op | no rewrite | READY | conforme |
| L2 current + U | `M` v2 + `U` válida | no migra | no rewrite | recovery R1-05 | conforme |
| L3 legacy sin meta | sin meta/M, con historia | registro `meta` (W2) | meta SÍ / M NO | MIGRATION_REQUIRED | conforme (W7-A1=B) |
| L4 `M` v1 | `version_schema=1` | W3 transform | meta SÍ / M **forma v2** | RECOVERY_REQUIRED | conforme (W7-A2=B) |
| L5 `M` v2 null | v2 + 7 fronteras null | W3 `YA_ACTUAL`, 0 rewrite | meta SÍ / M no rewrite | RECOVERY_REQUIRED | conforme |
| L6 selector legacy | sin selector, `campaña_activa` | no migra | n/a | selector/ERROR | conforme |
| L7 sesión histórica | sin cabecera | no migra | n/a | aviso | conforme |
| L8 corrupto | E/N/S/M inválido | no toca | no | fail-closed | conforme |
| L9 interrumpida | backup + árbol parcial | resume por adjudicación física | según fase | resume/fail-closed | conforme |

Coincide con `CONFORMANCE-MATRIX-R1-06-FINAL.md` §D.

## 8 — L3 (autoridad + W7-A1=B)

`meta.json` registrable; `M` **no** publicable; 13 required `UNKNOWN` (id, personaje_activo_id,
fase_actual, escena_actual, turno, sesion_id, +7 fronteras); startup fail-closed accionable.
W7-A1=B aplica exactamente aquí. **Conforme.**

## 9 — L4

Aplicado W7-A2 (no copiado de Pi): reproducido en código + autoridad ⇒ **B**, `RECOVERY_REQUIRED`.
**Conforme.**

## 10 — L5

v2 schema-valid/null: `YA_ACTUAL`, **no rewrite** (W3-CONTRACT §7). Startup: `RECOVERY_REQUIRED`
(`reconciliar_arranque` L5). **Conforme.**

## 11 — CURRENT

Campaña current (`M` v2 + fronteras + `M.sesion_id` + sesión) arranca: `test_arrancar_current_ready_byte_stable`
y `test_e2e_migrate_a_keeps_current_b_and_l3_c` (B intacta). **Conforme.**

## 12 — REAL L3 (4 campañas)

| campaña | clase | meta | M | selector | journal | U | bloqueantes |
|---|---|---|---|---|---|---|---|
| campana_bench_a | L3 | no | no | no | — | no | 13 UNKNOWN |
| campana_demo | L3 | no | no | no | — | no | 13 UNKNOWN |
| campana_qa_turno | L3 | no | no | no | — | no | 13 UNKNOWN |
| campana_tyr | L3 | no | no | no | — | no | 13 UNKNOWN |

Registro administrativo permitido (`enumerar_legacy` = las 4); publicación de `M` prohibida;
gameplay fail-closed. **Conforme por autoridad.**

## 13 — REAL COPY

Copia de `campana_demo` a `tmp` → `migrar-storage`: `meta` sí, `M` no, `eventos.jsonl`
byte-idéntico, startup fail-closed accionable. PASS bajo W7-A1=B. Source real intacto.

## 14 — REAL STORAGE

`find storage -type f` = **49**; `meta.json`/`estado_partida.json`/`journal.json`/`seleccion_campana.json`
= **0**. Fingerprint por `tests._r1_06_harness.inventario_ficheros` (repr, 49 ficheros):
`99179dc9ff9bacaac90ce4c4f9a18105126756c470abe743d6f29abbcb988305` (coincide con el cierre W3).
Los tests W7 usan exclusivamente `tmp_path` (48 usos); ninguno referencia `./storage`. **UNTOUCHED
por W7.** (Ver LOW de evidencia sobre el valor `76a286…` de W4/W5/W7 en §38.)

---

## 15 — E2E 18 FILAS (reconstruidas de PLAN/W7-CONTRACT, no del conteo)

PLAN §8-W7 + §1.5 dan 17 filas + `--todas` = 18. Cada fila tiene escenario, entrypoint de producto,
estado de filesystem esperado y real:

| fila | escenario | entrypoint | esperado | real |
|---|---|---|---|---|
| E-L3 | L3→registro + C-1 + startup fail-closed | `cli.main migrar-storage` + `arranque.arrancar` | rc0, meta, 0 M, eventos idénticos, `ErrorArranque` | PASS |
| E-FRESH | fresh bootstrap | `arranque`/bootstrap clase A | READY | PASS |
| E-CLEAN | current clean | `arranque.arrancar` | READY byte-stable | PASS |
| E-U | pending U precede migración | `cli.main`/`migrar_campaña_legacy` | rc2, 0 meta, 0 transform | PASS |
| E-MLEG | M v1→v2 (producto) | `cli.main migrar-storage` | v2 forma, `RECOVERY_REQUIRED` | PASS |
| E-CORRUPT | corrupt fail-closed | `arranque`/CLI | fail-closed, 0 writes | PASS |
| E-RESUME | interrupted resume | hard-kill + resume | DONE exactly-once | PASS |
| E-RESTART2 | second restart | `reanudar_migracion` | no segundo backup | PASS |
| E-WRONG | wrong campaign | journal W5 | no aplica | PASS |
| E-ISO | isolation cross-campaign | `migrar_campaña_legacy` | A migra, B/C intactas | PASS |
| E-BACKUP | verified/restorable/ENOSPC | backup W0 | VERIFIED + restore + fail-closed | PASS |
| E-FB | fallbacks retirados | arranque | S1 gana, 0 mtime | PASS |
| E-STARTUP | startup usable/fail-closed | `arrancar` | READY o error accionable | PASS |
| E-M2 | campo UNKNOWN ⇒ fail-closed | `transformar_estado_legacy` | no `M` | PASS |
| E-M3 | selector S2/S3 | selección W2 | fail-closed, no rescate | PASS |
| E-M5 | crash-safe M migration | hard-kill W7-F1 | resume v2 exactly-once | PASS |
| E-M6 | physical write before journal | adjudicación W5 | roll-forward, no replay | PASS |
| `--todas` | eligible set {L3,L4,L5} + aislamiento | `cli.main --todas` | current/corrupt intactos | PASS |

**18/18 PASS.** Coincide con la matriz final.

## 16 — PRODUCT FLOW

`test_e2e_r1_06.py` entra por `cli.main`, `migracion.migrar_campaña_legacy`,
`arranque.arrancar`/`admitir_unidad`/`reconciliar_arranque` y `bootstrap_clase_a`. No hay
pure-helper-call donde el PLAN exige E2E. **Conforme.**

## 17 — MIGRATION ENTRYPOINT

E-L3, E-MLEG, E-ISO, `--todas` y la real-copy atraviesan `dm-agent migrar-storage` (admin path).
**Conforme.**

## 18 — MIGRATE→START: separado por clase

- **L3**: meta adoption, no `M`, startup fail-closed. PASS (W7-A1=B).
- **L4**: `M` v2 forma, `RECOVERY_REQUIRED`, 0 rewrite. PASS (W7-A2=B).
- **L5**: `YA_ACTUAL`, `RECOVERY_REQUIRED`. PASS.
- **CURRENT**: READY. PASS.

No se agrupa L4 con L3.

## 19 — L3 MIGRATE→START

meta adoptado; `M` ausente; `arrancar` ⇒ `ErrorArranque` accionable (`migrar-storage`/W5);
0 mutación. PASS bajo W7-A1=B.

## 20 — L4 MIGRATE→START

Derivado de W7-A2=B: `RECOVERY_REQUIRED` (fronteras `FORMA_V2_NULL`); `arrancar` ⇒ `ErrorArranque`;
bytes de `M` estables. PASS.

## 21 — L5 MIGRATE→START

`YA_ACTUAL`; `reconciliar_arranque` L5 ⇒ `RECOVERY_REQUIRED`; sin rewrite. PASS.

## 22 — ABRUPT CLOSE→RESUME

`test_e2e_crash_matrix.py` (22) + `test_commit_crash.py` (11) verdes: last committed checkpoint,
sin pérdida/duplicación. PASS.

## 23 — EXACTLY ONCE

E-M5: segunda pasada de `migrar_campaña_legacy` deja la firma byte-estable. `test_resume_idempotente_bytes_estables`,
`test_journal_done_rerun_no_segundo_backup`. Efectos/eventos/fronteras/sesión sin duplicado. PASS.

## 24 — PENDING U

R1-05 primero: `test_w2b_pending_u_blocks`, `test_pending_u_precede_a_resume`,
`test_e2e_pending_u_blocks_before_any_write` (0 meta, 0 transform). PASS.

## 25 — INTERRUPTED MIGRATION (W5)

`test_hardkill_post_backup_resume_completa` y E-M5 usan hard-kill real (subproceso + kill), no
sólo sintético. PASS.

## 26 — E-MLEG

v1→v2 por CLI real + sonda independiente. PASS.

## 27 — E-M5

Hard-kill real antes del writer W3; `M` v1 completo + journal `RECONCILIANDO`; resume ⇒ v2
exactly-once, journal DONE, segunda pasada estable. PASS.

## 28 — CW2

Backup parcial real (`escenarios_w5.cw2_backup_parcial`); retry seguro; source intacto. PASS.

## 29 — NO PREIMAGE

`test_restore_required_no_auto_restore` y `test_l8_*`: fail-closed, sin rescate post-adopción por
backup. PASS.

## 30 — PHYSICAL > JOURNAL

`test_physical_ahead_roll_forward_no_replay` (no blind replay), `test_hardkill_post_meta_resume_completa`.
Sensibilidad de replay ⇒ RED (§42). PASS.

## 31 — FALLBACKS

FB-1 retirado del caller; FB-2 retirado de runtime; `campaña_activa` sólo input diagnóstico.
Call-graph 0 callers runtime; G6/G7 verdes. **Sin regresión final.**

## 32 — `--todas`

Eligible set {L3,L4,L5}; current y corrupt **no** normalizados (E2E `--todas`): `cur` byte-estable,
`d` (corrupto) intacto, sin `meta`. PASS.

## 33 — WRITERS (mapa final)

- backup: `estado/backup.py` (primitiva única).
- `meta.json`: `GestorEstado.escribir_meta_por_texto` (writer físico único; G-E1 derivado).
- `M`: `GestorEstado.escribir_estado_partida_por_texto` (W3 caller administrativo).
- journal: `estado/migracion.py`.
- selector: `estado/seleccion.guardar_seleccion_de_campaña`.
- `U`/effects: R1-05 (`coordinador`/`commit`), intacto.
Un solo owner por dominio. **Conforme.**

## 34 — RECOVERY COMPLETENESS

Ningún estado durable W0-W6 requiere una wave futura: L0-L9 con acción determinista, mixed-schema
clasificado, `M`/meta/journal/selector recuperables. Sin handoff a R2/R3. **Conforme.**

## 35 — W5 F4 RE-EVALUADO

`_adj_tras_backup`/`_adopcion_completa` no exigen backup VALID con `meta` current. Persiste, pero:
no habilita mutación/gameplay, requiere tampering externo, falla del lado seguro. En el contexto
global R1-06 **sigue LOW TRACKED**. No escala por el DoD final.

## 36 — W6 LOWS RE-EVALUADOS

Guard AST nominal; input migratorio `campaña_activa` no cableado; docstrings citan vía retirada;
ramas defensivas inalcanzables. Ninguno afecta selección/admisión/fail-closed. **LOW.**

## 37 — W3 LOWS RE-EVALUADOS

`diagnostico.corrupto` inyectable (no bypass de publicación) y `fsync_dir` `OSError` (contractual
M-2: no declarar éxito durable). El recovery permanece seguro (fail-closed, sin pérdida). **LOW.**

## 38 — UNIQUE LOW ACCOUNTING (deduplicado, sin doble conteo)

**Conjunto residual final que Pi contabiliza (9), verificado:**

| ID canónico | origen | descripción | ¿presente? | severidad | duplicado de | owner final |
|---|---|---|---|---|---|---|
| W7-L1 | W7-F1 LOW-1 | `test_w2b_enumerar_legacy_incluye_l3_l4_l5` sobre-declara L5 (no lo lockea) | sí | LOW | — | W2/test |
| W5-F4 | W5 | `_adj_tras_backup`/`_adopcion_completa` no exigen backup VALID con meta current | sí | LOW | — | W5 |
| W5-inconsistencia | W5 | `BACKUP_VERIFICADO`+meta ausente+backup ausente ⇒ `RESUMABLE` pero resume falla cerrado | sí | LOW | — | W5 |
| W6-1 | W6 | guard AST evadible por `getattr`/indirección | sí | LOW | — | W6 |
| W6-2 | W6 | `campaña_activa` migration-input no cableado en producción | sí | LOW | — | W1/W2 |
| W6-3 | W6 | docstrings/tests citan vía legacy retirada | sí | LOW | — | W6 |
| W6-4 | W6 | ramas defensivas inalcanzables en `continuar_ultima` | sí | LOW | — | W6 |
| W3-L1 | W3 | `diagnostico.corrupto` inyectable (no bypass) | sí | LOW | — | W3 |
| W3-L2 | W3 | `OSError` de `fsync_dir` se propaga | sí | LOW | = W7-F1 LOW-3 | W3/W5 |

**Total residual verificado: 9. 0 Critical / 0 Moderate.**

**Observaciones que NO se cuentan dos veces (residuales heredados):** W7-F1 LOW-2 (= nota de
trazabilidad de `W3-I1=A`: L5 no reconcilia fronteras, **comportamiento esperado, no defecto**);
W7-F1 LOW-3 = W3-L2 (arriba).

**Discrepancia histórica W7-F1 (preservada, item 39):** el header de
`VERIFICACION-SOL-W7-F1-CLOSURE.md` dice «2 LOW», pero FINDINGS lista **3** (LOW-1, LOW-2, LOW-3).
No se edita. La resolución correcta es 1 propio (LOW-1) + 2 heredados (LOW-2/LOW-3), que es lo que
Pi hace en el accounting final.

**LOW/OBS de cierres W0-W4 que Pi NO incluye en el `9`** (leídos por mandato «read all final
reviews»; permanecen **tracked en sus cierres**, **documentales / defensa-en-profundidad / no
load-bearing**, **no bloqueantes**):
W0 OBS-1…OBS-5 (5); W1 L-1/L-2 (2); W2 L-1…L-5 (5); W3 W-1/W-2/W-3 (3); W4 LOW-1/LOW-2/LOW-3 (3).
Total adicional = 18. Ninguno afecta producto ni DoD. Si se exige un único contador global, el
conjunto único es **9 residuales load-bearing + 18 documentales = 27**; si sólo el residual
load-bearing, **9**.

**Nota de evidencia (LOW, no bloqueante):** el fingerprint real reportado en W4/W5/W7
(`76a286bf…e5781`) **no es reproducible** con `tests._r1_06_harness.inventario_ficheros`
(que produce `99179dc9…8305`, idéntico al cierre W3). Es una inconsistencia **histórica de
evidencia** (W4/W5), probablemente método distinto o valor arrastrado; el estado físico actual
(49 ficheros, 4×L3, 0 meta/M/journal/selector) es correcto y W7 no muta `storage`. Se registra
como LOW de evidencia, no como defecto de producto.

## 39 — W7-F1 LOW DISCREPANCY

Preservado tal cual (header 2 / body 3). Resolución: **1 único nuevo (W7-L1)**; los otros 2 mapean a
W3 (no se re-cuentan). Documento histórico no editado.

## 40 — W7 TEST QUALITY (35 tests)

Sin `skip`, sin `xfail`, sin `raises(Exception)` nuevos, sin truthiness débil. Los tests E2E entran
por producto; los conformance usan AST de nodeids (guard secundaria). Sin mock-only E2E; sin
ediciones manuales de artefactos que evadan la propiedad. Las `pytest.mark.parametrize` del
conformance son legítimas. **Conforme.**

## 41 — TEST MUTATION (copia aislada, 7/7 RED)

| # | mutación | resultado real |
|---|---|---|
| 1 | predicado viejo W7-F1 (early-return `PRESENT_VALID`) | **6 RED** |
| 2 | L3 fabrication (`UNKNOWN` en `CLASES_PUBLICABLES`) | **8 RED** |
| 3 | current rewrite (quitar guarda de clase en `_resolver_m`) | **1 RED** |
| 4 | pending-U bypass (neutralizar 3 guardas) | **3 RED** |
| 5 | FB-1 reintroducido (`Sesion.ultima` en `continuar_ultima`) | **1 RED** (guard) |
| 6 | FB-2 reintroducido (`campaña_activa` en resolver) | **2 RED** |
| 7 | physical-ahead replay (`_asegurar_meta` ignora meta válido) | **1 RED** |

Repo restaurado; copias eliminadas; 0 mutaciones residuales.

## 42 — W7-SPECIFIC SENSITIVITY

- Neutralizada una aserción core de `test_conformance_r1_06.py` (rename nodeid) ⇒ **RED**.
- Neutralizada una propiedad de `test_e2e_r1_06.py` (mutaciones de producto 1-4) ⇒ **RED** vía
  pruebas reales. La suite es load-bearing. Sin modificación permanente del repo.

## 43 — GATE COUNTS (reales)

| gate | valor |
|---|---|
| W0 `test_backup_r1_06.py` | 23 |
| W1 `test_migracion_deteccion_r1_06.py` | 38 |
| W2 `test_migracion_r1_06.py` | 50 |
| W3 `test_migracion_transforms_r1_06.py` | 44 |
| W4 `test_arranque_reconciliacion_r1_06.py` | 21 |
| W5 `test_migracion_interrumpida_r1_06.py` | 72 |
| W6 `test_retiro_fallbacks_r1_06.py` | 17 |
| **W7** `test_conformance_r1_06.py`+`test_e2e_r1_06.py` | **35** (29+6) |
| **FULL** `pytest -q` | **3632 passed** (280.59 s) |

Coincide exactamente con lo declarado.

## 44 — QUALITY

```
ruff check src tests scripts          -> All checks passed!
ruff format --check src tests scripts -> 319 files already formatted
mypy src/dm_agent                     -> Success: no issues found in 97 source files
check_perfil                          -> ✓ configuración válida
check_linea_base                      -> ✓ contrato de regresión válido
```

**GREEN.**

## 45 — STAGED

`git diff --cached` vacío. **0 staged.**

## 46 — FINAL DoD (Q1-Q8, authority-backed)

| Q | respuesta | base |
|---|---|---|
| Q1 ¿legacy demostrable se migra con seguridad? | **SÍ** | backup VERIFIED antes de mutar; E-MLEG; eventos byte-idénticos |
| Q2 ¿`M` v1 se migra productivamente? | **SÍ** | CLI + sonda; `test_w7f1_l4_fresh_cli_transforma_m_v2` |
| Q3 ¿L3 no demostrable sin fabricar historia? | **SÍ** | 13 UNKNOWN ⇒ 0 `M`; PLAN §5.7 |
| Q4 ¿startup inseguro falla cerrado? | **SÍ** | `ErrorArranque` accionable; 0 mutación |
| Q5 ¿campaña CURRENT arranca? | **SÍ** | `test_arrancar_current_ready_byte_stable` |
| Q6 ¿qué pasa con L4 migrado? | **fail-closed `RECOVERY_REQUIRED`** (W7-A2=B; `001`/W3/§5.7/LEGACY-MATRIX-L5) | reproducido |
| Q7 ¿gameplay committed sobrevive cierre abrupto? | **SÍ** | R1-05 crash matrix (33) + W13 |
| Q8 ¿FB-1/FB-2 fuera como autoridades? | **SÍ** | 0 callers runtime; G6/G7 |
| Q9 ¿todo estado durable R1-06 recuperable? | **SÍ** | L0-L9 + W5 crash windows; sin handoff |

## 47 — SPECIFIC CLOSURE TEST (adversarial primario)

Comprobado expresamente: **L4 post-migración NO debe arrancar** (W7-A2=B), porque sus 7 fronteras
son `FORMA_V2_NULL` sin prueba (no existían en v1). La implementación **bloquea correctamente**.
El escenario de rechazo «L4 debería arrancar pero se bloquea» **no se da**. Sin contradicción con
el DoD migratorio.

## 48 — NO «GREEN = CORRECT»

Se revisó producto contra autoridad, no contra el color de la suite. W7-F1 se encontró con la suite
verde; análogamente, esta review reprodujo mutaciones y derivó W7-A2 desde `001`/W3/§5.7, no desde
la expectativa del test.

## 49 — FINAL DIFF

2 test files + 3 ficheros de evidencia final + (históricos ya presentes). **0 producto.** Exacto.

## 50 — SEVERITY

- Critical: **0** (sin pérdida de datos, mutación de campaña equivocada, efectos duplicados ni
  replay inseguro).
- Moderate: **0** (sin mismatch semántico de DoD, sin L4 mal admitido, sin G self-attested, sin E2E
  ausente, sin estado durable irrecuperable).
- LOW: 9 residuales verificados (W3×2, W5×2, W6×4, W7×1) + observaciones documentales de cierres
  W0-W4 (no bloqueantes) + nota de evidencia de fingerprint (no bloqueante).

---

## DECISIÓN

```
R1-06 FINAL SOL REVIEW
APPROVED

0 Critical
0 Moderate

W7:                      APPROVED
W7-A1:                   B
W7-A2:                   B (L4 tras W3 = M v2 FORMA_V2_NULL = L5; NO current;
                            fail-closed RECOVERY_REQUIRED; derivado de 001/W3/§5.7/LEGACY-MATRIX-L5,
                            NO de W7-A1=B)
W7-A3:                   A (nodeid oracle = guard estructural secundaria; G1-G13 con evidencia
                            behavioral real e independiente ejecutada por la suite)
W7-F1:                   CLOSED
FINAL DoD:               SATISFIED
G1-G13:                  CLOSED BEHAVIORALLY (13/13)
NODEID ORACLE:           SECONDARY ONLY
L0-L9:                   CONFORMANT

L3:                      meta registrable; M no publicable; 13 UNKNOWN; startup fail-closed
L4:                      M v1 → v2 forma (FORMA_V2_NULL); no current; RECOVERY_REQUIRED
L5:                      M v2 null: YA_ACTUAL 0 rewrite; startup RECOVERY_REQUIRED

MIGRATE→START L3:        meta adoptado / no M / fail-closed accionable (PASS)
MIGRATE→START L4:        RECOVERY_REQUIRED / 0 rewrite (PASS, W7-A2=B)
MIGRATE→START L5:        YA_ACTUAL / RECOVERY_REQUIRED (PASS)

E-MLEG:                  PASS
E-M5:                    PASS
ABRUPT CLOSE→RESUME:     PASS
EXACTLY ONCE:            PASS
PENDING U:               R1-05 FIRST
PHYSICAL > JOURNAL:      PASS
FB-1:                    RETIRED
FB-2:                    RETIRED
REAL STORAGE:            UNTOUCHED (49 files, 4×L3, 0 meta/M/journal/selector)
PLAN RISK L3:            RESOLVED BY AUTHORITY

UNIQUE LOWS:             9 residuales load-bearing verificados (W7-L1; W5-F4,
                         W5-inconsistencia; W6×4; W3-L1; W3-L2)
                         + 18 LOW/OBS documentales de cierres W0-W4, no bloqueantes

W0:                      23
W1:                      38
W2:                      50
W3:                      44
W4:                      21
W5:                      72
W6:                      17
W7:                      35
FULL:                    3632

QUALITY:                 GREEN
STAGED:                  0

READY TO COMMIT W7 AND CLOSE R1-06.

NO product edits.
```

---

## Hallazgos

**Ninguno Critical. Ninguno Moderate.**

Low registrados (ver §38). No bloquean el cierre.

Y PARA.
