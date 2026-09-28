# VERIFICACIÓN SOL — R1-05 W6 PRODUCER / REPLAY / CRASH REVIEW

> HEAD: `605301d08c7f12096d80e17af188639856093f95` (0 tracked mods fuera de W6).
> Baseline: `pytest -q` → **2757 passed** (focales W6: 69).
> Revisión **sin editar** producto ni tests. Probes en `/tmp/w6_*.py` (fuera del repo).
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` + PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W6.

## 1. Raw verdict

**ROJO — NO APROBADO.** 1 Critical, 1 Moderate, 3 Minor, 1 falso positivo.
El W6 está bien encaminado (INTENT durable, bytes exactos, replay compartido,
CREATE exclusivo, commit C reservado), pero **el productor APPEND no puede completar
el ciclo canónico de DOS apéndices de la MISMA `U` sobre el mismo stream**
(`S.user`→`S.assistant` en NORMAL; `S.tool_call`→`S.tool_result` en TOOL): el
segundo efecto se escribe físicamente y **jamás publica `APPLIED`** porque
`atribuir_tail` (W3, congelado) itera efectos ya `APPLIED` anteriores a la frontera.

## 2. Mapa de productores (A) — verificado en código, no en el reporte

| producer | prepare API | class | family | proof | canonical payload | after_state | durable intent | physical writer | W2b/W3 | W4 publication | replay dispatch |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S.user | `CoordinadorUnidad.preparar_s_user` → `_preparar_append("S")` → `ContextoUnidad.preparar_operacion_efecto` | APPEND | Sesion | PruebaAppendReplayable | `json.dumps(reg,ensure_ascii=False)+"\n"` (`Sesion.bytes_de_registro`) | AfterStateSessionPrefix | `_publicar`→`actualizar_pending_atomico_durable` (fsync+replace+fsync dir) | `Sesion.escribir_bytes_exactos` (`_append_linea_duradera`) | `clasificar_append`+`atribuir_tail` | `publicar_efecto_aplicado`→`construir_snapshot_aplicado` | `EjecutorReplayReal`→`ejecutar_efecto_fisico` |
| S.assistant/tool_call/tool_result | íd. | APPEND | Sesion | íd. | íd. | íd. | íd. | íd. | íd. | íd. | íd. |
| N | `preparar_n` → `_preparar_append("N")` | APPEND | GestorMemoriaNarrativa.registrar_entrada | íd. | `model_dump_json()+"\n"` | AfterStateNarrativaPrefix | íd. | `escribir_bytes_entrada` | íd. | íd. | íd. |
| E | `preparar_evento` (contenedora + subop) | EVENT | RegistroEventosEstado | PruebaEvento | `model_dump_json()+"\n"` (bytes sellados en EVENT_SET) | AfterStateEventSet | íd. | `RegistroEventosEstado.escribir_bytes_evento` | `clasificar_prueba_evento` | íd. | íd. |
| CREATE | `preparar_create` | CREATE | crear_sesion_estricta | PruebaCreate | cabecera `{"tipo":"sesion","campaña_id":…,"timestamp":…}\n` | AfterStateCreatedArtifact | íd. | `Sesion.crear_estricta` (O_EXCL+fsync file+fsync dir) | `clasificar_create` | íd. | íd. |

## 3. Intent ordering (B) — instrumentado

**P9 OK**: espía sobre `Sesion.escribir_bytes_exactos` lee `turno_pendiente.json`
y confirma el efecto en `INTENT` durable **antes** de la primera mutación física.
`preparar_*` delega en `_publicar`→`actualizar_pending_atomico_durable` (fsync de
fichero + `os.replace` + `fsync_dir`). No hay ruta que ejecute antes del ack durable.
P0 (crash antes de INTENT) y P1 (INTENT sin efecto) verificados por harness en
`test_producer_crash.py` (4 streams × 4 puntos).

## 4-7. Bytes S / N / E / CREATE (D-I, BA P1-P4)

Probes `/tmp/w6_probe.py`:

- **P1 S**: `payload_destino == prueba.bytes_canonicos_hex`; físico `== CAB + A`
  (sha `9b1a842bb9ec89a9`). Renders: `json.dumps(...,ensure_ascii=False)+"\n"`,
  separadores por defecto; orden de claves fijado por el literal del productor +
  `setdefault("timestamp")` (idéntico a `Sesion._append`). No hay segunda serialización.
- **P2 N**: `model_dump_json()+"\n"`; físico `== A` (sha `34e33275c8500e34`);
  multibyte `cañón — ñandú 漢字 🎲` exacto.
- **P3 E**: físico `==` bytes sellados en `AfterStateEventSet.eventos_esperados`
  (sha `8694d1734cba75ca`), no una reserialización.
- **P4 CREATE**: físico `== PruebaCreate.cabecera_bytes_hex` (sha `8fa93da87c988232`);
  cabecera sin `sesion_id`; campaña correcta.

## 8. Deterministic serialization (J)

Probe `/tmp/w6_det.py` con `PYTHONHASHSEED∈{0,1,12345}` × `TZ∈{UTC,America/New_York}`
× `LC_ALL=C.UTF-8`: hashes de S/N/E/CREATE y de sus `after_state` **idénticos**.
No hay `uuid4`/`datetime.now`/`time.time`/`random`/`hash()` en los caminos de
payload de los productores W6 (grep del diff: 0 hits). `op_id` usa `uuid.uuid4`
sólo como identidad, no afecta bytes ni after_state.

## 9-12. Normal/Replay equivalence (K-O, BA P5-P8)

- **S** P5: `sha(normal)==sha(replay)` (`9b1a842b…`).
- **N** P6: `sha(normal)==sha(replay)` (`34e33275…`).
- **E** P7: `sha(normal)==sha(replay)` (`8694d173…`).
- **CREATE** P8: `sha(normal)==sha(replay)`.
Una sola implementación física (`ejecutar_efecto_fisico`); `EjecutorReplayReal`
es un adaptador fino (sin estado). No hay rama `writer_alt` por replay.

## 13. Writer return no authority (P)

Probe P10: writer no-op (retorna sin efecto) ⇒ `publicar_efecto` levanta
`ErrorPublicacionUnidad`; cero publicación (`test_s_publicar_sin_efecto_fisico_fail_closed`).
`publicar_efecto` **siempre** re-adjudica (`_clasificar_efecto`) antes de publicar.

## 14. Applies + throws (Q)

Probe P11 + 4 tests (`test_writer_aplica_y_lanza_*`): writer muta y lanza ⇒ pending
sigue `INTENT`; `recover_effect` clasifica `APPLIED` y **no** vuelve a ejecutar
(`llamadas==1`). S/N/E/CREATE.

## 15. Partial effects (S/T/U, BA P12)

- S parcial `k∈{1,mid,len-1}` ⇒ no `APPLIED` (`UNDECIDABLE`), publicación rechazada.
- N parcial `k∈{1,mid,len-1}` ⇒ `UNDECIDABLE`.
- E truncado/subconjunto ⇒ `UNDECIDABLE`/fail-closed (test + probe).
- CREATE parcial ⇒ `UNDECIDABLE`.
- Wrong bytes same length S/N/E ⇒ no `APPLIED`.

## 16. Duplicate append (V)

Probe P12 + test: doble ejecución ⇒ físico `prefix+A+A`; `atribuir_tail` no colapsa
en un único `APPLIED`; no se publica. (Para APPEND de la MISMA `U` con un APPLIED
previo, ver **Finding W6-C-01**.)

## 17. Event collision (W)

Mismo `id`+payload ⇒ no reescribe y clasifica por la prueba; mismo `id`+payload
distinto ⇒ `INTEGRITY_ERROR` / `EventoDivergente`; evento esperado presente en
posición no normativa (id-keyed) ⇒ `APPLIED` (el kernel no exige posición).

## 18. Commit-event reservation (X/Y)

`preparar_evento` rechaza `id == commit_event_id(campaña, tx)` y
`tipo == TIPO_COMMIT_POR_CLASE[tipo_unidad]` (probe P13a/P13b). `commit.py`,
`reconciliacion.py`, `ancla_commit.py` **no** modificados (git diff vacío). Único
emisor de `C` sigue siendo W5.

## 19. CREATE preexisting (AB/AC, BA P14/P15)

- P14: preexistente divergente ⇒ `ErrorCreacionSesion`, sin overwrite (bytes ajenos intactos).
- P15: preexistente **exacto** (mismo header/hash) ⇒ `clasificar_create` → `APPLIED`
  (content-based, NK11.4-ter); no distingue quién lo creó. Conformante con la tabla
  del kernel. La `sesion_objetivo_frontier` se materializa desde el CREATE.
- Path binding exacto: `ruta == sesiones/<id>.jsonl`, `id == stem == U.sesion_objetivo_id`,
  campaña de cabecera; cualquier desvío ⇒ `ErrorProductorUnidad` antes de sellar.
- `O_EXCL` real en `Sesion.crear_estricta` (sin rama de reapertura).

## 20. Durability S/N/E/CREATE (AE-AI)

- S/N/E: `_append_linea_duradera` (`write`+`flush`+`fsync` del fichero). Append a
  fichero existente: el kernel R0-03 usa esta misma primitiva; no exige `fsync` de
  directorio (no hay cambio de namespace). Documentado.
- CREATE: `os.open(O_CREAT|O_EXCL)` + `_escribir_todo` + `os.fsync(fd)` +
  `fsync_dir(parent)`. Durabilidad de creación completa.
- No se inventa un segundo framework de durabilidad: CREATE es la primitiva asignada
  por NK8.4 (`crear_sesion_estricta`), distinta de `crear_pending_durable_exclusivo`.

## 21. after_state (AJ/AK)

Sellado **antes** del efecto (test `test_s_after_state_sellado_antes_del_efecto`;
disco aún sin el append). Variantes correctas por familia
(SESSION_PREFIX / NARRATIVA_PREFIX / EVENT_SET / CREATED_ARTIFACT). Usa el fold
existente `frontier_objetivo_esperado` (W3), no reimplementa semántica.
**Excepción**: rama no canónica de dos apéndices pendientes (Finding W6-M-02).

## 22. Current / reentrance (AL)

`publicar_efecto()` re-lee el durable; `publicar_efecto_aplicado` re-verifica con
`_cargar_actual_exigiendo`. Probe P16 + test: snapshot `U0` stale tras una segunda
mutación ⇒ `ErrorUnidadDesincronizada`; `U1` intacta. Sin rollback físico (P17/P18:
el efecto queda; recovery decide).

## 23. Residue (AN)

`RESIDUE104_ALLOWED_WRITERS == frozenset()` intacto (grep). Ningún productor W6
declara modo residuo.

## 24. `narrativa.py` scope (AO/AP)

**SCOPE W6 CONFORME.** El PLAN W6 exige en `test_producer_narrativa.py` que
`narrativa.registrar` **rechace** `transicion_escena` (NK9.5/K1.10), y el PLAN W7
lo cita literalmente como «`herramientas/narrativa.py` (rechazo de
`transicion_escena`, **ya en W6**)». Solo puede implementarse ahí; es un guard de
entrada puro (rechaza `tipo=="transicion_escena"`), sin registry/capability/planning.
Moderate reportado **adjudicado y cerrado**.

## 25. W7/W8/W9/W11 boundaries (AV-AY)

- W7: 0 símbolos `LLMToolBatch`/`ToolInvocationPlan`/planificador en `src/` (grep).
- W8b: `turno.confirmar` sólo en W5 (schemas/ancla/commit); W6 no lo expone; el único
  cambio en `herramientas/` es el guard.
- W9: 0 call sites de productores W6 desde bucle/chat/agente.
- W11: 0 integración de arranque/recovery.

## 26. Empirical probes (BA)

`/tmp/w6_probe.py` P1-P18, `/tmp/w6_probe2.py`, `/tmp/w6_probe3.py`,
`/tmp/w6_det.py`, `/tmp/w6_chain2.py`, `/tmp/w6_chain3.py`, `/tmp/w6_rootcause.py`.
Todos OK salvo lo reportado en Findings.

## 27. Test sensitivity (AZ)

Cubren: reserialización (P1-P4), intent-after-effect (P9), normal/replay (P5-P8),
writer-return (P10/tests), applies+throws (P11), commit-C (P13), CREATE overwrite
(P14/P15), stale CURRENT (P16).
**Gap**: ningún test del repo publica **dos** APPEND de la misma `U` sobre el mismo
stream ⇒ Finding W6-M-01.

## 28. Gates (BC)

| gate | resultado |
|---|---|
| focales W6 | 69 passed |
| W1-W5 + audit | 613 passed |
| `pytest -q` | **2757 passed** |
| `ruff check src tests scripts` | All checks passed |
| `ruff format --check src tests scripts` | 247 already formatted |
| `mypy src/dm_agent` | Success (81 files) |
| `mypy scripts/r1_05/escenarios_producers_w6.py` | Success |
| `check_linea_base` | ✓ |
| `check_perfil` | ✓ |

## 29-33. Findings

### W6-C-01 — CRITICAL — el segundo APPEND de la MISMA `U` sobre el mismo stream nunca publica `APPLIED`

- **Cláusula**: NK5.1 (`atribuir_tail`), NK8.4 (`NORMAL`/`TOOL`: `S.user`→`S.assistant`,
  `S.tool_call`→`S.tool_result`; «la segunda tiene `offset_inicial := offset_final_esperado`
  de la primera»), NK11.4-bis B (`E_pending_en_effect_seq`), NK7.3.
- **file:line**: `src/dm_agent/estado/atribucion.py:88` (`_efectos_append_replayable_sobre`
  devuelve TODOS los efectos del artifact, incluidos los ya `APPLIED`) + `src/dm_agent/estado/coordinador.py:2204`
  (`clasificar_efecto` pasa `prueba.offset_inicial` como `F`). W6 no los modificó; W6 los
  **expone** vía productores multi-append.
- **Prepared intent**: h1 `S.user` `APPLIED` (`offset 29→102`); h2 `S.assistant` `INTENT`
  `offset_inicial=102`, `offset_final=190`, `after_state.prefix_sha256` correcto.
- **Physical pre-state**: `sesiones/<sid>.jsonl` = `CAB + A_user` (len 102).
- **Action**: `h2 := preparar_s_assistant(...)`; `ejecutar_efecto(h2)` escribe `A_assistant`.
- **Raw physical post-state**: len 190 = `CAB + A_user + A_assistant`.
- **W3 classification**: `atribuir_tail(F=102, artifact, [h1(APPLIED,29→102), h2(INTENT,102→190)])`
  empieza `cursor=102` y compara el segmento de **h1** contra `A_assistant` → mismatch;
  `cursor != P` ⇒ h1 y h2 `UNDECIDABLE`.
- **W4 result**: `publicar_efecto(h2)` → `ErrorPublicacionUnidad` (UNDECIDABLE);
  `recover_effect(h2)` → `RECOVERY_REQUIRED`; **unidad atascada**. Cero `APPLIED` falso.
- **Expected**: h2 `APPLIED` + `sesion_objetivo_frontier = {offset 190, sha256(CAB+A_user+A_assistant)}`.
- **Consequence**: los ciclos canónicos NORMAL y TOOL no pueden cerrar; la frontera no
  avanza al segundo append; COMMIT imposible. No hay corrupción ni `APPLIED` falso.
- **Reproducción**: `/tmp/w6_chain3.py` (NORMAL) y `/tmp/w6_chain2.py` (TOOL). Con un
  parche **en memoria** que filtra sólo efectos no-`APPLIED`, h2 publica correctamente y
  la frontera queda `{190, sha(disk)}` (`/tmp/w6_rootcause.py`), confirmando el root cause.
- **Minimal correction**: `_efectos_append_replayable_sobre` (o `atribuir_tail`) debe
  considerar sólo los efectos **PENDING** (`estado != APPLIED`) — o saltar los que
  `offset_final_esperado <= F`. Es un cambio en **W3 congelado**: HARD STOP.

### W6-M-01 — MODERATE — la suite W6 no cubre el ciclo canónico de dos apéndices

- **Cláusula**: PLAN §W6 (definición de hecho de los productores `S.user`/`S.assistant`/
  `S.tool_call`/`S.tool_result`); AZ.
- **file:line**: `tests/test_producer_sesion.py` (todos los tests publican un solo efecto
  por unidad).
- **Consequence**: W6-C-01 pasó desapercibido. La suite verde no demuestra el ciclo NORMAL/TOOL.
- **Minimal correction**: añadir un test que prepare+ejecute+**publique** `S.user` y luego
  `S.assistant` en la misma `U`, verificando `APPLIED` del segundo y la frontera final
  (hará rojo W6-C-01 hasta corregirlo).

### W6-m-01 — MINOR — `ejecutar_efecto_fisico` no rechaza familia APPEND intercambiada

- **file:line**: `src/dm_agent/estado/coordinador.py:281-291`.
- Un `EfectoPersistido` APPEND con `writer_family="GestorMemoriaNarrativa.registrar_entrada"`
  pero `artefacto="sesiones/…"` se ejecuta por el writer de N; escribe **los mismos bytes**
  al target correcto (probe AT: `s_len=99`, sin corrupción). `validar_U` tampoco liga
  familia↔artefacto. **Minimal correction**: comprobar en `ejecutar_efecto_fisico` (o en W3)
  que `(familia=="Sesion") == artefacto.startswith("sesiones/")`.

### W6-m-02 — MINOR — rama no canónica de dos apéndices pendientes sella `after_state` inconsistente

- **file:line**: `src/dm_agent/estado/coordinador.py:1253-1328` (`_base_offset` avanza el
  offset pero `prefijo` se recorta a `datos_disco`, dejando `byte_offset > len(hashed)`).
- Solo alcanzable si se llama a `preparar_s_*` dos veces **antes** de ejecutar la primera
  (no producible por el protocolo canónico). Falla cerrado (`UNDECIDABLE`). Probe PB.
- **Minimal correction**: o bien reconstruir el prefijo con los `bytes_canonicos_hex` de
  los efectos pendientes previos (en `effect_seq`), o bien fallar cerrado si existe un
  APPEND pendiente en el mismo artifact.

### W6-m-03 — MINOR — CREATE ignora el binding `payload_destino == cabecera_bytes_hex`

- **file:line**: `src/dm_agent/estado/coordinador.py:313-326`.
- El ejecutor CREATE usa `prueba.cabecera_bytes_hex` y no comprueba
  `replay_envelope.payload_destino`. En `U` canónica son iguales; `validar_U` no chequea
  `AfterStateCreatedArtifact`↔`PruebaCreate` (NK1.5-quater regla 2).
- **Minimal correction**: añadir el binding defensivo (APPEND ya lo tiene).

## 34. False positives

### FP-01 — «recovery de E sobre log corrupto no es fail-closed» (NO es defecto W6)

Probe `/tmp/w6_probe3.py`: `recover_effect` sobre `E` con una línea basura/truncada
clasifica `NOT_APPLIED` (lector tolerante) y apila el evento detrás del fragmento, a
veces publicando `APPLIED`. **Es por diseño**: NK8.3 paso 0.b exige la validación
estructural estricta (`validar_eventos_estricto`) en `RECUPERAR_UNIDAD` (W11, fuera de
W6) **antes** de adjudicar; `_clasificar_evento` es un lector tolerante que opera
«sobre un log YA probado válido» (NK8.3 paso 3). No es un defecto de W6 ni de W4;
es una frontera W11. Se reporta para que no se confunda con un pase de W6.

### FP-02 — «CREATE preexistente exacto antes del intent»

Probe P15: se clasifica `APPLIED` por contenido (NK11.4-ter no distingue autoría
temporal). Conformante con la tabla del kernel; no es defecto.

## Adjudicación

- 0 Critical en el sentido de false `APPLIED`/overwrite/lost-update: **no** hay
  corrupción ni `APPLIED` falso.
- **1 Critical de bloqueo funcional** (W6-C-01): el ciclo canónico multi-append no
  puede completarse. Root cause en **W3 congelado** (`atribuir_tail`), expuesto por
  los productores W6. HARD STOP.
- 1 Moderate (test gap), 3 Minor, 2 falsos positivos.
- El resto de la disciplina W6 (INTENT durable, bytes exactos y deterministas,
  normal/replay equivalente, writer-return no autoridad, applies+throws sin duplicar,
  CREATE exclusivo, commit C reservado, boundaries 0) queda **confirmada**.

**NO APROBADO** hasta resolver W6-C-01 (corrección mínima en W3) y añadir el test
W6-M-01.
