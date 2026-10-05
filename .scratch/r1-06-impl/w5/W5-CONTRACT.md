# W5-CONTRACT — Migración interrumpida + reanudación idempotente + mixed-schema (R1-06)

> **Extracción literal** del PLAN R1-06 congelado
> (`doc/plans/2026-10-01-r1-06-recuperacion-migracion-storage-legacy.md`), de
> `ADJUDICACION-R1-06.md` (D5/D6/D7), `PLAN-FREEZE-R1-06.md`, `LEGACY-MATRIX-R1-06.md`,
> `TEST-GAP-R1-06.md`, y de los cierres W0-W4 (W2 review L-1, W3 closure M-1/M-2, W4 closure
> LOW-1/2/3 + PLAN RISK).
> **No crea autoridad nueva.** Donde el PLAN y el prompt de wave difieran, **gana el PLAN** y la
> discrepancia se registra en §15.
>
> Base de implementación: `41530f2753056b8272fb10b6071b2396c6dc1e04`
> (R1-06 W4 CLOSED AND COMMITTED, `main`).

---

## 1. Objetivo W5 (literal, PLAN §8 W5:592-615)

- **ID:** W5.
- **Objetivo:** comportamiento definido ante crash en cada ventana; **adjudicación física**;
  exactly-once; mixed-schema.
- **Authority:** AGENTS §10/§16; D5/D7; §5.5/§5.6/§6 de este PLAN.
- **Entrada:** journal + backup en cualquier estado.
- **Salida:** migración completada o `FALLIDO_UNDECIDABLE`/`RESTORE-REQUIRED`.
- **Owner modules:** `estado/migracion.py` (journal), `nucleo/arranque.py` (detección).
- **New files:** ninguno (consolida W2/W3).  ← ver discrepancia D-1 §15.
- **Modified files:** `estado/migracion.py`, `nucleo/arranque.py`.
- **Invariantes:** re-verificación del backup en cada retry; transforms idempotentes; adjudicación
  física por artefacto; no doble migración; el journal **no** sustituye la inspección del disco.
- **Algoritmo:** al arranque, si `journal` existe y `fase != DONE` → reanudar por adjudicación
  física (§5.5); clasificar mixed-schema (§5.6) en
  DETECTABLE/RESUMABLE/ROLL-FORWARD/RESTORE-REQUIRED/UNDECIDABLE; physical-write-before-journal:
  no reescribir, avanzar journal durablemente.
- **Migration states:** todos.
- **Crash windows:** CW1-CW8 completas + physical-write-before-journal.
- **Tests:** filesystem (kill entre fases), hard-kill, unit, mixed-schema fixtures.
- **Negative tests:** reejecutar tras `DONE` ⇒ no-op; borrar `migracion_id` ⇒ doble migración
  detectable; journal “avanzado” sin artefacto físico ⇒ fail-closed.
- **Sensitivity:** eliminar la marca `publicado` ⇒ doble publicación detectable; confiar sólo en
  journal ⇒ rojo.
- **Focal regression:** `test_e2e_crash_matrix.py`, suite.
- **DoD:** toda ventana tiene acción determinista; retry idempotente; mixed-schema clasificado.
- **Dependencies:** W0-W4.
- **Non-goals:** no introduce un segundo coordinador de gameplay.

---

## 2. Reglas absolutas (load-bearing)

1. **PHYSICAL STATE OUTRANKS STALE JOURNAL.** El journal declara **intención**; la realidad física
   de los artefactos manda. Un journal no convierte artefacto ausente en presente, hash mismatch en
   success, meta corrupta en válida, `M` conflictiva en current (§4.8, §5.5, PLAN-FREEZE).
2. **Migration journal ≠ gameplay `U`.** El journal administrativo
   (`storage/campañas/<c>/migracion/`) **no** reutiliza `TurnoPendiente`, `effect_seq`, proofs ni
   `ConfirmedEventAnchor`; **no** escribe eventos gameplay (D7, §4.1, PLAN-FREEZE).
3. **Backup before mutation.** Ninguna mutación legacy sin backup **VERIFIED** re-verificado
   (§4.2, §6).
4. **Orden frente a `U` pendiente (D6):** `R0-03 → admitir_unidad`; si hay `U` presente, recovery
   R1-05 primero. **No se migra por debajo de una `U` pendiente** (§4.3, §6).
5. **No heuristic history.** `mtime`/`ctime`/orden de directorio/«más reciente»/`Sesion.ultima`/
   texto narrativo **no** fabrican autoridad (§4.4).
6. **Campaign isolation.** Detección, backup, journal, transforms y publicación son per-campaign.
7. **Fail-closed.** Clasificación ambigua o transform `UNDECIDABLE` ⇒ no se muta.
8. **Startup ≠ mutación de migración.** W4-A1=A se preserva: `reconciliar_arranque` es read-only y
   sólo `READY` continúa. W5 **no** reabre W4-A1=A: la reanudación mutadora es **administrativa**
   (`migrar-storage`), nunca automática en el startup (§7.2; R1-05 §22.1; W4 closure LOW-1).
9. **Todo write de W5 tiene recovery/adjudicación en W5 misma.** No se depende de W6/W7 para
   recuperar output durable W5 (task §30).
10. **Retención de backup (D5):** sin borrado automático; se conserva al menos el backup original
    pre-migración.

---

## 3. Journal schema (literal, PLAN §5.1)

**Ruta exacta:** `storage/campañas/<c>/migracion/journal.json`
(+ `manifest.json`/`manifest.sha256` del backup en `storage/_backups/<c>/<migracion_id>/`).

**Modelo Pydantic `JournalMigracion` (versión 1):**

| campo | tipo | significado |
|---|---|---|
| `version_journal` | int (=1) | gate de formato del journal |
| `migracion_id` | str (uuid4 hex) | identidad de **esta** migración |
| `campaign_id` | str | aislamiento por campaña |
| `clase_origen` | str | clase detectada (L3/L4/L5/…) |
| `fase` | enum | ver §4 |
| `backup_dir` | str (rel) | ruta del backup |
| `backup_manifest_sha256` | str \| None | huella del **companion** `manifest.sha256` verificado |
| `backup_verificado` | bool | backup re-verificado |
| `artefactos` | dict[str, enum §5] | adjudicación física por artefacto |
| `publicado` | bool | `current` publicado |
| `creado_en` | str | **informativo**, nunca autoridad |
| `motivo_fallo` | str \| None | para `FALLIDO_UNDECIDABLE` |

Requisitos de schema:

- Gate estricto de `version_journal` (≠1 ⇒ fail-closed; nunca parsear como latest ni usar default).
- `campaign_id` no vacío y **bound**: el journal de A no se aplica a B (identity explícita).
- `migracion_id` no vacío; liga journal↔backup.
- `creado_en` **informativo**: nunca participa en adjudicación.
- Provenance de la huella del companion NO vive dentro del manifest (backup no autoreferente, §6).

---

## 4. Phase enum (literal, PLAN §5.2)

```
AUSENTE ──(W1 detecta migrable)──▶ DETECTADO
DETECTADO ──(crear backup)──▶ BACKUP_PENDIENTE
BACKUP_PENDIENTE ──(copias + manifest COMPLETE + companion)──▶ BACKUP_VERIFICADO
BACKUP_VERIFICADO ──(inicia adopción/registro)──▶ ADOPTANDO
ADOPTANDO ──(meta.json current verificado físicamente)──▶ ADOPTADO
ADOPTADO ──(transform(s) de M si procede)──▶ RECONCILIANDO
RECONCILIANDO ──(todas las transforms `aplicado` físicamente)──▶ APLICADO
APLICADO ──(publicación atómica de current)──▶ PUBLICADO
PUBLICADO ──(marca DONE)──▶ DONE
cualquiera ──(ambigüedad)──▶ FALLIDO_UNDECIDABLE   (terminal, requiere humano)
```

**Nombre de enum:** `FaseMigracion` (StrEnum) con los valores **exactos** anteriores.
`AUSENTE` es un estado lógico (no hay `journal.json`); los demás son valores de `fase`.
**No inventar** `STARTED`/`DONE`/etc. ajenos al PLAN.

**Monotonía:** no se permite regresión arbitraria de fase (p. ej. `APLICADO → ADOPTANDO`) salvo
una transición de recovery expresamente autorizada por la matriz. `FALLIDO_UNDECIDABLE` es
terminal.

---

## 5. Artifact verdict enum (literal, PLAN §5.5)

| veredicto | significado | acción |
|---|---|---|
| `INTENDED` | journal lo declara, aún no inspeccionado | inspeccionar |
| `PHYSICALLY_ABSENT` | no existe | aplicar transform |
| `PHYSICALLY_PRESENT_VALID` | existe y coincide con la salida esperada (contenido/hash/schema) | **no reescribir**; marcar `aplicado` durablemente |
| `PHYSICALLY_PRESENT_INVALID` | existe y no coincide | `FALLIDO_UNDECIDABLE` / restore-required |
| `AMBIGUOUS` | no se puede demostrar equivalencia | fail-closed |

**Nombre de enum:** `EstadoArtefacto` (StrEnum) con los valores exactos anteriores.

**Artefactos del conjunto W5** (derivados del PLAN + módulos W0-W4; el PLAN *no* los enumera
literalmente como enum, pero §5.6 sí fija cuáles participan):

| artefacto | owner | reader | writer | rol en adjudicación |
|---|---|---|---|---|
| `backup` (`_backups/<c>/<mid>/manifest.json` + `manifest.sha256` + `files/`) | W0 | W5 | W0 `crear_backup` | precondición VERIFIED |
| `meta.json` | W2 | W1/W4/W5 | `GestorEstado.escribir_meta_por_texto` (único) | phase ADOPTADO |
| `estado_partida.json` (`M`) | W3 | W1/W4/W5 | W3 `transformar_estado_legacy` (primitivo durable) | phase APLICADO |
| `seleccion_campana.json` | W2 (§5.3) | W1/W5 | `guardar_seleccion_de_campaña` (único) | fase según §5.3; no se reescribe por defecto |
| `journal.json` | W5 | W5 | W5 (writer único) | intención; nunca proof |
| `eventos.jsonl` | R1-05 | W1 | gameplay (nunca W5) | **byte-idéntico**; W5 no lo toca |
| `turno_pendiente.json` (`U`) | R1-05 | W1/W4/W5 | R1-05 | gate D6; no se migra por debajo |
| legacy sources (`narrativa/entradas.jsonl`, `fichas/`, `combates/`, `sesiones/`) | legacy | W1/W3 | nadie en W5 | evidencia read-only; no cleanup |

---

## 6. Macro-phase × artifact matrix (literal, PLAN §5.6)

| macrofase | `meta.json` | `M` | selector | journal | si no casa |
|---|---|---|---|---|---|
| `AUSENTE/DETECTADO` | legacy (sin current) | legacy/ausente | S0/S1 ajeno | ausente | hay current ⇒ mixed-schema |
| `BACKUP_*` | legacy | legacy/ausente | sin cambio | DETECTADO→VERIFICADO | coherente si backup existe |
| `ADOPTANDO/ADOPTADO` | current (bytes esperados) | legacy/ausente | según §5.3 | ADOPTADO | `meta` current + journal previo ⇒ mixed-schema |
| `RECONCILIANDO/APLICADO` | current | v2 reconciliado o ausente | sin cambio | RECONCILIANDO/APLICADO | `M` v2 sin journal ⇒ mixed-schema/UNKNOWN |
| `PUBLICADO/DONE` | current | current o fail-closed | final | DONE | cualquier otro ⇒ no `current clean` |

Cualquier combinación que no case con la fase declarada ⇒ `MIXED_SCHEMA`/`UNKNOWN` ⇒ fail-closed o
restore-required; **nunca** `ADMITIDO`.

**W5 materializa la matriz exhaustiva** (`macro-fase` × estado físico de cada artefacto) con la
taxonomía de decisión: **DETECTABLE / RESUMABLE / ROLL-FORWARD / RESTORE-REQUIRED / UNDECIDABLE**
(§5.6). Debe ser **data-driven** y demostrar que toda fila normativa tiene owner/acción (task §92).

---

## 7. Physical states por artefacto (no solo exists/not-exists)

Cuando el PLAN lo exija, distinguir: `ABSENT`, `VALID_EXPECTED`, `VALID_CONFLICTING`, `CORRUPT`,
`PARTIAL/TEMP`, `WRONG_CAMPAIGN`, `TAMPERED`, versión legacy/current. No se reduce a
`exists()`/`not exists()` (task §12).

---

## 8. Backup contract relevante a W5 (literal, PLAN §6)

- **Cuatro estados:** `CREATED`, `COMPLETE`, `VERIFIED`, `RESTORABLE`.
- `VERIFIED`: `manifest.sha256` companion validado + hashes/tamaños recomputados.
- `RESTORABLE`: `VERIFIED` + inventario completo + rutas confinadas + restore probado a root
  temporal + árbol restaurado re-verificado.
- **Un backup sin `VERIFIED` no autoriza mutación.**
- **Re-verificación en cada retry:** no se confía en el flag; se re-verifica contra los bytes
  copiados y su companion.
- **Restore:** operación **administrativa**, nunca automática en startup; destino explícito;
  sin path traversal; si el destino no está vacío ⇒ fail-closed salvo operación explícita.
- **ENOSPC:** source intacto; journal interpretable; restart seguro.
- **Exclusión S1/TOCTOU:** single-process por campaña; source alterado entre inventario y
  verificación ⇒ backup NOT VERIFIED ⇒ no autoriza mutación.

---

## 9. Durabilidad del journal (writer único)

- **Writer único:** `estado/migracion.py` (W5). Ningún otro módulo abre/escribe `journal.json`.
- **Publicación durable:** `tmp write → fsync(file) → os.replace → fsync_dir(parent)` (primitiva
  `dm_agent.estado.io._escribir_json_atomico` + `fsync_dir`; no repetir el bug M-2 de W3).
- **Faults** (tmp write / file fsync / replace / dir fsync): nunca partial JSON ni success falso; el
  estado físico resultante debe ser adjudicable en la siguiente ejecución.
- **No journal-as-lock:** la mera existencia del journal no es lock infalible; modelo S1
  single-process/exclusive; un journal stale debe poder adjudicarse (task §8).

**Seam de fault-injection:** exponer el writer durable con un punto de inyección de fallo
(monkeypatch de una función interna) para poder simular cada boundary en tests, sin cambiar la
semántica productiva.

---

## 10. Decisión resume / restore / fail (W5)

Para cada combinación (fase del journal × estado físico):

1. **Físico completo y válido** (artefacto final coincide con la salida esperada aunque el journal
   esté atrás) ⇒ **ROLL-FORWARD**: reconocer el step aplicado, **no reescribir**, avanzar/cerrar el
   journal durablemente.
2. **Físico ausente y fase atrás** ⇒ **RESUMABLE**: aplicar el step (con backup VERIFIED
   re-verificado y gate `U` D6).
3. **Físico presente inválido / conflicto** ⇒ **RESTORE-REQUIRED** si hay backup RESTORABLE
   (restore vía W0 `restaurar_backup`, operación administrativa) o **UNDECIDABLE** fail-closed.
4. **Combinación no prevista** ⇒ **UNDECIDABLE** (`FALLIDO_UNDECIDABLE`) / `RECOVERY_REQUIRED`;
   sin nearest-match heuristics.
5. **Sin journal y sin evidencia de migración** (p. ej. L3 pristine) ⇒ **no es interrupción**;
   sigue `MIGRATION_REQUIRED` (W4) o la clase de W1; **no se crea journal** ni se empieza a
   “recover” (task §60).
6. **Tras `DONE`** ⇒ `ALREADY_COMPLETE` / no-op; sin writes salvo finalización de journal si el
   contrato la exige (task §44).
7. **Backup no VERIFIED / tampered / wrong campaign** ⇒ no se reanuda, no se muta; fail-closed
   accionable.
8. **`U` física presente** (aunque el journal exista y esté avanzado) ⇒ R1-05 first; no migrar por
   debajo (task §22/§23).

**No blind replay:** antes de cada efecto administrativo se comprueba la postcondition física; si ya
está satisfecha, no se duplica (task §18/§67).

**Post-recovery validation:** tras resume/restore se re-ejecuta el diagnóstico físico; no se asume
éxito por no haber lanzado error; el final debe ser el state exacto autorizado (task §78).

---

## 11. Escritura de fases: orden journal↔artefacto

El PLAN fija la ventana *physical write succeeds → process dies → journal not advanced* (§5.5). Es
decir, el orden **artefacto físico antes de avanzar el journal** para los steps mutadores; el journal
se avanza **después** de confirmar la postcondition física. El crash matrix debe cubrir ambos lados
(task §72). No se inventa un orden uniforme distinto del PLAN.

---

## 12. Startup / admin integration

- **Startup (W5-owned detection, `nucleo/arranque.py`):** W4-A1=A se preserva. La integración de W5
  en el startup es **adjudicación read-only**: dado `journal + artefactos`, resolver el outcome de
  migración interrumpida a un estado **seguro** o a un **fail-closed accionable**. **No muta** en el
  startup; no crea sesión ni gameplay. La reanudación mutadora queda en el entry point
  administrativo.
  - Si el estado físico ya es `current clean`/`DONE` completo ⇒ puede continuar (equivalente al
    `READY` de W4).
  - Si está interrumpido y resumible ⇒ fail-closed accionable apuntando a `migrar-storage --resume`.
  - Si es `UNDECIDABLE`/`RESTORE-REQUIRED` ⇒ fail-closed accionable.
- **Admin (`migrar-storage`):** añade el comportamiento de **resume** de una migración interrumpida
  por identidad explícita. La UX exacta (`--resume` u operación automática de resume) se decide por
  el PLAN: §8-W5 dice “al arranque ... reanudar”, pero el startup no muta (regla 8). Por tanto el
  resume vive en el admin entry point, ligado a `--campaña <id>` explícito. **No** se inventa un
  flag si el PLAN no lo fija; el entry point `--campaña <id>` reanuda una migración interrumpida
  detectada por journal. (Registrar en §15 como D-2.)
- `--seleccionar`, `--todas`, `--dry-run` conservan su semántica W2 (§5.3). Una operación de
  resume **no reescribe el selector** por defecto (§5.3 regla 2).

---

## 13. Crash windows + physical-write-before-journal

`CW1-CW8` **no están enumeradas literalmente** en el PLAN congelado (sólo se referencian en §8
W2/W3/W5 y en la segunda review). **No se inventan etiquetas**: los crash points se derivan de los
**durable steps reales de W5/W2/W3** (task §65):

Por cada step durable:
- **(a) before step** (nada escrito),
- **(b) after physical artifact commit, before journal advance** (physical-write-before-journal),
- **(c) after journal advance** (o journal fsync incompleto).

Steps durables: `journal`(tmp/fsync/replace/fsync_dir), `backup`(manifest COMPLETE/companion/VERIFIED),
`meta.json`(W2), `M`(W3), `selector`(W2), `publicado`/`DONE` finalización.

Cada fila debe tener **acción determinista** al restart (task §65). `test_e2e_crash_matrix.py`
(focal regression) y el harness hard-kill (`scripts/r1_05/crash_harness.py`, reutilizable) son la
referencia para hard-kill real (task §66); no se mockea la propiedad de atomicidad.

---

## 14. Error outcomes / taxonomía

- `ALREADY_COMPLETE` (o equivalente) tras `DONE`.
- `MIGRATION_REQUIRED` (pristine L3 sin journal; W4).
- `RESUMABLE` (interrumpida con backup VERIFIED re-verificado y sin `U`).
- `RESTORE-REQUIRED` (físico inválido/conflicto + backup RESTORABLE).
- `UNDECIDABLE` / `FALLIDO_UNDECIDABLE` (combinación no prevista / journal corrupto / versión
  desconocida / wrong campaign).
- `RECOVERY_REQUIRED` (R1-05 manda; `U`).
- Errores tipados accionables para: no journal, stale journal, corrupt journal, wrong target, backup
  inválido, pending U, resumable interrupted, unrecoverable, complete (task §59). **Sin traceback**
  para estados esperados en el borde CLI/startup.

**Corrupt journal:** no ignore, no delete, no start a new migration on top ⇒ fail-closed (task §39).
**Unknown `version_journal`:** fail-closed; no parse como latest (task §40).
**Multiple journals:** si el path model permite sólo uno por campaña, múltiples candidatos ⇒
conflicto, no “latest wins” (task §42).
**Temp residues:** seguir el primitive/policy; no seleccionar «el más reciente» (task §41).

---

## 15. Discrepancias y observaciones (PLAN gana)

| # | prompt/observación | PLAN congelado | resolución |
|---|---|---|---|
| **D-1** | W5 “New files: ninguno” | §8-W2 listaba `esquemas/migracion.py` (journal) como new file; §7.1/§8-W5 asignan el journal a W5 | W5 implementa `JournalMigracion` en `src/dm_agent/esquemas/migracion.py` (el schema no existe hoy). El journal se consolida en `estado/migracion.py` + `arranque.py`. Recoge la contradicción ya registrada por W2 review **L-1**. |
| **D-2** | Resume admin UX | §8-W5 dice “al arranque ... reanudar”; W4-A1=A prohíbe mutación en startup | El resume mutador vive en el admin (`migrar-storage --campaña <id>`), ligado a identidad explícita. El startup sólo adjudica read-only y fail-closed. **No se introduce flag nuevo** salvo que el PLAN lo fije; la operación de resume es la continuación del mismo entry point sobre un journal interrumpido. |
| **OBS-1** | `CW1-CW8` no enumeradas en el PLAN congelado | referenciadas pero no listadas | Se derivan de los durable steps (task §65). No es HARD STOP: §5.5/§5.6 sí fijan la semántica de cada ventana. |
| **OBS-2** | W1 `interrupted`/`mixed_schema` hoy: `backup` presente + estado parcial ⇒ `interrupted=True` | §5.5/§5.6 | W5 adjudica esas shapes: sólo `LEGAL W2→W3 interrupted` (journal con `migracion_id`) es resumible; backup aislado sin journal **no** basta. Resuelve el LOW **L-1** de W1 desde el owner W5. **No** se cambia W1 salvo mínimo autorizado. |
| **OBS-3** | W4 closure `PLAN RISK`: pristine L3 real bloqueada | PLAN §5.7 / D5 | W5 **no** resuelve ni inventa evidencia; L3 pristine sigue `MIGRATION_REQUIRED`. No se añade branch de continuidad. |

---

## 16. DoD W5 (literal + operacional)

- Toda ventana de crash tiene **acción determinista** (matriz + crash points).
- **Retry idempotente** (mismo `migracion_id`; bytes estables; sin doble meta/M/selector/backup).
- **Mixed-schema clasificado** (DETECTABLE/RESUMABLE/ROLL-FORWARD/RESTORE-REQUIRED/UNDECIDABLE).
- **Physical > journal probado** por sensibilidad.
- **Journal administrative only**, separado de `U`; `eventos.jsonl` byte-idéntico.
- **Backup BOUND** y re-verificado; `U` R1-05 first; `meta` W2 reutilizado; `M` W3 reutilizado;
  W3-I1=A preservado.
- Pristine L3 **no** tratado como interrumpido.
- W4-A1=A preservado; startup fail-closed hasta adjudicar seguro.
- W6/W7 ausentes.
- Gates verdes (W0-W5 focal, startup/precedence, crash R1-05, conformance, guards, quality, full).

---

## 17. Non-goals (literal, PLAN §8 W5)

- No introduce un segundo coordinador de gameplay.
- No retira fallbacks (W6).
- No conformance final (W7).
- No inventa evidencia histórica para L3 pristine.
- No toca `U`/C2-LITE/proofs/`ConfirmedEventAnchor` (R1-05 FROZEN).
- No cambia W3-I1=A ni debilita W4-A1=A.

---

## 18. HARD STOP check (antes de implementar)

| condición | ¿dispara? | evidencia |
|---|---|---|
| PLAN no define phase set suficiente | **NO** | §5.2 enumera fases exactas |
| phase×artifact matrix ambigua | **NO** | §5.6 fija la matriz macro; W5 la materializa |
| journal no recuperable por W5 | **NO** | §8-W5 owner del journal; §5.5 recovery |
| W5 requiere inventar 13 campos L3 | **NO** | §5.7; pristine L3 sigue bloqueada |
| W5 requiere retirar FB-2 | **NO** | FB-2 es W6 |
| W5 requiere cambiar W3-I1=A | **NO** | W3 intacto |
| W5 requiere debilitar W4-A1=A | **NO** | startup read-only; resume admin |

**Sin HARD STOP.** Procede implementación W5.

---

## 19. Test plan (task §91 + PLAN §8 W5)

Archivo focal: `tests/test_migracion_interrumpida_r1_06.py` (naming real del repo).
Cubrir como mínimo: journal schema/version, single writer, journal durability (fault injection),
wrong campaign, corrupt journal, unknown version, stale journal, physical ahead, journal ahead,
backup invalid/tampered/wrong-campaign, pending U, W2→W3 legal interruption, arbitrary mixed,
resume idempotence, restore branch, resume branch, unrecoverable branch, pristine L3 negative,
cross-campaign isolation, symlink safety, startup blocking, post-recovery validation, DONE no-op.
Matriz data-driven de fase × artefacto.

Sensibilidades obligatorias (temporales, restauradas byte-idénticas):
trust-journal-over-physical ⇒ rojo; replay artifact ⇒ rojo; skip pending-U ⇒ rojo; pristine L3 as
interrupted ⇒ rojo; wrong target ⇒ rojo; no dir-fsync journal ⇒ rojo; stale journal replay ⇒ rojo.
