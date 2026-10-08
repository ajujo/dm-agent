# W7-ACTIVE-CONTRACT — R3 Wave 7: `personaje.seleccionar` vía COMMIT/coordinador

- **Wave:** W7 del plan R3 (Task 10). **Ticket:** R3-05 / R3-A4.
- **Base/worktree:** `8b22eda84c0630ec593ce3e0a0cc2015b2541a84` · `~/Lab/Workspace/dm-agent-r3-w7` · rama `r3-w7`.
- **Autoridad:** plan R3 §Wave 7 (Task 10); `ACTIVE-CHARACTER-CONTRACT-R3.md`; kernel R1-05 NK9.5/NK9.6/R1-05-140; R2-W6 M v3.
- **Modo:** implementación W7. **Sin commit, sin staging.**

## 1. Autoridad durable

`M.personaje_activo_id` es la **única** autoridad durable. No se introdujo
`personaje_activo.json`, sidecar, `Ficha.active` ni caché. `personaje_seleccionado` es una
**fuente de derivación** desde `U`, no un estado nuevo.

## 2. Representación de la intención (decisión W7)

El cierre del plan dejó abierta la clase concreta (contenedora pura vs evento). Se eligió la
**contenedora pura + `ToolInvocationPlan`** (la opción que el prompt pide preferir):

- `planificar_personaje_seleccionar` devuelve un `PlanInvocacion` **sin efectos de dominio**
  (`entrada=None`). No hay escritura, ni evento nuevo, ni fichero.
- La intención se sella en `U.tool_plans` (`tool="personaje.seleccionar"` +
  `args_canonicos["personaje_id"]`), durable y append-only.
- `coordinador.personaje_seleccionado_aplicado(u)` deriva el id del plan de mayor
  `effect_seq_base`; `None` sin selección. `personaje_id` ausente/vacío ⇒
  `ErrorTargetIncoherente`.
- El COMMIT (`preparar_commit`/`commit_unidad`) deriva la selección de `U`, lee `fichas/`
  reales, y la pasa a `derivar_ejes_vivos`. `M` se escribe **solo** por `turno.confirmar`
  (R0-03), con la selección dentro del mismo `TARGET`.

No hay evento nuevo ni taxonomía inventada. No hay segunda autoridad.

## 3. Precedencia (`derivar_ejes_vivos`)

1. `personaje_seleccionado` (máxima; fail-closed si no está en `fichas` cuando se aportan)
2. combate activo
3. predecesor probado (`U.prueba_manifest.representacion.personaje_activo_id`)
4. única ficha (compatibilidad)
5. `None`

## 4. Tool / planner

- `personaje.seleccionar`: PUBLIC, `modifica=["estado_partida.json"]`, schema
  `{campaña_id, personaje_id}`. `ejecutar` valida y **no escribe `M`**.
- `_calcular_personaje_seleccionar`: campaña existe + `personaje_id` existe en `fichas/` de
  **esa** campaña. Cross-campaign / inexistente ⇒ fallo determinista.
- `planificar_personaje_seleccionar` (registrado en `planificadores.py`): puro, sin efectos.

## 5. Seams reales vs plan

El plan lista `nucleo/bucle.py`; el llamador productivo del COMMIT es
`nucleo/turno_durable.py` → `coordinador.commit_unidad`. Como el contrato §4 dice que **el
coordinador deriva** `personaje_seleccionado` de `U`, no hizo falta tocar `bucle.py` ni
`turno_durable.py`: `_crear_registro` ya registra `crear_tools_personaje` (que ahora incluye
`personaje.seleccionar`). Se documenta como ajuste de costura, no como desviación de
autoridad.

## 6. Fronteras

Sin `Ficha` mutada, sin H2 tocado, sin competencias/hechizos, sin Markdown (W8), sin nueva
familia mutante (`FAMILIAS_MUTANTES` conserva `+crear_tools_personaje`), tablas de escritores
intactas, W5 `obtener_activo` sigue leyendo solo `M` confirmado.
