# VERIFICACION-SOL-PLAN-R2-CLOSURE — R2 plan closure review

> **REVIEW ONLY.** No modifica producto, tests ni PLAN. No stagea, no commitea.
> Rol: REVIEWER ADVERSARIAL de cierre (Sol, contexto fresco, sin fallback).
> Base: `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798` (`main`). R1 CLOSED/FROZEN.
> Predecesor: `.scratch/r2-plan/VERIFICACION-SOL-PLAN-R2.md` (REJECT: 0C/3M/13L).

---

## 0 — Preflight

```
git rev-parse HEAD        -> 3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798   OK
git branch --show-current -> main                                      OK
git diff --cached         -> vacío (0 staged)                          OK
git status --short        -> solo untracked (plan/recon/scratch)       OK
```

Artefactos leídos completos: `doc/plans/2026-10-06-r2-script-escena-verdad.md`,
`.scratch/r2-plan/{PLAN-CORRECTION-R2,PLAN-VERIFICATION-R2,TEST-MAP-R2,RISK-MAP-R2,`
`TEST-RETIREMENT-MAP-R2,H1-FROZEN}.md`, `.scratch/r2-recon/{RECON-R2,DECISION-H1,`
`TEST-GAPS-R2,DEPENDENCY-MAP-R2}.md`, R1-06 `LEGACY-MATRIX-R1-06.md` y
`CONFORMANCE-MATRIX-R1-06-FINAL.md`, más producto/tests citados.

---

## 1 — Veredicto

**REJECT.** 0 Critical, **1 Moderate** (M2/M3 no cerrados por el mismo defecto de fondo),
2 LOW nuevos.

Las correcciones M1 quedan cerradas de forma sustancial. La corrección M3 produjo un mapa
test-por-test real (112 defs, aritmética correcta), pero **su columna «propiedad» es una
etiqueta gruesa que no verifica la preservación de las propiedades asertadas**, y la
corrección M2 declaró equivalencia estricta **sin representación en el esquema** para varios
campos de `ESCENAS`. El resultado es que `test_equivalencia_8_escenas` (W3) no puede pasar
tal como está diseñado, y `properties_after = 112` es un recuento de `defs`, no una
contabilidad de propiedades.

No se corrige el PLAN. Se reporta el hallazgo y la corrección mínima.

---

## 2 — Cierre de M1 (CONTROL)

**M1 = CLOSED.**

Contrato `M1.1–M1.14` verificado contra autoridad y contra el código R1-05:

- **Invariante** (`I-M1`): `M.capitulo_id == capitulo_de(guion_autoritativo, M.escena_actual)`
  para `M` current; C1/C2 divergente no admitido (M1.1).
- **Mismo efecto**: `escena_target`/`capitulo_target` del mismo `EfectoPersistido` APPLIED de
  mayor `effect_seq`; sin resolución independiente/mtime/LLM (M1.2).
- **Un solo writer**: `capitulo_id` sólo por el COMMIT existente, misma publicación atómica
  (M1.3); sin segundo writer ni mutación directa de `M`.
- **Crash A/B/C/D**: par old-coherente o new-coherente, nunca mixto; reusa física R1-05 (M1.4).
- **Divergencia fail-closed** con `ErrorCapituloIncoherente` como camino load-bearing de
  admisión, repair ownership = ninguno en R2 (M1.5).
- **`capitulo_id == ""` = UNKNOWN**; `escena_actual == ""` ⇒ legal; `escena_actual != ""` con
  `""` ⇒ no current (M1.6, M1.12). No es escape para «hacer pasar v3».
- **`002`**: entrada v2, deriva capítulo sólo si inequívoco, si no `""` sin fabricar;
  idempotente; backup verificado (M1.7). Cadena `v1→001→v2→002→v3` unívoca (M1.8).
- **L3**: no crea `M` v3, no infiere capítulo; conserva 13 UNKNOWN / 0 `M` (M1.9) —
  coincide con `CONFORMANCE-MATRIX-R1-06-FINAL.md:70-73,119`.
- **L4**: `002` no eleva a current; preserva `RECOVERY_REQUIRED` (M1.10). **L5**: ídem
  (M1.11).
- **Current control**: un v2 current elegible recibe capítulo coherente y conserva validez
  (M1.12).
- **Wrong script**: binding a `Aventura` registrada + aventura activa única; guion de otra
  aventura/campaña falla (M1.13; §4.3).
- Tests M1.13 + W6 HIGH-RISK con review Sol (M1.14).

`estado.py` (`VERSION_ESQUEMA_ESTADO`) y `migracion_transforms.py` están declarados como
ficheros W6; el bump a 3 y el migrador quedan dentro de la wave. **M1 no reabre.**

---

## 3 — Cierre de M2 / M3 (NO CERRADOS)

Ver Finding **M2/M3-01**.

---

## 4 — Findings

### MODERATE

#### M2/M3-01 — La equivalencia estricta (R2-A5=A) no es representable en el esquema declarado; la contabilidad de M3 cuenta `defs`, no propiedades

- **Severity:** MODERATE.
- **Authority:** R2.6 (`docs/BACKLOG.md:244`, `docs/PLAN_FASES.md:213`) = «Regresión
  preservada»; review previo M2 y M3; `AGENTS.md §4/§4.1`; R0-04; el propio mapa
  (`TEST-RETIREMENT-MAP-R2.md`, regla MIGRATE: «no cambia la fuerza del aserto»).
- **PLAN section:** §4.2 (`Escena`), §6.1 (matriz de equivalencia), §8 W3
  (`test_equivalencia_8_escenas`), §8 W5 («datos con `ContextoJugador`»),
  `TEST-RETIREMENT-MAP-R2.md` (columna «propiedad» y §M3.6).
- **Problema:** `ESCENAS` emite y los tests asertan campos que la nueva `Escena`/proyección
  no puede representar, pero el mapa los marca KEEP/MIGRATE/REPLACE como «propiedad
  preservada»:
  1. **`riesgos`** (`list[str]` en las 8 escenas). `Escena` (§4.2) **no tiene campo
     `riesgos`**; §6.1 dice «`riesgos` → texto de escena» y «mismo texto», pero no define
     campo ni contrato de proyección. Tests que asertan `escena["riesgos"]`
     (`f5101::test_pasillo_humedo`, `::test_todas_escenas_tienen_riesgos`, …) se marcan
     MIGRATE/REPLACE conservando la propiedad. Imposible bajo §4.2.
  2. **`efectos_de_entrada`** se asertan **por dict exacto**
     (`{"cambia_hp": False, "requiere_llave": True}`, `f5102::test_camara_sellada_efectos`
     y análogos). `Escena` sólo tiene `flags: list[str]`; §6.1 dice «campos narrativos»
     sin mapear las claves. Filas 81–84 del mapa, MIGRATE.
  3. **`opciones`** es una lista concreta (rotada por `md5(personaje_id:id)`,
     `escena.py::_seleccionar_opciones_escena`) y **`estado == "activa"`** se sintetiza en
     `datos["escena"]` (`escena.py:522-533`). §6.1 mapea `opciones → accesos derivados de
     la prosa`, pero las `opciones` incluyen affordances que **no** son rutas
     («Inspeccionar…», «Escuchar…», «Buscar una salida alternativa»). No hay contrato que
     reproduzca la lista ni el rotado. Filas 7–16, MIGRATE.
  4. **`ALIAS_DESTINO` es global** (`dict[str,str]` frase→id, `escena.py:210-262`), y la
     resolución es **independiente de la escena actual**; los tests llaman sin escena
     (`destino="luz"`, sin `origen`). W5 define la resolución «contra `Acceso` de la escena
     actual por `id`, `nombre` o `alias`». No se declara fallback global ni semántica para
     `escena_actual == ""`. Filas 19–26, MIGRATE/REPLACE.
  5. **`Iluminacion.nivel` es requerido** y §6.1 lo declara «formalizada de la prosa», pero
     `camara_sellada` y `biblioteca_derruida` **no mencionan luz** en su prosa. Formalizar
     un nivel sin fuente es invención (contradice §6.2).
- **Impact:** `test_equivalencia_8_escenas` (W3), que asevera `old behavior == new behavior`
  «para cada propiedad existente» contra `ESCENAS`, **no puede pasar** con el modelo §4.2.
  Por tanto M2 no está realmente cerrado (la equivalencia estricta no está demostrada) y
  M3 no está cerrado: `properties_before = properties_after = 112` cuenta `defs` con una
  etiqueta de propiedad gruesa, no verifica que cada aserto superviviente tenga
  representación. La afirmación «0 pérdida inexplicada» es asertada, no demostrada
  (viola el requisito de `before→after` property accounting).
- **Corrección mínima (no ejecutada):** en W0/W3, o bien (a) formalizar en `Escena` los
  campos existentes hoy (`riesgos`; representación determinista de `opciones` y
  `efectos_de_entrada`, p. ej. `flags` tipadas o campo propio) y declarar el contrato exacto
  de `datos["escena"]`, más la semántica de resolución de alias (global o por escena, con el
  caso `escena_actual == ""`) y el nivel de iluminación de las escenas sin prosa lumínica; o
  bien (b) declarar explícitamente qué propiedades cambian, actualizar la columna
  «propiedad» del mapa y **dejar de reclamar «misma fuerza del aserto»**, con
  `before→after` por propiedad. Sin (a) o (b), M2/M3 no pueden declararse cerrados.

### LOW

| id | hallazgo | authority/checklist | corrección mínima |
|---|---|---|---|
| LOW-A | `doc/plans/…r2…md` §14 dice «KEEP 48 / MIGRATE 42»; `TEST-MAP-R2.md` §3 y `TEST-RETIREMENT-MAP-R2.md` dicen «KEEP 44 / MIGRATE 46» (aritmética verificada: 31+7+6=44, 23+23=46, 14+8=22, total 112). | coherencia interna | corregir §14 a 44/46. |
| LOW-B | «18 defs que usan `ESCENAS`» es inexacto. Medición AST real: **20** (f5101 11; f5102 9: `TestEscenasNuevas` 4 + `TestEstructuraCampos` 2 + `test_cambia_hp_siempre_false` + `test_escenas_existentes_efectos_vacios` + `test_no_texto_dano_en_nuevas`). Fila 80 (`test_destino_desconocido_tiene_ambas_claves`) marcada «sí» pero **no** referencia `ESCENAS`; fila 84 (`test_cambia_hp_siempre_false`) marcada «no» pero **sí** la referencia. | precisión del inventario M3 | corregir recuento y filas 80/84; la cifra «18» y el desglose del mapa son erróneos. |

> LOW-C (menor): M1.7 lista «R1-06 L4/L5» como entrada v2 de `002`; L4 es `M` v1 (llega a
> v2 vía `001`). La cadena M1.8 lo aclara; basta precisar la frase.

---

## 5 — Checklist (1–43)

| # | check | resultado |
|---|---|---|
| 1 | Preflight | PASS |
| 2 | H1 frozen | PASS |
| 3 | `guion_estructurado.json` canónico / MD derivado | PASS |
| 4 | Binding a `Aventura` | PASS (LOW-11 dispositioned) |
| 5 | Schema sin especulación | PASS salvo M2/M3-01 (campos ausentes para equivalencia) |
| 6 | Encuentro/NPC/tesoro sin stats | PASS |
| 7 | Requirements sin DSL abierto | PASS (LOW-12) |
| 8 | Script/runtime con owner/fase | PASS |
| 9 | Deferral R6 no impide DoD | PASS |
| 10 | Choke point único de disclosure | PASS |
| 11 | Guarda `GuionAventura` crudo | PASS (LOW-3 dispositioned) |
| 12 | `guion.md` no fuente de prompt | PASS (LOW-4) |
| 13 | Log/narrativa | PASS (LOW-5) |
| 14 | `Visibilidad` no es R5 prematuro | PASS (LOW-1, sin `revelar_requisito`) |
| 15 | Validadores deterministas | PASS |
| 16 | Timeline sin motor temporal | PASS |
| 17 | W0 usable sin consumers | PASS |
| 18 | W1 sin parse Markdown | PASS |
| 19 | W2 renderer determinista | PASS |
| 20 | W3 equivalencia empírica | **GAP (M2/M3-01)** |
| 21 | W4 anti-spoiler integrado | PASS |
| 22 | W5 sin dual source permanente | PASS (LOW-9: autoridad única) |
| 23 | W5 guarda AST/callgraph + conductual | PASS (LOW-7) |
| 24 | W6 contingente a R2-A1 | PASS (A) |
| 25 | Legacy L3/L4/L5 no current | PASS (M1.9–M1.11) |
| 26 | Crash safety W6 misma wave | PASS (M1.4) |
| 27 | G1–G20 con wave/test | PASS |
| 28 | G5/G6/G7/G18 sensibles a mutación | PASS |
| 29 | AS ausencia byte a byte | PASS |
| 30 | Denominador de 100 % | PASS (4 superficies, §4.5) |
| 31 | 112 defs sin pérdida neta | **GAP (M2/M3-01)** |
| 32 | Vecinos clasificados | PASS |
| 33 | R2/R3 sin import R3 | PASS |
| 34 | R2→R4 sin mecánica | PASS |
| 35 | R2→R4.5 slice | PASS |
| 36 | Sin writer OK + fixtura cubre DoD | PASS |
| 37 | Writer guards no imposibilidad | PASS (LOW-8) |
| 38 | 12 riesgos con mitigación | PASS (RISK-MAP) |
| 39 | Bisectabilidad por wave | PASS |
| 40 | Orden sin dual truth excesiva | PASS |
| 41 | W7 sólo conformance | PASS (LOW-6) |
| 42 | Baseline 3632 + gates | PASS |
| 43 | Sin findings nuevos por corrección | **M2/M3-01 + LOW-A/LOW-B** |

---

## 6 — Closure table

| campo | valor |
|---|---|
| M1 | **CLOSED** (contrato M1.1–M1.14) |
| R2-A1 | A |
| M v3 | SOUND (contrato declarado; falta ejecución) |
| SCENE/CHAPTER | COHERENT (I-M1, M1.5 fail-closed) |
| `capitulo_id=""` | UNKNOWN / no-current / RECOVERY_REQUIRED; nunca escape |
| V3 EMPTY | NOT CURRENT (M1.6) |
| 002 | SOUND (rango, no fabrica, idempotente, backup) |
| 001→002 | SOUND (cadena unívoca) |
| L3 | PRESERVED (0 `M`, 13 UNKNOWN) |
| L4 | PRESERVED (RECOVERY_REQUIRED) |
| L5 | PRESERVED (RECOVERY_REQUIRED) |
| M2 | **OPEN / GAP** (M2/M3-01) |
| R2-A5 | A (declarada, no demostrable bajo §4.2) |
| 8 SCENES | **GAP** (`riesgos`/`opciones`/`efectos_de_entrada`/`estado`/alias/iluminación) |
| CAPABILITY FIXTURES | SEPARATE (A/B/C) |
| M3 | **OPEN / GAP** (contabilidad de defs ≠ de propiedades) |
| TEST MAP | **GAP** (18 vs 20; filas 80/84 mal etiquetadas; §14 48/42 vs 44/46) |
| PROPERTY LOSS | no cuantificado por propiedad; la contabilidad actual es de `defs` |
| 13 LOW | DISPOSITIONED |
| ANTI-SPOILER | SOUND (denominador 4 superficies) |
| G1–G20 | COVERED |
| WAVES | 8 SOUND |
| R1 | FROZEN (sin reescritura semántica) |

---

## 7 — Resultado

**R2 PLAN SOL CLOSURE REVIEW: REJECT.**

- **0 Critical.**
- **1 Moderate:** `M2/M3-01` — equivalencia estricta no representable en el esquema
  declarado + contabilidad de M3 por `defs` en vez de por propiedades.
- **2 LOW:** `LOW-A` (§14 KEEP/MIGRATE 48/42 vs 44/46), `LOW-B` («18» vs 20 referencias
  directas a `ESCENAS`; filas 80/84 mal etiquetadas).

M1 queda cerrado; M2 y M3 no, por el mismo defecto de fondo. Corregir `M2/M3-01` (opción a
o b) y los dos LOW habilita el cierre.

**Y PARA.**
