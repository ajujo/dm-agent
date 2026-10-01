# AUDITORÍA DE HISTORIA R1-05 — W14

> Documento NO normativo. Auditoría de historia git, bisectabilidad, baseline, config, guards,
> writers, findings históricos y scope. Autoridad: kernel `2026-09-22-r1-05-kernel-normativo.md`
> y PLAN `2026-09-23-r1-05-checkpoint-autosave-coherente.md`.

Rango auditado: `b19521e..HEAD` (HEAD de partida `8700ce5`). 43 commits.

---

## 1. Inventario de las 19 waves finales (NO la versión de 20)

PLAN §6 fija **19 waves**: `W0a, W0b, W1a, W1b, W2a, W2b, W3, W4, W5, W6, W7, W8a, W8b, W9,
W10, W11, W12, W13, W14`. `W4a/W4b` y `W9a/W9b` son **provenance histórica** (fusionadas en W4 y
renumeradas a W8a/W8b), **no** waves ejecutables finales. El inventario reconstruido desde git
coincide: 18 cerradas + W14 (esta sesión). Ver `TRACEABILITY-R1-05.md` §5.

## 2. Mapa commit → wave

| wave | commit(s) | tipo |
|---|---|---|
| (plan) | `0a8f66b`, `8861600` | docs/test de aprobación del PLAN |
| W0a | `5747167` | test baseline |
| W0b | `c5d9e71`, `7eb9308`, `6baf461`, `faa2abf` | harness + adjudicación I-3 + evidence |
| W1a | `419121b`, `09e4292` | feat + evidence |
| W1b | `74f9485`, `7aed01e` | feat + evidence |
| W2a | `ad77afa`, `4051b6e` | feat + evidence |
| W2b | `76d4e4f`, `fd08127` | feat + evidence |
| W3 | `92db6c2`, `52f6273` (+ hotfix `ff26f06`, evidence `02fba08`) | feat + evidence |
| W4 | `0be3114`, `fe0a4c5` | feat + evidence |
| W5 | `e1889e0`, `605301d` | feat + evidence |
| W6 | `1dc551f`, `31147b6` | feat + evidence |
| W7 | `91386fb`, `ddd7d81` | feat + evidence |
| W8a | `a4f6f1a`, `a9588b1` | feat + evidence |
| W8b | `ade871e`, `9c68eee` | feat + evidence |
| W9 | `5fa9e0d`, `1ef93b7`, `8f9c7b8`, `47967a1` | fix + feat + feat + docs |
| W10 | `296ce8a`, `626cae5` | feat + docs |
| W11 | `2ce7bda`, `13a82da` | feat + docs |
| W12 | `18802a5`, `679b9b3` | feat + docs |
| W13 | `032eafe`, `8700ce5` | test + docs |
| W14 | (sin commit) | conformance/docs (pendiente closure Sol) |

**Ficheros sin owner:** 0. Todo fichero del rango `b19521e..HEAD` pertenece a una wave (los
`.scratch/r1-05-impl/w*` y `f08` son evidencia de la wave homónima; `scripts/r1_05/*` es soporte de
tests de W0b/W4-W13, con owner W0b/PLAN §5). Ver §10.

## 3. Bisectabilidad (metodología AGENTS §4.1 + spot checks)

13 de las 43 commits son evidencia/docs (`.scratch/**`), que **no** alteran el resultado de la
suite. Por tanto, el veredicto de la suite del commit de implementación coincide con el de su
commit de evidencia inmediato. Cada wave tiene su **closure review Sol** (ver §7) que certifica
suite verde en su árbol.

**Spot checks reales** (fuera del repo, `git archive <c> | tar x -C /tmp/c` +
`PYTHONPATH=/tmp/c/src pytest -q`), cubriendo los puntos históricamente sensibles:

| commit | wave | suite | veredicto |
|---|---|---|---|
| `419121b` | W1a (bump de versión de `M`, toca `test_esquemas_f3`) | **2118 passed** | verde |
| `0be3114` | W4 (coordinador + publicación atómica + aborto) | **2603 passed** | verde |
| `5fa9e0d` | W9-1 (hotfix cobertura entre commits) | **2937 passed** | verde |
| `1ef93b7` | W9-2 (repair F-08, toca kernel) | **2969 passed** | verde |
| `8700ce5` | HEAD (W13 cerrado) | **3214 passed** | verde |

No se encontró ningún commit durable rojo. No hay contradicción con la evidencia, por lo que **no
se reprodujo la suite en los 43 commits** (el prompt §9 lo permite con evidencia + spot checks).

**Caveat de honestidad:** no se ejecutó la suite en commits intermedios que no son frontera de wave
(p. ej. `c5d9e71`, `7eb9308`, `02fba08`); son docs/evidencia o dependen del árbol de su wave. El
precedente R1-01 (§4.1 AGENTS) advierte que un commit rojo sin nota de intermediario viola §4: en
R1-05 los commits rojos no detectados **no** aparecen en los 5 puntos sensibles muestreados.

## 4. Kernel modificado durante R1-05 — adjudicación

`doc/specs/2026-09-22-r1-05-kernel-normativo.md` **fue modificado** en `1ef93b7` (W9):
`+89/−27`. La modificación es el **repair de arquitectura autorizado F-08** + contrato v2
`appends_diferidos` (D-W9-03), con cadena de adjudicación:

- `.scratch/r1-05-impl/f08/ADJUDICACION-ARQUITECTURA-MULTI-BATCH.md`
- `.scratch/r1-05-impl/f08/ADJUDICACION-CORRECCION-SOL-F08.md`
- `.scratch/r1-05-impl/f08/VERIFICACION-SOL-MULTI-BATCH-ARCHITECTURE-REVIEW.md`
- `.scratch/r1-05-impl/f08/VERIFICACION-SOL-MICRO-CLOSURE-FINAL-F08.md`
- `.scratch/r1-05-impl/w9/ADJUDICACION-CORRECCION-D-W9-03-F1.md` y `CIERRE-D-W9-03.md`

Cambios semánticos: `tool_batch` singular → `tool_batches` append-only; `U.version_schema` 1→2;
`appends_diferidos` (NO FUTURE PREFIX, sin nuevo `version_schema`); aclaración `EVENT_BACKED` con
`after_state` de dominio. **No** hay D21, ni rediseño, ni wave nueva (siguen 19). El PLAN §W9 lo
declara explícitamente. **Veredicto: no es violación; es el único cambio de kernel, adjudicado.**

## 5. Baseline integrity (`check_linea_base`)

- `git log b19521e..HEAD -- tests/_regreso/linea_base.jsonl` → **vacío**: el baseline **no** se
  modificó durante R1-05.
- `git diff --stat b19521e..HEAD -- tests/_regreso/` → **vacío**: ningún fichero de guarda se tocó.
- `python scripts/check_linea_base.py` → verde, **sin re-anclar**.
- Los tests nuevos no exigen rebaseline (el contrato R0-04 admite defs nuevas en verde).
- **Veredicto: baseline INTACT, no debilitado.**

## 6. Profile / config

- `git diff --stat b19521e..HEAD -- config/` → **vacío**.
- `python scripts/check_perfil.py` → verde.
- `git diff --stat b19521e..HEAD -- pyproject.toml` → **vacío** (sin cambios de `addopts`,
  `filterwarnings` ni cobertura).
- Barrido de flags de bypass en `src/` (`getenv`/`environ`/`ALLOW`/`DISABLE`/`SKIP`/`BYPASS`/
  `LEGACY`): únicos hits = `RESIDUE104_ALLOWED_WRITERS = frozenset()` (allowlist normativa vacía,
  NK1.11-bis), comentarios de `ALLOWLIST_PRIMITIVOS` (auditoría AST), y
  `llm/cliente.py:208 os.environ.get(endpoint.api_key_env)` (API key de proveedor, **preexistente**,
  no durability). **0 flags que desactiven durability/binding/recovery/capability/guards.**
- **Veredicto: config INTACTA.**

## 7. Writers directos / auditoría de sinks

Barrido `src/dm_agent/**` (write_text/write_bytes/open w/os.open/replace/rename/unlink/json.dump):
30 hits, **todos clasificados**:

| sink | clasificación |
|---|---|
| `estado/io.py` (`os.replace`, `os.open`, `unlink`) | **primitivas durables** (owner W2a, legítimo) |
| `estado/gestor.py:274` (`write_bytes` copia de backup) | **legacy seam R0-03** (owner GestorEstado, legítimo) |
| `estado/combate.py:141`, `transicion.py:1048/1459` (`unlink`) | **owner de dominio R0-03** (legítimo) |
| `memoria/entidades.py:65-67`, `persistencia/sesion.py:253/308` (`os.open`/`replace`) | **owners de artefacto** (legítimos) |
| `herramientas/dados.py`, `escena.py`, `exploracion.py`, `registro.py` (`.replace`) | **falsos positivos**: `str.replace`, no E/S |
| sin hits de `write_text`/`write_bytes` en `herramientas/` | — |

Ningún writer oculto. Las reglas AST `test_auditoria_rutas_mutacion.py` (R1-R9) y
`test_auditoria_guards_r1_05.py` (G-W12) lo blindan. `test_auditoria_writers_directos.py` verifica
que la planificación no importa módulos de escritura ni llama a disco.

## 8. API / entrypoints y no-hidden-global / no-nested-U

- Entrypoints: `src/dm_agent/__main__.py` → `cli.py:main` → REPL; la construcción del agente
  (`nucleo/bucle.py`) resuelve campaña (R1-04), ejecuta el arranque (W11) y enruta a
  `nucleo/turno_durable.py` (W9). **No hay entrypoint nuevo post-W12 que evada guards.**
- `begin_unidad` se invoca desde `nucleo/turno_durable.py` (producto, una por clase de unidad) y
  desde `coordinador.py` (recovery interno). **No** hay `begin_unidad` en tools.
- `turno.confirmar` es la **única** tool `INTERNAL` (`capacidad = CAPACIDAD_INTERNAL`). No hay
  `write_text`/`open` en tools.
- Estado global: `coordinador.py:1495` documenta «no guarda estado global»;
  `nucleo/identidad.py` declara «sin estado global mutable». La autoridad durable sale de
  `ctx.tx`/storage, no de un global (test `test_ctx_no_es_global_ni_atributo_de_clase`,
  `test_autoridad_de_tx_manda_sobre_runtime`).
- **Veredicto: 1 writer canónico de `M` (`turno.confirmar` vía commit), 1 coordinador, 0 global
  oculto, 0 U anidada.**

## 9. Orden temporal y exactly-once

Orden macro verificado por `test_commit_orden.py::test_orden_reparar_clasificar_target_evento_preflight_commit_unlink`
y `test_unlink_u_es_el_ultimo_paso`: `R0-03 reparar → clasificar → TARGET → commit_event → preflight
→ commit → verificar → unlink U`. Exactly-once demostrado por S/N/E/CREATE/commit/bootstrap en
`test_producer_crash.py`, `test_commit_crash.py`, `test_tool_plan_recovery.py`,
`test_arranque_crash.py`, `test_e2e_crash_matrix.py` (ver `TRACEABILITY-R1-05.md` §2, columnas
crash/guard).

## 10. Ownerless files / untracked

- `git diff --name-only b19521e..HEAD` → 291 ficheros (3 doc, 112 `.scratch`, 13 scripts, 51 src,
  112 tests). Todos con owner de wave (src/tests por cláusula NK + PLAN §5; scripts por W0b/W4-W13).
- **Untracked ajenos preservados, no tocados**: `scripts/_regreso/diferencial.py.bak-unicode`,
  `.claude/`, `.qwen/`, `.scratch/r1-05-recon/**`, `.scratch/r1-0{2,3,4}*/**`, `context.md`,
  `gauntlet-overrides.md`, `review-*.md`, planes antiguos. W14 **no** los incorpora.
- `git diff --name-status | grep ^D` (sin `.scratch`) → **vacío**: R1-05 no borró ningún fichero
  productivo/test. **Legacy preservation: PASS (fail-closed nunca borra).**

## 11. Findings históricos Critical/Moderate → closure

| finding | wave | severidad | corrección | closure | commit de la corrección |
|---|---|---|---|---|---|
| W3 `F-W3-03` (rol) | W3 | — | `CIERRE-F-W3-03-ROL.md` | `VERIFICACION-SOL-FINAL-CLOSURE-W3.md` | `92db6c2` |
| `W6-C-01` (atribución tail tras APPEND confirmado) | W3→W6 | (hotfix) | `HOTFIX-W6-C-01-ATRIBUCION-TAIL.md` | `VERIFICACION-SOL-HOTFIX-W6-C-01-ATRIBUCION-TAIL.md` | `ff26f06` + `02fba08` |
| `W6-m-02` (pending APPEND chain/after_state, escalado a Moderate) | W6 | Moderate | `ADJUDICACION-CORRECCION-W6-M-02.md` | `VERIFICACION-SOL-MICRO-CLOSURE-W6-M-02.md` | `1dc551f` |
| `F-W7-02` (split planificación/apply) | W7 | Moderate | `ADJUDICACION-RESCOPE-F-W7-02-W9.md` | `VERIFICACION-SOL-MICRO-CLOSURE-FINAL-W7.md` | `91386fb` (+`8f9c7b8`) |
| `W9-FINAL-C1` (cobertura entre commits) | W9 | **Critical** | `ADJUDICACION-W9-FINAL-C1.md` | `VERIFICACION-SOL-W9-FINAL-C1-MICRO-CLOSURE.md` | `5fa9e0d` |
| `W9-FINAL-M1` (derivado de C1) | W9 | Moderate | ídem | ídem | `5fa9e0d`/`1ef93b7` |
| `W11-F3` (bootstrap productivo interrumpido) | W11 | Moderate | `ADJUDICACION-CORRECCION-W11-F1-F3.md` | `VERIFICACION-SOL-W11-F3-FINAL-MICRO-CLOSURE.md` | `2ce7bda` |
| `W12-F-01/F-02` (escapes estructurales) | W12 | Moderate | `ADJUDICACION-CORRECCION-W12-F01-F02.md` | `VERIFICACION-SOL-W12-F01-F02-MICRO-CLOSURE.md` | `18802a5` |
| `W12-F-03` (resolver de aliases/imports) | W12 | Moderate | `ADJUDICACION-CORRECCION-W12-F03-IMPORT-RESOLUTION.md` | `VERIFICACION-SOL-W12-F03-FINAL-MICRO-CLOSURE.md` | `18802a5` |

Las micro-closure finales de W7/W9/W11/W12 declaran **0 Critical · 0 Moderate**; las reviews ROJAS
se conservan como evidencia (no se borran). **Veredicto: 0 Critical/Moderate abiertos.**

## 12. Minors / observaciones (no blockers, no ocultos)

| observación | wave | disposición |
|---|---|---|
| `N-1` documentación / `N-2` dead-code previo | W3 | accepted (Minor) |
| `K-min1` | W5 | preservado (Minor) |
| minor informativo coordinator/recovery | W4 | accepted |
| `R-C1..R-C8` del RECON | varias | mitigados; `ruff format` no-gate |
| typo documental sin cambio semántico | — | aceptado; **no** se corrige en W14 sin mandato |

## 13. Spec / C2-LITE freeze

- C2-LITE intacta: la unidad de atomicidad es `U`; R0-03 se reutiliza byte a byte; no hay segundo
  diario/coordinador ni sexto `tipo_unidad` (K0.6). Verificado en `test_auditoria_guards_r1_05.py`.
- El único cambio de kernel es F-08 (adjudicado, §4). **No** hay D21 ni semántica arquitectónica
  nueva.
- El PLAN **no** se reescribió: W14 sólo **añade** §11.1 (matriz de cierre) sin alterar decisiones.
- **Veredicto: SPEC/C2-LITE FROZEN (salvo el repair F-08 autorizado).**

## 14. Diff desde el baseline R1-05

Baseline real de inicio: `b19521e` (pre-R1-05; W0a se midió en `8861600` con 2051 passed).
`git diff --stat b19521e..HEAD`: **291 ficheros, +76018/−2724**. Clasificación: `src` 51,
`tests` 112, `scripts` 13, `doc` 3, `.scratch` 112. Ningún fichero R1-05 sin owner wave (§10).
