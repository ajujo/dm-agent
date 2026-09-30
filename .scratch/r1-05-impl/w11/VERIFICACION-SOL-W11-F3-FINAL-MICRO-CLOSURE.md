# VERIFICACION-SOL-W11-F3-FINAL-MICRO-CLOSURE

> R1-05 W11 — Micro-closure FINAL del borde productivo F3 (`CONTROL_BOOTSTRAP` con `M` ausente)
> + spot-check de regresión F1/F2.
> Reviewer adversarial final. READ-ONLY. Modelo declarado: GPT-5.6 Sol, thinking high,
> contexto fresco, sin fallback.
> Autoridad primaria: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK11.2, NK11.2-bis,
> NK11.3, NK11.8, NK13) y `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (W9/W10/W11/W12).
> Los reviews previos y el acta de adjudicación se usaron **solo como contraste**, nunca como autoridad.
> Toda la reproducción se hizo con sondas propias en `/tmp` y con el harness W0b real; el repo no se
> mutó (`git status` idéntico al preflight).

---

## 0. RESULTADO

**VERDE — FINAL MICRO-CLOSURE APROBADA.**

- **0 Critical.**
- **0 Moderate.**
- **F1: CLOSED.** **F2: CLOSED.** **F3: CLOSED.**
- El borde productivo real (`SesionInteractiva`) recupera un `CONTROL_BOOTSTRAP` interrumpido con
  `M` ausente **antes** de aceptar cualquier turno o llamada al modelo; `NORMAL`/`TOOL`/`CONTROL_CIERRE`
  con `M` ausente fallan cerrado; `TurnoDurable.disponible()` **no** se relajó.
- Sensibilidad F3 reproducida **ROJA** (11 failed). Spot-checks F1/F2 **GREEN**.

---

## 1. PREFLIGHT (real)

```
git rev-parse HEAD        -> 626cae53e10d62ceca3e32a379c88517ef9b0069
git status --short        -> 5 M tracked (coordinador.py, bucle.py, turno_durable.py,
                             test_bitacora_proyeccion.py, test_sesion_campana.py)
                             + untracked W11 (nucleo/arranque.py, tests, scripts/r1_05/escenarios_w11.py…)
                             + untracked pre-existentes
git diff --stat           -> 5 files changed, 343 insertions(+), 9 deletions(-)
git diff --check          -> limpio
git diff --cached --stat  -> vacío (0 staged)
```

`HEAD == 626cae5`, **0 staged**, `git diff --check` limpio. Reviewer: **0 mutaciones en el repo**
(todas las sondas, la copia de sensibilidad y el hard-kill se ejecutaron fuera del árbol, en `/tmp`).
`git status` final idéntico al preflight.

Reviews autoritativos intactos (sha256 recalculado al cierre):

```
a05eb9ce… VERIFICACION-SOL-W11-STARTUP-CLOSURE.md            (coincide con el registrado a05eb9ce…)
8846bf32… VERIFICACION-SOL-W11-F1-F3-MICRO-CLOSURE.md
5d6e4359… ADJUDICACION-W11-F3-BOOTSTRAP-PRODUCTIVO.md
44f3a28f… VERIFICACION-W11-STARTUP-BOOTSTRAP.md
```

---

## 2. DIFF DEL ÚLTIMO FIX — CLASIFICACIÓN

El rango está **sin commit** (W11 no se ha commiteado), por lo que no existe una frontera git entre
la primera micro-closure y la corrección F3. La atribución se hizo por **lectura de código** y por la
diferencia de `git diff --stat` respecto a la micro-closure anterior (`275 → 343` insertions tracked,
+68; el resto son ficheros nuevos untracked).

Cambios atribuibles a F3 (los posteriores a la primera micro-closure):

| path | cambio F3 | ownership |
|---|---|---|
| `src/dm_agent/nucleo/arranque.py` (untracked) | `ResultadoAdmision.tipo_unidad: str \| None = None`, poblado **solo** en el retorno `RECUPERAR` con `U` presente | F3 — routing |
| `src/dm_agent/nucleo/turno_durable.py` | nueva fachada `recuperar_bootstrap_campaña` (delega en `recuperar_bootstrap_clase_a`) | F3 — seam |
| `src/dm_agent/nucleo/bucle.py` | rama `RECUPERAR` de `_arranque_normativo`: con `M` presente difiere a `TurnoDurable`; con `M` ausente + `tipo_unidad=="CONTROL_BOOTSTRAP"` recupera **antes** de READY; con `M` ausente y otro tipo → `ErrorResolucionCampaña` | F3 — routing |
| `tests/test_arranque_producto_e2e.py` | +6 tests productivos (recovery, no duplicación, fail-closed ×3, cross-campaign) | test F3 |
| `tests/test_arranque_crash.py` + `scripts/r1_05/escenarios_w11.py` | +6 tests de hard-kill productivo; escenario `startup_productivo_recupera_bootstrap` | evidencia F3 |
| `.scratch/.../ADJUDICACION-W11-F3-BOOTSTRAP-PRODUCTIVO.md` | acta | evidencia |

**No se observó ningún cambio semántico fuera de F3 ni de las regresiones de test directas.** En
particular no cambian: `bitacora_proyeccion.py` (W10 freeze, `git diff` vacío), las funciones de
recovery W9 (`recovery`/`commit`/`replay`), el schema durable, ni ningún guard de W12. Los hunks de
coordinador (`ErrorBootstrap`, `ResultadoBootstrap`, `bootstrap_clase_a`, `recuperar_bootstrap_clase_a`)
ya formaban parte del entregable W11 previo a F3; la corrección F3 **los reutiliza sin reescribirlos**.

---

## 3. NO `disponible()` MÁS PERMISIVO (load-bearing)

`git diff -- src/dm_agent/nucleo/turno_durable.py | grep disponible` → **vacío**: `disponible()`
byte-idéntica. Sigue exigiendo `M.version_schema == 2` **y** `M.sesion_id`.

Conducta verificada en sonda productiva propia (`/tmp/solw11final/probe_f3.py`, `case_wrong_type`):
`M` ausente + `U` `NORMAL` / `TOOL` / `CONTROL_CIERRE` ⇒ `ErrorResolucionCampaña`:

```
[wrong NORMAL]         FAIL-CLOSED OK: U 'NORMAL' pendiente con M ausente …: fail-closed
[wrong TOOL]           FAIL-CLOSED OK: U 'TOOL' pendiente con M ausente …: fail-closed
[wrong CONTROL_CIERRE] FAIL-CLOSED OK: U 'CONTROL_CIERRE' pendiente con M ausente …: fail-closed
```

`U` intacta byte a byte, `M` **no** creado. **PASS.**

---

## 4. REPRO F3 ORIGINAL (independiente)

Sonda propia `/tmp/solw11final/probe_f3.py`, con el **harness W0b real** (`escenarios_w11:crash_bootstrap`,
`SIGKILL` en `pre_effect`/`post_effect`/`pre_commit`) y **proceso 2 = constructor productivo real**
`SesionInteractiva` (no helper de recovery), `http_client` explosivo. La sonda no importa `tests.*`.

```
[pre_effect]  pre=[]                                        post=['sesion-8554…']  turn 0->1
[post_effect] pre=['sesion-717b…']                          post=['sesion-717b…']  turn 0->1
[pre_commit]  pre=['sesion-ebb3…']                          post=['sesion-ebb3…']  turn 0->1
```

Antes del fix (finding F3), el producto dejaba `M=False`, la `U` viva, apendaba al fichero de la
sesión objetivo (88→263) y la recuperación posterior fallaba con `INTEGRITY_ERROR`. **Ahora** el
arranque recupera `CONTROL_BOOTSTRAP` **antes** de cualquier turno normal. **PASS.**

---

## 5. PRE-RECOVERY SNAPSHOT

En las tres ventanas, durante el arranque productivo y **antes** de que la recuperación del bootstrap
converja:

- `M` ausente (no existe `estado_partida.json`).
- `U CONTROL_BOOTSTRAP` presente (el crash la dejó pendiente).
- sesión parcial (post_effect/pre_commit) **byte-idéntica** (`sha256` igual al snapshot) — **0 append
  de turno normal**.
- **0 LLM** (`si.agente.cliente.llamadas == 0`), **0 tool**, **0 U nueva**, **0 segundo bootstrap**
  (§12).
- `E`/`N` no reciben append de petición nueva.

**PASS.**

---

## 6. RECOVERY RESULT

Tras el arranque productivo:

- `M` existe, `version_schema == 2`, `M.sesion_id ==` id planificado persistido en la `U` (no se
  re-roló).
- `U` bootstrap resuelta/`unlink` (no existe `turno_pendiente.json`).
- **1 sesión** física; en `post_effect`/`pre_commit` la sesión física es la **misma** (bytes
  idénticos: no se recrea ni se duplica el `CREATE_BACKED`).
- **1 bootstrap lógico**, **1 commit**.
- **0** `INTEGRITY_ERROR` por contaminación del turno nuevo.

**PASS.**

---

## 7. POST-RECOVERY TURN

En la sonda, tras converger la recuperación, se ejecutó un **turno W9 normal** por el camino
productivo (`si.procesar("hola")`) con cliente LLM fake inyectado **después** del constructor:

```
assert out == "hola tras recovery"
assert M.turno: 0 -> 1
assert not turno_pendiente.json
```

Es decir: no hay *early main loop* **y** tampoco *deadlock* permanente. **PASS.**

---

## 8–10. HARD-KILL PRODUCTIVO (pre_effect / post_effect / pre_commit)

Sonda `probe_f3.py` con `SIGKILL` real (`returncode == -9`, `EstadoEscenario.MATADO`) y proceso 2
productivo. Resultado por ventana:

| ventana | sesión post-recovery | `M` v2 | `U` | turno W9 | 3er arranque |
|---|---|---|---|---|---|
| pre_effect | 1 (creada por recovery) | sí | ausente | avanza `turno` | 0 writes |
| post_effect | 1 (misma, byte-idéntica) | sí | ausente | avanza `turno` | 0 writes |
| pre_commit | 1 (misma, byte-idéntica) | sí | ausente | avanza `turno` | 0 writes |

Test permanente equivalente `tests/test_arranque_crash.py`
(`test_bootstrap_hardkill_recupera_por_arranque_productivo[3]`,
`test_bootstrap_hardkill_productivo_tercer_arranque_idempotente[3]`) → **12 passed**. Proceso 2 =
`SesionInteractiva` real. **PASS en las tres ventanas; exactly-once.**

---

## 11. THIRD STARTUP

Tras cualquiera de los tres recoveries, un arranque adicional no produce escrituras autoritativas:
`M` byte-idéntico, mismas sesiones, sin `U`, admisión `ADMITIDO`. Idempotencia real. **PASS.**

---

## 12. NO SECOND BOOTSTRAP (instrumentado)

Sonda propia `/tmp/solw11final/probe_no_second_bootstrap.py`: se instrumenta
`CoordinadorUnidad.begin_unidad` durante el arranque productivo sobre un bootstrap interrumpido.

```
begin_unidad calls during productive startup: []
persisted turno_tx_id=a2af5c22… recovery committed session sesion-e8ae6… OK
```

- **0** nuevas `U`, **0** nuevo `turno_tx_id`, **0** segundo `CONTROL_BOOTSTRAP`. Solo recovery del
  existente (`recuperar_bootstrap_clase_a` no abre `U`). **PASS.**

---

## 13. WRONG TYPE / NO `M`

`M` ausente + `U` `NORMAL` / `TOOL` / `CONTROL_CIERRE` ⇒ `ErrorResolucionCampaña` (fatal de
arranque, NK11.9), **antes** de READY. No se usa `recuperar_bootstrap_campaña`, no hay main loop, no
se crea `M`, la `U` queda intacta. Cubierto además por
`test_f3_u_no_bootstrap_sin_m_es_fail_closed[NORMAL|TOOL|CONTROL_CIERRE]`. **PASS.**

---

## 14. CROSS-CAMPAIGN

`U CONTROL_BOOTSTRAP` de A; arranque target B (`M` B ausente). Sonda y test
`test_f3_bootstrap_pendiente_de_otra_campana_no_se_recupera_como_objetivo`: A **no** se recupera como
B; B bootstrapea lo suyo; bytes de A (`U` y sesión) preservados. El binding de `validar_U`
(`campañas_de_sesion`/`campaña_de_apertura`) falla cerrado ante una `U` ligada a sesión ajena.
**PASS.**

---

## 15–16. `ResultadoAdmision.tipo_unidad` (poblado y confianza)

- Se puebla **solo** en el retorno `RECUPERAR` con `U` presente
  (`arranque.py`, `tipo_unidad=str(u.tipo_unidad)`); el resto de ramas lo dejan en `None`.
- **No se persiste**: `grep tipo_unidad` en `src/` solo da `admitir_unidad` (construcción), el
  routing de `bucle.py` y usos preexistentes de `U.tipo_unidad` en coordinador/turno; no hay campo
  durable nuevo ni segunda autoridad.
- Deriva de la **misma `U` validada** por `validar_U` (mismo objeto que el validador acaba de
  aceptar): no procede de input de usuario, estado global ni caller. Un mismatch resultado/U física
  es **imposible por construcción**. **PASS.**

---

## 17. `recuperar_bootstrap_campaña` — REUTILIZACIÓN DEL OWNER

`turno_durable.recuperar_bootstrap_campaña` construye `CoordinadorUnidad` con
`EjecutorReplayReal` + `despachador_interno` (misma seam INTERNAL que `bootstrap_campaña`) y **delega
en `recuperar_bootstrap_clase_a`**, el owner único en `coordinador.py`. **No** copia clasificación,
replay, effect semantics ni commit logic. La validación O1–O8 la ejecuta
`_bootstrap_exigir_contrato`/`verificar_testigo`. **PASS.**

---

## 18. RECOVERY CLASSIFICATION

`recuperar_bootstrap_clase_a` re-adjudica cada efecto vía `co.recover_effect`:

- `APPLIED` ⇒ no repite efecto (verificado: sesión byte-idéntica en post_effect/pre_commit).
- `NOT_APPLIED` replayable ⇒ replay normativo con id/ruta/bytes persistidos.
- `RECOVERY_REQUIRED`/`UNDECIDABLE` ⇒ `ErrorBootstrap` ⇒ fatal de arranque.
- `CLEAN_ABORT` sobre `CONTROL_BOOTSTRAP` ⇒ `ErrorBootstrap` (NK13: no clean-abortable).

No hay degradación especial para «hacer arrancar» el bootstrap. **PASS.**

---

## 19. F3 SENSITIVITY (bug original reintroducido) — RED

Copia aislada `/tmp/solw11sens` (rsync del árbol de trabajo, sin `.git`), `PYTHONPATH=/tmp/solw11sens/src`
(verificado `dm_agent.__file__` apunta a la copia). Se reintroduce el bug exacto: en la rama
`RECUPERAR` de `_arranque_normativo`, diferir siempre (`if True: return`), restableciendo la
dependencia de `TurnoDurable.disponible()`.

```
PYTHONPATH=/tmp/solw11sens/src pytest tests/test_arranque_producto_e2e.py tests/test_arranque_crash.py -q
→ 11 failed, 12 passed
```

Coincide exactamente con lo reportado (11 failed): 2 E2E productivos + 3 fail-closed + 6 hard-kill
productivos. **F3 SENSITIVITY: RED.** Copia restaurada; el repo nunca se mutó.

Además, sensibilidad S8 puntual (mutación `RECOVERY_REQUIRED → pass` en `bucle.py`, copia aislada):

```
pytest tests/test_arranque_producto_e2e.py -q
→ 2 failed, 9 passed
```

(random `test_f3_startup_recovery_required_bloquea_main_loop` y
`test_f3_startup_bloqueado_por_prefijo_corrupto_con_u`). **RED.**

---

## 20. PRODUCTIVE TEST QUALITY

`tests/test_arranque_producto_e2e.py` (394 líneas, 11 tests):

- construyen `SesionInteractiva` **real** (no helpers de arranque);
- solo se simula el endpoint LLM (`_ClienteSecuencia`) y se inyecta **después** del constructor;
- no monkeypatchean `_arranque_normativo` ni `_arranque_normativo`→READY;
- usan `tmp_path`/storage real; los casos de recovery entran por el constructor productivo;
- las aserciones de F3 verifican bytes de la sesión parcial antes/del recovery y `M.turno` después.
  **PASS.**

## 21. CRASH TEST QUALITY

`tests/test_arranque_crash.py` (12 tests) + `scripts/r1_05/escenarios_w11.py`:

- **no** importan `subprocess` ni usan `sleep` en `tests/**`; el spawn vive en
  `scripts/r1_05/crash_harness.py` (I-3);
- proceso 2 de `startup_productivo_recupera_bootstrap` construye `SesionInteractiva` real (no
  helper-only recovery);
- `SIGKILL` real (`-9`) en cada ventana; watchdog acotado; tercer arranque idempotente.
  **PASS.**

## 22. F1 SPOT-CHECK

Sonda propia `/tmp/solw11final/probe_f1_f2.py`: bootstrap, `U NORMAL` con `S.user`,
sustitución de igual longitud dentro de `S[:F]`, `U` pendiente.

```
[F1-S] RECOVERY_REQUIRED OK: S: prefijo confirmado sustituido/no casa (NK1.3, C-1/C-2)
```

`M` y `U` byte-idénticos; **0** commit, **0** rewrite de `M`, **0** main loop. **F1 sigue CLOSED.**

## 23. N/E F1 SMOKE

Tests existentes que protegen N/E confirmados: `test_pending_u_no_blanquea_prefijo_n_corrupto`,
`test_pending_u_sana_sin_corrupcion_recupera`, y la verificación de ancla de commit de `E`
(`verificar_commit_event_confirmado`) dentro de `verificar_prefijos_confirmados`. Focal W11 (15 +
8 + 3 tests) **GREEN**. **PASS.**

## 24. F2 SPOT-CHECK

Sonda `probe_f1_f2.py::f2_a_does_not_block_b`: A con sesión bootstrapeada, B fresh target ⇒ B
`BOOTSTRAP_REQUERIDO` y bootstrapea; `M` de A intacto. `Sesion.ultima` **no** participa en la
elegibilidad de bootstrap. **F2 sigue CLOSED.**

## 25. LEGACY B

`M` ausente + artefacto `pid`→`fichas/pj:x.json` + **sin** `U` ⇒ `DELEGADO_R1_06`, sin bootstrap, sin
`M`. La excepción F3 exige `U CONTROL_BOOTSTRAP` válida, por lo que **no** transforma legacy sin `M`
en «bootstrap interrumpido». **PASS.**

## 26. FRESH B

`M` ausente + **sin** `U` + B fresh ⇒ `BOOTSTRAP_REQUERIDO` (new bootstrap), nunca el seam F3.
**PASS.**

## 27. F1/F3 INTERACTION

La excepción F3 solo se activa con `M` **ausente**: sin historia confirmada no hay prefijo que
verificar, así que **no** se salta el gate F1. Con `M` presente y `U`, el gate de prefijos se ejecuta
antes del recovery (admisión y `_recuperar_pendiente`). **PASS.**

## 28. `CONTROL_BOOTSTRAP` NK13

`CONTROL_BOOTSTRAP` sigue **fuera** de `TIPOS_ABORTO_LIMPIO`; `test_control_bootstrap_no_es_clean_abortable`
y `test_bootstrap_pendiente_no_es_clean_abort` GREEN; el owner de recovery levanta `ErrorBootstrap`
si apareciera `CLEAN_ABORT`. No existe «`M` ausente → borrar `U` → bootstrap de cero». **PASS.**

## 29. NO EARLY PROJECTION

Con `M` presente + `U` (RECUPERAR) `_arranque_normativo` **retorna** sin proyectar; la proyección
ocurre en `_proyectar_tras_recovery` **después** del commit del recovery. Con `M` ausente +
`CONTROL_BOOTSTRAP`, la proyección ocurre después de `recuperar_bootstrap_campaña`. W10
`regenerar_bitacora` nunca ve una sesión bootstrap parcial. **PASS.**

## 30. S1–S10

No existe un harness permanente que reporte S1–S10 (las mutaciones se hicieron ad-hoc en `/tmp` en la
micro-closure anterior). Los caminos de código de S1–S7/S9/S10 **no** fueron tocados por el último
fix (solo el seam F3). En esta sesión se re-ejecutaron las dos mutaciones load-bearing del borde
corregido:

- **F3 sensitivity** (diferir de nuevo el recovery bootstrap) → **11 failed**: RED.
- **S8** (`RECOVERY_REQUIRED → pass`) → **2 failed**: RED.

S9 (`Sesion.ultima` como elegibilidad de bootstrap) y S10 (LLM en recovery de batch conocido) se
mantienen RED según la micro-closure precedente; su código (`_arranque_normativo` rama
`BOOTSTRAP_REQUERIDO`, `reanudar_invocaciones`) no cambia en el último fix. **Sin regresión.**

## 31. NO LLM BEFORE RECOVERY

Sonda productiva con `_EndpointExplosivo` y fake inyectado después: durante todo el arranque y el
recovery, `si.agente.cliente.llamadas == 0`. El harness productivo usa `http_client` explosivo: si el
recovery no ocurriera y se intentara el camino legacy/LLM, el test fallaría en vez de dar falso
verde. **0 LLM antes del recovery; permitido después.** **PASS.**

## 32. NO SESSION APPEND BEFORE RECOVERY

`sha256` de la sesión parcial idéntico antes y después del arranque productivo en `post_effect` y
`pre_commit` (y sin sesión en `pre_effect`); el único cambio del fichero puede venir del recovery
bootstrap normativo (que no apenda, re-ejecuta el `CREATE_BACKED` persistido). **PASS.**

## 33. W9 FREEZE

`git diff` de `turno_durable.py`/`bucle.py` acotado a los seams F1/F2/F3 (`_arranque_normativo`,
fachada de recovery, gate de prefijo, `_proyectar_tras_recovery`). No cambian planning, tool
routing, F-08, domain effects, generic effects ni commit semantics. Focal W9
(`test_bucle_producto_e2e`, `test_bucle_reanudacion`, `test_w9_cierre_final`,
`test_w9_appends_diferidos`, `test_w9_planificadores_append_llm`, `test_w9_tool_coverage`)
→ **58 passed**. **INTACTA.**

## 34. W10 FREEZE

`git diff -- src/dm_agent/memoria/bitacora_proyeccion.py` **vacío**. Focal W10
(`test_bitacora_proyeccion`, `test_bitacora_crash`) → **49 passed**. Solo cambia el boundary del test
(`test_wiring_startup_w11_owner_unico`), que ahora exige el owner único de la proyección en
`nucleo/arranque.py`. **INTACTA.**

## 35. W12 BOUNDARY

`grep` de guards/escape hatches/`getenv`/feature flags de W12 en el diff `src/` → **ninguno**. El único
bloqueo de main loop es el fatal de arranque necesario para W11. **0 scope creep.**

## 36. R1-06 BOUNDARY

`Sesion.ultima` sigue existiendo (`persistencia/sesion.py:456`) y viva en `continuar_ultima`
(R1-04/R1-06); **0** retirada global, **0** migración `M` v1 (`M` v1 → `RECOVERY_REQUIRED`), **0**
consumo de backup, **0** historical repair. `scripts/migraciones/` sin cambios. **INTACTO.**

---

## 37–41. FOCAL / REGRESIÓN / CALIDAD / SUITE (real)

```
W11 focal (5 ficheros: precedencia 15 + bootstrap 8 + bootstrap_abort 3 + producto_e2e 11 + crash 12)
                                                   -> 49 passed
tests/test_arranque_crash.py                       -> 12 passed
  · test_bootstrap_hardkill_converge_una_sesion[3] (primitiva)          PASS
  · test_bootstrap_recovery_idempotente[3] (primitiva)                  PASS
  · test_bootstrap_hardkill_recupera_por_arranque_productivo[3]         PASS
  · test_bootstrap_hardkill_productivo_tercer_arranque_idempotente[3]   PASS
tests/test_arranque_producto_e2e.py                -> 11 passed
W10 focal (test_bitacora_proyeccion, test_bitacora_crash)  -> 49 passed
W9 focal (6 ficheros)                              -> 58 passed
W4–W8b regresión (11 ficheros)                     -> 85 passed
ruff check src tests scripts                       -> All checks passed!
ruff format --check src tests scripts              -> 294 files already formatted
mypy src/dm_agent                                  -> Success: no issues found in 90 source files
python scripts/check_linea_base.py                 -> ✓ contrato de regresión válido
python scripts/check_perfil.py                     -> ✓ configuración válida
pytest -q                                          -> 3160 passed in 255.87s
```

Todo coincide con lo reportado por el implementer. **3160 passed**, sin `xfail` nuevos.

---

## 42. STATUS FINAL

```
git rev-parse HEAD        -> 626cae53e10d62ceca3e32a379c88517ef9b0069
git status --short        -> idéntico al preflight (5 M tracked + mismos untracked)
git diff --check          -> limpio
git diff --cached --stat  -> vacío (0 staged)
```

`HEAD == 626cae5`, 0 staged. Reviewer: **solo este reporte**; 0 cambios en producto/tests/reviews.
Sin W12.

---

## 43. FINDINGS

**Ninguno nuevo Critical/Moderate** relacionado con F3 ni con regresión de F1/F2.

Las dos observaciones menores de los reviews previos (que `arranque.arrancar()` no tenga llamador de
producto; que la proyección se invoque desde varios call-sites de borde) se mantienen **sin
consecuencia nueva** y ya adjudicadas: la composición productiva respeta la precedencia y el gate F3
vive donde produce el efecto. No se reabren.

---

## 44. CLOSURE TABLE

| criterio | estado |
|---|---|
| F1 | **CLOSED** |
| F2 | **CLOSED** |
| F3 | **CLOSED** |
| `M` ausente + `CONTROL_BOOTSTRAP` | **RECOVERED** (borde productivo) |
| `M` ausente + `NORMAL` | **FAIL-CLOSED** |
| `M` ausente + `TOOL` | **FAIL-CLOSED** |
| `M` ausente + `CONTROL_CIERRE` | **FAIL-CLOSED** |
| SECOND BOOTSTRAP | **BLOCKED** (0 `begin_unidad`) |
| EARLY NORMAL TURN | **BLOCKED** |
| EARLY LLM | **0** |
| EARLY SESSION APPEND | **0** (bytes idénticos) |
| PRODUCT W0b | **PASS** (pre_effect/post_effect/pre_commit) |
| EXACTLY ONCE | **PASS** (1 sesión / 1 commit) |
| THIRD STARTUP | **IDEMPOTENT** |
| F3 SENSITIVITY | **RED** (11 failed) |
| S8 | **RED** (2 failed) |
| F1 SPOT-CHECK | **PASS** |
| F2 SPOT-CHECK | **PASS** |
| W9 | **INTACT** |
| W10 | **INTACT** |
| R1-06 | **INTACT** |
| W12 | **0** |

---

## VEREDICTO

**R1-05 W11 — FINAL MICRO-CLOSURE APROBADA.**

- **0 Critical.**
- **0 Moderate.**
- **F1 CLOSED.**
- **F2 CLOSED.**
- **F3 CLOSED.**
- `M AUSENTE + CONTROL_BOOTSTRAP PENDIENTE` → **RECUPERADO PRODUCTIVAMENTE.**
- **NO DEPENDENCIA INCORRECTA DE `TurnoDurable.disponible()`** (sin cambios; sin `M` no entra al
  camino durable general).
- `NORMAL`/`TOOL`/`CONTROL_CIERRE` sin `M` → **FAIL-CLOSED.**
- **NO SECOND BOOTSTRAP.**
- **NO EARLY MAIN LOOP.**
- **NO EARLY LLM.**
- **NO EARLY SESSION APPEND.**
- **PRODUCTIVE W0b PRE_EFFECT / POST_EFFECT / PRE_COMMIT APROBADOS.**
- **BOOTSTRAP EXACTLY-ONCE.**
- **THIRD STARTUP IDEMPOTENTE.**
- **POST-RECOVERY NORMAL TURN APROBADO.**
- **F3 SENSITIVITY RED.**
- **F1 SPOT-CHECK GREEN.**
- **F2 SPOT-CHECK GREEN.**
- **W9 INTACTA. W10 INTACTA. 0 W12. 0 R1-06.**
- El resto de W11 permanece **CLOSED**.
- **W11 CLOSED — LISTO PARA INTEGRACIÓN GIT BISECTABLE.**

No commit. Y PARA.
