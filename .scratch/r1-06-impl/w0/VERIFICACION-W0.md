# VERIFICACIÓN W0 — Harness legacy + backup verificado/restaurable (R1-06)

> Implementación de W0 (PRIMERA wave de R1-06). **No** commit, **no** staging: pendiente de review
> Sol independiente. Fuente ejecutiva: PLAN R1-06 congelado.

---

## 1. Base

- **R1-06 IMPLEMENTATION BASE:** `2c828b65282257a9ab0ca0bac32520c172b29502`
  (freeze documental). `fc3b16b…` queda como PRE-R1-06 PLAN BASE / R1-05 FINAL BASE.
- R1-05 FROZEN. Sin cambios en C2-LITE, `TurnoPendiente`, effect ownership, proofs,
  `ConfirmedEventAnchor`, W13, W14.

## 2. Product paths (nuevos)

- `src/dm_agent/esquemas/backup.py` — `ManifestBackup` v1, `FicheroBackup`, gate de versión,
  validadores de `relative_path`/`sha256`/`campaign_id`, `texto_manifest_persistido`.
- `src/dm_agent/estado/backup.py` — `crear_backup`, `verificar_backup`, `leer_manifest_backup`,
  `clasificar_backup`, `probar_restauracion`, `restaurar_backup`, `ruta_backup`, taxonomía de error.

Sin modificaciones en módulos existentes (0 archivos tracked modificados).

## 3. Test paths (nuevos)

- `tests/_r1_06_harness.py` — fixtures legacy sanitizadas (`crear_campana_legacy`,
  `crear_storage_multicampaign`, `inventario_ficheros`, `mutar_fichero`, `crear_symlink_escape`).
- `tests/test_backup_r1_06.py` — 21 tests W0.

## 4. Invariantes

1. Backup precede a toda mutación (W0 sólo ofrece la primitiva; W2+ la consumen).
2. Verificación byte a byte (`size` + `sha256`).
3. Manifest **no autoreferente** (companion `manifest.sha256`).
4. Per-campaign + aislamiento estricto.
5. Sin borrado de backups válidos (segundo backup con manifest existente ⇒ fail-closed).
6. Path safety (relativo POSIX normalizado/confinado; sin `..`, absoluto, `\`, symlink).
7. Source nunca modificado.

## 5. Contrato `ManifestBackup`

Campos: `version_manifest`, `campaign_id`, `migracion_id`, `clase_origen`, `source_root_relative`,
`files[] {relative_path, size, sha256}`, `completo`, `verificado`, `creado_en`. `extra="forbid"`.
El hash del manifest se publica en `manifest.sha256` (companion), nunca dentro de los bytes
hasheados. Artefactos: `storage/_backups/<c>/<migracion_id>/{manifest.json, manifest.sha256, files/…}`.

## 6. Estados — prueba

| estado | definición implementada | prueba |
|---|---|---|
| **CREATED** | `files/` con copias, sin manifest (o manifest no `completo`) | `test_clasificar_estados` (primera fase) |
| **COMPLETE** | manifest `completo=true` e inventario materializado | `test_clasificar_estados` (tras borrar companion) |
| **VERIFIED** | recomputa `size`/`sha256` de cada copia **y** valida `manifest.sha256` | `test_verificar_backup_marca_verificado_y_es_idempotente`; `test_manifest_alterado_falla_manifest_invalido` |
| **RESTORABLE** | restore a root temporal + re-inventario/re-hash contra manifest | `test_restore_a_temp_reproduce_y_reverifica`, `probar_restauracion` |

## 7. Path safety — prueba

- Schema rechaza `../evil`, `/abs`, `a/../../b`, `a\b`, `./a`, `a//b`:
  `test_schema_rechaza_relative_path_traversal`.
- `crear_backup` con `campaign_id="../evil"` ⇒ `ErrorBackupIO`:
  `test_crear_backup_campaign_id_con_traversal_falla`.
- Symlink en el source ⇒ fail-closed: `test_symlink_en_source_rechazado`.
- Confinamiento en restore/copia: `_ruta_confinada` (resuelve y comprueba pertenencia).

## 8. TOCTOU / S1 — prueba

`crear_backup` re-inventaria el source tras copiar; si cambió ⇒ `ErrorBackupHashMismatch` y no
queda manifest.
`test_toctou_source_cambia_falla_cerrado`. Sin locking distribuido (modelo S1, monoproceso).

## 9. ENOSPC / IO — prueba

`OSError(ENOSPC)` ⇒ `ErrorBackupENOSPC`; otro `OSError` ⇒ `ErrorBackupIO`; el source queda intacto y
no se publica manifest.
`test_enospc_falla_cerrado_y_source_intacto`, `test_io_error_falla_cerrado_y_source_intacto`.

## 10. Cross-campaign — prueba

`test_aislamiento_cross_campaign` (manifests y directorios separados),
`test_restore_no_crea_campanas_ajenas` (restore de A no crea B).

## 11. Idempotencia — prueba

`test_segundo_backup_no_sobreescribe` (manifest existente ⇒ `ErrorBackupIO`).
`verificar_backup` es idempotente si ya estaba VERIFIED (`test_verificar_backup_marca_verificado_y_es_idempotente`).
`crear_backup` descarta residuo parcial previo (CW2) y rehace.

## 12. Gates

- Focal W0: `pytest tests/test_backup_r1_06.py -q` → **21 passed**.
- Guardas de auditoría (escanean `src/**`): `pytest tests/test_auditoria_rutas_mutacion.py -q` →
  **70 passed**.
- `ruff check src tests` → **All checks passed**.
- `ruff format --check src tests` → **274 files already formatted**.
- `mypy src/dm_agent` → **Success: no issues found in 92 source files**.
- `scripts/check_perfil.py` → ✓; `scripts/check_linea_base.py` → ✓.
- Full suite: **3371 passed** (baseline 3350 + 21 W0 nuevos). Sin rebaseline.

Nota: `ruff check .` (que incluye `.scratch/`) reporta 28 errores **preexistentes** en probes
untracked `.scratch/r1-05-impl/**`, ajenos a W0 y no incluidos en el commit. `src/` y `tests/`
están limpios.

## 13. Limitaciones conocidas

- W0 no restaura sobre `storage/campañas/` real: sólo primitiva + tests en temp.
- `COMPLETE` vs `VERIFIED` se distinguen; un backup COMPLETE no autoriza mutación.
- No hay política de retención/borrado (R1-06 no borra backups automáticamente).
- El backup no copia directorios vacíos (no son artefactos); conserva bytes de ficheros.
- La exclusión S1 es supuesto declarado (monoproceso), no lock distribuido.

## 14. Boundary de diff

- Tracked modificados: **0**.
- Nuevos: `src/dm_agent/esquemas/backup.py`, `src/dm_agent/estado/backup.py`,
  `tests/_r1_06_harness.py`, `tests/test_backup_r1_06.py`,
  `.scratch/r1-06-impl/w0/{W0-CONTRACT,VERIFICACION-W0}.md`.
- Sin W1-W7 adelantados. Sin cambios en selector, `meta.json`, `M`, fallbacks.
- Staged: 0. Commit: NINGUNO.

## 15. Self-review

```
BACKUP SOURCE MUTATED?        NO
REAL STORAGE TOUCHED?         NO
MANIFEST CIRCULAR?            NO
PATH ESCAPE POSSIBLE?         NO
VERIFIED WITHOUT HASH?        NO
RESTORABLE WITHOUT RESTORE?   NO
CROSS-CAMPAIGN LEAK?          NO
TOCTOU UNDETECTED?            NO
W1+ IMPLEMENTED EARLY?        NO
R1-05 SEMANTICS CHANGED?      NO
```

## 16. W0-R1 CLOSURE (sensibilidades load-bearing)

Cierre del finding MODERATE `W0-R1` de `VERIFICACION-SOL-W0.md` (review ROJA histórica, no editada).
**Test-only**: 0 cambios de producto adicionales.

### A. Restore verification sensitivity

- **test nodeid:** `tests/test_backup_r1_06.py::test_restore_verification_es_load_bearing`.
- **fault injection:** tras crear un backup válido, se monkeypatchea `bk._copiar_fichero` para que,
  al copiar en el restore, añada bytes al fichero restaurado. Con el código actual,
  `restaurar_backup` y `probar_restauracion` elevan `ErrorBackupRestoreVerify`.
- **PASS actual:** 23/23 focal (incluye el test).
- **RED con verificación neutralizada:** mutando temporalmente la comparación final
  (`if restaurado != esperado:` → `if False:`) el test **falla**
  (`1 failed`). Producto restaurado después (sha256 idéntico).

### B. `fsync_dir` sensitivity

- **test nodeid:** `tests/test_backup_r1_06.py::test_publicacion_manifest_hace_fsync_dir`.
- **spy:** se monkeypatchea `bk.fsync_dir` con un espía que registra el directorio y delega en el
  real; `crear_backup` debe registrar el directorio del backup.
- **PASS actual:** 23/23 focal (incluye el test).
- **RED sin `fsync_dir`:** eliminando temporalmente `fsync_dir(padre)` de `_publicar_bytes` el test
  **falla** (`1 failed`). Producto restaurado después (sha256 idéntico).

### Producto

- `src/dm_agent/estado/backup.py` sha256
  `df0609c77cc48eee3f6d12dac9bc9faba887b026e719690eda5ba0e05a577638` (sin cambios por esta ronda).
- `src/dm_agent/esquemas/backup.py` sin cambios.

### Observaciones LOW (NON-BLOCKING / DEFERRED / TRACKED)

OBS-1 (extras en `files/`), OBS-2 (`campaign_id` no ligado en restore), OBS-3 (NUL en nombre simple),
OBS-4 (`fsync_dir` en `_copiar_fichero`), OBS-5 (residuos `.tmp`). Ninguna convertida en scope de
esta ronda.
