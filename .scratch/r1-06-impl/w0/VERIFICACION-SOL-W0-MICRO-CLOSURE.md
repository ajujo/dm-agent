# VERIFICACIÓN SOL — R1-06 W0 MICRO-CLOSURE (W0-R1)

> Reviewer final de `W0-R1`. **MICRO-REVIEW ONLY.** No se corrige, no se modifica producto/tests,
> no se hace commit ni staging. Único artefacto creado: este fichero.

---

## 0 — Preflight

| comprobación | resultado |
|---|---|
| `git rev-parse HEAD` | `2c828b65282257a9ab0ca0bac32520c172b29502` ✅ |
| `git branch --show-current` | `main` ✅ |
| `git diff --cached --stat` | vacío (0 staged) ✅ |
| tracked modificados | **0** ✅ |
| `src/dm_agent/estado/backup.py` sha256 | `df0609c77cc48eee3f6d12dac9bc9faba887b026e719690eda5ba0e05a577638` ✅ (esperado) |
| `src/dm_agent/esquemas/backup.py` sha256 | `7450159d479fc4c8d83426f3df150a0c3bf569ee76cfccd4539ad8824962a83d` (sin cambios) |
| `VERIFICACION-SOL-W0.md` md5 | `c5dca73703ae999f477438f87a9cf484` ✅ (intacta) |

---

## 1 — Review histórica

`.scratch/r1-06-impl/w0/VERIFICACION-SOL-W0.md` permanece intacta: conserva **0 Critical / 1
Moderate (W0-R1)**. No fue editada por la corrección ni por esta micro-review.

## 2 — Inmutabilidad de producto

La corrección W0-R1 fue test-only. `src/dm_agent/estado/backup.py` conserva exactamente el sha256
registrado en la review anterior (`df0609c7…`); `src/dm_agent/esquemas/backup.py` no cambió.
Product delta introducido por W0-R1 = **0**.

---

## 3 — Test A: restore verification

`tests/test_backup_r1_06.py::test_restore_verification_es_load_bearing`

- Crea un backup válido (`_backup`), luego monkeypatchea `bk._copiar_fichero` para que **después de
  copiar** en el restore añada `b"corrupto"` al fichero restaurado.
- No simula la excepción: provoca corrupción real en el árbol restaurado.
- Ejerce `restaurar_backup` y `probar_restauracion`, y exige `ErrorBackupRestoreVerify` en ambos.
- **Seam:** `_copiar_fichero`, la operación de copia de restore; la corrupción sobrevive hasta el
  compare/re-hash final de `restaurar_backup`.
- **False-positive check (§5):** `restaurar_backup` llama primero a `leer_manifest_backup`, que
  valida los ficheros del **backup**, no el árbol restaurado; ningún otro punto eleva
  `ErrorBackupRestoreVerify`. Por tanto el error observado es el del compare final, no una validación
  anterior. Confirmado empíricamente (abajo).
- **`probar_restauracion` (§6):** delega en `restaurar_backup` (mismo owner semántico del compare);
  el test cubre ambos caminos sin duplicar la primitive.

### Reproducción de la sensitividad

| estado | comando | resultado |
|---|---|---|
| normal | `pytest -k "load_bearing or fsync_dir"` | **2 passed** |
| MUT A: `if restaurado != esperado:` → `if False:` | `pytest -k "load_bearing"` | **1 failed (RED)** |
| producto restaurado | `sha256sum` | `df0609c7…` idéntico ✅ |

---

## 4 — Test B: `fsync_dir`

`tests/test_backup_r1_06.py::test_publicacion_manifest_hace_fsync_dir`

- Espía el `bk.fsync_dir` **real** usado por la publicación: monkeypatch que registra el directorio y
  delega en el original.
- Ejecuta `crear_backup` (camino productivo real) y asierta que el **directorio exacto del backup**
  (`ruta_backup(...)`) aparece entre las llamadas.
- **Exactness (§9):** durante `crear_backup`, la única fuente de `bk.fsync_dir` es `_publicar_bytes`
  (manifest, companion y reescritura de verificación). `_copiar_fichero` y `_descartar_backup_parcial`
  no lo invocan. No hay llamada accidental que haga pasar el test con otro directorio.

### Reproducción de la sensitividad

| estado | comando | resultado |
|---|---|---|
| normal | `pytest -k "load_bearing or fsync_dir"` | **2 passed** |
| MUT B: quitar `fsync_dir(padre)` de `_publicar_bytes` | `pytest -k "fsync_dir"` | **1 failed (RED)** |
| producto restaurado | `sha256sum` | `df0609c7…` idéntico ✅ |

Sin mutación residual: el producto restaurado no contiene `MUT`/`if False`.

---

## 5 — Gates

| gate | resultado |
|---|---|
| focal `tests/test_backup_r1_06.py` | **23 passed** ✅ |
| guardas de auditoría | **70 passed** ✅ |
| full suite `pytest -q` | **3373 passed** ✅ (3371 + 2) |
| `ruff check src tests` | All checks passed ✅ |
| `ruff format --check src tests` | 274 files already formatted ✅ |
| `mypy src/dm_agent` | Success (92 source files) ✅ |
| `scripts/check_perfil.py` | ✓ ✅ |
| `scripts/check_linea_base.py` | ✓ ✅ |

## 6 — Boundary

- W1-W7: **ausente** (`migracion*.py`, `adopcion_legacy.py` no existen).
- Storage real: **0 mutación** (0 `M`, 0 `meta.json`; `_backups` sólo el manifest R1-02 previo).
- R1-05: FROZEN (0 cambios semánticos; no se tocó `TurnoPendiente`/C2-LITE/proofs/effect
  ownership/`ConfirmedEventAnchor`).
- `git diff -- src/` = vacío; `git diff -- tests/` = vacío (tests nuevos untracked);
  `git diff --cached --stat` = vacío (0 staged).

## 7 — Observaciones LOW

OBS-1 (extras en `files/`), OBS-2 (`campaign_id` no ligado en restore), OBS-3 (NUL), OBS-4
(`fsync_dir` en `_copiar_fichero`), OBS-5 (residuos `.tmp`): siguen **LOW / NON-BLOCKING / TRACKED**.
Sin nueva evidencia de riesgo contractual ⇒ no se reabren.

---

## 8 — Closure table

```
RESTORE VERIFY TEST:            REAL
RESTORE VERIFY SENSITIVITY:     RED WHEN REMOVED
FSYNC_DIR TEST:                 REAL
FSYNC_DIR SENSITIVITY:          RED WHEN REMOVED
PRODUCT CHANGE (W0-R1):         0
MUTATION RESIDUAL:              0
HISTORICAL REVIEW:              INTACT (0C/1M)
W0-R1:                          CLOSED
FOCAL:                          23 PASS
FULL:                           3373 PASS
QUALITY:                        GREEN
REAL STORAGE:                   UNTOUCHED
W1-W7:                          NOT IMPLEMENTED
R1-05:                          FROZEN
STAGED:                         0
```

---

# R1-06 W0 MICRO-CLOSURE — APROBADA

**0 Critical · 0 Moderate.**

W0-R1: **CLOSED**. Restore verification y `fsync_dir` están protegidos por tests load-bearing que se
vuelven RED al neutralizar la propiedad; producto sin delta por la corrección; 0 mutación residual;
gates verdes; sin scope creep.

**W0: APPROVED — READY TO COMMIT W0.**

**NO product edits. FIN.**
