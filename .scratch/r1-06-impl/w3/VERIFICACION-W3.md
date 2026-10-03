# VERIFICACIÓN W3 — Transforms + reconciliación por evidencia + `EstadoPartida` v2 all-or-nothing (R1-06)

> Implementación de W3. **No** commit, **no** staging: pendiente de review Sol independiente.
> Fuente ejecutiva: PLAN R1-06 congelado §5.5/§5.7/§6/§8-W3 + `ADJUDICACION-R1-06.md` D1/D2/D4/D6/R-2.
> Contrato extraído: `.scratch/r1-06-impl/w3/W3-CONTRACT.md`.
>
> **Corrección ronda 1 (M-1/M-2):** `CORRECCION-W3-M1-M2.md`. W3-I1 = **A** (Sol). Cierra el
> pending-U bypass y la durabilidad de directorio (`fsync_dir`). Review histórica:
> `VERIFICACION-SOL-W3.md` (no editada).

---

## 1. Base

- **W3 IMPLEMENTATION BASE:** `84e917a05a2a1c40cafab9b61388769b636e2d8b` (R1-06 W2 CLOSED AND COMMITTED).
- R1-05 FROZEN. W0/W1/W2 CLOSED. W4-W7 no implementado.

## 2. Owner modules y paths

- **Nuevo** `src/dm_agent/estado/migracion_transforms.py` — extracción read-only, adjudicación
  15/15, gate all-or-nothing, candidato validado y publicación durable.
- **Nuevo** `tests/test_migracion_transforms_r1_06.py` (**44 tests**; 37 originales + 7 de M-1/M-2).
- **Modificado** `tests/test_auditoria_rutas_mutacion.py` — `AUTORIZADOS_A_ESCRIBIR` +
  `estado/migracion_transforms.py` (caller administrativo G-L) y el universal derivado.
- **Modificado** `src/dm_agent/estado/gestor.py` — (M-2) `escribir_estado_partida_por_texto`
  añade `fsync_dir(destino.parent)` tras el `replace`.
- **Modificado** `scripts/r1_05/escenarios_commit.py` y `scripts/r1_05/escenarios_w13.py` —
  (M-2) ordinal `os.fsync` de `despues_c` `5 → 6` (instrumento de crash, alineado con la secuencia
  durable del writer).
- **Nuevo** `.scratch/r1-06-impl/w3/W3-CONTRACT.md` + `CORRECCION-W3-M1-M2.md`.
- **No modificado** `nucleo/arranque.py`, `nucleo/bucle.py`, `estado/io.py`.
- **No creado** `esquemas/migracion.py`, `migracion_journal.py`, `migracion_transforms.py` (journal).

## 3. Matriz §5.7 — 15/15 (extraída literalmente en `W3-CONTRACT.md` §2)

`EstadoPartida.model_fields` = 15 campos exactos y la matriz del PLAN §5.7 enumera **exactamente**
esos 15 (verificado por igualdad de conjuntos en test, no por un literal suelto de «15»).

```
15 campos: id, campaña_id, personaje_activo_id, fase_actual, escena_actual, turno, sesion_id,
           sesion_bytes_confirmados, sesion_prefix_sha256, evento_confirmado_id,
           eventos_byte_offset, eventos_prefix_sha256, narrativa_bytes_confirmados,
           narrativa_prefix_sha256, version_schema
7 fronteras (CAMPOS_FRONTERA_V2):
           sesion_bytes_confirmados, sesion_prefix_sha256, evento_confirmado_id,
           eventos_byte_offset, eventos_prefix_sha256, narrativa_bytes_confirmados,
           narrativa_prefix_sha256
```

- **Paridad schema:** `test_schema_parity_15_15` exige `set(CAMPOS_ESTADO_PARTIDA) ==
  set(model_fields) == set(_EXPECTED_15)`. Añadir un campo al schema ⇒ test rojo.
- **Autoridad de fronteras:** `test_fronteras_authority_is_schema` exige
  `CAMPOS_FRONTERA == tuple(CAMPOS_FRONTERA_V2)`; no hay tupla manual (lección W1 M-1).
- **Unión:** `conservados (7) ∪ fronteras (7) ∪ {version_schema} == 15` (`test_required_union...`).

Reglas por campo (§5.7, resumidas; la tabla literal vive en `W3-CONTRACT.md`):

| campo | L3 | M v1 |
|---|---|---|
| `id` | UNKNOWN (bloquea) | DIRECTLY_PRESENT (verbatim) |
| `campaña_id` | DIRECTLY_PRESENT target; narrativa/payload distinto ⇒ CONFLICT | idem |
| `personaje_activo_id` | UNKNOWN | presente (`null` ⇒ PROVEN_NULL); ausente ⇒ UNKNOWN |
| `fase_actual` | UNKNOWN (nunca default) | DIRECTLY_PRESENT validado `FaseActual`; inválido ⇒ INVALID |
| `escena_actual` | UNKNOWN | DIRECTLY_PRESENT (`""` es valor real) |
| `turno` | UNKNOWN (no se cuenta eventos) | DIRECTLY_PRESENT int ≥ 0 |
| `sesion_id` | UNKNOWN (nunca `Sesion.ultima`/mtime) | presente (`null` ⇒ PROVEN_NULL) |
| 7 fronteras | UNKNOWN (bloquea) | FORMA_V2_NULL (form 001 autorizado, publicable) |
| `version_schema` | DIRECTLY_PRESENT = 2 | DIRECTLY_PRESENT = 2 |

## 4. `PROVEN_NULL` ≠ `UNKNOWN`

`test_v1_proven_null_is_publicable` y `test_v1_proven_null_is_not_unknown`: clave `null` en v1
⇒ `PROVEN_NULL` (**publicable**); clave **ausente** ⇒ `UNKNOWN` (**bloquea**). El valor interno usa
el sentinela `AUSENTE`, distinto de `None`, de modo que ningún `None` es polisémico.

## 5. All-or-nothing (probado)

`campos_bloqueantes()` devuelve los no publicables; `construir_candidato()` devuelve `None` si hay
alguno. Pruebas:

- `test_l3_no_m_recovery_required`: L3 ⇒ `RECOVERY_REQUIRED`, 0 `M`, `id` y las 7 fronteras en
  `campos_bloqueantes`.
- `test_v1_missing_turno_blocks` (S-M1) y `test_v1_missing_escena_blocks` (S-M2): 14/15 ⇒
  `RECOVERY_REQUIRED`, v1 intacto.
- `test_frontera_unknown_blocks_candidate` (S-M3): una frontera `UNKNOWN` bloquea aunque el resto sea
  publicable.
- `test_default_fabrication_never_used` (S-M4): quitar un campo con default del schema ⇒ no `M`.
- **Nunca `M` parcial**: el candidato se construye entero en memoria y se escribe una sola vez; no
  hay escritura por campo.

## 6. Extracción read-only / pureza

`extraer_evidencia` no escribe. `test_evidence_purity_read_only` compara la firma del árbol de
campaña antes/después de extraer + adjudicar + transformar (L3, `RECOVERY_REQUIRED`) ⇒ idéntica.
La lectura de `M` es **cruda** (`_leer_json_crudo`), sin parsear v2 con defaults.
`test_module_no_journal_no_mtime_no_now` prohíbe `st_mtime`/`datetime.now`/journal/`_reanudar`.

## 7. Precondición `meta.json` / `U` / corrupto

- `test_meta_precondition_required`: sin `meta.json` de W2 ⇒ `ErrorMetaNoAdoptada`, 0 `M`.
- `test_pending_u_blocks`: `U` presente ⇒ `ErrorPendienteU`, 0 `M`, `U` byte-idéntica (D6).
- **M-1 (corrección):** el gate **revalida físicamente** la ausencia de `U`
  (`_exigir_sin_u_pendiente` + `arranque.ruta_u`) y **no** confía en `DiagnosticoStorage.tiene_u`.
  Tests: `test_m1_forged_diagnostico_false_blocks`, `test_m1_stale_diagnostico_blocks`,
  `test_m1_invalid_u_fails_closed`, `test_m1_no_u_does_not_block`. U inválida ⇒ fail-closed.
- `test_corrupt_m_no_overwrite`: `M` ilegible ⇒ `UNDECIDABLE`, bytes intactos.
- `test_symlink_m_not_evidence`: `M` symlink ⇒ `UNDECIDABLE`, destino externo intacto.
- El handoff W2→W3 (meta adoptado + backup + sin `M`, que W1 clasifica `mixed`/`interrupted` por
  L-1 de W2) **no** es blocker: se adjudica por campo. Un `M` v2 válido ya se resuelve `YA_ACTUAL`.

## 8. Backup / identidad / TOCTOU

- `test_backup_precedes_mutation`: en el momento de llamar al writer existe un `manifest.json` de
  backup de la campaña.
- `test_backup_created_and_verified`: W3 crea un backup W0 re-verificado.
- `test_backup_identity_bound`: manifest de otra campaña ⇒ `ErrorBackupNoVerificado`, 0 `M`.
- `test_backup_tampered_blocks`: copia tampereada ⇒ `ErrorBackupNoVerificado`, v1 intacto.
- `test_backup_enospc_no_mutation`: ENOSPC simulado ⇒ 0 mutación.
- **M-2 (corrección):** la publicación durable usa `tmp + fsync(fichero) + replace +
  `fsync_dir(parent)` en el writer del dueño (`gestor.py:309`); el directorio fsyncado es
  `campañas/<c>`, no los de backup. Tests `test_m2_fsync_dir_targets_campaign_parent`,
  `test_m2_replace_precedes_fsync_dir`, `test_m2_fsync_dir_failure_does_not_report_success`.
- `test_toctou_source_change_fails_closed`: la fuente cambia tras el backup y antes de publicar ⇒
  `ErrorToctou`, v1 intacto (S1).

## 9. Writer ownership / zero event

- **Writer físico único:** `GestorEstado.escribir_estado_partida_por_texto` (`gestor.py`), que
  termina en `_escribir_json_atomico`. W3 **no** importa el primitivo
  (`test_no_direct_atomic_primitive`) ni usa `guardar_estado_partida`/`guardar_campaña`
  (`test_writer_single_no_event` espía el writer y prohíbe el conmutador).
- **G-E1 intacto:** `estado_partida.json -> {escribir_estado_partida_por_texto}` exacto.
- **G-L estrecha:** sólo se añade `estado/migracion_transforms.py` (caller administrativo).
- **PRIMITIVOS_ATOMICOS:** sin cambios.
- **Zero event:** `test_zero_event_byte_identical` ⇒ `eventos.jsonl` bytes/size/sha256 iguales.
  El form v1→v2 no apenda `campaña_creada`.

## 10. Idempotencia / existente

- `test_idempotent_second_run`: segunda corrida ⇒ `YA_ACTUAL`; `M`, `meta`, `eventos` y selector
  byte-idénticos; sin efectos duplicados.
- `test_existing_v2_no_rewrite`: `M` v2 válido ⇒ no-op, bytes intactos (no «normalización»).
- `test_v1_published_serialization_is_canonical`: la publicación usa
  `EstadoPartida.model_dump_json(indent=2)` (serializador del owner).

## 11. Aislamiento

- `test_target_isolation`: transformar A deja B byte-idéntica (M v1 de B sigue v1).
- `test_selector_campana_activa_independent`: selector y `campaña_activa` apuntando a B no redirigen
  el target A ni determinan `campaña_id`; el selector no cambia.

## 12. Legacy v1 / absent-M: resultados reales

- **M v1 (happy):** los 7 conservados verbatim + 7 fronteras `FORMA_V2_NULL` ⇒ `PUBLICADO` (form v2).
  El M resultante **no es `current clean`**: `_fronteras_todas_null` ⇒ admisión `RECOVERY_REQUIRED`
  (W4/W5). No hay `M` parcial ni defaults.
- **L3 (sin M):** sólo `campaña_id` y `version_schema` publicables; 13 requeridos `UNKNOWN` ⇒
  `RECOVERY_REQUIRED`. **No se crea `M`** (autoridad §5.7 + segunda review: «ningún campo `M` es
  publicable en L3»).
- **Conflicto:** `test_conflict_campana_id_narrativa` y `test_v1_payload_campana_id_conflict` ⇒
  `CONFLICT` ⇒ `RECOVERY_REQUIRED`, 0 `M`.

## 13. Real storage — evidencia read-only (sin publicar)

Extractor read-only sobre las 4 campañas reales (no se ejecutó `transformar`/publicación):

| campaña | clase | publicable | bloques |
|---|---|---|---|
| `campana_bench_a` | L3 | `campaña_id`, `version_schema` | 13 (id + conservados + fronteras) |
| `campana_demo` | L3 | `campaña_id`, `version_schema` | 13 |
| `campana_qa_turno` | L3 | `campaña_id`, `version_schema` | 13 |
| `campana_tyr` | L3 | `campaña_id`, `version_schema` | 13 |

`TREE UNCHANGED: True`; 49 ficheros; 0 `meta.json`/`M`/selector. **Storage real intacto.**

## 14. Gates (counts reales)

```
W0  pytest -q tests/test_backup_r1_06.py                 -> 23 passed
W1  pytest -q tests/test_migracion_deteccion_r1_06.py    -> 38 passed
W2  pytest -q tests/test_migracion_r1_06.py              -> 39 passed
W3  pytest -q tests/test_migracion_transforms_r1_06.py   -> 44 passed
R1-05 crash (commit_crash + e2e_crash_matrix)            -> 33 passed
guards (6 ficheros)                                      -> 141 passed
full pytest -q                                           -> 3494 passed in 267.38s
ruff check src tests scripts                             -> All checks passed!
ruff format --check src tests scripts                    -> 311 files already formatted
mypy src/dm_agent                                        -> Success: no issues found (96 files)
check_perfil / check_linea_base                          -> ✓ / ✓
```

## 15. Sensitivities (mutación temporal; restaurada)

| sensibilidad | mutación | test | resultado |
|---|---|---|---|
| default fabrication | `campos_bloqueantes` ⇒ `()` | `test_v1_missing_turno_blocks` | **RED** |
| partial publication | bloqueantes sin el primero (14/15) | `test_v1_missing_turno_blocks` | **RED** |
| heuristic session | L3 conservados ⇒ DIRECTLY_PRESENT | `test_l3_all_fields_adjudicated` | **RED** |
| wrong target | `_adjudicar_campana_id` target no explícito | `test_selector_campana_activa_independ.` | **RED** |
| direct write | writer ⇒ `_escribir_json_atomico` | `test_auditoria_rutas_mutacion.py` | **RED** (2 failed) |
| M-1 physical-U | `_exigir_sin_u_pendiente` ⇒ `return` | `test_pending_u_blocks` + 3 `test_m1_*` | **RED** (4 failed) |
| M-2 fsync_dir | quitar `fsync_dir(parent)` del writer | 3 `test_m2_*` | **RED** (3 failed) |

Restauración verificada (`diff -q` + `sha256` pre/post idénticos); W3 focal vuelve a 44 passed.
0 mutación residual.

## 16. Diff boundary y scope

- **Modificado (tracked):** `tests/test_auditoria_rutas_mutacion.py` (guard G-L);
  `src/dm_agent/estado/gestor.py` (M-2); `scripts/r1_05/escenarios_commit.py` +
  `scripts/r1_05/escenarios_w13.py` (M-2, ordinal `fsync` del instrumento de crash).
- **Nuevos:** `src/dm_agent/estado/migracion_transforms.py` (M-1),
  `tests/test_migracion_transforms_r1_06.py` (M-1/M-2), `.scratch/r1-06-impl/w3/`.
- **0 staged**, **0 commit**.
- **No** W4-W7: sin startup integration, sin journal, sin retirada de fallbacks, sin `M` transform de
  storage real, sin `meta.json` repair (fuera de alcance de esta wave).

## 17. Test-gap ownership

- **G3** (reconciliación L4/L5 por evidencia, `UNDECIDABLE`→fail-closed): **cerrado por W3**.
- **G11**(marcador/versión multi-fichero): parte de transform v1→v2 y idempotencia **en W3**; el
  marcador/journal queda **W5**.
- **W4-W7:** G4 (clase B/arranque), G8 (interrupción), G12 (meta corrupto), G13 (UX) permanecen.

## 18. Limitaciones / LOW no bloqueantes

- **W3-I1 (adjudicado A):** el PLAN §5.7 está redactado para **L3**. W3 interpreta el form
  `M` v1→v2 como publicación autorizada de los 7 campos conservados + 7 fronteras
  `FORMA_V2_NULL` (001), **sin** afirmar historia. Sol lo adjudicó **A (CONFORME)**: es semántica
  de transformación autorizada (NK14.1), no inferencia histórica. No se reabre.
- **M-1 (CLOSED):** pending-U revalidado físicamente; `diagnostico.tiene_u` deja de ser autoridad.
- **M-2 (CLOSED):** `fsync_dir(parent)` añadido al writer del `M`; fallo ⇒ no éxito.
- **W-1 (LOW):** `escribir_estado_partida_por_texto` no crea snapshot de M v1 antes de publicar
  (el backup W0 sí lo cubre); no es load-bearing.
- **W-2 (LOW):** no se implementa la reparación de `meta.json` corrupto (D4, owner W3/W6); el foco
  load-bearing de W3 es `M`. Documentado como no-goal de esta wave.
- **W-3 (LOW):** W1 seguirá clasificando el post-W2/handoff como `unknown`/`mixed` (L-1 de W2,
  owner W5); W3 lo consume sin reinterpretarlo.

---

## CLOSURE TABLE

```
SCHEMA:                  15/15 COVERED
FRONTIERS:               EXACT AUTHORITY (CAMPOS_FRONTERA_V2)
PROVEN NULL ≠ UNKNOWN:   YES
UNKNOWN REQUIRED BLOCKS: YES
CONFLICT BLOCKS:         YES
14/15 BLOCKS:            YES
SCHEMA DEFAULT AS HIST:  NO
HEURISTIC LATEST:        NO
mtime/ctime AS HISTORY:  NO
M PARTIAL WRITE:         NO
WRITER:                  SINGLE (escribir_estado_partida_por_texto)
BACKUP REQUIRED:         YES
BACKUP TARGET BOUND:     YES
TOCTOU:                  SAFE (S1, fingerprint)
PENDING U:               BLOCKS (PHYSICAL REVALIDATION)
M PUBLICATION DURABLE:   YES (fsync_dir after replace)
EVENTS:                  BYTE-IDENTICAL
LEGACY SOURCES:          PRESERVED
SELECTOR DETERMINES M:   NO
campaña_activa DETERM.:  NO
REAL STORAGE:            UNTOUCHED
STARTUP INTEGRATION:     NO
JOURNAL:                 NO (W5)
W4-W7 EARLY:             NO
W0:                      23 PASS
W1:                      38 PASS
W2:                      39 PASS
W3:                      37 PASS
FULL:                    3487 PASS
QUALITY:                 GREEN
STAGED:                  0
COMMIT:                  NONE
```

**STATUS: READY FOR SOL W3 REVIEW.**
