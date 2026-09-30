# VERIFICACION-SOL-W11-F1-F3-MICRO-CLOSURE

> R1-05 W11 — Micro-closure post-review, LIMITADO a F1/F2/F3 y sus regresiones directas.
> Reviewer adversarial final. READ-ONLY. Modelo declarado: GPT-5.6 Sol, thinking high, contexto fresco.
> Autoridad: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK11.2, NK11.2-bis, NK11.3,
> NK11.4-bis, NK11.8, NK13) y `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (W9/W10/W11/W12).
> El review ROJO y las actas de corrección se usaron como **contraste**, nunca como autoridad.
> Toda la reproducción se hizo con sondas propias en `/tmp` (nunca dentro del árbol) y con el
> harness W0b real para el hard-kill.

---

## 0. RESULTADO

**ROJO. R1-05 W11 no puede cerrarse con esta corrección.**

- **0 Critical.**
- **1 Moderate** (F3): el arranque **productivo** no recupera un `CONTROL_BOOTSTRAP` interrumpido
  (`M` ausente + `U` pendiente); el borde lo difiere a `TurnoDurable`, que nunca se activa sin `M`,
  y el camino legacy muta el target del bootstrap hasta hacer fallar la recuperación real. El test
  W0b de hard-kill prueba la **primitiva** de recuperación (proceso 2 de test-support), no el
  arranque productivo, por lo que no detecta el defecto.

F1 y F2 quedan **CLOSED** con reproducción independiente. F3 queda **OPEN**.

---

## 1. PREFLIGHT (real)

```
git rev-parse HEAD        -> 626cae53e10d62ceca3e32a379c88517ef9b0069
git status --short        -> 5 M tracked + untracked W11 (arranque.py, tests, escenarios_w11.py…)
git diff --stat           -> 5 files changed, 275 insertions(+), 9 deletions(-)
git diff --check          -> limpio
git diff --cached --stat  -> vacío (0 staged)
```

`HEAD == 626cae5`, **0 staged**, reviewer sin commit ni staging. `VERIFICACION-SOL-W11-STARTUP-CLOSURE.md`
(sha256 `a05eb9ce…`) y `ADJUDICACION-CORRECCION-W11-F1-F3.md` (sha256 `c1cc0d1a…`) intactos.

---

## 2. DIFF POST-REVIEW — CLASIFICACIÓN DE HUNKS

| path | hunks | ownership |
|---|---|---|
| `src/dm_agent/nucleo/arranque.py` | `verificar_prefijos_si_aplica` + gate en rama con `U` de `admitir_unidad` | **F1** |
| `src/dm_agent/nucleo/turno_durable.py` | gate en `_recuperar_pendiente` + `_proyectar_tras_recovery` | **F1** + escalón 8 |
| `src/dm_agent/nucleo/bucle.py` | eliminado gate `Sesion.ultima`; `RECOVERY_REQUIRED` fatal; `_arranque_normativo` | **F2/F3** |
| `tests/test_arranque_precedencia.py` | +4 tests F1 | tests F1 |
| `tests/test_arranque_producto_e2e.py` | nuevo, 5 tests | tests F2/F3 |
| `tests/test_arranque_crash.py` + `scripts/r1_05/escenarios_w11.py` | nuevo, 6 tests | tests/evidence F3 |
| `tests/test_sesion_campana.py` | fixtures aislados (regresión F2) | test regression |
| `src/dm_agent/estado/coordinador.py` | `ErrorBootstrap`, `bootstrap_clase_a`, `recuperar_bootstrap_clase_a` (aditivo) | F2/F3 (sin cambio a `recover_effect`) |

Sin cambios fuera de esos ownerships. `bitacora_proyeccion.py` **no** modificada (W10 freeze).

---

## F1 — REPRO ORIGINAL (ataque Sol)

Sonda propia `/tmp/solw11b/probe_f1_s.py` + `/tmp/solw11b/probe_f1_prod.py`: bootstrap clase A,
`U NORMAL` con `S.user`+`S.assistant`, sustitución de un dígito de igual longitud dentro de
`S[:F]` (JSON válido, hash distinto), `U` pendiente.

```
S confirmed F = 87   S len = 249   same length = True   json valid = True
S sha 9ae12fcbcc1fac2f -> e0de83ea61301b1a
ADMISION: RECOVERY_REQUIRED | S: prefijo confirmado sustituido/no casa (NK1.3, C-1/C-2)
si_aplica: False
```

Arranque productivo real (`SesionInteractiva` constructor, endpoint LLM explosivo):

```
ABORTO PRODUCTIVO OK: arranque RECOVERY_REQUIRED para 'camp_f1p': S: prefijo confirmado...
M intact: True        U intact: True (exists: True)
bitacora unchanged: True     no new session files: True
```

Snapshot completo (`/tmp/solw11b/probe_f1_snap.py`), M/U/S/N/E por sha256:

```
M INTACT | U INTACT | S MUTATED(injected) | N INTACT | E INTACT
no extra mutation beyond injection: True
```

**Sin** `APPLIED` nuevo, **sin** commit, **sin** unlink, **sin** `sesion_prefix_sha256` nuevo,
**sin** proyección, **sin** main loop. **F1: CLOSED.**

---

## 3. CONTROL NEGATIVO F1

Mismo fixture **sin** mutar `S`, `U` pendiente (`/tmp/solw11b/probe_f1_neg.py`):

```
CONTROL NEGATIVO admision: RECUPERAR
si_aplica: (True, '')
```

No hay falso positivo. `test_pending_u_sana_sin_corrupcion_recupera` verde.

---

## 4. N CONFIRMED PREFIX

Fixture con `CONTROL_CIERRE` commiteado (dos `APPEND_BACKED` sobre N) + `U NORMAL` pendiente;
sustitución de igual longitud en `N[:F]` (`F = 390`); `/tmp/solw11b/probe_ne.py`:

```
[N ATTACK] N sha changed: True
[N ATTACK] admision: RECOVERY_REQUIRED | N: prefijo confirmado sustituido/no casa (NK1.3, C-1/C-2)
[N] M intact: True   U intact: True
```

**N mismo-tamaño + U: BLOCKED.**

---

## 5. E CONFIRMED PREFIX

Construido físicamente (no "misma autoridad"): `eventos_byte_offset = 1279 > 0` tras un commit
posterior al bootstrap; sustitución de igual longitud dentro de `E[:1279]` (JSON válido, hash
distinto). `E` es representable y se ataca de verdad:

```
[E ATTACK] eventos_byte_offset F = 1279
[E ATTACK] E sha changed: True
[E ATTACK] admision: RECOVERY_REQUIRED | E: prefijo confirmado sustituido/no casa (NK1.3, C-1/C-2)
[E] M intact: True   U intact: True
```

Además `verificar_commit_event_confirmado` (ancla NK1.3 r.1-bis) sigue en `verificar_prefijos_confirmados`.
**E confirmed prefix: BLOCKED (demostrado).**

---

## 6. PREFIX GATE ORDER

Traza de llamada con `U` válida (`/tmp/solw11b/probe_order.py`), envolviendo `verificar_prefijos_si_aplica`,
`recover_effect`, `commit_unidad` y `_proyectar_tras_recovery`:

```
('GATE', 'U_exists=True')
('recover_effect', 'U_exists=True')
('recover_effect', 'U_exists=True')
('commit_unidad', 'U_exists=True')
('AFTER_COMMIT', 'U_exists=False')      # unlink de U dentro del commit
('proyectar_tras_recovery', 'U_exists=False')
```

El escalón 3 ocurre **antes** de `recover_effect`, de publicar `APPLIED`, de cerrar/commitear y del
`unlink`. **PREFIX GATE BEFORE RECOVERY: PASS.**

---

## 7. DUAL DEFENSE — UNA SOLA AUTORIDAD

`admitir_unidad` llama `verificar_prefijos_confirmados` (`arranque.py:366`) y `_recuperar_pendiente`
llama `verificar_prefijos_si_aplica` (`turno_durable.py:674`), que **delega** en la misma función
(`arranque.py:321`). No hay segundo validador: `grep` de `verificar_prefijos_confirmados` en `src/`
solo da `arranque.py` (definición + llamadas) y la fachada. La segunda es defensa-en-profundidad sin
divergencia semántica. **PASS.**

---

## 8. DIRECT RECOVERY SEAM

`_recuperar_pendiente` tiene 4 callers productivos (`turno_durable.py:257, 378, 416, 444`), todos
dentro de `TurnoDurable` y todos precedidos por el gate. `recover_effect` tiene callers:
`_recuperar_pendiente` (guardado), `recuperar_bootstrap_clase_a` (O4 exige `M` ausente: no hay
prefijo que validar), `reconciliar_unidad_existente` (reconciliacion.py:190) que **no tiene ningún
caller de producto** (solo tests), `_producir_por_seq`/`_reanudar_invocaciones` (post-admisión, ya
con `M` consistente). `commit_unidad` en producto solo `turno_durable.py:237`. No hay bypass
productivo del gate sobre prefijo confirmado (con `M` presente). **PASS.**

---

## 9. F1 + M→C

`M` v1 con `U` pendiente ⇒ `RECOVERY_REQUIRED` antes de recovery (`test_m_v1_con_u_es_recovery_required`).
La rama con `U` valida `version_schema` y falla cerrado. Sin nuevo `C`. **PASS.**

## 10. F1 + DOMAIN

El fallo del gate corta antes de `recover_effect` (§6), por lo que no se ejecuta recovery de dominio.
En `F1 + prefijo corrupto` el snapshot N/E permanece intacto (§F1). **PASS.**

## 11. FRESH BOOTSTRAP

Campaña realmente fresh (sin `M`) sigue bootstrapeando (§F2, `test_f2_*`, `test_f3_fresh_*`): "no hay
prefijo" no se convierte en corrupción cuando el contrato dice fresh. **PASS.**

---

## F2 — REPRO ORIGINAL

Sonda propia `/tmp/solw11b/probe_f2.py`, storages reales de A y B, constructor productivo:

```
A bootstrapped: True  sessions: ['sesion-6230…']
[B fresh] B M exists: True | A M intact: True | bootstrap added exactly one session: True
[B fresh] B sesion_id set: True
[B init]  no re-bootstrap: True
```

`test_f2_bootstrap_otra_campana_con_sesion_no_bloquea` no monkeypatchea la decisión: construye
storage real de A (bootstrap) y B (fresh). **F2: CLOSED.**

## 12. NO `Sesion.ultima` EN ELIGIBILITY

`grep` en `src/`: `Sesion.ultima` solo en `bucle.py:585` (`continuar_ultima`, seam R1-04/R1-06) y en
un comentario. `_arranque_normativo` usa `admitir_unidad` (target-scoped). **PASS.**

## 13. TARGET-SCOPED DECISION

`es_storage_nuevo_bootstrapeable` evalúa P1–P8 sobre la campaña objetivo, sin `mtime` ni orden global;
P6′ filtra por `campaña_de_apertura`. **PASS.**

## 14. B YA INICIALIZADA

B con su propia sesión ⇒ 0 segundo bootstrap, sin nueva sesión, `M` byte-idéntico
(`test_f2_campana_con_sesion_propia_no_rebootstrapea`, probe). **PASS.**

## 15. LEGACY B (load-bearing)

B con artefacto productivo y sin `M` ⇒ `DELEGADO_R1_06` (`clase_storage=B`), el constructor
**preserva** el camino legacy, `M` no se crea. **PASS.**

## 16. PARTIAL/CORRUPT B

B con sesión `HISTORIA` de la propia campaña y sin `M` ⇒ `DELEGADO_R1_06` (clase B), no fresh, sin
bootstrap destructivo. **PASS.**

## 17. CROSS-CAMPAIGN

`U` pendiente de A **no** bloquea bootstrap de B (`BOOTSTRAP_REQUERIDO`); `U` de B ligada a sesión de
A ⇒ `RECOVERY_REQUIRED` por binding (`validar_U`). **PASS.**

---

## F3 — PRODUCT E2E

`tests/test_arranque_producto_e2e.py` usa `SesionInteractiva` real, `AgenteDM`/`TurnoDurable`/registro
reales y filesystem `tmp_path`; solo el endpoint LLM es fake y se inyecta **después** del constructor.
No monkeypatchea `_arranque_normativo` ni `_reparar_arranque`. Los 5 tests pasan (0.29 s).

## 18. PRODUCT READY E2E

`test_f3_fresh_bootstrap_then_w9_turn`: fresh → bootstrap real por el constructor → READY → turno W9
que commitea (`M.turno` avanza) → segundo arranque idempotente. **PASS.**

## 19. PRODUCT BLOCKED E2E

`test_f3_startup_recovery_required_bloquea_main_loop`: `M` v1 → constructor lanza
`ErrorResolucionCampaña`; 0 LLM, 0 tool, 0 nueva `U`, 0 migración. **PASS.**

## 20. S8 INVERSION

Mutación exacta (`RECOVERY_REQUIRED` → `pass`) en copia aislada `/tmp/solw11b/mut/S8_recovery_required_continues`:

```
FAILED tests/test_arranque_producto_e2e.py::test_f3_startup_recovery_required_bloquea_main_loop
FAILED tests/test_arranque_producto_e2e.py::test_f3_startup_bloqueado_por_prefijo_corrupto_con_u
2 failed, 3 passed
```

**S8 GREEN → RED.** **PASS (evidencia).**

## 21–22. HARD-KILL FILE + W0b HARNESS

`tests/test_arranque_crash.py` es test permanente (6 tests parametrizados). No importa `subprocess`
ni `sleep`; usa `scripts/r1_05/crash_harness.py` (pipes + `SIGKILL`, handshake determinista). El
harness W0b y `scenario_runner.py` **no se modificaron** (git diff vacío); `escenarios_w11.py` es
nuevo. **PASS (harness).**

## 23–27. HARD-KILL (primitiva)

Sonda propia con el harness (`/tmp/solw11b/probe_hk.py`), por cada ventana:

```
[pre_effect]  post_sessions=1 events=1 distinct_ids=1 commit present U_gone=True ADMITIDO
[post_effect] post_sessions=1 events=1 distinct_ids=1 commit present U_gone=True ADMITIDO
[pre_commit]  post_sessions=1 events=1 distinct_ids=1 commit present U_gone=True ADMITIDO
    restart-again: M same=True E same=True sessions same=True
```

1 sesión, 1 bootstrap lógico, 0 evento/efecto duplicado, recovery idempotente. **PASS (primitiva).**

## 28–33. S1–S10

Mutaciones en copias aisladas (`/tmp/solw11b/base` → `/tmp/solw11b/mut/*`, `PYTHONPATH` explícito,
restauración por copia; editable-install no observa la mutación sin `PYTHONPATH`, trampa evitada):

| # | mutación | test objetivo | resultado |
|---|---|---|---|
| F1 | quitar gate de prefijo en rama con `U` | F1 tests + E2E | **RED** (3 failed) |
| S1 | proyección antes del recovery | `test_r0_03_recovery_bitacora_orden` | **RED** |
| S2 | clase B → `BOOTSTRAP_REQUERIDO` | `test_m_ausente_clase_b_delegado` | **RED** |
| S3 | `CONTROL_BOOTSTRAP` en aborto limpio | `test_bootstrap_abort.py` | **RED** |
| S4 | sin guarda de segundo bootstrap | `test_bootstrap.py` | **RED** |
| S5 | omitir `reparar_r0_03()` | `test_r0_03_recovery_bitacora_orden` | **RED** |
| S6 | saltar recovery de `TurnoPendiente` | W9 (bucle/reanudación) | **RED** |
| S7 | `COMMIT_PENDIENTE` sin completar append | `test_commit_crash/preflight` | **RED** |
| S8 | `RECOVERY_REQUIRED` → `pass` | product E2E | **RED** |
| S9 | reintroducir `Sesion.ultima` en bootstrap | `test_f2_bootstrap_otra_campana…` | **RED** |
| S10 | forzar LLM en recovery de batch conocido | `test_recuperar_pendiente_no_reinicia_llm` | **RED** |

**S1–S10: TODAS RED.** **PASS.**

## 34. SENSITIVITY HYGIENE

Todas las mutaciones en `/tmp/solw11b/mut/*` (copias), `PYTHONPATH=<copia>/src` confirmado
(`dm_agent.__file__` en la copia). El repo no se mutó: `git status --short` idéntico al preflight
(5 M tracked + mismos untracked), 0 staged. **PASS.**

## 35–37. TEST QUALITY

- **F1**: `test_pending_u_no_blanquea_prefijo_s_corrupto` entra por `admitir_unidad` +
  `verificar_prefijos_si_aplica`; `test_f3_startup_bloqueado_por_prefijo_corrupto_con_u` entra por el
  constructor productivo. No llama solo a `verificar_prefijos_si_aplica`. **PASS.**
- **F2**: `test_f2_bootstrap_otra_campana_con_sesion_no_bloquea` construye storages reales de A y B,
  sin monkeypatch de la decisión. **PASS.**
- **F3**: el E2E no monkeypatchea `_arranque_normativo`; el único `monkeypatch` de los tests nuevos es
  en `test_r0_03_recovery_bitacora_orden` (registro de orden, no gate). **PASS.**

## 38. W9 FREEZE

Focales W9 (`106 passed`): `test_bucle_producto_e2e`, `test_bucle_reanudacion`, `test_w9_cierre_final`,
`test_w9_appends_diferidos`, `test_w9_planificadores_append_llm`, `test_w9_tool_coverage`. Cambios en
`bucle.py`/`turno_durable.py` acotados a los seams F1/F2/F3; sin regresión de planning/routing/effects/
commit/domain/multi-batch. **PASS.**

## 39. W10 FREEZE

`bitacora_proyeccion.py` no modificada (`git diff` vacío); el cambio en `test_bitacora_proyeccion.py`
es el boundary del owner (`test_wiring_startup_w11_owner_unico`). Focal W10 (`test_bitacora_proyeccion`,
`test_bitacora_crash`) verde. **PASS.**

## 40. W12 BOUNDARY

`grep` de guards/escape hatches/`getenv`/feature flags de W12 en el diff `src/`: **none**. **PASS.**

## 41. R1-06 BOUNDARY

`Sesion.ultima` sigue existiendo (`persistencia/sesion.py:456`) y viva en `continuar_ultima`. Sin
migración nueva (`scripts/migraciones/` sin cambios), sin conversión `M` v1 (→ `RECOVERY_REQUIRED`),
sin consumo de backup, sin legacy repair. **PASS.**

## 42. ERROR BEHAVIOR

El mismatch de prefijo se devuelve como `RECOVERY_REQUIRED` (admisión) o `ErrorTurnoDurable`
(recovery); no hay `except` que lo degrade a fresh/`NOT_APPLIED`/continue. La tupla `except` de
`_arranque_normativo` solo envuelve el bootstrap y no captura el resultado de admisión. **PASS.**

## 43. SNAPSHOT F1

Ver §F1: M/U/N/E byte-idénticos; solo la corrupción inyectada persiste; el arranque no añade
mutación autoritativa. **PASS.**

---

## 44–48. FOCAL / QUALITY / SUITE (real)

```
W11 focal (5 ficheros)                     -> 37 passed in 2.89s
tests/test_arranque_crash.py                -> 6 passed in 2.44s
tests/test_arranque_producto_e2e.py         -> 5 passed in 0.29s
W9 focal (6 ficheros)                       -> 107 passed
ruff check src tests scripts                -> All checks passed!
ruff format --check src tests scripts       -> 294 files already formatted
mypy src/dm_agent                            -> Success: no issues found in 90 source files
python scripts/check_linea_base.py           -> ✓
python scripts/check_perfil.py               -> ✓
pytest -q                                     -> 3148 passed in 221.88s
```

Todo coincide con lo reportado por el implementer.

---

## HALLAZGO

### F3-HK-1 — MODERATE (producto): el arranque productivo no recupera un `CONTROL_BOOTSTRAP` interrumpido; el camino legacy muta su target y destruye la recuperabilidad

- **Cláusula:** NK11.2-bis escalones 4–7 (recuperación de la `U` antes de la FASE 0 de la petición
  nueva; regla dura 1), NK11.3 (`RECUPERAR_BOOTSTRAP_CLASE_A`, O1–O8), NK11.9.
- **Path/línea:**
  - `src/dm_agent/nucleo/bucle.py:472-475` — `_arranque_normativo` devuelve para
    `EstadoAdmision.RECUPERAR` "el recovery se ejecuta en `TurnoDurable`".
  - `src/dm_agent/nucleo/bucle.py:635-651` — `procesar` solo entra en `TurnoDurable` si
    `turno.disponible()`.
  - `src/dm_agent/nucleo/turno_durable.py:192-204` — `disponible()` exige `M.version_schema == 2`
    con `sesion_id`; con `M` ausente (bootstrap interrumpido) devuelve `False`.
  - `src/dm_agent/nucleo/turno_durable.py:659` — `_recuperar_pendiente` (donde vive el gate y el
    recovery) nunca se alcanza.
- **Reproducción independiente** (`/tmp/solw11b/probe_gap.py`, harness W0b real; crash en
  `esc_w11:crash_bootstrap` punto `pre_commit`; después **constructor productivo** `SesionInteractiva`
  + `continuar_ultima` + un turno):

  ```
  bootstrap planned session: sesion-e3aa… exists: True size: 88
  adm before: RECUPERAR
  turno.disponible(): False
  procesar -> 'hola'
  U still pending: True      M exists: False
  target session changed by legacy turn: True | size 88 -> 263
  adm after (1st): RECUPERAR
  adm after (2nd): RECUPERAR
  PROPER RECOVERY FAILED: ErrorBootstrap efecto 0 no concluye en bootstrap:
                          fail-closed: INTEGRITY_ERROR (NK6.1) (NK11.3)
  ```

  La misma prueba con la primitiva de test-support (proceso 2 del test W0b) sí converge: la sonda
  `/tmp/solw11b/probe_hk.py` da 1 sesión/1 evento y `restart-again` sin escrituras. Es decir, el test
  de hard-kill prueba la primitiva, no el arranque productivo.
- **Consecuencia:** tras un crash en el bootstrap, el arranque real no converge: deja `M` ausente y la
  `U` pendiente, entra por el camino legacy (`agente.responder`), **apenda al fichero de la sesión
  objetivo de la `CREATE_BACKED`** (88→263 bytes) y deja el bootstrap en `INTEGRITY_ERROR`
  permanente. Contraviene NK11.2-bis regla 1 («la FASE 0 de la petición nueva NO precede a la
  recuperación de una `U` existente») y anula el entregable de recuperación ante crash de W11. El
  `tests/test_arranque_producto_e2e.py` no cubre este borde (solo fresh y el gate fatal), por lo que
  la cobertura no lo detecta.
- **Corrección mínima (no aplicada):** en `_arranque_normativo`, para `EstadoAdmision.RECUPERAR` con
  `clase_u == CLASE_A` y `U.tipo_unidad == CONTROL_BOOTSTRAP`, despachar
  `recuperar_bootstrap_clase_a` + `reparar_proyeccion` (o, de forma general, no diferir el recovery a
  `TurnoDurable` cuando `M` está ausente: el borde productivo debe resolver la `U` antes de habilitar
  el REPL). Añadir un test productivo de hard-kill por el constructor real (no por el escenario de
  test-support) que verifique: `M` v2, `U` ausente, 1 sesión, y que un turno posterior no muta el
  target antes de la recuperación.

---

## 49. ESTADO FINAL

```
git rev-parse HEAD        -> 626cae53e10d62ceca3e32a379c88517ef9b0069
git status --short        -> idéntico al preflight (5 M tracked + untracked pre-existentes/W11)
git diff --check          -> limpio
git diff --cached --stat  -> vacío (0 staged)
Reviewer: solo este reporte; 0 cambios en producto/tests.
```

---

## 50. CLOSURE TABLE

| criterio | estado |
|---|---|
| F1 | **CLOSED** |
| F2 | **CLOSED** |
| F3 | **OPEN** (F3-HK-1) |
| S same-length + U | **BLOCKED** |
| N same-length + U | **BLOCKED** |
| E confirmed prefix | **BLOCKED** (construido y demostrado) |
| PREFIX GATE BEFORE RECOVERY | **PASS** |
| TARGET CAMPAIGN BOOTSTRAP | **PASS** |
| LEGACY ≠ FRESH | **PASS** |
| PRODUCT E2E | **FAIL** (no atraviesa el borde de crash; el producto no converge) |
| RECOVERY_REQUIRED GATE | **PASS** |
| W0b HARD-KILL | **PASS (primitiva) / FAIL (integración productiva)** |
| S1–S10 | **PASS** (todas RED) |
| W9 FREEZE | **PASS** |
| W10 FREEZE | **PASS** |
| R1-06 BOUNDARY | **PASS** |

---

## SEVERIDAD Y VEREDICTO

- **0 Critical.**
- **1 Moderate** (F3-HK-1): el arranque productivo no recupera el bootstrap interrumpido y el camino
  legacy muta el target, destruyendo la recuperabilidad.

**NO APROBADO.** Se requiere corregir F3-HK-1 y añadir la cobertura productiva del hard-kill antes de
cerrar W11. No se corrige nada (READ-ONLY). Se PARA.
