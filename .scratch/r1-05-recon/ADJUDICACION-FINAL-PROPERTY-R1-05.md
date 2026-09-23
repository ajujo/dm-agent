# Adjudicación personal — FINAL PROPERTY REVIEW R1-05

> Reviewer: GPT-5.6 Sol (`spec-council-member`, thinking high, contexto fresco, sin fallback).
> Informe: `.scratch/r1-05-recon/VERIFICACION-SOL-FINAL-PROPERTY-R1-05.md`.
> Adjudicación personal contra kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (4451 líneas) +
> árbol real (`src/dm_agent/**`) @ `89228a9`. SPEC v9 **no** consultada. Sin scouts. Sin modificar
> kernel. Sin PLAN. Sin commit.

---

## 1. Veredicto

**ROJO — CHANGES REQUIRED.** 8 Critical + 1 Moderate, **todos CONFIRMADOS** por verificación personal.
0 falsos positivos, 0 reclasificaciones, 0 Minor.

La condición de APPROVE exige 0 Critical y 0 Moderate. No se cumple.

---

## 2. Verificación personal de cada C/M

Formato: finding · cláusula exacta del kernel · observable durable · secuencia crash/acción · invariante
roto · corrección mínima · **veredicto personal**.

### C-1 — `E` no tiene `ConfirmedPrefix` durable — Critical — **CONFIRMADO**

- **Cláusula:** NK1.3 (`:161-176`: `ConfirmedPrefix` nombra `E`), N30 (`:1126`: «Toda frontera de artifact appendable (`E`/`N`/`S`) es un `ConfirmedPrefix` con `prefix_sha256`»), A45 (`:4287`: «sustitución de igual longitud dentro del prefijo confirmado de `S`/`N`/`E` ⇒ FAIL CLOSED»), NK1.1 (`:91`: `evento_confirmado_id` = «último `id` físico de `E` confirmado»), NK1.3-bis (`:291`: `evento_tail` = id).
- **Observable durable:** `M` persiste sólo `evento_confirmado_id` (un `id`), sin `byte_offset` ni `prefix_sha256` de `E`; `fronteras_iniciales.evento_tail` es también un id.
- **Secuencia:** commit (M con `evento_confirmado_id = X`) → sustituir una línea confirmada de `eventos.jsonl` por JSON válido de igual longitud, conservando ids/tail → crash → reinicio.
- **Resultado inseguro:** la validación estructural a EOF parsea, el tail-id sigue casando, pero **no existe huella esperada de `E`** contra la que comparar ⇒ se acepta historia confirmada distinta. N30/A45 prometen un check que **no tiene ancla durable**.
- **Invariante roto:** N9/N30/A45 (integridad de prefijo) — insatisfacible para `E`.
- **Corrección mínima:** persistir/validar `byte_offset`+`prefix_sha256` de `E` en `M` (y en TARGET), o ancla equivalente que detecte toda sustitución de prefijo.
- **Veredicto:** **REAL.** Es una contradicción interna: el propio kernel exige un check que el esquema no permite materializar. **Critical.**

### C-2 — TARGET omite `sesion_prefix_sha256`/`narrativa_prefix_sha256` — Critical — **CONFIRMADO**

- **Cláusula:** NK9.5 (`:2745-2768`: `TARGET := M_actual con … sesion_bytes_confirmados := …byte_offset; narrativa_bytes_confirmados := narrativa_bytes`), NK1.1 regla 3 (`:103-106`: offset entero ⇔ `*_prefix_sha256`), NK12.2 e-bis (`:3723-…`).
- **Observable durable:** predecesor `(S.offset=F, S.hash=h0)`; append `APPLIED` con frontier `(F+n, h1)`; TARGET asigna offset `F+n` pero hereda hash `h0`.
- **Secuencia:** PREPARE/COMMIT escribe `M` con offset nuevo y hash viejo → crash → reinicio.
- **Resultado inseguro:** `M` productivo viola `hash == sha256(bytes[0:offset])`; el siguiente arranque queda **fail-closed tras un commit canónico**.
- **Invariante roto:** P19 + NK1.1 regla 3 + NK12.2 e-bis (producer ⇒ VALID).
- **Corrección mínima:** `sesion_prefix_sha256 := U.sesion_objetivo_frontier.prefix_sha256`; hash final probado de `N`; incluir `E` si se corrige C-1.
- **Veredicto:** **REAL.** Blocker de producer-emits-INVALID. **Critical.**

### C-3 — Dos autoridades para el tail extra (NK14) — Critical — **CONFIRMADO**

- **Cláusula:** NK14 fila APPEND (`:4169`: «`size > offset_final_esperado` con ventana coincidente ⇒ `APPLIED`») vs NK5.1 (`:1606`), NK11.4-bis B (`:3194`), N31 (`:1127`: «`UNDECIDABLE`… nunca `APPLIED`»).
- **Observable durable:** `APPEND_BACKED INTENT` en `F`; bytes canónicos exactos en `[F:F+n]`; bytes extra `x` no atribuibles; crash antes de actualizar `U`.
- **Secuencia:** append → escritor ajeno añade `x` → crash → reinicio.
- **Resultado inseguro:** NK14 ordena `APPLIED`; N31/K6/`atribuir_tail` ordenan `UNDECIDABLE`. Mismo estado durable → **dos acciones**.
- **Invariante roto:** N10/N31.
- **Corrección mínima:** reemplazar la celda de NK14 por la autoridad única `atribuir_tail`.
- **Veredicto:** **REAL.** **Regresión directa de G-4** (la corrección no alcanzó NK14). **Critical.**

### C-4 — NK1.4 prohíbe `tool_plan` fuera de `TOOL` — Critical — **CONFIRMADO**

- **Cláusula:** NK1.4 (`:236`: «`tool_plan` … **sí** para `TOOL` con tool mutante; `null`/ausente en el resto») vs NK4.7-bis (`:1477-1518`), NK3-ter NORMAL (`:1264`: `EN_ESPERA_DE_TOOL → (TOOL_PLAN) → PRODUCIENDO`), N35 (`:1131`).
- **Observable durable:** NORMAL en `EN_ESPERA_DE_TOOL` con ToolCall mutante y `U.tool_plan` durable.
- **Secuencia:** sellar el plan (NK4.7-bis) → crash antes del primer efecto → reinicio.
- **Resultado inseguro:** el productor normativo de NORMAL genera una `U` que NK1.4 declara inválida (campo fuera de `TOOL`). Si omite el plan, el crash post-mutación queda sin resultado recuperable.
- **Invariante roto:** P8/N35 + paridad productor↔validador.
- **Corrección mínima:** permitir/validar `ToolPlan` para cualquier ToolCall mutante (NORMAL **y** TOOL), con condición **por invocación**, no por `tipo_unidad`.
- **Veredicto:** **REAL.** **Critical.**

### C-5 — `ToolPlan` singular e inmutable no representa múltiples ToolCalls — Critical — **CONFIRMADO**

- **Cláusula:** NK1.4 (`:236`: inmutable), NK4.7-bis (`:1490-1501`: una `tool`, un `args`, un `tool_result`), NK3-ter (`:1264`: ciclo `[...] *`).
- **Observable durable (árbol):** `src/dm_agent/nucleo/agente.py:420-446` itera `for tc in resp.tool_calls` ⇒ varias llamadas mutantes por turno.
- **Secuencia:** sellar plan de la 1.ª (singular) → aplicar dominio → segunda llamada mutante → crash tras el dominio de la 2.ª, antes de su `S.tool_result`.
- **Resultado inseguro:** el plan no puede contener el 2.º resultado ni reemplazarse (inmutable) ⇒ recovery debe duplicar, fabricar o detenerse.
- **Invariante roto:** P7/P8 + N24/N35.
- **Corrección mínima:** `tool_plans` append-only (una entrada por identidad/tool_call) o batch durable completo con cardinalidad/orden por call.
- **Veredicto:** **REAL.** **Critical.**

### C-6 — Tool no mutante / direct writer sin receta ni identidad — Critical — **CONFIRMADO**

- **Cláusula:** NK8.3bis (`:2308-2311`: «**Nunca** se re-ejecuta una tool entera»), NK4.7-bis (`:1538-1544`: «las tools mutantes de dominio pasan por el conmutador `GestorTransiciones`»), NK11.4 (`:376-384`).
- **Observable durable (árbol):** `Sesion.registrar_tool_call/_result` guardan sólo `nombre_api`+`argumentos` (**sin** `tool_call_id`); el bucle necesita `tc.id` (`agente.py:432-455`). `consecuencia.resolver_caida` (`consecuencia.py:265 modifica=[]`, `:398 registrar_entrada`) y `exploracion.resolver_accion`/`tirada_habilidad` (`exploracion.py:907 modifica=[]`, `:1023/:1230 registrar_entrada`) **escriben directo a `N`** sin pasar por el conmutador.
- **Secuencia:** `S.tool_call APPLIED` → crash antes del dispatch o tras append directo a `N`, antes de `S.tool_result` → reinicio.
- **Resultado inseguro:** NK8.3bis prohíbe re-ejecutar; no hay identidad LLM (`tool_call_id`) ni receta durable para el resultado ⟹ no hay next action que reanude la misma interacción.
- **Invariante roto:** P7/P8 + N26.
- **Corrección mínima:** persistir identidad LLM + nombre/args + receta durable para **toda** invocación antes de efectos; rerun sólo para conjunto probado read-only; auditar mutabilidad por **efectos reales** (incluidos writers directos de `N`), no por `modifica`/conmutador.
- **Veredicto:** **REAL.** **Critical.**

### C-7 — La cabecera real no contiene el id que el binding exige — Critical — **CONFIRMADO**

- **Cláusula:** NK11.4-ter CAMPAIGN BINDING (`:3267-3269`: «El `planned session id` de la cabecera debe ser `== PruebaCreate.id_esperado == U.sesion_objetivo_id`»), `crear_sesion_estricta` (`:2355`: cabecera `{"tipo":"sesion","campaña_id":…,"timestamp":…}`).
- **Observable durable (árbol):** `persistencia/sesion.py:234-237` cabecera = `{"tipo":"sesion","campaña_id":…,"timestamp":…}` — **sin `sesion_id`**.
- **Secuencia:** `CREATE_BACKED INTENT` con esa cabecera → crash tras BEGIN, antes de CREATE → reinicio → validar binding antes de replay.
- **Resultado inseguro:** el validador exige en la cabecera un `sesion_id` que los bytes canónicos no contienen ⟹ el productor genera una `U` que su consumidor rechaza.
- **Invariante roto:** P4/P5/P13/P16/P18 (paridad productor↔validador).
- **Corrección mínima:** ligar id por `PruebaCreate.id_esperado == ArtifactRef.id_logico == stem(ruta)` y campaña por cabecera, **eliminando** el requisito de id dentro de la cabecera; o versionar la cabecera y todos sus lectores para añadir `sesion_id`.
- **Veredicto:** **REAL.** Distinto de G-7 (cross-campaign, cerrado). **Critical.**

### C-8 — P20/M17 publican `APPLIED` sin avanzar la frontera — Critical — **CONFIRMADO**

- **Cláusula:** K-A fila 20 (`:4355`: «recuperación stale → `APPLIED` … efecto `APPLIED` persistido (una escritura atómica)»), M17 (`:4405`: «persistir `APPLIED`; cero replay»), NK6.1 paso 1 / NK6.2 (`:1746`), NK7.3 (`:1954-1968`: APPLIED+frontier juntos), NK7.4 regla 2 (`:2071`), C13 (`:4371`), A26 (`:4268`).
- **Observable durable:** `U` con APPEND de `S` en `INTENT`, frontier `F`; bytes exactos físicamente hasta `F+n`; crash antes de actualizar `U`.
- **Secuencia:** recovery re-adjudica → `APPLIED` → persiste sólo `efecto.APPLIED` (fila P20) → reinicio.
- **Resultado inseguro:** el fold exige `F+n`, la frontier durable sigue `F` ⟹ el snapshot recién publicado es `INVALID` (NK7.4 regla 2 / C13).
- **Invariante roto:** P20 + N20.
- **Corrección mínima:** en P20/M17 publicar `APPLIED` **junto** con la frontera del fold (stream objetivo) o el after-state/frontera de `N`; nunca estado aislado cuando el efecto mueve una frontera.
- **Veredicto:** **REAL.** Distinto de C-2 (C-2 = TARGET/`M`; C-8 = recovery/`U`). **Critical.**

### M-1 — Presencia contradictoria de `TestigoStorage` (K1.3-ter) — Moderate — **CONFIRMADO**

- **Cláusula:** K1.3-ter (`:318-322`: «Cuando existe (**sólo `CONTROL_BOOTSTRAP`**)») vs NK1.4 (`:229`: «**sí** para `TOOL`, `CONTROL_CIERRE`, `CONTROL_BOOTSTRAP`») y NK8.5 (`:2428`: «**NO es exclusivo del bootstrap**»).
- **Observable durable:** BEGIN `TOOL`/`CONTROL_CIERRE` emitido según K1.3-ter sin `clasificacion_storage`.
- **Secuencia:** crash inmediatamente después del BEGIN → reinicio.
- **Resultado inseguro:** un productor conforme a K1.3-ter es inválido bajo NK1.4/NK8.5; el aborto limpio queda inaccesible (contradicción F-04). Fail-closed/liveness, no aceptación de corrupción.
- **Invariante roto:** P2/P3 + N24 (paridad productor↔validador).
- **Corrección mínima:** borrar «sólo `CONTROL_BOOTSTRAP`» en K1.3-ter y declarar el **mismo** set cerrado `{TOOL, CONTROL_CIERRE, CONTROL_BOOTSTRAP}`.
- **Veredicto:** **REAL.** **Regresión de F-04.** **Moderate.**

---

## 3. Regresiones confirmadas

| finding | estado | evidencia |
|---|---|---|
| **F-04** | **REGRESSED** | M-1 (K1.3-ter vs NK1.4/NK8.5). |
| **G-4** | **REGRESSED** | C-3 (NK14 `:4169` conserva la regla local prohibida). |
| **G-1** | **OPEN parcial** | C-1 (`E` sin prefijo) + C-2 (TARGET no copia hashes de S/N). |
| **G-8** | **OPEN parcial** | C-4/C-5/C-6 (ToolPlan ilegal en NORMAL, singular, y no cubre direct writers). |

El resto de F-01..F-16 y G-1..G-11: **CLOSED** (confirmado por lectura; ver informe de Sol §3).

---

## 4. Rechazos / no-findings

- No se rechaza ningún finding de Sol: los 9 se confirmaron personalmente con observable + secuencia.
- P17 (residuo104 `∅`) — no es un fallo de crash real; Sol ya lo reclasificó como inconsistencia editorial de la matriz K-A (fila 17 la presenta como «productor legítimo» cuando la allowlist está vacía). **Minor/no-bloqueante** (documental).

---

## 5. Arquitectura

**C2-LITE permanece congelada.** Ninguna corrección exige `Event v2`, `checkpoint.json`, segundo
coordinador, segundo diario, capítulo R1 ni migración productiva R1-06. Las correcciones (C-1..C-8,
M-1) caben dentro de los componentes actuales de C2-LITE.

---

## 6. Veredicto adjudicado

**CHANGES REQUIRED — UNSOUND.**
**8 Critical / 1 Moderate / 0 Minor** (todos confirmados personalmente).

**El kernel NO se aprueba.** NO se ha modificado el kernel. NO PLAN. NO commit. **PARO.**
