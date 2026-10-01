# MAPA NORMATIVO R1-05 · W13 — MATRIZ E2E ACUMULATIVA DE CRASH / RECOVERY

> Extracción **literal** del contrato de W13 desde
> `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK) y
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (PLAN §W13).
> Producido **ANTES** del código (regla principal del dispatch W13).
> HEAD de partida: `679b9b3` (W12 cerrada y congelada). Baseline: `pytest -q` → 3192 passed.
>
> W13 **no** diseña arquitectura durable nueva: demuestra con matriz E2E acumulativa y
> hard-kill real que lo ya integrado (W4-W12) converge ante crash. No inventa filas: cada
> fila cita su cláusula. Si una fila no puede derivarse, se marca **HARD STOP**.

---

## 0. Fuente literal del contrato W13

### 0.1 PLAN §W13 (cita literal)

> **### W13 — END-TO-END CRASH MATRIX**
>
> **Objetivo.** Matriz end-to-end de crash con proceso real/hard-kill, cubriendo las filas de NK14.
> Sin mocks donde el filesystem real sea la propiedad bajo test. **Reutiliza el MISMO harness externo
> de W0b** (`scripts/r1_05/crash_harness.py`): **no** se crea un segundo harness, y los tests de
> `tests/**` **no** usan `subprocess` directo (I-3 intacta).
>
> **Precondiciones.** W12.
>
> **Ficheros previstos.**
> - `tests/test_e2e_crash_matrix.py` (nuevo): matriz mínima exigida por el kernel y el encargo:
>   NORMAL en cada fase; **exact physical APPEND then crash**; CREATE; dos tool calls; domain
>   mutation/result pending; PREPARE; M-before-C; after-C; TARGET-before-unlink; cross-campaign
>   rejection; corrupted prefix; unexplained tail; clean-abort; bootstrap con otra campaña existente.
>   Consume `scripts.r1_05.crash_harness` por import.
>
> **Cambios productivos.** Ninguno (sólo tests).
>
> **Cambios de tests.** Sí, la matriz.
>
> **Invariantes del kernel implementadas.** Verifica NK14 completo, N10, N15, N16, N25, N31, N37, N38,
> NK13. **Preserva I-3.**
>
> **Crash windows introducidas.** Se **verifican** las ya introducidas.
>
> **Recovery disponible en ESA MISMA WAVE.** Ya existe; la matriz lo comprueba.
>
> **Tests exactos.**
> - `pytest tests/test_e2e_crash_matrix.py -v -x`
> - `pytest -q`
>
> **Gate.** `pytest -q`, `ruff check .`, `mypy src/dm_agent`, `python scripts/check_linea_base.py`.
>
> **Rollback / bisectability.** Test-only.

### 0.2 Cláusulas del kernel citadas por W13

| cláusula | contenido normativo que W13 verifica |
|---|---|
| **NK14** | Tabla de ventanas de crash (fronteras atómicas): sellado, BEGIN, APPEND, APPEND parcial, estado confirmado de `E`, CREATE+frontera, avance de frontera, replay, PREPARE, COMMIT final, cola pendiente, fase de ejecución, bitácora. |
| **NK6.1/NK6.2** | `RECOVER_EFFECT` algoritmo único; transición durable obligatoria tras replay; `PUBLICAR_EFECTO_APLICADO` atómico. |
| **NK7.3/NK7.4** | `APPLIED` + frontera en una sola escritura; `frontier_objetivo_esperado` = fold de los `APPLIED`. |
| **NK8.3/NK8.3bis** | `RECUPERAR_UNIDAD` como punto de entrada único; toda unidad incompleta tiene trabajo siguiente. |
| **NK8.4bis** | `bitacora.md` es proyección derivada, no autoridad; se regenera en el escalón 8. |
| **NK9.2/NK9.4/NK9.7** | Orden exacto del COMMIT; preflight `PREDECESSOR`/`COMMIT_PENDIENTE`/`TARGET`/`INVALID`; idempotencia. |
| **NK11.2-bis** | Precedencia única de arranque (10 escalones); recovery antes de FASE 0 de la petición nueva. |
| **NK11.3/NK11.4-ter** | Bootstrap `CONTROL_BOOTSTRAP`; ciclo de vida CREATE (ausente/exacto/divergente/campaña ajena). |
| **NK11.4-bis** | Validación estructural ≠ adjudicación; `atribuir_tail` como única autoridad de cola. |
| **NK13** | Aborto limpio: set cerrado `TOOL`/`CONTROL_CIERRE`; testigo exacto; mama nunca aborta bootstrap. |
| **A6** | «crash alrededor de **cada** frontera atómica de NK14 ⇒ acción determinista y cero duplicación». |
| **A9/A10** | Sin efectos duplicados; sin commit parcial (con un efecto no-`APPLIED` no se escribe `M`). |
| **A26/A38/A57/A60** | Frontera objetivo = fold; orden total `effect_seq`; `APPLIED`+frontera atómicos; reanudación de 2.ª tool sin rerun. |
| **A45/A55/A56/A58** | Integridad del prefijo confirmado; `ConfirmedEventAnchor` (`eventos_byte_offset`/`eventos_prefix_sha256`); `atribuir_tail` autoridad única. |
| **I-3** | Prohibido `subprocess` en `tests/**`; la orquestación vive en `scripts/r1_05/`. |
| **I-W13** | Ninguna tool `INTERNAL` (`turno.confirmar`) es alcanzable externamente. |

### 0.3 Reutilización (no se crea un segundo harness)

| pieza | reutilizada |
|---|---|
| `scripts/r1_05/crash_harness.py` (W0b) | proceso hijo real, READY handshake, control pipe, `SIGKILL` real, wait/reap, lectura física |
| `scripts/r1_05/scenario_runner.py` (W0b) | entrypoint del hijo; escenarios `modulo:callable` |
| `scripts/r1_05/escenarios_w11.py` (W11) | bootstrap `pre_effect`/`post_effect`/`pre_commit` + `startup_productivo_recupera_bootstrap` |
| `scripts/r1_05/escenarios_w13.py` (**nuevo**, W13) | turno `NORMAL`/`TOOL` por el **borde productivo** con crash semántico inyectado; arranque productivo de recovery |
| `tests/_r1_05_harness/w6.py` | montaje de fixture de producto (campaña/sesión/M v2) |

No se modifica W0b ni W11. No se toca `src/`.

---

## 1. Matriz normativa E2E (fila → cláusula → crash window → estado → recovery → oracle → test)

Convención universal (NK14): toda fila asume (i) `reparar_transiciones` primero, (ii)
validación estructural antes de adjudicar, (iii) cola pendiente adjudicada por
`atribuir_tail` en orden `effect_seq`. Clasificaciones: `APPLIED` / `NOT_APPLIED` /
`UNDECIDABLE`. Recovery **productivo** = por el borde `SesionInteractiva`
(`_arranque_normativo` + `TurnoDurable`), no por helper aislado.

### Familia A — bootstrap / startup

| ID | unidad/efecto | crash window | durable antes del kill | físico tras kill | recovery esperado | oracle exactly-once | test |
|---|---|---|---|---|---|---|---|
| **W13-B1** | `CONTROL_BOOTSTRAP` CREATE_BACKED | antes del efecto físico (INTENT, target ausente) | `U` INTENT; `M` ausente | sesión objetivo ausente | recovery bootstrap por el borde de arranque: crea sesión (id/ruta/bytes persistidos), `APPLIED`, PREPARE, COMMIT | 1 sesión; `M` v2 final; `U` eliminada; 1 commit event | `bootstrap-pre_effect` |
| **W13-B2** | `CONTROL_BOOTSTRAP` CREATE+frontera | tras crear sesión, antes de `APPLIED`/cierre | `U` INTENT; cabecera física completa | cabecera completa | recovery adjudica `APPLIED`, publica frontera, PREPARE, COMMIT | 0 recreación; `M.sesion_id` = id planificado; 1 sesión | `bootstrap-post_effect` |
| **W13-B3** | `CONTROL_BOOTSTRAP` PREPARE/COMMIT | tras cierre, antes de publicar `M` | `U` COMPLETA; `M` ausente | cabecera completa | recovery PREPARE + COMMIT | 1 `M`; 1 commit event; `U` eliminada | `bootstrap-pre_commit` |
| **W13-B4** | bootstrap por campaña objetivo | (sin crash; E2E) | A con sesión válida; B fresca | B fresca | bootstrap de B legal; A intacta | A byte-idéntica; B 1 sesión | `bootstrap-other-campaign` |
| **W13-B5** | idempotencia de arranque | run 3 sin crash | recovery convergida | — | tercer arranque no repite bootstrap | 0 bootstrap/sesión/commit extra | `bootstrap-second-restart` |

### Familia B — `NORMAL`

| ID | efecto/fase | crash window | durable antes del kill | físico tras kill | recovery esperado | oracle exactly-once | test |
|---|---|---|---|---|---|---|---|
| **W13-N1** | `S.user` APPEND_BACKED | tras INTENT, antes del efecto físico | `U` `PREPARANDO`/`PRODUCIENDO`, `S.user` INTENT | `S` sin bytes del efecto | replay exacto `NOT_APPLIED`; APPLIED+frontera; continúa LLM; COMMIT | 1 `user`; 1 `assistant`; 1 commit; `M.turno` +1 | `normal-s-pre_effect` |
| **W13-N2** | `S.user` APPEND_BACKED | tras efecto físico, antes de `APPLIED` | `U` INTENT; bytes físicos completos | `S` con 1 `user` | `APPLIED`+frontera en **una** escritura; **cero** segundo append | `S.count(user)==1`; frontera = len(S) | `normal-s-post_effect` |
| **W13-N3** | `S.user` APPLIED, pre-LLM | tras `APPLIED`, antes del bucle del modelo | `U` PRODUCIENDO, `S.user` APPLIED | 1 `user` | nueva inferencia (no replay), cierra y COMMIT | 1 `assistant`; 1 commit; orden `user`→`assistant` | `normal-s-applied` |
| **W13-N4** | `NORMAL` COMPLETA (PREPARE) | tras `cerrar_ejecucion`, antes de `commit_unidad` | `U` COMPLETA, todos APPLIED | `S` con user+assistant | `PREPARE` + COMMIT; un solo commit | 1 commit event; `M.turno` +1 | `normal-pre_commit` |
| **W13-N5** | COMMIT final | antes del `os.replace` de `M` | `U` abierta/`CLASE-B` | `M` predecesor; `C.id ∉ E` | `PREDECESSOR` ⇒ **1** despacho con el evento persistido | 1 commit event; `M == TARGET`; sin doble | `normal-commit-before_m` |
| **W13-N6** | COMMIT final | tras `os.replace` de `M`, antes de append `C` | `M == TARGET`; `C.id ∉ E`; `E` termina en `O` | estado escrito, evento no | `COMMIT_PENDIENTE`: R0-03 apenda el **mismo** evento | `C.id` único; `E[O:]` = commit canónico | `normal-commit-after_m` |
| **W13-N7** | COMMIT final (TARGET) | tras `fsync` de `C`, antes de `unlink U` | `M == TARGET`; commit event durable | `U` presente; `C` presente | `TARGET`: verificar + `unlink U` + `fsync dir` | 1 commit event; `U` eliminada; 0 re-despacho | `normal-commit-after_c` |

### Familia C — `TOOL` / tool calls durables

| ID | efecto | crash window | durable antes del kill | físico tras kill | recovery esperado | oracle exactly-once | test |
|---|---|---|---|---|---|---|---|
| **W13-T1** | `LLMToolBatch`+plan, 0 efectos físicos | tras publicar plan, antes de aplicar | `U.tool_batches`/`tool_plans` | sin `tool_call`/`tool_result`; `N` sin efecto | recovery por el plan durable; **cero** LLM/rerun | 1 `tool_call`; 1 `tool_result`; 1 efecto `N` | `tool-plan-pre_apply` |
| **W13-T2** | dominio `APPLIED`, `S.tool_result` pendiente | tras efecto de dominio, antes del result | `U` con dominio APPLIED; result INTENT | `N` mutada; `S` sin `tool_result` | persistir result **pre-sellado** desde el plan; **cero** rerun | 1 `tool_result`; 0 segunda mutación `N` | `tool-domain-applied` |
| **W13-T3** | dos invocaciones en un batch | T0 completo; antes de planificar/aplicar T1 | batch con `[T0,T1]`; T0 en `tool_plans` | T0 aplicada; T1 pendiente | reanudar T1 desde el batch; **cero** LLM | T0 no duplica; T1 se resuelve; orden `T0<T1` | `tool-two-calls` |
| **W13-T4** | unidad `TOOL` directa (`/tool`, NK8.4) | plan durable, antes de aplicar | batch+plan durables | sin `tool_call`/`tool_result` | recovery resuelve el batch; **cero** LLM de invocación | 1 `tool_call`; 1 `tool_result`; 1 efecto `N` | `tool-directo` |

### Familia D — commit windows transversales (M-before-C / after-C / TARGET-before-unlink)

Cubiertas por W13-N5/N6/N7 sobre el turno `NORMAL` productivo. La construcción del
estado `U` (COMPLETA) es idéntica para `TOOL`/`CONTROL_*`; la ventana COMMIT es
propiedad de W5 (NK9.2/NK9.4) y W13 la **compone** con el borde productivo.

### Familia E — fail-closed (substitución / cola / campaña)

| ID | observable | ventana / inyección | recovery esperado | oracle | test |
|---|---|---|---|---|---|
| **W13-F1** | prefijo confirmado de `E`/`S`/`N` sustituido con igual longitud | fixture (producto) | `RECOVERY_REQUIRED`, cero escrituras (NK1.3 r.1-bis, A45/A55) | bytes del artefacto intactos; `U`/`M` intactos | `corrupted-prefix` |
| **W13-F2** | EOF > frontera con cola **no** atribuible | fixture (producto) | `UNDECIDABLE` ⇒ `RECOVERY_REQUIRED`, cero escrituras (NK11.4-bis B, A46/A58) | cola intacta; 0 append encima | `unexplained-tail` |
| **W13-F3** | `replay_envelope.campaña_id` ajena a `U.campaña_id` | fixture (producto) | `INVALID`, cero escrituras (NK1.5-ter, A33) | campaña B intacta; sin contaminación | `cross-campaign`) |
| **W13-F4** | `TOOL`/`CONTROL_CIERRE` `CLASE-A` con testigo exacto, todos `NOT_APPLIED` no replayables | fixture (producto) | aborto limpio: `unlink U` + `fsync dir`; sin COMMIT (NK13, A22/A42) | `U` eliminada; 0 commit; testigo intacto | `clean-abort` |

### Familia F — bitácora (proyección, no autoridad)

| ID | observable | ventana | recovery esperado | oracle | test |
|---|---|---|---|---|---|
| **W13-BIT1** | `bitacora.md` ausente/stale tras recovery | post-efecto `N`, antes de la proyección | se regenera **sólo** desde verdad confirmada, en el escalón 8 (NK8.4bis, A35) | bytes deterministas; no altera clasificación; nunca decide recovery | `bitacora-projection` |

### Familia G — second restart (idempotencia)

| ID | observable | recovery esperado | oracle | test |
|---|---|---|---|---|
| **W13-R1** | tercer arranque tras recovery productiva | 0 replay/commit/session/bootstrap extra (NK9.7/A49) | bytes canónicos idénticos al run 2 | `second-restart` (aplicado a N/T/B productivos) |

---

## 2. Reglas duras de W13

1. **0 cambios productivos.** Sólo tests + escenarios en `scripts/r1_05/`. Un bug de
   producto detectado ⇒ **HARD STOP** y reporte (kernel violado, wave owner, severidad,
   corrección mínima); no se arregla dentro de W13.
2. **Hard-kill real** (`SIGKILL`, `returncode == -9`) para toda fila etiquetada crash:
   READY determinista + bloqueo, sin `sleep` como sincronización, sin cleanup cooperativo.
3. **Recovery por borde productivo** (`SesionInteractiva`) en las filas de comportamiento
   productivo; los helpers sólo en filas unit de apoyo.
4. **Exactly-once físico**: se mide número de entradas `S`/`N`/`E`, targets, dominio,
   commit events, fronteras y presencia de `U`; no basta «pytest no lanzó».
5. **Second restart idempotente** donde aplique.
6. **W0b reutilizado**; I-3 intacta (0 `subprocess` en `tests/**`).
7. **W12 activa**: los guards G-W12-1..5 no se deshabilitan.
8. **UNDECIDABLE/corrupción ⇒ fail-closed**: sin reparación heurística, sin skip, sin commit.

## 3. HARD STOP

Si cualquier fila revela un bug de producto, un invariante del kernel violado, duplicación
física, pérdida de efecto, replay incierto, commit doble, contaminación de campaña,
bootstrap doble o bitácora usada como autoridad: **PARAR**, documentar el finding y no
auto-corregir.
