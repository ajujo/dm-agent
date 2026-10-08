# CORRECCION-W6-F1 — Cierre del blocker de alcance de `personaje.crear` (R3 W6)

- **Finding origen:** F1 / R3-W6-A5 (MODERATE) de `.scratch/r3-impl/w6/VERIFICACION-SOL-W6.md`
  (preservado sin editar).
- **Base/worktree:** `32aac59e6927741456eae4e861895a4f9d207d66` · `~/Lab/Workspace/dm-agent-r3-w6` · rama `r3-w6`.
- **Modo:** corrección. Sin staging, sin commit. Revisión de cierre Sol a continuación.

## 1. Reproducción original (pre-corrección)

`AgenteDM` real (`SesionInteractiva.nueva_sesion()`), `personaje_crear` registrada (66 tools):

```
'crea mi personaje'                   -> 6 tools | personaje_crear expuesta: False
'quiero crear mi personaje nuevo'     -> 6 tools | personaje_crear expuesta: False
'confirma y crea este personaje'      -> 6 tools | personaje_crear expuesta: False
'genera un personaje para la partida' -> 6 tools | personaje_crear expuesta: False
```

Causa: la palabra `"personaje"` está en `_PALABRAS_FICHA`, así que la intención de creación caía
en `TOOLS_FICHA`; no existía `TOOLS_PERSONAJE` (plan Task 9 lo exige).

## 2. Corrección

En `src/dm_agent/nucleo/seleccion_tools.py`:

- **`TOOLS_PERSONAJE`** (nombres API, convención del selector):
  `personaje_catalogo`, `personaje_proponer`, `personaje_validar`, `personaje_crear`,
  `personaje_obtener_activo`. **Sin `personaje_seleccionar`** (W7).
- **Intención de creación** `_PATRON_PERSONAJE`: exige un verbo de creación
  (`crear|crea|creo|creamos|creare|generar|genera|genero|generamos`) a ≤40 caracteres de
  `personaje`, o la forma nominal exacta `creación de personaje`. Nunca la palabra suelta.
- `coincide_personaje` entra en el guard `any(...)` y añade `TOOLS_PERSONAJE` a la selección
  (unión con las demás categorías legítimas; no desplaza `TOOLS_FICHA` ni otras).

No se tocó la ruta efectiva de creación (persistencia/retry/colisión/binding): Sol ya la aprobó.

## 3. Matriz de positivos (selector y `AgenteDM` real)

| Frase | Selector | `AgenteDM._tools_para_turno` | `personaje_crear` |
|---|---|---|---|
| "crea mi personaje" | 11 tools | 11 tools | ✅ |
| "quiero crear mi personaje nuevo" | 11 tools | 11 tools | ✅ |
| "confirma y crea este personaje" | 11 tools | 11 tools | ✅ |
| "genera un personaje para la partida" | 11 tools | 11 tools | ✅ |

`TOOLS_PERSONAJE ⊆` conjunto expuesto en los cuatro casos. El selector devuelve un conjunto
**no-None** orientado a creación: la exposición **no** depende del fallback de todas las tools.

## 4. Matriz de negativos (precisión)

| Frase | Selector | `personaje_crear` leak |
|---|---|---|
| "lee mi personaje" | 6 tools (ficha) | No |
| "muéstrame la ficha de mi personaje" | 6 tools (ficha) | No |
| "mi personaje ataca" | 5 tools (ataque) | No |
| "el personaje está en la taberna" | 6 tools (ficha) | No |
| "actualiza el nombre de mi personaje" | 6 tools (ficha) | No |

La ficha ordinaria, el ataque y la mención genérica conservan su comportamiento; `TOOLS_PERSONAJE`
no se enciende por la mera aparición de "personaje".

## 5. Sensibilidad (copias aisladas `/tmp/w6sel-sens`)

Control base **107 passed**; control final **107 passed**, sin residuo.

| Mutante | Resultado |
|---|---|
| A: quitar `personaje_crear` de `TOOLS_PERSONAJE` | **4 failed** |
| B: desactivar la intención de creación (`coincide_personaje=False`) | **3 failed** |
| C: encender `TOOLS_PERSONAJE` con cualquier "personaje" | **2 failed** |

Evidencia: `.scratch/r3-plan/evidencia/wave-6/sensibilidad-selector.txt`.

## 6. Gates

| Suite | Resultado |
|---|---|
| `tests/test_tool_selection.py` | **107 passed** (101 + 6) |
| `tests/test_tools_personaje.py` (W5+W6) | **48 passed** |
| W4 focal | **50 passed** |
| R3 W0–W4 | **168 passed** |
| Auditoría de rutas de mutación + coverage | **73 passed** (70 + 3) |
| R2 guion | **88 passed** |
| Full (`PYTHONPATH=src pytest -q`) | **4000 passed** (3994 + 6) |

| Gate | Resultado |
|---|---|
| `ruff check src tests scripts` | ✅ |
| `ruff format --check src tests scripts` | ✅ 351 |
| `mypy src/dm_agent` | ✅ 110 |
| `check_perfil` / `check_linea_base` | ✅ / ✅ |
| `FAMILIAS_MUTANTES` | +`crear_tools_personaje` only |
| Tablas de escritores | UNCHANGED |
| `personaje.seleccionar` | ABSENT (W7) |
| Staged / commit | 0 / none |

## 7. Sin regresión en lo aprobado

Ruta única de mutación, planner puro, validador canónico, binding, colisión
`personaje_id_ocupado` sin sobrescritura/sufijo, retry R0-03 exactly-once, M intacto,
`obtener_activo` confirmed-only, W7 ausente, H2 4+4+4, competencias/hechizos ausentes,
R2 coupling 0. **LOWS L1 (payload de evento) y W5 L1/L2: TRACKED, sin tocar.**
`VERIFICACION-SOL-W6.md` preservado como historia RED.
