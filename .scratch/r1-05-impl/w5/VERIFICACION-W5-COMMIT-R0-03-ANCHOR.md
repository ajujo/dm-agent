# VERIFICACIÓN W5 — COMMIT / INTEGRACIÓN R0-03 / CONFIRMED EVENT ANCHOR

Ticket: R1-05 — Checkpoint y autosave coherente (C2-LITE)
Wave: **W5 — INTEGRACIÓN R0-03 / COMMIT (+ `turno.confirmar` interna, SIN registro externo)**

HEAD inicial: `fe0a4c51ff242b97afb4db0d01caf12ef830f835` (evidence W4 R1-05).
Historia inmediata: `0be3114` (implementación W4) → `fe0a4c5` (evidence W4).
Baseline medido en este HEAD: `pytest -q` ⇒ **2603 passed**. 0 tracked changes; untracked
preexistentes preservados.

Autoridad normativa ÚNICA: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (kernel).
PLAN aprobado: `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W5 (líneas 774-850).
La SPEC v9 es **histórica** y **no** normativa: no se completan huecos desde ella.

---

## 1. Estado formal preflight (Paso 1)

```
git rev-parse HEAD
fe0a4c51ff242b97afb4db0d01caf12ef830f835      ✓ esperado
git log -10 --oneline
fe0a4c5 test: registra evidencia de cierre W4 R1-05
0be3114 feat: añade coordinador durable y recovery de R1-05
...                                            ✓ esperado
git status --short
0 tracked changes (untracked preexistentes preservados)   ✓
```

---

## 2. Paths nuevos / modificados

**Modificados (ADDITIVE, 0 eliminaciones):**

| path | delta | contenido |
|---|---|---|
| `src/dm_agent/estado/coordinador.py` | +375 | Métodos W5 añadidos a `CoordinadorUnidad`: `reparar_r0_03`, `_transiciones`, `_clasificar_todos_los_efectos`, `preparar_commit`, `recomponer_target`, `preflight_commit`, `commit_unidad`, `_despachar_confirmar`, `_completar_commit_pendiente`, `_evento_ya_en_o`, `_verificar_commit`; `ResultadoCommit`; helpers puros. **Ninguna línea W4 editada.** |
| `src/dm_agent/estado/transicion.py` | +44 | `GestorTransiciones.guardar_estado_confirmado` (transición R0-03 de `M` con eventos) + constante `_NOMBRE_META_ESTADO` + import `EstadoPartida`. **Ninguna línea R0-03 editada.** |

**Nuevos:**

| path | contenido |
|---|---|
| `src/dm_agent/estado/commit.py` | Lógica PURA de W5: `medir_prefijo_precommit` (O/H), `cobertura_contigua_eventos`, `recomponer_target`, `derivar_ejes_vivos`, `escena_target`, `construir_commit_event`, `sha256_target`, `preflight_commit`, `resolver_target_para_preflight`, `gate_completitud`; `Preflight`, `ErrorCommit`/`ErrorPrepareIlegal`/… |
| `src/dm_agent/estado/reconciliacion.py` | `reconciliar_unidad_existente` (NK10.2) + `DesenlaceReconciliacion`/`ResultadoReconciliacion`. |
| `src/dm_agent/herramientas/turno.py` | `TurnoConfirmar` (tool interna NK11.8, `capacidad="INTERNAL"` informativa). |
| `scripts/r1_05/escenarios_commit.py` | Escenarios de crash reales del COMMIT (`crash_commit`: `antes_m`/`despues_m`/`despues_c`). |
| `tests/_r1_05_harness/w5.py` | Fábricas W5 (montaje de unidad elegible para commit). |
| `tests/test_commit_prepare.py` | Gate de completitud A/B, frontera==fold, CLASE-A→CLASE-B, id UUID5. |
| `tests/test_commit_preflight.py` | PREDECESSOR/COMMIT_PENDIENTE/TARGET/INVALID, idempotencia, stale-U, wrong campaign. |
| `tests/test_commit_target.py` | TARGET 15 campos, O/H, escena, ejes vivos, C.datos==M. |
| `tests/test_commit_orden.py` | Orden real, unlink U último, tool interna no registrada. |
| `tests/test_commit_crash.py` | Matriz de crash M→C y recovery sin duplicado (harness W0b). |
| `tests/test_ancla_commit_integration.py` | Ancla sobre bytes reales, anti-autorreferencia, multibyte, tail, field-by-field. |
| `tests/test_reconciliacion.py` | J1-J6, idempotencia, RECONCILIATION-OWNED WRITES = 0. |
| `tests/test_turno_confirmar_no_expuesta.py` | `turno.confirmar` existe pero NO registrada (I-W13). |

Evidence: `.scratch/r1-05-impl/w5/MAPA-NORMATIVO-W5.md`,
`.scratch/r1-05-impl/w5/VERIFICACION-W5-COMMIT-R0-03-ANCHOR.md`.

---

## 3. Cláusulas W5 implementadas

NK9.1, NK9.2, NK9.3, NK9.4, NK9.5, NK9.6, NK9.7, NK6.4 (gate PREPARE), NK7.2 (cobertura
contigua), NK7.4 (frontera==fold), NK1.3 r.1-bis (ConfirmedEventAnchor), NK1.10 (identidad
UUID5), NK10.1/NK10.2 (reconciliación), NK11.8 (`turno.confirmar` interna), NK12.2 g-bis
(carga canónica del commit), N37/N38, I-W13.

---

## 4. API commit / recovery

```python
# PREPARE (NK9.3): construye TARGET + commit_event y publica CLASE-A→CLASE-B.
CoordinadorUnidad.preparar_commit(u, *, timestamp, combate_activo_personaje=None, fichas=None) -> TurnoPendiente

# PREFLIGHT (NK9.4): clasifica.
CoordinadorUnidad.preflight_commit(u) -> Preflight

# COMMIT completo (NK9.2): reparar → clasificar → PREPARE → preflight → despacho → verificar → unlink.
CoordinadorUnidad.commit_unidad(u, *, timestamp, combate_activo_personaje=None, fichas=None) -> ResultadoCommit

# R0-03 primero (NK9.1).
CoordinadorUnidad.reparar_r0_03() -> ReparacionResultado

# Reconciliación de unidad existente (NK10.2).
reconciliar_unidad_existente(coordinador, u, *, timestamp, combate_activo_personaje=None, fichas=None) -> ResultadoReconciliacion

# Tool interna (NK11.8/I-W13).
TurnoConfirmar(transiciones).ejecutar(None, campaña_id=..., target=..., eventos=[...], tipo_unidad=..., turno_tx_id=...)
```

`ResultadoCommit(preflight: Preflight, despachos: int)`; `Preflight ∈ {PREDECESSOR,
COMMIT_PENDIENTE, TARGET, INVALID}`.

**No** se conecta a startup (W11) ni al main loop (W9): `commit_unidad` sólo se invoca desde
tests/fixtures y desde `reconciliar_unidad_existente`.

---

## 5. Precondiciones de commit

`PREPARE_LEGAL(U)` (NK6.4):
- **(A)** `fase_ejecucion == COMPLETA` — condición DURA e independiente de (B);
- **(B)** TODOS los efectos `APPLIED` (re-adjudicados AHORA por W3 vía `clasificar_efecto`);
- **(C)** `validar_U` VÁLIDO (la `U` deserializa; forma CLASE-A/B coherente);
- **(D)** `U.sesion_objetivo_frontier == frontier_objetivo_esperado(U)` (N20) y bindings válidos.

Si falla cualquiera ⇒ `ErrorPrepareIlegal`, **cero** construcción de TARGET/commit_event,
**cero** escritura de `M`. La completitud **no** se infiere de `len(efectos)`.

Antes de cualquier mutación, `commit_unidad` **carga CURRENT** con la autoridad W4
(`_cargar_actual_exigiendo`): un `U` stale, de otra campaña o de otra tx ⇒
`ErrorUnidadDesincronizada`, cero escrituras.

---

## 6. EstadoPartida `M`

`M` es `estado_partida.json` (esquema v2, `EstadoPartida`) **ya existente**: W5 **actualiza su
contrato**, no introduce un segundo manifest. **No** se crean `checkpoint.json`/`manifest.json`/
`confirmed_state.json`. El único escritor es la tool `turno.confirmar` →
`GestorTransiciones.guardar_estado_confirmado` → `GestorEstado.escribir_estado_partida_por_texto`
(primitivo atómico `tmp + fsync + replace`).

Los 15 campos del `TARGET` (NK9.5): `id`, `campaña_id`, `personaje_activo_id`, `fase_actual`,
`escena_actual`, `turno`, `sesion_id`, `sesion_bytes_confirmados`, `sesion_prefix_sha256`,
`evento_confirmado_id`, `eventos_byte_offset`, `eventos_prefix_sha256`,
`narrativa_bytes_confirmados`, `narrativa_prefix_sha256`, `version_schema`.

---

## 7. Canonical commit event `C`

`C` es un `Evento` construido **UNA sola vez** (NK9.3 paso 2):

| campo | valor |
|---|---|
| `id` | `uuid5(NAMESPACE_R1_05, f"{campaña_id}:{turno_tx_id}:commit").hex` (NK1.10) |
| `tipo` | tabla NK1.10 según `U.tipo_unidad` (`turno_confirmado`/`sesion_activada`/`estado_inicializado`) |
| `tool` | `"turno.confirmar"` EXACTO |
| `timestamp` | sellado UNA vez, persistido en `U.commit_event`, NUNCA regenerado |
| `datos` | el `TARGET` canónico completo + `campaña_id` + `turno_tx_id` + `fronteras` portantes |
| `actor`/`objetivo`/`motivo` | de su clase (`actor="coordinador"`) |
| `version_schema` | `1` |

Serialización canónica: `Evento.model_dump_json()` + `\n` (el writer real de `E`,
`_append_linea_duradera`). **No** se activa el producer general de `E` de W6: el writer del commit
event es el mínimo específico del COMMIT, asignado a W5.

---

## 8. Timestamp (sellado una vez)

El `timestamp` se sella en `PREPARE` (lo aporta el llamador, `commit_unidad(timestamp=...)`) y se
persiste en `U.commit_event`. El reintento/recovery lo **LEE** de `U`, nunca lo reconstruye. Test
`test_commit_crash.py::test_recovery_despues_m_completa_por_r0_03_sin_duplicar` aserta que el
`timestamp` final == `"2026-01-01T00:00:00+00:00"` aunque la recuperación use `timestamp="2099-..."`.
**No hidden clock**: no se llama `datetime.now()`/`time.time()` en W5.

---

## 9. Event id (estable/determinista)

`commit_event_id(campaña_id, turno_tx_id)` = UUID5 con literal publicado. **Nunca** `uuid4()`. El
mismo commit ⇒ mismo `id` en todo reintento
(`test_commit_preflight.py::test_commit_event_id_es_determinista_uuid5`).

---

## 10. `O` = posición física real

`O := len(bytes existentes en E antes de C)` medida por `medir_prefijo_precommit` (única primitiva
`longitud_fisica`, W2a). Unidad = **byte** (`test_ancla_commit_integration.py::
test_offset_multibyte_es_byte_no_char`). No es `len(str)`, ni líneas, ni nº de JSON.

---

## 11. `H` = prefix físico real

`H := sha256(bytes(E)[0:O])` recomputado de los **bytes reales** del fichero. **No** de objetos
reserializados.

## 12. Anti-autorreferencia

`H` **excluye** `C`: `M` usa `sha256(prefix)`; `H_wrong = sha256(prefix + C)` es **rechazado**.
Test explícito `test_ancla_commit_integration.py::test_anti_autorreferencia_prefix_no_incluye_c`.
**No existe** `commit_event_sha256` en `M` (`test_no_existe_commit_event_sha256_en_m`).

## 13. `C.datos == M`

Igualdad **campo a campo** de los 15 campos load-bearing (`ancla_commit.CAMPOS_ESTADO_PARTIDA`).
Test `test_c_datos_difiere_de_m_rechazado_campo_a_campo` muta `turno` ⇒ ancla ROTA.

---

## 14. Integración R0-03

**Una sola transición R0-03** cubre el COMMIT:

| fase R0-03 | W5 |
|---|---|
| pre-state | `M` predecesor |
| target-state | `M == TARGET` |
| intent (pendiente) | `transicion_pendiente.json` con `ruta_rel="estado_partida.json"` y la huella del texto de `M` |
| publication | `escribir_estado_partida_por_texto` (paso 3, `tmp+fsync+replace`) |
| commit event | append de `C` (paso 5, `_append_linea_duradera`) |
| cleanup | `unlink` del pendiente (paso 6) |

`GestorTransiciones.guardar_estado_confirmado` (`transicion.py`, +44 additive) es el método
dedicado (espejo de `guardar_ficha`) que usa `_abrir`/`_escribir_por_texto`(token
`estado_partida`)/`_commit`. **No** se creó un recovery paralelo: `reparar_r0_03` reutiliza
`GestorTransiciones.reparar`. El audit `tests/test_auditoria_rutas_mutacion.py` (63 tests) sigue
verde.

## 15. Physical order M→C

R0-03 escribe **estado ANTES del evento** (`transicion.py` paso 3 estado, paso 5 eventos). Ese
orden es exactamente el que produce `COMMIT_PENDIENTE`. **No** se invirtió a `C→M`.

## 16. `transicion_pendiente`

R0-03 sigue siendo la autoridad de atomicidad **lower-level** de la mutación de dominio de `M`.
**No** se reemplazó por `TurnoPendiente` (niveles distintos: `U` = unidad jugable/control;
`transicion_pendiente` = atomicidad de la mutación de dominio).

---

## 17. Success lifecycle (test canónico)

`test_commit_orden.py::test_orden_reparar_clasificar_target_evento_preflight_commit_unlink` y
`test_commit_preflight.py::test_predecessor_cuando_m_es_predecesor_y_c_ausente`:

```
U completable → PREPARE (CLASE-B) → preflight PREDECESSOR → 1 despacho
  → M durable (turno 1) → C durable exacto → ancla W3 válida
  → E[C.id] === U.commit_event → unlink U último → fsync(dir)
  → R0-03 pendiente limpio
```

Todo sin integración W6.

## 18. Crash before M

`test_commit_crash.py::test_crash_antes_m_deja_predecesor`: `M` predecesor (turno 0),
`C ∉ E`. Adjudicación `PREDECESSOR`; recovery reintenta el COMMIT completo con el **mismo** evento.

## 19. Crash M→C

`test_crash_despues_m_deja_commit_pendiente`: `M == TARGET` (turno 1), `E` vacío (`C` ausente).
Recovery por dos vías (ambas sin duplicar):
- R0-03 pendiente vivo ⇒ `reparar` cierra por huella y apenda el evento del pendiente ⇒ TARGET
  (`test_recovery_despues_m_completa_por_r0_03_sin_duplicar`);
- R0-03 pendiente ya cerrado ⇒ `preflight` clasifica COMMIT_PENDIENTE y completa el append del
  MISMO evento (`test_commit_pendiente_sin_r0_03_se_completa_por_preflight`).

## 20. Crash during C

`test_crash_despues_c_deja_target`: `C` físicamente en `E` en `O`; `U` presente.
`test_recovery_target_no_duplica_evento`: preflight TARGET, **cero** re-despacho, `E` byte a byte
intacto, `U` eliminada.

## 21. C present / ack failure

`test_commit_preflight.py::test_target_cuando_c_ya_presente_cero_despacho`: re-observa `E`; si el
`C` canónico YA está exactamente en `O`, NO se vuelve a añadir ⇒ TARGET, `despachos == 0`; completa
el cleanup (`unlink U`).

## 22. Partial C

`test_commit_preflight.py::test_partial_c_es_invalid`: `E` con fragmento sin `\n` ⇒ framing en `O`
falla ⇒ **INVALID** ⇒ `RECOVERY_REQUIRED`, cero escrituras. **No** se "arregla" heurísticamente. El
crash harness confirma que `antes_m` deja `E` a 0 bytes (no parcial-en-ruta-publicada).

## 23. Wrong C

- evento distinto en `O` ⇒ INVALID (`test_wrong_event_at_o_es_invalid`);
- mismo `id`, `datos != M` ⇒ INVALID (`test_mismo_id_con_datos_distintos_es_invalid`);
- carga no canónica (tool distinta) ⇒ INVALID (`test_carga_canonica_rechaza_evento_aleatorio`).

Ninguna rama apenda otro `C` ni reemplaza bytes de `E`.

## 24. Valid tail

`test_ancla_commit_integration.py::test_tail_posterior_valido_no_invalida_el_ancla`: `C` exacto +
evento de una `U` posterior ⇒ el ancla anterior sigue VÁLIDA. `len(E) == O` se exige **sólo** en
COMMIT_PENDIENTE.

## 25. Corrupt tail

`test_tail_corrupto_no_afecta_al_ancla_del_commit`: cola no explicada tras `C` **no** invalida el
ancla (es materia de W2b/`atribuir_tail`). **Prefijo pre-commit** sustituido a igual longitud ⇒
ancla ROTA/fail-closed (`test_prefijo_sustituido_misma_longitud_falla_cerrado`).

## 26. Retry

`test_commit_preflight.py::test_commit_repetido_no_duplica_evento`: dos intentos no producen un
segundo `C`; el segundo con snapshot viejo es fail-closed sin tocar el disco.

## 27. Repeated recovery

`test_commit_crash.py::test_recovery_repetida_es_determinista`: recuperación varias veces ⇒
determinista, sin acumular eventos, `M` sin cambios.

## 28. Cleanup order

`transicion_pendiente` (R0-03) se limpia dentro de `_commit`/`_cerrar` de la transición; `U`
(`turno_pendiente`) se elimina **EL ÚLTIMO** (`eliminar_pending_durable` + `fsync(dir)`,
`missing_ok` idempotente). `test_commit_orden.py::test_unlink_u_es_el_ultimo_paso`: con preflight
INVALID, `U` NO se elimina.

## 29. Stale-U

`test_commit_preflight.py::test_stale_u_no_hace_commit`: `U0` stale + durable `U1` ⇒
`ErrorUnidadDesincronizada`, cero escrituras, sin bypass de la autoridad W4.

## 30. Campaign/tx binding

`test_commit_preflight.py::test_wrong_campaign_no_muta`: coordinador de otra campaña ⇒
`ErrorUnidadDesincronizada`, `M` intacto. El binding de `turno_tx_id` lo aplica
`_cargar_actual_exigiendo` (W4).

## 31. Anchor physical verification

Tras el success, `M` + `E` físicos se cargan y se ejecuta la autoridad W3
`verificar_commit_event_confirmado(M, E)` ⇒ **válido** (§A55). Además `O`/`H`/`id`/`C.datos` se
validan **independientemente** en `test_ancla_validada_independientemente` (sin construir expected
con la propia función).

## 32. UTF-8 byte offset

`test_offset_multibyte_es_byte_no_char`: prefijo con `ñáéíóú`; `O == len(bytes) != len(str)`.

## 33. Timestamp/id stability

Sellado una vez (test 19/20); id UUID5 determinista (test 9).

---

## 34-39. Regresiones (subsets reales)

| subset | resultado |
|---|---|
| W4 (`test_coordinador_*`, `test_aborto_limpio`) | **97 passed** |
| W3 (`test_validar_u*`, `test_clasificadores`, `test_ancla_commit`, `test_frontier_objetivo_esperado`, `test_atribuir_tail`, `test_rol_apendice`) | **172 passed** |
| W2b (`test_inventario_testigo`, `test_validacion_estricta_*`, `test_testigo_storage_schema`, `test_clasificacion_storage`) | (incluido en el subset de 391) |
| W2a/W0b/W1 (schemas, io, harness) | (incluido en el subset de 391) |
| audit rutas mutación | **63 passed** |
| subset combinado W2b/W2a/W0b/W1 | **391 passed** |

## 40. Focal tests W5

```
pytest tests/test_commit_prepare.py tests/test_commit_preflight.py tests/test_commit_target.py \
       tests/test_commit_orden.py tests/test_commit_crash.py tests/test_ancla_commit_integration.py \
       tests/test_reconciliacion.py tests/test_turno_confirmar_no_expuesta.py -q
→ 71 passed
```

Desglose: `test_commit_prepare.py` 6, `test_commit_preflight.py` 12, `test_commit_target.py` 10,
`test_commit_orden.py` 5, `test_commit_crash.py` 11, `test_ancla_commit_integration.py` 10,
`test_reconciliacion.py` 10, `test_turno_confirmar_no_expuesta.py` 7.

## 41. Full pytest

```
pytest -q
→ 2674 passed in 114.31s
```

Baseline 2603 + 71 nuevos W5 = 2674. **0 failed**, **0 xfail**.

## 42. ruff

```
ruff check <tracked *.py>          → All checks passed!
ruff check <archivos W5>           → All checks passed!
ruff check .                       → 16 errores, TODOS en .scratch/r1-05-impl/w4/probes/*.py
                                     (untracked preexistentes de la sesión W4; no son parte del
                                      árbol rastreado ni de W5)
```

## 43. mypy

```
mypy src/dm_agent  → Success: no issues found in 81 source files
```

## 44. check_linea_base

```
python scripts/check_linea_base.py  → ✓ contrato de regresión válido
```

Cero directivas `noqa` nuevas en `src/**` o `tests/**` (el gate anti-ampliación lo exige y pasa).

## 45. check_perfil

```
python scripts/check_perfil.py  → ✓ configuración válida
```

## 46. Format

`ruff format` aplicado a todos los paths W5 (nuevos + modificados). `git diff` del `transicion.py`
y `coordinador.py` muestra **0 eliminaciones** (cambios puramente aditivos).

---

## 47. General W6 producers = 0

`tests/test_commit_orden.py::test_despacho_usa_la_tool_interna_no_el_registro`: el COMMIT no importa
ni instancia `RegistroHerramientas`. `session`/`narrative` writers sin integración. Sólo existe el
writer mínimo del commit event (responsabilidad W5).

## 48. Main-loop integration = 0

`commit_unidad` sólo se invoca desde tests/fixtures y `reconciliar_unidad_existente`. No hay llamada
desde `nucleo/bucle.py`.

## 49. Startup integration = 0

No se expone ni se conecta `recover_commit` a ningún arranque. `reparar_r0_03`/`commit_unidad` no se
cablean en `nucleo/arranque.py` (W11).

## 50. W6 boundary

`turno.confirmar` **NO** se registra en ningún `RegistroHerramientas` productivo
(`test_turno_confirmar_no_expuesta.py`, 7 tests). El gate `INTERNAL` llega en W8b. El writer del
commit event es específico/normativo, no el producer general E.

## 51. Evidence

- `.scratch/r1-05-impl/w5/MAPA-NORMATIVO-W5.md`
- `.scratch/r1-05-impl/w5/VERIFICACION-W5-COMMIT-R0-03-ANCHOR.md` (este documento)

## 52. git status

```
 M src/dm_agent/estado/coordinador.py      (+375, additive)
 M src/dm_agent/estado/transicion.py       (+44, additive)
?? src/dm_agent/estado/commit.py
?? src/dm_agent/estado/reconciliacion.py
?? src/dm_agent/herramientas/turno.py
?? scripts/r1_05/escenarios_commit.py
?? tests/_r1_05_harness/w5.py
?? tests/test_commit_prepare.py
?? tests/test_commit_preflight.py
?? tests/test_commit_target.py
?? tests/test_commit_orden.py
?? tests/test_commit_crash.py
?? tests/test_ancla_commit_integration.py
?? tests/test_reconciliacion.py
?? tests/test_turno_confirmar_no_expuesta.py
```

Untracked preexistentes preservados (`.scratch/**`, `.claude/**`, `.qwen/**`, `doc/plans/2026-09-*`,
`context.md`, `gauntlet-overrides.md`, `review-*.md`, `scripts/_regreso/*.bak-unicode`).

## 53. Critical / Moderate conocidos

- **C-W5-01 (Moderate, declarado).** `recomponer_target` no persiste el `TARGET` (correcto, NK9.5);
  su `eventos_byte_offset` es `len(E)` **medido antes** del commit. Tras el commit, `len(E)` incluye
  `C`, así que recomponer el TARGET **post-commit** daría un `O` distinto. Resuelto con
  `resolver_target_para_preflight`: si `M.evento_confirmado_id == commit_id`, el TARGET autoritativo
  **es `M`** (con su `O`/`H` persistidos). No es un defecto: es la definición de «el commit ya
  ocurrió, `M` es la autoridad». Cubierto por `test_target_cuando_c_ya_presente_cero_despacho`.
- **C-W5-02 (Moderate, declarado).** La reconstrucción exacta del `TARGET` para un
  `COMMIT_PENDIENTE` con `O > 0` y cola posterior legítima no se ejerce en los tests de crash
  (los escenarios usan `O = 0`/`O` pequeño). El preflight usa `resolver_target_para_preflight`
  (M autoritativo) cuando el commit ya ocurrió, así que no depende de recomponer `O` post-commit.
  Sin impacto en comportamiento productivo; anotado para W6/W13.
- **Ninguno Critical.**

---

## 54. Nota de fidelidad: `ruff check .` vs árbol rastreado

El PLAN fija el gate `ruff check .`. En este HEAD, `ruff check .` reporta 16 errores **exclusivamente**
en `.scratch/r1-05-impl/w4/probes/*.py`, que son ficheros **untracked preexistentes** de la sesión W4
(no forman parte del commit ni de W5). `ruff check` sobre el **árbol rastreado**
(`git ls-files '*.py'`) y sobre **todos los paths W5** es **verde**. Se reporta la discrepancia sin
tocar los probes ajenos (§ prohibiciones: no cleanup global).

---

## 55. Corrección post-review de durabilidad (K-C1/K-C2) — HEAD actual

**Review origen:** `VERIFICACION-SOL-COMMIT-R0-03-ANCHOR-DURABILITY-REVIEW-W5.md`
(2 CRITICAL, 1 MODERATE, 1 MINOR). Resultado tras la corrección:

| finding | veredicto |
|---|---|
| **K-C1** (cobertura contigua NK9.2 4-bis no ejecutada) | **CLOSED** — `cobertura_contigua_eventos` invocada en `preparar_commit` (paso 4-bis) y `commit_unidad` (recovery); evento no reclamado ⇒ `ErrorPrepareIlegal`, 0 escrituras |
| **K-C2** (`validar_U` NK6.4 C/N2 no ejecutada) | **CLOSED** — `validar_u_gate` invocada en `preparar_commit`, `commit_unidad` (recovery) y `reconciliar_unidad_existente` (vía `commit_unidad`); forma inválida ⇒ fail-closed |
| **K-M1** (strict EOF 0.b) | **DEFERRED BY DESIGN** — 0.b es de W11 (NK8.3/PLAN §W11); NK9.4 prohíbe exigir `len(E)==O`; test de boundary congela el reparto |
| **K-min1** (`preflight_commit(CLASE-A)` → INVALID) | preservado (MINOR, sin corrección directa) |
| C-W5-01 | FALSE POSITIVE (no reabierto) |
| C-W5-02 | CLOSED (no reabierto) |

**Cambios (aditivos, 0 eliminaciones):**
- `src/dm_agent/estado/commit.py`: `validar_u_gate`, `verificar_gates_precommit` (condición C + 4-bis);
  docstring de `gate_completitud` aclara que (A)/(B) no son `PREPARE_LEGAL` completo.
- `src/dm_agent/estado/coordinador.py`: gates conectados en `preparar_commit` (0-bis-2 y 4-bis) y
  `commit_unidad` (C tras CURRENT; 4-bis sobre `O` del TARGET).
- `tests/_r1_05_harness/w5.py`: fixture canónica (`S.assistant`), `N` frontier en `M`,
  helpers `unidad_normal_sin_cierre`/`unidad_normal_rol_erroneo`/`campaña_con_predecesor_confirmado`/
  `escribir_evento_ajeno_en_e`/`unidad_normal_canonica_sobre_predecesor`.
- `scripts/r1_05/escenarios_commit.py`: segmento `assistant` válido + `narrativa` frontier en `M`.
- `tests/test_commit_gates.py` (nuevo): 14 regresiones (C1-A..E, C2-A..E, cross-gate, success,
  boundary K-M1).

**Gates tras la corrección:**

| gate | resultado |
|---|---|
| focal W5 (9 ficheros) | **85 passed** |
| W4 | 97 passed |
| W3 | 172 passed |
| W2b/W2a/W0b/W1 | 167 passed |
| audit rutas mutación | 63 passed |
| `ruff` tracked + paths W5 | All checks passed |
| `mypy src/dm_agent` | Success, 81 files |
| `check_linea_base` / `check_perfil` | ✓ / ✓ |
| `pytest -q` | **2688 passed** |

**Sensibilidad:** con los gates neutralizados (pre-fix), `commit_unidad` sobre un evento no reclamado
o una `NORMAL` sin cierre devuelve `PREDECESSOR` (commit OK) ⇒ los tests C1-A/B/C/E y C2-A/B/D/E
**fallarían** pre-fix. Demostrado con probe.
