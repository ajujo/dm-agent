# VERIFICACIÓN W7 — E2E crash matrix + conformance final (R1-06)

> **Evidencia de implementación W7.** **No commit, no stage.** Base:
> `e389bbf6bc2410f0039503748312ddaf028fba71` (`main`, R1-06 W6 CLOSED AND COMMITTED).
> Contrato: `.scratch/r1-06-impl/w7/W7-CONTRACT.md`. Matriz:
> `.scratch/r1-06-impl/w7/CONFORMANCE-MATRIX-R1-06.md`. Finding:
> `.scratch/r1-06-impl/w7/W7-FINDING-F1-M-LEGACY-ORCHESTRATION.md`.
> Autoridad: PLAN R1-06 §8-W7/§5.7/§7.1/§9, PLAN_FASES DoD R1.6, AUTORIDAD-R1-06, ADJUDICACION,
> LEGACY-MATRIX, TEST-GAP, cierres Sol W0-W6.

---

## 0 — Preflight

```
git rev-parse HEAD        -> e389bbf6bc2410f0039503748312ddaf028fba71   ✅
git branch --show-current -> main                                        ✅
git diff --cached --stat  -> (vacío)                                     ✅ 0 staged
tracked                   -> clean
```

Diff W7: **solo `.scratch/r1-06-impl/w7/`** (contrato, matriz, finding, sonda, esta evidencia).
**0 cambios de producto, 0 cambios de tests.**

---

## 1 — W7-A1 (FROZEN): **B**

El DoD «las campañas previas **migran sin pérdida**» se interpreta con la definición del propio
PLAN §1: *migrar = adquirir metadata current (registro) y, **cuando la evidencia lo permita**, un
`M` reconciliado; nunca fabricar historia*. Autoridad decisiva:

- PLAN §1 (`:33`): definición de migrar.
- PLAN §5.7 (`:317-327`): «Salida L3 (all-or-nothing) … **NO** se publica `M` … La adopción de
  `meta.json` (W2) sí ocurre; el `M` no».
- PLAN §8-W3: `UNKNOWN required ⇒ no M`.
- AUTORIDAD A5: prohibida la reconciliación automática («fabricar CLEAN»).
- AUTORIDAD §4.1: «el caso real es registro de campaña + bootstrap/reconciliación sin `M`».
- W3-I1=A FROZEN.

**Consecuencia:** L3 real ⇒ `meta.json` adoptado + fail-closed accionable (`MIGRATION_REQUIRED`)
es la salida **conforme**, no un fallo. No procede blocker por W7-A1.

---

## 2 — Storage real (read-only)

Fingerprint before == after: **True**. `git status storage/ config/`: limpio.

| campaña | W1 clase | tiene M | tiene registro | W4 admisión | W6 selección runtime | disposición final |
|---|---|---|---|---|---|---|
| `campana_bench_a` | L3 | no | no | `MIGRATION_REQUIRED` | no seleccionada (`via=ninguna`) | registrable por admin; `M` no publicable |
| `campana_demo` | L3 | no | no | `MIGRATION_REQUIRED` | no seleccionada (ignora `campaña_activa`) | idem |
| `campana_qa_turno` | L3 | no | no | `MIGRATION_REQUIRED` | no seleccionada | idem |
| `campana_tyr` | L3 | no | no | `MIGRATION_REQUIRED` | no seleccionada | idem |

- 49 ficheros, 4× L3, 0 `meta.json`, 0 `M`, 0 selector, 0 journal.
- `resolver_campaña(..., campaña_explicita=None)` ⇒ `ResultadoResolucion(None, "ninguna")`
  (`campaña_activa="campana_demo"` **ignorada**).
- `enumerar_legacy` ⇒ las 4, alcanzables por admin (read-only).
- **No se migró ninguna real.** No se añadió evidencia inexistente a las originales.

### 2.1 Respuesta final §54 — ¿migrable hoy sin inventar historia?

| campaña | ¿migrable (registro) hoy sin inventar? | ¿por qué | acción autorizada |
|---|---|---|---|
| `campana_bench_a` | **SÍ** | L3 con historia atribuible; `meta.json` derivable; `creado_en` lower-bound | `migrar-storage --campaña campana_bench_a` (crea backup) |
| `campana_demo` | **SÍ** | idem | idem |
| `campana_qa_turno` | **SÍ** | idem | idem |
| `campana_tyr` | **SÍ** | idem | idem |

### 2.2 Respuesta final §55 — ¿usable para gameplay tras R1-06?

| campaña | ¿usable? | autoridad |
|---|---|---|
| las 4 | **NO** (fail-closed) | PLAN §5.7 «Salida L3»: no se publica `M` sin prueba; W3-I1=A. `MIGRATION_REQUIRED` accionable. `W7-A1=B` permite cerrar R1-06 con esta disposición. |

---

## 3 — Matriz E2E (§8-W7)

14 filas PASS, **2 BLOCKED** (E-MLEG, E-M5) por el finding W7-F1. Detalle en
`CONFORMANCE-MATRIX-R1-06.md §B`.

| caso | estado |
|---|---|
| E-L3, E-FRESH, E-CLEAN, E-U, E-CORRUPT, E-RESUME, E-RESTART2, E-WRONG, E-ISO, E-BACKUP, E-FB, E-STARTUP, E-M2, E-M3, E-M6 | PASS |
| **E-MLEG** (M legacy producto), **E-M5** (crash-safe M migration) | **BLOCKED (W7-F1)** |

## 4 — G1-G13

12/13 PASS; **G3** (reconciliación L4/L5) tiene el **primitivo W3 PASS** pero la **integración
productiva BLOCKED**. Detalle en `CONFORMANCE-MATRIX-R1-06.md §A`.

---

## 5 — FINDING W7-F1 (MODERATE) — `M` legacy L4/L5 no alcanzable

Ver `W7-FINDING-F1-M-LEGACY-ORCHESTRATION.md`. Resumen:

- `_resolver_m` (`migracion.py:865`) sólo transforma si `_estado_m_fisico == PHYSICALLY_ABSENT`
  **y** `clase ∈ {L4,L5}`. Ambas condiciones son **mutuamente excluyentes** (L4/L5 exige el fichero
  presente) ⇒ rama **dead code**.
- El entry point `migrar-storage --campaña` sobre `L4`:
  - sin `meta` ⇒ `ErrorNoAdoptable` (rc 2), `M` queda v1;
  - con `meta` ⇒ no-op (rc 0), `M` queda v1.
- Sonda reproducible: `.scratch/r1-06-impl/w7/probes/sonda_f1_m_legacy.py[.out]`:
  ```
  caso1 L4-sin-meta: clase=L4 rc=2 M.version=1
  caso2 L4-con-meta: clase=L4 rc=0 M.version=1
  caso3 resume-L4:   rc=0 M.version=1
  caso4 primitivo-W3: outcome=PUBLICADO M.version=2
  ```
- **Owner:** W2/W5 (`estado/migracion.py`). **Severidad:** Moderate (categoría «migration legacy
  campaigns made unreachable»). **Impacto real:** 0 campañas (0 `M` real); sin pérdida ni
  fabricación; fail-closed.
- **W7 no parchea producto** (PLAN §8-W7: «Modified files: ninguno productivo»). Se reporta para
  adjudicación (§53 del encargo).

---

## 6 — Sensitivities

Las sensibilidades W6 (S-FB1, S-FB2) siguen verificadas en la review W6 sobre bytes idénticos.
W3/W5 documentan sus sensibilidades (`test_default_fabrication_never_used`, `backup_precede_mutation`,
`test_skip_u_no_migra`, `test_physical_ahead_roll_forward_no_replay`, etc.). La sensibilidad
**W7-A1** (tratar L3 como migratable) no aplica como producto: W7-A1=B; si se forzara, el gate
W4-A1=A/W3-I1=A la rechaza (cubierto por `test_l3_insuficiente_migration_required_sin_writes`).
**No se dejó ninguna mutación.**

---

## 7 — Gates (base sin cambios)

| gate | resultado |
|---|---|
| W0 `test_backup_r1_06.py` | 23 |
| W1 `test_migracion_deteccion_r1_06.py` | 38 |
| W2 `test_migracion_r1_06.py` | 39 |
| W3 `test_migracion_transforms_r1_06.py` | 44 |
| W4 `test_arranque_reconciliacion_r1_06.py` | 21 |
| W5 `test_migracion_interrumpida_r1_06.py` | 71 |
| W6 `test_retiro_fallbacks_r1_06.py` | 17 |
| R1-05 crash (`test_e2e_crash_matrix.py`) | 22 |
| R1-05 conformance | 128 |
| `ruff check` / `ruff format --check` | All checks passed / 316 files |
| `mypy src/dm_agent` | Success (97 files) |
| `check_perfil` / `check_linea_base` | ✓ / ✓ |
| full `pytest -q` | **3585 passed** |
| staged | **0** |

W7 no añade tests (wave bloqueada por W7-F1 fuera de scope); el full permanece 3585.

---

## 8 — Real-storage fingerprint

```
before == after: True
storage/: 49 ficheros, 4 L3, 0 meta, 0 M, 0 selector, 0 journal
config/proyecto.json: bytes estables; campaña_activa="campana_demo" NO borrada
git status storage/ config/: limpio
```

---

## 9 — Veredicto

```
W7-A1:                    B
FINAL DOD:                NO SATISFECHO (E-MLEG/E-M5 bloqueados por W7-F1)
REAL L3:                  4× L3; no usables (fail-closed accionable, conforme W7-A1=B)
REAL L3 MIGRABLE:         sí (registro meta; M no publicable)
PLAN RISK L3:             NON-BLOCKING BY AUTHORITY (PLAN §1/§5.7; W7-A1=B)
G1-G13:                   12 PASS + G3 primitivo PASS / integración BLOCKED
FINDING ABIERTO:          W7-F1 MODERATE (owner W2/W5)
PRODUCT EDITS:            0
TESTS W7:                 0 (wave bloqueada)
REAL STORAGE:             UNTOUCHED
R1-05:                    FROZEN
W7:                       BLOCKED POR W7-F1
STAGED:                   0
COMMIT:                   NONE
```
