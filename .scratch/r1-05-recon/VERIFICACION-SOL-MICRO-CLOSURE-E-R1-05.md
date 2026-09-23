# Verificación Sol — MICRO-CLOSURE FINAL — `ConfirmedEventAnchor` (R1-05, finding único N-1)

> Reviewer: GPT-5.6 Sol (thinking high, contexto fresco, sin fallback).
> Alcance CERRADO: **UN ÚNICO finding** — el ancla de commit de `E` (`ConfirmedEventAnchor`) y las
> cláusulas que la corrección tocó. **NO** review integral. **NO** P1..P20. **NO** otros dominios.
> **NO** arquitectura alternativa. **NO** edición de kernel. **NO** PLAN. **NO** implementación.
> **NO** commit.
>
> Autoridad usada: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (árbol real actual, **4838**
> líneas, `main` @ `89228a9`, archivo **untracked**) + árbol real (`src/dm_agent/**`).
> Artefactos de la corrección leídos: `ADJUDICACION-E-COMMIT-ANCHOR-R1-05.md`,
> `VERIFICACION-E-COMMIT-ANCHOR-R1-05.md`, `SIMULACION-E-COMMIT-ANCHOR-R1-05.md`.
> Review anterior: `VERIFICACION-SOL-CLOSURE-R1-05.md` (1 Critical N-1).
> SPEC v9 **NO** consultada (no normativa). Ninguna sonda escrita en el árbol (simulaciones en
> `/tmp/r1-05-e-anchor/`).

---

## 1. Raw verdict

**VERDE — APPROVE MICRO-CLOSURE.** La nueva semántica `ConfirmedEventAnchor(M, E)` **elimina la
autorreferencia** del commit event y permite verificar de forma crash-safe
`E = P || C || tail_posterior` con `O = M.eventos_byte_offset` (offset de **inicio** de `C`),
`H = M.eventos_prefix_sha256 = sha256(P)`, `P = E[0:O]`, `C` empezando **exactamente** en `O`,
`M.evento_confirmado_id == C.id` y `C.datos == M` campo a campo.

- **No autorreferencia** (CHECK 1): `H = sha256(P)` cubre sólo bytes anteriores a `C`; `C.datos`
  contiene `M`; `M` **no** contiene ninguna huella de `C`. Orden constructivo válido (medir → hashear
  → construir `M` → sellar `C` → escribir `M` → append `C`). Sin ciclo. ✔
- **Commit normal → `TARGET` válido** (CHECK 2): `len(E) == O + framing(C)` sin cola posterior. ✔
- **M-before-C recuperable** (CHECK 3): **una sola** clasificación `COMMIT_PENDIENTE`. ✔
- **After-C idempotente** (CHECK 4): `TARGET`, cero re-despacho, cero segundo append. ✔
- **Prefix corruption detectada** (CHECK 5): `sha256(P') != H` ⇒ FAIL CLOSED. ✔
- **Commit replacement detectado tras `unlink U`** (CHECK 6): piezas 3-7 de
  `verificar_commit_event_confirmado(M, E)`, sin depender de `U`. ✔
- **Tail posterior compatible** (CHECK 8): `T` se adjudica por `atribuir_tail`; no se exige EOF tras
  `C`. ✔
- **C-1, C-2, G-1, PVR-2, PVR-3 CLOSED**; **C-3..C-8 y M-1 sin regresión** (CLOSED).
- **0 Critical, 0 Moderate, 0 cambios de arquitectura.** 1 Minor documental (§9).

Resultado: **0 Critical / 0 Moderate / 1 Minor.** C2-LITE permanece **congelada**.

---

## 2. CHECK 1 — NO AUTORREFERENCIA

```
O := M.eventos_byte_offset     # OFFSET DE INICIO del evento de commit confirmado
H := M.eventos_prefix_sha256   # = sha256(bytes(E)[0:O]) = sha256(P)
P := bytes(E)[0:O]
C := el registro que EMPIEZA en O y termina en el separador JSONL
```

**Cláusulas (kernel, literales).**

- NK1.1 fila `eventos_byte_offset` (`:92`): *«offset de INICIO del evento de commit confirmado
  actual»*.
- NK1.1 fila `eventos_prefix_sha256` (`:93`): *«huella del prefijo confirmado PRE-COMMIT de `E`:
  `sha256(bytes[0:eventos_byte_offset])`. **NO** incluye el evento de commit (no autorreferencia)»*.
- NK1.1 regla 4-bis (`:119-125`): *«`eventos_byte_offset` es el OFFSET DE INICIO del evento de
  commit, NO el EOF posterior a él … **Prohibido** interpretar `eventos_byte_offset` como `len(E)`
  tras el append … un hash que cubriese `C` se incluiría a sí mismo (huella autorreferencial
  imposible)»*.
- NK1.3 regla 1-bis (`:223-242`): `ConfirmedEventAnchor(M,E) := (O,H,CID,C)`; *«`eventos_prefix_sha256`
  NO incluye el commit event»*.
- NK1.3 r.1-bis (`:262-268`): *«Por qué `M` basta y por qué NO se añade una huella de `C` a `M` …
  **Prohibido** añadir a `M` cualquier `commit_event_sha256`»*.
- NK9.2 pasos 3-5 (`:2790-2808`): `e_precommit_offset := longitud_fisica(E)` medido **antes** del
  commit event; `e_precommit_sha256 := sha256(bytes(E)[0:e_precommit_offset])`; `TARGET.eventos_byte_offset
  := e_precommit_offset`, `TARGET.eventos_prefix_sha256 := e_precommit_sha256`.
- NK9.3 paso 1 (`:2873-2875`): idéntico, *«NO se recalcula después del append»*.

**Comprobación mecánica (simulación en `/tmp`).**

```
O = 74 = len(P)     H == sha256(P): True
P contains no bytes of C: True
C contains M (via datos): True
M contains any hash of C: False        M keys with 'commit'/'C_sha': []
```

**Orden constructivo.** (1) medir `O`; (2) `H := sha256(P)`; (3) construir `M` con `O`/`H`; (4)
construir/sellar `C` usando `M` (`datos` contiene el `TARGET`); (5) escribir `M`; (6) append `C`.
Cada paso usa **sólo** magnitudes ya fijadas. El par `(O,H)` es computable **antes** de que `C`
exista; `C` se liga a `M` **por igualdad de contenido**, no por huella de sí mismo.

**Veredicto.** Sin autorreferencia. Sin ciclo. **No BLOCKER.** ✔

---

## 3. CHECK 2 — COMMIT NORMAL

**Antes:** `E = P`; `O = len(P)`; `H = sha256(P)`. `TARGET/M` lleva `O`/`H` (NK9.2 paso 5).
`C.id = M.evento_confirmado_id`; `C.datos = M` (NK9.3 paso 2). `turno.confirmar`: escribir `M` →
append `C`. **Después:** `E = P || C`.

**Preflight NK9.4 bucket `TARGET`** (`:2921-2957`): exige `M == TARGET` (campos) ∧
`sha256(TARGET) == U.commit_target_sha256` ∧ `verificar_commit_event_confirmado(M,E)` ∧
`E[commit_event.id] === U.commit_event` ∧ `M.evento_confirmado_id == commit_event.id` ∧
`sha256(bytes(E)[0:O]) == H` ∧ … **No exige `len(E) == O`.**

`len(E) == O + framing(C)` cuando no hay cola posterior: **aceptado** (la igualdad exacta
`len(E) == O + len(C)` «sólo se exige cuando **no** existe una `U` posterior con efectos sobre `E`»,
`:2962-2963`; y `verificar_commit_event_confirmado` pieza 2 exige framing exacto del registro en `O`).

**Simulación:** E1 → `TARGET` (con `U`). `O=74`, `len(E)=750`, `len(C)=676`, `O+len(C)=750`. ✔

**Veredicto.** `TARGET` exacto. **No** se exige `len(E) == O`. ✔

---

## 4. CHECK 3 — CRASH M BEFORE EVENT

**Observable:** `M` ya contiene `TARGET`; `E == P`; `C` no appendado; `U` presente (`CLASE-B`).

**NK9.4 `COMMIT_PENDIENTE`** (`:2928-2941`): `M == TARGET` ∧ `commit_event.id ∉ E` ∧ `E` termina
EXACTAMENTE en `O` ∧ `sha256(bytes(E)[0:O]) == H`. **Acción** (NK9.4 tabla `:3011`): *«completar el
append del **mismo** `commit_event` persistido (R0-03), sin reconstruirlo; reclasificar tras él (debe
dar `TARGET`)»*. **Prohibido**: construir un evento nuevo; cambiar `id`/`timestamp`.

**Simulación:** E2 → `COMMIT_PENDIENTE`. Disjunción verificada: `PREDECESSOR=False`,
`COMMIT_PENDIENTE=True`, `TARGET=False`, `INVALID=False` — **exactamente una** clasificación (los
tres buckets son mutuamente excluyentes porque `M == TARGET` excluye `M == predecesor`: el
`evento_confirmado_id` del predecesor es distinto del `commit_event.id`, que es función pura de
`turno_tx_id` fresco).

**Recovery:** R0-03 lee `C` de `U.commit_event` (inmutable desde PREPARE), **cero** reconstrucción,
**cero** nuevo `id`/`timestamp`, append, verifica, `TARGET`. **No** `INVALID`. **No** nuevo commit.

**Veredicto.** UNA clasificación `COMMIT_PENDIENTE`, recuperable. ✔

---

## 5. CHECK 4 — CRASH AFTER EVENT

**Observable:** `M` target; `E = P || C`; `U` presente.

**NK9.4 bucket `TARGET`** + **NK9.7** (`:3130`): `commit_event.id ∈ E` y `U` presente con
`M == TARGET` ⇒ *«COMMIT hecho, cierre incompleto … verificar `verificar_commit_event_confirmado(M,E)`
→ `unlink U` → `fsync dir`»*. **Cero** re-despacho.

**Simulación:** E3 → `TARGET`. Idempotente.

**Veredicto.** Idempotente, sin segundo append. ✔

---

## 6. CHECK 5 — PREFIX CORRUPTION

**Observable:** `P → P'`, `len(P') == len(P)`, `P' != P`.

**Detectores:** NK8.3 0.b-0 (`:2405-2416`), NK11.2-bis escalón 3 (`:3410-3414`),
`verificar_commit_event_confirmado` pieza 1 (NK1.3 r.1-bis), NK1.3 regla 1 (`:203`), NK14 fila
«estado confirmado de `E`» (`:4524`).

`sha256(P') != H` ⇒ **FAIL CLOSED** (`RECOVERY_REQUIRED`, cero escrituras). El juez es la huella, no
la longitud ni el event id.

**Simulación:** E4 → `INVALID` / `ROTO:q1_prefix` (y `ROTO:q1_prefix` también **sin `U`**).

**Veredicto.** Detectado. ✔

---

## 7. CHECK 6 — COMMIT EVENT REPLACEMENT (tras `unlink U`)

**Observable:** `P` intacto; `C → C'`, misma longitud. **Caso A** `C'.id` distinto. **Caso B**
`C'.id == C.id` pero `C'.datos != M`.

**Detector sin `U`:** `verificar_commit_event_confirmado(M, E)` (NK1.3 r.1-bis), piezas:
1. `sha256(E[0:O]) == H`; 2. boundary exacto en `O`; 3. `C.id == CID == M.evento_confirmado_id`;
4. `C.tool == "turno.confirmar"`; 5. `C.tipo ∈ {turno_confirmado, sesion_activada,
estado_inicializado}`; 6. `C.id == uuid5(NS, f"{C.datos.campaña_id}:{C.datos.turno_tx_id}:commit")`
∧ `C.datos.campaña_id == M.campaña_id`; 7. `C.datos` contiene un `EstadoPartida` v2 **igual campo a
campo** a `M`.

**Simulación (sin `U`):**
- Caso A (`C'.id` distinto) → `ROTO:q3_id` (FAIL).
- Caso B (`id` igual, `datos.turno` alterado) → `ROTO:q7_datos[turno]` (FAIL).

**Independencia de `U`.** El ancla es `M`, no `U`; H14 (`:4822`) lo declara explícitamente. Los
detectores se ejecutan en el escalón 0.b-0 de NK8.3 / NK11.2-bis escalón 3, **antes** de adjudicar y
sin `U`.

**Veredicto.** Detectado **después** de que `TurnoPendiente` haya sido eliminado. ✔

---

## 8. CHECK 7 — LOAD-BEARING FIELDS

**Comparación `C.datos == M`.** NK1.3 r.1-bis (`:269-272`) declara load-bearing:
`id`, `tool`, `tipo`, `datos` (y dentro de él `campaña_id`, `turno_tx_id` y el `EstadoPartida` v2 ==
`M`). Declara **informativos (NO load-bearing)**: `timestamp`, `actor`, `objetivo`, `motivo`.

**Cobertura del `EstadoPartida` v2.** El `EstadoPartida` v2 canónico (NK9.5 `:3073-3078`; esquema real
`src/dm_agent/esquemas/estado.py:29-36` + los campos de frontera/huella de NK1.1) tiene **todos** sus
campos cubiertos por la igualdad campo a campo de la pieza 7: `id`, `campaña_id`,
`personaje_activo_id`, `fase_actual`, `escena_actual`, `turno`, `sesion_id`,
`sesion_bytes_confirmados`, `sesion_prefix_sha256`, `evento_confirmado_id`, `eventos_byte_offset`,
`eventos_prefix_sha256`, `narrativa_bytes_confirmados`, `narrativa_prefix_sha256`, `version_schema`.
**No** hay campo del `EstadoPartida` v2 fuera de la comparación.

**Aceptabilidad de los informativos.** Conforme a la forma condicional del enunciado
(«**SI** timestamp/actor/objetivo/motivo son declarados no load-bearing»): (i) **no** participan en
recovery authority (ninguna cláusula de recuperación los compara); (ii) modificarlos **no** permite
confirmar otro estado (el estado confirmado es `M` == `EstadoPartida`, no el evento); (iii) la
identidad/event binding sigue siendo inequívoca (`id` + `tool` + `tipo` + `datos`). Mientras `U`
existe el binding es **más fuerte**: `E[commit_event.id] === U.commit_event` (byte a byte, NK9.4).

**Límite declarado (no es finding).** Una sustitución de igual longitud que altere **solo** un campo
informativo **no** se detecta; es conforme porque esos campos no portan la confirmación. Esto **no**
es un defecto del schema `Evento`: es una decisión de alcance explícita y acotada.

**Veredicto.** La comparación cubre todos los campos load-bearing. ✔ (Sin review general del schema
`Evento`, según instrucción.)

---

## 9. CHECK 8 — TAIL POSTERIOR

**Observable:** `E = P || C || T`, `T` de una `U` posterior.

**Cláusulas.** NK1.3 r.1-bis «Adjudicación de la cola posterior» (`:277-282`): los bytes `> O +
len(C)` *«pertenecen a una `U` posterior y se adjudican por el mecanismo normal (`atribuir_tail`,
NK11.4-bis B) … **Prohibido** declarar corrupción … y **prohibido** exigir `len(E) == O + len(C)` de
forma universal»*. NK8.3 0.b-bis (`:2417-2431`); NK9.4 `:2958-2963`; NK14 fila `:4524`.

**Validación del `EstadoPartida` anterior:** (1) verifica `P` por huella; (2) verifica `C` exactamente
en `O`; (3) `T` se trata **separadamente** por `atribuir_tail` (NK11.4-bis B), en orden `effect_seq`.
No se exige EOF justo tras `C`. Tampoco se acepta `T` arbitrario: si no queda explicado por los
effects de la `U` posterior en `effect_seq` ⇒ `UNDECIDABLE` ⇒ `RECOVERY_REQUIRED` (reglas duras 2/4 de
NK11.4-bis B).

**Simulación:** E7 → `TARGET` / `anchor=OK` (el tail no rompe el ancla; se adjudica aparte).

**Veredicto.** Compatible y determinista. ✔

---

## 10. CHECK 9 — TARGET / PREDECESSOR PARITY (cláusulas modificadas)

Pregunta: ¿todas las cláusulas usan la MISMA semántica `O` = inicio de `C`, `H` = hash del prefijo
pre-commit? ¿Sobrevive alguna regla activa que lea `eventos_byte_offset` como EOF posterior a `C` o
`eventos_prefix_sha256` como hash que incluye `C`?

| cláusula | `O` | `H` | veredicto |
|---|---|---|---|
| **NK9.2** (`:2790-2833`) | `e_precommit_offset = len(E)` medido antes de `C` | `sha256(E[0:e_precommit_offset])` | inicio; pre-commit ✔ |
| **NK9.4** (`:2916-2963`) | «offset de **inicio** del evento de commit confirmado» | `sha256(E[0:O])` | inicio; pre-commit ✔ |
| **NK9.5** (`:3031-3064`) | `:= e_precommit_offset` | `:= e_precommit_sha256` | inicio; pre-commit ✔ |
| **NK9.7** (`:3126-3136`) | `commit_event.id ∈ E` / `E` termina en `O` | — | inicio; sin EOF ✔ |
| **NK8.3 0.b-0** (`:2405-2416`) | `M.eventos_byte_offset` | `sha256(bytes[0:eventos_byte_offset])` | inicio; pre-commit ✔ |
| **NK11.2-bis escalón 3** (`:3410-3414`) | `M.eventos_byte_offset` | `M.eventos_prefix_sha256` (pre-commit) | inicio; pre-commit ✔ |
| **NK11.4** (`:3779-3835`) | `BYTES_EXTRA(offset=frontera)` es **medida**, no corrupción | — | compatible ✔ |
| **NK12.2 e-bis.1** (`:4045-4052`) | «offset de INICIO del evento de commit» | `sha256(bytes(E)[0:eventos_byte_offset])` | inicio; pre-commit ✔ |
| **NK14** (`:4524`) | `len(E) == O` ⇒ `COMMIT_PENDIENTE`; `len(E) > O+len(C)` ⇒ tail | — | inicio ✔ |
| **NK1.1 r.4/4-bis** (`:108-125`) | inicio | pre-commit, autorreferencia prohibida | ✔ |
| **NK1.3 r.1-bis** (`:223-282`) | `O` inicio | `H = sha256(E[0:O])` | ✔ |
| **N37** (`:1228`) | inicio | pre-commit | ✔ |
| **NK15 A55/A56** (`:4653-4654`) | inicio | pre-commit | ✔ |
| **K-A fila 23 / J6 / H1 / H14 / H15** (`:4723`, `:3221`, `:4821-4823`) | inicio | pre-commit | ✔ |

**Scan global.** `grep` de `eventos_prefix_sha256`: 30 apariciones; **ninguna** define la huella como
inclusiva de `C`. `grep` de `len(E)`/`tail(E)`: todas las apariciones relevantes **prohíben**
`len(E) == O` o lo tratan como cola posterior legítima. **No sobrevive** ninguna regla activa que
interprete `eventos_byte_offset` como EOF posterior a `C` ni `eventos_prefix_sha256` como hash que
incluye `C`.

**Veredicto.** Paridad semántica uniforme. ✔

---

## 11. CHECK 10 — SIMULACIONES E1..E7 (reconstrucción independiente)

Modelo propio en `/tmp/r1-05-e-anchor/sim.py` (fuera del árbol, §13.2 de las specs). Determinista.

| escenario | disco | clasificación | acción única |
|---|---|---|---|
| **E1** commit normal | `E=P‖C`, `M==TARGET`, `U` | `TARGET` | verificar + `unlink U` + `fsync dir` |
| **E2** crash M-antes-de-C | `E=P`, `M==TARGET`, `U`, `id∉E` | `COMMIT_PENDIENTE` | R0-03 apenda el **mismo** `C` de `U`; reclasificar ⇒ `TARGET` |
| **E3** crash after-C | `E=P‖C`, `M==TARGET`, `U` | `TARGET` | idempotente, cero re-despacho |
| **E4** prefix same-length corruption | `E=P'‖C`, `len(P')=len(P)` | `FAIL CLOSED` (`q1_prefix`) | `RECOVERY_REQUIRED`, cero escrituras |
| **E5** C same-length replacement (id distinto) | `E=P‖C'` | `FAIL CLOSED` (`q3_id`) | `RECOVERY_REQUIRED`, cero escrituras |
| **E6** mismo id, datos alterados | `E=P‖C'`, `id` igual | `FAIL CLOSED` (`q7_datos[turno]`) | `RECOVERY_REQUIRED`, cero escrituras |
| **E7** tail de `U` posterior | `E=P‖C‖T` | `TARGET` (ancla OK); `T` ⇒ `atribuir_tail` | verificar + `unlink`; tail adjudicado aparte |

Salida literal:
```
E1 normal (M==TARGET, E=P||C, U)       -> TARGET
E2 crash M-before-C (E=P)              -> COMMIT_PENDIENTE
E3 crash after C (E=P||C)              -> TARGET
E4 prefix corruption same-len          -> INVALID / anchor=ROTO:q1_prefix
E5 commit replacement diff id          -> INVALID / anchor=ROTO:q3_id
E6 same id datos altered               -> INVALID / anchor=ROTO:q7_datos[turno]
E7 posterior tail                      -> TARGET / anchor=OK
--- after unlink U (no-U anchor verification) ---
E4' -> ROTO:q1_prefix ; E5' -> ROTO:q3_id ; E6' -> ROTO:q7_datos[turno] ; E7' -> OK
```

Cada escenario: **una** acción por disco. Sin pérdida, duplicación, corrupción silenciosa, commit
parcial, falso limpio ni cross-campaign. ✔

---

## 12. Regresión limitada

### 12.1 Confirmación de los cinco

| finding | estado | evidencia |
|---|---|---|
| **C-1** (`E` con ancla durable verificable) | **CLOSED** | NK1.1 r.4/4-bis (`:108-125`), NK1.3 r.1-bis (`:223-282`), NK9.2 pasos 3-5 (`:2790-2808`), NK9.4 (`:2916-2963`), NK9.5 (`:3031-3064`), NK12.2 e-bis.1 (`:4045-4052`), N37 (`:1228`), A55 (`:4653`); E4 → FAIL CLOSED |
| **C-2** (TARGET con hashes finales) | **CLOSED** | NK9.3 paso 1 (`:2873-2875`), NK9.5 coherencia (`:3050-3064`), NK9.2 paso 5 (`:2807-2808`); `eventos_byte_offset := e_precommit_offset`, `eventos_prefix_sha256 := e_precommit_sha256`, **sin** recálculo tras el append; `S`/`N` intactos |
| **G-1** (prefijo confirmado `S`/`N`/`E`) | **CLOSED** | `S`/`N` con offset+hash (NK1.1 `:90-95`); `E` con `ConfirmedEventAnchor` (prefijo pre-commit + commit event canónico), coherente, calculable por el productor y verificable tras `unlink U` |
| **PVR-2** (event append + final `E` prefix) | **CLOSED** | E1/E2/E3: commit normal ⇒ `TARGET`; M-antes-de-evento ⇒ `COMMIT_PENDIENTE` recuperable; after-event ⇒ idempotente |
| **PVR-3** (PREPARE → target con hashes finales) | **CLOSED** | E1: `TARGET` con offsets+hashes coherentes incluido `E`, sin autorreferencia; `S`/`N` finales (C-2) |

### 12.2 No-regresión por inspección de C-3..C-8 y M-1

| finding | cláusula | ¿tocada por la corrección de `E`? | estado |
|---|---|---|---|
| **C-3** `atribuir_tail` única autoridad | NK11.4-bis B (`:3475-3537`), N31 (`:1222`), NK5.1 (`:1765-1789`), NK14 APPEND (`:4522`), H4/K6 | **no** (la cola posterior de `E` se **remite** a `atribuir_tail`, ahora explícitamente separada) | CLOSED |
| **C-4** tool plan en `NORMAL` | NK4.7-bis r.6 (`:1629`), NK12.2 f-quater (`:4127-4140`), K-A H5 | **no** | CLOSED |
| **C-5** múltiples tool calls | `LLMToolBatch` (`:1590`), `ToolInvocationPlan` (`:1603`), NK4.7-bis (`:1623`), K-A H6/H7 | **no** | CLOSED |
| **C-6** tool identity + real mutability | NK4.7-ter, NK4.7-quater, `src/dm_agent/herramientas/consecuencia.py:265,398` | **no** | CLOSED |
| **C-7** CREATE header real | NK11.4-ter (`:3601`), `src/dm_agent/persistencia/sesion.py:234-237` | **no** | CLOSED |
| **C-8** applied + frontier atómicos | NK7.3 (`:2120-2160`), N38 (`:1229`), K-A M17/H3 | **no** | CLOSED |
| **M-1** `TestigoStorage` | NK1.3-ter (`:413`), NK1.4 (`:321`), NK8.5 (`:2630`), K-A H11/H12/H13 | **no** | CLOSED |

Ninguna de las correcciones de `E` toca `atribuir_tail`, el lote/plan de tools, CREATE,
`PUBLICAR_EFECTO_APLICADO` ni `TestigoStorage`. **Sin regresión.** ✔

---

## 13. Findings

**Ningún Critical. Ningún Moderate.** La corrección cierra N-1 y no introduce un defecto nuevo que
rompa `ConfirmedEventAnchor` ni una regresión directa anterior.

**1 Minor documental (no bloquea, fuera del conjunto de cláusulas de la corrección):** ver §16.

---

## 14. False positives / reclassifications

1. **El desfase de longitud del kernel** (enunciados previos citaban otras cifras; real **4838**
   líneas) es un desfase de reporte del prompt, **no** un defecto. No se cuenta.
2. **El límite declarado de campos informativos** (timestamp/actor/objetivo/motivo no detectables) **no**
   es un finding: es una decisión explícita de alcance, conforme a la forma condicional del enunciado
   (CHECK 7).
3. **`C.datos` es un dict plano** con el `EstadoPartida` + `turno_tx_id`/`campaña_id`. La pieza 7
   («contiene un `EstadoPartida` … igual campo a campo») y la pieza 6 (`C.datos.turno_tx_id`) son
   coherentes con esa forma. La presunta tensión «`datos == M` exacto vs `datos` con `turno_tx_id`» es
   un falso positivo: la cláusula dice **contiene**, no **es igual a**. No se cuenta.
4. **`contexto_de_unidad` decodifica `E_conf` (el prefijo) y describe además el commit event `C`**
   (NK7.2 `:2069-2076`). NK7.2 **no** está en el conjunto de cláusulas de esta corrección y el punto
   **no** afecta a la propiedad del ancla (integridad de `E`), sino a la composición de contexto. Fuera
   del micro-scope. No se cuenta.
5. **La separación de sets** `{TOOL, CONTROL_CIERRE}` (aborto, NK13) vs
   `{TOOL, CONTROL_CIERRE, CONTROL_BOOTSTRAP}` (testigo, NK1.3-ter/NK8.5) sigue **sin** ser
   contradicción (M-1 era sobre la presencia del testigo). No se cuenta.
6. **NK9.4 bucket `TARGET` no exige `len(E) == O + len(C)` universal**: es **intencional** (cola
   posterior legítima). Un lector que lo tomara por un hueco de integridad se equivoca: el gate de la
   cola es 0.b-bis (`atribuir_tail`). No se cuenta.

---

## 15. Critical

**0.**

---

## 16. Moderate

**0.**

---

## 17. Minor

**1 Minor documental — etiqueta `COMMIT_PENDIENTE` en la rama sin `U` de NK11.2 paso 5.**

- **Cláusula exacta.** NK11.2 paso 5 (`:3334-3339`): *«… si el registro en `O` no es el commit event
  esperado, o su huella/carga difiere -> FAIL CLOSED; si `len(E) < O + len(C)` -> `COMMIT_PENDIENTE`
  (completar el append) o truncación -> RECOVERY_REQUIRED»*.
- **Observable durable.** `M == TARGET`, `U` **ausente**, `E` truncado de modo que el registro en `O`
  no está completo (`len(E) < O + len(C)`), p. ej. `E = P` o `E = P || C[:k]`.
- **Secuencia.** COMMIT canónico hasta la escritura de `M`; append de `C` **no** durable; `unlink U`
  (estado no alcanzable por un productor canónico, pero observable en storage). Admisión: paso 2 no ve
  `U`; llega al paso 5.
- **Por qué es Minor y no Moderate.** (i) El estado **no** es emitido por ningún productor canónico
  (NK9.7 `:3136`: «`commit_event.id ∉ E` y `U` ausente ⇒ inconsistente ⇒ `RECOVERY_REQUIRED`»);
  (ii) la etiqueta «`COMMIT_PENDIENTE` (completar el append)» **no es ejecutable** sin `U` (reconstruir
  `C` está **prohibido**: NK9.4 `:3011` «sin reconstruirlo», NK9.3 `:2886-2892` «cero reconstrucción»),
  de modo que la única acción ejecutable coincide con la que el resto del kernel exige —
  `verificar_commit_event_confirmado` (pieza 2: sin registro en `O`) ⇒ FAIL CLOSED ⇒
  `RECOVERY_REQUIRED`; (iii) **no** rompe `ConfirmedEventAnchor` ni C-1/C-2/G-1/PVR-2/PVR-3 (el ancla
  falla **cerrado** correctamente en ese observable).
- **Corrección mínima (si se desea).** En NK11.2 paso 5, sustituir «`COMMIT_PENDIENTE` (completar el
  append) o truncación» por «truncación/registro incompleto en `O` ⇒ FAIL CLOSED ⇒
  `RECOVERY_REQUIRED` (el `COMMIT_PENDIENTE` sólo es recuperable con `U` presente, NK9.4)». Una línea.
- **No bloquea el micro-closure.** No es Critical ni Moderate.

---

## 18. Architecture impact

**NINGUNO.** C2-LITE permanece **congelada**:

- **no** `Event v2` ni `campaña_id` en `Evento`;
- **no** `checkpoint.json`, **no** segundo coordinador, **no** segundo diario;
- **no** campos **nuevos** en `M` (NK1.1 regla 6 `:127-130`): se **redefine la semántica** de
  `eventos_byte_offset`/`eventos_prefix_sha256`, ya existentes en v2;
- **no** capítulo R1 nuevo, **no** migración productiva R1-06 (la migración v1→v2 sigue declarada como
  forma de campos, NK14.1);
- el orden real de R0-03 (`estado` antes de `evento`) queda **intacto** (`src/dm_agent/estado/transicion.py`
  `_escribir_estado_ficha` → `_commit` → `_apendar_pendientes`);
- `COMMIT_PENDIENTE` es un caso de la máquina R0-03 **ya existente** (estado-antes-de-evento), no un
  camino nuevo.

**0 cambios arquitectónicos.**

---

## 19. Adjudicated verdict

**APPROVE MICRO-CLOSURE — GREEN.**

| condición del HARD STOP | estado |
|---|---|
| no autorreferencia | **sí** (CHECK 1; simulación) |
| commit normal → `TARGET` válido | **sí** (E1) |
| M-before-C recuperable | **sí** (E2; una sola clasificación `COMMIT_PENDIENTE`) |
| after-C idempotente | **sí** (E3) |
| prefix corruption detectada | **sí** (E4) |
| commit replacement detectado tras `unlink U` | **sí** (E5/E6, sin `U`) |
| tail posterior compatible | **sí** (E7) |
| C-1 CLOSED | **sí** |
| C-2 CLOSED | **sí** |
| G-1 CLOSED | **sí** |
| PVR-2 CLOSED | **sí** |
| PVR-3 CLOSED | **sí** |
| 0 Critical | **sí** |
| 0 Moderate | **sí** |
| 0 cambios de arquitectura | **sí** |

- **C-3..C-8 y M-1**: CLOSED, sin regresión por inspección.
- **Findings nuevos**: 0 Critical, 0 Moderate, **1 Minor** documental (NK11.2 paso 5, no bloqueante).
- **Paridad de cláusulas (CHECK 9)**: uniforme; ninguna regla activa interpreta `eventos_byte_offset`
  como EOF ni `eventos_prefix_sha256` como inclusiva de `C`.
- **E1..E7**: deterministas, una acción por disco.

---

## 20. Declaración final

**R1-05 MICRO-CLOSURE E APROBADO**

**R1-05 KERNEL CLOSURE APROBADO**

**KERNEL NORMATIVO R1-05 APROBADO**

**ARQUITECTURA C2-LITE PERMANECE CONGELADA**

**R1-05 SPEC LISTA PARA CIERRE DOCUMENTAL Y COMMIT**

**PARO.** Sin PLAN, sin commit, sin edición de kernel.
