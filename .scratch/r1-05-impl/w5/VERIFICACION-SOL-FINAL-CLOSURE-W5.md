# VERIFICACIÓN SOL — R1-05 W5 FINAL CLOSURE REVIEW (post K-C1/K-C2/K-M1)

Reviewer: GPT-5.6 Sol (high), contexto fresco, sin fallback.
HEAD: `fe0a4c51ff242b97afb4db0d01caf12ef830f835` + árbol W5 (0 eliminaciones, aditivo).
NO se editó producto. NO commit. NO W6.

Autoridad: `doc/specs/2026-09-22-r1-05-kernel-normativo.md`; PLAN §W5/§W11.

---

## 1. RAW VERDICT

**VERDE — APROBADO.** K-C1 CLOSED; K-C2 CLOSED; K-M1 DEFERRED BY DESIGN — CLOSED; C-W5-01/C-W5-02
CLOSED. 0 Critical, 0 Moderate, 1 Minor preservado (K-min1).

Todo el freeze verificado con probes independientes (`probes-final/probes.py`) e inventario físico.

---

## 2. K-C1 CLOSURE (cobertura contigua, NK9.2 4-bis/NK7.2)

**Ejecución real (§A):**
- `preparar_commit`: `gate_completitud` → `_clasificar_todos_los_efectos` → **`validar_u_gate`** →
  mide `O = medir_prefijo_precommit(E)` → **`cobertura_contigua_eventos(u, raiz, o=O)`** → y sólo
  **después** `recomponer_target`/`construir_commit_event`/`_publicar_unidad`.
- `commit_unidad` (recovery): tras `_cargar_actual_exigiendo` y `validar_u_gate`, sobre
  `O = target_rec.estado.eventos_byte_offset`, **antes** del preflight/despacho.

**Prefix exacto (§B):** `cobertura_contigua_eventos` lee `datos[:o]` (bytes), lo divide en registros
JSONL y exige cada `id` reclamado (`_ids_reclamados_precommit` = frontera del predecesor +
`EVENT_BACKED` APPLIED). `[0:O]` no incluye `C` ni la cola. No line/char count.

**Posiciones (§C) — probes, cero escrituras en todas:**

| caso | resultado | cero escrituras |
|---|---|---|
| C1 principio | `BLOCKED (COMMIT BLOQUEADO: evento 'ajeno' no reclamado)` | **True** |
| C1 medio | `BLOCKED` | **True** |
| C1 final | `BLOCKED` | **True** |

**Caso canónico (§D):** todos reclamados (predecesor confirmado con `O>0`) ⇒ gate pasa ⇒
`PREDECESSOR, M.turno=1`. El `expected` del probe se computa de la frontera del predecesor, no del
helper.

**Sensibilidad (§E):** neutralizar `cobertura_contigua_eventos` ⇒ `commit_unidad` =
`PREDECESSOR` (commit permitido) ⇒ los tests C1-A/B/C/E **fallarían** pre-fix. **K-C1 CLOSED.**

---

## 3. K-C2 CLOSURE (validar_U, NK6.4 C/N2)

**Delegación real (§F):** `validar_u_gate(u, campaña_id)` importa y llama **W3** `validar_U`
(`from dm_agent.estado.validador_u import ContextoValidacion, validar_U`); **cero** reimplementación
de e-ter/roles/bindings. Call sites: `preparar_commit` (paso 0-bis-2), `commit_unidad` (tras
`_cargar_actual_exigiendo`) y, por tanto, `reconciliar_unidad_existente` (vía `commit_unidad`).

**NORMAL sin assistant (§G):**
`gate_completitud=True` (vacuo), `validar_U=False` (e-ter), `commit_unidad` → `ErrorPrepareIlegal`;
`reconciliar_unidad_existente` → `RECHAZADO`; inventario físico idéntico ⇒ 0 escrituras. **K-C2 CLOSED.**

**TOOL sin tool_result (§H):** `validar_U=False`
("TOOL COMPLETA sin el efecto de cierre `tool_result` … e-ter") ⇒ commit bloqueado. Autoridad W3.

**Sensibilidad (§AF):** neutralizar `validar_u_gate` ⇒ `PREDECESSOR` (commit permitido) ⇒ tests
C2-A/B/D/E **fallarían** pre-fix.

---

## 4. ZERO-WRITE PROOF (§AA)

Instrumentación por **inventario completo del filesystem** (sha256 por fichero) antes/después:

| fallo | inventario idéntico | residuo `.tmp` | diffs |
|---|---|---|---|
| K-C1 (evento ajeno) | **True** | ninguno | [] |
| K-C2 (NORMAL sin cierre) | **True** | ninguno | [] |
| cross-gate (ambos) | **True** | ninguno | [] |

Snapshot por piezas (probes): `M_sha`, `E_bytes`, `U_sha`, `P_existe` idénticos ⇒ **0** `M`, **0** `C`,
**0** `transicion_pendiente` nueva, **0** cleanup.

**Nota (orden §K/§AA):** `commit_unidad` ejecuta `reparar_r0_03()` **primero** (NK9.1, reparación de
estado **previo** legítima, no mutación del commit). En los casos de fallo de gate no hay pendiente
que reparar ⇒ no hay escritura; el inventario idéntico lo demuestra.

---

## 5. K-M1 / W11 BOUNDARY (§L/M/N/O)

**Cláusulas:** PLAN §W11 asigna la precedencia de arranque completa —`R0-03 → validación estricta
(0.b, NK8.3 paso 0.b) → prefijo → reconciliación → atribución`— a `recuperar_unidad`
(`src/dm_agent/nucleo/arranque.py`, **no existe aún** ⇒ W11 pendiente). NK9.4 **prohíbe** exigir
`len(E)==O` y **prohíbe** tratar la cola posterior como corrupción **en el punto de commit**.

**Tres capas (probe K-M1), `M` + `C` en `O` + cola corrupta:**

| capa | autoridad | resultado |
|---|---|---|
| **A** Anchor | W3 `verificar_commit_event_confirmado` | **True** (identifica `C` en `O`) |
| **B** W2b física | `validar_eventos_estricto` | **TRUNCADO** (cola sin `\n`) |
| **C** W5 cleanup | NK9.4/NK9.7 | **TARGET**, `despachos=0`, `U` retirada |

**Valid tail (probe K-M1-valid-tail):** `O=169 < len(E)`, `H == sha256(E[0:O])`, ancla **True** ⇒ W5
**no** exige `len(E)==fin(C)` (NK9.4 preservado, §N).

**Veredicto (§O): K-M1 DEFERRED BY DESIGN — CLOSED.** Condiciones de cierre: (1) PLAN asigna strict
startup a W11 ✔; (2) W5 no está obligado a ejecutarla (COMMIT NK9.2 sin 0.b) ✔; (3) valid tail
permitido ✔; (4) corrupt tail será bloqueado por W11 (0.b) ✔; (5) W5 **no** activa W11 prematuramente
(0 `nucleo/arranque.py`, 0 gate startup) ✔. Test de boundary:
`tests/test_commit_gates.py::test_km1_w5_confirma_ancla_con_tail_corrupto_boundary` congela las tres
capas. W5 **no** declara "storage completo sano": sólo confirma su commit según NK9.4.

---

## 6. C-W5-01 (§V)

Probe: `M == TARGET` + `C` ausente → **`COMMIT_PENDIENTE`**; `M == TARGET` + `C` presente exacto →
**`TARGET`**. El estado R0-03 (estado antes del evento) **no** se confunde con commit global completo.
**C-W5-01 FALSE POSITIVE — CLOSED** (no reabierto).

## 7. C-W5-02 (§W)

Probe: `O>0` + prefix no vacío + `C` exacto + tail válido → `TARGET`, `O` estable, `H` sólo del prefix,
ancla OK, 0 duplicado. **C-W5-02 CLOSED** (no reabierto).

## 8. M→C NON-REGRESSION (§P)

Probe `M->C-crash`: M publicado (`M.turno=1`), `C` ausente (`E == b""`) ⇒ `COMMIT_PENDIENTE`.
Recovery: `COMMIT_PENDIENTE`, `n_C=1`, `ts=T1` (sellado, **no** regenerado). Crash harness
(`test_commit_crash.py`, 11 tests) verde. Sin inversión por los gates.

## 9. R0-03 (§Z)

`guardar_estado_confirmado` (transicion.py, +44 aditivo) sigue siendo la **única** transición R0-03
asignada al commit W5; orden estado (paso 3) → eventos (paso 5). `reparar_r0_03` delega en el
`reparar` existente. Sin protocolo paralelo, sin reparación inventada. Audit rutas mutación **63 passed**.

## 10. O / H / C (§S/T)

`O` = primer byte de `C` = `len(E)` pre-commit (medido bytes). `H = sha256(E[0:O])` **excluye** `C`
(probe: `H != sha256(prefix+C)`). UTF-8: `O == len(bytes) != len(str)`. Mutación de un campo
load-bearing de `C.datos` (turno=999) ⇒ ancla **rota** (igualdad campo a campo, 15 campos).

## 11. TIMESTAMP / ID (§U)

0 `datetime.now`/`utcnow`/`time.time` en `commit.py`/`reconciliacion.py`/`turno.py`/`coordinador.py`.
`timestamp` sellado una vez y persistido; retry/recovery lo leen (probe: `ts=T1`). `id` UUID5 puro.

## 12. RETRY / NO DUPLICATE (§A/Q/U)

Probe `retry-3x`: `n_C=1`, `M.turno=1`. `C-ack`: `TARGET`, `despachos=0`, `E` byte a byte intacto,
`n_C=1`. `M->C-recovery`: un solo `C`. Partial (1/mitad/len-1)/wrong id/wrong datos/correct-C-later:
todos **INVALID**. Sin reparación nueva.

## 13. STALE CURRENT (§X)

Probe: caller `U0` + CURRENT `U1` ⇒ `ErrorUnidadDesincronizada`, `M.turno=0`, `U` intacta. Los gates
nuevos **no** introducen bypass: `_cargar_actual_exigiendo` precede a `validar_u_gate`.

## 14. W6 / W9 / W11 BOUNDARIES (§AC/AD/AE)

- W6: 0 producers generales; sólo el writer mínimo del commit event (`registrar_evento` usado
  únicamente para el `C` persistido en COMMIT_PENDIENTE). `registrar_evento`/`crear_sesion` no se
  activan como API general.
- `turno.confirmar`: **no** registrada (0 en `registro.py`/`__init__.py`/`base.py`); 0 capability
  (W8b); 0 main-loop calls.
- W11: 0 startup integration; `nucleo/arranque.py` **no existe**; 0 gate startup.

## 15. REGRESSION SENSITIVITY (§AF)

- K-C1: `C1-sensitivity` (gate neutralizado ⇒ `PREDECESSOR`) — test fallaría pre-fix.
- K-C2: `C2-sensitivity` (gate neutralizado ⇒ `PREDECESSOR`) — test fallaría pre-fix.
- K-M1: `test_km1_...` aserta las tres capas (A anchor OK, B strict EOF TRUNCADO, C W5 TARGET).

## 16. GATES (§AG)

| gate | resultado |
|---|---|
| focal W5 (9 ficheros) | **85 passed** |
| W4 (`test_coordinador_*`, aborto) | 97 passed |
| W3 (7 ficheros) | 172 passed |
| W2b/W2a/W0b/W1 | 167 passed |
| audit rutas mutación | 63 passed |
| `ruff check` tracked (`git ls-files`) | All checks passed |
| `ruff check` paths W5 | All checks passed |
| `mypy src/dm_agent` | Success (81 files) |
| `check_linea_base` | ✓ |
| `check_perfil` | ✓ |
| `pytest -q` | **2688 passed** |

Los 24 errores de `ruff check .` están **exclusivamente** en `.scratch/**` untracked (probes W4 + review):
**no** finding W5.

## 17-20. FINDINGS

**0 Critical. 0 Moderate. 1 Minor (K-min1, preservado).**

- **K-min1 (MINOR, preservado):** `preflight_commit(u)` público sobre `u` `CLASE-A` devuelve `INVALID`
  (NK9.4 dice que una `CLASE-A` no entra aquí). La ruta real hace `PREPARE` primero; sin impacto
  productivo. No corregido (no es necesidad directa).

Descartados por la finding policy: docs, naming, dead code, probes untracked.

## 21. ADJUDICATED VERDICT

**R1-05 W5 FINAL CLOSURE APROBADO.** Verificado por inspección de código + probes independientes +
inventario físico + suite completa: coverage gate y `validar_U` ejecutados realmente antes de
cualquier mutación; fallo de gate = 0 escrituras; M→C, R0-03, ancla O/H, timestamp/id, no-duplicado,
stale-current intactos; K-M1 diferido correctamente a W11; W6/W9/W11 sin activar.

Evidence: este documento; `ADJUDICACION-CORRECCION-COMMIT-REVIEW-W5.md`;
`VERIFICACION-SOL-COMMIT-R0-03-ANCHOR-DURABILITY-REVIEW-W5.md` (intacto); `MAPA-NORMATIVO-W5.md`;
`VERIFICACION-W5-COMMIT-R0-03-ANCHOR.md`; probes `probes-final/probes.py`.
