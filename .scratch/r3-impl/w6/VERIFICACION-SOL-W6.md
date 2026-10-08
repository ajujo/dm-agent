# VERIFICACION-SOL-W6 — Revisión adversarial HIGH-RISK de la Wave 6 (R3)

- **Rol:** reviewer adversarial de implementación · **Modelo:** GPT-5.6 Sol (thinking high) · **Contexto:** fresco, sin fallback.
- **Modo:** REVIEW ONLY. 0 ediciones de producto/tests/plan, 0 correcciones, 0 staging, 0 commit. Único artefacto: este fichero.
- **Base:** `32aac59e6927741456eae4e861895a4f9d207d66` · `~/Lab/Workspace/dm-agent-r3-w6` · rama `r3-w6`.

---

## 0 — Preflight

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `32aac59e6927741456eae4e861895a4f9d207d66` (== base) ✅ |
| branch | `r3-w6` ✅ |
| staged | 0 ✅ |
| commit | ninguno ✅ |
| `PYTHONPATH=src`; `dm_agent.__file__` | `/home/ajujo/Lab/Workspace/dm-agent-r3-w6/src/dm_agent/__init__.py` ✅ |
| diff real (tracked) | `herramientas/personaje.py`, `herramientas/planificadores.py`, `nucleo/bucle.py`, `tests/test_auditoria_rutas_mutacion.py`, `tests/test_tools_personaje.py` |

## 1 — Método

Lectura íntegra del plan R3 (Task 9) y la autoridad R0-03/auditoría/mutación, de los reviews
integrados W0–W5 y del producto/tests/evidencia W6. Sondas read-only fuera de los tests
(`/tmp`): ruta de persistencia, colisión por bytes, retry R0-03, auto-selección, binding,
payload malformado y **alcance real de la tool a nivel `AgenteDM`**. Suites y gates declarados.

## 2 — Hallazgo

### F1 · MODERATE · `personaje.crear` no es alcanzable en el flujo productivo de creación (R3-W6-A5)

**Autoridad.** Plan R3, Task 9 (`…asistido.md:404-421`), lista de ficheros:
«Modify `src/dm_agent/nucleo/seleccion_tools.py` (`TOOLS_PERSONAJE`)». El goal de R3 es la
sesión 0: un flujo de creación que **produce y persiste** una `Ficha`; sin ruta contextual, el
LLM no recibe la tool.

**Fichero/línea.** `src/dm_agent/nucleo/seleccion_tools.py`: no existe `TOOLS_PERSONAJE`; la
palabra `"personaje"` está en `_PALABRAS_FICHA` (`:203`), de modo que una intención de creación
cae en `TOOLS_FICHA`. `personaje.crear`/`personaje.proponer`/`personaje.validar` no pertenecen a
ninguna categoría del selector. `src/dm_agent/nucleo/agente.py:327-345` (`_tools_para_turno`)
filtra las tools expuestas al subconjunto devuelto por el selector.

**Reproducción** (read-only, `PYTHONPATH=src`; `AgenteDM` real vía `SesionInteractiva.nueva_sesion()`):

```
registradas: 66 | personaje_crear registrada: True
'crea mi personaje'                    -> 6 tools | personaje_crear expuesta: False | personas: []
'quiero crear mi personaje nuevo'      -> 6 tools | personaje_crear expuesta: False | personas: []
'confirma y crea este personaje'       -> 6 tools | personaje_crear expuesta: False | personas: []
'genera un personaje para la partida'  -> 6 tools | personaje_crear expuesta: False | personas: []
```

A nivel selector: `seleccionar_tools_para_turno("crea mi personaje")` devuelve 6 tools de
`TOOLS_FICHA`, sin ninguna `personaje_*`. El fallback «todas las tools» solo se activa con
intención **no reconocida** y no es el flujo de creación.

**Esperado.** En W6, una intención ordinaria de crear personaje debe exponer `personaje.crear`
(y `proponer`/`validar`/`catalogo`/`obtener_activo`) al modelo, según la Task 9 congelada.
**Actual.** La tool está registrada y persiste correctamente, pero es inalcanzable para el LLM
en el flujo de creación.

**Impacto.** El flujo productivo de sesión 0 (G4/G5, `personaje.proponer→crear`) no puede
ejecutarse por el agente: el DM nunca recibe el esquema. Sin mutación durable indebida, pero la
funcionalidad pública de W6 queda inoperante en su vía principal.

**Corrección mínima.** Añadir `TOOLS_PERSONAJE` (`personaje_catalogo`, `personaje_proponer`,
`personaje_validar`, `personaje_crear`, `personaje_obtener_activo`) y una intención de creación
en `seleccionar_tools_para_turno`, con tests de selector y de `AgenteDM`; exactamente lo que
lista el plan Task 9. No se propone aquí.

### LOW (no bloqueantes)

- **L1 · payload del evento `personaje_creado`.** `datos` incluye ids/nombre/nivel; el plan no
  fija la forma exacta. Aditivo y auditable. Sin impacto.
- **L2 · `fuente` (W5 L1)** y **L2 de W5 (`validar` candidate-ID)**: siguen TRACKED.
- **L3 · desviación documentada del selector** en `W6-CONTRACT.md`: es la que produce F1; se
  registra como MODERATE por alcance productivo, no como LOW.

## 3 — Preguntas primarias

### R3-W6-A1 · Ruta efectiva pública — **SOUND**

`personaje.crear` (`personaje.py`) → `_calcular_personaje_crear` (puro) → `_ToolPersonajeCrear.ejecutar`
→ `MutadorFicha.ficha` → `GestorTransiciones.guardar_ficha` → `GestorEstado`. Búsqueda en
`personaje.py` de escritores directos (`guardar_ficha(`, `escribir_ficha_por_texto`, `open(`,
`write_text`, `escribir_estado…`) ⇒ **NONE**. Una sola ruta autorizada.

### R3-W6-A2 · Planner sellado — **SOUND**

`planificar_personaje_crear` calcula el mismo resultado y sella `transicion_ficha`
(`operacion="ficha"`). No escribe. Registrado en `planificadores.py`. El APPLY es de la
ejecución autorizada del plan.

### R3-W6-A3 · Colisión — **SOUND**

Dura, contra `fichas/` de la campaña; `personaje_id_ocupado`. Sonda física: segundo intento
`ok=False`, bytes de la ficha idénticos, hash de árbol idéntico, `fichas == ["thalindra"]`,
`personaje_creado == 1`. Sin sobrescritura, sin sufijo (grep `uuid|random|mtime|counter|suffix`
⇒ NONE).

### R3-W6-A4 · Retry mismo efecto — **SOUND**

Interrupción del append tras escribir el estado: `fichas==["thalindra"]`, `eventos==[]`,
pendiente vivo. `reparar` ⇒ `estado="recuperada"`, `fichas==["thalindra"]`, `personaje_creado==1`,
pendiente ausente. Identidad por evento/pendiente R0-03 (dedupe por `id`), no por nombre/mtime.
Una petición **nueva** tras completar da colisión. Mutante de doble persistencia con evento
nuevo ⇒ **1 failed** (`test_crear_emite_evento_personaje_creado`), luego el exactly-once está
pinneado.

### R3-W6-A5 · Alcance productivo — **MODERATE (F1)**

Ver F1.

## 4 — Resto de verificaciones

| # | Punto | Resultado |
|---|---|---|
| 3 | Schema `{campaña_id, elecciones}`; sin campos inventados; `additionalProperties:false` | ✅ |
| 4/5 | Factory exacta; `FAMILIAS_MUTANTES` +`crear_tools_personaje` (único delta) | ✅ |
| 6 | Tablas de permisos sin diff | ✅ |
| 7 | `registro_eventos` obligatorio; sin camino que persista sin log | ✅ |
| 8 | Planner puro: no escribe | ✅ |
| 9 | Ruta de persistencia única | ✅ |
| 10 | Validador canónico: `construir_ficha` lo aplica; payload con `clase` extra/mismatch ⇒ rechazo, 0 fichas | ✅ (mismatch de display no representable: `EleccionesPersonaje` sin display + `extra=forbid`) |
| 11 | Display derivado del catálogo | ✅ |
| 12 | Paquete W4 exacto, inventory↔CA, armadura pesada, procedencia | ✅ (preservado por `construir_ficha`) |
| 13 | Colisión física (bytes/contadores) | ✅ |
| 14 | Sin sufijo/counter/timestamp/random | ✅ |
| 15/16 | Distingue interrumpido (R0-03) de completado (colisión) | ✅ |
| 17 | `personaje_creado` exactamente una vez | ✅ |
| 18 | Ventana de fallo (estado escrito, evento ausente) → recuperación sin huérfano | ✅ |
| 19/20 | Binding por despacho; cross-campaign ⇒ `RECHAZO_IDENTIDAD`, 0 escrituras | ✅ |
| 21 | Persistencia bajo la campaña validada (`args["campaña_id"]`), no ambiente | ✅ |
| 22 | `M` intacto (no se crea) | ✅ |
| 23 | `obtener_activo` sigue `None` tras crear | ✅ (cierre W5) |
| 24 | W7 ausente (`personaje.seleccionar`/`personaje_seleccionado`/precedencia/`M` write) | ✅ |
| 25/26 | Alcance `AgenteDM` | ❌ F1 |
| 30 | `Ficha` v1, sin bump | ✅ |
| 31/32 | Sin competencias/hechizos | ✅ |
| 33 | H2 4+4+4 | ✅ |
| 34 | Legacy Tyr no migrado | ✅ |
| 35 | Quitar la familia ⇒ auditoría RED | ✅ (`m_omit_familia` 1F) |
| 36 | Bypass del validador canónico ⇒ RED | ✅ (`m_skip_canonical` 2F) |
| 37 | overwrite/suffix/silent-idempotent ⇒ RED | ✅ (2F cada uno) |
| 38 | Doble persistencia forzada ⇒ RED | ✅ (sonda independiente, 1F) |
| 39 | Partial-write ⇒ recuperación converge | ✅ |

## 5 — Corridas y calidad

| Suite | Resultado |
|---|---|
| W6 subset | **14 passed** |
| W5+W6 focal (`test_tools_personaje.py`) | **48 passed** (W5 34 + W6 14) |
| W4 focal | **50 passed** |
| R3 W0–W4 | **168 passed** |
| Auditoría de rutas de mutación | **70 passed** |
| Tool coverage W9 | **3 passed** |
| R2 guion | **88 passed** |
| Full (`PYTHONPATH=src pytest -q`) | **3994 passed** |

| Gate | Resultado |
|---|---|
| `ruff check src tests scripts` | ✅ |
| `ruff format --check src tests scripts` | ✅ 351 |
| `mypy src/dm_agent` | ✅ 110 |
| `check_perfil` / `check_linea_base` | ✅ / ✅ |

Sensibilidad re-ejecutada (copias aisladas): control 48; `m_skip_canonical` 2F,
`m_overwrite` 2F, `m_auto_suffix` 2F, `m_silent_idempotent` 2F, `m_auto_select` 6F,
`m_omit_familia` 1F, `m_duplicate_persistence` 1F; sin residuo.

## 6 — Tabla de cierre

| Punto | Veredicto |
|---|---|
| IMPORT SOURCE | `…/dm-agent-r3-w6/src/dm_agent/__init__.py` |
| BASE | PASS |
| PUBLIC TOOL | `personaje.crear` |
| PUBLIC SCHEMA | SOUND |
| FACTORY | SOUND |
| FAMILIAS_MUTANTES | +`crear_tools_personaje` ONLY |
| WRITER EXCEPTIONS | UNCHANGED |
| PLANNER | PURE |
| PERSISTENCE ROUTE | AUTHORIZED |
| CANONICAL VALIDATOR | LOAD-BEARING |
| FICHA | v1 |
| CAMPAIGN BINDING | SOUND |
| COLLISION | `personaje_id_ocupado` |
| OVERWRITE | NO |
| AUTO-SUFFIX | NO |
| SAME INTERRUPTED EFFECT | EXACTLY ONCE |
| COMPLETED NEW SAME-ID | COLLISION |
| EVENT EXACTLY ONCE | YES |
| PARTIAL WRITE | 0 |
| AUTO-SELECTION | NO |
| M ACTIVE | UNCHANGED |
| W5 obtener_activo | NO REGRESSION |
| W7 | ABSENT |
| TOOL REACHABILITY | **GAP** |
| SELECTOR DEVIATION | **MODERATE** — falta `TOOLS_PERSONAJE` (plan Task 9) |
| H2 | 4+4+4 |
| COMPETENCIAS | ABSENT |
| SPELLS | ABSENT |
| R2 COUPLING | 0 |
| W6 SUBSET | 14 |
| W5+W6 FOCAL | 48 |
| FULL | 3994 |
| QUALITY | GREEN |
| STAGED | 0 |

## 7 — Veredicto

**R3-W6 SOL REVIEW — REJECT.**

- **0 Critical · 1 Moderate (F1 · R3-W6-A5).** 2 LOW.
- **Finding F1 (MODERATE) — `personaje.crear` inalcanzable en el flujo productivo.**
  - **Autoridad:** plan R3 Task 9 (modificar `seleccion_tools.py` con `TOOLS_PERSONAJE`).
  - **Setup:** `SesionInteractiva` real con `personaje_crear` registrada (66 tools).
  - **Actual:** `AgenteDM._tools_para_turno("crea mi personaje")` ⇒ 6 tools de ficha, sin
    `personaje_crear` (probado con 4 frases de creación).
  - **Esperado:** la intención de creación expone `personaje.crear` (y familia).
  - **Impacto:** el flujo productivo de sesión 0 no puede invocar la creación desde el LLM.
  - **Corrección mínima:** añadir `TOOLS_PERSONAJE` y su intención en `seleccionar_tools_para_turno`.

El resto de W6 es sólido: ruta de mutación única y autorizada, planner puro, validador canónico
cargado, colisión durable fail-closed sin sobrescritura ni sufijo, retry R0-03 exactly-once,
binding de campaña fail-closed, sin auto-selección, W5/W7/H2/R2 intactos y familia mutante
auditada. 0 Critical.

NO corrections made. Y PARA.
