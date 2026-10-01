# MATRIZ E2E ACUMULATIVA R1-05 · W13 — CRASH / RECOVERY

> Cubre **cada** familia exigida por PLAN §W13 y cada cláusula de NK14 que W13 verifica.
> `kernel` = cláusula normativa; `wave owner` = wave que introdujo la frontera; la
> columna `recovery` distingue **producto** (borde `SesionInteractiva`) de **fixture**.

Comando focal: `pytest tests/test_e2e_crash_matrix.py -q` → **22 passed**.
Resultado global: **todos GREEN** (ver `VERIFICACION-W13-CRASH-MATRIX.md`).

## 1. Tabla de cobertura

| ID | kernel | wave owner | unit type | physical effect | crash point | classification | recovery | oracle exactly-once | test id | resultado |
|---|---|---|---|---|---|---|---|---|---|---|
| **W13-N1** | NK14 APPEND / K-A.3 K3 / A6 | W6 | `NORMAL` PREPARANDO | `S.user` INTENT sin bytes | antes del efecto físico | `NOT_APPLIED` | producto: replay por bytes + continúa LLM + COMMIT | 1 `user` + 1 `assistant` por unidad; `M.turno` +2; 2 commits | `...::test_w13_n1_normal_s_pre_effect` | GREEN |
| **W13-N2** | NK7.3 / NK6.2 / A57 | W6 | `NORMAL` PRODUCIENDO | `S.user` físico exacto, `U` INTENT | tras efecto, antes de `APPLIED` | `APPLIED` (prueba manda) | producto: `APPLIED`+frontera en 1 escritura | `S` con `user` **una** vez; frontera = `sha256(S)` | `...::test_w13_n2_normal_s_post_effect` | GREEN |
| **W13-N3** | NK8.3bis / A37 | W9 | `NORMAL` PRODUCIENDO | `S.user` APPLIED, sin assistant | tras `APPLIED`, antes del LLM | `APPLIED` | producto: **nueva inferencia** (no replay) | `hola` ×1; `recuperado` ×1; assistant interrumpido ×0 | `...::test_w13_n3_normal_s_applied` | GREEN |
| **W13-N4** | NK6.4 / NK9.4 / A10 | W5 | `NORMAL` COMPLETA (PREPARE) | `S.user`+`S.assistant` APPLIED | antes de `commit_unidad` | todos `APPLIED` | producto: `PREPARE`+COMMIT | 1 commit; `listo` ×1; `U` eliminada | `...::test_w13_n4_normal_pre_commit` | GREEN |
| **W13-N5** | NK9.4/NK14 COMMIT / A9 | W5 | `NORMAL` COMPLETA | `U` `CLASE-B`, `M` predecesor | antes del `os.replace` de `M` | `PREDECESSOR` | producto: **1** despacho con el evento persistido | ids de commit únicos; `M.turno`=2; `M.evento_confirmado_id ∈ E` | `...::test_w13_n5_normal_commit_before_m` | GREEN |
| **W13-N6** | NK9.4/NK14 COMMIT / H15 | W5 | `NORMAL` COMPLETA | `M == TARGET`, `C.id ∉ E` | tras `os.replace` de `M`, antes de `C` | `COMMIT_PENDIENTE` | producto: R0-03 apenda el **mismo** evento | ids únicos; `M.evento_confirmado_id ∈ E` | `...::test_w13_n6_normal_commit_after_m` | GREEN |
| **W13-N7** | NK9.7/NK13 / A9 | W5 | `NORMAL` COMPLETA | `M == TARGET`, `C` durable, `U` presente | tras `fsync` de `C`, antes de `unlink U` | `TARGET` | producto: verificar + `unlink U` | prefijo `E` idéntico (0 re-despacho); `U` ausente; `M.turno`=2 | `...::test_w13_n7_normal_commit_after_c` | GREEN |
| **W13-T1** | NK4.7-bis/N38 / A51 | W9 | `NORMAL`+`TOOL` (1 tool) | batch+plan durables, 0 efecto físico | antes de `ejecutar_invocacion` | plan durable | producto: materializa plan por `effect_seq`, **0 LLM** | 1 `tool_call`; 1 `tool_result`; 1 mutación `N` | `...::test_w13_t1_tool_plan_pre_apply` | GREEN |
| **W13-T2** | NK4.7-bis/A60 / K14/H7 | W9 | `NORMAL`+`TOOL` (1 tool) | dominio APPLIED, result pendiente | antes de inscribir `S.tool_result` | dominio `APPLIED` | producto: result **pre-sellado** desde el plan, **0 rerun** | 1 `tool_result`; mutación `N` ×1 (no duplica) | `...::test_w13_t2_tool_domain_applied_result_pending` | GREEN |
| **W13-T3** | NK4.7-bis/A59 / H6 | W9 | `NORMAL`+`TOOL` (2 tools) | T0 APPLIED, T1 sin plan | antes de la 2.ª invocación | batch durable fija orden | producto: reanuda T1 desde el batch, **0 LLM** | 2 `tool_call`; 2 `tool_result`; 2 mutaciones `N`; orden T0<T1 | `...::test_w13_t3_tool_two_calls` | GREEN |
| **W13-T4** | NK4.7-bis/NK8.4 / A51 | W9 | `TOOL` directa (`/tool`) | batch+plan durables, 0 efecto físico | antes de `ejecutar_invocacion` | plan durable | producto: resuelve el batch, **0 LLM** de invocación | 1 `tool_call`; 1 `tool_result`; 1 mutación `N`; `U` eliminada | `...::test_w13_t4_tool_unit_directo` | GREEN |
| **W13-B1** | NK11.3/NK14 CREATE / A47 | W11 | `CONTROL_BOOTSTRAP` | CREATE INTENT, target ausente | antes del efecto físico | `NOT_APPLIED` | producto: `RECUPERAR_BOOTSTRAP` + PREPARE + COMMIT | 1 sesión; `M` v2; `U` eliminada; 1 commit; 3.er arranque idempotente | `...::test_w13_b_bootstrap_crash_recovery[pre_effect]` | GREEN |
| **W13-B2** | NK11.3/NK7.4 / A48 | W11 | `CONTROL_BOOTSTRAP` | cabecera física completa | tras crear, antes de `APPLIED` | `APPLIED` | producto: adjudica + frontera + COMMIT | 0 recreación; `M.sesion_id` = id planificado; 1 sesión | `...::test_w13_b_bootstrap_crash_recovery[post_effect]` | GREEN |
| **W13-B3** | NK11.3/NK14 PREPARE / A48 | W11 | `CONTROL_BOOTSTRAP` | `U` COMPLETA, `M` ausente | antes de publicar `M` | todos `APPLIED` | producto: PREPARE + COMMIT | 1 `M`; 1 commit; `U` eliminada | `...::test_w13_b_bootstrap_crash_recovery[pre_commit]` | GREEN |
| **W13-B4** | NK11.3/A43/A50 | W11 | bootstrap por campaña | A con sesión válida; B fresca | (sin crash, E2E) | clase A | producto: bootstrap de B legal | A byte-idéntica; B 1 sesión; turno B commit | `...::test_w13_b4_bootstrap_otra_campana_existente` | GREEN |
| **W13-F1** | NK1.3 r.1-bis / A45/A55 | W4/W11 | storage con prefijo confirmado | 1 byte sustituido (igual longitud) | fixture | `FAIL CLOSED` | producto: `RECOVERY_REQUIRED`, cero escrituras | `M`/bytes intactos; sin `U` | `...::test_w13_f1_corrupted_prefix_fail_closed` | GREEN |
| **W13-F2** | NK11.4-bis B / A46/A58 | W3/W6/W9 | `NORMAL` con `S.user` INTENT | cola extra no atribuible | fixture | `UNDECIDABLE` | producto (REPL): fail-closed recuperable | 0 append/truncado; `M`/`U`/`E` intactos | `...::test_w13_f2_unexplained_tail_fail_closed` | GREEN |
| **W13-F3** | NK11.6/A33/A43 | W11 | cross-campaign | crash A + arranque B | crash real + E2E | — | producto: B bootstrapea; A **no** se recupera | `U`/bytes/`M` de A intactos; B independiente | `...::test_w13_f3_cross_campaign_no_contamination` | GREEN |
| **W13-F4** | NK13 / A22/A42 | W4 | `TOOL` `CLASE-A` con testigo | residuo `NOT_APPLIED` no replayable | fixture | `CLEAN_ABORT` | aborto limpio: `unlink U`; **sin** COMMIT | `U` eliminada; `E` intacto; `NORMAL` fuera del set ⇒ `RECOVERY_REQUIRED` | `...::test_w13_f4_clean_abort_unlinks_pending` | GREEN |
| **W13-BIT1** | NK8.4bis/A35 | W10/W11 | proyección `bitacora.md` | `N` confirmado tras recovery | bitácora ausente | — | escalón 8: regenera **solo** desde verdad confirmada | bytes deterministas (regenerar = idéntico); no decide recovery | `...::test_w13_bit1_bitacora_projection_after_recovery` | GREEN |
| **W13-R1** | NK9.7/A49 | W13 | restart productivo | recovery ya convergida | (RUN 3 sin crash) | — | producto: idempotente | 0 replay/commit/append/bootstrap extra; bytes idénticos | `...::test_w13_r1_second_restart_idempotente[normal]` / `[tool]` | GREEN |

## 2. Equivalence classes (por qué no hay explosión cartesiana)

| clase | filas que la representan | justificación literal |
|---|---|---|
| **APPEND replayable (S/N)** | N1, N2 (S) | Las cuatro familias APPEND comparten el mismo productor/validador (NK6.1/NK5.1 FORMA A; K-A.1 filas 12/15/19). N produce exactamente el mismo camino (`preparar_n` vs `preparar_s_user`). |
| **APPEND no replayable / residuo 104** | F4 | `RESIDUE104_ALLOWED_WRITERS = ∅` (NK1.11-bis); F4 cubre el predicado de aborto limpio con la única clase elegible (`TOOL`/`CONTROL_CIERRE`). |
| **EVENT_BACKED (E)** | N1/N5 (ancla) + W13 no añade fila | NK14 fila «estado confirmado de `E`» ya está cubierta por W5/W11 (M-before-C/after-C); W13 la compone vía N5/N6/N7 sobre el commit canónico. |
| **CREATE (CONTROL_NUEVA/BOOTSTRAP)** | B1–B3 (bootstrap) | NK11.4-ter es UNA máquina para ambas clases; el bootstrap es el caso que crea `M` (el único con `M` ausente). |
| **CONTROL_CIERRE** | N1–N7 + B (composición) | Sus efectos son 2 × `APPEND_BACKED N` + COMMIT; mismas fronteras que N2/N7 (K-A.1 fila 21/22). No introduce productor ni validador nuevos. |
| **0 / 1 / 2+ tools** | N1–N7 (0), T1/T2/T4 (1), T3 (2) | NK4.7-bis/A59: el batch append-only fija orden; 2+ es la arista nueva, representada por T3. T4 cubre la unidad `TOOL` directa (`/tool`, NK8.4). |
| **COMMIT windows** | N5/N6/N7 | W5 ya cubre `antes_m`/`despues_m`/`despues_c` a nivel coordinador; W13 los **compone** con el borde productivo. |

## 3. Cobertura de cláusulas W13 (cero cláusula sin fila)

PLAN §W13 lista 14 familias; todas tienen fila:

| familia PLAN | fila(s) |
|---|---|
| NORMAL en cada fase | N1, N2, N3, N4 |
| exact physical APPEND then crash | N2 |
| CREATE | B1, B2, B3 |
| dos tool calls | T3 |
| domain mutation/result pending | T2 |
| PREPARE | N4, N5 |
| M-before-C | N6 |
| after-C | N7 |
| TARGET-before-unlink | N7 |
| cross-campaign rejection | F3, B4 |
| corrupted prefix | F1 |
| unexplained tail | F2 |
| clean-abort | F4 |
| bootstrap con otra campaña existente | B4 |

Invariantes del kernel citadas por PLAN W13: NK14 (N1-N7, B1-B3, BIT1), N10
(recovery única: cada fila una acción), N15/N16 (BEGIN/validación: cubiertas por la
admisión en cada recovery), N25 (`INVALID` vs recuperable: F4), N31 (`atribuir_tail`:
F2), N37/N38 (`ConfirmedEventAnchor`/`APPLIED`+frontera: N2/N5-N7), NK13 (F4). I-3
preservada (0 `subprocess` en `tests/**`; harness consumido por import).
