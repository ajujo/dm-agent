# MAPA DE IMPLEMENTACIÓN — D-W9-03 IMPLEMENTATION BACKFILL

> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md`; review
> `.scratch/r1-05-impl/w9/VERIFICACION-SOL-D-W9-03-DOMAIN-TRANSITION-ARCH-REVIEW.md`
> (A — IMPLEMENTATION BACKFILL); PLAN §W9 (19 waves, 0 W9-bis).
> Sin commit. Sin W10+. Sin nueva wave.

Veredicto del review reproducido: **KERNEL SUFFICIENT · DURABLE MODEL SUFFICIENT ·
`DOMAIN_TRANSITION_STATE` YA ES REPRESENTABLE · R0-03 WRITER REUSABLE · HOTFIX W6 ·
GENERALIZATION W7 · W9 PLANNERS · NO NEW WAVE · F-08 INTACT**. La implementación cierra
el puente que faltaba, sin nuevo schema durable ni nuevo concepto.

## Tabla requisito → kernel → schema existente → gap → layer → path → test

| requisito | kernel | schema ya existente | gap de implementación (antes) | layer owner | path | test |
|---|---|---|---|---|---|---|
| writer family `GestorTransiciones` | NK1.7-bis | `FamiliaEscritor` (`unidad.py:40`) | no estaba en `_FAMILIAS_FISICAS`; executor rechazaba la familia | HOTFIX W6 | `estado/coordinador.py` | `test_w6_domain_transition.py::test_dominio_apply_fisico_una_vez` |
| after-state de dominio | NK1.7-bis | `AfterStateDomainTransition` | schema-only, nunca construido productivamente | HOTFIX W6 | `estado/coordinador.py` | `test_dominio_classifier_after_state` |
| APPLY dominio | NK4.7-bis/ter | `ReplayEnvelope.argumentos_normalizados` | no existía la rama que delega en R0-03 | HOTFIX W6 | `estado/coordinador.py` | `test_w9_combate_iniciar_referencia_sellada` |
| adjudicación conjunta evento+estado | NK5.1 + NK1.5-bis + NK1.7 | `PruebaEvento` + `AfterStateDomainTransition` | `_clasificar_evento` no consumía el after-state | HOTFIX W6 | `estado/coordinador.py` (NK5.1 aclarado) | `test_dominio_classifier_after_state` |
| replay dominio | NK6.1/NK6.3 | `modo_replay=REPLAYABLE` | `ejecutar_efecto_fisico` rechazaba la familia | HOTFIX W6 | `estado/coordinador.py` | `test_dominio_sensibilidad_executor` |
| `reparar` antes de adjudicar | NK8.3/NK11.2-bis | R0-03 `P` | no se invocaba en `recover_effect` | HOTFIX W6 | `estado/coordinador.py` | nested recovery (§65) |
| carrier de efecto de dominio en el plan | NK4.7-bis | `ToolInvocationPlan.efectos_previstos: list[int]` | `PlanInvocacion` no portaba dominio | GENERALIZATION W7 | `estado/planificacion.py` (`TransicionDominio`) | `test_w7_dos_transiciones_dominio` |
| 0..N efectos heterogéneos | NK4.7-bis | `efectos_previstos` (lista) | publicación rechazaba `eventos` y >1 `N` | GENERALIZATION W7 | `estado/coordinador.py` | `test_w7_plan_sin_efectos`, `test_w7_dos_transiciones_dominio` |
| NO PREFIX FUTURE en `N` múltiple | W6-m-02 / review §26 | `ToolInvocationPlan.append_tool_result` (receta) | no había receta diferida para `N>1` | GENERALIZATION W7 | `estado/coordinador.py` + `unidad.py` (`appends_diferidos`) | `test_sesion_cerrar_*` |
| igualdad semántica del plan | NK4.7-bis | — | `_mismo_plan_semantico` comparaba cardinalidad `N` | GENERALIZATION W7 | `estado/coordinador.py` | sensibilidad S4 |
| completitud del batch | F-08 | `efectos_previstos` | ya genérico (sin cambio) | W9/F-08 | `estado/coordinador.py` | sensibilidad S5 |
| planners de las 41 mutantes | NK4.7-bis/quater | — | 41 sin routing / rechazo fail-closed | PLANNERS W9 | `herramientas/*.py`, `planificadores.py` | `test_w9_tool_coverage.py` |
| RNG sellado | NK6.1/NK6.2 | `PruebaEvento` / `tool_result_canonico` | no sellado para dominio | PLANNERS W9 | pláners de `hp_xp`/`combate`/`dados` | RNG retry (§48) |
| LLM secundario sellado | NK4.7-bis regla 5/8 | `replay_envelope` / `entradas_n` | no tratado | PLANNERS W9 | `resumen.py`, `sesion.py` | `test_w9_planificadores_append_llm.py` |
| `activo.json` operación sellada | review §57 | `argumentos_normalizados` | no viajaba la operación de referencia | PLANNERS W9 | `combate.py`/`planificadores_dominio.py` | `test_w9_combate_iniciar_referencia_sellada` |

## Separación por layer owner

- **HOTFIX-W6** (corrección retroactiva dentro de W9, no wave nueva): familia física,
  executor, classifier, recovery en `estado/coordinador.py`. Reutiliza R0-03 sin tocar
  `estado/transicion.py`.
- **GENERALIZATION-W7**: carrier `TransicionDominio`, publicación 0..N, receta diferida
  `N>1`, igualdad semántica. No toca identidad/batch/`effect_seq`/`validar_U`/F-08.
- **PLANNERS-W9**: planificadores puros por familia + registro de cobertura total.

## No-objetivos (boundaries)

W10 (bitácora), W11 (startup/bootstrap), W12 (guards ajenos), W13 (matriz completa),
W14 (closure), R1-06 (migración). F-08 congelada. 19 waves. 0 W9-bis.
