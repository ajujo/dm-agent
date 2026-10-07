# W5-CONTRACT — R3 Wave 5: tools read-only `personaje.*` + planificadores

- **Wave:** W5 del plan R3 (Task 8). **Ticket:** R3-02.
- **Base/worktree:** `afdf333e83e2bc8a1c63ff53363c8eeba900c6b8` · `~/Lab/Workspace/dm-agent-r3-w5` · rama `r3-w5`.
- **Autoridad:** plan R3 §Wave 5 (Task 8); §W9/D-W9-03; F-5/F-5.1; `ACTIVE-CHARACTER-CONTRACT-R3.md`; `TEST-MAP-R3.md` (G2/G3); W4 Sol closure.
- **Modo:** implementación W5. **Sin commit, sin staging.**

## 1. Propósito

Añadir las **cuatro tools PUBLIC read-only** de personaje y su registro de planificadores
read-only, sin mutación de estado, sin eventos y sin escritura. `personaje.seleccionar`
(W7) y `personaje.crear` (W6) quedan fuera.

## 2. Ficheros

**Producto:**

- `src/dm_agent/herramientas/personaje.py` (creado) — las cuatro tools y
  `crear_herramientas_personaje_lectura(gestor)`.
- `src/dm_agent/herramientas/planificadores_lectura.py` (modificado) — `TOOLS_LECTURA` gana
  `personaje.catalogo`, `personaje.obtener_activo`, `personaje.proponer`, `personaje.validar`.
  El cuerpo de `crear_registro_planificadores_lectura` es genérico: no cambia.

**Tests:** `tests/test_tools_personaje.py` (creado; 33 tests).

`compendio/` intacto. Sin tocar `FAMILIAS_MUTANTES`, `_ESCRITORES_SIN_EVENTO`,
`ESCRITORES_ESTADO_DE_CAMPAÑA` ni `ALLOWLIST_ESCRITORES`. Sin `nucleo/bucle.py` (el wiring
productivo es W6).

## 3. Tools

| Tool | Schema | Resultado |
|---|---|---|
| `personaje.catalogo` | `{}` | `{"catalogo": <Catalogo H2 JSON>}`; `fuente` solo a nivel de catálogo |
| `personaje.proponer` | `{elecciones: object}` | `{"borrador": <BorradorPersonaje JSON>}` o `ok=False` con `faltantes` |
| `personaje.validar` | `{elecciones: object}` | `ok=True` o `ok=False` con errores (catálogo/identidad/ID) |
| `personaje.obtener_activo` | `{campaña_id: string}` | `{"activo": <Ficha>|None, "fuente": "seleccion_confirmada"|None}` |

Todas: `requiere=[]`, `modifica=[]`, capacidad PUBLIC, `disponible → (True, "")`.

### Reutilización de W4

- `proponer` delega en `construir_borrador` (rellena `sugerencia_atributos` y paquete de
  equipo cuando faltan; **no** reabre el override de subconjunto de F1: `validar_elecciones`
  exige el paquete exacto).
- `validar` delega en `validar_elecciones` y en `resolver_personaje_id` (valida `personaje_id`
  explícito y `nombre_no_derivable`).
- Sin mapas de identidad hardcodeados: el catálogo H2 es la única fuente.
- Sin fórmulas duplicadas: W4 es el único cálculo; W5 no calcula hp/ca/competencia.

### `personaje.obtener_activo` — semántica (pre-W7)

**Corregida por F1/CORRECCION-W5-F1**: lee **solo** la selección **confirmada** de `M` de
la campaña indicada. No calcula ninguna selección efectiva.

1. `M.personaje_activo_id` presente y en `fichas/` de la campaña ⇒ esa ficha
   (`fuente="seleccion_confirmada"`).
2. `M.personaje_activo_id` presente pero ausente de la campaña (incluida otra campaña)
   ⇒ fail-closed (inconsistencia; sin fuga cross-campaña).
3. `M` ausente o `personaje_activo_id=None` ⇒ `{"activo": None, "fuente": None}`,
   **independientemente** del número de fichas (0, 1 o ≥2).

**Sin fallback de única ficha** y **sin derivación de combate/predecesor**: esa
precedencia es de W7 (`derivar_ejes_vivos`/`personaje.seleccionar`). No introduce una
segunda autoridad: no escribe `M`, no selecciona y no toca la derivación de COMMIT.

## 4. Registro

- `TOOLS_LECTURA` incluye los cuatro nombres; `crear_registro_planificadores_lectura`
  registra un planificador genérico por cada tool presente. Los cuatro planes son
  `mutante=False` y el planificador rechaza eventos (fail-closed, NK4.7-quater).
- Factory naming: `crear_herramientas_personaje_lectura` **no** empieza por `crear_tools_`,
  para no colisionar con la convención de descubrimiento de familias mutantes (W6 introduce
  `crear_tools_personaje` con `registro_eventos`/`transiciones`).

## 5. Fronteras / non-goals

No `personaje.crear` (W6), no `personaje.seleccionar` (W7), no Markdown (W8). Sin
`competencias` (R4-01), sin hechizos (R4/H3), sin motor de equipo/armadura, sin
XP/progresión. H2 4+4+4 intacto. H-COMPENDIO diferido. R2 coupling 0.
