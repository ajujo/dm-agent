# MAPA NORMATIVO W5 — INTEGRACIÓN R0-03 / COMMIT + `turno.confirmar` INTERNA + CONFIRMED EVENT ANCHOR

HEAD inicial: `fe0a4c51ff242b97afb4db0d01caf12ef830f835` (evidence W4 R1-05).
Historia inmediata: `0be3114` (implementación W4) → `fe0a4c5` (evidence W4).
Baseline medido en este HEAD: `pytest -q` ⇒ **2603 passed** (0 tracked changes; untracked preexistentes preservados).

Autoridad normativa ÚNICA: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (kernel).
PLAN aprobado: `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W5 (líneas 774-850).
La SPEC v9 es **histórica** y **no** normativa: no se completan huecos desde ella.

---

## 0. Qué NO vuelve a decidir W5

W5 **orquesta** autoridades ya congeladas y **no decide semántica nueva**:

- **W2a** (`estado/io.py`): durabilidad (`actualizar_pending_atomico_durable`,
  `eliminar_pending_durable`, `fsync_dir`, `longitud_fisica`).
- **W2b** (`estado/testigo.py`, `validacion_estricta.py`, `clasificacion_storage.py`):
  observación física.
- **W3** (`estado/validador_u.py`, `clasificadores.py`, `atribucion.py`, `fronteras.py`,
  `ancla_commit.py`, `rol_apendice.py`, `nucleo/identidad.py`): validación, fold, adjudicación,
  ancla.
- **W4** (`estado/coordinador.py`, `estado/aborto.py`): autoridad CURRENT pending, publicación
  atómica `APPLIED`+frontera, recovery de efecto, clean-abort.
- **R0-03** (`estado/transicion.py`): contrato de transición atómica de dominio
  (`transicion_pendiente.json`; orden **estado → eventos**; `reparar` por huella).

W5 **sólo** implementa el **COMMIT del punto jugable ya confirmado**.

---

## 1. Orden durable del COMMIT (NK9.2, literal)

```
COMMIT(unidad) -> APPLIED_CTX | RECOVERY_REQUIRED
 1. reparar_transiciones(c)                                # R0-03 SIEMPRE primero (NK9.1)
 1-bis. GATE DE COMPLETITUD (NK6.4): U.fase_ejecucion != COMPLETA -> NO PREPARE
 2. clasificar TODOS los efectos (orden effect_seq)
 3. e_tail := último id físico de E
 4. sesion_bytes := len(S_objetivo); narrativa_bytes := len(N)
    e_precommit_offset := len(E); e_precommit_sha256 := sha256(bytes(E)[0:e_precommit_offset])
 4-bis. COBERTURA CONTIGUA (NK7.2) -> byte no explicado / evento válido no reclamado -> BLOQUEA
 5. TARGET := recomposición determinista (NK9.5); EstadoPartida v2 COMPLETO, UNA VEZ
 6. commit_event := construir UNA SOLA VEZ (NK9.3); id := uuid5(NAMESPACE_R1_05, f"{c}:{tx}:commit")
 7. persistir en U (UNA escritura atómica): commit_event, commit_event_orden, commit_target_sha256
      -> CLASE-A -> CLASE-B (única transición)
 8. preflight_commit(c, U) -> PREDECESSOR | COMMIT_PENDIENTE | TARGET | INVALID (NK9.4)
 9. verificar: M == TARGET; verificar_commit_event_confirmado(M, E); E[id] == U.commit_event;
    len(S)/len(N) == confirmados
10. eliminar_pending_durable(U); fsync(dir)                # SIEMPRE EL ÚLTIMO
11. sólo ahora la unidad está CERRADA
```

**Orden físico observable (SK-15/F-08):**

```
PREPARED -> ejecutar turno.confirmar interno por la maquinaria R0-03 normal -> verificar
EstadoPartida EXACTO y commit event EXACTO -> clasificar TARGET -> unlink U EL ÚLTIMO
```

**R0-03 escribió M ANTES del evento** (`transicion.py` paso 3 estado, paso 5 eventos): por eso
`M == TARGET ∧ id ∉ E ∧ E termina en O` ⇒ **COMMIT_PENDIENTE** (no `TARGET`, no `INVALID`).

---

## 2. Tabla cláusula → función W5 → precondición → input durable → mutación #1 → crash boundary → mutación #2 → crash boundary → recovery → test

| cláusula | función W5 | precondición | input durable | mutación #1 | crash boundary | mutación #2 | crash boundary | recovery | test |
|---|---|---|---|---|---|---|---|---|---|
| **NK9.1** R0-03 primero | `CoordinadorUnidad.reparar_r0_03()` (delega en `GestorTransiciones.reparar`) | campaña resoluble | `transicion_pendiente.json` | cierra `P` por huella (R0-03) | antes/después de cerrar `P` | — | — | R0-03 idempotente; reclasificar desde cero | `test_commit_orden.py` |
| **NK6.4(A)** gate completitud | `gate_prepare_legal(U, raiz)` | `fase_ejecucion == COMPLETA` | `U` | ninguna (puro) | — | — | — | `NK8.3bis`: continuar/reconciliar desde la fase | `test_commit_prepare.py` |
| **NK6.4(B)** todos APPLIED | `gate_prepare_legal(U, raiz)` | re-adjudicar AHORA (W3) | `U` + artefactos | ninguna (puro) | — | — | — | `RECOVER_EFFECT` (W4) por efecto no-APPLIED | `test_commit_prepare.py` |
| **NK6.4(C/D)** validar_U + fronteras/bindings | `validar_U` (W3) + `frontier_objetivo_esperado` (W3) | — | `U` | ninguna (puro) | — | — | — | `INVALID` ⇒ `RECOVERY_REQUIRED`, cero escrituras | `test_commit_prepare.py` |
| **NK9.2 paso 2** clasificar todos | `clasificar_efecto` (W4/W3) por `effect_seq` | — | `U` + artefactos | ninguna (puro) | — | — | — | no-APPLIED ⇒ `RECOVERY_REQUIRED` o acción NK6 | `test_commit_prepare.py` |
| **NK9.2 paso 4** O/H | `medir_prefijo_precommit(ruta_e)` | E estructuralmente válido | bytes físicos de `E` | ninguna (medida) | — | — | — | prefijo no medible ⇒ fail-closed | `test_commit_target.py` |
| **NK9.2 paso 4-bis** cobertura contigua | `cobertura_contigua(U, raiz)` | — | `U` + `S/N/E` | ninguna (puro) | — | — | — | byte no explicado ⇒ `RECOVERY_REQUIRED` | `test_commit_target.py` |
| **NK9.5** TARGET completo | `recomponer_target(U, raiz)` | — | `U` + `M` predecesor + bytes `S/N/E` | ninguna (memoria) | — | — | — | recomputable; determinista | `test_commit_target.py` |
| **NK9.6** ejes vivos | `derivar_ejes_vivos(U, raiz)` | — | `U` + combate/fichas | ninguna (puro) | — | — | — | determinista por precedencia | `test_commit_target.py` |
| **NK9.3 paso 2** commit_event canónico | `construir_commit_event(U, target, timestamp)` | id función pura de `(c, tx)` | `U` + `TARGET` | ninguna (memoria) | — | — | — | el reintento LEE de `U`; nunca reconstruye | `test_commit_target.py` |
| **NK9.3 paso 3** persistir CLASE-A→B | `_publicar_preparacion(U)` → `actualizar_pending_atomico_durable` (W2a) | TARGET + evento en memoria | `U` | `U` `CLASE-B` (3 claves, UNA escritura) | K1: antes del `replace` ⇒ `U` `CLASE-A` válida; K2: tras el `replace` ⇒ `CLASE-B` | — | — | reclasificar desde cero (ambas válidas) | `test_commit_orden.py` |
| **NK9.4** preflight | `preflight_commit(c, U)` | `U` `CLASE-B` | `U` + `M` + `E` | ninguna (puro) | — | — | — | PREDECESSOR/COMMIT_PENDIENTE/TARGET/INVALID | `test_commit_preflight.py` |
| **NK9.2 paso 8/9** despacho + verificación | `commit_unidad(U)` → `turno.confirmar` (R0-03) | preflight ≠ INVALID | `U` | **M** (vía `transicion_pendiente` + `escribir_estado_partida_por_texto`) | K2: `M` publicado / `C` ausente | **C** (append en `E`, R0-03 paso 5) | K3: `C` añadido / ack incierto; K4: `C` durable / cleanup pendiente | COMMIT_PENDIENTE ⇒ append MISMO `C`; TARGET ⇒ cero re-despacho | `test_commit_crash.py` |
| **NK9.2 paso 10** unlink U último | `eliminar_pending_durable(ruta_pending)` (W2a) | verificación superada | `U` | `U` eliminada | K5: tras el `unlink` | — | — | `unlink` idempotente (`missing_ok`) | `test_commit_orden.py` |
| **NK1.3 r.1-bis** ancla | `verificar_commit_event_confirmado(M, E)` (W3) | — | `M` + bytes `E` | ninguna (puro) | — | — | — | FAIL CLOSED si ROTO | `test_ancla_commit_integration.py` |
| **NK9.7** idempotencia | `commit_unidad` reclasifica | — | `U` + `M` + `E` | — | — | — | — | mismo `id`/`timestamp`; cero duplicado | `test_commit_preflight.py` |
| **NK10.2** reconciliación | `reconciliar_unidad_existente(c, U)` | `U` existe y válida; `M` v2 | `U` + `M` + `S/N/E` | `U` (recovery de efectos, W4) | — | `M` (commit canónico) | — | J1-J6; idempotente | `test_reconciliacion.py` |
| **NK11.8** tool interna | `TurnoConfirmar` (herramientas/turno.py) | — | — | delega en `guardar_estado` | — | — | — | NO registrada (W8b) | `test_turno_confirmar_no_expuesta.py` |

---

## 3. Distinciones explícitas exigidas por el encargo

### A. U elegible para commit

`PREPARE_LEGAL(U)` (NK6.4): `fase_ejecucion == COMPLETA` **∧** todos los efectos `APPLIED`
(re-adjudicados AHORA) **∧** `validar_U` VÁLIDO/CLASE_A **∧** fronteras EXACTAS
(`sesion_objetivo_frontier == frontier_objetivo_esperado(U)`) y bindings válidos. (A) es condición
**DURA e independiente** de (B): un `NORMAL` que perdió `S.assistant` está en `PRODUCENDO`, nunca
`COMPLETA`, y **no** hay `PREPARE` aunque todos sus efectos inscritos estén `APPLIED`.

### B. EstadoPartida / manifest `M`

`M` es `estado_partida.json` (esquema v2, `EstadoPartida`) y **ya existe**: W5 **actualiza su
contrato**, no introduce un segundo manifest. **Prohibido** crear `checkpoint.json`,
`manifest.json`, `confirmed_state.json` paralelos. El escritor es
`GestorTransiciones.guardar_estado(..., "estado_partida", "estado_partida.json", TARGET)` →
`GestorEstado.escribir_estado_partida_por_texto` (primitivo atómico `tmp + fsync + replace`).

### C. Canonical commit event `C`

`C` es un `Evento` (esquema `esquemas/evento.py`), construido **una sola vez** en PREPARE y persistido
en `U.commit_event` (envolvente completa de 9 campos). Serialización **canónica** = la del writer real
de `E`: `Evento.model_dump_json()` (una línea, `ensure_ascii=False` por defecto de pydantic),
terminada en `\n` por `_append_linea_duradera`. Carga canónica (NK1.10):
`id == uuid5(NAMESPACE_R1_05, f"{c}:{tx}:commit").hex`; `tipo` = tabla por clase; `tool ==
"turno.confirmar"`; `datos` = TARGET canónico completo + `campaña_id`/`turno_tx_id` + fronteras
portantes; `version_schema == 1`.

### D. `transicion_pendiente` R0-03

R0-03 sigue siendo la autoridad de **atomicidad lower-level** de la mutación de dominio de `M`:
`transicion_pendiente.json` con `ruta_rel="estado_partida.json"` y la **huella** del texto de `M`.
**No** se reemplaza por `TurnoPendiente`; son niveles distintos. **Una sola** transición R0-03 cubre
el commit: `pre-state = M predecesor`, `target-state = M == TARGET`, `intent = pendiente con huella`,
`publication = escribir_estado_partida_por_texto`, `commit event = append C` (R0-03 paso 5), `cleanup
= unlink pendiente`.

### E. ConfirmedEventAnchor

`(O, H, CID, C)` con `O := M.eventos_byte_offset` (INICIO de `C`, **no** EOF),
`H := M.eventos_prefix_sha256 == sha256(bytes(E)[0:O])` (**excluye** `C`), `CID :=
M.evento_confirmado_id == C.id`, `C` empieza EXACTAMENTE en `O`. Verificación W3:
`verificar_commit_event_confirmado(M, E)` (7 pasos).

### F. Eliminación/finalización de `turno_pendiente`

`U` se elimina **sólo** tras: `M == TARGET` (round-trip de TODOS los campos), `verificar_commit_event_
confirmado(M, E)` OK, `E[C.id] == U.commit_event` byte a byte, `len(S)/len(N)` confirmadas. Es el
**ÚLTIMO** paso (`eliminar_pending_durable` + `fsync(dir)`). **Prohibido** borrar `U` tras escribir `M`
solamente, o con anchor inválido, o con R0-03 pendiente.

### G. Retry/recovery del commit

- **PREDECESSOR**: `M` predecesor ∧ `C.id ∉ E` ⇒ **un** despacho con el evento persistido.
- **COMMIT_PENDIENTE**: `M == TARGET` (campos) ∧ `C.id ∉ E` ∧ `E` termina EXACTAMENTE en `O` ∧
  `sha256(bytes(E)[0:O]) == H` ⇒ R0-03 completa el append del **MISMO** `C`; **cero** reconstrucción.
- **TARGET**: commit físico YA demostrado ⇒ **cero** despacho; verificar + `unlink U` + `fsync`.
- **INVALID**: `RECOVERY_REQUIRED`, cero escrituras.

---

## 4. Anti-autorreferencia (FOCO CRÍTICO)

`M` contiene `offset/hash/id` que anclan `C`; `C.datos` contiene `M`. La construcción respeta el
esquema congelado:

- `H = sha256(E[0:O])` = **solo** los bytes anteriores a `C`. **Prohibido** `sha256(prefix + C)`
  dentro de `M`; **prohibido** `commit_event_sha256`.
- `O` = `len(E)` medido **ANTES** de construir/apendar `C`; **nunca** post-append.
- Relación `C ↔ M` por **igualdad de contenido** (pasos 3-7 del ancla), no por huella.

Test de regresión: `H_expected = sha256(prefix)` usado por `M`; `H_wrong = sha256(prefix + C)`
rechazado por el verificador.

---

## 5. Timestamp / ID de commit

- `timestamp`: sellado **UNA** vez en PREPARE y persistido en `U.commit_event`; el reintento lo **lee**,
  no lo reconstruye (NK9.3). Sobrevive retry/recovery/crash sin regenerarse.
- `id`: `uuid5(NAMESPACE_R1_05, f"{c}:{tx}:commit").hex` — función **pura**, determinista; **nunca**
  `uuid4()`; el mismo commit ⇒ el mismo `id` en todo reintento.
- `commit_target_sha256 = sha256(TARGET_json)` (mismo serializador del conmutador, `indent=2`).

---

## 6. O = posición física real; H = prefix físico real; tail

- `O := len(bytes existentes antes de C)` — **bytes**, no chars, no líneas, no JSON count (UTF-8
  multibyte probado).
- `H := sha256(E[0:O])` del **prefijo real** en disco; no de objetos reserializados.
- **Tail preexistente**: si `E` tiene una cola posterior legítima de una `U` posterior, el nuevo `O`
  corresponde al **append físico real**; **no** se inserta `C` en mitad, **no** se trunca para colocar
  `C` en un offset deseado. `len(E) == O` se exige **sólo** en COMMIT_PENDIENTE (el orden R0-03
  escribió `M` antes del evento y el append aún no ocurrió).

---

## 7. Crash matrix W5 (fronteras físicas alrededor del orden M→C)

| id | frontera | qué queda en disco | adjudicación |
|---|---|---|---|
| K0 | antes de cualquier commit write | `U` `CLASE-A`/`CLASE-B`; `M` predecesor; `C ∉ E` | PREDECESSOR (si `CLASE-B`) o NK8.3 |
| K1 | antes del `os.replace` de la preparación | `U` `CLASE-A` válida (el `tmp` no es publicación) | reclasificar; reintentar PREPARE |
| K2 | `M` publicado / `C` aún ausente | `M == TARGET`; `E` termina en `O`; `C.id ∉ E` | **COMMIT_PENDIENTE** ⇒ append del MISMO `C` |
| K3 | `C` añadido / ack incierto | `C` físicamente en `E` en `O`; `U` presente | re-observar: si `C` canónico YA está ⇒ NO re-añadir; completar cleanup ⇒ **TARGET** |
| K4 | `C` durable / cleanup pendiente | `M == TARGET`; ancla OK; `U` presente | **TARGET**: verificar + `unlink U` + `fsync` |
| K5 | cleanup completo | sin `U`; `M` + `E` | cerrado; `verificar_commit_event_confirmado(M, E)` |
| Kp | append parcial de `C` | `E` con prefijo parcial de `C` | framing en `O` falla ⇒ **INVALID** ⇒ `RECOVERY_REQUIRED`, cero escrituras (no se "arregla") |
| Kw | wrong event en `O` | `E[O:]` empieza con otro evento | ancla exige `C` exacto en `O` ⇒ **FAIL CLOSED**; no se busca `C` más tarde |
| Kd | same id / wrong `datos` | `E` en `O` con `C.id` pero `datos != M` | integridad ⇒ `RECOVERY_REQUIRED`; no committed; no se reemplazan bytes |
| Kt | `C` exacto + tail posterior válido | bytes de `U` posterior | ancla anterior VÁLIDA; recovery no duplica `C` |

**Toda frontera es recuperable sin crear un segundo `C`.**

---

## 8. Fronteras de wave

- **W5 SÍ**: commit lifecycle, `PREPARE`/`preflight`/`TARGET`, `commit_event` canónico + su writer
  mínimo específico, publicación `M`, verificación de ancla, `unlink U` último, recovery del commit,
  `reconciliar_unidad_existente`, `turno.confirmar` como **función interna**.
- **W5 NO**: producers generales `S/N/E/CREATE` (W6), `LLMToolBatch`/`ToolInvocationPlan` (W7), FASE 0
  (W8a), capacidad `PUBLIC/INTERNAL` + binding (W8b), main loop (W9), bitácora (W10), startup (W11),
  guards (W12).
- **`turno.confirmar` NO se registra** en ningún `RegistroHerramientas` productivo: la invoca el
  coordinador por import/instancia directa. El gate `INTERNAL` llega en W8b. La escritura del commit
  event **no** activa el producer general de `E` de W6: es el writer mínimo específico del commit,
  asignado a W5.

---

## 9. Capas (dependency map)

```
W5 commit  -> W4 CURRENT authority (leer_unidad/_cargar_actual_exigiendo)
           -> W3 validation/frontier/anchor (validar_U, frontier_objetivo_esperado,
              verificar_commit_event_confirmado, commit_event_id)
           -> R0-03 transition (GestorTransiciones.guardar_estado / reparar)
           -> W2a durability (actualizar_pending_atomico_durable, eliminar_pending_durable, fsync_dir)
           -> W2b physical observation (longitud_fisica, validar_*_estricto)
```

PROHIBIDO dependency inversa: W2/W3/W4 → W5.

---

## 10. Corrección post-review: gates de `PREPARE_LEGAL` conectados (K-C1/K-C2)

El review de durabilidad (`.scratch/r1-05-impl/w5/VERIFICACION-SOL-COMMIT-R0-03-ANCHOR-DURABILITY-REVIEW-W5.md`)
detectó que dos condiciones normativas del COMMIT estaban **implementadas pero no conectadas**.
Corregido en el HEAD actual (aditivo, 0 eliminaciones):

### `PREPARE_LEGAL` real (NK6.4) — mapping función → gate

| condición | cláusula | función conectada | dónde |
|---|---|---|---|
| **(A)** fase COMPLETA | NK6.4 A | `gate_completitud` | `preparar_commit` paso 0 / `commit_unidad` |
| **(B)** todos APPLIED (re-adjudicados) | NK6.4 B | `_clasificar_todos_los_efectos` (W3 `clasificar_efecto`) | idem |
| **(C)** `validar_U` VÁLIDO/CLASE_A | NK6.4 C / N2 | **`validar_u_gate`** (K-C2) | `preparar_commit` paso 0-bis-2 / `commit_unidad` **tras** `_cargar_actual_exigiendo` |
| **(D)** frontera==fold ∧ bindings | NK6.4 D / NK7.4 | `recomponer_target`/`_fronteras_fisicas_ok`/`frontier_objetivo_esperado` | `preparar_commit` paso 1 / preflight TARGET |

### Cobertura contigua (NK9.2 paso 4-bis / NK7.2) — K-C1

- **`cobertura_contigua_eventos(u, raiz, o=O)`** se invoca:
  - en `preparar_commit`, tras medir `O = medir_prefijo_precommit(E)` y **antes** de construir el
    `TARGET` (paso 4-bis);
  - en `commit_unidad`, sobre `O = target_rec.estado.eventos_byte_offset` (camino de recovery
    PREDECESSOR/COMMIT_PENDIENTE/TARGET), **antes** del despacho.
- Cualquier byte o evento VÁLIDO no reclamado en `E[0:O]` ⇒ `ErrorPrepareIlegal` ("COMMIT
  BLOQUEADO: …") ⇒ **cero escrituras**.

### Orden normativo de los gates (NK9.2/NK9.3)

```
1. reparar_transiciones(c)                         # R0-03 (NK9.1)
2. CURRENT authority (W4 _cargar_actual_exigiendo) # stale/binding
3. gate_completitud (A) + clasificar efectos (B)   # NK9.2 1-bis/2
4. validar_U  (C)                                  # NK6.4 C / N2   [K-C2]
5. medir O/H                                        # NK9.2 3/4
6. cobertura_contigua_eventos(o=O)                 # NK9.2 4-bis   [K-C1]
7. TARGET (NK9.5) + commit_event (NK9.3)            # paso 5/6
8. preflight (NK9.4) -> PREDECESSOR/COMMIT_PENDIENTE/TARGET/INVALID
9. dispatch/mutación (turno.confirmar R0-03)
10. verificar + unlink U último
```

`validar_u_gate` y `cobertura_contigua_eventos` se exponen también como autoridad única del preflight
W5 (`verificar_gates_precommit`), de modo que recovery/reconciliación no pueden saltarse las
condiciones.

### K-M1 (strict EOF) — frontera W5/W11

El gate estructural 0.b (`validar_eventos_estricto`, NK8.3/NK11.4-bis) pertenece a `RECUPERAR_UNIDAD`
(**W11**, PLAN §W11). NK9.4 **prohíbe** exigir `len(E)==O` y el ancla identifica `C` en `O`. W5 cierra
el **commit físico demostrado**; W11 rechaza el storage estructuralmente corrupto en el arranque.
**DEFERRED BY DESIGN** (test de boundary en `tests/test_commit_gates.py`).
