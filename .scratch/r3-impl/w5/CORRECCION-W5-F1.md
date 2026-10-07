# CORRECCION-W5-F1 — Cierre del blocker `obtener_activo` (R3 W5)

- **Finding origen:** F1 / R3-W5-A2 (MODERATE) de `.scratch/r3-impl/w5/VERIFICACION-SOL-W5.md`
  (preservado sin editar).
- **Base/worktree:** `afdf333e83e2bc8a1c63ff53363c8eeba900c6b8` · `~/Lab/Workspace/dm-agent-r3-w5` · rama `r3-w5`.
- **Modo:** corrección. Sin staging, sin commit. Revisión de cierre Sol a continuación.

## 1. Reproducción original (pre-corrección)

Campaña `c` con una ficha `pj_a` y `M.personaje_activo_id = None`:

```
M=None + 1 ficha -> ok=True activo=pj_a fuente=unica_ficha   # NO autorizado
```

`src/dm_agent/herramientas/personaje.py` rama `if len(fichas) == 1:
return self._ficha_activa(..., fuente="unica_ficha")`.

## 2. Frontera de autoridad

- Plan Task 8: `obtener_activo` es **lectura**; la mutación es W7. Sin spec de precedencia.
- `ACTIVE-CHARACTER-CONTRACT-R3.md`: la precedencia (selección > combate > predecesor >
  única ficha > `None`) se introduce en `derivar_ejes_vivos` y está acotada a **W7**
  (§4 «Costuras exactas a tocar (W7)», §5 «Contrato observable (tests W7)»). §1: `null` =
  «sin personaje activo confirmado».
- Por tanto, en W5 la única fuente es `M.personaje_activo_id` confirmado. Ni el fallback de
  única ficha ni la derivación de combate/predecesor son de W5.

## 3. Corrección mínima

En `src/dm_agent/herramientas/personaje.py`:

- `obtener_activo` reporta únicamente `M.personaje_activo_id` si está confirmado y pertenece
  a la campaña; en cualquier otro caso `{"activo": None, "fuente": None}`.
- Se **elimina** la rama `len(fichas) == 1` (`fuente="unica_ficha"`). No queda ninguna ruta
  `unica_ficha` en el módulo.
- No se implementa la precedencia completa (combate/predecesor): sería el scope creep
  simétrico. Se difiere a W7.
- El resto de la API (`fuente="seleccion_confirmada"`, forma `{"activo", "fuente"}`) se
  conserva. `catalogo`/`proponer`/`validar` no cambian.

`fichas = listar_fichas(...)` se mantiene para validar pertenencia same-campaign del id
confirmado.

## 4. Matriz de casos (sonda real, `PYTHONPATH=src`)

| Caso | Setup | Resultado |
|---|---|---|
| 1 | `M=pj_b`, ficha local | `ok=True activo=pj_b fuente=seleccion_confirmada` |
| 2 | `M=None`, 0 fichas | `ok=True activo=None fuente=None` |
| 3 | `M=None`, 1 ficha | `ok=True activo=None fuente=None` |
| 4 | `M=None`, 2 fichas | `ok=True activo=None fuente=None` |
| 5 | `M=pj_z` (ficha ausente) | `ok=False` (fail-closed; sin fallback a única ficha) |
| 6 | `M=pj_b` solo en otra campaña | `ok=False` (fail-closed; sin fuga) |
| 7 | `M=None` + combate activo `pj_b` | `ok=True activo=None fuente=None` (no deriva del combate) |

`unica_ficha` restante en el módulo: **no**. Lógica de combate en el módulo: **no**
(la palabra «combate» solo aparece en el docstring de frontera).

## 5. Pureza

Los siete casos mantienen read-only: 0 escrituras, 0 eventos, 0 COMMIT. Las guardas
existentes siguen verdes (`test_obtener_activo_no_escribe_m`,
`test_matriz_pureza_las_cuatro_no_escriben_ni_emiten`, ficha/M/legacy byte-idénticos).

## 6. Sensibilidad (copias aisladas `/tmp/w5f-sens`)

Control base **34 passed**; control final **34 passed**, sin residuo.

| Mutante | Resultado |
|---|---|
| `m_fallback`: restaurar `if len(fichas)==1: return ficha` | **1 failed** |
| `m_combate`: derivar del combate activo cuando `M=None` | **1 failed** |

Evidencia: `.scratch/r3-plan/evidencia/wave-5/sensibilidad-f1.txt`; verde focal en
`.scratch/r3-plan/evidencia/wave-5/verde-readtools-f1.txt`.

## 7. Gates

| Suite | Resultado |
|---|---|
| W5 focal | **34 passed** (33 + 1 neto) |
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
| H2 / `FAMILIAS_MUTANTES` diff | 0 / 0 |
| Staged / commit | 0 / none |

## 8. LOWS

- **L1** (`fuente` output metadata): **tracked, no tocado**; la corrección elimina de forma
  natural el valor `unica_ficha`, pero no se rediseña la API.
- **L2** (`validar` candidate-ID via `resolver_personaje_id`): **tracked, sin cambios**.

Los otros tres tools y el registro/pureza quedan intactos (`TOOLS_LECTURA` 4/4, registry
4/4 `mutante=False`). W4 sin cambios. `VERIFICACION-SOL-W5.md` preservado como historia RED.
