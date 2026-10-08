# W6-CONTRACT — R3 Wave 6: `personaje.crear` (persistencia, colisión, binding)

- **Wave:** W6 del plan R3 (Task 9). **Ticket:** R3-02/R3-03.
- **Base/worktree:** `32aac59e6927741456eae4e861895a4f9d207d66` · `~/Lab/Workspace/dm-agent-r3-w6` · rama `r3-w6`.
- **Autoridad:** plan R3 §Wave 6 (Task 9); `PLAN-VERIFICATION-R3.md` Frontera B; `PLAN-CORRECTION-R3.md` F-4; `VERIFICACION-SOL-PLAN-R3-CLOSURE.md` F-7/F-9; R0-03; W4 creación (Sol closure); W5 SOL closure.
- **Modo:** implementación W6. **Sin commit, sin staging.**

## 1. Alcance

Tool `personaje.crear` con persistencia durable por la cadena de mutación aprobada
(`MutadorFicha` → `GestorTransiciones.guardar_ficha`), colisión durable de `personaje_id`
y binding de campaña por despacho. **No** implementa `personaje.seleccionar` (W7), no
escribe `M.personaje_activo_id`, no añade competencias/hechizos ni motor de equipo.

## 2. Ficheros

- `src/dm_agent/herramientas/personaje.py` (M) — `_ToolPersonajeCrear`,
  `_calcular_personaje_crear`, `planificar_personaje_crear`,
  `crear_planificador_personaje_crear`, `crear_tools_personaje`.
- `src/dm_agent/herramientas/planificadores.py` (M) — registra `personaje.crear`.
- `src/dm_agent/nucleo/bucle.py` (M) — `_crear_registro` registra `crear_tools_personaje`.
- `tests/test_auditoria_rutas_mutacion.py` (M) — `FAMILIAS_MUTANTES += crear_tools_personaje`.
- `tests/test_tools_personaje.py` (M) — 14 tests nuevos de W6.
- `src/dm_agent/nucleo/seleccion_tools.py` (M) — `TOOLS_PERSONAJE` + intención de creación
  (corrección F1; ver `CORRECCION-W6-F1.md`).
- `tests/test_tool_selection.py` (M) — 6 tests de routing (selector + `AgenteDM`).
- `compendio/`, escritores y tablas de permisos: sin cambios.

**Corrección F1 (aplicada):** `seleccion_tools.py` sí se modificó para exponer
`TOOLS_PERSONAJE` ante intención explícita de creación; antes `personaje.crear` quedaba
registrada pero inalcanzable para el LLM. Ver `CORRECCION-W6-F1.md`.

## 3. Tool `personaje.crear`

- Schema: `{campaña_id: str, elecciones: object}` (ambos requeridos, `additionalProperties:
  false`). `elecciones` es el mismo `EleccionesPersonaje` de W4/W5.
- `modifica = ["ficha"]`; capacidad PUBLIC; `requiere = []`.
- Resultado OK: `{"personaje_id": <id>, "ficha": <Ficha v1 JSON>}`. Sin rutas de filesystem.
- Reutiliza W4/W5 sin bifurcar: `construir_ficha`, `validar_elecciones` (vía `construir_ficha`),
  `resolver_personaje_id`, `validar_identidad_canonica` (dentro de `construir_ficha`) y el
  paquete de equipo determinista (contrato F1 de W4 intacto).

## 4. Persistencia y binding

- `_calcular_personaje_crear` es **puro**: valida campaña, elecciones y colisión, construye la
  `Ficha` y sella el evento `personaje_creado`; **no escribe**.
- `ejecutar` persiste por `MutadorFicha.ficha(campaña_id, ficha, [evento], tool="personaje.crear")`.
  El escritor es `GestorTransiciones.guardar_ficha` → `GestorEstado` (nunca JSON directo).
- El `campaña_id` es de primer nivel para que `validar_binding_de_despacho` valide el claim
  contra la autoridad; debe coincidir con `elecciones.campaña_id`. Un claim no autorizado se
  rechaza (`RECHAZO_IDENTIDAD`) antes de todo efecto.
- Planner `planificar_personaje_crear` (registrado en `planificadores.py`): calcula el mismo
  resultado y sella `transicion_ficha` (`operacion="ficha"`), sin escribir.

## 5. Colisión y retry

- **Colisión durable:** si `ficha.id ∈ gestor.listar_fichas(campaña_id)` ⇒ `ok=False` con
  `personaje_id_ocupado`. Sin sobrescritura, sin merge, sin sufijo, sin timestamp.
- **Interrupción de la publicación:** la resuelve R0-03 (`transicion_pendiente.json` →
  `reparar`); el estado escrito y el evento se recuperan exactamente una vez. El cálculo
  puro no la clasifica como colisión nueva.
- **Petición nueva tras creación completada:** mismo id ⇒ `personaje_id_ocupado`.

## 6. Fábrica y auditoría

- `crear_tools_personaje(gestor, registro_eventos, transiciones=None)`: las cuatro read-only
  de W5 + `personaje.crear`. `registro_eventos` sin default (R8).
- `FAMILIAS_MUTANTES` crece exactamente con `crear_tools_personaje` (F-4.1).
- `_ESCRITORES_SIN_EVENTO`, `ESCRITORES_ESTADO_DE_CAMPAÑA`, `ALLOWLIST_ESCRITORES`: intactos.

## 7. Non-goals

`personaje.seleccionar` (W7), precedencia activa, escritura de `M`, Markdown (W8),
competencias (R4-01), hechizos (R4/H3), motor de equipo/reglas, H-COMPENDIO. H2 4+4+4.
