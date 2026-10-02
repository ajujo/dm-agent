# CORRECCIÓN DEL PLAN R1-06 — ROUND 2 (cierre de R-1 / R-2)

> Corrección **PLAN-ONLY**. Base `fc3b16b03fd52c8fc02e2c925ff309e2b23ec823` (`main`), R1-05 FROZEN.
> Entrada: PLAN R1-06, `ADJUDICACION-R1-06.md`, `CORRECCION-PLAN-SOL-R1-06.md`,
> `VERIFICACION-SOL-R1-06-PLAN-SECOND-REVIEW.md`.
> No se implementa; no se toca `src/`, `tests/`, `docs/`, `doc/` (salvo el PLAN); no se editan las
> reviews históricas.

---

## 1. Resumen

| blocker | estado | mecanismo |
|---|---|---|
| **R-1** (C-1 parcial) | **CLOSED** | `adopcion_legacy` = capability que delega en el único writer físico `escribir_meta_por_texto`; G-L caller; G-E1 intacto |
| **R-2** (M-2 parcial) | **CLOSED** | matriz §5.7 por campo real de `EstadoPartida`; publicación all-or-nothing |

---

## 2. R-1 — Un solo writer físico de `meta.json`

- **Root cause.** La ronda 1 creó un writer propio en `adopcion_legacy.py` con un patrón durable
  distinto, es decir un **segundo writer físico** de `meta.json`. Eso choca con:
  - `test_los_escalones_sin_log_no_decan_a_un_escritor_por_duplicado` →
    `"meta.json": {"escribir_meta_por_texto"}` (exactamente un writer por patrón);
  - `_escritores_sin_evento_por_escritor` derivada de `PRIMITIVOS_ATOMICOS = {_escribir_json_atomico,
    _escribir_lista_atomico}`.
- **Plan section:** §5.4 (reescrito); §8 W2 (owner modules, tests, DoD).
- **New invariant:**
  - `meta.json` tiene **exactamente un** writer físico: `GestorEstado.escribir_meta_por_texto`.
  - `adopcion_legacy.py` es **capability/orquestador**, no writer.
  - Flujo obligatorio: `adopcion_legacy` → `escribir_meta_por_texto` → `_escribir_json_atomico`.
  - G-E1 sigue derivando un solo writer; **no** se añade fila nueva a `_ESCRITORES_SIN_EVENTO`.
  - `PRIMITIVOS_ATOMICOS` **no** se amplía; no se crea primitivo nuevo para `meta.json`.
  - `PERMITIDOS_GL` autoriza `estado/adopcion_legacy.py` **sólo como caller administrativo**, acotado
    por entry point administrativo + clasificación legacy + backup `VERIFIED` + guard/capability +
    zero-event invariant. `escribir_meta_por_texto` no se convierte en API de gameplay.
- **Test / sensitivity:**
  - `eventos.jsonl` **byte-idéntico**: mismos bytes, mismo `size`, mismo `sha256`; si no existía,
    sigue ausente.
  - si `adopcion_legacy` escribe `meta.json` sin delegar en `escribir_meta_por_texto` ⇒ **RED**;
  - segundo writer físico de `meta.json` ⇒ **RED**;
  - se amplía `PRIMITIVOS_ATOMICOS` sin autoridad ⇒ **RED**.
- **Boundary preserved:** G-E1 un solo writer; G-L narrow; R1-01 `Campaña` intacto; R1-05 sin tocar.

---

## 3. R-2 — Matriz de evidencia por campo de `EstadoPartida`

- **Root cause.** La ronda 1 sólo tabuló campos de `Campaña`; la `CORRECCION` afirmaba una tabla de
  `EstadoPartida` que no existía. Sin enumeración, W3/W4 debía inventar qué campos son publicables, con
  defaults del schema (`turno=0`, `escena_actual=""`, `fase_actual=exploracion`, fronteras `null`)
  que podían producir un `M` aparentemente current.
- **Plan section:** §5.7 (nueva); §8 W3 (objetivo, owner, invariantes, algoritmo, S-M1…S-M5); §8 W4.
- **New invariant:**
  - matriz por **campo real** del schema `EstadoPartida` v2: `id`, `campaña_id`,
    `personaje_activo_id`, `fase_actual`, `escena_actual`, `turno`, `sesion_id`,
    `sesion_bytes_confirmados`, `sesion_prefix_sha256`, `evento_confirmado_id`,
    `eventos_byte_offset`, `eventos_prefix_sha256`, `narrativa_bytes_confirmados`,
    `narrativa_prefix_sha256`, `version_schema`;
  - para cada campo: `REQUIRED?`, `LEGACY SOURCE`, `CLASSIFICATION`, `PROOF/ALGORITHM`,
    `PUBLICABLE WHEN`, `FAILURE BEHAVIOR`;
  - clasificación permitida: DIRECTLY_PRESENT / DERIVABLE / DERIVABLE_LOWER_BOUND /
    PROVEN_BY_PHYSICAL_HISTORY / UNKNOWN;
  - **all-or-nothing:** cualquier required `UNKNOWN` ⇒ no se publica `M`;
  - ningún default convierte `UNKNOWN` en current;
  - salida L3: sin `M` ⇒ `RECOVERY_REQUIRED`/`UNDECIDABLE` (fail-closed). No existe `M` parcial.
- **Test / sensitivity:** S-M1 borrar proof de `turno` ⇒ no `M`; S-M2 proof de `escena_actual` ⇒ no
  `M`; S-M3 frontera `UNKNOWN` ⇒ no `M`; S-M4 inyectar default para campo `UNKNOWN` ⇒ **RED**; S-M5
  `M` parcial ⇒ detector `MIXED_SCHEMA`/`CORRUPT`, nunca `current clean`.
- **Boundary preserved:** no se redefine `EstadoPartida` (R1-05); no se fabrican fronteras
  (R1-05-144); W4 consume `RECONCILIABLE` o `UNDECIDABLE`, no inventa campos.

---

## 4. Observaciones LOW — adjudicadas

| obs | decisión |
|---|---|
| **LOW 1 — TOCTOU/S1** | Migración administrativa single-process y exclusiva por campaña; ningún writer de gameplay muta durante inventory/backup/verification/migration; source cambiado ⇒ backup `NOT VERIFIED` ⇒ no mutación; sin locking distribuido. (§6) |
| **LOW 2 — terminología** | ADJUDICACION: “Bootstrap clase B” → “Reconciliación legacy clase B” en §3 y §8. |
| **LOW 3 — W0a/W0b** | Eliminada la propuesta como alternativa abierta; W0 unificada; OQ2 cerrada; 8 waves. |
| **LOW 4 — `creado_en`** | Semántica explícita: cota inferior (`DERIVABLE_LOWER_BOUND`), no instante exacto; sin timestamp físico ⇒ `UNKNOWN` ⇒ fail-closed. Se registra `creado_en_semantica=lower_bound`. |
| **LOW 5 — W2 size** | Sub-cierre interno W2.a/W2.b/W2.c dentro de una sola W2; DoD verde sólo si las tres funcionan. No se crean waves. |
| **LOW 6 — M-6 fase×artefacto** | Contrato mínimo fase × artefacto en §5.6; W5 materializa la matriz exhaustiva. |

---

## 5. Validación R-1 (YES/NO)

| pregunta | respuesta |
|---|---|
| ¿Existe exactamente un writer físico de `meta.json`? | **YES** (`escribir_meta_por_texto`) |
| ¿Es `escribir_meta_por_texto`? | **YES** |
| ¿`adopcion_legacy` delega en él? | **YES** |
| ¿`adopcion_legacy` **no** es segundo writer? | **YES** |
| ¿G-E1 sigue derivando un solo writer? | **YES** |
| ¿G-L autoriza únicamente el caller administrativo? | **YES** |
| ¿`eventos.jsonl` queda byte-idéntico? | **YES** (bytes/size/sha256) |
| ¿No se amplían primitivos atómicos? | **YES** |

## 6. Validación R-2 (YES/NO)

| pregunta | respuesta |
|---|---|
| ¿Se enumeraron todos los campos reales de `EstadoPartida`? | **YES** (15 campos) |
| ¿Cada required tiene source/classification/proof? | **YES** |
| ¿`UNKNOWN` required bloquea publicación? | **YES** |
| ¿Los defaults NO convierten `UNKNOWN` en current? | **YES** |
| ¿M publication es semánticamente all-or-nothing? | **YES** |
| ¿L3 tiene salida clara? | **YES** (sin `M` ⇒ `RECOVERY_REQUIRED`/`UNDECIDABLE`) |

## 7. Global check

```
C-1 original:  CLOSED
R-1:           CLOSED
M-2 original:  CLOSED
R-2:           CLOSED
M-1:           CLOSED
M-3:           CLOSED
M-4:           CLOSED
M-5:           CLOSED
M-6:           CLOSED
M-7:           CLOSED
```

## 8. Waves

```
W0  backup verified + harness
W1  read-only classification
W2  legacy adoption + admin entrypoint + selector
W3  transforms + evidence reconciliation
W4  legacy reconciliation + startup integration
W5  interrupted migration + physical adjudication
W6  fallback retirement
W7  E2E + conformance
```

WAVE COUNT: **8**.

## 9. Git boundary

- `git diff -- src/` → vacío
- `git diff -- tests/` → vacío
- `git diff -- docs/` → vacío
- `0 staged`
- Reviews históricas (`VERIFICACION-SOL-R1-06-PLAN.md`,
  `VERIFICACION-SOL-R1-06-PLAN-SECOND-REVIEW.md`) → **intactas**.
- Artefactos modificados/creados: PLAN draft, `ADJUDICACION-R1-06.md`,
  `CORRECCION-PLAN-SOL-R1-06.md`, `CORRECCION-PLAN-SOL-R1-06-ROUND-2.md`.

---

R1-06 PLAN CORRECTION ROUND 2 COMPLETE.

R-1: CLOSED
META WRITER: SINGLE
PHYSICAL WRITER: escribir_meta_por_texto
LEGACY ADOPTION: ADMIN CALLER ONLY
G-E1: PRESERVED
G-L: NARROW
EVENTS: BYTE-IDENTICAL
R-2: CLOSED
ESTADOPARTIDA FIELD MATRIX: COMPLETE
UNKNOWN REQUIRED: FAIL-CLOSED
PARTIAL M: FORBIDDEN
CLASS B: EVIDENCE-BASED RECONCILIATION
TOCTOU: ADJUDICATED
creado_en: SEMANTICS EXPLICIT
W0: UNIFIED
WAVES: W0-W7
WAVE COUNT: 8
OPEN QUESTIONS: 0
R1-05: FROZEN
R2+: INTACT
PRODUCT DIFF: 0
TEST DIFF: 0
STAGED: 0

PLAN: READY FOR THIRD REVIEW
NO IMPLEMENTATION.
