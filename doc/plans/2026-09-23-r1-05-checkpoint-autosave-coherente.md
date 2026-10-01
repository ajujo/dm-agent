# PLAN DE IMPLEMENTACIÓN R1-05 — Checkpoint y autosave coherente

> **Documento de PLAN.** Decide **dónde** implementar, en **qué orden**, con qué **factoring**,
> **helpers**, **tests** y **commits**. **No** decide semántica: toda semántica durable, de recovery,
> replay, fases, orden de tools, clean-abort, binding de campaña, commit y fronteras **ya está
> decidida por el kernel** y aquí sólo se implementa.
>
> **Semántica nueva inventada por este PLAN: 0.** Si un wave necesita una decisión semántica ausente,
> el PLAN se detiene y lo reporta como defecto del kernel; no la completa.
>
> **Revisión dirigida.** Este PLAN incorpora las correcciones F1–F7 de
> `.scratch/r1-05-plan/VERIFICACION-SOL-PLAN-R1-05.md`. El orden sigue la dependencia real:
> schemas → durable primitives → validators/classifiers → coordinator+recovery completo → commit →
> S/N/E/CREATE producers → tool planning → Phase 0 + capability gates → main loop → bitacora projection
> → startup/bootstrap → product guards → E2E → conformance. **19 waves** (la secuencia exacta
> ordenada por la corrección dirigida; ver nota de conteo en §6).

---

## 1. Objetivo

Transformar el kernel canónico R1-05 (checkpoint `M` y coordinador de unidad `U`, C2-LITE) en una
secuencia de waves **pequeñas, coherentes, verificables, verdes, bisectables**, cada una con sus
tests propios, sin depender de una wave futura para corregir estados inválidos que ella misma
publique.

Regla fundamental (encargo + `AGENTS.md` §4.1): **readers / validators / recovery antes o junto con
writers / producers.** Ninguna wave puede dejar el producto en un estado donde un producer emita
durable state que el validator rechace, donde recovery no sepa manejar un estado ya emisible, donde
un schema empiece a escribirse antes de tener reader/validator, ni donde un efecto físico se ejecute
antes de tener recovery. **En particular: ninguna puerta de acceso (FASE 0 / capacidad) puede faltar
antes de que un escritor crítico sea alcanzable desde una petición externa.**

## 2. Autoridad normativa

- **ÚNICA autoridad normativa:** `doc/specs/2026-09-22-r1-05-kernel-normativo.md`
  STATUS: **APPROVED / CANONICAL**. Arquitectura **C2-LITE congelada** (D14-D20).
- **HISTORICAL / NON-NORMATIVE:** `doc/specs/2026-09-21-r1-05-checkpoint-autosave-coherente.md`
  (SPEC v9). **No** se usa para completar huecos, resolver decisiones ni reinterpretar el kernel.
- Referencias de producto: `AGENTS.md`, `doc/plans/2026-09-17-r1-04-selector-persistente-campana.md`
  (precedente de forma de PLAN).
- Evidencia no normativa de este PLAN: `.scratch/r1-05-plan/RECON-IMPLEMENTACION-R1-05.md`,
  `.scratch/r1-05-plan/VERIFICACION-PLAN-R1-05.md`,
  `.scratch/r1-05-plan/VERIFICACION-SOL-PLAN-R1-05.md`,
  `.scratch/r1-05-plan/ADJUDICACION-CORRECCION-PLAN-R1-05.md`.

**NO hay D21. NO hay rediseño. NO hay nueva SPEC.** Cualquier discrepancia kernel↔PLAN la resuelve el
kernel.

## 3. Estado actual del árbol

Baseline medido en HEAD `b19521e` (`RECON-IMPLEMENTACION-R1-05.md` §0):

| gate | comando real | baseline |
|---|---|---|
| suite | `pytest -q` | **2035 passed** (74s) |
| lint | `ruff check .` | limpio |
| tipos | `mypy src/dm_agent` | limpio (65 ficheros) |
| perfil | `python scripts/check_perfil.py` | verde |
| regresión | `python scripts/check_linea_base.py` | verde sin re-anclar |
| formato | `ruff format --check .` | **32 ficheros** pendientes — **NO es gate** (`make check` no lo incluye) |

Hechos de árbol relevantes (detalle en el RECON):

- `EstadoPartida` v1 vivo, **sin** validador de versión, **sin** campos de frontera/huella.
- **Cero** símbolos R1-05 en `src/` (grep: 0 ocurrencias de `TurnoPendiente`, `EfectoPersistido`,
  `turno_pendiente`, `validar_U`, `TestigoStorage`, `atribuir_tail`, `replay_envelope`, etc.).
- R0-03 (`GestorTransiciones`) completo y verde: protocolo `P` reutilizable byte a byte (K0.6).
- `Sesion._append` (renderer espaciado `ensure_ascii=False`) y
  `GestorMemoriaNarrativa.registrar_entrada` (renderer compacto `model_dump_json`) medidos; ambos
  aceptan `id`/`timestamp` explícitos ⇒ `REPLAYABLE`, no residuo (NK1.11-bis).
- `estado/io.py`: `_escribir_json_atomico` (tmp+fsync+replace, **sin fsync de dir**),
  `_crear_exclusivo` (O_EXCL **en la ruta publicada**, sin `os.link`).
- `RegistroEventosEstado` con lector **tolerante** (`_lineas_crudas`) y `sanear_cola`; sin validadores
  estrictos con los 6 detectores de NK11.4.
- Tres writers directos a `N` sin conmutador: `consecuencia.resolver_caida`,
  `exploracion.resolver_accion`, `exploracion.tirada_habilidad`; productor de `transicion_escena`:
  `escena.transicionar`. Otros writers de `N`: `narrativa.registrar`, `resumen.*`, `cierre_sesion` (×2),
  `bucle.py:639`.
- `herramientas/registro.py`: `esquemas_disponibles` expone **todas** las tools registradas y
  `dispatch_api` **no** tiene gate de capacidad; `herramientas/base.py` **no** declara `capacidad`.
- Tres writers directos a `N` sin conmutador; productor de `transicion_escena`: `escena.transicionar`.
- Bucle: `procesar`→`AgenteDM.responder` (apenda `user` antes del LLM, itera `tool_calls`),
  `/tool`→`ejecutar_tool_manual`, `/cerrar`→`cerrar_sesion`, `nueva_sesion`.
- `tests/test_esquemas_f3.py:139` y `:216` asertan `EstadoPartida(...).version_schema == 1` (rompen al
  subir el default a 2; ver W1a).
- Sin infra de proceso/hard-kill en la suite; además, **I-3 prohíbe `subprocess` en `tests/**`**
  (`scripts/_regreso/supresion.py`), así que el crash harness de W0b debe vivir **fuera** de `tests/**`
  (ver W0b y §8).

## 4. Invariantes que cada wave debe preservar

Cada wave, en su propio commit, debe dejar verdadero:

| id | invariante |
|---|---|
| **I-W1** | **Suite verde** (`pytest -q`) y **lint limpio** (`ruff check .`) en el HEAD de cada wave. |
| **I-W2** | **N2**: toda salida de un productor durable canónico parsea y pasa `validar_U`. |
| **I-W3** | **N3**: el INTENT durable precede a todo efecto físico. Ningún efecto sin `U` durable con `fsync`. |
| **I-W4** | **Readers antes que writers**: ninguna wave introduce un writer de un schema sin reader/validator del mismo schema; ni un efecto físico sin su fila de recovery. |
| **I-W5** | **N25**: unidad incompleta = recuperable, nunca `INVALID`; `INVALID` sólo para estados que ningún productor canónico emite. |
| **I-W6** | **N10**: un observable durable ⇒ **una sola** acción de recuperación. `atribuir_tail` es la única autoridad de adjudicación de cola. |
| **I-W7** | **N11**: `U` se retira el último, sólo tras `M == TARGET` verificado. |
| **I-W8** | **§8 AGENTS**: ninguna ruta no-tool modifica `EstadoPartida`; el único escritor de `M` es `turno.confirmar` (tool `INTERNAL`). |
| **I-W9** | **I-6 R0-03**: el log de eventos sigue append-only e inmutable; `sanear_cola` es la única excepción. |
| **I-W10** | **Sin contenidos con copyright restringido**; tests en `tmp_path`, **nunca** `./storage`. |
| **I-W11** | **Sin segundo journal ni segundo coordinator** (K0.6): `U` vive dentro del modelo `TurnoPendiente`, no como artefacto paralelo. |
| **I-W12** | **Sin `ejecucion_completa` persistido** (NK1.3-quater): la completitud se deriva de `fase_ejecucion`. |
| **I-W13** | **NK11.1/NK11.8**: ninguna tool `INTERNAL` —en particular `turno.confirmar`— es alcanzable desde una petición externa (`/tool`, LLM); el gate precede al `BEGIN` y a `ejecutar`. **Ningún commit intermedio la expone.** |
| **I-W14** | **NK7.3/N38/C-8**: `APPLIED` y su frontera avanzada se publican **juntos**, en **una** publicación atómica; ninguna versión intermedia publica `APPLIED` con frontera stale. |

## 5. Mapa SPEC → código (dónde vive cada cláusula)

Rutas reales del árbol; los módulos nuevos se crean en la wave indicada.

| cláusula del kernel | módulo destino | wave |
|---|---|---|
| NK1.1 `M` v2 + NK1.9 gate | `src/dm_agent/esquemas/estado.py` | W1a |
| NK1.2 `PruebaManifest`, NK1.3 `SessionFrontier`/`ConfirmedPrefix`, K1.3-bis `FronterasIniciales` | `src/dm_agent/esquemas/unidad.py` (nuevo) | W1a |
| NK1.4 `U` (`TurnoPendiente`), NK1.5/quater `EfectoPersistido`, NK1.5-bis `PruebaEvento`, NK1.5-bis-2 `effect_seq`, NK1.5-ter `ArtifactRef`, NK1.6/7/7-bis `PruebaAppend`/`replay_envelope`/`ExpectedAfterState`/`DueñoEscritor`, NK1.8/quater `Operacion`, NK1.9 `Suboperacion`, NK1.10 identidad, NK1.11/bis residuo, K1.3/K1.3-ter discriminación A/B y testigo | `src/dm_agent/esquemas/unidad.py` (nuevo) | W1b |
| NK1.11-bis allowlist | `src/dm_agent/esquemas/unidad.py` (constante) | W1b |
| NK3-ter `FaseEjecucion` | `src/dm_agent/esquemas/unidad.py` | W1b |
| NK4.7-bis/quater/ter `LLMToolBatch`/`ToolInvocationPlan` | `src/dm_agent/esquemas/unidad.py` | W1b |
| NK8.5 `TestigoStorage` esquema | `src/dm_agent/esquemas/unidad.py` | W1b |
| NK14 primitivas (`crear_pending_durable_exclusivo`, `actualizar_pending_atomico_durable`, `eliminar_pending_durable`, `fsync_dir`, `longitud_fisica`) | `src/dm_agent/estado/io.py` (extensión) | W2a |
| NK11.4 validadores estrictos (`validar_eventos_estricto`, `validar_sesion_estricto`, `validar_narrativa_estricta`) | `src/dm_agent/estado/validacion_estricta.py` (nuevo) | W2b |
| NK8.5 `inventario_productivo`, `verificar_testigo`, regla `es_artefacto_protocolario_no_autoritativo` | `src/dm_agent/estado/testigo.py` (nuevo) | W2b |
| NK12.3 `CONTRATO_DE_DIRECTORIOS`, `clase_sesion`, `es_storage_nuevo_bootstrapeable` | `src/dm_agent/estado/clasificacion_storage.py` (nuevo) | W2b |
| NK11.4-bis `atribuir_tail` | `src/dm_agent/estado/atribucion.py` (nuevo) | W3 |
| NK5/NK5.1 clasificadores de efecto | `src/dm_agent/estado/clasificadores.py` (nuevo) | W3 |
| NK7.4 `frontier_objetivo_esperado`, NK7.3 `PUBLICAR_EFECTO_APLICADO` (construcción) | `src/dm_agent/estado/fronteras.py` (nuevo) | W3 |
| NK1.3 r.1-bis `verificar_commit_event_confirmado` | `src/dm_agent/estado/ancla_commit.py` (nuevo) | W3 |
| NK12 `validar_U` | `src/dm_agent/estado/validador_u.py` (nuevo) | W3 |
| NK1.10 `NAMESPACE_R1_05`, identidad | `src/dm_agent/nucleo/identidad.py` (nuevo) | W3 |
| NK4 productores, NK6 `RECOVER_EFFECT`, NK7.3 `PUBLICAR_EFECTO_APLICADO` (publicación atómica + fold), NK8 ciclo, NK8.2 BEGIN, NK8.3/8.3bis recovery, NK3-bis/NK3-ter fase | `src/dm_agent/estado/coordinador.py` (nuevo) | W4 |
| **NK13 `aborto_limpio_permitido`, `storage_limpio_respecto_al_begin`** | `src/dm_agent/estado/aborto.py` (nuevo) | **W4** |
| NK9 PREPARE/COMMIT, NK9.4 preflight, NK9.5 `TARGET`, NK9.6 ejes vivos, NK9.1 R0-03 primero, NK9.7 idempotencia | `src/dm_agent/estado/coordinador.py` (ampliar) | W5 |
| NK10 `reconciliar_unidad_existente` | `src/dm_agent/estado/reconciliacion.py` (nuevo) | W5 |
| NK11.8 `turno.confirmar` (tool) | `src/dm_agent/herramientas/turno.py` (nuevo; `capacidad="INTERNAL"`) | W5 |
| NK4.7-bis/ter/quater producers de tool, NK12.2 f-quater | `src/dm_agent/estado/coordinador.py` (ampliar) | W7 |
| NK11.5 `validar_argumentos_herramienta` | `src/dm_agent/herramientas/validacion_schema.py` (nuevo) | W8a |
| **NK11.1 FASE 0 (bloques A/B/C/D), NK11.8 gate `EXTERNAL`, capacidad `INTERNAL`, `esquemas_disponibles` omite INTERNAL** | `src/dm_agent/herramientas/base.py`, `registro.py` | **W8b** |
| NK11.6 binding de campaña | `src/dm_agent/nucleo/binding_campana.py` (nuevo) | W8b |
| NK8.4 protocolos por clase, main loop | `src/dm_agent/nucleo/bucle.py`, `agente.py` | W9 |
| NK8.4bis proyección `bitacora.md` | `src/dm_agent/memoria/bitacora_proyeccion.py` (nuevo) | W10 |
| NK11.2/11.2-bis precedencia de arranque, NK11.3 bootstrap | `src/dm_agent/nucleo/arranque.py` (nuevo) + `bucle.py` | W11 |
| NK4.8 guard del camino directo | `tests/test_auditoria_rutas_mutacion.py` (regla nueva) + `bucle.py` | W12 |
| NK14.1 migrador v1→v2 (forma) | `scripts/migraciones/001_estado_partida_v1_a_v2.py` (nuevo) | W1a |
| **Harness de proceso real (test-support, fuera de `tests/**` por I-3)** | `scripts/r1_05/crash_harness.py` (nuevo) | W0b |

**Aclaración de mapeo (NK13 → W4):** `aborto_limpio_permitido` y `storage_limpio_respecto_al_begin`
(NK13) viven en `src/dm_agent/estado/aborto.py` y se implementan en **W4**, junto al coordinador y
recovery, porque NK6.1 paso 2c los invoca desde `RECOVER_EFFECT`. Consumen
`TestigoStorage`/`verificar_testigo` (W1b/W2b) y el closed set normativo de tipos abortables del
kernel (`{TOOL, CONTROL_CIERRE}`).

## 6. Waves

Secuencia **reconstruida desde las dependencias reales** del árbol (RECON §6) y **reordenada** según la
corrección dirigida (F1–F7). Cambios respecto a la versión anterior del PLAN:

- **W4 fusiona las antiguas W4a+W4b** (F4): coordinator, publicación atómica de `APPLIED`+frontera,
  recovery **y clean-abort NK13** en un solo commit. No puede existir una versión intermedia que
  publique `APPLIED` con frontera stale (N38/C-8).
- **Las antiguas W9a/W9b pasan a W8a/W8b, ANTES del main loop** (F1+F5): FASE 0 (W8a) y
  capacidad/binding (W8b) son prerequisito del bucle (W9). `turno.confirmar` puede existir como función
  interna desde W5, pero **no** se registra/expone como herramienta externa hasta que exista el gate
  (W8b).
- **La bitácora pasa a W10, ANTES del startup (W11)** (F3): el startup normativo repara la proyección
  derivada antes de FASE 0; no puede referenciar un helper futuro.
- **Guards a W12** (tras el nuevo path funcional W9).
- **NK13 tiene propietario: W4** (F2).
- **W1a lista `tests/test_esquemas_f3.py`** en sus cambios de tests (F6).
- **Conteo corregido** (F7): la secuencia exacta ordenada tiene **19 waves**. Ver nota en §6.

Total final: **19 waves** (W0a, W0b, W1a, W1b, W2a, W2b, W3, W4, W5, W6, W7, W8a, W8b, W9, W10, W11,
W12, W13, W14). Cada una con su commit.

> **Nota de conteo (F7).** La corrección dirigida enumera explícitamente la secuencia («debe tener
> exactamente esta secuencia») y, por separado, rotula «Total: 18 waves». El conteo de la secuencia
> enumerada es **19**: W0a, W0b, W1a, W1b, W2a, W2b, W3, W4, W5, W6, W7, W8a, W8b, W9, W10, W11, W12,
> W13, W14. La regla de la propia corrección («puede cambiar el título, NO el orden») obliga a
> preservar la secuencia enumerada íntegra; **no** se elimina ninguna wave para cuadrar el rótulo. Se
> fija el conteo real de la secuencia: **19**. El defecto F7 (conteo inconsistente) queda cerrado con
> el número **correcto**, no con el rótulo erróneo.

---

### W0a — BASELINE CONGELADO

**Objetivo.** Congelar el baseline verde actual en un commit test-only que sirva de punto de
comparación para toda la fase. **NO** cambio productivo.

**Precondiciones.** HEAD `b19521e`.

**Ficheros previstos.**
- `tests/test_r1_05_baseline.py` (nuevo): un test que fija el contrato de R1-05 sobre el árbol actual
  — inventario de símbolos ausentes — y un `pytest.mark` que documenta el punto de partida. No testea
  producto nuevo.

**Cambios productivos.** Ninguno.

**Cambios de tests.** El nuevo test de baseline (sólo lectura/aserción).

**Invariantes del kernel implementadas.** Ninguna directamente; preserva I-W1.

**Crash windows introducidas.** Ninguna.

**Recovery disponible en ESA MISMA WAVE.** No aplica.

**Tests exactos.**
- `pytest tests/test_r1_05_baseline.py -v`
- `pytest -q` (suite íntegra verde).

**Gate.**
```
pytest -q
ruff check .
```
**Commit sugerido.**
```
test: congela baseline verde de R1-05 antes de tocar producto

Refs: #R1-05
```
**Rollback / bisectability.** Commit test-only: revertirlo no afecta a ningún producto; aislado es
coherente (la suite sigue verde con o sin él).

---

### W0b — TEST HARNESS (storage temporal + crash/fault injection + asserts físicos)

**Objetivo.** Dotar a la fase de infra de test reutilizable: storage temporal, inyección
determinista de fallo (excepciones y hard-kill por proceso real), y aserciones físicas de filesystem
(fsync, bytes, atomicidad). **Sin código productivo.**

**Restricción de contrato (I-3).** El repo prohíbe `subprocess`/`Popen`/`os.system`/… dentro de
`tests/**` (`scripts/_regreso/supresion.py`, familia "subproceso"; gate
`scripts/check_linea_base.py`). **I-3 se mantiene intacta**: no se añade allowlist ni excepción. Por
eso, la orquestación de **procesos reales** vive en un **harness de soporte FUERA de `tests/**`**,
bajo `scripts/` (sede ya sancionada para lógica de soporte: `scripts/_regreso/noqa.py` y
`scripts/_regreso/paridad.py` ya usan `subprocess`). Los tests de `tests/**` **consumen** el harness
por import y **no** usan `subprocess` directo.

**Precondiciones.** W0a.

**Ficheros previstos.**
- `scripts/r1_05/__init__.py` (nuevo): paquete de soporte de la fase R1-05 (hermano de
  `scripts/_regreso/`). Sin código de producto; **sin `# noqa`** (Zona B; no se amplía el inventario).
- `scripts/r1_05/crash_harness.py` (nuevo): orquestador de procesos reales para crash testing. API
  mínima (contrato del PLAN):
  - `arrancar_escenario(python_exe, script, storage, *, env_extra, crash_point)`: lanza un proceso
    hijo **real** (`subprocess.Popen`) que ejecuta un escenario determinista sobre el `storage`
    temporal pasado por el test; el hijo puede señalizar que alcanzó un **crash point**; termina de
    forma abrupta (`os._exit`/`SIGKILL`) **sin cleanup cooperativo** cuando el test lo pide.
  - `esperar_ready(proc, *, timeout)`: **handshake explícito** por pipe/descriptor (no `sleep`
    arbitrario como sincronización primaria); devuelve fallo **diagnóstico** si el hijo muere antes de
    readiness (no un timeout opaco).
  - `matar(python_proc)`: kill abrupto y recogida de exit status.
  - `recoger(python_proc)`: `wait` + exit status.
  - `leer_disco(storage)`: devuelve bytes/paths resultantes para inspección del padre.
  - Usa `sys.executable`; no depende de red ni de reloj. No esconde excepciones de setup.
- `tests/_r1_05_harness/__init__.py` (nuevo)
- `tests/_r1_05_harness/storage.py` (nuevo): helpers sobre `tmp_path` —crear campaña mínima, `M`, `E`,
  `N`, `S`—, lectura de bytes, `sha256` de prefijo, inventario por entradas de directorio. **Sin
  `subprocess`.**
- `tests/_r1_05_harness/faults.py` (nuevo): `monkeypatch` helpers que fallan en una primitiva concreta
  de `estado/io.py` (write, fsync, link, replace) para el modelo "excepción entre pasos". **Sin
  `subprocess`.**
- `tests/_r1_05_harness/asserts.py` (nuevo): `assert_fsync_order`, `assert_atomic_publish`,
  `assert_no_tmp_residual`, `assert_bytes_equal`, `assert_prefix_sha256`.
- `tests/test_r1_05_harness_selfcheck.py` (nuevo): tests del propio harness (el harness es código de
  test; si miente, todas las waves mienten). Consume `scripts.r1_05.crash_harness` por import y **no**
  usa `subprocess` directo.

**Cambios productivos.** Ninguno. El harness vive bajo `scripts/` (soporte de test), no bajo
`src/dm_agent/`.

**Cambios de tests.** Todo lo anterior; más fixtures en `tests/conftest.py` si procede (mantener
`raiz_proyecto`, `raiz_skills` intactas). **Ningún test de `tests/**` importa ni llama `subprocess`.**

**Invariantes del kernel implementadas.** Ninguna; habilita la verificación de NK14 en W4-W13.
**Preserva I-3** (el gate `scripts/check_linea_base.py` sigue verde sin re-anclar).

**Crash windows introducidas.** Ninguna (el harness sólo corta procesos de prueba).

**Recovery disponible en ESA MISMA WAVE.** No aplica; el harness mide, no recupera.

**Tests del harness (mínimos, sobre `tmp_path`/storage temporal).**
- **A** child normal ⇒ exit esperado ⇒ el padre observa el resultado.
- **B** child alcanza checkpoint ⇒ el padre hace hard-kill ⇒ el cleanup del child **no** se ejecuta.
- **C** bytes escritos antes del kill ⇒ sobreviven y son inspeccionables.
- **D** bytes posteriores al crash point ⇒ **no** aparecen.
- **E** failure antes de readiness ⇒ el test falla **de forma diagnóstica**, no timeout opaco.
- **F** dos ejecuciones consecutivas ⇒ **no** comparten estado.

**Tests exactos.**
- `pytest tests/test_r1_05_harness_selfcheck.py tests/test_r1_05_baseline.py -v`
- `pytest -q`

**Gate.**
```
pytest -q
ruff check .
python scripts/check_linea_base.py
```
**Nota de gate:** `check_linea_base.py` (I-3) debe seguir **verde sin re-anclar**; es la prueba de
que el harness externo no introduce `subprocess` en `tests/**`. El harness usa únicamente
`sys.executable` y un handshake por descriptor sobre `tmp_path`; **no** depende de red ni de reloj.

**Commit sugerido.**
```
test: harness de storage temporal, fault injection y crash por proceso real

El modelo de fallo S1 del repo sólo se probaba por excepción (monkeypatch);
el kernel R1-05 exige verificar bytes/fsync/publicación ante terminación real.
La orquestación de procesos vive fuera de tests/** para preservar I-3.

Refs: #R1-05
```
**Rollback / bisectability.** Test-only (harness bajo `scripts/` + tests); aislado coherente.

---

### W1a — SCHEMAS DURABLES PUROS: `M` v2 + fronteras + migrador (forma)

**Objetivo.** Introducir la representación pura de `M` v2, `PruebaManifest`, `SessionFrontier`/
`ConfirmedPrefix`, `FronterasIniciales` y `ArtifactRef`, y el migrador v1→v2 **de forma**. Sin
producers. Sin writers productivos.

**Precondiciones.** W0b.

**Ficheros previstos.**
- `src/dm_agent/esquemas/estado.py` (modificar): añadir los 7 campos nullable de NK1.1 + gate estricto
  de `version_schema == 2` (espejo de `Campaña`, mensaje que contiene «migración») — NK1.9.
- `src/dm_agent/esquemas/unidad.py` (nuevo): `PruebaManifest` (NK1.2), `SessionFrontier`/
  `ConfirmedPrefix` (NK1.3), `FronterasIniciales` (forma única de tres claves, K1.3-bis), `ArtifactRef`
  (NK1.5-ter), `DueñoEscritor`/`ExpectedAfterState` (unión discriminada, NK1.7/7-bis).
- `src/dm_agent/estado/io.py` (modificar, mínimo): `longitud_fisica(path)` (NK1.8) — es la única
  primitiva de medida; se introduce aquí porque el migrador y el gate la necesitan y es E/S pura.
  **NO** introduce aún las primitivas de publicación (van en W2a).
- `scripts/migraciones/001_estado_partida_v1_a_v2.py` (nuevo): migrador idempotente, backup previo
  (AGENTS §16), forma de campos NK14.1. **No** migra storage productivo.

**Cambios productivos.** Tipos y validador puros + `longitud_fisica`. **Ningún producer.**

**Cambios de tests.**
- `tests/test_estado_partida_v2.py` (nuevo): round-trip v2; gate de versión (0, 1, 3, −1 ⇒ error con
  «migración»); `null ≠ 0`; coherencia offset↔huella; `sesion_id=null` + frontera entera rechazada.
- `tests/test_unidad_schemas_fronteras.py` (nuevo): `PruebaManifest` canónico; `FronterasIniciales`
  forma única (lista, cuarta clave, `sesion_predecesora` desnuda ⇒ `INVALID`); `ArtifactRef` kind↔ruta;
  `ExpectedAfterState`/`DueñoEscritor` combinaciones inválidas ⇒ `INVALID`.
- `tests/test_longitud_fisica.py` (nuevo): E/N ausentes ⇒ 0; S ausente ⇒ ERROR; no regular/permisos ⇒
  fail-closed; **no** generaliza «ausente = 0».
- `tests/test_migracion_001_v1_a_v2.py` (nuevo): aplicar 2× ⇒ bytes idénticos; backup verificado;
  `sesion_id` conservado; tres offset + tres huella a `null`; `version_schema` 1→2.
- **`tests/test_esquemas_f3.py` (modificar)** — F6: ajustar las dos aserciones de versión de
  `EstadoPartida` (`:139` y `:216`) de `== 1` a `== 2` (el default sube a 2 con el gate de NK1.9). Las
  filas de `Ficha`/`Evento` (`:50`, `:179`, `:215`, `:217`) **no** cambian.

**Invariantes del kernel implementadas.** NK1.1, NK1.2, NK1.3 (representación), K1.3-bis (forma),
NK1.5-ter (`ArtifactRef`), NK1.7/7-bis, NK1.8, NK1.9, NK14.1. N2/N25 en cuanto a forma.

**Crash windows introducidas.** Ninguna (no hay writer).

**Recovery disponible en ESA MISMA WAVE.** No aplica: no se emite estado durable.

**Tests exactos.**
- `pytest tests/test_estado_partida_v2.py tests/test_unidad_schemas_fronteras.py tests/test_longitud_fisica.py tests/test_migracion_001_v1_a_v2.py tests/test_esquemas_f3.py -v`
- `pytest -q`

**Gate.**
```
pytest -q
ruff check .
mypy src/dm_agent
```
**Commit sugerido.**
```
feat: introduce M v2, fronteras confirmadas y prueba de manifest (schemas puros)

Sin producers: sólo representación y validación pura del kernel R1-05.
El gate de versión de M replica el de Campaña (NK1.9). Ajusta test_esquemas_f3
al nuevo default v2.

Refs: #R1-05
```
**Rollback / bisectability.** Wave de tipos y lectura pura: nada la consume todavía en producción
(los campos nuevos de `M` v2 no se escriben hasta W5); revertirla deja el árbol coherente. El
`EstadoPartida` pasa a `version_schema=2` por defecto; el gate acepta 2 y rechaza v1 con mensaje de
migración (fail-closed). `tests/test_esquemas_f3.py` se actualiza en la misma wave (F6).

---

### W1b — SCHEMAS DURABLES PUROS: `U`, efectos, tool batch, testigo

**Objetivo.** Introducir la representación pura de `U` (`TurnoPendiente`), `EfectoPersistido`,
`Operacion`/`Suboperacion`, `PruebaEvento/Append/Create`, `replay_envelope`, `LLMToolBatch`/
`ToolInvocationPlan`, `FaseEjecucion`, `TestigoStorage` y la constante `RESIDUE104_ALLOWED_WRITERS`.
Sin producers.

**Precondiciones.** W1a (usa `PruebaManifest`, `SessionFrontier`, `FronterasIniciales`, `ArtifactRef`).

**Ficheros previstos.**
- `src/dm_agent/esquemas/unidad.py` (ampliar): `TurnoPendiente` con partición discriminada A/B
  (omisión selectiva de las tres claves, `exclude_none` recursivo prohibido, K1.3 regla 5);
  `FaseEjecucion` (K3-ter); `EfectoPersistido` + `effect_seq` + enum de estado productivo (NK1.5);
  `PruebaEvento`/`PruebaAppend` (FORMA A/B)/`PruebaCreate`; `Operacion`/`Suboperacion` (NK1.8/1.9);
  `LLMToolBatch`/`Invocacion`/`ToolInvocationPlan` (NK4.7-bis); `TestigoStorage`/`EntradaInventario`
  (NK8.5); `RESIDUE104_ALLOWED_WRITERS = frozenset()` (NK1.11-bis).

**Cambios productivos.** Sólo tipos.

**Cambios de tests.**
- `tests/test_turno_pendiente_schema.py` (nuevo): BEGIN omite las tres claves (§A12); `null`/una/dos
  claves ⇒ `INVALID`; round-trip de `CLASE-A` con nullable legítimos a `null` valida e iguala (§A13);
  `exclude_none` recursivo no se usa; fase legal por tipo; campo booleano de completitud presente ⇒
  `INVALID` (§A36/C16).
- `tests/test_efecto_persistido.py` (nuevo): clase⇔prueba (C4); estado fuera del enum (`"APPEND"` ⇒
  `INVALID`, C5); `replay_envelope == null` ⇒ `INVALID` (C1); FORMA A/B por `modo_replay`; residuo sólo
  `APPEND_BACKED` (C21); `effect_seq` duplicado/hueco/desincronizado (C17).
- `tests/test_operacion_suboperacion.py` (nuevo): contenedora pura sin prueba/sin `effect_seq` (§A17);
  subop con prueba real; `subop_id == f"{tx}:{seq}"`; grafo `op_padre`.
- `tests/test_tool_batch_schema.py` (nuevo): batch con ordinales contiguos; `invocation_id` =
  `uuid5(...)`; `tool_plans` append-only; `tool_batches` válido en `NORMAL` (§A59 preparación).
- `tests/test_testigo_storage_schema.py` (nuevo): forma de `TestigoStorage` y `EntradaInventario`;
  `sha256` obligatorio para artefactos existentes; `RESIDUE104_ALLOWED_WRITERS == ∅` (§A54).

**Invariantes del kernel implementadas.** NK1.4, NK1.5, NK1.5-bis, NK1.5-bis-2 (representación),
NK1.5-quater, NK1.6, NK1.8, NK1.9, NK1.10 (tipos), NK1.11/bis, K1.3, K1.3-ter, K1.3-quater, NK3-ter,
NK4.7-bis/ter/quater (representación), NK8.5 (esquema), N34.

**Crash windows introducidas.** Ninguna.

**Recovery disponible en ESA MISMA WAVE.** No aplica.

**Tests exactos.**
- `pytest tests/test_turno_pendiente_schema.py tests/test_efecto_persistido.py tests/test_operacion_suboperacion.py tests/test_tool_batch_schema.py tests/test_testigo_storage_schema.py -v`
- `pytest -q`

**Gate.**
```
pytest -q
ruff check .
mypy src/dm_agent
```
**Commit sugerido.**
```
feat: introduce U, efectos persistidos, tool batch y testigo (schemas puros)

Sólo representación: ninguna ruta escribe U todavía. Incluye el round-trip
de CLASE-A con nullable legítimos (exclude_none recursivo prohibido).

Refs: #R1-05
```
**Rollback / bisectability.** Idéntico a W1a: tipos puros sin consumidor productivo.

---

### W2a — PRIMITIVAS DURABLES / FILESYSTEM

**Objetivo.** Implementar las primitivas comunes de durabilidad del kernel (NK14) sobre
`estado/io.py`, sin integrarlas aún en el ciclo de la unidad.

**Precondiciones.** W1a (`longitud_fisica`).

**Ficheros previstos.**
- `src/dm_agent/estado/io.py` (ampliar):
  - `fsync_dir(dir)` (nueva).
  - `crear_pending_durable_exclusivo(ruta, texto)`: `tmp + write + fsync(file) + os.link(tmp, ruta) +
    unlink(tmp) + fsync_dir` (publicación sin sobrescritura, **no** escribe en la ruta publicada).
  - `actualizar_pending_atomico_durable(ruta, texto)`: `mkstemp + write + fsync + os.replace +
    fsync_dir`.
  - `eliminar_pending_durable(ruta)`: `unlink(missing_ok) + fsync_dir`.
  - `longitud_fisica(path)` se mantiene de W1a.
  Las primitivas existentes (`_escribir_json_atomico`, `_crear_exclusivo`, `_append_linea_duradera`)
  **no se eliminan** (R0-03 las usa byte a byte, K0.6); las nuevas se **añaden**.

**Cambios productivos.** Primitivas de E/S durables. **Ningún producer las usa aún en producción.**

**Cambios de tests.**
- `tests/test_io_durable.py` (nuevo): con filesystem real (`tmp_path`) —
  `crear_pending_durable_exclusivo` no deja `.tmp` residual; `FileExistsError` si la ruta existe;
  `actualizar_pending_atomico_durable` no deja `.tmp`; `eliminar_pending_durable` idempotente;
  `fsync_dir` invoca `os.fsync` sobre el descriptor de directorio (spy).
- `tests/test_io_durable_crash.py` (nuevo): corta en cada punto (write, fsync file,
  link, unlink tmp, fsync dir) y comprueba el disco resultante (bytes, ausencia de `.tmp` residual,
  exclusividad).

**Invariantes del kernel implementadas.** NK14 (primitivas), N11 en cuanto a que la publicación es
atómica y la `U` no puede quedar truncada en la ruta publicada.

**Crash windows introducidas.** Ninguna productiva (nadie las llama en producción todavía).

**Recovery disponible en ESA MISMA WAVE.** Las primitivas son la base del recovery de W4; no exponen
ningún estado durable que recovery no sepa leer (todavía no se escribe `U`).

**Tests exactos.**
- `pytest tests/test_io_durable.py tests/test_io_durable_crash.py -v`
- `pytest tests/test_transicion_estado.py -q` (regresión R0-03)
- `pytest -q`

**Gate.**
```
pytest -q
ruff check .
mypy src/dm_agent
```
**Nota:** `os.link` es POSIX; el repo es local-first y los tests corren en macOS/Linux. No se añade
dependencia.

**Commit sugerido.**
```
feat: añade primitivas durables de publicación (tmp+link+fsync de directorio)

R0-03 se reutiliza byte a byte; estas primitivas son nuevas y sólo para U.
Cubre las ventanas de crash de NK14.

Refs: #R1-05
```
**Rollback / bisectability.** Funciones nuevas sin consumidor; revertir no cambia comportamiento
productivo. Verificado por regresión de R0-03.

---

### W2b — VALIDADORES ESTRICTOS + TESTIGO + CLASIFICACIÓN DE STORAGE

**Objetivo.** Implementar los lectores estrictos (pregunta A de NK11.4-bis), el inventario/testigo y
la clasificación de storage (bootstrap). Todo **lectura/medida**: ningún writer.

**Precondiciones.** W1a, W1b, W2a.

**Ficheros previstos.**
- `src/dm_agent/estado/validacion_estricta.py` (nuevo): `validar_eventos_estricto` (6 detectores
  NK11.4), `validar_sesion_estricto` (8 pasos + forma por tipo), `validar_narrativa_estricta`
  (frontera, UTF-8, `EntradaNarrativa`, campaña, `transicion_escena` `tags[0]`/`tags[1]`). Todos
  reciben la **campaña esperada**. **No** deciden adjudicación (NK11.4-bis regla 5).
- `src/dm_agent/estado/testigo.py` (nuevo): `inventario_productivo(scope)`,
  `es_artefacto_protocolario_no_autoritativo(path)`, `verificar_testigo(c, U)` — una sola autoridad de
  inventario (N33/G-9).
- `src/dm_agent/estado/clasificacion_storage.py` (nuevo): `CONTRATO_DE_DIRECTORIOS`, `clase_sesion(s)`
  (S0-S5), `es_storage_nuevo_bootstrapeable(campaña_id)` (P1-P8 con P6′ por campaña objetivo).

**Cambios productivos.** Funciones de lectura y clasificación puras; ninguna escribe.

**Cambios de tests.**
- `tests/test_validacion_estricta_eventos.py` (nuevo): una fixture por detector (línea corrupta,
  versión no soportada, truncado, bytes extra = medida, duplicado, divergente, esperado ausente).
- `tests/test_validacion_estricta_sesion.py` (nuevo): frontera, UTF-8, forma por tipo, apertura
  duplicada/no-primera, `SESION_AJENA`; `S` ausente ⇒ fail-closed. §A8.
- `tests/test_validacion_estricta_narrativa.py` (nuevo): `NO_ENTRADA`, `ENTRADA_AJENA`,
  `DESTINO_NO_ESTRUCTURADO`.
- `tests/test_inventario_testigo.py` (nuevo): inventario por entradas de directorio; exclusión por rol;
  comparación **exacta** (misma longitud distinto sha256 ⇒ ROTO); truncado/crecido/desaparecido ⇒ ROTO;
  sesión objetivo nueva permitida. §§A31/A52.
- `tests/test_clasificacion_storage.py` (nuevo): `clase_sesion` S0-S5; P1-P8; bootstrap por campaña
  (sesión de otra campaña no bloquea; misma campaña bloquea; histórica sin cabecera bloquea;
  INDETERMINADA bloquea). §§A43/A50/K12.

**Invariantes del kernel implementadas.** NK11.4, NK11.4-bis (pregunta A), NK8.5, NK12.3, N22, N33,
N23.

**Crash windows introducidas.** Ninguna.

**Recovery disponible en ESA MISMA WAVE.** Estas funciones son el **gate** de recovery (NK8.3 paso
0.b) y la base de `storage_limpio_respecto_al_begin` (W4); se introducen antes que cualquier escritor
de `U`.

**Tests exactos.**
- `pytest tests/test_validacion_estricta_eventos.py tests/test_validacion_estricta_sesion.py tests/test_validacion_estricta_narrativa.py tests/test_inventario_testigo.py tests/test_clasificacion_storage.py -v`
- `pytest -q`

**Gate.**
```
pytest -q
ruff check .
mypy src/dm_agent
```
**Commit sugerido.**
```
feat: validadores estrictos, testigo de storage y clasificación de bootstrap

Pregunta (A) del kernel: integridad física a EOF, sin comparar con la frontera.
Son el gate previo a toda escritura de recuperación.

Refs: #R1-05
```
**Rollback / bisectability.** Funciones de lectura sin consumidor productivo; revertir no cambia el
producto.

---

### W3 — VALIDAR_U + CLASIFICADORES + ATRIBUIR_TAIL + FRONTERA/ANCLA (todo puro)

**Objetivo.** Implementar `validar_U` (los 9 checks), los clasificadores por clase, `atribuir_tail`
(única autoridad), `frontier_objetivo_esperado` (fold), la **construcción en memoria** de
`PUBLICAR_EFECTO_APLICADO` (snapshot coherente) y `verificar_commit_event_confirmado`. **Ningún
producer productivo.**

**Precondiciones.** W1a, W1b, W2a, W2b.

**Ficheros previstos.**
- `src/dm_agent/estado/validador_u.py` (nuevo): `validar_U(c, U) -> CLASE_A|CLASE_B|INVALID(motivo)`
  con los nueve checks `a`-`h` y variantes de NK12.2.
- `src/dm_agent/estado/clasificadores.py` (nuevo): `clasificar_prueba_evento` (NK1.5-bis),
  `clasificar_append` (FORMA A/B, NK5.1), `clasificar_create` (NK5.1/NK11.4-ter), `clasificar_residuo104`.
- `src/dm_agent/estado/atribucion.py` (nuevo): `atribuir_tail(U, artifact, frontier) -> mapa`.
- `src/dm_agent/estado/fronteras.py` (nuevo): `frontier_objetivo_esperado(U)`;
  `construir_snapshot_aplicado(U, efecto, evidencia)` — la construcción en memoria del snapshot
  **coherente** (`APPLIED` + frontera avanzada del fold en S/N/E) de `PUBLICAR_EFECTO_APLICADO`
  (NK7.3 paso 3); la **escritura** la hará W4, pero la coherencia se fija aquí.
- `src/dm_agent/estado/ancla_commit.py` (nuevo): `verificar_commit_event_confirmado(M, E)` (NK1.3
  r.1-bis, 7 pasos).
- `src/dm_agent/nucleo/identidad.py` (nuevo): `NAMESPACE_R1_05 = 7db4c14c46af5b81a577b220010a624c`,
  `namespace_r1_05()`, `commit_event_id(campaña_id, turno_tx_id)`,
  `manifest_bootstrap_id(...)`, `batch_id(...)`, `invocation_id(...)` (NK1.10/NK4.7-ter).

**Cambios productivos.** Validación y clasificación puras. `construir_snapshot_aplicado` construye en
memoria (con la coherencia `APPLIED`+frontera) pero **no** escribe.

**Cambios de tests.**
- `tests/test_validar_u.py` (nuevo): los 9 checks con fixtures válidas e inválidas; reproducción de las
  filas C1-C21 de K-A.1 (`validar_U`); acepta contenedora pura, subop `CREATE_BACKED`, `APPEND_BACKED`
  FORMA A y residuo f.6.
- `tests/test_clasificadores.py` (nuevo): `EVENT_BACKED` todos/ninguno/subconjunto (M12-M14);
  `APPEND_BACKED` FORMA A (M6/H3/H4); residuo (M18/M19); `CREATE` (M7, K7-K10).
- `tests/test_atribuir_tail.py` (nuevo): `P==F`, `P>F` exacto, extra no atribuible ⇒ `UNDECIDABLE`,
  `P<F` ⇒ truncado; **una sola función** (§A46/A58/K3-K6).
- `tests/test_frontier_objetivo_esperado.py` (nuevo): sin rotación (base, tras append F+n, obsoleta ⇒
  inválido); rotación (base derivada del CREATE, no `None`); residuo no avanza el fold. §A26/A48.
- `tests/test_ancla_commit.py` (nuevo): `verificar_commit_event_confirmado` OK y ROTO (id, datos, tool,
  tipo, no empieza en O, huella pre-commit). §A55.
- `tests/test_identidad_r1_05.py` (nuevo): `commit_event_id` = UUID5 esperado; literal del namespace
  fijo; `invocation_id` función pura. §A32.
- `tests/test_validar_u_matriz_ka.py` (nuevo): property-style — recorre las filas P1-P23 y M1-M31
  construyendo el `U` correspondiente y asertando `validar_U` + clasificación + acción.

**Invariantes del kernel implementadas.** NK12 (todo), NK5/NK5.1, NK6.1 (clasificación), NK11.4-bis
(pregunta B), NK7.4, NK1.3 r.1-bis, NK1.10, N2, N10, N20, N21, N25, N30, N31, N37.

**Crash windows introducidas.** Ninguna.

**Recovery disponible en ESA MISMA WAVE.** `atribuir_tail` y los clasificadores **son** la base del
recovery; se introducen antes de cualquier producer que pueda dejar cola pendiente.

**Tests exactos.**
- `pytest tests/test_validar_u.py tests/test_clasificadores.py tests/test_atribuir_tail.py tests/test_frontier_objetivo_esperado.py tests/test_ancla_commit.py tests/test_identidad_r1_05.py tests/test_validar_u_matriz_ka.py -v`
- `pytest -q`

**Gate.**
```
pytest -q
ruff check .
mypy src/dm_agent
```
Además, gate de propiedad reforzado del encargo: **las tablas del kernel se reproducen**. Cada fila
de K-A.1/K-A.2 citada por la matriz tiene su aserción en `test_validar_u_matriz_ka.py`.

**Commit sugerido.**
```
feat: validar_U, clasificadores de efecto, atribuir_tail y fold de frontera

Toda la máquina de decisión del kernel, pura y sin producers. Reproduce las
matrices K-A del kernel como tablas ejecutables.

Refs: #R1-05
```
**Rollback / bisectability.** Módulos puros sin consumidor; revertir deja el producto intacto.

---

### W4 — COORDINADOR + PUBLICACIÓN ATÓMICA + RECOVERY + CLEAN-ABORT

**Objetivo.** Implementar el coordinador de unidad completo: `begin_unidad` (BEGIN), publicación de
`U` (CLASE-A/CLASE-B), productores NK4 (contenedor, operación-efecto, suboperación), `marcar`,
`PUBLICAR_EFECTO_APLICADO` **con la coherencia `APPLIED`+frontera en una sola escritura atómica**,
`RECOVER_EFFECT`/`recuperar_unidad` (NK6.1/NK8.3) y **el predicado de aborto limpio NK13**
(`aborto_limpio_permitido`, `storage_limpio_respecto_al_begin`). Fusiona las antiguas W4a+W4b (F4).
**Recovery y clean-abort entran en la MISMA wave que los producers.**

**Precondiciones.** W3.

**Ficheros previstos.**
- `src/dm_agent/estado/coordinador.py` (nuevo):
  - `CoordinadorUnidad` con `begin_unidad(campaña_id, tipo_unidad, *, sesion_predecesora_id,
    sesion_objetivo_id, llamador)` (NK8.2) — construye `U` CLASE-A, `prueba_manifest`,
    `fronteras_iniciales`, `sesion_*_frontier` vía `frontier_objetivo_esperado`, `fase_ejecucion`
    inicial, `effects_enrolled = 0`, testigo si aplica (NK1.4/NK8.5).
  - `ContextoUnidad` (`ctx.tx`): `campaña_id`, `turno_tx_id`, roles de sesión, `preparar_operacion_*`,
    `preparar_suboperacion`, `preparar_transicion`, `preparar_transicion_create`, `marcar` (NK4.6).
  - `publicar_efecto_aplicado(U, efecto, evidencia)` (NK7.3): fsync del artefacto → re-adjudicar →
    construir el snapshot **coherente** (`efecto.estado := APPLIED` **y** la frontera avanzada del fold
    S/N/E en la **misma** snapshot) → publicar en **una** escritura atómica (vía W2a). **Ninguna
    versión de esta función publica `APPLIED` con frontera stale** (N38/C-8).
  - `recover_effect(U, efecto)` (NK6.1) y `recuperar_unidad(c, U)` (NK8.3) — esqueleto con el orden de
    admisión 0.a-0.c; los escalones que dependen del commit entran en W5.
  - `ejecucion_completa(U)` derivada (NK3-bis).
- `src/dm_agent/estado/aborto.py` (nuevo, **F2 — NK13**): `aborto_limpio_permitido(U)` y
  `storage_limpio_respecto_al_begin(U)`, con el **closed set normativo** `{TOOL, CONTROL_CIERRE}`
  (NK13) y consumo de `verificar_testigo` (W2b). Incluye las cláusulas (1)-(5) y la **precedencia
  NORMATIVA REPLAY vs ABORTO LIMPIO**.

**Cambios productivos.** El coordinador **abre y publica** `U`, adjudica/replaya efectos inscritos,
publica `APPLIED`+frontera coherentes y decide el aborto limpio. **Ningún punto de entrada productivo
llama todavía al coordinador** (el bucle sigue usando R0-03 por las tools). Los producers existen y
están test-covered, pero el flujo del producto no los ejercita aún. No hay producer físico productivo
(eso llega en W5/W6/W9).

**Cambios de tests.**
- `tests/test_coordinador_begin.py` (nuevo): BEGIN de las cinco clases (P1-P5), rol de sesión por
  clase, fase inicial, testigo en `TOOL`/`CONTROL_CIERRE`/`CONTROL_BOOTSTRAP`, `M` ausente sólo
  `CONTROL_BOOTSTRAP`.
- `tests/test_coordinador_producers.py` (nuevo): contenedora pura, op-efecto, subop; `effect_seq`
  contiguo; `subop_id == f"{tx}:{seq}"`; publicación atómica; `ctx.tx` presente.
- `tests/test_coordinador_recover_effect.py` (nuevo): `APPLIED` no re-ejecuta; `NOT_APPLIED` replayable
  → replay exacto + re-adjudicación; residuo → clean-abort o `RECOVERY_REQUIRED`; `UNDECIDABLE` →
  `RECOVERY_REQUIRED` cero escrituras.
- `tests/test_coordinador_publicar_aplicado.py` (nuevo): **`APPLIED` + frontera en UNA escritura**
  (efecto físico ya presente + `U` stale ⇒ recovery ⇒ `APPLIED` + frontera/hash finales en una única
  publicación); frontera obsoleta ⇒ `INVALID`; `E` pre-commit no incluye el commit; `N` no toca la
  frontera de `S`. §A57/H3/C13. **Ningún estado intermedio `APPLIED` + frontera stale.**
- `tests/test_coordinador_crash_boundaries.py` (nuevo, **vía el harness externo de W0b**
  `scripts/r1_05/crash_harness.py`, sin `subprocess` directo en `tests/**`): corte antes/después de cada
  escritura atómica de `U` (incluida la publicación de `APPLIED`); adjudicabilidad por prueba;
  `effect_seq` libre reasignado igual; **crash entre efecto físico y publicación ⇒ re-adjudicación
  `APPLIED` sin segundo replay** (NK6.2).
- `tests/test_coordinador_incompleta.py` (nuevo): `CLASE-A` con fase no terminal es **VALID
  RECOVERABLE** (N25/M2); `INVALID` sólo en formas imposibles. §A49.
- **`tests/test_aborto_limpio.py` (nuevo, F2/NK13):** baseline exacto ⇒ clean permitido cuando
  corresponde; **misma longitud con bytes distintos ⇒ NO clean**; truncación ⇒ NO clean; artefacto
  productivo ausente ⇒ NO clean; artefacto productivo nuevo no autorizado ⇒ NO clean; `tipo_unidad` no
  elegible (`NORMAL`/`CONTROL_NUEVA`/`CONTROL_BOOTSTRAP`) ⇒ NO clean; unidad elegible con
  `TestigoStorage` correcto ⇒ clasificación normativa correspondiente; residuo `NOT_APPLIED` ⇒
  elegible sólo con predicado completo; residuo `UNDECIDABLE` ⇒ NO clean. §§A11/A22/A28/A31/A42/A52.

**Invariantes del kernel implementadas.** NK4 (NK4.1-4.4, 4.6), NK6.1, NK6.2, NK7.3 (reglas duras
1-7), NK8.1, NK8.2, NK8.3 (esqueleto), NK8.3bis, NK3-bis, NK3-ter, **NK13 (todo)**, N3, N5, N18,
N19, N24, N25, N26, N27, N38, C-8.

**Crash windows introducidas.** BEGIN, inscripción de efecto, avance de frontera objetivo y replay de
un `NOT_APPLIED` (NK14). **Recovery disponible en la MISMA wave:** `recover_effect` +
`recuperar_unidad` adjudican/replayan lo inscrito; la publicación de `APPLIED` incluye la coherencia
de frontera; el aborto limpio está implementado. El commit todavía no (W5), pero `U` abierta nunca
llega a `PREPARED` sin W5.

**Recovery disponible en ESA MISMA WAVE.** Sí (ver arriba).

**Tests exactos.**
- `pytest tests/test_coordinador_begin.py tests/test_coordinador_producers.py tests/test_coordinador_recover_effect.py tests/test_coordinador_publicar_aplicado.py tests/test_coordinador_crash_boundaries.py tests/test_coordinador_incompleta.py tests/test_aborto_limpio.py -v`
- `pytest -q`

**Gate.**
```
pytest -q
ruff check .
mypy src/dm_agent
```
**Commit sugerido.**
```
feat: coordinador, publicación atómica APPLIED+frontera, recovery y clean-abort

Fusiona coordinator + PUBLICAR_EFECTO_APLICADO (sin estado APPLIED con
frontera stale, N38/C-8) + RECOVER_EFFECT + aborto limpio NK13.
Ningún punto de entrada productivo lo usa todavía.

Refs: #R1-05
```
**Rollback / bisectability.** Módulo nuevo sin llamadas productivas; revertir deja el producto igual.
Sus tests propios se van con él. **El commit es coherente aislado**: no existe un estado intermedio
que publique `APPLIED` sin el fold.

---

### W5 — INTEGRACIÓN R0-03 / COMMIT (+ `turno.confirmar` interna, SIN registro externo)

**Objetivo.** Integrar el commit: `reparar` R0-03 primero, gate de completitud, clasificación de
todos los efectos, cobertura contigua, construcción del `TARGET`, construcción única del `commit_event`,
publicación de la transición CLASE-A→CLASE-B, preflight, despacho `turno.confirmar`, verificación,
`unlink U` último. Incluye `reconciliar_unidad_existente` (NK10) y la tool `turno.confirmar` **como
función interna**, sin registrarla como herramienta externa (eso es W8b).

**Precondiciones.** W4.

**Ficheros previstos.**
- `src/dm_agent/estado/coordinador.py` (ampliar): `PREPARE` (NK9.3), `preflight_commit` (NK9.4),
  `commit` (NK9.2), `recomponer_target` (NK9.5), `derivar_ejes_vivos` (NK9.6), gate de completitud
  (NK6.4), cobertura contigua (NK7.2).
- `src/dm_agent/herramientas/turno.py` (nuevo): tool `turno.confirmar` que delega en
  `GestorTransiciones.guardar_estado` con ≥1 evento; declara `capacidad="INTERNAL"`. **En W5 existe
  como función/clase interna, NO se registra en ningún registro productivo.**
- `src/dm_agent/estado/reconciliacion.py` (nuevo): `reconciliar_unidad_existente` (NK10.2) con su
  matriz J1-J6.

**Cambios productivos.** El commit de una unidad existe y es invocable programáticamente. **El
coordinador llama a `turno.confirmar` directamente (import/instancia), NO vía `RegistroHerramientas`**,
así que la tool **no** entra en `esquemas_disponibles` ni es alcanzable por `/tool`/LLM. El bucle **no**
la registra. `turno.confirmar` **no** está expuesta externamente en este commit (I-W13).

**Cambios de tests.**
- `tests/test_commit_prepare.py` (nuevo): gate de completitud (A/B separadas, §A25); frontera==fold;
  CLASE-A→CLASE-B en una escritura; tres claves inseparables (C3/C7/C14).
- `tests/test_commit_preflight.py` (nuevo): `PREDECESSOR` ⇒ 1 despacho; `COMMIT_PENDIENTE` ⇒ append del
  **mismo** evento (cero reconstrucción); `TARGET` ⇒ cero re-despacho; `INVALID` ⇒ `RECOVERY_REQUIRED`.
  M20/M24/M26/H15.
- `tests/test_commit_target.py` (nuevo): `TARGET` completo (15 campos); coherencia offset↔huella
  (§A56/H2); escena por subop APPLIED (§A24); ejes vivos deterministas (§NK9.6).
- `tests/test_commit_orden.py` (nuevo): orden real `reparar` → clasificar → target → evento → preflight
  → commit → verificar → `unlink`; `unlink U` **último** (N11).
- `tests/test_commit_crash.py` (nuevo, vía el harness externo de W0b, sin `subprocess` directo): M-before-C (`COMMIT_PENDIENTE`), after-C,
  TARGET-before-unlink; equivalencia byte a byte del commit event.
- `tests/test_ancla_commit_integration.py` (nuevo): tras `unlink U`, `verificar_commit_event_confirmado`
  con `M`+`E` solos (§A55).
- `tests/test_reconciliacion.py` (nuevo): J1-J6; `RECONCILIATION-OWNED WRITES = 0`; idempotente.
- **`tests/test_turno_confirmar_no_expuesta.py` (nuevo, I-W13/F1):** la tool `turno.confirmar` existe
  (instanciable e invocable programáticamente por el coordinador) y **no** está registrada en el
  `RegistroHerramientas` del bucle; `nombre_api_a_interno("turno_confirmar")` no resuelve en el
  registro productivo.

**Invariantes del kernel implementadas.** NK6.4, NK7.2, NK9 (todo: NK9.1-NK9.7), NK10, NK1.3 r.1-bis
(integración), NK11.8 (la tool existe pero **no** exponible aún; el gate llega en W8b), N1, N8, N11,
N14 (`M` ausente sólo bootstrap), N16, N37, N38, I-W13.

**Crash windows introducidas.** `PREPARE` (CLASE-A→CLASE-B), commit final (M-before-C, after-C,
TARGET-before-unlink). Recovery en la misma wave: `preflight_commit` + `RECOVER_EFFECT` + clasificación
`PREDECESSOR`/`COMMIT_PENDIENTE`/`TARGET`.

**Tests exactos.**
- `pytest tests/test_commit_prepare.py tests/test_commit_preflight.py tests/test_commit_target.py tests/test_commit_orden.py tests/test_commit_crash.py tests/test_ancla_commit_integration.py tests/test_reconciliacion.py tests/test_turno_confirmar_no_expuesta.py -v`
- `pytest -q`

**Gate.**
```
pytest -q
ruff check .
mypy src/dm_agent
```
**Commit sugerido.**
```
feat: PREPARE/COMMIT de la unidad con preflight y reconciliación (tool interna)

R0-03 primero; CLASE-A→CLASE-B atómica; M-before-C recuperable; U se retira
el último. turno.confirmar existe como función interna pero NO se registra
externamente (el gate llega en W8b).

Refs: #R1-05
```
**Rollback / bisectability.** El commit existe pero no lo invoca el bucle; `turno.confirmar` no está
en ningún registro productivo; revertir deja el producto intacto.

---

### W6 — SESSION / NARRATIVE / EVENT PRODUCERS (producer discipline)

**Objetivo.** Adaptar los writers reales de `S`, `N` y `E` a la disciplina de producer: INTENT
durable con bytes sellados **antes** del efecto, renderer del dueño real, publicación `APPLIED`+frontera
(coherente, W4), y `CREATE_BACKED` de sesión. Sin cambios de comportamiento de producto.

**Precondiciones.** W5.

**Ficheros previstos.**
- `src/dm_agent/persistencia/sesion.py` (ampliar): adapter interno que construye el registro (con
  `timestamp` explícito) y sella bytes; nuevo método/param para escribir **bytes exactos** (o exponer
  el registro construido) sin cambiar la API pública existente. **Sin** romper `_append` (R0-03 lo
  reusa). `crear_sesion_estricta` = la creación real (ya existe como `Sesion.crear`); se le añade el
  path de prueba `CREATE_BACKED` (crear con `id`/bytes dados y `O_EXCL`, sin rama de reapertura).
- `src/dm_agent/memoria/narrativa.py` (ampliar): renderer puro `bytes_de_entrada(entrada)` (compacto) y
  `escribir_bytes_entrada(bytes)`; `registrar_entrada` se conserva.
- `src/dm_agent/estado/coordinador.py` (ampliar): producers de nivel de operación para `S.user`,
  `S.assistant`, `S.tool_call`, `S.tool_result`, `N` (con writer family resuelta) y `CREATE`.
- `src/dm_agent/estado/eventos.py` (ampliar): producción de `EVENT_BACKED` con envolvente completa.

**Cambios productivos.** Los writers de `S`/`N`/`E`/`CREATE` ganan una ruta de producer (INTENT →
efecto → `APPLIED`+frontera). **La ruta productiva del bucle sigue usando el camino antiguo** hasta
W7/W9; W6 introduce y testea los producers aisladamente.

**Cambios de tests.**
- `tests/test_producer_sesion.py` (nuevo): `S.user/assistant` sellados byte-idénticos (espaciado);
  replay exacto; stale `U` ⇒ `NOT_APPLIED` + replay; renderer equivocado ⇒ `CORRUPTION`. §A23.
- `tests/test_producer_narrativa.py` (nuevo): `N` compacto byte-idéntico; `transicion_escena` con
  `tags[1]`; `narrativa.registrar` **rechaza** `transicion_escena` (NK9.5/K1.10).
- `tests/test_producer_evento.py` (nuevo): `EVENT_BACKED` envolvente completa; multi-evento
  todos/ninguno/subconjunto. §A30.
- `tests/test_producer_create.py` (nuevo): `CREATE_BACKED` target planificado ausente ⇒ `NOT_APPLIED`;
  exacto ⇒ `APPLIED` + `ConfirmedPrefix`; cabecera de otra campaña ⇒ `INVALID`; sin `sesion_id` en la
  cabecera. §§A47/A62.
- `tests/test_producer_crash.py` (nuevo, vía el harness externo de W0b, sin `subprocess` directo): corte entre INTENT y efecto en cada stream.

**Invariantes del kernel implementadas.** NK4 (producers de operación), NK6.2, NK7.3, NK8.4
(`CONTROL_NUEVA`/`TOOL` apéndices), NK11.4-ter, N1, N2, N9, N16, N20.

**Crash windows introducidas.** Filas APPEND/CREATE de NK14. Recovery en la misma wave: clasificadores
de W3 + `recover_effect` de W4.

**Tests exactos.**
- `pytest tests/test_producer_sesion.py tests/test_producer_narrativa.py tests/test_producer_evento.py tests/test_producer_create.py tests/test_producer_crash.py -v`
- `pytest -q`

**Gate.**
```
pytest -q
ruff check .
mypy src/dm_agent
```
**Commit sugerido.**
```
feat: producers de S, N, E y CREATE con INTENT durable y renderer del dueño

Presellado byte-idéntico antes del efecto (R1-05-104 permite REPLAYABLE).
Sin cambiar la ruta productiva todavía.

Refs: #R1-05
```
**Rollback / bisectability.** Producers nuevos sin llamada del bucle; revertir deja el producto igual.

---

### W7 — TOOL PLANNING (`LLMToolBatch` + `ToolInvocationPlan`, PLAN≠APPLY)

**Objetivo.** Implementar el batching/planning de tools: `LLMToolBatch` durable antes de la primera
tool call; `ToolInvocationPlan` por invocación antes de su primer efecto; PLAN puro separado de APPLY;
mutabilidad por efectos reales; auditors de **todos** los writer reales (incluidos los writers directos
a `N`).

**Precondiciones.** W6.

**Ficheros previstos.**
- `src/dm_agent/estado/coordinador.py` (ampliar): `publicar_tool_batch`, `planificar_invocacion`,
  `publicar_tool_invocation_plan`, `ejecutar_plan` (aplica efectos), resolución de `tool_batches`/
  `tool_plans` en recovery.
- `src/dm_agent/herramientas/consecuencia.py` (refactor PLAN≠APPLY): separar el cálculo del efecto
  (entrada `N`) de la aplicación; la aplicación pasa por el coordinator cuando hay `ctx.tx`.
- `src/dm_agent/herramientas/exploracion.py` (íd. para `resolver_accion`, `tirada_habilidad`).
- `src/dm_agent/herramientas/escena.py` (íd. para `transicionar`).
- `src/dm_agent/herramientas/narrativa.py` (rechazo de `transicion_escena`, ya en W6).

**Cambios productivos.** Las tools mutantes de dominio y los writers directos a `N` ganan plan durable.
**Todavía sin llamada productiva completa** (la integración al bucle es W9); los planes se testean vía
`ctx.tx` inyectado.

> **Split W7/W9 (clarificación de ownership, NO cambio del kernel).** En W7 viven la extracción
> PLAN≠APPLY de las tools reales (`planificar_consecuencia`, `planificar_exploracion`,
> `planificar_escena`, y `planificar_tirada_habilidad`), su registro en el
> `RegistroPlanificadores` **interno**, y los tests de pureza/determinismo. Los planificadores son
> puros: **ninguna** ejecución de negocio, **ninguna** integración con `agente.py`/`ctx.tx`, y
> **ninguna** exigencia todavía de que todos los call sites productivos usen el coordinator. En W9
> viven la conexión de esos planners al flujo real, `agente.py` con `ctx.tx`/JOIN, el routing del
> APPLY por el coordinator, la migración/eliminación del bypass legacy y la auditoría (AST/runtime)
> de que los writers productivos ya conectados pasan obligatoriamente por plan/coordinator.

**Cambios de tests.**
- `tests/test_tool_planning.py` (nuevo): `LLMToolBatch` antes de la primera call; un plan por
  invocación, append-only; `invocation_id` estable; `model_tool_call_id` conservado. §§A51/A59.
- `tests/test_tool_plan_recovery.py` (nuevo): dominio `APPLIED` + result pendiente ⇒ persiste el
  `S.tool_result` **desde el plan**, cero rerun; dos tool calls, crash antes del plan de la segunda ⇒
  reanuda sin llamar al LLM. §§A51/A60/H6/H7.
- `tests/test_mutabilidad_efectos_reales.py` (nuevo): `modifica=[]` con efecto real ⇒ mutante (§A61).
- `tests/test_auditoria_writers_directos.py` (nuevo): audita por AST que **todos** los writers reales
  (incl. `consecuencia`/`exploracion`/`escena`) pasan por el plan; ningún writer oculto (NK4.7-quater).
- `tests/test_tool_plan_crash.py` (nuevo, vía el harness externo de W0b, sin `subprocess` directo): crash entre calls.

**Invariantes del kernel implementadas.** NK4.7-bis, NK4.7-ter, NK4.7-quater, NK12.2 f-quater, N35, N39,
C-4/C-5/C-6/C-7.

**Crash windows introducidas.** Plan publicado antes del primer efecto físico; crash entre calls.
Recovery en la misma wave: continuación por `effect_seq` desde el plan.

**Tests exactos.**
- `pytest tests/test_tool_planning.py tests/test_tool_plan_recovery.py tests/test_mutabilidad_efectos_reales.py tests/test_auditoria_writers_directos.py tests/test_tool_plan_crash.py -v`
- `pytest -q`

**Gate.**
```
pytest -q
ruff check .
mypy src/dm_agent
```
**Nota:** si alguna tool mutante **real** no puede separarse en PLAN→APPLY sin cambiar su
comportamiento, el kernel ordena `STOP` y reportarlo (NK4.7-bis regla 8). El RECON §1.9 muestra que
las tres son deterministas y planificables; si al implementar aparece el caso, se para y se reporta
(no se inventa una solución ambigua).

**Commit sugerido.**
```
feat: batching y planning de tool calls (LLMToolBatch + ToolInvocationPlan)

Plan por invocación antes de su primer efecto; recovery continúa desde el plan,
nunca re-ejecuta la herramienta.

Refs: #R1-05
```
**Rollback / bisectability.** El plan se ejerce vía `ctx.tx` inyectado; la ruta productiva antigua
sigue hasta W9. Revertir deja el producto igual.

---

### W8a — FASE 0: validación read-only

**Objetivo.** Implementar la **FASE 0 read-only** (NK11.1) que precede a todo `BEGIN` de punto de
entrada externo: parseo, resolución por el mismo registro, validación de `h.schema` (bloque A),
identidad/binding (bloque C) y precondiciones read-only (bloque D), con **cero escrituras** de la
petición nueva. Esta wave **mueve** la antigua W9a **antes** del main loop (F5).

**Precondiciones.** W7. (Es prerequisito del bucle W9.)

**Ficheros previstos.**
- `src/dm_agent/herramientas/validacion_schema.py` (nuevo): `validar_argumentos_herramienta(h, args)`
  puro, dialecto real medido por AST (`type/properties/required/additionalProperties:false/enum/
  minimum/maximum/items`), fail-closed ante keyword desconocido, sin inyectar `default`, sin leer
  disco. Un solo validador autoritativo.
- `src/dm_agent/herramientas/registro.py` (modificar): exponer el validador para FASE 0; resolución
  por el **mismo** registro (bloque A de la frontera FASE 0).

**Cambios productivos.** Validador puro + resolución por registro único. **Sin** gate de capacidad aún
(es W8b).

**Cambios de tests.**
- `tests/test_validacion_schema.py` (nuevo): dialecto recursivo; `integer` no admite `bool` ni `float`
  fraccionario; `enum` por valor; `additionalProperties:false`; keyword desconocido ⇒ error de
  **configuración**; no inyecta `default`; equivalencia de veredicto con el dispatch.
- `tests/test_validacion_schema_fase0.py` (nuevo): el mismo validador en FASE 0 y dispatch.
- `tests/test_auditoria_dialecto_schema.py` (nuevo): audita por AST el inventario de keywords reales
  (0 ocurrencias de los no soportados).
- `tests/test_fase0_readonly.py` (nuevo): una petición inválida (schema) de `/tool` ⇒ cero escrituras
  (cero `U`/`S`/`N`/`E`/`M`/`P`) **antes** del `BEGIN`. §A14.

**Invariantes del kernel implementadas.** NK11.5, NK11.1 (bloque A, FASE 0 read-only).

**Crash windows introducidas.** Ninguna.

**Recovery disponible en ESA MISMA WAVE.** No aplica (puro).

**Tests exactos.**
- `pytest tests/test_validacion_schema.py tests/test_validacion_schema_fase0.py tests/test_auditoria_dialecto_schema.py tests/test_fase0_readonly.py -v`
- `pytest -q`

**Gate.**
```
pytest -q
ruff check .
mypy src/dm_agent
```
**Commit sugerido.**
```
feat: FASE 0 read-only (validador interno de argumentos, dialecto real)

Un único validador autoritativo para FASE 0 y dispatch; una petición inválida
no produce escrituras antes del BEGIN.

Refs: #R1-05
```
**Rollback / bisectability.** Módulo puro y resolución por registro; sin consumidor productivo hasta
W8b/W9.

---

### W8b — FASE 0: capacidad PUBLIC/INTERNAL + binding de campaña + registro gate

**Objetivo.** Cerrar FASE 0 con el gate de capacidad: `capacidad: str = "PUBLIC"` en el `Protocol`
(default que no rompe implementaciones existentes), gate `EXTERNAL` (rechaza `INTERNAL` **antes** del
`BEGIN` y **antes** de `ejecutar`, en los dos vocabularios), `esquemas_disponibles` **omite** `INTERNAL`,
`turno.confirmar` como única tool `INTERNAL`, y binding de campaña (NK11.6). **Aquí, y sólo aquí, se
registra/expone `turno.confirmar` — ya con el gate presente (F1).**

**Precondiciones.** W8a, W5 (tool `turno.confirmar` existe como función interna).

**Ficheros previstos.**
- `src/dm_agent/herramientas/base.py` (modificar): añadir `capacidad: str = "PUBLIC"` con default que
  no rompe a las implementaciones existentes.
- `src/dm_agent/herramientas/registro.py` (modificar): gate `EXTERNAL`, `dispatch_api` con
  `capacidad=EXTERNAL` por defecto, `esquemas_disponibles` omite INTERNAL; `INTERNAL` sólo invocable
  programáticamente.
- `src/dm_agent/herramientas/turno.py` (ampliar): `turno.confirmar` con `capacidad="INTERNAL"`.
- `src/dm_agent/nucleo/binding_campana.py` (nuevo): inyección/retirada de `campaña_id` por familia
  (NK11.6), aserción en FASE 0 y en el despacho.

**Cambios productivos.** Gate de capacidad y binding. **`turno.confirmar` es inalcanzable desde
`/tool` y desde el LLM en el momento en que se registra** (I-W13). La ruta programática interna del
coordinador (W5) sigue funcionando.

**Cambios de tests.**
- `tests/test_capacidad_internal.py` (nuevo): `PUBLIC` visible/invocable; `INTERNAL` **no** aparece en
  `esquemas_disponibles` y **no** es invocable externamente; `turno.confirmar` rechazado desde entrada
  externa (`/tool` y LLM) con cero escrituras (§A15); la llamada **interna** legítima (despacho
  programático `INTERNAL`) sigue funcionando.
- `tests/test_binding_campana.py` (nuevo): `U.campaña_id` es autoridad; mismatch ⇒ `RECHAZO_IDENTIDAD`
  pre-efecto; `sesion_id` ligada; `aventura_id` por pertenencia; read-only fuera de unidad. §A7.

**Invariantes del kernel implementadas.** NK11.1 (capacidad, gate EXTERNAL, bloques B/C/D), NK11.6,
NK11.8, NK11.9, N6, I-W13.

**Crash windows introducidas.** Ninguna nueva.

**Recovery disponible en ESA MISMA WAVE.** No aplica; el gate precede a cualquier efecto.

**Tests exactos.**
- `pytest tests/test_capacidad_internal.py tests/test_binding_campana.py -v`
- `pytest -q`

**Gate.**
```
pytest -q
ruff check .
mypy src/dm_agent
```
**Commit sugerido.**
```
feat: capacidad PUBLIC/INTERNAL, gate EXTERNAL y binding de campaña

turno.confirmar se registra por primera vez, ya con el gate presente: nunca
queda externamente expuesta en un commit intermedio. FASE 0 completa.

Refs: #R1-05
```
**Rollback / bisectability.** Gate y binding; registrar `turno.confirmar` aquí (con el gate) es seguro
aisladamente. Revertir desactiva el gate y retira el registro.

---

### W9 — MAIN LOOP / NORMAL UNIT (integración del turno y control units)

**Objetivo.** Integrar el flujo de turno completo sobre el coordinador y los producers: FASE 0
(ya existente, W8a/W8b), `BEGIN NORMAL`, persistencia de `user`, generación del DM, tools, persistencia
de `assistant`, post-efectos, `COMPLETE`, `PREPARE`/`COMMIT`. Cablear el coordinador al bucle y
registrar `turno.confirmar` **con su gate ya presente (W8b)**. Integrar `CONTROL_NUEVA` y
`CONTROL_CIERRE`. `TOOL` directo (`/tool`).

**Precondiciones.** W8b. (FASE 0 + gate ya disponibles.)

> **Split W7/W9 (clarificación de ownership, NO cambio del kernel).** W9 **conecta** los
> planificadores puros extraídos en W7 al flujo productivo: `agente.py` usa `ctx.tx`/JOIN, el APPLY
> de las tools reales pasa por el coordinator, se migra/elimina el bypass legacy de writers, y se
> añade la auditoría (AST/runtime) de que los writers reales ya conectados pasan por el plan. La
> extracción del cálculo puro y su registro son de W7; el routing productivo y la auditoría final de
> writers son de W9.

> **F-08 — modelo durable multi-batch (repair de arquitectura, autorizado).** Una `U NORMAL` abarca
> **todo** el turno conversacional hasta `S.assistant` y puede contener **0..N** respuestas del LLM con
> `tool_calls`; cada respuesta produce **exactamente un** `LLMToolBatch` durable. El modelo durable es
> `U.tool_batches: list[LLMToolBatch]` **append-only** (orden = posición en la lista); **no** existe el
> campo singular `tool_batch`. Identidad intacta (NK4.7-ter): `batch_id` por `response_identity`,
> `invocation_id` con ordinal **local** por batch; `effect_seq` sigue **global** a la `U`. Recovery de
> un batch durable ya conocido no re-llama al LLM; si el último batch está completo y falta la
> siguiente respuesta del LLM, esa es una **nueva inferencia**, no un replay. Cierra el blocker F-08,
> sin cambiar el orden de waves ni mover W10+.

> **D-W9-03 — APPEND diferido (corrección post-review F1, contrato v2).** La generalización W7 a
> **0..N** efectos heterogéneos introduce el caso de **varios APPEND a `N` en la misma invocación**
> (`sesion.cerrar`/`sesion.cerrar_texto` producen 2). Sólo el **primero** puede inscribir su `INTENT`
> en la publicación; los siguientes anticiparían bytes de un prefijo que aún no existe (NO FUTURE
> PREFIX). Esos quedan como **recetas pre-selladas** en `ToolInvocationPlan.appends_diferidos` (lista
> ordenada por `effect_seq`, contrato durable v2, sin nuevo `version_schema`), y se materializan una a
> una tras quedar `APPLIED` la anterior, con la misma `effect_seq`/writer/target/bytes/prueba/sobre (sin
> recomputar). `efectos_previstos` contiene los `effect_seq` de **TODOS** los efectos de la invocación
> (incl. las recetas diferidas). `validar_U` (NK12.2 f-quater) valida las recetas; `_mismo_plan_semantico`
> las compara completas; `_batch_completo` no declara COMPLETO un batch con una receta pendiente. No es
> una segunda autoridad ni una wave nueva (19 waves, sin wave extra).

**Ficheros previstos.**
- `src/dm_agent/nucleo/bucle.py` (modificar): construir el coordinador; envolver `procesar`/`responder`
  en FASE 0 → BEGIN NORMAL → … → COMMIT; `nueva_sesion` como `CONTROL_NUEVA`; `cerrar_sesion` como
  `CONTROL_CIERRE`; `ejecutar_tool_manual` como `TOOL`; registrar `turno.confirmar` (gate ya presente).
- `src/dm_agent/nucleo/agente.py` (modificar): `responder` recibe `ctx.tx`; cada `ToolCall` es JOIN;
  persiste `user`/`assistant` vía producer; tool calls vía planning (W7).
- `src/dm_agent/estado/coordinador.py` (ampliar): composición de `NORMAL` (NK8.4), cierre de ejecución.

**Cambios productivos.** El turno productivo pasa por `U`, **con FASE 0 y el gate INTERNAL ya en
vigor**. Es la primera wave que **cambia el comportamiento de producto**; va acompañada de la recovery
del turno (W4-W7) que ya sabe manejar cada etapa.

**Cambios de tests.**
- `tests/test_bucle_normal_unit.py` (nuevo): turno completo arranca FASE 0 → BEGIN → COMMIT; `M` avanza
  `turno`; fronteras medidas; `escena_actual`.
- `tests/test_bucle_tool_unit.py` (nuevo): `/tool` abre `TOOL` siempre (mute o no); apéndices
  `tool_call`/`tool_result`; COMMIT con `turno_base`; FASE 0 valida el schema antes del BEGIN.
- `tests/test_bucle_control_nueva.py` (nuevo): crea sesión objetivo; `M.sesion_id` = objetivo; frontera
  medida. §A4/A19.
- `tests/test_bucle_control_cierre.py` (nuevo): 2 entradas `N` + resumidor; `turno_base`.
- `tests/test_bucle_crash_stages.py` (nuevo, vía el harness externo de W0b, sin `subprocess` directo): **kill tras cada etapa lógica** (FASE 0,
  BEGIN, user persistido, DM generation, cada tool, assistant persistido, COMPLETE, PREPARE, commit,
  unlink) ⇒ recuperación determinista; `NORMAL` con `S.user` y sin `S.assistant` ⇒ fase `PRODUCIENDO`,
  **no** COMMIT. §A25/A37/M2.
- `tests/test_bucle_reanudacion.py` (nuevo): reanudar entre etapas; fase durable permite continuar.
- `tests/test_bucle_turno_confirmar_interno.py` (nuevo): en el bucle integrado, el COMMIT usa la vía
  programática `INTERNAL`; `turno.confirmar` sigue inaccesible desde `/tool`/LLM (I-W13).

**Invariantes del kernel implementadas.** NK8.4 (`NORMAL`/`TOOL`/`CONTROL_NUEVA`/`CONTROL_CIERRE`),
NK3-bis, NK3-ter, NK6.4, N5, N9, N19, N25, N26, I-W13.

**Crash windows introducidas.** Todas las del turno. Recovery: la de W4-W7 + continuación por fase.

**Tests exactos.**
- `pytest tests/test_bucle_normal_unit.py tests/test_bucle_tool_unit.py tests/test_bucle_control_nueva.py tests/test_bucle_control_cierre.py tests/test_bucle_crash_stages.py tests/test_bucle_reanudacion.py tests/test_bucle_turno_confirmar_interno.py -v`
- `pytest -q` (suite íntegra: esta wave toca el bucle y puede romper tests existentes; arreglarlos es
  **parte de la wave**)

**Gate.**
```
pytest -q
ruff check .
mypy src/dm_agent
```
**Commit sugerido.**
```
feat: integra el turno productivo (NORMAL/TOOL/CONTROL_*) sobre el coordinador

Primera wave que cambia comportamiento de producto; FASE 0 y el gate INTERNAL
ya están en vigor. El crash de cada etapa tiene recuperación determinista.

Refs: #R1-05
```
**Rollback / bisectability.** Es un cambio de comportamiento: bisectable pero no "inocuo". El commit
deja la suite verde y el producto coherente (con FASE 0 y gate ya presentes); el rollback revierte al
turno pre-R1-05 (que sigue verde por W0a-W8b).

---

### W10 — BITÁCORA / PROYECCIÓN DERIVADA

**Objetivo.** `bitacora.md` como proyección pura de `N` confirmado: `regenerar_bitacora`,
detección de stale/ausente, regeneración atómica, idempotencia. Sin autoridad. **Se entrega ANTES del
startup (W11)** para que el escalón 8 de la precedencia pueda usarla sin referencia a helper futuro
(F3).

**Precondiciones.** W9.

**Ficheros previstos.**
- `src/dm_agent/memoria/bitacora_proyeccion.py` (nuevo): `regenerar_bitacora(campaña_id)` (función pura
  de `N` confirmado, renderer del dueño `_seccion_markdown`), `bitacora_divergente(campaña_id)`,
  regeneración atómica (tmp + fsync + replace + fsync dir).

**Cambios productivos.** Regeneración determinista de la proyección. **No** contiene aún el hook de
startup (ese es W11; el hook sólo invoca este módulo ya existente).

**Cambios de tests.**
- `tests/test_bitacora_proyeccion.py` (nuevo): determinismo (2× ⇒ bytes idénticos); stale/ausente ⇒
  regenera; no altera clasificaciones (§A35); `N` manda. §A35/M30.
- `tests/test_bitacora_crash.py` (nuevo, vía el harness externo de W0b, sin `subprocess` directo): crash alrededor de la regeneración; el siguiente
  arranque la detecta y regenera.

**Invariantes del kernel implementadas.** NK8.4bis, N29.

**Crash windows introducidas.** Fila "bitácora" de NK14. Recovery: el siguiente arranque regenera.

**Recovery disponible en ESA MISMA WAVE.** Sí: la regeneración es función pura de `N` confirmado y es
idempotente.

**Tests exactos.**
- `pytest tests/test_bitacora_proyeccion.py tests/test_bitacora_crash.py -v`
- `pytest -q`

**Gate.**
```
pytest -q
ruff check .
mypy src/dm_agent
```
**Commit sugerido.**
```
feat: bitacora.md como proyección derivada y regenerable de N confirmado

No es autoridad ni fuente de contexto; se reconstruye y se detecta stale.
Disponible antes del startup, que sólo engancha el módulo existente.

Refs: #R1-05
```
**Rollback / bisectability.** Funcionalidad aislada; revertir deja `bitacora.md` como hoy. Coherente
aislada (no depende del startup).

---

### W11 — STARTUP / RECONCILIACIÓN (precedencia única) + BOOTSTRAP

**Objetivo.** Integrar la precedencia única de arranque (NK11.2-bis) en el borde —R0-03 repair →
validación estricta → verificación de prefijo → reconciliación de CREATE/targets → atribución de colas
→ adjudicación de efectos → continuación de fase → **reparación de proyección (`bitacora.md`, ya
existente de W10)** → FASE 0 → BEGIN— y `CONTROL_BOOTSTRAP` por campaña objetivo.

**Precondiciones.** W10 (bitácora disponible).

**Ficheros previstos.**
- `src/dm_agent/nucleo/arranque.py` (nuevo): `admitir_unidad` (NK11.2), `recuperar_unidad` (NK8.3)
  con los escalones 0.a-0.c y 1-6 en el orden único, **más el escalón 8 que invoca
  `regenerar_bitacora` (W10)**.
- `src/dm_agent/nucleo/bucle.py` (modificar): `_reparar_arranque` ampliado a la precedencia completa;
  bootstrap cuando `M` ausente y storage clase A; delegación R1-06 cuando clase B.
- `src/dm_agent/estado/coordinador.py` (ampliar): `RECUPERAR_BOOTSTRAP_CLASE_A` (NK11.3 O1-O8).

**Cambios productivos.** El arranque ejecuta la precedencia única; el bootstrap es por campaña; el
escalón 8 usa `regenerar_bitacora` **ya existente** (W10).

**Cambios de tests.**
- `tests/test_arranque_precedencia.py` (nuevo): precedencia exacta; `bitacora.md` **sólo** en el
  escalón 8; `U` presente ⇒ recuperar primero, luego FASE 0; `/tool` inválido con `U` pendiente ⇒
  recupera y luego rechaza con cero escrituras atribuibles (§A44).
- `tests/test_bootstrap.py` (nuevo): P1-P8; bootstrap por campaña con otras campañas/sesiones
  (§§A43/A50/K12/M31); `M` ausente sin `U` ⇒ clase B ⇒ `DELEGADO_R1_06`; clase A ⇒ bootstrap.
- `tests/test_bootstrap_abort.py` (nuevo): bootstrap abortado antes de crear la sesión; re-BEGIN; testigo
  no se rompe a sí mismo.
- `tests/test_arranque_crash.py` (nuevo, vía el harness externo de W0b, sin `subprocess` directo): crash en cada escalón.

**Invariantes del kernel implementadas.** NK11.2, NK11.2-bis (incl. escalón 8), NK11.3, NK8.3
(completo), NK14 (bootstrap), N14, N22, N32.

**Crash windows introducidas.** Bootstrap y reparación de proyección. Recovery:
`RECUPERAR_BOOTSTRAP_CLASE_A` + `preflight` + `regenerar_bitacora` (W10).

**Tests exactos.**
- `pytest tests/test_arranque_precedencia.py tests/test_bootstrap.py tests/test_bootstrap_abort.py tests/test_arranque_crash.py -v`
- `pytest -q`

**Gate.**
```
pytest -q
ruff check .
mypy src/dm_agent
```
**Commit sugerido.**
```
feat: precedencia única de arranque y bootstrap por campaña objetivo

R0-03 primero, luego validación estricta, prefijo, reconciliación de CREATE,
atribución, adjudicación, continuación y reparación de proyección (bitácora ya
existente); FASE 0 al final.

Refs: #R1-05
```
**Rollback / bisectability.** Cambia el arranque; la suite verde; revertir restaura el arranque
R0-03/R1-04 (verde hasta W10).

---

### W12 — PRODUCT GUARDS / ESCAPE HATCHES

**Objetivo.** Cerrar las vías no permitidas, **sólo después** de que el nuevo camino productivo
(W9 main loop + W8b gate) esté funcional: `transiciones=None` en el borde productivo (prohibido),
`INTERNAL` no invocable externamente (reafirmación), ningún efecto fuera del coordinator, AST guard
del camino directo.

**Precondiciones.** W11. (El nuevo path funcional ya existe; los guards no rompen producto.)

**Ficheros previstos.**
- `src/dm_agent/nucleo/bucle.py` (modificar): el borde construye **siempre** el conmutador y lo reparte
  una vez; aserción de que las factories de `nucleo/` reciben conmutador y `ctx.tx`.
- `tests/test_auditoria_rutas_mutacion.py` (ampliar): regla nueva que prohíbe que los módulos de
  `nucleo/` construyan adaptadores con `transiciones=None`.
- `tests/test_auditoria_guards_r1_05.py` (nuevo): AST sobre efectos fuera del coordinator; capability.

**Cambios productivos.** Guards y cableado forzado.

**Cambios de tests.** Los anteriores + casos negativos/positivos de las reglas nuevas.

**Invariantes del kernel implementadas.** NK4.8, NK11.1 (prohibición), N2, N3.

**Crash windows introducidas.** Ninguna.

**Recovery disponible en ESA MISMA WAVE.** No aplica.

**Tests exactos.**
- `pytest tests/test_auditoria_rutas_mutacion.py tests/test_auditoria_guards_r1_05.py -v`
- `pytest -q`

**Gate.**
```
pytest -q
ruff check .
mypy src/dm_agent
```
**Commit sugerido.**
```
feat: guards productivos contra el camino directo y la invocación externa INTERNAL

El borde cablea el conmutador siempre; sin efectos fuera del coordinador.
Se cierran los escapes tras disponer del camino nuevo funcional.

Refs: #R1-05
```
**Rollback / bisectability.** Guards; revertir reabre las vías (no rompe suite). Coherente porque el
camino nuevo ya existe (W9/W8b).

---

### W13 — END-TO-END CRASH MATRIX

**Objetivo.** Matriz end-to-end de crash con proceso real/hard-kill, cubriendo las filas de NK14.
Sin mocks donde el filesystem real sea la propiedad bajo test. **Reutiliza el MISMO harness externo
de W0b** (`scripts/r1_05/crash_harness.py`): **no** se crea un segundo harness, y los tests de
`tests/**` **no** usan `subprocess` directo (I-3 intacta).

**Precondiciones.** W12.

**Ficheros previstos.**
- `tests/test_e2e_crash_matrix.py` (nuevo): matriz mínima exigida por el kernel y el encargo:
  NORMAL en cada fase; **exact physical APPEND then crash**; CREATE; dos tool calls; domain
  mutation/result pending; PREPARE; M-before-C; after-C; TARGET-before-unlink; cross-campaign
  rejection; corrupted prefix; unexplained tail; clean-abort; bootstrap con otra campaña existente.
  Consume `scripts.r1_05.crash_harness` por import.

**Cambios productivos.** Ninguno (sólo tests).

**Cambios de tests.** Sí, la matriz.

**Invariantes del kernel implementadas.** Verifica NK14 completo, N10, N15, N16, N25, N31, N37, N38,
NK13. **Preserva I-3.**

**Crash windows introducidas.** Se **verifican** las ya introducidas.

**Recovery disponible en ESA MISMA WAVE.** Ya existe; la matriz lo comprueba.

**Tests exactos.**
- `pytest tests/test_e2e_crash_matrix.py -v -x`
- `pytest -q`

**Gate.**
```
pytest -q
ruff check .
mypy src/dm_agent
python scripts/check_linea_base.py
```
**Commit sugerido.**
```
test: matriz end-to-end de crash/recovery con proceso real (NK14)

Verifica cada frontera atómica del kernel con terminación real del proceso,
reutilizando el harness externo de W0b (sin subprocess en tests/**, I-3).

Refs: #R1-05
```
**Rollback / bisectability.** Test-only.

---

### W14 — CONFORMANCE / DOCS

**Objetivo.** Mapear cada criterio de aceptación A1-A63 del kernel a un test concreto; actualizar
docs estrictamente necesarias; full suite. **No features nuevas.**

**Precondiciones.** W13.

**Ficheros previstos.**
- `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (este PLAN, actualizar con la matriz de
  conformidad al cerrar).
- `docs/ARQUITECTURA.md` (modificar): retirar el `checkpoint.json` aspiracional revocado (K0.4) y
  documentar `M`/`U`; añadir el mapa SPEC→código.
- `doc/specs/2026-09-22-r1-05-kernel-normativo.md` **no se toca** (kernel cerrado).
- `tests/test_conformance_r1_05.py` (nuevo): matriz A1-A63 → test (`pytest.mark.parametrize` con el id
  del criterio y el nodeid del test que lo cubre), con un test que aserta que **todos** los criterios
  tienen cobertura.

**Cambios productivos.** Ninguno.

**Cambios de tests.** Matriz de conformidad.

**Invariantes del kernel implementadas.** Verificación de NK15 (A1-A63).

**Crash windows introducidas.** Ninguna.

**Recovery disponible en ESA MISMA WAVE.** No aplica.

**Tests exactos.**
- `pytest tests/test_conformance_r1_05.py -v`
- `pytest -q`

**Gate.**
```
pytest -q
ruff check .
mypy src/dm_agent
python scripts/check_perfil.py
python scripts/check_linea_base.py
```
**Commit sugerido.**
```
docs: cierra R1-05 con matriz de conformidad A1-A63 y ARQUITECTURA actualizada

Refs: #R1-05
```
**Rollback / bisectability.** Sin features; revertir no cambia producto.

---

## 7. Gates por wave

Resumen (comandos reales; verificado en `Makefile`/`pyproject.toml`):

| wave | suite | lint | tipos | extra |
|---|---|---|---|---|
| W0a-W0b | `pytest -q` | `ruff check .` | — | harness selfcheck |
| W1a-W3 | `pytest -q` | `ruff check .` | `mypy src/dm_agent` | matrices K-A |
| W4-W12 | `pytest -q` | `ruff check .` | `mypy src/dm_agent` | crash vía harness externo (W0b) |
| W13 | `pytest -q` | `ruff check .` | `mypy src/dm_agent` | `-x` matriz |
| W14 | `pytest -q` | `ruff check .` | `mypy src/dm_agent` | `check_perfil`, `check_linea_base` |

**Política (AGENTS §4):** ninguna wave se cierra sin `pytest` verde y `ruff check` limpio en su HEAD.
`ruff format --check` **no** es gate (baseline ya lo incumple en 32 ficheros); no se "arregla de paso".
`filterwarnings=["error"]` es un gate implícito: un warning nuevo es rojo.

**Baseline failure:** ninguno que bloquee. Documentado en §3.

## 8. Crash/recovery test strategy

Cinco niveles, del más puro al más real:

1. **unit/pure** (`tests/test_*_schema.py`, `test_validar_u.py`, `test_clasificadores.py`,
   `test_atribuir_tail.py`, `test_aborto_limpio.py`): representación y validación sin disco.
2. **filesystem real** (`tests/test_io_durable.py`, `test_inventario_testigo.py`,
   `test_validacion_estricta_*.py`, `test_bitacora_proyeccion.py`): `tmp_path`, bytes reales,
   `sha256` de prefijo, comparación exacta.
3. **integration** (`tests/test_coordinador_*.py`, `test_commit_*.py`, `test_bucle_*.py`,
   `test_producer_*.py`): coordinador + R0-03 + writers reales sobre `tmp_path`.
4. **proceso real / hard-kill** (`tests/test_*_crash*.py`, `test_e2e_crash_matrix.py`): proceso hijo que
   corta (`os._exit`/`SIGKILL`) en un punto marcado; se mide el **disco** resultante (bytes, `.tmp`
   residuales, exclusividad, orden de `fsync` con spy en el hijo). Es el nivel que demuestra
   bytes/fsync/publicación ante terminación abrupta; no se sustituye con mocks. **La orquestación de
   procesos vive en `scripts/r1_05/crash_harness.py` (W0b), FUERA de `tests/**`**; los tests de
   `tests/**` la **consumen** por import y **no** usan `subprocess` directo (I-3 intacta).
5. **end-to-end product smoke** (`tests/test_bucle_*.py`, `test_e2e_crash_matrix.py`): turno completo,
   arranque, bootstrap.

**Mocks:** se usan para el modelo de fallo por **excepción** (monkeypatch, como R0-03) y para spies de
`fsync`/`os.link`; **no** para demostrar propiedades físicas que requieren proceso real.

## 9. Integration strategy

- El coordinador se introduce **sin llamada productiva** (W4-W7) y se integra al bucle en **W9**.
  Antes de W9, W4-W7 viven con tests propios sobre `ctx.tx` inyectado.
- **FASE 0 (W8a) y capacidad/binding (W8b) preceden al bucle (W9)**; el gate existe **antes** de que
  `turno.confirmar` se registre.
- **`turno.confirmar` existe como función interna desde W5** (import/instancia del coordinador) y
  **no** se registra en ningún registro productivo hasta W8b, donde ya existe el gate `EXTERNAL`
  (I-W13).
- La **bitácora (W10) precede al startup (W11)**; el escalón 8 invoca un módulo ya existente.
- R0-03 se reutiliza byte a byte (K0.6); no se modifica su protocolo `P`.
- La suite existente (2035 tests) debe seguir verde en cada wave; W9 y W11 (que cambian bucle/arranque)
  pueden requerir actualizar tests existentes, lo que se hace **dentro** de la wave con justificación.

## 10. Fuera de alcance / handoff R1-06

R1-05 **detecta / preserva evidencia / fail-closed / delega**, **nunca migra productivamente**:

- **Migración de `storage/` real** (4 campañas legacy sin `meta.json`): R1-06.
- **`M` v1 migrado con fronteras `null`** (caso B): R1-05 devuelve `RECOVERY_REQUIRED` /
  `RECHAZADO(legado)` sin tocar nada (NK10.1, NK14.1). El migrador `001_*` de R1-05 sólo fija la
  **forma** de los campos (W1a).
- **Startup repair general de campañas históricas ambiguas**: R1-05 no inventa pruebas de unidad ni
  fabrica fronteras legadas (NK10.1).
- **Transformación de schemas legados** (v1→v2 productivo, retirada del fallback `Sesion.ultima`):
  R1-06.
- **Consumo de backups/evidence de repair**: R1-06.
- **UX de reanudación**, **capítulos estructurados (R2)**, **UX R9**, **concurrencia multi-proceso**.

`M` ausente con storage clase B ⇒ `DELEGADO_R1_06` / `BOOTSTRAP_DELEGADO_A_R1_06` con el inventario
**medido**, cero escrituras, cero llamadas al modelo (NK11.3). **`scripts/migraciones/001_*` se mantiene
exactamente en el boundary verificado por el Sol review: NK14.1 lo manda en R1-05 en forma, con cero
migración de storage real; la migración productiva legacy es R1-06.**

## 11. Final conformance

Cierre de R1-05 (W14): cada criterio **A1-A63** del kernel `NK15` mapeado a un test concreto en
`tests/test_conformance_r1_05.py`; un test garantiza que **ningún** criterio queda sin cobertura.
Estado del arte al cerrar: suite verde, lint limpio, tipos limpios, `check_linea_base` sin re-anclar,
`mypy` limpio.

### 11.1 Matriz de conformidad de cierre (W14)

Verificada por `tests/test_conformance_r1_05.py` (el propio módulo asegura que el mapa es exactamente
A1-A63, que cada criterio tiene un test existente y que ningún nodeid está duplicado). La columna
«tests que lo cubren» referencia nodeids reales de la suite; la justificación de equivalencias
semánticas vive en `.scratch/r1-05-impl/w14/TRACEABILITY-R1-05.md`.

| criterio | requisito (NK15) | tests que lo cubren |
|---|---|---|
| **A1** | crear/elegir campaña y arrancar admite NORMAL/TOOL con M v2 válido | `tests/test_arranque_producto_e2e.py::test_f3_fresh_bootstrap_then_w9_turn`<br>`tests/test_bucle_normal_unit.py::test_procesar_rutea_a_turno_durable_cuando_disponible`<br>`tests/test_bucle_tool_unit.py::test_tool_abre_unidad_y_commitea_sin_avanzar_turno` |
| **A2** | continuación exacta: M == TARGET con fronteras medidas (round-trip por clase) | `tests/test_commit_target.py::test_target_es_estado_partida_completo`<br>`tests/test_commit_target.py::test_commit_event_datos_igual_a_target_campo_a_campo`<br>`tests/test_reconciliacion.py::test_commit_canonico_de_la_clase` |
| **A3** | unidad TOOL directa: abre y cierra exactamente una vez | `tests/test_bucle_tool_unit.py::test_tool_abre_unidad_y_commitea_sin_avanzar_turno`<br>`tests/test_bucle_normal_unit.py::test_begin_externo_unico_por_turno` |
| **A4** | CONTROL_NUEVA crea la sesión objetivo y deja M.sesion_id y frontera medidas | `tests/test_bucle_control_nueva.py::test_control_nueva_crea_sesion_objetivo`<br>`tests/test_bucle_producto_e2e.py::test_e2e_control_nueva_durable` |
| **A5** | bootstrap sólo con storage nuevo; con historia ⇒ BOOTSTRAP_DELEGADO_A_R1_06 | `tests/test_arranque_precedencia.py::test_m_ausente_clase_b_delegado`<br>`tests/test_bootstrap.py::test_clase_b_no_bootstrapea`<br>`tests/test_clasificacion_storage.py::test_storage_nuevo_verdadero` |
| **A6** | crash alrededor de cada frontera atómica NK14 ⇒ acción determinista | `tests/test_e2e_crash_matrix.py::test_w13_n1_normal_s_pre_effect`<br>`tests/test_e2e_crash_matrix.py::test_w13_r1_second_restart_idempotente`<br>`tests/test_io_durable_crash.py::test_dos_crashes_consecutivos_no_comparten_estado` |
| **A7** | rechazo cross-campaña: cero escrituras, sin redirección por ruta del llamador | `tests/test_binding_campana.py::test_cross_campana_fail_closed`<br>`tests/test_e2e_crash_matrix.py::test_w13_f3_cross_campaign_no_contamination`<br>`tests/test_validar_u.py::test_campana_distinta_invalid` |
| **A8** | validación estricta a EOF: cada detector de NK11.4 con su fixture negativa | `tests/test_validacion_estricta_eventos.py::test_linea_truncada_al_eof`<br>`tests/test_validacion_estricta_sesion.py::test_frontera_mayor_bytes_extra_medida`<br>`tests/test_validacion_estricta_narrativa.py::test_no_entrada_campo_extra` |
| **A9** | sin efectos duplicados: ningún APPLIED se re-ejecuta; replay no duplica | `tests/test_coordinador_recover_effect.py::test_recover_applied_no_reejecuta`<br>`tests/test_commit_crash.py::test_ningun_punto_duplica_el_commit_event`<br>`tests/test_producer_crash.py::test_crash_efecto_antes_recovery_no_duplica` |
| **A10** | sin commit parcial: con un efecto no-APPLIED no se escribe M | `tests/test_commit_prepare.py::test_efecto_no_aplicado_no_hay_prepare`<br>`tests/test_commit_gates.py::test_c2_a_normal_sin_cierre_no_commitea` |
| **A11** | residuo R1-05-104 determinista: declarar, no replayar, aborto o RECOVERY_REQUIRED | `tests/test_aborto_limpio.py::test_residuo_not_applied_elegible_con_predicado_completo`<br>`tests/test_aborto_limpio.py::test_residuo_undecidable_no_elegible`<br>`tests/test_coordinador_recover_effect.py::test_recover_residuo_not_applied_aborta_limpio_si_elegible` |
| **A12** | U discriminada: BEGIN omite las tres claves; parcial/null ⇒ INVALID | `tests/test_turno_pendiente_schema.py::test_clase_a_omite_las_tres_claves_en_serializacion`<br>`tests/test_turno_pendiente_schema.py::test_clase_b_parcial_es_invalida`<br>`tests/test_turno_pendiente_schema.py::test_claves_de_preparacion_con_null_explicito_es_presencia` |
| **A13** | round-trip de CLASE-A con nullable legítimos a null valida e iguala | `tests/test_turno_pendiente_schema.py::test_round_trip_clase_a_con_nullable_legitimos`<br>`tests/test_validar_u.py::test_u_normal_valida_clase_a` |
| **A14** | ninguna petición inválida de FASE 0 produce escrituras | `tests/test_fase0_readonly.py::test_fase0_validos_e_invalidos_cero_escrituras`<br>`tests/test_bucle_tool_unit.py::test_tool_schema_invalido_rechazado_pre_begin` |
| **A15** | ninguna tool INTERNAL es alcanzable desde /tool ni desde el LLM | `tests/test_capacidad_internal.py::test_dispatch_api_externo_rechaza_internal`<br>`tests/test_bucle_turno_confirmar_interno.py::test_turno_confirmar_no_expuesta_al_llm`<br>`tests/test_turno_confirmar_no_expuesta.py::test_registro_productivo_rechaza_turno_confirmar_externo` |
| **A16** | cardinalidad de U ≤ 1 por campaña (O_EXCL / segundo BEGIN rechazado) | `tests/test_coordinador_begin.py::test_segundo_begin_externo_rechazado`<br>`tests/test_coordinador_begin.py::test_begin_no_sobrescribe_pending_concurrente` |
| **A17** | operación contenedora pura construible y válida sin prueba inventada | `tests/test_coordinador_producers.py::test_contenedora_pura_no_incrementa_effects_enrolled`<br>`tests/test_operacion_suboperacion.py::test_operacion_contenedora_pura_es_valida` |
| **A18** | subop CREATE_BACKED con forma serializada real, productor normativo y round-trip | `tests/test_coordinador_producers.py::test_preparar_transicion_create_es_create_backed`<br>`tests/test_operacion_suboperacion.py::test_suboperacion_con_efecto_real_es_valida` |
| **A19** | la frontera objetivo de CONTROL_NUEVA es la del stream objetivo, no la predecesora | `tests/test_bucle_control_nueva.py::test_control_nueva_crea_sesion_objetivo`<br>`tests/test_validar_u.py::test_control_nueva_frontera_antes_de_create_invalid`<br>`tests/test_coordinador_begin.py::test_begin_normal_frontera_objetivo_presente` |
| **A20** | PREPARE rechaza un efecto INTENT/NOT_APPLIED/UNDECIDABLE | `tests/test_commit_prepare.py::test_efecto_no_aplicado_no_hay_prepare`<br>`tests/test_commit_gates.py::test_c2_b_reconciliation_sin_cierre_no_reconcilia` |
| **A21** | la reconciliación de una U existente vuelve al ciclo normal | `tests/test_reconciliacion.py::test_j1_reconcilia_unidad_que_cerro_su_efecto`<br>`tests/test_reconciliacion.py::test_j3_idempotente_rechaza_ya_reconciliado` |
| **A22** | aborto limpio determinista: mismo disco ⇒ una sola acción | `tests/test_aborto_limpio.py::test_storage_limpio_con_testigo_identico`<br>`tests/test_aborto_limpio.py::test_storage_no_limpio_misma_longitud_distintos_bytes`<br>`tests/test_coordinador_stale_binding.py::test_clean_abort_stale_no_borra_u_vigente` |
| **A23** | APPEND_BACKED sellado con el renderer del dueño real (S espaciado / N compacto) | `tests/test_producer_sesion.py::test_s_bytes_sellados_identicos_al_renderer_del_dueno`<br>`tests/test_producer_narrativa.py::test_n_bytes_sellados_identicos_al_renderer`<br>`tests/test_producer_sesion.py::test_s_renderer_equivocado_binding_roto_fail_closed` |
| **A24** | una unidad sin suboperaciones produce un TARGET válido | `tests/test_commit_target.py::test_ejes_vivos_escena_predecesora_sin_subops` |
| **A25** | sin commit parcial por composición incompleta (S.user APPLIED y fase != COMPLETA) | `tests/test_commit_gates.py::test_c2_a_normal_sin_cierre_no_commitea`<br>`tests/test_commit_prepare.py::test_fase_no_completa_no_hay_prepare` |
| **A26** | frontera objetivo = fold; frontera obsoleta con APPLIED que exige F+n ⇒ INVALID | `tests/test_frontier_objetivo_esperado.py::test_fold_avanza_con_append_aplicado`<br>`tests/test_validar_u_matriz_ka.py::test_c13_frontera_obsoleta_invalid`<br>`tests/test_coordinador_publicar_aplicado.py::test_publicacion_aplicada_avanza_frontera_en_la_misma_escritura` |
| **A27** | prueba y replay hablan del mismo target; prueba en A y sobre en B ⇒ INVALID | `tests/test_validar_u.py::test_sobre_target_distinto_de_prueba_invalid`<br>`tests/test_validar_u_matriz_ka.py::test_c9_prueba_en_a_sobre_en_b_invalid` |
| **A28** | residuo 104 determinista: sin crecimiento NOT_APPLIED; con crecimiento UNDECIDABLE | `tests/test_clasificadores.py::test_residuo_sin_crecimiento_no_aplicado`<br>`tests/test_clasificadores.py::test_residuo_crecimiento_undecidable`<br>`tests/test_aborto_limpio.py::test_residuo_undecidable_no_elegible` |
| **A29** | validación estricta antes de la recuperación: E con línea corrupta ⇒ fail closed | `tests/test_arranque_precedencia.py::test_estructura_rota_fail_closed`<br>`tests/test_validacion_estricta_eventos.py::test_json_invalido_en_medio` |
| **A30** | multi-evento: todos ⇒ APPLIED; ausentes ⇒ NOT_APPLIED; subconjunto ⇒ UNDECIDABLE | `tests/test_producer_evento.py::test_evento_todos_presentes_publica_aplicado`<br>`tests/test_producer_evento.py::test_evento_ninguno_presente_replaya_todos`<br>`tests/test_producer_evento.py::test_evento_subconjunto_es_undecidable` |
| **A31** | aborto limpio EXACTO: igual longitud/distinto hash no es limpio | `tests/test_aborto_limpio.py::test_storage_no_limpio_misma_longitud_distintos_bytes`<br>`tests/test_inventario_testigo.py::test_testigo_misma_longitud_distinto_sha256_roto` |
| **A32** | namespace estable: literal 7db4c14c-46af-5b81-a577-b220010a624c en código | `tests/test_identidad_r1_05.py::test_namespace_literal_del_kernel`<br>`tests/test_identidad_r1_05.py::test_commit_event_id_formula` |
| **A33** | binding de campaña: campaña distinta en el sobre/U ⇒ INVALID, cero escrituras | `tests/test_validar_u.py::test_campana_distinta_invalid`<br>`tests/test_producer_sesion.py::test_s_renderer_equivocado_binding_roto_fail_closed` |
| **A34** | contexto reconstruido con campos existentes: escena APPLIED aparece en el contexto | `tests/test_bucle_normal_unit.py::test_a34_escena_aplicada_aparece_en_contexto`<br>`tests/test_bucle_normal_unit.py::test_a34_escena_intent_only_no_aparece_en_contexto`<br>`tests/test_scene_durable_ownership.py::test_escena_transicionar_inscribe_subop_semantica`<br>`tests/test_scene_durable_ownership.py::test_escena_target_solo_avanza_con_applied`<br>`tests/test_scene_durable_ownership.py::test_commit_materializa_m_escena_actual` |
| **A35** | bitácora proyectada/regenerada determinista y sin alterar clasificaciones | `tests/test_bitacora_proyeccion.py::test_regenerar_idempotente_bytes_y_cero_replace`<br>`tests/test_bitacora_proyeccion.py::test_render_determinista_mismo_input_mismos_bytes` |
| **A36** | progreso durable, no un booleano: fase_ejecucion es el único observable | `tests/test_validar_u.py::test_ejecucion_completa_derivada`<br>`tests/test_turno_pendiente_schema.py::test_no_existe_campo_booleano_de_completitud`<br>`tests/test_validar_u.py::test_no_existe_campo_booleano_de_completitud` |
| **A37** | toda unidad incompleta tiene trabajo siguiente derivado de fase_ejecucion | `tests/test_coordinador_incompleta.py::test_clase_a_fase_no_terminal_es_valida_y_recuperable`<br>`tests/test_coordinador_incompleta.py::test_clase_a_produciendo_es_recuperable` |
| **A38** | orden TOTAL de efectos: effect_seq duplicado/hueco/desincronizado ⇒ INVALID | `tests/test_coordinador_producers.py::test_effect_seq_contiguo_entre_varias_inscripciones`<br>`tests/test_turno_pendiente_schema.py::test_effect_seq_duplicado_se_rechaza`<br>`tests/test_tool_multi_batch.py::test_dos_batches_append_only_y_effect_seq_global` |
| **A39** | validación estructural ≠ adjudicación: cola exacta/divergente/rota | `tests/test_atribuir_tail.py::test_ventana_correcta_mas_extra_inexplicado_undecidable`<br>`tests/test_validacion_estricta_sesion.py::test_frontera_mayor_bytes_extra_medida`<br>`tests/test_arranque_precedencia.py::test_estructura_rota_fail_closed` |
| **A40** | binding de campaña por layout REAL de sesiones | `tests/test_binding_campana.py::test_sesion_ligada`<br>`tests/test_unidad_schemas_fronteras.py::test_artifact_ref_sesion_bajo_campanas_es_invalido`<br>`tests/test_validar_u.py::test_sesion_de_otra_campana_invalid` |
| **A41** | REPLAYABLE vs residuo es OBJETIVO; residuo mal declarado ⇒ INVALID | `tests/test_efecto_persistido.py::test_forma_a_con_modo_replayable_es_valida`<br>`tests/test_efecto_persistido.py::test_forma_b_residuo_append_es_valida`<br>`tests/test_validar_u_matriz_ka.py::test_c21_residuo_con_bytes_presentes_rechazado_por_schema` |
| **A42** | TestigoStorage no es exclusivo del bootstrap: TOOL/CONTROL_CIERRE lo capturan | `tests/test_coordinador_begin.py::test_begin_tool_lleva_testigo`<br>`tests/test_coordinador_begin.py::test_begin_control_cierre_lleva_testigo`<br>`tests/test_aborto_limpio.py::test_storage_no_limpio_sin_testigo` |
| **A43** | bootstrap POR CAMPAÑA: una sesión de otra campaña no bloquea la campaña fresca | `tests/test_bootstrap.py::test_bootstrap_por_campana_otra_sesion_no_bloquea`<br>`tests/test_clasificacion_storage.py::test_bootstrap_por_campaña_con_otra_campaña_presente`<br>`tests/test_e2e_crash_matrix.py::test_w13_b4_bootstrap_otra_campana_existente` |
| **A44** | precedencia ÚNICA de arranque: con U pendiente se recupera primero y luego se rechaza | `tests/test_arranque_precedencia.py::test_pending_u_sana_sin_corrupcion_recupera`<br>`tests/test_arranque_precedencia.py::test_r0_03_recovery_bitacora_orden`<br>`tests/test_arranque_producto_e2e.py::test_f3_startup_recovery_required_bloquea_main_loop` |
| **A45** | integridad del prefijo confirmado: sustitución de igual longitud ⇒ FAIL CLOSED | `tests/test_arranque_precedencia.py::test_prefijo_sustituido_fail_closed`<br>`tests/test_ancla_commit_integration.py::test_prefijo_sustituido_misma_longitud_falla_cerrado` |
| **A46** | una sola función de atribución de tail; bytes extra inexplicados ⇒ UNDECIDABLE | `tests/test_atribuir_tail.py::test_determinismo_mismo_disco_mismo_mapa`<br>`tests/test_atribuir_tail.py::test_cola_ajena_no_atribuible_undecidable`<br>`tests/test_atribuir_tail.py::test_unclaimed_tail_no_se_acepta_por_skip_de_historicos` |
| **A47** | CREATE lifecycle único: ausente ⇒ NOT_APPLIED; exacto ⇒ APPLIED; otra campaña ⇒ INVALID | `tests/test_producer_create.py::test_create_ausente_no_publica`<br>`tests/test_producer_create.py::test_create_existente_exacto_es_aplicado_sin_rewrite`<br>`tests/test_producer_create.py::test_create_cabecera_de_otra_campana_invalid` |
| **A48** | rotación ejecutable: tras CREATE+crash, frontier_objetivo_esperado da base del CREATE | `tests/test_frontier_objetivo_esperado.py::test_fold_rotacion_create_aplicado_deriva_base_de_la_cabecera`<br>`tests/test_producer_crash.py::test_crash_create_recupera_frontier_objetivo` |
| **A49** | unidad incompleta recuperable: CLASE-A con fase legal no terminal es VALID RECOVERABLE | `tests/test_coordinador_incompleta.py::test_clase_a_fase_no_terminal_es_valida_y_recuperable`<br>`tests/test_validar_u.py::test_clase_b_con_fase_no_completa_invalid` |
| **A50** | bootstrap por campaña B con sesión válida de campaña A es legal | `tests/test_clasificacion_storage.py::test_bootstrap_por_campaña_con_otra_campaña_presente`<br>`tests/test_arranque_producto_e2e.py::test_f2_bootstrap_otra_campana_con_sesion_no_bloquea` |
| **A51** | Tool calls durables: dominio APPLIED + result pendiente continúa desde el plan, cero rerun | `tests/test_tool_plan_recovery.py::test_recovery_persiste_tool_result_desde_el_plan`<br>`tests/test_bucle_crash_stages.py::test_crash_dominio_applied_result_pendiente`<br>`tests/test_tool_plan_recovery.py::test_recovery_sin_llm_ni_planificador` |
| **A52** | testigo con una sola autoridad: current == inventario_productivo exacto | `tests/test_inventario_testigo.py::test_autoridad_unica_de_inventario`<br>`tests/test_inventario_testigo.py::test_testigo_ok_inventario_identico`<br>`tests/test_inventario_testigo.py::test_testigo_misma_longitud_distinto_sha256_roto` |
| **A53** | after-state tipado: combinación no interpretable ⇒ INVALID (unión discriminada) | `tests/test_unidad_schemas_fronteras.py::test_expected_after_state_discriminator_desconocido_se_rechaza`<br>`tests/test_unidad_schemas_fronteras.py::test_expected_after_state_familia_incoherente_se_rechaza`<br>`tests/test_unidad_schemas_fronteras.py::test_dueno_escritor_familia_invalida_se_rechaza` |
| **A54** | residuo104 explícito; hoy RESIDUE104_ALLOWED_WRITERS = ∅ | `tests/test_testigo_storage_schema.py::test_residue104_allowlist_es_vacia`<br>`tests/test_efecto_persistido.py::test_forma_b_residuo_append_es_valida` |
| **A55** | prefijo de E con ancla durable (ConfirmedEventAnchor) sin autorreferencia | `tests/test_ancla_commit_integration.py::test_ancla_verifica_con_m_y_e_tras_unlink`<br>`tests/test_ancla_commit.py::test_anti_autorreferencia_hash_excluye_c`<br>`tests/test_ancla_commit_integration.py::test_prefijo_sustituido_misma_longitud_falla_cerrado` |
| **A56** | TARGET con offsets+hashes coherentes; offset de E = INICIO del commit event | `tests/test_commit_target.py::test_target_offset_eventos_es_precommit_y_huella_excluye_c`<br>`tests/test_estado_partida_v2.py::test_eventos_offset_es_precommit_con_huella`<br>`tests/test_commit_preflight.py::test_wrong_event_at_o_es_invalid` |
| **A57** | APPLIED+frontier atómicos en recovery (una escritura) | `tests/test_coordinador_crash_boundaries.py::test_crash_publicar_nunca_deja_aplicado_con_frontera_stale`<br>`tests/test_coordinador_publicar_aplicado.py::test_publicacion_es_una_sola_escritura_atomica`<br>`tests/test_coordinador_publicar_aplicado.py::test_publicacion_aplicada_avanza_frontera_en_la_misma_escritura` |
| **A58** | atribuir_tail autoridad única: exact A + extra no atribuible ⇒ UNDECIDABLE | `tests/test_atribuir_tail.py::test_ventana_correcta_mas_extra_inexplicado_undecidable`<br>`tests/test_atribuir_tail.py::test_determinismo_mismo_disco_mismo_mapa` |
| **A59** | NORMAL con 0..N tool calls durables (multi-round F-08): tool_batches append-only | `tests/test_tool_multi_batch.py::test_happy_path_tres_batches`<br>`tests/test_turno_pendiente_schema.py::test_round_trip_dos_batches_append_only`<br>`tests/test_tool_multi_batch.py::test_validar_u_acepta_dos_batches` |
| **A60** | reanudación de la 2.ª tool sin rerun: se persiste S.tool_result desde el plan | `tests/test_bucle_reanudacion.py::test_recovery_continua_tools_sin_nuevo_llm`<br>`tests/test_tool_plan_recovery.py::test_batch_durable_permite_reanudar_segunda_tool`<br>`tests/test_e2e_crash_matrix.py::test_w13_t3_tool_two_calls` |
| **A61** | mutabilidad por efectos reales: modifica=[] con efecto real se clasifica mutante | `tests/test_mutabilidad_efectos_reales.py::test_tool_modifica_vacio_con_efecto_real_es_mutante` |
| **A62** | CREATE usa el header REAL: sin sesion_id con path/id/campaña correctos ⇒ VALID | `tests/test_producer_create.py::test_create_cabecera_sin_sesion_id`<br>`tests/test_producer_create.py::test_create_cabecera_de_otra_campana_invalid`<br>`tests/test_validacion_estricta_sesion.py::test_cabecera_real_sin_sesion_id_valida` |
| **A63** | TestigoStorage en todo tipo abortable; unidad abortable sin testigo ⇒ INVALID | `tests/test_testigo_storage_schema.py::test_testigo_acepta_tipos_con_testigo`<br>`tests/test_validar_u.py::test_testigo_ausente_en_tool_invalid`<br>`tests/test_validar_u.py::test_tool_con_testigo_valida` |


## 12. Autoreview del PLAN (simulación de ejecución)

Ejecutadas las waves en orden con las preguntas del encargo:

| wave | ¿writer sin recovery? | ¿schema writer sin reader? | ¿producer output pasa validator? | ¿crash recuperable? | ¿depende de wave futura? | ¿bisectable? |
|---|---|---|---|---|---|---|
| W0a/W0b | n/a | n/a | n/a | n/a | no | sí |
| W1a | no | n/a (sólo tipos) | n/a | n/a | no | sí (incl. F6) |
| W1b | no | n/a | n/a | n/a | no | sí |
| W2a | no (nadie llama) | n/a | n/a | n/a | no | sí |
| W2b | no (lectura) | n/a | n/a | n/a | no | sí |
| W3 | no (puro) | n/a | sí (validador presente) | n/a | no | sí |
| W4 | producer sí, recovery **+ clean-abort en la misma wave** | reader/validator previos (W1-W3) | sí (W3 `validar_U`) | sí (recover_effect + publicación coherente) | no | sí |
| W5 | commit writer + recovery mismo (preflight) | sí | sí | sí (M-before-C) | no | sí |
| W6 | producers S/N/E/CREATE + recovery (W3/W4) | sí | sí | sí | no | sí |
| W7 | plan writer + recovery mismo | sí | sí | sí | no | sí |
| W8a | no (FASE 0 read-only) | sí | sí | n/a | no | sí |
| W8b | gate (no writer) | sí | sí | n/a | no | sí |
| W9 | cambio de comportamiento: FASE 0+gate ya existen; recovery ya existe | sí | sí | sí | no | sí (cambio justificado) |
| W10 | proyección + recovery mismo | sí | sí | sí | no | sí |
| W11 | cambio de arranque: bitácora ya existe | sí | sí | sí | no | sí |
| W12 | guards tras path funcional | n/a | n/a | n/a | no | sí |
| W13 | tests | n/a | n/a | n/a | no | sí |
| W14 | docs | n/a | n/a | n/a | no | sí |

Ninguna fila responde «sí» a una pregunta problemática. Detalle y trazas en
`.scratch/r1-05-plan/VERIFICACION-PLAN-R1-05.md` (actualizado) y
`.scratch/r1-05-plan/ADJUDICACION-CORRECCION-PLAN-R1-05.md`.

## 13. Semántica nueva inventada por este PLAN

**0.** Ninguna decisión durable, de recovery, replay, fases, orden de tools, clean-abort, campaign
binding, commit o frontiers es del PLAN: todas citan cláusulas del kernel. El PLAN sólo decide dónde,
orden, factoring, helpers, tests y commits.

## 14. Riesgos abiertos y Critical/Moderate conocidos

- **Critical conocidos: 0.**
- **Moderate conocidos: 0.**
- Riesgos residuales registrados (no son decisiones semánticas): R-C1..R-C8 del RECON §7 (bump de
  versión de `M`, `exclude_none`, `filterwarnings`, `os.link` POSIX, actualización de tests existentes
  en W9/W11, formato no-gate). Todos tienen mitigación en la wave correspondiente y ninguno bloquea el
  comienzo.
- Correcciones F1–F7 de `.scratch/r1-05-plan/VERIFICACION-SOL-PLAN-R1-05.md`: **cerradas** (ver
  `.scratch/r1-05-plan/ADJUDICACION-CORRECCION-PLAN-R1-05.md`).

---

## Declaración

**PLAN R1-05 LISTO PARA CLOSURE REVIEW.**

- Kernel canónico es la única autoridad normativa; v9 histórica **no** usada para completar huecos.
- Recon hecho contra el árbol real en HEAD `b19521e`.
- **0** decisiones semánticas nuevas.
- Cada writer nuevo tiene recovery **antes o junto** a él (tabla §12).
- **FASE 0 (W8a) + gate INTERNAL (W8b) antes del main loop (W9)**; `turno.confirmar` nunca queda
  externamente expuesta en un commit intermedio.
- **`PUBLICAR_EFECTO_APLICADO` + frontier fold en la misma W4** (sin estado `APPLIED` con frontera
  stale).
- **`bitacora.md` (W10) antes del startup (W11)**.
- **NK13 (clean-abort) tiene propietario: W4.**
- Waves bisectables. Crash testing explícito (5 niveles, §8).
- Frontera R1-06 explícita e intacta (§10).
- **0 Critical / 0 Moderate conocidos.** **19 waves** (secuencia exacta de la corrección; ver §6).

No se lanza reviewer automáticamente. No se implementa. No se commitea.
