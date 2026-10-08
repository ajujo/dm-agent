# CORRECCION-W8-F1 — Cierre del blocker de proyección productiva (R3 W8)

- **Finding origen:** F1 (MODERATE) de `.scratch/r3-impl/w8/VERIFICACION-SOL-W8.md`
  (preservado sin editar).
- **Base/worktree:** `443ecf8b27ddd65bb1800194526d4375c86b12ba` · `~/Lab/Workspace/dm-agent-r3-w8` · rama `r3-w8`.
- **Modo:** corrección. Sin staging, sin commit. Revisión de cierre Sol a continuación.

## 1. Reproducción original (pre-corrección)

`personaje.crear` OK ⇒ `ficha persistida == ["thalindra"]`, `fichas_md/thalindra.md` **ausente**.
`ficha.actualizar(historia=…)` OK ⇒ `.md` ausente. `grep` en `src/dm_agent/` fuera de
`personaje/markdown.py`: **ningún** llamador productivo de `regenerar_ficha_md`.

## 2. Owner productivo (tabla)

Todos los writers autoritativos de `Ficha` convergen en `MutadorFicha.ficha` →
`AdaptadorTransicion.guardar_ficha` (`nucleo/mutaciones.py`):

| Writer productivo | Estado | Ruta común | Hook |
|---|---|---|---|
| `personaje.crear` | Ficha | `MutadorFicha.ficha` → `guardar_ficha` | ✅ |
| `ficha.guardar` | Ficha | idem | ✅ |
| `ficha.actualizar` | Ficha | idem | ✅ |
| `hp_xp.*` | Ficha | idem | ✅ |
| `inventario.*` | Ficha | idem | ✅ |
| `condiciones.*` | Ficha | idem | ✅ |
| `combate.*` (si toca ficha) | Ficha | `_mutar_ficha().ficha` | ✅ |
| `personaje.seleccionar` | `M` (no Ficha) | COMMIT | N/A |

## 3. Corrección

En `src/dm_agent/nucleo/mutaciones.py::AdaptadorTransicion.guardar_ficha`, tras el commit
autoritativo (conmutador o camino directo) se regenera la proyección canónica:

```python
guardada = transicion.guardar_ficha(...) if transicion else self._directo_ficha(...)
self._proyectar_ficha_md(campaña_id, guardada)
return guardada
```

`_proyectar_ficha_md` importa perezosamente el renderer y llama a
`regenerar_ficha_md(campaña_id, ficha.id, raiz_storage=gestor.raiz)`. Usa el **mismo** writer
atómico/idempotente/aislado ya aprobado; no duplica la escritura.

**Layering:** `nucleo/mutaciones.py` es el **adaptador de mutación de tools** (ya importa
`Ficha`, `CombateNarrativo`, `EntidadBase`, `Aventura`), no un kernel genérico; es el único punto
que conoce `campaña_id` y la `Ficha` persistida. El import es perezoso (sin ciclo
`nucleo → personaje → estado`). **No** se inventa callback/event system ni se altera R0-03.

## 4. Semántica

- `Ficha` = autoridad; la proyección es derivada y regenerable. El hook **no** entra en la huella,
  el evento, `U`, `M` ni la validación de `Ficha`.
- Un fallo de proyección **no** revierte la `Ficha` ya comiteada (queda divergente y regenerable
  con `regenerar_ficha_md`), pero **no** se silencia: el flujo productivo no devuelve éxito con
  documentación ausente/desactualizada.
- Ventana de crash (commit OK, proyección no): `Ficha` íntegra, `.md` divergente/ausente;
  `detectar_ficha_md_divergente` lo expone y `regenerar_ficha_md` repara. Sin journal nuevo.
- Candidato inválido / campaña ajena / colisión: fallan **antes** del owner ⇒ 0 proyección
  (o la existente intacta).

## 5. Matriz productiva (tests)

| Caso | Test | Resultado |
|---|---|---|
| A `personaje.crear` | `test_crear_produce_md` | `.md` == render(Ficha persistida); divergencia `False` |
| B `ficha.guardar` | `test_ficha_guardar_produce_md` | idem |
| C `ficha.actualizar` `historia` | `test_ficha_actualizar_historia_refresca_md` | refresca |
| D `ficha.actualizar` `nombre` | `test_ficha_actualizar_nombre_refresca_md` | refresca |
| E `hp_xp.aplicar_daño` | `test_hp_mutation_refresca_md` | `**HP**: 7 / 11` |
| F `inventario.añadir` | `test_inventario_mutation_refresca_md` | item en el `.md` |
| G Ficha inválida | `test_ficha_invalida_no_produce_md` | 0 `.md` |
| H campaña ajena | `test_creacion_campaña_incorrecta_no_produce_md_ajeno` | 0 `.md` ajeno |
| I colisión mismo id | `test_colision_no_sobrescribe_md_existente` | `.md` previo byte-idéntico |
| J `personaje.seleccionar` | `test_seleccionar_no_cambia_md` | `.md` sin cambios |

Todos comparan el `.md` con `render_ficha_markdown(gestor.cargar_ficha(...))` (no substring).

## 6. Sensibilidad (copias aisladas `/tmp/w8f-sens`)

Control base **30 passed**; control final **30 passed**, sin residuo.

| Mutante | Resultado |
|---|---|
| F: bypass del auto-refresh productivo | **8 failed** |
| G: duplica/corrompe el artefacto | **5 failed** |
| H: proyecta el candidato antes del commit | **8 failed** |
| I: colisión regenera desde candidato rechazado | **1 failed** |

Evidencia: `.scratch/r3-plan/evidencia/wave-8/sensibilidad-f1.txt`.

## 7. Gates

| Suite | Resultado |
|---|---|
| W8 focal | **30 passed** |
| W7 focal | **24 passed** |
| Selector | **111 passed** |
| W6 | **48 passed** |
| W4 focal | **50 passed** |
| R1 recovery | **101 passed** |
| R2 | **138 passed** |
| Auditoría + coverage | **73 passed** |
| Full (`PYTHONPATH=src pytest -q`) | **4084 passed** |

| Gate | Resultado |
|---|---|
| `ruff check` / `ruff format --check` | ✅ / ✅ 360 |
| `mypy src/dm_agent` | ✅ 113 |
| `check_perfil` / `check_linea_base` | ✅ / ✅ |
| `FAMILIAS_MUTANTES` / tablas de escritores | UNCHANGED |
| R1 W11 guard | UNCHANGED |
| H2 | UNCHANGED |

## 8. Fronteras

`Ficha` v1 autoridad; `.md` no autoridad; sin MD→`Ficha`; sin recálculo mecánico; sin leak R4; sin
journal nuevo; `M` única autoridad activa; W9 no implementado; L1/L2 tracked.
`VERIFICACION-SOL-W8.md` preservado como historia RED.
