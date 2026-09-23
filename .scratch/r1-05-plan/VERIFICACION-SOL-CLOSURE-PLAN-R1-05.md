# VERIFICACIÓN SOL — CLOSURE REVIEW DEL PLAN R1-05

> **Review de cierre** del PLAN corregido `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`.
> **NO** review integral del PLAN. **NO** review de SPEC. **NO** se reabre C2-LITE. **NO** se implementa.
> **NO** se edita. **NO** se commitea.
>
> Autoridad normativa ÚNICA: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (APPROVED / CANONICAL).
> Review que originó la corrección: `.scratch/r1-05-plan/VERIFICACION-SOL-PLAN-R1-05.md`.
> Adjudicación/corrección: `.scratch/r1-05-plan/ADJUDICACION-CORRECCION-PLAN-R1-05.md`.
> Verificación local: `.scratch/r1-05-plan/VERIFICACION-PLAN-R1-05.md`.
> Árbol real en HEAD `b19521e52edaa2a6a02fac58d01e460e676c895f` (verificado).
>
> **Alcance cerrado:** F1–F5 (verificación sustantiva) y F6–F7 (verificación mecánica), más las
> dependencias directamente afectadas por esas correcciones. Nuevos findings sólo si son consecuencia
> directa de F1–F7 y encajan en la lista enumerada por la directiva.

---

## 1. Raw verdict

**VERDE.**

F1, F2, F3, F4, F5 **CLOSED**; F6, F7 **CLOSED**. 19 waves correctamente contadas. Los boundaries
afectados son bisectables. R1-06 sin regresión. **0 Critical, 0 Moderate, 1 Minor** (observación de
mecanismo/wording, no bloqueante y fuera de la lista enumerada de nuevos findings de la directiva).

No hay ningún commit intermedio donde `turno.confirmar` quede externamente expuesta; ningún estado
canónico `APPLIED`+frontera stale; NK13 con propietario; bitácora antes del startup; FASE 0 + gate
antes del main loop.

---

## 2. F1 — `turno.confirmar` / INTERNAL exposure — **CLOSED**

**Comprobación.**

- **W5** (líneas 736–812): la tool `turno.confirmar` existe como clase/función interna. El PLAN dice
  explícitamente: *"El coordinador llama a `turno.confirmar` directamente (import/instancia), NO vía
  `RegistroHerramientas`, así que la tool **no** entra en `esquemas_disponibles` ni es alcanzable por
  `/tool`/LLM. El bucle **no** la registra. `turno.confirmar` no está expuesta externamente en este
  commit (I-W13)."* Test dedicado: `tests/test_turno_confirmar_no_expuesta.py` (existe internamente;
  no registrada en el `RegistroHerramientas` del bucle; `nombre_api_a_interno("turno_confirmar")` no
  resuelve en el registro productivo).
- **W8b** (líneas 1008–1069): introduce **atómicamente** `capacidad: str = "PUBLIC"` en el `Protocol`,
  gate `EXTERNAL` (rechaza `INTERNAL` antes del `BEGIN` y antes de `ejecutar`, en los dos
  vocabularios), `esquemas_disponibles` **omite** `INTERNAL`, y **registra `turno.confirmar` por
  primera vez — ya con el gate presente**. Test: `tests/test_capacidad_internal.py` (PUBLIC
  visible/invocable; INTERNAL no aparece/no invocable externamente; `turno.confirmar` rechazado desde
  entrada externa con cero escrituras; llamada interna legítima sigue funcionando).
- **W9** (líneas 1071–1138): el main loop usa el camino ya protegido ("el COMMIT usa la vía
  programática `INTERNAL`"); test `tests/test_bucle_turno_confirmar_interno.py` reasserta I-W13.

**Evidencia de árbol.** `src/dm_agent/herramientas/registro.py`: `esquemas_disponibles` devuelve
**todas** las tools registradas y `dispatch_api` **no** tiene gate de capacidad.
`src/dm_agent/herramientas/base.py`: **0** ocurrencias de `capacidad`. `bucle.py::_crear_registro`
registra cada tool. Por tanto, la única forma de que `turno.confirmar` no quede expuesta en W5 es
**no registrarla**, que es exactamente lo que dice el PLAN.

**Simulación de commits aislados.**
| estado | ¿`turno.confirmar` registrada? | ¿gate INTERNAL? | ¿ventana de exposición? |
|---|---|---|---|
| HEAD+…+W5 | **no** (llamada interna directa) | no existe | **no** |
| HEAD+…+W8a | no | no existe aún (FASE 0 read-only) | **no** |
| HEAD+…+W8b | **sí** (primer registro) | **sí** (mismo commit) | **no** |
| HEAD+…+W9 | sí | sí | **no** |

**En ningún commit existe el par «registrado + sin gate».** **F1 CLOSED.**

**Nota (Minor, ver §14):** NK11.8 describe la ejecución de `turno.confirmar` como "por la vía normal
del registro" con `capacidad=INTERNAL` (NK11.1: "despacho programático del coordinador con capacidad
solicitada `INTERNAL`"; `dispatch_api` pseudocode). El PLAN de W5 dice "NO vía `RegistroHerramientas`"
(porque el gate aún no existe hasta W8b), y W9 pasa a "la vía programática `INTERNAL`". Es una
divergencia **de mecanismo transitoria** (W5–W8a), sin exposición externa y sin fallo concreto; el
estado final (desde W8b) coincide con el kernel. Se registra como Minor, **no** como finding (no está
en la lista enumerada de consecuencias de la directiva y no produce fallo concreto).

## 3. F5 — Phase 0 antes del main loop — **CLOSED**

**Orden verificado:** `W8a (FASE 0 read-only) → W8b (PUBLIC/INTERNAL + identity/campaign binding +
registry gate) → W9 (main loop NORMAL)`.

- **W8a** (líneas 948–1006): FASE 0 read-only — parseo, resolución por el mismo registro, validación de
  `h.schema` (bloque A), identidad/binding (bloque C), precondiciones read-only (bloque D), **cero
  escrituras** de la petición nueva antes del `BEGIN`. Sin gate de capacidad aún (explícito). Test
  `tests/test_fase0_readonly.py`: petición inválida de `/tool` ⇒ cero escrituras (cero `U`/`S`/`N`/`E`/
  `M`/`P`) antes del `BEGIN` (§A14). Precondición: W7. Es prerequisito del bucle W9.
- **W8b** (líneas 1008–1069): completa FASE 0 (bloques B/C/D: capacidad, binding).
- **W9** (líneas 1071–1138): integra el turno con FASE 0 y gate **ya en vigor** ("va acompañada de la
  recovery del turno (W4-W7)"). No introduce ninguna pre-BEGIN write que bypassée W8a/W8b.

**F5 CLOSED.**

## 4. F2 — NK13 clean-abort — **CLOSED**

**Lectura directa de NK13 canónico.**

A. **Set que requiere `TestigoStorage`** (NK1.4/NK8.5, BEGIN paso 5 de NK8.2):
`{TOOL, CONTROL_CIERRE, CONTROL_BOOTSTRAP}` — **tres** tipos.

B. **Set elegible para clean-abort** (`aborto_limpio_permitido`, NK13 primer bloque + tabla por tipo):
`{TOOL, CONTROL_CIERRE}` — **dos** tipos. La tabla de NK13 marca `NORMAL`, `CONTROL_NUEVA` y
**`CONTROL_BOOTSTRAP`** como **no** elegibles (`CONTROL_BOOTSTRAP` → "un aborto aquí re-abre el
bootstrap… su resolución es fail-closed (R1-06)").

**Los dos conjuntos son DISTINTOS** (testigo: 3; clean-abort: 2). La directiva advirtió exactamente de
no inferir equivalencia entre "tiene testigo" y "puede clean-abort".

**Comparación con W4 (PLAN).**
- `estado/aborto.py`: `aborto_limpio_permitido`/`storage_limpio_respecto_al_begin` con el **closed set
  normativo `{TOOL, CONTROL_CIERRE}`** — coincide **exactamente** con NK13(B). ✅
- `begin_unidad` (W4): captura testigo "si aplica (NK1.4/NK8.5)"; `test_coordinador_begin.py` lista
  "testigo en `TOOL`/`CONTROL_CIERRE`/`CONTROL_BOOTSTRAP`" — coincide **exactamente** con NK13(A). ✅
- `estado/aborto.py` "Incluye las cláusulas (1)-(5) y la **precedencia NORMATIVA REPLAY vs ABORTO
  LIMPIO**". ✅
- `test_aborto_limpio.py` cubre: baseline exacto ⇒ clean permitido; **misma longitud con bytes distintos
  ⇒ NO clean**; truncación ⇒ NO clean; artefacto productivo ausente ⇒ NO clean; artefacto nuevo no
  autorizado ⇒ NO clean; **`tipo_unidad` no elegible (`NORMAL`/`CONTROL_NUEVA`/`CONTROL_BOOTSTRAP`) ⇒ NO
  clean**; elegible + `TestigoStorage` correcto ⇒ clasificación normativa; residuo `NOT_APPLIED` ⇒
  elegible sólo con predicado completo; residuo `UNDECIDABLE` ⇒ NO clean. (§§A11/A22/A28/A31/A42/A52.) ✅
- Precedencia REPLAY (cláusula 2 de NK13): cubierta por `tests/test_coordinador_recover_effect.py`
  ("`NOT_APPLIED` replayable → replay exacto + re-adjudicación"). ✅

**El PLAN distingue correctamente los dos conjuntos** (W4 captura testigo para los 3 tipos; el aborto
limpio se aplica sólo a los 2 elegibles). **F2 CLOSED.** NK13 tiene propietario (W4) y tests.

## 5. F4 — W4 atomicidad — **CLOSED**

**W4** (líneas 635–734) fusiona las antiguas W4a+W4b e introduce **conjuntamente**: coordinator, BEGIN,
`fase_ejecucion`, `effect_seq`, durable INTENT, reconciliation, `PUBLICAR_EFECTO_APLICADO`, frontier
fold, prefix hash, recovery, clean-abort NK13. La función `publicar_efecto_aplicado` (NK7.3) publica el
snapshot **coherente** (`efecto.estado := APPLIED` **y** la frontera avanzada del fold S/N/E en la
**misma** snapshot) en **una** escritura atómica; el PLAN afirma: *"Ninguna versión de esta función
publica `APPLIED` con frontera stale (N38/C-8)."*

**Caso crítico exigido.** `tests/test_coordinador_publicar_aplicado.py`: "efecto físico ya presente +
`U` stale ⇒ recovery ⇒ `APPLIED` + frontera/hash finales en una **única** publicación"; "Ningún estado
intermedio `APPLIED` + frontera stale". `tests/test_coordinador_crash_boundaries.py`: corte entre
efecto físico y publicación ⇒ re-adjudicación `APPLIED` sin segundo replay (NK6.2).

**No hay producer físico productivo antes de W4.** Verificado: W3 sólo *construye en memoria*
(`construir_snapshot_aplicado`, "no escribe"); W4 "No hay producer físico productivo"; W4→W5 boundary:
"El commit todavía no (W5), pero `U` abierta nunca llega a `PREPARED` sin W5".

**Invariante I-W14** (NK7.3/N38/C-8) declarada en §4 del PLAN. **F4 CLOSED.**

## 6. F3 — Bitácora / startup — **CLOSED**

**Orden verificado:** `W10 (bitácora projection) → W11 (startup + bootstrap)`.

- **W10** (líneas 1140–1192): `regenerar_bitacora` (función pura de `N` confirmado, renderer del dueño
  `_seccion_markdown`), `bitacora_divergente`, regeneración atómica (tmp + fsync + replace + fsync dir),
  idempotencia; "No es autoridad ni fuente de contexto"; "**Se entrega ANTES del startup (W11)**". **No
  contiene el hook de startup** ("ese es W11; el hook sólo invoca este módulo ya existente").
- **W11** (líneas 1194–1253): `arranque.py` con la precedencia única; escalón 8 **invoca
  `regenerar_bitacora` (W10)**. Precondición: **W10 (bitácora disponible)**. Ejecuta: R0-03 repair →
  validación estricta → verificación de prefijo → reconciliación de CREATE/targets → atribución de colas
  → adjudicación → continuación → **reparación de proyección (bitácora ya existente)** → FASE 0 → BEGIN.

**Sin helper futuro. Sin dependencia circular W10↔W11** (W10 no depende de W11; W11 depende de W10).
**F3 CLOSED.**

## 7. F6 — Test W1a — **CLOSED**

**Verificación mecánica del path real.** `grep -n "test_esquemas_f3"` en el PLAN:
- línea 320: `- **`tests/test_esquemas_f3.py` (modificar)** — F6: ajustar las dos aserciones de versión
  de `EstadoPartida` (`:139` y `:216`) de `== 1` a `== 2``.
- línea 332: incluido en `pytest … tests/test_esquemas_f3.py -v`.

Path real confirmado contra el árbol: `tests/test_esquemas_f3.py:139` (`assert e.version_schema == 1`) y
`:216` (`assert EstadoPartida(...) == 1`). El PLAN lo lista en W1a como cambio/test relevante. **F6
CLOSED.**

## 8. F7 — Numeración — **CLOSED**

**Verificación mecánica.**
- El PLAN declara **19 waves** (§1 encabezado, §6 "Total final: **19 waves**", §16 declaración). ✅
- Lista real: **19** secciones `### W` (W0a, W0b, W1a, W1b, W2a, W2b, W3, W4, W5, W6, W7, W8a, W8b,
  W9, W10, W11, W12, W13, W14). ✅
- Mapa SPEC→código (§5), dependency graph (§6), implementation order (§9), crash strategy (§8),
  self-review (§12), resumen final (§16) usan la numeración nueva. ✅
- Referencias a antiguas `W9a`/`W9b`: **sólo 2**, ambas **provenance explícita** ("Las antiguas W9a/W9b
  pasan a W8a/W8b"; "Esta wave mueve la antigua W9a antes del main loop"). ✅
- `grep` de `14 waves|20 waves|18 waves|14 oleadas|20 oleadas`: **1** ocurrencia, en la **nota
  explicativa** de la propia §6 (líneas 176–183) que documenta el miscount de la directiva ("rotula
  «Total: 18 waves»") y fija el conteo real. **No** es una afirmación de conteo corriente. ✅

**19 es el conteo matemáticamente correcto** (la directiva lo confirma). **F7 CLOSED.**

## 9. Bisectability de los boundaries afectados

| boundary | ¿el commit anterior queda correcto sin el siguiente? | verificación |
|---|---|---|
| **W3 → W4** | sí | W3 sólo construye en memoria (`construir_snapshot_aplicado`, "no escribe"); W4 es el primer writer durable. |
| **W4 → W5** | sí | W4 no tiene llamador productivo; "el commit todavía no (W5), pero `U` abierta nunca llega a `PREPARED` sin W5". |
| **W7 → W8a** | sí | W7 se ejerce vía `ctx.tx` inyectado; sin llamada productiva. W8a es puro. |
| **W8a → W8b** | sí | W8a es FASE 0 read-only coherente (validador, cero escrituras); el gate de capacidad llega en W8b. |
| **W8b → W9** | sí | W8b es un gate completo (capacidad + binding) aunque el main loop nuevo aún no lo consuma del todo. |
| **W9 → W10** | sí | W9 integra el turno con FASE 0+gate+recovery ya presentes; W10 es proyección aislada. |
| **W10 → W11** | sí | W10 es un helper autónomo (proyección pura + regeneración); no depende del startup. |
| **W11 → W12** | sí | W11 deja el nuevo path productivo funcional (W9) aunque los escapes legacy sigan abiertos según el PLAN; W12 los cierra **después**. |

Ninguna wave depende de una futura para recuperar durable output propio. **Todos los boundaries
afectados son bisectables.**

## 10. R1-06 — no regresión — **CONFIRMADO**

`scripts/migraciones/001_estado_partida_v1_a_v2.py` (W1a, líneas 146/305) se mantiene dentro de la forma
exigida por NK14.1: migrador **idempotente**, backup previo, campos de frontera a `null` (UNKNOWN),
`version_schema` 1→2, "**No** migra storage productivo". §10 del PLAN: "la migración productiva legacy
es R1-06". No hay migración real legacy. **Sin regresión.** No finding por su mera existencia.

## 11. Nuevos findings in-scope

**Ninguno Critical/Moderate.** La única observación es un **Minor** de mecanismo/wording (ver §14), que
**no** encaja en la lista enumerada de consecuencias de la directiva (writer sin recovery; producer
inválido; exposición externa de INTERNAL; dependencia futura para crash recovery; violación R1-06):
- No es exposición externa de INTERNAL (es lo contrario: la deja **interna**).
- No es writer sin recovery (el fixpoint del writer de `M` está en W5 con preflight).
- No es producer inválido, ni dependencia futura de crash, ni violación R1-06.

Por la política de la directiva, no se eleva a finding. Se registra como Minor.

**Verificación personal de C/M:** no hay ningún Critical ni Moderate que verificar; el Minor se ha
contrastado contra PLAN (W5/W9) + kernel (NK11.1/NK11.8) + árbol (`registro.py`/`base.py`).

## 12. Critical

**0.**

## 13. Moderate

**0.**

## 14. Minor

- **M1 — mecanismo transitorio de `turno.confirmar` (W5–W8a).** NK11.1/NK11.8 describen la ejecución de
  `turno.confirmar` como "por la vía normal del registro" con `capacidad=INTERNAL` (despacho
  programático del coordinador). El PLAN de W5 dice que el coordinador la llama "directamente
  (import/instancia), NO vía `RegistroHerramientas`", porque el gate aún no existe hasta W8b; W9 pasa a
  "la vía programática `INTERNAL`". Es una divergencia **de mecanismo transitoria**, sin exposición
  externa y sin fallo concreto (el fixpoint desde W8b coincide con el kernel). Wording/factoring, no
  seguridad. **No bloqueante.**
- **(informativo)** `W9a`/`W9b` sobreviven sólo como provenance explícita; `18 waves` sobrevive sólo en
  la nota que documenta el miscount de la directiva. Ambas son trazas de auditoría correctas.

## 15. Spec / architecture impact

**Ninguno.** 0 cambios de SPEC. 0 cambios de arquitectura. C2-LITE permanece congelada. El kernel no se
toca. La observación Minor no requiere enmendar el kernel (es wording del PLAN, no una decisión
semántica ausente): el kernel ya define el mecanismo; el PLAN lo cumple desde W8b. No hay divergencia
semántica, sólo una nota de transición de wave.

## 16. Adjudicated verdict

| finding | severidad | estado |
|---|---|---|
| F1 — `turno.confirmar` / INTERNAL exposure | CRITICAL | **CLOSED** |
| F2 — NK13 clean-abort | MODERATE | **CLOSED** |
| F3 — bitácora / startup | MODERATE | **CLOSED** |
| F4 — W4 atomicidad | MODERATE | **CLOSED** |
| F5 — Phase 0 antes del main loop | MODERATE | **CLOSED** |
| F6 — test W1a | MINOR | **CLOSED** |
| F7 — numeración | MINOR | **CLOSED** |

**19 waves** correctamente contadas. Boundaries afectados bisectables. R1-06 sin regresión. 0 cambios de
SPEC. 0 cambios de arquitectura. **0 Critical, 0 Moderate, 1 Minor.**

---

## APROBACIÓN

Cumple todas las condiciones de aprobación: F1–F7 CLOSED; 19 waves; NK13 cubierto; PUBLIC/INTERNAL gate
antes del main loop; `turno.confirmar` nunca externamente expuesta en un commit intermedio;
`PUBLICAR_EFECTO_APLICADO` + frontier fold en la misma W4; bitácora antes de startup; R1-06 intacto;
0 decisiones semánticas nuevas; 0 Critical; 0 Moderate.

**PLAN R1-05 CLOSURE APROBADO**

**PLAN R1-05 APROBADO**

**SPEC CANÓNICA R1-05 PERMANECE CERRADA**

**ARQUITECTURA C2-LITE PERMANECE CONGELADA**

**LISTO PARA COMMIT DEL PLAN Y APERTURA DE IMPLEMENTACIÓN W0a**

---

## Anexo — comprobaciones empíricas

| comprobación | comando | resultado |
|---|---|---|
| HEAD | `git rev-parse HEAD` | `b19521e52edaa2a6a02fac58d01e460e676c895f` |
| wave headers | `grep -c "^### W"` | 19 |
| `W9a`/`W9b` en PLAN | `grep -n` | 2 (provenance explícita) |
| `14/18/20 waves` presentados como conteo actual | `grep -n` | 1 (nota que documenta el miscount) |
| `test_esquemas_f3` en W1a | `grep -n` | sí (líneas 320/332) |
| `NK13` en PLAN | `grep -n` | sí (W4, líneas 134/148/640/661/699) |
| clean-abort set vs testigo set en kernel | `awk NK13` | clean-abort {TOOL, CONTROL_CIERRE}; testigo {TOOL, CONTROL_CIERRE, CONTROL_BOOTSTRAP} |
| `capacidad` en base.py actual | `grep -c` | 0 (gate inexistente hoy; lo introduce W8b) |
| registro.py `esquemas_disponibles` | lectura | expone todas; sin gate |
| `001_estado_partida` scope | `grep -n` PLAN | forma, "No migra storage productivo" |
| product/kernel diff | `git diff HEAD --stat` | vacío (0 diff) |
| tracked mods | `git status --short` | 0 |
