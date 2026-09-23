# BASELINE R1-05 — W0a (evidencia reproducible)

> **Documento NO normativo.** Evidencia de la wave **W0a** del PLAN aprobado
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`.
> Autoridad normativa ÚNICA: `doc/specs/2026-09-22-r1-05-kernel-normativo.md`.
> La SPEC v9 es HISTORICAL / NON-NORMATIVE y no se usa.
> W0a es **baseline**: no implementa R1-05. Cero cambios productivos.

---

## 1. Timestamp

`2026-09-23T07:46:46Z` (UTC).

## 2. HEAD

`88616005b15aa67994c56f7d91fdb53a9e45b842`
(`test: registra evidencia de aprobación del plan R1-05`).
Coincide **exactamente** con el HEAD formal exigido por la sesión. No hay desviación.

## 3. Branch

`main`.

## 4. Python / entorno

- `which python` → `/Users/ajujo/miniconda3/envs/rpg/bin/python`
- `python --version` → `Python 3.11.14`
- `CONDA_DEFAULT_ENV` → `rpg`

## 5. Versiones de herramientas

| herramienta | versión |
|---|---|
| Python | 3.11.14 |
| pytest | 9.1.1 |
| ruff | 0.16.8 |
| mypy | 2.3.1 (compiled: yes) |

## 6. Gates ejecutados y resultados

Invocaciones exactas del repo (`Makefile` + `scripts/`):

| gate | comando | exit | resultado | duración |
|---|---|---|---|---|
| suite | `pytest -q` | **0** | **2051 passed** | ~81 s |
| lint | `ruff check .` | **0** | `All checks passed!` | — |
| tipos | `mypy src/dm_agent` | **0** | `Success: no issues found in 65 source files` | — |
| perfil | `python scripts/check_perfil.py` | **0** | `✓ configuración válida` | — |
| regresión | `python scripts/check_linea_base.py` | **0** | `✓ contrato de regresión válido` (sin re-anclar) | — |
| formato | `ruff format --check .` | 1 | `32 files would be reformatted` | — |

## 7. Baseline pytest

- **2051 passed**, 0 failed.
- Composición: **2035** tests preexistentes del repo + **16** items nuevos de
  `tests/test_r1_05_baseline.py` (15 símbolos del inventario + 1 guardia del paquete).
- La baseline previa aprobada era **2035 passed**; el delta exacto es **+16**, atribuible
  íntegramente al test de W0a (sin cambios en ningún otro test).

## 8. `ruff format --check` — conocido como NO gate

El repo **no** incluye `ruff format --check` en `make check`
(`make check` = `lint test check-config check-regresion`). Estado nominal de baseline:
**32 ficheros** pendientes de formato, **preexistente** y **no bloqueante**. No se
"arregla de paso" (política del PLAN §7 y `AGENTS` §20). El fichero nuevo de W0a se dejó
formateado (hygiene), de modo que el conteo vuelve a ser 32 y **no** aumenta por W0a.

## 9. Status tracked / untracked

- **Modificaciones tracked:** 0.
- **Untracked:** 129 (preexistentes/unrelated: `.claude/`, `.qwen/`, `.scratch/` históricos,
  `context.md`, `gauntlet-overrides.md`, `review-*.md`, planes antiguos, backups, etc.) —
  **preservados**, ninguno tocado ni staged.
- Nuevo fichero de W0a (untracked hasta su commit): `tests/test_r1_05_baseline.py`.

## 10. Anomalía encontrada y resuelta (dentro de W0a)

**Anomalía (transitoria, causada por el propio artefacto de W0a).** La **primera** versión
del test de W0a (`tests/test_r1_05_baseline.py`) usaba `subprocess.run` para localizar
símbolos. El repo tiene una regla dura **I-3** (`scripts/_regreso/supresion.py`,
`scripts/check_linea_base.py`): **prohibido `subprocess`/`Popen` en `tests/**`** (los tests
deben ser deterministas e in-process). Esa versión hizo fallar 3 tests del repo:

- `tests/test_auditoria_supresion.py::TestArbolRealVerde::test_arbol_real_sin_supresion`
- `tests/test_check_linea_base.py::TestVerde::test_arbol_real_verde`
- `tests/test_check_linea_base.py::TestCondicionI3::test_arbol_real_verde_i3`

Se diagnosticó que la baseline **preexistente estaba verde** (con el fichero retirado,
los 3 pasan) y que la causa era exclusivamente el artefacto nuevo. Se **reescribió** el test
para escanear en proceso con `pathlib` (sin `subprocess`). Tras el cambio, los 3 tests
vuelven a verde y la suite queda en 2051 passed. **No** se tocó ningún fichero productivo
ni de configuración.

**Hallazgo para el PLAN (no bloquea W0a; se reporta).** El PLAN especifica que **W0b** (test
harness) y **W13** (E2E crash matrix) usan **crash por subprocess/hard-kill** (`sys.executable`
+ `os._exit`/`SIGKILL`). La regla **I-3** del repo prohíbe `subprocess` en `tests/**`. Si
W0b/W13 se implementan con `subprocess` dentro de `tests/`, chocarán con ese guard. W0a **no**
lo resuelve (no es su alcance); se eleva como finding para la revisión del PLAN antes de W0b.
Opciones a decidir fuera de W0a: (a) ubicar el harness de subprocess fuera de `tests/**`
(la regla audita `tests/**`), o (b) registrar una excepción explícita y revisada en la
allowlist del auditor I-3, o (c) cambiar el mecanismo de crash. **No se decide en W0a.**

## 11. Artefacto W0a (test)

- `tests/test_r1_05_baseline.py` (nuevo).
- SHA-256: `ea76965ce5b80011ada3a0c1f80a316eb5f7410391fc8df8ffa3cd889c162f8e`.
- Sólo lectura/aserción; in-process; sin `subprocess`; sin marcadores nuevos
  (`--strict-markers` activo); no toca `./storage`.

## 12. Configuración verificada (sólo lectura)

- `pytest`: `testpaths=["tests"]`, `pythonpath=["."]`, `addopts="-ra --strict-markers"`,
  **`filterwarnings=["error"]`** (activo; un warning nuevo es rojo).
- `ruff`: `line-length=100`, `select=[E,F,W,I,UP,B,C4,SIM]`, `ignore=[E501]`.
- `mypy`: `python_version=3.11`, `strict_optional=true`, `warn_unused_ignores=true`,
  `ignore_missing_imports=true`.
- `make check` = `lint test check-config check-regresion` (sin `format`).

## 13. Desviaciones respecto a la baseline aprobada

- **Ninguna funcional.** Delta de suite: `+16` tests (todos de W0a). Cero cambios productivos.
- Precondición del PLAN "HEAD `b19521e`": el HEAD real es `8861600`, **dos commits
  documentales/evidence después** de `b19521e` (`0a8f66b` PLAN + `8861600` evidence), **sin
  ningún cambio de producto** (`git diff b19521e..HEAD -- src/ doc/specs/ tests/ config/
  scripts/` → vacío). La precondición se cumple en sustancia: el árbol de producto es
  idéntico al de `b19521e`.

## 14. Critical / Moderate

- **0 Critical / 0 Moderate** en W0a.
- **1 hallazgo de PLAN (no de W0a)** reportado en §10: conflicto potencial entre el mecanismo
  de subprocess de W0b/W13 y la regla I-3 del repo. Queda para decisión antes de W0b.

## 15. Verdict W0a

- HEAD exacto: **sí**.
- Tracked tree limpio: **sí** (0 modificaciones).
- Untracked preservados: **sí** (129, sin tocar).
- Baseline reproducida: **sí** (`pytest -q` 2051 passed; gates ruff/mypy/perfil/linea_base verdes).
- Ninguna feature implementada: **sí** (sólo el test de baseline).
- Ningún archivo productivo cambiado: **sí**.
- Kernel / PLAN / SPEC intactos: **sí**.

**W0a CONFORME.**
