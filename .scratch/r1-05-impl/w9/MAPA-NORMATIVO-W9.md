# MAPA NORMATIVO — R1-05 W9

> Estado: FASE 0 de implementación (recon read-only) + implementación.
> HEAD verificado: `9c68eee909dadd4765f325e657ff3f1604eadb29` (W8b cerrada).
> Baseline reproducido: `pytest -q` → **2930 passed**.
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` y PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W9. La SPEC
> `2026-09-21-r1-05-*` es histórica y no normativa.

## 1. §W9 literal (extraído)

- **Objetivo.** Integrar el flujo de turno completo sobre el coordinador y los producers:
  FASE 0 (W8a/W8b), `BEGIN NORMAL`, persistencia de `user`, generación del DM, tools,
  persistencia de `assistant`, post-efectos, `COMPLETE`, `PREPARE`/`COMMIT`. Cablear el
  coordinador al bucle y registrar `turno.confirmar` (gate ya presente). Integrar
  `CONTROL_NUEVA` y `CONTROL_CIERRE`. `TOOL` directo (`/tool`).
- **Precondiciones.** W8b.
- **Ficheros previstos.** `nucleo/bucle.py` (modificar), `nucleo/agente.py` (modificar),
  `estado/coordinador.py` (ampliar).
- **Tests previstos.** `test_bucle_normal_unit.py`, `test_bucle_tool_unit.py`,
  `test_bucle_control_nueva.py`, `test_bucle_control_cierre.py`,
  `test_bucle_crash_stages.py`, `test_bucle_reanudacion.py`,
  `test_bucle_turno_confirmar_interno.py`.
- **Invariantes.** NK8.4 (`NORMAL`/`TOOL`/`CONTROL_NUEVA`/`CONTROL_CIERRE`), NK3-bis,
  NK3-ter, NK6.4, N5, N9, N19, N25, N26, I-W13.
- **Crash windows.** Todas las del turno; recovery = la de W4-W7 + continuación por fase.
- **Rollback.** Cambio de comportamiento: reversible al turno pre-R1-05 (verde por W0a-W8b).
- **Boundaries.** W8b (FASE 0 + gate, congelado), W10 (bitácora), W11 (startup/bootstrap).

## 2. Tabla requisito → cláusula → owner → integración → fichero → test → durable object → recovery

| requisito | cláusula | owner ant. | integración W9 | fichero | test | writer | durable object | recovery |
|---|---|---|---|---|---|---|---|---|
| A. borde raw tool-call | NK11.1, NK11.5 | W8a/W8b + `llm/cliente` | no se re-parsea: `ToolCall` ya viene parseado; JOIN-FASE-0 valida schema | `turno_durable._join_fase_0` | test_bucle_tool_unit | — | — | — |
| B. FASE 0 pre-BEGIN | NK11.1 | W8a/W8b | `/tool`: `resolver`→capacidad→schema→binding antes del BEGIN; 0 escrituras | `bucle._fase0_tool` | test_bucle_tool_unit | — | — | — |
| C. BEGIN/JOIN | NK3, NK8.2 | W4 | `begin_unidad` externo único; internals JOIN (recovery hace JOIN) | `turno_durable` | test_bucle_normal/tool | — | `turno_pendiente.json` | W4 |
| D. ctx.tx | NK4.6 | W4 | `co.contexto` compartido por la unidad; sin global/contextvar | `turno_durable`, `coordinador.ContextoUnidad` | test_bucle_normal | productores `ctx.tx` | `U` | W4 |
| E. LLMToolBatch | NK4.7-bis/ter | W7 | `construir_llm_tool_batch` + `publicar_tool_batch` una vez | `turno_durable._publicar_batch` | test_bucle_normal/reanudacion | — | `U.tool_batch` | W7 |
| F. PLAN | NK4.7-bis regla 5 | W7 | planner puro por invocación (`RegistroPlanificadores`) | `turno_durable._planificador_para` | test_bucle_normal | ninguno (puro) | — | W7 |
| G. APPLY/routing | NK4.7-quater, NK8.4 | W7→W9 | `publicar_invocacion_planificada` + `ejecutar_invocacion` | `turno_durable._aplicar_invocacion` | test_bucle_normal/crash | coordinator | `U.tool_plans`, efectos | W7 |
| H. tool_result | NK4.7-bis regla 4 | W7 | result desde la receta del plan (no re-ejecuta) | `coordinador.ejecutar_invocacion` | test_bucle_crash | `Sesion` (producer) | `S.tool_result` | W7 |
| I. turno.confirmar INTERNAL | NK11.8, I-W13 | W5/W8b | `commit_unidad` despacha INTERNAL; bucle nunca EXTERNAL | `coordinador._despachar_confirmar` | test_bucle_turno_confirmar_interno | `GestorTransiciones` | `M` | W5 |
| J. COMMIT | NK9 | W5 | `preparar_commit`/`commit_unidad`; `turno+1` en NORMAL | `turno_durable` | test_bucle_normal/control | `turno.confirmar` | `M`, `E` | W5 |
| K. writer audit | NK4.7-quater | W7 | AST: `turno_durable` sin writers legacy; legacy documentado | `test_auditoria_writers_directos` | test_auditoria | — | — | — |
| L. W10 bitácora | — | W10 | **fuera de alcance** | — | — | — | — | — |
| M. W11 startup | NK11.2 | W11 | **fuera de alcance** (W9 no adelanta precedencia/bootstrap) | — | — | — | — | — |

## 3. Decisión de alcance (bloques C/D del encargo)

El kernel NK4.7-quater exige que **toda** escritura real esté preinscrita como
`EfectoPersistido`. W7 extrajo planificadores **puros** sólo para cuatro tools
(`consecuencia.resolver_caida`, `exploracion.resolver_accion`,
`exploracion.tirada_habilidad`, `escena.transicionar`). Una invocación a una tool sin
planificador puro no puede sellar su `S.tool_result` antes de ejecutarla; el kernel
(NK4.7-bis regla 8) manda **STOP**. W9 lo materializa como `ErrorImpactoArquitecturaPlan`
(fail-closed, nombra la tool), **en vez** de una mutación oculta. Migrar el resto de tools
es de su propia wave; el camino legacy (`agente.responder`) sigue siendo el borde **sin `M`
v2** (bootstrap = W11) y se documenta como bloque D (test-only/legacy), no como «0 writers».

## 4. Bordes no tocados

W8a/W8b (validador, gate), W7 (`planificacion.py`, `planificadores.py`, coordinador de
planes), W6 (producers), W5 (`commit.py`, ancla), W4 (coordinador), W3 (atribución). W9
**consume**; la única ampliación del coordinador es `cerrar_ejecucion` (publica
`fase_ejecucion := COMPLETA`, paso que el PLAN asigna a W9 «cierre de ejecución»).
