# ADJUDICACIÓN F-W3-03 — ¿CONTRADICCIÓN REAL KERNEL ↔ W1b O ROL YA DERIVABLE?

- **Ticket**: R1-05
- **Reviewer**: GPT-5.6 Sol (thinking high, contexto fresco, sin fallback)
- **Objeto único**: F-W3-03 (`NORMAL`/`TOOL` con `COMPLETA` y cierre por rol en NK12.2 e-ter)
- **Autoridad**: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (kernel), PLAN `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` W1b/W3. SPEC histórica **no** es autoridad.
- **Restricciones respetadas**: sin ediciones, sin commit, sin W4, sin tocar W1b ni W3. Sólo se crea este fichero.
- **Método**: lectura literal del kernel + inspección completa de `src/dm_agent/esquemas/unidad.py`, `src/dm_agent/estado/validacion_estricta.py`, `src/dm_agent/estado/validador_u.py`, `src/dm_agent/estado/fronteras.py`, `src/dm_agent/persistencia/sesion.py` y las dos `U` testigo del HARD STOP.

---

## 0. Veredicto anticipado (justificado en §16)

> **F-W3-03 RESOLVIBLE EN W3 SIN CAMBIAR W1b**

La hipótesis del implementador —
«el schema W1b no contiene discriminador estructurado de rol y por tanto dos `U` semánticamente distintas son indistinguibles para `validar_U`» —
es **falsa**, y la equivalencia observacional que la sostiene está **construida excluyendo datos W1b** (§7, §8). El rol es derivable de forma determinista, normativa e inequívoca de campos **ya presentes** en una `U` W1b válida: los **bytes esperados del append sellados en la prueba** (`PruebaAppendReplayable.bytes_canonicos_hex`) cuyo campo `tipo` está fijado por un vocabulario **cerrado y normado por el propio kernel** (NK11.4), y cuyo binding al efecto evaluado está sellado por `after_state_esperado` (NK1.5-quater/NK7.4).

---

## 1. Cláusula e-ter exacta

NK12.2 e-ter (kernel:4077-4088), literal:

> **e-ter. FORMA DEL PROGRESO DE LA UNIDAD:** `fase_ejecucion` es un valor del enum NK3-ter PRESENTE
> siempre … **No puede coexistir** `fase_ejecucion == COMPLETA` con una forma que, por NK3-ter,
> todavía tenga un efecto obligatorio por inscribir: p. ej.
>   · NORMAL con `COMPLETA` y sin `S.assistant` inscrito (**no existe un efecto `APPLIED` cuyo
>     `prueba.artefacto`/`target` sea `S` con `after_state_esperado` del rol assistant**), o
>   · TOOL con `COMPLETA` y sin `tool_result` inscrito, o
>   · …
> `=> INVALID`. La comprobación es de FORMA observable (¿existe el efecto de cierre exigido por
> NK3-ter?), nunca una heurística sobre nombres de tools del PLAN.

Puntos normativos que la cláusula fija, y que se adjudican uno a uno:

1. La condición es **de forma observable**, verificable sobre `U` (no sobre el PLAN ni sobre disco).
2. El efecto de cierre se identifica por **`prueba.artefacto`/`target` == `S`** ∧ **`after_state_esperado` del rol** indicado.
3. El kernel **no** dice «un campo `rol` en `after_state_esperado`»; dice «`after_state_esperado` **del rol** assistant», es decir: el efecto cuyo estado esperado corresponde a un append del rol assistant. «Rol» es una propiedad **semántica del append**, no necesariamente un campo nuevo.

Esta redacción es la que decide todo el ticket: e-ter pide **reconocer el rol del append**, no un campo concreto.

---

## 2. Formato real del stream `S`

Autoridad: **NK11.4** (kernel:3753-3845), no la SPEC histórica.

```
 6. cada línea parsea a un OBJETO JSON (dict)
      · tipo es una cadena no vacía                 # -> REGISTRO_SIN_TIPO
      · tipo ∈ {sesion, user, assistant, tool_call, tool_result}   # -> TIPO_DESCONOCIDO
      · la FORMA POR TIPO casa (tabla abajo)        # -> FORMA_REGISTRO
```

**Forma por tipo** (kernel:3813-3818, tabla literal):

| `tipo` | campos exigidos |
|---|---|
| `sesion` | `campaña_id: str` (no vacío); `timestamp: str` |
| `user`, `assistant` | `content: str` |
| `tool_call` | `nombre_api: str` no vacío; `argumentos: object` |
| `tool_result` | `nombre_api: str` no vacío; `ok: bool`; `resultado: object` |

**Renderizador canónico** (NK1.6, kernel:839-845): «un renderer por stream, puro, y el mismo para probar y para escribir … la prueba tiene que ser **byte-idéntica** a lo que el dueño escribe»:

| stream | dueño real | forma real |
|---|---|---|
| `S` | `Sesion` | `json.dumps(registro, ensure_ascii=False) + "\n"` |

Corroborado en el árbol real: `persistencia/sesion.py:367-381` escribe exactamente `{"tipo": "user"|"assistant"|"tool_call"|"tool_result", …}` mediante `json.dumps(…, ensure_ascii=False) + "\n"`.

**Conclusión §2**: el **rol del append ES el campo `tipo`** del registro, con vocabulario **cerrado** (`user`, `assistant`, `tool_call`, `tool_result`) fijado por el kernel. No es `role`; no se inventa vocabulario: se usa el vocabulario del kernel y del producto.

---

## 3. Datos completos de un APPEND W1b

`PruebaAppendReplayable` (NK1.6, `unidad.py:534-556`) — FORMA A, la única legal para `Sesion` (§17):

```
PruebaAppendReplayable := {
  artefacto:             str,   # "sesiones/<sid>.jsonl"
  offset_inicial:        int,
  bytes_len:             int,
  payload_sha256:        str,
  offset_final_esperado: int,
  bytes_canonicos_hex:   str,   # <-- LOS BYTES EXACTOS DEL APPEND (rol incluido)
}
```

Y el sobre (NK1.7, `unidad.py:592-633`):

```
replay_envelope := {
  modo_replay: "REPLAYABLE",
  dueño_escritor: {writer_family: "Sesion", schema_version: int},
  effect_kind, transition_kind, clase: "APPEND_BACKED",
  campaña_id, turno_tx_id, identidad,
  target_logico, target_fisico: "sesiones/<sid>.jsonl",
  argumentos_normalizados,
  evento_id: null,
  payload_destino: bytes_hex | null,        # == prueba.bytes_canonicos_hex
  after_state_esperado: AfterStateSessionPrefix | null,
}
```

**Igualdad normativa dura** (NK12.2 f.3-bis, kernel:4118-4123; NK1.5-ter, kernel:758-760):

```
replay_envelope.payload_destino == prueba.bytes_canonicos_hex
prueba.offset_final_esperado   == prueba.offset_inicial + prueba.bytes_len
prueba.bytes_len               == len(bytes(prueba.bytes_canonicos_hex))
prueba.payload_sha256          == sha256(bytes(prueba.bytes_canonicos_hex))
```

Es decir: **el append esperado transporta sus BYTES completos dentro de `U`**, y dos campos (`payload_destino`, `bytes_canonicos_hex`) que el kernel obliga a coincidir.

---

## 4. Replay envelope

Preguntas del encargo, contestadas con el kernel:

1. **¿Contiene exactamente los bytes de A?** Sí: `payload_destino == prueba.bytes_canonicos_hex` (NK1.5-ter tabla, kernel:758-760). Dos descripciones del **mismo** payload, obligadas a coincidir.
2. **¿Está ligado inequívocamente al efecto?** Sí: `replay_envelope.identidad == dueño.id` (f.4-bis), `target_fisico == prueba.artefacto` (f.3-bis), `clase` idéntica, `campaña_id`/`turno_tx_id` == `U`.
3. **¿Es obligatorio para APPEND replayable?** Sí: `replay_envelope == null ⇒ INVALID SIEMPRE` (h, kernel:4207-4210) y `APPEND_BACKED`/`REPLAYABLE` exige `payload_destino` + `after_state_esperado` (NK1.7-bis tabla, kernel:933-940).
4. **¿Puede contener bytes arbitrarios no conformes con el stream de sesión?** **No en una `U` válida.** El kernel exige (NK11.4) que todo registro de `S` tenga `tipo ∈ {sesion,user,assistant,tool_call,tool_result}` con forma por tipo; y el renderer de `S` es `json.dumps(registro, ensure_ascii=False)+"\n"` (NK1.6). Unos bytes que no sean un registro conforme **no son** los bytes que el dueño escribiría.
5. **¿Tiene validación estructural previa?** El schema W1b valida las igualdades por construcción de `PruebaAppendReplayable` (`offset_final`, y NK12.2 comprueba `bytes_len`/`sha256`/`hex`); la conformidad de forma del **registro** la fija el kernel en NK11.4 (pregunta A). El parser canónico **ya existe** en el producto (§14).

**Conclusión §4**: el sobre no es opaco; contiene los bytes exactos del append, ligados al efecto, y su contenido está normativamente restringido al formato de sesión.

---

## 5. Expected-after binding (rol ↔ after_state del MISMO efecto)

Hay que demostrar que el rol derivado está ligado al **mismo** efecto cuyo `after_state` se evalúa. Se demuestra:

**Cadena normativa completa.**

```
prefix (frontera predecesora F)
      + append A  (= prueba.bytes_canonicos_hex)
      → after_state esperado
```

1. `after_state_esperado` de un `Sesion` es `AfterStateSessionPrefix` con `discriminator = "SESSION_PREFIX"` y `frontera_esperada: SessionFrontier = {byte_offset, prefix_sha256, …}` (NK1.7-bis tabla, kernel:901; `unidad.py:270-284`).
2. La frontera del fold avanza **sumando el append del propio efecto**: `nuevo_offset = prueba.offset_final_esperado` y `nuevo_offset == prueba.offset_inicial + prueba.bytes_len` (NK1.6 igualdades por construcción; implementado en `fronteras.py:frontier_objetivo_esperado`).
3. La huella sellada se toma del `after_state_esperado` **de ESE efecto** (`fronteras.py:_huella_sellada`), y `bytes_objetivo` sólo **corrobora** (recomputa `sha256(bytes[:nuevo_offset])` y exige coincidencia, fail-closed).
4. Por tanto `after_state_esperado.frontera_esperada.prefix_sha256 == sha256(prefix + A)`, donde `A = prueba.bytes_canonicos_hex` **del mismo efecto**.
5. Y por §2, `A` contiene `tipo = <rol>` como campo obligatorio del registro.

**Sí hay evidencia normativa suficiente sin nuevo campo:** el objeto que se hashea incluye los bytes `A`; `A` incluye el rol; el hash está sellado en el `after_state_esperado` del mismo efecto. El rol de `A` es, por construcción, el rol del efecto cuyo `after_state` se evalúa. **Demostrado, no refutado.**

Nota exigida por el encargo: esto **no** es leer el filesystem. `bytes_canonicos_hex` son los **bytes esperados sellados dentro de `U`**. Interpretarlos en W3 es **lógica pura**; W2b sigue siendo autoridad sobre los bytes físicamente observados.

---

## 6. Dónde vive o no vive el rol

| localización | ¿porta rol? | evidencia |
|---|---|---|
| `AfterStateSessionPrefix` | **no** (campo estructurado) | `unidad.py:270-284`: sólo `frontera_esperada` |
| `ReplayEnvelope.payload_destino` | **sí indirectamente** (bytes del registro → `tipo`) | NK1.5-ter: `== bytes_canonicos_hex` |
| `PruebaAppendReplayable.bytes_canonicos_hex` | **sí indirectamente** | NK1.6 / NK11.4 forma por tipo |
| `ReplayEnvelope.dueño_escritor.writer_family == "Sesion"` | **no el rol**, pero identifica la **familia** cuyo vocabulario de `tipo` ES el rol | NK1.7-bis |
| `ReplayEnvelope.transition_kind` | **no** (cadena libre, ver §11) | NK1.7: `transition_kind: str` |
| `ReplayEnvelope.target_fisico` / `prueba.artefacto` | **no** (dice «es `S`», no qué rol) | NK1.5-ter |
| `Operacion.nombre` / `Suboperacion.nombre` | **no** (texto libre, diagnóstico) | NK1.8/NK1.9 |
| `effect_kind` | **no** | vocabulario `operacion|transicion_*` |

**Síntesis**: el rol no vive en un campo `rol`, pero **sí vive en `U`**, en los bytes del append, que el kernel obliga a persistir exactos, completos y conformes al formato de sesión.

---

## 7. Comparación U1/U2 completa (los dos testigos del HARD STOP)

Los testigos están en `tests/test_validar_u.py:396-472`. Su `_firma` compara **sólo**:

```
clase, estado, effect_seq, effect_kind, target_fisico, after_state.discriminator, prueba.artefacto
```

**Excluye deliberadamente** `prueba.bytes_canonicos_hex` (y `payload_destino`, `bytes_len`, `payload_sha256`, `offset_final_esperado`), que **son campos W1b**. La afirmación «idénticas en todos los campos observables» es, por tanto, **falsa por construcción de la firma**.

Comparación **completa** de W1b (la que el encargo exige):

| campo W1b | U1 (`user`+`assistant`) | U2 (`user`+`user`) | ¿igual? |
|---|---|---|---|
| `clase` (efecto 1) | `APPEND_BACKED` | `APPEND_BACKED` | sí |
| `estado` (1) | `APPLIED` | `APPLIED` | sí |
| `effect_seq` (1) | `1` | `1` | sí |
| `prueba.artefacto` (1) | `RUTA_S` | `RUTA_S` | sí |
| `prueba.offset_inicial` (1) | `20` | `20` | sí |
| **`prueba.bytes_len` (1)** | `len(b'{"tipo":"assistant"}\n')` | `len(b'{"tipo":"user"}\n')` | **distinto** |
| **`prueba.payload_sha256` (1)** | `sha256(assistant)` | `sha256(user)` | **distinto** |
| **`prueba.bytes_canonicos_hex` (1)** | `7b227469706f…617373697374616e74227d0a` | `7b227469706f…2275736572227d0a` | **distinto** |
| **`replay_envelope.payload_destino` (1)** | bytes de `assistant` | bytes de `user` | **distinto** |
| `after_state_esperado.discriminator` | `SESSION_PREFIX` | `SESSION_PREFIX` | sí |
| `after_state_esperado.frontera_esperada.byte_offset` | `total` | `total` | sí (`user`/`assistant` miden distinto… ver nota) |
| `after_state_esperado.frontera_esperada.prefix_sha256` | `sha256(prefijo)` | `sha256(prefijo)` | igual en el fixture (huella sintética `b"\x00"*offset`) |
| `dueño_escritor.writer_family` | `Sesion` | `Sesion` | sí |
| `transition_kind` | (libre) | (libre) | sí |

**Resultado §7**: **U1 ≠ U2 como valores W1b completos.** Difieren en `bytes_canonicos_hex`, `payload_destino`, `payload_sha256` y `bytes_len` del efecto de cierre. La «contradicción de schema» **no está demostrada**: se apoyaba en una firma que omitía campos presentes.

*Nota del fixture*: en `_u()` los testigos calculan `total` sumando las longitudes de ambos segmentos, así que `byte_offset` coincide sólo si ambos registros miden igual. `{"tipo":"user"}\n` y `{"tipo":"assistant"}\n` miden **distinto**, luego incluso la firma reducida «correcta» los distinguiría por `after_state.frontera_esperada.byte_offset` una vez que la frontera dejara de ser sintética. El fixture actual esconde la diferencia usando una huella y un prefijo artificiales; con bytes reales la distinción es aún más evidente.

---

## 8. Observational equivalence (formalización)

Dos `U` son **observacionalmente equivalentes** para el kernel solo si **todos** los datos normativos disponibles en W1b coinciden **y** el kernel exige el mismo veredicto.

Formalmente:

```
obs_eq(U1, U2) ⟺ ∀ campo f normativo en W1b :  f(U1) == f(U2)
CONTRADICCIÓN REAL ⟺ ∃ U1,U2 : ¬obs_eq_vacuo(U1,U2) ∧ kernel(U1) ≠ kernel(U2) ∧ obs_eq(U1,U2)
```

La afirmación del HARD STOP exige `obs_eq(U1,U2)` con U1 canónica y U2 no canónica. **Se refuta** porque:

- `bytes_canonicos_hex` es un campo W1b **normativo** (NK1.6, obligatorio en FORMA A);
- difiere entre U1 y U2 (§7);
- su contenido está normativamente restringido al formato de sesión (NK11.4), y el `tipo` distingue el rol.

Por tanto `¬obs_eq(U1,U2)`: el kernel **puede** distinguirlas con datos presentes, luego **no** hay contradicción. La distinción es **normativa** (bytes gobernados por el kernel), no «cualquier bytes arbitrarios».

**Observación sobre la dirección de la carga de la prueba**: la contradicción W1b sería real si existieran U1/U2 con rol distinto e **idénticos bytes**. Pero dos `U` con bytes idénticos tendrían el **mismo** rol (el rol está *en* los bytes), luego no hay par con rol distinto y bytes iguales. La contradicción es **inexpresable** por construcción.

---

## 9. Caso NORMAL

e-ter + NK3-ter (fila `NORMAL`): `COMPLETA` exige `S.assistant` inscrito; efecto(s) obligatorio(s) `S.user` + `S.assistant`.

Reconocimiento por dato W1b (sin proxies cuantitativos):

| requisito | dato W1b que lo reconoce |
|---|---|
| el efecto es un append sobre `S` | `efecto.clase == "APPEND_BACKED"` ∧ `prueba.artefacto == "sesiones/<sid>.jsonl"` ∧ `sobre.target_fisico == prueba.artefacto` |
| es del rol `assistant` | `tipo(prueba.bytes_canonicos_hex) == "assistant"` |
| es `APPLIED` | `efecto.estado == "APPLIED"` |
| el after_state corresponde a ese mismo append | `sobre.after_state_esperado.discriminator == "SESSION_PREFIX"` ∧ `frontera_esperada.byte_offset == prueba.offset_final_esperado` ∧ `prefix_sha256 == sha256(prefix + bytes)` |
| es la familia canónica de `S` | `sobre.dueño_escritor.writer_family == "Sesion"` |

El proxy retirado «≥2 APPEND sobre `S`» se sustituye por «existe un efecto APPEND sobre `S` cuyo registro tiene `tipo == "assistant"`». Es una comprobación de **forma observable** (e-ter lo pide así), no una heurística de cardinalidad.

---

## 10. Caso TOOL

e-ter + NK3-ter (fila `TOOL`): cierre por persistir `S.tool_result`; requisitos `S.tool_call` (PREPARANDO→TOOL_PLAN) y `S.tool_result` (cierre).

| requisito | dato W1b |
|---|---|
| `S.tool_call` inscrito | `clase == "APPEND_BACKED"` ∧ `artefacto == S` ∧ `tipo(bytes) == "tool_call"` |
| `tool_result` inscrito (cierre) | `clase == "APPEND_BACKED"` ∧ `artefacto == S` ∧ `tipo(bytes) == "tool_result"` |
| el plan liga call↔result | `ToolInvocationPlan.append_tool_call` / `append_tool_result`, `tool_result_effect_seq`, e `invocation_id` (NK4.7-bis) |
| identidad durable de la invocación | `LLMToolBatch.invocaciones[].invocation_id` == `uuid5(NAMESPACE_R1_05, ...)` (f-quater) |

**No se infiere por cantidad de APPEND.** Un `TOOL` con `COMPLETA` y sin `tipo == "tool_result"` ⇒ efecto de cierre ausente ⇒ `INVALID`. Un `TOOL` con dos `user` (bytes distintos) ⇒ sin `tool_result` ⇒ fail-closed.

---

## 11. `transition_kind`

`transition_kind: CadenaNoVacia` (`unidad.py:604`); el kernel lo define como `str` — «el nombre del hecho (p. ej. `"escena.transicionar"`» (NK1.7, kernel:861). **No** hay vocabulario cerrado ni tabla para él, y **no** obliga a un valor por rol.

**Decisión**: `transition_kind` **NO** se usa como discriminador de rol. Es cadena libre; como autoridad sería insuficiente y falsificable. Se cita sólo como diagnóstico. (El HARD STOP acierta en este punto; se conserva.)

---

## 12. `writer` / `owner`

- `dueño_escritor` es `DueñoEscritor` TIPADO con `writer_family` de vocabulario **cerrado** (NK1.7, G-10). Para `S` la familia única es `Sesion` (NK1.7-bis, kernel:901).
- **`writer_family == "Sesion"` NO equivale a `assistant`.** Esa familia escribe los **cuatro** roles (`user`/`assistant`/`tool_call`/`tool_result`, NK1.7-bis literal). Luego `writer` **no basta** para el rol.
- `identidad` (`op_id`/`subop_id`) sólo ata el efecto a su dueño (f.4-bis), no dice rol.
- `target_fisico`/`artefacto` dice «es `S`», no qué rol.

**Decisión**: `writer_family` se usa sólo para confirmar que los bytes son del renderer canónico de `S`; el **rol exacto** exige leer el `tipo` de los bytes (§9/§10), no el writer.

---

## 13. `operation` / `suboperation`

En W1b, `Operacion.nombre` y `Suboperacion.nombre` son `CadenaNoVacia` — **texto libre** (`unidad.py:786,797`). El kernel **no** les asigna vocabulario de rol; su taxonomía de operaciones (NK1.8) es contenedora-pura vs dueña-de-efecto, no `user/assistant/tool_call/tool_result`. **No** son autoridad de rol.

Análogamente, `effect_kind ∈ {operacion, transicion_de_dominio, transicion_de_escena}` (vocabulario cerrado) no distingue roles de sesión.

---

## 14. Posibilidad de derivar el rol desde los bytes

**Sí.** Cadena completa, toda dentro de `U`:

```
efecto.clase == "APPEND_BACKED"
  ∧ efectivo sobre S  (prueba.artefacto == sobre.target_fisico)
  ∧ prueba es PruebaAppendReplayable (FORMA A)
  ∧ replay_envelope.modo_replay == "REPLAYABLE"
  ∧ dueño_escritor.writer_family == "Sesion"
  ∧ bytes := bytes.fromhex(prueba.bytes_canonicos_hex)
  ∧ bytes == bytes.fromhex(replay_envelope.payload_destino)
  ∧ registro := parsear la ÚNICA línea de `bytes` como objeto JSON (renderer de `S`)
  ∧ rol := registro["tipo"]  ∈ {user, assistant, tool_call, tool_result}
  ∧ after_state_esperado.discriminator == "SESSION_PREFIX"
  ∧ after_state_esperado.frontera_esperada.byte_offset == prueba.offset_final_esperado
```

Cada eslabón está respaldado por cláusula: NK1.5 (clase), NK1.5-ter (binding), NK1.6 (FORMA A + renderer), NK1.7-bis (`Sesion`), NK11.4 (forma por tipo), NK7.4/NK1.5-quater (binding rol↔after_state).

**Vocabulario exacto**: `user`, `assistant`, `tool_call`, `tool_result` — los términos del kernel NK1.7-bis y NK11.4, y los del producto (`persistencia/sesion.py`). **No se inventa vocabulario.**

---

## 15. Pureza de la derivación

- No lee disco: opera sobre `bytes_canonicos_hex` / `payload_destino` sellados **en `U`**.
- Es determinista (mismos bytes ⇒ mismo rol).
- No usa `longitud_fisica` ni cardinalidades.
- W2b sigue siendo autoridad sobre los bytes **físicamente** observados; esta derivación es sobre los bytes **esperados** sellados.

**Contrato de parser (NO ad-hoc).** No se propone `json.loads(bytes)["role"]`. El producto **ya tiene** el contrato estructurado:

- `validacion_estricta.TIPOS_SESION` (vocabulario cerrado),
- `validacion_estricta._forma_registro_valida` (forma por tipo),
- `ResultadoValidacionS` con veredictos cerrados (`REGISTRO_SIN_TIPO`, `TIPO_DESCONOCIDO`, `FORMA_REGISTRO`, `LINEA_VACIA`, `NO_OBJETO`, `NO_UTF8`, `TRUNCADO_SIN_NL`).

El helper puro mínimo de W3 debe **reutilizar ese contrato** (extraer/refactorizar la función de forma-por-tipo a un punto reutilizable, o replicar exactamente su tabla), **no** reimplementar un parser paralelo.

Comportamiento ante bytes no válidos o rol no reconocible:

```
rol_append_esperado(efecto) -> Rol | ERROR
  · no APPEND_BACKED                -> ERROR (no aplica)
  · FORMA B (residuo)               -> ERROR (no hay bytes; ver §17)
  · bytes no decodifican UTF-8      -> ERROR
  · ≠1 línea terminada en "\n"      -> ERROR
  · no objeto JSON / sin `tipo`     -> ERROR
  · `tipo` fuera de {user,assistant,tool_call,tool_result} -> ERROR
  · `tipo == "sesion"` (cabecera)   -> ERROR (no es un append de rol)
  · forma por tipo no casa          -> ERROR
  · payload_destino != bytes_canonicos_hex -> ERROR (binding roto)
  · FAIL CLOSED en todos los ERROR (e-ter ⇒ INVALID, nunca APPLIED/salida)
```

---

## 16. Resultado A — RESOLVIBLE EN W3

**RESOLVIBLE EN W3 SIN CAMBIAR W1b.**

1. **Fuente normativa del rol**: campo `tipo` del registro de sesión, dentro de `prueba.bytes_canonicos_hex` (== `replay_envelope.payload_destino`); vocabulario cerrado por NK11.4; rol obligatoriamente ligado al efecto por `after_state_esperado` (NK1.5-quater/NK7.4).
2. **Helper puro mínimo** (nombre a decidir por PLAN): concepto `rol_append_esperado(efecto) -> Rol | ERROR`.
3. **Parser/schema**: reutilizar el contrato canónico de `estado/validacion_estricta.py` (`TIPOS_SESION`, `_forma_registro_valida`), no un parser ad-hoc. Puede requerir extraer esas piezas a un punto compartido (refactor mínimo, sin cambiar semántica).
4. **Vínculo replay bytes ↔ after_state**: `after_state_esperado` es `SESSION_PREFIX` sobre `prefix + A`, con `A = bytes_canonicos_hex` del mismo efecto (`fronteras.py:frontier_objetivo_esperado`/`_huella_sellada`).
5. **Fail-closed** ante bytes no válidos o rol no reconocible (§15).
6. **Modificación mínima de e-ter** (en `validador_u.py:_validar_cierre_observable`):
   - `NORMAL` con `COMPLETA`: exigir la existencia de un efecto `APPLIED`, `APPEND_BACKED` REPLAYABLE sobre `S`, con `rol_append_esperado(e) == "assistant"`. (No exigir `user` en el mismo test; `user` es obligatorio por NK3-ter pero su verificación de cierre es la de `assistant` según e-ter. Opcional: exigir `user` también si el PLAN lo pide.)
   - `TOOL` con `COMPLETA`: exigir un efecto `APPLIED`, `APPEND_BACKED` REPLAYABLE sobre `S`, con `rol_append_esperado(e) == "tool_result"`.
   - Se **mantiene** la retirada del proxy «≥2 APPEND sobre `S`».
7. **Tests necesarios**:
   - NORMAL: `user`+`assistant` COMPLETA ⇒ `CLASE_A`/`CLASE_B` ok;
   - NORMAL: `user`+`user` COMPLETA ⇒ `INVALID` (falta `assistant`);
   - NORMAL: `assistant`+`assistant` COMPLETA ⇒ `INVALID` (falta… el cierre es `assistant`, así que **este caso SÍ cumpliría el cierre por rol**; si el PLAN quiere exigir `user`, el test de `assistant`+`assistant` debe fallar por falta de `user`, NO por falta de `assistant` — ver *Nota* abajo);
   - TOOL: formas canónicas exactas `tool_call`+`tool_result` COMPLETA ⇒ ok;
   - TOOL near-miss: `tool_call`+`tool_call`, `tool_call`+`user`, `tool_call`+`assistant` COMPLETA ⇒ `INVALID`;
   - bytes no conformes / `tipo` desconocido / `tipo == "sesion"` ⇒ `INVALID` (fail-closed);
   - FORMA B (residuo) sobre `S` ⇒ `INVALID` (no demuestra rol; además NK1.11-bis la prohíbe para `Sesion`).
   - **NO tocar W1b.**

> **Nota sobre `assistant`+`assistant`.** El encargo enumera «assistant+assistant → no COMPLETA» como test NORMAL. Con la lectura literal de e-ter (que sólo exige `S.assistant`), `assistant`+`assistant` **sí** cumple el cierre por rol. Si se quiere que ese caso falle, debe hacerse por otra cláusula (p. ej. exigir también `S.user`, o por `ToolInvocationPlan`), no inventando una restricción de rol que e-ter no impone. Este punto es una **decisión de alcance del PLAN**, no una contradicción de schema; se señala para que no se implemente a ciegas.

---

## 17. Migration impact

**NO migration required.**

Verificado empíricamente (no asumido):

- `0` writers productivos de `TurnoPendiente`: `grep` sobre `src/` de `serializar_turno_pendiente` sólo encuentra la **definición** en `esquemas/unidad.py:926`; ningún consumidor.
- `crear_pending_durable_exclusivo` / `actualizar_pending_atomico_durable` (W2a) **no tienen invocador** en `src/` fuera de su definición (`estado/io.py`).
- `0` coordinators R1-05: el PLAN sitúa el coordinador en **W4** («Ficheros previstos … `coordinador.py` (nuevo)»), no implementado.
- El histórico confirma el estado: HEAD `fd08127`; W3 (validador) aún no está commiteado como wave cerrada; W4 no existe.

Como W1b **nunca se publicó productivamente**, no hay ficheros `U` persistidos que migrar. No se requiere `scripts/migraciones/00X_*`.

---

## 18. W1b impact

**Ninguno por esta adjudicación.** No se cambia `unidad.py`, ni sus tests, ni factories, ni `serializar_turno_pendiente`, ni lossless roundtrip, ni canonical variants.

Se registran dos observaciones **ajenas al rol** (no bloquean F-W3-03; no requieren acción aquí):

1. El schema `ReplayEnvelope` **no** exige hoy `after_state_esperado != null` para `APPEND_BACKED`/`REPLAYABLE`, aunque NK1.7-bis sí lo obliga. La omisión no impide derivar el rol (si falta, e-ter falla cerrado), pero es una laxitud de W1b.
2. `Operacion`/`Suboperacion` no validan `efecto.replay_envelope.identidad` en el constructor (lo comprueba `validar_U` f.4-bis); consistente con NK12.2 («`validar_U` sólo lo comprueba, nunca lo repara»).

Ninguna de las dos exige enmienda de W1b para cerrar F-W3-03.

---

## 19. W3 impact

**Sólo W3 cambia, y es un cambio puro y local.** Archivos:

- `src/dm_agent/estado/validador_u.py`: sustituir el HARD STOP de `_validar_cierre_observable` por la comprobación de rol vía `bytes_canonicos_hex` (§9/§10/§16); retirar el bloque «HARD STOP / no implementada» y su comentario.
- (preferible) un helper puro de rol en `estado/` que reutilice `TIPOS_SESION`/`_forma_registro_valida` de `estado/validacion_estricta.py`; si se reutiliza sin refactor, importar la tabla; si se refactoriza, extraer la función de forma-por-tipo a un punto compartido **sin cambiar semántica** (y mantener sus tests).
- `tests/test_validar_u.py`: **borrar** (no `xfail`) `test_eter_normal_tool_rol_no_decidible_documentado` y sustituirlo por los tests de §16.
- Doc: actualizar `MAPA-NORMATIVO-W3.md` / notas internas que citen el HARD STOP.

Tests: `pytest -q`, `ruff check .`, `mypy src/dm_agent`.

---

## 20. Veredicto

**F-W3-03 RESOLVIBLE EN W3 SIN CAMBIAR W1b**
