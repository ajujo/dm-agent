# Tool: `escena.transicionar` (F5.10.1, ampliada en F5.10.2)

Transición básica de escena y elección de ruta, con zonas adicionales, condiciones de acceso y efectos de entrada narrativos.

## Propósito

Registrar y resolver transiciones de escena cuando el jugador elige explícitamente una ruta o entra en una nueva zona. Desde F5.10.2 cada zona puede declarar **condiciones de acceso** (requisitos evaluados read-only contra la `Ficha`) y **efectos de entrada** (flags narrativos estructurados). No implementa mapa completo, navegación compleja, encuentros aleatorios, trampas mecánicas ni daño automático.

## Esquema

```json
{
  "type": "object",
  "properties": {
    "campaña_id": {"type": "string", "description": "ID de la campaña activa."},
    "personaje_id": {"type": "string", "description": "ID del personaje que se traslada."},
    "destino": {"type": "string", "description": "Destino de la transición. Puede ser un ID de escena (sotano, pasillo_humedo, tunel_estrecho, escalera_mohosa, cruce_iluminado, camara_sellada, pozo_seco, biblioteca_derruida) o una descripción natural."},
    "origen": {"type": "string", "description": "Escena de origen (opcional)."},
    "ruta": {"type": "string", "description": "Ruta tomada (opcional, ej. 'puerta_pesada')."},
    "descripcion": {"type": "string", "description": "Descripción narrativa de la transición (opcional)."},
    "enfoque": {"type": "string", "enum": ["cauto", "normal", "rapido", "sigiloso"], "default": "normal"},
    "cambia_escena": {"type": "boolean", "default": true}
  },
  "required": ["campaña_id", "personaje_id", "destino"],
  "additionalProperties": false
}
```

No hay campos `required` nuevos en F5.10.2; los requisitos de zona se modelan en `ESCENAS`, no en el schema.

## Escenas definidas

| ID | Nombre | Descripción breve |
|---|---|---|
| `sotano` | Sótano | Sótano húmedo y oscuro con puerta pesada |
| `pasillo_humedo` | Pasillo húmedo | Pasillo de piedra húmeda con luz amarillenta al fondo |
| `tunel_estrecho` | Túnel estrecho | Túnel angosto que apenas permite gatear |
| `escalera_mohosa` | Escalera mohosa | Escalera de piedra cubierta de moho hacia arriba |
| `cruce_iluminado` | Cruce iluminado | Cruce amplio con tres pasillos convergentes |
| `camara_sellada` | Cámara sellada | Cámara tras puerta de hierro que exige una llave (F5.10.2) |
| `pozo_seco` | Pozo seco | Pozo profundo con escalera de hierro hacia la oscuridad (F5.10.2) |
| `biblioteca_derruida` | Biblioteca derruida | Biblioteca en ruinas con estanterías derruidas (F5.10.2) |

## Condiciones de acceso (`condiciones_de_acceso`, F5.10.2)

Cada escena declara una lista `condiciones_de_acceso` (puede estar vacía). En `ejecutar`, tras el gate HP=0, las condiciones se evalúan **read-only** contra la `Ficha` del personaje: nunca se modifica ni se consume nada.

| Tipo | Claves | Semántica | Comportamiento al no cumplirse |
|---|---|---|---|
| `hp` | `{"tipo": "hp", "descripcion": "..."}` | Exige `hp_actual >= 1` (el gate HP=0 existente ya lo cubre; en F5.10.2 ninguna zona lo declara) | Bloqueante: `ok=False` + errores |
| `objeto` | `{"tipo": "objeto", "objeto": "<nombre>", "descripcion": "..."}` | La `Ficha.inventario` debe contener un item cuyo nombre coincida o contenga `<nombre>` (case-insensitive). Lectura, nunca consumo | Bloqueante: `ok=False` + errores + aviso con la herramienta que lo resuelve (`inventario.listar`/`inventario.añadir`) |
| `condicion` | `{"tipo": "condicion", "condicion": "<nombre>", "descripcion": "..."}` | La `Ficha.condiciones` **no** debe contener `<nombre>` (p. ej. no estar `atado`) | Bloqueante: `ok=False` + errores + aviso |
| desconocido | `{"tipo": "otro", ...}` | Informativo: no bloquea, solo se reporta en `avisos` | No bloquea |

Casos borde:
- **Sin ficha** (no verificable): las condiciones no bloquean; se reportan como avisos informativos y la transición sigue (`ok=True`).
- **Lista vacía** (p. ej. `pozo_seco`): transición normal, sin bloqueo.

Ejemplos de bloqueo en F5.10.2:
- `camara_sellada` sin llave → `ok=False`, error «La puerta de hierro exige una llave.» + aviso «Usa inventario.listar o inventario.añadir para obtener 'llave'.»
- `biblioteca_derruida` con el personaje en condición `atado` → `ok=False`, error «No se puede entrar estando atado.» + aviso «Resuelve la condición 'atado' antes de transicionar.»

## Efectos de entrada (`efectos_de_entrada`, F5.10.2)

Cada escena declara un dict `efectos_de_entrada` de flags narrativos (espejo del patrón de `consecuencia.py`). Lista cerrada de claves permitidas:

| Flag | Significado | En F5.10.2 |
|---|---|---|
| `cambia_hp` | Cambia el HP del personaje | Siempre `False` cuando está presente; ningún efecto aplica daño, curación ni consumo |
| `requiere_llave` | La entrada estaba sellada y exigió una llave | `camara_sellada` |
| `pierde_tiempo` | La entrada consume un tiempo apreciable | `pozo_seco` |
| `revela_peligro` | Algo en la zona parece acechar en silencio | `biblioteca_derruida` |
| `desencadena_evento` | Reserva para eventos futuros (no usada en F5.10.2) | — |

Los efectos se devuelven en `datos["escena"]["efectos_de_entrada"]` y, cuando no están vacíos, se narran en la bitácora (bloque «Efectos de entrada» del `contenido`, nunca en el `resumen`). Son **solo estructurados/narrativos**: ningún flag produce un cambio mecánico.

## Aliases de destino

| Frase | Destino canónico |
|---|---|
| puerta, umbral, luz, "avanzo hacia la luz" | `pasillo_humedo` |
| cruce, bifurcación | `cruce_iluminado` |
| túnel, tunel, "gateo por el túnel" | `tunel_estrecho` |
| escalera, "subo la escalera" | `escalera_mohosa` |
| sótano, sotano, "vuelvo al sótano" | `sotano` |
| camara, camara sellada, cámara, cámara sellada (F5.10.2) | `camara_sellada` |
| pozo, pozo seco (F5.10.2) | `pozo_seco` |
| biblioteca, biblioteca derruida (F5.10.2) | `biblioteca_derruida` |

## Resultado

```json
{
  "ok": true,
  "personaje_id": "pj:tyr",
  "origen": "sotano",
  "destino": "pasillo_humedo",
  "ruta": "puerta_pesada",
  "enfoque": "normal",
  "cambia_escena": true,
  "escena": {
    "id": "pasillo_humedo",
    "nombre": "Pasillo húmedo",
    "descripcion": "...",
    "estado": "activa",
    "opciones": ["...", "...", "...", "..."],
    "riesgos": ["..."],
    "condiciones_de_acceso": [],
    "efectos_de_entrada": {}
  },
  "resumen": "Tyr cruza por puerta pesada y llega a Pasillo húmedo.",
  "ganchos": ["...", "...", "..."]
}
```

## Validaciones

- **HP = 0:** El personaje no puede transicionar si está inconsciente.
- **Condiciones de acceso no satisfechas (F5.10.2):** `ok=False` con errores y avisos que nombran lo que falta y la herramienta que lo resuelve; sin ficha, las condiciones no bloquean (avisos informativos).
- **Destino desconocido:** Devuelve escena genérica pero `ok=True` (con `condiciones_de_acceso: []` y `efectos_de_entrada: {}`).
- **Falta de argumentos:** `ok=False` con mensaje de error.

## Registro narrativo

Cada transición se registra en la bitácora narrativa con:
- **Tipo:** `transicion_escena`
- **Contenido:** Resumen, origen, destino, descripción, opciones y riesgos; si `efectos_de_entrada` no está vacío, un bloque «Efectos de entrada» (F5.10.2)
- **Importancia:** 3
- **Tags:** `transicion`, destino, enfoque, personaje_id

## Restricciones

- **No cambia HP.**
- **No consume inventario.**
- **No inicia combate automáticamente.**
- **No aplica daño.**
- **No implementa:** mapa completo, navegación compleja, encuentros aleatorios, trampas mecánicas, economía, tesoro, movimiento táctico.

## Selección contextual

La tool se expone cuando el mensaje del usuario contiene frases como:
- "cruzo la puerta", "entro en el túnel", "subo la escalera"
- "avanzo hacia la luz", "tomo el pasillo de la izquierda"
- "vuelvo al sótano", "regreso atrás"
- Zonas nuevas (F5.10.2): **solo** los nombres completos multi-palabra — "camara sellada"/"cámara sellada", "pozo seco", "biblioteca derruida" — por ejemplo «Entro en la cámara sellada», «Bajo al pozo seco», «Reviso la biblioteca derruida»

Las palabras sueltas (`camara`, `pozo`, `biblioteca`) **no** activan `escena_transicionar`: el patrón de precisión de F5.10.1 exige expresiones específicas, para que frases puramente exploratorias no expongan la tool:
- "¿Qué hay en el pozo?" → pregunta, sin transición
- "Investigo la biblioteca" → exploración, sin transición
- "Busco trampas en la biblioteca" → `exploracion_tirada_habilidad`, sin transición

No se expone para:
- "fuerzo la puerta" → `exploracion_tirada_habilidad`
- "me acerco en silencio" → `exploracion_tirada_habilidad`
- "busco una salida" → `exploracion_resolver_accion`
