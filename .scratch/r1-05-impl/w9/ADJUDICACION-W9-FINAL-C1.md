# ADJUDICACIÓN — R1-05 W9-FINAL-C1 + M1 (corrección post closure review)

> Rol: corrección dirigida en sesión fresca. Sin commit, sin staging, sin W10+.
> HEAD: `9c68eee909dadd4765f325e657ff3f1604eadb29` (sin avanzar).
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK1.3 r.1-bis,
> NK1.3-bis, NK3-ter, NK7.2, NK8.4, NK9.2/9.4, NK11.9); PLAN
> `2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W9.
> Review origen: `VERIFICACION-SOL-FINAL-CLOSURE-W9.md` (ROJO: 1 Critical + 1 Moderate).
> Este documento **no** edita el review ROJO ni la evidencia histórica.

---

## 0. Resultado

```
R1-05 W9 FINAL-C1 CORREGIDO Y VERDE — PENDIENTE MICRO-CLOSURE SOL

W9-FINAL-C1 CLOSED
M1          CLOSED

CONFIRMED HISTORY DERIVADA DE PREDECESSOR M+C
NO NUEVO OFFSET DURABLE  ·  NO NUEVO CAMPO  ·  NO MIGRACIÓN  ·  O/H/C INTACTOS
NO BROAD `except Exception`
K-C1 PRESERVADO  ·  M→C PRESERVADO  ·  COMMIT RETRY IDEMPOTENTE
F-08 INTACTA     ·  W6/W7 INTACTAS   ·  PLAN = 19 WAVES  ·  0 W9-bis  ·  0 W10
```

`pytest -q` → **3062 passed** (3050 baseline + 12 tests nuevos). Gates verdes.

---

## 1. Defecto reproducido (C1) — offsets exactos

Stack productivo real (`SesionInteractiva` + registro real; endpoint LLM simulado):

```
turno 1: NORMAL con hp_xp_aplicar_dano (transición de dominio → evento en E)
         → COMMIT OK
         E = [ daño_aplicado @[0,292) , turno_confirmado C1 @[292,1526) ]
         M.eventos_byte_offset      = 292        (INICIO de C1)
         M.eventos_prefix_sha256    = sha256(E[0:292])
         M.evento_confirmado_id     = C1.id
         len(E) = 1526 = 292 + len(C1)
turno 2: NORMAL simple
         → ErrorPrepareIlegal: COMMIT BLOQUEADO: evento '<daño_aplicado>' no reclamado
           por la unidad (NK7.2)
         → traceback no capturado (REPL muere); U pendiente; turno sigue en 1
```

`E` no cambia en el intento fallido (cero escrituras). El commit de U2 exigía que U2
reclamara el `daño_aplicado` histórico, ya cubierto por el `ConfirmedEventAnchor` de U1
(`H` + `C1`) y por tanto **fuera** de su ownership.

Causa raíz: `cobertura_contigua_eventos` iteraba **todo** `E[0:O]` y sólo reclamaba por
id (`predecessor id` + `EVENT_BACKED` APPLIED de la unidad actual); **no** usaba la
frontera por bytes del predecesor para excluir la historia confirmada
(`estado/commit.py`, función `_ids_reclamados_precommit`).

---

## 2. Decisión arquitectónica (no debilita K-C1)

**NO** se ignora «todo lo anterior al primer evento de la U actual». Se separa
explícitamente:

```
ConfirmedEventAnchor(M, E) = (O, H, CID, C)
  O   = M.eventos_byte_offset         (INICIO de C, no el EOF)
  H   = M.eventos_prefix_sha256       (== sha256(E[0:O]); NO incluye C)
  CID = M.evento_confirmado_id        (== C.id)
  C   = registro que EMPIEZA en O y termina en el separador JSONL

confirmed_history_end  :=  O + len(bytes_canónicos(C))     # DERIVADO, no persistido
```

`cobertura_contigua_eventos(U, raiz, o)` analiza **sólo**:

```
E[ confirmed_history_end(predecesor) : o ]        # `o` = inicio candidato de C2
```

- La **historia confirmada** `E[0:confirmed_history_end]` queda demostrada por `H` +
  `C` (ancla verificada) y **no** se reclama por la U actual.
- La **cola nueva** posterior al ancla **debe** quedar 100 % reclamada por la U actual
  (sus `EVENT_BACKED` APPLIED) antes del COMMIT; un rogue en esa cola bloquea.
- C2 (commit candidate del turno) sigue fuera de `[0:o]` y es efecto de nivel U del
  COMMIT (ownership W5 intacto).

**Sin persistir nada nuevo.** `confirmed_history_end` se deriva en cada COMMIT de
`U.prueba_manifest` (`O`/`H`/`CID`) + los bytes físicos de `E`. No se añade
`eventos_confirmed_end_offset`, `previous_commit_end`, `last_commit_length`,
`historical_event_ids` ni una nueva huella; no se cambia `O`/`H`/`C` ni la semántica de
`eventos_prefix_sha256` (que sigue excluyendo `C`); no hay `version_schema` nuevo ni
migración.

**Fail-closed del ancla** (§8/§11): antes de usar la frontera se verifica
(1) `sha256(E[0:O]) == H`; (2) `O` es boundary de registro; (3) el registro en `O` es un
`Evento` con `id == CID`; (4) `verificar_commit_event_confirmado` (pasos 1-7 del kernel)
—que incluye la igualdad campo a campo `C.datos == M`—. Cualquier fallo ⇒ `(None, motivo)`
y el COMMIT aborta con cero escrituras; **nunca** se degrada a `desde=0`.

---

## 3. Cambios (mínimos, read-only salvo lo indicado)

| fichero | cambio | finding |
|---|---|---|
| `src/dm_agent/estado/ancla_commit.py` | `ResultadoAncla.commit_end` (offset tras `C`) derivado en `verificar_commit_event_confirmado`; se aprovecha la `linea` ya parseada | C1 |
| `src/dm_agent/estado/commit.py` | `cobertura_contigua_eventos` analiza la cola `[confirmed_history_end:o]`; nuevos `_confirmed_history_end` (deriva + fail-closed del ancla) y `_representacion_a_estado`; `_ids_reclamados_actual` reclama **solo** los `EVENT_BACKED` APPLIED de la U actual (ya no mezcla el id del predecesor); `_id_esta_en_prefijo` para el ancla sintética de test W5 | C1 |
| `src/dm_agent/nucleo/turno_durable.py` | helper `_commit` que traduce `ErrorCommit`/`ErrorUnidadDesincronizada` a `ErrorTurnoDurable` (conservando `__cause__`) en el seam de commit | M1 |
| `tests/test_commit_gates.py` | +7 tests W5 focales (historia real, rogue post-C, H corrupta, C ausente/parcial/sustituido, `datos` divergentes) | C1 |
| `tests/_r1_05_harness/w5.py` | fixtures `campaña_con_commit_real` (ancla **REAL**) y `abrir_unidad_normal_sobre` | C1 |
| `tests/test_bucle_producto_e2e.py` | +5 E2E: domain→simple, domain→domain, cadena de 3, rogue no mata REPL (M1), recovery de U de dominio + siguiente commit | C1/M1 |

Ninguna capa de dominio (W6/W7) ni F-08 (`tool_batches`, identidad, `effect_seq`,
`validar_U`, `version_schema=2`) se modifica. `commit.py`/`ancla_commit.py` estaban en
HEAD y ahora se corrigen en su lógica de cobertura/ancla (no se toca el formato durable).

### 3.1 Ancla sintética W5 (compatibilidad de tests)

El fixture histórico `campaña_con_predecesor_confirmado` monta un `M` con
`CID` = último evento **del prefijo** y sin commit event en `O` (no es un
`ConfirmedEventAnchor` completo). Para **no debilitar** los tests K-C1 que usan ese
fixture, `_confirmed_history_end` reconoce ese caso **sólo** cuando `CID` aparece
efectivamente dentro de `E[0:O]`; en un ancla real (CID == `C.id` en `O`) un `C`
ausente/sustituido **falla cerrado**. El producto real nunca usa la ruta sintética.

---

## 4. Evidencia antes/después

| caso | antes (HEAD) | después |
|---|---|---|
| domain → simple (2 commits) | `ErrorPrepareIlegal` + REPL muere | 2 commits, `turno=2`, 0 pending |
| domain → domain | ídem | 2 commits, HP 12→7→4, 0 pending |
| cadena de 3 (domain/simple/domain) | ídem | 3 commits, `turno=3`, 0 pending |
| rogue tras C1 | traceback | mensaje recuperable, pending vivo, 0 escrituras, `turno` sin avanzar |
| C ausente/parcial/sustituido | no cubierto | fail-closed, 0 escrituras |
| H del prefijo alterada | no cubierto | fail-closed, 0 escrituras |
| `C.datos` divergente de `M` | no cubierto | fail-closed, 0 escrituras |
| recovery U dominio pendiente + U siguiente | — | U1 commit + U2 commit, 0 pending |

Tests permanentes (nombre → assert):

- `test_c1_f_historia_real_no_se_reclama` — ancla REAL no reclamada por la U siguiente.
- `test_c1_g_rogue_tras_commit_real_bloquea` — rogue en la cola nueva bloquea (K-C1).
- `test_c1_h_prefijo_confirmado_alterado_falla_cerrado` — `H` mismatch.
- `test_c1_i_commit_event_ausente_falla_cerrado` / `..._j_...parcial` / `..._k_...sustituido`.
- `test_c1_l_commit_event_datos_divergentes_falla_cerrado` — `C.datos != M`.
- `test_e2e_domain_then_simple_two_commits` / `..._domain_two_commits` / `..._three_unit_chain`.
- `test_e2e_rogue_event_no_mata_repl_y_bloquea` — M1 + cobertura.
- `test_e2e_recovery_domain_pending_then_next_unit`.

---

## 5. Sensibilidad (copia aislada `/tmp/c1sens/repo`, restaurada por sha256)

Baseline de los 6 tests = verde. Cada mutación ⇒ **RED**; restaurado y verificado
idéntico al repo (`sha256` commit.py/turno_durable.py coincidentes).

| # | mutación | test | resultado |
|---|---|---|---|
| S1 | `prefijo = datos[:o]` (cobertura `E[0:O]`) | `test_e2e_domain_then_simple_two_commits` | **RED** |
| S2 | `return o` en vez de `commit_end` (empieza en `O`, no tras `C`) | `test_c1_f_historia_real_no_se_reclama` | **RED** |
| S3 | aceptar todo evento (ignorar claims) | `test_c1_g_rogue_tras_commit_real_bloquea` | **RED** |
| S4 | saltar la validación de `H` | `test_c1_h_prefijo_confirmado_alterado_falla_cerrado` | **RED** |
| S5 | saltar la validación canónica de `C` | `test_c1_l_commit_event_datos_divergentes_falla_cerrado` | **RED** |
| M1 | quitar la traducción de `ErrorCommit` | `test_e2e_rogue_event_no_mata_repl_y_bloquea` | **RED** |

---

## 6. Gates (reales)

```
W5 focal (9 ficheros)          → 102 passed
W9 focal (15 ficheros)         →  98 passed
F-08 (consistency + multi)     →  30 passed
W8b / W8a                      →  59 / 25 passed
W7 / W6 / W5 / W4              →  57 / 34 / 102 / 72 passed
W3 / W2 / W1 / W0b             →  27 / 40 / 50 / 15 passed
audit / baseline               →  78 / 41 passed

ruff check src tests scripts            → All checks passed!
ruff format --check src tests scripts   → 283 files already formatted
mypy src/dm_agent                       → Success (88 source files)
python scripts/check_linea_base.py      → ✓
python scripts/check_perfil.py          → ✓
pytest -q                               → 3062 passed
```

---

## 7. Boundaries y no-regresión

- **K-C1 (cobertura)**: preservado — un rogue en la cola nueva (principio/medio/final)
  bloquea con 0 escrituras; `test_c1_a..l` verdes.
- **O/H/C**: intactos. `H` sigue excluyendo `C`; no hay huella de `C`; no se exige
  `len(E) == O + len(C)`.
- **M→C (crash)**: no se toca. `COMMIT_PENDIENTE` completa el append del MISMO evento
  persistido; reintento idempotente (`test_commit_crash.py` verde).
- **F-08**: `tool_batches`, identidad, `effect_seq`, `validar_U`, `version_schema=2` sin
  cambios; `test_tool_multi_batch.py` + `test_kernel_f08_consistency.py` verdes.
- **W6/W7**: sin cambios; `test_w6_domain_transition.py` y
  `test_w9_appends_diferidos.py` verdes.
- **W10+**: 0 (sin bitácora, sin arranque/bootstrap, sin guards W12, sin matriz W13, sin
  migración R1-06). PLAN = 19 waves; 0 W9-bis.
- **M1**: `ErrorPrepareIlegal`/`ErrorCommit`/`ErrorUnidadDesincronizada` en el seam de
  commit se traducen a `ErrorTurnoDurable` conservando `__cause__`; no se captura
  `ErrorUnidad` en bloque (no se ocultan bugs de programación; §28).

---

## 8. Residual honesto

- El ancla sintética de `campaña_con_predecesor_confirmado` (CID en el prefijo, sin `C`
  en `O`) sigue viva **sólo** como fixture de tests W5; el reconocimiento está acotado a
  «CID dentro del prefijo» y no aplica a ningún ancla real.
- No se persiste `confirmed_history_end`: se recalcula en cada COMMIT (coste O(bytes de
  `C`), despreciable). Es deliberado por la decisión §17 (no nuevo campo durable).

Sin commit. Sin staging. Pendiente única: **MICRO-CLOSURE SOL** de W9-FINAL-C1 + M1 +
regresión W5 K-C1.
