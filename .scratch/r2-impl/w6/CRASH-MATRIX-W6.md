# CRASH-MATRIX-W6 — coherencia escena/capítulo en crash/recovery

> **Evidence artifact.** Base `32aac59e6927741456eae4e861895a4f9d207d66`.
> W6 **reutiliza** la física R1-05; no reinventa recovery. La novedad es que el par
> (escena, capítulo) se publica junto en el COMMIT y la admisión fail-closed impide un par
> mixto.

## 1 — Matriz M1.4

| # | estado físico | esperado | cobertura |
|---|---|---|---|
| A | crash antes de APPLIED | `M` predecesor con escena/capítulo **viejos coherentes** | `test_scene_durable_ownership.py` (subop INTENT no avanza `escena_target`); `test_e2e_crash_matrix.py` |
| B | APPLIED pero `M` antiguo | recovery publica escena/capítulo **nuevos coherentes** | `test_crash_tras_apply_antes_de_commit_recovery_m_escena`; `test_e2e_r1_06.py` |
| C | `M` nuevo durable, ancla stale | física R1-05: `M` nuevo manda; coherente | `test_ancla_commit.py`, `test_conformance_r1_05.py` |
| D | restart | un solo estado, **nunca mix** | `test_arranque_crash.py`, `test_arranque_producto_e2e.py` |

## 2 — Por qué no puede haber mix

- `recomponer_target` deriva `escena_nueva` y `capitulo_nuevo` del **mismo** conjunto de
  subops APPLIED (`_subops_escena_applied`) y del mismo efecto de mayor `effect_seq`.
- El guard M1.6 aborta (`ErrorTargetIncoherente`) si `escena_nueva != ""` y
  `capitulo_nuevo == ""`.
- La admisión (`arranque.admitir_unidad`) verifica `I-M1` y devuelve `RECOVERY_REQUIRED` ante
  divergencia, sin admitir el par mixto.

## 3 — Resultado

Los suites R1-05/R1-06 de crash (producer/commit/coordinador/e2e/arranque) siguen verdes con
la guarda de coherencia activa: **A/B/C/D coherentes**, sin par mixto. La guarda nueva no
cambia la física ni el orden de publicación.
