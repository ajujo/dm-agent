# Tools `hp_xp.*` (F3.4)

> Módulo: `dm_agent.herramientas.hp_xp` · Fase: F3.4

## Propósito

Modificar de forma determinista y **auditable** los puntos de golpe y la
experiencia de un personaje. Desde F3.4, cualquier cambio semántico de daño,
curación o XP debe pasar por estas tools (no por `ficha.actualizar`, que es
genérica/administrativa). Cada cambio exitoso carga la ficha con `GestorEstado`,
modifica solo el campo permitido, **revalida con `Ficha`**, guarda de forma
atómica y **registra un evento** en `eventos.jsonl` (ver
[`../estado/eventos.md`](../estado/eventos.md)).

Coherente con [D17](../decisiones/0017-dnd55-narrativo-solitario.md): lógica
simple, compatible con teatro de la mente.

## Tools

| Interno | API (LLM) | Persiste | Evento |
|---|---|---|---|
| `hp_xp.aplicar_daño` | `hp_xp_aplicar_dano` | sí | `daño_aplicado` |
| `hp_xp.aplicar_curacion` | `hp_xp_aplicar_curacion` | sí | `curacion_aplicada` |
| `hp_xp.otorgar_xp` | `hp_xp_otorgar_xp` | sí | `xp_otorgada` |
| `hp_xp.consultar_estado_vital` | `hp_xp_consultar_estado_vital` | no | — |
| `hp_xp.tirar_salvacion_muerte` | `hp_xp_tirar_salvacion_muerte` | sí | `salvacion_muerte_tirada` |
| `hp_xp.estabilizar_personaje` | `hp_xp_estabilizar_personaje` | sí | `personaje_estabilizado` |

> El nombre interno usa español (`daño`); el nombre API translitera diacríticos a
> ASCII (`ñ→n`) por compatibilidad OpenAI: `hp_xp_aplicar_dano`.

## Inputs / outputs

### `hp_xp_aplicar_daño`
```json
// in
{"campaña_id":"campana_demo","personaje_id":"pj_tyr","cantidad":7,
 "tipo_daño":"cortante","motivo":"ataque de goblin"}
// out
{"ok":true,"personaje_id":"pj_tyr","hp_antes":18,"hp_despues":11,
 "hp_max":20,"estado_vital":"herido"}
```
`cantidad` entero > 0. `hp_actual` baja hasta un mínimo de 0. No aplica
resistencia/vulnerabilidad/inmunidad ni salvaciones. Cuando el daño baja a 0 HP,
reinicia contadores de salvación de muerte y elimina la estabilización.

### `hp_xp_aplicar_curacion` (F5.8.1)
```json
// in
{"campaña_id":"campana_demo","personaje_id":"pj_tyr","cantidad":5,
 "fuente":"poción menor de curación","motivo":"bebe la poción"}
// out
{"ok":true,"personaje_id":"pj_tyr","curacion_solicitada":5,"curacion_aplicada":5,
 "hp_antes":6,"hp_despues":11,"hp_max":20,"estado_vital_antes":"herido",
 "estado_vital_despues":"herido","estabilizado":false,
 "salvaciones_muerte":{"exitos":0,"fallos":0},"fuente":"poción menor de curación",
 "motivo":"bebe la poción"}
```
`cantidad` entero > 0. `hp_actual` sube hasta un máximo de `hp_max`. Sin curación
con dados, estabilización ni condiciones.

**Recuperación desde 0 HP (F5.8.1):** Cuando el personaje tiene 0 HP, la curación
lo levanta a `min(cantidad, hp_max)`, limpia `estabilizado` y reinicia salvaciones
de muerte a 0/0.

**Sin efecto en HP máximo:** Cuando el personaje ya está en `hp_max`, devuelve
`ok=True` con `curacion_aplicada=0` y aviso `"ya estás en HP máximo"`.

**Campos nuevos (F5.8.1):** `fuente` (origen narrativo de la curación), `motivo`
(contexto narrativo), `curacion_solicitada`, `curacion_aplicada`,
`estado_vital_antes`, `estado_vital_despues`, `estabilizado`, `salvaciones_muerte`.

**Política de curación declarativa (F5.8.1b):** Mientras no exista un sistema de
consumibles curativos reales, `hp_xp_aplicar_curacion` representa curación
directa/declarativa. No consume inventario. Si el usuario declara una fuente y
una cantidad concreta de curación, la herramienta se invoca directamente sin
consultar inventario. El inventario solo se consulta cuando el usuario pide
explícitamente comprobar inventario o usar/consumir un recurso inventariado.
El consumo real de pociones e inventario curativo queda pendiente de una fase
futura. La selección contextual expone `hp_xp_aplicar_curacion` para frases
declarativas de curación y no expone inventario a menos que haya una acción
explícita de inventario ("comprueba mi inventario", "¿tengo alguna poción?").

### `hp_xp_otorgar_xp`
```json
// in
{"campaña_id":"campana_demo","personaje_id":"pj_tyr","cantidad":50,"motivo":"encuentro social"}
// out
{"ok":true,"personaje_id":"pj_tyr","xp_antes":100,"xp_despues":150,"subida_nivel_pendiente":null}
```
`cantidad` entero > 0. Suma a `ficha.xp`. **No** calcula subida de nivel
(`subida_nivel_pendiente` es informativo y siempre `null` por ahora).

### `hp_xp_consultar_estado_vital`
```json
// in
{"campaña_id":"campana_demo","personaje_id":"pj_tyr"}
// out
{"ok":true,"personaje_id":"pj_tyr","hp_actual":11,"hp_max":20,
 "porcentaje_hp":55.0,"estado_vital":"herido"}
```
No modifica ni registra evento. Cuando HP=0, incluye `requiere_salvaciones_muerte`,
`salvaciones_muerte` (exitos/fallos) y `estabilizado`.

### `hp_xp_tirar_salvacion_muerte` (F5.7a)
```json
// in
{"campaña_id":"campana_demo","personaje_id":"pj_tyr","semilla":42}
// out
{"ok":true,"personaje_id":"pj_tyr","hp_actual":0,"hp_max":12,
 "dado":15,"salvaciones_muerte":{"exitos":1,"fallos":0},
 "estado_vital":"caido","resultado":"en_progreso"}
```
Tira una salvación de muerte para un personaje con 0 HP. d20 ≥ 10 = éxito, ≤ 9 = fallo.
Natural 20 = 1 éxito + recuperación. Natural 1 = 2 fallos. 3 éxitos = estabilizado,
3 fallos = moribundo. Rechaza personajes con HP > 0 o ya estabilizados.

### `hp_xp_estabilizar_personaje` (F5.7a)
```json
// in
{"campaña_id":"campana_demo","personaje_id":"pj_tyr","motivo":"medicina exitosa"}
// out
{"ok":true,"personaje_id":"pj_tyr","estado_vital":"estable",
 "exitos":0,"fallos":0,"motivo":"medicina exitosa"}
```
Estabiliza manualmente un personaje con 0 HP: reinicia contadores de salvación
de muerte y establece `estabilizado=True` (persistente). Requiere acción del DM
(medicina, descanso, magia, etc.). Rechaza personajes con HP > 0, ya estabilizados
o moribundos (3 fallos).

## `estado_vital`

```text
sano       -> hp_actual == hp_max
herido     -> 25% < hp_actual < hp_max
critico    -> 0 < hp_actual <= 25% de hp_max
moribundo  -> hp_actual == 0 y salvaciones_fallos >= 3
estable    -> hp_actual == 0 y (salvaciones_exitos >= 3 o estabilizado == True)
caido      -> hp_actual == 0 y no estable ni moribundo
```

Desde F5.7a, el campo `Ficha.estabilizado` (bool, default `False`) permite
persistir el estado "estable" tras estabilización manual, incluso con contadores
reiniciados a 0/0. El daño a 0 HP elimina la estabilización; la curación a HP > 0
también la elimina y reinicia los contadores.

## Errores

Entrada inválida, cantidad ≤ 0, campaña/ficha inexistente, JSON/esquema inválido
→ `ResultadoHerramienta(ok=False, errores=[...])`. Nunca se propaga un traceback
al LLM.

## Límites (F3.4)

- **No hay combate**, iniciativa ni ataques (esto es la base de mecánica para
  F5 — combate).
- **No hay muerte automática**: 3 fallos = "moribundo" (estado crítico), no muerte.
- **No hay subida de nivel automática**.
- No hay inventario complejo, reglas adaptadas, hechizos, RAG ni memoria avanzada.
