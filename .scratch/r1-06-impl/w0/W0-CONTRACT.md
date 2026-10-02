# W0-CONTRACT — Harness legacy + backup verificado/restaurable (R1-06)

> Copia de la semántica congelada del PLAN R1-06 (`doc/plans/2026-10-01-r1-06-…md` §6 y §8 W0).
> **No** crea autoridad nueva: el PLAN es la fuente ejecutiva. Base de implementación:
> `2c828b65282257a9ab0ca0bac32520c172b29502`.

---

## 1. Objetivo W0

Construir la infraestructura que permita a R1-06 trabajar sobre storage legacy sin riesgo de pérdida:
primitiva productiva `backup → verificar → restaurar a temp`, `ManifestBackup` no autoreferente,
cuatro estados (CREATED/COMPLETE/VERIFIED/RESTORABLE), path safety, aislamiento por campaña,
fallos seguros (IO/ENOSPC/hash/manifest/restore) y exclusión S1/TOCTOU.

## 2. Owner modules / files (congelado)

- `src/dm_agent/esquemas/backup.py` (nuevo): `ManifestBackup`, `FicheroBackup`, gate de versión,
  validación de `relative_path` y `sha256`, serialización canónica.
- `src/dm_agent/estado/backup.py` (nuevo): `crear_backup`, `verificar_backup`,
  `clasificar_backup`, `probar_restauracion`, `restaurar_backup`, taxonomía de error.
- `tests/_r1_06_harness.py` (nuevo): fixtures legacy sanitizadas.
- `tests/test_backup_r1_06.py` (nuevo): cobertura W0.
- Sin cambios en `U`/`M`/selector/fallbacks.

## 3. Contrato `ManifestBackup` (v1) — no autoreferente

Campos: `version_manifest`, `campaign_id`, `migracion_id`, `clase_origen`, `source_root_relative`,
`files[] {relative_path, size, sha256}`, `completo`, `verificado`, `creado_en`.

- El hash del manifest **no** vive dentro del manifest: se publica aparte como `manifest.sha256`
  (`sha256` de los bytes canónicos de `manifest.json`).
- Artefactos: `storage/_backups/<c>/<migracion_id>/{manifest.json, manifest.sha256, files/…}`.

## 4. Estados (congelado)

- **CREATED:** `files/` contiene copias.
- **COMPLETE:** `completo == true`, inventario esperado materializado.
- **VERIFIED:** `verificado == true` tras recomputar `size`/`sha256` de cada copia **y** validar
  `manifest.sha256`.
- **RESTORABLE:** VERIFIED + restore probado en root temporal + re-inventario/re-hash que casa con
  el manifest.

Un backup sin `VERIFIED` **no autoriza mutación**.

## 5. Restore policy (congelado)

Origen `storage/_backups/<c>/<migracion_id>/`; destino explícito (`storage/campañas/<c>/` o root
temporal en tests). Sin path traversal; sin overwrite silencioso; target no vacío ⇒ fail-closed
salvo operación administrativa explícita (`sobreescribir=True`). Restore **nunca** automático en
startup (W0 sólo ofrece el primitivo).

## 6. Fallos (congelado)

`BACKUP_IO_ERROR`, `BACKUP_ENOSPC`, `BACKUP_HASH_MISMATCH`, `BACKUP_MANIFEST_INVALID`,
`BACKUP_RESTORE_VERIFY_FAILED`. ENOSPC: source intacto; restart seguro. Regla global: **0 mutación
legacy** si el backup no alcanza el nivel requerido.

## 7. Path safety (congelado)

`relative_path` normalizado y confinado bajo `source_root_relative`; se rechaza `..`, absoluto,
backslash y symlink que escape.

## 8. Exclusión S1 / TOCTOU (congelado)

Migración single-process y exclusiva por campaña. Si el source cambia entre inventario y
verificación ⇒ backup **NOT VERIFIED** ⇒ no mutación. No se inventa locking distribuido.

## 9. Invariantes

- backup precede a toda mutación; verificación byte a byte; manifest no autoreferente;
  per-campaign; sin borrado de backups válidos; path safety; source nunca modificado.

## 10. Tests / DoD

- Happy backup, contenidos/hash del manifest, verificación, tampering (fichero/manifest), fichero
  ausente, restore a temp + re-verificación, target inválido, path traversal, aislamiento
  cross-campaña, TOCTOU, IO/ENOSPC, idempotencia/segundo backup, source sin mutar.
- DoD: primitiva verificable/restaurable con tests; 0 cambios de producto de gameplay.
- Non-goals: W0 **no** migra, **no** registra, **no** crea `meta.json` de campañas reales,
  **no** crea `M`, **no** toca selector, **no** retira fallbacks.

## 11. Dependencias

Ninguna (W0 es la primera wave). No depende de W1.
