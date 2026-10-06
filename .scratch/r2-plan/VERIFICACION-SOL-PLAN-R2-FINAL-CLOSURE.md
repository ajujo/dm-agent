# VERIFICACION-SOL-PLAN-R2-FINAL-CLOSURE — R2 plan final closure review

> **REVIEW ONLY.** No modifica producto/tests/PLAN, no stagea, no commitea. Crea únicamente
> este documento.
> Rol: REVIEWER ADVERSARIAL FINAL (Sol, contexto fresco, sin fallback).
> **PRODUCT BASE:** `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`.
> **CURRENT HEAD:** `76cd2b5a9626f2226cbce8363a17067d5bace3ae` (R3 plan freeze, docs/scratch
> only; `git diff --stat 3ea02ec..76cd2b5` = 14 ficheros `doc/plans/`+`.scratch/r3-*`,
> 0 producto, 0 tests).
> Predecesores: `VERIFICACION-SOL-PLAN-R2.md` (0C/3M/13L),
> `VERIFICACION-SOL-PLAN-R2-CLOSURE.md` (0C/1M `M2/M3-01`/2L).

---

## 0 — Preflight

```
HEAD                -> 76cd2b5a9626f2226cbce8363a17067d5bace3ae   OK (R3 docs/scratch only)
PRODUCT BASE        -> 3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798   OK
git diff --cached   -> vacío (0 staged)                           OK
tracked modified    -> ninguno                                    OK
```

Artefactos leídos completos: plan R2, `PROPERTY-EQUIVALENCE-MAP-R2.md`,
`PLAN-CORRECTION2-R2.md`, `PLAN-CORRECTION-R2.md`, `PLAN-VERIFICATION-R2.md`, `TEST-MAP-R2.md`,
`TEST-RETIREMENT-MAP-R2.md`, `RISK-MAP-R2.md`, `H1-FROZEN.md`, ambas reviews históricas,
`RECON-R2.md`, `TEST-GAPS-R2.md`, `DEPENDENCY-MAP-R2.md`, `DECISION-H1.md`, y el oráculo real
(`src/dm_agent/herramientas/escena.py`, `tests/test_escena_transicionar_f5101.py`,
`tests/test_escena_transicionar_f5102.py`, `tests/test_scene_durable_ownership.py`).

---

## 1 — Veredicto

**R2 PLAN FINAL SOL CLOSURE: APPROVED. 0 Critical, 0 Moderate.**

`M2/M3-01` está **realmente cerrado**: no por `45 == 45`, sino porque cada área de
comportamiento asertada por el oráculo tiene representación estructurada (`riesgos`,
`opciones_sugeridas`, `EfectosEntrada` con universo exacto de 4 claves, `iluminacion=None`),
proyección determinista (`proyectar_escena_compatibilidad`, rotación md5 exacta,
`estado="activa"`) o resolución de compatibilidad (`aliases_destino` global context-free con
precedencia idéntica al legacy). El único cambio de semántica (`P-18`, destino desconocido) es
una redefinición **declarada por autoridad** (DoD R2), no una pérdida. M1 no regresó.

Se documentan 3 observaciones LOW (no bloquean; no alteran el veredicto).

---

## 2 — Verificación independiente de M2/M3-01

### 2.1 Representabilidad en el esquema (verificado contra código, no contra el mapa)

- **`riesgos`**: en el oráculo es `list[str]` por escena (1–2 c/u; 5 escenas con ≥1 en
  `f5101`, 3 en `f5102`). Nuevo: `Escena.riesgos: list[str]`. **Exacto** (orden/texto/
  cardinalidad). No se esconde en `descripcion`. ✓
- **`efectos_de_entrada`**: universo real de claves medido en `escena.py:53-205` y en las
  lecturas `efectos.get(...)`: **`cambia_hp`, `requiere_llave`, `pierde_tiempo`,
  `revela_peligro`** (4 exactas; `grep` no encuentra una quinta). Nuevo:
  `EfectosEntrada{cambia_hp,requiere_llave,pierde_tiempo,revela_peligro: bool | None}` con
  `a_dict()` filtrando `None`. Los 3 dicts exactos y los 5 `{}` se reconstruyen byte a byte
  (`False` se conserva; `None` no serializa `null`). **No es rules engine.** ✓
- **`opciones`**: base `Escena.opciones_sugeridas: list[str]` (4 c/u), separada de `Acceso`
  (topología). No se interpretan inspeccionar/escuchar/buscar como exits. ✓
- **`iluminacion`**: `Iluminacion | None = None`; `None` = NOT SPECIFIED BY SCRIPT. La prosa
  de `camara_sellada` («aire quieto») y `biblioteca_derruida` («polvo», «silencio») **no**
  establece luz ⇒ pueden quedar `None` sin fabricar oscuridad/brillo. ✓

### 2.2 Proyección de compatibilidad

`proyectar_escena_compatibilidad(escena, personaje_id)` (§4.7.1) es pura, determinista y no
persistida; emite exactamente `id`, `nombre`, `descripcion`, `estado="activa"`, `opciones`
(rotadas), `riesgos`, `condiciones_de_acceso`, `efectos_de_entrada`. Cubre todos los asertos
de `datos["escena"]` de las tres suites. `ganchos = opciones[:3]`. No es segunda verdad (no
se escribe, no alimenta `ContextoDM`/`ContextoJugador`). ✓

### 2.3 Resolución de destino y alias

Precedencia declarada (§4.7.2): **(1) ID exacto → (2) alias global `aliases_destino` →
(3) alias local de `Acceso` → (4) `None ⇒ ok=False`**. Verificada contra
`normalizar_destino` (`escena.py:275-288`): el oráculo hace `baja = destino.strip().lower()`,
luego `if baja in ESCENAS`, luego `if baja in ALIAS_DESTINO`, luego passthrough. Los pasos
(1)+(2) reproducen el orden legacy; (3) es aditivo y **nunca precede** al global ⇒ ningún
alias local puede cambiar una resolución global existente. Con `escena_actual == ""`, (1)+(2)
funcionan (los tests legacy no pasan origen); un destino que sólo case por (3) falla cerrado,
nunca escena genérica. `GuionAventura.aliases_destino` reproduce `ALIAS_DESTINO` exacto. ✓

### 2.4 Rotación MD5 (exacta)

Oráculo (`_seleccionar_opciones_escena`): `semilla = f"{personaje_id}:{escena['id']}"`;
`idx = int(hashlib.md5(semilla.encode()).hexdigest(), 16) % len(opciones)`;
`return opciones[idx:] + opciones[:idx]`; retorna `[]` si no hay opciones.
Plan (`_rotar_opciones_md5`): idéntico (encoding por defecto, `hexdigest` base16, misma
dirección, mismo `[]`). **EXACTLY PRESERVED.** ✓

### 2.5 Auditoría del property map

Se auditó la tabla `P-01…P-45` y su anexo de 112 defs. Cada fila tiene old nodeid(s), aserto,
clase A/B/C/D, fuente nueva y `same force?`. Resultados:

- **P-18** (`unknown destino`) es el único `same force? = NO`: el oráculo devolvía
  `ok=True` + escena genérica + `normalizar_destino` passthrough; el plan exige `ok=False`
  determinista. Autoridad: DoD R2 («una llave o ventana inexistente falla
  determinísticamente», `PLAN_FASES.md` R2; review previo). Marcado `REPLACE`, no `RETIRE`
  ⇒ **CHANGED BY AUTHORITY**, no pérdida.
- El resto (`P-01…P-17`, `P-19…P-45`) tiene representación/proyección/resolución y conserva el
  valor asertado. Ninguna propiedad queda sin `P_after`.

Se detectó **una inconsistencia interna no load-bearing**: el anexo asigna el def 7
(`test_pasillo_humedo`) a `P-02`/`P-03`, pero las filas `P-02`/`P-03` no lo listan (sí listan
los tests de campo). No afecta la cobertura. **LOW-3**.

### 2.6 Conteos (verificados independientemente)

- Defs por AST: `f5101=68`, `f5102=38`, `durable=6` → **112**.
- Acciones (parseadas del mapa): **KEEP 44 / MIGRATE 46 / REPLACE 22 / RETIRE 0** → 112. ✓
- Referencias directas a `ESCENAS` por AST: **20** (`f5101=11`, `f5102=9`, `durable=0`). ✓
- Fila 80 (`test_destino_desconocido_tiene_ambas_claves`): **no** referencia `ESCENAS`. ✓
- Fila 84 (`test_cambia_hp_siempre_false`): **sí** referencia `ESCENAS`. ✓
- Sin cifras stale `48/42` ni `18` funcionales en artefactos autoritativos (sólo en la nota
  histórica «corrige 106/18» y en las reviews previas, que se conservan). ✓

---

## 3 — Regresión M1

`M1.1–M1.14` intactos. La corrección #2 sólo tocó wording de `M1.7` (aclarar que **L4 es `M`
v1** y llega a v2 vía `001`; nunca se describe como entrada directa de `002`). `I-M1`,
mismo-efecto, atomicidad COMMIT, matriz crash A/B/C/D, `ErrorCapituloIncoherente` fail-closed,
`capitulo_id==""` = UNKNOWN/no-current, L3/L4/L5 preservados, `current` control y review W6
siguen iguales. **M1 = CLOSED / NO REGRESSED.** ✓

---

## 4 — Observaciones LOW (no bloquean)

- **L-01 (docs/contrato anti-spoiler).** §4.5 sigue describiendo la superficie 2 como
  `escena.transicionar.datos → ContextoJugador`, mientras §4.7.1/W5 enrutan `datos["escena"]`
  por `proyectar_escena_compatibilidad`, «separada de `ContextoDM`/`ContextoJugador`». La
  separación está autorizada (§36) y la proyección emite sólo campos legacy no ocultos
  (no `npcs`/`secreto`/`tesoros`/`encuentro`/`visibilidad`), por lo que **no hay fuga
  realizada**; pero la superficie 2 del denominador y el test `AS-9::test_datos_sin_futuro`
  deben nombrar la proyección de compatibilidad y declarar por qué no puede emitir
  futuro/oculto. Corrección mínima: reconciliar la redacción de §4.5/§10 y el mapeo AS-9.
- **L-02 (ruta de evaluación de condiciones).** `condiciones_de_acceso` se mapea a
  `Cerradura.requisito` (`Acceso`), pero el plan no explicita que el evaluador usa la
  cerradura de la **escena destino** (semántica legacy: la condición es de entrada del
  destino) cuando no hay escena actual. Es **representable** (la fixture A puede llevar la
  cerradura en la propia escena y `_proyectar_condiciones_legacy(escena)` así lo implica),
  pero conviene fijar la ruta. Corrección mínima: una frase en W5.
- **L-03 (granularidad / consistencia del property map).** Varias filas agrupan asertos
  distintos (p. ej. `P-31` 4 validaciones, `P-32` 6 asertos de API, `P-19` 5 alias, `P-12` 4
  campos) y el anexo/`P-02`-`P-03` no coinciden en el def 7. Ninguna agrupación oculta una
  propiedad no representable (los grupos agrupados son KEEP/MIGRATE preservados), por lo que
  la contabilidad `P_before - P_after = ∅` se sostiene. Corrección mínima: ampliar las filas
  o anotar la equivalencia de asertos agrupados.

---

## 5 — Closure table

| campo | valor |
|---|---|
| M1 | **CLOSED** (sin regresión) |
| M2/M3-01 | **CLOSED** |
| R2-A5 | A |
| PROPERTY MAP | **SOUND** |
| P_before | 45 |
| P_after | 45 |
| PRESERVED | 44 |
| CHANGED BY AUTHORITY | 1 (P-18) |
| RETIRED | 0 |
| UNEXPLAINED LOSS | 0 |
| RISKS | SOUND |
| ENTRY EFFECTS | SOUND (universo exacto de 4 claves) |
| OPTIONS | SOUND (base + rotación) |
| MD5 | EXACT |
| STATE ACTIVE | DERIVED |
| GLOBAL ALIAS | SOUND |
| NO-CURRENT | SOUND |
| LIGHT UNKNOWN | SOUND |
| TEST DEF MAP | SOUND |
| KEEP/MIGRATE/REPLACE/RETIRE | 44/46/22/0 |
| DIRECT ESCENAS | 20 |
| LOW-A | CLOSED |
| LOW-B | CLOSED |
| LOW-C | CLOSED |
| G1-G20 | COVERED |
| WAVES | 8 SOUND |

---

## 6 — Declaración

**R2 PLAN FINAL SOL CLOSURE APPROVED.**

- 0 Critical. 0 Moderate.
- M1: CLOSED.
- M2: CLOSED.
- M3: CLOSED.
- M2/M3-01: CLOSED.
- R2-A1: A.
- R2-A2: A.
- R2-A3: `ContextoDM` → prompt (capítulo/escena permitidos; secretos DM de la escena actual;
  sin futuro/`OCULTO`); `ContextoJugador` → narración/render de jugador; proyección de
  compatibilidad separada para `datos["escena"]` (§4.7.1).
- R2-A4: NO WRITER OK.
- R2-A5: A.
- PROPERTY MAP: SOUND.
- P_before: 45. P_after: 45. PRESERVED: 44. CHANGED BY AUTHORITY: 1. RETIRED: 0.
  UNEXPLAINED LOSS: 0.
- 8 SCENES: STRICT EQUIVALENCE EXCEPT AUTHORITY-DECLARED P-18 SEMANTIC CHANGE.
- MD5 ROTATION: EXACTLY PRESERVED.
- ALIASES: `GuionAventura.aliases_destino` global context-free; precedencia ID exacto →
  alias global → alias local; sin escena actual, (1)+(2) resuelven y (3) falla cerrado.
- LIGHTING UNKNOWN: NO FABRICATION (`iluminacion=None` = NOT SPECIFIED BY SCRIPT).
- TEST DEF MAP: 112. KEEP: 44. MIGRATE: 46. REPLACE: 22. RETIRE: 0.
- DIRECT ESCENAS: 20.
- LOW-A: CLOSED. LOW-B: CLOSED. LOW-C: CLOSED.
- G1-G20: COVERED.
- WAVES: 8.
- R1: FROZEN.
- READY TO FREEZE R2 PLAN.
- Observaciones LOW-01/LOW-02/LOW-03: recomendadas, no bloqueantes.
- NO product edits.

**Y PARA.**
