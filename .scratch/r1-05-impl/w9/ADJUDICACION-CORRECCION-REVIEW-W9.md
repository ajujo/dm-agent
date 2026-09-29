# ADJUDICACIÓN — CORRECCIÓN DIRIGIDA POST SOL REVIEW (R1-05 W9)

> Rol: implementador en modo corrección dirigida. Read-only hasta resolver el gate F-08.
> HEAD: `9c68eee909dadd4765f325e657ff3f1604eadb29`. Sin commit. Sin W10/W11.
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md`; PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W9; review
> `VERIFICACION-SOL-MAIN-LOOP-ROUTING-REVIEW-W9.md` (preservada, sha256
> `98f9a1febca5e82de099ab2f28ce98f01672d99e142cba669f61b79f0622250f`).

## 0. Preflight

```
git rev-parse HEAD          → 9c68eee909dadd4765f325e657ff3f1604eadb29  ✓
git diff --cached --stat    → (vacío; nada staged)                      ✓
git diff --check            → limpio
git diff --stat             → coordinador.py +21, bucle.py +77,
                              test_auditoria_writers_directos.py +63,
                              test_capacidad_internal.py +26
untracked src/tests         → turno_durable.py + 7 tests W9
```

Estado de partida correcto. No se altera ningún untracked ajeno.

## GATE F-08 — RESOLUCIÓN NORMATIVA (PASOS 2–4)

### Texto aplicable (literal)

1. **Kernel §NK1.4 (tabla de `U`), línea 342** — definición de `tool_batch`:
   > `tool_batch` | `LLMToolBatch | None` | **sí** cuando una respuesta del LLM aporta
   > `tool_calls`; `null`/ausente si no | `null` ⇔ no hay batch de tool calls pendiente |
   > al recibir una respuesta del LLM con `tool_calls`, ANTES de la primera tool call |
   > cualquiera (`NORMAL`, `TOOL`, …) | **inmutable** desde su publicación | **receta
   > durable de UNA respuesta del LLM con `tool_calls`** (NK4.7-bis)…

2. **Kernel §NK12.2 f-quater, líneas 4166-4174** — forma válida:
   > `tool_batch` es `null`/ausente **o** un `LLMToolBatch` válido …
   > `tool_plans` es una **lista** … con **a lo sumo un** plan por `invocation_id`
   > **del `tool_batch`** …

3. **Kernel §NK3-ter, línea 1376** — transición legal `NORMAL`:
   > `PREPARANDO → PRODUCIENDO → [EN_ESPERA_DE_TOOL → (TOOL_PLAN) → PRODUCIENDO]* → COMPLETA`

4. **Kernel §NK8.4, línea 2535** — composición `NORMAL`:
   > … bucle del modelo y sus `tool_calls` … **fase `PRODUCIENDO ↔ EN_ESPERA_DE_TOOL`** …

5. **Kernel §NK4.7-bis, líneas 1637-1647** — flujo: **una** `RESPUESTA DEL LLM con
   tool_calls` publica **una** vez `U.tool_batch`.

6. **Kernel §NK1.10** — `M.turno` sólo avanza en el COMMIT de una unidad `NORMAL`;
   `turno_tx_id` es la tx. Una unidad `NORMAL` = un turno conversacional.

### Lecturas candidatas

**Opción A — una `U NORMAL` contiene como máximo UNA respuesta LLM con batch; el
siguiente round abre otra `U`/tx.**
Descartada normativamente: (i) cada `NORMAL` incrementa `turno := turno_base + 1`
(NK3, fila `NORMAL`; NK8.4), luego dos `NORMAL` por turno humano rompen el contador
conversacional (NK1.10); (ii) un `NORMAL` intermedio no tendría `S.assistant` (el round
intermedio sólo aporta `tool_calls`), y `COMPLETA` sin `S.assistant` es `INVALID`
(NK12.2 e-ter); (iii) NK3 prohíbe unidades anidadas y sólo los puntos de entrada externos
abren unidad, así que el bucle no puede abrir una segunda `NORMAL` a mitad de turno.
→ **A no es viable sin semántica nueva.**

**Opción B — una `U NORMAL` abarca todo el ciclo multi-round hasta `S.assistant`; el
modelo durable debe representar múltiples batches.**
Es la lectura que exige la secuencia legal de NK3-ter/NK8.4 (`*` y `↔`). Pero el esquema
**sólo** admite `tool_batch: LLMToolBatch | None` (kernel 342; NK12.2 f-quater;
`esquemas/unidad.py:875`), inmutable, y `tool_plans` referencia **el** batch singular.
Un segundo batch **no tiene representación**: `publicar_tool_batch` debe rechazarse
(inmutable) y no existe campo/ordinal durable para el batch #2 (batch_id/response_identity
por round). Implementar B exige:
- convertir `tool_batch` en `list[LLMToolBatch]` (o añadir estructura por-batch),
- cambiar `ToolInvocationPlan`/`validar_U` f-quater para referenciar (batch, ordinal),
- tocar la identidad durable congelada (W1b) y `NK4.7-ter`.
→ **B exige cambio de schema congelado.**

**Opción C — otra regla explícita.** No existe en el kernel ninguna cláusula que:
- limite explícitamente una `U NORMAL` a **una sola** respuesta LLM con `tool_calls`
  (lo que cerraría A por arriba), ni
- defina qué hacer con una segunda respuesta con `tool_calls` cuando `U.tool_batch` ya
  está publicado, ni
- permita a `NORMAL` abortar limpiamente (NK13 lo prohíbe expresamente) o commitear sin
  `S.assistant` (NK12.2 e-ter lo prohíbe).

### Consecuencia

Bajo la lectura B (la que sostiene la secuencia legal `*`/`↔` y el «bucle del modelo»),
la representación correcta **requiere** modificar el schema W1b congelado
(`tool_batch` singular → múltiple) y la identidad durable NK4.7-ter. Bajo la lectura A, el
segundo round con `tool_calls` carece de acción normativa: no puede abortarse (NK13),
no puede commitearse (NK12.2 e-ter) y recovery no puede fabricar/consultar una respuesta
LLM; sólo queda `RECOVERY_REQUIRED` con la `U` abierta, que es el estado que el review
marcó como defecto. **En ambas lecturas F-08 es un bloqueo arquitectónico**, no una
corrección de routing.

### Veredicto del gate

```
F-08 ARCHITECTURAL BLOCKER
```

Disparador exacto (prompt §3): «convertir `tool_batch` en lista; cambiar schema W1b;
cambiar identidad durable ya congelada; reabrir el kernel». **HARD STOP. NO se edita
producto.**

No existe solución dentro del esquema actual que complete multi-round de forma productiva
sin tocar W1b/NK4.7-ter. Por tanto, los restantes findings quedan **adjudicados pero NO
aplicados**.

## 1. Adjudicación por finding (plan de corrección mínima, NO aplicado)

### D-W9-01 — `agente.py` no integrado / path legacy productivo · **OPEN (HARD STOP)**
- **Cláusula:** PLAN §W9 «Ficheros previstos» (`agente.py`: `responder` recibe `ctx.tx`;
  cada `ToolCall` es JOIN; persiste `user`/`assistant` vía producer); kernel NK3/NK4.6.
- **Causa:** se creó `turno_durable._bucle_llm` como bucle paralelo; `agente.py` intacto.
- **Corrección mínima (no aplicada):** mover el bucle del modelo a `AgenteDM.responder`
  recibiendo `ctx.tx` y delegando la durabilidad en `TurnoDurable`, o retirar el bucle
  legacy del path `M` v2. Depende de F-08.
- **Paths:** `src/dm_agent/nucleo/agente.py`, `src/dm_agent/nucleo/turno_durable.py`,
  `src/dm_agent/nucleo/bucle.py`.
- **Tests:** regresión que falle si `procesar` con `M` v2 alcanza `AgenteDM.responder`.

### D-W9-02 — `CONTROL_NUEVA`/`CONTROL_CIERRE` no wired · **OPEN**
- **Cláusula:** PLAN §W9 («`nueva_sesion` como `CONTROL_NUEVA`; `cerrar_sesion` como
  `CONTROL_CIERRE`»); NK8.4; NK3 (entrada externa).
- **Causa:** `nueva_sesion` (`bucle.py:453`) usa `Sesion.crear`; `cerrar_sesion`
  (`bucle.py:562`) usa `cierre.cerrar_sesion` + `registrar_entrada` (`:684`).
- **Corrección mínima (no aplicada):** cablear ambos comandos a
  `TurnoDurable.ejecutar_control_nueva`/`ejecutar_control_cierre` con FASE 0 previa.
- **Paths:** `src/dm_agent/nucleo/bucle.py`.
- **Tests:** E2E desde `nueva_sesion()`/`cerrar_sesion()` reales (no helper directo).

### D-W9-03 — tools sin planner (incl. read-only) fail-closed · **OPEN (deuda sin owner)**
- **Cláusula:** NK4.7-bis regla 8 (sólo mutantes no separables); NK12.2 f-quater
  (todo `S.tool_call` ligado a plan); PLAN §W9 DoD funcional.
- **Causa:** `turno_durable.py:379-386,406-424` sólo reconoce 4 planners; el resto
  (incl. read-only) levanta `ErrorImpactoArquitecturaPlan` y deja `U` abierta.
- **Corrección mínima (no aplicada):** planner puro de paso para read-only (sin efectos de
  dominio, sella `S.tool_call`/`S.tool_result` y devuelve el resultado sin mutar) +
  migración de los mutantes restantes. **Requiere owner explícito en PLAN** (no existe
  wave futura que lo liste) — por sí mismo es hallazgo de alcance de W9.
- **Paths:** `src/dm_agent/nucleo/turno_durable.py`,
  `src/dm_agent/herramientas/planificadores.py`, planners de las tools.
- **Tests:** E2E con registro productivo para read-only y mutantes.

### D-W9-04 — tests con stubs · **OPEN**
- **Cláusula:** prompt §18/§49; PLAN §W9 (turno completo real).
- **Causa:** los 7 tests W9 usan `_HerramientaStub`/`_FakeCtx`; ninguno usa
  `_crear_registro` ni `SesionInteractiva`.
- **Corrección mínima (no aplicada):** añadir integración E2E con registro productivo
  (read-only, mutante con planner, INTERNAL, schema inválido, wrong campaign).
- **Paths:** `tests/test_bucle_*.py`.
- **Tests:** nueva familia E2E.

### F-06 — writer bypass legacy en `bucle._dispatch_y_formatear`/`comando_*` · **OPEN**
- **Cláusula:** NK4.7-quater (sin writer directo oculto); NK3 (comandos cómodos = `TOOL`).
- **Causa:** `_dispatch_y_formatear` (`bucle.py:698-726`) apenda `S` por
  `Sesion.registrar_tool_call/result`; `comando_*` (`:835-905`) no consultan `disponible()`.
- **Corrección mínima (no aplicada):** rutar comandos cómodos por `TurnoDurable` con
  `M` v2; auditoría AST sobre `bucle.py`/`agente.py`.
- **Paths:** `src/dm_agent/nucleo/bucle.py`, `tests/test_auditoria_writers_directos.py`.
- **Tests:** audit que falle con un writer legacy en `bucle.py` path `M` v2.

### F-07 — COMMIT con `TurnoConfirmar` directo · **OPEN**
- **Cláusula:** NK11.8 («por la vía normal del registro»); prompt §38; W8b bloque F.
- **Causa:** `coordinador.py:2481-2489` instancia `TurnoConfirmar` y llama `.ejecutar`.
- **Corrección mínima (no aplicada):** despachar por
  `RegistroHerramientas.dispatch_interno("turno_confirmar", ...)` (seam trusted W8b),
  manteniendo la lógica de commit en W5.
- **Paths:** `src/dm_agent/estado/coordinador.py`, `src/dm_agent/nucleo/turno_durable.py`.
- **Tests:** `dispatch_interno == 1`, `dispatch_api == 0`, instanciación directa == 0,
  commit event == 1.

### F-08 — multi-round irrepresentable · **HARD STOP ARCHITECTURAL BLOCKER**
- **Cláusula:** kernel 342 (tool_batch singular «UNA respuesta») + NK12.2 f-quater vs
  NK3-ter/1376 y NK8.4/2535 (`*`/`↔` multi-round).
- **Causa:** esquema `TurnoPendiente.tool_batch` singular e inmutable; no hay
  representación para el batch #2.
- **Corrección mínima:** **requiere** cambiar W1b/NK4.7-ter (prohibido).
- **Paths:** `src/dm_agent/esquemas/unidad.py`, `src/dm_agent/estado/planificacion.py`,
  `src/dm_agent/estado/coordinador.py`, kernel.
- **Tests:** multi-round real (`#1 tool → result → #2 tool → result → assistant`) —
  no implementable sin schema nuevo.

### F-12 — `fase_ejecucion` no transita · **OPEN**
- **Cláusula:** NK3-ter regla 4 (transición por escritura atómica con el efecto).
- **Causa:** únicas asignaciones en `coordinador.py:1216` (BEGIN) y `:2128`
  (`cerrar_ejecucion`); nunca `PRODUCIENDO`/`EN_ESPERA_DE_TOOL`.
- **Corrección mínima (no aplicada):** publicar la transición normativa en cada efecto
  obligatorio (con guards CURRENT y FASES por tipo).
- **Paths:** `src/dm_agent/estado/coordinador.py`.
- **Tests:** trace de fases exacto; mutación que salte `PRODUCIENDO`/`EN_ESPERA_DE_TOOL`
  → rojo.

### F-09 — excepción no capturada en recovery · **OPEN**
- **Cláusula:** NK11.9 (error recuperable no rompe el bucle).
- **Causa:** `turno_durable.py:488` llama `reanudar_invocaciones` sin envolver; `bucle.py:556`
  sólo captura `ErrorTurnoDurable`.
- **Corrección mínima (no aplicada):** traducir a `ErrorTurnoDurable`; mantener `U`
  visible y no fingir éxito.
- **Paths:** `src/dm_agent/nucleo/turno_durable.py`, `src/dm_agent/nucleo/bucle.py`.

### F-10 — recovery no reanuda `S.assistant` · **OPEN**
- **Cláusula:** NK8.3bis; PLAN §W9 («reanudar entre etapas»).
- **Causa:** `turno_durable.py:490-496` falla cerrado si la fase no es terminal.
- **Corrección mínima (no aplicada):** continuar el cierre del `NORMAL` desde la fase.
  **Depende de F-08** (si el turno exigía otra respuesta LLM, no es reconstruible).

### F-11 — `cerrar_ejecucion` sin guarda local · **OPEN**
- **Cláusula:** NK3-bis regla 1; NK12.2 e-ter.
- **Causa:** `coordinador.py:2111` publica `COMPLETA` sin validar forma localmente.
- **Corrección mínima (no aplicada):** validar fase previa/efectos requeridos/planes antes
  de publicar `COMPLETA` (el commit gate ya lo rechaza, pero la guarda debe ser local).
- **Paths:** `src/dm_agent/estado/coordinador.py`.

### F-13 — crash test sin harness W0b · **OPEN**
- **Cláusula:** PLAN §W9 (harness externo W0b, kill por etapa).
- **Causa:** `tests/test_bucle_crash_stages.py` usa `_producir_por_seq` (privado), sin
  `crash_harness`.
- **Corrección mínima (no aplicada):** test focal con el harness existente en la ventana
  plan durable ↔ APPLY / result ↔ transición de fase.
- **Paths:** `tests/test_bucle_crash_stages.py`, `scripts/r1_05/crash_harness.py`.

### F-14 — faltan asserts de fronteras/escena · **OPEN**
- **Cláusula:** PLAN §W9 (fronteras medidas, `escena_actual`).
- **Causa:** `tests/test_bucle_normal_unit.py` no aserta fronteras/escena.
- **Corrección mínima (no aplicada):** asertos de frontera objetivo/`escena_actual` y
  verificación de que APPLY sólo avanza la frontera correspondiente.
- **Paths:** `tests/test_bucle_normal_unit.py`.

## 2. Autorreview de findings (estado real)

| finding | estado |
|---|---|
| D-W9-01 | OPEN |
| D-W9-02 | OPEN |
| D-W9-03 | OPEN |
| D-W9-04 | OPEN |
| F-06 | OPEN |
| F-07 | OPEN |
| **F-08** | **HARD STOP — ARCHITECTURAL BLOCKER** |
| F-12 | OPEN |
| F-09 | OPEN |
| F-10 | OPEN |
| F-11 | OPEN |
| F-13 | OPEN |
| F-14 | OPEN |

Ninguno se declara CLOSED: no se aplicó ninguna corrección.

## 3. Decisión

**HARD STOP.** F-08 no admite solución dentro del esquema congelado (W1b/NK4.7-ter); la
lectura normativa que sostiene el ciclo multi-round de NK3-ter/NK8.4 exige representar
múltiples `LLMToolBatch` por `U`, lo que obliga a modificar schema e identidad durables
congelados. Conforme al prompt §3, **no se edita producto** y se reporta el bloqueo.

Trabajo realizado en esta fase: solo este documento de adjudicación. Sin cambios en
`src/`, `tests/` ni el review (preservado). Sin commit. Sin W10/W11.
