# VERIFICACIÓN R1-05 · W13 — MATRIZ E2E DE CRASH / RECOVERY

> Evidencia de ejecución de W13 sobre HEAD `679b9b3` (W12 cerrada). Sin commit.
> Artefactos: `MAPA-NORMATIVO-W13.md`, `BASELINE-W13.md`, `MATRIZ-E2E-W13.md`, este fichero.

## 1. Resumen ejecutivo

R1-05 W13 **MATRIZ E2E DE CRASH IMPLEMENTADA Y VERDE**, pendiente de closure review
(Sol). La matriz es **acumulativa**: compone el borde productivo real
(`SesionInteractiva` → `TurnoDurable` → `CoordinadorUnidad` → writers reales) con
hard-kill real de proceso hijo, y demuestra exactly-once físicamente.

| magnitud | valor |
|---|---|
| filas de matriz | **21** (22 nodos de test) |
| filas con **hard-kill real** (`SIGKILL`) | **14** (N1-N7, T1-T4, B1-B3) |
| filas con recovery **productivo** | **14** (N1-N7, T1-T4, B1-B3) |
| filas `UNDECIDABLE`/fail-closed | **3** (F1, F2, F3) |
| filas multi-tool | **1** (T3) |
| commit windows (M-before-C / after-C / TARGET) | **3** (N5, N6, N7) |
| filas bootstrap | **4** (B1, B2, B3, B4) + idempotencia |
| filas second-restart | **3** (B1-B3) + 2 (R1 normal/tool) |
| cambios en `src/` | **0** |
| nuevos ficheros | `scripts/r1_05/escenarios_w13.py`, `tests/test_e2e_crash_matrix.py` |

## 2. Focal W13 (verde)

```
pytest tests/test_e2e_crash_matrix.py -q
22 passed
```

Detalle (todos GREEN, cada uno con oracle físico):

| test | verifica |
|---|---|
| `test_w13_n1_normal_s_pre_effect` | INTENT sin efecto ⇒ `NOT_APPLIED` ⇒ replay exacto, 1 `user`, 1 commit |
| `test_w13_n2_normal_s_post_effect` | efecto físico + `U` stale ⇒ `APPLIED` sin segundo append |
| `test_w13_n3_normal_s_applied` | `S.user` APPLIED ⇒ nueva inferencia (no replay), assistant ×1 |
| `test_w13_n4_normal_pre_commit` | COMPLETA ⇒ PREPARE+COMMIT, assistant ×1 |
| `test_w13_n5_normal_commit_before_m` | `PREDECESSOR` ⇒ 1 despacho, ids de commit únicos |
| `test_w13_n6_normal_commit_after_m` | `COMMIT_PENDIENTE` ⇒ mismo evento, ids únicos |
| `test_w13_n7_normal_commit_after_c` | `TARGET` ⇒ `unlink U`, `E` previo idéntico |
| `test_w13_t1_tool_plan_pre_apply` | plan durable ⇒ materializa sin LLM, 1 `tool_call`+`tool_result` |
| `test_w13_t2_tool_domain_applied_result_pending` | dominio APPLIED ⇒ result pre-sellado, 0 rerun |
| `test_w13_t3_tool_two_calls` | 2 tools ⇒ T0 no duplica, T1 resuelto, orden T0<T1 |
| `test_w13_t4_tool_unit_directo` | unidad `TOOL` (`/tool`) ⇒ plan durable, 1 `tool_call`+`tool_result`, 0 rerun |
| `test_w13_b_bootstrap_crash_recovery[pre_effect/post_effect/pre_commit]` | bootstrap ⇒ 1 sesión, `M` v2, `U` eliminada, 3.er arranque idempotente |
| `test_w13_b4_bootstrap_otra_campana_existente` | bootstrap por campaña: A intacta, B legal |
| `test_w13_f1_corrupted_prefix_fail_closed` | prefijo sustituido ⇒ FAIL CLOSED, 0 escrituras |
| `test_w13_f2_unexplained_tail_fail_closed` | cola no atribuible ⇒ `RECOVERY_REQUIRED`, 0 escrituras |
| `test_w13_f3_cross_campaign_no_contamination` | `U` de A no contamina B; A intacta |
| `test_w13_f4_clean_abort_unlinks_pending` | aborto limpio `unlink U`; `NORMAL` fuera del set falla cerrado |
| `test_w13_bit1_bitacora_projection_after_recovery` | bitácora regenerada determinista; no decide recovery |
| `test_w13_r1_second_restart_idempotente[normal/tool]` | RUN 3: 0 replay/commit/append/bootstrap extra |

**Autenticidad del kill**: en cada fila hard-kill se aserta `ready_alcanzado is True`,
`rc == -SIGKILL (-9)` y `resultado.matado_por_sigkill is True` (helper `_crash`). El
hijo no hace cleanup cooperativo: el escenario bloquea en `ctx.ready()` y el padre mata.

## 3. Sensibilidad (oracles load-bearing)

Ejecutado en **copia aislada** `/tmp/w13sens` (`cp -a` de `src/ tests/ scripts/`; nunca
el repo real). Baseline de la copia: `21 passed`.

| sonda | mutación | test objetivo | resultado esperado | resultado real |
|---|---|---|---|---|
| **S1** | `_recuperar_pendiente`: `return` inmediato (omite recovery) | N1, N3, T1, T2, BIT1 | **RED** | **5 failed** ✔ |
| **S2** | `_recuperar_pendiente`: omite el bucle `recover_effect` (skip replay) | N1 | **RED** | **1 failed** ✔ |
| **S3** | `escenarios_w13`: `ctx.ready()` → no-op (sin bloqueo/hard-kill real) | N1, N2 | **RED** | **2 failed** ✔ |

Interpretación: los oracles **no** son tautológicos. Quitar la recovery, saltarse el
replay o usar un kill blando ponen la matriz en rojo. Un doble append o un commit doble
quedan cubiertos por los contadores exactos (`user`×1, ids de commit únicos, `E` previo
idéntico) y por S1/S2.

## 4. No regresión — focales de waves reutilizadas

| focal | comando | esperado | medido |
|---|---|---|---|
| W13 | `pytest tests/test_e2e_crash_matrix.py -q` | 22 | **22 passed** ✔ |
| W12 | `pytest tests/test_auditoria_rutas_mutacion.py tests/test_auditoria_guards_r1_05.py -q` | 95 | **95 passed** ✔ |
| W11 | `pytest test_arranque_precedencia test_bootstrap test_bootstrap_abort test_arranque_producto_e2e test_arranque_crash -q` | 49 | **49 passed** ✔ |
| W10 | `pytest test_bitacora_proyeccion test_bitacora_crash -q` | 49 | **49 passed** ✔ |
| W9 | 6 ficheros (`bucle_producto_e2e`, `bucle_reanudacion`, `w9_cierre_final`, `w9_appends_diferidos`, `w9_planificadores_append_llm`, `w9_tool_coverage`) | 58 | **58 passed** ✔ |
| W0b | `pytest tests/test_r1_05_harness_selfcheck.py -q` | 15 | **15 passed** ✔ |

W11/W10/W9 **intactas** (0 cambios en `src/`; W12 guards G-W12-1..5 activos, focal
95/95).

## 5. Calidad completa

| comando | resultado |
|---|---|
| `ruff check src tests scripts` | `All checks passed!` |
| `ruff format --check src tests scripts` | `298 files already formatted` |
| `mypy src/dm_agent` | `Success: no issues found in 90 source files` |
| `python scripts/check_linea_base.py` | `✓ contrato de regresión válido` |
| `python scripts/check_perfil.py` | `✓ configuración válida` |
| `pytest -q` | ver §6 |

## 6. Suite completa

Baseline W12: `3192 passed`. W13 añade **22** tests (matriz) y **0** regresiones:

```
pytest -q
3214 passed
```

Delta `+22` = exactamente los nodos de `tests/test_e2e_crash_matrix.py`. **No se
rebaselínea.**

## 7. Cumplimiento de restricciones

| restricción | estado |
|---|---|
| W13 no diseña arquitectura durable nueva | ✔ (0 cambios en `src/`) |
| reutiliza el harness de W0b | ✔ (`scripts/r1_05/crash_harness.py` por import) |
| 0 `subprocess` en `tests/**` (I-3) | ✔ (`scripts/_regreso/supresion.py` verde; orquestación en `scripts/`) |
| hard-kill real (no mock/raise/SystemExit) | ✔ (SIGKILL, `returncode == -9`) |
| crash point determinista (sin `sleep`) | ✔ (envoltura semántica + `ctx.ready()` bloqueante) |
| recovery por borde productivo | ✔ (N/T/B vía `SesionInteractiva`) |
| second restart idempotente | ✔ (R1 + bootstrap) |
| bitácora = proyección, no autoridad | ✔ (BIT1) |
| W12 guards activos, sin monkeypatch para saltarlos | ✔ |
| R1-06 intacto (sin migración legacy) | ✔ |
| W14 no iniciado | ✔ |
| git: HEAD `679b9b3`, 0 staged, sin commit | ✔ (ver §8) |

## 8. Estado git

```
git rev-parse HEAD   → 679b9b3f554174033d16ec27f756c10ad5884860
git diff --cached --stat → (vacío, 0 staged)
git diff --stat      → (vacío, W13 es test-only + scratch no versionado)
```

W13 **no commitea**: queda pendiente de closure review (GPT-5.6 Sol).
