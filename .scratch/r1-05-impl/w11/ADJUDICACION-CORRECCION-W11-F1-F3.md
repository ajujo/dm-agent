# ADJUDICACION-CORRECCION-W11-F1-F3

> Respuesta a `.scratch/r1-05-impl/w11/VERIFICACION-SOL-W11-STARTUP-CLOSURE.md` (ROJO).
> Sesión de implementación W11. READ-ONLY sobre el review; se corrige producto/tests SOLO F1/F2/F3.
> `HEAD` sigue `626cae5`. Sin commit, sin staging. No se reinterpreta NK11.2-bis ni se añade schema,
> journal, recovery, W12 ni R1-06.

---

## 1. Preflight

```
git rev-parse HEAD        -> 626cae53e10d62ceca3e32a379c88517ef9b0069
git diff --check          -> limpio
git diff --cached --stat  -> vacío (0 staged)
```

Árbol W11 preservado: no se usó `reset`, `clean`, `stash`, `restore` ni `add -A`.

---

## 2. F1 — prefijo confirmado antes del recovery (CRITICAL)

### Root cause exacta

`admitir_unidad` (`src/dm_agent/nucleo/arranque.py`) leía `M` y, si existía `turno_pendiente.json`,
validaba estructura + `U` y **retornaba `RECUPERAR` sin ejecutar el escalón 3**
(`verificar_prefijos_confirmados`), que solo aparecía en la rama sin `U`. Después, el recovery
productivo (`TurnoDurable._recuperar_pendiente`) adjudicaba (`recover_effect`), cerraba y commiteaba
sin verificar el prefijo. Una sustitución de igual longitud del prefijo confirmado de `S` quedaba
`APPLIED` y `M` adoptaba el hash corrupto (blanqueo indetectable post-`unlink U`).

### Cambio (mínimo, sin nueva semántica)

- `arranque.py`:
  - Nueva fachada **`verificar_prefijos_si_aplica`**: delega en la autoridad única
    `verificar_prefijos_confirmados`; sin `M` (bootstrap fresh/parcial) es no-op legal; `M` ilegible o
    `version_schema != 2` ⇒ fail-closed. Factoriza **la llamada**, no la semántica (§8).
  - En la rama con `U`: si hay `M`, se valida `version_schema == 2` y se ejecuta
    `verificar_prefijos_confirmados` **antes** de autorizar `RECUPERAR`. Mismatch ⇒
    `RECOVERY_REQUIRED`, cero recovery posterior.
- `turno_durable.py`: `_recuperar_pendiente` llama `verificar_prefijos_si_aplica` **antes** de
  `recover_effect`/`close`/`commit` (defensa en profundidad para cualquier caller).
- Orden NK11.2-bis intacto: escalón 1 (R0-03) → 2 (estructural) → **3 (prefijo)** → 4-7 (recovery) →
  8 (proyección). No se movió ningún escalón.

### Fail-closed garantizado

`RECOVERY_REQUIRED` (o `ErrorTurnoDurable` en el seam) ⇒ 0 `recover_effect` posterior, 0 `APPLIED`
nuevo, 0 cierre, 0 commit, 0 rewrite de `M`, 0 `unlink U`, 0 proyección, 0 main loop. No se recalculan
hashes desde bytes manipulados.

### Cobertura permanente

`tests/test_arranque_precedencia.py` (F1, +4):
`test_pending_u_no_blanquea_prefijo_s_corrupto` (S, same-length JSON válido),
`test_pending_u_no_blanquea_prefijo_n_corrupto` (N real vía `CONTROL_CIERRE`),
`test_pending_u_sana_sin_corrupcion_recupera` (control negativo),
`test_m_v1_con_u_es_recovery_required` (legacy). E queda cubierto por la **misma** autoridad
(`verificar_prefijos_confirmados` valida `E` + ancla de commit NK1.3 r.1-bis); no se pudo construir un
fixture de frontera E no-cero sin un efecto de dominio durable, y no se inventó uno.

`tests/test_arranque_producto_e2e.py::test_f3_startup_bloqueado_por_prefijo_corrupto_con_u` cubre el
mismo invariante **por el constructor productivo** (`SesionInteractiva`), con M/U byte-idénticos.

Sensibilidad: quitar el gate de la rama con `U` ⇒ `F1-sens: RED ✓`.

---

## 3. F2 — bootstrap por campaña objetivo (MODERATE)

### Root cause

`bucle.py._arranque_normativo` usaba `Sesion.ultima(self.dir_sesiones) is not None` (mtime sobre el
directorio **global** `storage/sesiones`) para omitir el bootstrap. Una campaña fresh B con cualquier
sesión de A no se bootstrapeaba, contra NK11.3 (`SK-8/F-12`: otras campañas/sesiones NO bloquean).

### Cambio

Se **eliminó** el gate global. La elegibilidad ya la decide `admitir_unidad` por campaña objetivo
(`es_storage_nuevo_bootstrapeable(campaña_id)`), que evalúa solo el storage/artefactos planificados de
ESA campaña. `Sesion.ultima` **sigue existiendo** y se usa en `continuar_ultima` (R1-04): no se retiró
globalmente (§14); solo dejó de ser proxy de bootstrap eligibility.

### Regresión directa

Tres tests R1-04 T-CLI-9 (`tests/test_sesion_campana.py`) asumían que un target fresh nunca bootstrapea.
Se aislaron **inicializando el target** (`_inicializar` vía `bootstrap_clase_a`) antes de crear la sesión
ajena, de modo que el nuevo arranque por campaña no altere la selección de sesión. El contrato del
desajuste (error accionable, no mutación, return 2, sesión corrupta no reinterpretada) **no cambia**.

### Cobertura permanente

`tests/test_arranque_producto_e2e.py::test_f2_bootstrap_otra_campana_con_sesion_no_bloquea`
(A sesión + B fresh ⇒ B bootstrapea, A byte-idéntica, READY + turno W9) y
`test_f2_campana_con_sesion_propia_no_rebootstrapea` (B ya inicializada ⇒ 0 segundo bootstrap).

Sensibilidad S9: reintroducir `Sesion.ultima` como elegibilidad ⇒ RED.

---

## 4. F3 — E2E productivo + W0b + S6-S10 (MODERATE, evidencia)

### Product E2E (`tests/test_arranque_producto_e2e.py`, 5 tests)

`SesionInteractiva` real, `AgenteDM`/`TurnoDurable`/registro reales, filesystem `tmp_path`, solo el
endpoint LLM simulado. Cubre: fresh → bootstrap → READY → turno W9 normal; segundo arranque sin
re-bootstrap; F2 (A/B); y el gate fatal `RECOVERY_REQUIRED` (constructor `ErrorResolucionCampaña`,
0 LLM). Cierra S8.

### W0b hard-kill (`tests/test_arranque_crash.py` + `scripts/r1_05/escenarios_w11.py`, 6 tests)

`SIGKILL` de proceso real en 3 ventanas load-bearing del bootstrap: `pre_effect` (antes del efecto
físico), `post_effect` (efecto físico, antes de cerrar), `pre_commit` (antes del COMMIT). Proceso 2
(harness, `startup_recupera_bootstrap`) converge con `RECUPERAR_BOOTSTRAP_CLASE_A` + proyección.
Asertos: `U` presente y `M` ausente post-kill; post-recovery 1 sesión, `M` v2, `U` ausente, admisión
`ADMITIDO`, y un tercer arranque no duplica. Sin `subprocess` en `tests/**`, sin `sleep`.

---

## 5. Sensibilidad S1-S10 (copia aislada, `PYTHONPATH` explícito, restauración byte a byte)

| # | mutación | test objetivo | resultado |
|---|---|---|---|
| F1 | quitar gate de prefijo en rama con `U` | F1 tests (S/N/m_v1 + E2E) | **RED ✓** |
| S1 | proyección antes del recovery | `test_r0_03_recovery_bitacora_orden` | **RED ✓** |
| S2 | clase B → `BOOTSTRAP_REQUERIDO` | `test_m_ausente_clase_b_delegado` | **RED ✓** |
| S3 | `CONTROL_BOOTSTRAP` en aborto limpio | `test_control_bootstrap_no_es_clean_abortable` | **RED ✓** |
| S4 | sin guarda de segundo bootstrap | `test_bootstrap_interrumpido_se_recupera_no_se_abre_otro` | **RED ✓** |
| S5 | omitir `reparar_r0_03()` | `test_r0_03_recovery_bitacora_orden` | **RED ✓** |
| S6 | saltar recovery de `TurnoPendiente` | W9/W11 bucle | **RED ✓** |
| S7 | `COMMIT_PENDIENTE` sin reconciliar M→C | `test_commit_crash.py` + `test_commit_preflight.py` | **RED ✓** |
| S8 | `RECOVERY_REQUIRED` → `pass` en bucle | `test_f3_*` product E2E | **RED ✓** |
| S9 | reintroducir `Sesion.ultima` en bootstrap | `test_f2_bootstrap_otra_campana...` | **RED ✓** |
| S10 | forzar LLM en recovery de batch conocido | W9 call-count tests | **RED ✓** |

S8, que en el review era GREEN, queda **invertida a RED**.

---

## 6. Conteos y gates (real)

- W11 focal total (5 ficheros): **37 tests** — `test_arranque_precedencia.py` 15,
  `test_bootstrap.py` 8, `test_bootstrap_abort.py` 3, `test_arranque_crash.py` 6,
  `test_arranque_producto_e2e.py` 5.
- `tests/test_arranque_crash.py`: **6 passed**.
- Product E2E startup: **5 passed**.
- W10 regression (`test_bitacora_proyeccion.py`): verde.
- W9 regression (`test_bucle_producto_e2e.py`, `test_bucle_reanudacion.py`,
  `test_w9_cierre_final.py`): verde.

```
pytest -q                            -> 3148 passed in 225.38s
ruff check src tests scripts         -> All checks passed!
ruff format --check src tests scripts-> 294 files already formatted
mypy src/dm_agent                    -> Success: no issues found in 90 source files
python scripts/check_linea_base.py   -> ✓
python scripts/check_perfil.py       -> ✓
```

Baseline previo 3133; +15 tests nuevos (F1 +4, E2E +5, crash +6) = **3148**.

---

## 7. Estado final

```
git rev-parse HEAD        -> 626cae5 (sin avanzar)
git diff --check          -> limpio
git diff --cached --stat  -> vacío (0 staged)
```

Archivos:

- Modificados: `src/dm_agent/nucleo/bucle.py`, `src/dm_agent/nucleo/turno_durable.py`,
  `src/dm_agent/estado/coordinador.py`, `tests/test_bitacora_proyeccion.py`,
  `tests/test_sesion_campana.py` (regresión directa F2).
- Nuevos/ampliados: `src/dm_agent/nucleo/arranque.py` (F1), `tests/test_arranque_precedencia.py` (F1),
  `tests/test_arranque_crash.py`, `tests/test_arranque_producto_e2e.py`,
  `scripts/r1_05/escenarios_w11.py`; `tests/test_bootstrap.py`, `tests/test_bootstrap_abort.py`.

No se tocó `bitacora_proyeccion.py` (W10 intacta) ni la semántica de planning/routing/effects de W9.

---

## 8. Closure table

| criterio | estado |
|---|---|
| F1 | **CLOSED** |
| F2 | **CLOSED** |
| F3 | **CLOSED** |
| prefix tamper + U | **BLOCKED** (fail-closed, M/U intactos) |
| target campaign bootstrap | **CORRECT** |
| product E2E | **PRESENT** |
| W0b permanent crash test | **PRESENT** |
| S1-S10 | **TODAS RED** |

`R1-05 W11 POST-REVIEW CORRECTION VERDE — PENDIENTE MICRO-CLOSURE SOL`.

No commit. Y PARA.
