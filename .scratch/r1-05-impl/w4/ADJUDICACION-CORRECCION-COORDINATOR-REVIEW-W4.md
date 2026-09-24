# ADJUDICACIÓN — CORRECCIÓN POST COORDINATOR/RECOVERY DURABILITY REVIEW (W4)

Ticket: R1-05 W4. HEAD de partida: `52f627340857c039f118fd59f9cfe1540d895243`.
Alcance: cerrar C-W4-01, C-W4-02, C-W4-03, C-W4-04, M-W4-01. NO W5, NO commit, NO tocar
PLAN/kernel/SPEC, NO reabrir W0-W3.

---

## 0. MODELO DE CONCURRENCIA (paso 0, gate de todo lo demás)

**Determinación: S1 MONOPROCESO. NO hay HARD STOP. No se requiere CAS/lock durable en W2a.**

Cláusulas literales:

- `src/dm_agent/estado/transicion.py:31-33` (modelo S1 del repo): «**Cardinalidad**: un solo
  escritor por campaña (**monoproceso**). Concurrencia multi-proceso fuera de alcance».
- Kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` §NK0.3, línea 56: «concurrencia
  multi-proceso | sin ticket; el modelo de fallo es **S1** (monoproceso) y `fronteras_iniciales` lo
  **detecta**».
- NK3: «**No hay unidades anidadas.**»; `ctx.tx` es «**un** objeto por unidad, instanciado por el
  borde y compartido» (NK4.6). No hay threads/asyncio/multiprocessing en el coordinador ni en el
  bucle (`grep` verificado).

**Consecuencia.**

- **Caso B (carrera concurrente A/B)** — normativamente **imposible**: un solo escritor, mutadores
  invocados serialmente por el bucle de turno. NO se necesita CAS real. NO se modifica W2a.
- **Caso A (stale secuencial)** — **posible y real**: un llamador conserva `U0` (p. ej. la `U` leída
  al arranque para recovery) mientras el durable avanzó a `U1`, o mientras el pending fue eliminado.
  Un guard `read + compare` es **suficiente y correcto**.

El guard no es un «falso CAS»: no pretende resolver concurrencia (que no existe), sino **rechazar
snapshots obsoletos** y **no resucitar** un pending ausente. La comparación y el `os.replace`
pertenecen a la misma invocación síncrona, sin interleave posible bajo S1.

---

## 1. AUTORIDAD ÚNICA — `_cargar_actual_exigiendo(u_esperada)`

Helper único en `CoordinadorUnidad` (`coordinador.py`). El `u` del llamador es **expectativa**; la
autoridad es `turno_pendiente.json`. Comprueba, en orden:

1. **presencia** del pending ⇒ si no existe, `ErrorUnidadDesincronizada` (nunca `os.replace` que
   resucite).
2. **parse estricto** (`leer_unidad` ⇒ `TurnoPendiente.model_validate_json`); corrupción ⇒
   `ErrorUnidadDesincronizada` (fail-closed, no se sobrescribe).
3. **binding de campaña** `actual.campaña_id == self.campaña_id` (RECHAZO_IDENTIDAD, NK3).
4. **binding de `turno_tx_id`** `actual.turno_tx_id == u_esperada.turno_tx_id` (NK1.5-ter).
5. **igualdad canónica completa** `_representacion_canonica(actual) == _representacion_canonica(u)`
   (W1b `serializar_turno_pendiente`, round-trip lossless). Detecta efecto añadido, estado cambiado,
   frontera cambiada, `TestigoStorage` cambiado, preparación A/B cambiada — cualquier campo
   load-bearing.

Una sola autoridad: la usan `_publicar_unidad(nuevo, base_esperada=…)`, `publicar_efecto_aplicado`,
`recover_effect`, `clean_abort`. No hay variantes por ruta.

---

## 2. CIERRE POR FINDING

### C-W4-01 CLOSED — stale U no sobrescribe / no resucita

- `publicar_efecto_aplicado(u, …)` y `recover_effect(u, …)` cargan el durable vigente y exigen
  igualdad con `u`; construyen el snapshot **desde el durable** (`actual`), no desde el `u` stale.
- Productores y `marcar` publican con `base_esperada` (update-only real): si el pending fue eliminado
  o avanzó, `actualizar_pending_atomico_durable` **no** se invoca.
- Probes: **P1** (stale publish: `ErrorUnidadDesincronizada`, `n_subops=2` intacto), **P2** (effect_seq
  contiguo), **P3** (resurrección: 3 mutaciones fail-closed, pending no recreado).

### C-W4-02 CLOSED — clean_abort usa el current

- `clean_abort(u)` valida `_cargar_actual_exigiendo(u)` **antes** del `unlink`; divergencia ⇒
  fail-closed, U vigente intacta. La cadena `recover_effect → _resolver_residuo → clean_abort` opera
  sobre el durable vigente.
- Probe: **P4** (stale clean-abort: `ErrorUnidadDesincronizada`, U1 intacta byte a byte).

### C-W4-03 CLOSED — `marcar` no puede APPLIED

- `marcar` rechaza `APPLIED` (`ErrorProductorUnidad`; APPLIED solo por `publicar_efecto_aplicado`) y
  `UNDECIDABLE` (desenlace fail-closed de adjudicación). `INTENT`/`NOT_APPLIED` permitidos (no tocan
  el fold). Documentado por estado.
- Probe: **P6** (marcar APPLIED: rechazo, disco intacto). Test
  `test_divergencia_canonica_detecta_cualquier_campo` valida que la única vía APPLIED es la autoridad.

### C-W4-04 CLOSED — replay sin productor físico en W4

- Eliminado `_ejecutar_replay` (módulo, escritor físico). W4 expone `EjecutorReplay = Callable[[EfectoPersistido], None]`
  inyectable por constructor. `_replay_y_publicar` **orquesta**: invoca ejecutor → **re-observa**
  (W3 `clasificar_efecto`) → publica `APPLIED`+frontera solo si W3 demuestra APPLIED. Sin ejecutor ⇒
  `ErrorProgramacionUnidad` (fail-closed, sin no-op ni éxito falso).
- Probes: **P7** (executor success sin efecto ⇒ `RECOVERY_REQUIRED`, disco `INTENT`), **P8** (executor
  aplica+lanza ⇒ segunda recovery APPLIED, ejecutor 1 vez), **P9** (crash tras efecto ⇒ recovery APPLIED
  sin invocar ejecutor).
- Boundary: `REPLAY ORCHESTRATION W4 DISPONIBLE` / `REPLAY PRODUCER PRODUCTIVO = NO CONECTADO`. W6
  inyecta los producers reales sin cambiar la semántica.

### M-W4-01 CLOSED — JOIN con binding

- `begin_unidad(..., turno_tx_id_esperado=None)`: JOIN INTERNO exige tx esperada == vigente; divergente
  o ausente ⇒ `ErrorProgramacionUnidad`. Reutiliza `turno_tx_id`/`ContextoUnidad` (sin segundo
  namespace). EXTERNO no cambia (crea exclusivamente; con pending ⇒ `ErrorCardinalidadUnidad`).
- Probe: **P12**. Tests: 5 casos (JOIN correcto/ajena/sin binding/sin pending/EXTERNO con pending).

---

## 3. SENSIBILIDAD DE REGRESIÓN DE LOS BLOCKERS

Cada nuevo test falla con la implementación anterior, reproducido por los probes del reviewer
(`.scratch/r1-05-impl/w4/probes/probes_w4.py` y `probe_lost_update.py`, ejecutados **antes** del fix):

| finding | probe pre-fix (resultado observado) | test que ahora lo cubre |
|---|---|---|
| C-W4-01 | P1: `LOST-UPDATE CONFIRMADO` (efecto e1 desaparece, `err=None`) | `test_publicar_stale_no_pierde_efecto_nuevo`, `test_recover_stale_no_sobrescribe_durable_nuevo` |
| C-W4-01/E | P2: `RESURRECCION-POSIBLE` | `test_update_tras_pending_eliminado_no_resucita`, `test_preparar_tras_pending_eliminado_no_resucita` |
| C-W4-02 | P9b: `BORRA-EVIDENCIA-NUEVA (BLOCKER)` | `test_clean_abort_stale_no_borra_u_vigente`, `test_recover_residuo_stale_no_borra` |
| C-W4-03 | P14: `BYPASS-POSIBLE (BLOCKER)`, `validar_U ok=False` | `test_marcar_applied_prohibido`, `test_marcar_undecidable_prohibido` |
| C-W4-04 | replay escribía S/N/E desde W4 (scope violation) | `test_recover_replayable_sin_ejecutor_fail_closed`, `test_recover_not_applied_replayable_replaya_y_publica` |
| M-W4-01 | JOIN aceptaba cualquier tipo/sesión | `test_join_interno_con_tx_ajena_rechazado`, `test_join_interno_sin_binding_rechazado` |

No hay mocks tautológicos: los tests inspeccionan **bytes reales** de `turno_pendiente.json`
(`_bytes(tmp_path) == U1_bytes`) y el disco físico del efecto.

---

## 4. PROBES FINALES (§31) — todos CERRADO

`.scratch/r1-05-impl/w4/probes/probes_cierre.py` (no edita producto):

| probe | resultado |
|---|---|
| P1 stale publish | **CERRADO** (`ErrorUnidadDesincronizada`, U1 intacta, n_subops=2) |
| P2 stale prepare (effect_seq) | **CERRADO** (`[0,1]`) |
| P3 missing pending resurrection | **CERRADO** (3× fail-closed, no recreado) |
| P4 stale clean-abort | **CERRADO** (U1 intacta) |
| P5 tx mismatch (publish/recover/clean) | **CERRADO** (3× fail-closed, disco intacto) |
| P6 marcar(APPLIED) bypass | **CERRADO** (rechazo, disco intacto) |
| P7 executor success / no effect | **CERRADO** (`RECOVERY_REQUIRED`, disco INTENT) |
| P8 executor applies + throws | **CERRADO** (recovery2 APPLIED, ejecutor 1 vez) |
| P9 crash after replay effect | **CERRADO** (APPLIED, ejecutor 0 veces) |
| P10 post-replace EIO + retry OLD | **CERRADO** (NEW visible; retry OLD ⇒ mismatch) |
| P11 unlink OK + fsync(dir) EIO | **CERRADO** (propaga; segunda llamada fail-closed; no resucita) |
| P12 INTERNAL join wrong tx | **CERRADO** (rechazo; join correcto OK) |

---

## 5. AUTORREVIEW (§33)

1. no mutación desde stale U — **sí** (guard único, 0 escrituras en divergencia).
2. no resurrection — **sí** (presencia exigida; `os.replace` no se invoca si falta).
3. tx binding en todas las mutaciones — **sí** (publish/recover/clean/producers/marcar + JOIN).
4. clean_abort usa CURRENT — **sí**.
5. marcar no puede APPLIED — **sí** (también UNDECIDABLE).
6. replay executor inyectado — **sí** (`EjecutorReplay`).
7. callback result no es authority — **sí** (W3 re-adjudica).
8. replay apply+throw recuperable — **sí** (P8).
9. crash replay no duplica — **sí** (P9).
10. begin sigue exclusive — **sí** (`crear_pending_durable_exclusivo`, sin TOCTOU).
11. APPLIED+frontier sigue atomic — **sí** (`construir_snapshot_aplicado` + una escritura).
12. W2/W3 intactos — **sí** (`git diff` vacío sobre io/testigo/clasificadores/fronteras/validador_u/esquemas).
13. 0 product writers — **sí** (sin `write_bytes`/`write_text` en `coordinador.py`).
14. 0 W5 — **sí** (0 símbolos de escritura de commit).

---

## 6. GATES

| gate | resultado |
|---|---|
| W4 focal + stale (8 ficheros) | **97 passed** |
| W3 | 134 passed (subset) |
| W2b | 169 passed |
| W2a | 41 passed |
| W0b selfcheck | 15 passed |
| W1 | 24 passed |
| `ruff check .` (producto, excl. probes `.scratch/`) | All checks passed |
| `mypy src/dm_agent` | Success: no issues found in 78 source files |
| `mypy scripts/r1_05/escenarios_coordinador.py` | Success |
| `python scripts/check_linea_base.py` | ✓ |
| `python scripts/check_perfil.py` | ✓ |
| crash boundaries | 8 passed, 0 orfandad |
| `pytest -q` | **2603 passed** (baseline 2582 + 21 nuevos) |

---

## 7. VEREDICTO

C-W4-01 CLOSED · C-W4-02 CLOSED · C-W4-03 CLOSED · C-W4-04 CLOSED · M-W4-01 CLOSED.

0 Critical conocidos · 0 Moderate conocidos. Modelo S1 confirmado (no HARD STOP, sin CAS/lock).

NO se commitea (micro-closure Sol antes del commit, por haber habido 3 Blockers). NO W5.
