# VERIFICACIÓN SOL — F-W14-02 — PRODUCT CLOSURE POST-REBOOT

> Rol: **Reviewer adversarial final de la corrección productiva recuperada**.
> Modelo obligatorio: **GPT-5.6 Sol / thinking high / contexto fresco / sin fallback**.
> Naturaleza: **READ-ONLY**. No se corrigió producto, tests ni evidence previa.
> No se hizo staging, commit, W14, R1-06 ni R2. El único artefacto creado es este documento.

- **Worktree:** `$HOME/Lab/Worktrees/dm-agent-r1-05-fw14-02-recovery`
- **Branch:** `r1-05-fw14-02-recovery`
- **HEAD auditado:** `ccd2e4e150aeb6f4bac0738c1f12f7fb58f56cbd` (C1)
- **Padre:** `8700ce588e50ba91bec60d9608ece119c34c9b0f`
- **Aislamiento de sondas:** todo comando de test se ejecutó desde el worktree con
  `export PYTHONPATH="$PWD/src"`; la instalación editable apunta a
  `~/Lab/Workspace/dm-agent` (confirmado: sin `PYTHONPATH` el import resuelve al árbol de
  main; con él, a `.../dm-agent-r1-05-fw14-02-recovery/src/dm_agent/__init__.py`).
- **Mutantes de sensibilidad** y conteo baseline: copias aisladas en `/tmp` extraídas con
  `git archive` (fuera del repo, §13.2/§4.1 AGENTS).

---

## 0 — PREFLIGHT

```
pwd                       → /home/ajujo/Lab/Worktrees/dm-agent-r1-05-fw14-02-recovery
git rev-parse HEAD        → ccd2e4e150aeb6f4bac0738c1f12f7fb58f56cbd
git branch --show-current → r1-05-fw14-02-recovery
git status --short        → ?? .scratch/r1-05-impl/f-w14-02/
git diff --stat           → (vacío)
git diff --check          → (vacío)
git diff --cached --stat  → (vacío)
```

**PASS.** HEAD y branch coinciden; **0 staged**; 0 modificaciones a ficheros tracked; la
única entrada no trackeada es el directorio de evidence F-W14-02 sin commit.

Evidence presente (sin commit):

```
.scratch/r1-05-impl/f-w14-02/
├── MAPA-NORMATIVO-F-W14-02.md
├── ADJUDICACION-F-W14-02.md
├── VERIFICACION-F-W14-02-SCENE-DURABILITY.md
└── RECUPERACION-POST-REBOOT-F-W14-02.md
```

---

## 1 — C1 IDENTITY (BLOB)

```
git ls-tree HEAD src/dm_agent/estado/coordinador.py tests/test_scene_durable_ownership.py
→ 100644 blob e1af70aab7f742ea94477d7505dd3b868060746b  src/dm_agent/estado/coordinador.py
→ 100644 blob 4e9bd79a7bb307975f687fb1eb137a609aa5b004  tests/test_scene_durable_ownership.py

git hash-object src/dm_agent/estado/coordinador.py          → e1af70a...
git hash-object tests/test_scene_durable_ownership.py       → 4e9bd79...
```

**PASS. C1 BYTE IDENTITY CONFIRMED.** Los blobs committed en C1 son **exactamente** los
blobs rescatados del índice huérfano, sin reconstrucción manual.

---

## 2 — C1 SCOPE

```
git show --stat --oneline HEAD
→ ccd2e4e fix: preserva la identidad durable de transición de escena
   src/dm_agent/estado/coordinador.py    |  26 +++-
   tests/test_scene_durable_ownership.py | 240 ++++++++++++++++++++++++++++++++++
   2 files changed, 262 insertions(+), 4 deletions(-)

git show --name-status HEAD
→ M  src/dm_agent/estado/coordinador.py
→ A  tests/test_scene_durable_ownership.py
```

**PASS.** Sólo **esos dos paths**. `git diff --name-only HEAD^ HEAD` no lista nada más:
**0 PLAN, 0 kernel, 0 W14, 0 R1-06, 0 R2**.

---

## 3 — RECOVERY EVIDENCE (auditoría independiente post-reboot)

Leído `RECUPERACION-POST-REBOOT-F-W14-02.md`. Describe con fidelidad:

- worktree `/tmp/dm-agent-r1-05-fw14-02` **perdido** con el reboot;
- **0 commits** previos (C1/C2 no existían);
- **índice huérfano** superviviente en `.git/worktrees/dm-agent-r1-05-fw14-02/index`;
- **blobs supervivientes** extraídos con `git cat-file` y verificados con `git hash-object`;
- **nuevo C1** `ccd2e4e…` construido sólo desde esos blobs.

**Verificación independiente (no confía en la evidence):**

```
git worktree list
→ /home/ajujo/Lab/Workspace/dm-agent                        8700ce5 [main]
→ /home/ajujo/Lab/Worktrees/...-recovery                    ccd2e4e [r1-05-fw14-02-recovery]
→ /tmp/dm-agent-r1-05-fw14-02                               8700ce5 (detached HEAD) prunable

ls /tmp/dm-agent-r1-05-fw14-02        → GONE (coherente)

git cat-file -t e1af70a…   → blob        (objeto presente en el object store)
git cat-file -t 4e9bd79…   → blob

# índice huérfano (sin mutarlo):
GIT_INDEX_FILE=<common>/worktrees/dm-agent-r1-05-fw14-02/index git ls-files -s
→ 100644 03a8d1f2… scripts/r1_05/escenarios_coordinador.py   (sin cambio vs HEAD)
→ 100644 e1af70aa… src/dm_agent/estado/coordinador.py
→ 100644 4e9bd79a… tests/test_scene_durable_ownership.py

GIT_INDEX_FILE=<orphan> git diff-index --cached --name-status HEAD   → (vacío)
GIT_INDEX_FILE=<orphan> git write-tree                               → 9639e4a7fc785d0ddfd98637363abe8ac7567478
git rev-parse HEAD^{tree}                                            → 9639e4a7fc785d0ddfd98637363abe8ac7567478
```

**PASS — RECOVERY CHAIN VALID.** El árbol del índice huérfano es **idéntico** al árbol de
C1 (`9639e4a7…`). La metadata huérfana sigue `prunable` (no se ejecutó `worktree prune`).
La evidence **no** afirma que el artifact Sol closure original se recuperase: declara que
la evidence original de `/tmp` se **perdió** y no se fabricó
(`ADJUDICACION-F-W14-02.md §6`, `RECUPERACION… §5`).

---

## 4 — AUTORIDAD

Releídas literalmente: **NK7.2** (paso 2, reglas 2/4/5), **NK9.5** (`applied_scene_subops`,
`escena_target`, escena en el COMMIT, un productor), **NK15/A34**, **§7.4 R1-05-153**,
**R1-05-K1.10**, **R1-05-13bis**, **I-22**, **G-23**, **G-28**, **G-33**. La evidence
regenerada **no** se usó como autoridad primaria.

Cláusulas load-bearing confirmadas en
`doc/specs/2026-09-22-r1-05-kernel-normativo.md` (APPROVED/CANONICAL):

- NK1.5 (`:512-519`): `escena_origen`/`escena_destino_normalizada` son «sólo
  `escena.transicionar`».
- `:1001-1017`: caso escena = apéndice a `N`, subop `APPEND_BACKED` con `PruebaAppend` y
  `escena_destino_normalizada` persistida antes del efecto; `tags[1]` = posición fija.
- NK7.2 paso 2 (`:2148-2168`) y regla 4 (`:2172`): iterar `dueño.efecto`, ordenar por
  `effect_seq`, y la escena `APPLIED` **está dentro** del contexto.
- NK9.5 (`:3133-3148`): fórmula `escena_target := destino de la APPLIED de MAYOR
  effect_seq`; `escena_actual` se materializa sólo en el COMMIT; `transicion_escena` tiene
  **UN** productor.
- NK15/A34 (`:4709`): una escena `APPLIED` aparece en el contexto reconstruido.
- R1-05-153 (`doc/specs/2026-09-21-…:1267-1288`) y R1-05-18/K1.10 (`:1290-1315`).
- G-23 (`:4713`), G-28 (`:4718`), G-33 (`:4723`), I-22 (`:1416`), R1-05-13bis (`:620`).

---

## 5 — OWNER

Historia Git del camino productivo:

```
git log --oneline -- src/dm_agent/estado/coordinador.py (recorte)
→ 91386fb feat: integra planificación durable de tool calls en R1-05   (W7)
→ 1ef93b7 feat: amplía el núcleo durable para batches y efectos         (W9)
→ ccd2e4e fix: preserva la identidad durable de transición de escena    (F-W14-02)

git blame:
  869  construir_efecto_n            → 91386fb (W7)   # infra/default genérico, nombre="n.registrar"
  1005 publicar_invocacion_planificada → 91386fb (W7) # firma del publicador
 1149-1157 subop de N en el publicador → 1ef93b7 (W9) # mapping productivo de appends
 1273 inscribir_entrada_diferida     → 1ef93b7 (W9)    # appends diferidos
 1316-1322 subop de N diferida        → 1ef93b7 (W9)
```

**OWNER = W9.** W7 (`91386fb`) aporta el default genérico `n.registrar` y el constructor
del efecto; **W9 (`1ef93b7`)** es quien inscribe productivamente los appends diferidos a `N`
y quien debía clasificar la entrada. El fix vive en `1ef93b7`+ el call-site semántico.
W14 no introdujo el defecto (sólo lo hizo visible al exigir A34).

---

## 6 — ROOT CAUSE

El código real (padre `8700ce5`) muestra, en los cuatro call-sites del camino durable:

- `escena_destino_normalizada=None`
- `nombre="n.registrar"`

Es decir, **toda** entrada `N` (incluida `transicion_escena`) se materializaba como subop
genérica `n.registrar` y el destino se perdía como `None`. Consecuencia verificable:
`escena_target` (`commit.py:420-438`), que filtra `nombre == "escena.transicionar"` y
`escena_destino_normalizada is not None`, no hallaba ninguna escena APPLIED y devolvía el
predecesor ⇒ `M.escena_actual` no avanzaba. Root cause **documental = código real**.
**CONFIRMED.**

---

## 7 — CLASIFICACIÓN

`_clasificar_entrada_n` (`coordinador.py:3361-3375`) discrimina por **metadata
estructurada**: `entrada.tipo == "transicion_escena"`. NO usa texto libre, substring
narrativo, hardcode `cripta_a34` ni alias duplicado. `grep -rn "cripta_a34" src/` → **NONE**.

**PASS.**

---

## 8 — FALSE POSITIVES

Sonda sobre `_clasificar_entrada_n` (copia aislada):

```
tipo="escena"             → ("n.registrar", None)
tipo="resumen"            → ("n.registrar", None)
tipo="nota" con tags[0]="texto con escena.transicionar" → ("n.registrar", None)
```

Una entrada no escena **nunca** produce `escena.transicionar`. **PASS.**

---

## 9 — FALSE NEGATIVES

```
tipo="transicion_escena" tags=["transicion","cripta_a34",…] → ("escena.transicionar","cripta_a34")
tipo="transicion_escena" tags=["transicion","cripta_b",…]   → ("escena.transicionar","cripta_b")
```

Más de un destino válido clasifica correctamente; no hay hardcode. **PASS.**

---

## 10 — DESTINO

`_clasificar_entrada_n` sella `tags[1]` (datos ya normalizados por `normalizar_destino` en
`escena.py:478-488`, con `tags=[“transicion”, destino_normalizado, enfoque, personaje_id]`).
No reparsea `titulo`/contenido y no duplica el normalizador. La admisión
(`validacion_estricta.py:551-557`) revalida `tags[0]=="transicion"` y `tags[1]` no vacío.

**PASS — DESTINO SEALED.**

---

## 11 — ONE EFFECT / ONE OWNER / ONE PROOF

- UN append físico a `N` (familia `GestorMemoriaNarrativa.registrar_entrada`).
- UNA subop owner: `escena.transicionar` **o** `n.registrar`, nunca ambas para el mismo
  efecto (la función devuelve una sola tupla y el efecto es el mismo objeto).
- UNA `PruebaAppend` (sin cambio).
- El test `test_escena_transicionar_inscribe_subop_semantica` asserta
  `duenos = [s for s in u.suboperaciones if s.efecto is efecto]; len(duenos)==1` y
  `not any(s.nombre=="n.registrar")`.

**PASS.**

---

## 12 — WRITER

Diff de C1: **sólo** cambian `escena_destino_normalizada` y el `nombre` de la subop. No
cambian `clase` (`APPEND_BACKED`), `prueba` (`PruebaAppend`), `writer_family`
(`GestorMemoriaNarrativa.registrar_entrada`) ni la vía de persistencia. Ninguna nueva vía,
ningún writer directo.

**PASS.**

---

## 13-24 — CICLO DE VIDA

| propiedad | base | resultado |
|---|---|---|
| **13 INTENT** | `test_escena_transicionar_inscribe_subop_semantica`: subop `escena.transicionar`, destino `cripta_a34`, estado `INTENT`, `escena_target(u)==previa` | **NO TARGET / PASS** |
| **14 APPLIED** | `test_escena_applied_conserva_identidad_y_destino`: misma subop, mismo `effect_seq`, `APPLIED`, sin duplicar | **TARGET / PASS** |
| **15 NOT_APPLIED** | `test_escena_target_solo_avanza_con_applied`: `NOT_APPLIED`/`UNDECIDABLE` → `previa`; APPLIED → destino | **REPLAY / PASS** |
| **16 UNDECIDABLE** | `escena_target` la excluye; `PREPARE_LEGAL` bloquea el commit (`commit.py:425`, `coordinador.py:1876`); fail-closed, 0 escrituras | **FAIL-CLOSED / PASS** |
| **17 MULTIPLE APPLIED** | `test_escena_target_toma_la_de_mayor_effect_seq`: gana el mayor `effect_seq`; `commit.py:437` `max(..., key=effect_seq)` | **PASS** (ver nota) |
| **18 COMMIT** | `test_commit_materializa_m_escena_actual`: `M.escena_actual=="cripta_a34"`, pending eliminado | **MATCH / PASS** |
| **19 CANONICAL COMMIT** | full suite verde + `recomponer_target` (`commit.py:530`) fija `escena_actual`; `ConfirmedEventAnchor` intacto (no tocado por C1) | **MATCH / PASS** |
| **20 RETRY** | `test_crash_tras_apply_antes_de_commit_recovery_m_escena`: `N.count(b"transicion_escena")==1`; `effect_seq` estable | **IDEMPOTENT / PASS** |
| **21 CRASH BEFORE EFFECT** | INTENT durable + recovery por la misma APPEND_BACKED; generic W13 (22 passed) demuestra exactly-once del append `N` | **EXACTLY-ONCE / PASS** |
| **22 CRASH AFTER EFFECT** | re-adjudicación física detecta el append, no re-apenda; generic W13 + `_reclasificar`/`publicar_efecto_aplicado` | **EXACTLY-ONCE / PASS** |
| **23 CRASH AFTER APPLIED** | test owner explícito (crash pre-COMMIT, `M` sin avanzar, recovery commitea) | **EXACTLY-ONCE / PASS** |
| **24 SECOND RESTART** | `test_w13_r1_second_restart_idempotente` (W13) + `N.count==1` en el test owner; mismo mecanismo | **IDEMPOTENT / PASS** |

**Nota (17) — observación LOW de wording, NO blocker.** La cláusula NK9.5 contiene una
tensión interna: el pseudocódigo load-bearing dice `destino de la de MAYOR effect_seq`
(kernel `:3141`) y NK7.2 regla 4 (`:2172`) + A38 mandan ordenar por `effect_seq`; la prosa
de «Reglas» añade «el orden es `subop_seq`» (kernel `:3147`; mismo wording en v9 §7.6
regla 5). El producto implementa **`effect_seq`** (`commit.py:437`), que es la fórmula
load-bearing. En todas las rutas productivas `effect_seq` y `subop_seq` se inscriben de
forma monótona conjunta (cada `append` incrementa `effects_enrolled` y `len(suboperaciones)`),
por lo que **no existe mismatch ejecutable observable**; sólo diverge en artefactos
manipulados (el clon del test). Se registra como observación documental LOW, no como
finding. **PASS.**

---

## 25 — TESTS OWNER

```
pytest tests/test_scene_durable_ownership.py -q → 6 passed
```

Los 6 tests (240 líneas) **no** son wrappers: crean storage real (`w6.montar_campaña`),
publican `ToolInvocationBatch`/`ToolInvocationPlan`, ejecutan `ejecutar_invocacion`,
dirigen `TurnoDurable.ejecutar_normal`, y uno inyecta un crash con `monkeypatch` sobre
`commit_unidad` y reanuda. Cubren representación durable, `escena_target`, `M.escena_actual`
y recovery.

**PASS.**

---

## 26 — SENSITIVITY (copias aisladas `/tmp`, `git archive HEAD`)

| S | mutación | resultado |
|---|---|---|
| **S1** | `_clasificar_entrada_n` devuelve `("n.registrar", destino)` | **6 failed** → RED |
| **S2** | `_clasificar_entrada_n` devuelve `("escena.transicionar", None)` | **5 failed, 1 passed** → RED |
| **S3** | `escena_target` devuelve siempre el predecesor | **4 failed, 2 passed** → RED |
| **S4** | se elimina el filtro `estado == APPLIED` (INTENT contribuye) | **1 failed** (`test_escena_target_solo_avanza_con_applied`) → RED |
| **S5** | `recomponer_target` fija `escena_actual=escena_previa` (commit no actualiza `M`) | **2 failed** → RED |

Baseline del mismo árbol aislado: 6 passed. La corrección es **load-bearing**.

**PASS.**

---

## 27 — W13 EQUIVALENCE

W13 (`tests/test_e2e_crash_matrix.py`, 22 passed) cubre durability/replay de `APPEND_BACKED`
de `N` genérico con proceso hijo real y `SIGKILL`. Los 6 tests nuevos cubren
**específicamente** la metadata de escena (`tipo`/`tags[1]`), `escena_target`, `M.escena_actual`
y recovery. El efecto de escena **no** añade una clase/writer/prueba nueva (sigue siendo
`APPEND_BACKED` + `PruebaAppend` + misma familia); sólo cambia el nombre semántico de la
subop y el campo de destino. Ambos conjuntos juntos cubren la propiedad.

**JUSTIFIED.**

---

## 28-34 — GATES FOCALES Y FULL

Comandos exactos (desde el worktree, `PYTHONPATH="$PWD/src"`):

| gate | comando | resultado |
|---|---|---|
| **W13 (§32)** | `pytest tests/test_e2e_crash_matrix.py -q` | **22 passed** |
| **W12 (§28)** | `pytest tests/test_auditoria_guards_r1_05.py tests/test_auditoria_rutas_mutacion.py -q` | **95 passed** |
| **W11 (§29)** | `pytest tests/test_arranque_precedencia.py tests/test_bootstrap.py tests/test_bootstrap_abort.py tests/test_arranque_producto_e2e.py tests/test_arranque_crash.py -q` | **49 passed** |
| **W10 (§30)** | `pytest tests/test_bitacora_proyeccion.py tests/test_bitacora_crash.py -q` | **49 passed** |
| **W9 focal (§31)** | `pytest tests/test_bucle_producto_e2e.py tests/test_bucle_reanudacion.py tests/test_w9_cierre_final.py tests/test_w9_appends_diferidos.py tests/test_w9_planificadores_append_llm.py tests/test_w9_tool_coverage.py -q` | **58 passed** |
| **W9 amplio (§31)** | `pytest tests/test_bucle_*.py tests/test_w9_*.py -q` | **92 passed** |
| **W0b (§33)** | `pytest tests/test_r1_05_harness_selfcheck.py -q` | **15 passed** |

No se exigió 85 (proviene de otra selección de ficheros). **TODAS INTACTAS.**

### FULL (§34)

```
ruff check src tests scripts           → All checks passed!
ruff format --check src tests scripts   → 299 files already formatted
mypy src/dm_agent                       → Success: no issues found in 90 source files
python scripts/check_linea_base.py      → ✓ contrato de regresión válido (sin re-anclar)
python scripts/check_perfil.py          → ✓ configuración válida
python -m pytest -q                     → 3220 passed in 238.58s
```

Verificación independiente del delta (§35, §9): `git archive 8700ce5` en `/tmp` →
`pytest --collect-only -q` → **3214 tests collected** y el fichero
`tests/test_scene_durable_ownership.py` **ausente**. Por tanto **3220 = 3214 + 6**, sin
rebaseline.

**FULL 3220 GREEN.**

---

## 36-38 — FRONTERAS

```
git diff HEAD^ HEAD -- doc/specs/2026-09-22-r1-05-kernel-normativo.md  → (vacío)  KERNEL UNCHANGED
git diff HEAD^ HEAD -- doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md → (vacío)  PLAN UNCHANGED
git show --name-only HEAD → {src/dm_agent/estado/coordinador.py, tests/test_scene_durable_ownership.py}
```

- **R1-06/R2 (`§37`)**: 0 migración (`scripts/migraciones/` no tocado), 0 legacy repair, 0
  schema migration, 0 `EscenaActual` rica (`grep EscenaActual` → vacío), 0 chapter/script/timeline.
- **MAIN (`§38`, read-only)**: `git rev-parse HEAD` = `8700ce588e50ba91bec60d9608ece119c34c9b0f`
  (W14 intacto), branch `main`, **0 staged** (`git diff --cached --stat` vacío), **sin
  `.scratch/r1-05-impl/f-w14-02/`**. Observación: main presenta un working tree sucio
  preexistente (`doc/plans/…`, `docs/ARQUITECTURA.md`, `tests/test_bucle_normal_unit.py`) que
  no menciona F-W14-02 ni el fix, y que es ajeno a esta recuperación (ésta nunca mutó main).

**KERNEL DIFF = 0 · PLAN DIFF = 0 · R1-06 INTACTO · R2 = 0 · MAIN INTACTO.**

---

## 39 — CLOSURE TABLE

| eje | veredicto |
|---|---|
| F-W14-02 | **CLOSED** |
| C1 BYTE IDENTITY | **CONFIRMED** (`e1af70a…`, `4e9bd79…`; árbol índice huérfano == árbol C1 `9639e4a7…`) |
| RECOVERY CHAIN | **VALID** (metadata `prunable`, blobs presentes, sin fabricación) |
| OWNER | **W9** (W7 = infra/default genérico) |
| ROOT CAUSE | **CONFIRMED** (`n.registrar` + `escena_destino_normalizada=None`) |
| SUBOP | **CORRECT** (`escena.transicionar` por `tipo`) |
| DESTINO | **SEALED** (`tags[1]` ya normalizado) |
| APPEND_BACKED | **PASS** |
| ONE EFFECT | **PASS** |
| ONE OWNER | **PASS** |
| ONE PROOF | **PASS** |
| INTENT | **NO TARGET** |
| NOT_APPLIED | **REPLAY** |
| APPLIED | **TARGET** |
| UNDECIDABLE | **FAIL-CLOSED** |
| M | **CORRECT** |
| COMMIT | **MATCH** |
| RETRY | **IDEMPOTENT** |
| CRASH | **EXACTLY-ONCE** |
| SECOND RESTART | **IDEMPOTENT** |
| W13 EQUIVALENCE | **JUSTIFIED** |
| W12 | **INTACT** (95) |
| W11 | **INTACT** (49) |
| W10 | **INTACT** (49) |
| W9 | **INTACT+FIX** (58 focal / 92 amplio) |
| KERNEL | **UNCHANGED** |
| PLAN | **UNCHANGED** |
| R1-06 | **INTACT** |
| R2 | **0** |
| FULL | **GREEN** (3220) |

---

## 40 — OUTPUT

Único artefacto creado:
`.scratch/r1-05-impl/f-w14-02/VERIFICACION-SOL-F-W14-02-PRODUCT-CLOSURE-POST-REBOOT.md`.
No se editó producto, tests, evidence previa, ni se hizo staging/commit.

---

# VEREDICTO

**R1-05 · F-W14-02 · PRODUCT CLOSURE POST-REBOOT · APROBADO**

- **0 Critical**
- **0 Moderate**

- C1 BYTE IDENTITY **CONFIRMED**
- POST-REBOOT RECOVERY **VALID**
- F-W14-02 **CLOSED**
- OWNER **W9**
- ROOT CAUSE **CONFIRMED**
- `escena.transicionar` DURABLE IDENTITY **CORRECT**
- `escena_destino_normalizada` **SEALED**
- ONE EFFECT / ONE OWNER / ONE PROOF
- INTENT **NO TARGET**
- NOT_APPLIED **REPLAY**
- APPLIED **SCENE TARGET**
- UNDECIDABLE **FAIL-CLOSED**
- `M.escena_actual` **CORRECT**
- CANONICAL COMMIT **MATCH**
- RETRY **IDEMPOTENT**
- CRASH/RECOVERY **EXACTLY-ONCE**
- SECOND RESTART **IDEMPOTENT**
- W13 EQUIVALENCE **JUSTIFIED**
- W12 **INTACTA** · W11 **INTACTA** · W10 **INTACTA** · W9 **INTACTA + FIX**
- **0 KERNEL CHANGE** · **0 PLAN CHANGE**
- R1-06 **INTACTO** · **0 R2**
- FULL **3220 GREEN**

**READY FOR EVIDENCE COMMIT C2.**

No se crea C2. **Y PARA.**
