# PLAN-CORRECTION-R2 — cierre de M1/M2/M3 y de los 13 LOW

> **PLAN artifact.** No modifica producto ni tests. Base `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`.
> Entrada: `.scratch/r2-plan/VERIFICACION-SOL-PLAN-R2.md` (0C/3M/13L).
> Salida: plan corregido `doc/plans/2026-10-06-r2-script-escena-verdad.md` + artefactos.
> Adjudicaciones Sol FROZEN: H1 FROZEN; R2-A1=A; R2-A2=A; R2-A4=NO WRITER OK; R2-A5=A; R2-A6=mapa.
>
> **Corrección posterior:** `.scratch/r2-plan/PLAN-CORRECTION2-R2.md` cierra `M2/M3-01`
> (revisión de cierre `VERIFICACION-SOL-PLAN-R2-CLOSURE.md`) y los LOW-A/LOW-B/LOW-C.
> Este documento se conserva como histórico; el recuento de refs directas es **20** (no 18).

---

## M1 — CLOSED BY PLAN (W6 rework, contrato M1)

R2-A1 = **A (PERSISTIR)** AUTHORIZED por R1-05 spec §5.2 `R1-05-3`, §23.3 y kernel `R1-05-K0.3:54`.
W6 se conserva y se rehace como contrato completo §4.6:

| cláusula | contenido | plan |
|---|---|---|
| M1.1 | Invariante `I-M1`: `M.capitulo_id == capitulo_de(guion_autoritativo, M.escena_actual)`; C1/C2 divergente no admitido | §4.6 M1.1 |
| M1.2 | `escena_target` y `capitulo_target` del **mismo** `EfectoPersistido` APPLIED; sin resolución independiente/texto LLM/mtime | §4.6 M1.2 |
| M1.3 | `capitulo_id` solo por el COMMIT único, misma publicación atómica; planner/effect/APPLIED/M publication/recovery | §4.6 M1.3 |
| M1.4 | Matriz crash A/B/C/D; escena/capítulo old coherentes o new coherentes, nunca mix; física R1-05 | §4.6 M1.4 |
| M1.5 | Divergencia ⇒ FAIL-CLOSED, sin auto-heal; `ErrorCapituloIncoherente`; repair ownership ninguno en R2 | §4.6 M1.5 |
| M1.6 | `capitulo_id == ""` = UNKNOWN, nunca escape; `escena_actual==""` legal; `!= ""` con `""` no current | §4.6 M1.6 |
| M1.7 | `002` entrada v2; deriva capítulo solo si inequívoco; si no `""` sin fabricar; idempotente; backup | §4.6 M1.7 |
| M1.8 | Cadena 001→002 unívoca, orden estricto, recovery | §4.6 M1.8 |
| M1.9 | L3: no crea `M` v3, no infiere capítulo, disposición R1-06 preservada | §4.6 M1.9 |
| M1.10 | L4: `002` no eleva a current; preserva `RECOVERY_REQUIRED` | §4.6 M1.10 |
| M1.11 | L5: no eleva a current solo por derivar capítulo | §4.6 M1.11 |
| M1.12 | Solo `M` current recibe capítulo sin perder garantías | §4.6 M1.12 |
| M1.13 | Tests W6: coherencia/mismatch/same-effect/crash/idempotencia/cadena/L3/L4/L5/current/unknown/wrong-adventure | §4.6 M1.13, W6 |
| M1.14 | W6 HIGH-RISK con review Sol dedicada | §4.6 M1.14, §11 |

**W6 no se elimina.** No se subdivide por estética (M1.14 mantiene W6 unitaria con review
propia); los tests M1.13 se listan en W6.

---

## M2 — CLOSED BY PLAN (R2-A5 = A, equivalencia estricta)

- §6 reescrita: **A** frozen. Las 8 escenas **no reciben hechos nuevos**.
- §6.1 documenta exactamente qué es **formalización** (`old → new → behavioral eq.`),
  incluida `obj:llave` como formalización de la condición existente (M2.2) y `atado`.
- §6.2 lista lo que **no** se inventa (ventanas, NPC, tesoro, salidas ocultas, timeline).
- §6.3/M2.4 separa fixtures: **A** legacy-equivalence (`guion_8_escenas.json`), **B**
  capability (`guion_capacidades/*`), **C** R4.5 (futuro). No se confunden.
- W3 reescrita: migración fiel + equivalencia property-by-property + `test_no_hechos_nuevos`.

---

## M3 — CLOSED BY PLAN (mapa test-por-test)

- Nuevo artefacto `.scratch/r2-plan/TEST-RETIREMENT-MAP-R2.md` con **112 defs** y acción
  individual (KEEP/MIGRATE/REPLACE/RETIRE), nodeid, propiedad, uso de `ESCENAS` y destino.
- Recuento: **KEEP 44 / MIGRATE 46 / REPLACE 22 / RETIRE 0**. **20** defs usan `ESCENAS`
  directamente (corrige «106 atados» y «18»).
- Contabilidad: `properties_before = properties_after = 112` defs; **0 pérdida inexplicada**.
  (La contabilidad de **propiedades** vive en `PROPERTY-EQUIVALENCE-MAP-R2.md`; ver
  `PLAN-CORRECTION2-R2.md` M2/M3-01.)
- Reglas M3.2–M3.5: RETIRE solo por autoridad (0); MIGRATE conserva propiedad; REPLACE añade
  test nuevo antes de retirar el viejo; `retirar_prueba.py` por def, nunca bulk-delete.
- W5 referencia el mapa en el paso 3; gate `check_linea_base` sin re-anclar.

---

## 13 LOW — disposición

| id | disposición | dónde |
|---|---|---|
| LOW-1 | `OCULTO` = no proyectable en R2; **no** se añade `revelar_requisito` (especulativo); revelación R6 | §4.2; W0 negative |
| LOW-2 | Denominador declarado: 4 superficies (contexto LLM, tool output, narración jugador, render runtime) ≠ cobertura de código | §4.5 |
| LOW-3 | Guarda típica/AST: `GuionAventura` no llega a `ConstructorContextoGuion`/`construir_mensajes_llm`; solo `ContextoGuion` | §4.5; W4 |
| LOW-4 | Guarda: `guion.md` no es fuente del prompt | §4.5; W4 |
| LOW-5 | Superficie narrativa/datos usa `ContextoJugador`; R2 no audita logging global | §4.5 |
| LOW-6 | W7 **conformance only**; si aparece C/M → STOP; sin late fixes | W7 |
| LOW-7 | Guarda sensible AST/callgraph **y** conductual: reintroducir fallback `ESCENAS` ⇒ RED | W5 |
| LOW-8 | Guarda de writer = permiso de owner; R2 sin writer productivo, **no** «nunca escribible»; R5 añade legítimo | §4.3; W0 |
| LOW-9 | Dual-path W3→W5: fixture existe pero **no-autoritativa**; autoridad única; cambio en un commit | W5 |
| LOW-10 | `ContextoDM` proyecta entidades referenciadas por entidad, con filtros de audiencia | §4.5 |
| LOW-11 | Binding a `Aventura` registrada en escritor y lector; sin verdad huérfana | §4.3; §4.4; W1 |
| LOW-12 | `Requisito(CONDICION)` semántica determinista contra `ContextoRuntime.condiciones`; validador `ref` no vacío; sin DSL | §4.2 |
| LOW-13 | W2 crea `src/dm_agent/render/__init__.py` con superficie explícita | W2 |

Todos absorbidos como clarificaciones del plan, sin scope expansion.

---

## R2-A2 / R2-A3 / R2-A4 (FROZEN)

- **R2-A2 = A:** `Escena` (script) + `M.escena_actual`/`capitulo_id` (punteros) + `ContextoDM`
  (proyección). Sin tipo híbrido. §4.1.
- **R2-A3:** `ContextoDM` → prompt (capítulo/escena permitidos; secretos DM de la escena actual;
  sin futuro/`OCULTO`); `ContextoJugador` → tool output y narración. §4.5/§10.
- **R2-A4:** sin writer productivo de guion en R2; fixture versionada satisface el DoD; R5
  autoría. §4.3.

---

## Self-check

| check | resultado |
|---|---|
| M1 closed | sí (contrato M1.1–M1.14 en W6) |
| scene/chapter invariant | `I-M1` |
| same effect | M1.2 |
| crash recovery | M1.4 + tests M1.13 |
| 002 idempotent | M1.7 |
| L3/L4/L5 preserved | M1.9–M1.11 |
| M2 closed | sí (A; fixtures separadas) |
| 8 scenes strict | sí |
| new capabilities separate | sí (fixtures B) |
| M3 closed | sí (112 defs mapeados) |
| every affected test mapped | sí |
| zero unexplained coverage loss | sí |
| 13 LOW dispositioned | sí |
| W7 conformance only | sí |
| R1 frozen | sí (W6 aditivo + review) |
| 0 product edits | sí |
| 0 test edits | sí |
| 0 staged | sí |
