# MAPA NORMATIVO W6 — R1-05 (S / N / E / CREATE producers)

> HEAD de partida: `605301d08c7f12096d80e17af188639856093f95`
> Baseline: `pytest -q` → 2688 passed.
> Autoridad: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (kernel) y
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W6 (PLAN).
> SPEC histórica NO normativa.

## 0. Extracción literal (W6)

**Objetivo (PLAN §W6).** Adaptar los writers reales de `S`, `N` y `E` a la disciplina de producer:
INTENT durable con bytes sellados **antes** del efecto, renderer del dueño real, publicación
`APPLIED`+frontera (coherente, W4), y `CREATE_BACKED` de sesión. Sin cambios de comportamiento de
producto.

**Ficheros previstos (PLAN §W6).**
- `src/dm_agent/persistencia/sesion.py` (ampliar).
- `src/dm_agent/memoria/narrativa.py` (ampliar).
- `src/dm_agent/estado/coordinador.py` (ampliar).
- `src/dm_agent/estado/eventos.py` (ampliar).

**Tests previstos (PLAN §W6).**
- `tests/test_producer_sesion.py`
- `tests/test_producer_narrativa.py`
- `tests/test_producer_evento.py`
- `tests/test_producer_create.py`
- `tests/test_producer_crash.py` (harness externo W0b, sin `subprocess` directo)

**Invariantes kernel implementadas.** NK4 (producers de operación), NK6.2, NK7.3, NK8.4
(`CONTROL_NUEVA`/`TOOL` apéndices), NK11.4-ter, N1, N2, N9, N16, N20.

**Ventanas de crash introducidas.** Filas APPEND/CREATE de NK14. Recovery en la misma wave:
clasificadores W3 + `recover_effect` W4.

**Boundaries W6→W7/W8/W9/W10/W11.**
- W7: `LLMToolBatch`/`ToolInvocationPlan`/planning (NO en W6).
- W8a: FASE 0 completa. W8b: capability gate/registry exposure.
- W9: main loop NORMAL. W10: `bitacora.md` projection. W11: startup/bootstrap recovery.
- W6 NO registra `turno.confirmar`, NO activa tools productivamente, NO toca el bucle.

## 1. Tabla productor → efecto (PASO 0)

| productor | artifact target | EffectClass | replay mode | proof | bytes/payload canónicos | after_state esperado | preparación W4 usada | primitive física | classifier W3 | recovery/replay | test |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `S.user` | `sesiones/<sid>.jsonl` | `APPEND_BACKED` | `REPLAYABLE` | `PruebaAppendReplayable` | `json.dumps({"tipo":"user","content":C,"timestamp":TS}, ensure_ascii=False)+"\n"` | `AfterStateSessionPrefix` (offset=ini+len(A), sha256(prefijo+A)) | `preparar_operacion_efecto` (nivel operación) | `Sesion.escribir_bytes_exactos(A)` | `clasificar_append`+`atribuir_tail` | `recover_effect` (APPLIED/NOT_APPLIED/residuo) | `test_producer_sesion.py` |
| `S.assistant` | íd. | `APPEND_BACKED` | `REPLAYABLE` | íd. | `{"tipo":"assistant","content":C,"timestamp":TS}` | íd. | íd. | íd. | íd. | íd. | íd. |
| `S.tool_call` | íd. | `APPEND_BACKED` | `REPLAYABLE` | íd. | `{"tipo":"tool_call","nombre_api":N,"argumentos":{...},"timestamp":TS}` | íd. | íd. | íd. | íd. | íd. | íd. |
| `S.tool_result` | íd. | `APPEND_BACKED` | `REPLAYABLE` | íd. | `{"tipo":"tool_result","nombre_api":N,"ok":B,"resultado":{...},"timestamp":TS}` | íd. | íd. | íd. | íd. | íd. | íd. |
| `N` | `campañas/<c>/narrativa/entradas.jsonl` | `APPEND_BACKED` | `REPLAYABLE` | `PruebaAppendReplayable` | `entrada.model_dump_json()+"\n"` | `AfterStateNarrativaPrefix` | `preparar_operacion_efecto` | `GestorMemoriaNarrativa.escribir_bytes_entrada` | `clasificar_append`+`atribuir_tail` | `recover_effect` | `test_producer_narrativa.py` |
| `E` general | `campañas/<c>/eventos.jsonl` | `EVENT_BACKED` | `REPLAYABLE` | `PruebaEvento` | `evento.model_dump_json()+"\n"` por cada evento | `AfterStateEventSet` | `preparar_suboperacion` (+contenedora) | `RegistroEventosEstado.escribir_bytes_evento` | `clasificar_prueba_evento` | `recover_effect` | `test_producer_evento.py` |
| `CREATE` | `sesiones/<sid>.jsonl` (creación) | `CREATE_BACKED` | `REPLAYABLE` | `PruebaCreate` | cabecera exacta `{"tipo":"sesion","campaña_id":C,"timestamp":TS}\n` | `AfterStateCreatedArtifact` | `preparar_operacion_efecto` | `Sesion.crear_estricta` (`O_EXCL`, fsync) | `clasificar_create` | `recover_effect` | `test_producer_create.py` |

**Familias de writer (vocabulario CERRADO, NK1.7-bis).**
`Sesion` (S), `GestorMemoriaNarrativa.registrar_entrada` (N), `RegistroEventosEstado` (E),
`crear_sesion_estricta` (CREATE). Dispatch por familia cerrado; desconocida ⇒ fail-closed.

## 2. Intent antes del efecto

Orden obligatorio por productor: construir intent (efecto completo, prueba, sobre, bytes) → publicar
`U` `INTENT` durable **una** escritura atómica (W4 `preparar_*`) → **sólo entonces** ejecutar el
efecto físico exacto. Crash antes de la publicación ⇒ efecto ausente. Crash tras la publicación y
antes del efecto ⇒ `NOT_APPLIED` (replayable). Crash tras el efecto y antes de `APPLIED` ⇒ recovery
re-adjudica `APPLIED` sin repetir.

## 3. Bytes canónicos

- **S**: `json.dumps(registro, ensure_ascii=False) + "\n"` (renderer histórico de `Sesion._append`).
  El `timestamp` se sella explícito; el orden de claves replica el writer real (`tipo`, campos,
  `timestamp`).
- **N**: `entrada.model_dump_json() + "\n"` (renderer de `GestorMemoriaNarrativa.registrar_entrada`).
- **E**: `evento.model_dump_json() + "\n"` (renderer de `_append_linea_duradera`).
- **CREATE**: cabecera idéntica a `Sesion.crear`: `json.dumps({"tipo":"sesion","campaña_id":…,
  "timestamp":…}, ensure_ascii=False) + "\n"`. **La cabecera real NO porta `sesion_id`** (NK11.4-ter).

Regla dura: `payload_destino == bytes_canonicos_hex == bytes realmente escritos` (una sola
serialización; `escribir_bytes_exactos` no re-serializa).

## 4. after_state esperado

Sellado **antes** del efecto (nunca tras el write):
- S: `AfterStateSessionPrefix.frontera_esperada = {byte_offset = ini+len(A), prefix_sha256 = sha256(prefijo+A)}`.
- N: `AfterStateNarrativaPrefix` íd. sobre N.
- E: `AfterStateEventSet.eventos_esperados`.
- CREATE: `AfterStateCreatedArtifact` (ruta, id_esperado, sha256, cabecera_hex).

## 5. Effect_seq / CURRENT W4

`effect_seq := U.effects_enrolled` en el instante del productor (W4 lo calcula; W6 **no** lo
recalcula). Sobre `CURRENT` durable: la publicación `APPLIED` re-verifica el durable
(`_cargar_actual_exigiendo`); un snapshot stale ⇒ `ErrorUnidadDesincronizada`, sin lost update. La
reentrancia durante el efecto se detecta al publicar.

## 6. Return value no es autoridad

`ejecutar_efecto` no decide `APPLIED`. Tras ejecutar, `publicar_efecto` **re-observa** con W2b/W3 y
sólo publica si el clasificador da `APPLIED`. El retorno del writer nunca decide.

## 7. Recovery / replay

`RECOVER_EFFECT` (W4, NK6.1) adjudica **primero**; `NOT_APPLIED` + `REPLAYABLE` ejecuta
`replay_envelope` por el **mismo** productor físico (`ejecutar_efecto_fisico`) y re-adjudica.
`EjecutorReplayReal` = adaptador que dispatcha al mismo productor. APPLIED ⇒ no replay. UNDECIDABLE
⇒ fail-closed.

## 8. CREATE semantics (NK11.4-ter)

- target ausente ⇒ `NOT_APPLIED` (estado esperado) ⇒ replay de la creación.
- target existe ∧ bytes == `cabecera_bytes_hex` ∧ sha256 == `contenido_sha256` ⇒ `APPLIED`.
- target existe parcial/truncado ⇒ `UNDECIDABLE`.
- target existe divergente / colisión / otra campaña ⇒ `INTEGRITY_ERROR`/`UNDECIDABLE` (fail-closed).
- **Nunca** overwrite, nunca reopen. `O_EXCL`.
- Path binding exacto (`ArtifactRef`), sin basename/cwd. Campaign binding por cabecera. Identidad
  por `stem(ruta)`, no por cabecera.

## 9. Boundaries

- **commit event W5**: el productor general E **rechaza** el evento canónico de commit (id
  `commit_event_id(campaña, tx)` o tipo `TIPO_COMMIT_POR_CLASE[tipo_unidad]`). `commit.py`
  /`reconciliacion.py` intactos.
- **RESIDUE104_ALLOWED_WRITERS = ∅**: todos los APPEND reales son `REPLAYABLE`; W6 no introduce
  residuo.
- **W7/W8/W9/W10/W11**: 0 activación.
