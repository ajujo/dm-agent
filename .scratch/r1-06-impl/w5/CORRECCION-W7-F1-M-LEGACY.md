# CORRECCIÓN W7-F1 — orquestación `M` legacy (L4/L5) — R1-06 W2/W5

> **Corrección del owner W2/W5** al finding **W7-F1 (MODERATE)** descubierto por la conformance
> W7. Base: `e389bbf6bc2410f0039503748312ddaf028fba71`. **No commit, no stage.** Preparado para
> review Sol focal. Evidencia histórica W7 preservada intacta (`.scratch/r1-06-impl/w7/`).
> Motivo: PLAN R1-06 §7.1 (flujo del entry point incluye transforms W3), §8-W3 («M v1→v2
> durable»), AUTORIDAD A3, y los casos E2E W7 «M legacy» / «M-5: crash-safe M migration».

---

## 1. Root cause

El primitive W3 `transformar_estado_legacy` funciona, pero **ningún camino productivo lo
invocaba**. `_resolver_m` (`src/dm_agent/estado/migracion.py`) sólo intentaba el transform si el
artefacto físico era `PHYSICALLY_ABSENT` **y** la clase era `L4`/`L5`. Ambas condiciones son
**mutuamente excluyentes** (la clase `L4`/`L5` exige que el `M` exista), así que la rama de
transform era **dead code**. Además, el gate de clase del entry point rechazaba `L4`/`L5` con
`ErrorNoAdoptable`, y `enumerar_legacy`/`--todas` sólo veía `L3`.

Sonda original (`.scratch/r1-06-impl/w7/probes/sonda_f1_m_legacy.out`): los tres casos de
orquestación dejaban `M.version=1`.

## 2. Autoridad

- **PLAN §7.1**: «detección read-only (W1) → backup verificado (W0) → adopción administrativa
  (§5.4) → **transforms/reconciliación (W3)** → journal (W5) → resultado».
- **PLAN §8-W3**: «M v1→v2 durable».
- **AUTORIDAD A3/A3b**: el migrador v1→v2 se ejecuta sobre storage.
- **PLAN §8-W7**: casos E2E «M legacy» y «M-5 crash-safe M migration».
- **AUTORIDAD §4.1**: «el caso real es registro de campaña + reconciliación sin `M`»; el
  `M` v1→v2 es secundario pero **soportado**.
- **W3-I1=A / W3 single owner**: no se duplica la lógica 15/15 ni la semántica de fronteras.

## 3. Call graph (dónde se cortaba)

```
cli.main(["migrar-storage","--campaña",id])
  → _main_migrar_storage
  → mig.migrar_campaña_legacy
      ├─ journal non-DONE → reanudar_migracion → _avanzar_hasta_done → _asegurar_reconciliacion
      │                                                              → _resolver_m  ← [CORTE: early-return PRESENT_VALID]
      ├─ resultado_si_ya_registrada (meta) → no-op                          ← [CORTE: L4+meta]
      └─ gate de clase (L3 only) → ErrorNoAdoptable                         ← [CORTE: L4/L5 fresh]
  → migracion_transforms.transformar_estado_legacy   (owner W3, nunca invocado)
  → GestorEstado.escribir_estado_partida_por_texto   (writer único)
```

## 4. Predicado

- **ANTES (imposible):**
  ```python
  estado = _estado_m_fisico(...)
  if estado is not EstadoArtefacto.PHYSICALLY_ABSENT:
      return estado
  ...
  if diagnostico.clase not in (L4_M_V1, L5_M_V2_LEGACY):
      return EstadoArtefacto.PHYSICALLY_ABSENT
  transformar_estado_legacy(...)   # dead
  ```
- **DESPUÉS (forma física + clase):**
  ```python
  estado = _estado_m_fisico(...)
  if estado in (PHYSICALLY_PRESENT_INVALID, AMBIGUOUS):
      return estado                       # corrupto/ambiguo ⇒ fail-closed, sin transform
  diagnostico = diagnosticar_storage(...)
  if diagnostico.clase not in (L4_M_V1, L5_M_V2_LEGACY):
      return estado                       # current (L1/L2) o sin M (L3) ⇒ no-op
  return _transformar_m_legacy(...)       # M legacy PRESENTE ⇒ owner W3
  ```

Principio central: **`M` presente ≠ `M` current**. La decisión depende de la **forma**
(`L4`/`L5` = legacy transformable) y del contract W3, no de la sola presencia.

### 4.1 Cambios de soporte (W2)

- `migrar_campaña_legacy`: el gate de clase acepta `L3`/`L4`/`L5`; la revalidación TOCTOU también.
- Camino `resultado_si_ya_registrada`: si la clase es `L4`/`L5` y hay journal (`DONE`) con
  preimagen, se conduce al owner W3 (reutiliza el backup existente; **no** crea journal/backup
  nuevo).
- `adopcion_legacy.adoptar_campaña_legacy`: acepta `L3`/`L4`/`L5` (mismos invariantes).
- `enumerar_legacy`: enumera `L3`/`L4`/`L5` para que `--todas` alcance las transformables.

## 5. Casos (product flow, sin edits manuales de estado)

| caso | resultado | test |
|---|---|---|
| **L4 fresh** (M v1, sin meta) → `--campaña` | backup → adopción → W3 → `M` v2, journal DONE, eventos byte-idéntico | `test_w7f1_l4_fresh_cli_transforma_m_v2` |
| **L4 adopted** (meta + M v1) → `--campaña` | no-op de meta + W3 → `M` v2 | `test_w7f1_l4_meta_ya_adoptada_transforma_m_v2` |
| **L4 resume** (journal RECONCILIANDO + M v1) | W5 reanuda + W3 → `M` v2 | `test_w7f1_l4_resume_transforma_m_v2` |
| **L5** (M v2 fronteras null) | W3 `YA_ACTUAL` ⇒ **sin reescritura** (decisión W3: L5 no transformable) | `test_w7f1_l5_v2_null_no_reescribe` |
| **CURRENT** (L1) presente | 0 llamadas a W3; bytes idénticos | `test_w7f1_current_presente_no_invoca_w3` |
| **CORRUPT** | `ErrorNoAdoptable`, 0 mutación | `test_w7f1_corrupt_m_fail_closed` |
| **L3** (sin M) | meta, **sin** `M` (all-or-nothing) | `test_w7f1_l3_no_fabrica_m`, `test_w2a_l4_adoptable_y_no_fabrica_m_incompleto` |
| **crash M-5** (E-M5) | mata antes del writer; resume → v2 exactly-once | `test_w7f1_hardkill_publicacion_m_legacy_resume` |
| **idempotencia** | 2ª pasada no-op, bytes estables | `test_w7f1_l4_idempotente_segunda_pasada` |
| **backup first** | el transform ve backup restaurable | `test_w7f1_backup_antes_de_transformar` |
| **W3 owner reuse** | la orquestación invoca `transformar_estado_legacy` | `test_w7f1_reutiliza_owner_w3` |
| **`--todas`** | L3 + L4 migran/transforman; registrada intacta | `test_w7f1_cli_todas_l3_l4_no_toca_registrada` |

Post-fix probe (`.scratch/r1-06-impl/w7/probes/sonda_f1_m_legacy.post.out`):
```
caso1 L4-sin-meta: clase=L4 rc=0 M.version=2
caso2 L4-con-meta: clase=L4 rc=0 M.version=2
caso3 resume-L4:   rc=0 M.version=2
caso4 primitivo-W3: outcome=PUBLICADO M.version=2
```

## 6. L5 — decisión registrada

W3 (`_leer_m_v2_valido` + `transformar_estado_legacy`) trata un `M` v2 **schema-válido** como
`YA_ACTUAL` (no-op), incluidas las fronteras `null` (L5). Por tanto **L5 no se transforma**; se
conduce al owner W3 (alcanzable) y el resultado es no-reescritura. No se inventa una semántica de
reconciliación de fronteras que W3 no define. W3-I1=A intacto.

## 7. Sensitivities (copia aislada `/tmp/f1rev`, restaurada)

| id | mutación | resultado |
|---|---|---|
| **S-F1** | reintroducir `estado is not ABSENT → return` (predicado imposible) | **7 RED** (fresh, resume, idempotencia, owner reuse, backup, `--todas`, hard-kill) |
| **S-no-op** | tratar `M` legacy presente como `PRESENT_VALID` sin transform | idéntico a S-F1 |
| **S-current** | forzar transform también para clase current | **RED** (`test_w7f1_current_presente_no_invoca_w3`) |
| **S-L3** | añadir `UNKNOWN` a `CLASES_PUBLICABLES` | **2 RED** (`test_l3_no_m_recovery_required`, `test_default_fabrication_never_used`) |
| **S-U** | neutralizar `_exigir_sin_u_pendiente` | **RED** (`test_pending_u_blocks`) |

Copia eliminada; el repo real no se tocó.

## 8. G3 — cierre

TEST-GAP **G3** (reconciliación L4/L5 por evidencia): **primitivo W3 PASS** +
**integración productiva PASS** (L4 fresh/adopted/resume vía `migrar-storage`/reanudación).
`W3-I1=A` preservado; `FORMA_V2_NULL` sólo donde W3 la autoriza.

## 9. Gates (reales)

| gate | resultado |
|---|---|
| W0 `test_backup_r1_06.py` | 23 |
| W1 `test_migracion_deteccion_r1_06.py` | 38 |
| W2 `test_migracion_r1_06.py` | 50 |
| W3 `test_migracion_transforms_r1_06.py` | 44 |
| W4 `test_arranque_reconciliacion_r1_06.py` | 21 |
| W5 `test_migracion_interrumpida_r1_06.py` | 72 |
| W6 `test_retiro_fallbacks_r1_06.py` | 17 |
| `ruff check` / `ruff format --check` | All checks passed / 317 files |
| `mypy src/dm_agent` | Success (97 files) |
| `check_perfil` / `check_linea_base` | ✓ / ✓ |
| full `pytest -q` | **3597 passed** |
| staged | **0** |

## 10. Diff

Producto (justificado; ninguno es path W7):
```
M src/dm_agent/estado/migracion.py        (_resolver_m + _transformar_m_legacy; gate L3/L4/L5;
                                           retry ya-registrada; enumerar_legacy L3/L4/L5)
M src/dm_agent/estado/adopcion_legacy.py  (gate de clase L3/L4/L5)
```
Tests owner W2/W5:
```
M tests/test_migracion_r1_06.py              (10 W7-F1 + se corrige el obsoleto test_w2a_rejects_non_l3)
M tests/test_migracion_interrumpida_r1_06.py (+1 E-M5 hard-kill)
```
Script E2E nuevo (PLAN §8-W7 `scripts/r1_06/`):
```
?? scripts/r1_06/escenarios_w7.py            (crash seam en la publicación M legacy→v2)
```
Evidencia:
```
?? .scratch/r1-06-impl/w5/CORRECCION-W7-F1-M-LEGACY.md   (este documento)
?? .scratch/r1-06-impl/w7/probes/sonda_f1_m_legacy.post.out
```

`W3` (`migracion_transforms.py`) **sin cambios**: primitive intacto, single owner. `W6` sin
cambios. `W4` sin cambios. `W5` journal sin rediseño.

## 11. Self-check

```
W7-F1:          CLOSED (reachable productivamente)
W3 PRIMITIVE:   UNCHANGED
W3-I1:          A
L4 FRESH:       M v2
L4 ADOPTED:     M v2
L4 RESUME:      M v2
L5:             YA_ACTUAL (no rewrite; no transformable per W3)
CURRENT:        NO REWRITE / 0 W3 calls
CORRUPT:        FAIL-CLOSED
L3:             NO M FABRICATION
BACKUP:         FIRST
PENDING U:      R1-05 FIRST
JOURNAL:        SOUND / DONE
CRASH M-5:      SAFE / exactly-once
IDEMPOTENT:     YES
EVENTS:         UNCHANGED
W6:             INTACT
W7-A1:          B FROZEN
REAL STORAGE:   UNTOUCHED (fingerprint identical)
STAGED:         0
```
