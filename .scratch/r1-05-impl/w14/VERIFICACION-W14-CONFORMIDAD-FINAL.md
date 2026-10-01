# VERIFICACIÓN W14 — CONFORMIDAD FINAL R1-05

> Documento NO normativo de la wave **W14**. Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md`
> y PLAN `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`.
> Estado: **pendiente de closure review Sol**; sin commit.

---

## 1. Artefactos producidos

| artefacto | tipo | estado |
|---|---|---|
| `tests/test_conformance_r1_05.py` | test (PLAN W14) | creado; 128 passed |
| `docs/ARQUITECTURA.md` | doc (PLAN W14, K0.4) | `checkpoint.json` retirado; `M`/`U` documentados; mapa SPEC→código añadido |
| `doc/plans/2026-09-23-...md` | doc (PLAN W14) | §11.1 matriz de cierre A1-A63 añadida |
| `.scratch/r1-05-impl/w14/{MAPA-NORMATIVO,BASELINE,TRACEABILITY-R1-05,AUDITORIA-HISTORIA-R1-05,AUDITORIA-R1-06-BOUNDARY,VERIFICACION-W14-CONFORMIDAD-FINAL}.md` | evidencia | creados |

## 2. Gates (reproducibles)

| gate | comando | resultado |
|---|---|---|
| suite | `python -m pytest -q` | **3342 passed** (3214 + 128 nuevas) |
| lint | `ruff check src tests scripts` | `All checks passed!` |
| formato | `ruff format --check src tests scripts` | `299 files already formatted` |
| tipos | `mypy src/dm_agent` | `Success: no issues found in 90 source files` |
| regresión | `python scripts/check_linea_base.py` | `✓ contrato de regresión válido` (sin re-anclar) |
| perfil | `python scripts/check_perfil.py` | `✓ configuración válida` |
| conformidad | `pytest tests/test_conformance_r1_05.py -q` | **128 passed** |

Gates focales: W13 **22**, W12 **95**, W11 **49**, W10 **49**, W9 **58**, W0b **15**, I-3 **29** —
todos coinciden con los counts esperados de sesión.

## 3. Sin dependencia futura / bisectabilidad

Spot checks `git archive` + suite fuera del repo: `419121b` 2118 ✅, `0be3114` 2603 ✅,
`5fa9e0d` 2937 ✅, `1ef93b7` 2969 ✅, HEAD `8700ce5` 3214 ✅. 0 commits durables rojos detectados.
Boundaries W3→W4→W5→W6→W7→W8a→W8b→W9→W10→W11→W12→W13: reader/validator/recovery presentes antes o
junto al writer (ver `TRACEABILITY-R1-05.md` §4).

## 4. Findings históricos

0 Critical y 0 Moderate abiertos. Cada review roja histórica (W3, W6, W7, W9, W11, W12) tiene
corrección + micro-closure/final closure + commit (ver `AUDITORIA-HISTORIA-R1-05.md` §11). Las
reviews ROJAS se conservan; no se borró evidencia.

## 5. Tabla de conformidad final (encargo §64)

| criterio | veredicto | evidencia |
|---|---|---|
| KERNEL | **MATCH** | kernel ↔ código ↔ tests; único cambio = F-08 adjudicado |
| PLAN | **MATCH** | 19 waves del PLAN, sin wave extra |
| 19 WAVES | **CLOSED** (18 commiteadas + W14 en curso) | `AUDITORIA-HISTORIA` §1-2 |
| TRACEABILITY | **COMPLETE** | 63/63 COVERED; `TRACEABILITY-R1-05.md` + `test_conformance_r1_05.py` |
| WRITER/RECOVERY PARITY | **PASS** | `TRACEABILITY-R1-05.md` §4 |
| DURABILITY | **PASS** | `test_io_durable.py` · `test_io_durable_crash.py` |
| EXACTLY-ONCE | **PASS** | `test_producer_crash.py` · `test_commit_crash.py` · `test_tool_plan_recovery.py` · `test_arranque_crash.py` |
| COMMIT/ANCHOR | **PASS** | `test_commit_*.py` · `test_ancla_commit*.py` |
| TOOL PLANNING | **PASS** | `test_tool_planning.py` · `test_tool_multi_batch.py` · `test_w9_appends_diferidos.py` |
| PUBLIC/INTERNAL | **PASS** | `test_capacidad_internal.py` · `test_turno_confirmar_no_expuesta.py` |
| STARTUP | **PASS** | `test_arranque_precedencia.py` · `test_arranque_crash.py` |
| BOOTSTRAP | **PASS** | `test_bootstrap.py` · `test_bootstrap_abort.py` |
| BITACORA | **PASS** | `test_bitacora_proyeccion.py` · `test_bitacora_crash.py` |
| GUARDS | **PASS** | `test_auditoria_guards_r1_05.py` (G-W12-1..5) · `test_auditoria_rutas_mutacion.py` |
| CRASH MATRIX | **PASS** | `test_e2e_crash_matrix.py` (22/22, sin flakiness) |
| CAMPAIGN ISOLATION | **PASS** | `test_binding_campana.py` · `test_e2e_crash_matrix.py::test_w13_f3_*` |
| HISTORICAL C/M FINDINGS | **ALL CLOSED** | `AUDITORIA-HISTORIA-R1-05.md` §11 |
| BISECTABILITY | **PASS** | 5 spot checks verdes |
| BASELINE | **INTACT** | baseline sin tocar; `check_linea_base` verde |
| R1-06 BOUNDARY | **INTACT** | `AUDITORIA-R1-06-BOUNDARY.md` |
| SPEC/C2-LITE | **FROZEN** | salvo F-08 autorizado; sin D21 |
| PRODUCT DIFF W14 | **0** | `git diff --stat -- src/` vacío |
| FULL SUITE | **GREEN** | 3342 passed |

## 6. Severidad

- **CRITICAL: 0.** Ningún estado durable puede perderse/duplicarse; `APPLIED`+frontera publicados
  juntos (`test_crash_publicar_nunca_deja_aplicado_con_frontera_stale`); recovery exactly-once;
  INTERNAL no expuesta; sin contaminación de campaña; sin finding Critical histórico abierto.
- **MODERATE: 0.** Ningún requisito kernel/PLAN sin owner/test; traceability completa; sin writer sin
  recovery; boundary R1-06 intacta; sin dependencia futura; guards cubren el path actual; ningún
  finding Moderate histórico sin closure.
- **MINOR:** typos/naming documentales aceptados y no corregidos sin mandato (prompt §59).

## 7. Estado final

```
git rev-parse HEAD       → 8700ce588e50ba91bec60d9608ece119c34c9b0f
git status --short       → 0 staged; M docs/ARQUITECTURA.md + PLAN (W14); ?? tests/test_conformance_r1_05.py + .scratch/w14/
git diff --stat -- src/  → vacío (0 src changes)
NO commit.
```

**R1-05 W14 CONFORMIDAD FINAL — IMPLEMENTADA Y VERDE — PENDIENTE DE SOL FINAL CLOSURE REVIEW.**

---

## 8. Corrección posterior — F-W14-01 / A34 (no borra el estado anterior)

> Disparada por el review ROJO `.scratch/r1-05-impl/w14/VERIFICACION-SOL-W14-FINAL-CLOSURE.md`
> (F-W14-01, MODERATE). El estado de §1-§7 se conserva como histórico.

- **Root cause.** El oráculo de `tests/test_conformance_r1_05.py` comprueba **existencia de nodeids**,
  no **cobertura semántica**. A34 estaba mapeado a `test_dominio_apply_fisico_una_vez` y
  `test_incluye_personaje_id_real_del_combate_activo`, que **no** prueban «una escena `APPLIED`
  aparece en el contexto». Resultado real: 62/63 reproducibles.
- **Fix.** Se añade cobertura **semántica real** en el propietario natural del turno `NORMAL`
  (`tests/test_bucle_normal_unit.py`):
  - `test_a34_escena_aplicada_aparece_en_contexto` — `TurnoDurable.ejecutar_normal` con la tool y el
    planner reales de `escena.transicionar`; se inspeccionan los `messages` **reales** enviados al
    LLM: el destino (`Cripta A34`) no está antes de aplicar la escena y sí en el turno siguiente.
  - `test_a34_escena_intent_only_no_aparece_en_contexto` — mismo disco/destino sellado: con el efecto
    en `INTENT` el contexto **no** contiene la escena; tras `APPLIED` sí. Demuestra que manda el
    efecto aplicado y no la mera intención (NK7.2 reglas 2 y 5).
- **A34 traceability.** `tests/test_conformance_r1_05.py` (fila A34) apunta ahora a los dos tests
  semánticos; `TRACEABILITY-R1-05.md` fila A34 actualizada; PLAN §11.1 referencia actualizada (sin
  cambiar la definición de A34).
- **Sensibilidad load-bearing (copia aislada `/tmp`, repo intacto).**
  - Mutación A (`ConstructorContextoMemoria` ignora entradas `transicion_escena`) ⇒
    `test_a34_escena_aplicada_aparece_en_contexto` **RED**.
  - Mutación B (`publicar_invocacion_planificada` apenda `N` en `INTENT`) ⇒
    `test_a34_escena_intent_only_no_aparece_en_contexto` **RED**.
- **Sin cambio de producto / kernel.** `git diff -- src/` vacío; kernel `2026-09-22-*` sin diff.
- **Residual documentado.** El destino estructurado `EfectoPersistido.escena_destino_normalizada`
  (y por tanto `escena_target` positivo → `M.escena_actual`) no lo materializa el camino durable de
  R1-05 (`n.registrar`, `escena_destino_normalizada=None`); el destino sí queda sellado en
  `EntradaNarrativa.tags[1]` (R1-05-K1.10) y su ventana de `N` es la que aparece en el contexto. No es
  un defecto de A34 (la escena aparece en el contexto) y queda fuera del alcance de esta corrección
  (no se toca producto).

**F-W14-01 CORREGIDO — A1-A63 = 63/63 COVERED — PENDIENTE DE SOL MICRO-CLOSURE FINAL.**

---

## 9. Cierre F-W14-02 — cronología factual (no borra §1-§8)

> Disparado por el cierre de F-W14-02 (owner **W9**), aprobado por Sol Product Closure post-reboot.
> Los estados previos §1-§8 se conservan como históricos. No se editó ninguna review ROJA.

1. **Final closure W14 detecta F-W14-01** — review ROJO
   `VERIFICACION-SOL-W14-FINAL-CLOSURE.md`; el oráculo A34 sólo comprobaba existencia de nodeids.
2. **Test fix A34** — se añaden los dos tests semánticos observable en `tests/test_bucle_normal_unit.py`
   (positivo + negativo INTENT/APPLIED).
3. **Micro-closure detecta F-W14-02** — el destino durable (`EfectoPersistido.escena_destino_normalizada`)
   y `escena_target`/`M.escena_actual` no avanzaban porque la subop se inscribía como `n.registrar`.
4. **Owner W9 corregido en C1** — `src/dm_agent/estado/coordinador.py` clasifica `transicion_escena`
   como subop `escena.transicionar` y sella `escena_destino_normalizada`; writer/clase/prueba sin cambio
   (`APPEND_BACKED` + `PruebaAppend`).
5. **Reboot** — el worktree de corrección vivía en `/tmp`; se perdió. Sin commits previos.
6. **C1 recuperado byte-for-byte** — blobs supervivientes del índice huérfano
   (`e1af70a…`, `4e9bd79…`); `git hash-object` idéntico; árbol C1 == árbol del índice huérfano.
7. **Post-reboot Product Closure 0C/0M** — Sol aprueba:
   `VERIFICACION-SOL-F-W14-02-PRODUCT-CLOSURE-POST-REBOOT.md`.
8. **F-W14-02 CLOSED** — C2 evidence `49d624b`; A34 cubierto por capa observable + durable;
   adaptación mínima **F-W14-02-INTEGRATION-01** (stale W14 test coupling, no product bug): dos
   búsquedas de subop `n.registrar` → `escena.transicionar` en `tests/test_bucle_normal_unit.py`.

### 9.1 State final tras el cierre

| gate | resultado |
|---|---|
| A34 observable (2 nodeids) | **2 passed** |
| A34 durable (`test_scene_durable_ownership.py`) | **6 passed** |
| W14 conformance | **130 passed** (A34 mapping ampliado con 3 nodeids durables) |
| `test_bucle_normal_unit.py` | **7 passed** |
| W14 product diff (`git diff $FIX_HEAD -- src/`) | **0** |
| kernel diff | **0** |
| main | **INTACT** |
| W14 commit | **NO** (pendiente Sol final micro-closure) |

**F-W14-01 CLOSED · F-W14-02 CLOSED · A34 OBSERVABLE+DURABLE COVERED · A1-A63 63/63.**
