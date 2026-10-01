# BASELINE R1-05 · W13 — END-TO-END CRASH MATRIX

> Medido **antes** de tocar nada, en sesión fresca de implementación.
> Fecha de baseline: HEAD `679b9b3` (W12 cerrada y commiteada).

## 0. Identidad del árbol

| aspecto | valor medido |
|---|---|
| `git rev-parse HEAD` | `679b9b3f554174033d16ec27f756c10ad5884860` (`679b9b3`) |
| `git status --short` (staged) | 0 ficheros staged (`git diff --cached --stat` vacío) |
| `git diff --check` | sin salida (sin whitespace errors) |
| `git diff --cached --stat` | vacío |
| HEAD esperado por el encargo | `679b9b3` → **coincide** |

Historia inmediata verificada:

```
679b9b3 docs: registra el cierre de R1-05 W12
18802a5 feat: blinda los escapes estructurales de R1-05 W12
13a82da docs: registra el cierre de R1-05 W11
```

## 1. Entorno

| aspecto | valor |
|---|---|
| conda env | `rpg` |
| intérprete | `~/miniconda3/envs/rpg/bin/python` |
| versión | Python 3.11.x |

## 2. Resultado de la suite (baseline)

```
pytest -q
3192 passed in 222.12s (0:03:42)
```

## 3. Resultado de calidad (baseline)

| comando | resultado |
|---|---|
| `ruff check src tests scripts` | `All checks passed!` |
| `ruff format --check src tests scripts` | `296 files already formatted` |
| `mypy src/dm_agent` | `Success: no issues found in 90 source files` |
| `python scripts/check_linea_base.py` | `✓ contrato de regresión válido` |
| `python scripts/check_perfil.py` | `✓ configuración válida` |

## 4. Conclusión

Baseline **verde** y **sin regresión de partida**. HEAD == `679b9b3`, 0 staged, 3192
passed. El techo contra el que se medirá W13 es `3192 passed`; cualquier delta se
reportará explícitamente (no se rebaselínea sin mandato).
