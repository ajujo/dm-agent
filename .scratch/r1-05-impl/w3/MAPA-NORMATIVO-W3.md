# MAPA NORMATIVO — R1-05 W3 (VALIDAR_U + CLASIFICADORES + ATRIBUIR_TAIL + FRONTERA/ANCLA)

HEAD inicial: `fd081270b10832ec8470838251eff840676c07b8` (evidence W2b R1-05)
Historia: `76d4e4f` (implementación W2b) → `fd08127` (evidence W2b).
Baseline: `pytest -q` ⇒ **2327 passed**. `ruff`/`mypy`/`check_linea_base`/`check_perfil` verdes.

Autoridad normativa ÚNICA: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (kernel).
PLAN aprobado: `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W3.
La SPEC v9 es histórica (no normativa); no se completan huecos desde ella.

## Alcance literal del PLAN §W3

Ficheros previstos (todos **nuevos**, todo **puro**, ningún producer):

| fichero | símbolos |
|---|---|
| `src/dm_agent/estado/validador_u.py` | `validar_U(c, U) -> CLASE_A | CLASE_B | INVALID(motivo)` (9 checks `a`-`h`) |
| `src/dm_agent/estado/clasificadores.py` | `clasificar_prueba_evento` (NK1.5-bis), `clasificar_append` (FORMA A/B), `clasificar_create`, `clasificar_residuo104` |
| `src/dm_agent/estado/atribucion.py` | `atribuir_tail(U, artifact, frontier) -> mapa` (autoridad ÚNICA, NK11.4-bis B) |
| `src/dm_agent/estado/fronteras.py` | `frontier_objetivo_esperado(U)` (NK7.4), `construir_snapshot_aplicado(U, efecto, evidencia)` (NK7.3 paso 3, en memoria) |
| `src/dm_agent/estado/ancla_commit.py` | `verificar_commit_event_confirmado(M, E)` (NK1.3 r.1-bis, 7 pasos) |
| `src/dm_agent/estado/rol_apendice.py` | `tipo_registro_esperado(efecto) -> RolApendice` (F-W3-03: rol del append desde sus BYTES canónicos, NK11.4); `ErrorRolApendice`; `RolApendice = Literal["user","assistant","tool_call","tool_result"]` |
| `src/dm_agent/nucleo/identidad.py` | `NAMESPACE_R1_05`, `namespace_r1_05()`, `commit_event_id`, `manifest_bootstrap_id`, `batch_id`, `invocation_id` (NK1.10/NK4.7-ter) |

W3 es **puro**: no abre/cierra/publica unidades, no toca storage, no implementa coordinador,
recovery productivo ni clean-abort runtime, no activa writers S/N/E.

## Frontera W2b ↔ W3

- **W2b responde**: «¿qué existe físicamente y qué propiedades tiene?»
  (`validacion_estricta.py`, `testigo.py`, `clasificacion_storage.py`, `io.longitud_fisica`).
- **W3 responde**: «¿qué significa ese observable para `U` / un efecto / una frontera?».
- **W4** coordina y publica durablemente las decisiones.
- W3 **consume** los observables W2b (bytes, longitudes, resultados de validación estricta);
  **no duplica** validación física ni inventario.

## Tabla clause → función W3 → input → output → precondiciones → fail-closed → test

### A. `validar_U` (NK12)

| cláusula | función | input | output | precondiciones | fail-closed | test |
|---|---|---|---|---|---|---|
| NK12.2 a / a-bis | `validar_U` | `c: ContextoValidacion`, `U: TurnoPendiente` | `VeredictoU` | payload ya deserializado a `TurnoPendiente`; fase ∈ enum y legal para tipo; `effects_enrolled` int≥0; `fronteras_iniciales` forma única; binding prueba↔sobre↔target | `INVALID(motivo)` explícito | `test_validar_u.py` |
| NK12.2 b | `validar_U` | tipo_unidad | — | ∈ 5 clases | `INVALID` | `test_validar_u.py::tipo` |
| NK12.2 c / c-bis | `validar_U` (roles) | ids predecesora/objetivo, sus frontier | — | tabla NK7.1 (tipo × fase × CREATE APPLIED) | `INVALID` (ninguna o dos filas) | `test_validar_u.py::roles` |
| NK12.2 d / e / e-bis.1 / e-bis.2 / e-ter | `validar_U` | prueba_manifest, fronteras, fase, efectos | — | coherencia offset/huella; PREPARED ⇒ COMPLETA + todos APPLIED; fase presente; cierre por tipo: `NORMAL` exige un append `APPLIED` sobre `S` con rol `assistant`; `TOOL` exige uno con rol `tool_result` (rol = `tipo` de los BYTES canónicos, NK11.4; F-W3-03) | `INVALID` | `test_validar_u.py`, `test_rol_apendice.py` |
| NK12.2 f / f.1-f.6 | `validar_U` | operaciones/suboperaciones | — | contenedora pura / dueña; clase⇔prueba; residuo f.6; 1 dueño | `INVALID` | `test_validar_u.py` |
| NK12.2 f-bis / f-bis.2 / f-bis.3 | `validar_U` | ordinales dominio, fold, effect_seq | — | contiguos; `sesion_objetivo_frontier == frontier_objetivo_esperado(U)`; effect_seq único/contiguo | `INVALID` | `test_validar_u.py`, `test_validar_u_matriz_ka.py` |
| NK12.2 f-quater / f-ter | `validar_U` | tool_batch/tool_plans; padre-hija | — | batch válido; plan↔invocación; padre no hereda | `INVALID` | `test_validar_u.py` |
| NK12.2 g / g-bis | `validar_U` | commit_event* | `CLASE_A`/`CLASE_B` | todo-o-nada; carga canónica del commit | `INVALID` | `test_validar_u.py`, `test_validar_u_matriz_ka.py` |
| NK12.2 h | `validar_U` | replay_envelope | — | sobre exactamente uno; modo⇔clase; dueño tipado | `INVALID` | `test_validar_u.py` |

### B. `atribuir_tail` (NK11.4-bis B, N31)

| cláusula | función | input | output | precondiciones | fail-closed | test |
|---|---|---|---|---|---|---|
| NK11.4-bis B | `atribuir_tail` | `U`, `artifact` (bytes observados), `frontier` (ConfirmedPrefix **ya verificado**) | `mapa {effect_seq -> APPLIED/NOT_APPLIED/UNDECIDABLE}` + estado del cursor | prefijo verificado por huella (gate externo); efectos APPEND replayable de la misma U sobre el artifact ordenados por `effect_seq` | `P<F` ⇒ TRUNCADO; bytes no explicables ⇒ UNDECIDABLE; matches **provisionales** que sólo se materializan APPLIED si la cola entera queda explicada; nunca `APPLIED` por heurística | `test_atribuir_tail.py` |

### C. Clasificador EVENT (NK1.5-bis / NK5.1)

| cláusula | función | input | output | precondiciones | fail-closed | test |
|---|---|---|---|---|---|---|
| NK1.5-bis regla 4 | `clasificar_prueba_evento` | `prueba: PruebaEvento`, eventos observados del log **ya validado en estricto** | `APPLIED/NOT_APPLIED/UNDECIDABLE/INTEGRITY_ERROR` | ids únicos; log estricto; búsqueda por id | presencia parcial ⇒ UNDECIDABLE; payload distinto ⇒ INTEGRITY_ERROR | `test_clasificadores.py` |

### D. Clasificador APPEND (NK5.1 / NK1.6)

| cláusula | función | input | output | precondiciones | fail-closed | test |
|---|---|---|---|---|---|---|
| NK5.1 FORMA A | `clasificar_append` | `efecto` FORMA A, `size` observado, `atribucion` (de `atribuir_tail`) | `APPLIED/NOT_APPLIED/UNDECIDABLE/CORRUPTION` | el fold/cola lo decide `atribuir_tail` | `size<offset_inicial` ⇒ CORRUPTION; ventana distinta ⇒ CORRUPTION; bytes extra inexplicados ⇒ UNDECIDABLE | `test_clasificadores.py` |
| NK5.1 FORMA B | `clasificar_residuo104` | `efecto` residuo, `size` observado | `NOT_APPLIED/UNDECIDABLE` | `clase==APPEND_BACKED`, modo residuo | NUNCA `APPLIED`; `size<offset` o `size>offset` ⇒ UNDECIDABLE; stat irresoluble ⇒ UNDECIDABLE | `test_clasificadores.py` |

### E. Clasificador CREATE (NK5.1 / NK11.4-ter)

| cláusula | función | input | output | precondiciones | fail-closed | test |
|---|---|---|---|---|---|---|
| NK5.1 CREATE / NK11.4-ter | `clasificar_create` | `efecto` CREATE, observables físicos (existencia, bytes, campaña de cabecera, id por stem) | `APPLIED/NOT_APPLIED/UNDECIDABLE/INTEGRITY_ERROR` | binding `id_esperado == U.sesion_objetivo_id == stem(ruta)`; campaña de cabecera == U | ruta parcial/divergente/colisión ⇒ UNDECIDABLE/INTEGRITY_ERROR; campaña ajena ⇒ INVALID antes | `test_clasificadores.py` |

### F. Fronteras (NK7.3 / NK7.4)

| cláusula | función | input | output | precondiciones | fail-closed | test |
|---|---|---|---|---|---|---|
| NK7.4 | `frontier_objetivo_esperado` | `U`, `bytes_objetivo` (opcional) | `SessionFrontier | None` | función **del `U` observado**, no del disco (no mide `longitud_fisica`); orden `effect_seq`; rama rotación EJECUTABLE; residuo no avanza; **autoridad = after_state sellado**; `bytes_objetivo` sólo corrobora | `None` sólo si ausencia legal (rotación pre-CREATE); contradicción bytes/after_state ⇒ `ErrorFrontera` (F-W3-02) | `test_frontier_objetivo_esperado.py` |
| NK7.3 paso 3 | `construir_snapshot_aplicado` | `U`, `efecto`, `evidencia` (clasificación física) | nuevo `U` en memoria con `APPLIED` + frontera del fold **juntas** | re-adjudicación decide (no el llamador); sin escritura | no-APPLIED ⇒ no publica; nunca `APPLIED`+frontera stale | `test_frontier_objetivo_esperado.py` |
| NK1.3 R1-05-K1.3 | `verificar_prefijo_confirmado` | bytes del artifact, `ConfirmedPrefix` | `OK / ROTO` | `sha256(bytes[0:offset]) == prefix_sha256`; `offset <= len` | `offset > len` ⇒ ROTO; hash mismatch ⇒ ROTO | `test_frontier_objetivo_esperado.py::prefix` |

### G. Ancla / eventos (NK1.3 r.1-bis, N37)

| cláusula | función | input | output | precondiciones | fail-closed | test |
|---|---|---|---|---|---|---|
| NK1.3 r.1-bis | `verificar_commit_event_confirmado` | `M`, `E` (bytes + eventos decodificados) | `OK / ROTO(motivo)` | los 7 pasos; `H = sha256(bytes(E)[0:O])` **excluye C**; `C.datos` campo a campo == M | cualquier fallo ⇒ ROTO ⇒ FAIL CLOSED | `test_ancla_commit.py` |

### H. Identidad (NK1.10 / NK4.7-ter)

| cláusula | función | input | output | test |
|---|---|---|---|---|
| NK1.10 | `NAMESPACE_R1_05`, `namespace_r1_05`, `commit_event_id`, `manifest_bootstrap_id` | ids | uuid5 hex literal | `test_identidad_r1_05.py` |
| NK4.7-ter | `batch_id`, `invocation_id` | ids | uuid5 hex funciones puras | `test_identidad_r1_05.py` |

## Semántica congelada de `ConfirmedEventAnchor`

```
ConfirmedEventAnchor(M, E) := (O, H, CID, C)
  O   := M.eventos_byte_offset        # offset de INICIO del commit event C, NO el EOF
  H   := M.eventos_prefix_sha256      # == sha256(bytes(E)[0:O]) — prefijo PRE-COMMIT
  CID := M.evento_confirmado_id       # == C.id
  C   := registro que EMPIEZA EXACTAMENTE en O y termina en el separador JSONL
```

- `H` **EXCLUYE** `C` (anti-autorreferencia: `C.datos` contiene el `TARGET` == `M`).
- **Prohibido** `commit_event_sha256` u homólogo: no existe en el kernel.
- **Tail posterior al commit**: bytes tras `C` son de una `U` posterior y **no** invalidan el anchor
  anterior (se adjudican aparte por `atribuir_tail`).
- `C.datos == M` **field-by-field** para los campos load-bearing (igualdad de estructura, no `str`/hash
  accidental de representación).

## Restricciones de seguridad (rules duras)

- `APPLIED` sólo si se demuestran **todas** las condiciones normativas; `NOT_APPLIED` íd.
- Ambigüedad / evidencia corrupta o incompleta ⇒ `UNDECIDABLE`. Nunca `APPLIED` por heurística.
- Observable físico inválido de W2b (`ROTO`/`TRUNCADO`/`INVALIDO`) **no** es automáticamente
  `NOT_APPLIED`: la tabla normativa (NK5.1) decide; p. ej. residuo con crecimiento ⇒ `UNDECIDABLE`.
- `effect_seq` es el **único** orden global entre efectos (operaciones + suboperaciones).
- W3 `0` mutación filesystem; `0` coordinadores; `0` writers.
