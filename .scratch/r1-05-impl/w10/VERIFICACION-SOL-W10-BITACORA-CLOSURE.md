# VERIFICACIÓN SOL — R1-05 W10 CLOSURE REVIEW

> Reviewer adversarial final de W10. Contexto fresco. READ-ONLY sobre producto/tests.
> No se editó producto, tests ni evidencia previa; no commit, no staging, no W11.
> Único artefacto creado: este fichero.

---

## 0. RAW VERDICT

**R1-05 W10 CLOSURE REVIEW APROBADO — 0 Critical, 0 Moderate.**

`bitacora.md` queda acreditado como **PROYECCIÓN DERIVADA**: reconstruible, no
autoritativa, función pura del stream confirmado `N[:F]` con frontera
`M.narrativa_bytes_confirmados` + `sha256`, publicada de forma atómica y durable,
idempotente, crash-safe, aislada por campaña y autónoma respecto de W11.

---

## 1. PREFLIGHT

Comandos y resultado real (no mutante):

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `47967a1d501dfac95c2ecdbc93f36bc64ffd9c48` == esperado `47967a1` |
| `git status --short` (tracked) | ` M src/dm_agent/memoria/__init__.py` únicamente |
| `git diff --stat` | `1 file changed, 16 insertions(+)` |
| `git diff --check` | sin errores (limpio) |
| `git diff --cached --stat` | vacío ⇒ **0 staged** |
| `git log --oneline -3` | `47967a1 docs: registra el cierre de R1-05 W9` (W10 sin commit) |

Inventario completo de cambios W10 (untracked + tracked):

| Tipo | Ruta |
|---|---|
| tracked M | `src/dm_agent/memoria/__init__.py` (+16: import + `__all__`) |
| nuevo | `src/dm_agent/memoria/bitacora_proyeccion.py` (310 líneas) |
| nuevo | `tests/test_bitacora_proyeccion.py` (549 líneas) |
| nuevo | `tests/test_bitacora_crash.py` (156 líneas) |
| nuevo (test-support) | `scripts/r1_05/escenarios_w10.py` (53 líneas) |
| evidencia | `.scratch/r1-05-impl/w10/MAPA-NORMATIVO-W10.md`, `.../VERIFICACION-W10-BITACORA-PROYECCION.md` |

El resto de untracked (`scripts/_regreso/diferencial.py.bak-unicode`,
`.scratch/r1-05-recon/*`, etc.) es preexistente y ajeno a W10.

---

## 2. DIFF COMPLETO / BOUNDARY DE SCOPE

`git diff` tracked == sólo exports de `__init__.py`. Confirmado por inspección:

- **0 cambios en W9**: no se tocó `turno_durable.py`, `coordinador.py`, `commit.py`,
  `ancla_commit.py`, `planificadores*`, `bucle.py` ni tools W9.
- **0 startup**: `src/dm_agent/nucleo/arranque.py` **no existe** (`ls` → ENOENT).
- **0 bootstrap**, **0 W11 wiring**, **0 R1-06** (sin migración legacy, sin scan de
  campañas, sin fallback `M` v1, sin repair de startup).
- **0 tool nueva**: `bitacora_proyeccion` no se registra en ningún toolset.

---

## 3. SOURCE OF TRUTH MAP

Fuente autoritativa (independiente, no `bitacora.md`):

- `M` = `campañas/<c>/estado_partida.json` ⇒ `narrativa_bytes_confirmados` (`F`),
  `narrativa_prefix_sha256`.
- `N` = `campañas/<c>/narrativa/entradas.jsonl` ⇒ bytes físicos.

Lectores/escritores de `bitacora.md` en todo `src/` (grep exhaustivo):

| Ruta | Uso | Autoritativo |
|---|---|---|
| `memoria/narrativa.py::registrar_entrada` | **append** incremental del `.md` (NK8.4bis.5) | no |
| `memoria/narrativa.py::ruta_bitacora` | resolución de ruta | no |
| `memoria/bitacora_proyeccion.py` | **regeneración atómica** + comparación de detección | no |
| `estado/clasificacion_storage.py:325-326` | **excluye** `bitacora.md` de entradas productivas (P7) | n/a (exclusión) |
| `estado/coordinador.py:2379` | comentario (el efecto `N` no escribe `.md`) | n/a |

**Ninguna decisión autoritativa lee `bitacora.md`.** Corromperlo/eliminarlo no
destruye verdad: `leer_entradas_confirmadas` parte siempre de `M`+`N`. El test
`test_sin_lectores_productivos` (por `ruta_bitacora`) y mi grep global lo confirman.
El flujo R1-05 de commit usa `escribir_bytes_entrada` (sólo `N`), de modo que el `.md`
es puramente derivado/regenerable (el append de `registrar_entrada` es la vía legacy
F4.1, también no autoritativa).

---

## 4. CONFIRMED NARRATIVE FRONTIER

`leer_entradas_confirmadas(campaña_id, *, raiz_storage)`:

1. `_nombre_simple(campaña_id)` (anti-traversal, antes de tocar disco).
2. `_cargar_m` valida `M` estricto (`EstadoPartida.model_validate_json`,
   `extra="forbid"`, gate de versión, coherencia offset⇔huella) y **binding**
   `m.campaña_id == campaña_id`.
3. `F := m.narrativa_bytes_confirmados`; `huella := m.narrativa_prefix_sha256`;
   `None` en cualquiera ⇒ `ErrorProyeccionBitacora`.
4. `verificar_prefijo_confirmado(datos_n, F, huella)` — **huella**, no longitud.
5. `datos_n[:F]` parseado estricto.

**No usa** EOF físico, `mtime`, `bitacora.md`, sesión actual ni `TurnoPendiente` como
sustituto de `M`. Correcto.

---

## 5. HASH VALIDATION (probe independiente)

| Caso | Resultado real |
|---|---|
| `N` confirmado válido | lectura OK |
| byte mutado **dentro** de `N[:F]` (misma longitud) | `ErrorProyeccionBitacora` (`HUELLA_NO_COINCIDE`) |
| byte mutado **después** de `F` (cola) | prefijo confirmado sigue válido; cola **no** proyectada |
| `F > len(N)` | `ErrorProyeccionBitacora` (`OFFSET_FUERA_DE_RANGO`) |
| `F` negativo en JSON | rechazado por schema (`Field(ge=0)`) ⇒ `ErrorProyeccionBitacora` |
| `F` en mitad de entrada | `ErrorProyeccionBitacora` ("no cae tras un `\n`") |
| `F = 0` (historia vacía) | render `b""`, parse `[]` |
| `F` exacto EOF | lectura OK |

Ante fuente inválida: **0 escritura** de bitácora (verificado por snapshot del
filesystem antes/después).

---

## 6. FRONTIER BOUNDS / TAIL EXCLUSION (P0)

Probe real: `N` = entrada confirmada + cola física con segunda entrada no confirmada;
`M.F = len(confirmada)`.

```
confirmed count: 1 | c1 in md: True | c2 in md: False
tail corrupted, confirmed still valid: True
```

El renderer/regeneración sólo proyecta `N[:F]`. La cola **no aparece**, no modifica
`M`, no trunca `N`, no altera pending. Coincide con `test_cola_no_confirmada_excluida`.

---

## 7. RENDERER PURE

`render_bitacora` (AST aislado):

```python
texto = ''.join((_seccion_markdown(e) + '\n' for e in entradas))
return texto.encode('utf-8')
```

- Sin `open`/`read_bytes`/`write_*`/`os.replace`/`fsync`/`mkdir`/`unlink`.
- Sin reloj, `uuid`, `random`, LLM, red, `getenv`/`environ`.
- Sin cache mutable global (único global: `__all__`).
- `_seccion_markdown` (dueño real, mismo paquete `dm_agent.memoria`) es puro y
  estable: sólo lee `timestamp/tipo/titulo/contenido/tags/importancia/origen` de la
  entrada; no consulta estado global.
- Determinismo: `render ×100` ⇒ bytes idénticos (probe real: `100x identical: True`).

Adjudicación §12: reutilizar `_seccion_markdown` (privado por `_`) es **correcto**:
es el renderer del dueño real dentro del mismo paquete, y garantiza que el `.md`
incremental y el regenerado coinciden byte a byte. No hay dependencia de estado
global ni semántica contextual. **No** es finding.

---

## 8. CANONICAL FORMAT

`render_bitacora(entradas) := "".join(_seccion_markdown(e) + "\n" for e in entradas)`,
UTF-8. Idéntico al writer real (`narrativa.py::registrar_entrada` escribe
`_seccion_markdown(e) + "\n"` por entrada). Sin timestamps regenerados (el `timestamp`
viene de la entrada confirmada), sin datos nondeterministas, orden = orden físico de
`N[:F]` (no se reordena por timestamp/tipo). Unicode/newlines preservados
(`test_render_unicode_y_newlines`) y tipo desconocido se pinta genéricamente.

---

## 9. DETECTOR

`detectar_bitacora` → `AUSENTE | CURRENT | DIVERGENTE | ILEGIBLE`:

- `AUSENTE`: `FileNotFoundError` al leer el `.md`.
- `ILEGIBLE`: `OSError` distinto de ausencia (p. ej. el `.md` es un directorio;
  probe real ⇒ `ilegible`).
- `CURRENT`: bytes **exactamente** iguales al render canónico.
- `DIVERGENTE`: cualquier otra cosa (bytes basura, UTF-8 inválido, truncado, línea
  extra/eliminada/reordenada).

Compara **bytes**, nunca `mtime` ni tamaño. No hay hash de bitácora sin comparar con
el esperado. `bitacora_divergente` = `True` salvo `CURRENT`.

`detectar_bitacora`/`bitacora_divergente` **no escriben** (probe por `st_mtime`:
`detector no writes: True`). Sin reparación implícita.

---

## 10. ATOMIC WRITER

`regenerar_bitacora` publica con `estado/io.actualizar_pending_atomico_durable`
(primitiva W2a):

```
tmp (mismo dir, O_EXCL) → write en bucle → fsync(file) → os.replace → fsync_dir
```

La primitiva es **genérica**: no contiene invariantes específicas de "pending"
(no crea con `O_EXCL` sobre el destino, no usa `os.link`, sí `os.replace` con
sobrescritura). Su nombre es histórico; su contrato es exactamente el requerido por
NK14 para proyectar el `.md`. Reutilizarla es correcto (no dup. un segundo writer
atómico). Temp con nombre `.<name>.<uuid>.tmp`, nunca confundible con `bitacora.md`.

---

## 11. CRASH MATRIX

`tests/test_bitacora_crash.py` usa el harness real de W0b (`scripts/r1_05/crash_harness.py`
→ `scenario_runner.py`), **sin `subprocess` directo en `tests/**`**, **SIGKILL real**
(`proc.kill()`), **sin sleeps** (handshake por pipes + `ctx.ready()` bloqueante).

| Crash point | Ventana NK14 | Estado del `.md` |
|---|---|---|
| `A0` `antes:fsync:1` | escrito tmp, sin fsync | antiguo completo / ausente |
| `A1` `despues:fsync:1` | fsync ok, sin replace | antiguo completo / ausente |
| `A2` `despues:replace` | publicado, sin fsync dir | nuevo completo |
| `A3` `despues:fsync:2` | primitiva completa | nuevo completo |

Los 10 tests pasan (2+2+2+4). Cada caso verifica además inmutabilidad de `N` y `M`
(`_fuentes_intactas`) y que el siguiente proceso regenera a canónico. Resultado: el
`.md` es **old completa o new completa**, nunca parcial.

---

## 12. IDEMPOTENCE / MISSING / CORRUPTION REBUILD

Probes independientes sobre `tmp_path`:

```
replace calls first+10 (expect 1): 1 | bytes canon: True
delete->rebuild exact: True
corruption->rebuild exact: True
truncate->rebuild exact: True
detect CURRENT: current
```

- `regenerar ×10` tras convergencia: **0** `replace` adicionales, 0 crecimiento,
  0 duplicados, 0 reorder.
- `bitacora.md` ausente + fuente válida: `detectar` = `AUSENTE`, `regenerar` crea
  exactamente los bytes canónicos; segunda regeneración 0 replace.
- Divergencia (byte cambiado, línea extra, línea eliminada, orden permutado, truncate,
  basura UTF-8 válida): `regenerar` produce exactamente la canonical, sin merge.
- `F = 0`: render `b""`; `detectar`/`regenerar` consistentes (fichero vacío). El
  prompt §33 licencia explícitamente "empty file".

---

## 13. INVALID SOURCE vs BITÁCORA CORRUPTA

Separación estricta:

- **bitácora corrupta** (cualquier bytes, incluso UTF-8 inválido): `DIVERGENTE` o
  `ILEGIBLE`; `regenerar` la reemplaza desde la fuente válida.
- **fuente autoritativa corrupta** (`M` ausente/inválida/campaña ajena, `F`/huella
  `None`, huella mismatch, línea no-`EntradaNarrativa`/campaña ajena/versión no
  soportada): `ErrorProyeccionBitacora`, **0 escritura**; probe con snapshot:
  `no bitacora created: True | fs unchanged: True`.

`M` ausente ⇒ `ErrorProyeccionBitacora` (no se crea bitácora vacía). `M` inválido /
`F`/huella `None` ⇒ fail-closed.

---

## 14. CAMPAIGN ISOLATION

`_nombre_simple` rechaza `../`, `a/b`, `.`, `..`, `""` (y nombres de más de un
componente). Probe real: 7/7 rutas hostiles rechazadas con `ErrorProyeccionBitacora`;
`C` queda byte-idéntica tras regenerar `A`; `N`/`M` de campaña ajena y entradas con
`campaña_id` distinto ⇒ fail-closed. Guard de binding antes de cualquier escritura.

---

## 15. EXISTING CONSUMERS

Único "consumidor" de contenido: ninguno. `clasificacion_storage` excluye el fichero
por nombre; el resto de referencias son la propia proyección y el writer legacy. El
formato W10 conserva exactamente el formato que `registrar_entrada` venía escribiendo
(`test_render_compatible_con_el_writer_legacy`). No hay CLI/reporting que lea
`bitacora.md`. Sin incompatibilidades.

---

## 16. W11 BOUNDARY / W10 STANDALONE

- `grep -rn "regenerar_bitacora" src/`: sólo **definición** (`bitacora_proyeccion.py:265`)
  y **exports** (`memoria/__init__.py`). **0 llamadas** desde bucle/agente/startup/
  selector/CLI/sesión/continuar.
- `grep -rn "bitacora_proyeccion" src/`: sólo el propio módulo y su export.
- `nucleo/arranque.py` no existe.
- `import dm_agent.memoria` no genera ciclo ni efectos al importar (sin
  auto-regeneración; probado en procesos limpios).
- API nueva mínima: `render_bitacora`, `leer_entradas_confirmadas`,
  `detectar_bitacora`, `bitacora_divergente`, `regenerar_bitacora`,
  `ErrorProyeccionBitacora`, `EstadoProyeccion`. Razonable, no excesiva.
- `regenerar_bitacora` devuelve `Path` estable (sin mtime/temp path).
- Standalone: los focals W10 pasan sin ningún símbolo de W11.

---

## 17. W9 / R1-06 FREEZE

`git diff` no muestra cambios en ningún fichero W9 (`turno_durable.py`,
`coordinador.py`, `commit.py`, `ancla_commit.py`, `planificadores*`, `bucle.py`,
tools W9). **W9 INTACTA.** Sin migración legacy R1-06, sin scan histórico, sin
consumo de backups, sin `M` v1 fallback, sin repair de startup.

---

## 18. SENSITIVITY (revisión adversarial)

No se mutó producto (READ-ONLY). Adjudicación por inspección + tests existentes que
caerían, más probes equivalentes:

| # | Mutación | ¿ROJO? | Cómo |
|---|---|---|---|
| §41 | detección "existe ⇒ current" | sí | `test_deteccion_divergente_no_por_mtime`, `test_stale_tras_nueva_confirmada` |
| §42 | timestamp en renderer | sí | `test_render_determinista_*`, `test_regenerar_idempotente_*` |
| §43 | confiar en bitácora existente | sí | `test_regenerar_corrupcion_rebuild`, `test_regenerar_linea_cambiada_y_orden_cambiado` |
| §44 | writer truncante | sí | crash harness no alcanzaría `os.replace` ⇒ `TimeoutEsperaReady`; además `test_fallo_antes_de_replace_*` |
| §45 | leer hasta EOF narrativa | sí | `test_cola_no_confirmada_excluida` |
| §46 | quitar `_nombre_simple`/binding | sí | `test_campana_id_no_simple_fail_closed`, `test_aislamiento_cross_campaign` |
| §47 | writer ajeno | parcial | `test_sin_escritores_directos_ajenos` (sólo `herramientas/`, ver Minor) |

El reporte de implementación coincide con el código real; sin overclaims de producto.

---

## 19. GATES (ejecución real)

| Comando | Resultado |
|---|---|
| `pytest tests/test_bitacora_proyeccion.py -q` | **39 passed** |
| `pytest tests/test_bitacora_crash.py -q` | **10 passed** |
| `pytest -q` | **3111 passed** (207.9 s) |
| `ruff check src tests scripts` | All checks passed |
| `ruff format --check src tests scripts` | 287 files already formatted |
| `mypy src/dm_agent` | Success: no issues found in 89 source files |
| `python scripts/check_linea_base.py` | ✓ rc=0 |
| `python scripts/check_perfil.py` | ✓ rc=0 |

Baseline coherente: 3111 − 49 nuevos = 3062.

---

## 20. FINDINGS

### Critical
**Ninguno.**

### Moderate
**Ninguno.**

### Minor

- **W10-MIN-1 — Taxonomía de error incompleta en `_cargar_m`/`_bytes_de_fichero`.**
  `M` con bytes no-UTF-8 levanta `UnicodeDecodeError` (no `ErrorProyeccionBitacora`);
  `N` con ruta-directorio levanta `IsADirectoryError`. Consecuencia: ninguna
  (`NO write`, fail-closed igual). Reproducción: escribir `M` con `b"\xff\xfe{}"` o
  convertir `entradas.jsonl` en directorio y llamar `regenerar_bitacora`. Corrección
  mínima: capturar `(OSError, ValueError)` de forma acotada y envolver con
  `raise ErrorProyeccionBitacora(...) from exc`. Sugerencia, no bloqueante.

- **W10-MIN-2 — Rigor del parser de prefijo confirmado por debajo de
  `validar_narrativa_estricta`.** `_parsear_confirmadas` reimplementa la validación
  (EntradaNarrativa estricta, versión, campaña) pero omite la comprobación estructural
  de `tipo == "transicion_escena"` → `tags[0] == "transicion"` y `tags[1]` no vacío
  (`DESTINO_NO_ESTRUCTURADO`, NK11.4). No es explotable: no es "garbage" (parsea como
  `EntradaNarrativa`), no afecta adjudicaciones y no puede surgir por el camino de
  producción schema-validado. Nota: W10 **no debe** llamar directamente a
  `validar_narrativa_estricta` porque ésta marca `BYTES_EXTRA` ante la cola pendiente
  (rompería el P0); si se desea paridad, añadir la comprobación de transición al
  parser de prefijo.

- **W10-MIN-3 — Alcance parcial de la auditoría de writers/lectores.**
  `test_sin_escritores_directos_ajenos` sólo recorre `src/dm_agent/herramientas`, y
  `test_sin_lectores_productivos` sólo busca el literal `ruta_bitacora`. Un writer
  directo en `estado/` o un lector por path literal `bitacora.md` no se detectarían.
  Sin impacto en producto hoy (grep global confirmó 0 casos); gap de cobertura.

### Observaciones (no findings)

- **OBS-1 — Historia confirmada vacía.** `regenerar_bitacora` con `F = 0` produce
  `bitacora.md` vacío. Ligera tensión con la frase "existe si y sólo si hay entradas"
  (NK8.4bis.2), pero el prompt §33 licencia "empty file" y la clasificación excluye el
  fichero, así que no altera el testigo ni el estado.
- **OBS-2 — Clasificación del testigo (fuera de scope W10).**
  `clasificacion_storage::_hay_entrada_autoritativa` excluye `bitacora.md` por nombre,
  mientras NK8.4bis.2 lo declara productivo para el testigo. Es comportamiento W5
  preexistente, no tocado por W10; se anota para conocimiento, no se imputa a W10.

---

## 21. FINAL VERDICT

**R1-05 W10 CLOSURE REVIEW APROBADO**

- 0 Critical · 0 Moderate · 3 Minor + 2 observaciones (no bloqueantes).

```
bitacora.md
  PROYECCIÓN DERIVADA APROBADA
FUENTE AUTORITATIVA
  APROBADA
CONFIRMED NARRATIVE FRONTIER
  APROBADA
UNCONFIRMED TAIL
  EXCLUIDO
HASH VALIDATION
  APROBADA
RENDERER DETERMINISTA
DETECTOR CURRENT/STALE
  APROBADO
REGENERACIÓN ATÓMICA
  APROBADA
CRASH SAFETY
  APROBADA (SIGKILL real, harness W0b)
IDEMPOTENCIA
  APROBADA
DELETE→REBUILD
  APROBADO
CORRUPTION→REBUILD
  APROBADO
INVALID SOURCE
  FAIL-CLOSED (0 writes)
CAMPAIGN ISOLATION
  APROBADA
0 DIRECT WRITERS AJENOS
regenerar_bitacora
  AUTÓNOMA
W10 STANDALONE
  SIN W11
0 STARTUP · 0 BOOTSTRAP · 0 R1-06
W9 INTACTA
W10 CLOSED
LISTO PARA COMMIT
BISECTABLE
```

Preflight final: `HEAD == 47967a1`, **0 staged**, `git diff --check` limpio. El
reviewer no tocó producto ni tests; sólo escribió este informe.

**NO commit. Y PARA.**
