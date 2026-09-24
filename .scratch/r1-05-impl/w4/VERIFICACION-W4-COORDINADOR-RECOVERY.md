# VERIFICACIÓN W4 — COORDINADOR, PUBLICACIÓN ATÓMICA APPLIED/FRONTERA, RECOVERY, CLEAN-ABORT

HEAD inicial: `52f627340857c039f118fd59f9cfe1540d895243` (`52f6273`, evidence W3).
Baseline `pytest -q`: **2506 passed**.

## 1. Ficheros

**Nuevos (producto):**
- `src/dm_agent/estado/coordinador.py` — `CoordinadorUnidad`, `ContextoUnidad`, productores NK4,
  `publicar_efecto_aplicado` (NK7.3), `recover_effect` (NK6.1), guardas de cardinalidad/llamador.
- `src/dm_agent/estado/aborto.py` — `aborto_limpio_permitido`, `storage_limpio_respecto_al_begin`
  (NK13).

**Nuevos (soporte de test, fuera de `tests/**` por I-3):**
- `scripts/r1_05/escenarios_coordinador.py` — escenarios de crash reales (`crash_begin`,
  `crash_publicar_aplicado`).

**Nuevos (tests):**
- `tests/test_coordinador_begin.py`, `tests/test_coordinador_producers.py`,
  `tests/test_coordinador_publicar_aplicado.py`, `tests/test_coordinador_recover_effect.py`,
  `tests/test_coordinador_crash_boundaries.py`, `tests/test_coordinador_incompleta.py`,
  `tests/test_aborto_limpio.py`.

**Modificados:**
- `tests/_r1_05_harness/factories.py` — helpers `testigo_minimo_desde_inventario`,
  `u_con_testigo_y_efecto` (fixtures de test; sin productores).

**NO modificados** (capas congeladas): W1 (`esquemas/unidad.py`), W2a (`estado/io.py`), W2b
(`testigo.py`, `validacion_estricta.py`, `clasificacion_storage.py`), W3 (`validador_u.py`,
`clasificadores.py`, `atribucion.py`, `fronteras.py`, `ancla_commit.py`, `rol_apendice.py`),
W0b (`crash_harness.py`, `scenario_runner.py`, `tests/_r1_05_harness/faults.py`).

## 2. Cláusula → función → test

| cláusula | función | test |
|---|---|---|
| NK8.2 (BEGIN) | `CoordinadorUnidad.begin_unidad` | `test_coordinador_begin.py` (14) |
| NK3 (cardinalidad 1 / no nested) | `begin_unidad` guardas de `Llamador` | `test_coordinador_begin.py` |
| NK3-ter (fase inicial) | `_FASE_INICIAL` + construcción `U` | `test_coordinador_begin.py` |
| NK8.5 (testigo del BEGIN) | `CoordinadorUnidad._capturar_testigo` | `test_coordinador_begin.py` |
| NK4.1-4.6 (productores) | `ContextoUnidad.preparar_*` | `test_coordinador_producers.py` (9) |
| NK1.5-bis-2 (effect_seq/sed) | derivación interna de ordinales | `test_coordinador_producers.py` |
| NK7.3 (publicación atómica) | `publicar_efecto_aplicado` | `test_coordinador_publicar_aplicado.py` (7) |
| NK7.4 (fold) | W3 `construir_snapshot_aplicado` (reuso) | `test_coordinador_publicar_aplicado.py` |
| NK6.1 (RECOVER_EFFECT) | `recover_effect` | `test_coordinador_recover_effect.py` (12) |
| NK8.3bis (incompleta recuperable) | `validar_U` (W3) + `U` CLASE-A | `test_coordinador_incompleta.py` (4) |
| NK13 (aborto limpio) | `aborto_limpio_permitido` | `test_aborto_limpio.py` (16) |
| NK14 (crash) | harness W0b + escenarios_coordinador | `test_coordinador_crash_boundaries.py` (8) |

## 3. Coordinator API

- `CoordinadorUnidad(raiz_storage, campaña_id)`: `begin_unidad(tipo_unidad, *,
  sesion_predecesora_id, sesion_objetivo_id, llamador) -> turno_tx_id`; `contexto`;
  `leer_unidad()`; `publicar_efecto_aplicado(u, effect_seq, evidencia)`; `recover_effect(u,
  effect_seq)`; `clean_abort(u)`; `ruta_pending`.
- `ContextoUnidad`: `campaña_id`, `turno_tx_id`, roles/fronteras de sesión,
  `preparar_operacion_contenedora`, `preparar_operacion_efecto`, `preparar_suboperacion`,
  `preparar_transicion`, `preparar_transicion_create`, `marcar`, `preparar_suboperacion_append`.
- `Llamador.EXTERNO|INTERNO`; errores `ErrorCardinalidadUnidad`, `ErrorProgramacionUnidad`,
  `ErrorProductorUnidad`, `ErrorPublicacionUnidad`.
- `EstadoRecovery.{APPLIED, RECOVERY_REQUIRED, CLEAN_ABORT}`, `ResultadoRecovery`.

## 4. Pending path, create/update/delete durable

Path único: `campañas/<campaña_id>/turno_pendiente.json` (`FICHERO_TURNO_PENDIENTE`). Sin
ubicación paralela.

- Creación: `crear_pending_durable_exclusivo` (W2a): `tmp + fsync + link(O_EXCL) + fsync(dir)`.
  **Sin TOCTOU** (no `if exists(): write()`).
- Actualización: `actualizar_pending_atomico_durable` (W2a).
- Eliminación: `eliminar_pending_durable` (W2a).
- Serialización: `serializar_turno_pendiente` (W1b) + normalización del enum `estado` en el borde
  de serialización de W4 (necesaria para una serialización válida; ver §14, deviación).

## 5. Begin / cardinality / nested

- `begin_unidad` con `U` existente + `Llamador.EXTERNO` ⇒ `ErrorCardinalidadUnidad` (RECOVERY_REQUIRED),
  cero escrituras. Con `Llamador.INTERNO` ⇒ JOIN (no-op, tx vigente).
- `U` ausente + `Llamador.INTERNO` ⇒ `ErrorProgramacionUnidad`.
- La autoridad de persistencia es el pending durable; **no** hay singleton/global mutable.

## 6. Publicación atómica APPLIED + frontera

`publicar_efecto_aplicado(U, effect_seq, evidencia)`:
1. `evidencia is not APPLIED` ⇒ `ErrorPublicacionUnidad` (no publica, cero escrituras).
2. W3 `construir_snapshot_aplicado` construye EN MEMORIA el snapshot con `estado := APPLIED`
   **y** `sesion_objetivo_frontier := fold` **juntos** (W4 no recalcula frontera/hash).
3. W2a `actualizar_pending_atomico_durable` (UNA escritura).

Prohibición: no existe ninguna versión que publique `APPLIED` con frontera stale (N38/C-8).
Tests asertan los **bytes en disco** (`json`, no sólo el objeto Python).

## 7. Recovery (NK6.1)

Algoritmo único: adjudicar contra el disco AHORA (W3 vía `clasificar_efecto`).

- `APPLIED` ⇒ si `U` no lo refleja, **misma** `publicar_efecto_aplicado`; no replay.
- `UNDECIDABLE`/`INTEGRITY_ERROR`/`CORRUPTION` ⇒ `RECOVERY_REQUIRED`, cero escrituras (no degrada
  a `NOT_APPLIED`, no clean-abort).
- `NOT_APPLIED` + `REPLAYABLE` ⇒ replay exacto + re-adjudicación + publicar `APPLIED`.
- `NOT_APPLIED` + `RESIDUO_NO_REPLAYABLE_R1_05_104` ⇒ `aborto_limpio_permitido` (autoridad única);
  si no ⇒ `RECOVERY_REQUIRED`.
- modo ausente/fuera de enum ⇒ `RECOVERY_REQUIRED`.

Repetibilidad: segunda recuperación sobre el mismo disco es determinista y no acumula efectos
(cero segundo replay).

## 8. Clean-abort (NK13)

`aborto_limpio_permitido(u, raiz_storage)`: set CERRADO `{TOOL, CONTROL_CIERRE}`; (1) CLASE-A; (2)/(3)
TODOS los efectos demostrablemente `NOT_APPLIED` (adjudicación por la MISMA autoridad que recovery);
(3-bis) ningún efecto replayable; (4) `storage_limpio_respecto_al_begin` (W2b `verificar_testigo`,
igualdad EXACTA); (5) `commit_event` ausente.

`CONTROL_BOOTSTRAP` **NUNCA** elegible (test explícito con testigo idéntico). `NORMAL`/`CONTROL_NUEVA`
tampoco.

Acción: `eliminar_pending_durable` (durable unlink). No borra artifacts productivos, no rollback.
Si `fsync(dir)` falla ⇒ propaga (fail-closed), test de fault injection.

## 9. Testigo / no-rollback / observabilidad

- `TestigoStorage` capturado en el BEGIN con `inventario_productivo` (W2b) **antes** de cualquier
  efecto; comparación por `verificar_testigo` (igualdad exacta, sha256).
- Post-replace failure: `actualizar_pending_atomico_durable` puede publicar y luego lanzar ⇒ W4 **no**
  asume «old sigue vigente» ni hace rollback (no hay código que recree el pending).

## 10. Crash matrix (SIGKILL ≠ power loss)

| ventana | punto | estado físico | recovery |
|---|---|---|---|
| BEGIN | antes de `link` | sin `U` | re-BEGIN limpio |
| BEGIN | tras `link` | `U` completa | adjudicable |
| PUBLICAR | antes de `replace` | `U` en `INTENT` (old completo) | re-adjudicar ⇒ APPLIED |
| PUBLICAR | tras `replace` | `U` con `APPLIED` (new) o old; nunca híbrido | determinista |
| efecto físico escrito, publicación no | — | prueba presente, `U` stale | re-adjudicación `APPLIED` sin segundo replay (NK6.2) |

Tests: `test_coordinador_crash_boundaries.py` (8, procesos reales vía `crash_harness.py`, sin
`subprocess` en `tests/**`). Fault injection in-process (no SIGKILL): `test_aborto_limpio.py`
(fsyc_dir) y `faults.py`.

## 11. Layer dependency map

```
coordinador  → W2a (io: crear/actualizar/eliminar_pending_durable)
             → W2b (clasificacion_storage, testigo)
             → W3  (clasificadores, fronteras, atribucion)
aborto       → W2b (verificar_testigo) + coordinador.clasificar_efecto (W3)
```
Sin dependencia inversa (W2/W3 no importan W4). Verificado por `rg`.

## 12. W5 boundary

Cero `commit_event`/`commit_target_sha256`/`PREPARE`/`TARGET`/preflight/`turno.confirmar`/
reconciliación. Cero integración de startup/bucle. Cero activación de writers S/N/E/CREATE.
`rg` sobre `coordinador.py`/`aborto.py` no encuentra símbolos de W5+ salvo comentarios de frontera.

## 13. Gates (números exactos)

| gate | resultado |
|---|---|
| focal W4 (7 ficheros) | **72 passed** |
| W3 | **182 passed** |
| W2b (clasificacion_storage, inventario_testigo, testigo_storage_schema, tools_inventario, validacion_estricta_*) | **169 passed** |
| W2a (io_durable, io_durable_crash) | **41 passed** |
| W1 (unidad_schemas_fronteras, r1_05_baseline) | **24 passed** |
| W0b (harness_selfcheck) | **15 passed** |
| `ruff check .` | All checks passed |
| `mypy src/dm_agent` | Success: no issues found in 78 source files |
| `mypy scripts/r1_05/escenarios_coordinador.py` | Success |
| `python scripts/check_linea_base.py` | ✓ válido |
| `python scripts/check_perfil.py` | ✓ válido |
| `pytest -q` | **2578 passed** (baseline 2506 + 72 nuevos) |
| `ruff format` | W4 reformateado; conteo global 38 → 33 (no crece) |

## 14. Deviations / known issues

1. **Normalización del enum `estado` en el borde de serialización de W4.** El snapshot de W3
   (`construir_snapshot_aplicado`) asigna `estado = "APPLIED"` (str) a un campo tipado `EstadoEfecto`;
   serialize con `filterwarnings=error` dispara un `UserWarning`. W4 normaliza el enum antes de
   serializar (`_normalizar_estados`), porque la escritura durable es de W4 (NK7.3 paso 4) y
   NK12.1 exige que toda salida durable de un productor satisfaga `validar_U`. **No** se modifica W3.
2. **Replay físico en W4 (`_ejecutar_replay`).** W4 implementa un replay mínimo (escribe
   `payload_destino` en `target_fisico`) para que la recuperación sea ejercitable sin W6; los
   producers físicos reales de S/N/E son de W6. La escritura es del **producto**, no del pending;
   toda mutación de `U` pasa por W2a. Marcado en el docstring.
3. **`aborto_limpio_permitido` adjudica** (no lee el `estado` cacheado) para cumplir «demostrablemente
   NOT_APPLIED» (N10/NK5.1) con UNA autoridad de clasificación compartida con recovery.
4. **`M == U.prueba_manifest` (cláusula 5 de NK13)** se verifica por la coherencia estructural de la
   `PruebaManifest` persistida + ausencia de `commit_event`; la comparación byte a byte de `M` contra
   el manifest es propia de la reconciliación de arranque (W11). Sin Critical.

## 15. Critical / Moderate conocidos

Ninguno Critical. Moderate: (a) el replay de W4 es un esqueleto (§14.2) que W6 sustituirá por los
producers reales; (b) `admitir_unidad` (NK11.2) es de W11 — `begin_unidad` sólo ejecuta las guardas
de cardinalidad/llamador propias del BEGIN (NK3).

---

## 16. Correcciones post-revisión (fix wave W4 — 2 Critical reproducidos)

La revisión del parent reprodujo **dos Critical** de conformidad en el coordinador W4. Se corrigen
con TDD (test rojo primero → fix mínimo → verde), sin rehacer W4 ni tocar capas congeladas.

### Critical 1 — `publicar_efecto_aplicado` confiaba en el `evidencia` del llamador (NK7.3 paso 2)

**Norma.** NK7.3 paso 2: «RE-ADJUDICAR la prueba del efecto (NK5/NK6) — **la clasificación decide, no
el llamador**». La publicación no puede aceptar `APPLIED` como un hecho que el llamador afirma.

**Reproducción (antes del fix).** `begin_unidad(NORMAL)` + `preparar_suboperacion_append` de `S.user`
con el append **no escrito** físicamente, y luego
`co.publicar_efecto_aplicado(u, seq, Clasificacion.APPLIED)`:
el disco quedaba con `efecto.estado == "APPLIED"` **y** `sesion_objetivo_frontier` avanzado de 61 → 94
sin ninguna evidencia física — exactamente el falso-`APPLIED` que C-8/N38 cierran.

**Fix.** `CoordinadorUnidad.publicar_efecto_aplicado` re-adjudica con la **autoridad única** de W3
(`clasificar_efecto(efecto, u, raiz=self.raiz, campaña_id=self.campaña_id)`) y sólo publica si la
re-adjudicación contra el disco es `APPLIED` **y** la intención del llamador también lo es (el
argumento pasa a ser intención, no autoridad). Cualquier otra cosa ⇒ `ErrorPublicacionUnidad` con
**cero escrituras**. El snapshot coherente sigue construyéndolo W3
(`construir_snapshot_aplicado`), una sola vez; el recovery sigue usando la **misma** primitiva
(`recover_effect` → `publicar_efecto_aplicado`), sin una segunda autoridad de publicación.

**Tests nuevos** (`tests/test_coordinador_publicar_aplicado.py`):
- `test_publicacion_rechaza_applied_sin_efecto_fisico` — llamador miente `APPLIED` con efecto ausente
  ⇒ rechazo + bytes de `U` idénticos + `estado != APPLIED`.
- `test_publicacion_con_efecto_fisico_presente_publica` — efecto físico presente ⇒ publica `APPLIED`
  con frontera avanzada (bytes en disco, no sólo objeto en memoria).
- `test_publicacion_miente_noaplicado_con_efecto_presente` — llamador miente `NOT_APPLIED` con efecto
  presente ⇒ rechazo (la prueba manda, no el argumento).

### Critical 2 — publicación del BEGIN con TOCTOU (NK8.2 paso 7 / NK3)

**Norma.** NK8.2 paso 7 exige `crear_pending_durable_exclusivo`. La apertura **no** puede ser
`if exists(): write()`: la exclusión la da la primitiva (`O_EXCL`/`os.link`), no una comprobación
previa.

**Reproducción (antes del fix).** `_publicar_unidad` elegía create-vs-update con
`self.ruta_pending.exists()`. Si una `U` aparecía **entre** la guarda de cardinalidad de
`begin_unidad` y la publicación, `_publicar_unidad` tomaba la rama de **actualización** y
sobrescribía (clobber) el pending concurrente vía `actualizar_pending_atomico_durable`, sin error.

**Fix.** Se separa la creación de la actualización:
- `CoordinadorUnidad._crear_unidad_exclusiva(u)` — **sólo** la usa `begin_unidad`; llama a
  `crear_pending_durable_exclusivo` **sin** rama `exists()` y traduce `FileExistsError` a
  `ErrorCardinalidadUnidad` (= `RECOVERY_REQUIRED`, NK3). Nunca sobrescribe.
- `CoordinadorUnidad._publicar_unidad(u)` — **sólo** actualización atómica
  (`actualizar_pending_atomico_durable`), para productores, `marcar` y `publicar_efecto_aplicado`
  (mutan una `U` ya abierta).

La semántica de cardinalidad de NK3 se conserva: `U` presente + EXTERNO ⇒ `ErrorCardinalidadUnidad`;
`U` presente + INTERNO ⇒ JOIN; `U` ausente + INTERNO ⇒ `ErrorProgramacionUnidad`.

**Test nuevo** (`tests/test_coordinador_begin.py`):
- `test_begin_no_sobrescribe_pending_concurrente` — se inyecta un creador concurrente en la frontera
  exacta de la publicación exclusiva; `begin_unidad` lanza `ErrorCardinalidadUnidad` y los bytes del
  pending concurrente quedan **idénticos** (byte a byte).

### Evidencia

Sondas independientes del parent (fuera de la suite):
- defecto 1: antes publicaba `APPLIED` sin efecto físico; ahora
  `ErrorPublicacionUnidad: … la re-adjudicación contra el disco da 'NOT_APPLIED' …`.
- defecto 2: antes el BEGIN clobbereaba; ahora `ErrorCardinalidadUnidad` y
  `concurrent bytes preserved: True`.

### Gates (post-fix)

| gate | resultado |
|---|---|
| focal W4 (7 ficheros) | **76 passed** (72 + 4 nuevos) |
| `ruff check .` | All checks passed |
| `mypy src/dm_agent` | Success: no issues found in 78 source files |
| `python scripts/check_linea_base.py` | ✓ válido |
| `python scripts/check_perfil.py` | ✓ válido |
| W3 | 182 passed |
| W2b | 169 passed |
| W2a | 41 passed |
| W0b | 15 passed |
| W1 | 22 passed |
| `pytest -q` | **2582 passed** (2578 + 4 nuevos) |
| `ruff format` (paths W4) | 4 files left unchanged |

HEAD sin cambios: `52f627340857c039f118fd59f9cfe1540d895243`. Capas congeladas W1/W2a/W2b/W3 intactas.

---

## 17. Verificación INDEPENDIENTE del parent (no auto-reporte)

HEAD verificado: `52f627340857c039f118fd59f9cfe1540d895243` (sin cambios). Estado tracked: sólo
`tests/_r1_05_harness/factories.py` modificado; el resto de W4 es nuevo (untracked). Capas
congeladas intactas.

**Reproducción independiente de los 2 Critical (probes del parent, no el test del implementer):**

1. *Liar caller* — `publicar_efecto_aplicado(u, seq, APPLIED)` con el efecto físico AUSENTE:
   antes publicaba `APPLIED` + frontera avanzada (61→94) sin evidencia; ahora
   `ErrorPublicacionUnidad` («la re-adjudicación contra el disco da 'NOT_APPLIED'») y cero escrituras.
2. *TOCTOU BEGIN* — con un `U` concurrente inyectado justo en la publicación: antes `begin_unidad`
   lo sobrescribía; ahora lanza `ErrorCardinalidadUnidad` y los bytes concurrentes sobreviven
   byte-idénticos.

**Gates re-ejecutados por el parent:**

| gate | resultado |
|---|---|
| focal W4 (7 ficheros) | **76 passed** |
| `pytest -q` | **2582 passed** (baseline 2506 + 76) |
| W3 | 182 passed |
| W2b | 169 passed |
| W2a | 41 passed |
| W0b | 15 passed |
| `ruff check .` | All checks passed |
| `mypy src/dm_agent` | Success: no issues found in 78 source files |
| `check_linea_base.py` | ✓ |
| `check_perfil.py` | ✓ |

**Auditorías del parent:**

- Atomicidad de publicación: EXACTAMENTE 1 `os.replace` por publicación (probado con espía de
  `os.replace`); sin `.tmp` residual.
- `tests/**` sin `subprocess`/`Popen`; crash matrix vía `scripts/r1_05/crash_harness.py` (READY en
  frontera exacta, sin `sleep`), asserts sobre bytes físicos en disco.
- 0 `commit_event`/`commit_target_sha256`/`commit_event_orden` escritos por W4 (W5 intacto).
- 0 integración de producto: `coordinador`/`aborto` no se importan desde `main`/`cli`/bucle/startup.
- 0 activación de writers S/N/E/CREATE (sin imports de `persistencia`/`memoria`/`registrar_entrada`).
- `CONTROL_BOOTSTRAP` nunca clean-abortable (test explícito con testigo idéntico).
- Matriz clean-abort completa: misma longitud/bytes distintos, truncación, ausente, nuevo, sin testigo,
  residuo NOT_APPLIED elegible, residuo/efecto UNDECIDABLE no elegible, replayable no elegible, fault
  injection de `fsync(dir)` que propaga (no declara éxito).
- Recovery: APPLIED no re-ejecuta; UNDECIDABLE no muta a APPLIED; CORRUPTION no degrada a
  NOT_APPLIED; residuo semántica exacta.

**Disposición:** los 2 Critical reproducidos quedaron corregidos y verificados. Ningún Critical
abierto. Moderate conocidos (no bloqueantes, declarados en §14): el replay físico de W4 es un
esqueleto que W6 sustituirá por los producers reales de S/N/E/CREATE; no integra producto.

---

## 18. Corrección post-review de durabilidad (C-W4-01..04 / M-W4-01)

Revisión independiente (Sol) reprodujo 3 Blockers + 1 Major + 1 Moderate de la familia
stale/authority. Corregidos con TDD (regresiones rojas primero → fix mínimo → verde), sin tocar
W2a/W2b/W3 ni W5/W6. Modelo de concurrencia confirmado **S1 monoproceso** ⇒ guard `read+compare`
suficiente (no CAS/lock). Detalle en `ADJUDICACION-CORRECCION-COORDINATOR-REVIEW-W4.md`.

**Producto modificado:**

- `src/dm_agent/estado/coordinador.py`:
  - nuevo `ErrorUnidadDesincronizada`;
  - nuevo helper único `_cargar_actual_exigiendo(u_esperada)` (presencia + parse estricto + binding de
    campaña + binding de tx + igualdad canónica W1b);
  - `_publicar_unidad(u, *, base_esperada)` exige que el durable vigente sea la base (update-only real,
    sin resurrección);
  - `publicar_efecto_aplicado`/`recover_effect`/`clean_abort` sincronizan con el durable vigente y
    trabajan desde él; un `u` stale ⇒ `ErrorUnidadDesincronizada`, cero escrituras/borrados;
  - productores y `marcar` capturan `base = leer_unidad()` y publican con `base_esperada=base`;
  - `marcar` rechaza `APPLIED` y `UNDECIDABLE`;
  - `begin_unidad(..., turno_tx_id_esperado=None)` con binding de JOIN INTERNO;
  - replay refactorizado a **orquestación inyectable** (`EjecutorReplay`); eliminado el productor
    físico `_ejecutar_replay` de módulo; sin ejecutor ⇒ fail-closed.

**Tests nuevos:**

- `tests/test_coordinador_stale_binding.py` (20): stale publish/recover/clean-abort, resurrección,
  tx mismatch, `marcar(APPLIED/UNDECIDABLE)`, JOIN binding (5 casos), post-replace EIO + retry OLD,
  unlink+fsync EIO, corrupción del current, igualdad canónica.
- `tests/test_coordinador_recover_effect.py`: `test_recover_replayable_sin_ejecutor_fail_closed` +
  executor inyectado en los tests de replay.

**Sensibilidad de regresión (C-W4-01/02/03):** cada nuevo test FALLA con la implementación previa
(reproducido por los probes del reviewer antes del fix: P1 lost-update, P4 stale clean-abort,
P6 marcar bypass). Ver `ADJUDICACION-…` §3.

**Gates (post-fix):** W4 focal+stale = **97 passed**; full = **2603 passed** (2582 + 21); W3 134;
W2b 169; W2a 41; W0b 15; W1 24; `ruff check .` (producto) All passed; `mypy src/dm_agent` Success;
`check_linea_base.py` ✓; `check_perfil.py` ✓; `ruff format` W4 limpio; crash boundaries 8 passed,
0 orfandad. 0 W5 writes, 0 startup integration, 0 physical product writers.
