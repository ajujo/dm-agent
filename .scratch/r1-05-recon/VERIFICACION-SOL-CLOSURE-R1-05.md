# Verificación Sol — CLOSURE REVIEW dirigido R1-05 (C-1..C-8 + M-1)

> Reviewer: GPT-5.6 Sol (thinking high, contexto fresco, sin fallback).
> Alcance CERRADO: C-1..C-8, M-1, regresiones F-04/G-1/G-4/G-8 y `producer → validator → recovery`
> (PVR-1..PVR-10) de los caminos MODIFICADOS por Corrección 4. NO review integral. NO P1..P20.
> NO reapertura de protocolo. NO PLAN. NO implementación. NO commit. NO edición de kernel.
>
> Autoridad usada: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (árbol real actual, **4651**
> líneas, `main` @ `89228a9`, archivo **untracked**) + árbol real (`src/dm_agent/**`).
> Documentos de Corrección 4 leídos: `ADJUDICACION-KERNEL-CORRECCION-4-R1-05.md`,
> `VERIFICACION-KERNEL-CORRECCION-4-R1-05.md`, `SIMULACION-H-KERNEL-CORRECCION-4-R1-05.md`,
> `ADJUDICACION-FINAL-PROPERTY-R1-05.md`, `VERIFICACION-SOL-FINAL-PROPERTY-R1-05.md`.
> SPEC v9 **NO** consultada (no normativa). Ninguna sonda escrita en el árbol.

---

## 1. Raw verdict

**ROJO — CHANGES REQUIRED.** La Corrección 4 cierra C-3, C-4, C-5, C-6, C-7, C-8 y M-1 de forma
materialmente correcta y con autoridad única. **C-1 y C-2 no quedan cerrados**: el ancla física de
`E` introducida por la Corrección 4 es **insatisfacible en el COMMIT canónico** por dos cláusulas que
se contradicen entre sí (offset pre-commit vs. preflight post-commit) y, en la lectura alternativa,
por una **huella autorreferencial** imposible de computar.

Resultado: **1 Critical NUEVO (consecuencia directa de Corrección 4), 0 Moderate, 0 Minor.**
C-1 → **OPEN**. C-2 → **OPEN** (por dependencia de C-1). G-1 → **OPEN parcial** (ancla de `E`).
Resto del alcance: C-3/C-4/C-5/C-6/C-7/C-8 **CLOSED**; M-1 **CLOSED**; F-04 **CLOSED**;
G-4 **CLOSED**; G-8 **CLOSED**.

C2-LITE **permanece congelada**: la corrección del finding no exige `Event v2`, ni coordinador nuevo,
ni diario nuevo, ni sexto `tipo_unidad` (ver §14).

---

## 2. C-1 — Event log confirmed prefix

**Veredicto: OPEN.**

### 2.1 Lo que sí está correcto

- `M` (`EstadoPartida` v2) persiste los tres: `evento_confirmado_id` (identidad lógica),
  `eventos_byte_offset` + `eventos_prefix_sha256` (integridad física). NK1.1 filas `:92-93`;
  regla 3 (`:105`) y regla 4 (`:108-113`) exigen el par y declaran que `evento_confirmado_id` **no**
  sustituye al ancla. ✔
- NK1.3 regla 1-bis (`:204-211`) declara `E` como `ConfirmedPrefix` con ancla propia y prohíbe el
  tail-id solo. ✔
- NK8.3 paso 0.b-0 (`:2318-2323`) y NK11.2-bis escalón 3 (`:3231-3233`) verifican
  `sha256(bytes(E)[0:M.eventos_byte_offset]) == M.eventos_prefix_sha256` **antes** de adjudicar. ✔
- Migrador NK14.1: `eventos_byte_offset`/`eventos_prefix_sha256` a `null` (UNKNOWN) (`:4381-4391`). ✔

Todo esto cierra el **contraejemplo obligatorio** del enunciado (sustitución de igual longitud en el
prefijo confirmado de `E` ⇒ FAIL CLOSED, H1/K2) **salvo** para el evento de commit (ver §2.2).

### 2.2 Defecto: el ancla física de `E` no cubre el evento confirmado de cola y no es computable

**Cadena obligatoria.**

**Cláusula (kernel, literal).**

- NK9.5 (`:2873`): `evento_confirmado_id := commit_event.id`.
- NK9.5 coherencia (`:2888-2892`): *«Antes de sellar el `TARGET`, el COMMIT verifica físicamente el
  prefijo correspondiente y **recomputa** su SHA-256 exacto: … `eventos_prefix_sha256 :=
  sha256(bytes(E)[0 : eventos_byte_offset])`»*.
- NK9.4 TARGET (`:2814-2815`): `len(E) == TARGET.eventos_byte_offset` **y**
  `sha256(bytes(E)[0:TARGET.eventos_byte_offset]) == TARGET.eventos_prefix_sha256`.
- NK9.4 TARGET (`:2807-2808`): `E[commit_event.id] === U.commit_event` **y**
  `tail físico estricto de E == commit_event.id`.
- NK9.2 paso 3-4 (`:2698-2699`): `e_tail := último id físico de E # ANTES del commit event` y
  `eventos_bytes := longitud_fisica(E)` — medido **antes** del evento de commit.
- NK9.2 paso 6/8 (`:2709-2717`): el `commit_event` se construye **después** del TARGET y se despacha
  a `turno.confirmar(target=TARGET, eventos=[commit_event])`, que es quien lo apenda a `E`.
- NK9.2 paso 9 (`:2719-2721`): la verificación final comprueba `len(S)` y `len(N)` — **omite** `len(E)`.
- Orden físico real (`src/dm_agent/estado/transicion.py:1396-1412`, `guardar_ficha:356-368`):
  `_abrir(P)` → escribir estado (`M`) → `_commit` → `_apendar_pendientes` (eventos). Es decir
  **primero `M`, después el evento en `E`**; `P` guarda la huella del estado y los eventos.

**Observable durable.** Un `M`/`TARGET` de commit canónico con `evento_confirmado_id = commit_event.id`
y un par (`eventos_byte_offset`, `eventos_prefix_sha256`) que **no puede** describir a la vez
«prefijo confirmado» y «evento confirmado de cola».

**Secuencia concreta (COMMIT canónico, sin ningún fallo externo).**

1. Unidad `NORMAL` llega a `fase_ejecucion == COMPLETA`; todos los efectos `APPLIED`.
2. NK9.2 paso 3-4 mide `e_tail` y `eventos_bytes` **antes** del evento de commit.
3. NK9.2 paso 5 sella `TARGET` con `eventos_byte_offset`/`eventos_prefix_sha256`; el hash se
   **recomputa** en ese instante (cláusula `:2888-2892`).
4. NK9.2 paso 6 construye `commit_event` (su `datos` **contiene el `TARGET` canónico**, §NK1.10
   `:1090-1095` y §NK9.3 paso 2), paso 8 lo despacha; `turno.confirmar` escribe `M` y **luego**
   apenda el commit event a `E`.
5. Cierre y `unlink U`. Reinicio.
6. `preflight_commit` (NK9.4) evalúa la fila `TARGET`: exige `tail(E) == commit_event.id` (cierto) y
   `len(E) == TARGET.eventos_byte_offset` **y** la huella del prefijo.

**Resultado inseguro (dos lecturas, ambas rotas).**

- **Lectura (i) — `eventos_byte_offset` = longitud pre-commit (`eventos_bytes`, coherente con
  `e_tail` y con la omisión de `len(E)` en el paso 9).** Tras el COMMIT `len(E) = offset +
  len(commit_event) ≠ offset` ⇒ la fila `TARGET` **falla** (`:2814`), y como `commit_event.id ∈ E`
  tampoco es `PREDECESSOR` (`:2805`) ⇒ `INVALID` ⇒ `RECOVERY_REQUIRED` **después de un commit
  canónico**. Además el ancla física `[0:offset]` **excluye** el evento confirmado de cola
  (`evento_confirmado_id`), violando NK1.1 regla 4 (`:108-113`): una sustitución de igual longitud
  de la línea del commit quedaría indetectada (mismo agujero que C-1, ahora para la cola confirmada).
- **Lectura (ii) — `eventos_byte_offset` incluye el commit event (única compatible con
  `tail(E) == commit_event.id` y con `evento_confirmado_id`).** Entonces el hash `:2892` es
  `sha256` de bytes que **contienen** al propio `eventos_prefix_sha256` (porque el `TARGET` viaja
  dentro de `commit_event.datos`, que es la última línea de `E`). Es una **huella autorreferencial**:
  no tiene punto fijo computable, y la instrucción «recomputa su SHA-256 exacto **antes de sellar el
  `TARGET`**» es **insatisfacible** (el evento aún no existe y su valor depende del propio sello).
  Y en el momento de escribir `M` (paso 3 del escritor real) `E` todavía **no** contiene el evento.

**Invariante roto.** NK1.1 regla 3/4 (`:105-113`) + NK9.5 coherencia (`:2888-2892`) + NK9.4 TARGET
(`:2814-2815`), y con ellos N37/A55/A56 (producer ⇒ `VALID`; todo `VALID` con acción).

**Corrección mínima (sin abrir C2-LITE).** Definir explícitamente el **ancla de `E` en función de su
única fuente computable** y hacer que el `TARGET` y el preflight hablen de la misma magnitud. Dos
opciones, ambas de una línea de semántica:

- (a) Declarar `eventos_byte_offset`/`eventos_prefix_sha256` como el prefijo **hasta la cola
  confirmada excluyendo el evento de commit** (`= longitud_fisica(E)` del paso 4), y ajustar la fila
  `TARGET` de NK9.4 a
  `len(E) == TARGET.eventos_byte_offset + len(commit_event_canónico) ∧ bytes(E)[offset:] == commit_event`
  ∧ `sha256(bytes(E)[0:offset]) == TARGET.eventos_prefix_sha256`, dejando explícito que el evento de
  commit se confirma **por su id/carga canónica** (`E[commit_event.id] == U.commit_event`) y no por el
  prefijo; **o**
- (b) Declarar que el COMMIT **apenda el evento a `E` antes de escribir `M`** y que
  `eventos_byte_offset`/`eventos_prefix_sha256` se recomputan **después** del append, y **sacar del
  `commit_event.datos`** la huella del prefijo de `E` (o hacerla no-portante), para eliminar la
  autorreferencia.

En ambos casos, el criterio es único: **el `evento_confirmado_id` de la cola debe tener una
verificación física definida y calculable por el productor antes de sellar `M`.**

**Clasificación.** **Critical, NUEVO, dentro de alcance**: consecuencia DIRECTA de C-1/C-2; durable
observable concreto (`M` de un commit canónico); rompe exactamente los caminos PVR-2 y PVR-3.

---

## 3. C-2 — Target hashes finales

**Veredicto: OPEN (por dependencia de C-1); S y N correctos.**

- `TARGET` asigna `sesion_prefix_sha256 := U.sesion_objetivo_frontier.prefix_sha256` (`:2869`) y
  `narrativa_prefix_sha256 := narrativa_prefix_final` (`:2870`), y la cláusula de coherencia
  (`:2888-2892`) **recomputa** las tres huellas del prefijo físico final, con la prohibición explícita
  «`F+n` con hash heredado `h0`» (`:2884-2886`). ✔ Contraejemplo H2 cubierto.
- Preflight (`:2813-2818`) comprueba las tres tuplas offset+hash. ✔
- `S`/`N` no cambian durante el COMMIT (el commit escribe `M` y apenda a `E`): `len(S) == offset` y
  `len(N) == offset` se sostienen. **Correcto.**
- `E` es el único stream que **crece** en el COMMIT (evento de commit) y es exactamente donde el
  ancla introducida por C-1 es incoherente; ver §2.2. Por eso **C-2 queda OPEN en su componente `E`**
  (`eventos_prefix_sha256`), aunque sus componentes `S`/`N` están cerrados.

---

## 4. C-3 — `atribuir_tail` ÚNICA AUTORIDAD

**Veredicto: CLOSED.**

- Definición única: NK11.4-bis B (`:3294-3356`), con reglas duras 1-9 (`:3331-3356`); regla 1 prohíbe
  explícitamente la regla local «`size > offset_final_esperado` ⇒ `APPLIED`» (`:3332-3334`).
- NK5.1 (`:1689-1714`) delega en `atribuir_tail`; la regla dura N10 (`:1708-1713`) niega `APPLIED` con
  bytes extra inexplicados.
- NK14 fila APPEND (`:4338`): la celda `size > offset_final_esperado` **remite a `atribuir_tail`** y
  «**No** hay regla local». ✔
- K-A K6 (`:4614`) y H4 (`:4639`): `UNDECIDABLE`. ✔
- `grep` de `size > offset_final`: 6 apariciones, todas referenciando `atribuir_tail` o enunciando la
  prohibición. Sin regla independiente viva. ✔

Casos A/B/C del enunciado: `atribuir_tail` da `APPLIED`, `APPLIED` por `effect_seq`, y `UNDECIDABLE`
respectivamente (`:3301-3329`). Un mismo disco ⇒ una clasificación (regla 9, `:3354`).

---

## 5. C-4 — Tool plan en NORMAL

**Veredicto: CLOSED.**

- `U.tool_batch` (`:250`) y `U.tool_plans` (`:251`): fase legal = «cualquiera (`NORMAL`, `TOOL`, …)»;
  `tool_plans` «**no** es exclusivo de `TOOL`».
- NK4.7-bis regla 6 (`:1567`): «**no** son exclusivos de `tipo_unidad == TOOL`».
- NK12.2 f-quater (`:3985-3996`): «**NO** es INVALID que existan `tool_batch`/`tool_plans` en un
  `tipo_unidad != TOOL`». ✔
- NK3-ter NORMAL (`:1284`): sub-ciclo `… → EN_ESPERA_DE_TOOL → (TOOL_PLAN) → PRODUCIENDO …`. ✔
- K-A H5 (`:4640`) y A59 (`:4472`). ✔

Ya no queda el `null`/ausente «en el resto» que prohibía el plan en `NORMAL` (la tabla NK1.4 fue
reescrita). ✔

---

## 6. C-5 — Múltiples tool calls

**Veredicto: CLOSED.**

- `LLMToolBatch` (`:1514-1523`): `invocaciones: list[Invocacion]` «ORDENADAS; ordinal base 0»,
  publicada ANTES de la primera tool call (`:1546-1548`).
- `ToolInvocationPlan` (`:1527-1542`) «**UNO por invocación**; `tool_plans` es APPEND-ONLY».
- NK4.7-bis regla 3 (`:1560-1563`): plan por invocación; prohíbe el plan único inmutable.
- Recovery «reanuda la siguiente invocación del batch **sin volver a llamar al LLM**» (`:1553-1558`).
- K-A H6/H7 (`:4641-4642`), A59/A60 (`:4472-4473`). ✔

Los dos casos obligatorios del enunciado (T0 completo + crash antes del plan de T1; y dominio de T1
`APPLIED` + crash antes de `S.tool_result`) tienen resultado determinista sin rerun y sin recargar la
lista del LLM. ✔

---

## 7. C-6 — Tool identity + real mutability

**Veredicto: CLOSED.**

**C-6.A invocation identity.** NK4.7-ter (`:1593-1604`): `invocation_id :=
uuid5(NAMESPACE_R1_05, f"{turno_tx_id}:{batch_id}:{ordinal}")` — función pura, no depende del
proveedor; `model_tool_call_id` se conserva «como información adicional» (`:1520`, `:1602-1604`).
Regla dura 2 de NK4.7-bis (`:1557-1559`) y regla 7 (`:1568-1570`): `S.tool_call`/`S.tool_result` se
ligan a la misma invocation recipe; prohíben `S.tool_call APPLIED` sin identidad/receta. NK12.2
f-quater (`:3994-3996`) lo valida como `INVALID` si falta. ✔

**C-6.B real mutability.** NK4.7-quater (`:1606-1627`): `es_invocacion_mutante(Ti) ⇔
planificar_invocacion_herramienta(Ti).efectos_previstos ≠ []`; prohíbe concluir read-only de
`modifica = []`; todo write real debe ser `EfectoPersistido` preinscrito. ✔

**Contraste con árbol real (verificado por lectura).**

- `src/dm_agent/herramientas/consecuencia.py:265` declara `modifica: list[str] = []` y `:398` llama a
  `self.gestor_memoria.registrar_entrada(entrada)` ⇒ escribe `N`. ✔ (NK4.7-quater lo cita `:1619-1626`.)
- `src/dm_agent/herramientas/exploracion.py:907` declara `modifica = []` y `:1023` (resolver_accion) /
  `:1230` (tirada_habilidad) llaman a `registrar_entrada` ⇒ escriben `N`;
  `exploracion.tirada_habilidad` (`:1114`) declara `modifica = ["log_eventos"]`. ✔
- `src/dm_agent/persistencia/sesion.py:376-384`: `registrar_tool_call`/`registrar_tool_result` guardan
  `nombre_api`+`argumentos`/`resultado`, **sin `tool_call_id`** ⇒ la identidad no puede depender del
  proveedor. ✔

**TOOL CRASH CASE CRÍTICO.** NK4.7-bis (`:1553-1558`) + K14 (`:4618`) + H7 (`:4642`): dominio
`APPLIED` + result pendiente ⇒ el recovery persiste el `S.tool_result` **guardado en el plan**
(`tool_result_canonico`, `:1535`), sin re-ejecutar la tool (N15/NK8.3bis). No hay rerun para
reconstruir el resultado. ✔

---

## 8. C-7 — CREATE header real

**Veredicto: CLOSED.**

**Contraste con árbol REAL.** `src/dm_agent/persistencia/sesion.py:234-237`: cabecera =
`{"tipo":"sesion","campaña_id":…,"timestamp":…}` — **sin `sesion_id`**. ✔ citado en NK11.4-ter
(`:3400-3405`).

**Binding normativo (NK11.4-ter `:3407-3422`).**

- Campaña: `decoded_header.campaña_id == U.campaña_id` (`:3409-3412`).
- Identidad: `PruebaCreate.id_esperado == U.sesion_objetivo_id == ArtifactRef.id_logico ==
  stem(PruebaCreate.ruta)` (`:3417-3420`).
- Prohibición explícita de exigir un campo inexistente: «**Prohibido** exigir a la cabecera un campo
  que el schema físico no escribe». ✔

Casos del enunciado: header real sin `sesion_id` + path/id/campaña correctos ⇒ `VALID` (H9, `:4644`);
`campaña` mismatch ⇒ `INVALID` antes del CREATE/replay (H10, `:4645`; K9 `:4619`). ✔

---

## 9. C-8 — Applied + frontier atómicos

**Veredicto: CLOSED.**

- `PUBLICAR_EFECTO_APLICADO` (NK7.3 `:2038-2091`) es **una sola** operación normativa, «vale **tanto**
  para el camino de ejecución … **como** para la **recuperación**»; el paso 2 re-adjudica y el paso 3
  publica `estado := APPLIED` **junto** con las actualizaciones coherentes (S/N/E) en UNA escritura.
- Regla dura de recuperación (C-8) `:2063-2067`: prohíbe `APPLIED` con frontera stale; republicar por
  vía separada es un defecto.
- NK6.1 paso 1 (`:1791-1796`) invoca `PUBLICAR_EFECTO_APLICADO`, «**Nunca** un `APPLIED` aislado con
  frontera stale».
- K-A fila 20 ya con frontera (`:4535`), M17 (`:4585`), H3 (`:4638`), N38 (`:1153`), A57 (`:4470`). ✔

Contraejemplo obligatorio (append físico aplicado + crash antes de `U` update) ⇒ recovery adjudica
`APPLIED` y publica `APPLIED`+frontera juntos. ✔

---

## 10. M-1 — TestigoStorage

**Veredicto: CLOSED.**

- K1.3-ter (`:334-341`): set CERRADO `{TOOL, CONTROL_CIERRE, CONTROL_BOOTSTRAP}` y la frase «**no**
  sólo para `CONTROL_BOOTSTRAP`». ✔
- NK1.4 (`:236`, fila `clasificacion_storage` `:242`): obligatorio para `TOOL`, `CONTROL_CIERRE`,
  `CONTROL_BOOTSTRAP`; no para `NORMAL`/`CONTROL_NUEVA`.
- NK8.5 (`:2532-2537`): «**NO es exclusivo del bootstrap**»; captura en el BEGIN de `TOOL` y
  `CONTROL_CIERRE`; el aborto limpio de NK13(4.a) es alcanzable.
- NK8.2 paso 5 (`:2464-2469`): el BEGIN captura el testigo para los tres tipos.
- `grep` de «sólo CONTROL_BOOTSTRAP»: las apariciones restantes (`:127`, `:142`, `:2804`, `:3858`) se
  refieren a **`M` ausente / `prueba_manifest.existia=false`** (N14), hecho legítimamente privativo del
  bootstrap, **no** al testigo. No queda wording activo contradictorio. ✔

Casos: BEGIN `TOOL`/`CONTROL_CIERRE`/`CONTROL_BOOTSTRAP` sin testigo ⇒ `INVALID` (H13 `:4646`; NK1.4 +
NK8.5); con testigo ⇒ `VALID` (H11/H12 `:4644-4645`). Tipo no abortable (`NORMAL`/`CONTROL_NUEVA`):
ausencia legal. ✔

Nota de no-contradicción: NK13 (`:4204`) restringe el **aborto limpio** a `{TOOL, CONTROL_CIERRE}`
mientras el **testigo** cubre `{TOOL, CONTROL_CIERRE, CONTROL_BOOTSTRAP}`. Son dos sets distintos, cada
uno declarado explícitamente y con propósito distinto (M-1 pedía alinear la **presencia del testigo**,
no el set de aborto). No hay contradicción.

---

## 11. Regresiones

### F-04 — CLOSED

TestigoStorage existe desde el BEGIN para todo tipo clean-abortable (`{TOOL, CONTROL_CIERRE}` por
NK13, más `CONTROL_BOOTSTRAP` por el predicado de storage nuevo). NK8.5 regla 6 (`:2670`) y
`storage_limpio_respecto_al_begin` (NK13 `:4224-4243`): comparación **exacta** (bytes + `sha256` +
`sha256_cabecera`); «MISMA LONGITUD con DISTINTO `sha256` (sustitución de igual tamaño) ⇒ NO limpio»;
«**Ningún subconjunto cuenta como limpio** (N23)». Sin semántica de subconjunto. ✔ A31 (`:4459`), K17
(`:4621`).

### G-1 — OPEN parcial

- `S` ✔: `M.sesion_bytes_confirmados`+`sesion_prefix_sha256`, verificado en gate 0.b-0 y preflight.
- `N` ✔: `M.narrativa_bytes_confirmados`+`narrativa_prefix_sha256`, idem.
- `E` **OPEN**: el par existe y se verifica, pero **no cubre de forma consistente y calculable el
  evento confirmado de cola** (§2.2). Un prefijo confirmado de `E` sustituido same-length **sí** se
  detecta (H1/K2); lo que falla es la coherencia del ancla con el propio commit canónico y la
  cobertura física del último evento confirmado.

### G-4 — CLOSED

NK14 fila APPEND (`:4338`) cita `atribuir_tail` y declara «**No** hay regla local». Exact effect +
unexplained extra ⇒ `UNDECIDABLE` (N31 `:1146`, K6 `:4614`, H4 `:4639`). Sin reglas locales
contradictorias. ✔

### G-8 — CLOSED

Tool planning resuelve: tool dentro de `NORMAL` (C-4), `0..N` tool_calls (C-5), identidad durable
(NK4.7-ter), plan por invocación append-only, canonical result pre-sellado (`tool_result_canonico`),
y direct writers reales por efectos reales (NK4.7-quater). No hay rerun de mutación para reconstruir
el resultado. ✔

---

## 12. PVR-1..PVR-10 (reconstrucción independiente desde cláusulas canónicas)

| # | camino | durable output | `validar_U` | clasificación esperada | acción de recovery | estado |
|---|---|---|---|---|---|---|
| **PVR-1** | APPEND normal físicamente aplicado + `U` stale | `U`(APPEND `INTENT`, frontier `F`) + bytes exactos `F+n` | `CLASE_A` | `APPLIED` | `PUBLICAR_EFECTO_APLICADO`: `APPLIED`+`F+n`/`h1` en UNA escritura (NK7.3 `:2047-2061`; H3 `:4638`; K4 `:4612`) | **OK** |
| **PVR-2** | event append + final `E` prefix | `M`/`TARGET` con `evento_confirmado_id = commit_event.id` y par (`eventos_byte_offset`,`eventos_prefix_sha256`) | — | preflight `TARGET` | **INCOHERENTE**: §2.2 — `len(E) == offset` incompatible con `tail(E) == commit_event.id` y con el orden real M-antes-de-evento; ancla del commit event no calculable / no cubierta | **ROTO** |
| **PVR-3** | PREPARE → target con hashes finales | `TARGET` con hashes finales de S/N/E | — | `INVALID` si hash heredado (H2) | S/N **correctos**; `E` arrastra el defecto de PVR-2 | **ROTO (solo `E`)** |
| **PVR-4** | NORMAL + tool batch, pre-effect | `U.tool_batch` + `ToolInvocationPlan`, sin efecto físico | `CLASE_A` (NK12.2 f-quater) | plan durable | ejecutar los effects de dominio por `effect_seq` (NK4.7-bis; K13 `:4617`; H5 `:4640`) | **OK** |
| **PVR-5** | NORMAL + dos tool calls, entre invocaciones | `LLMToolBatch[T0,T1]`; T0 completo; T1 sin plan | `CLASE_A` | T1 pendiente | reanudar T1 desde el batch, sellar su plan, **sin** LLM (H6 `:4641`) | **OK** |
| **PVR-6** | tool domain mutation applied, result pending | dominio `APPLIED`, `S.tool_result` `INTENT` | `CLASE_A` | `APPLIED`, result pendiente | persistir `S.tool_result` desde el plan; **cero** rerun (K14 `:4618`; H7 `:4642`) | **OK** |
| **PVR-7** | CREATE correct real header | `CREATE_BACKED INTENT`, header `{tipo,campaña_id,timestamp}`, path/id/campaña correctos | `CLASE_A` | `NOT_APPLIED` (target ausente) | replay de la creación; id por `stem(ruta)` (NK11.4-ter; K7 `:4615`; H9 `:4644`) | **OK** |
| **PVR-8** | CREATE wrong campaign header | `decoded_header.campaña_id = B ≠ U.campaña_id = A` | `INVALID` antes del replay | — | `RECOVERY_REQUIRED`, cero escrituras, cero creación (K9 `:4619`; H10 `:4645`) | **OK** |
| **PVR-9** | BEGIN TOOL + witness | `U` `CLASE-A`, `clasificacion_storage` presente | `CLASE_A` | — | `CLASE_A` (NK1.3-ter/NK1.4/NK8.5; H11 `:4644`) | **OK** |
| **PVR-10** | BEGIN CONTROL_CIERRE + witness | `U` `CLASE-A`, `clasificacion_storage` presente | `CLASE_A` | — | `CLASE_A` (H12 `:4645`) | **OK** |

Deterministicidad: 8/10 rutas dan UNA acción correcta. PVR-2 y PVR-3 fallan por el mismo defecto (el
ancla de `E` del commit canónico). No hay caminos con dos acciones distintas para el mismo disco fuera
de ese defecto.

---

## 13. Duplicate authority check (solo conceptos modificados)

| algoritmo | definición normativa ÚNICA | otras apariciones | ¿segunda implementación capaz de divergir? |
|---|---|---|---|
| `atribuir_tail` | NK11.4-bis B (`:3298`) | NK5.1 (`:1691`), NK8.3 0.b-bis (`:2326`), NK14 (`:4338`), K1/K5 (`:4609/4613`), N31/A58/H4 | **No**: todas remiten; ninguna reimplementa la decisión |
| `verificar_testigo` | NK8.5 (`:2627`) | NK11.3 call site (`:3538`), NK13(4.a) (`:4209`), A52 | **No**: lector único |
| `frontier_objetivo_esperado` | NK7.4 (`:2104`) | NK7.3, NK9.5, NK12.2 f-bis.2, NK12.4 | **No**: cuatro consumidores citan la MISMA función (`:2160-2163` lo prohíbe explícitamente) |
| `PUBLICAR_EFECTO_APLICADO` | NK7.3 (`:2047`) | NK6.1 (`:1792`, `:2451`), K-A 20/M17/H3 | **No**: una sola operación para ejecución y recovery |
| `LLMToolBatch` | NK4.7-bis (`:1514`) | NK1.4, NK3-ter, NK12.2 f-quater, H5/H6 | **No**: esquema único |
| `ToolInvocationPlan` | NK4.7-bis (`:1527`) | NK1.4, NK3-ter, NK12.2 f-quater, H7/K14 | **No**: esquema único |

Sin segunda autoridad divergente dentro del alcance. El defecto de §2.2 **no** es duplicación de
autoridad: es una incoherencia entre el **valor** que el productor debe sellar y el que su propio
preflight exige.

---

## 14. New findings in scope

**N-1 (1 Critical) — ancla física de `E` del commit canónico — ver §2.2.**

- **Origen relacionado:** C-1 (y C-2 en su componente `E`).
- **Durable observable:** `M`/`TARGET` de un COMMIT canónico con `evento_confirmado_id =
  commit_event.id` y par (`eventos_byte_offset`, `eventos_prefix_sha256`) cuyo valor es incoherente
  con el propio commit (offset pre-commit que rompe `len(E) == offset` y no cubre el evento
  confirmado) **o** incompilable (hash autorreferencial que incluye el evento de commit).
- **Secuencia:** COMMIT normal (NK9.2 pasos 3-8) → escritura `M` → append del commit event a `E` →
  cierre → reinicio → `preflight_commit` (NK9.4). La fila `TARGET` falla en la lectura (i) y es
  insatisfacible en la lectura (ii).
- **Ruptura:** producer emite estado que su validador/preflight rechaza (`INVALID` tras un commit
  canónico) y/o ancla física que no cubre el evento confirmado de cola; caminos PVR-2/PVR-3.
- **Corrección mínima:** §2.2 (a) o (b). **Sin** cambio de arquitectura.

No se admiten otros findings: ninguno de los restantes candidatos cumple las tres condiciones
(consecuencia directa de Corrección 4, durable observable concreto, ruptura de un camino revisado).

---

## 15. False positives / reclassifications

1. **C-3, C-4, C-5, C-6, C-7, C-8 y M-1 quedan efectivamente CLOSED**; sus correcciones son
   materialmente correctas y con autoridad única (§4-§10). No se reclasifica ninguno.
2. **C-2 no es un fallo global**: sus componentes `S`/`N` están correctos (el COMMIT no toca esos
   streams). Solo `E` participa del defecto §2.2. Se evita así contar dos veces el mismo hecho.
3. **La discrepancia de longitud del kernel** (enunciado «4652 líneas» vs. real **4651**) es un desfase
   de conteo del propio prompt, no un defecto del kernel. No se cuenta como finding.
4. **La separación de sets** `{TOOL, CONTROL_CIERRE}` (NK13 aborto) vs.
   `{TOOL, CONTROL_CIERRE, CONTROL_BOOTSTRAP}` (NK1.3-ter/NK8.5 testigo) **no** es contradicción (M-1
   era sobre la presencia del testigo). No se cuenta.
5. **El STOP de NK4.7-bis regla 8** (`:1575-1577`, «TOOL PLAN ARCHITECTURE IMPACT SUSPECTED» si una
   tool no se separa PLAN→APPLY) es una válvula normativa correcta, no un defecto.
6. Se descartan como fuera de alcance: estilo, naming, factorización, alternativas de arquitectura,
   ausencia de implementación (es kernel), y cualquier observación sin secuencia durable concreta.

---

## 16. Critical

**1 Critical: N-1 (ancla física de `E` del commit canónico, §2.2).** Cadena obligatoria completa:
property (C-1: `E` con ancla durable verificable) → durable observable (par offset/hash en `M` de un
commit canónico) → secuencia (COMMIT NK9.2 std → reinicio → preflight NK9.4) → invariante roto (NK1.1
r.3/r.4 + NK9.5 coherencia + NK9.4 TARGET; N37/A55/A56) → corrección mínima (§2.2 (a)/(b)).

Es un blocker de **producer-emits-INVALID** y de **integridad del prefijo confirmado de `E`**, la
misma clase que C-1/C-2.

---

## 17. Moderate

**0.**

---

## 18. Minor / Nit

**0.** (El desfase de conteo del prompt — 4652 vs 4651 — se registra en §15.3 como observación de
reporte, no como finding del kernel.)

---

## 19. Architecture impact

**NINGUNO.** C2-LITE permanece **congelada**:

- no se añade `Event v2` ni `campaña_id` a `Evento`;
- no se añade `checkpoint.json` ni segundo coordinador ni segundo diario;
- los cinco `tipo_unidad` y el modelo `M`/`U`/`P` no cambian;
- `LLMToolBatch`/`ToolInvocationPlan` siguen siendo **campos** de `U`;
- la corrección de N-1 (§2.2) es una fijación de **semántica de una magnitud** ya existente
  (`eventos_byte_offset`/`eventos_prefix_sha256`) y, a lo sumo, el reordenamiento de un paso del
  COMMIT ya definido (append del evento respecto de la escritura de `M`) o la retirada de un campo
  portante del `commit_event.datos`. No es un cambio de arquitectura ni una reapertura de C2-LITE.

---

## 20. Adjudicated verdict

**CHANGES REQUIRED — RED.**

- **C-1: OPEN.** Ancla física de `E` introducida por Corrección 4, incoherente/incompilable en el
  COMMIT canónico (§2.2).
- **C-2: OPEN** en su componente `E` (S/N correctos).
- **C-3, C-4, C-5, C-6, C-7, C-8: CLOSED.**
- **M-1: CLOSED.**
- **F-04: CLOSED. G-4: CLOSED. G-8: CLOSED. G-1: OPEN parcial (ancla de `E`).**
- **PVR-1, PVR-4..PVR-10: correctos. PVR-2, PVR-3: ROTOS (mismo defecto).**
- **Duplicate authority: sin divergencia.**
- **Nuevos findings: 1 Critical (N-1).**
- **0 Moderate / 0 Minor.**
- **0 cambios de arquitectura.**

La condición de APPROVE (C-1..C-8 y M-1 CLOSED + 0 Critical + 0 Moderate) **no se cumple**.

**NO se ha editado el kernel. NO PLAN. NO commit. PARO.**
