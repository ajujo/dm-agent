# VERIFICACIÓN — SOL CLOSURE REVIEW W0b (crash harness R1-05)

> Review de cierre, contexto fresco. Alcance **cerrado**: la corrección de
> **F-1/F-2/F-3** y la no-regresión directa (handshake, hard-kill, A–F, I-3,
> cleanup/reap). **NO** se edita nada, **NO** commit, **NO** W1a, **NO** review
> general de R1-05.
>
> Artefactos revisados: `scripts/r1_05/crash_harness.py`,
> `scripts/r1_05/scenario_runner.py`, `tests/test_r1_05_harness_selfcheck.py`, y la
> evidencia `.scratch/r1-05-impl/w0b/{VERIFICACION-SOL-CODE-REVIEW-W0b,
> ADJUDICACION-CORRECCION-CODE-REVIEW-W0b, VERIFICACION-W0b-CRASH-HARNESS}.md`.

---

## 1. Raw verdict

**VERDE.** F-1, F-2 y F-3 **CLOSED**, verificado en código real y con sondas
acotadas. Handshake, hard-kill y A–F **sin regresión**. I-3 **intacta**. Bounding
audit: **exactamente un** `.wait(timeout=…)` y **un** `communicate(timeout=…)`, ambos
acotados. Cleanup/reap correcto en todos los caminos. Sin huérfanos. **0 Critical / 0
Moderate**. Un único Minor informativo **fuera del scope de la corrección** (§11).

**Aprobable.**

---

## 2. F-1 — `esperar_ready` doble ⇒ CLOSED

**Código real** (`crash_harness.py:349-351`): la **primera** sentencia de
`esperar_ready` es

```python
if self._ready_alcanzado:
    return True
```

antes de tocar `_ready_r`, de `select`, de EOF o de `wait`. READY es un hecho
histórico monotónico.

**Sonda acotada** (`/tmp/closure_probe.py`): 1ª `esperar_ready()` → `True` (0.027 s);
2ª `esperar_ready(timeout=2.0)` → `True` en **0.0000 s**, con el hijo **vivo**
(`poll() is None`). No relee, no entra en EOF, no espera al hijo, no consume timeout.

**Stress** (30 iteraciones): `0/30 malos` — segunda llamada inmediata, hijo vivo,
kill `-9`, `recoger().estado is MATADO`.

**Regresión R1** (`test_r1_ready_dos_veces_no_cuelga_y_devuelve_true`): asierta
`poll() is None` tras la 1ª, `esperar_ready(timeout=2.0) is True`, `matar() == -9`,
`MATADO`; envuelto en watchdog 15 s. Habría colgado con la versión anterior (cuyo
`proc.wait()` terminal no tenía deadline).

**Resultado: CLOSED.**

---

## 3. F-2 — `recoger` sobre hijo vivo ⇒ CLOSED

**Código real**: `recoger(*, timeout=TIMEOUT_RECOGIDA_POR_DEFECTO)`; si `poll() is
None`, llama `_comunicar_acotado(timeout)` → `self.proc.communicate(timeout=timeout)`;
al expirar captura `subprocess.TimeoutExpired`, llama `_finalizar_acotado()` (kill +
`communicate(timeout=…)` + reap) y lanza `TimeoutRecogida`. No existe ningún
`wait()`/`communicate()` ilimitado.

**Sonda acotada**: `recoger(timeout=0.5)` sobre hijo vivo ⇒ `TimeoutRecogida` en
**0.50 s**, `returncode == -9`, `poll() == -9` (reapeado, no zombie).

**Regresión R2** (`test_r2_recoger_hijo_vivo_es_acotado_y_reapea`): verifica bounded
+ reap. Con la versión anterior habría colgado en `proc.wait()`.

**Resultado: CLOSED.**

---

## 4. F-3 — diagnóstico de READY ⇒ CLOSED

Tres casos distinguidos:

- **READY observado → killed → `esperar_ready`**: devuelve `True` (rama idempotente,
  §2). **Sonda**: `True` en 0.0000 s tras `matar()`. **R3** lo cubre. Nunca
  `FalloAntesDeReady`.
- **READY nunca observado + hijo terminó**: EOF → gracia acotada →
  `proc.wait(timeout=gracia)` retorna → `FalloAntesDeReady` con rc/stderr. **Sonda
  R4**: rc=7, stderr presente. Determinista: **0/40** en stress (la gracia acotada
  elimina la carrera `poll()`-vs-reap del borrador anterior).
- **READY nunca observado + canal cerrado + hijo vivo**: `proc.wait(timeout=gracia)`
  levanta `TimeoutExpired` → `_finalizar_acotado()` (kill+reap) → `ErrorProtocoloReady`.
  **Sonda R5**: `ErrorProtocoloReady`, `poll() == -9`. Determinista: **0/20**.

**Resultado: CLOSED.**

---

## 5. Bounding audit

`rg -n '\.wait\(' scripts/r1_05`:

```
scripts/r1_05/crash_harness.py:387:  rc = self.proc.wait(timeout=gracia)
```

`rg -n 'communicate\(' scripts/r1_05`:

```
scripts/r1_05/crash_harness.py:490:  out, err = self.proc.communicate(timeout=timeout)
```

- **Un solo `wait(`** — acotado por `gracia`, que se calcula
  `max(0.0, min(deadline - time.monotonic(), TIMEOUT_GRACE_EOF))` (`TIMEOUT_GRACE_EOF
  = 1.0`, además cappado por el deadline restante de `esperar_ready`). Acotado.
- **Un solo `communicate(`** — `communicate(timeout=timeout)`; todos los llamantes
  pasan un timeout finito (`TIMEOUT_RECOGIDA_POR_DEFECTO`=30, `TIMEOUT_REAP_POR_DEFECTO`=10,
  o el `timeout` del caller). Acotado.
- No hay otros `wait`/`communicate` en el módulo.

Coincide exactamente con el autorreview. **PASS.**

---

## 6. Cleanup / reap

| camino | terminación | reap | evidencia |
|---|---|---|---|
| normal (A) | hijo sale 0 | `recoger`→`_finalizar_acotado` | test A |
| kill (B) | `proc.kill()` SIGKILL | `_finalizar_acotado` reap | test B, rc -9 |
| timeout de `esperar_ready` | **no mata** (decide el caller) | `__exit__` reapa | probe |
| `TimeoutRecogida` (F-2) | `_finalizar_acotado` mata | reap | R2, `poll()-9` |
| `ErrorProtocoloReady` (F-3) | `_finalizar_acotado` mata | reap | R5, `poll()-9` |
| EOF→`FalloAntesDeReady` | hijo ya muerto | `wait`/`communicate` | R4 |
| excepción en test | `__exit__`→`_finalizar_acotado` | reap | probe (§F-2 stress) |
| `__exit__` | si vivo, kill | reap | probe: `poll()-9` |

`__exit__` usa el mismo helper acotado y, si hay excepción original en vuelo,
**no** la oculta. Tras **cada** sonda de este review:
`ps aux | grep '[s]cripts.r1_05.scenario_runner'` → **NO ORPHAN**. Sin zombies.

**PASS.**

---

## 7. No-regresión del handshake

- Propiedad central intacta: hijo `pre-crash → READY → bloquea control`; padre
  `observa READY → kill`; código post-crash inalcanzable. **Stress D (20 iter.)**:
  `0/20 malos` — `post` ausente y `pre` presente en cada corrida.
- La corrección **no** introduce carrera nueva: la rama idempotente corta antes de
  cualquier read/EOF/wait; la gracia acotada sustituye al `poll()` racy (stress R4
  0/40, R5 0/20).
- `matar()` idempotente: `matar x2` → `-9, -9`.
- `continuar()` tras kill → `EstadoEscenarioInvalido` (no `BrokenPipeError`).

**PASS.**

---

## 8. Tests R1–R6b

| id | test | verifica | ¿watchdog real? |
|---|---|---|---|
| R1 | `test_r1_ready_dos_veces_no_cuelga_y_devuelve_true` | 2ª READY inmediata + hijo vivo + kill/reap | sí (15 s) |
| R2 | `test_r2_recoger_hijo_vivo_es_acotado_y_reapea` | `TimeoutRecogida` + reap | sí |
| R3 | `test_r3_ready_kill_esperar_ready_devuelve_true` | READY→kill→`True` | sí |
| R4 | `test_r4_eof_sin_ready_child_muerto_es_fallo_antes_de_ready` | rc/stderr | sí |
| R5 | `test_r5_eof_sin_ready_child_vivo_es_error_de_protocolo` | `ErrorProtocoloReady` + reap | sí |
| R6 | `test_r6_continuar_tras_kill_lanza_estado_invalido` | `EstadoEscenarioInvalido` | sí |
| R6b | `test_r6b_continuar_tras_ready_completa_normalmente` | READY→continuar→`NORMAL` + bytes post | sí |

**Watchdog no falso**: usa `signal.signal(SIGALRM, handler_que_lanza)` +
`signal.setitimer(ITIMER_REAL, …)`, y **restaura** handler y timer en `finally`. Sonda
dedicada: interrumpe un `os.read` bloqueante tras **1.00 s**. **No** usa
`faulthandler`, **no** `sleep`, **no** `subprocess`. Los tests R1–R6b demuestran
realmente el comportamiento (no tautologías).

**PASS.**

---

## 9. I-3

- `tests/**` W0b: **0** usos de `subprocess`/`os.system`/`os.popen`/`os.spawn`/
  `os.exec`/`pty.spawn`/`asyncio.create_subprocess*`.
- Sin `# noqa` nuevo (el único `noqa` en los ficheros nuevos es texto de docstring).
- `scripts/_regreso/supresion.py`, `scripts/check_linea_base.py` y allowlists
  **sin tocar**; sin re-anchor.
- `python scripts/check_linea_base.py` → **verde** (RC 0).

**PASS.**

---

## 10. Gates (reejecutados)

| gate | resultado |
|---|---|
| `pytest tests/test_r1_05_harness_selfcheck.py -q` | **15 passed** |
| `python scripts/check_linea_base.py` | **verde** |
| `ruff check .` | **All checks passed** |
| `mypy scripts/r1_05/` | **Success: 3 source files** |
| `pytest -q` | **2066 passed** (84.07 s) |
| `python scripts/check_perfil.py` | **verde** |
| `git diff -- src/ config/ doc/specs/ doc/plans/` | **vacío** |

Baseline esperada tras corrección: **2066 passed** — confirmada literalmente.

---

## 11. Findings

**Ningún finding nuevo derivado DIRECTAMENTE de la corrección del lifecycle.**

Hallazgo **informativo, fuera del scope de la corrección** (no bloquea el cierre, no
deriva de F-1/F-2/F-3):

- **I-1 (Minor, preexistente)** — `esperar_ready` no drena `stdout`/`stderr` de forma
  concurrente mientras espera READY. Un escenario que escriba > tamaño de buffer de
  pipe (≈64 KiB) a `stdout`/`stderr` **antes** de `ctx.ready()` puede bloquearse en su
  propia escritura y no alcanzar READY hasta que expire el safety net
  (`TimeoutEsperaReady`). *Observable:* bounded (no hang; lanza `TimeoutEsperaReady`),
  *reproducido* con un escenario que escribe 200 KB a stderr antes de `ready()`.
  *Por qué no es de la corrección:* el borrador original tampoco drenaba; la propiedad
  es idéntica antes y después. *Corrección mínima (si se desea):* documentar el límite
  o drenar con un hilo/`select` sobre los pipes de salida durante la espera — **no
  requerido** para W0b (ningún escenario de R1-05 escribe ese volumen antes de READY).

## 12. Critical

**0.**

## 13. Moderate

**0.**

## 14. Minor

**1** — I-1 (§11), preexistente y fuera del scope de la corrección. Permite aprobación.

---

## 15. Adjudicated verdict

**F-1 CLOSED · F-2 CLOSED · F-3 CLOSED.** Handshake intacto, hard-kill intacto,
cleanup/reap correcto, I-3 intacta. Bounding audit PASS (un `wait(timeout=…)` + un
`communicate(timeout=…)`). Sin huérfanos. 0 Critical / 0 Moderate. Único Minor
preexistente, fuera de scope.

**APROBADO.**

---

**R1-05 W0b CLOSURE APROBADO**

**CRASH HARNESS W0b APROBADO**

**I-3 PERMANECE INTACTA**

**LISTO PARA COMMIT W0b Y APERTURA W1a**

(NO commit, NO W1a — HARD STOP.)
