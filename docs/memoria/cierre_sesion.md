# Cierre y preparación de sesión (F4.4)

> Módulos: `dm_agent.memoria.cierre_sesion` (`CierreSesionNarrativa`) ·
> `dm_agent.herramientas.sesion` (tools) · `prompts/cierre_sesion.md` ·
> comando REPL `/cerrar` · `SesionInteractiva.cerrar_sesion()`.

## Qué es

Cerrar una sesión = pedir al LLM, a partir de la **transcripción de la sesión**
y el **estado mecánico actual**, dos cosas y guardarlas en la memoria narrativa
de la campaña:

1. un **resumen de cierre** (`EntradaNarrativa` `tipo="resumen"`): estado actual,
   decisiones, PNJ/lugares/pistas, consecuencias abiertas, cabos sueltos;
2. una **preparación de la próxima sesión** (`tipo="siguiente_sesion"`): el punto
   exacto de arranque y los hilos abiertos.

Ambas entradas comparten `campaña_id` y `sesion_id` (enlace claro campaña↔sesión).

## Contexto mecánico inyectado

Antes de enviar el material al LLM, `SesionInteractiva._recopilar_contexto_cierre()`
recopila el estado mecánico actual:

- **Ficha del personaje**: nombre, HP actual/máximo, CA, condiciones activas.
  Se resuelve por prioridad: combate activo → estado de partida → primera ficha
  disponible en la campaña.
- **Combate activo**: si existe, incluye ID, estado, ronda, enemigos (HP y estado)
  y reacciones pendientes.

Este contexto se anexa al texto de la sesión con el encabezado
`## Estado mecánico actual`, permitiendo al LLM generar resúmenes más precisos
(p. ej. "Tyr queda con 3 de 12 HP y la condición agotado").

## Diferencia con `resumen.*` (F4.2)

- `resumen.*` produce **un** resumen (de un texto o de entradas) — una sola
  entrada `resumen`.
- `sesion.*` (cierre) produce **dos** entradas a la vez (resumen **+**
  preparación), a partir de la **transcripción de una sesión JSONL** enriquecida
  con contexto mecánico, y está pensado para el final de la partida.

## Relación con la memoria inyectada (F4.3)

Las entradas que genera el cierre (sobre todo el `resumen` y la
`siguiente_sesion`) son entradas narrativas normales: en la próxima sesión, el
`ConstructorContextoMemoria` (F4.3) las recoge y las inyecta como contexto, de
modo que el DM "retoma" por el punto de arranque. Así se cierra el bucle de
continuidad.

## Campaña y sesión (decisión F4.4)

Solución mínima (sin selector de campañas ni rediseño del REPL):

- `campaña_id` = `config/proyecto.json → campaña_activa`, o `campana_demo` por defecto.
- `sesion_id` = el `id` de la sesión JSONL activa del REPL.

`Sesion.texto_para_resumen()` traduce el historial JSONL a texto legible
(`Usuario:` / `DM:` / `Tool ...` / `Resultado ...`, truncando lo muy largo); no
se vuelca el JSON bruto.

## Prompt (`prompts/cierre_sesion.md`)

Prompt fijo y versionado. Pide salida en español con dos encabezados literales:
`# Resumen de cierre` (incluyendo `## Cabos sueltos`) y
`# Preparación de próxima sesión`. Prohíbe inventar, spoilers, resolver
decisiones pendientes, tocar reglas/ficha e iniciar escena nueva.

### Parseo y degradación

Se parten las dos secciones por sus encabezados. **Degradación documentada**: si
el modelo no devuelve los encabezados esperados, todo el texto se guarda como
resumen y la preparación queda como `"Pendiente de preparar a partir del resumen
anterior."`.

## Comando `/cerrar`

En el REPL, `/cerrar` cierra la **sesión activa** con la **campaña activa**,
muestra un resultado estructurado y **no** sale del REPL.

### Formato de salida

```
[cierre de sesión]

Campaña: campana_demo
Sesión: sesion-20260623-...

Resumen:
{texto generado por LLM con cabos sueltos}

## Estado mecánico actual
- Personaje: Tyr (pj:tyr) — HP 6/12, CA 16, Condiciones: ninguna
- Combate activo: no

Preparación próxima sesión:
{punto de arranque generado por LLM}
```

### Fallback cuando el LLM falla

Si el endpoint falla o devuelve vacío:

1. Se registra un **cierre mínimo** en la bitácora (`tipo="resumen"`,
   `origen="sistema"`) con el motivo del fallo.
2. Se muestra el **estado estructurado** (campaña, sesión, contexto mecánico)
   con un mensaje claro: "No se pudo generar resumen LLM, pero se conserva el
   estado estructurado".
3. **No se lanza excepción**: el cierre es robusto y siempre produce salida útil.

```
[cierre de sesión — fallback]

No se pudo generar resumen LLM, pero se conserva el estado estructurado.
Motivo: [error del modelo/endpoint] endpoint no disponible

Campaña: campana_demo
Sesión: sesion-20260623-...

## Estado mecánico actual
- Personaje: Tyr (pj:tyr) — HP 6/12, CA 16, Condiciones: ninguna
- Combate activo: sí (combate-001, activo)
  Ronda: 2
  Enemigo: Rata gigante 1 — activo, 4/11 HP
```

No hay cierre automático al usar `/salir`.

## Tools

- `sesion.cerrar` (`sesion_cerrar`): cierra una sesión por `sesion_id` (lee su
  JSONL). Error controlado si la sesión no existe.
- `sesion.cerrar_texto` (`sesion_cerrar_texto`): cierra a partir de un `texto`
  dado (útil para cierres manuales y tests).

Ver [`../tools/sesion.md`](../tools/sesion.md). Registradas en el agente, pero no
se fuerza su uso automático.

## Tests

- `tests/test_cierre_sesion.py`: servicio `CierreSesionNarrativa` (parseo,
  degradación, persistencia, errores).
- `tests/test_tools_sesion.py`: tools `sesion.*` y comando `/cerrar` en REPL.
- `tests/test_cierre_sesion_integration.py`: integración completa de
  `SesionInteractiva.cerrar_sesion()` con contexto mecánico, combate activo,
  fallback LLM, fichas, condiciones.

## Límites (F4.4)

- **No hay cierre automático al salir** (`/salir` no cierra).
- **No hay selector completo de campaña** (solo `campaña_activa`).
- Sin RAG, memoria vectorial, economía, streaming ni IA enemiga.
- Coherente con D17: continuidad, tono y punto de arranque, no gestión táctica.
