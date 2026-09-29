# R1-05 W9 — MAPA DE INTEGRACIÓN GIT (read-only)

> Autoridad: petición de partición W9. **READ-ONLY**: no se editó producto, tests,
> evidencia ni adjudicaciones; no hubo staging, commit, reset, clean, stash, add ni
> restore. Único artefacto creado: este documento.
> HEAD: `9c68eee909dadd4765f325e657ff3f1604eadb29`.
> Review de cierre: `.scratch/r1-05-impl/w9/VERIFICACION-SOL-W9-FINAL-C1-MICRO-CLOSURE.md`
> (0 Critical, 0 Moderate; `pytest -q` = 3062 passed).

---

## 0. RESULTADO EJECUTIVO

- La partición conceptual A/B/C/D/E **no es directamente ejecutable por hunks puros**.
- Dos entrelazamientos reales obligan a decisiones de fusión:
  1. **F-08 ↔ W7** comparten `ContextoUnidad.publicar_invocacion_planificada` y
     `validar_U._validar_tool_plans`; un commit F-08 "solo F-08" exige cirugía de línea
     (no es un subconjunto de hunks limpio).
  2. **W6/W7 ↔ W9** comparten ficheros de test (`test_w6_domain_transition.py`,
     `test_w9_appends_diferidos.py`); sus tests W9 importan producto W9.
- `FINAL-C1` **sí** es un commit propio verde: `commit.py`/`ancla_commit.py` no
  referencian símbolos W7/W9 (verificado: no hay `tool_batches|appends_diferidos|
  dominios|TransicionDominio` en `commit.py`).
- **`FINAL-C1` NO debe ir después de W9.** El bug que corrige solo es alcanzable
  productivamente cuando W9 enruta transiciones de dominio; debe ir **antes** de W9
  (o dentro). Colocarlo después reproduce un rojo intermedio prohibido por §16.
- **Propuesta: 5 commits** (4 de código + 1 de evidencia). Fallback si no se autoriza
  cirugía de línea: **4 commits** fusionando F-08+W6+W7 en un "kernel durable core".

---

## 1. HEAD / STATUS

```
git rev-parse HEAD        → 9c68eee909dadd4765f325e657ff3f1604eadb29   ✓ exacto
git status --short        → 35 tracked modified + 207 untracked
git diff --cached --stat  → (vacío)                                     ✓ 0 staged
git diff --check          → (sin salida)                                 ✓ limpio
git diff --shortstat      → 35 files changed, 6260 insertions(+), 2477 deletions(-)
```

**Discrepancia con el estado reportado.** El cierre declara «153 untracked». El árbol
real tiene **207**. Diferencia: el conteo de cierre excluía tooling de agente
(`.claude/` 2, `.qwen/` 17), raíz (`context.md`, `gauntlet-overrides.md`,
`review-spec.md`, `review-standards.md`) y otros artefactos. El conteo real, por
directorio:

```
82  .scratch/r1-05-recon/      31  .scratch/r1-05-impl/    29  .scratch/r1-02/
12  .scratch/r0-baseline/      17  .qwen/                   3  src/dm_agent/
 3  doc/plans/                 16  tests/                   2  .claude/
 2  scripts/                    4  raíz                    2  .scratch restantes
```

---

## 2. INVENTARIO TRACKED (35) — ownership por path

`±` = `git diff --numstat`. Ownership «mixto» ⇒ requiere staging por hunk.

| # | path | tipo | +/− | ownership | mixto |
|---|---|---|---|---|---|
| 1 | `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` | doc | 24/2 | F-08 + W9 | **SÍ** |
| 2 | `doc/specs/2026-09-21-r1-05-checkpoint-autosave-coherente.md` | doc | 5/5 | F-08 | no |
| 3 | `doc/specs/2026-09-22-r1-05-kernel-normativo.md` | doc | 89/27 | F-08 + W6 + W7 + FINAL-C1 | **SÍ** |
| 4 | `src/dm_agent/esquemas/unidad.py` | src | 23/5 | F-08 + W7 | **SÍ** |
| 5 | `src/dm_agent/estado/ancla_commit.py` | src | 16/2 | FINAL-C1 | no |
| 6 | `src/dm_agent/estado/commit.py` | src | 145/22 | FINAL-C1 | no |
| 7 | `src/dm_agent/estado/coordinador.py` | src | 842/115 | F-08 + W6 + W7 + W9 | **SÍ** |
| 8 | `src/dm_agent/estado/planificacion.py` | src | 61/8 | W7 + F-08 (wording) | **SÍ** |
| 9 | `src/dm_agent/estado/validador_u.py` | src | 197/10 | F-08 + W7 | **SÍ** |
| 10 | `src/dm_agent/herramientas/aventura.py` | src | 277/56 | W9 | no |
| 11 | `src/dm_agent/herramientas/combate.py` | src | 1373/871 | W9 | no |
| 12 | `src/dm_agent/herramientas/condiciones.py` | src | 301/199 | W9 | no |
| 13 | `src/dm_agent/herramientas/dados.py` | src | 100/44 | W9 | no |
| 14 | `src/dm_agent/herramientas/entidades.py` | src | 224/35 | W9 | no |
| 15 | `src/dm_agent/herramientas/ficha.py` | src | 180/92 | W9 | no |
| 16 | `src/dm_agent/herramientas/hp_xp.py` | src | 730/471 | W9 | no |
| 17 | `src/dm_agent/herramientas/inventario.py` | src | 544/354 | W9 | no |
| 18 | `src/dm_agent/herramientas/narrativa.py` | src | 99/33 | W9 | no |
| 19 | `src/dm_agent/herramientas/planificadores.py` | src | 145/12 | W9 | no |
| 20 | `src/dm_agent/herramientas/resumen.py` | src | 206/29 | W9 | no |
| 21 | `src/dm_agent/herramientas/sesion.py` | src | 161/29 | W9 | no |
| 22 | `src/dm_agent/memoria/cierre_sesion.py` | src | 14/4 | W9 | no |
| 23 | `src/dm_agent/nucleo/bucle.py` | src | 157/5 | W9 | no |
| 24 | `src/dm_agent/persistencia/sesion.py` | src | 7/0 | W9 | no |
| 25 | `tests/_r1_05_harness/w5.py` | test | 21/0 | FINAL-C1 | no |
| 26 | `tests/test_auditoria_writers_directos.py` | test | 134/0 | W9 | no |
| 27 | `tests/test_capacidad_internal.py` | test | 19/7 | W9 | no |
| 28 | `tests/test_cli.py` | test | 1/0 | W9 | no |
| 29 | `tests/test_commit_gates.py` | test | 100/0 | FINAL-C1 | no |
| 30 | `tests/test_mutabilidad_efectos_reales.py` | test | 2/2 | F-08 (rename) | no |
| 31 | `tests/test_tool_batch_schema.py` | test | 1/1 | F-08 (rename) | no |
| 32 | `tests/test_tool_plan_crash.py` | test | 1/1 | F-08 (rename) | no |
| 33 | `tests/test_tool_plan_recovery.py` | test | 10/10 | F-08 (rename) | no |
| 34 | `tests/test_tool_planning.py` | test | 25/25 | F-08 (rename) | no |
| 35 | `tests/test_turno_pendiente_schema.py` | test | 26/1 | F-08 (rename + 2 tests) | no |

Suma tracked: 35 files, +6260 / −2477. No hay ficheros eliminados ni renombrados.

---

## 3. INVENTARIO UNTRACKED (207) — clasificado

### A. Producto necesario W9 (incluir en C-W9)
```
src/dm_agent/nucleo/turno_durable.py                     (732 líneas, W9)
src/dm_agent/herramientas/planificadores_dominio.py      (W9; importa TransicionDominio → W7)
src/dm_agent/herramientas/planificadores_lectura.py      (W9)
scripts/r1_05/escenarios_w9.py                           (W9; consumido por test_bucle_crash_w9_harness)
```

### B. Tests necesarios
```
F-08 (C-F08):
  tests/test_tool_multi_batch.py
  tests/test_kernel_f08_consistency.py        (audit normativo; lee kernel/PLAN)
W6+W7 (C-KERNEL) — MIXTOS, requieren split de fichero:
  tests/test_w6_domain_transition.py          (W6 + W7 + W9)
  tests/test_w9_appends_diferidos.py          (W7 validar_U + W9 e2e)
W9 (C-W9):
  tests/test_bucle_control_cierre.py
  tests/test_bucle_control_nueva.py
  tests/test_bucle_crash_stages.py
  tests/test_bucle_crash_w9_harness.py
  tests/test_bucle_normal_unit.py
  tests/test_bucle_producto_e2e.py
  tests/test_bucle_reanudacion.py
  tests/test_bucle_tool_unit.py
  tests/test_bucle_turno_confirmar_interno.py
  tests/test_w9_planificadores_append_llm.py
  tests/test_w9_cierre_final.py
  tests/test_w9_tool_coverage.py
```

### C. Doc/kernel/PLAN
Los documentos de autoridad están **tracked y modificados** (§2). No hay doc/kernel
W9 untracked. Los 3 `doc/plans/` untracked son de tickets anteriores (ver E).

### D. Evidence `.scratch` relevante
```
.scratch/r1-05-impl/w9/*    (19 ficheros)  → evidencia W9 (incluye HOTFIX-W6 y GENERALIZACION-W7)
.scratch/r1-05-impl/f08/*   ( 5 ficheros)  → evidencia F-08
```

### E. Preexistente / migración / ajeno (EXCLUIR del staging W9)
```
.claude/audit-vision/*        (2)   tooling de agente
.qwen/**                      (17)  tooling de agente
context.md · gauntlet-overrides.md · review-spec.md · review-standards.md  (4)  raíz, ajeno
scripts/_regreso/diferencial.py.bak-unicode (1)  backup
.scratch/r1-02/**             (29)  ticket R1-02
.scratch/r0-04/ · r0-baseline/(12) · r1-03/ · r1-04-recon/ · r1-recon/   preexistentes
.scratch/recon-campaign-selection.md · recon-persistence-context.md        preexistentes
.scratch/r1-05-impl/w4/probes/**  (5)  probes dev no versionados por convención
.scratch/r1-05-impl/w5/probes-final/ · probes-review/ (2)  idem
doc/plans/2026-09-06-f5.10.2-*.md · 2026-09-09-r0-3-*.md · 2026-09-14-r1-02-*.md
```

### F. Dudoso — recon R1-05 untracked (82)
```
.scratch/r1-05-recon/ADJUDICACION-D12..D20*.md
.scratch/r1-05-recon/ADJUDICACION-KERNEL-CORRECCION-1..4*.md
.scratch/r1-05-recon/ADJUDICACION-EXTRACCION-KERNEL*.md
.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-1..8*.md
.scratch/r1-05-recon/DECISION-D11..D20*.md · DECISION-DISENO*.md
.scratch/r1-05-recon/SIMULACION-*.md · SPEC-REVIEW-SOL-RAW-findings.md
.scratch/r1-05-recon/VERIFICACION-*.md
```
Convención real: `.scratch/r1-05-recon/` **sí se versiona** (commits `9e0e87a` y
`b19521e`, ancestros de HEAD), pero en commits de cierre documental propios, no en la
evidencia de wave. Decisión: **no** son requisito de bisectabilidad de W9; versionar en
un commit `docs:`/`test:` de cierre aparte si se desea (ver §11).

---

## 4. OWNERSHIP POR HUNK EN FICHEROS MIXTOS

### 4.1 `src/dm_agent/esquemas/unidad.py` (23/5)
- `@@ -710,30` docstring `U.tool_batches` → **F-08**.
- `@@ -742,25` campo `appends_diferidos` → **W7**.
- `@@ -841,83` `version_schema: 1→2` + `tool_batch`→`tool_batches` → **F-08**.
→ **Separable por hunk.**

### 4.2 `src/dm_agent/estado/planificacion.py` (61/8)
- `@@ -5` docstring `U.tool_batch`→`U.tool_batches` → **F-08**.
- `@@ -46,49` `TransicionDominio`, `PlanInvocacion.dominios`, `mutante`,
  `n_efectos_dominio` → **W7**.
- `@@ -98,43` `items()` + docstring `tool_batches` → **W7** (el `items()` es apoyo de
  `planificadores.py` W9, pero vive aquí con W7).
→ **Separable por hunk.**

### 4.3 `src/dm_agent/estado/validador_u.py` (197/10)
- imports `Invocacion`, `ToolInvocationPlan`, `WRITER_APPEND_N`, `_batch_id` → F-08 (los
  tres primeros) + W7 (`WRITER_APPEND_N`).
- `_validar_tool_plans` (`@@ -449,25 +455,206`):
  - plural `tool_batches`, unicidad `batch_id`, recomputo `batch_id`/`invocation_id`,
    contigüidad por batch, F2 (`ordinal`/`tool`/`args`) → **F-08**;
  - reclamación global de `effect_seq` y llamada `_validar_appends_diferidos` → **W7**.
- `_mismatch_receta_efecto` + `_validar_appends_diferidos` (funciones nuevas) → **W7**.
- `@@ -499,7` gate `version_schema != 2` → **F-08**.
→ **Entrelazado dentro de una función**; requiere split de línea entre los bloques
  F-08 y W7 (el bloque W7 está al final del bucle y en las funciones auxiliares).

### 4.4 `src/dm_agent/estado/coordinador.py` (842/115)
- `_FAMILIAS_FISICAS` (`@@ -238`), `_ejecutar_transicion_dominio` (`@@ -339`),
  `_clasificar_evento`/`_cross_check_dominio` (`@@ -2873`), `recover_effect` +
  `reparar_r0_03` → **W6**.
- `construir_efecto_dominio`/`construir_efecto_evento` (`@@ -758`),
  `publicar_invocacion_planificada` (`@@ -767`…`@@ -850`), `_construir_tool_invocation_plan`
  (`@@ -926`), `_mismo_plan_semantico` (`@@ -2781`,`@@ -2805`), recetas diferidas en
  recovery (`@@ -2148`…) → **W7**.
- `publicar_tool_batch` plural (`@@ -1233`…`@@ -1264`), `_batch_completo` (`@@ -2558`,
  `@@ -2757`), plural en `_reanudar_invocaciones` (`@@ -2167`) → **F-08**.
- `cerrar_ejecucion`, routing de public planners, `ContextoUnidad` routing → **W9**.
→ **Entrelazado dentro de `publicar_invocacion_planificada`**: resolución plural de
  batch (F-08) y publicación de efectos de dominio/diferidos (W7) en los mismos hunks.
  `git add -p` con `s`/`e` es viable pero tedioso.

### 4.5 `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (89/27)
| hunk | línea base | ownership |
|---|---|---|
| `@@ -323` / `@@ -342` | ConfirmedEventAnchor / NK1.4 | FINAL-C1 (323) + F-08 (342) |
| `@@ -1598`…`@@ -1703` | NK4.7-bis plural + regla 9 appends | F-08 + W7 |
| `@@ -1776`/`@@ -1807` | NK1.7-bis dominio | W6/W7 |
| `@@ -2354`/`@@ -2395` | BEGIN versión | F-08 |
| `@@ -3331`/`@@ -3372` | admitir_unidad gate | F-08 |
| `@@ -4003`…`@@ -4223` | NK12.2 f-quater plural + appends | F-08 + W7 |
| `@@ -4673`/`@@ -4734` | A59 | F-08 |
| `@@ -4843`/`@@ -4904` | H5/H6/H17 | F-08 |
→ **Split por hunk.**

### 4.6 `doc/plans/2026-09-23-...md` (24/2)
- `@@ -425`, `@@ -928` singular→plural → **F-08**.
- `@@ -1135,+22` nota de integración `CONTROL` W8b/W9 → **W9**.
→ **Split por hunk.**

### 4.7 `doc/specs/2026-09-21-...md` (5/5)
- `@@ -478`, `@@ -2148`, `@@ -3321`, `@@ -3656`: refs exactas versión `1`→`2` → **F-08**.

### 4.8 Tests tracked compartidos
- `test_tool_planning.py`, `test_tool_plan_recovery.py`, `test_tool_plan_crash.py`,
  `test_mutabilidad_efectos_reales.py`, `test_tool_batch_schema.py`,
  `test_turno_pendiente_schema.py`: **F-08 puro** (rename `tool_batch`→`tool_batches`,
  +2 tests schema). Verificado: su diff solo toca `tool_batch`.
- `test_commit_gates.py` (bloque `test_c1_f..l`) + `w5.py`: **FINAL-C1**.
- `test_auditoria_writers_directos.py`, `test_capacidad_internal.py`, `test_cli.py`: **W9**.

---

## 5. DEPENDENCY GRAPH (derivado de imports/símbolos/tests, no supuesto)

```
FINAL-C1 (commit.py, ancla_commit.py)
   └─ sin dependencias de W6/W7/W9 (verificado: commit.py no usa
      tool_batches/appends_diferidos/dominios/TransicionDominio)

F-08 (unidad.tool_batches, v2)
   └─ requisito de: W9 (turno_durable usa u.tool_batches;
      coordinar publicar_tool_batch plural; validador plural)

W6 (executor/classifier/recovery dominio)
   └─ requisito de: W7 (los efectos DOMAIN_TRANSITION_STATE publicados
      por W7 se ejecutan/clasifican por W6; ver _FAMILIAS_FISICAS)

W7 (TransicionDominio, dominios, appends_diferidos, validar_U)
   ├─ usa: W6 (clasificación/executor de dominio)
   ├─ usa: F-08 (la validación de appends vive en _validar_tool_plans plural)
   └─ requisito de: W9 (planificadores_dominio importa TransicionDominio;
      planificadores.py registra dominio; turno_durable usa el registro)

W9 (turno_durable, bucle, planners, tools)
   ├─ usa: F-08 (tool_batches) · W6+W7 (recipes dominio) · W8/W8b (HEAD)
   ├─ usa: FINAL-C1 — SOLO para que el E2E domain→simple no cierre el REPL.
   │       Si FINAL-C1 no precede, el estado W9-base es productivamente roto
   │       tras un turno de dominio ⇒ commit rojo (prohibido §16).
   └─ requisito de: evidencia .scratch/r1-05-impl/w9 + f08
```

Cadena mínima coherente:
```
FINAL-C1  →  F-08  →  W6  →  W7  →  W9  →  evidencia
                    └── W6+W7 pueden fusionarse (recomendado)
```

---

## 6. PREGUNTA CLAVE — ¿commit aislado sobre HEAD y verde?

| commit aislado | verde sobre HEAD? | símbolo/hunk que lo impide |
|---|---|---|
| **A. F-08 solo** | **NO limpio** | `publicar_invocacion_planificada` y `validar_u._validar_tool_plans` mezclan F-08 y W7 en los mismos hunks. Un F-08 puro exige reconstruir versiones intermedias (cirugía `git add -e`). El producto compila y sus tests `test_tool_multi_batch.py` no usan `dominios` (usan `entradas_n`), así que **el estado lógico existe**; la dificultad es de staging, no semántica. |
| **B. W6 solo** | **SÍ en producto**, NO con sus tests | El executor de dominio no depende de W7. Pero `test_w6_domain_transition.py` importa `TransicionDominio` (W7) en el módulo y contiene tests W9 ⇒ añadir el fichero entero rompe C-W6. Requiere split del fichero. |
| **C. W7 solo (sin W6)** | **NO** | `_FAMILIAS_FISICAS` sin `GestorTransiciones` + falta executor/clasificador ⇒ "domain executor sin classifier/recovery" (§8). W7 necesita W6. |
| **D. W9 solo (sin FINAL-C1)** | **NO productivo** | El E2E `domain→simple` reproduce el bug de cobertura del predecesor; `ErrorPrepareIlegal` no traducida mata el REPL ⇒ commit rojo. FINAL-C1 debe ir antes o dentro. |
| **E. FINAL-C1 solo** | **SÍ** | Sin dependencias posteriores; tests propios (`test_c1_f..l`) usan commits canónicos simples. |

**Conclusión:** el único commit de código que es verde de forma estrictamente aislada es
**FINAL-C1**. F-08 es semánticamente independiente pero no separable por hunks puros.
W6 necesita W7/W9 test-split. W7 necesita W6. W9 necesita FINAL-C1 + F-08 + W6+W7.

---

## 7. GREEN COMMIT REQUIREMENT — chequeo por candidato

| requisito §7 | C1 FINAL-C1 | C2 F-08 | C3 W6+W7 | C4 W9 |
|---|---|---|---|---|
| compila | ✓ | ✓ (con split) | ✓ | ✓ |
| pasa tests focales | ✓ | ✓ (test_tool_multi_batch + kernel_f08) | ✓ (con split de tests) | ✓ |
| no imports rotos | ✓ | ✓ | ✓ | ✓ |
| schema sin consumidor/validator | n/a | ✓ (validar_U v2) | ✓ (validar_U appends) | ✓ |
| writer sin classifier/recovery | n/a | n/a | ✓ (W6+W7 juntos) | ✓ |
| tool PUBLIC sin routing | n/a | n/a | n/a | ✓ (test_w9_tool_coverage) |
| no depende de commit posterior | ✓ | ✓ | ✓ | ✓ (FINAL-C1 anterior) |

---

## 8. NO PARTIAL ARCHITECTURE — verificación

- `appends_diferidos` **con** `validar_U._validar_appends_diferidos`: juntos en C3. ✓
- domain executor **con** classifier/recovery: juntos en C3 (W6+W7). ✓
- `ToolInvocationPlan` general **con** semantic equality: `_mismo_plan_semantico`
  (W7) compara contenido de dominios/eventos/N/appends → en C3. ✓
- tool planner **con** W9 routing: `planificadores*.py` + `turno_durable` + `bucle` en
  C4. ✓
- `turno_durable` **con** sus prod tests: `test_bucle_*` en C4. ✓
- FINAL-C1 helper **con** cobertura K-C1: C1. ✓

---

## 9. DOCS — asignación de hunks

| doc | C1 | C2 (F-08) | C3 (W6+W7) | C4 (W9) |
|---|---|---|---|---|
| `kernel-normativo.md` | `@@ -323` | `@@ -342`, `@@ -2354/2395`, `@@ -3331/3372`, `@@ -4673/4734`, `@@ -4843/4904`, parte NK4.7-bis/NK12.2 | `@@ -1598..1703` (regla 9), `@@ -1776/1807`, resto NK12.2 f-quater | hunks de bucle W9 si los hubiera |
| `2026-09-23-...md` | — | `@@ -425`, `@@ -928` | — | `@@ -1135,+22` |
| `2026-09-21-...md` | — | `@@ -478/2148/3321/3656` | — | — |

Ningún commit de código debe quedar con su contrato normativo en un commit posterior:
F-08 lleva sus refs de versión y f-quater; W6/W7 llevan NK1.7-bis/regla 9; W9 lleva su
nota de PLAN.

---

## 10. EVIDENCE POLICY (por convención real del repo)

Observado en `git log` (W1a…W8b): cada wave produce **dos** commits:
1. `feat: integra <wave> R1-05` (producto + tests + docs de autoridad);
2. `test: registra evidencia de cierre <WX> R1-05` (solo `.scratch/r1-05-impl/<wx>/*`).

Los probes (`w4/probes`, `w5/probes-*`) **nunca** se versionaron. Los `.md` de
`r1-05-impl/wX` sí. `.scratch/r1-05-recon/` se versionó en commits de cierre
documental propios (`9e0e87a`, `b19521e`), no en la evidencia de wave.

**Conclusión:** la evidencia W9 a versionar es:
```
.scratch/r1-05-impl/w9/*   (19)
.scratch/r1-05-impl/f08/*  ( 5)
```
en **un** commit `test: registra evidencia de cierre W9/F-08 R1-05` (W6/W7 son hotfix
retroactivos dentro de W9 y su evidencia vive en `w9/`). Los 82 untracked de
`r1-05-recon/` **no** entran aquí; si se quieren versionar, van en un commit de cierre
documental separado (no bloquea bisectabilidad). Los probes y tooling (`.claude`,
`.qwen`, raíz, `r1-02`, `r0-*`, `r1-03/04`, `r1-recon`) quedan **fuera**.

---

## 11. PROPUESTA DE PARTICIÓN

### Opción recomendada — 5 commits (máxima bisectabilidad)

**C1 — FINAL-C1** · `fix: corrige la cobertura de historia confirmada del predecesor`
- paths: `src/dm_agent/estado/commit.py`, `src/dm_agent/estado/ancla_commit.py`,
  `tests/test_commit_gates.py` (hunks 114–214), `tests/_r1_05_harness/w5.py`,
  kernel `@@ -323`.
- untracked: ninguno.
- tests: `test_commit_gates.py test_commit_crash.py test_commit_orden.py
  test_commit_preflight.py test_commit_prepare.py test_commit_target.py
  test_ancla_commit.py test_ancla_commit_integration.py test_reconciliacion.py`.
- deps: ninguna.
- verde sin posteriores: no referencia W6/W7/W9.

**C2 — F-08** · `feat: admite multi-batch durable en U NORMAL y sube el schema a v2`
- paths: `unidad.py` (hunks v2 + `tool_batches`), `coordinador.py` (plural batch +
  `_batch_completo`), `planificacion.py` (wording), `validador_u.py` (f-quater plural
  F2/F5), kernel (NK1.4, NK4.7-bis plural, BEGIN, admit, f-quater, A59, H5/H6/H17),
  PLAN 425/928, spec-2026-09-21.
- untracked: `tests/test_tool_multi_batch.py`, `tests/test_kernel_f08_consistency.py`.
- tracked tests: renames F-08 de §4.8.
- deps: C1 (no imprescindible; se sitúa después por orden).
- tests: los dos nuevos + los 6 tracked renombrados + `test_tool_planning.py`.
- clasificación: **NEEDS MANUAL HUNK SPLIT** (coordinador, validador, kernel, plan).

**C3 — W6+W7** · `feat: generaliza efectos de tool y ejecuta transiciones de dominio`
- paths: `unidad.py` (`appends_diferidos`), `planificacion.py` (`TransicionDominio`,
  `dominios`, `items()`), `coordinador.py` (executor/clasificador/recovery dominio +
  `construir_efecto_*` + recetas diferidas), `validador_u.py`
  (`_validar_appends_diferidos` + reclamación global), kernel (regla 9, NK1.7-bis, resto
  f-quater).
- untracked: `tests/test_w6_domain_transition.py` (solo funciones W6/W7),
  `tests/test_w9_appends_diferidos.py` (solo funciones schema/validar_u).
- deps: C2.
- tests: W6 (`test_dominio_*`, `test_w6_*`) + W7 (`test_w7_*`, validar_u appends).
- clasificación: **NEEDS MANUAL HUNK + TEST-FILE SPLIT**. Si no se autoriza split,
  fusionar en C2 (ver Opción fallback).

**C4 — W9** · `feat: integra el bucle durable y el routing de planificadores W9`
- paths: resto de `coordinador.py`, `bucle.py`, `persistencia/sesion.py`,
  `memoria/cierre_sesion.py`, todos los `herramientas/*.py` (10–21),
  `planificadores.py`; kernel/PLAN hunks W9; tests tracked W9
  (`test_auditoria_writers_directos`, `test_capacidad_internal`, `test_cli`).
- untracked: `turno_durable.py`, `planificadores_dominio.py`,
  `planificadores_lectura.py`, `scripts/r1_05/escenarios_w9.py`, los 9 `test_bucle_*`,
  `test_w9_planificadores_append_llm.py`, `test_w9_cierre_final.py`,
  `test_w9_tool_coverage.py`, y las porciones W9 de los dos tests mixtos.
- deps: C1, C2, C3.
- tests: los 11 untracked W9 + focal W9 (98 passed de §31 del review).
- clasificación: **NEEDS MANUAL HUNK SPLIT** (resto de coordinador).

**C5 — evidencia** · `test: registra evidencia de cierre W9/F-08 R1-05`
- paths: `.scratch/r1-05-impl/w9/*` (19) + `.scratch/r1-05-impl/f08/*` (5).
- deps: C4.
- clasificación: **SAFE TO STAGE**.

### Opción fallback — 4 commits (sin cirugía de línea)
Fusionar C2+C3 en un único «kernel durable core» (F-08 + W6 + W7 con sus tests) y
mantener C1, C4, C5. Es verde y bisectable, a costa de un commit grande. No resuelve
por sí solo el entrelazado de los tests W9 salvo que esos tests se muevan a C4 (menor
cobertura de C2+C3).

### Estructura propuesta por el enunciado vs realidad
El enunciado propone F-08(1), W6(2), W7(3), W9(4), FINAL-C1(5), docs(6). **No adoptable
literalmente**:
- F-08 y W7 no son separables por hunk en coordinador/validador.
- W6 y W7 comparten fichero de test.
- FINAL-C1 en posición 5 deja W9 productivamente roto (§15) ⇒ debe ir en posición 1.
- Mínimo razonable: **5** (recomendado) o **4** (fallback).

---

## 12. RISKS

1. **Cirugía de hunks en `coordinador.py`/`validador_u.py`.** Los bloques F-08 y W7 de
   `publicar_invocacion_planificada` y `_validar_tool_plans` están intercalados; un
   `git add -p` mal resuelto puede dejar un commit que compila pero con una semántica
   intermedia no verificada. Mitigación: verificar cada commit con `git archive` +
   `pytest` fuera del repo (AGENTS §4.1).
2. **Tests mixtos W6/W7/W9.** `test_w6_domain_transition.py` y
   `test_w9_appends_diferidos.py` no pueden añadirse enteros en C3 sin romper C3.
   Requieren separar en dos ficheros o asignarlos a C4 (perdiendo cobertura focal C3).
3. **FINAL-C1 antes de W9.** Si se respeta el orden del enunciado (FINAL-C1 después),
   C4 queda rojo en el E2E `domain→simple`. Verificar el orden en el staging.
4. **Uso de `git add -p` sobre ficheros untracked.** Un fichero nuevo no se puede
   parcializar con `git add -p` sin `git add -N`; para los tests mixtos la vía limpia es
   **editar el fichero** (fuera de esta fase read-only) y separarlos.
5. **Conteo de untracked.** No usar el «153» reportado; el real es 207. Incluir por
   error `.qwen`/`.claude`/probes/`r1-02` contaminaría el commit.
6. **Evidencia.** No añadir los 82 `.scratch/r1-05-recon/` a la evidencia W9 por
   costumbre; la convención los separa en un cierre documental.

---

## 13. CLASIFICACIÓN FINAL DE STAGING

| elemento | clasificación |
|---|---|
| C1 FINAL-C1 (`commit.py`, `ancla_commit.py`, `test_commit_gates.py`, `w5.py`) | **SAFE TO STAGE** |
| C5 evidencia `r1-05-impl/w9` + `f08` | **SAFE TO STAGE** |
| C2 F-08 (unidad/coordinador/planificacion/validador/kernel/PLAN/tests) | **NEEDS MANUAL HUNK SPLIT** |
| C3 W6+W7 (producto + tests mixtos) | **NEEDS MANUAL HUNK + TEST-FILE SPLIT** |
| C4 W9 (producto + tests) | **NEEDS MANUAL HUNK SPLIT** |
| Separar F-08 de W7 como commits puros sin reconstruir versiones intermedias | **CANNOT BE SEPARATED WITHOUT BREAKING BISECTABILITY** (fallback: fusionar) |
| Separar los tests W6/W7 de los tests W9 dentro de `test_w6_domain_transition.py` / `test_w9_appends_diferidos.py` sin editar los ficheros | **CANNOT BE SEPARATED WITHOUT BREAKING BISECTABILITY** |

---

## 14. STATUS FINAL DE ESTA FASE

```
git rev-parse HEAD        → 9c68eee909dadd4765f325e657ff3f1604eadb29   (sin avanzar)
git diff --cached --stat  → (vacío)  0 staged
git diff --check          → (sin salida)
tracked modified          → 35
untracked                 → 207
```

No se ejecutó staging, commit, reset, clean, stash, add ni restore. El único cambio en
el árbol es este documento en `.scratch/r1-05-impl/w9/`.
