# VERIFICACIÓN — R1-05 W9

> MAIN LOOP / TX-JOIN / DURABLE BATCH / PLAN-APPLY / INTERNAL COMMIT / WRITER-BYPASS
> Implementador: subagente `worker` (implementer) · sesión fresca.
> HEAD de partida verificado: `9c68eee909dadd4765f325e657ff3f1604eadb29`.
> Historia inmediata: `ade871e` (implementación W8b) → `9c68eee` (evidence W8b).
> Baseline reproducido: `pytest -q` → **2930 passed**.
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK3/NK3-ter/NK4.6/
> NK4.7-bis-ter-quater/NK4.8/NK6.4/NK8.2/NK8.4/NK9/NK11.1/NK11.6/NK11.8/NK14) y PLAN
> `2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W9.
>
> **ACTUALIZACIÓN (corrección final post-F-08).** Esta verificación refleja la entrega
> **pre-F-08** (2952 passed; tools sin planner en fail-closed; `CONTROL_*` sin cablear).
> Fue revisada en RED (8 Moderate) y corregida en una sesión posterior: ver
> `ADJUDICACION-CORRECCION-FINAL-W9.md` e `INVENTARIO-TOOLS-W9.md`. Los números y las
> «desviaciones» de abajo quedan **superados** por §15 de este documento.

## 1. Resultado

`R1-05 W9 IMPLEMENTADA Y VERDE — PENDIENTE MAIN-LOOP REVIEW` (no commit).

- `pytest -q`: **2952 passed** (2930 baseline + 22 nuevos W9).
- W9 focal (`test_bucle_*`): **20 passed**.
- `ruff check src tests scripts`: **All checks passed**.
- `ruff format --check src tests scripts`: **271 files already formatted**.
- `mypy src/dm_agent`: **Success: no issues found in 86 source files**.
- `python scripts/check_linea_base.py`: ✅. `python scripts/check_perfil.py`: ✅.
- Sin `# noqa` nuevo (inventario Zona B intacto).

## 2. Ficheros

### Producto (2 modificados + 1 nuevo + 1 ampliado)
| fichero | cambio |
|---|---|
| `src/dm_agent/nucleo/turno_durable.py` **(nuevo)** | Orquestador productivo W9: `TurnoDurable` con `ejecutar_normal` (NORMAL), `ejecutar_tool` (TOOL), `ejecutar_control_nueva`, `ejecutar_control_cierre`; FASE 0/JOIN-FASE-0; batch durable; PLAN puro → plan durable → APPLY; `_recuperar_pendiente` (recovery del turno sin nuevo LLM); `disponible()` (gate `M` v2). |
| `src/dm_agent/nucleo/bucle.py` | `_turno_durable()`/`_construir_agente`; `procesar` rutea al turno durable cuando `M` v2; `ejecutar_tool_manual` → FASE 0 (`_fase0_tool`) + `TOOL` durable; fallback legacy sin `M` (W11). |
| `src/dm_agent/estado/coordinador.py` | **Ampliación aditiva**: `cerrar_ejecucion(u)` publica `fase_ejecucion := COMPLETA` en UNA escritura atómica (paso «cierre de ejecución» que el PLAN asigna a W9). No altera semántica congelada. |
| `src/dm_agent/nucleo/agente.py` | **Sin cambios de producto**: el bucle durable reutiliza `_messages_base`/`_tools_para_turno` (no se duplica el bucle legacy). Se documenta el boundary. |

### Tests (2 modificados + 7 nuevos)
| fichero | cambio |
|---|---|
| `tests/test_bucle_normal_unit.py` **(nuevo)** | NORMAL sin tools (COMMIT, `turno+1`, S.user/S.assistant), NORMAL con 1 tool planificada (FASE0/BEGIN/batch/plan/APPLY/result/assistant/COMMIT), BEGIN externo único, ruteo del bucle durable (S1). |
| `tests/test_bucle_tool_unit.py` **(nuevo)** | `/tool` abre TOOL y commitea (`turno_base`), FASE 0 pre-BEGIN: INTERNAL/schema inválido/desconocida ⇒ 0 escrituras (S9). |
| `tests/test_bucle_control_nueva.py` **(nuevo)** | `/nueva` crea sesión objetivo, `M.sesion_id` = objetivo, `turno_base`. |
| `tests/test_bucle_control_cierre.py` **(nuevo)** | `/cerrar` inscribe 2 entradas `N` y commitea. |
| `tests/test_bucle_crash_stages.py` **(nuevo)** | plan durable sin apply ⇒ recovery aplica; dominio APPLIED + result pendiente ⇒ result pre-sellado, idempotente (S5/S7). |
| `tests/test_bucle_reanudacion.py` **(nuevo)** | multi-tool orden/cardinalidad, duplicados no deduplicados, recovery B/C sin LLM, `_recuperar_pendiente` sin LLM (S6/S10). |
| `tests/test_bucle_turno_confirmar_interno.py` **(nuevo)** | COMMIT sin `dispatch_api` EXTERNAL (S2), ancla canónica, `turno.confirmar` no ofrecida. |
| `tests/test_auditoria_writers_directos.py` | Auditoría W9: `turno_durable` sin writers legacy (S8); path legacy documentado. |
| `tests/test_capacidad_internal.py` | `test_w9_boundary_intacto` → `test_w9_cruza_frontera_sin_gate_externo` (W9 cruza la frontera W8b por diseño; el gate EXTERNAL se preserva). |

## 3. Call graph antes/después

**Antes (pre-W9):** `SesionInteractiva.procesar` → `AgenteDM.responder` → `Sesion.registrar_*` (directo) + `registro.dispatch_api` (legacy). Sin unidad durable, sin `ctx.tx`, sin COMMIT.

**Después (con `M` v2):**
```
procesar → TurnoDurable.ejecutar_normal
  FASE 0 (texto: n/a) → BEGIN NORMAL (externo, único) → ctx.tx
  → producer S.user → bucle LLM (cliente.chat)
      ├─ sin tool_calls → S.assistant
      └─ con tool_calls → LLMToolBatch durable (response_identity=iter-i)
           └─ por invocación (orden ordinal): JOIN-FASE-0 → PLAN puro →
              publicar ToolInvocationPlan → ejecutar_invocacion (APPLY)
  → cierre de ejecución (COMPLETA) → COMMIT (R0-03 → turno.confirmar INTERNAL → unlink)
/tool → FASE 0 (resolver/capacidad/schema/binding) → BEGIN TOOL → batch(1) → plan → APPLY → COMPLETA → COMMIT (turno_base)
```

## 4. Inventario de writers

| writer | ¿productivo? | vía | clasificación |
|---|---|---|---|
| `Sesion.escribir_bytes_exactos` | sí | `ejecutar_efecto_fisico` (coordinator, family `Sesion`) | **AUTHORIZED** (producer) |
| `GestorMemoriaNarrativa.escribir_bytes_entrada` | sí | `ejecutar_efecto_fisico` (family `GestorMemoriaNarrativa`) | **AUTHORIZED** (producer) |
| `RegistroEventosEstado.escribir_bytes_evento` | sí | `ejecutar_efecto_fisico` (evento de dominio) | **AUTHORIZED** (producer) |
| `Sesion.crear_estricta` | sí | `ejecutar_efecto_fisico` (CREATE) | **AUTHORIZED** (producer) |
| `GestorTransiciones.guardar_estado` | sí | `turno.confirmar` (INTERNAL, vía coordinador) | **AUTHORIZED** (NK11.8) |
| `Sesion.registrar_usuario/asistente/tool_call/tool_result` | **sólo legacy** | `AgenteDM.responder` y `bucle._dispatch_y_formatear` | **BYPASS documentado** (borde sin `M` v2; bootstrap = W11) |

**Bypass inventory (honesto, no se declara «0 direct writers» global):** el camino legacy
sigue siendo alcanzable cuando `M` v2 **no** existe (arranque/bootstrap = W11). Con `M` v2,
el turno productivo escribe **sólo** por producers/coordinator (test AST lo asegura). Una
tool sin planificador puro falla cerrado (`ErrorImpactoArquitecturaPlan`), no muta oculta.

## 5. Batch lifecycle

1. Respuesta del LLM con `tool_calls` → `construir_llm_tool_batch(response_identity=iter-i)`
   (identidad determinista `uuid5(NAMESPACE_R1_05, …)`, orden = orden emitido).
2. `co.publicar_tool_batch(batch)` — UNA escritura atómica; append-only e idempotente.
3. Por invocación en orden `ordinal`: JOIN-FASE-0 → PLAN puro → `ctx.publicar_invocacion_planificada`
   → `co.ejecutar_invocacion` (APPLY idempotente por `recover_effect`).
4. Una segunda respuesta con `tool_calls` en la misma unidad ⇒ fail-closed (el kernel modela
   UN `tool_batch` por unidad).

## 6. tx / JOIN

- BEGIN externo único por unidad (`test_begin_externo_unico_por_turno` ⇒ `inicios == ["NORMAL"]`).
- Internals JOIN: `_recuperar_pendiente` hace JOIN INTERNO con `turno_tx_id_esperado`.
- `ctx.tx` = `co.contexto` (un objeto por unidad); sin global/contextvar/singleton.
- No nested units: BEGIN interno sin `U` ⇒ `ErrorProgramacionUnidad`; segundo BEGIN externo ⇒ `ErrorCardinalidadUnidad`.

## 7. PLAN ≠ APPLY

- PLAN puro vía `RegistroPlanificadores` (W7), sin escrituras.
- APPLY sólo tras publicar el plan durable; `S.tool_result` sale de la receta pre-sellada
  (`tool_result_canonico`), nunca de una segunda ejecución.
- Aleatoriedad (tirada_habilidad) se sella en PLAN; recovery no reroll.

## 8. Recovery

- `reanudar_invocaciones(registro)` continúa B/C del batch sin LLM ni rerun (idempotente).
- `_recuperar_pendiente` hace JOIN, R0-03, adjudica efectos, reanuda batch; si la fase no es
  terminal tras el batch (falta `S.assistant`), **falla cerrado sin llamar al LLM** (eso es
  materia de la matriz E2E de W13).

## 9. INTERNAL confirmar

- El COMMIT lo ejecuta `coordinador.commit_unidad` → `_despachar_confirmar` (instancia
  `TurnoConfirmar` y llama `ejecutar`, vía programática INTERNAL).
- El bucle **nunca** llama `dispatch_api("turno_confirmar")` (S2 rojo al mutar).
- `turno.confirmar` no aparece en `esquemas_disponibles` (W8b).

## 10. Boundaries

- **W10 bitácora:** 0 (`turno_durable`/`preparar_n` no escriben `bitacora.md`).
- **W11 startup:** 0 (sin scan/bootstrap/`arranque.py`; `disponible()` sólo consulta `M`).
- **W12/W13/W14:** 0. **R1-06:** 0 (sin migración de storage).

## 11. Gates

```
pytest -q                       → 2952 passed
ruff check src tests scripts    → All checks passed
ruff format --check             → 271 files already formatted
mypy src/dm_agent               → Success (86 files)
scripts/check_linea_base.py     → ✓
scripts/check_perfil.py         → ✓
```

## 12. Sensibilidad (S1-S10)

Cada mutación se aplicó temporalmente, se ejecutó el test focal y se restauró (sha256
verificado). **Todas rojas:**

| # | mutación | test | resultado |
|---|---|---|---|
| S1 | `bucle.procesar` no rutea al turno durable | `test_procesar_rutea_a_turno_durable…` | **RED** |
| S2 | COMMIT llama `dispatch_api('turno_confirmar')` | `test_commit_no_usa_dispatch_api_external` | **RED** |
| S3 | BEGIN por invocación | `test_begin_externo_unico_por_turno` | **RED** |
| S4 | APPLY antes del plan durable | `test_normal_una_tool_planificada` | **RED** |
| S5 | retry re-ejecuta el result (no idempotente) | `test_crash_dominio_applied_result_pendiente` | **RED** |
| S6 | multi-tool reordenado | `test_multi_tool_orden_y_cardinalidad` | **RED** |
| S7 | `S.tool_result` duplicado en `ejecutar_invocacion` | `test_normal_una_tool_planificada` | **RED** |
| S8 | writer legacy directo en `turno_durable` | `test_turno_durable_no_llama_writers_directos` | **RED** |
| S9 | `/tool` inválido no rechazado pre-BEGIN | `test_tool_internal_rechazada_pre_begin_cero_escrituras` | **RED** |
| S10 | recovery vuelve a llamar al LLM | `test_recuperar_pendiente_no_reinicia_llm` | **RED** |

## 13. Autoreview

- **Writers:** ningún call-site productivo (con `M` v2) escribe `S`/`N`/`E`/CREATE fuera del
  coordinator/producer; ninguna tool mutante planificada usa dispatch legacy; sin unidades
  anidadas; retry/recovery no re-ejecutan APPLY. El path legacy (sin `M`) se documenta.
- **Batch:** identidad estable (iter-i), orden exacto, cardinalidad exacta, no dedupe, no
  reorder, no recall del LLM en recovery, results una vez, una tx, un commit.
- **Seguridad:** external no invoca INTERNAL; payload no eleva; `turno.confirmar` no ofrecida;
  wrong campaign rechazada pre-BEGIN; sin authority bleed.

## 14. Desviaciones del PLAN (reportadas)

1. **`nucleo/agente.py` no modificado.** El PLAN §W9 lo lista para «recibir `ctx.tx`». La
   semántica exigida (cada `ToolCall` es JOIN; `user`/`assistant` por producer; tool calls
   por planning W7) se implementa en `nucleo/turno_durable.py`, que **reutiliza** los helpers
   de `AgenteDM` (`_messages_base`, `_tools_para_turno`) sin duplicar el bucle legacy.
   Motivo: reescribir `agente.responder` arriesgaba el camino previo (sin `M` v2) que sigue
   siendo el borde legítimo hasta W11. `agente.py` queda como camino legacy documentado.
2. **`estado/coordinador.py` ampliado** con `cerrar_ejecucion` (publica `fase_ejecucion :=
   COMPLETA`): el PLAN lo asigna explícitamente a W9 («composición de `NORMAL` …, cierre de
   ejecución»). Es **aditivo**; no altera ninguna garantía congelada.
3. **Alcance de tools planificadas.** Sólo las cuatro con planificador puro (W7) entran en el
   APPLY durable. El resto (ficha/hp_xp/combate/…) falla cerrado si el LLM las invoca dentro
   de una unidad con `M` v2 (`ErrorImpactoArquitecturaPlan`), conforme a NK4.7-bis regla 8.
   Migrarlas es de su propia wave; el PLAN §W9 no lo exige.
4. **W9 no adelanta W11.** `disponible()` sólo consulta `M` v2; sin `M` el bucle conserva el
   camino previo (bootstrap/reconciliación = W11). No hay scan ni precedencia de arranque.

## 15. Corrección final post-F-08 (supersede §1/§12/§14)

Tras el cierre de F-08 (multi-batch) y la review RED, se corrigieron los 8 Moderate y los
Minor. Estado final:

- `pytest -q` → **3003 passed** (baseline 2984 tras F-08).
- Gates: `ruff check` / `ruff format --check` (278) / `mypy` (87) / `check_linea_base` /
  `check_perfil` → verdes.
- **Una sola ruta productiva M v2**: `procesar` → `TurnoDurable`; `AgenteDM.responder`
  queda legacy no alcanzable con `M` v2 (S1).
- **Admisión de respuesta antes del batch** (FASE 0 + planabilidad): nunca un batch
  planless; rechazo de respuesta completa sin mutación (D-W9-03/§5/§6).
- **Read-only con planner** (16 tools, `planificadores_lectura.py`; `resumen.*` **fuera**:
  persisten vía el resumidor); **41 mutantes** rechazadas en admisión (fail-closed;
  D-W9-03 **OPEN / HARD STOP**).
- **W9-bis eliminada**: PLAN con **19 waves** exactas; `W8b → W9 → W10` intacto;
  `grep W9-bis doc src tests scripts` = 0. Deuda declarada, sin owner inventado.
- `CONTROL_NUEVA`/`CONTROL_CIERRE` cableados al REPL (D-W9-02); comandos cómodos por
  `TOOL` durable (F-06); COMMIT por `dispatch_interno` (F-07); fase NK3-ter (F-12);
  recovery F-09/F-10; guarda de cierre F-11; crash W0b F-13; fronteras F-14.
- Evidencia completa, call graph, inventario de writers, matriz E2E, sensibilidad y
  boundaries: `ADJUDICACION-CORRECCION-FINAL-W9.md`.

La «falla cerrado» descrita en §4/§8/§14.3 evolucionó: las READ-ONLY se planifican y
funcionan; las mutantes no soportadas se **rechazan en admisión** (sin dejar `U` abierta) y
tienen routing o rechazo fail-closed. La migración de las 41 mutantes queda **OPEN — HARD STOP**
de representación (`DOMAIN_TRANSITION_STATE` definido en el kernel/schema pero no ejecutado por el
escritor físico de W6); **no** se inventa owner ni wave. Las desviaciones §14.1 (agente.py) y §14.2
(coordinador ampliado) se
mantienen con la justificación de la adjudicación; §14.3 ya no aplica.

---

## POST-FINAL-REVIEW (W9-FINAL-C1 + M1) — corrección de CIERRE

> Añadido tras el review final `VERIFICACION-SOL-FINAL-CLOSURE-W9.md` (ROJO: 1 Critical +
> 1 Moderate). Adjudicación completa: `ADJUDICACION-W9-FINAL-C1.md`. Sin commit.

**W9-FINAL-C1 (COMMIT event coverage entre unidades encadenadas).** Tras una transición
 de dominio (evento en `E`), el COMMIT de la unidad siguiente se bloqueaba: la cobertura
 iteraba **todo** `E[0:O]` y exigía que U2 reclamara el evento histórico ya confirmado por
 U1. Corrección: `cobertura_contigua_eventos` analiza **sólo** la cola
 `E[confirmed_history_end : O]`, donde

```
confirmed_history_end = O_pred + len(bytes_canónicos(C_pred))    # DERIVADO, no persistido
```

derivado del `ConfirmedEventAnchor` del predecesor (`O`/`H`/`CID` de
`U.prueba_manifest` + verificación canónica `H` **más** `C.datos == M`). La historia
 confirmada no se reclama por la U siguiente; la cola nueva sigue exigiéndose 100 %
 reclamada (K-C1 preservado, rogue bloquea con 0 escrituras). No se añade campo durable,
 no se cambia `O`/`H`/`C` (`H` sigue excluyendo `C`), no hay `version_schema` nuevo ni
 migración. El ancla real ausente/sustituida/corrupta ⇒ fail-closed.

**M1 (`ErrorPrepareIlegal` escapaba del REPL).** El helper `TurnoDurable._commit` traduce
`ErrorCommit` (`ErrorPrepareIlegal` incluido) y `ErrorUnidadDesincronizada` a
`ErrorTurnoDurable` conservando `__cause__`; `procesar` los trata como recuperables
(NK11.9), el pending queda vivo y no hay traceback. No se usa `except Exception`.

**Evidencia**: `pytest -q` → **3062 passed**; W5 focal **102**; W9 focal **98**; F-08 **30**;
regresión W8b/W8a/W7/W6/W5/W4/W3/W2/W1/W0b/audit/baseline verde; `ruff`/`format`/`mypy`(88)/
`check_linea_base`/`check_perfil` verdes. Sensibilidad S1-S5 + M1 (copia `/tmp`, restaurada
por sha256): 6/6 RED. Tests nuevos: 7 W5 (`test_c1_f..l`) + 5 E2E (domain→simple,
domain→domain, cadena de 3, rogue no mata REPL, recovery dominio + siguiente).
