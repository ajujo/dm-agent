# VERIFICACIÓN W2a — PRIMITIVAS DURABLES DE FILESYSTEM (R1-05)

> Evidencia de la wave **W2a** del PLAN `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`.
> Autoridad semántica única: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK14, K1.8, N11).
> SPEC v9: histórica / no normativa.

---

## 1. HEAD inicial

`7aed01e31193e185c01269180095466c1c950416` — verificado por `git rev-parse HEAD`.
Historia inmediata: `74f9485` (TurnoPendiente/efectos) ← `7aed01e` (evidencia cierre W1b).
`git status --short` inicial: **0 modificaciones tracked**; untracked preexistentes preservados
(no se ejecutó `git clean`/`reset`/`add -A`/`commit -a`).

Baseline inicial: `pytest -q` → **2175 passed**.

---

## 2. Cláusulas del kernel implementadas

| cláusula | contenido | dónde |
|---|---|---|
| **NK14** | pseudocódigo de las tres primitivas durables + `fsync_dir`; EXCLUSIÓN vs DURABILIDAD | `src/dm_agent/estado/io.py` |
| **N11** | `U` se retira el último: la publicación es atómica y `U` no puede quedar truncada | `crear/actualizar_pending_*` |
| **K1.8** | `longitud_fisica` (W1a) intacta | `src/dm_agent/estado/io.py` |
| **K0.6** | primitivas R0-03 conservadas byte a byte | `_escribir_json_atomico`, `_crear_exclusivo`, `_append_linea_duradera`, `_reescribir_contenido` |
| **A6** (NK14) | crash alrededor de cada frontera atómica ⇒ acción determinista, cero duplicación | `tests/test_io_durable_crash.py` |

---

## 3. Paths

**Productivos (modificados/nuevos):**
- `src/dm_agent/estado/io.py` (ampliado: +172 líneas, 1 línea de docstring de módulo).

**Nuevos de test-support:**
- `scripts/r1_05/escenarios_durables.py` (escenarios de crash del hijo: `modulo:callable`).
- `tests/_r1_05_harness/faults.py` (diferido de W0b → su primer consumidor, W2a).

**Nuevos de test:**
- `tests/test_io_durable.py` (26 casos).
- `tests/test_io_durable_crash.py` (15 casos).

**NO tocados:** `scripts/r1_05/crash_harness.py`, `scripts/r1_05/scenario_runner.py`,
`doc/specs/*`, `doc/plans/*`, `scripts/migraciones/001_*`.

---

## 4. Primitivas implementadas

| primitiva | firma | semántica |
|---|---|---|
| `fsync_dir` | `(directorio: Path) -> None` | `open(dir, O_RDONLY)` + `fsync` + `close`; fallo ⇒ `OSError` |
| `crear_pending_durable_exclusivo` | `(ruta: Path, texto: str) -> None` | `tmp O_EXCL` → write → fsync(file) → `os.link` → `unlink(tmp)` → `fsync_dir` |
| `actualizar_pending_atomico_durable` | `(ruta: Path, texto: str) -> None` | `tmp O_EXCL` → write → fsync(file) → `os.replace` → `fsync_dir` |
| `eliminar_pending_durable` | `(ruta: Path) -> None` | `unlink(missing_ok)` → `fsync_dir` |
| `_escribir_bytes_durables` | `(fd: int, datos: bytes) -> None` | `os.write` en bucle (short writes) + `os.fsync(fd)` |

`longitud_fisica` (W1a) **intacta**.

---

## 5. Orden de syscalls (derivado de NK14, verificado por espía)

- **actualizar:** `write` < `fsync(file)` < `replace` < `fsync(dir)` — 2 `fsync` totales.
- **crear:** `write` < `fsync(file)` < `link` < `unlink(tmp)` < `fsync(dir)` — 2 `fsync`.
- **eliminar:** `unlink` < `open(dir)` < `fsync(dir)` < `close`.

Asertado por **índice** en el registro del espía (no `assert fsync.called`) en
`test_actualizar_orden_…` y `test_crear_orden_…`.

---

## 6. Semántica replace / link / unlink

- **replace** (`actualizar`): el destino pasa del contenido antiguo al nuevo **completo**; nunca
  contenido parcial. Fallo antes de `replace` ⇒ destino intacto + `.tmp` limpiado.
- **link** (`crear`): publica **sin sobrescribir**; `FileExistsError` si el destino existe. La
  exclusión la da `O_EXCL`+`link`, **no** el `fsync` de directorio. No se usa `replace` para la
  creación.
- **unlink** (`eliminar`): `missing_ok` (ausencia = estado válido, no error); el `fsync` de
  directorio se hace igualmente; un `fsync` de directorio fallido ⇒ se propaga (no hay éxito lógico).

---

## 7. File sync / dir sync / temp handling / partial writes

- **file sync:** `os.fsync(fd)` explícito tras `os.write` (no se confunde `flush` de objeto con
  `fsync` de fichero; se usa `os.write` a nivel fd).
- **dir sync:** `fsync_dir` abre el directorio (`O_RDONLY`) y hace `fsync` del descriptor; en
  macOS/POSIX funciona (verificado empíricamente: `fsync` sobre fd de directorio OK). Fallo ⇒
  `OSError` con ruta (sin degradación silenciosa).
- **temp:** nombre `.<ruta.name>.<uuid4.hex>.tmp` en el **mismo** directorio (mismo filesystem,
  requisito de rename/link atómico); `O_EXCL` para no colisionar; nunca visible como destino;
  cerrado siempre; limpiado sólo si el fallo es **antes** de publicar.
- **partial writes:** `os.write` puede escribir menos de lo pedido; bucle hasta agotar el buffer.
- **cleanup:** `contextlib.suppress(OSError)` — nunca oculta la excepción original (cláusula del
  prompt). Verificado con `FalloInyectado` en el paso + `OSError` en el `unlink` de limpieza.

---

## 8. Failure matrix

| primitiva | step inyectado | estado destino | estado temp | excepción | cleanup |
|---|---|---|---|---|---|
| actualizar | write | antiguo intacto | limpiado | FalloInyectado | sí |
| actualizar | fsync #1 | antiguo intacto | limpiado | FalloInyectado | sí |
| actualizar | replace | antiguo intacto | limpiado | FalloInyectado | sí |
| actualizar | fsync #2 (post-publicación) | nuevo | — (ya no existe) | FalloInyectado | n/a |
| crear | write | ausente | limpiado | FalloInyectado | sí |
| crear | fsync #1 | ausente | limpiado | FalloInyectado | sí |
| crear | link | ausente | limpiado | FileExistsError/FalloInyectado | sí |
| crear | unlink(tmp) (post-publicación) | nuevo (mismo inodo) | residual adjudicable | FalloInyectado | no (destino publicado) |
| crear | fsync #2 | nuevo | — | FalloInyectado | n/a |
| eliminar | unlink | presente | — | FalloInyectado | n/a |
| eliminar | fsync(dir) (tras unlink) | ausente | — | FalloInyectado | n/a |
| fsync_dir | open/fsync de dir inexistente | — | — | OSError | n/a |

---

## 9. Fault injection (W2a)

`tests/_r1_05_harness/faults.py` (diferido de W0b, primer consumidor real):
- `espia_orden()` / `EspiaOperaciones`: registra **orden** de `open/write/fsync/link/replace/
  unlink/close` sin mutar semántica (delega siempre en la función real).
- `fallar_en(operacion, ocurrencia=, excepcion=)`: hace fallar la n-ésima llamada; `excepcion`
  permite inyectar `OSError` (fallo de filesystem) o `FalloInyectado` (fallo de test).

**Sin globals de test en la API productiva**: el mecanismo vive íntegramente en `tests/**`; el
producto no conoce la inyección.

---

## 10. Crash harness W0b (reutilizado sin modificaciones)

- Se usa `scripts/r1_05/crash_harness.py` **sin cambios** (verificado: `git status` limpio para
  `crash_harness.py` y `scenario_runner.py`).
- **I-3 intacta:** `tests/**` no crea `subprocess`/`os.system`/`popen`/`spawn`/`exec`/`pty`/
  `asyncio.create_subprocess*`. Los tests importan el harness; el escenario del hijo vive en
  `scripts/r1_05/escenarios_durables.py`.
- El escenario del hijo se resuelve por `"escenarios_durables:crash_*"` (mecanismo `modulo:callable`
  ya previsto por el runner). El punto de crash se propaga por `DM_R1_05_CRASH_POINT`.

**Hallazgo de integración (no bug del harness):** el hijo arranca con `sys.path[0] ==
scripts/r1_05/`, así que **no** puede importar `tests.*` (el ejemplo documental
`"tests.mi_modulo:…"` no es alcanzable sin bootstrap de `sys.path`). El escenario vive, por tanto,
bajo `scripts/r1_05/` y no importa `scenario_runner` (consume el contexto por duck typing), para no
introducir un `# noqa` en Zona B.

---

## 11. Crash points probados (procesos reales, SIGKILL)

| punto | primitiva | estado físico observable |
|---|---|---|
| A0 | actualizar | destino **antiguo**, `.tmp` residual |
| A1 | actualizar | destino **antiguo**, `.tmp` residual |
| A2 | actualizar | destino **nuevo**, sin `.tmp` |
| A3 | actualizar | destino **nuevo**, sin `.tmp` |
| C0 | crear | destino **ausente**, `.tmp` |
| C1 | crear | destino **ausente**, `.tmp` |
| C2 | crear | destino **nuevo**, `.tmp` (mismo inodo, `st_nlink==2`) |
| C3 | crear | destino **nuevo**, sin `.tmp` |
| C4 | crear | destino **nuevo**, sin `.tmp` |
| U0 | eliminar | destino **presente** |
| U1 | eliminar | destino **ausente** |
| U2 | eliminar | destino **ausente** |

---

## 12. Precisión: SIGKILL ≠ power loss

`SIGKILL` **no** simula pérdida de energía, caída del kernel ni pérdida de caché volátil del
dispositivo. Los crash tests demuestran: comportamiento del proceso de usuarios ante terminación
abrupta, orden de syscalls, y el estado físico **visible por un proceso nuevo** sin cleanup
cooperativo. **No** se afirma «power-loss safe». Los puntos pre-dir-sync y post-dir-sync comparten
el mismo estado físico observable (el kernel conserva la operación en caché): lo que difiere es la
**acreditación de durabilidad**, fijada por el orden de syscalls (`test_io_durable.py`), no por el
estado visible tras SIGKILL.

---

## 13. Fronteras respetadas

- **W1a/W1b non-regression:** `test_estado_partida_v2.py`, `test_turno_pendiente_schema.py`,
  `test_efecto_persistido.py`, `test_unidad_schemas_fronteras.py`, `test_operacion_suboperacion.py`,
  `test_tool_batch_schema.py` → **93 passed**. Schemas intactos.
- **W0b:** `test_r1_05_harness_selfcheck.py` → **15 passed**.
- **R0-03:** `test_transicion_estado.py` + `test_longitud_fisica.py` + `test_migracion_001_*` → verde.
- **W2b boundary:** 0 validadores estrictos, 0 inventario/TestigoStorage, 0 validación física.
- **W3 boundary:** 0 `validar_U`, 0 `atribuir_tail`, 0 clasificadores APPLIED/NOT_APPLIED/
  UNDECIDABLE, 0 `ConfirmedEventAnchor` (grep sobre los paths W2a → sin hits).
- **Writer activation: 0.** `rg` de las primitivas nuevas en `src/` **fuera de `estado/io.py`** →
  sin consumidores. Ningún main loop / gestor / writer cambia.
- **Migrador W1a:** intacto (W2a no exige migrarlo).

---

## 14. Gates

| gate | resultado |
|---|---|
| `pytest tests/test_io_durable.py tests/test_io_durable_crash.py -v` | **41 passed** |
| `pytest tests/test_r1_05_harness_selfcheck.py -q` | **15 passed** |
| `ruff check .` | **All checks passed** |
| `mypy src/dm_agent` | **Success: 66 source files** (`+ escenarios_durables.py` → 67) |
| `mypy --explicit-package-bases tests/_r1_05_harness/faults.py tests/test_io_durable*.py` | **Success: 3 files** |
| `python scripts/check_linea_base.py` | **✓ válido** |
| `python scripts/check_perfil.py` | **✓ válido** |
| `pytest -q` (full) | **2216 passed** (2175 baseline + 41 nuevos) |
| `ruff format --check .` | **32 files would be reformatted** (= baseline, sin crecimiento) |

---

## 15. Desviaciones

1. **`tests/_r1_05_harness/faults.py`**: implementado ahora (diferido de W0b por falta de
   consumidor; W2a es su primer consumidor).
2. **`scripts/r1_05/escenarios_durables.py`** (nuevo, no listado en el PLAN W2a): necesario para
   crash testing real. El runner soporta `modulo:callable` justamente para esto; no se modificó ni
   `crash_harness.py` ni `scenario_runner.py`. Justificación del path en §10.
3. Los ficheros de test del PLAN (`tests/test_io_durable.py`, `tests/test_io_durable_crash.py`) se
   respetan exactamente.

---

## 16. Critical / Moderate conocidos

- **Critical: 0.**
- **Moderate: 0.**
- Limitación honesta (no defecto): con `SIGKILL` **no** se puede distinguir físicamente un crash
  pre-dir-sync de uno post-dir-sync; se documenta explícitamente y se cubre la durabilidad por el
  orden de syscalls. Pendiente de DURABILITY CODE REVIEW adversarial.

---

**Estado:** R1-05 W2a IMPLEMENTADA Y VERDE — PENDIENTE DURABILITY CODE REVIEW.
PRIMITIVAS DURABLES DISPONIBLES PERO NO ACTIVADAS PRODUCTIVAMENTE. Sin commit.
