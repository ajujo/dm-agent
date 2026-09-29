# R1-05 W9 — FINAL CLOSURE REVIEW (SOL, adversarial, READ-ONLY)

> Rol: reviewer final adversarial de W9. Sin editar producto, tests, adjudicaciones ni
> evidencia histórica. Sin commit, sin staging, sin W10+. Único artefacto creado: este
> documento.
> HEAD revisado: `9c68eee909dadd4765f325e657ff3f1604eadb29`.
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md`; PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W9.

---

## 0. RAW VERDICT

**ROJO — NO APROBADO.**

```
0 Critical .......... NO — hay 1
0 Moderate .......... NO — hay 1 (derivado del Critical)
```

`pytest -q` = **3050 passed** y todos los gates de calidad verdes. El wiring productivo
W9 existe y la mayoría de hallazgos originales están efectivamente cerrados. Pero la
combinación **W6 hotfix (transiciones de dominio) + W9 (bucle productivo)** introduce una
regresión **no cubierta por ningún test**: **tras cualquier turno que escribe una
transición de dominio (evento en `E`), el siguiente COMMIT se bloquea y el REPL muere con
una excepción no capturada**, dejando la campaña atascada.

Es un defecto de integración cross-wave, exactamente el tipo de regresión que §47 pide
buscar, con reproducción determinista y sin recuperación disponible.

---

## 1. PREFLIGHT

```
git rev-parse HEAD                     → 9c68eee909dadd4765f325e657ff3f1604eadb29  ✓ exacto
git status --short                     → 31 tracked modified + untracked (W9 + correcciones)
git diff --stat                        → 31 files, 5978 insertions(+), 2453 deletions(-)
git diff --check                       → limpio
git diff --cached --stat               → vacío (0 staged)                          ✓
```

Número real de **tracked modified files = 31**. 0 staged. No se modificó nada.

---

## 2. AUTORIDAD LEÍDA

- Kernel: NK0-NK12 (en particular NK1.7-bis, NK1.5-bis-2, NK3, NK3-bis, NK3-ter, NK4.6,
  NK4.7-bis/ter/quater, NK6, NK7.2, NK8.4, NK9, NK11.1, NK11.8, NK12.2 f-quater).
- PLAN §W9 (y §6/§7/§9): 19 waves, W8b → W9 → W10, nota F-08 y nota D-W9-03.
- Reviews finales: `VERIFICACION-SOL-MAIN-LOOP-ROUTING-REVIEW-W9.md` (ROJO original,
  8 Moderate), `ADJUDICACION-CORRECCION-REVIEW-W9.md`,
  `ADJUDICACION-CORRECCION-FINAL-W9.md`, `VERIFICACION-SOL-D-W9-03-CLOSURE-REVIEW.md`,
  `HOTFIX-W6-DOMAIN-TRANSITION.md`, `GENERALIZACION-W7-EFECTOS-TOOL.md`,
  `VERIFICACION-SOL-D-W9-03-MICRO-CLOSURE.md`.
- No se usó SPEC histórica como autoridad superior.

---

## 3. CLOSURE TABLE (findings originales)

| finding | estado actual | evidencia actual (código + test/probe) |
|---|---|---|
| **D-W9-01** una sola ruta productiva M v2 | **CLOSED** | `bucle.procesar` enruta a `TurnoDurable` con `M` v2; probe S1 (`test_s1_agente_legacy_no_es_camino_con_m_v2`) prueba que `AgenteDM.responder` no es alcanzable con M v2 |
| **D-W9-02** CONTROL_NUEVA / CONTROL_CIERRE productivos | **CLOSED** | `bucle.nueva_sesion`/`cerrar_sesion` → `TurnoDurable.ejecutar_control_*`; `test_e2e_control_nueva_durable`, `test_e2e_control_cierre_durable` (2 `N` exactos) |
| **D-W9-03** routing de tools | **CLOSED en routing / regresión funcional por C1** | 62 tools, 61 PUBLIC, 45 mutantes + 16 read-only, **PUBLIC unsupported = 0** (probe propio); pero la rama de dominio está rota cross-unit (ver C1) |
| **D-W9-04** E2E con registro real | **CLOSED** | `tests/test_bucle_producto_e2e.py` usa `SesionInteractiva`+`AgenteDM`+`TurnoDurable`+`RegistroHerramientas`+`CoordinadorUnidad`+`tmp_path` reales; solo el endpoint LLM es fake |
| **F-06** writer bypass | **CLOSED** | `comando_*`/`/tool` → `_despachar_comando`/`_fase0_tool` → `TurnoDurable.ejecutar_tool`; S7 monkeypatcha `Sesion.registrar_tool_*` y no se alcanza |
| **F-07** `turno.confirmar` INTERNAL | **CLOSED** | `coordinador._despachar_confirmar` usa `despachador_interno` inyectado; `test_e2e_commit_usa_seam_internal` (`dispatch_interno==1`, `dispatch_api` 0, no ofrecida) |
| **F-08** multi-batch durable | **CLOSED** | `U.tool_batches` lista append-only; `test_tool_multi_batch.py` (27), `test_kernel_f08_consistency.py` (3); probe multi-round propio (3 respuestas, 2 batches) |
| **F-09** recovery errors | **CLOSED** | `_recuperar_pendiente` traduce `ErrorPlanificacionUnidad`→`ErrorTurnoDurable`; `test_f09_recovery_traduce_error_planificacion` |
| **F-10** NORMAL sin `S.assistant` | **CLOSED** | `_normal_incompleto_por_assistant` + nueva inferencia; `test_e2e_recovery_normal_sin_assistant_continua` |
| **F-11** `cerrar_ejecucion` | **CLOSED** | guarda `validar_u_gate` + idempotencia; `test_f11_cerrar_ejecucion_rechaza_forma_incompleta`, `test_f11_cerrar_ejecucion_idempotente` |
| **F-12** state machine | **CLOSED** | avance en `publicar_tool_batch`/`publicar_invocacion_planificada`/`publicar_efecto_aplicado`; `test_f12_trace_de_fase_normal` |
| **F-13** crash harness W0b | **CLOSED** | `scripts/r1_05/escenarios_w9.py` + `test_bucle_crash_w9_harness.py` (SIGKILL real, sin subprocess en tests) |
| **F-14** frontiers / escena | **CLOSED** | `test_e2e_readonly_real_no_deja_pending` mide `sesion_bytes_confirmados`/`narrativa_bytes_confirmados`; escena por `test_commit_target.py` |

Ninguno de los findings originales queda abierto por sí mismo. **La wave, en cambio, no
es aprobable** por el finding nuevo C1, que vive precisamente en la rama de dominio que
D-W9-03 abrió.

> Nota de proceso: todas las secciones de este review se ejecutaron de verdad sobre el
> árbol; los probes propios están en `/tmp/w9probe/` y no tocan el repo.

---

## 4. D-W9-01 — CALL GRAPH PRODUCTIVO REAL (verificado)

```
CLI/REPL → SesionInteractiva.procesar
  └─ TurnoDurable.ejecutar_normal                       (M v2 disponible)
       _recuperar_pendiente (JOIN INTERNO si U)
       BEGIN NORMAL (EXTERNO único) → ctx.tx
       producer S.user
       _bucle_llm: por respuesta LLM
         ├─ sin tool_calls → S.assistant
         └─ con tool_calls → _admitir_respuesta   (FASE 0 + planabilidad; 0 escrituras si rechaza)
              ├─ rechaza ⇒ resultados de error, NO batch, continúa
              └─ admite ⇒ _publicar_batch → por invocación:
                   _join_fase_0 → PLAN puro → publicar plan durable → ejecutar_invocacion (APPLY)
       cerrar_ejecucion (COMPLETA) → commit_unidad (R0-03 → turno.confirmar INTERNAL → unlink)

comando_*/tool → _fase0_tool → TurnoDurable.ejecutar_tool (TOOL) → COMMIT (turno_base)
/nueva → ejecutar_control_nueva (CREATE + COMMIT)
/cerrar → calcular_entradas_cierre (puro) → ejecutar_control_cierre (2 N + COMMIT)
```

Probes propios:
- dos turnos NORMAL read-only ⇒ `turno=2`, 0 pending (`/tmp/w9probe/ctrl.py`).
- `/tool` mutante `hp_xp_aplicar_dano` (PUBLIC) ⇒ HP 12→7, 1 `tool_call`/`tool_result`, 0 pending, `turno=0`.
- `/tool` INTERNAL → rechazado; desconocida → rechazada; schema inválido → rechazado (cero escritura).
- multi-round: 3 respuestas LLM, 2 de ellas con `tool_calls` ⇒ 2 batches, 1 `U NORMAL`, 3 llamadas, `turno=1` (`/tmp/w9probe/multiround.py`).

`AgenteDM.responder` sobrevive como legacy **no alcanzable con M v2** (`test_s1...`).
No hay tool loop legacy alcanzable por M v2.

---

## 5. D-W9-02 — CONTROLS (verificado)

- `CONTROL_NUEVA`: `test_e2e_control_nueva_durable` — `M.sesion_id` cambia, fichero objetivo creado, 0 pending.
- `CONTROL_CIERRE`: `test_e2e_control_cierre_durable` — 2 líneas `N` añadidas (`n_despues - n_antes == 2`), 0 pending.
- Ambos arrancan por entrada productiva (`si.nueva_sesion()` / `si.cerrar_sesion()`), no sólo helper directo.

---

## 6. FASE 0 / D-W9-04 — REGISTRO PRODUCTIVO REAL

- `_admitir_respuesta` ejecuta `_join_fase_0` (lookup → capacidad PUBLIC → schema W8a → binding
  W8b) + `_tiene_planificador` **antes** de publicar el batch. Rechazo ⇒ 0 batch, 0 mutación durable
  de esa respuesta.
- `_fase0_tool` hace lo mismo en `/tool` **antes** del BEGIN.
- El E2E construye el stack real: `SesionInteractiva` real, `AgenteDM` real,
  `RegistroHerramientas` real, `CoordinadorUnidad` real, `TurnoDurable` real, `tmp_path` real.
  Sólo el endpoint LLM es `_ClienteSecuencia` (fake controlado). **No** se sustituye el registry
  por stubs en `test_bucle_producto_e2e.py`.

Probe propio de planabilidad de todas las `PUBLIC`:
```
TOTAL=62  PUBLIC=61  INTERNAL=1
read-only=16  mutantes=45
mutating routed by pl registry = 45
mutating only read-registry = []
PUBLIC unsupported = 0
internal = ['turno.confirmar']  (API alias 'turno_confirmar', NO en esquemas_disponibles)
```

---

## 7. INVENTARIO DE TOOLS (registry real)

| métrica | valor |
|---|---|
| TOTAL | 62 |
| PUBLIC | 61 |
| INTERNAL | 1 (`turno.confirmar`) |
| read-only | 16 (`TOOLS_LECTURA`) |
| mutating (PUBLIC − read-only) | 45 |
| routed por planner real | 61 (45 mutantes + 16 read-only) |
| **PUBLIC unsupported** | **0** |

`test_w9_tool_coverage.py::test_w9_toda_public_tiene_routing_o_deuda_declarada` exige
`sin_routing == DEUDAA_DW9_03 == frozenset()`. `test_w9_readonly_planners_no_escriben`
verifica por hash del árbol que los planners read-only no escriben.

---

## 8. WRITER AUDIT / INTERNAL COMMIT / STATE MACHINE / RECOVERY

- **Writer audit:** `test_turno_durable_no_llama_writers_directos` (AST sobre `turno_durable.py`);
  `test_s7_bucle_no_usa_writers_legacy_con_m_v2` (runtime: `Sesion.registrar_tool_*` prohibidos con
  M v2). Sin bypass vivo en M v2.
- **INTERNAL commit:** `_despachar_confirmar` usa `RegistroHerramientas.dispatch_interno`; único
  fallback directo es para montajes W4-W8b sin registro. `turno.confirmar` no aparece en
  `esquemas_disponibles`.
- **State machine:** `_fase_tras_aplicar` + `_fase_normal_tras_aplicar`. `NORMAL` con batch pendiente
  → `EN_ESPERA_DE_TOOL`; batch completo y siguiente respuesta no producida → `PRODUCIENDO` (F-08/H17).
  `test_f12_trace_de_fase_normal` traza `PRODUCIENDO → EN_ESPERA_DE_TOOL → PRODUCIENDO → COMPLETA`.
- **Recovery:** `reanudar_invocaciones` materializa por `effect_seq` sin LLM; deferred appends
  consumidos sin recomputar; `test_s13_recovery_de_batch_conocido_no_llama_llm`.
- **RNG:** `test_w9_rng_sellado_no_reroll_en_apply` monkeypatcha `dados.tirar` tras el PLAN ⇒ 0 rerolls.
- **Secondary LLM:** `test_w9_planificadores_append_llm.py` + E2E `sesion.cerrar_texto` ⇒ 1 llamada
  en PLAN, 0 en APPLY/retry/recovery.

---

## 9. DOMAIN / APPENDS DIFERIDOS / CRASH / FRONTIERS

- Domain transition focal: `tests/test_w6_domain_transition.py` — 15 passed; APPLY una vez, retry
  idempotente, classifier after-state (APPLIED/NOT_APPLIED/INTEGRITY_ERROR), R0-03 reparado en
  recovery, multi-evento = 1 escritura de estado.
- Deferred append: `test_w7_multi_n_diferido_sin_prefijo_virtual`,
  `tests/test_w9_appends_diferidos.py` (23) — no future prefix, materialización ordenada, batch no
  COMPLETO con receta pendiente.
- Crash harness W0b: `test_bucle_crash_w9_harness.py` — SIGKILL real vía `scripts/r1_05/escenarios_w9.py`,
  sin `subprocess` en `tests/**`.
- Frontiers: E2E mide `sesion_bytes_confirmados` y `narrativa_bytes_confirmados` == disco.

---

## 10. REGRESSION GATES (counts reales)

| grupo | resultado |
|---|---|
| W9 focal (normal/tool/producto/control/cierre/reanudación/crash/coverage/audit/domain/deferred) | **93 passed** |
| F-08 (`test_kernel_f08_consistency` + `test_tool_multi_batch`) | 30 passed |
| W8b (capacidad/binding/confirmar no expuesta) | 59 passed |
| W8a (FASE 0 read-only/validación schema) | 25 passed |
| W7 (planning/crash/recovery/batch/planners/mutabilidad) | 57 passed |
| W6 (domain + producers) | 34 passed |
| W5 (commit/ancla) | 85 passed |
| W4 (coordinador) | 72 passed |
| W3 (clasificadores/pureza) | 27 passed |
| W2 (clasificación storage/testigo) | 40 passed |
| W1 (schemas/fronteras/migración v1→v2) | 50 passed |
| W0b (harness selfcheck) | 15 passed |
| baseline / línea base | 41 passed |
| audit (writers/rutas/dialecto) | 78 passed |

---

## 11. QUALITY GATES (reales, re-ejecutados)

```
ruff check src tests scripts            → All checks passed!              ✓
ruff format --check src tests scripts   → 283 files already formatted     ✓
mypy src/dm_agent                       → Success (88 source files)       ✓
python scripts/check_linea_base.py      → ✓ contrato de regresión válido
python scripts/check_perfil.py          → ✓ configuración válida
pytest -q                               → 3050 passed in 204.18s          ✓
```

Verde, pero **no acredita la propiedad cross-unit de C1**: ningún test del suite encadena
un turno con transición de dominio (`E`) con un segundo turno.

---

## 12. FINDING — C1 (CRITICAL)

### ID
**W9-FINAL-C1** — COMMIT del turno siguiente bloqueado tras una transición de dominio
(evento en `E`).

### Severidad
**CRITICAL** (producto inutilizable + crash del REPL). Aun rebajado a defensivo, es ≥ Moderate;
en cualquier caso rompe «0 Critical / 0 Moderate».

### Cláusula
- Kernel **NK7.2** (cobertura contigua de `E`; el `ConfirmedEventAnchor` es el prefijo
  `bytes(E)[0:eventos_byte_offset]` **más** el commit event, verificado, NK1.3 regla 1-bis).
- Kernel **NK3-ter** / NK8.4 (el turno siguiente debe poder commitear).
- Prompt §55 («domain state/event quedan incoherentes», «commit exactly-once se rompe»).

### Path / robustez de línea
- `src/dm_agent/estado/commit.py:199-233` `cobertura_contigua_eventos` /
  `_ids_reclamados_precommit`: itera **todo** `E[0:O]` y sólo reclama
  `(i)` el `evento_confirmado_id` del predecesor y `(ii)` los `EVENT_BACKED` APPLIED de la
  unidad actual. **Nunca usa `prueba_manifest.representacion.eventos_byte_offset`** para
  reconocer el prefijo confirmado del predecesor.
- `src/dm_agent/estado/coordinador.py:2812-2815` (y `:2938` en `commit_unidad`):
  `raise ErrorPrepareIlegal("COMMIT BLOQUEADO: " + motivo_cob)`.
- `src/dm_agent/estado/commit.py` **no** figura en `git diff` (idéntico a HEAD): el defecto
  es latente en W5 y queda **alcanzable** por el HOTFIX W6 (`_ejecutar_transicion_dominio`
  escribe eventos en `E` vía R0-03 `guardar_ficha`/`registrar_evento`) + el bucle W9.
- `src/dm_agent/nucleo/bucle.py:584-586`: `procesar` sólo captura `ErrorTurnoDurable`
  (`ErrorPrepareIlegal` **no** hereda de él), de modo que la excepción escapa.

### Reproducción (determinista, fuera del repo)

`/tmp/w9probe/seq3.py` (stack productivo real, endpoint LLM fake controlado):

```
turno 1:  NORMAL con tool_call hp_xp_aplicar_dano (dominio: ficha + evento en E)
          → COMMIT correcto; M.turno = 1; E = [daño_aplicado, turno_confirmado]
turno 2:  NORMAL simple
          → ErrorPrepareIlegal: COMMIT BLOQUEADO: evento '<daño_aplicado>' no reclamado
            por la unidad (NK7.2)
          → excepción NO capturada por procesar (REPL muere)
          → U queda pendiente; M.turno sigue en 1; campaña atascada
```

Salida literal:

```
t1 daño hecho
t2 EXC ErrorPrepareIlegal COMMIT BLOQUEADO: evento '073e89ec9775461c89c6ce315ec6ae64' no reclamado por la unidad (NK7.2)
pending True
turno 1
```

Estado físico tras el turno 1 (probe `/tmp/w9probe/inspect_e.py`):

```
E:  off=0    len=291  id=<daño_aplicado>  tipo=daño_aplicado
    off=292  len=1233 id=<turno_confirmado> tipo=turno_confirmado
M.eventos_byte_offset       = 292   (INICIO del commit event; el prefijo E[0:292] está confirmado)
M.eventos_prefix_sha256     = 976b9f5e...  (huella del prefijo confirmado, PRESENTE)
M.evento_confirmado_id      = <turno_confirmado>
len(E)                      = 1526
```

Es decir: el predecesor **sí** confirmó por bytes el `daño_aplicado` (prefijo `E[0:292]`,
huella `eventos_prefix_sha256` presente), pero `cobertura_contigua_eventos` no lo reconoce
porque reclama por id, no por frontera. El dato necesario para la corrección ya existe en
`M`; sólo no se consume.

Controles que aíslan la causa:
- dos turnos NORMAL read-only ⇒ OK (`turno=2`, 0 pending) `/tmp/w9probe/ctrl.py`.
- dos turnos NORMAL con `consecuencia.resolver_caida` (sólo `N`, sin `E`) ⇒ OK `/tmp/w9probe/seq2.py` (caso D).
- mutante de dominio (`hp_xp.aplicar_dano`, `ficha.*`, `combate.*`, `entidad.*`, `aventura.*`)
  seguido de **cualquier** unidad ⇒ bloqueo.

### Consecuencia
- Todo turno posterior a una mutación de dominio queda **imposible de commitear**; el
  `U` permanece, `M.turno` no avanza y cada intento vuelve a fallar en `PREPARE`.
- La excepción es no capturada ⇒ **traceback y caída del REPL** (contradice NK11.9).
- Ninguna recovery lo repara: el fallo no es de efectos físicos, sino de cobertura; el
  reintento reproduce el mismo `COMMIT BLOQUEADO`.
- Afecta al flujo productivo central (daño, curación, XP, ficha, combate, entidades),
  no a un borde raro.

### Corrección mínima (no aplicada)
En `cobertura_contigua_eventos`/`_ids_reclamados_precommit` (`estado/commit.py`): tratar el
prefijo confirmado del predecesor como cubierto — verificar
`bytes(E)[0:pm.representacion.eventos_byte_offset]` contra `eventos_prefix_sha256` y
reclamar/saltar esos registros; iterar la cobertura sólo desde dicha frontera (el commit
event sigue reclamado por `evento_confirmado_id`). Alternativa simétrica en la capa W6/W9:
que el predecesor registre TODOS los ids de su prefijo confirmado. En cualquier caso requiere
test de dos unidades encadenadas (dominio → siguiente) en el suite.

### Blocker
**BLOCKER DE W9.** El árbol no es un estado de wave correcto ni crash-safe: la regresión
vive en la rama que W9 (vía HOTFIX W6) hace alcanzable y ningún test la cubre.

---

## 13. O1 / O2 — ADJUDICACIÓN

- **O1 (Minor informativo):** `tests/test_w9_tool_coverage.py:4,33` aún dicen «D-W9-03 OPEN».
  Es comentario no normativo; `DEUDA_DW9_03 = frozenset()` y el gate asertan deuda 0. Se
  mantiene como **Minor informativo**; no se edita.
- **O2 (Minor defensa-en-profundidad):** `_mismatch_receta_efecto` compara los campos
  load-bearing (clase, writer, target, pdf/payload, bytes) pero no `target_logico`,
  `transition_kind`, `effect_kind` ni claves extra de `argumentos_normalizados`. El kernel
  f-quater enumera el conjunto requerido («clase, writer, target, payload y bytes») y los
  bytes/offset físicos se recomputan/validan por la autoridad correcta; no se encontró probe
  donde mutar esos metadatos cambie el efecto físico sin detección. **Minor informativo**.

Ninguno de los dos altera la severidad de C1.

---

## 14. 19 WAVES / W10+ BOUNDARY / BISECTABILITY

- **19 waves exactas**: W0a, W0b, W1a, W1b, W2a, W2b, W3, W4, W5, W6, W7, W8a, W8b, W9,
  W10, W11, W12, W13, W14. `grep` de `W9-bis` en `doc/ src/ tests/ scripts/` = 0.
  Secuencia `W8b → W9 → W10` intacta.
- **W10+**: no hay `bitacora_proyeccion.py` ni `arranque.py`; 0 bootstrap/scan W11, 0 guards
  W12, 0 matriz W13, 0 conformance W14, 0 migración R1-06 en el working tree.
- **Change-scope inventory (100 % explicable):**
  - F-08 architectural repair: `esquemas/unidad.py`, `estado/validador_u.py`,
    `estado/coordinador.py`, `estado/planificacion.py`, `nucleo/turno_durable.py`, tests.
  - W6 domain hotfix: `estado/coordinador.py` (`_FAMILIAS_FISICAS`, `_ejecutar_transicion_dominio`,
    `clasificar_efecto`), `test_w6_domain_transition.py`.
  - W7 generalization: `estado/planificacion.py`, `estado/coordinador.py`, tests W7.
  - W9 main-loop/routing/planners: `nucleo/bucle.py`, `nucleo/turno_durable.py`,
    `herramientas/*` (12 módulos + `planificadores.py`, `planificadores_dominio.py`,
    `planificadores_lectura.py`), `memoria/cierre_sesion.py`, `persistencia/sesion.py`, tests W9.
  - kernel/PLAN/spec: `doc/specs/2026-09-22-...md`, `doc/plans/2026-09-23-...md`,
    `doc/specs/2026-09-21-...md`.
  - Sin cambios huérfanos detectados (`commit.py` está sin modificar, que es justo la raíz de C1).
- **Commit-readiness map (conceptual, sin `git add`):** hunks mezclados en
  `estado/coordinador.py` (W6 + W7 + W9), `estado/planificacion.py` (W7 + validación),
  `esquemas/unidad.py` (F-08) y `estado/validador_u.py` (F-08 + D-W9-03). El `U` puede
  particionarse conceptualmente en A(F-08), B(W6), C(W7), D(W9), E(tests/docs), pero requiere
  cirugía hunk-level (`git add -p`). Un **único** commit W9 (con las correcciones incluidas)
  también es válido y verde.
- **Bisectabilidad:** SÍ en el sentido de que el estado final es un punto verde; NO lo está
  hoy de facto porque C1 hace que el árbol **no** sea correcto. No es un blocker de partición
  lo que impide aprobar, sino C1.

---

## 15. FINDINGS — FORMATO ROJO

### C1 — W9-FINAL-C1
- **ID:** W9-FINAL-C1
- **Severidad:** CRITICAL (deriva también Moderate si se rebaja)
- **Cláusula:** NK7.2 / NK1.3 regla 1-bis / NK3-ter / NK8.4 / NK11.9 · prompt §55
- **Path/línea:** `estado/commit.py:199-233`; `estado/coordinador.py:2812-2815,2938`;
  `nucleo/bucle.py:584-586`
- **Reproducción:** `/tmp/w9probe/seq3.py` (dos turnos NORMAL: `hp_xp_aplicar_dano` y simple)
  ⇒ `ErrorPrepareIlegal` no capturada; pending True; `turno=1`
- **Consecuencia:** campaña atascada tras cualquier mutación de dominio; crash del REPL
- **Corrección mínima:** usar la frontera confirmada por bytes del predecesor
  (`eventos_byte_offset` + `eventos_prefix_sha256`) en `cobertura_contigua_eventos`; test de
  dos unidades encadenadas
- **Blocker:** **DE W9** (el estado final no es correcto)

### M1 (derivado)
- **ID:** W9-FINAL-M1
- **Severidad:** MODERATE
- **Cláusula:** PLAN §W9 («reanudar entre etapas») / NK11.9
- **Path/línea:** `nucleo/bucle.py:584-586`
- **Reproducción:** C1: la excepción `ErrorPrepareIlegal` no hereda de `ErrorTurnoDurable`,
  por lo que `procesar` no la captura y el REPL cae
- **Consecuencia:** cualquier fallo de PREPARE/COMMIT se convierte en traceback
- **Corrección mínima:** envolver `commit_unidad` en el borde de `TurnoDurable` y traducir a
  `ErrorTurnoDurable` (o capturar `ErrorCommit` en `procesar`)
- **Blocker:** **DE W9** (mismo recorrido que C1)

No se abren más findings. O1/O2 siguen Minor informativos.

---

## 16. FINAL VERDICT

**R1-05 W9 FINAL CLOSURE REVIEW: ROJO.**

```
0 Critical  → NO (1: W9-FINAL-C1)
0 Moderate  → NO (1: W9-FINAL-M1)
```

Los findings originales (D-W9-01, D-W9-02, D-W9-03 en routing, D-W9-04, F-06, F-07, F-08,
F-09, F-10, F-11, F-12, F-13, F-14) están cerrados con evidencia actual de código + test.
La suite (3050 passed), ruff, mypy, línea base y perfil están verdes. La wave **no** puede
declararse correcta, verde, crash-safe y lista para commits bisectables porque el camino
productivo de dominio introducido por W6+W9 queda atascado en el turno siguiente.

No se corrige. No se commitea. No se pasa a W10.

**Y PARA.**
