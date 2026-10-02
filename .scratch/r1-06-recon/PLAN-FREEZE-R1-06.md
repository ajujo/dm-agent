# PLAN-FREEZE R1-06 — Recuperación tras cierre abrupto y migración del storage legacy

> Evidencia de congelación del PLAN. **No normativo por sí solo**: el PLAN sigue siendo la fuente
> ejecutiva. Este documento **no crea autoridad nueva**.

---

## 1. Estado

```
R1-06 PLAN FROZEN
base pre-implementation: fc3b16b03fd52c8fc02e2c925ff309e2b23ec823
third review: APPROVED
Critical: 0
Moderate: 0
decisions: D1-D7 CLOSED
R-1: CLOSED
R-2: CLOSED
waves: W0-W7
wave count: 8
open questions: 0
R1-05: FROZEN
R2+: OUT OF SCOPE
implementation: NOT STARTED
first implementation wave: W0
```

- **PLAN congelado:** `doc/plans/2026-10-01-r1-06-recuperacion-migracion-storage-legacy.md`
  (STATUS: APPROVED / FROZEN).
- **Review final:** `.scratch/r1-06-recon/VERIFICACION-SOL-R1-06-PLAN-THIRD-REVIEW.md`
  (APROBADA, 0 Critical / 0 Moderate).
- **Base de implementación:** el commit documental/recon de freeze (SHA reportado en el acta de
  freeze; a partir de él parte W0, **no** de `fc3b16b`).
- `fc3b16b03fd52c8fc02e2c925ff309e2b23ec823` sigue siendo **PRE-R1-06 PLAN BASE / R1-05 FINAL
  BASE**.

---

## 2. Contrato técnico congelado (resumen; sin reinterpretar)

El PLAN es la fuente ejecutiva. Este resumen sólo fija lo aprobado:

- **Dominant legacy = L3**: 4 campañas reales sin `meta.json` ni `M`; `M` v1→v2 es secundario.
- **Single physical `meta.json` writer = `GestorEstado.escribir_meta_por_texto`.** No hay segundo
  writer físico; no se amplía `PRIMITIVOS_ATOMICOS`.
- **`adopcion_legacy` = admin caller only** (capability/orquestador que delega en el writer único),
  acotado por entrypoint administrativo + clasificación legacy + backup `VERIFIED` + guard/capability.
- **Zero fabricated events**: `eventos.jsonl` byte-idéntico (bytes/size/sha256) antes/después; sin
  `campaña_creada`, sin append, sin rewrite, sin creación.
- **Backup VERIFIED before mutation**: ninguna mutación legacy sin backup verificado.
- **Restore contract**: manifest no autoreferente (`manifest.sha256` companion), estados
  CREATED/COMPLETE/VERIFIED/RESTORABLE, restore a root explícito verificado en temp, path safety,
  taxonomía de fallo (incl. `BACKUP_ENOSPC`); source intacto y restart seguro.
- **UNKNOWN required `M` = fail-closed**: si cualquier campo required de `EstadoPartida` es
  `UNKNOWN`, no se publica `M`; salida `RECOVERY_REQUIRED`/`UNDECIDABLE`.
- **`M` all-or-nothing** (semántico): un JSON schema-valid con defaults no equivale a `M` histórico.
- **Explicit admin migration entrypoint**: `dm-agent migrar-storage --campaña <id>`, independiente de
  `meta.json`/selector/`Sesion.ultima`/`mtime`; separado del startup normal.
- **Selector deterministic**: S0-S5, S1 autoridad del startup, `campaña_activa` nunca sobreescribe un
  selector válido, S2/S3 fail-closed, publicación atómica/idempotente con backup.
- **Physical state outranks stale journal**: adjudicación física por artefacto
  (`PHYSICALLY_ABSENT` / `PRESENT_VALID` / `PRESENT_INVALID` / `AMBIGUOUS`); *physical write succeeds →
  process dies → journal not advanced* ⇒ no reescribe, avanza journal durablemente o fail-closed.
- **Migration journal separate from gameplay `U`**: `storage/campañas/<c>/migracion/`; no reutiliza
  `TurnoPendiente`, `effect_seq`, proofs ni `ConfirmedEventAnchor`.
- **W0 unified**: sin W0a/W0b como alternativa vigente.
- **8 waves exactas**: W0-W7.

---

## 3. Secuencia de review (evidencia histórica)

| ronda | documento | veredicto |
|---|---|---|
| 1 | `VERIFICACION-SOL-R1-06-PLAN.md` | RECHAZADA — 1 Critical + 7 Moderate (C-1, M-1…M-7) |
| corrección 1 | `CORRECCION-PLAN-SOL-R1-06.md` | C-1…M-7 CLOSED (claim) |
| 2 | `VERIFICACION-SOL-R1-06-PLAN-SECOND-REVIEW.md` | RECHAZADA — 0 Critical + 2 Moderate (R-1, R-2) |
| corrección 2 | `CORRECCION-PLAN-SOL-R1-06-ROUND-2.md` | R-1, R-2 CLOSED |
| 3 | `VERIFICACION-SOL-R1-06-PLAN-THIRD-REVIEW.md` | **APROBADA — 0 Critical / 0 Moderate** |

Las reviews rojas son evidencia histórica y **no** se reescriben.

---

## 4. Boundary

- **R1-05:** FROZEN. No se toca C2-LITE, `TurnoPendiente`, effect ownership, proofs,
  `ConfirmedEventAnchor`, W13, W14.
- **R2+:** OUT OF SCOPE. Sin rich scene, chapter/timeline, gameplay rules, character generation.
- **Product diff:** 0. **Test diff:** 0. **Staged:** 0 (esta evidencia se incluye en el commit de
  freeze).

---

R1-06 READY FOR W0. NO IMPLEMENTATION.
