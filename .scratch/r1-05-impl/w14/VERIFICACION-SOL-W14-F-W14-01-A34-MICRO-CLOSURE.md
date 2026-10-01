# R1-05 W14 — MICRO-CLOSURE F-W14-01 / A34 (SOL, reviewer adversarial)

> Rol: reviewer adversarial de micro-closure. **Read-only.** Sin corregir, sin editar producto/tests/
> PLAN/kernel/ARQUITECTURA, sin staging, sin commit, sin R1-06.
> Modelo: GPT-5.6 Sol, thinking high, contexto fresco, sin fallback.
> HEAD de ejecución: `8700ce588e50ba91bec60d9608ece119c34c9b0f`.
> Autoridad primaria releída **antes** de la adjudicación del implementer: kernel
> `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK7.2/NK9.5/NK15), spec R1-05
> `doc/specs/2026-09-21-r1-05-checkpoint-autosave-coherente.md` (§7.4 R1-05-153, G-23, R1-05-K1.10).
> Finding origen preservado sin tocar: `.scratch/r1-05-impl/w14/VERIFICACION-SOL-W14-FINAL-CLOSURE.md`.
> Único artefacto creado: este fichero.

---

## 1. PREFLIGHT

```
git rev-parse HEAD            → 8700ce588e50ba91bec60d9608ece119c34c9b0f   ✓
git status --short (tracked)  → M doc/plans/… · M docs/ARQUITECTURA.md · M tests/test_bucle_normal_unit.py
git diff --stat               → PLAN (+74) · ARQUITECTURA (+53/-5) · tests/test_bucle_normal_unit.py (+138)
git diff --name-status        → M (3 tracked)
git diff --check              → limpio (0 whitespace)
git diff --cached --stat      → vacío (0 staged)
git diff --stat -- src/       → vacío (0 producto)
git diff --stat -- doc/specs/ → vacío (0 kernel)
```

- **HEAD == 8700ce5** confirmado. **0 staged.**
- **0 src diff**, **0 kernel diff**.
- El review ROJO previo (`VERIFICACION-SOL-W14-FINAL-CLOSURE.md`) **permanece intacto** (untracked,
  sin `.git` status de modificación; contenido idéntico al leído).
- Diff W14 actual: W14-original (ARQUITECTURA + §11.1 del PLAN) **más** la corrección F-W14-01
  (2 tests nuevos en `tests/test_bucle_normal_unit.py` + referencia de tests de la fila A34 en el
  PLAN). El `docs/ARQUITECTURA.md` **no** contiene cambios de la corrección F-W14-01 (todo su diff es
  W14-original: K0.4/NK15/§11.3).

---

## 2. AUTORIDAD PRIMARIA (frase exacta)

Releída literalmente antes de leer la adjudicación del implementer:

- **NK15 A34** (`:4709`): «**contexto reconstruido con campos existentes:** una escena `APPLIED`
  aparece en el contexto | Y15 + **NK7.2 regla 2**».
- **NK7.2 `ventanas_contexto` paso 2** (`:2147-2151`):
  `s ∈ U.suboperaciones con s.nombre == "escena.transicionar" ∧ s.efecto.estado == "APPLIED"
   ∧ s.efecto.escena_destino_normalizada != None` → aporta su ventana
  `(artefacto := s.efecto.prueba.artefacto, bytes := s.efecto.prueba.bytes_canonicos_hex)`.
- **NK7.2 regla 2** (`:2162-2166`): «**La escena APPLIED está DENTRO del contexto.** Una suboperación
  `escena.transicionar` `APPLIED` aporta su ventana de `N` **y** su destino estructurado
  `escena_destino_normalizada` (el paso 2 garantiza que la ventana de la escena no se pierde por no
  ser un efecto de nivel de operación); omitirla dejaría fuera del contexto una escena confirmada».
- **NK7.2 regla 5** (`:2170-2172`): un efecto `INTENT`/`NOT_APPLIED`/`UNDECIDABLE` **no** aporta
  contexto.
- **NK9.5** (`:3136-3148`): `applied_scene_subops := subops nombre == "escena.transicionar" APPLIED`;
  `escena_target := escena_destino_normalizada de la de MAYOR effect_seq` (vacío ⇒ escena del
  predecesor); `escena_actual := escena_target`; «`escena_actual` se materializa en el COMMIT y sólo
  ahí».
- **Spec R1-05 §7.4 R1-05-153** (`:1267-1275`, `:3539-3556`): `escena.transicionar` se inscribe como
  **suboperación `APPEND_BACKED`** con su `PruebaAppend` propia y su `escena_destino_normalizada`.
- **Spec R1-05 §7.4 R1-05-K1.10** (`:1299`): `tags[1] == escena_destino_normalizada` · «POSICIÓN FIJA
  = autoridad estructurada».
- **Spec R1-05 G-23** (`:4713`): «`transicion_escena` sólo se produce por el camino de transición de
  escena … el **único** productor (`escena.transicionar`) inscribe la suboperación `APPEND_BACKED` de
  escena **con `escena_destino_normalizada`** … un camino que apenda `transicion_escena` sin
  suboperación ⇒ rojo».
- **R1-05-13bis / I-22 / G-28 / G-33** (spec `:620`, `:1416`, `:4718`, `:4723`): los ordinales son
  contiguos base 0 sin contador persistido, y **ningún estado durable (en particular la escena) se
  deriva del próximo libre**. Se comprueba que `escena_target` se deriva de `effect_seq`/`max(APPLIED)`
  (no de `len(lista)`): **conforme en este eje**.

**Frase de autoridad exacta.** El estado autoritativo del destino de una escena es
`Suboperacion.efecto.escena_destino_normalizada` de la subop **`nombre == "escena.transicionar"`** de
mayor `effect_seq` en `APPLIED`; `tags[1]` de la entrada `transicion_escena` es **el mismo valor**
(K1.10) y el COMMIT usa el campo de `U`, **no** `N` (R1-05-146/153). `APPLIED` significa que la
ventana sellada de la subop es la que entra al contexto; `INTENT`/`NOT_APPLIED`/`UNDECIDABLE` no
aportan contexto. **A34 exige que esa escena `APPLIED` (ventana + destino estructurado) esté en el
contexto reconstruido**, y NK7.2 regla 2 reconoce la escena mediante el nombre de subop
`escena.transicionar` y `escena_destino_normalizada != None`.

---

## 3. LECTURA DE LOS TESTS NUEVOS

`tests/test_bucle_normal_unit.py` (+138 líneas). Los dos tests usan:

- `TurnoDurable.ejecutar_normal` real con `escena_transicionar` y el **planner real**
  (`crear_registro_planificadores` → `planificar_escena` → `_calcular_transicionar`), con
  `_ClienteCaptura` que conserva los `messages` reales enviados al LLM.
- `AgenteDM._messages_base` (producto) y `ConstructorContextoMemoria.construir_bloque_memoria`
  (producto) para el contexto.
- En el negativo: `construir_llm_tool_batch` + `planificar` + `publicar_invocacion_planificada` +
  `ejecutar_invocacion` (producto), mismo disco/subop/destino sellado.

No hay shortcut de fixture que altere memoria directamente: los tests leen el `N` físico y los
`messages` reales. **Conforme en intención**; el límite (ver §5) es que el path productivo materializa
la escena como `n.registrar`.

---

## 4. EVIDENCIA EMPÍRICA (sonda en `/tmp`, repo intacto)

Sonda `/tmp/a34probe/probe_a34.py` (copia de los helpers del test, `PYTHONPATH` al repo).

**Negativo INTENT vs APPLIED:**

```
plan.entradas_n[0].tags: ['transicion', 'cripta_a34', 'normal', 'pj:tyr']
tras publicar INTENT:  subop n.registrar | estado: INTENT | escena_destino_normalizada: None
                       N físico = ""  → contexto INTENT contiene 'Cripta A34': False
tras APPLIED:          subop n.registrar | estado: APPLIED | escena_destino_normalizada: None
                       N físico contiene la entrada transicion_escena con tags[1]="cripta_a34"
                       → contexto APPLIED contiene 'Cripta A34': True ; 'cripta_a34': False
```

**Turno NORMAL completo:**

```
M.escena_actual tras turno 1 (escena APPLIED+commit): ''
M.escena_actual tras turno 2:                         ''
llamada 0: 'Cripta A34' in: False      (antes de aplicar)
llamada 1: 'Cripta A34' in: True       (turno siguiente, N ya confirmada)
```

**Hechos duros:**

1. El efecto durable de la transición es una subop **`n.registrar`** con
   **`escena_destino_normalizada = None`** (`coordinador.py:869-910`, llamada `:1143-1157`).
2. `M.escena_actual` **no avanza**: queda `""` aunque existe una entrada `transicion_escena`
   confirmada con `tags[1]="cripta_a34"`.
3. El contexto (`ConstructorContextoMemoria`) lee `N` **hasta EOF** (`memoria/narrativa.py:99-111`,
   sin frontera confirmada) y renderiza `[tipo] título: contenido`; **no** renderiza `tags`. El
   destino aparece como **prosa** ("Cripta A34" del título/contenido), no como el valor estructurado
   `cripta_a34`. El test asierta la prosa; `assert "cripta_a34" in n` va contra el **fichero crudo**,
   no contra el contexto.
4. No existe en `src/` **ningún** camino que fije `escena_destino_normalizada != None` (grep: todos
   los call-sites pasan `None`) ni que cree una subop `nombre == "escena.transicionar"` en el camino
   durable; `commit.py::escena_target` (`:420-438`) es, por tanto, **código muerto** (siempre
   predecesor). Ningún test del repo referencia `escena_destino_normalizada`.

---

## 5. ADJUDICACIÓN DEL RESIDUAL (kernel manda)

Distinción **semántica exigida** vs **representación posible**:

- A34 exige que una escena `APPLIED` **aparezca en el contexto**. La sonda demuestra que la entrada
  `transicion_escena` (prosa + `tags[1]`) **sí** aparece tras `APPLIED` y **no** con solo `INTENT`.
  **Observable: cubierto.**
- Pero la autoridad de A34 es **NK7.2 regla 2**, que exige que la escena sea una subop
  **`escena.transicionar`** con **`escena_destino_normalizada != None`**. El kernel **sí** exige ese
  campo como **autoridad del destino** (NK9.5 `:3140`; R1-05-K1.10 `:1299`; R1-05-153 `:1267-1275`;
  G-23 `:4713`), y el COMMIT debe usarlo (`:1306`). Por la regla del encargo §4 («si kernel sí exige
  uno de esos campos como autoridad: `tags[1] + N` **NO basta**»), el residual **no** es
  «no requerido».

Conclusión explícita:

- **`escena_destino_normalizada = None`: NONCONFORMANT** (el kernel lo exige en la subop de escena).
- **SUBOP OWNERSHIP: WRONG** (no es `escena.transicionar`; es `n.registrar` genérico).
- **`escena_target`: REQUIRED AND MISSING** (NK9.5; siempre devuelve el predecesor).
- **`M.escena_actual`: REQUIRED AND MISSING** (probe: `""` tras escena APPLIED; contradice NK9.5
  `:3148` y la coherencia de admisión `:3452-3456`).
- **`tags[1]`: NORMATIVE REPRESENTATION** (K1.10), pero **no basta por sí solo**: el kernel exige la
  subop + el campo de `U`, no solo el tag.
- **R1-05-13bis/I-22/G-28/G-33 (ordinales):** satisfechos; la escena se deriva de `effect_seq`, no de
  `len(lista)`. Este eje no es el problema.

El residual **no es un defecto de la corrección de tests** (la corrección es honesta y load-bearing),
pero **sí es una desviación kernel↔implementación** que la adjudicación del implementer clasifica como
«fuera de alcance». El kernel no la autoriza; el encargo §32 la tipifica como **MODERATE**.

---

## 6. SENSITIVITY (copia aislada `/tmp/a34sens`, repo intacto)

Baseline en la copia (con `PYTHONPATH` a la copia, verificado `dm_agent.__file__` = copia): 7 passed.

| sonda | mutación | test | resultado |
|---|---|---|---|
| **A** | `contexto.py`: `no_resumen` excluye `transicion_escena` | positivo | **RED** (`AssertionError`, ausencia semántica de escena) |
| **B** | `coordinador.publicar_invocacion_planificada`: append físico de `N` al publicar `INTENT` | negativo | **RED** (`AssertionError` en el aserto INTENT: la escena se filtra) |
| **Reviewer** | `contexto.py`: `recientes` usa estado anterior (`no_resumen[:-1]`) | positivo | **RED** |

Las tres fallan por **ausencia/aparición semántica de la escena**, no por import/setup. Copia
restaurada e **idéntica** al repo (`diff -q` OK). **Sensitivity load-bearing: PASS.**

---

## 7. GATES Y REGRESIÓN

```
pytest tests/test_bucle_normal_unit.py                                  → 7 passed
pytest tests/test_bucle_normal_unit.py -k a34                           → 2 passed
pytest tests/test_conformance_r1_05.py -q                               → 128 passed
W13 tests/test_e2e_crash_matrix.py -q                                   → 22 passed
W12 test_auditoria_guards_r1_05 + test_auditoria_rutas_mutacion -q      → 95 passed
W10 tests/test_bitacora_proyeccion + test_bitacora_crash -q             → 49 passed
W9  test_bucle_* (subset) -q                                            → 57 passed
W0b tests/test_r1_05_harness_selfcheck.py -q                            → 15 passed
ruff check src tests scripts                                            → All checks passed!
ruff format --check src tests scripts                                   → 299 files already formatted
mypy src/dm_agent                                                       → Success: no issues found (90 files)
python scripts/check_linea_base.py                                      → ✓ (sin re-anclar)
python scripts/check_perfil.py                                          → ✓
pytest -q                                                               → 3344 passed (255 s)
```

Full suite **GREEN (3344)**. Focal A34 **2 passed**. Conformidad **128 passed**.

---

## 8. PLAN / A1-A63 / FREEZE

- **PLAN §11.1 fila A34**: el texto del requisito es el de NK15 sin cambio («contexto reconstruido
  con campos existentes: escena APPLIED aparece en el contexto»); solo cambiaron las **referencias de
  tests** a los dos nuevos. **No goalpost shift.**
- **A1-A63**: el módulo de conformidad sigue cubriendo A1-A63 (63 entradas); la corrección no alteró
  IDs, significados ni counts ajenos. **63/63 en forma**; A34 queda en forma **PARTIAL** por la
  representación kernel no materializada (§5).
- **Product freeze**: `git diff -- src/` vacío. **0 producto.**
- **Kernel freeze**: `git diff -- doc/specs/` vacío. **0 kernel.**
- **ARQUITECTURA**: su diff es W14-original (K0.4/NK15/§11.3); la corrección F-W14-01 **no** la tocó.
- **R1-06**: intacto (sin migración/repair productivo añadido).
- **STATUS FINAL**: HEAD `8700ce5`, 0 staged, `git diff --check` limpio; el reviewer solo creó este
  fichero.

---

## 9. FINDINGS

### F-W14-01 — A34 mapeado a tests no semánticos

- **Estado: CLOSED como test-gap.** La corrección aporta dos tests que usan el camino productivo
  (planner + coordinador + `TurnoDurable` + `ConstructorContextoMemoria` + `messages` reales),
  demuestran causalidad (`APPLIED` sí / antes no) y son load-bearing (3 sensibilidades RED). El
  defecto concreto (nodeids que no probaban el observable) queda resuelto.
- **Pero no habilita el cierre de A34** (ver F-W14-02).

### F-W14-02 — La transición de escena no materializa la subop/representación que el kernel exige

- **ID:** F-W14-02.
- **Severity:** **MODERATE** (encargo §32: «kernel exige `escena_target`/`M.escena_actual` y no se
  materializa»).
- **Tipo:** **KERNEL/IMPLEMENTATION MISMATCH** (y **TEST GAP** asociado: ningún test referencia
  `escena_destino_normalizada` ni el caso positivo de `escena_target`).
- **Cláusulas kernel:** NK7.2 paso 2/regla 2 (`:2149`, `:2162`); NK9.5 (`:3136-3148`); spec R1-05
  §7.4 R1-05-153 (`:1267-1275`, `:3539-3556`), R1-05-K1.10 (`:1299`), G-23 (`:4713`), §13.3
  (`:1306`).
- **Product path:** `herramientas/planificadores.py:114` (`crear_planificador_escena`) →
  `estado/planificacion.py` `PlanInvocacion.entradas_n` →
  `estado/coordinador.py:1143-1157` (`publicar_invocacion_planificada`) → `construir_efecto_n`
  (`:869-910`, `escena_destino_normalizada=None`) → subop `nombre="n.registrar"` (`:1154`) →
  `commit.py::escena_target` (`:420-438`) no lo reconoce.
- **Exact repro:** sonda `/tmp/a34probe/probe_a34.py` §4; en el turno NORMAL real, tras
  `escena.transicionar` APPLIED+commit: `M.escena_actual == ""` y `N` tiene
  `tipo="transicion_escena"`, `tags[1]="cripta_a34"`; la subop durable es `n.registrar` con
  `escena_destino_normalizada=None`.
- **Expected (kernel):** subop `nombre == "escena.transicionar"` con
  `efecto.escena_destino_normalizada == tags[1]`; `escena_target` = destino; `M.escena_actual ==
  tags[1]` de la última `transicion_escena` confirmada; NK7.2 paso 2 reconoce la escena.
- **Actual:** subop `n.registrar`, `escena_destino_normalizada=None`; `escena_target` = predecesor;
  `M.escena_actual == ""`; NK7.2 paso 2 no dispara (la ventana entra solo por el paso 1 genérico).
- **Impact:** (i) `M.escena_actual` nunca refleja la escena aplicada → verdad durable (M) y estado del
  mundo (N) divergen; la coherencia de admisión de `:3452-3456` no está implementada y no lo detecta;
  (ii) el contexto productivo no ejecuta la receta `contexto_de_unidad`/`ventanas_contexto` (lee `N`
  a EOF), de modo que la representación estructurada de escena del kernel no se ejerce; (iii) A34
  queda **PARTIAL** (observable sí, representación kernel no).
- **Owner wave:** W6/W7 (productor durable del efecto de escena) + W9 (routing); W14 **no** introduce
  el defecto (solo lo hace visible). Fix de producto ⇒ wave de producto, no W14.
- **Minimal correction:** en el camino durable, cuando la invocación sea `escena.transicionar` (o su
  entrada sea `tipo == "transicion_escena"`), inscribir la subop con
  `nombre="escena.transicionar"` y `escena_destino_normalizada = entrada.tags[1]` (y `escena_origen`),
  de modo que `escena_target`/`M.escena_actual` y NK7.2 paso 2 funcionen; añadir test del caso
  positivo de `escena_target` y de la coherencia `M.escena_actual == tags[1]`.

### Observación no bloqueante (no re-abre el review final)

- El contexto productivo (`ConstructorContextoMemoria`, `memoria/narrativa.py:99-111`) lee `N` **hasta
  EOF**, no el prefijo confirmado (`M.narrativa_bytes_confirmados`) que NK7.2 exige para
  `contexto_de_unidad`. No se ha reproducido una ruta alcanzable que filtre una escena no-`APPLIED`
  (la recuperación precede a la construcción de contexto), por lo que **no** se eleva a finding
  bloqueante en este micro-closure; se registra como riesgo arquitectónico preexistente ya señalado en
  el review final previo.

---

## 10. CLOSURE TABLE

| criterio | veredicto |
|---|---|
| F-W14-01 | **CLOSED** (como test-gap; observable demostrado) |
| A34 | **PARTIAL** (observable sí; representación kernel no materializada) |
| AUTHORITY | **MISMATCH** (NK7.2 regla 2 / NK9.5 exigen `escena.transicionar` + `escena_destino_normalizada`) |
| APPLIED SCENE | **IN CONTEXT** (prosa/título de `transicion_escena`) |
| INTENT-ONLY | **EXCLUDED** (no hay append físico; la ventana no entra) |
| APPLIED CAUSALITY | **PROVEN** (antes no / después sí) |
| SUBOP OWNERSHIP | **WRONG** (`n.registrar`, no `escena.transicionar`) |
| tags[1] | **NORMATIVE REPRESENTATION** (pero no suficiente por sí solo) |
| `escena_destino_normalizada=None` | **NONCONFORMANT** |
| escena_target | **REQUIRED AND MISSING** |
| M.escena_actual | **REQUIRED AND MISSING** (`""` tras escena APPLIED) |
| CONTEXT PATH | **PRODUCT REAL** (pero `ConstructorContextoMemoria`, no `contexto_de_unidad`) |
| ORACLE | **SEMANTIC** (messages reales + causalidad) |
| SENSITIVITY A | **RED** |
| SENSITIVITY B | **RED** |
| REVIEWER SENSITIVITY | **RED** |
| NODEID-ONLY GAP | **REMOVED** (A34 ahora apunta a tests semánticos) |
| A1-A63 | **63/63 en forma; A34 PARTIAL** |
| PLAN SEMANTICS | **UNCHANGED** (no goalpost shift) |
| PRODUCT DIFF | **0** |
| KERNEL DIFF | **0** |
| R1-06 | **INTACT** |
| FULL | **GREEN (3344)** |

---

## 11. VEREDICTO

```
R1-05 W14 — F-W14-01 / A34 MICRO-CLOSURE — ROJO / NO APROBADO

0 Critical
1 Moderate  (F-W14-02: la escena APPLIED no materializa la subop `escena.transicionar`
             ni `escena_destino_normalizada`; `escena_target`/`M.escena_actual` REQUIRED AND MISSING)

F-W14-01                CLOSED como test-gap (tests reales, causales y load-bearing)
A34                     PARTIAL (observable in-context; representación kernel no conformante)
APPLIED SCENE           IN CONTEXT
INTENT-ONLY             EXCLUDED
APPLIED CAUSALITY       PROVEN
SUBOP OWNERSHIP         WRONG
tags[1]                 NORMATIVE REPRESENTATION (no suficiente por sí solo)
escena_destino_normalizada=None   NONCONFORMANT
escena_target           REQUIRED AND MISSING
M.escena_actual         REQUIRED AND MISSING
NODEID-ONLY GAP         REMOVED
SENSITIVITY A/B/REVIEWER   RED / RED / RED
PLAN SEMANTICS          UNCHANGED (0 goalpost shift)
A1-A63                  63/63 en forma; A34 PARTIAL
PRODUCT DIFF            0
KERNEL DIFF             0
R1-06                   INTACT
FULL SUITE              GREEN (3344)

W0a-W13                 CLOSED AND COMMITTED
W14                     NO CLOSED
R1-05                   FINAL CLOSURE NO APROBADA (bloqueada por F-W14-02)

NO commit. NO R1-06. NO se corrige ningún finding en este review.
```

**PARA.**
