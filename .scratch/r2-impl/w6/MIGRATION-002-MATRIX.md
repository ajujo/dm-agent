# MIGRATION-002-MATRIX — v2 → v3 (`002`) y cadena con `001`

> **Evidence artifact.** Base `32aac59e6927741456eae4e861895a4f9d207d66`.

## 1 — Contrato

| aspecto | valor |
|---|---|
| entrada | `M` `version_schema == 2` (o 3, idempotente) |
| v1 directo | **rechazado** (`ErrorMigracion`); pasa por `001` primero |
| salida | `version_schema == 3`, `capitulo_id` derivado aportado o `""` |
| derivación | la resuelve el llamador (guion autoritativo); `002` **no fabrica** |
| idempotencia | v3 ⇒ copia idéntica (no re-migra ni pisa capítulo) |
| backup | copia exacta por bytes a `raiz_backups/<ts>/` antes de mutar; verificado |
| escritura | atómica (`tmp + replace`) |

## 2 — Matriz

| # | entrada | `capitulo_id` aportado | salida |
|---|---|---|---|
| 1 | v2 `escena_actual="sotano"` | `"cap:uno"` | v3, `capitulo_id="cap:uno"` |
| 2 | v2 `escena_actual="sotano"` | `""` (sin evidencia) | v3, `capitulo_id=""` (UNKNOWN) |
| 3 | v2 escena desconocida | `""` | v3, `capitulo_id=""` (no fabricado) |
| 4 | v2 guion de otra aventura/campaña | `""` | v3, `capitulo_id=""` |
| 5 | v3 (ya migrado) | cualquiera | copia **idéntica** (idempotente) |
| 6 | v1 | — | `ErrorMigracion` (cadena: 001 primero) |
| 7 | versión desconocida | — | `ErrorMigracion` |
| 8 | v1 → 001 → v2 → 002 → v3 | `"cap:uno"` | v3 con capítulo |

## 3 — Tests

`tests/test_migracion_002_v2_a_v3.py`: derivación no-fabricación, idempotencia, rechazo de
v1, backup verificado, cadena 001→002, y que `001` no introduce `capitulo_id`.

## 4 — L3/L4/L5

- **L3** (sin `M`): 0 `M`, `RECOVERY_REQUIRED`; `002` no crea `M`.
- **L4** (`M` v1): v1→001→v2→002→v3 con `capitulo_id=""`; **no** eleva a current; conserva
  `RECOVERY_REQUIRED`.
- **L5** (`M` v2 con fronteras `null`): `002` no lo eleva; conserva `RECOVERY_REQUIRED`.
