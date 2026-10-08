# W6-CONTRACT — R2 Wave 6: `M` v3 + migración 002 + coherencia escena↔capítulo

> **Implementation artifact (not committed).** Base
> `32aac59e6927741456eae4e861895a4f9d207d66`. Worktree `~/Lab/Workspace/dm-agent-r2-w6`,
> branch `r2-w6`. Autoridad: PLAN §4.6 (M1.1–M1.14) + Wave 6.

## 1 — Alcance

W6 materializa `capitulo_id` en `M` v3, con un único writer (COMMIT existente), migrador
`002` v2→v3 y coherencia escena↔capítulo fail-closed. No toca R1-05 effect ordering,
atomicidad, recovery, dedupe ni `turno_pendiente`/`transicion_pendiente`.

## 2 — Ficheros

**Producto:**
- `esquemas/estado.py`: `VERSION_ESQUEMA_ESTADO = 3`, `capitulo_id: str = ""`, gate estricto.
- `esquemas/unidad.py`: `EfectoPersistido.capitulo_origen`/`capitulo_destino_normalizada`,
  `RepresentacionManifest.capitulo_id`.
- `estado/commit.py`: `capitulo_target`, `_subops_escena_applied`; `recomponer_target`
  escribe escena+capítulo del MISMO efecto y `version_schema=3`; guard M1.6 (no escena≠""
  con capítulo UNKNOWN).
- `estado/coherencia_capitulo.py` (nuevo): `ErrorCapituloIncoherente`,
  `guion_autoritativo`, `capitulo_de`, `verificar_coherencia(_campaña)`.
- `herramientas/escena.py`: inscribe `capitulo_destino_normalizada` (vía `tags[4]`).
- `estado/coordinador.py`: plomería `capitulo_destino_normalizada` en efectos; `capitulo_id`
  en `PruebaManifest`.
- `nucleo/arranque.py`: admisión `I-M1` fail-closed.
- `estado/migracion_deteccion.py` / `migracion_transforms.py` / `reconciliacion.py` /
  `nucleo/turno_durable.py` / `estado/ancla_commit.py`: v3-aware, preservando L3/L4/L5.
- `scripts/migraciones/002_estado_partida_v2_a_v3.py` (nuevo).

**Tests:** `test_migracion_002_v2_a_v3.py`, `test_coherencia_escena_capitulo.py` (nuevos) +
migración de fixtures R1-05/R1-06 a v3 (campos literales).

## 3 — Invariantes

- `I-M1`: `M.capitulo_id == capitulo_de(guion_autoritativo, M.escena_actual)` para current.
- M1.2: `escena_target`/`capitulo_target` del MISMO efecto APPLIED de mayor `effect_seq`.
- M1.3: `capitulo_id` solo por COMMIT, atómico con `escena_actual`.
- M1.5: divergencia ⇒ `ErrorCapituloIncoherente`; sin repair en R2.
- M1.6: `""` = UNKNOWN; `escena_actual != ""` con `capitulo_id == ""` NO es current.
- M1.7: `002` deriva capítulo solo si es inequívoco; si no, `""` sin fabricar; idempotente;
  backup verificado.
- M1.8: v1 → 001 → v2 → 002 → v3; `002` rechaza v1 directo.
- M1.9–M1.11: L3/L4/L5 conservan su disposición R1-06.

## 4 — Non-goals

Sin segundo writer de `M`, sin repair, sin cambiar R1 effect ordering/crash semantics, sin
R3, sin R4, sin nuevo script authority.
