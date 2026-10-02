# CORRECCIÓN W0-R1 — sensibilidades load-bearing de backup (R1-06)

> Corrección **TEST-ONLY** del finding `W0-R1` (MODERATE) de
> `.scratch/r1-06-impl/w0/VERIFICACION-SOL-W0.md`. No se modifica producto, no se hace commit ni
> staging. La review ROJA histórica no se edita.

---

## 1. Finding

**W0-R1 (MODERATE):** el PLAN W0 exige que exista un test que se vuelva ROJO si se quitan (a) la
verificación final del restore y (b) el `fsync_dir` de la publicación durable del manifest. La suite
W0 no los tenía: neutralizar cualquiera de las dos dejaba toda la suite verde.

## 2. Root cause

Cobertura ausente, no defecto de producto. El código ya satisface ambas propiedades (probado
empíricamente en el sondeo de la review y en los proofs de abajo), pero no había tests que
ejercieran la propiedad contra una mutación.

## 3. Test additions (test-only)

Añadidos en `tests/test_backup_r1_06.py`:

- `test_restore_verification_es_load_bearing` — fault injection sobre `bk._copiar_fichero` que
  corrompe el fichero restaurado; exige `ErrorBackupRestoreVerify` en `restaurar_backup` y en
  `probar_restauracion`.
- `test_publicacion_manifest_hace_fsync_dir` — spy sobre `bk.fsync_dir`; `crear_backup` debe hacer
  `fsync_dir` del directorio del backup al publicar `manifest.json`/`manifest.sha256`.

## 4. Sensitivity proof

| propiedad | test | PASS actual | mutación temporal | resultado |
|---|---|---|---|---|
| A. restore verify | `test_restore_verification_es_load_bearing` | ✅ | `if restaurado != esperado:` → `if False:` | **1 failed (RED)** |
| B. `fsync_dir` | `test_publicacion_manifest_hace_fsync_dir` | ✅ | quitar `fsync_dir(padre)` de `_publicar_bytes` | **1 failed (RED)** |

Producto restaurado tras cada mutación: sha256 de `src/dm_agent/estado/backup.py` =
`df0609c77cc48eee3f6d12dac9bc9faba887b026e719690eda5ba0e05a577638` (idéntico antes y después).
No queda mutación temporal en el working tree.

## 5. Product diff adicional

**0.** `git diff -- src/` no añade cambios respecto a W0 original. No se tocó `backup.py` ni el
schema.

## 6. Gates

- Focal `tests/test_backup_r1_06.py`: **23 passed** (21 + 2).
- Guardas de auditoría: 70 passed (sin cambios).
- `ruff check src tests`: ✅ · `ruff format --check src tests`: ✅ (274) · `mypy src/dm_agent`: ✅ (92).
- `check_perfil`: ✅ · `check_linea_base`: ✅.
- Full suite: **3373 passed** (baseline 3371 + 2).

## 7. Observaciones LOW — NON-BLOCKING / DEFERRED / TRACKED

- **OBS-1:** extras en `files/` ignorados sin semántica explícita.
- **OBS-2:** `campaign_id` registrado pero no ligado en `restaurar_backup`.
- **OBS-3:** NUL aceptado por `_validar_nombre_simple`.
- **OBS-4:** `_copiar_fichero` no hace `fsync_dir` del subdirectorio de copias.
- **OBS-5:** sin aserción de residuos `.tmp`.

Ninguna se corrige en esta ronda.

## 8. Self-check

```
RESTORE COMPARE PROTECTED BY TEST?   YES
REMOVE RESTORE VERIFY → TEST RED?    YES
FSYNC_DIR PROTECTED BY TEST?         YES
REMOVE FSYNC_DIR → TEST RED?         YES
PRODUCT CHANGE FOR THIS FIX?         NO
W1+ EARLY?                           NO
REAL STORAGE TOUCHED?                NO
STAGED?                              0
```
