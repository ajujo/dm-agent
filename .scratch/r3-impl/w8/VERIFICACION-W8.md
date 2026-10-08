# VERIFICACION-W8 — Evidencia de ejecución de la Wave 8 (R3)

- **Base:** `443ecf8b27ddd65bb1800194526d4375c86b12ba`.
- **Worktree:** `~/Lab/Workspace/dm-agent-r3-w8` · rama `r3-w8`.
- **Import provenance:** `PYTHONPATH=src`; `dm_agent.__file__` =
  `.../dm-agent-r3-w8/src/dm_agent/__init__.py`. `mypy` 113 source files.
- **Modo:** sin commit, sin staging.

## 1. Ciclo TDD

| Paso | Comando | Resultado |
|---|---|---|
| RED | `pytest -q tests/test_personaje_markdown.py` sin `personaje/markdown.py` | `ModuleNotFoundError` |
| GREEN | idem con el módulo | **20 passed** |
| GREEN productivo (F1) | tests de integracion create/guardar/actualizar/hp/inventario | **30 passed** |
| GREEN recuperación (F2) | crash R0-03 → `reparar_proyeccion` / `SesionInteractiva` real | **37 + 14 passed** |
| Roundtrip | regenerar → current → regenerar | determinista, idempotente, refresca, `.md` no autoridad |

Evidencia: `.scratch/r3-plan/evidencia/wave-8/{red-markdown,verde-markdown,markdown-roundtrip}.txt`.

## 2. Corridas

| Suite | Resultado |
|---|---|
| W8 focal (`tests/test_personaje_markdown.py`) | **37 passed** (20 render + 10 integración F1 + 7 recuperación F2) |
| W7 focal (selección) | **24 passed** |
| Selector | **111 passed** |
| W6 (`test_tools_personaje`) | **48 passed** |
| W4 focal | **50 passed** |
| R1 recovery | **101 passed** |
| R2 (`guion` + `migracion_r1_06`) | **138 passed** |
| Auditoría de rutas + coverage | **73 passed** |
| Suite completa | **4096 passed** (4093 + 3 F3 live-COMMIT) |

## 3. Calidad

| Gate | Resultado |
|---|---|
| `ruff check src tests scripts` | ✅ |
| `ruff format --check src tests scripts` | ✅ 360 files |
| `mypy src/dm_agent` | ✅ 113 source files |
| `check_perfil` / `check_linea_base` | ✅ / ✅ |

## 4. Sensibilidad (copias aisladas `/tmp/w8-sens`)

Control base **37 passed**; control final **37 passed**, sin residuo.

| Mutante | Resultado |
|---|---|
| A: CA recalculada en vez de `Ficha.ca` | **3 failed** |
| B: infiere ID canónico desde display legacy | **1 failed** |
| C: timestamp/uuid no determinista | **5 failed** |
| D: el renderer escribe `M` (autoridad activa) | **1 failed** |
| E: inventa lista de conjuros | **1 failed** |
| F: no refresca el `.md` tras cambio de `Ficha` | **2 failed** |
| G: duplica/corrompe el artefacto | **5 failed** |
| F1-F: bypass del auto-refresh productivo | **8 failed** |
| F1-H: proyecta el candidato antes del commit | **8 failed** |
| F1-I: colision regenera desde candidato rechazado | **1 failed** |
| F2-J: desactiva la reparación post-recovery | **6 failed** |
| F2-K: proyecta antes de completar R0-03 | **10 failed** |
| F2-L: repara desde estado previo/obsoleto | **4 failed** |
| F2-M: proyecta en la campaña equivocada | **6 failed** |
| F3-N: desactiva la proyección del COMMIT en vivo | **2 failed** |
| F3-O: proyecta antes de `reparar_r0_03` | **1 failed** |
| F3-P: repara desde artefacto previo | **2 failed** |
| F3-Q: la proyección emite evento espurio | **16 failed** |

Evidencia: `.scratch/r3-plan/evidencia/wave-8/{sensibilidad,sensibilidad-f2,sensibilidad-f3}.txt`.

## 5. Límites verificados

- **Autoridad estructurada:** `Ficha` v1; el `.md` es proyección derivada. Sin parser MD→`Ficha`,
  sin lectura del `.md` para decidir mecánica ni personaje activo.
- **Sin recálculo:** HP/CA/competencia/atributos se leen; sin fórmulas.
- **Legacy:** ficha sin IDs renderiza el display libre; sin inferencia ni migración.
- **Canónico:** IDs acompañan al display validado por R3; sin fuzzy matching.
- **Sin R4 leak:** competencias/hechizos/daño/peso/oro/progresión ausentes (no existen en `Ficha`).
- **Determinismo:** mismo `Ficha` ⇒ mismos bytes; sin reloj/uuid/locale.
- **Persistencia:** idempotente y atómica; `detectar_ficha_md_divergente` por bytes; aislamiento
  por campaña; nombres de ruta validados.
- **Independencia activa:** `M.personaje_activo_id` sigue siendo la única autoridad; W8 no crea `M`.
- **Fronteras:** sin tool nueva, sin familia mutante, H2 4+4+4, R2 untouched, W9 no implementado.

## 6. Veredicto

**R3-W8 COMPLETE — PENDING SOL REVIEW.** Proyección Markdown determinista, derivada y regenerable
de `Ficha`+`historia`, conforme al contrato congelado (Task 11), sin segunda autoridad ni leak R4.
F1 (flujo productivo) y F2 (recuperación R0-03, escalón 8 `arranque.reparar_proyeccion` →
`reparar_proyecciones_ficha`) corregidos; `VERIFICACION-SOL-W8-CLOSURE.md` cerró F1-normal y abrió
F2, aquí corregido.
