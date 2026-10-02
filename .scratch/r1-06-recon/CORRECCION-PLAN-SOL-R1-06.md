# CORRECCIÓN DEL PLAN R1-06 TRAS REVIEW SOL

> Corrección **PLAN-ONLY**. Base `fc3b16b03fd52c8fc02e2c925ff309e2b23ec823` (`main`), R1-05 FROZEN.
> Entrada: `doc/plans/2026-10-01-r1-06-recuperacion-migracion-storage-legacy.md`,
> `ADJUDICACION-R1-06.md`, `VERIFICACION-SOL-R1-06-PLAN.md` (histórico, intacto y ROJO).
> No se implementa, no se modifica `src/`, `tests/`, `docs/`, `doc/` (excepto el PLAN), no se hace
> commit ni staging.

---

## 1. Cierre de findings

| finding | estado | plan section changed | new invariant | new test/proof | por qué es mínimo |
|---|---|---|---|---|---|
| **C-1** | **CLOSED** | §5.4 (nueva), §7 W2 | registro legacy = adopción administrativa; **0** eventos; **0** `campaña_creada`; `eventos.jsonl` inmutable; G-L autorizado; `creado_en` derivado o fail-closed | `eventos.jsonl` sin cambios + writer sin evento + `creado_en` no derivable ⇒ fail-closed | sólo añade §5.4 y ajusta W2; no toca R1-05 ni el esquema `Campaña` |
| **M-1** | **CLOSED** | §7.1/§7.2 (nueva), §7 W2 | entry point `migrar-storage --campaña <id>` por identidad; startup **no** lo usa como heurística | E2E de migrar varias campañas no registradas por identidad | añade entry point y separa A (admin) de B (startup); no altera R1-04 |
| **M-2** | **CLOSED** | §5.7 matriz de campos, §7 W3/W4 | clase B = reconciliación por evidencia; `UNKNOWN ⇒ no publicar M ⇒ fail-closed`; all-or-nothing; se abandona “bootstrap B” | S-M1…S-M5 (proof ausente ⇒ no `M`; default inyectado ⇒ rojo; `M` parcial ⇒ mixed-schema) | reencuadra W3/W4 y añade matriz real; no inventa semántica R1-05 |
| **M-3** | **CLOSED** | §5.3 (nueva), §7 W2/W6 | selector S0-S5; S1 gana; `campaña_activa` no sobreescribe S1; S2/S3 fail-closed; publicación atómica/idempotente con backup | contradicción de selector + aislamiento cross-campaña + sensitivity `campaña_activa` | sólo formaliza estados y precedencia ya implicados por R1-04 |
| **M-4** | **CLOSED** | §6 (reescrito) | manifest **no** autoreferente (`manifest.sha256` companion); CREATED/COMPLETE/VERIFIED/RESTORABLE; restore a root explícito; ENOSPC source intacto | restore+re-verificación, hash mismatch, manifest incompleto, ENOSPC, path traversal | reescribe el contrato ya existente; no añade artefactos de gameplay |
| **M-5** | **CLOSED** | §7 W3, §5.4 | `001` = transform de referencia, **no** writer productivo; W3 usa transform pura + writer durable | equivalencia lógica con `001` + `fsync_dir` + backup unificado | separa transform pura de publicación; no reescribe `001` |
| **M-6** | **CLOSED** | §5.5/§5.6 (nuevas), §5.2, §7 W5 | journal = intención; adjudicación física por artefacto; physical-write-before-journal; MIXED_SCHEMA/L9 por fases | hard-kill con write físico antes de journal + mixed-schema fixture | modela por invariantes/fases, no 2^N; no añade producto |
| **M-7** | **CLOSED** | §12, §13 | OQ1/OQ2 cerradas; wave count = 8; W0 unificada | checklist §12 | sólo elimina ambigüedad documental |

---

## 2. Detalle por finding

### C-1 — Legacy registration sin fabricar historia

- **Problema confirmado:** `transicion.guardar_campaña` exige ≥1 `Evento` (`_preparar`, I-2) y lo
  apenda a `eventos.jsonl`; `gestor.escribir_meta_por_texto` es test/conmutador y está cubierto por
  G-L (`PERMITIDOS_GL = {"estado/gestor.py", "estado/transicion.py"}`).
- **Corrección (PLAN §5.4, ronda 2 R-1):** capability administrativa `adoptar_campaña_legacy` en
  `src/dm_agent/estado/adopcion_legacy.py`, autorizada en G-L **sólo como caller administrativo** y
  que **delega en el único writer físico** `gestor.escribir_meta_por_texto`; sin eventos, sin segundo
  writer, sin ampliar `PRIMITIVOS_ATOMICOS`, idempotente, per-campaign, con backup VERIFIED previo.
  `eventos.jsonl` byte-idéntico (bytes/size/sha256).
- **Separación escrita:** `REGISTRO ADMINISTRATIVO LEGACY != CREACIÓN HISTÓRICA DE CAMPAÑA`.

### M-1 — Entry point productivo

- **Problema confirmado:** `resolver_campaña` corre en `SesionInteractiva.__init__` antes de
  `_arranque_normativo`; `validar_registrada` rechaza legacy con `--campaña`; sólo `campana_demo`
  alcanza `DELEGADO_R1_06`.
- **Corrección (PLAN §7.1):** entry point `dm-agent migrar-storage` (con `--campaña`, `--dry-run`,
  `--seleccionar`) que valida id/root y migra por identidad, sin depender de `meta.json`/selector/
  `Sesion.ultima`/`mtime`. §7.2 separa startup (B) del entry point (A).

### M-2 — Clase B / reconciliación por evidencia

- **Problema confirmado:** R1-05-144 prohíbe construir `M`/fabricar fronteras en clase B; el PLAN
  hablaba de “bootstrap B” sin contrato.
- **Corrección (PLAN §5.7, ronda 2 R-2):** se abandona “bootstrap B” por **RECONCILIACIÓN LEGACY
  CLASE B**; matriz de evidencia §5.7 sobre los campos **reales** del schema `EstadoPartida`
  (`id`, `campaña_id`, `personaje_activo_id`, `fase_actual`, `escena_actual`, `turno`, `sesion_id`,
  las 7 fronteras, `version_schema`) con `REQUIRED?`/fuente/clasificación/proof/fallo;
  `UNKNOWN ⇒` no publicar `M` ⇒ fail-closed; publicación all-or-nothing; nunca `M` vacío.

### M-3 — Selector global

- **Problema confirmado:** `seleccion_campana.json` es global único; publicar por campaña podía pisar
  la selección vigente.
- **Corrección (PLAN §5.3):** state machine S0-S5, precedencia explícita, publicación sólo si procede,
  S1 como autoridad del startup, `campaña_activa` nunca sobreescribe S1, S2/S3 fail-closed, backup del
  selector antes de reemplazo y test de aislamiento.

### M-4 — Backup / restore

- **Problema confirmado:** `manifest_sha256` autoreferente; RESTORABLE sin root/overwrite/verificación;
  sin ENOSPC ni taxonomía.
- **Corrección (PLAN §6):** `manifest.json` + `manifest.sha256` companion (no autoreferente), cuatro
  estados, RESTORABLE con restore a root explícito verificado en temp, path safety y taxonomía
  (`BACKUP_IO_ERROR`, `BACKUP_ENOSPC`, `BACKUP_HASH_MISMATCH`, `BACKUP_MANIFEST_INVALID`,
  `BACKUP_RESTORE_VERIFY_FAILED`). ENOSPC ⇒ source intacto, journal interpretable, restart seguro.

### M-5 — `001`

- **Problema confirmado:** `migrar_archivo` publica con `replace` sin `fsync`/`fsync_dir` y su backup
  single-file no casa con `ManifestBackup`.
- **Corrección (PLAN §7 W3 + tabla §5.4):** `001` = **REFERENCE TRANSFORM / LEGACY TOOL**, no
  writer productivo. W3 usa la transformación pura y un writer durable bajo el backup unificado.

### M-6 — Mixed-schema / journal vs disco

- **Problema confirmado:** el PLAN afirmaba imposibilidad de publicación parcial “artefacto a
  artefacto” y L9 no tenía detección.
- **Corrección (PLAN §5.5/§5.6):** adjudicación física por artefacto
  (`PHYSICALLY_ABSENT/PRESENT_VALID/PRESENT_INVALID/AMBIGUOUS`), ventana *physical write succeeds →
  process dies → journal not advanced* con recovery que no reescribe, y MIXED_SCHEMA/L9 con
  clasificación DETECTABLE/RESUMABLE/ROLL-FORWARD/RESTORE-REQUIRED/UNDECIDABLE por fases.

### M-7 — OQ

- **Corrección (PLAN §13 y ADJUDICACION §9):** OQ1 (ticket único) y OQ2 (8 waves, W0 unificada)
  cerradas. Wave count exactamente **8**.

---

## 3. Validación final

| # | comprobación | resultado |
|---|---|---|
| 1 | legacy registration no fabrica eventos | ✅ §5.4 (0 eventos; `eventos.jsonl` byte-idéntico) |
| 2 | entry point productivo para legacy no registrada | ✅ §7.1 |
| 3 | clase B ya no implica `M` vacío | ✅ §7 W3/W4 + matriz §5.7 |
| 4 | selector con precedencia/state model | ✅ §5.3 |
| 5 | backup con restore contract real | ✅ §6 |
| 6 | manifest no autoreferente | ✅ §6 (`manifest.sha256` companion) |
| 7 | ENOSPC definido | ✅ §6 |
| 8 | `001` no es writer productivo directo | ✅ §7 W3 |
| 9 | mixed-schema detectable | ✅ §5.6 |
| 10 | journal ≠ proof físico | ✅ §5.5 |
| 11 | physical-write-before-journal con recovery | ✅ §5.5 |
| 12 | OQ1/OQ2 cerradas | ✅ §13 |
| 13 | wave count = 8 | ✅ §13 |
| 14 | no R1-05 changes | ✅ (sólo PLAN/ADJUDICACION) |
| 15 | no R2 scope creep | ✅ |

---

## 4. Git boundary

- `git diff -- src/` → vacío
- `git diff -- tests/` → vacío
- `git diff -- docs/` → vacío
- `0 staged`
- `VERIFICACION-SOL-R1-06-PLAN.md` → **intacto** (no editado).
- Artefactos modificados/creados: PLAN draft, `ADJUDICACION-R1-06.md`, `CORRECCION-PLAN-SOL-R1-06.md`.

No implementación.

---

## 5. Cierre

R1-06 PLAN CORRECTION COMPLETE.

- C-1: **CLOSED**
- M-1: **CLOSED**
- M-2: **CLOSED**
- M-3: **CLOSED**
- M-4: **CLOSED**
- M-5: **CLOSED**
- M-6: **CLOSED**
- M-7: **CLOSED**

LEGACY REGISTRATION: NO FABRICATED EVENTS
PRODUCT ENTRYPOINT: DEFINED
CLASS B: EVIDENCE-BASED RECONCILIATION
SELECTOR: STATE MODEL DEFINED
BACKUP: VERIFIED + RESTORABLE
MANIFEST: NON-SELF-REFERENTIAL
ENOSPC: DEFINED
001 MIGRATOR: NOT PRODUCT WRITE PATH
MIXED SCHEMA: DEFINED
PHYSICAL ADJUDICATION: DEFINED
WAVES: W0-W7
WAVE COUNT: 8
OPEN QUESTIONS: 0
R1-05: FROZEN
R2+: INTACT
PRODUCT DIFF: 0
TEST DIFF: 0
STAGED: 0

PLAN: DRAFT FOR SECOND REVIEW
NO IMPLEMENTATION.

---

## 6. Round 2 (R-1 / R-2)

La review de cierre (segunda) reabrió dos puntos que esta corrección no había cerrado realmente:

- **R-1:** el writer administrativo debía delegar en el único writer físico `escribir_meta_por_texto`
  (no crear un segundo writer). Corregido en PLAN §5.4 y ADJUDICACION §10.7.
- **R-2:** la tabla por campo de `EstadoPartida` no existía; ahora está en PLAN §5.7 con publicación
  all-or-nothing. Corregido en PLAN §5.7 y ADJUDICACION §10.8.

Detalle completo en `.scratch/r1-06-recon/CORRECCION-PLAN-SOL-R1-06-ROUND-2.md`.
