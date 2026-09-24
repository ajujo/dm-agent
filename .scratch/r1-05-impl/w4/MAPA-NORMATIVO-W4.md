# MAPA NORMATIVO W4 — COORDINADOR + PUBLICACIÓN ATÓMICA APPLIED/FRONTERA + RECOVERY + CLEAN-ABORT

HEAD inicial: `52f627340857c039f118fd59f9cfe1540d895243` (`52f6273`, evidence W3).
Baseline: `pytest -q` = 2506 passed.

Autoridades:

- SPEC normativa ÚNICA: `doc/specs/2026-09-22-r1-05-kernel-normativo.md`
- PLAN aprobado: `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (W4: líneas 672-770)

W4 NO decide semántica nueva. Orquesta autoridades existentes:

- W2a (`estado/io.py`): ESCRIBE DURABLEMENTE.
- W2b (`estado/testigo.py`, `validacion_estricta.py`, `clasificacion_storage.py`): OBSERVA FÍSICAMENTE.
- W3 (`validador_u.py`, `clasificadores.py`, `atribucion.py`, `fronteras.py`, `ancla_commit.py`, `rol_apendice.py`): ADJUDICA SEMÁNTICAMENTE.
- W4 (`estado/coordinador.py`, `estado/aborto.py`): ORQUESTA + PUBLICA.

## 1. Tabla cláusula → función runtime → input persistente → autoridad W2/W3 → mutación durable → crash point → recovery → test

### A. Abrir / crear U

| cláusula | función runtime | persistent input | autoridad | durable mutation | crash point | recovery | test |
|---|---|---|---|---|---|---|---|
| NK8.2 paso 7 | `CoordinadorUnidad.begin_unidad(...)` | `M` (lectura), storage | W2b `inventario_productivo` (testigo), W3 `frontier_objetivo_esperado` | `crear_pending_durable_exclusivo(U)` (W2a) | antes/después de publicar U | unlink/CLASE-A → recuperable | `test_coordinador_begin.py` |
| NK3 (cardinalidad 1) | `begin_unidad` con `U` existente | `turno_pendiente.json` | — | NO escribe | — | JOIN/RECOVERY_REQUIRED | `test_coordinador_begin.py` |
| NK3 (no nested) | guard llamador interno/externo | `turno_pendiente.json` | — | NO escribe | — | JOIN/no-op | `test_coordinador_begin.py` |
| NK4.6 (no global) | `ContextoUnidad` inyectado por `ctx.tx` | `U` | — | NO escribe | — | — | `test_coordinador_producers.py` |
| NK12.4 | `begin_unidad` frontera objetivo | — | W3 `frontier_objetivo_esperado` | incluida en U | — | fold | `test_coordinador_begin.py` |

### B. Persistir pending

Toda escritura de `TurnoPendiente` PASA POR W2a:

- crear: `crear_pending_durable_exclusivo` (NUNCA `if exists(): write()`).
- actualizar: `actualizar_pending_atomico_durable`.
- eliminar: `eliminar_pending_durable`.

Serialización canónica: `serializar_turno_pendiente` (W1b). ROUNDTRIP lossless (`TurnoPendiente.model_validate`).

Path real: `campañas/<campaña_id>/turno_pendiente.json` (NK1.4, `clasificacion_storage.FICHERO_TURNO_PENDIENTE`).

### C. Enrolar / progresar efecto (productores NK4)

| productor | función | efecto durable | fase con el efecto |
|---|---|---|---|
| A (op dueña de efecto) | `ctx.tx.preparar_operacion_efecto` | UNA escritura atómica (INTENT + ordinales + sobre sellado) | misma escritura (NK4.2/NK3-ter) |
| B (subop) | `ctx.tx.preparar_suboperacion` | UNA escritura atómica | misma escritura |
| C (contenedor puro) | `ctx.tx.preparar_operacion_contenedora` | UNA escritura atómica, NO incrementa `effects_enrolled` | — |
| azúcares | `preparar_transicion` (EVENT_BACKED), `preparar_transicion_create` (CREATE_BACKED) | convergen en B | — |

IDENTIDAD DEL DUEÑO PRIMERO: `subop_seq := len(U.suboperaciones)`, `subop_id := f"{turno_tx_id}:{subop_seq}"`, `effect_seq := U.effects_enrolled`. NUNCA el llamador aporta la identidad.

### D. PUBLICAR_EFECTO_APLICADO (NK7.3) — FOCO CRÍTICO

```
publicar_efecto_aplicado(U, effect_seq, evidencia) -> ResultadoPublicacion
 1. (W4) fsync del artefacto afectado si procede / evidencia ya observada por W2b.
 2. (W3) re-adjudicar: evidencia != APPLIED → NO publicar.
 3. (W3) construir_snapshot_aplicado(U, effect_seq, evidencia) → snapshot EN MEMORIA con
    efecto.estado := APPLIED **y** sesion_objetivo_frontier := fold, JUNTOS.
 4. (W2a) actualizar_pending_atomico_durable(ruta, serializar_turno_pendiente(nuevo)) — UNA escritura.
```

Prohibido: `effect.estado = APPLIED` sin fold, o publicación en dos escrituras.
Crash points: pre-replace (old U completo), post-replace/pre-dir-fsync (old o new completo, nunca híbrido).

### E. Recovery (NK6.1/NK8.3)

```
recover_effect(U, effect_seq, observables) -> ResultadoRecovery
 1. adjudicar/observar (W2b) → clasificar (W3 classifier por clase).
    · APPLIED → publicar_efecto_aplicado (MISMA primitiva que el camino normal); no replay.
    · UNDECIDABLE → RECOVERY_REQUIRED, cero escrituras.
    · NOT_APPLIED → ramificar por modo_replay.
        REPLAYABLE → replay exacto (caller) + re-adjudicar + publicar APPLIED.
        RESIDUO104 → clean-abort si aborto_limpio_permitido(U); si no RECOVERY_REQUIRED.
        ausente/fuera enum → INVALID → RECOVERY_REQUIRED.
```

`recuperar_unidad(c, U)` arma el esqueleto con orden de admisión 0.a-0.c (W2b validación estricta + W3 atribuir_tail), SIN commit (W5).

### F. Clean-abort (NK13) — `estado/aborto.py`

```
aborto_limpio_permitido(U) :=
    tipo_unidad ∈ {TOOL, CONTROL_CIERRE}        # set CERRADO
  ∧ (1) CLASE-A (no PREPARED)
  ∧ (2) ningún efecto APPLIED ni UNDECIDABLE
  ∧ (3) todos los efectos inscritos NOT_APPLIED demostrable
  ∧ (3-bis) ningún efecto replayable
  ∧ (4) storage_limpio_respecto_al_begin(U)    # W2b verificar_testigo (igualdad EXACTA)
  ∧ (5) commit_event ausente y M == U.prueba_manifest
```

Elegibles: SOLO `TOOL` y `CONTROL_CIERRE`. `CONTROL_BOOTSTRAP` NUNCA clean-abortable (aunque lleve testigo). `NORMAL`/`CONTROL_NUEVA` NO.

Acción: `eliminar_pending_durable(U)` (W2a). NO borrar artifacts productivos. NO rollback.

### G. Nested / cardinality guards

- Un solo pending por ámbito (campaña). `begin` con U existente: llamador interno → JOIN/no-op; externo → RECOVERY_REQUIRED.
- `U` ausente + llamador interno → ERROR DE PROGRAMACIÓN.
- NUNCA singleton Python/global mutable como autoridad; la autoridad es el pending durable.

### H. Durable delete

`eliminar_pending_durable(ruta)` → `unlink + fsync_dir`. Si fsync falla → propaga (fail-closed). NO recrear pending.

## 2. Capas (dependency map)

```
W4 coordinador → W2a writes (crear/actualizar/eliminar_pending_durable)
W4 recovery   → W2b observe (inventario_productivo, validar_*_estricto, verificar_testigo)
              → W3 adjudicate (clasificar_*, atribuir_tail, validar_U, frontier_objetivo_esperado,
                              construir_snapshot_aplicado)
              → W4 action (publicar_efecto_aplicado / aborto_limpio_permitido)
```

PROHIBIDO dependency inversa: W2/W3 → W4.

## 3. Frontera W4 → W5

W4 NO implementa: PREPARE/COMMIT, `commit_event`, `commit_target_sha256`, `TARGET`, preflight, despacho `turno.confirmar`, conciliación NK10, unlink final. `U` abierta nunca llega a `PREPARE` en W4.

## 4. Frontera W4 → W6/W8b/W9/W11

W4 NO: escribe writers S/N/E reales; registra herramientas/capacidad; integra bucle; integra startup.

---

## 5. Corrección post-review (Sol, C-W4-01..04 / M-W4-01)

Modelo de concurrencia (paso 0 del encargo). **S1 monoproceso** (`src/dm_agent/estado/transicion.py:31-33`:
«un solo escritor por campaña (monoproceso). Concurrencia multi-proceso fuera de alcance») y
R1-05-K0.3 (kernel §NK0.3, línea 56: «concurrencia multi-proceso | sin ticket; el modelo de fallo es
S1 (monoproceso)»). **No hay dos mutadores concurrentes sobre el mismo `turno_pendiente.json`.** Caso
B (carrera A/B) normativamente imposible ⇒ **no** se requiere CAS/lock durable en W2a. Caso A (stale
secuencial) **sí** es posible ⇒ guard `read + compare` es suficiente y correcto.

Autoridad única. El `u` que recibe el llamador es **expectativa**, no autoridad. Helper único
`CoordinadorUnidad._cargar_actual_exigiendo(u_esperada)`: (1) presencia del pending (no resurrección),
(2) parse estricto (corrupción ⇒ fail-closed, no «diferente»), (3) binding de campaña, (4) binding de
`turno_tx_id`, (5) igualdad canónica completa `serializar_turno_pendiente(actual) ==
serializar_turno_pendiente(esperada)` (W1b, round-trip lossless). Lo usan TODAS las rutas mutantes:
`_publicar_unidad(nuevo, base_esperada=…)` (productores, `marcar`, publicación APPLIED),
`publicar_efecto_aplicado`, `recover_effect`, `clean_abort`.

Cambios de contrato:

- `CoordinadorUnidad.__init__(raiz, campaña_id, *, ejecutor_replay=None)`: el replay es **orquestación**
  inyectable (`EjecutorReplay = Callable[[EfectoPersistido], None]`). Sin ejecutor ⇒ replay necesario =
  `ErrorProgramacionUnidad` (fail-closed). W4 **no** contiene productor físico de S/N/E/CREATE.
- `_ejecutar_replay` (módulo) **eliminado**; solo queda el método orquestador que delega.
- `begin_unidad(..., turno_tx_id_esperado=None)`: JOIN INTERNO exige la tx esperada; divergente o
  ausente ⇒ `ErrorProgramacionUnidad` (NK3 RECHAZO_IDENTIDAD).
- `marcar` **rechaza** `APPLIED` (deriva a `publicar_efecto_aplicado`, NK7.3/N38) y `UNDECIDABLE`
  (desenlace fail-closed de adjudicación). `INTENT`/`NOT_APPLIED` permitidos (no tocan el fold).
- Nuevo error `ErrorUnidadDesincronizada` (stale/ausente/otra campaña/tx).
