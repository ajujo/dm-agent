# MAPA NORMATIVO — W2a primitivas durables (R1-05)

HEAD inicial: `7aed01e31193e185c01269180095466c1c950416`

Autoridades: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK14, K1.8, N11),
PLAN `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (W2a).

## Tabla operación → primitiva → pre/post → syscalls → crash points → test

| operación normativa | primitive | precondición | syscalls / orden | crash points | test |
|---|---|---|---|---|---|
| creación de `U` sin sobrescritura (NK14, NK7.3 paso 7) | `crear_pending_durable_exclusivo(ruta, texto)` | `ruta` puede o no existir; padre debe existir / crearse | `open(O_WRONLY\|O_CREAT\|O_EXCL)` temp → write → flush → `os.fsync(fd_temp)` → close → `os.link(tmp, ruta)` → `os.unlink(tmp)` → `fsync_dir(parent)` | C0 pre-fsync; C1 post-fsync/pre-link; C2 post-link/pre-unlink; C3 post-unlink/pre-dir-fsync; C4 post-dir-fsync | `test_io_durable.py`, `test_io_durable_crash.py` |
| actualización atómica de `U` (NK14, NK7.2 paso 9) | `actualizar_pending_atomico_durable(ruta, texto)` | idem | `mkstemp` temp → write → flush → `os.fsync(fd_temp)` → close → `os.replace(tmp, ruta)` → `fsync_dir(parent)` | A0 pre-fsync; A1 post-fsync/pre-replace; A2 post-replace/pre-dir-fsync; A3 post-dir-fsync | idem |
| eliminación durable de `U` (NK14, NK8.3 paso 10, N11) | `eliminar_pending_durable(ruta)` | `ruta` puede no existir (`missing_ok`) | `os.unlink(ruta)` → `fsync_dir(parent)` | U0 pre-unlink; U1 post-unlink/pre-dir-fsync; U2 post-dir-fsync | idem |
| sync del directorio (NK14) | `fsync_dir(dir)` | `dir` existe | `os.open(dir, O_RDONLY)` → `os.fsync(fd)` → `close` | n/a | `test_io_durable.py` |
| medida física (K1.8) | `longitud_fisica` (W1a) | — | intacta | n/a | `test_longitud_fisica.py` |

## Semántica fijada por kernel (NO reinterpretar)

- **EXCLUSIÓN** la da `O_EXCL` + predicado de admisión, **no** el `fsync` de directorio.
- **DURABILIDAD** exige `fsync` de fichero **y** de directorio (NK14).
- La vía directa `_crear_exclusivo` escribe en la **ruta publicada** ⇒ `U` **no** la usa.
- `crear_pending_durable_exclusivo` publica con `os.link` (sin sobrescritura),
  `FileExistsError` si existe.
- `actualizar_pending_atomico_durable` publica con `os.replace`.
- `eliminar_pending_durable` es `unlink(missing_ok) + fsync_dir`.
- Ningún productor usa estas primitivas todavía (W2a = "nadie llama"); writers en W4+.

## Primitivas previas se conservan (K0.6 / PLAN W2a)

`_escribir_json_atomico`, `_crear_exclusivo`, `_append_linea_duradera`,
`_reescribir_contenido` **no se eliminan** (R0-03 las usa byte a byte). Se **añaden** las nuevas.
