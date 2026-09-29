# GENERALIZACIÓN W7 — EFECTOS DE TOOL 0..N HETEROGÉNEOS

> Corrección retroactiva dentro de W9. Cierra D-W7-02 (la limitación declarada de W7:
> «a lo sumo UN efecto de dominio `APPEND_BACKED` (N) por invocación»). Sin commit.

## Defecto reproducido (antes)

`ContextoUnidad.publicar_invocacion_planificada` **rechazaba** `plan.eventos` y
`len(plan.entradas_n) > 1`. `PlanInvocacion` sólo portaba `entradas_n`/`eventos`;
`_mismo_plan_semantico` comparaba cardinalidad `N`; `_construir_tool_invocation_plan` sólo
inscribía `N`.

## Capacidad ya existente (schema)

`ToolInvocationPlan.efectos_previstos: list[int]` admite cualquier nº de `effect_seq`
heterogéneos; `PruebaEvento.eventos: list[Evento]`; `ExpectedAfterState` unión
discriminada con `DOMAIN_TRANSITION_STATE`. La generalización **consume** esa capacidad.

## Cambios acotados

1. `estado/planificacion.py`: nuevo `TransicionDominio` (receta pura: operación, ruta,
   modelo candidato, after-state/oráculo, eventos, target, referencia, tipo de entidad) y
   `PlanInvocacion.dominios: tuple[TransicionDominio, ...]`. `mutante` = dominios ∨ eventos ∨ N.
2. `estado/coordinador.py`:
   - `construir_efecto_dominio` / `construir_efecto_evento` sellan la subop `EVENT_BACKED`
     con `after_state` `DOMAIN_TRANSITION_STATE` / `EVENT_SET`.
   - `publicar_invocacion_planificada` inscribe `S.tool_call` + **0..N** efectos en orden
     canónico (dominios, eventos, primer `N`) + plan.
   - `_construir_tool_invocation_plan`: `n_dominio = dominios + eventos + entradas_n`;
     `efectos_previstos` lista TODOS los `effect_seq`.
   - `_mismo_plan_semantico` compara el CONTENIDO de todos los efectos (no cardinalidad).
   - `_batch_completo` ya era genérico (sin cambio, F-08).
3. **NO PREFIX FUTURE (review §26).** Para >1 append a `N` en la misma invocación, sólo el
   PRIMERO se inscribe como `INTENT`; los posteriores son **recetas diferidas**
   (`ToolInvocationPlan.appends_diferidos`, mismo patrón que `append_tool_result`) que se
   inscriben **en orden**, cada una tras quedar `APPLIED` la anterior, sellando su offset
   contra el prefijo físico real (`_calcular_append`, W6-m-02). `inscribir_entrada_diferida`
   reconstruye la entrada desde `argumentos_normalizados['entrada_canonica']`. Aditivo: no
   cambia identidad/`effect_seq`/F-08.

## Evidencia

`tests/test_w6_domain_transition.py`:
`test_w7_plan_sin_efectos` (0 efectos), `test_w7_dos_transiciones_dominio` (2 dominios),
`test_w7_multi_n_diferido_sin_prefijo_virtual` (2 × `N` diferidos, sin prefijo virtual).
`tests/test_w9_planificadores_append_llm.py` cubre `resumen.*`/`sesion.*` (LLM en PLAN).

## Residual honesto

No se ha encontrado ninguna tool real que necesite una combinación que el schema no pueda
expresar. Las combinaciones mixtas (dominio + `N`) están soportadas por el orden canónico.

---

## Post-review Sol (D-W9-03-F1) — `appends_diferidos` como contrato v2

La Closure Review Sol marcó `ToolInvocationPlan.appends_diferidos` (introducido aquí) como
representación durable fuera de contrato y fuera de `validar_U`. Adjudicación: **no** existe
otra autoridad durable que pueda portar la receta APPEND #2..N antes de su `INTENT`
(`efectos_previstos` sólo lleva `effect_seq`; `append_tool_call`/`append_tool_result` son
singulares). Por tanto el campo se **formaliza**:

- definido en kernel NK4.7-bis (regla 9) y validado en NK12.2 f-quater;
- validado en `validar_U` (`_validar_appends_diferidos`): unicidad/globalidad de `effect_seq`,
  membresía en `efectos_previstos`, writer `N`, binding de campaña y `turno_tx_id`,
  target⇔prueba dentro de la campaña, bytes/payload, orden, sin huérfanos y coincidencia con
  el efecto materializado;
- comparado completo en `_mismo_plan_semantico`;
- `_batch_completo` no lo ignora;
- recovery consume la receta sin recomputar;
- `version_schema` permanece **2** (v2 aún no liberada); no hay nueva wave.

Los 0..N efectos heterogéneos siguen soportados: `efectos_previstos` incluye TODOS los
`effect_seq`; `appends_diferidos` sólo los APPEND que no pueden inscribir `INTENT` por NO
FUTURE PREFIX.
