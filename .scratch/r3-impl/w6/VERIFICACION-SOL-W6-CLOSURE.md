# VERIFICACION-SOL-W6-CLOSURE — Revisión de cierre de F1 (alcance productivo de `personaje.crear`)

- **Rol:** reviewer adversarial de cierre · **Modelo:** GPT-5.6 Sol (thinking high) · **Contexto:** fresco, sin fallback.
- **Modo:** CLOSURE REVIEW ONLY. 0 ediciones de producto/tests/plan, 0 correcciones, 0 staging, 0 commit. Único artefacto: este fichero.
- **Base:** `32aac59e6927741456eae4e861895a4f9d207d66` · `~/Lab/Workspace/dm-agent-r3-w6` · rama `r3-w6`.
- **Objeto:** cierre de F1 / R3-W6-A5 tras `CORRECCION-W6-F1.md`.

---

## 0 — Preflight

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `32aac59e6927741456eae4e861895a4f9d207d66` (== base) ✅ |
| branch | `r3-w6` ✅ |
| staged | 0 ✅ |
| commit | ninguno ✅ |
| `PYTHONPATH=src`; `dm_agent.__file__` | `/home/ajujo/Lab/Workspace/dm-agent-r3-w6/src/dm_agent/__init__.py` ✅ |
| `VERIFICACION-SOL-W6.md` | intacto; contiene `R3-W6 SOL REVIEW — REJECT` ✅ |

## 1 — Pregunta primaria

**¿La intención normal de crear personaje expone ahora `personaje.crear` por la ruta real
selector → filtrado `AgenteDM`, sin filtrarlo a ficha/combate/narración? → SÍ.**

## 2 — Alcance de la corrección

- Producto funcional: `src/dm_agent/nucleo/seleccion_tools.py` — `TOOLS_PERSONAJE`,
  `_PATRON_PERSONAJE`, `coincide_personaje` y su unión a la selección.
- Tests: `tests/test_tool_selection.py` (+6). Evidencia: `CORRECCION-W6-F1.md`.
- **Sin cambios** en `personaje.crear`, planner, persistencia, retry, colisión ni binding
  (el diff de `personaje.py`/`planificadores.py`/`bucle.py` solo añade el docstring de W7).
- Sin `personaje.seleccionar` (solo una mención en comentario). Sin writes.

## 3 — `TOOLS_PERSONAJE` exacto

Task 9 (literal) menciona `TOOLS_PERSONAJE` sin listar miembros; el set corregido es el
declarado y coherente con las cinco tools `personaje.*` de W5+W6:

```
personaje_catalogo, personaje_proponer, personaje_validar, personaje_crear,
personaje_obtener_activo
```
**No** `personaje_seleccionar` (W7). Formato de nombres API (underscore) exacto al que usa
`RegistroHerramientas`/`AgenteDM` para el filtrado por `function.name`.

## 4 — Positivos

| Frase | Selector | `AgenteDM` real (66 registradas) | `personaje_crear` |
|---|---|---|---|
| "crea mi personaje" | 11 tools | 11 tools | ✅ |
| "quiero crear mi personaje nuevo" | 11 tools | 11 tools | ✅ |
| "confirma y crea este personaje" | 11 tools | 11 tools | ✅ |
| "genera un personaje para la partida" | 11 tools | 11 tools | ✅ |
| "quiero iniciar la creación de personaje" | 11 tools | — | ✅ (forma nominal) |
| "Empecemos: crea un personaje nuevo" | 11 tools | — | ✅ |

El selector devuelve un conjunto **no-None**: la exposición **no** depende del fallback de
todas las tools. `TOOLS_PERSONAJE ⊆` conjunto expuesto en los cuatro casos requeridos.

## 5 — Negativos (precisión)

| Frase | Selector | `personaje_crear` |
|---|---|---|
| "lee mi personaje" | 6 tools (ficha) | No |
| "muéstrame la ficha de mi personaje" | 6 tools (ficha) | No |
| "actualiza el nombre de mi personaje" | 6 tools (ficha) | No |
| "mi personaje ataca" | 5 tools (ataque) | No |
| "el personaje está en la taberna" | 6 tools (ficha) | No |
| "mi personaje" / "háblame de mi personaje" | 6 tools (ficha) | No |

Ficha ordinaria, combate y narración conservan su routing; el mero "personaje" no enciende la
categoría. Unión de "crea mi personaje" == `TOOLS_FICHA ∪ TOOLS_PERSONAJE` (11), sin
categorías ajenas ni explosión.

## 6 — Precisión del patrón

Patrón: verbo de creación (`crear|crea|creo|creamos|creare|generar|…`) a ≤40 chars antes de
`personaje`, o `creación de personaje`. La forma nominal con acento funciona vía
`_sin_acentos`.

**Negación (LOW, ergonómico).** "no quiero crear otro personaje", "evita crear un personaje" y
"¿puedo crear un personaje?" exponen `personaje_crear`. Es **consistente con la filosofía
existente** del selector, que ignora la negación en todas las categorías: "no quiero atacar"
expone `combate_atacar_enemigo`, "no quiero curar" expone `hp_xp_aplicar_curacion`,
"no quiero añadir al inventario" expone `inventario_anadir`, "no quiero cerrar la sesión"
expone `sesion_cerrar`. No hay framework de negación general en el repo (solo vetos
contextuales puntuales de condiciones). Por tanto **LOW**, no MODERATE.

**Orden invertido (LOW, ergonómico).** "mi personaje lo quiero crear ahora" /
"un personaje quiero crear" no exponen `personaje_crear`: el patrón exige verbo antes del
nombre. Task 9 no exige la forma invertida; se documenta sin ampliar autoridad.

## 7 — Sin regresión en lo aprobado

- **R3-W6-A1..A4:** sin re-regresión; ruta única, planner puro, colisión y retry intactos.
- Retry same-effect (`test_crear_retry_interrumpido_converge_a_una_sola_ficha`): ✅.
- Colisión completada + nuevo id (`test_crear_id_ocupado_no_sobrescribe`): ✅.
- Sin auto-selección + W5 `obtener_activo` (`test_crear_no_selecciona_y_obtener_activo_sigue_none`): ✅.
- `FAMILIAS_MUTANTES` delta exacto `+crear_tools_personaje`; tablas de escritores UNCHANGED.
- `personaje.seleccionar` ABSENT. LOWS L1/W5-L1/L2 TRACKED.

## 8 — Sensibilidad (copias aisladas `/tmp/w6sel-sens`)

Control base **107 passed**; control final **107 passed**, sin residuo.

| Mutante | Resultado |
|---|---|
| A: quitar `personaje_crear` de `TOOLS_PERSONAJE` | **4 failed** |
| B: desactivar la intención de creación | **3 failed** |
| C: match por cualquier "personaje" | **2 failed** |

## 9 — Corridas y calidad

| Suite | Resultado |
|---|---|
| `tests/test_tool_selection.py` | **107 passed** |
| `tests/test_tools_personaje.py` (W5+W6) | **48 passed** |
| W4 focal | **50 passed** |
| R3 W0–W4 | **168 passed** |
| Auditoría de rutas de mutación + coverage | **73 passed** |
| R2 guion | **88 passed** |
| Full (`PYTHONPATH=src pytest -q`) | **4000 passed** |

| Gate | Resultado |
|---|---|
| `ruff check src tests scripts` | ✅ |
| `ruff format --check src tests scripts` | ✅ 351 |
| `mypy src/dm_agent` | ✅ 110 |
| `check_perfil` / `check_linea_base` | ✅ / ✅ |

## 10 — Tabla de cierre

| Punto | Veredicto |
|---|---|
| IMPORT SOURCE | `…/dm-agent-r3-w6/src/dm_agent/__init__.py` |
| BASE | PASS |
| ORIGINAL REVIEW | PRESERVED |
| F1 | **CLOSED** |
| R3-W6-A1 | NO REGRESSION |
| R3-W6-A2 | NO REGRESSION |
| R3-W6-A3 | NO REGRESSION |
| R3-W6-A4 | NO REGRESSION |
| R3-W6-A5 | **CLOSED** |
| TOOLS_PERSONAJE | EXACT |
| personaje.crear | PRODUCTIVELY REACHABLE |
| SELECTOR RESULT | NON-NONE |
| FALLBACK DEPENDENCE | NO |
| AGENT POSITIVES | 4/4 (más forma nominal) |
| FICHA NEGATIVES | CLEAN |
| COMBAT NEGATIVE | CLEAN |
| NARRATIVE NEGATIVE | CLEAN |
| NAIVE PERSONAJE LEAK | ABSENT |
| UNION | SOUND |
| personaje.seleccionar | ABSENT |
| RETRY | NO REGRESSION |
| COLLISION | NO REGRESSION |
| M ACTIVE | UNCHANGED |
| W5 | NO REGRESSION |
| FAMILIAS_MUTANTES | AUTHORIZED DELTA |
| WRITER TABLES | UNCHANGED |
| LOWS | TRACKED (negación/orden: LOW ergonómico; L1/W5-L1/L2: TRACKED) |
| SELECTOR | 107 |
| PERSONAJE FOCAL | 48 |
| FULL | 4000 |
| QUALITY | GREEN |
| STAGED | 0 |

## 11 — Veredicto

**R3-W6 SOL CLOSURE — APPROVED**

- **0 Critical · 0 Moderate**
- **F1: CLOSED** — la intención normal de creación expone `personaje.crear` por la ruta real
  selector → `AgenteDM`, sin depender del fallback y sin filtrar a ficha/combate/narración.

```
R3-W6-A1..A4: NO REGRESSION
R3-W6-A5: CLOSED
TOOLS_PERSONAJE: EXACT (5, sin seleccionar)
personaje.crear: PRODUCTIVELY REACHABLE
CREATION INTENT: SOUND
AGENT: EXPOSES crear FOR NORMAL CREATION INTENT
FALLBACK DEPENDENCE: NO
ORDINARY FICHA: CLEAN
COMBAT/NARRATIVE: CLEAN
personaje.seleccionar: ABSENT
RETRY: NO REGRESSION
COLLISION: NO REGRESSION
M ACTIVE: UNCHANGED
W5: NO REGRESSION
FAMILIAS_MUTANTES: AUTHORIZED DELTA ONLY
WRITER TABLES: UNCHANGED
LOWS: TRACKED
SELECTOR: 107   PERSONAJE FOCAL: 48
FULL: 4000
QUALITY: GREEN
```

**READY TO COMMIT R3-W6.**

NO corrections made. Y PARA.
