# VERIFICACIÓN SOL — R1-06 W0 PRODUCT REVIEW

> Reviewer adversarial de W0. **REVIEW ONLY.** No se corrige producto, no se toc
> tests, no se hace commit ni staging. Único artefacto creado: este fichero.

---

## 0 — Preflight

| comprobación | resultado |
|---|---|
| `git rev-parse HEAD` | `2c828b65282257a9ab0ca0bac32520c172b29502` ✅ |
| `git branch --show-current` | `main` ✅ |
| `git diff --cached --stat` | vacío (0 staged) ✅ |
| tracked modificados | **0** ✅ |
| W0 dirty | sólo paths esperados (los 4 nuevos + `.scratch/r1-06-impl/`) ✅ |
| W1+ | ausente (`migracion*.py`, `adopcion_legacy.py` no existen) ✅ |
| storage real | `_backups` sólo el manifest R1-02 previo; 0 `M`; 0 `meta.json` ✅ |

Diff boundary: producto `src/dm_agent/esquemas/backup.py`, `src/dm_agent/estado/backup.py`; tests
`tests/_r1_06_harness.py`, `tests/test_backup_r1_06.py`; evidencia `.scratch/r1-06-impl/w0/*`.

---

## 1 — Sondeo empírico (probes en temp, fuera del repo)

| probe | resultado |
|---|---|
| destino de restore con symlink de escape + `sobreescribir=True` | `ErrorBackupIO` (confinamiento) ✅ |
| TOCTOU: fichero **nuevo** aparece durante la copia | `ErrorBackupHashMismatch` ✅ |
| TOCTOU: fichero **modificado** durante la copia | `ErrorBackupHashMismatch` ✅ |
| fichero del backup alterado | `verificar_backup` ⇒ `ErrorBackupHashMismatch`; `clasificar_backup` ⇒ `COMPLETE` ✅ |
| manifest alterado sin companion | `ErrorBackupManifestInvalido` ✅ |
| companion ausente | `COMPLETE` (nunca VERIFIED) ✅ |
| restore corrompido (fault-injected) | `ErrorBackupRestoreVerify` ✅ (código sound) |
| restore con basura extra en el destino | `ErrorBackupRestoreVerify` ✅ |
| symlink de directorio en el source | `ErrorBackupIO` ✅ |
| `source_root_relative` absoluto | `ValidationError` ✅ |
| `campaign_id` con `../` | `ErrorBackupIO` ✅ |

Conclusiones de sondeo: **no** hay forma observada de marcar VERIFIED un backup incompleto, ni
RESTORABLE un backup tampered, ni de escapar del root en el restore, ni de no detectar TOCTOU.
`crear_backup` **no** modifica el source (inventario antes/después idéntico) y **no** toca storage
real.

---

## 2 — Findings

### W0-R1 — Sensibilidades load-bearing declaradas por el PLAN no están implementadas

- **ID:** W0-R1
- **severity:** MODERATE
- **authority:** PLAN R1-06 §8 W0 (Sensitivity: «romper la verificación ⇒ rojo; quitar `fsync_dir`
  ⇒ rojo»); encargo de review §38/§40; `W0-CONTRACT` (RESTORABLE = restore a temp + re-inventario +
  re-hash).
- **file:line:** `tests/test_backup_r1_06.py` (suite completa); producto
  `src/dm_agent/estado/backup.py:113-124` (`_publicar_bytes`/`fsync_dir`) y
  `:456-470` (`restaurar_backup` comparación final).
- **reproduction:**
  1. `grep -n "RestoreVerify\|probar_restauracion" tests/test_backup_r1_06.py` → sólo happy path
     (`test_restore_a_temp_reproduce_y_reverifica`); **ningún** test referencia
     `ErrorBackupRestoreVerify`.
  2. `grep -n "fsync" tests/test_backup_r1_06.py` → **ninguno**.
  3. Sensibilidad por sustitución: si se elimina la comparación final de `restaurar_backup` o la
     llamada a `fsync_dir` en `_publicar_bytes`, **toda** la suite W0 sigue verde (el happy path
     copia bytes correctos y el test compara con su propio inventario, no con el compare del
     producto).
- **expected:** el PLAN exige que exista un test que se vuelva ROJO si se quitan la verificación de
  restore y el `fsync_dir`; el encargo §40 lo repite («no basta con test happy-path»).
- **actual:** el código ES sound (probe: si `_copiar_fichero` de restore corrompe, salta
  `ErrorBackupRestoreVerify`), pero **no hay test que lo demuestre**: la suite no falla si se
  neutraliza la comprobación.
- **impact:** la propiedad contractual «RESTORABLE = restauración verificada» no está protegida
  contra regresión; la durabilidad de la publicación del manifest tamposo. El código pasa hoy, pero
  una modificación futura que rompa el compare o el `fsync_dir` no sería detectada.
- **minimal correction:** añadir en W0 dos tests de sensibilidad:
  (a) monkeypatch de `bk._copiar_fichero` que corrompa el destino de restore ⇒
  `pytest.raises(bk.ErrorBackupRestoreVerify)` (y `probar_restauracion` falla);
  (b) monkeypatch/espía de `bk.fsync_dir` que asierte que se invoca al publicar
  `manifest.json`/`manifest.sha256`.

---

## 3 — Observaciones (LOW, no bloqueantes)

- **OBS-1 (LOW, contrato):** un fichero extra dentro de `files/` no invalida el backup y
  `clasificar_backup` lo seguiría devolviendo RESTORABLE (probe 3). No hay riesgo de datos (el
  restore sólo copia las entradas del manifest), pero el contrato no define la semántica de extras.
  Conviene declararla (permitidos e ignorados, o prohibidos) y testearla.
- **OBS-2 (LOW, identidad):** `campaign_id` se registra y valida como nombre simple, pero
  `restaurar_backup` no acepta `expected_campaign_id` ni comprueba que el destino corresponda a la
  campaña (probe 4). Sin riesgo de escape/contaminación (el destino es explícito y confinado), pero
  la identidad no queda «ligada» en el restore. W5 deberá comparar `manifest.campaign_id` con el
  destino.
- **OBS-3 (LOW):** `_validar_nombre_simple` acepta NUL (`ruta_backup("/tmp/x","a\x00b","m")` no
  falla); un uso posterior en filesystem lanza `ValueError` no envuelto. No es alcanzable desde un
  nombre de directorio real (POSIX prohíbe NUL); es el mismo hueco preexistente y compartido que
  documenta `resolucion_campana.py`.
- **OBS-4 (OBSERVATION):** `_copiar_fichero` hace `fsync` del fichero pero no `fsync_dir` del
  subdirectorio de destino; la durabilidad del namespace de `files/` no está garantizada. El PLAN
  §6 no lo exige explícitamente para copias; se registra por coherencia con R1-05.
- **OBS-5 (OBSERVATION):** no se asieren ausencia de residuos `.tmp` tras publicaciones fallidas.

---

## 4 — Closure table

```
W0 SCOPE:                     PASS
HARNESS:                      PASS
REAL STORAGE:                 UNTOUCHED
MANIFEST:                     VALID
MANIFEST HASH:                NON-CIRCULAR
PATH SAFETY:                  PASS
SYMLINK SAFETY:               PASS
BACKUP SOURCE:                IMMUTABLE
COMPLETE:                     SOUND
VERIFIED:                     SOUND
RESTORABLE:                   SOUND (código) / GAP (sensibilidad, W0-R1)
RESTORE OVERWRITE:            SAFE
TOCTOU:                       DETECTED
ENOSPC:                       SAFE
IO FAILURE:                   SAFE
PARTIAL BACKUP:               NOT ACCEPTED
SECOND BACKUP:                SAFE
CAMPAIGN IDENTITY:            GAP (registrada, no ligada en restore; OBS-2)
CROSS-CAMPAIGN:               ISOLATED
LEGACY L3:                    BACKUPABLE
STATE ORDER:                  VALID
R1-05:                        FROZEN
W1-W7:                        NOT IMPLEMENTED
FOCAL:                        21 PASS
FULL:                         3371 PASS
QUALITY:                      GREEN
STAGED:                       0
```

Gates verificados: focal W0 **21 passed**; guardas de auditoría **70 passed**; full **3371 passed**;
`ruff check src tests` ✅; `ruff format --check src tests` ✅; `mypy src/dm_agent` ✅ (92);
`check_perfil` ✅; `check_linea_base` ✅.

---

## 5 — Approval bar

- 0 Critical ✅
- **1 Moderate (W0-R1) ❌** ⇒ NO se cumple el bar.
- source immutable ✅ · real storage untouched ✅ · manifest non-circular ✅ · path/symlink safe ✅ ·
  COMPLETE/VERIFIED/RESTORABLE sound (código) ✅ · restore sin overwrite silencioso ✅ · TOCTOU ✅ ·
  ENOSPC ✅ · partial backup no aceptado ✅ · second backup ✅ · campaign identity registrada (no
  ligada) ⚠️ · cross-campaign isolated ✅ · legacy L3 backupable ✅ · R1-05 frozen ✅ · W1-W7 no
  implementado ✅ · full suite green ✅ · quality green ✅.

---

# R1-06 W0 SOL REVIEW — RECHAZADA

**0 Critical · 1 Moderate.**

El código de W0 es correcto y seguro en todo lo sondeado (source inmutable, manifest no circular,
path/symlink safe, TOCTOU detectado, parcial nunca VERIFIED, RESTORABLE sound). El único bloqueo es
**W0-R1**: faltan los tests de sensibilidad load-bearing que el PLAN y el encargo exigen
(`quitar fsync_dir ⇒ rojo`, y la comprobación final de restore), de modo que una regresión futura no
sería detectada.

**NO se corrige. NO se commitea. FIN.**
