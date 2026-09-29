# R1-05 W9 — ADVERSARIAL CLOSURE REVIEW

> MAIN LOOP / TX-JOIN / DURABLE BATCH / PLAN-APPLY / INTERNAL COMMIT / WRITER-BYPASS
> Rol: reviewer adversarial. Read-only. Sin editar producto ni tests. Sin commit.
> HEAD revisado: `9c68eee909dadd4765f325e657ff3f1604eadb29`.
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md`; PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W9.
> Nota de proceso: la implementación fue producida en la sesión previa; esta review se
> ejecuta como adjudicación independiente y **no acepta** las desviaciones por estar
> documentadas.

---

## 1. RAW VERDICT

**ROJO — NO APROBADO.** `pytest -q` = 2952 passed y todos los gates verdes, pero la
wave **no cumple** kernel + PLAN §W9:

- **0 Critical.**
- **8 Moderate** (D-W9-01..04 materializados + 4 hallazgos propios).
- Varios Minor/Informational.

La suite verde **no** mide el wiring productivo real: los tests W9 sustituyen el registro
productivo por stubs y no recorren `nueva_sesion`/`cerrar_sesion` ni las tools read-only.

---

## 2. HEAD / STATUS

```
git rev-parse HEAD                       → 9c68eee909dadd4765f325e657ff3f1604eadb29  ✓
git diff --cached --stat                 → (vacío, nada staged)                     ✓
git diff --check                         → (limpio)
git diff --stat                          → coordinador.py +21, bucle.py +77,
                                           test_auditoria_writers_directos.py +63,
                                           test_capacidad_internal.py +26
untracked src/tests                      → turno_durable.py + 7 tests W9
```

Clasificación de paths:
- Producto modificado: `src/dm_agent/estado/coordinador.py`, `src/dm_agent/nucleo/bucle.py`.
- Producto nuevo: `src/dm_agent/nucleo/turno_durable.py`.
- Tests nuevos: los 7 declarados.
- Tests modificados: los 2 declarados.
- Resto de untracked: scratch/recon y artefactos previos (ajenos a W9). No hay ningún
  path W10+ (`bitacora_proyeccion`, `arranque.py`, bootstrap) tocado.

Sin paths inesperados en producto/tests.

---

## 3. NORMATIVE OWNERSHIP (lo que W9 debe poseer)

PLAN §W9 («Ficheros previstos») es literal:

- `nucleo/bucle.py`: **construir el coordinador; envolver `procesar`/`responder` en
  FASE 0 → BEGIN NORMAL → … → COMMIT; `nueva_sesion` como `CONTROL_NUEVA`;
  `cerrar_sesion` como `CONTROL_CIERRE`; `ejecutar_tool_manual` como `TOOL`; registrar
  `turno.confirmar`.**
- `nucleo/agente.py`: **`responder` recibe `ctx.tx`; cada `ToolCall` es JOIN; persiste
  `user`/`assistant` vía producer; tool calls vía planning (W7).**
- `estado/coordinador.py`: composición de `NORMAL` (NK8.4), cierre de ejecución.

Kernel relevante: NK3 (tipos/unidad, JOIN), NK3-bis/NK3-ter (fase), NK4.6 (`ctx.tx`),
NK4.7-bis/ter/quater (batch/plan/mutabilidad real), NK4.8, NK8.2, NK8.4 (composición por
clase), NK9 (commit), NK11.1/NK11.8 (FASE 0 / `turno.confirmar`).

---

## 4. CALL GRAPH PRODUCTIVO REAL

**Antes (pre-W9):**
```
cli.repl → SesionInteractiva.procesar → AgenteDM.responder
   → Sesion.registrar_usuario / registrar_asistente          (writer directo)
   → ClienteLLM.chat → ToolCall → registro.dispatch_api(ctx=None)
        → (mutación por la tool, writer legacy) → Sesion.registrar_tool_call/result
```

**Después (con `M` v2 `disponible()==True`):**
```
cli.repl → SesionInteractiva.procesar
   → TurnoDurable.ejecutar_normal                                [bucle.py:549-558]
      → _recuperar_pendiente (JOIN INTERNO si hay U)             [turno_durable.py:453]
      → CoordinadorUnidad.begin_unidad(NORMAL, EXTERNO)          (1 BEGIN)
      → preparar_s_user → producir_efecto                        (producer S)
      → _bucle_llm(turno_durable.py:193)
          → agente.cliente.chat(...)                             (respuesta LLM)
          → si tool_calls: _publicar_batch (LLMToolBatch)        [turno_durable.py:361]
               → por invocación:
                    _join_fase_0 (capacidad/schema/binding)      [turno_durable.py:435]
                    _planificador_para → planificador puro       [turno_durable.py:406]
                    ctx.publicar_invocacion_planificada
                    co.ejecutar_invocacion (APPLY idempotente)   [turno_durable.py:401]
          → S.assistant (producer) cuando no hay más tool_calls
      → co.cerrar_ejecucion (fase := COMPLETA)                   [turno_durable.py:184]
      → co.commit_unidad → _despachar_confirmar → TurnoConfirmar  [coordinador.py:2481]
   → sin `M` v2: AgenteDM.responder (legacy)                     [bucle.py:559]
/tool → SesionInteractiva.ejecutar_tool_manual
   → _fase0_tool (resolver/capacidad/schema/binding)             [bucle.py:733]
   → TurnoDurable.ejecutar_tool (TOOL, 1 batch)                  [turno_durable.py:258]
```

**Hallazgo de grafo (confirmado por lectura + probes):**
- El camino productivo **sí** entra en `TurnoDurable` cuando `M` v2 existe. `procesar`
  **no** cae a legacy si `TurnoDurable` levanta `ErrorTurnoDurable` (lo captura y
  responde con error), salvo por la excepción no capturada descrita en F-09.
- Los **comandos cómodos** `/combate`, `/turno`, `/reacciones`, `/ficha`, `/estado`
  **no** pasan por `TurnoDurable`: van por `_dispatch_y_formatear` → legacy writers,
  aun con `M` v2 (F-06). El kernel NK3 clasifica «`/tool` y comandos cómodos» como
  punto de entrada `TOOL`.

---

## 5. D-W9-01 — `agente.py` NO MODIFICADO

**Veredicto: FINDING — Moderate.**

Razón: el PLAN §W9 lista `agente.py` de forma explícita («`responder` recibe `ctx.tx`;
cada `ToolCall` es JOIN; persiste `user`/`assistant` vía producer; tool calls vía planning
W7»). La implementación **no** modifica `agente.py` (`git diff` no lo toca) y crea un
bucle paralelo en `turno_durable._bucle_llm`. La semántica de JOIN/ctx.tx existe, pero:

1. `AgenteDM.responder` sigue siendo el camino alcanzable sin `M` v2 y conserva writers
   directos (`Sesion.registrar_*`); el PLAN manda migrarlo, no dejarlo como borde.
2. `AgenteDM.responder` es el **único** bucle para el arranque no-`M`; el PLAN quería un
   bucle que «recibe ctx.tx», no dos bucles semánticamente divergentes.
3. `_bucle_llm` reimplementa el bucle del modelo (respuesta→tools→resultado→respuesta)
   en vez de que `responder` lo haga; eso es exactamente el «camino paralelo» que el
   prompt D-W9-01 pide adjudicar.

No es Critical (el path `M` v2 no usa el legacy), pero incumple el contrato literal del
PLAN y mantiene dos pipelines.

Evidencia: `git diff --stat` (agente.py ausente); `bucle.py:549-559`;
`turno_durable.py:193-236`.

---

## 6. D-W9-02 — `CONTROL_NUEVA` / `CONTROL_CIERRE` NO WIRED

**Veredicto: FINDING — Moderate.**

PLAN §W9, literal: «`nueva_sesion` como `CONTROL_NUEVA`; `cerrar_sesion` como
`CONTROL_CIERRE`».

Realidad:
- `bucle.py:453-471` `nueva_sesion` → `Sesion.crear(...)` (legacy), sin coordinador, sin
  `CONTROL_NUEVA`.
- `bucle.py:562-581` `cerrar_sesion` → `self.cierre.cerrar_sesion` + escritura narrativa
  directa (`bucle.py:684`), sin `CONTROL_CIERRE`.
- `TurnoDurable.ejecutar_control_nueva`/`ejecutar_control_cierre` existen y se testean
  **llamándolos directamente** (`tests/test_bucle_control_nueva.py:47`,
  `tests/test_bucle_control_cierre.py:66`), pero **no hay ningún call-site productivo**.

«Helper existe y tiene test» **no** es integración (prompt §14). Dos de los cuatro tipos
de unidad de W9 (NK8.4) no son alcanzables desde el REPL. No se excusa con W11: W11 es
startup/bootstrap; `/nueva` y `/cerrar` son entrada externa de W9 (NK3 tabla).

Evidencia: `bucle.py:453,562`; `grep` de llamadas a `ejecutar_control_*` en `src/` =
solo la definición.

---

## 7. D-W9-03 — TOOLS SIN PLANNER FAIL-CLOSED (incl. read-only)

**Veredicto: FINDING — Moderate.**

`TurnoDurable._aplicar_invocacion` (`turno_durable.py:379-386`) levanta
`ErrorImpactoArquitecturaPlan` cuando `_planificador_para` devuelve `None`; y
`_planificador_para` (`:406-424`) solo reconoce las **cuatro** tools de
`crear_registro_planificadores` (consecuencia/exploracion×2/escena). Cualquier otra tool
—incluidas read-only— falla cerrado.

Adjudicación del kernel:
- NK4.7-bis regla 8 solo declara `TOOL PLAN ARCHITECTURE IMPACT SUSPECTED` para una tool
  **mutante real** que no puede separarse PLAN→APPLY. No autoriza a romper read-only.
- NK12.2 f-quater exige que **todo** `S.tool_call` esté ligado a un plan/invocación
  («un `S.tool_call APPLIED` sin un `ToolInvocationPlan`/invocación durable que lo ligue
  => INVALID»). Luego read-only también necesita plan para pre-sellar sus dos appends;
  pero ese plan es construible sin violar PLAN≠APPLY (no hay mutación que pre-sellar).
  La implementación no lo ofrece y confunde «sin planner» con «no separable».
- El PLAN §W9 no crea ninguna wave futura propietaria de migrar el resto de tools
  (W10 bitácora, W11 arranque, W12 guards, W13 crash, W14 conformance). El PLAN §W9
  «migra/elimina el bypass legacy de writers» y declara el fin de wave. Sin owner, la
  deuda es de W9 → **incompleto**, no «pending de su wave».

Reproducción empírica (probe en `/tmp`, no toca el árbol):
```
read-only `ficha_leer` por TurnoDurable.ejecutar_normal
  → ErrorImpactoArquitecturaPlan
  → pending U deja de existir: NO; queda abierta (pending exists: True)
```
Consecuencia: un turno que invoca cualquier tool no migrada **aborta a mitad** y deja la
`U` abierta. El turno siguiente intenta recuperarla y falla de nuevo (F-09) → campaña
atascada. Impacto funcional alto, aunque fail-closed (sin corrupción) → Moderate.

Evidencia: `turno_durable.py:379-386,406-424,71-82`, `planificadores.py` (4 tools).

---

## 8. D-W9-04 — TESTS CON STUBS

**Veredicto: FINDING — Moderate.**

Los tests W9 usan `_HerramientaStub` (`test_bucle_normal_unit.py:85-101`,
`test_bucle_reanudacion.py:57-66`, `test_bucle_tool_unit.py:27-40`) y `_registro_vacio`
con **solo** las 4 tools stub. `_fase0_tool` se prueba con `_FakeCtx` que expone
`_fase0_tool` y un `registro` artificial (`test_bucle_tool_unit.py:160-169`). No hay
ningún test W9 que use `_crear_registro(...)` (el registro productivo real) ni
`SesionInteractiva` real.

Consecuencia: los invariantes centrales (por ejemplo que `ficha_leer`/`dados_*` sigan
funcionando; que el registro real resuelva el puente API↔interno; que el bucle productivo
con un `tool_calls` del registro real selle plan) **no están demostrados**. La suite verde
no es evidencia del wiring productivo.

Evidencia: ausencia de `_crear_registro`/`SesionInteractiva(` en los 7 tests W9;
`grep` de stubs.

---

## 9. NORMAL SIN TOOLS

Ruta real ejecutada (`test_bucle_normal_unit.py::test_normal_sin_tools_commitea_y_avanza_turno`):
`BEGIN NORMAL` → `S.user` (producer) → `S.assistant` (producer) → `cerrar_ejecucion` →
`commit_unidad`; `M.turno == 1`; `U` retirada; sin `tool_batch`. **Conforme** en su
alcance, pero con registro stub (F-05).

## 10. NORMAL CON TOOL

Ruta real con la tool planificada `consecuencia.resolver_caida` (stub + planner real):
FASE 0/JOIN, 1 BEGIN, batch durable, plan durable, `ejecutar_invocacion`, `S.tool_call`/
`S.tool_result` una vez, `S.assistant`, COMPLETA, COMMIT, `turno==1`. **Funciona para las
4 tools migradas**; **no** para el resto (F-04). No se ejecuta `h.ejecutar` de negocio
(los stubs lo prueban con `AssertionError`): el `result` sale del plan pre-sellado.

## 11. MULTI-ROUND

Dos respuestas del LLM con `tool_calls` en una `U`: `_bucle_llm` levanta
`ErrorTurnoDurable` (`turno_durable.py:214-217`). Reproducido empíricamente con dos rondas
de `consecuencia_resolver_caida`:
```
multiround error: ErrorTurnoDurable
pending: True
```
El esquema `TurnoPendiente.tool_batch` es **singular** (`esquemas/unidad.py:875`), así que
el kernel no representa varios batches por `U`. La implementación falla cerrado (seguro),
pero un turno que el modelo resuelve en >1 ronda con tools queda atascado. Es una tensión
de kernel real (prompt §24) y una limitación funcional de W9 → **Moderate** (F-08).

## 12. `/tool`

- PUBLIC planificada: abre `TOOL`, `turno_base`, `tool_call`/`tool_result`, COMMIT
  (`test_bucle_tool_unit.py::test_tool_abre_unidad_y_commitea_sin_avanzar_turno`).
- INTERNAL/schema inválido/desconocida: `_fase0_tool` rechaza pre-BEGIN con 0 escrituras
  (tests, pero vía `_FakeCtx`, no desde `ejecutar_tool_manual` real).
- Read-only real: rompe por F-04.
- Comandos cómodos: NO pasan por `TOOL` (F-06).

## 13. CONTROLS

`CONTROL_NUEVA`/`CONTROL_CIERRE` existen como método y test directo, pero **no** son
alcanzables productivamente (D-W9-02 / F-03). No se confirma «usa FASE 0» productivo.

## 14. `ctx.tx` / JOIN

`ctx.tx` = `co.contexto` (`ContextoUnidad`), un objeto por unidad; sin global. `_recuperar_pendiente`
hace JOIN INTERNO con `turno_tx_id_esperado`. BEGIN externo único por turno
(`test_begin_externo_unico_por_turno`). No nested units (guardas de `begin_unidad`).
**Conforme** en lo implementado. No hay probe de que dos turnos consecutivos tengan
tx distinta, pero es por construcción (`uuid4` por BEGIN).

## 15. BATCH

`construir_llm_tool_batch` de W7 (no algoritmo duplicado); orden = orden emitido;
`response_identity=f"iter-{iteracion}"` estable por respuesta; `publicar_tool_batch` una
vez. Multi-tool orden/cardinalidad y duplicados-no-deduplicados cubiertos
(`test_bucle_reanudacion.py:107,151`). **Conforme** para una sola ronda.

## 16. PLAN

PLAN puro vía `RegistroPlanificadores`; orden validado→batch→planner→plan durable→APPLY.
La mutación temporal M4 (APPLY antes de publicar el plan) pone rojo
`test_normal_una_tool_planificada` → la propiedad está cubierta.

## 17. APPLY

`_aplicar_invocacion` no llama `h.ejecutar`; materializa los efectos pre-sellados vía
`co.ejecutar_invocacion` (W6/W7). `tool_result` sale de `plan.tool_result_canonico`.
**Conforme** para las 4 migradas.

## 18. RECOVERY

`reanudar_invocaciones(registro)` continúa batch sin LLM e idempotente
(`test_bucle_crash_stages.py`, `test_bucle_reanudacion.py:194`). Pero `_recuperar_pendiente`
**no continúa** un `NORMAL` al que le falta `S.assistant`: falla cerrado
(`turno_durable.py:490-496`) aunque el PLAN §W9 («reanudar entre etapas; fase durable
permite continuar») y NK8.3bis exigen continuar derivando el trabajo de la fase. El test
`test_recuperar_pendiente_no_reinicia_llm` **asume** el fallo cerrado y lo declara materia
de W13. FINDING menor-moderado (F-10, ver Moderate #8).

## 19. RNG

`exploracion.tirada_habilidad` se sella en el planner puro (W7); la recovery no re-ejecuta
APPLIED (`recover_effect`). No hay probe W9 end-to-end con RNG instrumentado, pero el
mecanismo es de W7 y está congelado. Aceptado con reserva de cobertura.

## 20. RESULT

`S.tool_call`/`S.tool_result` una vez por invocación; retry no duplica (M5/M7 red en la
evidencia del implementer; `test_crash_dominio_applied_result_pendiente` idempotente).

## 21. `cerrar_ejecucion`

**FINDING — Minor/Moderate (F-11).** Añadido a `coordinador.py:2111-2129`. Es una
escritura atómica inmediatamente posterior al último efecto (NK3-bis regla 1 lo permite)
y revalida con `_cargar_actual_exigiendo` (CURRENT guard). Pero:

- Es un **método público sin guarda**: cualquiera puede publicar `COMPLETA` con efectos
  `INTENT` pendientes. Probe: `cerrar_ejecucion` con solo `S.user` deja `COMPLETA`; el
  `commit_unidad` **sí** lo rechaza (`validar_U INVALID ... NORMAL COMPLETA sin assistant`).
  La protección existe, pero dispersa; el kernel asigna el cierre a «el productor de cierre
  de la clase», no a un setter genérico.
- No avanza fases intermedias (F-12).

Severidad: Minor (el commit gate evita el daño) con nota de diseño.

## 22. STATE MACHINE — FASE

**FINDING — Moderate (F-12).** `fase_ejecucion` solo se asigna en el BEGIN
(`coordinador.py:1216`) y en `cerrar_ejecucion` (`:2128`). Nunca se publica
`PREPARANDO → PRODUCIENDO → EN_ESPERA_DE_TOOL → PRODUCIENDO`. Probe:
```
fase tras BEGIN: PREPARANDO
fase tras S.user: PREPARANDO   ← debería ser PRODUCIENDO (NK3-ter)
```
NK3-ter regla 4: «una transición por escritura atómica, junto con el efecto que la
provoca». NK8.3bis/N26 derivan el trabajo siguiente de la fase; una fase estancada en
`PREPARANDO` con `S.user` ya `APPLIED` contradice el «trabajo siguiente» declarado. La
recovery del implementer compensa re-adjudicando todos los efectos, pero el observable
durable es incorrecto y rompe la derivación por fase del kernel.

## 23. CONFIRMAR INTERNAL

**FINDING — Moderate (F-07).** El COMMIT productivo llama
`coordinador._despachar_confirmar` (`coordinador.py:2481-2498`), que **instancia
`TurnoConfirmar` directamente** y llama `tool.ejecutar(...)` — NO usa
`RegistroHerramientas.dispatch_interno` ni la «vía normal del registro» que exige NK11.8
(«llama programáticamente a una tool **registrada** … por la vía normal del registro») y
el prompt §38. W8b dejó la seam INTERNAL «sin call-site productivo» precisamente para que
W9 la usara. El test `test_bucle_turno_confirmar_interno.py` solo verifica que **no** se
llama `dispatch_api` EXTERNAL; **no** exige `dispatch_interno`. El gate W8b nunca se
ejercita en el commit de producto.

No es Critical: la tool es `INTERNAL`, no está expuesta, y el LLM no la alcanza. Es un
deliverable W9 no cumplido.

## 24. COMMIT

`commit_unidad` es idempotente (R0-03 primero, preflight, unlink el último) y produce el
ancla canónica (`test_bucle_turno_confirmar_interno.py::test_commit_produce_evento_confirmado`).
Exactly-once cubierto.

## 25. WRITER INVENTORY

| writer | ruta | clasificación |
|---|---|---|
| `ejecutar_efecto_fisico` (S/N/E/CREATE) | coordinador (W6) | AUTHORIZED |
| `GestorTransiciones.guardar_estado` | `TurnoConfirmar` (COMMIT) | AUTHORIZED |
| `Sesion.registrar_usuario/asistente` | `AgenteDM.responder` (sin `M` v2) | legacy reachable (W11) |
| `_dispatch_y_formatear` → `Sesion.registrar_tool_call/result` | `/combate`,`/turno`,`/reacciones`,`/ficha`,`/estado` **con `M` v2** | **BYPASS reachable (F-06)** |
| `memoria_narrativa.registrar_entrada` | `cerrar_sesion` fallback (`bucle.py:684`) | legacy reachable |
| `Sesion.crear` | `nueva_sesion` | legacy reachable (D-W9-02) |
| `TurnoDurable` | solo producers | AUTHORIZED |

No se declara «0 direct writers»: el propio `test_auditoria_writers_directos.py` admite el
legacy. Pero el bypass F-06 es alcanzable **con `M` v2**, no solo sin él.

## 26. WRITER AUDIT

**FINDING — Moderate (F-06b).** El delta W9 de `test_auditoria_writers_directos.py`
(`+63`) solo audita AST sobre `turno_durable.py`. **No** audita `bucle.py` ni `agente.py`
ni los `comando_*`. El rescope W7→W9 («auditoría final de writers productivos») no se
completa: el test `test_agente_legacy_no_es_camino_productivo_durable` únicamente afirma
que `agente.py` contiene `registrar_*`, sin comprobar reachability ni el bypass de
`bucle._dispatch_y_formatear`. Sensibilidad M8 (writer directo en `turno_durable`) → rojo
(ok), pero un writer directo en `bucle.py` **no** lo detecta.

## 27. PRE-BEGIN ZERO-WRITE

Cubierto por `_fase0_tool` para `/tool` (INTERNAL/schema/desconocida) y por
`_join_fase_0` para ToolCall del LLM (schema). Sensibilidad M9 (permitir INTERNAL) → rojo.
Para args LLM malformados: `ClienteLLM._parsear_tool_calls` levanta `ErrorRespuestaLLM`
antes de despachar (fail-closed), aunque ocurre **después** del BEGIN y de `S.user`; el
kernel lo permite expresamente («no se afirma que el user apendado no haya ocurrido»).

## 28. SECURITY REGRESSIONS

`turno.confirmar` no aparece en `esquemas_disponibles` (`test_bucle_turno_confirmar_interno.py:78`);
`_join_fase_0`/`_fase0_tool` rechazan INTERNAL; binding cross-campaña por W8b. Sin
regresión viva detectada. El hueco es que el commit no usa el seam INTERNAL (F-07), no una
elevación externa.

## 29. W10 / W11 BOUNDARY

- W10: 0 (`turno_durable` no toca `bitacora.md`; `preparar_n` no proyecta). ✓
- W11: 0 (`disponible()` solo consulta `M`; sin scan/bootstrap/`arranque.py`). ✓
- R1-06: 0 (sin migración/registro). ✓
- W12/W13/W14: 0 productivo. ✓

## 30. SENSITIVITY (reviewer, sobre copia aislada en `/tmp`, árbol intacto)

| # | mutación | test | resultado |
|---|---|---|---|
| M4 | APPLY antes de publicar plan (`turno_durable`) | `test_normal_una_tool_planificada` | **RED** ✓ |
| M8 | writer directo en `turno_durable` | `test_turno_durable_no_llama_writers_directos` | **RED** ✓ |
| M9 | `_fase0_tool` deja pasar INTERNAL | `test_tool_internal_rechazada_pre_begin_cero_escrituras` | **RED** ✓ |

M1/M2/M3/M5/M6/M7/M10 no reproducidas en esta sesión por presupuesto; se aceptan las del
implementer como **no verificadas independientemente** (la review no las eleva a evidencia
propia). En particular M8 **no cubre** el bypass de `bucle.py` (F-06b).

## 31. GATES (re-ejecutados por el reviewer)

```
focal W9 (7 ficheros)             → 20 passed
pytest -q                         → 2952 passed
ruff check src tests scripts      → All checks passed
ruff format --check               → 271 files already formatted
mypy src/dm_agent                 → Success (86 files)
scripts/check_linea_base.py       → ✓
scripts/check_perfil.py           → ✓
```

Verde, pero no acredita el wiring productivo (D-W9-04).

## 32. CRITICAL

**Ninguno.** No se halló writer mutable antes del plan durable, APPLY duplicado, recovery
que reejecute mutación, INTERNAL alcanzable por el LLM, corrupción por unidades anidadas,
cross-campaign, commit duplicado, ni `COMPLETA` con efectos pendientes que commitee (el
commit gate lo rechaza).

## 33. MODERATE

- **F-01** (D-W9-01): `agente.py` no modificado; bucle paralelo; legacy reachable.
- **F-02** (D-W9-02): `CONTROL_NUEVA`/`CONTROL_CIERRE` sin call-site productivo.
- **F-03** (D-W9-03): toda tool sin planner (incl. read-only) fail-closed; sin wave futura
  propietaria en el PLAN → deuda sin owner.
- **F-04** (D-W9-04): tests W9 con stubs; sin registro productivo real ni `SesionInteractiva`.
- **F-06**: bypass de writers legacy en `bucle._dispatch_y_formatear`/`comando_*`
  alcanzable con `M` v2; writer audit incompleta.
- **F-07**: el COMMIT no usa la seam INTERNAL registrada; instancia `TurnoConfirmar` directo.
- **F-08**: multi-round con `tool_calls` no representable (`tool_batch` singular);
  fail-closed deja turno atascado.
- **F-12**: la `fase_ejecucion` nunca avanza a `PRODUCENDO`/`EN_ESPERA_DE_TOOL` (NK3-ter).

## 34. MINOR

- **F-09**: `_recuperar_pendiente` puede levantar `ErrorPlanificacionUnidad` (no
  `ErrorTurnoDurable`) y **no** es capturada por `procesar` → crash del REPL con `U`
  pendiente. Probe: `turn2 error: ErrorPlanificacionUnidad | is ErrorTurnoDurable: False`.
- **F-10**: `_recuperar_pendiente` no continúa un `NORMAL` sin `S.assistant`; falla
  cerrado (el PLAN pide reanudar entre etapas).
- **F-11**: `cerrar_ejecucion` es un setter público sin guarda; el commit gate protege.
- **F-13**: `test_bucle_crash_stages.py` no usa el harness externo W0b ni kill por etapa
  como exige el PLAN; manipula `_producir_por_seq` (privado).
- **F-14**: los tests no asertan `escena_actual`/fronteras medidas como pide el PLAN.

## 35. INFORMATIONAL

- La evidencia del implementer (`VERIFICACION-W9-MAIN-LOOP-ROUTING.md`) es honesta sobre
  las 4 desviaciones; este reviewer **no** las exonera por estar documentadas.
- `MAPA-NORMATIVO-W9.md` existe y separa bloques A–M.

---

## 69. RESOLUCIÓN EXPRESA DE LAS 4 DESVIACIONES

| ID | desviación | veredicto | severidad | cláusula / evidencia |
|---|---|---|---|---|
| **D-W9-01** | `agente.py` no modificado | **FINDING** | Moderate | PLAN §W9 ficheros previstos (`agente.py`); `git diff` no lo toca; bucle paralelo `turno_durable.py:193` |
| **D-W9-02** | `CONTROL_NUEVA`/`CIERRE` no wired | **FINDING** | Moderate | PLAN §W9 («`nueva_sesion` como `CONTROL_NUEVA`; `cerrar_sesion` como `CONTROL_CIERRE`»); `bucle.py:453,562`; sin call-site |
| **D-W9-03** | tools sin planner fail-closed | **FINDING** | Moderate | NK4.7-bis regla 8 (solo mutantes) + NK12.2 f-quater; probe read-only rojo; sin wave futura propietaria |
| **D-W9-04** | tests con stubs | **FINDING** | Moderate | 7 tests W9 sin `_crear_registro`/`SesionInteractiva`; F-04 |

---

## FINDINGS — FORMATO

### F-01 (D-W9-01) — Moderate
- **Cláusula:** PLAN §W9 ficheros previstos; kernel NK4.6 (`ctx.tx`) y NK3 (JOIN).
- **Path/línea:** `src/dm_agent/nucleo/agente.py` (sin diff); `turno_durable.py:193-236`.
- **Reproducción:** `git diff --stat`; `procesar` rutea a `TurnoDurable` con `M` v2.
- **Consecuencia:** dos pipelines LLM; legacy writers alcanzables sin `M`.
- **Corrección mínima:** mover el bucle productivo a `AgenteDM.responder` recibiendo
  `ctx.tx`, o justificar formalmente la extracción como equivalente y eliminar el bucle
  legacy del path con `M`.

### F-02 (D-W9-02) — Moderate
- **Cláusula:** PLAN §W9 (literal).
- **Path/línea:** `bucle.py:453-471` (`nueva_sesion`), `bucle.py:562-581` (`cerrar_sesion`).
- **Reproducción:** grep de `ejecutar_control_nueva|ejecutar_control_cierre` = solo definición.
- **Consecuencia:** `/nueva` y `/cerrar` no abren unidad del tipo correcto; NK8.4 incompleto.
- **Corrección mínima:** cablear ambos comandos a `TurnoDurable` con FASE 0 previa.

### F-03 (D-W9-03) — Moderate
- **Cláusula:** NK4.7-bis regla 8; NK8.4; PLAN §W9 DoD funcional.
- **Path/línea:** `turno_durable.py:379-386,406-424`.
- **Reproducción:** probe read-only (`ficha_leer`) → `ErrorImpactoArquitecturaPlan` +
  `pending=True`.
- **Consecuencia:** read-only/tools no migradas rompen el turno y dejan `U` abierta.
- **Corrección mínima:** planner genérico read-only (o migración completa) con owner
  explícito en el PLAN.

### F-06 — Moderate
- **Cláusula:** NK4.7-quater (prohibido writer directo oculto); NK3 (comandos cómodos = TOOL).
- **Path/línea:** `bucle.py:698-726` (`_dispatch_y_formatear`), `:835-905` (`comando_*`).
- **Reproducción:** lectura; `comando_*` no consulta `disponible()`.
- **Consecuencia:** con `M` v2, `/ficha` etc. apendan `S` por writer legacy.
- **Corrección mínima:** enrutar comandos cómodos por `TurnoDurable` o declararlos fuera de
  alcance con owner.

### F-07 — Moderate
- **Cláusula:** NK11.8 («por la vía normal del registro»); prompt §38; W8b bloque F.
- **Path/línea:** `coordinador.py:2481-2489`.
- **Reproducción:** lectura; el test solo prohíbe `dispatch_api`.
- **Consecuencia:** la seam INTERNAL de W8b no se usa productivamente.
- **Corrección mínima:** despachar vía `registro.dispatch_interno("turno_confirmar", ...)`.

### F-08 — Moderate
- **Cláusula:** NK4.7-bis (batch por respuesta) vs `TurnoPendiente.tool_batch` singular.
- **Path/línea:** `turno_durable.py:214-217`; `esquemas/unidad.py:875`.
- **Reproducción:** probe 2 rondas con tool calls → `ErrorTurnoDurable`, `pending=True`.
- **Consecuencia:** turnos con >1 ronda de tools no completan.
- **Corrección mínima:** decisión kernel/PLAN sobre múltiples batches; hoy fail-closed.

### F-12 — Moderate
- **Cláusula:** NK3-ter regla 4.
- **Path/línea:** `coordinador.py:1216,2128` (únicas asignaciones).
- **Reproducción:** probe `fase tras S.user: PREPARANDO`.
- **Consecuencia:** fase durable no refleja el avance; derivación por fase inválida.
- **Corrección mínima:** publicar la transición con cada efecto obligatorio.

### F-09 — Minor
- **Cláusula:** NK11.9 (error recuperable no debe romper el bucle).
- **Path/línea:** `turno_durable.py:488` (`reanudar_invocaciones` sin envolver);
  `bucle.py:556` (solo captura `ErrorTurnoDurable`).
- **Reproducción:** probe `turn2 error: ErrorPlanificacionUnidad`.
- **Consecuencia:** crash no controlado del REPL con `U` pendiente.
- **Corrección mínima:** envolver la recovery y traducir a `ErrorTurnoDurable`.

### F-10 — Minor
- **Cláusula:** NK8.3bis; PLAN §W9 («reanudar entre etapas»).
- **Path/línea:** `turno_durable.py:490-496`.
- **Reproducción:** `test_recuperar_pendiente_no_reinicia_llm` asume fallo cerrado.
- **Consecuencia:** un `NORMAL` interrumpido no continúa; queda pendiente.
- **Corrección mínima:** continuar el cierre (`S.assistant`) desde la fase.

### F-11 — Minor
- **Cláusula:** NK3-bis regla 1 (productor de cierre de la clase).
- **Path/línea:** `coordinador.py:2111`.
- **Reproducción:** probe cerrar sin assistant → COMPLETA; commit lo rechaza.
- **Consecuencia:** superficie de cierre sin guarda local.
- **Corrección mínima:** validar la forma antes de publicar COMPLETA (o hacerlo interno).

### F-13 — Minor
- **Cláusula:** PLAN §W9 (harness externo W0b, kill por etapa).
- **Path/línea:** `tests/test_bucle_crash_stages.py`.
- **Reproducción:** no importa `crash_harness`; usa `_producir_por_seq`.
- **Consecuencia:** no valida la integración de crash del turno.
- **Corrección mínima:** usar el harness externo.

### F-14 — Minor
- **Cláusula:** PLAN §W9 (fronteras medidas, `escena_actual`).
- **Path/línea:** `tests/test_bucle_normal_unit.py`.
- **Reproducción:** no hay asserts de fronteras/escena.
- **Corrección mínima:** añadirlos.

---

## APPROVAL

Requisitos de aprobación: **0 Critical y 0 Moderate**. Hay **8 Moderate** → **NO
APROBADO**. No se declara ninguno de los hitos de la sección «SI VERDE».

## FINAL VERDICT

**R1-05 W9 MAIN-LOOP REVIEW: ROJO.**

`pytest -q` = 2952 passed y gates verdes, pero el path productivo real **no** cumple
kernel + PLAN §W9: dos de cuatro tipos de unidad (`CONTROL_NUEVA`/`CONTROL_CIERRE`) no son
alcanzables; `agente.py` no se integró; las tools sin planner (incl. read-only) rompen el
turno y dejan `U` abierta; el COMMIT no usa la seam INTERNAL registrada; el bypass de
writers legacy sigue alcanzable con `M` v2 (`comando_*`); la `fase_ejecucion` no avanza; y
los tests no usan el registro productivo.

No corregir. No commit. No W10. **Y PARA.**
