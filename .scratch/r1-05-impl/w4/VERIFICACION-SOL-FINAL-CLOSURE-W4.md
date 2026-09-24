# VERIFICACIÓN SOL — FINAL CLOSURE W4 (R1-05)

Reviewer: GPT-5.6 Sol (thinking: high), contexto FRESCO, sin fallback.
HEAD revisado: `52f627340857c039f118fd59f9cfe1540d895243` (sin cambios; W4 untracked).
Autoridad: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` + PLAN
`doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`.
Alcance: congelar invariantes post-C-W4-01..04/M-W4-01. NO editar, NO commit, NO W5, NO reabrir W0-W3.

---

## 1. RAW VERDICT

**VERDE — FINAL CLOSURE APROBADO.** Los cinco findings quedan CERRADOS, con
evidencia empírica y sensibilidad de regresión. 0 Critical, 0 Moderate nuevos. Un Minor
informativo.

El foco nuevo (reentrancia, §B/§R) **no** abre agujero: existe **revalidación post-callback
del CURRENT durable** antes de cualquier publicación, y se demuestra con una sonda de
reentrada síncrona real (executor que reentra y publica U1, y executor que borra el pending).

---

## 2. MODELO S1 (A)

Cláusulas literales:

- `src/dm_agent/estado/transicion.py:34-35`: «**Cardinalidad**: un solo escritor por campaña
  (monoproceso). Concurrencia multi-proceso fuera de alcance (SPEC §11, R9).»
- `src/dm_agent/estado/transicion.py:31-33`: «Modelo de fallo (S1): coherencia ante
  excepciones entre pasos y `SIGKILL`».
- Kernel §NK0.3, línea 56: «concurrencia multi-proceso | sin ticket; el modelo de fallo es
  **S1** (monoproceso) y `fronteras_iniciales` lo **detecta**».
- Kernel NK3, línea 1300: «**No hay unidades anidadas.**»
- Kernel NK4.6: `ctx.tx` es «**un** objeto por unidad, instanciado por el borde y compartido».

Verificado en código: **sin** `threading`/`asyncio`/`multiprocessing`/`concurrent.futures` en
`coordinador.py`, `aborto.py`, `nucleo/bucle.py` (la única mención de `threading` es una
docstring que lo prohíbe).

**Conclusión expresa:** el kernel **NO** requiere CAS/lock durable para mutaciones ordinarias
W4. El guard `read CURRENT → compare expected → mutate` es suficiente bajo S1 **porque** no
existe punto de reentrancia que permita cambiar el pending entre compare y mutation **sin una
revalidación posterior** (§3).

---

## 3. ADJUDICACIÓN DE REENTRANCIA (B/R) — FOCO NUEVO

Se inspeccionaron TODOS los tramos `_cargar_actual_exigiendo(...)` → mutación:

| ruta | compare | callback externo entre compare y mutación | revalidación post-callback |
|---|---|---|---|
| `publicar_efecto_aplicado` | `_cargar_actual_exigiendo(u)` (:787) | **ninguno** (`_clasificar_efecto` lee disco; `construir_snapshot_aplicado` es puro) | `_publicar_unidad` → `_cargar_actual_exigiendo(base_esperada)` (:754) — defensa en profundidad |
| `recover_effect` (APPLIED) | `_cargar_actual_exigiendo(u)` (:825) | ninguno antes de `publicar_efecto_aplicado` | sí (la propia `publicar_efecto_aplicado`) |
| `recover_effect` (REPLAYABLE) | `_cargar_actual_exigiendo(u)` (:825) | **`self._ejecutar_replay(efecto)` (:859)** | **sí**: tras el callback → `publicar_efecto_aplicado(actual, …)` → `_cargar_actual_exigiendo(actual)` (:787) |
| `recover_effect` (RESIDUO) | `_cargar_actual_exigiendo(u)` (:825) | ninguno antes de `clean_abort` | sí (`clean_abort` → `_cargar_actual_exigiendo`) |
| `clean_abort` | `_cargar_actual_exigiendo(u)` (:898) | **ninguno** (compare → `eliminar_pending_durable`) | N/A |
| productores / `marcar` | `base = self._leer()` | ninguno | `_publicar_unidad(base_esperada=base)` → `_cargar_actual_exigiendo(base)` |

**El único callback externo es `EjecutorReplay`** (dentro de `_replay_y_publicar`). Tras él,
W4 **vuelve a pasar por `_cargar_actual_exigiendo`** dentro de `publicar_efecto_aplicado`.

**Contrato del executor:** `EjecutorReplay = Callable[[EfectoPersistido], None]` (línea 165).
Su responsabilidad declarada es producir el **efecto físico** (S/N/E/CREATE); W4 no le concede
autoridad sobre `U`. Aunque reentrase en el coordinador, el guard lo detecta.

**Sondas empíricas (no editan producto):**

- `.scratch/r1-05-impl/w4/probes/probe_reentrancy.py` — executor reentra y **publica U1**
  (operación "reentrada") mientras el outer está en recovery:
  ```
  reentro: True   err_reentro: None
  outer: err_outer=ErrorUnidadDesincronizada (stale snapshot)
  operacion de reentrada presente en disco final: True   n_operaciones final: 2
  RESULTADO: REENTRANCIA PRESERVADA (U1 no se pierde)
  ```
- Sonda destructiva — executor **borra el pending** y re-crea el efecto físico:
  ```
  executor borro pending: True
  outer err: ErrorUnidadDesincronizada
  pending existe final: False (no resucita)
  RESULTADO: CERRADO
  ```

**No hay agujero de reentrancia.** No se exige CAS fuera del modelo.

---

## 4. C-W4-01 (stale U / resurrección) — CLOSED

`publicar_efecto_aplicado`, `recover_effect` y los productores/marcar sincronizan con el
durable vigente vía `_cargar_actual_exigiendo`; `_publicar_unidad(nuevo, base_esperada=…)`
exige que el durable siga siendo la base (update-only real). `os.replace` no resucita porque
la presencia se exige antes.

- Probe P1 (stale publish): `ErrorUnidadDesincronizada`, `n_subops=2` intacto.
- Probe P3 (pending eliminado): 3× fail-closed, pending no recreado.
- Probe P5 (tx mismatch): 3× fail-closed, disco intacto.
- **Sensibilidad (Y1):** con el guard revertido (lógica previa), `publicar_efecto_aplicado(U0)`
  pierde el efecto nuevo (`n_subops` 2→1); con el fix ⇒ `ErrorUnidadDesincronizada` y 2 intactos.
- Tests: `test_publicar_stale_no_pierde_efecto_nuevo`, `test_recover_stale_no_sobrescribe_durable_nuevo`,
  `test_update_tras_pending_eliminado_no_resucita`, `test_preparar_tras_pending_eliminado_no_resucita`,
  `test_tx_mismatch_publicar_recover_clean`.

---

## 5. C-W4-02 (stale clean-abort) — CLOSED

`clean_abort(u)` valida `_cargar_actual_exigiendo(u)` antes del `unlink`; toda la elegibilidad
(tipo/clase/estados/testigo/commit ausente) se evalúa sobre el durable vigente (vía
`_resolver_residuo(actual, …)`).

- Probe P4: `ErrorUnidadDesincronizada`, U1 intacta byte a byte.
- Test `test_clean_abort_stale_no_borra_u_vigente`, `test_recover_residuo_stale_no_borra`.
- Sensibilidad (Y2): con la lógica previa (`del u` + unlink) el pending U1 se borraba
  (reproducido en el review anterior, P9b `BORRA-EVIDENCIA-NUEVA`).

---

## 6. C-W4-03 (`marcar` bypass APPLIED) — CLOSED

`marcar` rechaza `APPLIED` (deriva a `publicar_efecto_aplicado`) y `UNDECIDABLE`
(fail-closed de adjudicación). `INTENT`/`NOT_APPLIED` permitidos (no tocan el fold); un valor
fuera del enum falla con `ValueError` (fail-closed, sin escritura corrupta).

Auditoría de sitios APPLIED: la **única** construcción productiva es
`construir_snapshot_aplicado(actual, effect_seq, real)` en `publicar_efecto_aplicado` (:798);
`_normalizar_estados` solo normaliza el tipo enum. **Sin bypass.**

- Probe P6: `ErrorProductorUnidad`, disco intacto.
- Sensibilidad (Y3): con la lógica previa `marcar(…,"APPLIED")` publicaba APPLIED sin efecto
  (reproducido en el review anterior, P14 `BYPASS-POSIBLE`, `validar_U ok=False`).
- Tests: `test_marcar_applied_prohibido`, `test_marcar_undecidable_prohibido`.

---

## 7. C-W4-04 (replay físico en W4) — CLOSED

Eliminado el productor físico `_ejecutar_replay` (módulo). W4 expone `EjecutorReplay`
inyectable por constructor; `_replay_y_publicar` **orquesta** (invoca → re-observa W3 → publica
solo si APPLIED). Sin ejecutor ⇒ `ErrorProgramacionUnidad` (fail-closed, sin no-op/éxito falso).

- Probe P7 (executor success sin efecto): `RECOVERY_REQUIRED`, disco `INTENT`.
- Probe P8 (executor aplica+lanza): recovery2 `APPLIED`, ejecutor 1 vez.
- Probe P9 (crash tras efecto): recovery `APPLIED`, ejecutor 0 veces.
- Tests: `test_recover_replayable_sin_ejecutor_fail_closed`,
  `test_recover_not_applied_replayable_replaya_y_publica`, `test_recover_replaya_exactamente_...`.

---

## 8. M-W4-01 (INTERNAL JOIN binding) — CLOSED

`begin_unidad(..., turno_tx_id_esperado=None)`: JOIN INTERNO exige tx esperada == vigente;
divergente o ausente ⇒ `ErrorProgramacionUnidad`. Reutiliza `turno_tx_id`/`ContextoUnidad`
(sin segundo namespace). EXTERNO sin cambios.

- Probe P12: tx ajena ⇒ `ErrorProgramacionUnidad`; tx correcta ⇒ JOIN.
- Probe T: ausencia + INTERNAL ⇒ `ErrorProgramacionUnidad`, **0 ficheros creados**.
- Tests: 4 casos JOIN + EXTERNO con pending (cardinalidad).
- Sensibilidad (Y5): con la lógica previa el JOIN aceptaba cualquier tipo/sesión.

---

## 9. POST-REPLACE RETRY (H)

Probe P10: `replace` OK + `fsync(dir)` EIO ⇒ NEW visible (`estado=APPLIED`); reintento con
`U0` ⇒ `ErrorUnidadDesincronizada`, NEW intacta. El stale guard resuelve la incertidumbre
post-publicación. Test `test_post_replace_eio_reintento_old_no_sobrescribe`.

---

## 10. REPLAY CALLBACK / CRASH (O/P/Q)

- O (retorno no autoridad): P7 — executor retorna sin efecto ⇒ W3 no demuestra APPLIED ⇒ no
  publicación.
- P (aplica+lanza): P8 — pending `INTENT` conservado; nueva recovery observa APPLIED, **no**
  re-invoca executor, publica.
- Q (crash durante replay): P9 + `test_crash_entre_efecto_y_publicacion_re_adjudica_aplicado`
  (harness real) — APPLIED físico detectado, 0 segundo replay.

---

## 11. APPLIED + FRONTERA ATÓMICA (V)

`construir_snapshot_aplicado(actual, effect_seq, real)` construye en memoria `estado := APPLIED`
**y** la frontera del fold **juntos**; `_publicar_unidad` hace **una** escritura atómica. Tests
`test_publicacion_es_una_sola_escritura_atomica`, `test_publicacion_deja_un_solo_replace_sin_tmp`.
Smoke OK.

---

## 12. W5/W6 BOUNDARY (Z) / W0-W3 FROZEN (AA)

- **0** símbolos de escritura W5 (`commit_event=`/`commit_target_sha256=`/`commit_event_orden=`).
- **0** publicación de `EstadoPartida`.
- **0** writers físicos en producto (solo menciones en docstrings).
- **0** integración de startup (`main`/`cli`/`__main__`/`__init__`/`nucleo`/`herramientas`).
- `git diff HEAD` sobre W1 (`esquemas/`), W2a (`io.py`), W2b (`testigo.py`,
  `clasificacion_storage.py`, `validacion_estricta.py`), W3 (`clasificadores.py`,
  `atribucion.py`, `fronteras.py`, `validador_u.py`, `ancla_commit.py`, `rol_apendice.py`),
  `crash_harness.py`, `scenario_runner.py`, `faults.py` ⇒ **vacío (sin cambios)**.

W6 únicamente conectará `EjecutorReplay`/productores. W5 intacta.

---

## 13. TEST SENSITIVITY (Y)

| finding | probe pre-fix (observado) | test post-fix |
|---|---|---|
| Y1 lost update | P1 pre-fix: efecto nuevo desaparece; sonda de reversión: `n_subops` 2→1 | `test_publicar_stale_no_pierde_efecto_nuevo` |
| Y2 stale clean-abort | P9b pre-fix: `BORRA-EVIDENCIA-NUEVA` | `test_clean_abort_stale_no_borra_u_vigente` |
| Y3 marcar(APPLIED) | P14 pre-fix: `BYPASS-POSIBLE`, `validar_U ok=False` | `test_marcar_applied_prohibido` |
| Y4 replay físico interno | review: scope violation | `test_recover_replayable_sin_ejecutor_fail_closed` |
| Y5 JOIN sin tx binding | review: JOIN aceptaba cualquier tx | `test_join_interno_con_tx_ajena_rechazado` |

Al menos un caso regression-sensitive por finding, con inspección de **bytes reales** del
pending. No hay mocks tautológicos.

---

## 14. GATES (AB)

| gate | resultado |
|---|---|
| W4 focal + stale (8 ficheros) | **97 passed** |
| crash boundaries | 8 passed |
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
| `ruff format --check` (paths W4) | 11 files already formatted |
| `pytest -q` | **2603 passed** |

---

## 15. FINDINGS

Ninguno Critical. Ninguno Moderate. Un Minor informativo:

**m-FINAL-01 (Minor, informativo).** `marcar` acepta `estado` como `str` y valida
`APPLIED`/`UNDECIDABLE` por comparación literal; un valor fuera del enum `EstadoEfecto` falla
con `ValueError` en `_normalizar_estados` (fail-closed, sin escritura corrupta). No requiere
corrección; se documenta el comportamiento observado. No es finding por naming/style.

---

## 16. CRITICAL

Ninguno.

## 17. MODERATE

Ninguno.

## 18. MINOR

m-FINAL-01 (informativo, arriba).

---

## 19. ADJUDICATED VERDICT

C-W4-01 CLOSED · C-W4-02 CLOSED · C-W4-03 CLOSED · C-W4-04 CLOSED · M-W4-01 CLOSED.

Modelo S1 confirmado (sin CAS/lock requerido). 0 agujero de reentrancia (revalidación
post-callback demostrada). Todas las mutaciones usan CURRENT. 0 resurrección. APPLIED sin
bypass. Replay callback no es autoridad. JOIN tx-bound. APPLIED+frontier atómica. BOOTSTRAP
no abortable. 0 W5, 0 writers productivos, 0 startup. 0 Critical, 0 Moderate.

---

```
R1-05 W4 FINAL CLOSURE APROBADO

C-W4-01 / C-W4-02 / C-W4-03 / C-W4-04 CERRADOS

M-W4-01 CERRADO

MODELO S1 CONFIRMADO

0 LOST UPDATES CONOCIDOS

0 STALE-U DESTRUCTIVO CONOCIDO

0 PENDING RESURRECTION CONOCIDA

REPLAY W4 APROBADO COMO ORQUESTACIÓN INYECTABLE

APPLIED + FRONTERA ATÓMICA APROBADA

CLEAN-ABORT RESTRINGIDO APROBADO

CONTROL_BOOTSTRAP NO CLEAN-ABORTABLE CONFIRMADO

0 COMMIT EVENTS W5

0 WRITERS PRODUCTIVOS S/N/E/CREATE

0 STARTUP INTEGRATION

W5 BOUNDARY INTACTO

LISTO PARA COMMIT W4
```

NO commit. NO W5. PARA.
