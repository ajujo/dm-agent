# ADJUDICACIÓN — CORRECCIÓN POST CODE REVIEW W0b (crash harness R1-05)

> Resuelve **todos** los findings del review adversarial
> `.scratch/r1-05-impl/w0b/VERIFICACION-SOL-CODE-REVIEW-W0b.md` (que se conserva
> **sin modificar** como artefacto histórico). Alcance: exclusivamente el crash
> harness W0b. **NO** se tocó producto, PLAN, kernel, SPEC ni I-3.
> Sin commit (HARD STOP).

---

## 0. Findings de entrada

| id | severity (review) | resumen |
|---|---|---|
| F-1 | CRITICAL | `esperar_ready()` cuelga en 2ª invocación tras READY; `timeout` no acota `proc.wait()` |
| F-2 | MODERATE | `recoger()` sobre hijo vivo cuelga (`proc.wait()` sin deadline) |
| F-3 | MODERATE | `esperar_ready` tras READY/matar ⇒ `FalloAntesDeReady` contradictorio |
| F-4 | MINOR | `continuar()` tras matar ⇒ `BrokenPipeError` crudo; `continuar()` sin test |
| F-5 | MINOR | tautología `assert TimeoutEsperaReady is not None` |
| F-6 | MINOR | `crash_point` sin docstring de interpretación |

---

## 1. Raíz única corregida

El harness mezclaba **tres estados** distintos y usaba **esperas ilimitadas**:

- **A** READY nunca observado + hijo **terminó**;
- **B** READY **ya observado** históricamente;
- **C** READY nunca observado + hijo **sigue vivo** con el canal READY cerrado.

Corrección **de la máquina de estados** (no de síntomas):

1. READY es un **hecho histórico monotónico** (`_ready_alcanzado`): una vez observado,
   `esperar_ready` devuelve `True` sin releer el descriptor (§2).
2. **Deadline monotónico único** (`time.monotonic()`) en `esperar_ready`: nada espera
   sin `remaining` (§3).
3. EOF sin READY se **desambigua** por terminación real vs hijo vivo (§4).
4. **Recogida centralizada y acotada** (`_finalizar_acotado`), sin `wait`/`communicate`
   ilimitados en ningún camino (§5).

---

## 2. Semántica idempotente de READY (DECISIÓN 1)

`esperar_ready()` significa "esperar a que **este escenario** haya alcanzado READY".
Es idempotente:

```python
def esperar_ready(self, *, timeout=...):
    if self._ready_alcanzado:
        return True  # inmediato: ni read, ni EOF, ni wait
```

- `esperar_ready(); esperar_ready()` → `True; True` aunque el hijo siga bloqueado,
  haya continuado o haya sido matado.
- Cierra F-1 y elimina la ruta falsa de F-3 cuando READY ya fue observado.

## 3. Deadline real en `esperar_ready` (DECISIÓN 2)

```python
deadline = time.monotonic() + timeout
while True:
    restante = deadline - time.monotonic()
    if restante <= 0:
        raise TimeoutEsperaReady(...)
    listos, _, _ = select.select([self._ready_r], [], [], restante)
    ...
```

Toda la operación queda acotada por un único deadline. **No** se inicia ninguna espera
sin `remaining`.

## 4. EOF sin READY (DECISIÓN 3)

Tras EOF **sin** READY, se distingue con una gracia **acotada** por el deadline
restante (y por `TIMEOUT_GRACE_EOF`), evitando la carrera EOF-vs-reap que sufría un
`poll()` inmediato:

- **Hijo terminó** dentro de la gracia ⇒ `FalloAntesDeReady` (rc + stderr).
- **Hijo sigue vivo** al agotar la gracia ⇒ `ErrorProtocoloReady` (nueva excepción):
  mata + reapea + cierra, acotado. **No** se reinterpreta como "terminó antes de
  READY".

## 5. `recoger` y recogida centralizada (DECISIONES 4 y 5)

Nuevo helper único `_finalizar_acotado(timeout=…)`:

- si el hijo vive → `SIGKILL`; luego `communicate(timeout=…)` (un solo `communicate`:
  espera + drena + evita bloqueo por pipes llenos);
- idempotente (salidas cacheadas; `poll()` no bloquea);
- devuelve `(returncode, stdout, stderr)`;
- usado por `matar`, `recoger`, la rama `FalloAntesDeReady` y `__exit__`.

`recoger(*, timeout=TIMEOUT_RECOGIDA_POR_DEFECTO)`: sobre hijo vivo, al agotar el
deadline mata + reapea y lanza `TimeoutRecogida` (nunca resultado incompleto en
silencio). `ResultadoEscenario` se cachea (idempotente).

Constantes documentadas (un solo lugar, sin números mágicos): `TIMEOUT_READY_POR_DEFECTO`,
`TIMEOUT_RECOGIDA_POR_DEFECTO`, `TIMEOUT_REAP_POR_DEFECTO`, `TIMEOUT_GRACE_EOF`.

## 6. `matar()` / `__exit__` (DECISIONES 6 y 7)

- `matar(*, timeout=…): idempotente` — si el hijo ya terminó, no envía señal y devuelve
  el código existente; nunca `BrokenPipe`/OSError crudo.
- `__exit__` usa el mismo helper acotado: mata+reapea si vive, recolecta si terminó,
  y cierra los descriptores. Si hay excepción original en vuelo, **no** la oculta.

---

## 7. Adjudicación de cada finding

### F-1 — CLOSED (CRITICAL)

- **Cómo se eliminó el wait ilimitado:** la rama terminal `rc = self.proc.wait()` fue
  sustituida. No existe ningún `wait()` sin timeout en `esperar_ready`.
- **Idempotencia:** 2ª llamada tras READY devuelve `True` inmediato.
- **Regresión:** `test_r1_ready_dos_veces_no_cuelga_y_devuelve_true` (watchdog acotado).
  Habría colgado con el harness anterior.
- **Autoreview:** `rg -n '\.wait\(' scripts/r1_05` → **un solo** `proc.wait(timeout=gracia)`.

### F-2 — CLOSED (MODERATE)

- **Comportamiento:** `recoger(timeout=…)` acotado; sobre hijo vivo ⇒ mata+reapea y
  `TimeoutRecogida`.
- **Regresión:** `test_r2_recoger_hijo_vivo_es_acotado_y_reapea` (verifica `poll() == -9`).
- **Autoreview:** `rg -n 'communicate\(' scripts/r1_05` → **un solo**
  `communicate(timeout=timeout)`.

### F-3 — CLOSED (MODERATE)

- **Comportamiento:** con `_ready_alcanzado` True, `esperar_ready` devuelve `True`;
  jamás `FalloAntesDeReady` "terminó antes de READY".
- **Regresión:** `test_r3_ready_kill_esperar_ready_devuelve_true`.

### F-4 — CLOSED (MINOR)

- **Comportamiento:** `continuar()` comprueba estado (`poll()`), lanza
  `EstadoEscenarioInvalido`; envuelve EPIPE/OSError.
- **Regresiones:** `test_r6_continuar_tras_kill_lanza_estado_invalido` y
  `test_r6b_continuar_tras_ready_completa_normalmente` (cubre el camino feliz, antes
  inexistente).

### F-5 — CLOSED (MINOR)

- **Cambio:** eliminada `assert TimeoutEsperaReady is not None`; sustituida por
  `assert not isinstance(exc_info.value, TimeoutEsperaReady)` y `returncode == 3`.

### F-6 — CLOSED (MINOR)

- **Cambio:** docstring de `arrancar_escenario` aclara que `crash_point` **no**
  selecciona puntos en el harness: se propaga al entorno y lo interpreta el
  escenario. Sin cambio de conducta.

---

## 8. Regresiones obligatorias (R1–R6)

| id | test | habría fallado con el harness anterior | cómo |
|---|---|---|---|
| R1 | `test_r1_ready_dos_veces_no_cuelga_y_devuelve_true` | sí | hang |
| R2 | `test_r2_recoger_hijo_vivo_es_acotado_y_reapea` | sí | hang |
| R3 | `test_r3_ready_kill_esperar_ready_devuelve_true` | sí | `FalloAntesDeReady` |
| R4 | `test_r4_eof_sin_ready_child_muerto_es_fallo_antes_de_ready` | — | fija R-A |
| R5 | `test_r5_eof_sin_ready_child_vivo_es_error_de_protocolo` | — | fija R-C |
| R6 | `test_r6_continuar_tras_kill_lanza_estado_invalido` | sí | `BrokenPipeError` |
| R6b | `test_r6b_continuar_tras_ready_completa_normalmente` | — | cubre `continuar()` |

Todas usan el **watchdog POSIX acotado** definido en el propio fichero de test
(`signal.signal(SIGALRM, handler_que_lanza)`, restaurado en `finally`; **nunca**
`faulthandler`, **nunca** `sleep`, **nunca** `subprocess`). El watchdog garantiza que
una reaparición del hang **falle** de forma acotada en vez de colgar la suite.

### Escenarios builtin añadidos para las regresiones

- `"protocolo_defectuoso"` (R5): cierra READY sin protocolo y queda vivo; usa
  `ContextoHijo.cerrar_ready_sin_protocolo()`.
- `"continuar_tras_ready"` (R6b): READY → continuar → escribe bytes post.

No cambian la API pública; son test-support.

---

## 9. No orphan / higiene

- Tras cada sonda: `ps aux | grep '[s]cripts.r1_05.scenario_runner'` →
  **NO ORPHAN**. `__exit__`/`_finalizar_acotado` reapean en todos los caminos.
- Guard de sondas: handler real que **lanza** (`signal.signal(SIGALRM, …)`), nunca
  `faulthandler` como watchdog.

---

## 10. Gates (reejecutados tras la corrección)

| gate | resultado |
|---|---|
| `pytest tests/test_r1_05_harness_selfcheck.py tests/test_r1_05_baseline.py -q` | **31 passed** |
| `pytest tests/test_r1_05_harness_selfcheck.py -q` | **15 passed** |
| `python scripts/check_linea_base.py` | **verde** (RC 0) |
| `ruff check .` | **All checks passed** |
| `mypy scripts/r1_05/` | **Success: 3 source files** |
| `mypy src/dm_agent` | **Success: 65 source files** |
| `pytest -q` | **2066 passed** |
| `python scripts/check_perfil.py` | **verde** |
| `ruff format --check .` | 32 ficheros preexistentes (NO gate; **no creció**) |
| `git diff -- src/ config/ doc/specs/ doc/plans/` | **vacío** |

I-3 permanece **intacta**: `scripts/_regreso/supresion.py`, `scripts/check_linea_base.py`
y allowlists **sin tocar**; los tests nuevos no usan `subprocess`/spawn; sin `# noqa`.

---

## 11. Verdict

**F-1 CLOSED · F-2 CLOSED · F-3 CLOSED · F-4..F-6 CLOSED.**
0 Critical / 0 Moderate conocidos. I-3 intacta. Sin diff de producto/SPEC/PLAN.
Pendiente de **closure review**. Sin commit.
