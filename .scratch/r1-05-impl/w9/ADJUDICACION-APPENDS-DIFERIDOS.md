# ADJUDICACIÓN — `appends_diferidos` (D-W9-03-F1)

> Read-only sobre la autoridad previa; decisión de contrato durable. HEAD de partida
> `9c68eee909dadd4765f325e657ff3f1604eadb29`. Sin commit.

## Pregunta

¿Existe otra autoridad durable YA existente capaz de almacenar, para un APPEND #2..N
**antes** de que su `INTENT` pueda inscribirse (NO FUTURE PREFIX):

- `effect_seq`, writer, target, bytes/payload, receta de replay, prueba, argumentos e
  identidad?

Si existe ⇒ usar esa autoridad y retirar `appends_diferidos`.
Si no existe ⇒ formalizar `appends_diferidos` como parte del contrato v2.

## Inventario de autoridades durables en `ToolInvocationPlan` (NK4.7-bis)

| campo | forma | ¿puede portar una receta APPEND #2? |
|---|---|---|
| `efectos_previstos` | `list[int]` | **No**: sólo `effect_seq`, sin bytes/writer/target/prueba |
| `append_tool_call` | `EfectoPersistido` (uno) | **No**: reservado a `S.tool_call` |
| `append_tool_result` | `EfectoPersistido` (uno) | **No**: reservado a `S.tool_result` |
| `tool_result_canonico` | `EnvolventeToolResult` | **No**: no es una receta de efecto |
| `Invocacion.args_canonicos` | `dict` | **No**: args del modelo, no una receta de efecto |
| `ReplayEnvelope.argumentos_normalizados` | `dict` de un efecto | **No**: pertenece a un efecto ya inscrito |

No hay ninguna lista de recetas `EfectoPersistido` fuera de `appends_diferidos`. La
necesidad es real: `sesion.cerrar`/`sesion.cerrar_texto` producen **2** entradas `N` en la
misma invocación (`herramientas/sesion.py:199,229`) y sólo la primera puede inscribir
`INTENT` en la publicación.

## Decisión

**NO existe otra autoridad reutilizable.** Se **formaliza `appends_diferidos`** como parte
del **contrato durable v2** (no liberado) de `ToolInvocationPlan`:

- lista ORDENADA (por `effect_seq` ascendente) de recetas `EfectoPersistido`
  `APPEND_BACKED`/`REPLAYABLE` de la MISMA invocación;
- cada receta corresponde a un `effect_seq` ya anticipado en `efectos_previstos`;
- **no** es una segunda autoridad: antes de materializar, la receta es la autoridad; tras
  materializar, la autoridad es el `EfectoPersistido` inscrito y `validar_U` exige que
  receta y efecto coincidan;
- **no** se crea schema object, journal, `version_schema`, identidad de efecto ni contador
  nuevos.

## Versionado

`TurnoPendiente.version_schema` permanece **2**. El campo se integra en la v2 todavía no
liberada del mismo working tree; `v1` y versiones futuras siguen fail-closed. No procede
bump a `3` (política: un cambio estructural incompatible ya está cubierto por el bump
`1→2` de F-08, aún sin liberar).

## Validación

`validar_U` (NK12.2 f-quater) valida cada receta: `effect_seq` único/global/en
`efectos_previstos`, sin colisión entre invocaciones, writer `N`, binding de campaña y
`turno_tx_id`, target⇔prueba dentro de `campañas/<campaña>/`, `after_state`/`evento_id`
nulos, bytes/payload coherentes, orden creciente, sin huérfanos y coincidencia con el
efecto materializado. `_mismo_plan_semantico` compara la receta completa y
`_batch_completo` no ignora los efectos previstos.
