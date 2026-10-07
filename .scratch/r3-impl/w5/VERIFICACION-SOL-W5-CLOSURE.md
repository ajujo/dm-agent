# VERIFICACION-SOL-W5-CLOSURE — Revisión de cierre de F1 (`personaje.obtener_activo`)

- **Rol:** reviewer adversarial de cierre · **Modelo:** GPT-5.6 Sol (thinking high) · **Contexto:** fresco, sin fallback.
- **Modo:** CLOSURE REVIEW ONLY. 0 ediciones de producto/tests/plan, 0 correcciones, 0 staging, 0 commit. Único artefacto: este fichero.
- **Base:** `afdf333e83e2bc8a1c63ff53363c8eeba900c6b8` · `~/Lab/Workspace/dm-agent-r3-w5` · rama `r3-w5`.
- **Objeto:** cierre de F1 / R3-W5-A2 tras `CORRECCION-W5-F1.md`.

---

## 0 — Preflight

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `afdf333e83e2bc8a1c63ff53363c8eeba900c6b8` (== base) ✅ |
| branch | `r3-w5` ✅ |
| staged | 0 ✅ |
| commit | ninguno ✅ |
| `PYTHONPATH=src`; `dm_agent.__file__` | `/home/ajujo/Lab/Workspace/dm-agent-r3-w5/src/dm_agent/__init__.py` ✅ |
| `VERIFICACION-SOL-W5.md` | intacto; contiene `R3-W5 SOL REVIEW — REJECT` y `F1 · MODERATE` ✅ |

## 1 — Pregunta primaria de cierre

**¿Es `personaje.obtener_activo` ahora una lectura pura de la autoridad W5 confirmada, sin
implementar ninguna precedencia W7? → SÍ.**

`_ToolPersonajeObtenerActivo.ejecutar` lee `M.personaje_activo_id`; si está confirmado y en
`fichas/` de la campaña devuelve esa ficha (`fuente="seleccion_confirmada"`); en cualquier otro
caso devuelve `{"activo": None, "fuente": None}`. No hay rama de única ficha, ni combate, ni
predecesor, ni intento/efecto de selección.

## 2 — Alcance de la corrección

- Producto funcional: `src/dm_agent/herramientas/personaje.py` (solo `obtener_activo` y su
  docstring; el resto del módulo no cambia materialmente).
- Tests: `tests/test_tools_personaje.py`.
- Docs/evidencia W5: `W5-CONTRACT.md` (semántica corregida), `CORRECCION-W5-F1.md`.
- **No** se tocaron `catalogo`/`proponer`/`validar`: siguen delegando en W4 y su smoke pasa
  (17 passed). `planificadores_lectura.py` conserva los 4 nombres.

## 3 — Auditoría de fuente

Búsqueda en `src/dm_agent/herramientas/personaje.py` de lógica productiva prohibida:
`len(fichas) == 1`, `unica_ficha`, `cargar_activo`/`GestorCombate`,
`personaje_seleccionado`/`derivar_ejes_vivos`, `mtime`, `fichas[0]` → **NONE**. El módulo solo
menciona «combate» en el docstring de frontera («la precedencia combate/predecesor/única ficha
es W7»).

## 4 — Matriz de casos (sonda real, `PYTHONPATH=src`)

| Caso | Setup | Resultado | Eventos | Bytes |
|---|---|---|---|---|
| 1 | `M=pj_b` local | `ok=True activo=pj_b fuente=seleccion_confirmada` | 0 | 0 |
| 2 | `M=None` + 0 fichas | `ok=True activo=None fuente=None` | 0 | 0 |
| 3 | `M=None` + 1 ficha | `ok=True activo=None fuente=None` | 0 | 0 |
| 4 | `M=None` + 2 fichas | `ok=True activo=None fuente=None` | 0 | 0 |
| 5 | `M=pj_z` ausente | `ok=False` (fail-closed, sin fallback) | 0 | 0 |
| 6 | `M=pj_b` solo en otra campaña | `ok=False` (fail-closed, sin fuga) | 0 | 0 |
| 7 | `M=None` + combate activo `pj_b` | `ok=True activo=None fuente=None` (no deriva) | 0 | 0 |

**Caso 3 (crítico)**: `M=None` + exactamente una ficha ⇒ `activo=None`; **no** devuelve la
ficha. F1 cerrado.

## 5 — Adjudicación R3-W5-A2

`personaje.obtener_activo` lee **solo** `M.personaje_activo_id` confirmado. La precedencia
efectiva (selección > combate > predecesor > única ficha > `None`) permanece en W7
(`derivar_ejes_vivos`/`personaje.seleccionar`). **R3-W5-A2: CLOSED.**

## 6 — Sin lógica W7 / sin segunda autoridad

- Sin `derivar_ejes_vivos`, `personaje_seleccionado`, combate ni predecesor en el producto.
- Sin caché, fichero selector, fichero «personaje actual» ni campo durable derivado.
- `M.personaje_activo_id` sigue siendo la única autoridad de lectura confirmada en W5.
- Sin escritura de `M`; `personaje.seleccionar` ausente (W7).

## 7 — Pureza y eventos

Los siete casos: **0 bytes de delta** por hash de árbol, **0 eventos**, sin COMMIT ni plan de
mutación. El planner genérico read-only sigue clasificando la tool como no mutante.

## 8 — Legacy / Tyr

Con una ficha legacy y `M` confirmándola, la tool la devuelve sin migrar bytes ni inferir IDs
(`test_legacy_tyr_no_se_migra_al_leer_activo`). Con `M=None` + una legacy ⇒ `activo=None`.
Tyr no se toca.

## 9 — Otros read tools, factory y registro (sin regresión)

- `catalogo`/`proponer`/`validar`: smoke **17 passed**; sin cambios funcionales.
- `TOOLS_LECTURA`: **4/4** (`personaje.catalogo`, `personaje.obtener_activo`,
  `personaje.proponer`, `personaje.validar`).
- Reader registry: **4/4**, `mutante=False`.
- `crear_herramientas_personaje_lectura(gestor)`: read-only, sin `registro_eventos` ni
  `transiciones`, no entra en la convención `crear_tools_*`.
- `FAMILIAS_MUTANTES` y tablas de escritores: **sin diff**.

## 10 — Sensibilidad independiente (copias aisladas `/tmp/w5cs-sens`)

Control base **34 passed**; control final **34 passed**, sin residuo.

| Mutante | Resultado | Falla esperada |
|---|---|---|
| MUTANT A: restaurar `if len(fichas)==1: return ficha` | **1 failed** | `test_obtener_activo_unica_ficha_sin_seleccion_no_inventa` |
| MUTANT B: derivar del combate activo con `M=None` | **1 failed** | `test_obtener_activo_no_deriva_del_combate_activo` |

Evidencia del implementador: `.scratch/r3-plan/evidencia/wave-5/sensibilidad-f1.txt`.

## 11 — LOWS

- **L1** (`fuente` metadata): TRACKED. La ruta `fuente="unica_ficha"` ya no existe; no se
  rediseñó la API. No crea autoridad semántica.
- **L2** (`validar` candidate-ID via `resolver_personaje_id`): TRACKED, in-contract, sin
  cambios.

## 12 — Corridas y calidad

| Suite | Resultado |
|---|---|
| W5 focal | **34 passed** |
| W4 focal | **50 passed** |
| R3 W0–W4 | **168 passed** |
| Auditoría de rutas de mutación | **70 passed** |
| Tool coverage W9 | **3 passed** |
| R2 guion | **88 passed** |
| Full (`PYTHONPATH=src pytest -q`) | **3952 passed** |

| Gate | Resultado |
|---|---|
| `ruff check src tests scripts` | ✅ |
| `ruff format --check src tests scripts` | ✅ 349 |
| `mypy src/dm_agent` | ✅ 110 |
| `check_perfil` / `check_linea_base` | ✅ / ✅ |

## 13 — Tabla de cierre

| Punto | Veredicto |
|---|---|
| IMPORT SOURCE | `…/dm-agent-r3-w5/src/dm_agent/__init__.py` |
| BASE | PASS |
| ORIGINAL REVIEW | PRESERVED |
| F1 | **CLOSED** |
| R3-W5-A1 | NO REGRESSION |
| R3-W5-A2 | **CLOSED** |
| ACTIVE AUTHORITY | **M.personaje_activo_id ONLY** |
| M VALID | RETURNS |
| M NONE + 0 | NONE |
| M NONE + 1 | NONE |
| M NONE + MANY | NONE |
| M MISSING | FAIL CLOSED |
| M CROSS-CAMPAIGN | FAIL CLOSED |
| M NONE + COMBAT | NONE |
| UNIQUE-FICHA FALLBACK | ABSENT |
| W7 PRECEDENCE | NOT IMPLEMENTED |
| SECOND AUTHORITY | NONE |
| WRITES | 0 |
| EVENTS | 0 |
| BYTE DELTA | 0 |
| OTHER READ TOOLS | NO REGRESSION |
| TOOLS_LECTURA | 4/4 |
| READ REGISTRY | 4/4 |
| FAMILIAS_MUTANTES | UNCHANGED |
| W6 | ABSENT |
| W7 | ABSENT |
| L1 | TRACKED |
| L2 | TRACKED |
| FOCAL | 34 |
| FULL | 3952 |
| QUALITY | GREEN |
| STAGED | 0 |

## 14 — Veredicto

**R3-W5 SOL CLOSURE — APPROVED**

- **0 Critical · 0 Moderate**
- **F1: CLOSED** — `obtener_activo` es una lectura pura de `M.personaje_activo_id`; sin
  fallback de única ficha y sin precedencia W7.

```
R3-W5-A1: NO REGRESSION
R3-W5-A2: CLOSED
OBTENER_ACTIVO AUTHORITY: M.personaje_activo_id ONLY
UNIQUE-FICHA FALLBACK: REMOVED
COMBAT/PREDECESSOR: NOT DERIVED IN W5
W7 PRECEDENCE: DEFERRED
SECOND ACTIVE AUTHORITY: NONE
WRITES: 0   EVENTS: 0   BYTE DELTA: 0
READ TOOLS: 4/4 SOUND
TOOLS_LECTURA: 4/4   READ REGISTRY: 4/4
FAMILIAS_MUTANTES: UNCHANGED
W6: ABSENT   W7: ABSENT
LOWS: L1/L2 TRACKED
FOCAL: 34   FULL: 3952
QUALITY: GREEN
```

**READY TO COMMIT R3-W5.**

NO corrections made. Y PARA.
