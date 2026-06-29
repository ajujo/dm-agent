# Tool: `escena.transicionar` (F5.10.1)

Transición básica de escena y elección de ruta.

## Propósito

Registrar y resolver transiciones de escena cuando el jugador elige explícitamente una ruta o entra en una nueva zona. No implementa mapa completo, navegación compleja, encuentros aleatorios, trampas mecánicas ni daño automático.

## Esquema

```json
{
  "type": "object",
  "properties": {
    "campaña_id": {"type": "string", "description": "ID de la campaña activa."},
    "personaje_id": {"type": "string", "description": "ID del personaje que se traslada."},
    "destino": {"type": "string", "description": "Destino de la transición (ID de escena o descripción natural)."},
    "origen": {"type": "string", "description": "Escena de origen (opcional)."},
    "ruta": {"type": "string", "description": "Ruta tomada (opcional, ej. 'puerta_pesada')."},
    "descripcion": {"type": "string", "description": "Descripción narrativa de la transición (opcional)."},
    "enfoque": {"type": "string", "enum": ["cauto", "normal", "rapido", "sigiloso"], "default": "normal"},
    "cambia_escena": {"type": "boolean", "default": true}
  },
  "required": ["campaña_id", "personaje_id", "destino"]
}
```

## Escenas definidas

| ID | Nombre | Descripción breve |
|---|---|---|
| `sotano` | Sótano | Sótano húmedo y oscuro con puerta pesada |
| `pasillo_humedo` | Pasillo húmedo | Pasillo de piedra húmeda con luz amarillenta al fondo |
| `tunel_estrecho` | Túnel estrecho | Túnel angosto que apenas permite gatear |
| `escalera_mohosa` | Escalera mohosa | Escalera de piedra cubierta de moho hacia arriba |
| `cruce_iluminado` | Cruce iluminado | Cruce amplio con tres pasillos convergentes |

## Aliases de destino

| Frase | Destino canónico |
|---|---|
| puerta, umbral, luz, "avanzo hacia la luz" | `pasillo_humedo` |
| cruce, bifurcación | `cruce_iluminado` |
| túnel, tunel, "gateo por el túnel" | `tunel_estrecho` |
| escalera, "subo la escalera" | `escalera_mohosa` |
| sótano, sotano, "vuelvo al sótano" | `sotano` |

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
    "riesgos": ["..."]
  },
  "resumen": "Tyr cruza por puerta pesada y llega a Pasillo húmedo.",
  "ganchos": ["...", "...", "..."]
}
```

## Validaciones

- **HP = 0:** El personaje no puede transicionar si está inconsciente.
- **Destino desconocido:** Devuelve escena genérica pero `ok=True`.
- **Falta de argumentos:** `ok=False` con mensaje de error.

## Registro narrativo

Cada transición se registra en la bitácora narrativa con:
- **Tipo:** `transicion_escena`
- **Contenido:** Resumen, origen, destino, descripción, opciones y riesgos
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

No se expone para:
- "fuerzo la puerta" → `exploracion_tirada_habilidad`
- "me acerco en silencio" → `exploracion_tirada_habilidad`
- "busco una salida" → `exploracion_resolver_accion`
