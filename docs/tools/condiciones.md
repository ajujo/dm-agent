# Tools `condiciones.*` (F3-04)

> Módulo: `dm_agent.herramientas.condiciones` · Fase: F3.7 (issue #F3-04)

## Propósito

Gestionar las **condiciones** de un personaje sobre `Ficha.condiciones`
(lista de strings), la única fuente de verdad. Toda mutación efectiva reconstruye
y valida una `Ficha` antes de guardarla vía `GestorEstado` y registra un `Evento`
auditable. Coherente con [D17](../decisiones/0017-dnd55-narrativo-solitario.md):
condiciones narrativas simples, sin motor de reglas reglamentario.

## Tools

| Interno | API (LLM) | Persiste | Evento |
|---|---|---|---|
| `condiciones.aplicar_condicion` | `condiciones_aplicar_condicion` | sí (solo mutación efectiva) | `condicion_aplicada` |
| `condiciones.retirar_condicion` | `condiciones_retirar_condicion` | sí (solo mutación efectiva) | `condicion_retirada` |
| `condiciones.listar_condiciones` | `condiciones_listar_condiciones` | no | — |

No hay aliases cortos. Los nombres API son la transliteración ASCII del nombre
interno (puntos → guiones bajos), generada por el registro de herramientas.

## Inputs / outputs

### `condiciones_aplicar_condicion`
```json
{"campaña_id":"campana_demo","personaje_id":"pj_tyr",
 "condicion":"fatigado","motivo":"marcha forzada"}
```
- `campaña_id`, `personaje_id`: obligatorios.
- `condicion`: obligatoria, string.
- `motivo`: opcional; si se da, debe ser string.

### `condiciones_retirar_condicion`
```json
{"campaña_id":"campana_demo","personaje_id":"pj_tyr",
 "condicion":"fatigado","motivo":"descanso corto"}
```
Mismo contrato que aplicar.

### `condiciones_listar_condiciones`
```json
{"campaña_id":"campana_demo","personaje_id":"pj_tyr"}
```
Lectura pura: sin `condicion`, sin `motivo`.

**Salida (éxito, las tres):**
```json
{"ok": true, "personaje_id": "pj_tyr", "condiciones": ["fatigado", "asustado"]}
```
Aplicar y retirar añaden además:
```json
{"condicion": "fatigado", "cambio": true}
```
`cambio` es `true` solo si hubo mutación efectiva.

## Validación de entrada (errores controlados)

- **IDs** (`campaña_id`, `personaje_id`): deben ser `str` con `strip()` no vacío,
  y **seguros**: se rechazan rutas absolutas, `.`, `..` y cualquier valor que
  contenga separadores de ruta (`/` o `\`). El ID se usa tal cual, sin
  normalizar. Rechazo antes de cargar o persistir (anti path traversal).
- **Condición**: debe ser `str` (`None`, booleanos y números son inválidos); se
  normaliza con `strip().lower()`; es inválida si queda vacía tras `strip()`.
  Admite **nombres caseros**: no hay catálogo cerrado ni validación SRD.
- **Motivo** (aplicar/retirar): solo `None` o `str`; cualquier otro tipo produce
  error controlado antes de cargar o persistir.

Cualquier entrada inválida devuelve `ResultadoHerramienta(ok=False,
errores=[...])` **sin tocar ficha ni eventos** y sin traceback al LLM. Campaña
inexistente, ficha ausente o ficha inválida también se traducen a errores
controlados.

## Semántica e idempotencia

La condición solicitada se compara con cada valor almacenado mediante la
proyección `valor.strip().lower()`:

- **Aplicar**: si ya existe cualquier equivalente (incluida una heredada en
  mayúsculas o con espacios), devuelve éxito con `cambio: false`, sin guardar,
  sin evento y sin reescribir la lista heredada. Si no existe, añade el valor
  canónico al final, valida y guarda la nueva `Ficha`, y emite exactamente un
  evento `condicion_aplicada`.
- **Retirar**: si no existe ningún equivalente, devuelve éxito con
  `cambio: false`, sin guardar ni evento. Si existe, elimina **todas** las
  entradas semánticamente equivalentes (duplicados heredados incluidos),
  preserva el orden relativo del resto, valida y guarda, y emite exactamente un
  evento `condicion_retirada`.
- **Listar**: devuelve los valores almacenados tal cual y en el mismo orden. No
  normaliza ni migra retroactivamente la lista; no guarda ni emite eventos.

No hay migración retroactiva de datos heredados: solo se comparan
semánticamente, sin reescribir entradas que no participan en la operación.

## Eventos registrados

`condicion_aplicada` y `condicion_retirada` en
`storage/campañas/<campaña_id>/eventos.jsonl`. Evento canónico (`crear_evento`)
con:

- `actor="dm"`;
- `objetivo` = `personaje_id`;
- `tool` = nombre interno de la tool (`condiciones.aplicar_condicion` /
  `condiciones.retirar_condicion`);
- `motivo` = argumento opcional (incluido aunque sea `None`).

`datos` del evento:

```json
{"personaje_id": "pj_tyr", "condicion": "fatigado",
 "condiciones_antes": ["asustado"],
 "condiciones_despues": ["asustado", "fatigado"],
 "motivo": "marcha forzada"}
```

`condiciones_antes`/`condiciones_despues` son copias exactas de la lista previa
y posterior. Solo una mutación con `cambio: true` genera evento; los no-op
idempotentes y el listado no generan ninguno.

**Vía de registro.** Las tools registran directamente en
`RegistroEventosEstado` (sin pasar por el bus), igual que las tools hermanas
vigentes; es una excepción explícita documentada, no un bypass accidental. El
orden es **guardar primero y registrar después**: la escritura no es atómica
estado/evento. La unificación obligatoria vía bus y la atomicidad conjunta
quedan diferidas a A3 / F3-05 (ver `docs/BACKLOG.md`, #F3-05).

## Integración en el agente

- Registradas en el bucle (`nucleo/bucle.py`) junto a las demás tools.
- El detector de pseudo-llamadas textuales reconoce el prefijo `condiciones_`
  (p. ej. `condiciones_aplicar_condicion(...)`) y activa el reintento con tool
  real en vez de ejecutar la simulación.
- **Selección contextual conservadora**: el selector expone `TOOLS_CONDICIONES`
  solo ante intención mecánica explícita sobre condiciones de un personaje
  (aplicar/imponer, retirar/eliminar/terminar, listar/consultar). Ante «condiciones
  de acceso», «condiciones del lugar», «condiciones del acuerdo» o «en qué
  condiciones está la puerta» excluye siempre estas tools; conserva cualquier
  otro toolset seleccionado por intención independiente y devuelve `frozenset()`
  (no `None`) si no queda otra intención reconocida. El veto incluye también el
  falso positivo meteorológico («condiciones meteorológicas»), que coincidía con
  el patrón positivo lista/consultar + condiciones.
- **Contrato de exposición conservadora (G1)**: el fallback genérico de
  `AgenteDM` (cuando el selector no reconoce intención clara y devuelve `None`)
  excluye siempre `TOOLS_CONDICIONES`; `condiciones_*` solo se expone cuando el
  router las selecciona explícitamente. El resto de tools registradas sí se
  exponen en ese fallback.
- El prompt mínimo exige que aplicar o retirar condiciones llame realmente a
  las tools: sin tool ejecutada, la condición no cambió.

## Límites (F3-04)

- **Sin catálogo SRD**: no hay validación contra una lista cerrada de
  condiciones; los nombres caseros son válidos.
- **Sin efectos reglamentarios**: sin duración, fuente, metadatos ni
  interacciones mecánicas entre condiciones.
- **Sin cambio de esquema ni migraciones** de `Ficha.condiciones`.
- **Sin aliases** de nombres API.
- **Sin uso del bus de eventos**; registro directo en `RegistroEventosEstado`
  (deuda unificada en A3 / F3-05).
- **Guardado y evento no atómicos**: si el registro fallara tras guardar, la
  ficha quedaría modificada sin evento (deuda; ver #F3-05).
- `ficha.actualizar` permanece intacta; estas tools son la vía semántica para
  condiciones.
