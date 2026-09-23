# VERIFICACIÓN — SOL CODE REVIEW W0b (crash harness R1-05)

> Code review adversarial **independiente** de la wave W0b, con contexto fresco.
> Alcance: `scripts/r1_05/*`, `tests/_r1_05_harness/*`,
> `tests/test_r1_05_harness_selfcheck.py`, evidencia
> `.scratch/r1-05-impl/w0b/VERIFICACION-W0b-CRASH-HARNESS.md`, y la sección W0b +
> referencias a W13 del PLAN `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`.
> **NO se editó código.** Sin commit.

---

## 0. Nota de método y reproducción abortada

Durante el review se reprodujo un **hang real del harness** que obligó a abortar
manualmente una sonda (`probe aborted manually after ~1436 s due reproducible
harness hang`). Una segunda sonda con `faulthandler.register(SIGALRM, ...)` **tampoco
abortó** (faulthandler sólo imprime el stack; no desenrolla), y hubo que abortarla a
mano; su stack, sin embargo, es la evidencia decisiva:

```
Current thread 0x00000001f98dff80 (most recent call first):
  File ".../python3.11/subprocess.py", line 2011 in _try_wait
  File ".../subprocess.py", line 1264 in wait
  File ".../scripts/r1_05/crash_harness.py", line 289 in esperar_ready   <-- proc.wait()
  File "/tmp/probe_hang.py", line 13 in <module>
```

La causa raíz es de **código del harness**, no de la sonda: `esperar_ready()` deja un
`proc.wait()` **sin deadline** en su rama terminal, y una segunda invocación tras
READY entra por esa rama mientras el hijo sigue vivo y bloqueado en `control_fd`.
Las sondas posteriores usaron un guard que **sí** interrumpe Python
(`signal.signal(SIGALRM, handler_que_lanza)`) y fueron **acotadas**.

Tras cada sonda se comprobó `ps aux | grep '[s]cripts.r1_05.scenario_runner'`:
**no quedó ningún hijo huérfano** (los `finally`/`__exit__` reaparon). No había PID
ambiguo que matar.

---

## 1. Raw verdict

**ROJO.** Un **CRITICAL** reproducible: `esperar_ready()` puede bloquearse
**indefinidamente** aunque se le pase `timeout=X`, porque su parámetro `timeout` no
acota la ruta terminal `EOF → proc.wait()`. Es la misma clase de espera no acotada
que reaparece en `recoger()` sobre un hijo vivo (MODERATE). El handshake base, el
hard-kill, el reap y la preservación de I-3 son **correctos**, pero la máquina de
estados del harness permite un misuse que cuelga, y el timeout público es
**engañoso** (no acota la operación).

---

## 2. Handshake (A del prompt)

**Diseño correcto.** Secuencia real verificada por inspección + sondas:

1. Padre: `os.pipe()` ×2 → `ready_r/ready_w`, `control_r/control_w` (crash_harness.py:190-193).
2. `Popen(..., pass_fds=(ready_w, control_r), close_fds=True)` (líneas 206-215).
3. Hijo: `ctx.ready()` escribe `b"READY\n"` y **cierra** `ready_w`; luego **bloquea**
   en `os.read(control_fd, 1)` (scenario_runner.py `ready()`).
4. Padre: `select` sobre `ready_r`, lee `READY`, y mata mientras el hijo está
   bloqueado.

**Búsqueda de carreras concretas:**

- **READY parcial** — probado (`probe_scn3:partial` escribe `b"REA"` y muere):
  → `FalloAntesDeReady` (rc 9). Bounded. ✅
- **EOF antes de READY** — cubierto por E: el hijo muere sin escribir READY, `select`
  da EOF, `wait()` retorna (hijo muerto), `FalloAntesDeReady`. Bounded. ✅
- **Hijo muere justo antes/después de escribir READY** — el `os.write(READY)` es de 6
  bytes (atómico bajo `PIPE_BUF`); si muere **antes** de `ready()` no hay READY
  (E). Si muere **después** de `ready()` ya está bloqueado/desconectado. No hay
  ventana en la que el padre observe READY y el hijo haya *retornado* de `ready()`
  sin un byte de control del padre. ✅
- **Padre recibe READY pero el hijo ya dejó el bloqueo** — **imposible** en el
  protocolo: el hijo sólo sale de `os.read(control_fd,1)` si el padre escribe un byte;
  en los escenarios de crash el padre **nunca** lo escribe (llama `matar()`, no
  `continuar()`). ✅
- **read/write de pipes** — `os.read(ready_r, 64)` no asume framing más allá de
  contener `READY`; `os.write` de 6 bytes es atómico. ✅
- **Descriptor equivocado** — verificado empíricamente (probe_fds4): el hijo ve
  `rf=4`, `cf=5` válidos y **fd 3 cerrado**; los extremos del padre no se filtran. ✅
- **readiness residual de una ejecución anterior** — pipes frescos por `_arrancar()`;
  no hay fds ni buffers compartidos entre instancias (ver §O). ✅

**Riesgo de carrera post-crash: descartado.** El único fallo real es la **rama
terminal no acotada** (§7, F-1), que no es una carrera *hacia* el código post-crash
sino un **hang** que impide llegar al kill.

---

## 3. Hard kill real (C del prompt)

- `matar()` (líneas 305-315): `proc.kill()` si vivo + `proc.wait()`. En POSIX
  `Popen.kill()` envía **SIGKILL** (real, confirmado por `rc == -9` en todos los
  tests y sondas). ✅
- `matado_por_sigkill` (línea 108): `returncode == -signal.SIGKILL`. Correcto para
  *este* harness (el padre es el único que mata). Nuance **MINOR**: no distingue
  "matado por el padre" de "SIGKILL externo" (p. ej. OOM); irrelevante hoy, pero el
  nombre podría leerse como causalidad. No es defecto.
- **Proceso termina justo antes del kill**: `matar()` hace `poll()` primero; si ya
  terminó, no re-mata y `wait()` devuelve el rc real → `NORMAL` o `FALLO…`, no
  `MATADO`. Correcto. ✅
- **Kill sobre proceso ya terminado**: cubierto (poll). ✅
- **Falso positivo de "killed"**: descartado con el `poll()` previo.

---

## 4. Reap / zombies / cleanup (D del prompt)

| path | reap | evidencia |
|---|---|---|
| normal exit | `recoger()`→`wait()` | test A rc 0 |
| kill | `matar()`→`wait()` | test B rc -9; sonda waitpid→ChildProcessError |
| failure before READY | `esperar_ready()`→`wait()` | test E rc 7 |
| timeout | **NO reapea** en `esperar_ready` | deja el hijo vivo a propósito (decisión del caller) |
| exception en test | `__exit__`→kill+wait | probe F-2: hang interrumpido ⇒ `__exit__` reapó, sin huérfano |
| exception en harness (setup) | `_arrancar` OSError → cierra fds padre | inspección |
| `__exit__` | kill+wait+cierra fds | probe "exit sin recoger": `poll == -9` |

**No se encontró path normal que filtre un zombie.** El `timeout` de `esperar_ready`
deja el hijo **vivo** (documentado y razonable), pero **NO lo reapea**: si el caller
no lo mata, queda vivo hasta que salga el proceso Python padre — el `__exit__` lo
reapa **si** se llega a él. En F-1 **no se llega** a `__exit__` (el hang está en
`esperar_ready`), así que el hijo queda vivo hasta que muere el proceso del test:
consecuencia de F-1, no un path independiente.

---

## 5. FD inheritance (E del prompt)

Verificado empíricamente (probe_fds4, `os.fstat` autoritativo, no `readdir`):

```
PADRE ready_r=3 control_w=6 (ready_w/control_r cerrados por el padre)
HIJO: fd 3 cerrado; fd 4 OK (mode 10660 FIFO); fd 5 OK; fd 6..10 cerrados; rf=4 cf=5
```

- `pass_fds=(ready_w, control_r)` con `close_fds=True`: el hijo hereda exactamente sus
  dos extremos; los extremos del padre (`ready_r`, `control_w`) **no** aparecen. ✅
- Los fd quedan en sus números originales (4, 5) y los env vars apuntan a ellos. ✅
- No hay deadlock por mantener abierto un writer accidental: el padre conserva
  `control_w` abierto → el `os.read` del hijo bloquea (deseado); el padre cierra
  `ready_w`/`control_r` en sí mismo → el EOF de readiness es fiable. ✅
- Sin contaminación entre ejecuciones: `os.pipe()` fresco por corrida. ✅

---

## 6. Failure before readiness (F del prompt)

Verificado con probe_runner (6 casos, todos bounded):

| caso | resultado |
|---|---|
| módulo inexistente | `FalloAntesDeReady` rc=1 `ModuleNotFoundError` |
| callable inexistente | `FalloAntesDeReady` rc=1 `AttributeError` |
| objeto no callable | `FalloAntesDeReady` rc=1 `TypeError` |
| escenario lanza excepción | `FalloAntesDeReady` rc=1 `RuntimeError` |
| firma incorrecta | `FalloAntesDeReady` rc=1 `TypeError` |
| builtin desconocido | `FalloAntesDeReady` rc=1 `escenario desconocido` |

Se detecta **sin esperar el timeout completo** (el hijo muere → `select` EOF →
`wait()` retorna). El diagnóstico lleva `returncode` + `stderr` + `stdout`. ✅
Fallback de timeout correcto: hijo vivo que nunca llama READY → `TimeoutEsperaReady`
bounded (probe_partial: `hang` → `TimeoutEsperaReady` a los 3 s). ✅

---

## 7. Timeouts (G del prompt)

**Defecto central — F-1.** El `timeout` público de `esperar_ready(timeout=X)` acota
**sólo** la fase `select`, **no** la `proc.wait()` terminal (línea 289). Secuencia
exacta del hang (reproducida 2×):

1. Escenario `crash_tras_marca`; hijo vivo.
2. `1ª esperar_ready()`: `select` → `os.read` = `b"READY\n"` → `_ready_alcanzado=True`,
   `return True`. **No se cierra `_ready_r` ni se marca "READY ya consumido".**
3. Hijo bloqueado en `os.read(control_fd,1)`.
4. `2ª esperar_ready(timeout=2.0)`: `deadline_restante = 2.0`.
   - `select([ready_r], [], [], 2.0)`: el hijo ya cerró `ready_w`; no hay writer →
     **EOF inmediato** → `listos` no vacío.
   - `os.read(ready_r, 64)` → `b""` → `datos == b""` → **`break`** (línea 271).
   - `rc = self.proc.wait()` (**línea 289**) → **BLOQUEA INDEFINIDAMENTE**: el hijo
     está vivo y bloqueado, nadie lo mata, y el `2.0` ya se gastó en el `select`.
     **El timeout NO acota el `wait`.**

El `assert` de E' (`assert TimeoutEsperaReady is not None`) es una **tautología** y
no cubre esto; además, el segundo `esperar_ready` de E' es justo el camino de F-1,
pero **no cuelga** sólo porque ese escenario (`falla_antes_de_ready`) **muere**
primero (el `wait()` terminal retorna porque el hijo está muerto). El test actual,
por tanto, **no detecta** F-1: haría falta un hijo **vivo** en la segunda llamada.

---

## 8. API state machine (I del prompt)

Sondeado (probe_state), todo con guard acotado:

| operación | resultado observado | veredicto |
|---|---|---|
| `matar()` ×2 | `-9, -9` | seguro |
| `recoger()` ×2 | `MATADO, MATADO` (`-9, -9`) | seguro |
| `esperar_ready()` ×2 (hijo **muerto**) | `FalloAntesDeReady` bounded (E') | seguro pero **clasificación falsa** (F-3) |
| `esperar_ready()` ×2 (hijo **vivo**) | **HANG INDEFINIDO** | **F-1 CRITICAL** |
| `recoger()` sin `matar` (hijo vivo) | **HANG** en `crash_harness.py:324` | **F-2 MODERATE** |
| `continuar()` tras `matar()` | `BrokenPipeError` crudo | **F-4 MINOR** |
| `esperar_ready()` tras `matar()` | `FalloAntesDeReady` con `rc=-9`, `ready_alcanzado=True` | **F-3** |
| salir del `with` sin recoger | `__exit__` mata+reapa (`poll == -9`) | seguro |

No hay *globals mutables* que puedan falsear tests futuros (§O). El misuse inseguro
es el de §F-1/§F-2 (esperas no acotadas); el resto falla explícita o silenciosamente
pero sin colgar salvo F-1/F-2.

---

## 9. Scenario runner (H del prompt)

- `modulo:callable` (scenario_runner.py:184-196): `importlib.import_module` +
  `getattr` + llamada. **Sin `eval`/`exec`**, sin shell. ✅
- `argv` estructurado (`[python_exe, runner, spec, json.dumps(args)]`) — nunca
  `shell=True`. ✅ (confirmado por inspección de `Popen`, línea 206).
- `env_extra` se fusiona sobre `os.environ`; `cwd` explícito (por defecto raíz del
  repo). ✅
- Todos los modos de fallo (§6) → stderr + rc=1 → `FalloAntesDeReady` diagnóstico. ✅
- `args` no-dict → `SystemExit` con mensaje. ✅

Sin hallazgos.

---

## 10. Filesystem helpers (K del prompt)

- `leer_disco`/`existe_en_disco`/`inventario_disco`/`sha256_de` (crash_harness.py:400+)
  y `storage.py`/`asserts.py`: lectura vía `Path.read_bytes()` (buffered, consistente
  con lo que ve el SO). No hay promesa de *power loss*. ✅
- `inventario_disco`/`inventario` ordenan (`sorted`) → determinista. ✅
- `sha256_de` sobre `ruta` completa; `prefijo_sha256` sobre `[0:longitud]`: correctos. ✅
- Sin path traversal accidental (rutas construidas por `Path / nombre` desde el test).
  Semántica de symlink: usa `.is_file()`/`read_bytes()`, sigue symlinks como el SO;
  aceptable para tests sobre `tmp_path`. ✅
- `asserts.py` no tiene consumidor en W0b (sus `assert_fsync_order`/`assert_atomic_publish`
  sirven al modelo de excepción de W2a+), pero es parte del `asserts.py` previsto y no
  molesta; ver §13.

Sin hallazgos.

---

## 11. Tests A–F (L del prompt)

Verificación personal (no por nombre):

- **A** `test_a_…`: hijo real `normal` → `NORMAL`, rc 0, `ready_alcanzado=False`,
  bytes reales en disco. **No tautológico.** ✅
- **B** `test_b_…`: hijo real bloqueado en READY → `matar()` → rc `-9`, `MATADO`,
  y **`cleanup.txt` ausente** ⇒ el `finally` del hijo no corrió. **No tautológico.** ✅
- **C** `test_c_…`: bytes con `fsync` pre-READY sobreviven + `sha256` igual.
  **No tautológico.** ✅
- **D** `test_d_…`: pre presente, `post_crash.txt` **ausente**. **No tautológico.** ✅
- **E** `test_e_…`: rc real 7 + stderr real. **No tautológico.** ✅
- **F** `test_f_…`: dos procesos reales, inventarios disjuntos. **No tautológico.** ✅
- **Contraprueba E'**: el segundo `esperar_ready` sí es contenido real, pero
  `assert TimeoutEsperaReady is not None` es **tautológico** (F-5, MINOR).
- **Contraprueba F'**: dos crashes consecutivos → handshakes propios. Contenido real,
  **no tautológico**. ✅

**Ninguna fila A–F es tautológica.** Las dos contrapruebas aportan cobertura
(repetición de handshake; refuerzo de no-timeout), salvo la tautología de E'.

---

## 12. I-3 (P del prompt)

- `python scripts/check_linea_base.py` → **verde** (RC 0). ✅
- `tests/**` nuevos: **0** `subprocess`/`os.system`/`os.popen`/`os.spawn`/`os.exec`/
  `pty.spawn`/`asyncio.create_subprocess*` (rg + AST conceptual). ✅
- **Sin `# noqa`** residual: el único `noqa` en los ficheros nuevos es texto de
  docstring. El intento previo de `# noqa: S603` **no dejó residuo**. ✅
- La orquestación de procesos vive en `scripts/r1_05/` (fuera de `tests/**`). ✅

---

## 13. Adjudicación `faults.py` (Q del prompt)

**CLOSED.** W0b tal como queda entrega el **crash/process harness reusable** completo
(arranque, handshake, hard-kill, recolección, asserts físicos de bytes). El modelo de
fallo **por excepción** (`faults.py`, monkeypatch de `estado/io.py`) pertenece a las
primitivas durables de **W2a**, su primer consumidor; ninguna wave anterior a W2a lo
necesita. W2a puede añadirlo **sin cambiar el contrato básico** de W0b (el harness
exporta `arrancar_escenario`/`EscenarioCrash` y `asserts.py` ya trae los helpers de
aserción). No hay test W0b prometido sin implementar: las 6 filas A–F existen. El
fichero ausente no es capacidad aplazada, es **fichero sin función** todavía.

---

## 14. Adjudicación `crash_point` (R del prompt)

**MINOR (documentación), no MAJOR.** El código hace exactamente lo que el criterio del
prompt declara correcto: `arrancar_escenario` **transporta** `crash_point` al entorno
del hijo (`DM_R1_05_CRASH_POINT`, crash_harness.py:200-201) y **el escenario es quien
interpreta el punto**. Verificado: el único que *lee* ese env var es un escenario
futuro (grepeado: `scenario_runner.py` **no** lo lee; el harness tampoco lo usa para
decidir el kill). Por tanto **no** existe el caso MAJOR "un test cree pedir punto X y
mata en otro silenciosamente *creyendo que el harness lo selecciona*": el kill lo
dispara siempre `ctx.ready()`/`matar()`, no `crash_point`. Riesgo residual: un autor
futuro podría suponer que `crash_point` selecciona el punto sin que su escenario lo
lea; mitigación mínima = docstring de una línea aclarando "el escenario debe leer
`DM_R1_05_CRASH_POINT`; el harness no lo interpreta". No altera conducta actual
(ningún builtin lo lee).

---

## 15. Gates (U del prompt) — reejecutados, sin modificar baseline

| gate | resultado |
|---|---|
| `pytest tests/test_r1_05_harness_selfcheck.py -q` | **8 passed** |
| `python scripts/check_linea_base.py` | **verde** (RC 0) |
| `ruff check .` | **All checks passed** |
| `mypy scripts/r1_05/` | **Success: 3 source files** |
| `pytest -q` | **2059 passed** |
| `python scripts/check_perfil.py` | **verde** |
| `git diff -- src/ config/ doc/specs/ doc/plans/` | **vacío** (T: product boundary intacta) |

---

## 16. Findings (formato exige secuencia + corrección mínima)

### F-1 — CRITICAL / BLOCKER — `esperar_ready()` no acota la ruta terminal `proc.wait()`; una 2ª invocación tras READY cuelga indefinidamente

- **Archivo/líneas:** `scripts/r1_05/crash_harness.py:254-291` (rama EOF `270-271`;
  `wait()` terminal **289**); interacción con `scenario_runner.py` `ready()`.
- **Secuencia concreta:**
  1. `arrancar_escenario(storage, "crash_tras_marca", …)`; hijo vivo.
  2. `esc.esperar_ready()` → `True` (READY consumido; `_ready_alcanzado=True`; `_ready_r`
     **no** se cierra ni se marca consumido).
  3. hijo bloqueado en `os.read(control_fd,1)`.
  4. `esc.esperar_ready(timeout=2.0)` → `select` da **EOF inmediato** (`datos==b""`,
     línea 271) → `break` → `rc = self.proc.wait()` (línea 289) **sin deadline**.
- **Fallo observable:** el proceso de test **cuelga indefinidamente** pese a
  `timeout=2.0`. Reproducido 2× (una sonda abortada a mano a ~1436 s; una segunda con
  stack `crash_harness.py:289`). El hijo nunca se reapea (no se llega a `__exit__`).
- **Por qué el test actual no lo detecta:** E' hace un segundo `esperar_ready`, pero
  sobre el escenario `falla_antes_de_ready`, cuyo hijo **ya murió** ⇒ el `wait()`
  terminal retorna (no cuelga). No hay ningún test que llame `esperar_ready` dos veces
  con el hijo **vivo**.
- **Corrección mínima:**
  1. Marcar READY consumido (`_ready_alcanzado`) y hacer `esperar_ready` **idempotente**:
     si `_ready_alcanzado` → `return True` inmediato (o lanzar `EstadoHarnessInvalido`
     explícito). **Nunca** reinterpretar el 2º EOF como "falló antes de READY".
  2. Prohibir todo `wait()`/`communicate()` **sin deadline** dentro de
     `esperar_ready(timeout=X)`: usar `proc.wait(timeout=deadline_restante)` y
     `communicate(timeout=deadline_restante)`; al agotar → `TimeoutEsperaReady` +
     kill+reap del hijo (cleanup del padre) antes de propagar.
  3. Garantizar que ante el error no quede hijo vivo/zombie.
- **Regresión añadida (a implementar, NO ahora):**
  `test_esperar_ready_segunda_llamada_tras_ready_no_cuelga` — con `crash_tras_marca`,
  `esperar_ready(); assert esc.esperar_ready(timeout=2.0) is True` (o
  `pytest.raises(EstadoHarnessInvalido)`) **y** que la operación termina en tiempo
  acotado (el test colgaría con la implementación actual). Requiere aislamiento por
  timeout de test (p. ej. `faulthandler`/alarm que **lance**) para no colgar la CI.

### F-2 — MODERATE / MAJOR — `recoger()` sobre un hijo vivo sin `matar`/`continuar` cuelga sin deadline

- **Archivo/línea:** `scripts/r1_05/crash_harness.py:317-343` (`rc = proc.wait()`, **324**;
  `_leer_salidas` → `communicate(timeout=5)` 348, y `communicate()` sin timeout 351).
- **Secuencia:** `esperar_ready()` (hijo bloqueado) → `esc.recoger()` **sin** `matar()`
  → `proc.wait()` (324) bloquea para siempre.
- **Fallo observable:** hang. Reproducido con guard que interrumpe: stack fija
  `crash_harness.py:324 in recoger`. Misma clase que F-1 (`wait` sin deadline sobre
  hijo vivo).
- **Por qué el test actual no lo detecta:** todos los tests llaman `matar()` antes de
  `recoger()`; ninguno prueba el misuse.
- **Corrección mínima:** `recoger()` debe exigir estado terminal: si el hijo sigue vivo,
  o bien lanzar `EstadoHarnessInvalido` (el caller debe `matar()`/`continuar()` antes),
  o usar `wait(timeout=…)`/deadline y fallar explícitamente al agotar. Nunca un
  `wait()`/`communicate()` ilimitado.

### F-3 — MODERATE — Clasificación falsa: `esperar_ready` tras READY/matar produce `FalloAntesDeReady` contradictorio

- **Archivo/líneas:** `crash_harness.py:270-291` (conflación de EOF-por-muerte con
  EOF-por-READY-consumido).
- **Secuencia:** `esperar_ready()` → `matar()` → `esperar_ready(timeout=2.0)`.
- **Observable:** `FalloAntesDeReady(returncode=-9)` con `ready_alcanzado=True` — afirma
  "el hijo terminó **antes** de READY" cuando READY **sí** se alcanzó y el rc es un kill.
- **Por qué el test actual no lo detecta:** no hay test de doble `esperar_ready` sobre
  hijo vivo/matado que asierte el tipo de estado.
- **Corrección mínima:** unificada con F-1 (punto 1): idempotencia o
  `EstadoHarnessInvalido`; nunca `FalloAntesDeReady` cuando `_ready_alcanzado` es True.

### F-4 — MINOR — `continuar()` tras `matar()` lanza `BrokenPipeError` crudo; `continuar()` no está cubierto por tests

- **Archivo/línea:** `crash_harness.py:293-299` (`os.write`, **299**).
- **Secuencia:** `esperar_ready(); matar(); continuar()`.
- **Observable:** `BrokenPipeError` (EPIPE) sin envolver. Es un fallo explícito
  (aceptable), pero poco diagnóstico y no cubierto por ningún test.
- **Por qué no lo detecta el test:** `continuar()` no se ejercita en W0b (test A usa
  `normal`, que no llama `ready()`).
- **Corrección mínima:** envolver EPIPE en `EstadoHarnessInvalido` con mensaje, y añadir
  un test de camino feliz de `continuar()` (READY → `continuar()` → `NORMAL` rc 0 y
  bytes post escritos) — verificado funcionalmente durante el review.

### F-5 — MINOR — Aserción tautológica en E'

- **Archivo/línea:** `tests/test_r1_05_harness_selfcheck.py:194` —
  `assert TimeoutEsperaReady is not None`.
- **Observable:** no prueba nada (sólo que el símbolo importado existe).
- **Corrección mínima:** eliminar la línea o sustituirla por una aserción con contenido
  (p. ej. comprobar `type(exc_info.value) is FalloAntesDeReady` y que el tiempo
  transcurrido es muy inferior al timeout).

### F-6 — MINOR — `crash_point`: contrato de interpretación no documentado

- **Archivo/líneas:** `crash_harness.py:142,150,200-201` (transporte) — sin lectura en
  `scenario_runner.py`.
- **Observable:** un autor futuro podría creer que el harness selecciona el punto de
  crash, cuando sólo lo pone en el env para que lo lea el escenario.
- **Corrección mínima:** docstring de una línea en `arrancar_escenario`/`EscenarioCrash`
  aclarando "el escenario debe leer `DM_R1_05_CRASH_POINT`; el harness no lo
  interpreta". Sin cambio de conducta.

---

## 17. False positives (descartados con evidencia)

- **"Reader/writer de pipe no robusto"** — descartado: `os.write(6 bytes)` atómico;
  `os.read` no asume framing.
- **"Descriptor equivocado / fds del padre filtrados"** — descartado empíricamente
  (`probe_fds4`: hijo con fd 3 cerrado, sólo 4/5 válidos).
- **"Zombie en camino normal/kill/exception"** — descartado (probes + `waitpid`
  ChildProcessError; no huérfanos tras ninguna sonda).
- **"READY parcial causa falso READY"** — descartado (`b"REA"` → no READY; muerte →
  `FalloAntesDeReady`; hang → `TimeoutEsperaReady`).
- **"crash_point engañoso tipo MAJOR"** — degradado a MINOR: el harness **no** afirma
  seleccionar el punto; el escenario lo interpreta.
- **"`faults.py` ausente = incompletitud"** — descartado: ver §13.
- **"Test C afirma durabilidad ante power-loss"** — descartado: el docstring y la
  aserción hablan de supervivencia al **hard-kill** (muerte de proceso), no a corte de
  energía; correcto.
- **"Test D ausencia por condición no relacionada"** — descartado: la escritura
  post-crash está **después** de `ctx.ready()` (bloqueo) ⇒ su ausencia se debe al kill
  en ese punto.

---

## 18. Critical

**1** — F-1 (`esperar_ready` ×2 sobre hijo vivo; timeout no acota `proc.wait()`).

## 19. Moderate

**2** — F-2 (`recoger()` sin `matar` cuelga); F-3 (clasificación falsa
`FalloAntesDeReady` tras READY/matar).

## 20. Minor

**3** — F-4 (`continuar` tras `matar` → `BrokenPipeError`; `continuar()` sin test);
F-5 (tautología en E'); F-6 (`crash_point` sin docstring de interpretación).

---

## 21. Adjudicated verdict

**RECHAZADO para commit — 1 CRITICAL + 2 MODERATE.** El harness es un buen diseño
base (handshake determinista, hard-kill real, FD inheritance correcta, I-3 intacta,
A–F no tautológicos, runner diagnóstico), pero **no puede aprobarse** con un hang
indefinido reproducible cuyo timeout público es engañoso (F-1) y con dos siblings de
la misma clase (F-2/F-3). La corrección es acotada y localizada en
`crash_harness.py` (`esperar_ready`/`recoger`: deadline real + estado de READY
consumido + cleanup en error), más un test de regresión que **habría** colgado con la
implementación actual.

**NO es aprobable** según los criterios de APPROVAL del encargo (exige 0 Critical y 0
Moderate). Permanece **HARD STOP**: sin edición, sin commit, sin W1a.

---

## 22. Nota de arbitraje sobre F-1 (por qué es BLOCKER y no se puede diferir)

- **Reproducible** (2×) y **silencioso**: el test no falla, **se cuelga**; en CI sin
  timeout de job, congela la suite.
- **Deja hijo vivo** (no se llega a `__exit__`) → viola "no puede quedar child vivo en
  ningún error".
- **El timeout es contrato de la API** (el PLAN exige "safety net de hang"): F-1 lo
  invalida justo en la ruta donde más importa.
- **Es reutilizable por diseño**: W2a/W4…/W13 consumirán esta API; un misuse natural
  (volver a esperar READY para inspeccionar) cuelga. Corregirlo ahora es barato; en
  waves posteriores, caro.

---

## 23. Commands / orphan hygiene

- `ps aux | grep '[s]cripts.r1_05.scenario_runner'` tras cada sonda → **NO ORPHAN**.
- Guard de sondas posteriores: `signal.signal(SIGALRM, handler_que_lanza)` (NO
  `faulthandler`, que no desenrolla). Probes acotados y reapeados por `__exit__`.
