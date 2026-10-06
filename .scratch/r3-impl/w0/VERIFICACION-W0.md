# VERIFICACION-W0 — Evidencia de ejecución de la Wave 0 (R3)

- **Base:** `f9fe0fc7be6321d3776109b08a1e8595e1f420a2`.
- **Worktree:** `~/Lab/Workspace/dm-agent-r3-w0` · rama `r3-w0`.
- **Entorno:** conda `rpg`, Python 3.11.14, pytest 9.1.0.
- **Modo:** sin commit, sin staging (revisión Sol primero).

## 1. Ciclo TDD

| Paso | Comando | Resultado |
|---|---|---|
| RED | `pytest -q tests/test_catalogo_licencia.py` | **3 failed** (faltaban los 3 artefactos) |
| GREEN | `pytest -q tests/test_catalogo_licencia.py` | **3 passed** |
| Full | `pytest -q` | **3635 passed** (3632 base + 3 W0) |

Evidencia literal archivada en `.scratch/r3-plan/evidencia/wave-0/`:

- `red-licencia.txt`
- `verde-licencia.txt`
- `full.txt`
- `sensibilidad.txt`

## 2. Sensibilidad (copias aisladas fuera del repo)

Sonda sobre `/tmp/w0-sens/{ref,m1,m2,m3}` (copia mínima: `tests/` + `compendio/`),
nunca dentro del repo:

| Mutante | Cambio | Resultado esperado | Observado |
|---|---|---|---|
| `ref` | ninguno | 3 passed | 3 passed ✅ |
| `m1` | versión SRD `5.2.1` → `5.3.0` (README) | falla el test de versión/licencia | 1 failed (`test_srd_readme_declares_version_and_license`) ✅ |
| `m2` | licencia `CC-BY-4.0` → `CC-BY-3.0` (LICENSE) | falla el test de licencia | 1 failed (`test_license_file_exists_nonempty_and_declares_cc_by_4_0`) ✅ |
| `m3` | atribución `Wizards of the Coast` ausente | falla el test de atribución | 1 failed (`test_attribution_records_source_version_and_license`) ✅ |

Cada mutante tumba exactamente su guarda: el gate no es decorativo.

## 3. Calidad (gates ejecutados)

| Gate | Comando | Resultado |
|---|---|---|
| Ruff lint (scope W0/`tests`) | `ruff check tests/test_catalogo_licencia.py` | ✅ All checks passed |
| Ruff lint (scope normativo) | `ruff check src tests scripts` | ✅ All checks passed |
| Ruff format (scope Makefile) | `ruff format --check src tests scripts` | ✅ 320 files already formatted |
| mypy | — | N/A: 0 ficheros `src/` tocados (W0 es docs+tests) |
| Regresión baseline | `python scripts/check_linea_base.py` | ✅ contrato de regresión válido |
| Config de perfiles | `python scripts/check_perfil.py` | ✅ configuración válida |

### Nota honesta sobre `ruff check .` / `ruff format --check .`

`ruff check .` y `ruff format --check .` (repo completo) **fallan en el base** por
un probe **tracked** ajeno a W0:
`.scratch/r1-06-impl/w7/probes/sonda_f1_m_legacy.py` (import desordenado / formato).
Se confirmó replicando el fallo sobre `git archive HEAD` en `/tmp/w0-base` (fuera
del repo): idéntico. No lo introduce W0 y no se toca (limpieza ajena a W0, y el
target `format` del Makefile solo cubre `src tests scripts`). `make check` incluiría
ese `ruff check .` preexistente, por lo que el gate se reporta por scope normativo.

## 4. Inventario y límites

- **Product `src/` edits:** 0 (`git diff -- src` vacío).
- **Tests editados:** 1 nuevo (`tests/test_catalogo_licencia.py`); 0 tests existentes modificados.
- **Catálogo materializado:** 0 entradas; `compendio/srd_5.2.1/` solo contiene `README.md`.
- **Ficha edits:** 0.
- **R2 coupling:** 0.
- **Staged:** 0. **Commit:** ninguno.
- `compendio/README.md` (tracked) no se modifica: no está en la lista W0 del plan.

### Estado git

```
HEAD f9fe0fc7be6321d3776109b08a1e8595e1f420a2  (r3-w0)
?? compendio/LICENSE
?? compendio/ATTRIBUTION.md
?? compendio/srd_5.2.1/
?? tests/test_catalogo_licencia.py
```

## 5. Desviaciones y notas

- **SDK del texto legal:** el cuerpo canónico de CC-BY-4.0 no contiene el string
  `CC-BY-4.0`; se añadió un encabezado factual con nombre + SPDX. No es texto legal
  inventado: el código legal va verbatim debajo.
- **`compendio/README.md`** quedará parcialmente desactualizado ("Estado actual.
  Vacío."); su actualización es documental y no está asignada a W0 por el plan
  (probable W9). No es blocker.

## 6. Veredicto

R3-W0 COMPLETE, PENDING SOL REVIEW. Cierra G1 (parte W0): existe y se verifica el
contrato de fuente/licencia R3-01. Sin cambios de producto, sin catálogo, sin
acoplamiento R2.
