# ADJUDICACIÓN — CORRECCIÓN DIRIGIDA DEL PLAN R1-05 (F1–F7)

> **Documento NO normativo.** Registra la aplicación de las correcciones F1–F7 del Sol Plan Review
> (`.scratch/r1-05-plan/VERIFICACION-SOL-PLAN-R1-05.md`) sobre el PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`.
>
> Autoridad semántica ÚNICA: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (APPROVED / CANONICAL).
> **NO** se toca el kernel. **NO** se reabre C2-LITE. **NO** se propone D21. **NO** se implementa.
> **NO** se commitea. Todos los findings son defectos **del PLAN**, con **0 impacto SPEC** y **0
> impacto C2-LITE**.
>
> Árbol real en HEAD `b19521e52edaa2a6a02fac58d01e460e676c895f` (verificado; sin cambios de producto).

---

## 0. Resumen ejecutivo

| finding | severidad | estado |
|---|---|---|
| F1 — `turno.confirmar` alcanzable externamente entre W8 y W9b | CRITICAL (BLOCKER) | **CERRADO** |
| F2 — NK13 `aborto_limpio_permitido` sin wave ni test | MODERATE | **CERRADO** |
| F3 — dependencia circular W10 ↔ W12 (escalón 8) | MODERATE | **CERRADO** |
| F4 — split W4a/W4b de `PUBLICAR_EFECTO_APLICADO` (APPLIED sin fold) | MODERATE | **CERRADO** |
| F5 — FASE 0 posterior a la integración del bucle | MODERATE | **CERRADO** |
| F6 — W1a rompe `tests/test_esquemas_f3.py` sin listarlo | MINOR | **CERRADO** |
| F7 — conteo de waves inconsistente | MINOR | **CERRADO** |

**Orden final (19 waves):** W0a, W0b, W1a, W1b, W2a, W2b, W3, W4, W5, W6, W7, W8a, W8b, W9, W10, W11,
W12, W13, W14.

**Líneas del PLAN:** 1488 antes → 1547 después.

**0 semántica nueva. 0 impacto kernel. 0 impacto C2-LITE. 0 diff de producto.** R1-06 boundary intacto
(el migrador `001_*` se mantiene exactamente como lo verificó el Sol review).

---

## 1. F1 + F5 — FASE 0 / INTERNAL antes del main loop — **CERRADO**

**Problema (Sol).** El PLAN integraba/registraba `turno.confirmar` en el flujo productivo (W8) antes
de que existiera el gate `INTERNAL`/`EXTERNAL` (W9b). NK11.1/NK11.8 prohíben esa ventana: `turno.confirmar`
es `INTERNAL` y **jamás** invocable por `/tool`/LLM, sin excepción. Además, FASE 0 (W9a/W9b) llegaba
después del main loop (W8), cuando NK11.1 exige FASE 0 **antes** del `BEGIN`.

**Corrección aplicada (PLAN).**
- **Las antiguas W9a/W9b pasan a W8a/W8b, ANTES del main loop.**
  - **W8a — FASE 0 read-only:** `validar_argumentos_herramienta` (bloque A), resolución por registro,
    identidad/binding (bloque C), precondiciones read-only (bloque D), cero escrituras de la petición
    nueva antes del `BEGIN`.
  - **W8b — capacidad PUBLIC/INTERNAL + binding de campaña + registro gate:** `capacidad` en el
    `Protocol`, gate `EXTERNAL` (rechaza `INTERNAL` antes del `BEGIN` y de `ejecutar`, en los dos
    vocabularios), `esquemas_disponibles` omite `INTERNAL`, binding NK11.6.
- **`turno.confirmar` puede existir como función interna desde W5** (el coordinador la llama
  directamente, sin pasar por `RegistroHerramientas`); **NO se registra/expone** como herramienta
  externa hasta **W8b**, donde el gate ya existe. Regla dura registrada como invariante **I-W13**.
- **W9 (main loop) se integra sólo después de W8a+W8b.**
- Actualizadas dependencias, precondiciones y tests.

**Tests de W8b (exigidos por el encargo).**
- `tests/test_capacidad_internal.py`: PUBLIC visible/invocable; INTERNAL no aparece/no es invocable
  externamente; `turno.confirmar` rechazado desde entrada externa (`/tool` y LLM) con cero escrituras
  (§A15); la llamada interna legítima sigue funcionando.
- `tests/test_binding_campana.py` (§A7).
- `tests/test_fase0_readonly.py` (W8a): petición inválida ⇒ cero escrituras antes del `BEGIN` (§A14).
- `tests/test_turno_confirmar_no_expuesta.py` (W5): la tool existe internamente pero **no** está en el
  registro del bucle.
- `tests/test_bucle_turno_confirmar_interno.py` (W9): el COMMIT usa la vía programática INTERNAL;
  `turno.confirmar` sigue inaccesible desde `/tool`/LLM.

**Prueba de no-exposición (verificada en PLAN):**
- W5: el coordinador llama a `turno.confirmar` por import/instancia, **no** vía `RegistroHerramientas`;
  la tool no aparece en `esquemas_disponibles`. Commit coherente (no expuesta).
- W8b: primer y único commit que registra `turno.confirmar`, **ya con** el gate presente.
- **No existe ningún commit intermedio donde `turno.confirmar` sea externamente alcanzable.**

**Veredicto:** F1 **CERRADO**; F5 **CERRADO**. Invariante I-W13 añadida a §4 del PLAN.

---

## 2. F2 — NK13 clean-abort tiene propietario — **CERRADO**

**Problema (Sol).** NK13 (`aborto_limpio_permitido`, `storage_limpio_respecto_al_begin`) es normativo,
con criterios A11/A22/A28/A31/A42, y **no** aparecía en el PLAN (grep: 0). NK6.1 paso 2c lo invoca
desde `RECOVER_EFFECT`.

**Corrección aplicada (PLAN).** Propietario final **W4** (coordinator+recovery, que absorbe las
antiguas W4a/W4b):
- Nuevo módulo `src/dm_agent/estado/aborto.py`: `aborto_limpio_permitido(U)` y
  `storage_limpio_respecto_al_begin(U)`, con el **closed set normativo `{TOOL, CONTROL_CIERRE}`** (no
  se inventa otro conjunto) y consumo de `verificar_testigo` (W2b). Incluye cláusulas (1)-(5) y la
  precedencia NORMATIVA REPLAY vs ABORTO LIMPIO.
- Nuevo test `tests/test_aborto_limpio.py` con los casos mínimos exigidos:
  baseline exacto ⇒ clean permitido cuando corresponde; **misma longitud con bytes distintos ⇒ NO
  clean**; truncación ⇒ NO clean; artefacto productivo ausente ⇒ NO clean; artefacto productivo nuevo
  no autorizado ⇒ NO clean; `tipo_unidad` no elegible ⇒ NO clean; unidad elegible con `TestigoStorage`
  correcto ⇒ clasificación normativa; residuo `NOT_APPLIED` ⇒ elegible sólo con predicado completo;
  residuo `UNDECIDABLE` ⇒ NO clean. (§§A11/A22/A28/A31/A42/A52.)
- `NK13` citado en el mapa SPEC→código (§5) y en las invariantes de W4.
- Clean-abort queda como **parte del RECOVERY de W4**, no una feature tardía de control units.

**Veredicto:** F2 **CERRADO**. Mapa NK13 → W4 → `test_aborto_limpio.py` establecido.

---

## 3. F3 — Bitácora antes de startup — **CERRADO**

**Problema (Sol).** El startup (antigua W10) incluía el escalón 8 (reparación de proyección) pero
`regenerar_bitacora` sólo existía en la antigua W12; W12 precondicionaba W10. Dependencia circular: W10
no podía pasar su propio gate.

**Corrección aplicada (PLAN).**
- **W10 — bitácora derived projection** se mueve **antes** del startup.
- **W11 — startup + bootstrap** consume `regenerar_bitacora` **ya existente** (W10) en el escalón 8.
- W10 entrega: renderer determinista, detección stale/missing, regeneración atómica, idempotencia,
  nunca authority. Sin hook de startup (el hook es W11; sólo invoca el módulo existente).
- W11 ejecuta realmente: R0-03 → validación estricta → verificación de prefijo → recovery R1-05 →
  **reparación de proyección (bitácora ya existente)** → FASE 0 → BEGIN. **Sin referencia a helper
  futuro.**

**Veredicto:** F3 **CERRADO**. La circularidad desaparece; `test_arranque_precedencia.py` (W11) usa una
función que ya existe en W10.

---

## 4. F4 — Fusionar W4a + W4b — **CERRADO**

**Problema (Sol).** El split permitía que el coordinator/recovery existiera antes de que
`PUBLICAR_EFECTO_APLICADO` publicara coherentemente `APPLIED`+frontera+hash. Una versión intermedia que
publique `APPLIED` con frontera stale viola NK7.3/N38/C-8.

**Corrección aplicada (PLAN).** **W4 = W4a + W4b fusionadas.** En **el mismo commit**:
- BEGIN, `fase_ejecucion`, `effect_seq`, durable INTENT, reconciliation;
- `PUBLICAR_EFECTO_APLICADO` **con** atomic fold/frontier advancement (efecto APPLIED + frontera
  final + prefix hash final, en **una** escritura atómica);
- recovery (`RECOVER_EFFECT`/`recuperar_unidad`);
- clean-abort NK13 (F2).
- No hay producer físico productivo todavía (el flujo productivo llega en W9).

**Tests exigidos (W4).** `tests/test_coordinador_publicar_aplicado.py`: efecto físico ya presente + `U`
stale ⇒ recovery ⇒ `APPLIED` + frontera/hash en **una única** publicación válida; **ningún estado
intermedio `APPLIED` + frontera stale**. `tests/test_coordinador_crash_boundaries.py`: corte entre
efecto físico y publicación ⇒ re-adjudicación APPLIED sin segundo replay (NK6.2).

**Veredicto:** F4 **CERRADO**. Invariante I-W14 añadida a §4 del PLAN. El commit de W4 es coherente
aislado: no existe una versión que publique `APPLIED` sin el fold.

---

## 5. F6 — Test de W1a — **CERRADO**

**Problema (Sol).** W1a sube `EstadoPartida` a `version_schema=2` por defecto; `tests/test_esquemas_f3.py`
asertaba `== 1` en `:139` y `:216`. El PLAN afirmaba "la suite sigue verde" sin listar la actualización.

**Evidencia de árbol (path real confirmado).** `tests/test_esquemas_f3.py`:
- `:139` `assert e.version_schema == 1` (dentro de `test_crear_estado_valido`);
- `:216` `assert EstadoPartida(id="e", campaña_id="c").version_schema == 1` (dentro de
  `test_version_schema_por_defecto_en_los_tres`).
- Las filas `:50` (`Ficha`), `:179` (`Evento`), `:215` (`Ficha`), `:217` (`Evento`) **no** cambian.

**Corrección aplicada (PLAN).** `tests/test_esquemas_f3.py` se añade explícitamente a los **Cambios de
tests de W1a** (ajustar las **dos** aserciones de `EstadoPartida` a `== 2`), con el **path real**
confirmado; no se crea duplicado.

**Veredicto:** F6 **CERRADO**.

---

## 6. F7 — Conteo — **CERRADO (con nota)**

**Problema (Sol).** El PLAN decía "14 waves" y listaba 20 nombres / 20 secciones.

**Corrección aplicada.** Se corrigieron **todas** las referencias de conteo (encabezado, §6, §14/§16,
declaración final) y se revisó contextualmente (`rg` sobre `14 waves|20 waves|14 oleadas|20 oleadas|
W9a|W9b|W12|W10`). No se sustituyeron números ciegamente: se comprobó cada contexto.

**Nota de conteo (discrepancia de la directiva).** La corrección dirigida enumera explícitamente la
secuencia («debe tener exactamente esta secuencia») y, por separado, rotula «Total: 18 waves». El
conteo de la secuencia enumerada es **19** (W0a, W0b, W1a, W1b, W2a, W2b, W3, W4, W5, W6, W7, W8a, W8b,
W9, W10, W11, W12, W13, W14). La propia regla de la directiva («puede cambiar el título, NO el orden»)
obliga a preservar la secuencia enumerada íntegra; **no** se elimina ninguna wave para cuadrar el
rótulo. Se fija el conteo **real** de la secuencia: **19**, con la nota explícita en §6 del PLAN. El
defecto F7 (conteo inconsistente "14/20") queda cerrado con el número **correcto** de la secuencia
vigente.

**Veredicto:** F7 **CERRADO**. (18 vs 19: discrepancia de rótulo de la directiva, reportada; no es un
defecto del PLAN.)

---

## 7. R1-06 — decision intacta (falso positivo no "arreglado")

El Sol review verificó que `scripts/migraciones/001_*` **no** invade R1-06: NK14.1 lo manda en R1-05
en **forma** con **cero** migración de storage real. El PLAN mantiene exactamente el boundary:
- R1-05: detectar / preservar / fail-closed y la forma exigida por NK14.1 (migrador idempotente, backup,
  campos a `null`; `M` v1 migrado ⇒ `RECOVERY_REQUIRED`).
- R1-06: migración productiva real legacy.

**No** se "arregla" un falso positivo. Boundary intacto (§10 del PLAN, verificado).

---

## 8. Verificaciones específicas post-corrección

| verificación exigida | resultado |
|---|---|
| NK13 → W4 → tests concretos | ✓ `estado/aborto.py` + `tests/test_aborto_limpio.py` (W4) |
| NK11.1/NK11.8 → W8a/W8b → antes de W9 | ✓ W8a (FASE 0) y W8b (gate+registro) preceden a W9 |
| NK7.3/N38/C-8 → W4 único | ✓ `publicar_efecto_aplicado` en W4 con fold; invariante I-W14 |
| NK11.2-bis/NK8.4bis → W10 antes de W11 | ✓ bitácora (W10) antes del startup (W11) |
| Referencias viejas a numeración anterior | ✓ sólo 4 menciones **explícitas de la fusión** (líneas 158, 161, 632, 944), todas marcadas como "antiguas"; ninguna como wave vigente |
| 0 product code diff | ✓ `git diff HEAD` vacío |
| 0 kernel diff | ✓ kernel sin tocar |
| 0 SPEC v9 diff | ✓ SPEC v9 sin tocar |
| conteo de wave headers | 19 (`grep -c "^### W"`) |

## 9. Bisectability recheck (simulación de commits en nuevo orden)

| wave | commit coherente aislado | notas |
|---|---|---|
| W4 | sí | coordinator+recovery+clean-abort+publicación atómica; sin estado intermedio APPLIED+stale |
| W5 | sí | commit logic; `turno.confirmar` interna, no expuesta |
| W6 | sí | writers con validator/recovery previos |
| W7 | sí | tool plans con infraestructura previa |
| W8a | sí | sólo FASE 0 read-only |
| W8b | sí | capability/binding gate completo (primer registro de la tool, ya gateada) |
| W9 | sí | main loop integra `turno.confirmar` sin exponerla externamente |
| W10 | sí | bitácora disponible |
| W11 | sí | startup usa bitácora ya existente |
| W12 | sí | cierra escapes sólo tras el nuevo path funcional |

Ninguna wave depende de una futura para recuperar durable output propio.

## 10. Artefactos

- **Modificado:** `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (1488 → 1547 líneas).
- **Actualizado:** `.scratch/r1-05-plan/VERIFICACION-PLAN-R1-05.md`.
- **Creado:** `.scratch/r1-05-plan/ADJUDICACION-CORRECCION-PLAN-R1-05.md` (este documento).

**NO** se toca código. **NO** se commitea.

## 11. Veredicto

**F1..F7 CERRADOS.** 19 waves. NK13 cubierto (W4). PUBLIC/INTERNAL gate antes del main loop
(W8a/W8b → W9). `turno.confirmar` nunca externamente expuesta en un commit intermedio (I-W13).
`PUBLICAR_EFECTO_APLICADO` + frontier fold en la misma W4 (I-W14). Bitácora antes de startup
(W10 → W11). R1-06 boundary intacto. 0 decisiones semánticas nuevas. 0 Critical conocidos.
0 Moderate conocidos.

**PLAN R1-05 LISTO PARA CLOSURE REVIEW.**
