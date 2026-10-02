# W1-CONTRACT — Detección y clasificación read-only (R1-06)

> Copia de la semántica congelada del PLAN R1-06 (`doc/plans/2026-10-01-r1-06-…md` §8 W1) y de
> `LEGACY-MATRIX-R1-06.md` §2. **No** crea autoridad nueva. Base:
> `2c003c758513540f832f7a1ee24717e49d4f5459`.

## 1. Objetivo

Clasificador **puro** de estados de storage, con salida estructurada y **0 escrituras**.

## 2. Owner modules

- `src/dm_agent/estado/migracion_deteccion.py` (nuevo). Reusa `estado/clasificacion_storage.py`,
  `estado/seleccion.py`, `esquemas/estado.py` y el predicado read-only `nucleo.arranque.admitir_unidad`.

## 3. Entrada / salida

- Entrada: raíz storage + `campana_id`.
- Salida: `DiagnosticoStorage` (`clase`, `tiene_m`, `version_m`, `tiene_registro`, `tiene_selector`,
  `tiene_u`, `historia`, `migrable`, `mixed_schema`, `interrupted`, `unknown`, `corrupto`,
  `sesion_sin_cabecera`, `selector_estado`, `motivos`).

## 4. Invariantes

- No consulta `mtime`/`ctime`/orden de directorio/`Sesion.ultima` como autoridad.
- Toda ambigüedad ⇒ `migrable=False` + motivo.
- 0 mutación: ni mkdir, ni touch, ni write, ni replace, ni unlink; tampoco backups.
- Clasificación pura: input tree → classifier → mismo tree.

## 5. Clases L0-L9 (LEGACY-MATRIX §2)

| clase | definición | cómo se detecta en W1 | resultado W1 |
|---|---|---|---|
| L0 | fresh current (clase A) | `es_storage_nuevo_bootstrapeable` | `clase=L0`, migrable=False |
| L1 | current clean (M v2 admitido) | `admitir_unidad == ADMITIDO` | `clase=L1` |
| L2 | current + U | `admitir_unidad == RECUPERAR` con M v2 | `clase=L2` |
| L3 | legacy sin meta.json, sin M, con historia | no clase A + historia + sin registro | `clase=L3`, migrable=True |
| L4 | M v1 | `version_schema == 1` | `clase=L4`, migrable=True |
| L5 | M v2 con fronteras null | tres offsets de frontera `None` | `clase=L5`, migrable=True |
| L6 | selector legacy | `selector_estado` (S0/S1/S2/S3), ortogonal | flag `selector_estado` |
| L7 | sesión histórica sin cabecera | `campaña_de_apertura is None` + HISTORIA | flag `sesion_sin_cabecera` |
| L8 | historia corrupta | meta/M ilegibles o M v2 no admitido | `clase=L8`, corrupto=True |
| L9 | migración interrumpida | W1 no autoritativa (journal = W5) | `interrupted=True` + `MIXED_SCHEMA` fail-closed |

## 6. Algoritmo

1. Validar `campana_id` y existencia del directorio (sin crear).
2. Leer (read-only) `meta.json`, `M` crudo, `U`, selector, sesiones, historia y clase A.
3. Corrupción observable (`meta`/`M`) ⇒ L8.
4. `M` v1 ⇒ L4; `M` v2 todo-null ⇒ L5; `M` v2 no-null sin registro ⇒ mixed; `M` v2 no-null con
   registro ⇒ admisión R1-05 (L1/L2/L8).
5. `M` ausente: clase A ⇒ L0; historia sin registro ⇒ L3; resto ⇒ UNKNOWN/mixed.
6. Evidencia de backup + estado no clasificado ⇒ `interrupted` + `MIXED_SCHEMA` (fail-closed).

## 7. Tests / DoD

- unit L0-L8, UNKNOWN, MIXED_SCHEMA, selector S0-S3, sesión sin cabecera, `mtime` no influye.
- pureza del árbol (fingerprint antes/después) incluso en error.
- negative: storage corrupto ⇒ `corrupto=True`, `migrable=False`; estado desconocido ⇒ fail-closed.
- DoD: detección determinista y estructurada; 0 escrituras.

## 8. Dependencies / Non-goals

- Depende de W0 (constantes de backup para la evidencia L9) pero **no** crea backup ni requiere
  backup VERIFIED para clasificar.
- Non-goals: no muta, no registra, no reconcilia, no publica selector, no recupera `U`, no implementa
  el journal W5 ni el entrypoint W2.
