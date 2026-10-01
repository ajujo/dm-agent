# BASELINE W14 — R1-05 CONFORMANCE / DOCS (evidencia reproducible)

> **Documento NO normativo.** Evidencia de la wave **W14** del PLAN aprobado
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`.
> Autoridad normativa ÚNICA: `doc/specs/2026-09-22-r1-05-kernel-normativo.md`.
> SPEC v9 HISTORICAL / NON-NORMATIVE: no usada.

---

## 1. Timestamp y HEAD de partida

- HEAD de partida (esperado por sesión y confirmado): **`8700ce588e50ba91bec60d9608ece119c34c9b0f`**
  (`docs: registra el cierre de R1-05 W13`).
- `git log --oneline -25` verificado: historia inmediata = `8700ce5 → 032eafe → 679b9b3 → 18802a5 → …`
  (18/19 waves cerradas; W14 no existía).

## 2. Entorno

- Entorno conda autoritativo: **`rpg`** (`~/miniconda3/envs/rpg`).
- `python --version` → **3.11.14**.
- `pytest` → 9.1.0; `pydantic` → 2.13.4. `dm_agent` instalado editable en
  `/home/ajujo/Lab/Workspace/dm-agent/src/dm_agent/__init__.py`.
- Nota: el shell de la sesión arrancó en conda `base` (Python 3.13.9); **toda** la evidencia
  autoritativa de W14 se re-ejecutó con los binarios de `rpg` (ver §4).

## 3. Estado del árbol (preflight)

| comando | resultado |
|---|---|
| `git rev-parse HEAD` | `8700ce588e50ba91bec60d9608ece119c34c9b0f` |
| `git status --short` | 0 tracked modificados; untracked preexistentes preservados (`.claude/`, `.qwen/`, `.scratch/*` históricos, `scripts/_regreso/diferencial.py.bak-unicode`, `context.md`, `gauntlet-overrides.md`, `review-*.md`, …) |
| `git diff --stat` | vacío (0 cambios tracked) |
| `git diff --cached --stat` | vacío (0 staged) |
| `git diff --check` | sin errores de whitespace |

## 4. Gates ejecutados en `rpg` (invocaciones exactas)

| gate | comando | exit | resultado |
|---|---|---|---|
| suite | `python -m pytest -q` | 0 | **3214 passed** en 240.61 s |
| lint | `ruff check src tests scripts` | 0 | `All checks passed!` |
| formato | `ruff format --check src tests scripts` | 0 | `298 files already formatted` |
| tipos | `mypy src/dm_agent` | 0 | `Success: no issues found in 90 source files` |
| regresión | `python scripts/check_linea_base.py` | 0 | `✓ contrato de regresión válido` (sin re-anclar) |
| perfil | `python scripts/check_perfil.py` | 0 | `✓ configuración válida` |

**Comparación con la expectativa de sesión:** esperado `3214 passed` → **coincide exactamente**.
Calidad: verde.

## 4-bis. Gates post-W14 (tras crear el artefacto de conformidad)

| gate | comando | resultado |
|---|---|---|
| suite | `python -m pytest -q` | **3342 passed** (`3214` baseline + `128` de `test_conformance_r1_05.py`) en 242.25 s |
| lint | `ruff check src tests scripts` | `All checks passed!` |
| formato | `ruff format --check src tests scripts` | `299 files already formatted` (el fichero nuevo se formateó antes de re-verificar) |
| tipos | `mypy src/dm_agent` | `Success: no issues found in 90 source files` |
| regresión | `python scripts/check_linea_base.py` | `✓ contrato de regresión válido` |
| perfil | `python scripts/check_perfil.py` | `✓ configuración válida` |
| conformidad | `pytest tests/test_conformance_r1_05.py -q` | **128 passed** |

## 5. Baseline de R1-05

- Baseline congelado en W0a (`BASELINE-R1-05-W0a.md`): `2051 passed` en HEAD `8861600`
  (Python 3.11.14, rpg).
- Baseline al cierre W13: 3214 passed. Delta acumulado `+1163` tests, atribuible a las waves
  W0a-W13 (94 ficheros de test nuevos + ampliaciones), sin rebaseline de
  `tests/_regreso/linea_base.jsonl` (ver `AUDITORIA-HISTORIA-R1-05.md` §6).

## 6. Untracked preexistentes (NO tocados)

`scripts/_regreso/diferencial.py.bak-unicode` y el resto de untracked ajenos se preservan
íntegros y **no** se incorporan a W14 (prompt §56).
