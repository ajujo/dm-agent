# VERIFICACION-SOL-PLAN-R2 — R2 PLAN review adversarial

> **REVIEW ONLY.** No modifica producto, tests ni PLAN. No stagea, no commitea.
> Crea únicamente este documento.
> Rol: REVIEWER ADVERSARIAL (GPT-5.6 Sol, contexto fresco, sin fallback).
> Base: `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798` (`main`). R1 CLOSED/FROZEN.

---

## 0 — Preflight

```
git rev-parse HEAD        -> 3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798   OK
git branch --show-current -> main                                      OK
git diff --cached         -> vacío                                      OK (0 staged)
git status --short        -> solo untracked (plan/recon/scratch)        OK
```

Artefactos evaluados (todos leídos):

- `doc/plans/2026-10-06-r2-script-escena-verdad.md` (796 líneas).
- `.scratch/r2-recon/{RECON-R2,DECISION-H1,TEST-GAPS-R2,DEPENDENCY-MAP-R2}.md`.
- `.scratch/r2-plan/{H1-FROZEN,PLAN-VERIFICATION-R2,TEST-MAP-R2,RISK-MAP-R2}.md`.
- Autoridad: `AGENTS.md`, `docs/PLAN_FASES.md` R2, `docs/BACKLOG.md` R2, `docs/ARQUITECTURA.md`,
  `docs/DECISIONES_ABIERTAS.md`, `D-VISION-03/04/05`, ADR-0006/0008/0009.
- R1-05 frozen: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (`R1-05-K0.2/K0.3`),
  `doc/specs/2026-09-21-r1-05-checkpoint-autosave-coherente.md` (§5.2 `R1-05-3`, §23.3).
- R1-06 frozen: `.scratch/r1-06-recon/LEGACY-MATRIX-R1-06.md`,
  `.scratch/r1-06-impl/w7/CONFORMANCE-MATRIX-R1-06-FINAL.md`.
- Código: `src/dm_agent/esquemas/{estado,unidad,aventura}.py`,
  `src/dm_agent/estado/{commit,gestor}.py`, `src/dm_agent/herramientas/escena.py`.

---

## 1 — Veredicto

**REJECT PLAN.** 0 Critical, **3 Moderate**, 13 LOW.

El PLAN es sustancialmente correcto y bien derivado, pero **no puede congelarse** con los
Moderate M1–M3 abiertos: uno toca el boundary R1-05 (W6), otro contradice la restricción de
R2.6 (regresión) y otro carece del mapa de retirada de tests que el propio review exige.

No se corrige el PLAN en esta review. Se reportan los hallazgos y la corrección mínima.

---

## 2 — Adjudicaciones load-bearing

### R2-A1 — `M` v3 / `capitulo_id`

**Autoridad (literal, priorizada sobre comentarios):**

- `doc/specs/2026-09-21-r1-05-checkpoint-autosave-coherente.md:325-333` **R1-05-3**:
  «R1-05 persiste `turno + escena + fase + sesión` … **No** materializa capítulo. La parte
  «capítulo» … se satisface en **R2** mediante **evolución versionada** del manifest (el campo
  llega con `version_schema = 3` y su migrador), no por adelantarlo aquí.»
- `doc/specs/2026-09-22-r1-05-kernel-normativo.md:54` **R1-05-K0.3**: «modelo estructurado de
  **capítulo** y su materialización en `M` (`version_schema = 3`) → **R2**».
- `doc/specs/2026-09-21-…:5208-5210` §23.3: «el modelo estructurado de capítulo … y su
  materialización en `M` como `version_schema = 3` con su migrador».

**Decisión: A (PERSISTIR) — AUTHORIZED.** No es una «reserva de número»: es una obligación
normativa de R2 explícita en tres sitios del contrato R1-05. La alternativa B (derivar y
diferir) contradiría autoridad superior. El PLAN acierta al elegir A.

**PERO** el diseño de W6 está **incompleto** frente a lo que la propia adjudicación A exige
(ver M1). La autoridad autoriza W6; no lo valida como está.

### R2-A2 — `EscenaActual`

**Decisión: A (proyección/definición de script; sin play state mutable).** Correcto y avalado
por `D-VISION-04` §«invierte la política de avisos … solo para el jugador» y
`ARQUITECTURA.md` §5 (la descripción es **parte del estado**, no texto libre) — pero eso es el
modelo de escena de **contenido**; el estado mutable de juego no queda exigido por R2.2.

El PLAN separa `Escena` (script) / `M.escena_actual` (puntero) / `ContextoDM` (proyección) y
`escena_actual` sigue siendo `str` (slug). **No hay doble ownership de `EscenaActual`.** La
decisión de no introducir un tipo `EscenaActual` que fusione script y runtime es la correcta.
El nombre del roadmap se satisface sin crear la ambigüedad `door exists` vs `door open`.

**Sound.** (Nota de naming: conviene que `docs/esquemas/guion.md` declare explícitamente que
«`EscenaActual` del roadmap == `Escena` de contenido + `M.escena_actual` + `ContextoDM`».)

### R2-A3 — Contexto DM/Jugador

**Decisión: sound, con denominador no declarado (LOW-2).**

- Consumidor del prompt: `ConstructorContextoGuion.construir_bloque_dm` → `ContextoDM`.
- Consumidor de narración/datos de tool: `ContextoJugador`.
- El DM LLM **sí** recibe secretos de la escena **actual** (`Visibilidad.DM` de la escena
  actual) y **no** recibe capítulos/escenas futuras ni `Visibilidad.OCULTO`.
- DoD «solo capítulo/escena permitidos llegan al contexto» = `ContextoDM` excluye futuro.
  Cumplido.

Esto es coherente con `D-VISION-03` («consume el guion por secciones, nunca el futuro») y con
la lectura literal del DoD. **No es leakage by design**: el futuro queda fuera
estructuralmente. La ambigüedad `ContextoDM` vs `ContextoJugador` no alcanza severidad
Moderate. Falta, sin embargo, fijar el **denominador** de «100 % anti-spoiler» (LOW-2).

### R2-A4 — Sin writer productivo de guion

**Decisión: NO WRITER OK para el DoD.** R2 DoD exige «una aventura fixture se carga, se
valida y se renderiza», no autoría. El fixture versionado en `tests/fixtures/` + writer crudo
satisfacen el DoD. La autoría con evento es R5 (coherente con `AGENTS.md` §15, que prohíbe
crear el escritor-producto sin lector/caso; aquí el lector es el runtime).

**Riesgo LOW-11:** el PLAN no exige que `cargar_guion`/`escribir_guion_por_texto` requieran la
existencia de una `Aventura` registrada; la identidad se ancla por ruta + campos internos. El
runtime (`ConstructorContextoGuion`) sí resuelve la aventura activa antes, pero el contrato de
escritura debería declarar el binding a `Aventura` (o justificar por qué no).

### R2-A5 — Fixture de las 8 escenas

**Decisión: GAP (MODERATE) — el PLAN no elige A/B y usa «se amplía».**

`docs/BACKLOG.md:244` R2-06: «Migrar ocho escenas a fixture | **Regresión preservada**; runtime
deja de depender de `ESCENAS`». `docs/PLAN_FASES.md:213` R2.6 idéntico. No existe autoridad que
permita **inventar hechos del mundo** en las 8 escenas; la autoridad exige **preservar** la
regresión.

El PLAN §6 dice literalmente «El contenido **se amplía** (hoy no tiene puertas/ventanas/
visibilidad)» y mapea `(no existía) → accesos/objetos/iluminacion/visibilidad`. Formalizar la
prosa existente (p. ej. `camara_sellada` ya describe «puerta de hierro que exige una llave») es
legítimo; **inventar** ventanas u objetos que la prosa no menciona no lo es. El PLAN no
distingue ambos casos ni declara el conjunto de hechos nuevos.

### R2-A6 — Retirada de tests

**Decisión: GAP (MODERATE).** El PLAN §3 afirma «tests atados a `ESCENAS` = 106» y
`TEST-MAP-R2 §3` ordena «migrar/retirar con `retirar_prueba.py`» sin **mapa test-por-test**.

Medición real: en `tests/test_escena_transicionar_f5101.py` solo `TestEscenasDefinidas`
(**11** tests) referencia el símbolo `ESCENAS`; en `tests/test_escena_transicionar_f5102.py`
las referencias están concentradas en `TestEscenasNuevas`, `TestEstructuraCampos`,
`TestEfectosEntrada` y `TestNoRegresionF5101` (aprox. 8–12). El resto de los 106 son tests de
**comportamiento** (tool, validación, aliases, narrativa, prompt, selección) que **no** están
atados a `ESCENAS` y cuyo contrato no puede perderse.

El review exige justo lo que falta: para cada test eliminado/reescrito, `propiedad vieja →
razón de obsolescencia → test de reemplazo o conservado`. Sin ese mapa, «106» es una cifra que
invita a borrado masivo (prohibido por `AGENTS.md §4.1` y por R0-04).

---

## 3 — Findings

### CRITICAL

Ninguno. Se examinaron las tres rutas de Critical:

- **Spoiler leakage by design:** no. `ContextoDM` excluye estructuralmente futuro; secretos de
  escena actual están permitidos por la autoridad y el review.
- **R1 durable-state corruption:** no demostrada. W6 es aditivo y fail-closed; 0 `M` reales
  (`find storage -name estado_partida.json` → **0**). El riesgo de consistencia es Moderate (M1),
  no Critical.
- **Wrong-adventure mutation:** no. Binding por campaña/aventura + resolución de aventura
  activa + negativo de ambigüedad en W5.

### MODERATE

#### M1 — W6 no define consistencia escena↔capítulo, recovery ni legacy

- **Severity:** MODERATE.
- **Authority:** R1-05 spec §5.2 `R1-05-3`, §23.3; kernel `R1-05-K0.3:54`; review R2-A1
  (apartado «IF R2-A1=A»).
- **PLAN section:** §4.6 y W6.
- **Problema:** El PLAN materializa `capitulo_id` pero **no responde** a las preguntas que la
  propia adjudicación A exige:
  1. **No define el invariante** `capitulo_id == capitulo_de(escena_actual)`. No hay validador
     ni test que detecte `escena_actual ∈ C1` con `capitulo_id = C2`.
  2. **No define recovery** de los dos campos desde la misma subop: `escena_target` y
     `capitulo_target` deben seleccionarse del **mismo** `EfectoPersistido` APPLIED de mayor
     `effect_seq`; el PLAN dice «espejo» pero no lo fija como invariante de coherencia.
  3. **No define la cadena de migración 001→002** ni qué pasa con un `M` v1 (L4) o v2 (L5):
     `001` produce v2 y el gate de `estado.py` rechazará v2 tras el bump a 3. `002` pone
     `capitulo_id=""` (honesto) pero el runtime no define la semántica de `""` (¿derivar de
     escena? ¿contexto sin capítulo?).
  4. **No menciona L3/L4/L5** ni la prohibición de `checklist #25` de «no hacer current»
     storage legacy. R1-06 congeló esas disposiciones.
- **Impact:** riesgo de **duplicated truth** y de checkpoint incoherente; riesgo de que la
  migración productiva legacy quede sin dueño tras el bump de versión. Es exactamente el
  boundary que el review señaló como load-bearing.
- **Required minimal correction:** en W6, definir explícitamente:
  (a) invariante y test `capitulo_id == capitulo_de(escena_actual)` sobre `M` confirmado,
  con fallo cerrado si diverge;
  (b) `capitulo_target` y `escena_target` derivados del **mismo** efecto APPLIED, con test de
  recuperación/crash que lo verifique;
  (c) semántica de `capitulo_id=""` (derivación desde escena) y política de ejecución de
  `002` coherente con R1-06 (forma vs migración productiva);
  (d) declaración explícita de que L3/L4/L5 conservan su disposición final R1-06.

#### M2 — R2-A5: enriquecimiento de las 8 escenas sin autoridad

- **Severity:** MODERATE.
- **Authority:** `docs/BACKLOG.md:244` y `docs/PLAN_FASES.md:213` R2.6 («Regresión
  preservada»); review R2-A5 («IF NO AUTHORITY FOR ENRICHMENT → MODERATE PLAN GAP»).
- **PLAN section:** §6 (matriz de equivalencia) y W3.
- **Problema:** El PLAN no elige entre (A) equivalencia estricta y (B) enriquecimiento
  autorizado, y usa «El contenido **se amplía**». No hay autoridad para B. La prosa de las 8
  escenas no menciona ventanas; modelar ventanas en ellas sería invención canonizada como
  regresión.
- **Impact:** la «migración/regresión» estaría cambiando el contenido que dice conservar;
  contamina la matriz de equivalencia y puede fijar hechos de mundo falsos.
- **Required minimal correction:** adoptar **A**: equivalencia estricta para las 8 escenas
  (formalizar solo lo que la prosa ya afirma; `obj:llave` es la formalización de la condición
  existente de `camara_sellada`, no un hecho nuevo); mover toda capacidad física nueva
  (ventanas, visibilidad descubrible) a **fixtures separadas** de R2/R4.5. El PLAN debe
  declarar explícitamente qué hechos son formalización y cuáles serían invención, y no
  inventar ninguno.

#### M3 — R2-A6: falta el mapa test-por-test de retirada

- **Severity:** MODERATE.
- **Authority:** review R2-A6; `AGENTS.md §4`/§4.1; R0-04 (`scripts/retirar_prueba.py`,
  `tests/_regreso/linea_base.jsonl`); `docs/PLAN_FASES.md` gate común 1.
- **PLAN section:** §3 («tests atados a `ESCENAS` = 106»), W5 (paso 3) y `TEST-MAP-R2 §3`.
- **Problema:** no existe el mapa requerido. Además, la cifra «106 atados» es **inexacta**:
  solo un subconjunto (≈15–20, concentrado en `TestEscenasDefinidas` y las clases de estructura
  de `f5102`) referencia `ESCENAS`; el resto son tests de comportamiento no atados al símbolo.
- **Impact:** riesgo de borrado masivo que debilite propiedades de tool no relacionadas
  (`TestRegistroNarrativo`, `TestValidacion`, `TestPromptTransicion`,
  `TestSeleccionContextualF5101`, `TestCondicionesAcceso`, `TestNoRegresionF5101`, …), en
  contradicción con R0-04 y con `AGENTS.md §4.1`.
- **Required minimal correction:** antes de W5, producir en el PLAN (o artefacto de wave) el
  mapa `test → propiedad vieja → razón de obsolescencia/reescritura → test de reemplazo o
  conservado` para **cada** def de `f5101`/`f5102`; usar `retirar_prueba.py --id <id> --ref
  <H1/R2-06>` por cada def retirada; aseverar cero pérdida de propiedades no atadas a
  `ESCENAS`.

### LOW (no bloquean por sí solos; se reportan para cierre)

| id | hallazgo | authority/checklist | corrección mínima |
|---|---|---|---|
| LOW-1 | `Visibilidad.OCULTO` documenta «hasta que se cumpla `revelar_requisito`» pero **ningún** esquema tiene el campo `revelar_requisito`; en R2 `OCULTO` es permanente | coherencia de schema | añadir el campo o declarar `OCULTO = nunca en R2 (R6)` |
| LOW-2 | No se declara el **denominador** de «anti-spoiler 100 %» | review #30 | declarar «100 % de las superficies AS-1…AS-10 enumeradas» |
| LOW-3 | No hay test/guarda explícita de que el constructor de contexto **rechace** `GuionAventura` crudo | review #11 | test de tipo/inyección que pase el modelo completo y falle |
| LOW-4 | No hay guarda/test de que `guion.md` no entra nunca al prompt | review #12 | test de no-uso del artefacto MD como fuente |
| LOW-5 | La matriz AS no cubre la superficie **log/narrativa** (`escena.transicionar` registra la escena en `N`) | review #13 | incluir AS de log/narrativa (solo escena actual permitida) |
| LOW-6 | W7 paso 2 «Cerrar huecos» abre la puerta a **product fixes** tardíos | review #41 | mover cualquier cierre a la wave dueña; W7 solo conformance |
| LOW-7 | Guard de `ESCENAS` es «grep/AST» sin sensibilidad de comportamiento | review #23 | AST/callgraph + test conductual de no-fallback |
| LOW-8 | La guarda del writer de W0 no declara que es **permiso** (no prohibición) para el writer R5 | review #37 | declarar boundary de ownership, no imposibilidad permanente |
| LOW-9 | W3→W5 mantiene `ESCENAS` y la fixture en paralelo (dual truth temporal) | review #40 | aceptable si la equivalencia los ata; acotar a la mínima ventana o fusionar W3/W5 |
| LOW-10 | `ContextoDM` no especifica si incluye el contenido de `NpcGuion`/`Encuentro`/`Tesoro` referenciados por la escena actual | contrato R2→R4 | definir inclusión/alcance de entidades referenciadas |
| LOW-11 | `cargar_guion`/`escribir_guion_por_texto` no exigen una `Aventura` registrada | review #4/§36 | declarar binding a `Aventura` o justificar |
| LOW-12 | `Requisito(CONDICION)` no se valida contra un vocabulario declarado | R2.5 | declarar condiciones o validar contra `Ficha`/vocabulario |
| LOW-13 | `src/dm_agent/render/` es paquete nuevo; el PLAN no menciona `__init__.py` | higiene | incluirlo en W2 |

---

## 4 — Checklist (1–42)

| # | check | resultado |
|---|---|---|
| 1 | Preflight | PASS |
| 2 | H1 frozen (estructurado canónico, MD proyección, sin parser inverso) | PASS |
| 3 | Canonical path por campaña/aventura, no singleton | PASS (`aventuras/<aid>/guion_estructurado.json`) |
| 4 | Aventura binding | PASS con LOW-11 |
| 5 | Schema scope: sin modelado especulativo rechazable | PASS (todos requeridos por R2.1/R2.2); LOW-1 |
| 6 | Encounter/NPC/Treasure sin stats/economía | PASS (`enemigos: list[str]`, sin valor) |
| 7 | Requirements DSL no open-ended | PASS (4 tipos); LOW-12 |
| 8 | Tabla script/runtime con owner y fase | PASS |
| 9 | Deferral R6 no impide DoD | PASS (R2.2 no exige mutabilidad) |
| 10 | Choke point único de disclosure | PASS (`proyectar` + `ContextoGuion`) |
| 11 | Guard contra `GuionAventura` crudo al contexto | GAP menor (LOW-3) |
| 12 | `guion.md` nunca fuente de prompt | GAP menor (LOW-4) |
| 13 | Log leakage | GAP menor (LOW-5) |
| 14 | `Visibilidad` no es R5 premature | PASS (solo disclosure); LOW-1 |
| 15 | Validators deterministas (refs/scope/wrong adventure/unknown/key/timeline/conn) | PASS |
| 16 | Timeline sin motor temporal | PASS |
| 17 | W0 usable sin consumers | PASS |
| 18 | W1 sin Markdown parse | PASS |
| 19 | W2 renderer determinista | PASS |
| 20 | W3 equivalencia empírica | GAP (M2) |
| 21 | W4 anti-spoiler antes/junto a implementación | PASS |
| 22 | W5 sin dual source permanente | PASS (mismo commit) |
| 23 | W5 guard AST/callgraph + conductual | GAP menor (LOW-7) |
| 24 | W6 contingente a R2-A1 | PASS (A) pero W6 rework (M1) |
| 25 | Legacy L3/L4/L5 no silenciosamente current | GAP (M1) |
| 26 | Crash safety W6 en la misma wave | PASS (test recovery en W6) |
| 27 | G1–G20 con wave/test/negativo/integración | PASS (`TEST-MAP-R2 §1`) |
| 28 | G5/G6/G7/G18 load-bearing, sensibles a mutación | PASS |
| 29 | AS «ausencia byte a byte» + canarios | PASS (señuelos únicos) |
| 30 | Denominador de 100 % | GAP menor (LOW-2) |
| 31 | 106 tests sin pérdida neta | GAP (M3) |
| 32 | Vecinos `exploracion`/`consecuencia`/`combate` clasificados | PASS |
| 33 | R2/R3 sin import de schemas R3 | PASS |
| 34 | R2→R4 sin mecánica | PASS |
| 35 | R2→R4.5 2–3 escenas sin R5/R6 | PASS |
| 36 | Sin authoring writer OK si fixture cubre DoD | PASS + LOW-11 |
| 37 | Writer guards no imposibilidad permanente | GAP menor (LOW-8) |
| 38 | 12 riesgos con mitigación | PASS |
| 39 | Bisectabilidad por wave | PASS |
| 40 | Orden sin dual truth excesiva | PASS con LOW-9 |
| 41 | W7 solo conformance | GAP menor (LOW-6) |
| 42 | Baseline 3632 + gates | PASS |

---

## 5 — Closure table

| campo | valor |
|---|---|
| H1 | FROZEN |
| R2-A1 | **A (AUTHORIZED)** |
| M v3 | **AUTHORIZED / REWORK W6** (M1) |
| R2-A2 | **A** |
| EscenaActual | `Escena` (script) + `M.escena_actual` (puntero) + `ContextoDM` (proyección); sin tipo que fusione |
| R2-A3 | `ContextoDM` → prompt (capítulo/escena actuales; sin futuro, sin `OCULTO`); `ContextoJugador` → narración/datos; denominador no declarado (LOW-2) |
| R2-A4 | **NO WRITER OK** (fixture cubre DoD); binding a `Aventura` bajo-especificado (LOW-11) |
| R2-A5 | **GAP** (MODERATE M2) — debe elegir A (equivalencia estricta) |
| 8-scene fixture | **GAP / PRESERVE requerido** |
| R2-A6 | **GAP** (MODERATE M3) — falta mapa test-por-test |
| STRUCTURED CANONICAL | YES |
| MARKDOWN DERIVED | YES |
| SCRIPT/RUNTIME | SEPARATED (con caveat M1 en capítulo) |
| PROGRESSIVE DISCLOSURE | SOUND (LOW-3/LOW-10) |
| ANTI-SPOILER | LARGELY COMPLETE (LOW-2/LOW-4/LOW-5) |
| G1–G20 | COVERED |
| R2/R3 | INDEPENDENT |
| R1 | FROZEN — W6 debe probar no-regresión (M1) |
| WAVES | 8 — APPROPRIATE con W6 rework |

---

## 6 — Resultado

**R2 PLAN SOL REVIEW: REJECT PLAN.**

- 0 Critical.
- 3 Moderate: **M1** (W6 capitulo_id sin consistencia/recovery/legacy), **M2** (R2-A5
  enriquecimiento sin autoridad), **M3** (R2-A6 sin mapa test-por-test).
- 13 LOW documentados.

No se modifica el PLAN. La corrección mínima de M1–M3 (y el cierre de los LOW) habilita una
segunda review. Hasta entonces, congelar R2 reproduciría los tres defectos señalados.

**Y PARA.**
