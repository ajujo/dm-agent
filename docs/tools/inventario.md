# Tools `inventario.*` (F3.6, F5.8.3)

> Módulo: `dm_agent.herramientas.inventario` · Fases: F3.6, F5.8.3

## Propósito

Gestionar un **inventario simple** sobre `Ficha.inventario` (lista de
`ObjetoInventario`). Toda mutación pasa por validación con `Ficha`, se guarda de
forma atómica con `GestorEstado` y registra un `Evento` auditable. Desde F3.6,
los cambios semánticos de inventario deben hacerse con estas tools, no con
`ficha.actualizar` (genérica/administrativa).

Coherente con [D17](../decisiones/0017-dnd55-narrativo-solitario.md): inventario
narrativo (llaves, pociones, pistas, armas…), sin simulador táctico.

## Tools

| Interno | API (LLM) | Persiste | Evento |
|---|---|---|---|
| `inventario.listar` | `inventario_listar` | no | — |
| `inventario.añadir` | `inventario_anadir` | sí | `objeto_añadido` |
| `inventario.quitar` | `inventario_quitar` | sí | `objeto_quitado` |
| `inventario.equipar` | `inventario_equipar` | sí | `objeto_equipado` |
| `inventario.desequipar` | `inventario_desequipar` | sí | `objeto_desequipado` |
| `inventario.usar_consumible_curacion` | `inventario_usar_consumible_curacion` | sí | `consumible_usado`, `curacion_aplicada` |

> El nombre interno usa español (`añadir`); el nombre API translitera a ASCII
> (`ñ→n`) por compatibilidad OpenAI: `inventario_anadir`.

## `ObjetoInventario`

```text
id (no vacío) · nombre (no vacío) · cantidad (>= 1) · descripcion (opcional) · equipado (bool)
```

## Inputs / outputs

Todas devuelven, en éxito, el inventario completo actualizado:

```json
{"ok": true, "personaje_id": "pj_tyr", "inventario": [ {ObjetoInventario...} ]}
```

### `inventario_listar`
```json
{"campaña_id":"campana_demo","personaje_id":"pj_tyr"}
```
No modifica ni registra evento.

### `inventario_anadir`
```json
{"campaña_id":"…","personaje_id":"pj_tyr",
 "objeto":{"id":"obj_llave","nombre":"Llave oxidada","cantidad":1,
           "descripcion":"…","equipado":false}, "motivo":"…"}
```
Valida el objeto. Si ya existe uno con el mismo `id`: **suma cantidades** (conserva
nombre; actualiza `descripcion` solo si la nueva no está vacía; conserva `equipado`).

### `inventario_quitar`
```json
{"campaña_id":"…","personaje_id":"pj_tyr","objeto_id":"obj_llave","cantidad":1,"motivo":"…"}
```
`cantidad` entero > 0. Si < actual: resta. Si == actual: elimina el objeto. Si >
actual: **error controlado** (no modifica).

### `inventario_equipar` / `inventario_desequipar`
```json
{"campaña_id":"…","personaje_id":"pj_tyr","objeto_id":"obj_espada","motivo":"…"}
```
Marca `equipado=true`/`false`. Error controlado si el objeto no existe. Sin slots,
exclusividad, dos manos ni armaduras incompatibles.

## Eventos registrados

`objeto_añadido`, `objeto_quitado`, `objeto_equipado`, `objeto_desequipado` en
`storage/campañas/<campaña_id>/eventos.jsonl`. `datos` incluye `personaje_id`,
`objeto_id`, `nombre`, `motivo` (si se da), y `cantidad`/`cantidad_antes`/
`cantidad_despues` cuando aplica (añadir/quitar). `inventario.listar` **no**
registra evento.

## Errores

Entrada inválida, objeto inválido, ficha/campaña inexistente, objeto inexistente,
cantidad ≤ 0 o quitar más de lo disponible → `ResultadoHerramienta(ok=False,
errores=[...])`. Nunca se propaga un traceback al LLM.

## Límites (F3.6)

- **No hay peso/carga.**
- **No hay oro/economía.**
- **No hay slots ni equipo complejo** (equipar es solo un flag booleano; sin
  exclusividad, dos manos ni compatibilidad de armadura).
- No hay rareza, attunement ni propiedades de armas/armaduras.
- Sin combate, reglas adaptadas, hechizos, RAG ni memoria avanzada.

Esto es la base para **exploración, recompensas/loot y combate** futuros. D17
permitirá adaptar carga, economía y loot a un estilo narrativo más adelante.

## F5.8.3/F5.8.3a: Consumibles curativos desde inventario

### `inventario_usar_consumible_curacion`

Usa un consumible curativo del inventario (poción de curación). Busca el objeto
por nombre, consume 1 unidad y aplica curación.

**Inputs:**
```json
{
  "campaña_id": "...",
  "personaje_id": "...",
  "item_nombre": "poción de curación",  // opcional, default: "poción de curación"
  "cantidad_curacion": null,            // opcional, default: 2d4+2
  "motivo": "..."                       // opcional
}
```

**Comportamiento:**
- Busca en el inventario un objeto cuyo nombre coincida con una poción de curación
  (insensible a acentos/mayúsculas)
- Nombres reconocidos: "poción de curación", "pocion de curacion", "poción",
  "pocion", "poción curativa", "pocion curativa"
- Consume 1 unidad (si queda 0, elimina el objeto)
- **F5.8.3a:** Si `cantidad_curacion` no se proporciona, tira **2d4+2** (rango 4-10).
  Si se proporciona, se respeta ese valor como curación manual.
- No supera `hp_max`
- Desde 0 HP: limpia `estabilizado`, resetea salvaciones de muerte a 0/0
- Registra dos eventos: `consumible_usado` (inventario) + `curacion_aplicada` (curación)

**Output (éxito, con fórmula 2d4+2):**
```json
{
  "ok": true,
  "personaje_id": "pj_tyr",
  "item_nombre": "Poción de curación",
  "consumido": true,
  "cantidad_consumida": 1,
  "hp_antes": 10,
  "hp_despues": 16,
  "hp_max": 20,
  "curacion_solicitada": 6,
  "curacion_aplicada": 6,
  "curacion_formula": "2d4+2",
  "curacion_tirada": {"dados": [3, 3], "modificador": 2, "total": 8},
  "fuente": "Poción de curación",
  "inventario_actualizado": true,
  "estado_vital_antes": "herido",
  "estado_vital_despues": "herido",
  "estabilizado": false,
  "salvaciones_muerte": {"exitos": 0, "fallos": 0},
  "motivo": "..."
}
```

**Output (éxito, cantidad explícita):**
```json
{
  "ok": true,
  "personaje_id": "pj_tyr",
  "item_nombre": "Poción de curación",
  "consumido": true,
  "cantidad_consumida": 1,
  "hp_antes": 10,
  "hp_despues": 14,
  "hp_max": 20,
  "curacion_solicitada": 4,
  "curacion_aplicada": 4,
  "fuente": "Poción de curación",
  "inventario_actualizado": true,
  "estado_vital_antes": "herido",
  "estado_vital_despues": "herido",
  "estabilizado": false,
  "salvaciones_muerte": {"exitos": 0, "fallos": 0},
  "motivo": "..."
}
```

**Errores:**
- No se encontró poción en el inventario
- `cantidad_curacion` no es entero positivo
- Faltan `campaña_id` o `personaje_id`

**Selección contextual:**
- "uso una poción de mi inventario" → `inventario_usar_consumible_curacion`
- "gasto una poción de mi mochila" → `inventario_usar_consumible_curacion`
- "bebo una poción de mi bolsa" → `inventario_usar_consumible_curacion`
- "uso una poción de curación sobre Tyr y recupera 4 HP" → `hp_xp_aplicar_curacion` (declarativa)

**Límites (F5.8.3/F5.8.3a):**
- Sin pociones superiores
- Sin economía, rareza, peso/capacidad
- Sin medicina, heridas persistentes, descanso adicional
