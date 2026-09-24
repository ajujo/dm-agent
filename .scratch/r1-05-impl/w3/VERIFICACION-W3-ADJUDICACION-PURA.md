# VERIFICACIÓN Y ADJUDICACIÓN PURA — R1-05 W3

VALIDAR_U + CLASIFICADORES + ATRIBUIR_TAIL + FRONTERA/ANCLA

## 0. Estado formal

| campo | valor |
|---|---|
| HEAD inicial (resuelto) | `fd081270b10832ec8470838251eff840676c07b8` |
| Confirma `fd08127` | **sí** |
| Historia | `76d4e4f` (implementación W2b) → `fd08127` (evidence W2b) |
| `git status --short` inicial | 1 tracked modificado (ninguno al inicio) + untracked preexistentes preservados |
| Baseline inicial | `pytest -q` ⇒ **2327 passed** |

W0b (crash harness), W1a (EstadoPartida v2 + fronteras), W1b (TurnoPendiente +
EfectoPersistido), W2a (primitivas durables), W2b (validación física + inventario +
testigo) congelados. **0 writers R1-05 activados. 0 coordinadores R1-05 activados.**

Autoridad normativa ÚNICA: `doc/specs/2026-09-22-r1-05-kernel-normativo.md`.
PLAN aprobado: `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W3.
SPEC v9: histórica/no normativa (no se completó ningún hueco desde ella).

## 1. Archivos nuevos / modificados

**Nuevos — producto (6):**

| fichero | símbolos |
|---|---|
| `src/dm_agent/nucleo/identidad.py` | `NAMESPACE_R1_05`, `namespace_r1_05`, `commit_event_id`, `manifest_bootstrap_id`, `batch_id`, `invocation_id` |
| `src/dm_agent/estado/clasificadores.py` | `clasificar_prueba_evento`, `clasificar_append`, `clasificar_residuo104`, `clasificar_create`, `Clasificacion`, `AtribucionDeCola`, `ObservacionCreate`, `eventos_por_id` |
| `src/dm_agent/estado/atribucion.py` | `atribuir_tail` (autoridad ÚNICA), `ResultadoAtribucion`, `EstadoAtribucion` |
| `src/dm_agent/estado/fronteras.py` | `frontier_objetivo_esperado`, `construir_snapshot_aplicado`, `verificar_prefijo_confirmado`, `ResultadoPrefijo`, `ErrorFrontera` |
| `src/dm_agent/estado/ancla_commit.py` | `verificar_commit_event_confirmado`, `ResultadoAncla` |
| `src/dm_agent/estado/validador_u.py` | `validar_U`, `ContextoValidacion`, `ResultadoU`, `ClaseU`, `ejecucion_completa` |

**Nuevos — tests (9):** `tests/test_identidad_r1_05.py`, `tests/test_clasificadores.py`,
`tests/test_atribuir_tail.py`, `tests/test_frontier_objetivo_esperado.py`,
`tests/test_ancla_commit.py`, `tests/test_validar_u.py`, `tests/test_validar_u_matriz_ka.py`,
`tests/test_w3_pureza.py`, `tests/_r1_05_harness/factories.py` (helper).

**Modificado (tracked):** `tests/test_r1_05_baseline.py` — retirada de `NAMESPACE_R1_05`,
`validar_U`, `atribuir_tail` (introducidos por W3). `validar_argumentos_herramienta` **permanece**
(W8a). 8 líneas eliminadas, 0 añadidas.

## 2. Cláusulas kernel implementadas

NK1.3 / R1-05-K1.3 / r.1-bis (`ConfirmedPrefix`, `ConfirmedEventAnchor`), NK1.5/NK1.5-bis/NK1.5-ter,
NK1.6 (formas A/B), NK1.7/NK1.7-bis (por esquema W1b), NK1.10 (identidad), NK1.11 (residuo),
NK3-bis/NK3-ter (fase/completitud derivada), NK4.7-ter (identidad batch/invocación), NK5/NK5.1
(clasificadores), NK7.1/NK7.2/NK7.3/NK7.4 (fronteras y fold), NK11.4-bis (atribución de cola),
NK11.4-ter (CREATE/rotación), NK12.1/NK12.2 (nueve checks), NK12.4/NK12.5, N20/N25/N28/N30/N31/N37.

## 3. `validar_U` (NK12)

`validar_U(ctx, U) -> ResultadoU(ok, clase ∈ {CLASE_A, CLASE_B} | None, motivos)`.
Acepta `TurnoPendiente` o payload crudo (`Mapping` ⇒ deserializa; fallo ⇒ `INVALID`). Checks:

- **a / a-bis**: versión == 1; `effects_enrolled`; forma de `fronteras_iniciales`; binding
  prueba↔sobre↔target (NK1.5-ter).
- **b**: tipo ∈ 5 clases (esquema).
- **c**: `turno_tx_id` no vacío; `campaña_id == campaña resuelta`.
- **c-bis**: roles por tipo × fase (tabla NK7.1); exactamente una fila; ausencia/presencia de la
  frontera objetivo según CREATE APPLIED; bootstrap con predecesor ausente.
- **d / e / e-bis.1 / e-bis.2**: `prueba_manifest` ↔ fronteras; offset⇔huella; PREPARED ⇒ fase
  COMPLETA ∧ todos APPLIED.
- **e-ter**: COMPLETA ⇒ el efecto de cierre exigido por NK3-ter está inscrito.
- **f / f.1-f.6 / f-ter**: contenedora pura o dueña; clase⇔prueba; residuo; un dueño por efecto.
- **f-bis / f-bis.2 / f-bis.3**: ordinales de dominio contiguos; `subop_id` derivado; fold objetivo.
- **f-quater**: `tool_batch`/`tool_plans` coherentes.
- **g / g-bis**: todo-o-nada de las tres claves; carga canónica del commit.
- **h**: sobre por efecto; modo⇔clase (esquema) + binding de campaña/tx en el sobre.
- **NK1.4/K1.3-ter**: `TestigoStorage` obligatorio para TOOL/CONTROL_CIERRE/CONTROL_BOOTSTRAP.

**Fail closed:** toda duda ⇒ `INVALID` con motivo explícito. La incompletitud (`CLASE-A` con
`fase != COMPLETA`) **no** es `INVALID` (N25). `validar_U` es autoridad ÚNICA de la validación
ejecutable de `U`; no se creó una segunda.

## 4. Classifier EVENT (NK1.5-bis)

`clasificar_prueba_evento(prueba, observados_por_id)` → `APPLIED` (todos PRESENTE) |
`NOT_APPLIED` (todos AUSENTE, E estricto) | `UNDECIDABLE` (subconjunto propio) |
`INTEGRITY_ERROR` (mismo id, payload distinto). Igualdad semántica de 9 campos; `timestamp`
comparado contra la representación persistida.

## 5. Classifier APPEND (NK5.1)

- **FORMA A** `clasificar_append(efecto, size, atribucion)`: delega en `atribuir_tail` (autoridad
  única); `size < offset_inicial` ⇒ `CORRUPTION`; sin adjudicación ⇒ `UNDECIDABLE`.
- **FORMA B** `clasificar_residuo104(efecto, size)`: `size == offset_inicial` ⇒ `NOT_APPLIED`;
  `size <` o `size >` o medida irresoluble (`None`) ⇒ `UNDECIDABLE`. **NUNCA `APPLIED`.**

## 6. Classifier CREATE (NK5.1 / NK11.4-ter)

`clasificar_create(efecto, observacion, campaña_id)`: ausente ⇒ `NOT_APPLIED`; bytes+sha exactos
⇒ `APPLIED`; parcial/truncada ⇒ `UNDECIDABLE`; contenido divergente u otra campaña ⇒
`INTEGRITY_ERROR`; colisión (stem ajeno) ⇒ `UNDECIDABLE`. Cabecera **sin** `sesion_id`; identidad
ligada por `id_esperado`/`stem(ruta)`.

## 7-10. Reglas APPLIED / NOT_APPLIED / UNDECIDABLE

- `APPLIED` sólo si **todas** las condiciones normativas se demuestran.
- `NOT_APPLIED` sólo si **todas** las condiciones de no aplicación se demuestran.
- Ambigüedad, evidencia corrupta o incompleta ⇒ `UNDECIDABLE` (fail-closed).
- Un observable físico inválido de W2b no es automáticamente `NOT_APPLIED` (p. ej. residuo con
  crecimiento ⇒ `UNDECIDABLE`).

## 11-12. `atribuir_tail` — autoridad ÚNICA

`atribuir_tail(U, artifact_bytes, F, *, artifact_ref) -> ResultadoAtribucion`.
`P == F` ⇒ todos `NOT_APPLIED`; `P < F` ⇒ `TRUNCADO`; `P > F` ⇒ cursor sobre efectos APPEND
REPLAYABLE de la **misma** `U` sobre el **mismo** artifact, en `effect_seq` creciente, comparación
byte-exacta. **Los matches son PROVISIONALES**: sólo se materializan `APPLIED` si la cola entera
queda explicada (regla dura 2, N10; F-W3-01 CLOSED). `cursor == P` al agotar efectos ⇒ provisionales
`APPLIED`; mismatch con `cursor == P` ⇒ provisionales `APPLIED`, actual `NOT_APPLIED`, posteriores
`UNDECIDABLE`; mismatch con `cursor < P` ⇒ provisionales+actual+posteriores `UNDECIDABLE`;
`cursor < P` al agotar efectos ⇒ **todos** los provisionales `UNDECIDABLE` (nunca `APPLIED`).
**No** existe `atribuir_tail_eventos`/`_append`/`_recovery`. Determinista: mismo disco ⇒ mismo mapa.

## 13. `effect_seq`

El fold y la atribución ordenan **sólo** por `effect_seq` (único orden total, operaciones +
suboperaciones). No se usa `operation_seq`/`subop_seq`/posición de lista/`timestamp` entre efectos.

## 14. Fronteras (NK7.3/NK7.4)

`frontier_objetivo_esperado(U, *, bytes_objetivo=None)` — función del `U` observado, no del disco;
rama de rotación **ejecutable** (base derivada de la `CREATE_BACKED`); residuo no avanza el fold.
**Una sola semántica de frontera** (F-W3-02 CLOSED): la autoridad es el **after_state sellado**
(SESSION_PREFIX); `bytes_objetivo` sólo **corrobora** (contradicción ⇒ `ErrorFrontera`, fail-closed).
`construir_snapshot_aplicado(U, effect_seq, evidencia)` — en memoria; sólo si `APPLIED` marca el
estado **y** la frontera del fold juntas; nunca `APPLIED` con frontera stale (C-8). Sin escritura
(atomicidad = W4).

## 15. `ConfirmedPrefix`

`verificar_prefijo_confirmado(bytes, offset, prefix_sha256)`: `offset > len` ⇒
`OFFSET_FUERA_DE_RANGO`; `sha256(bytes[0:offset]) != prefix_sha256` ⇒ `HUELLA_NO_COINCIDE`.
Se juzga por **huella**, no por longitud (N30).

## 16-17. `ConfirmedEventAnchor` y hash pre-commit

`verificar_commit_event_confirmado(M, E_bytes)` ejecuta los **7 pasos** de NK1.3 r.1-bis:
(1) `sha256(bytes(E)[0:O]) == H`; (2) boundary exacto en `O` + `Evento` válido + `\n`;
(3) `C.id == CID == M.evento_confirmado_id`; (4) `C.tool == "turno.confirmar"`;
(5) `C.tipo ∈ {turno_confirmado, sesion_activada, estado_inicializado}`;
(6) `C.id == uuid5(NAMESPACE_R1_05, f"{campaña}:{turno_tx}:commit").hex` ∧ campaña == M;
(7) `C.datos` campo a campo == `M`. `H` **excluye** `C` (pre-commit). Prohibido
`commit_event_sha256`.

## 18. `C.datos == M`

Comparación **field-by-field** sobre la lista explícita de campos de `EstadoPartida` v2; no
`str(dict)` ni hash de representación. Campos extra permitidos (`turno_tx_id`, `campaña_id`,
fronteras portantes); faltar un campo ⇒ ROTO.

## 19. Tail posterior

La mera presencia de bytes/eventos posteriores a `C` **no** invalida el ancla (test
`test_ancla_con_tail_posterior_valido_ok`). Esos bytes se adjudican por `atribuir_tail`.

## 20. Tests nuevos

| fichero | tests |
|---|---|
| `test_identidad_r1_05.py` | 9 |
| `test_clasificadores.py` | 33 |
| `test_atribuir_tail.py` | 21 |
| `test_frontier_objetivo_esperado.py` | 23 |
| `test_ancla_commit.py` | 17 |
| `test_validar_u.py` | 33 |
| `test_validar_u_matriz_ka.py` | 25 |
| `test_w3_pureza.py` | 2 |
| **total W3** | **154** |

> Tras el ciclo de corrección post-review: `atribuir_tail` 15→21 (A-G), `frontier` 19→23
> (A-E), `validar_u` 30→33 (e-ter decidible + contradicción). `pytest -q` = **2478**.

Cubren matrices de verdad (clase × evidencia), falsos APPLIED/falsos NOT_APPLIED, ambigüedad
fail-closed, atribución de cola, prefijo por huella, ancla pre-commit + anti-autorreferencia, y
ausencia de mutación del filesystem.

## 21. Baseline W0a

Retirados del inventario de ausencia (W3 los introduce): `NAMESPACE_R1_05`, `validar_U`,
`atribuir_tail`. Permanece: `validar_argumentos_herramienta` (W8a). Efecto en el número de tests:
−3 parametrizaciones.

## 22-24. Regresiones

| gate | resultado |
|---|---|
| W2b (`test_validacion_estricta_*`, `test_inventario_testigo`, `test_clasificacion_storage`) | **112 passed** |
| W2a (`test_io_durable`, `test_io_durable_crash`) | **41 passed** |
| W1 (`test_unidad_schemas_fronteras`, `test_turno_pendiente_schema`, `test_testigo_storage_schema`, `test_estado_partida_v2`, `test_r1_05_baseline`) | **68 passed** |

W2b/W2a/W1 congelados: **no** se modificó `validacion_estricta.py`, `testigo.py`,
`clasificacion_storage.py` ni los esquemas.

## 25-30. Gates

| gate | resultado |
|---|---|
| W3 focal (8 ficheros) | **141 passed** |
| `pytest -q` | **2465 passed** |
| `ruff check .` | **verde** |
| `mypy src/dm_agent` | **verde** (75 ficheros) |
| `python scripts/check_linea_base.py` | **verde** |
| `python scripts/check_perfil.py` | **verde** |

## 31. Format

`ruff format --check .` ⇒ **33** ficheros no formateados, **todos preexistentes** (`.qwen/`,
`.scratch/`, `doc/`, `docs/`, `AGENTS.md`): 0 son artefactos W3. W3 no añadió ninguno (todos los
paths W3 pasan `ruff format --check`). Conteo no creció por W3.

## 32-34. Fronteras de pureza

- **Mutación filesystem W3 = 0.** Único hit de grep: un comentario en `fronteras.py` que describe
  que W4 hará la escritura atómica.
- **Coordinadores R1-05 = 0.**
- **Writers S/N/E = 0.**

## 35. W4 boundary

No implementado: coordinador, `begin_unidad`, singleton de `TurnoPendiente`, gate de anidamiento,
creación/actualización/borrado durables de pending, recuperación productiva, ejecución de
clean-abort (`aborto_limpio_permitido`), `PUBLICAR_EFECTO_APLICADO` (sólo construcción en memoria),
publicación atómica, ciclo de vida del commit. Intacto.

## 36. Evidencia

Este documento + `MAPA-NORMATIVO-W3.md` en `.scratch/r1-05-impl/w3/`.

## 37. `git status`

1 tracked modificado (`tests/test_r1_05_baseline.py`), 15 nuevos (6 producto + 9 tests/helper),
untracked preexistentes preservados. **NO commit.**

## 38. Deviations y conocidos

### Moderates conocidos (declarados, no bloquean la pureza de W3)

- **M-1 (e-ter de NORMAL/TOOL).** El esquema de efecto no porta un campo de «rol» del apéndice de
  sesión (`S.user`/`S.assistant`/`tool_result`); la comprobación de cierre observable de
  NORMAL/TOOL se apoya en la **forma** (≥2 apéndices sobre `S`), que el kernel admite («forma
  observable»), pero no distingue el rol. `CONTROL_NUEVA`/`CONTROL_BOOTSTRAP` (CREATE del objetivo)
  y `CONTROL_CIERRE` (≥2 APPEND sobre `N`) se comprueban sin ambigüedad. Un endurecimiento por rol
  exigiría un campo load-bearing nuevo en `EfectoPersistido` — fuera del alcance de W3 (tocaría
  esquemas congelados W1b). Se declara para revisión semántica.
- **M-2 (fold sin bytes).** `frontier_objetivo_esperado` toma la huella del `after_state_esperado`
  sellado (SESSION_PREFIX) cuando no se aportan `bytes_objetivo`; con `bytes_objetivo` la recomputa
  de los bytes reales (verificación independiente). `validar_U` (f-bis.2) compara `session_id`,
  `ruta_relativa`, `byte_offset`, `sha256_cabecera` — la staleness (`byte_offset`) se detecta
  siempre, que es lo que C13 exige. La huella pre-commit de `E` se verifica de forma independiente
  en `verificar_commit_event_confirmado`.
- **M-3 (hashes en tests).** Los `expected` de sha256 se calculan con `hashlib` **independiente** en
  los tests; los fixtures de fold usan una huella local coherente con el offset (el fold puro no
  exige bytes), nunca el helper bajo prueba.

### Desviaciones

- Ninguna desviación de la lista de ficheros previstos por el PLAN §W3.
- `construir_snapshot_aplicado` recibe `effect_seq: int` (en lugar de un objeto efecto), para
  mantener la identidad normativa por `effect_seq` y no por referencia mutable.
- `atribuir_tail` recibe los **bytes** del artifact y la frontera `F` como entero (el prefijo se
  verifica por `verificar_prefijo_confirmado` **antes**, en el llamador), preservando la pureza y
  sin duplicar validación física de W2b.

## 39. HARD STOP

Todo verde:

```
R1-05 W3 IMPLEMENTADA Y VERDE — PENDIENTE SEMANTIC ADJUDICATION REVIEW

VALIDAR_U DISPONIBLE
ATRIBUIR_TAIL ÚNICA AUTORIDAD DISPONIBLE
CLASSIFIERS APPLIED / NOT_APPLIED / UNDECIDABLE DISPONIBLES
FRONTERAS Y ANCLA CONFIRMADA DISPONIBLES COMO LÓGICA PURA
0 MUTACIÓN FILESYSTEM W3
0 COORDINADORES R1-05 ACTIVADOS
0 WRITERS R1-05 ACTIVADOS
W4 BOUNDARY INTACTO
NO commit.
NO W4.
```

---

## 40. Corrección post Semantic Adjudication Review

Detalle en `ADJUDICACION-CORRECCION-SEMANTIC-REVIEW-W3.md`.

- **F-W3-01 CLOSED** (CRITICAL, false APPLIED): `atribuir_tail` materializa `APPLIED` sólo si la
  cola entera queda explicada; bytes extra inexplicados ⇒ `UNDECIDABLE`. Test erróneo corregido
  (`test_ventana_correcta_mas_extra_inexplicado_undecidable`) + casos A-G.
- **F-W3-02 CLOSED** (MODERATE): el after_state sellado es autoridad única; `bytes_objetivo` sólo
  corrobora; contradicción ⇒ `ErrorFrontera`. Casos A-E.
- **F-W3-03 CLOSED** (MODERATE): rol derivable de los bytes canónicos del append sin
  cambiar W1b. Se añade `estado/rol_apendice.py` (`tipo_registro_esperado`) y `validar_U`
  implementa e-ter `NORMAL`/`TOOL` por **rol real** (`tipo` del registro de sesión,
  NK11.4), nunca por cardinalidad. Proxy «≥2 APPEND sobre `S`» eliminado. Sin heurística;
  sin tocar W1b; sin migración. Adjudicación: `ADJUDICACION-SOL-F-W3-03-ROL.md`.
  Cierre: `CIERRE-F-W3-03-ROL.md`.

`pytest -q` = **2506 passed** (baseline previo 2478; +28: 19 de `test_rol_apendice.py`,
+9 netos de e-ter en `test_validar_u.py`, −1 del HARD STOP retirado, +1 de f.3-bis
`payload_destino`). 0 mutación W3; 0 coordinadores; 0 writers; W4 boundary intacto.
W1b diff = vacío; W2 diff = vacío.
NO commit. NO W4.
