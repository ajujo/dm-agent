# Tools `consecuencia.*` (F5.7b.1 / F5.7b.2)

> Módulo: `dm_agent.herramientas.consecuencia` · Fases: F5.7b.1 (tool), F5.7b.2 (narración)

## Propósito

Generar una consecuencia narrativa estructurada cuando un personaje queda a 0 HP
(caído, estable o moribundo). La herramienta es **determinista**: no usa LLM, no
tira dados, no cura al personaje, no lo mata definitivamente y no toca inventario.

La consecuencia se registra en la bitácora narrativa con `tipo="consecuencia"`,
`origen="sistema"` e importancia=4, permitiendo que el DM continúe la escena con
contexto mecánico fuera del LLM.

## Tools

| Interno | API (LLM) | Persiste | Evento |
|---|---|---|---|
| `consecuencia.resolver_caida` | `consecuencia_resolver_caida` | sí (bitácora) | — |

## Inputs / outputs

### `consecuencia_resolver_caida`
```json
// in
{"campaña_id":"campana_demo","personaje_id":"pj_tyr",
 "severidad":"moderada","tipo_preferido":"auto",
 "motivo":"Tyr quedó estable tras ser derrotado por ratas gigantes"}
// out
{"ok":true,"personaje_id":"pj_tyr","estado_vital":"estable","hp_actual":0,
 "tipo":"perdida_tiempo","severidad":"leve",
 "resumen":"Tyr sobrevive, pero pierde tiempo inconsciente y despierta vulnerable.",
 "nueva_escena":"Tyr despierta en el suelo frío, estable pero sin fuerzas...",
 "ganchos":["Ha pasado tiempo suficiente para que la situación de la zona haya cambiado.",
            "Tyr sigue a 0 HP y necesita curación para actuar con normalidad."],
 "efectos":{"cambia_hp":false,"requiere_curacion_para_actuar":true,
            "perdida_tiempo":true,"muerte_definitiva":false,"hp_actual":0},
 "advertencias":[]}
```

### Parámetros

| Campo | Tipo | Obligatorio | Default | Descripción |
|---|---|---|---|---|
| `campaña_id` | string | sí | — | ID de la campaña activa. |
| `personaje_id` | string | sí | — | ID del personaje que cayó. |
| `severidad` | enum | no | `"moderada"` | `leve`, `moderada` o `grave`. Se auto-ajusta según estado vital si es `moderada` (estable→leve, moribundo→grave). |
| `tipo_preferido` | enum | no | `"auto"` | Tipo de consecuencia explícito o `"auto"` para selección determinista por estado vital. |
| `motivo` | string | no | `"caída en combate"` | Breve descripción de por qué cayó el personaje. |
| `estado_vital` | string | no | `"caido"` | Estado vital del personaje (`estable`, `caido`, `moribundo`). |
| `hp_actual` | int | no | `0` | HP actual del personaje. |
| `nombre` | string | no | `personaje_id` | Nombre del personaje para personalizar plantillas. |

### Tipos de consecuencia

| Tipo | Descripción | Efectos clave |
|---|---|---|
| `despertar_malherido` | El personaje sobrevive, pero despierta malherido y debilitado. | `requiere_curacion_para_actuar: true` |
| `captura` | El personaje es capturado mientras está inconsciente. | `requiere_curacion_para_actuar: true`, advertencia de cautiverio |
| `rescate_improbable` | El personaje es rescatado por una fuerza inesperada. | `requiere_curacion_para_actuar: true` |
| `retirada_enemigos` | Los enemigos se retiran, dejando un rastro de incertidumbre. | `requiere_curacion_para_actuar: true` |
| `perdida_tiempo` | El personaje pierde tiempo inconsciente y despierta vulnerable. | `requiere_curacion_para_actuar: true`, `perdida_tiempo: true` |
| `despertar_en_otro_lugar` | El personaje despierta en un lugar desconocido. | `requiere_curacion_para_actuar: true`, `perdida_tiempo: true`, advertencia de territorio desconocido |
| `amenaza_pendiente` | Una amenaza mayor se cierne sobre la zona. | `requiere_curacion_para_actuar: true`, advertencia de amenaza mayor |

### Selección automática por estado vital

Cuando `tipo_preferido="auto"`, la herramienta elige un tipo según el estado vital
del personaje usando un hash determinista del motivo para variedad:

| Estado vital | Opciones disponibles |
|---|---|
| `estable` | `perdida_tiempo`, `retirada_enemigos`, `despertar_malherido`, `amenaza_pendiente` |
| `caido` | `amenaza_pendiente`, `perdida_tiempo` |
| `moribundo` | `captura`, `rescate_improbable`, `despertar_en_otro_lugar` |

### Advertencias automáticas

Según el estado vital, la herramienta añade advertencias adicionales:

| Estado vital | Advertencia |
|---|---|
| `caido` | "El personaje está caído y aún puede requerir salvaciones de muerte." |
| `moribundo` | "El personaje está moribundo (estado crítico). La situación es grave." |

## Invariante

- **No cura HP.** El campo `efectos.cambia_hp` es siempre `false`.
- **No mata definitivamente.** El campo `efectos.muerte_definitiva` es siempre `false`.
- **No toca inventario.** La herramienta no modifica `Ficha.inventario`.
- **Requiere curación para actuar.** El campo `efectos.requiere_curacion_para_actuar` es siempre `true`.

## Selección contextual

La herramienta se expone automáticamente cuando el mensaje del usuario contiene
palabras clave relacionadas con consecuencias tras caída:

- "qué ocurre después", "continúa la escena", "resuelve la derrota"
- "está estable", "está inconsciente", "despierta", "captura"
- "consecuencia", "lo dan por muerto", "derrota"

No se expone para acciones típicas de ficha ("muéstrame la ficha") ni ataque
("ataca a la rata").

## Narración tras consecuencia (F5.7b.2)

El prompt del DM incluye reglas de narración estrictas tras una consecuencia
de caída para evitar que el modelo prometa mecánicas no implementadas:

- **No prometa recuperación de HP por descansar** si no hay herramienta de
  descanso o curación disponible.
- **Opciones seguras sugeribles:** buscar refugio, esperar, pedir ayuda,
  evaluar el entorno, comprobar si hay curación disponible, arrastrarse
  con dificultad o aceptar la consecuencia.
- **Inventario como comprobación, no como hecho:** "comprueba si tienes
  una poción", nunca "bebe tu poción" sin haber verificado que existe.
- **Curación requiere medios:** magia, poción, medicina, descanso reglado
  o herramienta disponible.
- **No mates definitivamente** al personaje.
- **No cures automáticamente** al personaje.
- **No apliques pérdida real de objetos ni cambios de inventario.**
- **Usa explícitamente los campos de la tool:** `tipo`, `severidad`,
  `resumen`, `nueva_escena`, `ganchos`, `efectos`, `advertencias`.

## Persistencia

La consecuencia se registra en la bitácora narrativa mediante
`GestorMemoriaNarrativa.registrar_entrada()` con:

- `tipo="consecuencia"`
- `origen="sistema"`
- `importancia=4`
- `tags=[tipo, severidad, "caida", personaje_id]`
- `titulo="Consecuencia: {nombre} — {tipo}"`

El contenido incluye la consecuencia renderizada con plantillas, ganchos y
advertencias.

## Tests

`tests/test_tools_consecuencia.py` (28 tests): registro, ejecución para los 3
estados vitales, tipos explícitos y automáticos, severidad, advertencias,
persistencia en bitácora, tags, validación de errores, plantillas completas,
selección contextual (positiva y negativa).

`tests/test_tool_discipline.py` (11 tests F5.7b.2): verificación de que el
prompt contiene reglas de narración tras caída — prohíbe curación automática,
no promete recuperación por descanso, indica 0 HP = incapacidad, exige usar
campos de la tool, sugiere opciones seguras, prohíbe matar definitivamente,
prohíbe pérdida de objetos, formula inventario como comprobación, menciona
`consecuencia_resolver_caida`, menciona `despertar_malherido`, menciona
`requiere_curacion_para_actuar`.
