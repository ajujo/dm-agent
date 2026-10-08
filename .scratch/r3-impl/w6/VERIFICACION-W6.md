# VERIFICACION-W6 — Evidencia de ejecución de la Wave 6 (R3)

- **Base:** `32aac59e6927741456eae4e861895a4f9d207d66`.
- **Worktree:** `~/Lab/Workspace/dm-agent-r3-w6` · rama `r3-w6`.
- **Import provenance:** todas las corridas con `PYTHONPATH=src`; `dm_agent.__file__` =
  `.../dm-agent-r3-w6/src/dm_agent/__init__.py`.
- **Modo:** sin commit, sin staging.

## 1. Ciclo TDD

| Paso | Comando | Resultado |
|---|---|---|
| RED | `pytest -q tests/test_tools_personaje.py -k "crear or factory_w6"` contra el producto base | `ImportError: cannot import name 'crear_tools_personaje'` |
| GREEN | idem contra el producto W6 | **14 passed** |

Evidencia: `.scratch/r3-plan/evidencia/wave-6/{red-crear,verde-crear}.txt`.

## 2. Corridas

| Suite | Resultado |
|---|---|
| W6 subset | **14 passed** |
| `tests/test_tools_personaje.py` (focal completo) | **48 passed** |
| W4 focal | **50 passed** |
| R3 W0–W4 | **168 passed** |
| Auditoría de rutas de mutación | **70 passed** |
| Tool coverage W9 | **3 passed** |
| Conjunto del plan (`test_tools_personaje` + auditoría) | **118 passed** |
| R2 guion | **88 passed** |
| Suite completa | **3994 passed** (3980 base + 14) |

Evidencia: `.scratch/r3-plan/evidencia/wave-6/audit-rutas.txt`.

## 3. Calidad

| Gate | Resultado |
|---|---|
| `ruff check src tests scripts` | ✅ All checks passed |
| `ruff format --check src tests scripts` | ✅ 351 files |
| `mypy src/dm_agent` | ✅ 110 source files |
| `python scripts/check_perfil.py` | ✅ |
| `python scripts/check_linea_base.py` | ✅ |

## 4. Sensibilidad (copias aisladas `/tmp/w6s-sens`)

Control `base`: **48 passed**. Cada mutante altera una sola cosa:

| Mutante | Resultado |
|---|---|
| `m_skip_canonical` (display no canónico persistido) | **2 failed** |
| `m_overwrite` (desactiva la colisión) | **2 failed** |
| `m_auto_suffix` (renombra en vez de rechazar) | **2 failed** |
| `m_silent_idempotent` (devuelve ok ante id ocupado) | **2 failed** |
| `m_auto_select` (escribe `M.personaje_activo_id`) | **6 failed** |
| `m_omit_familia` (quita la familia del inventario) | **1 failed** |

Sin residuo: control final **48 passed**. Evidencia:
`.scratch/r3-plan/evidencia/wave-6/sensibilidad.txt`.

## 5. Límites verificados

- **Persistencia única:** `personaje.crear` usa `MutadorFicha` →
  `GestorTransiciones.guardar_ficha` → `GestorEstado`; sin JSON directo.
- **Colisión durable:** id ocupado ⇒ `personaje_id_ocupado`; sin sobrescritura/sufijo/merge.
- **Retry:** interrupción de append → `reparar` converge a una ficha y un evento; petición
  nueva tras completar → colisión.
- **Binding:** `campaña_id` de primer nivel validado por `validar_binding_de_despacho`;
  cross-campaign/claim inconsistente ⇒ `RECHAZO_IDENTIDAD` sin escritura.
- **Sin auto-selección:** `M.personaje_activo_id` intacto; `obtener_activo` sigue devolviendo
  `None` (cierre W5 preservado).
- **W4 intacto:** paquete de equipo exacto, identidad canónica compartida, procedencia.
- **Auditoría:** `FAMILIAS_MUTANTES` +`crear_tools_personaje`; tablas de permisos intactas.
- **H2** 4+4+4; **W7** ausente; **R2 coupling 0**; `compendio/` diff 0.

## 6. Veredicto

**R3-W6 COMPLETE — PENDING SOL HIGH-RISK REVIEW.** Creación efectiva transaccional vía la
cadena R0-03, colisión durable fail-closed, binding por despacho y familia mutante auditada.
