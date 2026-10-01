# R1-05 — W14 FINAL CONFORMANCE / FINAL CLOSURE REVIEW (SOL)

> Rol: reviewer adversarial final. **Read-only.** Sin editar producto, tests, PLAN, kernel ni
> ARQUITECTURA; sin staging; sin commit; sin R1-06.
> Contexto fresco. Autoridad inicial reconstruida **antes** de leer el PLAN modificado por W14:
> `git show 8700ce5:doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` y el kernel en
> `8700ce5:doc/specs/2026-09-22-r1-05-kernel-normativo.md`.
> Fecha de ejecución de sondas: HEAD `8700ce5`, working tree W14.

---

## 0. PREFLIGHT

```
git rev-parse HEAD                         → 8700ce588e50ba91bec60d9608ece119c34c9b0f   ✓
git status --short                         → 2 tracked M (PLAN, ARQUITECTURA) + untracked W14  ✓
git diff --stat                            → PLAN (+74), ARQUITECTURA (+53/-5); total +122/-5  ✓
git diff --name-status                     → M doc/plans/2026-09-23-… · M docs/ARQUITECTURA.md   ✓
git diff --check                           → limpio (0 whitespace)                        ✓
git diff --cached --stat                   → vacío (0 staged)                              ✓
git ls-files --others --exclude-standard   → untracked ajenos preservados + W14 (tests/… + .scratch/w14/)
```

- **HEAD == 8700ce5** confirmado.
- **0 staged.**
- **0 src diff** (`git diff --stat -- src/` vacío; solo PLAN + ARQUITECTURA tracked).
- Paths W14:
  - **Tracked modificado:** `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`,
    `docs/ARQUITECTURA.md`.
  - **Tracked nuevo (untracked en git):** `tests/test_conformance_r1_05.py`.
  - **Evidencia:** `.scratch/r1-05-impl/w14/{MAPA-NORMATIVO-W14,BASELINE-W14,TRACEABILITY-R1-05,AUDITORIA-HISTORIA-R1-05,AUDITORIA-R1-06-BOUNDARY,VERIFICACION-W14-CONFORMIDAD-FINAL}.md`.
- Untracked ajenos NO tocados (incluido `scripts/_regreso/diferencial.py.bak-unicode`, preexistente
  desde antes de W14: figura como untracked ya en el snapshot pre-W14).

---

## 1. RECONSTRUCCIÓN DEL CONTRATO W14 (PRE-W14, HEAD `8700ce5`)

Fuente literal: `8700ce5:doc/plans/…` líneas 1433-1478 y §11 (`1557-1562`), §10 (handoff R1-06).

| Requisito W14 (pre-W14) | Línea | Artefacto/test esperado | Implementación real | Veredicto |
|---|---|---|---|---|
| Objetivo: mapear **cada** criterio A1-A63 del kernel a un test concreto | 1435-1436 | `tests/test_conformance_r1_05.py` | Existe; matriz `CONFORMIDAD` A1-A63 | **PARTIAL** (A34, ver F-W14-01) |
| Actualizar el PLAN con la matriz de conformidad al cerrar | 1440-1441 | §11 con matriz | §11.1 añadida (derivada de NK15) | MATCH |
| `docs/ARQUITECTURA.md`: retirar `checkpoint.json` (K0.4), documentar `M`/`U`, mapa SPEC→código | 1442-1444 | diff ARQUITECTURA | hecho (§11.3 + tabla de estado) | MATCH |
| Kernel `doc/specs/2026-09-22-…` **no se toca** (kernel cerrado) | 1445 | 0 diff | 0 diff | MATCH |
| Test nuevo: `pytest.mark.parametrize` con id de criterio y nodeid, y un test que asierta que **todos** tienen cobertura | 1446-1448 | matriz parametrizada + test de universalidad | dict + `parametrize` sobre 63 claves + `test_matriz_cubre_exactamente_a1_a63` | MATCH |
| Cambios productivos: **Ninguno** | 1454 | 0 src | 0 src | MATCH |
| Gate: `pytest -q`, `ruff check`, `mypy`, `check_perfil`, `check_linea_base` | 1468-1474 | verde | verde | MATCH |
| Commit sugerido `docs: cierra R1-05…` | 1476-1478 | commit | **no commiteado** (correcto: pendiente de este review) | MATCH (estado) |
| Rollback/bisectabilidad: sin features | 1479 | — | 0 src | MATCH |
| Definición de hecho (W14): sin features; docs actualizadas | 1435-1478 | — | — | ver F-W14-01 |
| Boundary R1-06 §10: detectar/preservar/fail-closed, **nunca** migrar productivamente | §10 | sin migración real | `scripts/migraciones/001_*` forma + tests; 0 llamadas de producto | MATCH |

**Conclusión §1:** el contrato W14 pre-W14 se reconstruye íntegro; el único desvío reproducible es
la **cobertura no demostrable de A34** (F-W14-01). El resto es MATCH.

### Clasificación (MATCH / PARTIAL / MISSING / EXTRA-BUT-HARMLESS / SCOPE CREEP)

- MATCH: docs, kernel congelado, gate, 0 src, boundary.
- **PARTIAL:** mapeo A1-A63 (A34).
- MISSING: ninguno.
- EXTRA-BUT-HARMLESS: §11.1 enumera 63 filas con texto **resumido** del kernel (paráfrasis, sin
  requisito nuevo). Ver §2.
- SCOPE CREEP: ninguno detectado.

---

## 2. PLAN DIFF W14

`git diff 8700ce5 -- doc/plans/…` = **+74 líneas, una sola sección añadida** (§11.1 «Matriz de
conformidad de cierre (W14)», líneas 1564-1637). No hay borrados ni cambios en §1-§11 previos.

Clasificación:
- **A. Documentación requerida por W14:** §11.1 (el PLAN ordena «actualizar con la matriz de
  conformidad al cerrar»).
- **B. Corrección factual sin semántica:** ninguna.
- **C. Cambio normativo:** ninguna.
- **D. Post-hoc goalpost change:** **ninguna.**

**Verificación anti-goalpost (independiente).** Se compararon las 63 descripciones de §11.1 con las
63 filas A1-A63 de `NK15` del kernel **canónico** (`doc/specs/2026-09-22-…:4670-4738`, pre-W14 e
intacto). Resultado: las 63 filas son **derivadas** (paráfrasis con backticks/negritas eliminados,
algunas condensadas); **0 requisitos nuevos**, **0 autoridad nueva**. Las únicas dos coincidencias
literales exactas (A8, A14) confirman que el resto es resumen. Ninguna fila A* introduce una
obligación que no esté ya en NK15. La nueva §11.1 **no se usa como autoridad de sí misma**: cita
«requisito (NK15)» y remite a `TRACEABILITY-R1-05.md`.

**PLAN working tree quality:** 19 waves siguen exactamente (W0a…W14); no se reintroduce el plan de
20 waves histórico; IDs/orden/referencias históricas intactos (el diff es puramente aditivo en §11.1).

---

## 3. ARQUITECTURA DIFF

`git diff 8700ce5 -- docs/ARQUITECTURA.md` = +53/-5. Cambios:
1. Tabla de estado: Autosave pasa de «sin checkpoint coherente global» a describir M/U (C2-LITE).
2. Diagrama: `checkpoints` → `manifiesto M`.
3. `checkpoint actual` → `manifiesto/checkpoint actual (M = estado_partida.json)`.
4. Layout de `storage/`: elimina `checkpoint.json`, añade `turno_pendiente.json`.
5. Nueva §11.3: M/U/P, ciclo normativo, **mapa SPEC→código**, boundary R1-06.

**Comprobaciones adversariales:**
- `checkpoint.json` **no existe** en `src/`, `tests/`, `scripts/` (grep = 0). Sólo aparece en specs
  históricas y en `docs/esquemas/aventura.md` como negación («No hay `checkpoint.json`»). La
  afirmación «queda revocado» es **factual**.
- Los paths del mapa SPEC→código existen. La notación abreviada (`src/…/bucle.py`, `agente.py`)
  resuelve a `src/dm_agent/nucleo/agente.py` (mismo directorio que el primer módulo), coherente con
  el resto de filas; no es un path roto.
- No se declara removido nada que siga vivo: `estado_partida.json` se conserva (M); `turno_pendiente.json`
  (U) y `transicion_pendiente.json` (P) están documentados como capas disjuntas (kernel K0.5).
- No confunde target con realidad: §11.3 documenta el ciclo **ya implementado** (W1-W13).
- `campaña_activa` legacy y `Sesion.ultima` siguen existiendo y se documentan como boundary R1-06
  (no se declaran retirados).

Veredicto: **ARQUITECTURA DIFF = ACCURATE** (documenta arquitectura ya implementada).

---

## 4. TEST W14 (`tests/test_conformance_r1_05.py`)

- Fichero **nuevo**, 569 líneas, 1 dataclass + dict `CONFORMIDAD` (63 entradas A1-A63) + 4 funciones.
- Ejecución focal: **128 passed** (0.22 s), reproducido.
- Composición de los 128:
  - `test_matriz_cubre_exactamente_a1_a63` — 1.
  - `test_cada_criterio_tiene_descripcion_y_tests[A1..A63]` — 63.
  - `test_cada_criterio_apunta_a_un_test_existente[A1..A63]` — 63.
  - `test_ningun_nodeid_referenciado_es_duplicado_dentro_de_un_criterio` — 1.
  - **Total 128.**
- El módulo declara explícitamente que **no re-ejecuta** los nodeids referenciados (la suite completa
  ya los ejecuta). Su carga útil es estructural: (i) el conjunto de criterios == NK15; (ii) cada
  nodeid existe (fichero + función de nivel superior); (iii) sin duplicados intra-criterio.

**Verificación independiente de los 160 nodeids referenciados:** se contrastaron contra los **3342
nodeids realmente recolectados** (`pytest --collect-only`). **0 faltantes.** Es decir, el oráculo de
existencia es correcto y load-bearing (mutar un nodeid a inexistente lo pone rojo; probado en copia
`/tmp`).

**Limitación conocida y relevante:** el oráculo comprueba **existencia**, no **cobertura semántica**.
Que un nodeid exista no demuestra que el test valide el criterio. Esta limitación es la raíz de
F-W14-01.

---

## 5. TRACEABILITY A1-A63

Para las 63 filas se verifica: autoridad pre-W14 (NK15, `:4670-4738`), wave owner, path de producto,
test(s) referenciado(s) existente(s) y colectado(s), y evidencia de commit. Todas las filas tienen
autoridad NK15 y tests con path concreto. Muestreo semántico adversarial:

- **A14/A15/A32/I-W14 (A57)** — revisadas a código: correctas y load-bearing.
- **A2/A26/A39/A45/A55/A56** (target/anchors/fronteras) — tests leen bytes reales, no tautológicos.
- **A34** — **NO reproducible** (ver F-W14-01).

Resultado: **62/63 COVERED reproducibles**; **A34 = PARTIAL**. No se acepta 63/63.

---

## 6. INDEPENDENCIA DEL ORÁCULO W14 / SENSIBILIDAD

- Los tests estructurales calculan `expected` (conjunto A1-A63, existencia de nodeid) con lógica
  **distinta** de la que validan (la matriz es un dato; el oráculo lee el árbol real por `ast`).
- Sonda en `/tmp`: `_existe_nodeid` devuelve `True` para un nodeid real del repo y `False` para
  función/archivo inexistente; con `RAIZ=/tmp` (sin `tests/`) devuelve `False` para todo, confirmando
  que consulta el árbol real y no una constante.
- Sensibilidad a mutación: mover un nodeid a inexistente produce `faltantes` ⇒ el test lo detecta.

No se pudo demostrar sensibilidad **semántica** porque no existe (el módulo no ejecuta los tests
referenciados), lo cual es aceptable para su contrato estructural, pero insuficiente para avalar la
cobertura de A34.

---

## 7. INFLACIÓN DE WRAPPERS

De los 128: 126 son chequeos estructurales parametrizados por criterio (existencia/descripción) y 2
son invariantes globales. **No hay duplicación interna**. No son wrappers sobre tests de producto:
son el artefacto de conformidad que el PLAN pide. Sin embargo, **no constituyen evidencia semántica
de ninguna propiedad**: la evidencia real de cada A* es el test referenciado (que corre en la suite).
Esto es correcto salvo cuando el mapeo es incorrecto (A34).

---

## 8. I-W14 (APPLIED + frontera stale)

- Código: `publicar_efecto_aplicado` (`coordinador.py:1810`) re-adjudica contra disco y construye el
  snapshot con `construir_snapshot_aplicado` (`fronteras.py:273`), que fija `estado := APPLIED` y,
  si procede, `sesion_objetivo_frontier := frontier_objetivo_esperado(...)` **juntos**; se publica
  por `_publicar_unidad` → `actualizar_pending_atomico_durable` (una `os.replace` atómica).
- **Único punto** que escribe `estado = APPLIED` en un efecto durable es
  `construir_snapshot_aplicado` (grep: `fronteras.py:306`); ningún otro camino escribe `APPLIED`.
- Validator: `_validar_fold_objetivo` (`validador_u.py:435`) exige
  `sesion_objetivo_frontier == frontier_objetivo_esperado(U)`; un APPLIED con frontera obsoleta es
  `INVALID`.
- Tests: `test_crash_publicar_nunca_deja_aplicado_con_frontera_stale` (harness SIGKILL, lee bytes),
  `test_publicacion_es_una_sola_escritura_atomica`,
  `test_publicacion_aplicada_avanza_frontera_en_la_misma_escritura`. Verdes.
- Probe conceptual: no existe ruta que publique APPLIED con frontera no recalculada; la recovery usa
  la **misma** primitiva.

Veredicto: **I-W14 PASS.**

---

## 9. KERNEL GLOBAL (NK0–NK15 + K-A)

- Kernel en el working tree == kernel en HEAD (0 diff). Canonical (APPROVED) con C2-LITE congelada.
- Muestreo independiente: schema (`EstadoPartida`/`TurnoPendiente` v2), durabilidad (`estado/io.py`),
  clasificación (`clasificadores.py`/`atribucion.py`), coordinador (`coordinador.py`), commit
  (`commit.py`/`ancla_commit.py`), planning (`planificacion.py`), capacidad (`registro.py`),
  startup (`arranque.py`/`bucle.py`), clean-abort (`aborto.py`), legacy boundary.
- No se detectan contradicciones kernel↔HEAD en los puntos revisados.
- Único mapeo no reproducible: A34 (§5).

---

## 10. KERNEL CHANGE F-08 — HISTORIA

- `git log --all -- doc/specs/2026-09-22-…` = **2 commits**: `24ee988` (canonical, crea el kernel) y
  `1ef93b7` (amplía para batches/efectos).
- `git show 1ef93b7 -- …kernel…`: diff normativo real:
  - NK1.4: `tool_batch: LLMToolBatch | None` → `tool_batches: list[LLMToolBatch]` **append-only**.
  - `version_schema` `1` → `2` (gate `==2`, fail-closed; pseudocódigo BEGIN, validar_U, NK12.2 a).
  - NK4.7-bis: flow multi-round; `appends_diferidos` (contrato v2).
  - NK12.2 f-quater: validación multi-batch; H17 (`PRODUCIENDO`); A59 reescrito.
- El cambio es **intra-C2-LITE** (esquema de `U`, sin segundo coordinador, sin journal nuevo).
- La cadena de autorización existe y es trazable (§11).

---

## 11. CADENA DE AUTORIZACIÓN F-08

```
FINDING        → .scratch/r1-05-impl/w9/VERIFICACION-SOL-MAIN-LOOP-ROUTING-REVIEW-W9.md §F-08 (Moderate;
                 "multi-round con tool_calls no representable"), HEAD 9c68eee
ADJUDICATION   → .scratch/r1-05-impl/f08/ADJUDICACION-ARQUITECTURA-MULTI-BATCH.md
                 ("Repair autorizado", opción B; C2-LITE intacta)
AUTHORIZED     → repair normativo explícito (opción B elegida; opciones A/C descartadas por
NORMATIVE REPAIR  contradicción demostrada con NK1.4/NK12.2 f-quater vs NK3-ter/NK8.4)
IMPLEMENTATION → commit 1ef93b7 (§10)
REVIEW         → .scratch/r1-05-impl/f08/VERIFICACION-SOL-MULTI-BATCH-ARCHITECTURE-REVIEW.md (RED, F1-F6)
                 + .scratch/r1-05-impl/f08/ADJUDICACION-CORRECCION-SOL-F08.md (F1-F6 CLOSED)
REVIEW FINAL   → .scratch/r1-05-impl/f08/VERIFICACION-SOL-MICRO-CLOSURE-FINAL-F08.md
                 ("MICRO-CLOSURE FINAL APROBADA", 0C/0M, 2 Minor)
CLOSURE        → F-08 CLOSED; W9 continuó
COMMIT         → 1ef93b7 (kernel + código + tests)
```

**Veredicto F-08:** **VALID.** Existe finding→adjudicación→autorización→implementación→review→closure→commit.
No es una mutación post-hoc para justificar código: el kernel se actualizó en el **mismo commit** que
la implementación y fue revisado por separado (micro-closure independiente). No hay ningún otro commit
que toque el kernel tras la canonicalización.

---

## 12. C2-LITE

- No se añadió **D21** (grep = 0). Cabecera sigue «C2-LITE congelada (D14…D20)».
- No se añadió segundo coordinador, journal ni tipo de unidad.
- El cambio F-08 modifica el **esquema interno de `U`** dentro de la única unidad de atomicidad.
- **Veredicto independiente: C2-LITE FROZEN.** (El fichero kernel cambió; la arquitectura C2-LITE no.)

---

## 13. INTEGRIDAD TEMPORAL PLAN/KERNEL

Commits R1-05 que tocaron kernel o PLAN (`git log --all`):
- Kernel: `24ee988` (canonical), `1ef93b7` (F-08 autorizado).
- PLAN: `0a8f66b` (crea), `c5d9e71` (alinea harness I-3), `91386fb` (W7), `1ef93b7` (F-08).

Todos son cambios de implementación/alineación dentro de su wave con adjudicación (F-08) o creación
inicial. **Cero cambios normativos sin cadena de adjudicación.** El cambio de kernel durante la
implementación es el único y está autorizado y revisado.

---

## 14. 19 WAVES

Secuencia confirmada (commits `24ee988`→`8700ce5`):
W0a `419121b`, W0b `6baf461`+`faa2abf`, W1a `74f9485`, W1b `7aed01e`, W2a `ad77afa`, W2b `76d4e4f`,
W3 `92db6c2`(+hotfix `ff26f06`), W4 `0be3114`, W5 `e1889e0`, W6 `1dc551f`, W7 `91386fb`,
W8a `a4f6f1a`, W8b `ade871e`, W9 `1ef93b7`+`8f9c7b8`+`47967a1`, W10 `296ce8a`+`626cae5`,
W11 `2ce7bda`+`13a82da`, W12 `18802a5`+`679b9b3`, W13 `032eafe`+`8700ce5`. W14 = working tree.
**18 waves CLOSED + COMMITTED; W14 IMPLEMENTED, NO COMMIT, NO CLOSURE.** No se declara 19/19 CLOSED
antes del veredicto (y este veredicto es ROJO).

---

## 15. OWNER TRACEABILITY

`git diff 5747167..HEAD` + working tree: cada path R1-05 tiene wave owner. Sin ownerless paths.
W14 sólo añade el test de conformidad + docs; 0 producto.

---

## 16. FINDINGS HISTÓRICOS

Inventario (desde las evidencias de wave, preservadas):
- W0b (code-review) → correcciones → closure. Cerrado.
- W3 (hotfix `ff26f06`) → cerrado.
- W4/W5 reviews → correcciones → cierre.
- W6 (hotfix dominio) → cerrado.
- W7 (retry duplicaba efectos) → cerrado (§17).
- W9/F-08 → cerrado (§11).
- W11 F1/F2/F3 → cerrados (§19).
- W12 F-01/F-02/F-03 → cerrados (§20).
- W13 → cerrado (§21).
**0 Critical / 0 Moderate abiertos** en la evidencia. No se detecta finding sin cadena de cierre.

---

## 17. W7 CRITICAL — RETRY DUPLICABA EFECTOS

Historia: `_replay_y_publicar`/`recover_effect` re-adjudican contra el disco antes de aplicar; un
efecto ya `APPLIED` no se re-ejecuta. En HEAD, `recover_effect` (coordinador.py) devuelve
`ya APPLIED (no re-ejecuta)` sin escritura cuando la clasificación es APPLIED y el estado ya lo
refleja. Tests: `test_recover_applied_no_reejecuta`, `test_ningun_punto_duplica_el_commit_event`,
`test_crash_efecto_antes_recovery_no_duplica`. Verdes. **Idempotencia presente.**

---

## 18. W3 HOTFIX

Segundo APPEND posterior al frontier: fix `ff26f06` presente; `atribuir_tail` es autoridad única y
`test_unclaimed_tail_no_se_acepta_por_skip_de_historicos` verde. Sin regresión posterior.

---

## 19. W11

F1/F2/F3 CLOSED (evidencia en `.scratch/r1-05-impl/w11/`). M ausente + CONTROL_BOOTSTRAP recupera
productivamente; M ausente + NORMAL/TOOL/CONTROL_CIERRE fail-closed; sin LLM ni append tempranos.
Tests W11 verdes.

---

## 20. W12

F-01→corrección→cierre; F-02→corrección→residual F-03→corrección→cierre final. HEAD contiene la
versión final de guards: `test_auditoria_guards_r1_05.py` + `test_auditoria_rutas_mutacion.py`
= **95 passed** reproducido.

---

## 21. W13

Cierre final 0C/0M. Test commit `032eafe`, evidence commit `8700ce5`. `test_e2e_crash_matrix.py`
= **22 passed** reproducido (hard-kill real vía harness). 22 tests, 21 filas de matriz.

---

## 22. BISECTABILIDAD

Reproducción independiente con `git archive` + suite **fuera del repo** y `PYTHONPATH=<copia>/src`
(corrección crítica: sin `PYTHONPATH`, la instalación editable contamina y produce rojos falsos):

| snapshot | esperado | reproducido | veredicto |
|---|---|---|---|
| `419121b` (W0a) | 2118 | **2118 passed** | MATCH |
| `1ef93b7` (kernel F-08) | 2969 | **2969 passed** | MATCH |
| `8700ce5` (HEAD base) | 3214 | **3214 passed** | MATCH |
| working tree W14 | 3342 | **3342 passed** | MATCH |

Se seleccionó `1ef93b7` por ser el cambio de kernel (boundary más sensible) — verde.
**Veredicto: BISECTABILITY PASS** (para los snapshots verificados).

Nota: una primera ejecución sin `PYTHONPATH` (importando el `dm_agent` editable del working tree)
dio 8 rojos en `1ef93b7`; **no** es un commit rojo, es contaminación de la sonda, exactamente el
defecto que AGENTS §4.1 advierte. Repetida con aislamiento correcto: verde.

---

## 23. GATES

```
pytest tests/test_conformance_r1_05.py -q   → 128 passed (0.22 s)
pytest tests/test_e2e_crash_matrix.py -q    → 22 passed
pytest tests/test_auditoria_guards_r1_05.py tests/test_auditoria_rutas_mutacion.py -q → 95 passed
ruff check src tests scripts                → All checks passed!
ruff format --check src tests scripts       → 299 files already formatted
mypy src/dm_agent                           → Success: no issues found in 90 source files
python scripts/check_linea_base.py          → ✓ contrato de regresión válido
python scripts/check_perfil.py              → ✓ configuración válida
pytest -q                                   → 3342 passed (208.17 s)
```

**3342 = baseline 3214 + 128 W14.** Coincide con lo reportado.

---

## 24. OTRAS AUDITORÍAS INDEPENDIENTES

- **Writer audit (§26):** writers concentrados en `estado/io.py` (primitivas durables:
  `crear_pending_durable_exclusivo`, `actualizar_pending_atomico_durable`, `eliminar_pending_durable`,
  `fsync_dir`), `estado/gestor.py` (backup), `memoria/entidades.py` (legacy R0-03). Guard W12
  (`test_auditoria_rutas_mutacion.py`) verde. **0 unclassified mutable sink detectado.**
- **Durability (§28):** `estado/io.py` implementa temp→write→fsync(file)→replace→fsync(dir) y unlink
  durable; tests físicos reales (`test_io_durable.py`, `test_io_durable_crash.py`). No mock-only.
- **Exactly-once (§29):** S/N/E/CREATE/dominio/invocación/commit/bootstrap con recovery idempotente;
  W13 matrix lo mide en disco. PASS.
- **Commit/anchor (§30):** `ancla_commit.py` prohíbe `commit_event_sha256` (test lo verifica);
  offset = INICIO del commit event; hash excluye C; `C.datos == M`; TARGET antes de unlink; tail
  posterior separado. PASS.
- **PUBLIC/INTERNAL (§31):** exactamente **una** tool con `capacidad = CAPACIDAD_INTERNAL`
  (`turno.py:70`, `turno.confirmar`); `dispatch_api` la rechaza en ambos vocabularios; no expuesta
  a LLM. PASS.
- **Feature flags / hidden globals (§37-38):** no hay flags que desactiven durabilidad, recovery,
  binding, capability ni guards; no hay estado global mutable que determine campaña/U/frontera/commit.
  PASS.
- **R1-06 boundary (§34):** `scripts/migraciones/001_*` sólo expone transformación pura + wrapper de
  archivo; **no** se llama desde producto (grep: sólo tests). `campaña_activa`/`Sesion.ultima` legacy
  preservados. Sin migración productiva. PASS.
- **Baseline (§36):** `tests/_regreso/` sin cambios desde el base R1-05 ni en W14. INTACT.
- **Startup/bootstrap/campaign isolation/bitácora/guards:** focal verde + full suite.

---

## 25. FINDINGS

### F-W14-01 — A34 mapeado a tests que no validan el criterio

- **Severity:** MODERATE.
- **Tipo:** TRACEABILITY GAP / TEST GAP (no es producto bug demostrado; el comportamiento puede
  existir transitivamente vía `M`/prefijo de `N`, pero no está reproducido por ningún test).
- **Autoridad PRE-W14:** kernel canónico NK15 **A34** (`doc/specs/2026-09-22-r1-05-kernel-normativo.md:4709`):
  «contexto reconstruido con campos existentes: **una escena `APPLIED` aparece en el contexto** |
  Y15 + **NK7.2 regla 2**». NK7.2 regla 2 (`:2166-2171`): «La escena APPLIED está DENTRO del contexto».
- **Path/commit de la afirmación W14:** `tests/test_conformance_r1_05.py` (`CONFORMIDAD["A34"]`,
  líneas 285-291), §11.1 del PLAN (fila A34), `.scratch/r1-05-impl/w14/TRACEABILITY-R1-05.md:50`
  («**COVERED**»).
- **Tests mapeados:** `tests/test_w6_domain_transition.py::test_dominio_apply_fisico_una_vez` y
  `tests/test_contexto_operativo.py::test_incluye_personaje_id_real_del_combate_activo`.
- **Repro:**
  1. `test_dominio_apply_fisico_una_vez` aplica una **transición de dominio** (ficha HP) y comprueba
     `efectos_previstos`; **no** construye contexto ni escena.
  2. `test_incluye_personaje_id_real_del_combate_activo` comprueba un id de personaje en el bloque
     de contexto operativo; **no** contiene escena `APPLIED`.
  3. Búsqueda exhaustiva (`grep`) en `tests/**`: **ningún** test referencia
     `escena_destino_normalizada`/`escena_target` ni asierta que una subop `escena.transicionar`
     `APPLIED` aparezca en el contexto. La única aserción de escena es el caso **vacío**
     (`test_ejemplos_vivos_escena_predecesora_sin_subops`, A24).
  4. `grep` en `src/dm_agent/**`: los símbolos de la receta `contexto_de_unidad`/`ventanas_contexto`
     (NK7.2) **no existen**; el contexto productivo lo construye `memoria/contexto.py`
     (`ConstructorContextoMemoria`), que no aplica `ventanas_contexto`.
- **Impacto:** la afirmación W14 «63/63 COVERED» no es reproducible para A34; el módulo de
  conformidad sólo verifica **existencia de nodeids**, por lo que no detectó el mapeo incorrecto. La
  ruta positiva de escena en contexto (y, de paso, `escena_target` positivo) queda sin cobertura
  verificable.
- **Owner wave:** W6/W9 (implementación del comportamiento) y **W14** (mapeo de conformidad).
- **Corrección mínima (no aplicada):** o bien (a) añadir un test que construya una `U` con una subop
  `escena.transicionar` `APPLIED` y asierte que su ventana/destino aparece en el contexto reconstruido
  (y, si procede, el caso positivo de `escena_target`), o (b) degradar el veredicto de A34 a `PARTIAL`
  y documentar la equivalencia/deuda con adjudicación explícita. No se aplica en este review.

### Observaciones no bloqueantes (MINOR)

- **M-W14-1 (MINOR):** las descripciones de §11.1 condensan el texto normativo de NK15 (p. ej. A36
  omite `ejecucion_completa(U) == (fase_ejecucion == COMPLETA)`; A55 omite los detalles de
  offset/huella; A7 omite «un replay cross-campaña ⇒ INVALID»; A17 omite «no condiciona a sus hijas»).
  Con la aclaración «requisito (NK15)» y el kernel como autoridad no hay pérdida normativa, pero
  conviene no tratar §11.1 como texto autoritativo independiente.
- **M-W14-2 (MINOR):** el oráculo de W14 comprueba funciones de **nivel superior** por `ast`; una
  referencia a un helper no-test homónimo pasaría. En la práctica los 160 nodeids son tests
  recolectados (verificado), así que no hay efecto material hoy.

---

## 26. CLOSURE TABLE

| criterio | veredicto |
|---|---|
| W14 PRE-BASE CONTRACT | **PARTIAL** (A34) |
| W14 PLAN DIFF | **DOCUMENTARY** (0 goalpost shift) |
| ARQUITECTURA DIFF | **ACCURATE** |
| A1-A63 | **PARTIAL (62/63)** |
| W14 TESTS | **LOAD-BEARING (estructural); semantic gap en A34** |
| KERNEL | **MATCH** |
| F-08 AUTHORIZATION | **VALID** |
| C2-LITE | **FROZEN** |
| 19 WAVES | **CONFORME** (18 cerradas+commiteadas; W14 sin commit) |
| TRACEABILITY | **PARTIAL** |
| WRITER/RECOVERY | PASS |
| DURABILITY | PASS |
| I-W14 | PASS |
| EXACTLY-ONCE | PASS |
| COMMIT/ANCHOR | PASS |
| TOOL PLANNING | PASS |
| PUBLIC/INTERNAL | PASS |
| STARTUP | PASS |
| BOOTSTRAP | PASS |
| BITACORA | PASS |
| GUARDS | PASS |
| CRASH MATRIX | PASS |
| CAMPAIGN ISOLATION | PASS |
| HISTORICAL CRITICAL/MODERATE | ALL CLOSED |
| BISECTABILITY | PASS |
| BASELINE | INTACT |
| R1-06 BOUNDARY | INTACT |
| DOCS VS REALITY | MATCH |
| PRODUCT DIFF W14 | 0 |
| FULL SUITE | GREEN (3342 passed) |

---

## 27. VEREDICTO

```
R1-05 W14 FINAL CLOSURE REVIEW — ROJO / NO APROBADO

0 Critical
1 Moderate  (F-W14-01: A34 sin cobertura reproducible)

W14 PRE-BASE CONTRACT   PARTIAL
NO GOALPOST SHIFT       confirmado
A1-A63                  PARTIAL (62/63)
TRACEABILITY            PARTIAL
KERNEL                  MATCH
F-08 AUTHORIZED         VALID
C2-LITE                 FROZEN
I-W14                   PASS
WRITER/RECOVERY         PASS
DURABILITY              PASS
EXACTLY-ONCE            PASS
COMMIT/ANCHOR           PASS
TOOL PLANNING           PASS
PUBLIC/INTERNAL         PASS
STARTUP                 PASS
BOOTSTRAP               PASS
BITÁCORA                PASS
GUARDS                  PASS
CRASH MATRIX            PASS
CAMPAIGN ISOLATION      PASS
ALL HISTORICAL C/M      CLOSED
BISECTABILITY           PASS
BASELINE                INTACT
R1-06 BOUNDARY          INTACT
DOCS MATCH REALITY      MATCH (salvo el exceso de la afirmación 63/63)
0 PRODUCT DIFF W14
FULL SUITE              GREEN (3342)

W0a-W13                 CLOSED AND COMMITTED
W14                     IMPLEMENTED, NO CLOSED
R1-05                   PENDIENTE DE CORRECCIÓN DE F-W14-01
NO commit. NO R1-06. NO se corrige ningún finding en este review.
```

No se declara `19/19 WAVES CLOSED`. No se declara R1-05 final closure aprobado.

**PARA.**
