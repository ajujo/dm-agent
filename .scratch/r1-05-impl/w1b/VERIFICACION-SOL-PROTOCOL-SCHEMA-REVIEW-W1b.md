# VERIFICACIÓN — SOL PROTOCOL SCHEMA REVIEW W1b

> Review adversarial de la wave **W1b** (contexto fresco). Alcance: los ficheros que
> W1b toca, la evidencia y las cláusulas del kernel W1b implementa. **NO** se editó
> nada; sin commit; sin W2a.
>
> Autoridad: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK1.4, NK1.5,
> NK1.5-bis, NK1.5-bis-2, NK1.6, NK1.7/1.7-bis, NK1.8, NK1.9, NK1.10, NK1.11/bis,
> R1-05-K1.3, K1.3-ter, K1.3-quater, NK3-ter, NK4.7-bis/ter/quater, NK8.5) + PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W1b.

---

## 1. Raw verdict

**VERDE.** W1b representa **exactamente** el protocolo durable pendiente que el
kernel define, sin aceptar estados imposibles ni rechazar estados canónicos, con
serialización **lossless** y `effect_seq` **global** contiguo. **0 Critical / 0
Moderate.** Tres hallazgos **Minor** (permisividad opcional no asignada a W1b por el
PLAN) y un Minor de forma de unión documentado.

---

## 2. `TurnoPendiente` — exactitud (A)

Comparado campo a campo con la tabla NK1.4: **22 campos** en el kernel, **22** en la
implementación, `faltan = ∅`, `sobran = ∅`.

`turno` (conversacional, `M.turno`) vs `turno_tx_id` (identidad de unidad) están
**explícitamente separados** (NK1.10): `turno_tx_id: CadenaNoVacia` + `turno_base`
(el contador del predecesor). No son aliases. ✅

`estado: Literal["abierta"]` (valor único en v1, NK1.4). ✅

## 3. Partición A/B (B) — sonda exhaustiva

8 combinaciones de **presencia** de `{commit_event, commit_event_orden,
commit_target_sha256}` (por `model_fields_set`, no por valor):

| (ce, ceo, cts) | resultado | kernel |
|---|---|---|
| (0,0,0) | **ACEPTADO** (CLASE-A) | ✅ |
| (1,1,1) | **ACEPTADO** (CLASE-B) | ✅ |
| los 6 parciales | **RECHAZADO** | ✅ K1.3 regla 2 |

`null` explícito ⇒ **presencia** ⇒ `INVALID` (K1.3 regla 1). No hay lógica "si
cualquiera existe → B": es all-or-none exacto. ✅

## 4. Serialización (D) — lossless

`serializar_turno_pendiente`: dump completo + `pop` de la **tupla exacta** en CLASE-A;
**nunca** `exclude_none` recursivo (K1.3 regla 5). Probado para: `formaA_0ef`,
`formaB_0ef`, `varios_event`, `append_A`, `append_B`, `create` → **round-trip igual en
todos**. Además: idempotente (re-serializar un objeto reconstruido omite las claves),
y un payload A con las 3 claves a `null` explícito es **rechazado**. **Sin pérdida de
información.** ✅

## 5. Fases / tipos (E, F) — sonda exhaustiva

`FaseEjecucion` coincide con NK3-ter (7 valores). `FASES_POR_TIPO` comparado contra la
tabla del kernel para los 5 tipos y probadas las **35** combinaciones fase×tipo: **0
mismatches**. Una fase que el tipo no declara ⇒ `INVALID` (NK3-ter regla 1). Tipos:
`NORMAL, TOOL, CONTROL_NUEVA, CONTROL_CIERRE, CONTROL_BOOTSTRAP` (NK1.4). **Sin
capability/gate** (W8b intacto). ✅

## 6. `TestigoStorage` (G)

`TIPOS_CON_TESTIGO = {TOOL, CONTROL_CIERRE, CONTROL_BOOTSTRAP}` coincide con NK8.5;
`CONTROL_BOOTSTRAP` **no** omitido; el comentario documenta que bootstrap lleva testigo
pero **no** es clean-abortable. El esquema `TestigoStorage`/`EntradaInventario`/
`MedidaEnBegin`/`FronterasConfirmadasTestigo` refleja NK8.5; `sha256` obligatoria para
artefactos existentes. Ver §17 (M-1/M-2).

## 7. `effect_seq` global (H) — sonda adversarial de 12 casos

| caso | resultado | kernel |
|---|---|---|
| `[0]` | ACEPTADO | ✅ |
| `[0,1,2]` repartido op/sub | ACEPTADO | ✅ |
| duplicado entre operaciones | RECHAZADO | ✅ |
| duplicado op/sub | RECHAZADO | ✅ |
| gap `0,2` | RECHAZADO | ✅ |
| empieza en 1 | RECHAZADO | ✅ |
| negativo | RECHAZADO (`ge=0`) | ✅ |
| listas físicamente desordenadas pero seq contiguo | ACEPTADO | ✅ (el orden es `effect_seq`, no la lista) |
| `effects_enrolled` menor que el real | RECHAZADO | ✅ |
| `effects_enrolled` mayor que el real | RECHAZADO | ✅ |
| subop con seq menor que su padre | ACEPTADO | ✅ (el orden es el de enrolamiento físico) |

La contigüidad se comprueba **GLOBAL** sobre operaciones + suboperaciones
(`sorted(seqs) == list(range(effects_enrolled))`), no por colección. Base `0`. ✅

## 8. `Operacion` / `Suboperacion` (I)

`Operacion{op_id, operation_seq, nombre, efecto|null}` (NK1.8): contenedora pura sin
prueba/clase/estado propios. `Suboperacion{subop_id, subop_seq, op_padre, nombre,
efecto}` (NK1.9): efecto completo obligatorio. Sin jerarquía inventada. ✅

## 9. `EfectoPersistido` (J)

`{clase, estado, effect_seq, prueba, replay_envelope, artefactos, escena_origen,
escena_destino_normalizada}` == NK1.5. `replay_envelope` **sin default** ⇒ obligatorio.
Ninguna propiedad física se adjudica aquí. ✅

## 10. Clase ↔ prueba (K) — sonda de 9 combinaciones cruzadas

`EVENT_BACKED` sólo con `PruebaEvento`; `APPEND_BACKED` sólo con `PruebaAppend`;
`CREATE_BACKED` sólo con `PruebaCreate`. Las 6 mezclas incorrectas **rechazadas**. ✅

## 11. EVENT (M)

`PruebaEvento{eventos: list[Evento]}` con `min_length=1` e `id`s únicos (NK1.5-bis).
Representa el lote esperado; no valida el log físico; no reintroduce el commit event
autorreferencial. ✅

## 12. APPEND (L)

FORMA A (`PruebaAppendReplayable`) ⇔ `REPLAYABLE`; FORMA B
(`PruebaAppendResiduo104`) ⇔ residuo ∧ `APPEND_BACKED`. **Sin híbridos**: A con modo
residuo rechazado; B con modo replayable rechazado; residuo con
`payload_destino`/`evento_id`/`after_state_esperado` presente rechazado (NK1.6/NK1.7).
✅

## 13. CREATE (N)

`PruebaCreate{ruta, id_esperado, contenido_sha256, cabecera_bytes_hex}` == NK1.5, forma
real del header. **No** exige `session_id` dentro del header (el header real no lo
trae; la sesión se liga por id esperado/path stem). Sin filesystem. ✅

## 14. `replay_envelope` (P)

Obligatorio para **todos** los `EfectoPersistido` (NK1.5 regla 4: `null` ⇒ `INVALID`
siempre). Coherencia clase⇔modo en el sobre. ✅

## 15. `ExpectedAfterState` / `DueñoEscritor` (Q)

Reutilizados de W1a: **una sola** clase `DueñoEscritor` y **una sola** unión
`ExpectedAfterState`. Sin segunda representación. ✅

## 16. Tool batch / W7 boundary (R)

El PLAN W1b asigna explícitamente `LLMToolBatch`/`ToolInvocationPlan` a W1b (objetivo).
La implementación aporta **sólo la forma** (schemas). **No** hay: apertura/append
runtime, planificación por invocación, durabilidad/publicación, orden de ejecución,
consumo por el main loop ni orquestación semántica. W7 permanece. ✅

## 17. Ordinales de batch (S)

`Invocacion.ordinal: int ≥ 0` base `0`; el validador exige ordinales contiguos `0..n-1`
y `invocation_id` únicos. El PLAN W1b pide «batch con ordinales contiguos». ✅

## 18. Baseline W0a (T)

Contrato real: «cada símbolo sale de este inventario **en la wave que lo introduce**».
Los 9 símbolos retirados (`TurnoPendiente`, `turno_pendiente`, `EfectoPersistido`,
`effect_seq`, `fase_ejecucion`, `FaseEjecucion`, `replay_envelope`, `TestigoStorage`,
`clasificacion_storage`) **existen** en W1b. Los 5 restantes (`NAMESPACE_R1_05`,
`validar_U`, `atribuir_tail`, `inventario_productivo`,
`validar_argumentos_herramienta`) siguen ausentes (W2b/W3/W8). La actualización **no**
oculta drift (0 integración productiva, ver §20). ✅

## 19. W1a no-regression (U)

`git diff` de `unidad.py`: la **única** línea eliminada es el import `typing`. Ninguna
clase de W1a cambia de semántica. `test_estado_partida_v2` + `test_unidad_schemas_fronteras`
→ **37 passed**. M-1..M-4 **no** corregidos. ✅

## 20. W2a/W2b/W3 boundary (V)

`rg` de `open(`, `hashlib`, `read_bytes/text`, `os.`, `write(`, `replace(`, `fsync`,
`unlink`, `link(`, `stat(`, `validar_U`, `atribuir_tail`, `inventario_productivo` en
`unidad.py` → **0**. Serialización sólo en memoria. Sin durable writes, sin validación
física de prefijo, sin EOF scan, sin inventario, sin atribución de cola, sin clasificador
de efectos. ✅

## 21. Writer / coordinator audit (W)

`TurnoPendiente`/`EfectoPersistido`/`Operacion`/`Suboperacion`/`TestigoStorage`/
`LLMToolBatch` fuera de `esquemas/unidad.py` → **0** en `src/`. Sin creación runtime,
persistencia, apertura/cierre de unidad, commit, recovery ni abort. ✅

## 22. Probes empíricas (Y)

Ejecutadas (sin editar código): A/B 8 combos; fase×tipo 35 combos; class×proof 9
combos; effect_seq 12 casos; witness presence × tipo; serialización 6 variantes +
idempotencia + null-explicito; `PruebaCreate` sin session_id; residuo con
after_state. Todos coinciden con el kernel.

## 23. Gates (Z) — reproducidos

| gate | resultado |
|---|---|
| W1b focal (5 ficheros) | **66 passed** |
| W1a focal (2 ficheros) | **37 passed** |
| `ruff check .` | **All checks passed** |
| `mypy src/dm_agent` | **Success: 66 source files** |
| `python scripts/check_linea_base.py` | **verde** |
| `python scripts/check_perfil.py` | **verde** |
| `pytest -q` | **2175 passed** |

---

## 24. Findings

### M-1 — MINOR — `TurnoPendiente` no exige testigo para `TOOL`/`CONTROL_CIERRE`/`CONTROL_BOOTSTRAP`

- **Cláusula:** NK1.4 (`clasificacion_storage` req = sí para esas 3 clases; «su ausencia
  en esas clases ⇒ `INVALID`») + R1-05-K1.3-ter.
- **Archivo:** `src/dm_agent/esquemas/unidad.py` (`TurnoPendiente._validar_*`).
- **Repro:** `TurnoPendiente(tipo_unidad="TOOL", fase_ejecucion="PREPARANDO", …)` sin
  `clasificacion_storage` → **ACEPTADO**.
- **Consecuencia:** una `U` `TOOL` sin testigo es representable; el kernel la declara
  `INVALID`.
- **Por qué no es Critical/Moderate:** el PLAN W1b **no** asigna esta validación a W1b
  (su test list de `TurnoPendiente` no la menciona); pertenece a la admisión/`validar_U`
  (W3/W4). No corrompe ningún estado canónico (ningún producer emite `TOOL` sin testigo);
  es permisividad, no aceptación de corrupción load-bearing.
- **Corrección mínima (opcional):** validador de presencia por tipo si se quiere
  adelantar; si no, documentar que W3/W4 lo imponen.

### M-2 — MINOR — `TestigoStorage.tipo_unidad` es más ancho que NK8.5

- **Cláusula:** NK8.5 (`TestigoStorage.tipo_unidad: TOOL | CONTROL_CIERRE | CONTROL_BOOTSTRAP`).
- **Archivo:** `unidad.py` (`TestigoStorage.tipo_unidad: TipoUnidad`).
- **Repro:** `TestigoStorage(tipo_unidad="NORMAL", …)` → **ACEPTADO**.
- **Consecuencia:** un testigo con un tipo que el kernel no permite es representable.
- **Por qué no es Critical/Moderate:** ningún producer canónico crea un testigo de
  `NORMAL`/`CONTROL_NUEVA`; no rompe ningún estado canónico. Over-permissive, no corruptor.
  No asignado explícitamente por el PLAN a W1b.
- **Corrección mínima:** restringir `tipo_unidad` a
  `Literal["TOOL","CONTROL_CIERRE","CONTROL_BOOTSTRAP"]`.

### M-3 — MINOR — `PruebaEfecto` es unión por forma, no `discriminated union`

- La unión `PruebaEvento | PruebaAppend | PruebaCreate` no lleva `Field(discriminator=…)`;
  la coherencia `clase`⇔prueba la impone `EfectoPersistido._validar_clase_prueba`. El
  kernel describe la unión como «discriminada por `clase`», que es el discriminante del
  **efecto**, no de la prueba. Funcionalmente correcto (probes §10). Informativo.

---

## 25. False positives (descartados con evidencia)

- **«A/B acepta parciales»** — descartado: 6/6 parciales rechazados.
- **«effect_seq por colección»** — descartado: la validación es global (`sorted` sobre
  op+subop) contra `effects_enrolled`; 12 casos adversariales conformes.
- **«Serialización pierde datos»** — descartado: round-trip igual en 6 variantes +
  idempotente.
- **«fase/tipo demasiado laxa o estricta»** — descartado: 35 combos, 0 mismatches.
- **«clase/proof incompatible parsea»** — descartado: 9 combos, 6 mezclas rechazadas.
- **«W7 adelantado»** — descartado: sólo esquemas; sin planning/publication/execution.
- **«capability adelantada»** — descartado: 0 símbolos capability/gate.
- **«baseline debilitada»** — descartado: contrato propio del test; 0 integración.
- **«W2a/W3 adelantado»** — descartado: 0 lógica física.
- **«CREATE exige session_id»** — descartado: `PruebaCreate` sin session_id.
- **«W1a cambió»** — descartado: sólo el import.

## 26. Critical

**0.**

## 27. Moderate

**0.**

## 28. Minor

**3** — M-1 (testigo no exigido por tipo), M-2 (`TestigoStorage.tipo_unidad` ancho),
M-3 (unión por forma). Los tres son permisividad/formas no asignadas a W1b por el PLAN;
ninguno corrompe estados canónicos.

---

## 29. Adjudicated verdict

W1b coincide con el kernel: 22/22 campos de `U`; A/B all-or-none; serialización
lossless; fase×tipo y class×proof exactos; `effect_seq` global contiguo (base 0, sin
huecos ni duplicados); APPEND A/B sin híbridos; CREATE correcto; `TestigoStorage`
conforme salvo permisividad Minor; ToolBatch sin adelantar W7. 0 runtime/coordinator,
0 writer activation, W2a/W2b/W3 intactos, baseline no debilitada. **0 Critical / 0
Moderate.** Minor permitido.

**APROBADO.**

---

**R1-05 W1b PROTOCOL SCHEMA REVIEW APROBADO**

**TURNO PENDIENTE Y EFECTOS APROBADOS**

**EFFECT_SEQ GLOBAL Y CONTIGUO CONFIRMADO**

**0 COORDINADORES R1-05 ACTIVADOS**

**0 WRITERS R1-05 ACTIVADOS**

**W2a/W2b/W3 BOUNDARIES INTACTOS**

**LISTO PARA COMMIT W1b**

(NO commit, NO W2a — HARD STOP.)
