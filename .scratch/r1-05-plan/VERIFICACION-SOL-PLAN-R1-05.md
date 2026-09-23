# VERIFICACIÓN SOL — REVIEW DEL PLAN R1-05

> **Review del PLAN DE IMPLEMENTACIÓN** `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`.
> **NO** se revisa/rediseña la SPEC. **NO** se reabre C2-LITE. **NO** se propone D21. **NO** se implementa.
> **NO** se edita automáticamente. **NO** se commitea.
>
> Autoridad normativa ÚNICA: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (APPROVED / CANONICAL).
> La SPEC v9 (`doc/specs/2026-09-21-…`) es HISTORICAL / NON-NORMATIVE y **no** se ha usado.
> Árbol real en HEAD `b19521e52edaa2a6a02fac58d01e460e676c895f` (verificado).
> Recon del PLAN: `.scratch/r1-05-plan/RECON-IMPLEMENTACION-R1-05.md`.
> Verificación local: `.scratch/r1-05-plan/VERIFICACION-PLAN-R1-05.md`.
>
> Método: lectura completa del PLAN (1488 líneas), lectura de las secciones normativas del kernel
> citadas, y comprobación empírica contra el árbol (`grep`, `sed`, lectura de módulos). Cada C/M se ha
> verificado **personalmente** contra PLAN + kernel + árbol.

---

## 1. Raw verdict

**ROJO.** El PLAN **no** puede ejecutarse wave por wave manteniendo el repo correcto/crash-safe/verde/
bisectable sin una dependencia futura en al menos un punto crítico:

- **1 BLOCKER** (orden de waves que deja `turno.confirmar` —escritor normativo de `M`— **alcanzable
  externamente** entre W8 y W9b, contra NK11.1/NK11.8, con riesgo de corrupción de `M`).
- **2 MODERATE** (predicado NK13 `aborto_limpio_permitido` sin wave; dependencia circular W10↔W12 por
  el escalón 8 de proyección; y el timing de FASE 0 respecto de W8).
- **1 MODERATE** adicional (split W4a/W4b de `PUBLICAR_EFECTO_APLICADO` que puede publicar `APPLIED`
  sin la coherencia de frontera exigida por N38/C-8).
- **2 MINOR** (tests existentes que rompen en W1a sin estar listados; conteo "14 waves" vs 20 reales).

La cobertura SPEC→PLAN es **muy alta** salvo **NK13**; la disciplina writer/recovery es correcta en
todas las waves excepto por el orden FASE 0/gate; el resto de la estructura es sólido.

---

## 2. Coverage (Review A) — mapa kernel → wave → tests

Mapa construido **independientemente** (no copiado del PLAN). Se comprueban los 22 requisitos del
encargo más las secciones normativas del kernel.

| requisito kernel | wave | test | veredicto |
|---|---|---|---|
| NK1.1 `M` v2 + NK1.9 gate | W1a | `test_estado_partida_v2.py` | cubierto |
| NK1.2 `PruebaManifest` | W1a | `test_unidad_schemas_fronteras.py` | cubierto |
| NK1.3 `SessionFrontier`/`ConfirmedPrefix` + K1.3-bis | W1a | `test_unidad_schemas_fronteras.py` | cubierto |
| NK1.3 r.1-bis `ConfirmedEventAnchor` / `verificar_commit_event_confirmado` | W3 + W5 | `test_ancla_commit.py`, `test_ancla_commit_integration.py` | cubierto |
| NK1.4 `TurnoPendiente` | W1b | `test_turno_pendiente_schema.py` | cubierto |
| NK1.5/quater `EfectoPersistido` | W1b | `test_efecto_persistido.py` | cubierto |
| NK1.5-bis multi-evento | W3 | `test_clasificadores.py` | cubierto |
| NK1.5-bis-2 `effect_seq` | W1b/W4a | `test_efecto_persistido.py`, `test_coordinador_producers.py` | cubierto |
| NK1.5-ter `ArtifactRef`/binding | W1a/W3 | `test_unidad_schemas_fronteras.py`, `test_validar_u.py` | cubierto |
| NK1.6 `PruebaAppend` A/B | W1b | `test_efecto_persistido.py` | cubierto |
| NK1.7/7-bis `replay_envelope`/`ExpectedAfterState`/`DueñoEscritor` | W1a/W1b | `test_unidad_schemas_fronteras.py` | cubierto |
| NK1.8/1.9 `Operacion`/`Suboperacion` | W1b | `test_operacion_suboperacion.py` | cubierto |
| NK1.10 identidad `NAMESPACE_R1_05` | W3 | `test_identidad_r1_05.py` | cubierto |
| NK1.11/bis residuo + allowlist | W1b/W3 | `test_testigo_storage_schema.py`, `test_clasificadores.py` | cubierto |
| NK3-bis/NK3-ter `fase_ejecucion` | W1b/W4a | `test_turno_pendiente_schema.py`, `test_coordinador_incompleta.py` | cubierto |
| NK4 productores | W4a | `test_coordinador_producers.py` | cubierto |
| NK4.7-bis/ter/quater `LLMToolBatch`/`ToolInvocationPlan` | W1b/W7 | `test_tool_batch_schema.py`, `test_tool_planning.py`, `test_mutabilidad_efectos_reales.py` | cubierto |
| NK4.8 guard camino directo | W11 | `test_auditoria_rutas_mutacion.py` (ampliado), `test_auditoria_guards_r1_05.py` | cubierto |
| NK5/NK5.1 clasificadores | W3 | `test_clasificadores.py` | cubierto |
| NK6 `RECOVER_EFFECT` | W4a | `test_coordinador_recover_effect.py` | cubierto (salvo rama clean-abort, ver F2) |
| NK6.2 transición durable tras replay | W4b | `test_coordinador_crash_aplicado.py` | cubierto |
| NK6.4 gate `PREPARE` | W5 | `test_commit_prepare.py` | cubierto |
| NK7.1 existencia fronteras por tipo×fase | W3 (implícito en `validar_U` c-bis) | `test_validar_u.py` | cubierto (no nombrado; ver §16) |
| NK7.2 cobertura contigua | W5 | `test_commit_prepare.py` | cubierto |
| NK7.3 `PUBLICAR_EFECTO_APLICADO` | W3/W4a/W4b | `test_coordinador_publicar_aplicado.py` | cubierto con reserva (F4) |
| NK7.4 `frontier_objetivo_esperado` | W3 | `test_frontier_objetivo_esperado.py` | cubierto |
| NK8.2 BEGIN | W4a | `test_coordinador_begin.py` | cubierto |
| NK8.3/8.3bis recovery | W4a/W10 | `test_coordinador_recover_effect.py`, `test_arranque_precedencia.py` | cubierto |
| NK8.4 protocolos por clase | W8 | `test_bucle_*` | cubierto |
| NK8.4bis bitácora proyección | W12 | `test_bitacora_proyeccion.py` | cubierto, pero ver F3 (orden) |
| NK8.5 `TestigoStorage`/`inventario_productivo` | W1b/W2b | `test_testigo_storage_schema.py`, `test_inventario_testigo.py` | cubierto |
| NK9.1 R0-03 primero | W5 | `test_commit_orden.py` | cubierto (implícito) |
| NK9.2-NK9.6 PREPARE/COMMIT/TARGET | W5 | `test_commit_*.py` | cubierto |
| NK9.7 idempotencia COMMIT | W5 | `test_commit_preflight.py` | cubierto (implícito) |
| NK10 reconciliación | W5 | `test_reconciliacion.py` | cubierto |
| NK11.1 FASE 0 + INTERNAL gate | W9a/W9b | `test_validacion_schema*.py`, `test_capacidad_internal.py` | **orden defectuoso (F1/F5)** |
| NK11.2/11.2-bis admisión/precedencia | W10 | `test_arranque_precedencia.py` | cubierto con reserva (F3) |
| NK11.3 bootstrap | W10 | `test_bootstrap.py`, `test_bootstrap_abort.py` | cubierto |
| NK11.4 validadores estrictos | W2b | `test_validacion_estricta_*.py` | cubierto |
| NK11.4-bis `atribuir_tail` | W3 | `test_atribuir_tail.py` | cubierto |
| NK11.4-ter CREATE lifecycle | W6 | `test_producer_create.py` | cubierto |
| NK11.5 validador schema | W9a | `test_validacion_schema.py` | cubierto |
| NK11.6 binding campaña | W9b | `test_binding_campana.py` | cubierto |
| NK11.7 preflight semántico 2 niveles | W5/W9b (implícito) | — | cubierto parcialmente (ver §16) |
| NK11.8 `turno.confirmar` | W5/W9b | `test_capacidad_internal.py` | **orden defectuoso (F1)** |
| NK11.9 CLI fatal/recuperable | W9b (invariante) | — | sin test explícito (Minor) |
| NK12 `validar_U` | W3 | `test_validar_u.py`, `test_validar_u_matriz_ka.py` | cubierto |
| NK12.3 clasificación storage | W2b | `test_clasificacion_storage.py` | cubierto |
| NK12.4 frontera avance | W3/W4b | `test_frontier_objetivo_esperado.py` | cubierto |
| NK12.5 qué es INVALID | W3 | `test_validar_u.py` | cubierto |
| NK13 aborto limpio | **NINGUNA** | **NINGUNO** | **GAP (F2)** |
| NK14 primitivas durables | W2a | `test_io_durable*.py` | cubierto |
| NK14.1 migrador v1→v2 (forma) | W1a | `test_migracion_001_v1_a_v2.py` | cubierto |
| NK15 A1-A63 conformidad | W14 | `test_conformance_r1_05.py` | cubierto (con F2) |

**Requisitos del encargo explícitamente cubiertos:** EstadoPartida v2 (W1a), TurnoPendiente (W1b),
fase_ejecucion (W1b/W4a), effect_seq (W1b/W4a), ConfirmedPrefix (W1a), ConfirmedEventAnchor (W3/W5),
validar_U (W3), atribuir_tail (W3), frontier_objetivo_esperado (W3), strict validation (W2b),
coordinator (W4a/W4b), recovery (W4a), PREPARE/COMMIT/TARGET (W5), S/N/E producers (W6), CREATE (W6),
LLMToolBatch (W1b/W7), ToolInvocationPlan (W1b/W7), TestigoStorage (W1b/W2b), clean-abort (**GAP**),
bootstrap (W10), bitácora projection (W12), startup precedence (W10), product guards (W11).

**Finding A1 (F2):** `NK13` / `aborto_limpio_permitido` / `storage_limpio_respecto_al_begin` no
aparecen en el PLAN ni en sus artefactos (grep: 0 ocurrencias). El encargo lo lista como requisito
("clean-abort") y el kernel lo define con criterios A11/A22/A28/A31/A42.

---

## 3. Wave dependency review (Review B)

Para cada wave: (1) estado durable nuevo que puede producir; (2) reader; (3) validator; (4) recovery;
(5) ¿crash deja estado que sólo una wave posterior interpreta?; (6) ¿commit coherente aislado?

| wave | (1) durable nuevo | (2) reader | (3) validator | (4) recovery | (5) dep. futura | (6) bisectable |
|---|---|---|---|---|---|---|
| W0a | — | n/a | n/a | n/a | no | sí |
| W0b | — | n/a | n/a | n/a | no | sí |
| W1a | tipo `M` v2 (no emitido) | gate W1a | gate W1a | n/a | no | sí (rompe 2 tests; ver F6) |
| W1b | tipos `U` (no emitidos) | — | `validar_U` es W3 | n/a | no | sí |
| W2a | — | n/a | n/a | n/a | no | sí |
| W2b | — | sí | n/a | gate recovery | no | sí |
| W3 | — | sí | sí | base recovery | no | sí |
| W4a | `U` BEGIN/efectos | sí | sí (W3) | **sí (misma wave)** | no | sí (con F4) |
| W4b | `APPLIED`+frontera | sí | sí | sí | no | sí (con F4) |
| W5 | commit `M`/`C` | sí | sí | sí (preflight) | no | sí |
| W6 | producers S/N/E/CREATE | sí | sí | sí | no | sí |
| W7 | `tool_batch`/`tool_plans` | sí | sí | sí | no | sí |
| W8 | turno productivo | sí | sí | sí | **ver F1/F5** | **no del todo (F1)** |
| W9a | — | sí | sí | n/a | no | sí |
| W9b | — | sí | sí | n/a | no | sí |
| W10 | arranque | sí | sí | sí | **sí (F3: paso 8 → W12)** | **no (F3)** |
| W11 | — | n/a | n/a | n/a | no | sí |
| W12 | proyección | sí | sí | sí | **sí (F3: depende de W10)** | **no (F3)** |
| W13 | — | n/a | n/a | n/a | no | sí |
| W14 | — | n/a | n/a | n/a | no | sí |

**Findings:**
- **F1 (BLOCKER):** W8 registra `turno.confirmar` (escritor de `M`) antes de que exista el gate
  `EXTERNAL` (W9b). Ventana W8→W9b con la tool alcanzable por `/tool` y el LLM.
- **F3 (MODERATE):** W10 exige el escalón 8 (proyección) pero `regenerar_bitacora` es W12; W12
  precondiciona W10. Dependencia circular.
- **F4 (MODERATE):** W4a publica `APPLIED` sin la coherencia de frontera (que W4b añade).
- **F5 (MODERATE):** FASE 0 (W9a/W9b) posterior a la integración del bucle (W8).

---

## 4. Writer / recovery parity (Review C + F)

| writer (wave) | reader/validator previo | recovery | veredicto |
|---|---|---|---|
| `M` v2 (W5) | gate W1a + `validar_U` W3 | preflight W5 | OK |
| `U` BEGIN/efectos (W4a) | W3 | W4a | OK |
| `APPLIED`+frontera (W4a/W4b) | W3 | W4a/W4b | F4 (split) |
| `S`/`N`/`E`/`CREATE` (W6) | W3 | W4 | OK |
| `tool_batch`/`tool_plans` (W7) | W3 | W7 | OK |
| `turno.confirmar` (W5/W8) | gate **W9b (posterior)** | W5 | **F1** |
| bitácora (W12) | — | W12 | OK (F3 orden) |

**Regla "writer nuevo sin reader+validator+recovery en la misma wave o antes" = BLOCKER:**
`turno.confirmar` se registra en W8 (product flow) con su gate en W9b. Como **no** es un "writer durable
nuevo" en sentido estricto (el commit `M` ya existe desde W5), pero **sí** es un escritor productivo
que queda **alcanzable** antes de su control de acceso, lo trato como BLOCKER por el riesgo de
corrupción de `M` (severidad: "wave ordering que permite corrupción/pérdida").

**Schema rollout (Review C):** W1a/W1b introducen **tipos** sin emitirlos productivamente (correcto:
"tipo disponible" ≠ "formato emitido"). W5 es el primer emisor de `M` v2, con su gate (W1a) y validator
(W3) ya presentes. Correcto. **No hay writer de `TurnoPendiente` antes de `validar_U`/recovery.**

**Durable primitives (Review D):** `crear_pending_durable_exclusivo` (tmp+link+fsync_dir),
`actualizar_pending_atomico_durable`, `eliminar_pending_durable`, `fsync_dir`, `longitud_fisica` están
todos en W2a, antes de cualquier producer (W4a+). `os.link`/`replace` se deciden por kernel (NK14) y
árbol (POSIX local-first). Correcto. `longitud_fisica` se adelanta a W1a (necesaria por el migrador y
el gate) — aceptable (E/S pura).

**Validator/classifier before writers (Review E):** `validar_U`, clasificadores, `atribuir_tail`,
`frontier_objetivo_esperado`, `ConfirmedEventAnchor` están en W3, antes de los producers productivos
(W4a+). Correcto.

---

## 5. Commit ordering (Review G)

W5 implementa conjuntamente: PREPARE, TARGET canónico, commit event canónico, `ConfirmedEventAnchor`,
PREDECESSOR, COMMIT_PENDIENTE, TARGET, unlink-last. Tests M-before-C / after-C / TARGET-before-unlink
presentes (`test_commit_crash.py`). Correcto. No hay wave con commit parcialmente integrado.

---

## 6. Tool audit (Review H + I)

**S/N/E/CREATE (Review H):** W6 cubre `S.user/assistant/tool_call/tool_result`, `N`, `E`, `CREATE`.
El inventario del árbol (`grep registrar_entrada`) da: `consecuencia`, `escena`, `narrativa`,
`exploracion` (×2), `resumen`, `cierre_sesion` (×2), `bucle.py:639`. W7 audita todos los writers
directos (`test_auditoria_writers_directos.py`); W8 integra `CONTROL_CIERRE` (2×`N` de `cierre_sesion`)
y los JOIN de `resumen.*`/`sesion.*`. Cobertura **completa**.

**Tool planning (Review I):** W7 refactoriza `consecuencia.resolver_caida` (metadata `modifica=[]` pero
escribe `N`), `exploracion.resolver_accion`/`tirada_habilidad`, `escena.transicionar`; clasifica
mutabilidad por **efectos reales** (`test_mutabilidad_efectos_reales.py`); casos 0/1/2+ tools, crash
entre tools, crash tras mutación antes de result (`test_tool_plan_recovery.py`, `test_tool_plan_crash.py`).
Cobertura **completa**. La condición STOP de NK4.7-bis regla 8 está declarada.

**Main loop (Review J):** W8 integra el turno. El PLAN no introduce un "legacy fallback" dual: la ruta
antigua se sustituye. Ver F1/F5 (orden FASE 0/gate).

---

## 7. Startup / bootstrap (Review L)

W10 implementa la precedencia única (NK11.2-bis) y bootstrap por campaña (`test_bootstrap.py`:
P1-P8, otras campañas no bloquean; clase B ⇒ `DELEGADO_R1_06`). Correcto, **salvo F3** (paso 8).

---

## 8. R1-06 boundary (Review M — foco especial)

**Inspección:** el PLAN pone `scripts/migraciones/001_estado_partida_v1_a_v2.py` en W1a.

**Determinación exacta de qué pretende hacer:**
- W1a: "migrador idempotente, backup previo (AGENTS §16), forma de campos NK14.1. **No** migra storage
  productivo."
- §10 handoff: "El migrador `001_*` de R1-05 sólo fija la **forma** de los campos"; "Transformación de
  schemas legados (v1→v2 productivo…) R1-06".

**Veredicto:** **aceptable dentro de R1-05.** El kernel **NK14.1** manda explícitamente el migrador
"en `scripts/migraciones/001_estado_partida_v1_a_v2.py` y **cero** migración de storage real". El PLAN
lo implementa en forma (idempotente, backup, campos a `null`), con `test_migracion_001_v1_a_v2.py`, y
**no** lo aplica productivamente. El `M` v1 migrado ⇒ `RECOVERY_REQUIRED` (fail-closed). **No es
BLOCKER.** El handoff R1-06 y el migrador R1-05 son consistentes (existencia vs. aplicación productiva).

---

## 9. Crash strategy (Review P)

Cada wave que introduce una crash window incluye tests de esa ventana **en la misma wave**: W2a
(`test_io_durable_crash.py`), W4a (`test_coordinador_crash_boundaries.py`), W4b
(`test_coordinador_crash_aplicado.py`), W5 (`test_commit_crash.py`), W6 (`test_producer_crash.py`), W7
(`test_tool_plan_crash.py`), W8 (`test_bucle_crash_stages.py`), W10 (`test_arranque_crash.py`), W12
(`test_bitacora_crash.py`). W13 es la matriz E2E **acumulativa**, no la primera comprobación. Correcto.

---

## 10. Gates (Review Q)

Cada wave tiene comandos reales (`pytest`, `ruff check .`, `mypy src/dm_agent`), más
`check_perfil.py`/`check_linea_base.py` en W14. No se convierte `ruff format --check` en gate (el
repo no lo usa). Los commits que integran product flow (W8, W10) exigen la suite íntegra. Correcto.

---

## 11. Bisectability (Review R + S)

**20 waves**, cada una con responsabilidad concreta y commit propio. Los splits W1a/W1b, W2a/W2b,
W4a/W4b, W9a/W9b son **backward-dependent** (no rompen seguridad), salvo:
- **W4a/W4b:** el split de `publicar_efecto_aplicado` puede dejar W4a publicando `APPLIED` sin el fold
  (F4).
- **W9a/W9b:** correcto (W9b depende de W9a).

Ninguna wave es artificialmente pequeña sin gate independiente; ninguna depende tan estrechamente de la
siguiente que deba fusionarse, salvo la corrección de F3 (W10/W12) y F4 (W4a/W4b).

---

## 12. Findings (adjudicados)

### F1 — BLOCKER — `turno.confirmar` alcanzable externamente entre W8 y W9b

- **Waves:** W5 (crea la tool), W8 (registra/cablea), W9b (gate `EXTERNAL`).
- **Kernel:** NK11.1 (bloque B: `INTERNAL` + capacidad externa ⇒ `HerramientaNoAccesible`),
  NK11.8 ("`turno.confirmar` entra en la capacidad `INTERNAL` y **no** aparece en
  `esquemas_disponibles`; un operador **no puede** invocarla por `/tool`: el gate `EXTERNAL` la rechaza
  **antes** del `BEGIN` y **antes** de `ejecutar`… **Ninguna excepción, para ninguna tool INTERNAL**").
- **Evidencia de árbol:** `src/dm_agent/herramientas/registro.py` — `esquemas_disponibles` devuelve
  **todas** las tools registradas y `dispatch_api` no tiene gate de capacidad; `base.py` no declara
  `capacidad` (0 ocurrencias de `INTERNAL`/`capacidad` en `src/`). `bucle.py::_crear_registro` registra
  cada tool en el registro del bucle.
- **Fallo si se ejecuta tal cual:** en el commit de **W8**, `turno.confirmar` queda registrada en el
  registro productivo y **expuesta** en `esquemas_disponibles`; el LLM y `/tool` pueden invocarla y
  escribir `M` (`EstadoPartida`) con un `target` arbitrario vía `GestorTransiciones.guardar_estado`.
  Eso es exactamente el bypass que NK11.1/NK11.8 prohíben ("**No** existe la rama «entra y cae en
  `TARGET`»"). El commit W8 **no** representa un producto coherente (severidad BLOCKER: "wave ordering
  que permite corrupción/pérdida" y "missing real writer que permita bypass de R1-05").
- **Corrección mínima del PLAN:** que el gate `EXTERNAL` (omisión en `esquemas_disponibles` +
  rechazo en `dispatch_api`) entre **en la misma wave que registra la tool** (W8), o que `turno.confirmar`
  **no se registre** en el registro productivo hasta W9b (instanciándola sólo programáticamente en W5-W8),
  o que W9b se reordene **antes** de W8. Basta una de las tres; la primera es la más pequeña.

### F2 — MODERATE (MAJOR) — NK13 `aborto_limpio_permitido` sin wave ni test

- **Waves:** ninguna (W4a sólo lo menciona de pasada en `recover_effect`).
- **Kernel:** NK13 (predicado normativo `aborto_limpio_permitido(U)` y
  `storage_limpio_respecto_al_begin(U)`), NK6.1 paso 2c (invoca el predicado), A11, A22, A28, A31, A42,
  A52. `NK13` **no** aparece en el PLAN (grep: 0).
- **Evidencia de árbol:** `TestigoStorage`/`inventario_productivo`/`verificar_testigo` existen en el
  PLAN (W1b/W2b) y cubren la cláusula (4.a); pero el **predicado completo** (cláusulas 1, 2, 3, 3-bis,
  4.b-d, 5 y la precedencia REPLAY vs ABORTO) no tiene dueño.
- **Fallo si se ejecuta tal cual:** W4a `recover_effect` (NK6.1) debe ramificar por residuo y llamar a
  `aborto_limpio_permitido(U)`; sin el predicado, esa rama no puede implementarse conforme al kernel.
  W14 declara mapear **todos** los A1-A63, pero A11/A22/A28/A31/A42 no tienen test propietario
  (A31/A52 quedan cubiertos por W2b vía `verificar_testigo`; A11/A22/A28 **no**). Nota: hoy
  `RESIDUE104_ALLOWED_WRITERS = ∅` ⇒ la rama es **inalcanzable** en runtime, pero el kernel **exige**
  el predicado y sus tests; el PLAN no puede declararlo cubierto.
- **Corrección mínima del PLAN:** asignar `aborto_limpio_permitido`/`storage_limpio_respecto_al_begin`
  a una wave (W4a, o una wave corta nueva tras W4b) con sus tests A11/A22/A28 (y A31/A42/A52 ya en W2b),
  y citar NK13 en el mapa §5.

### F3 — MODERATE — dependencia circular W10 ↔ W12 (escalón 8 de proyección)

- **Waves:** W10 (arranque, precedencia única) y W12 (bitácora).
- **Kernel:** NK11.2-bis escalón 8 ("REPARAR PROYECCIONES DERIVADAS si aplica — `bitacora.md`"),
  NK8.4bis punto 4-bis (punto de detección entre recuperación y FASE 0).
- **Evidencia del PLAN:** W10 objetivo incluye "→ reparación de proyección → FASE 0"; su test
  `test_arranque_precedencia.py` aserta "`bitacora.md` sólo en el escalón 8". W12 precondición = W10 y
  amplía `arranque.py` para el escalón 8. `regenerar_bitacora` sólo existe en W12.
- **Fallo si se ejecuta tal cual:** W10 no puede pasar su propio gate (el test del escalón 8 exige
  `regenerar_bitacora`, que no existe hasta W12); W12 exige `arranque.py` de W10. Circular. El commit
  de W10 **no** es coherente aislado.
- **Corrección mínima del PLAN:** reordenar **W12 antes de W10** (la proyección y su función pura no
  dependen del arranque; sólo el hook sí), o **fusionar** el escalón 8 de W12 dentro de W10 y dejar en
  W12 sólo la regeneración/tests de la proyección. La primera es la más limpia: W12 pasa a
  precondición W10 → **W10 precondición W12**.

### F4 — MODERATE — split W4a/W4b de `PUBLICAR_EFECTO_APLICADO` puede publicar `APPLIED` sin el fold

- **Waves:** W3 (función pura de snapshot), W4a ("escritura real"), W4b ("wiring… con el fold").
- **Kernel:** NK7.3 (paso 3: `APPLIED` **y** la frontera avanzada en **una** escritura), N38, C-8
  ("Un `U` con `APPLIED` y frontera obsoleta es `INVALID`").
- **Evidencia del PLAN:** W4a lista `publicar_efecto_aplicado` como "escritura atómica real vía W2a" y
  su test `test_coordinador_recover_effect.py` incluye "`NOT_APPLIED` replayable → replay exacto +
  re-adjudicación" (que publica `APPLIED`); W4b añade la coherencia del fold. El reparto es ambiguo:
  no queda claro si la versión de W4a ya cumple NK7.3 o publica `APPLIED` con frontera stale.
- **Fallo si se ejecuta tal cual:** si W4a publica `APPLIED` sin la frontera coherente, su snapshot
  viola N38/C-8 (forma que `validar_U` rechaza). Aunque W4a no tiene llamador productivo, su propio
  recovery test fuerza la publicación. El commit W4a quedaría con una ruta que emite una forma inválida.
- **Corrección mínima del PLAN:** fusionar la coherencia del fold en la **misma** implementación de
  `publicar_efecto_aplicado` (W4a), dejando W4b para los casos de frontera restantes (N/E y `marcar`),
  o declarar explícitamente que la versión de W4a **no** publica `APPLIED` (sólo construye) y que W4b
  es quien lo publica.

### F5 — MODERATE — FASE 0 (W9a/W9b) posterior a la integración del bucle (W8)

- **Waves:** W8 (bucle) y W9a/W9b (FASE 0).
- **Kernel:** NK11.1 ("**Todo** punto de entrada externo ejecuta una **FASE 0 read-only** antes de
  `BEGIN`"; `/tool` y comandos cómodos ⇒ "FASE 0 **completa** antes del `BEGIN`"; `JOIN-FASE-0` para
  `ToolCall` del modelo, "antes de **cualquier** efecto de esa tool").
- **Evidencia del PLAN:** W8 integra el turno con "FASE 0 mínima" (no definida, sin
  `validacion_schema.py` ni gate); `validar_argumentos_herramienta` (W9a) y el gate `INTERNAL`/binding
  (W9b) llegan después.
- **Fallo si se ejecuta tal cual:** en el commit W8, el bucle abre unidades y despacha tools sin el
  validador de schema único ni el binding de campaña; un `ToolCall` con argumentos inválidos podría
  producir efectos antes de que exista la validación que el kernel exige **antes del INTENT de esa
  tool**. W8's "FASE 0 mínima" no está definida contra ninguna cláusula del kernel (que no tiene el
  concepto de "FASE 0 mínima").
- **Corrección mínima del PLAN:** reordenar W9a/W9b **antes** de W8 (FASE 0 es un prerequisito del
  bucle, no un refinamiento posterior), o definir explícitamente el alcance de "FASE 0 mínima" de W8
  y garantizar que cubre el bloque A (schema) para `/tool` y `JOIN-FASE-0`, dejando a W9a/W9b sólo la
  capacidad `INTERNAL`/binding. La primera es la más simple y coincide con F1.

### F6 — MINOR — W1a rompe tests existentes sin listarlos

- **Wave:** W1a.
- **Kernel:** NK1.1/NK1.9 (bump a v2).
- **Evidencia de árbol:** `tests/test_esquemas_f3.py:139` (`assert e.version_schema == 1`) y `:216`
  (`assert EstadoPartida(...).version_schema == 1`) fallan si el default pasa a `2`. `test_gestor_estado.py`
  y `test_campaña_transicion.py` construyen `EstadoPartida` y seguirían verdes (gate acepta 2).
- **Fallo:** el PLAN afirma "la suite sigue verde" en W1a sin listar la actualización de
  `test_esquemas_f3.py`. El commit puede seguir siendo verde **actualizando** ese test, pero el PLAN no
  lo dice.
- **Corrección mínima:** añadir `tests/test_esquemas_f3.py` a los "Cambios de tests" de W1a (ajustar
  las dos aserciones de versión a 2).

### F7 — MINOR — conteo de waves

- **PLAN §6:** "Total final: **14 waves** (W0a…W14)" — la lista contiene **20** nombres y hay **20**
  secciones `### W`. Error de conteo.
- **Corrección mínima:** corregir "14" por "20".

---

## 13. False positives / reclassifications

- **Migrador `001_*` = migración R1-06 (Review M):** **falso positivo.** NK14.1 manda el migrador en
  R1-05 con **cero** migración de storage real; el PLAN lo implementa en forma y lo deja fail-closed.
  No es BLOCKER.
- **NK7.1/NK9.1/NK9.7/NK11.7/NK12.1/NK12.4/NK12.5/NK4.2-4.5 no citados literalmente:** **no** son
  gaps: se cubren semánticamente (NK7.1/NK12.x vía `validar_U` c-bis; NK9.1/NK9.7 vía W5
  `test_commit_orden`/`test_commit_preflight`; NK4.2-4.5 vía W4a productores). Sólo **NK13** queda
  realmente sin cobertura. No se reportan como findings.
- **`exclude_none`/`filterwarnings`/`os.link`/`ruff format` (R-C1..R-C8 del RECON):** riesgos
  correctamente mitigados y declarados; **no** son findings.
- **W1b/W2a/W2b/W9a como waves "pequeñas":** **no** son artificiales; cada una tiene gate propio y
  responsabilidad concreta (Review S). No se reportan.

---

## 14. Critical

**1 Critical (BLOCKER):** F1 — `turno.confirmar` alcanzable externamente entre W8 y W9b (NK11.1/NK11.8).
## 15. Moderate

**4 Moderate:**
- F2 — NK13 `aborto_limpio_permitido` sin wave ni test (NK13/A11/A22/A28/A42).
- F3 — dependencia circular W10 ↔ W12 por el escalón 8 (NK11.2-bis/NK8.4bis).
- F4 — split W4a/W4b de `PUBLICAR_EFECTO_APLICADO` puede publicar `APPLIED` sin el fold (NK7.3/N38/C-8).
- F5 — FASE 0 (W9a/W9b) posterior a la integración del bucle (NK11.1).

## 16. Minor

- F6 — W1a rompe `tests/test_esquemas_f3.py` sin listarlo.
- F7 — conteo "14 waves" vs 20 reales.
- (documental) NK11.9 CLI fatal/recuperable sin test explícito; NK11.7 preflight semántico 2 niveles
  implícito; NK7.1/NK9.1/NK9.7 no nombrados (cubiertos semánticamente).

## 17. Architecture / spec impact

**Ninguno.** Ningún finding es un fallo del kernel ni requiere reabrir C2-LITE ni proponer D21. Todos
son correcciones de **orden de waves**, **asignación de requisito a wave** o **wording**, resolubles
dentro del PLAN sin tocar la SPEC. No se ha detectado ninguna inconsistencia del kernel: NK13 está
completo y decidido; el PLAN simplemente no lo asignó.

## 18. Adjudicated verdict

**ROJO.** No se cumple "0 Critical; 0 Moderate": hay **1 BLOCKER** (F1) y **4 MODERATE** (F2, F3, F4,
F5). No se declara `PLAN R1-05 APROBADO`.

Resumen de correcciones mínimas (ninguna toca la SPEC):
1. **F1:** gate `EXTERNAL`/`INTERNAL` en la misma wave que registra `turno.confirmar` (o no registrar
   hasta W9b, o reordenar W9b antes de W8).
2. **F2:** asignar `aborto_limpio_permitido`/`storage_limpio_respecto_al_begin` a una wave con tests
   A11/A22/A28 y citar NK13.
3. **F3:** reordenar W12 antes de W10 (o fusionar el escalón 8 en W10).
4. **F4:** fusionar la coherencia del fold en la implementación de `publicar_efecto_aplicado` (W4a).
5. **F5:** reordenar W9a/W9b antes de W8 (o definir "FASE 0 mínima" contra NK11.1 bloque A).
6. **F6/F7:** listar la actualización de `test_esquemas_f3.py` en W1a; corregir el conteo de waves.

**NO se modifica el PLAN automáticamente.** Se reportan únicamente los findings adjudicados y la
corrección mínima.

---

## Anexo — comprobaciones empíricas realizadas

| comprobación | comando | resultado |
|---|---|---|
| HEAD | `git rev-parse HEAD` | `b19521e52edaa2a6a02fac58d01e460e676c895f` |
| símbolos R1-05 en `src/` | `grep -rn` (17 nombres) | 0 ocurrencias |
| `NK13` en PLAN | `grep -c` | 0 |
| `aborto_limpio_permitido`/`storage_limpio` en PLAN/scratch | `grep -rn` | 0 |
| registry sin gate | lectura `registro.py` | `esquemas_disponibles` expone todas; sin `capacidad` |
| `base.py` sin `capacidad` | lectura | confirmado |
| writers de `N` | `grep registrar_entrada src/` | 9 call sites (consecuencia, escena, narrativa, exploracion×2, resumen, cierre×2, bucle:639) |
| tests que rompen con v2 | `sed test_esquemas_f3.py` | :139 y :216 asertan `== 1` |
| migrador en kernel | `awk NK14.1` | "Migrador idempotente… y **cero** migración de storage real" |
| conteo de waves | `grep -c "^### W"` | 20 (PLAN dice 14) |
