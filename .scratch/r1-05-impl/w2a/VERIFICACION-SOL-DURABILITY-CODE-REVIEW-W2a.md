# VERIFICACIÓN SOL — DURABILITY CODE REVIEW W2a (R1-05)

> Review adversarial de la wave **W2a** (primitivas físicas durables de filesystem).
> Contexto fresco. **NO** se editó código, **NO** se hizo commit, **NO** se avanzó a W2b.
> Autoridad normativa única: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK14, K1.8, N11).
> PLAN: `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (W2a).
> SPEC v9: histórica/no normativa (ignorada como autoridad).

HEAD revisado: `7aed01e31193e185c01269180095466c1c950416`.
`git status --short` (tracked): ` M src/dm_agent/estado/io.py` (+ untracked nuevos).

---

## 1. Raw verdict

**APROBADO.** Orden de syscalls exacto contra NK14 (verificado por sondas
independientes y espías); el éxito sólo ocurre tras el `fsync` de directorio; no hay
destino parcial; la creación exclusiva es realmente exclusiva y no sobrescribe; los
fallos post-publicación **no** provocan rollback ni borrado del destino; la
eliminación durable propaga el fallo de `fsync` de directorio; los short writes se
reensamblan; no hay leaks de fd/temp; los 12 crash points son reales y están en la
frontera correcta; la fault injection es determinista y restaura; W0b intacto; W1
intacto; 0 writer activado; W2b/W3 intactos.

**0 Critical, 0 Moderate. 3 Minor** (ninguno load-bearing; ver §23).

---

## 2. Primitive map (A)

| primitiva | cláusula kernel/PLAN | syscalls reales (probe) | orden verificado | punto de publicación | durable acknowledgement |
|---|---|---|---|---|---|
| `fsync_dir` | NK14 | `open(dir,O_RDONLY)` → `fsync(fd_dir)` → `close(fd_dir)` | ✓ | n/a | n/a (es el ack) |
| `crear_pending_durable_exclusivo` | NK14 | `open(tmp,O_EXCL)` → `write` → `fsync(file)` → `close` → `link(tmp,ruta)` → `unlink(tmp)` → `open(dir)` → `fsync(dir)` → `close` | ✓ | `os.link` | `fsync(dir)` |
| `actualizar_pending_atomico_durable` | NK14 | `open(tmp,O_EXCL)` → `write` → `fsync(file)` → `close` → `replace(tmp,ruta)` → `open(dir)` → `fsync(dir)` → `close` | ✓ | `os.replace` | `fsync(dir)` |
| `eliminar_pending_durable` | NK14 | `unlink(ruta)` (ENOENT absorbido) → `open(dir)` → `fsync(dir)` → `close` | ✓ | `unlink` | `fsync(dir)` |
| `_escribir_bytes_durables` | NK14 (`write; flush; fsync`) | `os.write` en bucle → `os.fsync(fd)` | ✓ | n/a | n/a |

**No hay primitiva extra ni requisito omitido.** `longitud_fisica` (W1a, K1.8)
intacta. Las primitivas R0-03 (`_escribir_json_atomico`, `_crear_exclusivo`,
`_append_linea_duradera`, `_reescribir_contenido`) están **byte a byte** intactas
(el único cambio tracked en `io.py` es el docstring de módulo: `git diff` muestra
una sola línea eliminada).

Sonda de orden independiente (instrumentación de `os.*`):

```
actualizar(nuevo):      open write fsync close replace open fsync close
actualizar(reemplazo):  open write fsync close replace open fsync close
crear:                  open write fsync close link unlink open fsync close
eliminar(existente):    unlink open fsync close
eliminar(ausente):      unlink open fsync close
```

Y el `fsync` #1 opera sobre un fd de **fichero** y el #2 sobre un fd de **directorio**
(comprobado con `os.fstat` + `stat.S_ISDIR`): `file fsync` precede a `dir fsync`.

---

## 3. Atomic vs durable (B)

Para cada primitiva, la secuencia lógica es:

1. bytes generados (`os.write`);
2. **file fsync** completado (`os.fsync(fd_file)`);
3. namespace cambiado (`os.link` / `os.replace` / `os.unlink`);
4. **dir fsync** completado (`fsync_dir`);
5. retorno.

El retorno de la primitiva ocurre **después** del `fsync_dir` en todos los caminos
de éxito. No existe ningún path que devuelva éxito tras `replace`/`link`/`unlink`
sin haber ejecutado `fsync_dir`: en `crear`/`actualizar` el `fsync_dir(directorio)`
es la última sentencia del `try`; si lanza, la excepción propaga (no hay `return`
anticipado). Verificado por sonda: inyectando fallo en `fsync` #2, la función
**lanza** (`E: raised`) y el destino queda nuevo — **no** declara éxito.

---

## 4. Replace — happy path y fallos (C, D, E)

**Orden exacto (C).** `write < file fsync < replace < dir fsync`, asertado por
índice en el registro del espía (`test_actualizar_orden_…`), no por «se llamó a
fsync». La aserción no es tautológica: eliminar cualquier `fsync` haría fallar
`count("fsync") == 2`.

**Fallos pre-publish (D).** Inyectados `write`, `fsync #1`, `replace`: el destino
antiguo permanece **intacto** y el `.tmp` se limpia. Sonda confirmada. La excepción
primaria se preserva aunque el cleanup falle (test
`test_actualizar_cleanup_no_oculta_la_excepcion_original`: `FalloInyectado` en
`write` + `OSError` en el `unlink` de limpieza ⇒ emerge el fallo de `write`).

**Fallo post-publish (E) — FOCO CRÍTICO.** Reproducción: `os.replace` completa,
`fsync(dir)` falla.

```
E: raised: [Errno 5] fsync de directorio ... falló: EIO inyectado (NK14)
E: destino: b'NUEVO'  inv: ['u.json']
```

La función **lanza**, el destino es el **nuevo completo**, **no** hay rollback, **no**
se borra el destino, **no** hay `.tmp` residual. Estado físicamente adjudicable por
W3/W4. **No es BLOCKER**: no hay rollback ni confusión «no aplicado».

---

## 5. Create exclusivo / hard link (G, H, J)

**Orden (G).** `write < file fsync < link < unlink(tmp) < dir fsync` — verificado.

**Exclusividad real (J).** Con destino preexistente: `FileExistsError` (de `os.link`,
no de un `exists()`+write, ⇒ **sin TOCTOU**); destino **byte-for-byte intacto**;
**sin `.tmp` residual**. Repetido 5× en sonda ⇒ estable. No se convierte EEXIST en
success.

**Link OK + `unlink(tmp)` FALLA (H) — FOCO CRÍTICO.**

```
H: raised: [Errno 5] EIO inyectado
H: destino: b'NUEVO'  inv: ['.u.json.<uuid>.tmp', 'u.json']
```

La primitiva **lanza**, **no** borra el destino publicado, **no** afirma «no
aplicado», deja el destino completo y el `.tmp` residual (mismo inodo) adjudicable.
**No** ejecuta `fsync_dir` tras fallar el `unlink` — correcto: la secuencia NK14 se
aborta y no se alcanza el durable acknowledgement; el llamador no recibe éxito.

---

## 6. Unlink durable (K, L)

`test_eliminar_happy_path_…`: registro `unlink open fsync close`, destino ausente.
- ausente + missing_ok ⇒ `unlink` invoca y absorbe ENOENT, **hace igualmente**
  `fsync(dir)` (`missing_ok` semántico de `os.unlink(missing_ok=True)`).
- `unlink` falla (EACCES) ⇒ propaga `PermissionError`, destino intacto.
- `unlink` OK + `fsync(dir)` falla ⇒ propaga (no success), destino ausente.
- parent inexistente ⇒ `FileNotFoundError` propaga (fail-closed).
Ningún rollback recrea el fichero (no lo manda el kernel). Comparado con NK14:
`os.unlink(ruta) ; fsync_dir(dir)` — el `missing_ok` es explícito en el PLAN
(`unlink(missing_ok) + fsync_dir`).

---

## 7. fsync_dir (M)

`os.open(dir, O_RDONLY)` → `os.fsync(fd)` → `os.close(fd)` en `finally`. El
`close` corre aunque `fsync` falle (sonda: `fd leak en fsync_dir: []`). Fallo ⇒
`OSError` con `errno` y ruta (no degradación silenciosa). Probado empíricamente en
macOS sobre `tmp_path` (no toca storage personal). Sin `F_FULLFSYNC` (kernel no lo
exige). Sin pretensión Windows.

---

## 8. Write loop / short writes (N)

`_escribir_bytes_durables` usa `os.write` en bucle sobre `memoryview`, avanzando por
el nº real de bytes. Sonda de **short writes forzados** (1 byte/llamada): 10 llamadas
para 10 bytes, contenido y round-trip por primitiva correctos.

**Finding real (Minor/Moderate-boundary, ver §23-MINOR-1):** si `os.write`
devolviera `0` con bytes pendientes, el bucle es **infinito** (sonda con watchdog:
`HANG CONFIRMADO`). Adjudicado: **no alcanzable en producción** para ficheros
regulares (POSIX garantiza retorno >0 o error para `nbyte>0`; `os.write` de Python
reintenta `EINTR` vía PEP 475), por lo que **no es Moderate** por el criterio del
encargo («probablemente Moderate si reproducible mediante fault injection» — es
reproducible por inyección pero no por una condición POSIX alcanzable). Se registra
como Minor de robustez defensiva.

Buffer vacío (`b""`): el bucle no itera; `os.fsync` sí corre. Verificado en §12.

---

## 9. FD / temp hygiene (O)

Sonda de fd-leak en **cada** error path (fallo en `write`/`fsync`/`replace`/`link`/
`unlink`, en `crear` y `actualizar`): `fd leak = []` en los 10 casos. `fsync_dir` no
filtra fd al fallar. `test_crear_y_actualizar_no_dejan_fd_abiertos` compara `/dev/fd`
antes/después (estable en 3 ejecuciones). El temp no se hereda: se cierra antes de
`link`/`replace`; ningún `os.open` deja fd sin cerrar en éxito ni error.

---

## 10. Preservación de excepción (P)

- Cleanup con `contextlib.suppress(OSError)`: la falla de cleanup **no** oculta la
  primaria (test + sonda).
- Fallo **no-OSError** (`UnicodeEncodeError` por surrogate en `texto.encode`): el
  `except BaseException` cierra el fd y limpia el `.tmp`, y propaga la
  `UnicodeEncodeError` original. Sonda: `inv: []  fds: []` en `crear` y `actualizar`.
- Nunca se borra un destino ya publicado (el flag `publicado` sólo se activa **tras**
  `os.link`/`os.replace` retornar; el cleanup sólo corre si `not publicado`).

---

## 11. Fault injection (R)

- `espia_orden`/`EspiaOperaciones`: `mock.patch.object(...).start()/stop()` en
  `__enter__`/`__exit__`; delega siempre en la función real ⇒ **no muta semántica**.
- `fallar_en`: contador 1-based, `excepcion` configurable (`FalloInyectado` o
  `OSError`), `mock.patch.object` restaurado por context manager.
- Sonda de contaminación: dos fault points distintos seguidos y una llamada limpia
  posterior ⇒ la llamada limpia funciona, `os.open` vuelve a ser el builtin `posix`,
  y el espía registra el orden real. **Sin globals residuales entre tests.**
- No tautológico: los tests de fallo comprueban estado físico (destino/temp/bytes),
  no sólo «se lanzó».

---

## 12. Crash scenarios (S) y los 12 crash points (T, I, U, V, W)

El escenario `scripts/r1_05/escenarios_durables.py` importa las primitivas
**productivas** (`dm_agent.estado.io`) dentro de cada `crash_*`; **no** reimplementa
lógica. Instala el interceptor justo antes de invocar la primitiva y llama a
`ctx.ready()` en el punto (bloqueo en pipe; sin `sleep`; sin cleanup cooperativo tras
READY). El punto se lee de `DM_R1_05_CRASH_POINT`, propagado por el harness W0b.

Inventario físico de los 12 puntos (procesos reales, SIGKILL):

| punto | boundary | target | temp |
|---|---|---|---|
| A0 | antes de `fsync(file)` (write hecho) | `viejo` | 1 (contenido `NUEVO`) |
| A1 | tras `fsync(file)`, antes de `replace` | `viejo` | 1 |
| A2 | tras `replace`, antes de `fsync(dir)` | `nuevo` | 0 |
| A3 | tras `fsync(dir)` | `nuevo` | 0 |
| C0 | antes de `fsync(file)` | ausente | 1 |
| C1 | tras `fsync(file)`, antes de `link` | ausente | 1 (contenido `NUEVO`) |
| C2 | tras `link`, antes de `unlink(tmp)` | `nuevo` | 1 (mismo inodo, `st_nlink==2`) |
| C3 | tras `unlink(tmp)`, antes de `fsync(dir)` | `nuevo` | 0 |
| C4 | tras `fsync(dir)` | `nuevo` | 0 |
| U0 | antes de `unlink` | `viejo` | — |
| U1 | tras `unlink`, antes de `fsync(dir)` | ausente | — |
| U2 | tras `fsync(dir)` | ausente | — |

No hay etiquetas mal posicionadas: A0/C1 muestran el `.tmp` con los bytes ya
escritos pero sin publicar; C2 muestra el hard link real (`st_nlink==2`); U0/U1
distinguen presente/ausente. **U1 vs U2** y **A2 vs A3** comparten estado visible
(correcto y documentado: SIGKILL no descarta la caché del kernel; la diferencia es de
*acknowledgement*, no observable). No se afirma «power-loss safe» en ningún punto.

---

## 13. Binary / empty payload (X)

- `b""`: publica un fichero de 0 bytes, sin `.tmp` residual (actualizar y crear).
- NUL embebido (`"a\x00b"`): round-trip exacto por UTF-8.
- 5 MB: tamaño y sha256 correctos.
La API es `str` (contrato del kernel: `texto`), codificada a UTF-8/bytes en la capa
inferior; no es accidentalmente text-only a nivel de fichero.

---

## 14. Mode / permissions (Y)

Temp creado con `os.open(..., O_WRONLY|O_CREAT|O_EXCL, 0o644)`. El kernel/PLAN **no**
fijan permisos; se alinea con `_crear_exclusivo` de R0-03 (0o644). Ninguna primitiva
**promete** preservar mode/owner. No hay finding por preferencia. `os.replace`
hereda el modo del temp (no del destino previo): no especificado por el kernel.

---

## 15. Migrator boundary (Z)

`scripts/migraciones/001_estado_partida_v1_a_v2.py`: `git status` limpio, `git diff`
vacío. **No modificado.** W2a no exigía integrarlo. No se marca su escritura atómica
propia como finding (duplicación no es defecto).

---

## 16. W0/W1 regression (AA, AB)

- `scripts/r1_05/crash_harness.py` y `scenario_runner.py`: `git status` limpio.
  `tests/test_r1_05_harness_selfcheck.py` → **15 passed**. I-1 no tocado.
- W1: `test_estado_partida_v2.py`, `test_turno_pendiente_schema.py`,
  `test_efecto_persistido.py`, `test_unidad_schemas_fronteras.py`,
  `test_operacion_suboperacion.py`, `test_tool_batch_schema.py`, junto a R0-03
  (`test_transicion_estado.py`, `test_longitud_fisica.py`) → **150 passed**.
  Schemas W1a/W1b sin cambios semánticos.

---

## 17. W2b/W3 boundary (AC)

`rg` de `validar_U|atribuir_tail|clasificacion_storage|APPLIED|NOT_APPLIED|
UNDECIDABLE|ConfirmedEventAnchor|inventario_productivo|verificar_testigo` sobre los
paths W2a → **0 hits**. Ninguna clasificación ni adjudicación física.

---

## 18. Writer activation (AD)

`rg` de `crear_pending_durable_exclusivo|actualizar_pending_atomico_durable|
eliminar_pending_durable|fsync_dir` en `src/dm_agent` **fuera de `io.py`** → **0
hits**. Los únicos consumidores son los tests y el escenario de crash. **0 writers
R1-05 activados.**

---

## 19. Empirical probes (AE)

Ejecutadas fuera del test suite (no editan código): instrumentación de orden de
`os.*`; `os.fstat`/`S_ISDIR` para distinguir file/dir fsync; inyección de `EIO` en
`replace`/`link`/`unlink`/`fsync` para los paths críticos; fd-leak por `/dev/fd`;
short writes forzados; `os.write`→0 con watchdog; payloads vacío/NUL/5MB; target
preexistente ×5; rutas relativas y subdirs; los 12 crash points con el harness real.
Todas las observaciones coinciden con NK14.

---

## 20. Gates (AF)

| gate | resultado |
|---|---|
| `pytest tests/test_io_durable.py tests/test_io_durable_crash.py -q` | **41 passed** (estable ×3) |
| `pytest tests/test_r1_05_harness_selfcheck.py -q` | **15 passed** |
| W1 + R0-03 regressions | **150 passed** |
| `ruff check .` | **All checks passed** |
| `mypy src/dm_agent` | **Success: 66 source files** |
| `python scripts/check_linea_base.py` | **✓ válido** |
| `python scripts/check_perfil.py` | **✓ válido** |
| `pytest -q` | **2216 passed** |
| `ruff format --check .` | **32 files** (= baseline, sin crecimiento) |

---

## 21. Findings

### CRITICAL / BLOCKER
Ninguno.

### MODERATE / MAJOR
Ninguno.

### MINOR

**MINOR-1 — `_escribir_bytes_durables` no defiende `os.write == 0`.**
- Cláusula: NK14 (`write`).
- file:line: `src/dm_agent/estado/io.py:148-161` (`while escritos < len(vista)`).
- Secuencia: `os.write(fd, restante)` devuelve `0` con `len(vista) > 0` ⇒
  `escritos` no avanza ⇒ bucle infinito.
- Punto: sonda con `os.write` monkeypatched a `return 0` ⇒ `HANG CONFIRMADO` (watchdog).
- Observable: hang del proceso que publica `U`.
- Por qué no es Moderate: POSIX garantiza retorno >0 o error para ficheros regulares
  con `nbyte>0`; Python reintenta `EINTR` (PEP 475). No es alcanzable en producción
  sobre el fichero temp regular que abre la propia primitiva. Es un hueco de
  robustez defensiva reproducible sólo por inyección artificial.
- Corrección mínima (si se desea): `n := os.write(...); if n == 0: raise OSError(EIO, ...); escritos += n`.

**MINOR-2 — `fsync_dir` re-envuelve la `OSError` perdiendo la subclase.**
- file:line: `src/dm_agent/estado/io.py:137-144`.
- Secuencia: `os.fsync(fd_dir)` lanza `PermissionError` ⇒ se relanza un `OSError`
  genérico (errno preservado, causa encadenada).
- Por qué no es Moderate: diagnóstico; el contrato durable se preserva; ninguna ruta
  depende de la subclase de `fsync_dir`. `errno` y `filename` se conservan.
- Corrección mínima: re-lanzar la original o preservar la subclase.

**MINOR-3 — Sin crash point entre `open(tmp)` y `write`.**
- Cláusula: NK14 (ventanas de crash).
- file:line: `scripts/r1_05/escenarios_durables.py` (`_PLAN_*`), `tests/test_io_durable_crash.py`.
- Estado no cubierto: crash con `.tmp` vacío (open hecho, write no) ⇒ destino intacto
  + `.tmp` de 0 bytes. No es frontera load-bearing (el destino nunca cambia, el
  residual es adjudicable), pero no está ejercitado.
- Corrección mínima: añadir un punto `write:0`/`antes:write:1` si se quiere cobertura total.

### Falsos positivos descartados (no son findings)
- **`actualizar` usa `os.open(O_EXCL)` en vez de `mkstemp`** (PLAN W2a:472 nombra
  `mkstemp`): el kernel NK14 **no** fija `mkstemp`; exige temp mismo-dir, no colisión y
  atomicidad. `O_EXCL`+uuid lo cumple y coincide con la convención de `crear`. No es
  defecto de durabilidad; a lo sumo divergencia de redacción del PLAN.
- **`eliminar` llama `unlink` sobre un target ausente** (en vez de comprobar antes):
  es exactamente `missing_ok`; además evita un TOCTOU `exists()`+unlink.
- **U1 vs U2 / A2 vs A3 no distinguibles físicamente**: consecuencia de SIGKILL, no
  defecto; la durabilidad se demuestra por orden de syscalls, y los tests lo
  documentan.
- **`fsync_dir` propaga `OSError` en vez de degradar**: exigido por el kernel.

---

## 22. Adjudicación personal (kernel + PLAN + código + tests + sondas)

1. **¿Orden exacto?** Sí. Sonda independiente reproduce literalmente NK14
   (`write < file fsync < publish < dir fsync`) para las tres primitivas; el
   `fsync` #2 es sobre un fd de directorio.
2. **¿Éxito sólo tras durable ack?** Sí. `fsync_dir` es la última sentencia de éxito;
   todo fallo (incluido el `fsync` de directorio) propaga.
3. **¿Destino parcial?** No. Pre-publicación: destino antiguo/ausente intacto.
   Post-publicación: destino nuevo completo. Nunca mezclado.
4. **¿Create-exclusive realmente exclusivo?** Sí (`os.link` + `O_EXCL`, sin TOCTOU,
   sin sobrescritura, EEXIST propaga).
5. **¿Rollback incorrecto post-publish?** No existe. El flag `publicado` impide el
   cleanup tras `link`/`replace`; no hay restauración del estado anterior.
6. **¿Unlink durable?** Sí (`unlink` + `fsync_dir`; fallo de dir-fsync propaga).
7. **¿Short writes seguros?** Sí (bucle con avance real; verificado con short writes
   forzados). Único hueco: `os.write==0` no alcanzable en producción (MINOR-1).
8. **¿FDs/temp gestionados?** Sí (0 leaks en 10 error paths + fsync_dir; temp limpiado
   sólo pre-publicación).
9. **¿Crash points reales y bien posicionados?** Sí (12/12; A0/C1 con `.tmp` escrito,
   C2 con `st_nlink==2`).
10. **¿Fault injection fiable?** Sí (restaura, sin contaminación, no tautológica).
11. **W0b intacto:** sí (harness sin cambios, 15 verdes).
12. **W1 intacto:** sí.
13. **0 writer activation:** sí.
14. **W2b/W3 intactos:** sí.
15. **0 Critical / 0 Moderate:** sí.

---

## 23. Veredicto adjudicado

Los 3 hallazgos son **Minor**, ninguno load-bearing para el contrato durable de
NK14, y ninguno alcanzable en producción (MINOR-1 requiere una condición no-POSIX;
MINOR-2 es diagnóstico; MINOR-3 es cobertura). Ninguno bloquea la aprobación.

**R1-05 W2a DURABILITY CODE REVIEW APROBADO**

**PRIMITIVAS DURABLES W2a APROBADAS**

**ORDEN DE SYSCALLS CONFIRMADO**

**CRASH POINTS CONFIRMADOS**

**0 WRITERS R1-05 ACTIVADOS**

**W2b/W3 BOUNDARIES INTACTOS**

**LISTO PARA COMMIT W2a**

HARD STOP. Sin commit. Sin W2b.
