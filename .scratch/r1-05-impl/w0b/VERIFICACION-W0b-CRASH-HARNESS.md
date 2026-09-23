# VERIFICACIÓN W0b — TEST HARNESS DE STORAGE / FAULT / CRASH

> Evidencia de ejecución de la wave **W0b** del PLAN R1-05
> (`doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`), con la errata
> I-3 ya integrada (`.scratch/r1-05-impl/ADJUDICACION-I3-CRASH-HARNESS-W0b.md`).
>
> **Actualizado tras la CORRECCIÓN POST CODE REVIEW** (F-1/F-2/F-3 + minors F-4..F-6).
> La adjudicación de la corrección está en
> `.scratch/r1-05-impl/w0b/ADJUDICACION-CORRECCION-CODE-REVIEW-W0b.md`. El informe del
> review original (`.scratch/r1-05-impl/w0b/VERIFICACION-SOL-CODE-REVIEW-W0b.md`) se
> conserva **sin modificar** como artefacto histórico.
> **Sin commit**: HARD STOP pendiente de closure review.

---

## 1. HEAD y estado formal

- HEAD inicial: `7eb9308b6142b72e232d9bfa4bc21158c4cb4b77` (confirmado con `git rev-parse HEAD`).
- Tracked modifications al abrir: **0**.
- Untracked preexistentes: preservados (no se ejecutó `git clean`/`reset`/`add -A`).
- Rama: `main`.

## 2. Paths creados / modificados

Creados (todos nuevos, ninguno bajo `src/`):

| path | tipo |
|---|---|
| `scripts/r1_05/__init__.py` | docstring de paquete de soporte de test (Zona B, sin `# noqa`) |
| `scripts/r1_05/crash_harness.py` | orquestación **del padre** (procesos reales) |
| `scripts/r1_05/scenario_runner.py` | entrypoint **del hijo** (handshake + escenarios) |
| `tests/_r1_05_harness/__init__.py` | paquete helper (añade raíz a `sys.path`) |
| `tests/_r1_05_harness/storage.py` | helpers de storage temporal / lectura física |
| `tests/_r1_05_harness/asserts.py` | aserciones físicas (bytes, prefijo, tmp, fsync-order) |
| `tests/test_r1_05_harness_selfcheck.py` | tests A–F del propio harness |

Modificados: **ninguno** de producto (`src/`), `config/`, `doc/specs/`, `doc/plans/`.

## 3. API final del harness (`scripts/r1_05/crash_harness.py`)

```python
arrancar_escenario(storage, escenario, *, args=None, python_exe=None,
                   cwd=None, env_extra=None, crash_point=None) -> EscenarioCrash
matar(escenario, *, timeout=10.0) -> int
recoger(escenario, *, timeout=30.0) -> ResultadoEscenario
leer_disco(storage, nombre) -> bytes
existe_en_disco(storage, nombre) -> bool
inventario_disco(storage) -> list[str]
sha256_de(ruta) -> str
```

`EscenarioCrash` es *context manager* y expone:

- `esperar_ready(*, timeout=30.0) -> bool` — handshake READY **idempotente**: si
  READY ya se observó, devuelve `True` inmediatamente.
- `continuar() -> None` — deja salir al hijo de `ready()`. Lanza
  `EstadoEscenarioInvalido` si el hijo ya terminó/mató.
- `matar(*, timeout=10.0) -> int` — hard-kill (`SIGKILL`) + reap acotado;
  idempotente.
- `recoger(*, timeout=30.0) -> ResultadoEscenario` — recogida **acotada**; si el hijo
  sigue vivo al agotar el deadline, lo mata+reapea y lanza `TimeoutRecogida`.
- `.pid`, `.proc`.

Vocabulario de desenlaces (`EstadoEscenario`): `NORMAL`, `MATADO`,
`FALLO_ANTES_DE_READY`, `TIMEOUT`. Los tres primeros los produce `recoger`; `TIMEOUT`
se diagnostica en `esperar_ready` como `TimeoutEsperaReady` (el hijo sigue vivo ⇒
hay que decidir matarlo, no recogerlo).

Excepciones del harness (`ErrorHarness`): `FalloAntesDeReady` (EOF sin READY y el
hijo **terminó**), `ErrorProtocoloReady` (EOF sin READY y el hijo **sigue vivo**),
`TimeoutEsperaReady` (deadline sin READY ni EOF), `TimeoutRecogida` (recolección
acotada agotada), `EstadoEscenarioInvalido` (operación inválida en el estado actual).

`ResultadoEscenario`: `estado`, `returncode`, `stdout`, `stderr`,
`ready_alcanzado`, propiedad `matado_por_sigkill`.

### Máquina de estados de READY (normativa tras la corrección)

- **R-A** READY observado (`_ready_alcanzado = True`): hecho histórico **monotónico**.
  `esperar_ready` devuelve `True` sin releer el descriptor, sin EOF, sin `wait`,
  aunque después el hijo siga bloqueado, haya continuado o haya sido matado.
- **R-B** READY nunca observado + hijo terminó: `FalloAntesDeReady` (rc + stderr).
- **R-C** READY nunca observado + hijo vivo pero canal READY cerrado: `ErrorProtocoloReady`
  (mata + reapea + cierra, acotado).

Sin `wait`/`communicate` ilimitados en ningún camino (ver §9).

### Reusabilidad para waves posteriores

`escenario` es un nombre **builtin** (`"normal"`, `"crash_tras_marca"`,
`"crash_sin_post"`, `"falla_antes_de_ready"`, `"protocolo_defectuoso"`,
`"continuar_tras_ready"`) **o** `"modulo:callable"`. Las waves
W2a/W4/W5/W6/W7/W9/W10/W11/W13 aportan sus propios escenarios como
`tests.mi_modulo:mi_escenario` sin tocar el runner ni el harness. Ésta es la
abstracción mínima que evita reescribir el harness en cada wave.

`crash_point` **no** selecciona puntos dentro del harness: se **propaga** al entorno
del hijo (`DM_R1_05_CRASH_POINT`) y es el **escenario** quien lo lee e interpreta.

## 4. Mecanismo de handshake (determinista, sin `sleep`)

1. El padre crea dos *pipes* POSIX: **readiness** (hijo→padre) y **control**
   (padre→hijo), y los pasa heredados por entorno
   (`DM_R1_05_READY_FD`, `DM_R1_05_CONTROL_FD`, `DM_R1_05_STORAGE`).
2. El hijo ejecuta el escenario. Al llegar al crash point llama a `ctx.ready()`:
   escribe `READY\n` (6 bytes, escritura atómica bajo `PIPE_BUF`), **cierra** el fd de
   readiness y **se bloquea** en `os.read(control_fd, 1)`.
3. El padre recibe `READY` con `select.select` sobre el fd de readiness y **mata
   mientras el hijo está bloqueado**.

Consecuencia: el código *posterior* al crash point exige que `ready()` retorne, y
`ready()` sólo retorna si el padre escribe un byte de control — cosa que en los
escenarios de crash **no ocurre**. Por tanto «después del crash point» es
**inalcanzable**, no una carrera temporal. El `timeout` de `esperar_ready` es
**red de seguridad de hang**, no el mecanismo de sincronización.

## 5. Mecanismo de hard-kill

- `EscenarioCrash.matar()` llama a `subprocess.Popen.kill()` (que en POSIX envía
  **SIGKILL**, incondicional e inbloqueable) y luego recolecta/reapea con el helper
  **acotado** `_finalizar_acotado()` (`communicate(timeout=…)`).
- El exit code observable es `-9` (`-signal.SIGKILL`): el resultado expone
  `matado_por_sigkill is True`.
- **No** hay cleanup cooperativo: un `finally`/`atexit` del hijo no puede correr
  tras SIGKILL. La prueba B aserta que el `finally` del escenario **no** dejó su
  fichero de rastro.
- `matar()` es **idempotente**: si el hijo ya terminó, no envía señal y devuelve el
  código existente.
- `EscenarioCrash.__exit__` (cleanup **del padre**) usa el mismo helper acotado:
  mata+reapea si el hijo sigue vivo, recolecta si ya terminó, y cierra los
  descriptores restantes. Si hay una excepción original en vuelo, el cleanup no la
  oculta.

## 5-bis. Recolección acotada (helper único)

Tras la corrección post review, **toda** terminación/recolección pasa por un único
helper (`_finalizar_acotado`), que:

- envía SIGKILL si el hijo sigue vivo;
- drena con `communicate(timeout=…)` (un solo `communicate`: evita el bloqueo por
  pipes llenos y no separa `wait()` de la lectura);
- es idempotente (salidas cacheadas; `poll()` no bloquea);
- devuelve `(returncode, stdout, stderr)`.

Ningún camino del harness ejecuta `wait`/`communicate` sin límite: el único
`proc.wait(` del módulo es `wait(timeout=gracia)` en la rama EOF de `esperar_ready`
(`gracia` acotada por el deadline restante y por `TIMEOUT_GRACE_EOF`), y el único
`communicate(` es `communicate(timeout=…)`.

## 6. Cómo se preserva I-3

- Los tests de `tests/**` **importan** `scripts.r1_05.crash_harness`; **no**
  contienen `import subprocess`, `subprocess.*`, `os.system/popen/spawn/exec`,
  `pty.spawn` ni `asyncio.create_subprocess*` (verificado por `rg` en el §9).
- La orquestación de procesos vive en `scripts/r1_05/` (**fuera** de `tests/**`),
  Zona B. **Sin `# noqa`** en ningún fichero nuevo (el inventario congelado no se
  amplía; un intento previo de `# noqa: S603` fue retirado y `check_linea_base`
  pasó de rojo a verde — ver §9).
- Gate autoritativo: `python scripts/check_linea_base.py` → **verde sin re-anclar**.
- `scripts/_regreso/supresion.py`, `scripts/check_linea_base.py` y las allowlists
  **no** se tocaron.

## 7. Tests A–F y regresiones R1–R6

`tests/test_r1_05_harness_selfcheck.py` (**15 tests**: 8 A–F originales + 7
regresiones de la corrección post review).

### A–F (originales, sin debilitar)

| id | test | qué demuestra |
|---|---|---|
| A | `test_a_child_normal_completa_y_el_padre_observa` | child normal ⇒ `NORMAL`, rc 0, sin READY, bytes del resultado en disco |
| B | `test_b_hard_kill_y_cleanup_no_ejecutado` | READY ⇒ kill ⇒ rc `-9`, `MATADO`, `cleanup.txt` **ausente** (finally no corrió) |
| C | `test_c_bytes_pre_crash_sobreviven_exactos` | bytes con `fsync` pre-kill sobreviven exactos + `sha256` idéntico |
| D | `test_d_bytes_post_crash_no_aparecen` | pre-crash presente, `post_crash.txt` **ausente**; determinista (hijo bloqueado, sin sleep) |
| E | `test_e_fallo_antes_de_ready_es_diagnostico_inmediato` | fallo antes de READY ⇒ `FalloAntesDeReady` con rc real (`7`) y stderr |
| E' | `test_e_fallo_antes_de_ready_distingue_de_timeout` | no se agota el safety net ciegamente; error real con rc, no `TimeoutEsperaReady` |
| F | `test_f_dos_ejecuciones_no_comparten_estado` | dos storages tmp distintos ⇒ inventarios disjuntos |
| F' | `test_f_dos_ejecuciones_con_el_mismo_escenario_no_reusan_handshake` | dos crash consecutivos con handshakes propios |

### R1–R6 (regresiones de la corrección post review)

| id | test | cubre |
|---|---|---|
| R1 | `test_r1_ready_dos_veces_no_cuelga_y_devuelve_true` | F-1: 2ª `esperar_ready` ⇒ `True` inmediato, sin EOF ni wait |
| R2 | `test_r2_recoger_hijo_vivo_es_acotado_y_reapea` | F-2: `recoger` sobre hijo vivo ⇒ `TimeoutRecogida` + reap |
| R3 | `test_r3_ready_kill_esperar_ready_devuelve_true` | F-3: READY→kill→`esperar_ready` ⇒ `True` (no `FalloAntesDeReady`) |
| R4 | `test_r4_eof_sin_ready_child_muerto_es_fallo_antes_de_ready` | R-A: EOF sin READY + hijo muerto ⇒ `FalloAntesDeReady` |
| R5 | `test_r5_eof_sin_ready_child_vivo_es_error_de_protocolo` | R-C: EOF sin READY + hijo vivo ⇒ `ErrorProtocoloReady` + kill/reap |
| R6 | `test_r6_continuar_tras_kill_lanza_estado_invalido` | F-4: `continuar` tras kill ⇒ `EstadoEscenarioInvalido` |
| R6b | `test_r6b_continuar_tras_ready_completa_normalmente` | camino `continuar()`: READY→continuar⇒`NORMAL` + bytes post |

Todas usan un **watchdog POSIX acotado** (`signal.signal(SIGALRM, handler)` que
**lanza**, restaurado en `finally`; nunca `faulthandler`, nunca `sleep`, nunca
`subprocess`), de modo que una reaparición del hang falla de forma diagnóstica en
vez de colgar la suite.

### I-3 explícito en el selfcheck

El selfcheck se apoya en el gate autoritativo `scripts/check_linea_base.py` (no se
duplica la lógica de I-3). El §9 deja la comprobación mecánica (`rg` sin ocurrencias
reales de *process spawning* en los tests nuevos).

## 8. Resultados de gates (empíricos)

| gate | comando | resultado |
|---|---|---|
| focal W0b | `pytest tests/test_r1_05_harness_selfcheck.py tests/test_r1_05_baseline.py -q` | **31 passed** |
| selfcheck | `pytest tests/test_r1_05_harness_selfcheck.py -q` | **15 passed** |
| I-3 | `python scripts/check_linea_base.py` | **verde** (`contrato de regresión válido`, RC 0) |
| lint | `ruff check .` | **All checks passed** |
| tipos producto | `mypy src/dm_agent` | **Success: 65 source files** |
| tipos harness | `mypy scripts/r1_05/` (extra, no gate) | **Success: 3 source files** |
| perfil | `python scripts/check_perfil.py` | **verde** (`configuración válida`) |
| suite | `pytest -q` | **2066 passed** (84.57 s) |
| formato | `ruff format --check .` | **32 ficheros** preexistentes (NO gate; el conteo **no** creció) |

Desglose del conteo de suite: baseline 2051 + 15 tests W0b (8 A–F + 7 regresiones) =
**2066**.

## 9. Autoreview técnico

1. **Process-spawning en tests nuevos** —
   `rg 'import subprocess|subprocess\.|os\.system|os\.popen|os\.spawn|os\.exec|pty\.spawn|create_subprocess'`
   sobre `tests/test_r1_05_harness_selfcheck.py` y `tests/_r1_05_harness/*.py`:
   **0 ocurrencias reales** (sólo menciones en docstrings, sin nodos AST).
2. **Revisión manual de `crash_harness.py`** — hecha; se retiró la propiedad
   decorativa `ResultadoEscenario.archivos` y se documentó `EstadoEscenario.TIMEOUT`.
3. **B/D sin sleeps** — `rg 'time\.sleep|sleep\('` en tests y harness: **0**. La
   exclusión post-crash es estructural (hijo bloqueado en `os.read`).
4. **E detecta exit antes de READY** — `esperar_ready` espera la terminación con
   gracia **acotada** tras EOF y levanta `FalloAntesDeReady` con rc/stderr, sin
   agotar el timeout ni depender de `poll()` (que sufría carrera EOF-vs-reap).
   Cubierto por E, E', R4.
5. **Reap de hijos** — `matar()`/`__exit__`/`recoger()` pasan por
   `_finalizar_acotado()` (kill+`communicate(timeout=…)`+reap). Sonda manual: tras el
   ciclo, `os.waitpid(pid, WNOHANG)` lanza `ChildProcessError` (ya reapeado, **sin
   zombie**); tras cada sonda del review, `ps` no mostró ningún `scenario_runner`
   huérfano.
6. **tmp_path real** — los 15 tests usan `tmp_path`; ningún test toca `./storage`.
7. **Sin imports de producto R1-05 inexistente** — `rg` de `from dm_agent|import
   dm_agent|TurnoPendiente|EfectoPersistido|validar_U`: **0**. `scripts/r1_05/` no
   importa `dm_agent`.

### I-3 durante el desarrollo

El primer borrador añadió `# noqa: S603` en `scripts/r1_05/crash_harness.py`;
`check_linea_base.py` lo detectó como **Zona B fuera del inventario congelado**
(anti-ampliación §8) y falló. Se retiró la directiva (la regla `S` de ruff ni
siquiera está en `select`): el gate volvió a verde **sin** tocar I-3 ni las
allowlists. Este hallazgo refuerza la errata: la solución es **ubicación**, no
permiso.

## 10. No product diff

- `git diff -- src/ config/` → **vacío**.
- `git diff -- doc/specs/ doc/plans/` → **vacío**.

## 11. Desviaciones del PLAN

- **`tests/_r1_05_harness/faults.py` diferido.** El PLAN W0b lo lista como
  «monkeypatch helpers que fallan en una primitiva de `estado/io.py`». Esos helpers
  sirven al modelo de fallo **por excepción**, consumido por W2a+ (primitivas
  durables `crear_pending_durable_exclusivo`/`actualizar_pending_atomico_durable`…),
  que **aún no existen**. Crearlo ahora sin consumidor sería un fichero decorativo
  (AGENTS §15). Se difiere a W2a, su primer consumidor real. `storage.py` y
  `asserts.py` **sí** tienen consumidor hoy (los tests A–F) y se implementaron.
- **`crash_point` como parámetro.** `arrancar_escenario` lo acepta y lo propaga por
  entorno (`DM_R1_05_CRASH_POINT`). **Tras la corrección post review (F-6), el
  docstring aclara explícitamente que el harness NO selecciona el punto**: el
  **escenario** lo lee e interpreta; el kill lo dispara siempre el test sobre el
  bloqueo que el escenario haya señalizado. En W0b el crash point se modela por el
  propio escenario (el punto donde llama a `ctx.ready()`), que es más determinista
  que un nombre externo. No es semántica R1-05.
- **Escenarios builtin añadidos** (`"protocolo_defectuoso"`, `"continuar_tras_ready"`)
  y el helper `ContextoHijo.cerrar_ready_sin_protocolo()`: necesarios para las
  regresiones R5 y R6b de la corrección. No cambian la API pública; son
  test-support.
- Sin más desviaciones. Nombres de path exactos del PLAN respetados
  (`scripts/r1_05/__init__.py`, `scripts/r1_05/crash_harness.py`,
  `tests/_r1_05_harness/*`, `tests/test_r1_05_harness_selfcheck.py`).

## 12. Critical / Moderate conocidos

- **Critical: 0.** (F-1 era Critical en el review; **CLOSED** tras la corrección.)
- **Moderate: 0.** (F-2/F-3 eran Moderate; **CLOSED**. F-4..F-6 eran Minor; **CLOSED**.)
- Nota de portabilidad: el harness es POSIX-first (`os.pipe`, `SIGKILL`, `select`),
  que es la plataforma real del proyecto. No se inventó soporte Windows. Queda
  registrado como riesgo residual menor si el proyecto se portara (fuera de alcance
  de R1-05).

## 12-bis. Corrección post code review (F-1..F-6)

El review adversarial (`.scratch/r1-05-impl/w0b/VERIFICACION-SOL-CODE-REVIEW-W0b.md`)
abrió 1 Critical + 2 Moderate + 3 Minor, todos en el harness. Se corrigieron en la
máquina de estados (no parcheando síntomas); la adjudicación detallada está en
`.scratch/r1-05-impl/w0b/ADJUDICACION-CORRECCION-CODE-REVIEW-W0b.md`. Resumen:

- **F-1 CLOSED** — `esperar_ready` **idempotente** (READY es hecho histórico
  monotónico) + **deadline monotónico único** (`time.monotonic()`), sin ningún
  `wait`/`communicate` ilimitado.
- **F-2 CLOSED** — `recoger(timeout=…)` acotado; sobre hijo vivo mata+reapea y lanza
  `TimeoutRecogida`.
- **F-3 CLOSED** — EOF sin READY se desambigua por **terminación real** (gracia
  acotada) vs **hijo vivo** (`ErrorProtocoloReady`); nunca un `FalloAntesDeReady`
  contradictorio cuando READY ya se alcanzó.
- **F-4 CLOSED** — `continuar()` tras kill ⇒ `EstadoEscenarioInvalido`; camino
  `continuar()` con test propio (R6b).
- **F-5 CLOSED** — eliminada la tautología `assert TimeoutEsperaReady is not None`;
  sustituida por aserción real (`not isinstance(...)`, rc == 3).
- **F-6 CLOSED** — docstring de `crash_point` aclara que el harness NO selecciona el
  punto; lo interpreta el escenario.

Regresiones R1–R6 (+R6b) añadidas; todas habrían fallado con el harness anterior
(R1/R2 por hang; R3–R6 por comportamiento). Autoreview: `rg '\.wait\('` deja **un**
`wait(timeout=gracia)` acotado; `rg 'communicate\('` deja **un** `communicate(timeout=…)`
acotado.

## 13. Estado git (cierre de sesión, sin commit)

- Nuevos untracked: los 7 paths del §2 + este documento + la adjudicación + el
  informe Sol original.
- Modificados tracked: **0**.
- `git status --short` no muestra ningún fichero modificado de producto.
