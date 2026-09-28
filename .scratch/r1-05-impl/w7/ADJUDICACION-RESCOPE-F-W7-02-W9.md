# ADJUDICACIÓN FINAL — F-W7-02: SPLIT W7 / W9 (no re-scope total)

> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` +
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (§W7/§W9, enmendado).
> Review origen: `.scratch/r1-05-impl/w7/VERIFICACION-SOL-TOOL-PLANNING-REVIEW-W7.md`
> (F-W7-02 MODERATE / D-W7-03 FINDING).
> Decisión del operador: **split normativo parcial**, ratificado. NO re-scope total.

## 1. Decisión

F-W7-02 se resuelve por **split de ownership**, no moviendo toda la finding a W9:

| capa | ownership | contenido |
|---|---|---|
| **W7** | PLAN (puro, sin APPLY) | extracción PLAN≠APPLY de `consecuencia`/`exploracion`/`escena`; `planificar_consecuencia`/`planificar_exploracion`/`planificar_escena`/`planificar_tirada_habilidad`; registro en `RegistroPlanificadores` interno; tests de pureza/determinismo; `reanudar_invocaciones` capaz de continuar el batch con esos planners, sin LLM ni APPLY de negocio |
| **W9** | APPLY productivo | conexión de los planners al flujo real; `agente.py` con `ctx.tx`/JOIN; routing del APPLY por el coordinator; migración/eliminación del bypass legacy de writers; auditoría final (AST/runtime) de que los writers productivos ya conectados pasan obligatoriamente por plan/coordinator |

## 2. Lo que W7 implementa (verificado)

- `consecuencia.py`: `_calcular_resolver_caida` (puro) + `planificar_consecuencia` + `crear_planificador_consecuencia`; `ejecutar` delega en el cálculo puro y aplica.
- `exploracion.py`: `_calcular_resolver_accion` / `_calcular_tirada_habilidad` (puros) + `planificar_exploracion` / `planificar_tirada_habilidad` + sus `crear_planificador_*`.
- `escena.py`: `_calcular_transicionar` (puro) + `planificar_escena` + `crear_planificador_escena`.
- `herramientas/planificadores.py`: `crear_registro_planificadores(gestor_estado)` — registry **interno** de funciones puras (no registry público, no capability gate).
- `estado/planificacion.py`: `plan_desde_calculo` (id/timestamp deterministas desde `ContextoPlanificacion`) y `ContextoPlanificacion.timestamp`.
- `estado/coordinador.py`: `reanudar_invocaciones(planificadores)` continúa invocaciones del batch sin plan.
- Tests: `test_planificadores_reales.py` (pureza/determinismo/registro/side-effects/reanudación) y auditoría AST ampliada en `test_auditoria_writers_directos.py`.

## 3. Lo que se difiere a W9 (explícito)

- `agente.py`: `responder` recibe `ctx.tx`; cada `ToolCall` es JOIN (hoy `agente.py:270` despacha con `ctx=None`).
- Routing del APPLY de las tools reales por el coordinator (`ctx.tx`).
- Migración/eliminación del bypass legacy de writers a `N`.
- Auditoría AST/runtime de que **todos** los writers productivos pasan por el plan.

No se afirma que toda la finding se movió a W9: la parte PLAN (extracción/registro/pureza) queda
en W7 y está implementada.

## 4. Justificación (para el registro)

El requisito literal «la aplicación pasa por el coordinator cuando hay `ctx.tx`» y la auditoría
«todos los writers reales pasan por el plan» dependen del `ctx.tx`/JOIN que introduce W9. La
separación PLAN (W7) / APPLY (W9) evita código muerto en W7 y respeta los boundaries del PLAN.

## 5. PLAN enmendado

`doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W7 y §W9 documentan el split como
**clarificación de ownership, no cambio del kernel**. Baseline `tests/_regreso/linea_base.jsonl`
sin tocar.
