# ACTIVE-CHARACTER-CONTRACT-R3 — Selección de personaje activo (COMMIT/coordinador)

- **Base:** `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`
- **Resuelve:** F-3 / R3-A4.
- **Regla absoluta:** `M` (`estado_partida.json`) se escribe **solo** por `turno.confirmar`
  (INTERNAL) → `GestorTransiciones.guardar_estado_confirmado`. Prohibido cualquier writer
  directo de `M`.

## 1. Semántica

- `EstadoPartida.personaje_activo_id: CadenaNoVacia | None` (ya existe).
- **Cardinalidad:** N `fichas/<id>.json` por campaña; **≤1** activa. Sin party manager.
- `null` = sin personaje activo confirmado (campaña nueva / bootstrap). R3 no define en esta
  versión una operación para “desactivar”; solo para fijar.
- La selección se resuelve a `fichas/<personaje_id>.json` **de la misma campaña**.

## 2. Operación `personaje.seleccionar`

- Tool **PUBLIC effectful** (`modifica = ["estado_partida.json", ...]`), con planner puro.
- Args: `campaña_id`, `personaje_id`.
- **Intención planificada** (PLAN): el planner valida que `personaje_id` pertenece a
  `fichas/` de `campaña_id` (fail-closed) y sella la selección en el plan de invocación.
  No escribe.
- **APPLIED proof:** el efecto APPLIED de la operación en `U` + el `commit_event` de la
  unidad. La prueba física es `M == TARGET` con `personaje_activo_id` seleccionado.
- **Actualización de `M`:** el COMMIT construye `TARGET` con la selección y la persiste por
  `turno.confirmar`. **Sin** SQL/JSON directo.
- **Checkpoint:** la frontera confirmada de `E`/`N`/`S` es la del COMMIT R1-05 (sin cambios).

## 3. Precedencia de `personaje_activo_id`

`estado/commit.py::derivar_ejes_vivos` añade un parámetro `personaje_seleccionado` y resuelve:

1. `personaje_seleccionado` explícito de la operación APPLIED de la unidad (nuevo),
   **solo si** está en `fichas` de la campaña; si no, fail-closed.
2. combate activo (`combate_activo_personaje`).
3. copia probada del predecesor (`U.prueba_manifest.representacion.personaje_activo_id`).
4. única ficha (`len(fichas) == 1`) — **compatibilidad**.
5. `None`.

**Autoridad final:** en una campaña R3 con ≥2 fichas, la selección es **explícita**
(`personaje_activo_id` persistido). El fallback por unicidad queda como compatibilidad legacy,
nunca como autoridad de selección en multi-personaje.

## 4. Costuras exactas a tocar (W7)

| Módulo | Costura |
|---|---|
| `estado/commit.py` | `derivar_ejes_vivos(..., personaje_seleccionado=None)`; `recomponer_target(..., personaje_seleccionado=None)`; `resolver_target_para_preflight(..., personaje_seleccionado=None)` |
| `estado/coordinador.py` | `preparar_commit`/`recomponer_target`/`commit_unidad` transportan `personaje_seleccionado`; se deriva de la operación APPLIED de `U` |
| `estado/validador_u.py` | reconocer y validar la operación `personaje.seleccionar` (misma campaña, id en `fichas`) |
| `nucleo/bucle.py` | pasa la selección al COMMIT, como ya pasa `combate_activo_personaje`/`fichas` |
| `herramientas/personaje.py` | `personaje.seleccionar` (efecto) vs `personaje.obtener_activo` (lectura) |
| `herramientas/planificadores.py` | planner puro de `personaje.seleccionar` |

> **No** se crea un `EfectoPersistido` nuevo si la representación existente puede transportar
> la intención. La selección no es un artefacto de fichero: es un campo de `M` que el COMMIT
> deriva. La unidad de atomicidad, la huella y el recovery son los de R1-05.

## 5. Contrato observable (tests W7)

| Caso | Resultado esperado |
|---|---|
| Dos fichas A, B; seleccionar A | `M.personaje_activo_id == A` tras COMMIT |
| Seleccionar B | `M.personaje_activo_id == B` |
| Reinicio (releer `M`) | sigue `B` |
| Seleccionar ficha de campaña B apuntando a campaña A | falla antes de mutar |
| Campaña sin personaje | `personaje_activo_id is None`; `personaje.obtener_activo` informa |
| Interrupción durante COMMIT | recovery R1-05 completa o descarta; sin estado parcial |
| Reintento de COMMIT | idempotente (`turno_tx_id`/commit event) |
| Fallback única ficha | compatibilidad; no autoridad en multi-personaje |

## 6. Recovery y límites

- Reutiliza `transicion_pendiente.json` (R0-03) y `turno_pendiente.json` (R1-05). No hay
  protocolo nuevo.
- No hay ventana de “ficha medio creada”: la creación (W6) publica una `Ficha` completa o
  nada; la selección (W7) publica `M` o nada.
- R3 no implementa limpiar/desactivar la selección ni selección multijugador.
