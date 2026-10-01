# VERIFICACIÓN SOL · R1-05 W13 — CLOSURE REVIEW ADVERSARIAL
## MATRIZ E2E ACUMULATIVA DE CRASH / RECOVERY

> Reviewer final de W13. **Read-only**: 0 ediciones de producto, tests o evidence previa.
> Sesión de contexto fresco. Sin fallback. Único artefacto creado:
> `.scratch/r1-05-impl/w13/VERIFICACION-SOL-W13-CRASH-MATRIX-CLOSURE.md`.
>
> HEAD revisado: `679b9b3f554174033d16ec27f756c10ad5884860` (`679b9b3`).
> Autoridad primaria reconstruida **antes** de aceptar la evidencia del implementer:
> `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK14, NK1.3, NK6, NK7, NK9, NK11,
> NK13, K-A, A1-A63) y `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`
> (§W13). La evidencia del implementer se usó sólo como contraste, nunca como autoridad.

---

## 0. Veredicto

**R1-05 W13 CLOSURE REVIEW APROBADO.**
**0 Critical · 0 Moderate.**

Contrato W13 = **MATCH**; matriz = **COMPLETA**; kill = **AUTÉNTICO**; READY =
**DETERMINISTA**; recovery = **PRODUCTIVO**; exactly-once =
**VERIFICADO FÍSICAMENTE**; oracles = **INDEPENDIENTES Y LOAD-BEARING**;
W0b/W9/W10/W11/W12 = **INTACTAS**; R1-06 = **INTACTO**; W14 = **0**.

Se documentan 4 observaciones **no bloqueantes** (§14): no alcanzan el umbral de
Moderate de §48 del encargo porque la propiedad subyacente queda cubierta por el
camino productivo y/o por otra wave con oráculo directo, y las 4 sondas adversariales
independientes que las acompañan resultan **RED** (load-bearing).

---

## 1. Preflight (encargo §1)

| chequeo | comando | resultado |
|---|---|---|
| HEAD | `git rev-parse HEAD` | `679b9b3f554174033d16ec27f756c10ad5884860` ✅ |
| staged | `git diff --cached --stat` | vacío (0 staged) ✅ |
| cambios tracked | `git diff --stat` / `--name-status` | vacío ✅ |
| whitespace | `git diff --check` | sin salida ✅ |
| diff en `src/` | `git diff --stat -- src/` | vacío ✅ |
| nuevos W13 | `git ls-files --others --exclude-standard` | `scripts/r1_05/escenarios_w13.py`, `tests/test_e2e_crash_matrix.py`, y la evidencia `.scratch/r1-05-impl/w13/*` ✅ |

El árbol tiene además gran cantidad de scratch/evidence **preexistente** de R1-02/03/04/
R1-05-recon (untracked). No pertenecen a W13 y no se tocaron. **0 cambios de producto.**

---

## 2. Reconstrucción de contrato (encargo §2)

Fuente primaria, **cita literal** de `doc/plans/2026-09-23-…:1382-1432` (PLAN §W13):
la matriz mínima exigida lista **14 familias** explícitas. La cláusula dice además
«Verifica NK14 completo, N10, N15, N16, N25, N31, N37, N38, NK13. Preserva I-3».

Tabla independiente **cláusula → familia de crash → ventana → clasificación →
recovery → oráculo físico → fila**:

| PLAN §W13 (familia) | cláusula kernel | ventana requerida | clasificación requerida | recovery requerido | oráculo físico requerido | fila(s) | estado |
|---|---|---|---|---|---|---|---|
| NORMAL en cada fase | NK3-ter / K-A.1 f6-f9 / M2 | PREPARANDO / PRODUCIENDO / pre-LLM / COMPLETA | INTENT / APPLIED / APPLIED / APPLIED | continuar por fase | 1 user, 1 assistant, commits, **M** | N1,N2,N3,N4 | COVERED |
| exact physical APPEND then crash | NK7.3 / NK6.2 / A57 / K-A.3 K4 | bytes exactos, `U` INTENT | APPLIED (prueba manda) | APPLIED+fold en 1 escritura, 0 replay | `count(user)==1`, frontera=sha(S) | N2 | COVERED |
| CREATE | NK11.4-ter / A47 / K-A.3 K7-K8 | pre-efecto / post-efecto / pre-M | NOT_APPLIED / APPLIED / APPLIED | crear id/ruta/bytes persistidos | 1 sesión, target único, sin recrear | B1,B2,B3 | COVERED |
| dos tool calls | NK4.7-bis / A59 / H6 | T0 completo, pre-plan T1 | batch durable | reanudar T1 desde batch, 0 LLM | 2 tool_call/result, 2 mutaciones | T3 | COVERED |
| domain mutation/result pending | NK4.7-bis / A60 / K14/H7 | dominio APPLIED, result INTENT | APPLIED, result pendiente | result pre-sellado, 0 rerun | 1 tool_result, mutación N ×1 | T2 | COVERED |
| PREPARE | NK6.4 / N5 / M3 | COMPLETA, todos APPLIED | APPLIED | PREPARE+COMMIT | 1 commit, `U` eliminada | N4 | COVERED |
| M-before-C | NK9.2/NK9.4 / H15 / M26 | antes de `os.replace` M / tras M antes C | PREDECESSOR / COMMIT_PENDIENTE | 1 despacho con evento persistido | ids únicos, `C.id ∈ E` | N5,N6 | COVERED |
| after-C | NK9.7 / A9 / M24 | tras `fsync` de C | TARGET | verificar + `unlink U` | prefijo E idéntico, `U` ausente | N7 | COVERED |
| TARGET-before-unlink | NK9.7 / N37 / H14 | `M==TARGET`, C durable, `U` presente | TARGET | `unlink U` + fsync | ancla O/hash verificada | N7 | COVERED |
| cross-campaign rejection | NK11.6 / A33/A43/A50 | crash A + arranque B | — | B bootstrapea; A intacta | bytes A intactos, B independiente | F3,B4 | COVERED |
| corrupted prefix | NK1.3 r.1-bis / A45/A55 / H1 | prefijo confirmado sustituido | FAIL CLOSED | RECOVERY_REQUIRED, 0 escrituras | bytes+M intactos, sin `U` | F1 | COVERED (ver §14-O1) |
| unexplained tail | NK11.4-bis B / A46/A58 / N31 | EOF > frontera, cola no atribuible | UNDECIDABLE | RECOVERY_REQUIRED, 0 escrituras | 0 append/truncado | F2 | COVERED |
| clean-abort | NK13 / A22/A42 / K16 | TOOL con testigo, residuo NOT_APPLIED | CLEAN_ABORT | `unlink U`, sin COMMIT | `U` ausente, E intacto | F4 | COVERED |
| bootstrap con otra campaña | NK11.3 / A43 / K12/P6′ | A con sesión válida, B fresca | clase A | bootstrap por campaña objetivo | A byte-idéntica, B 1 sesión | B4 | COVERED |

**Familias NO asignadas por el PLAN a W13** (fuera de alcance, cubiertas por su wave
dueña): sellado de identidad (W2a), `APPEND parcial` (W3/W6), `avance de frontera`
(W4), `replay de NOT_APPLIED` (W4/W6), `fase de ejecución` (W9), ancla negativa de
`E` (W3/W5). No constituyen finding: el encargo §2 manda finding sólo si falta una
**familia asignada W13**. OUT-OF-SCOPE documentado.

**Resultado: ninguna familia asignada W13 falta. CONTRACT = MATCH.**

### 2.1 Contra el MAPA del implementer
El `MAPA-NORMATIVO-W13.md` enumera N1-N7, T1-T4, B1-B5 (B5 = second restart bootstrap),
F1-F4, BIT1, R1. La única diferencia con la matriz es que B5 y la idempotencia R1 se
materializan dentro de B1-B3 (`tercer arranque`) y R1 (`[normal]`/`[tool]`). Es una
descomposición de filas, no una cláusula ausente. **MATCH.**

---

## 3. Forma de la matriz (encargo §3)

- Nodos de test reales: **22** (N1..N7=7, T1..T4=4, B param=3, B4=1, F1..F4=4,
  BIT1=1, R1 param=2).
- Filas lógicas: **21**.
- Inspección fila a fila de `tests/test_e2e_crash_matrix.py`: cada nodo tiene una
  ventana durable distinta y una aserción física distinta. **No hay filas decorativas
  ni duplicadas.** No se exige producto cartesiano: las clases de equivalencia
  (APPEND replayable S/N; residuo 104; EVENT_BACKED reutilizado de W5/W11; CREATE única
  máquina para NUEVA/BOOTSTRAP; 0/1/2+ tools) están justificadas en `MATRIZ-E2E-W13.md`
  §2 y se aceptan.

**Defecto de evidencia (no de código/tests):** la cabecera de `MATRIZ-E2E-W13.md` dice
`pytest … → 21 passed`, cuando el focal real es **22 passed**. El propio documento, en
§1, declara «21 filas (22 nodos)». Es una cifra stale en prosa; no afecta al contenido.
Ver §14-O4.

---

## 4. Autenticidad del hard-kill (encargo §4)

Inspección de `scripts/r1_05/crash_harness.py` + `scenario_runner.py` + helper `_crash`:

- **Proceso hijo real**: `subprocess.Popen([sys.executable, scenario_runner.py, …])`,
  `shell=False`, argvv estructurado. `ready()=False` y `pass_fds`.
- **READY real**: `ContextoHijo.ready()` escribe `b"READY\n"` por el pipe de readiness,
  lo cierra, y **bloquea en `os.read(control_fd, 1)`**. Para un escenario de crash el
  padre **nunca** escribe el byte de control → el hijo no puede avanzar.
- **Padre espera READY**: `esperar_ready()` con `select` y deadline.
- **Kill**: `matar()` → `proc.kill()` (SIGKILL en POSIX) + reap vía
  `_finalizar_acotado()` (`communicate(timeout=…)`). Sin `wait` ilimitado.
- **`returncode == -SIGKILL`**: `_classificar` y `matado_por_sigkill` (`rc == -9`).
- **0 cleanup cooperativo**: el `finally` del escenario sólo correría tras `ready()`;
  el SIGKILL en el bloqueo lo hace inalcanzable.

Las **14 filas productivas** (N1-N7, T1-T4, B1-B3) pasan por `_crash`/`_crash_bootstrap`,
que asertan `esc.esperar_ready() is True`, `rc == -signal.SIGKILL` y
`resultado.matado_por_sigkill is True`. **No hay `raise`, `SystemExit`, `mock` ni
`return` temprano como sustituto del kill.** `MATADO` se asierta además en `_crash()`
(N/T) y `ready_alcanzado` en `_crash()`. `_crash_bootstrap` no re-aserta `MATADO` pero
sí `rc == -9` y `matado_por_sigkill` (equivalente). **HARD-KILL = AUTHENTIC.**

---

## 5. Determinismo de READY (encargo §5)

`_crash_metodo` / `_crash_os` / `_crash_commit` instalan el envoltorio y llaman
`ctx.ready()` **exactamente** en la ocurrencia pedida, antes o después de `real(...)`.
El hijo no puede avanzar después de READY (bloqueo en el descriptor de control).
Verificación semántica de cada ventana contra el código de producto:

| punto | método envuelto | ocurrencia/cara | ventana real | evidencia física post-kill |
|---|---|---|---|---|
| `s_intent` | `CoordinadorUnidad.ejecutar_efecto` | 1 / antes | INTENT durable, sin bytes | S sin `"user"` (N1) |
| `s_effect` | `CoordinadorUnidad.publicar_efecto` | 1 / antes | bytes exactos, `U` INTENT | S con 1 `"user"` (N2) |
| `s_applied` | `TurnoDurable._bucle_llm` | 1 / antes | `S.user` APPLIED, sin assistant | S con `"hola"` ×1 (N3) |
| `pre_commit` | `CoordinadorUnidad.commit_unidad` | 1 / antes | COMPLETA, sin commit | assistant ×1 (N4) |
| `commit_antes_m` | `os.replace` en `commit_unidad` | 2 / antes | `M` predecesor | `M.turno==0`, `U` presente (N5) |
| `commit_despues_m` | `os.replace` | 2 / después | `M==TARGET`, `C∉E` | `M.turno==1`, `C.id∉E` (N6) |
| `commit_despues_c` | `os.fsync` | 5 / después | `C` durable, `U` presente | ancla O/hash válida (N7) |
| `tool_plan` | `CoordinadorUnidad.ejecutar_invocacion` | 1 / antes | batch+plan, 0 tool_call | U con `tool_batches`, S sin tool_call (T1/T4) |
| `tool_domain` | `CoordinadorUnidad._producir_por_seq` | 3 / antes | dominio APPLIED, result pendiente | N mutada ×1, `tool_result` ×0 (T2) |
| `tool_two` | `TurnoDurable._aplicar_invocacion` | 2 / antes | T0 completo, T1 sin plan | 2 invocaciones, 1 plan (T3) |

Los nodos T2/T3 leen `U.model_validate_json` y el estado físico **antes** de la
recovery, así que si la ocurrencia cayera en otra ventana la aserción física fallaría.
**READY = DETERMINISTA; no puede avanzar antes del kill.**

---

## 6. Sin carrera por `sleep` (encargo §6)

`grep sleep/time./polling` en `escenarios_w13.py` y `test_e2e_crash_matrix.py`: **cero**
llamadas (sólo la palabra en docstrings). En el harness, `sleep` **no** existe; la
sincronización es `select` + bloqueo del descriptor, y el timeout es red de seguridad
de hang (`TIMEOUT_READY_POR_DEFECTO`) más un `TIMEOUT_GRACE_EOF` acotado para
desambiguar `FalloAntesDeReady` de `ErrorProtocoloReady`. Ninguna fila depende de
timing probabilístico. **PASS.**

---

## 7. Observación post-kill vs. post-recovery (encargo §7)

Todas las filas hard-kill leen el estado **inmediatamente post-kill** antes de invocar
la recovery: N1 (`U`, `S`, `M`, `E`), N2 (`U`, `S`), N3 (`U`, `S`), N4 (`U`, `S`, `E`),
N5 (`U`, `M`), N6 (`M`, `E`), N7 (`M`, `U`, ancla), T1 (`U`, `S`, `N`), T2 (`U`, `S`,
`N`), T3 (`U`), T4 (`U`, `S`), B1-B3 (`U`, ausencia de `M`, sesiones). Esto permite
saber qué dejó el crash, no sólo el estado convergido. **PASS.**

---

## 8. Recovery por borde productivo (encargo §8)

Enumeración honesta:

- **Productivas (14)**: N1-N7, T1-T4, B1-B3. Las N/T/T usan
  `escenarios_w13:startup_productivo` → `SesionInteractiva(...)` → `continuar_ultima()`
  → `si.procesar(...)` → `TurnoDurable.ejecutar_normal()` → `_recuperar_pendiente()`
  (confirmado en `turno_durable.py:282`). Las B usan
  `escenarios_w11:startup_productivo_recupera_bootstrap`. **Sin helpers internos de
  recovery en las filas productivas.**
- **Supporting / fixture (4)**: F1 (admisión `_abrir_producto`, sin `U` pendiente),
  F2 (crash + recovery productiva, pero la cola se inyecta por fixture), F3 (crash real
  A + arranque productivo B), F4 (llama `co.recover_effect` directo: unit de aborto
  limpio). F1/F2/F3/F4 no se cuentan entre las 14 productivas, y la matriz **no** lo
  pretende (columna `recovery`).
- B4/R1/BIT1: R1 y B4 usan el borde productivo; BIT1 usa recovery productiva + proyección.

Coincide con lo reportado. **PRODUCT RECOVERY = PASS.**

---

## 9. NORMAL N1-N7 (encargo §9)

Reconstruido desde PLAN/K-A.1 y verificado en el test:

| fila | fase | `U` física | clasificación | recovery | exactly-once | ¿label distinto? |
|---|---|---|---|---|---|---|
| N1 | PREPARANDO (`s_intent`) | `effects_enrolled==1`, S vacía | NOT_APPLIED | replay+continuar+commit | `hola`×1, 2 user/2 assistant, `M.turno+2`, `+2` commits | sí |
| N2 | PRODUCIENDO (`s_effect`) | `U` INTENT, S con efecto | APPLIED (prueba manda) | APPLIED+fold 1 escritura | `hola`×1, hash=`sha(S)` | sí |
| N3 | PRODUCIENDO (`s_applied`) | `S.user` APPLIED | APPLIED | nueva inferencia | `hola`×1, `recuperado`×1, `listo`×0 | sí |
| N4 | COMPLETA (`pre_commit`) | `U` COMPLETA | todos APPLIED | PREPARE+COMMIT | `listo`×1, `+2` commits, `U` ausente | sí |
| N5 | COMMIT pre-M | `M` predecesor | PREDECESSOR | 1 despacho persistido | ids únicos, `C.id∈E` | sí |
| N6 | COMMIT post-M pre-C | `M==TARGET`, `C∉E` | COMMIT_PENDIENTE | mismo evento | ids únicos, `C.id∈E` | sí |
| N7 | COMMIT post-C pre-unlink | `U` presente, C durable | TARGET | verificar+unlink | prefijo E idéntico, ids únicos | sí |

**N1-N7 son sondas distintas sobre fases distintas. PASS.**

---

## 10. TOOL T1-T4 (encargo §10)

- T1 (plan durable, 0 efecto físico): recovery materializa por `effect_seq` sin LLM.
- T2 (dominio APPLIED, result pendiente): result persistido desde el plan; N no se
  duplica — sonda **PROBE-A** (§13) lo confirma RED al forzar replay.
- T3 (dos tools): T0 APPLIED no se repite; T1 se resuelve; `effect_seq` contiguo;
  orden T0→T1 estructuralmente garantizado porque los bytes de T0 ya están fijos antes
  del crash (observación O3).
- T4 (`TOOL` directa `/tool`): plan durable, 1 tool_call/result, 0 rerun, `U` eliminada.

**TOOL T1-T4 = PASS.** Orden: ver observación O3 (la aserción de orden es descriptiva,
pero la no-duplicación y completitud sí son load-bearing).

---

## 11. Realidad de TOOL (encargo §11)

Las filas TOOL usan el camino productivo real: `SesionInteractiva` →
`TurnoDurable.ejecutar_normal`/`ejecutar_tool_manual` → `RegistroPlanificadores` real →
`CoordinadorUnidad.ejecutar_invocacion` → `_producir_por_seq` → `recover_effect`. La
tool `consecuencia_resolver_caida` se despacha por el registro de planificadores real.
El único doble es el **cliente LLM** (`_ClienteGuion`), que es un fixture de respuesta
determinista, no un bypass de la arquitectura W9. No hay stub que evite
`RegistroHerramientas`/capability/`TurnoDurable`. **PASS.**

---

## 12. `effect_seq` (encargo §12)

T2 y T3 leen el `U` durable post-crash y asertan
`_effect_seqs(u) == list(range(len(u)))`: valores **contiguos desde 0, únicos** (no sólo
longitud). La igualdad con `range` implica base 0, contigüidad y ausencia de duplicados.
La preservación en recovery no se observa post-recovery (la `U` se elimina al commitear),
pero `validar_U`/`publicar_efecto_aplicado` reusan el `effect_seq` persistido y la
sensibilidad PROBE-MT (re-ejecutar T0) rompe el oráculo de no-duplicación. **PASS**
(con nota O3 sobre el alcance).

---

## 13. S / N / E, CREATE, BOOTSTRAP, COMMIT, ANCHOR, F1-F4, BIT1, R1

- **S/N/E (encargo §13)**: N1/N2/N3 verifican `S` byte a byte; T1/T2/T3/T4 verifican
  mutación en `N`; N5/N6/N7 verifican `E` (ids y prefijo). Un offset de un stream no se
  usa en otro: las rutas se resuelven por separado (`_ruta_e`, `_ruta_n`, sesión). PASS.
- **CREATE (encargo §14)**: B1 verifica target ausente antes; B2/B3 cabecera completa;
  post-recovery exactamente **1** sesión y `M.sesion_id == stem`. No es un booleano mock:
  se cuentan ficheros en disco. PASS.
- **BOOTSTRAP B1-B4 (encargo §15)**: 3 ventanas + otra campaña; conserva semántica W11
  (`M` v2, `U` eliminada, 1 sesión, 1 commit, tercer arranque idempotente). B4: A
  byte-idéntica, B bootstrapea. Cross-campaign: PROBE-CC2 (§13) RED al desactivar el
  scoping P6′. PASS.
- **COMMIT N5-N7 (encargo §16)**: ventanas exactas; no segundo commit (PROBE-B RED al
  forzar duplicado con bypass de dedupe); `M` no stale; `U` no eliminada prematuramente;
  no replay de `APPLIED`. PASS.
- **ANCHOR (encargo §17)**: N7 valida `O != EOF`, `sha256(E[0:O]) == M.eventos_prefix_sha256`,
  `C.id == M.evento_confirmado_id`, `C` empieza exactamente en `O`, y `tool == turno.confirmar`.
  Observación O2: no se asierta explícitamente `C.datos == M`; sin embargo el E2E ejecuta
  la verificación productiva (`_verificar_commit` → `verificar_commit_event_confirmado`)
  y W3 cubre el oráculo directo (`test_ancla_commit*.py`, 49 passed). PASS.
- **FAIL-CLOSED F1/F2 (encargo §19)**: F1 y F2 producen fail-closed con 0 escrituras y
  `U`/`M`/`E`/bytes intactos. F2 inyecta una cola JSON **estructuralmente válida** no
  atribuible ⇒ `UNDECIDABLE` por `atribuir_tail`. F1 provoca corrupción de prefijo; el
  gate estructural (N28) la clasifica antes de adjudicar (correcto por kernel). PASS.
- **CROSS-CAMPAIGN F3 (encargo §20)**: A intacta (U/bytes/M), B bootstrapea con sus
  propios `M` v2 y sesión. PASS.
- **CLEAN-ABORT F4 (encargo §21)**: tipo `TOOL` (set cerrado), testigo exacto, residuo
  `NOT_APPLIED` no replayable ⇒ `CLEAN_ABORT` + `unlink U` + 0 commit; `NORMAL` fuera del
  set ⇒ `RECOVERY_REQUIRED` con 0 escrituras (no oculta NOT_APPLIED). PASS.
- **BITÁCORA (encargo §22)**: BIT1 borra `bitacora.md` antes de la recovery; la recovery
  converge y luego regenera; regenerar de nuevo da bytes idénticos. La proyección no es
  autoridad (borrarla no impide la recovery). PASS.
- **SECOND RESTART (encargo §23)**: R1 [normal] y [tool] miden bytes de M/S/E/N y lista
  de sesiones tras RUN 3: idénticos. B1-B3 miden tercer arranque idéntico. PASS.

---

## 14. Sensibilidad adversarial reproducible (encargos §26-§32)

Todas las sondas se ejecutaron en **copia aislada** `/tmp/w13sol` (`cp -a src scripts
tests …`, `PYTHONPATH=/tmp/w13sol/src`), nunca en el repo real. Baseline de la copia:
**22 passed**.

### 14.1 Sondas reportadas por el implementer (reproducidas)

| sonda | mutación | objetivo | esperado | medido |
|---|---|---|---|---|
| **S1** | `TurnoDurable._recuperar_pendiente` → `return` inmediato | N1,N3,T1,T2,BIT1 | 5 failed | **5 failed** ✅ (subset) |
| **S2** | `CoordinadorUnidad._replay_y_publicar`: quitar `_ejecutar_replay` | N1 | 1 failed | **1 failed** ✅ (falla en `_leer_u() is None`: unidad no cierra por falta de replay) |
| **S3** | `escenarios_w13`: `ctx.ready()` → no-op (kill blando) | N1,N2 | 2 failed | **2 failed** ✅ (`FalloAntesDeReady`) |

Nota S1: sobre el **fichero completo**, omitir recovery produce 15 failed; el «5 failed»
de la evidencia es la medición del subconjunto declarado. Dirección RED y causa
(oráculos de recovery) correctas. No es defecto.

### 14.2 Sondas adicionales independientes (encargo §29-§32)

| sonda | mutación (producto, en copia) | filas | medido |
|---|---|---|---|
| **PROBE-A** (§29.A) | `recover_effect` fuerza `_ejecutar_replay` en la rama `APPLIED` (re-ejecuta un APPLIED) | N2,T2,R1[tool] | **3 failed** ✅ |
| **PROBE-MT** (§30) | misma mutación, foco multi-tool | T3 | **1 failed** ✅ (`tool_call` 1≠2) |
| **PROBE-B** (§29.B) | forzar despacho en `TARGET` **y** saltar la dedupe apendando el evento crudo | N5,N6,N7 | **3 failed** ✅ |
| **PROBE-CC2** (§31) | `es_storage_nuevo_bootstrapeable` P6′: toda `HISTORIA` bloquea (sin scoping por campaña) | B4,F3 | **2 failed** ✅ |
| **PROBE-PFX** (§19, informativa) | `verificar_prefijos_si_aplica` → siempre `(True,"")` | F1 | **1 passed** (no RED; ver O1) |

**PROBE-B (matiz honesto)**: el «segundo commit» natural (forzar despacho en `TARGET`) es
neutralizado por la **deduplicación por `id` del producto** (`transicion.py:registrar_evento`
y `_evento_ya_en_o`), que es justamente la propiedad bajo test. Para demostrar que el
oráculo del test es load-bearing hubo que **saltar** esa dedupe (append crudo); entonces
N5/N6/N7 fallan por ids duplicados / ancla. Se documenta como equivalente mínima
(encargo §29: «si no hay seam limpio… explicar»).

**PROBE-CC (informativa)**: desactivar la comprobación de mismatch de campaña en
`continuar_ultima` **no** rompe B4/F3: el binding efectivo de estas filas vive en el
scoping P6′ del bootstrap (PROBE-CC2), no en `Sesion.ultima`. El oráculo de
cross-campaign es load-bearing (PROBE-CC2 RED).

**Veredicto sensibilidad: LOAD-BEARING.** No hay flakiness (3/3 corridas 22 passed).

### 14.3 Observaciones no bloqueantes

- **O1 (F1)**: con la verificación de prefijos desactivada, F1 **sigue** en verde porque
  el byte flip (índice 3) rompe el registro (`REGISTRO_SIN_TIPO`) y lo captura el gate
  **estructural** (N28), no la huella. Es correcto por kernel (validación estructural ≠
  adjudicación) y la propiedad de A45/A55 (sustitución de igual longitud **estructuralmente
  válida** ⇒ huella distinta ⇒ FAIL CLOSED) está cubierta directamente por W3
  (`tests/test_ancla_commit_integration.py::test_prefijo_sustituido_misma_longitud_falla_cerrado`).
  **No Moderate**: la familia PLAN W13 «corrupted prefix ⇒ fail-closed» sí se verifica.
- **O2 (N7)**: el oráculo del ancla no asierta explícitamente `C.datos == M`. El E2E
  ejecuta la verificación productiva que sí lo exige, y W3 tiene el oráculo directo.
  **No Moderate**.
- **O3 (T3)**: las dos invocaciones usan el mismo `nombre_api` y argumentos (sólo cambia
  `id`), así que la aserción de counts no distingue orden. No obstante, la no-duplicación
  (PROBE-MT RED) y la resolución de T1 sí son load-bearing, y el orden T0→T1 está fijado
  por los bytes de T0 ya persistidos antes del crash. **No Moderate**.
- **O4 (evidencia)**: `MATRIZ-E2E-W13.md` encabeza con «21 passed» en vez de «22 passed»
  (contradice su propia §1). Error de prosa en evidence; no afecta código ni tests.

---

## 15. Harness W0b / I-3 (encargo §33)

- W13 reutiliza `scripts/r1_05/crash_harness.py` y `scenario_runner.py` por **import**.
  No existe un segundo runner de subprocesos. `escenarios_w13.py` vive bajo `scripts/`.
- `grep subprocess` en `tests/**`: sólo aparecen en los tests de auditoría que **escanean**
  patrones (`test_auditoria_supresion.py`, `test_check_linea_base.py`) y en docstrings.
  Cero uso real.
- `pytest tests/test_r1_05_harness_selfcheck.py -q` → **15 passed** ✅.
- `pytest tests/test_auditoria_supresion.py -q` (I-3) → **29 passed** ✅.
- `escenarios_w13` **no** modifica W0b ni W11 (0 cambios tracked).

**W0b = INTACT.**

---

## 16. Recursos, aislamiento, repetibilidad (encargos §34-§36)

- **Cleanup**: `EscenarioCrash.__exit__` garantiza reap/recolección acotada ante
  excepciones. Tras las corridas: **0 procesos `scenario_runner` vivos ni zombies**.
- **Aislamiento**: cada test usa `tmp_path` función-scoped; las campañas usan IDs
  controlados (`campana_w13`, `campana_w13_ajena`); no hay dependencia de orden.
  Casos críticos ejecutados **individualmente** (N1, N7, T3, F1, F3, F4, BIT1, B1-B3):
  todos pasan en aislamiento.
- **Repetibilidad**: `pytest tests/test_e2e_crash_matrix.py -q` ×3 → 22/22, 22/22, 22/22.
  Sin flakiness.

---

## 17. Freezes y fronteras (encargos §37-§43)

| bloque | comando | esperado | medido |
|---|---|---|---|
| W13 focal | `pytest tests/test_e2e_crash_matrix.py -q` | 22 | **22 passed** (8.51 s) |
| W12 | `pytest tests/test_auditoria_rutas_mutacion.py tests/test_auditoria_guards_r1_05.py -q` | 95 | **95 passed** |
| W11 | `pytest tests/test_arranque_precedencia.py tests/test_bootstrap.py tests/test_bootstrap_abort.py tests/test_arranque_producto_e2e.py tests/test_arranque_crash.py -q` | 49 | **49 passed** |
| W10 | `pytest tests/test_bitacora_proyeccion.py tests/test_bitacora_crash.py -q` | 49 | **49 passed** |
| W9 | 6 ficheros (`bucle_producto_e2e`, `bucle_reanudacion`, `w9_cierre_final`, `w9_appends_diferidos`, `w9_planificadores_append_llm`, `w9_tool_coverage`) | 58 | **58 passed** |
| I-3 | `pytest tests/test_auditoria_supresion.py -q` | 29 | **29 passed** |
| W0b | `pytest tests/test_r1_05_harness_selfcheck.py -q` | 15 | **15 passed** |

- **Product freeze (§37)**: `git diff -- src/` vacío. W13 es test/scenario-only. PASS.
- **R1-06 boundary (§42)**: 0 migración `M` v1, 0 migración de storage legacy, 0
  consumo de backups, 0 retirada global de legacy introducida por W13 (test-only). PASS.
- **W14 boundary (§43)**: no existe `tests/test_conformance_r1_05.py`; no hay cierre de
  backlog ni mapa A1-A63. **0 W14.** PASS.

---

## 18. Calidad (encargo §45)

| comando | resultado |
|---|---|
| `ruff check src tests scripts` | `All checks passed!` ✅ |
| `ruff format --check src tests scripts` | `298 files already formatted` ✅ |
| `mypy src/dm_agent` | `Success: no issues found in 90 source files` ✅ |
| `python scripts/check_linea_base.py` | `✓ contrato de regresión válido` ✅ |
| `python scripts/check_perfil.py` | `✓ configuración válida` ✅ |
| `pytest -q` | **3214 passed** (244.99 s) ✅ |

`3214 = 3192 (baseline W12) + 22` nodos W13. Sin rebaselinización.

---

## 19. Estado final (encargo §46)

```
git rev-parse HEAD      → 679b9b3f554174033d16ec27f756c10ad5884860
git status --short      → 0 tracked modificados; W13 = 2 ficheros nuevos + evidence scratch
git diff --check        → limpio
git diff --cached --stat→ vacío (0 staged)
git diff --stat -- src/ → vacío
```

Reviewer: **sólo** creó `VERIFICACION-SOL-W13-CRASH-MATRIX-CLOSURE.md`. No modificó
producto, tests ni evidence previa. **No commit, no staging, no W14, no R1-06.**

---

## 20. Tabla de cierre (encargo §47)

| criterio | veredicto |
|---|---|
| CONTRACT | **MATCH** |
| MATRIX | **COMPLETE** |
| 21 rows | **JUSTIFIED** |
| HARD-KILL | **AUTHENTIC** |
| READY | **DETERMINISTIC** |
| NO COOPERATIVE CLEANUP | **PASS** |
| PRODUCT RECOVERY | **PASS** |
| NORMAL N1-N7 | **PASS** |
| TOOL T1-T4 | **PASS** |
| MULTI-TOOL | **PASS** |
| effect_seq | **PASS** |
| BOOTSTRAP B1-B4 | **PASS** |
| COMMIT N5-N7 | **PASS** |
| ANCHOR | **PASS** |
| FAIL-CLOSED F1/F2 | **PASS** |
| CROSS-CAMPAIGN | **PASS** |
| CLEAN-ABORT | **PASS** |
| BITACORA | **PROJECTION ONLY** |
| SECOND RESTART | **IDEMPOTENT** |
| PHYSICAL ORACLES | **PASS** |
| ORACLE INDEPENDENCE | **PASS** |
| SENSITIVITY | **LOAD-BEARING** |
| W0b | **INTACT** |
| W9 | **INTACT** |
| W10 | **INTACT** |
| W11 | **INTACT** |
| W12 | **INTACT** |
| R1-06 | **INTACT** |
| W14 | **0** |

---

## 21. Declaración (encargo §48)

**R1-05 W13 CLOSURE REVIEW APROBADO**
**0 Critical · 0 Moderate · 0 flakiness.**

CONTRATO W13 MATCH · MATRIZ COMPLETA · HARD-KILL REAL · READY DETERMINISTA ·
0 CLEANUP COOPERATIVO · RECOVERY PRODUCTIVO · EXACTLY-ONCE VERIFICADO FÍSICAMENTE ·
ORACLES LOAD-BEARING · NORMAL N1-N7 PASS · TOOL T1-T4 PASS · MULTI-TOOL PASS ·
effect_seq PASS · BOOTSTRAP B1-B4 PASS · COMMIT N5-N7 PASS · ANCHOR PASS ·
FAIL-CLOSED PASS · CROSS-CAMPAIGN PASS · CLEAN-ABORT PASS · BITÁCORA PROJECTION ONLY ·
SECOND RESTART IDEMPOTENT · W0b INTACTO · W9 INTACTA · W10 INTACTA · W11 INTACTA ·
W12 INTACTA · R1-06 INTACTO · 0 W14.

**W13 CLOSED — listo para integración git (bisectable, sin W13 commit aún).**
No se hace commit. Y PARA.
