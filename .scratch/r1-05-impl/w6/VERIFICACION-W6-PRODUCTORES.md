# VERIFICACIÓN W6 — R1-05 (S / N / E / CREATE producers)

> HEAD inicial: `605301d08c7f12096d80e17af188639856093f95`
> Baseline inicial: `pytest -q` → **2688 passed**.
> Baseline final: `pytest -q` → **2757 passed** (2688 baseline + 69 tests W6).
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` + PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W6.

## 1. Rutas

**Nuevos**
- `tests/_r1_05_harness/w6.py` (harness de test)
- `tests/test_producer_sesion.py` (20 tests)
- `tests/test_producer_narrativa.py` (8)
- `tests/test_producer_evento.py` (10)
- `tests/test_producer_create.py` (9)
- `tests/test_producer_crash.py` (22, vía harness W0b)
- `scripts/r1_05/escenarios_producers_w6.py` (escenarios W6; **no** se modificó
  `crash_harness.py` ni `scenario_runner.py`)
- `.scratch/r1-05-impl/w6/MAPA-NORMATIVO-W6.md`, este fichero

**Modificados (solo paths W6 del PLAN)**
- `src/dm_agent/estado/coordinador.py`
- `src/dm_agent/persistencia/sesion.py`
- `src/dm_agent/memoria/narrativa.py`
- `src/dm_agent/estado/eventos.py`
- `src/dm_agent/herramientas/narrativa.py` (rechazo `transicion_escena`, ya citado
  por el PLAN W7 como «ya en W6»)

## 2. Cláusulas W6 (extracción literal)

NK4 (producers de operación), NK6.2, NK7.3, NK8.4 (`CONTROL_NUEVA`/`TOOL`
apéndices), NK11.4-ter, N1, N2, N9, N16, N20. Ventanas de crash APPEND/CREATE de
NK14. PLAN §W6 «Cambios de tests» y «Tests exactos».

## 3. Tabla de productores

| productor | artifact | clase | proof | familia | primitive física | classifier |
|---|---|---|---|---|---|---|
| `preparar_s_user` | `sesiones/<sid>.jsonl` | APPEND | PruebaAppendReplayable | Sesion | `Sesion.escribir_bytes_exactos` | `clasificar_append`+`atribuir_tail` |
| `preparar_s_assistant` | íd. | APPEND | íd. | Sesion | íd. | íd. |
| `preparar_s_tool_call` | íd. | APPEND | íd. | Sesion | íd. | íd. |
| `preparar_s_tool_result` | íd. | APPEND | íd. | Sesion | íd. | íd. |
| `preparar_n` | `campañas/<c>/narrativa/entradas.jsonl` | APPEND | íd. | GestorMemoriaNarrativa.registrar_entrada | `GestorMemoriaNarrativa.escribir_bytes_entrada` | íd. |
| `preparar_evento` | `campañas/<c>/eventos.jsonl` | EVENT | PruebaEvento | RegistroEventosEstado | `RegistroEventosEstado.escribir_bytes_evento` | `clasificar_prueba_evento` |
| `preparar_create` | `sesiones/<sid>.jsonl` (creación) | CREATE | PruebaCreate | crear_sesion_estricta | `Sesion.crear_estricta` | `clasificar_create` |

## 4. S productor

`ContextoUnidad.preparar_operacion_efecto` (nivel de operación, NK4.3) con
`writer_family="Sesion"`. Registro construido en el ORDEN de claves del writer real
(`tipo`, campos, `timestamp`) y sellado con el renderer único
`Sesion.bytes_de_registro` (`json.dumps(..., ensure_ascii=False) + "\n"`). Rol
derivado de los bytes físicos (`tipo`) coincide (test parametrizado
user/assistant/tool_call/tool_result).

## 5. N productor

Nivel de operación con `writer_family="GestorMemoriaNarrativa.registrar_entrada"`;
bytes = `EntradaNarrativa.model_dump_json() + "\n"`. `after_state` =
`AfterStateNarrativaPrefix`. Test multibyte: `cañón — ñandú 漢字 🎲` byte a byte.
`transicion_escena` con `tags[1]` conservado. `narrativa.registrar` rechaza
`transicion_escena` (NK9.5/K1.10). No escribe `bitacora.md` (W10).

## 6. E productor

Suboperación `EVENT_BACKED` dentro de contenedora (NK8.4). Envolvente
`AfterStateEventSet` con las envolventes completas. La ejecución usa los bytes
SELLADOS (`eventos_esperados[i] + "\n"`) cuando existen. Multi-evento:
todos ⇒ APPLIED; ninguno ⇒ NOT_APPLIED + replay escribe ambos; subconjunto ⇒
UNDECIDABLE. Mismo `id` distinto payload ⇒ INTEGRITY_ERROR. Línea parcial ⇒
fail-closed. Evento extra no reclamado no impide APPLIED.

## 7. CREATE productor

`prueba` `PruebaCreate` con cabecera `{"tipo":"sesion","campaña_id":…,"timestamp":…}\n`
(sin `sesion_id`). `after_state` `AfterStateCreatedArtifact`. Ejecución con
`Sesion.crear_estricta` (`O_EXCL`, sin rama de reapertura, fsync fichero +
directorio). `FileExistsError` con contenido igual ⇒ idempotente; distinto ⇒
`ErrorCreacionSesion`. Binding `ruta == sesiones/<id_esperado>.jsonl` (canónica
EXACTA, sin basename/cwd), `id_esperado == stem(ruta) == U.sesion_objetivo_id`
y campaña de la cabecera validados ANTES del sellado.

## 8. Bytes canónicos / after_state / proofs

- S/N/E/CREATE: `payload_destino == prueba.bytes_canonicos_hex == bytes escritos`
  (una sola serialización; `escribir_bytes_exactos` no re-serializa).
- `after_state` sellado en el INTENT **antes** del efecto (test
  `test_s_after_state_sellado_antes_del_efecto` verifica offset/huella con el disco
  aún sin tocar).
- `effect_seq` = `U.effects_enrolled` calculado por W4; W6 no lo recalcula.

## 9. Intent durability / pipeline

Normal: BEGIN → `preparar_*` (U atómica `INTENT`) → `ejecutar_efecto` (bytes
exactos) → `publicar_efecto` (W2b/W3 re-adjudican) → `publicar_efecto_aplicado`
(W4, `APPLIED`+frontera en una escritura). El retorno del writer **nunca** decide
`APPLIED`.

Replay: `recover_effect` (W4) adjudica primero; si `NOT_APPLIED` y REPLAYABLE,
`EjecutorReplayReal` dispatcha al **mismo** `ejecutar_efecto_fisico`. Normal y
replay comparten productor físico (test de equivalencia en S y N: mismos bytes).

## 10. Matriz de crash (NK14 / PLAN W6)

Harness W0b, `SIGKILL`, sin `subprocess` en tests. Puntos por stream
(S/N/E/CREATE): `intent_antes`, `intent_despues`, `efecto_antes`, `efecto_despues`.

| caso | resultado | tests |
|---|---|---|
| P0 antes de INTENT | sin efecto durable, artefacto inicial | 4 |
| P1 INTENT sin efecto | `NOT_APPLIED` replayable; recovery `APPLIED` | 4 |
| P2 efecto sin publicación | recovery `APPLIED` sin segundo efecto | 4 |
| P4 APPLIED publicado | retry no re-ejecuta (0 escrituras) | 4 |
| CREATE frontier | `ConfirmedPrefix` publicada con `APPLIED` | 1 |
| CLASE-A | sin `commit_event`/`commit_target_sha256` | 1 |
| applies+throws (in-process) | pending queda; recovery sin repetir | 4 |

E publica **dos** `os.replace` (contenedora + subop); el punto de INTENT del efecto
es la segunda (documentado en el escenario).

## 11. Efectos parciales / bytes erróneos

- Append parcial (`A[:k]`) ⇒ no APPLIED, recovery `RECOVERY_REQUIRED`, evidencia no
  borrada.
- Bytes erróneos misma longitud (S y N) ⇒ no APPLIED, publicación rechazada.
- CREATE parcial ⇒ UNDECIDABLE; divergente ⇒ fail-closed sin overwrite.
- Doble ejecución ⇒ bytes extra, no se publica un único APPLIED.

## 12. Commit event W5

`preparar_evento` rechaza el `id` (`commit_event_id`) y el `tipo`
(`TIPO_COMMIT_POR_CLASE[tipo_unidad]`) del commit canónico `C`. `commit.py` y
`reconciliacion.py` **no** modificados (W5 intacto). El canonical commit sigue
siendo solo de W5.

## 13. Current W4 / reentrancia

`publicar_efecto_aplicado` re-verifica el durable (`_cargar_actual_exigiendo`).
Test `test_s_reentrancia_no_pierde_actualizacion`: snapshot `U0` stale tras una
segunda mutación ⇒ `ErrorUnidadDesincronizada`; `U1` intacta. No hay lost update ni
rollback físico.

## 14. Boundaries

- RESIDUE104_ALLOWED_WRITERS sigue `∅`; ningún productor W6 declara residuo.
- W7 planning: 0 (`LLMToolBatch`/`ToolInvocationPlan` no tocados).
- Tool registry/capability: 0 (`turno.confirmar` no expuesto; el único cambio en
  `herramientas/` es el rechazo de `transicion_escena`).
- Main loop: 0. Startup: 0. `bitacora.md`: no se escribe (W10).

## 15. Gates

| gate | resultado |
|---|---|
| `pytest tests/test_producer_*.py -q` | **69 passed** |
| W1 subset | passed |
| W2a subset | passed |
| W2b subset | passed |
| W3 subset | passed |
| W4 subset | passed |
| W5 subset | passed |
| audit subset | passed |
| regresión conjunta W1-W5 + audit | **613 passed** |
| `pytest -q` | **2757 passed** |
| `ruff check src tests scripts` | All checks passed |
| `ruff format --check src tests scripts` | 247 already formatted |
| `ruff check .` | 28 preexistentes, **todos** en `.scratch/` untracked (no W6) |
| `mypy src/dm_agent` | Success: no issues in 81 files |
| `mypy scripts/r1_05/escenarios_producers_w6.py` | Success |
| `python scripts/check_linea_base.py` | ✓ (exit 0) |
| `python scripts/check_perfil.py` | ✓ (exit 0) |

## 16. Autoreview (20)

1. INTENT durable precede todo efecto — sí (prepare publica antes de ejecutar).
2. bytes escritos == sellados — sí (test + `escribir_bytes_exactos`).
3. after_state sellado antes — sí.
4. normal/replay mismo productor — sí (`ejecutar_efecto_fisico`).
5. writer return no decide APPLIED — sí.
6. applies+throws recuperable — sí (4 tests).
7. partial effect fail-closed — sí.
8. S rol exacto — sí.
9. N bytes exactos — sí.
10. E general no escribe C — sí.
11. CREATE nunca overwrite ambiguo — sí.
12. effect_seq no recalculado — sí.
13. current W4 respetado — sí.
14. stale/reentrancia no lost-update — sí.
15. no physical rollback — sí.
16. W5 commit intacto — sí.
17. 0 W7 planning — sí.
18. 0 public registry/capability — sí.
19. 0 main loop — sí.
20. 0 startup — sí.

## 17. Deviations

- El PLAN lista 4 ficheros de producto; se añadió `herramientas/narrativa.py`
  porque el propio PLAN W7 lo cita como «ya en W6» (rechazo de
  `transicion_escena`). Es un guard de comportamiento, no activación de registry.
- Se creó `tests/_r1_05_harness/w6.py` y `scripts/r1_05/escenarios_producers_w6.py`
  como soporte de test (el PLAN exige escenarios W6 separados y prohíbe tocar el
  harness W0b).
- No se añadió un productor APPEND op-level genérico en `ContextoUnidad`; los
  productores viven en `CoordinadorUnidad` (el PLAN dice «coordinador.py ampliar»).
- `ruff check .` tiene 28 hallazgos preexistentes en `.scratch/` untracked; no se
  tocaron (política: no cleanup global, no tocar probes scratch).

## 18. Git status (sin commit)

Modificados: `coordinador.py`, `eventos.py`, `herramientas/narrativa.py`,
`memoria/narrativa.py`, `persistencia/sesion.py`.
Nuevos: 5 tests, `tests/_r1_05_harness/w6.py`,
`scripts/r1_05/escenarios_producers_w6.py`, `.scratch/r1-05-impl/w6/**`.
Sin commit (HARD STOP).

---

## Addendum post final-closure (W6-m-02)

> Añadido tras el review de final closure; **no** se borra historia previa.

El review final de W6 escaló **W6-m-02**: con el hotfix W3, la rama no canónica de dos
`APPEND` pendientes sobre el mismo stream publicaba una `U` con
`sesion_objetivo_frontier.prefix_sha256` incoherente con el disco. Corrección aplicada en
el punto común de preparación (`src/dm_agent/estado/coordinador.py::_preparar_append`):
si `offset_inicial > len(datos_disco)`, el `prepare` es ilegal y falla cerrado
(`ErrorPrepareIlegal`) **antes** de publicar el segundo `INTENT`; no se introduce prefix
virtual. Detalles y gates en `ADJUDICACION-CORRECCION-W6-M-02.md`. W6-m-02 queda
**CLOSED**; W6-m-01/W6-m-03 siguen Minor.
