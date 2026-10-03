# W3-CONTRACT — Transforms + reconciliación por evidencia + `EstadoPartida` v2 all-or-nothing (R1-06)

> Extracción **literal** de la autoridad congelada: `doc/plans/2026-10-01-r1-06-…md` §5.5/§5.7/§6/§8-W3,
> `ADJUDICACION-R1-06.md` D1/D2/D4/D6/R-2, `PLAN-FREEZE-R1-06.md`, `LEGACY-MATRIX-R1-06.md`,
> `TEST-GAP-R1-06.md`, `VERIFICACION-SOL-R1-06-PLAN-SECOND-REVIEW.md` (R-2, L3 fail-closed) y
> `VERIFICACION-SOL-R1-06-PLAN-THIRD-REVIEW.md`. **No crea autoridad nueva.**
> Base: `84e917a05a2a1c40cafab9b61388769b636e2d8b` (R1-06 W2 CLOSED AND COMMITTED).

## 1. Scope

`src/dm_agent/estado/migracion_transforms.py` (nuevo) es la **única** salida de producto de W3:

- extracción de **evidencia física read-only**;
- adjudicación **campo a campo** (15/15) contra la matriz §5.7;
- gate **all-or-nothing** (§5.7);
- construcción y **validación** del `EstadoPartida` v2 candidato en memoria;
- publicación **durable** por el writer único existente, sólo con backup verificado.

No crea journal (W5), no integra arranque (W4), no retira fallbacks (W6), no muta storage real.

## 2. Matriz §5.7 — 15/15 (literal)

`EstadoPartida` v2 real (`src/dm_agent/esquemas/estado.py`) tiene **15** campos. La columna
`REQUIRED?` (PLAN §5.7) define qué exige un `M` **current**: `sí (schema)`, `sí`, `nullable;
load-bearing si hay turno`, `requerido-semántico`, `requerido si offset`.

Clases permitidas (§5.7 + R-2): `DIRECTLY_PRESENT`, `DERIVABLE`, `DERIVABLE_LOWER_BOUND`,
`PROVEN_BY_PHYSICAL_HISTORY`, `UNKNOWN`. W3 añade, sin reinterpretar, `PROVEN_NULL` (hecho físico
demostrado `null`; NO es `UNKNOWN`) y `FORMA_V2_NULL` (frontera que el **form** autorizado 001
introduce a `null`; NO es un valor adivinado). `CONFLICT`/`INVALID` son fallos, no clases publicables.

| # | FIELD | REQUIRED? | LEGACY SOURCE | CLASSIFICATION (L3) | PROOF / ALGORITHM | PUBLICABLE WHEN | FAILURE IF UNKNOWN |
|---|---|---|---|---|---|---|---|
| 1 | `id` | sí (schema) | ninguno (no hay `M`; ningún artefacto legacy lleva el id del manifest) | UNKNOWN | — | nunca desde L3 | no se publica `M`; fail-closed |
| 2 | `campaña_id` | sí | nombre del directorio + `campaña_id` de `narrativa/entradas.jsonl` | DIRECTLY_PRESENT | identidad de path; match con cabeceras | si casa | mismatch ⇒ fail-closed |
| 3 | `personaje_activo_id` | nullable; load-bearing si hay turno | `fichas/<pid>.json` | UNKNOWN | la presencia de una ficha **no** prueba que fuera la activa | nunca desde L3 como prueba | no se publica `M` |
| 4 | `fase_actual` | sí (default `exploracion`) | ninguno | UNKNOWN | — | nunca desde L3 | no se publica `M` |
| 5 | `escena_actual` | sí (default `""`) | ninguno | UNKNOWN | — | nunca desde L3 | no se publica `M` |
| 6 | `turno` | sí (default `0`) | ninguno autoritativo | UNKNOWN | contar eventos **no** es prueba del turno confirmado | nunca desde L3 | no se publica `M` |
| 7 | `sesion_id` | requerido-semántico (admisión rechaza `null`) | `sesiones/*.jsonl` | UNKNOWN | sin `M` no hay puntero confirmado; `Sesion.ultima`/`mtime` prohibidos | nunca desde L3 | no se publica `M` |
| 8 | `sesion_bytes_confirmados` | requerido-semántico | ninguno | UNKNOWN | — | nunca | no se publica `M` |
| 9 | `sesion_prefix_sha256` | requerido si offset | ninguno | UNKNOWN | — | nunca | no se publica `M` |
| 10 | `evento_confirmado_id` | requerido-semántico | ninguno | UNKNOWN | — | nunca | no se publica `M` |
| 11 | `eventos_byte_offset` | requerido-semántico | ninguno | UNKNOWN | — | nunca | no se publica `M` |
| 12 | `eventos_prefix_sha256` | requerido si offset | ninguno | UNKNOWN | — | nunca | no se publica `M` |
| 13 | `narrativa_bytes_confirmados` | requerido-semántico | ninguno | UNKNOWN | — | nunca | no se publica `M` |
| 14 | `narrativa_prefix_sha256` | requerido si offset | ninguno | UNKNOWN | — | nunca | no se publica `M` |
| 15 | `version_schema` | sí | constante 2 | DIRECTLY_PRESENT | — | — | n/a |

**7 fronteras** (`CAMPOS_FRONTERA_V2`, autoridad del schema): `sesion_bytes_confirmados`,
`sesion_prefix_sha256`, `evento_confirmado_id`, `eventos_byte_offset`, `eventos_prefix_sha256`,
`narrativa_bytes_confirmados`, `narrativa_prefix_sha256`. W3 **no hardcodea** esta lista: la importa
de `esquemas/estado.py` (lección M-1 de W1).

**Salida L3 (all-or-nothing):** uno o más required son `UNKNOWN` ⇒ **NO** `M` current; salida
`RECOVERY_REQUIRED`/`UNDECIDABLE` accionable. La adopción de `meta.json` (W2) sí ocurre; el `M` no.

## 3. Interpretación load-bearing: fuente `M` v1 (form) vs fuente L3

El PLAN §5.7 está redactado **para L3** (sin `M`). W3 también recibe `M` v1 (L4). Regla de W3, sin
reinterpretar el PLAN:

- **Fuente L4 (`M` v1):** los **7 campos conservados** (`id`, `campaña_id`, `personaje_activo_id`,
  `fase_actual`, `escena_actual`, `turno`, `sesion_id`) provienen **verbatim** del payload v1 en
  crudo. Clave presente con valor `null` ⇒ `PROVEN_NULL` (hecho). Clave ausente ⇒ `UNKNOWN` (bloquea).
  Las **7 fronteras** no existían en v1: el form autorizado 001 las introduce a `null` ⇒
  `FORMA_V2_NULL` (publicable por autoridad de 001/§8-W3 «M v1→v2 durable»; **no** es un valor
  histórico afirmado). El resultado es un `M` v2 de **forma** (L5): `admitir_unidad` devolverá
  `RECOVERY_REQUIRED`. W3 **no** afirma fronteras.
- **Fuente L3 (sin `M`):** todos los required salvo `campaña_id`/`version_schema` son `UNKNOWN` ⇒
  `RECOVERY_REQUIRED`; **nunca** se crea `M`. `id` es `UNKNOWN` por §5.7.
- La publicación del form v1 requiere que los 7 conservados estén publicables. Las 7 fronteras
  `FORMA_V2_NULL` cuentan como publicables **sólo** para el form v1; una frontera `UNKNOWN` (p. ej.
  L3, o una fuente que no es el form autorizado) **bloquea**. `PROVEN_NULL` ≠ `UNKNOWN`.

Esta interpretación se registra como **W3-I1** para adjudicación de Sol. Alternativa estricta (no
publicar nunca form v1) haría inalcanzable el DoD «M v1→v2 durable» y contradiría 001 (autoridad de
referencia citada por el PLAN).

## 4. Clases de evidencia y resultado

`ClaseEvidencia(StrEnum)`: `DIRECTLY_PRESENT`, `DERIVABLE`, `DERIVABLE_LOWER_BOUND`,
`PROVEN_BY_PHYSICAL_HISTORY`, `PROVEN_NULL`, `FORMA_V2_NULL`, `UNKNOWN`, `CONFLICT`, `INVALID`.

`AdjudicacionCampo(campo, clase, valor, fuente, publicable, motivo)` — `valor` usa un sentinela
interno (`AUSENTE`) para no confundir «sin valor» con `null`; **nunca** `None` polisémico.

`OutcomeTransformacion(StrEnum)`: `PUBLICADO`, `YA_ACTUAL`, `RECOVERY_REQUIRED`, `UNDECIDABLE`.

`ResultadoTransformacion(campana_id, outcome, campos, campos_bloqueantes, m_path, publicado, motivo)`.

## 5. Required y publicabilidad

- `CAMPOS_ESTADO_PARTIDA = tuple(EstadoPartida.model_fields)` ⇒ paridad 15/15 verificada en test
  (si el schema añade un campo, el test debe fallar).
- `CAMPOS_REQUERIDOS`: los 14 no-`version_schema` del §5.7 (el `version_schema` es estructural y
  siempre `DIRECTLY_PRESENT=2`). `personaje_activo_id` cuenta como requerido: si falta ⇒ `UNKNOWN` ⇒
  bloquea (evita el default `None` silencioso).
- Publicables: `DIRECTLY_PRESENT`, `DERIVABLE`, `DERIVABLE_LOWER_BOUND`,
  `PROVEN_BY_PHYSICAL_HISTORY`, `PROVEN_NULL`, `FORMA_V2_NULL`.
- Bloqueantes: `UNKNOWN`, `CONFLICT`, `INVALID`.
- **All-or-nothing:** si cualquier requerido no es publicable ⇒ `RECOVERY_REQUIRED` +
  `campos_bloqueantes`; 14/15 ⇒ no `M`; 1 required `UNKNOWN` ⇒ no `M`.

## 6. Extracción (read-only) y provenance

`extraer_evidencia(raiz_storage, campaign_id, diagnostico) -> EvidenciaEstado` lee:

- `campañas/<id>/meta.json` (precondición W2);
- `campañas/<id>/estado_partida.json` **en crudo** (diccionario JSON, sin parsear v2 con defaults);
- `campañas/<id>/narrativa/entradas.jsonl` (cabeceras `campaña_id`);
- `campañas/<id>/eventos.jsonl`, `sesiones/*.jsonl`, `fichas/*.json`: **se consideran** y se registran
  como fuente, pero **no** demuestran por sí solos ningún required (§5.7).

Nunca se consulta `mtime`/`ctime`/`Sesion.ultima`/selector/`campaña_activa`. La extracción **no
escribe** (fingerprint before==after probado incluso ante `UNKNOWN`/`CONFLICT`/corrupto).

## 7. Gate, candidato y publicación

Orden: meta precondition → extracción + fingerprint → adjudicación 15/15 → gate → (si publicable)
backup verificado → re-chequeo fingerprint (TOCTOU/S1) → `construir_candidato` →
`EstadoPartida.model_validate` → writer único → re-lectura física.

- **Precondición meta:** `meta.json` válido con `id == campaign_id`; si no, fail-closed.
- **M v2 existente y válido (L5):** `YA_ACTUAL` no-op; **no** se reescribe. Corrupto ⇒ no overwrite.
- **Backup:** se exige `ManifestBackup` VERIFIED **de la misma campaña** (re-verificado
  físicamente). Si no se aporta, W3 crea uno con `crear_backup` (W0). Sin backup no hay publicación.
- **TOCTOU:** fingerprint de las fuentes capturado en extracción; si cambia antes de publicar ⇒
  fail-closed.
- **Writer único:** `GestorEstado.escribir_estado_partida_por_texto` (G-E1:
  `estado_partida.json -> {escribir_estado_partida_por_texto}`). W3 **no** llama al primitivo atómico,
  **no** usa `guardar_estado_partida` (podría delegar en el conmutador y apendar evento), **no**
  apenda eventos.
- **Serialización canónica:** `EstadoPartida.model_dump_json(indent=2)` (formato del owner).
- **G-L:** `estado/migracion_transforms.py` es **caller administrativo** del writer; se añade a
  `AUTORIZADOS_A_ESCRIBIR` (guard). No tool de gameplay, no registro, no startup.

## 8. Non-goals

No journal (W5), no reanudación (W5), no startup integration (W4), no retirada de fallbacks (W6), no
reparación general de `meta.json` (D4 queda W3/W6 pero **fuera** del alcance de esta wave: el objetivo
load-bearing es `M`), no reinterpretación de R1-05 (`TurnoPendiente`/C2-LITE/proofs/ancla), no mutar
storage real, no borrar artefactos legacy.

## 9. Ownership de gaps (TEST-GAP)

W3 cierra **G3** (reconciliación L4/L5 por evidencia, fail-closed) y aporta a **G11** (idempotencia
multi-fichero v1→v2) la parte de transform. G4/G12/G13 y la reanudación quedan W4/W6/W7.
