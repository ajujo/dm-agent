# VERIFICACIÓN — F-W14-02 SCENE DURABILITY (regenerada post-reboot)

> Documento **NO normativo**. Resultados **reejecutados** tras el reboot sobre el worktree
> persistente de recuperación. No se copia ningún resultado antiguo.
> C1 = `ccd2e4e150aeb6f4bac0738c1f12f7fb58f56cbd`
> Worktree = `$HOME/Lab/Worktrees/dm-agent-r1-05-fw14-02-recovery`
> Base = `8700ce588e50ba91bec60d9608ece119c34c9b0f`

---

## 1. Aislamiento de la sonda

La instalación editable de `dm_agent` apunta a `~/Lab/Workspace/dm-agent`. Para no probar el árbol
equivocado (AGENTS §4.1), todos los comandos se ejecutaron desde el worktree con:

```bash
export PYTHONPATH="$PWD/src"
python -c "import dm_agent; print(dm_agent.__file__)"
# → .../dm-agent-r1-05-fw14-02-recovery/src/dm_agent/__init__.py
```

## 2. Identidad byte-exacta del artefacto

```
git hash-object src/dm_agent/estado/coordinador.py
  → e1af70aab7f742ea94477d7505dd3b868060746b   (blob rescatado)
git hash-object tests/test_scene_durable_ownership.py
  → 4e9bd79a7bb307975f687fb1eb137a609aa5b004   (blob rescatado)
```

`git diff --name-status 8700ce5 HEAD`:

```
M	src/dm_agent/estado/coordinador.py
A	tests/test_scene_durable_ownership.py
```

## 3. Owner tests

```
pytest tests/test_scene_durable_ownership.py -q   → 6 passed (0.28 s)
```

## 4. Gates focales (reejecutados)

| gate | comando | resultado |
|---|---|---|
| W13 | `pytest tests/test_e2e_crash_matrix.py -q` | **22 passed** |
| W12 | `pytest tests/test_auditoria_guards_r1_05.py tests/test_auditoria_rutas_mutacion.py -q` | **95 passed** |
| W11 | `pytest tests/test_arranque_precedencia.py tests/test_bootstrap.py tests/test_bootstrap_abort.py tests/test_arranque_producto_e2e.py tests/test_arranque_crash.py -q` | **49 passed** |
| W10 | `pytest tests/test_bitacora_proyeccion.py tests/test_bitacora_crash.py -q` | **49 passed** |
| W9 (focal canónico, 6 ficheros) | `pytest tests/test_bucle_producto_e2e.py tests/test_bucle_reanudacion.py tests/test_w9_cierre_final.py tests/test_w9_appends_diferidos.py tests/test_w9_planificadores_append_llm.py tests/test_w9_tool_coverage.py -q` | **58 passed** |
| W9 (owner set amplio) | `pytest tests/test_bucle_*.py tests/test_w9_*.py -q` | **92 passed** |
| W0b | `pytest tests/test_r1_05_harness_selfcheck.py -q` | **15 passed** |

Nota: el "owner set" amplio de W9 no tiene una definición única en la historia; se reporta el focal
canónico de W12 (**58**) y el conjunto `test_bucle_* + test_w9_*` (**92**). Ambos reales.

## 5. Quality

| gate | comando | resultado |
|---|---|---|
| lint | `ruff check src tests scripts` | `All checks passed!` |
| formato | `ruff format --check src tests scripts` | `299 files already formatted` |
| tipos | `mypy src/dm_agent` | `Success: no issues found in 90 source files` |
| regresión | `python scripts/check_linea_base.py` | `✓ contrato de regresión válido` (sin re-anclar) |
| perfil | `python scripts/check_perfil.py` | `✓ configuración válida` |

## 6. Full suite

```
python -m pytest -q   → 3220 passed in 243.27s (0:04:03)
```

**3220 = baseline 3214 (HEAD `8700ce5`) + 6 owner tests de F-W14-02.** Coincide exactamente con lo
esperado. No se rebaselínea (`check_linea_base` verde).

## 7. Diff de fronteras

```
git diff --stat 8700ce5 HEAD -- doc/specs/   → (vacío)   KERNEL DIFF = 0
git diff --stat 8700ce5 HEAD -- doc/plans/   → (vacío)   PLAN DIFF   = 0
```

**KERNEL DIFF = 0 · PLAN DIFF = 0.** Sin goalpost shift.

## 8. Estado

```
git rev-parse HEAD        → ccd2e4e150aeb6f4bac0738c1f12f7fb58f56cbd
git status --short        → 0 staged; evidencia F-W14-02 sin commit
git diff --cached --stat  → (vacío)
```

**C2 NO creado.** No se stageó evidence. Próximo paso: **repetir Sol Product Closure** sobre este
worktree persistente.
