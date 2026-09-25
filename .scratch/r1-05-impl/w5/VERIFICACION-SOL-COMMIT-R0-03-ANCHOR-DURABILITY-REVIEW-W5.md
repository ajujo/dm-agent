# VERIFICACIÓN SOL — W5 COMMIT / R0-03 / ANCHOR DURABILITY REVIEW

Ticket: R1-05 — Checkpoint y autosave coherente (C2-LITE)
Wave revisada: **W5 — INTEGRACIÓN R0-03 / COMMIT (+ `turno.confirmar` interna)**
Reviewer: GPT-5.6 Sol (high), contexto fresco, sin fallback.
HEAD: `fe0a4c51ff242b97afb4db0d01caf12ef830f835` (evidence W4). 0 tracked changes previos.
Diff W5: **+419 insertions, 0 deletions** (aditivo real, verificado con `git diff --stat` y
`git diff | grep '^-'` vacío).

Autoridad: `doc/specs/2026-09-22-r1-05-kernel-normativo.md`.
PLAN: `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W5.

NO se editó producto. NO commit. NO W6.

---

## 1. RAW VERDICT

**ROJO — 2 findings CRITICAL, 1 MODERATE, 1 MINOR.**

El COMMIT de W5 **no está gateado por `PREPARE_LEGAL` completo** (NK6.4). Dos condiciones
normativas de `PREPARE_LEGAL` están ausentes de la ruta de commit:

- **K-C1 (CRITICAL):** NK9.2 paso 4-bis (COBERTURA CONTIGUA) **implementado pero nunca invocado**
  (`cobertura_contigua_eventos` es código muerto). El COMMIT confirma sobre eventos ajenos/no
  reclamados en `[0:O]`.
- **K-C2 (CRITICAL):** NK6.4(C) `validar_U ⇒ VÁLIDO/CLASE_A` **no se invoca** en el COMMIT (ni en
  `commit_unidad` ni en `reconciliar_unidad_existente`). El COMMIT confirma unidades cuya forma
  `validar_U` rechaza (N2/N25/e-ter), p. ej. `NORMAL COMPLETA sin el efecto de cierre`.

Todo lo demás del COMMIT —M→C físico, R0-03, ancla, O/H, C.datos==M, timestamp/id, no-duplicado,
partial/wrong C, tail, cleanup, stale-U, W6/W9/W11— es correcto (probes P1-P15 + T/V).

Los dos MODERATE reportados se adjudican: **C-W5-01 = FALSE POSITIVE**; **C-W5-02 = CLOSED**
(era gap de cobertura). Aparece un MODERATE nuevo (strict-EOF/0.b ausente, boundary W11) y un MINOR.

---

## 2. LIFECYCLE MAP (A)

Tabla física real reconstruida desde código + probes (`probes.py`):

| estado inicial | durable mutation | estado físico observable | clasificación | siguiente acción | cleanup |
|---|---|---|---|---|---|
| U `CLASE-A`, M predecesor, C ∉ E | PREPARE: `actualizar_pending_atomico_durable` (3 claves) | U `CLASE-B`; M predecesor; E sin C | (preflight no aplica a CLASE-A) | `preparar_commit` | — |
| U `CLASE-B`, M predecesor, C ∉ E | `turno.confirmar`→R0-03 paso 2 (pendiente), paso 3 (`os.replace` de M) | M == TARGET; E termina en O; C ∉ E | **PREDECESSOR** | 1 despacho R0-03 (paso 5 = append C) | paso 6 unlink pendiente; W5 `unlink U` |
| crash tras paso 3, antes paso 5 | — (M durable, C ausente) | M == TARGET; E == O; C ∉ E | **COMMIT_PENDIENTE** | R0-03 completa append del MISMO C (`reparar` o `_completar_commit_pendiente`) | unlink pendiente + `unlink U` |
| crash tras paso 5 | — | M == TARGET; C en O; C.id ∈ E | **TARGET** | verificar; cero despacho | `unlink U` |
| M no predecesor ni TARGET | — | — | **INVALID** | `RECOVERY_REQUIRED`, cero escrituras | — |

Archivos: `estado_partida.json`=M (escritor único `turno.confirmar`→`guardar_estado_confirmado`
→`escribir_estado_partida_por_texto`); `eventos.jsonl`=E (C apendado por R0-03 paso 5);
`transicion_pendiente.json` (R0-03); `turno_pendiente.json`=U (W4, `unlink` último).

---

## 3. PRECONDITIONS (B/C)

`preparar_commit` ejecuta: `gate_completitud`(A) → `_clasificar_todos_los_efectos`(B, W3 vía
`clasificar_efecto`) → TARGET → commit_event → publica CLASE-B con `_cargar_actual_exigiendo`
(autoridad W4). `commit_unidad` ejecuta `reparar_r0_03` primero, y sólo si CLASE-A hace PREPARE.

**Autoridad CURRENT:** confirmada (`_cargar_actual_exigiendo`; stale ⇒ `ErrorUnidadDesincronizada`,
probe P12). **Re-adjudicación de efectos:** confirmada (probe: efecto no-APPLIED bloquea).
**Frontera==fold:** confirmada (D via `recomponer_target`/`_fronteras_fisicas_ok`).

**TRUTH TABLE `PREPARE_LEGAL` (NK6.4):**

| (A) COMPLETA | (B) todos APPLIED | (C) validar_U VÁLIDO | (D) frontera==fold ∧ bindings | kernel | W5 real |
|---|---|---|---|---|---|
| ✔ | ✔ | ✔ | ✔ | PREPARE | PREPARE ✔ |
| ✘ | — | — | — | NO PREPARE | NO PREPARE ✔ |
| ✔ | ✘ | — | — | NO PREPARE | NO PREPARE ✔ |
| ✔ | ✔ | **✘** | ✔ | **NO PREPARE** | **PREPARE ✘ (K-C2)** |
| ✔ | ✔ | ✔ | ✘ | NO PREPARE | NO PREPARE ✔ (recomponer/fronteras) |

La condición **(C) no se comprueba**: W5 no invoca `validar_U`.

---

## 4. M CONSTRUCTION (D/E)

`M == estado_partida.json` (esquema v2 `EstadoPartida`). **No** hay segundo manifest; grep
`checkpoint.json|manifest.json|confirmed_state.json` = 0 en `src/`. Campos frontier de W3
(`frontier_objetivo_esperado`), `evento_confirmado_id := commit_event.id` derivado ANTES (SK-15),
`O`/`H` = prefijo pre-commit. Probe **AJ**: `M` escrito == `C.datos` campo a campo (15/15).

## 5. C CONSTRUCTION (K)

`construir_commit_event`: `id`=UUID5 puro, `tipo`=tabla NK1.10, `tool`="turno.confirmar",
`datos`=TARGET completo + `campaña_id`/`turno_tx_id` + `fronteras`; serialización =
`Evento.model_dump_json()`+`\n` (serializer real de E). Serializador único en W5 (no hay dos
autoridades de bytes del evento).

## 6. TIMESTAMP / ID (I/J)

`timestamp` recibido sellado por el llamador, persistido en `U.commit_event`; el reintento lo LEE.
Probe **P11**: crash M→C + recovery con `timestamp="T_RETRY"` ⇒ `C.timestamp=="T_SELLADO"`. `id`
UUID5 estable (probe P11 `id=True`). Sin `datetime.now()`/`time.time()` en la ruta de commit/recovery
(grep = 0).

## 7. O / H (F/G)

Probes: E vacío ⇒ O=0; multi-evento ⇒ O==len(bytes); fragmento final ⇒ O==len(bytes);
UTF-8 (`ñáéíóú`) ⇒ O==len(bytes)≠len(str) (P9: O=86, len_str=79). `H=sha256(E[0:O])`.

## 8. ANTI-SELF-REFERENCE (G)

Probe independiente: `H==sha256(prefix)` True; `H!=sha256(prefix+C)` True; verifier acepta H_ok,
rechaza H_wrong; prefijo sustituido (1 byte, igual longitud) ⇒ fail-closed; `C.datos.turno` mutado ⇒
rechazado. `commit_event_sha256` no existe en M.

## 9. C.datos == M (H)

`CAMPOS_ESTADO_PARTIDA` == los 15 campos del esquema real (conjuntos idénticos, sin subset). Probe
PAH: mismo id/datos distintos ⇒ INVALID.

## 10. R0-03 STATES (M)

`guardar_estado_confirmado` (transicion.py, +44 aditivo) reutiliza `_abrir`/`_escribir_por_texto`
(token `estado_partida`)/`_commit`. Orden R0-03 = estado (paso 3) **antes** de eventos (paso 5) —
verificado por crash harness (probe `despues_m`: M turno 1, E 0 bytes). `reparar_r0_03` delega en el
`reparar` existente (sin recovery paralelo). PREDECESSOR/COMMIT_PENDIENTE/TARGET/INVALID mapeados
sin reinterpretar.

## 11. C-W5-01 ADJUDICACIÓN

**FALSE POSITIVE.** `resolver_target_para_preflight` devuelve M cuando `M.evento_confirmado_id ==
commit_id`, pero `preflight_commit` **sigue distinguiendo** COMMIT_PENDIENTE (C ausente) de TARGET
(C presente): probe **PCW501** `preflight_C_ausente=COMMIT_PENDIENTE`, `preflight_C_presente=TARGET`.
No confunde R0-03 TARGET con COMMIT GLOBAL. Preguntas N1-N4: (1) sí; (2) TARGET **exige** C presente
(`evento.id in ids`); (3) la presencia de C se decide en la misma capa preflight; (4) sólo semántica
de recomposición. → **C-W5-01 CERRADO (FALSE POSITIVE)**.

## 12. M-ONLY RECOVERY (O)

Probe **P2**: M==TARGET, C ausente ⇒ COMMIT_PENDIENTE. `test_commit_crash.py` cubre ambas vías
(R0-03 pendiente vivo ⇒ TARGET tras reparar; P ya cerrado ⇒ COMMIT_PENDIENTE). Sin regenerar id/timestamp.
Repetir recovery dos veces: cubierto (P2 + test). **PASS**.

## 13. C PRESENT / ACK FAILURE (P)

Probe **P3**: C exacto ⇒ preflight TARGET, `despachos=0`, `E_igual=True`. No segundo C. **PASS**.

## 14. PARTIAL / WRONG C (Q/R)

Probe **P4** (fragmentos 1 / mitad / len-1) ⇒ **INVALID**; sin append completo detrás; sin truncación;
sin cleanup destructivo. Probe **P5** (same id/wrong datos) ⇒ INVALID. **P6** (correct C LATER, wrong
event at O) ⇒ INVALID (no busca hacia delante). **PAH** mismo id/datos distintos ⇒ INVALID. **PASS**.

## 15. VALID TAIL (S)

Probe **PCW502** (O>0 + prefix + C + tail válido): preflight **TARGET**, `despachos=0`, O estable,
`H==sha256(eb[:O])`, E sin cambios, U retirada. **PASS**.

## 16. CORRUPT TAIL / STRICT EOF (U/V)

Probe **P8**: O>0 + C + basura binaria sin `\n` ⇒ `ancla_w3_ok=True` pero
`validar_eventos_estricto` = **TRUNCADO**. Probe **P8b**: `commit_unidad` con U presente y cola
corrupta ⇒ **COMMIT_OK preflight=TARGET**, U retirada.

**Adjudicación.** El kernel separa dos preguntas (NK11.4-bis): (A) integridad física a EOF (gate 0.b
de `RECUPERAR_UNIDAD`, NK8.3, **W11**) y (B) adjudicación de cola (`atribuir_tail`). El COMMIT
(NK9.2) **no** incluye 0.b; NK14 lo **asume** ejecutado. El PLAN asigna `recuperar_unidad` (NK8.3) a
**W11** y a W4 su esqueleto. Por tanto, que la **ruta de COMMIT de W5** no ejecute 0.b es consistente
con la frontera de wave — **pero** W5 expone `commit_unidad` como punto de cierre y lo usa como
recovery, declarando `TARGET`/`unlink U` sin gate estructural. → **MODERATE (K-M1)**: la puerta 0.b
debe ser propiedad explícita de W11; W5 no debe ser invocable como recovery normativo sin ella. **No
Critical** (no propaga corrupción, no duplica C, no toca `[0:O]`).

## 17. C-W5-02 ADJUDICACIÓN

**CLOSED.** Probe PCW502/T1-T3 (O>0 + prefix real + C exacto + tail válido + crash/recovery): O
sigue siendo comienzo de C, H sólo del prefix, tail no mueve O, sin nuevo C, sin recalcular M, cleanup
único, ancla válida. Era **gap de cobertura**, no defecto de producto (el INVALID del implementador
en P7 previo fue bug de probe: `_apendar_c` sobrescribía E). → **C-W5-02 CERRADO**.

## 18. REPEATED RECOVERY (W)

`test_commit_crash.py::test_recovery_repetida_es_determinista` + P2/P3/P10: 1/2/5 recuperaciones ⇒
determinista, sin crecimiento de E salvo la única C. **PASS**.

## 19. CLEANUP (X)

Orden: R0-03 pendiente (paso 6 de la transición) y `U` (`eliminar_pending_durable`, último). Probe
P3/P8b: `unlink U` tras verificar. **PASS**.

## 20. STALE CURRENT (Y)

Probe **P12**: caller U0 + CURRENT U1 ⇒ `ErrorUnidadDesincronizada`, M turno 0, U intacta. Modelo S1
(monoproceso, GIL) hace imposible el cambio concurrente; sin bypass. **PASS**.

## 21. TurnoConfirmar BOUNDARY (AD)

Clase existe; `capacidad="INTERNAL"` informativa. Registro productivo: `grep` en `registro.py`,
`herramientas/__init__.py`, `nucleo/` = **0 referencias**. `esquemas_disponibles` no la incluye. Gate
de capacidad **no** activado (W8b). **PASS**.

## 22. W6 BOUNDARY (AE/AF/AG)

`grep` producers generales S/N/E/CREATE: 0 en W5. `guardar_estado_confirmado` es el writer mínimo del
commit (responsabilidad W5). `registrar_evento` (R0-03) sólo se usa para el C persistido en
COMMIT_PENDIENTE. Una sola autoridad final de escritura de C. **PASS**.

0 GENERAL W6 PRODUCERS. 0 MAIN-LOOP. 0 STARTUP.

## 23. EMPIRICAL PROBES (AN)

Ejecutados en `.scratch/r1-05-impl/w5/probes-review/probes.py` (sin editar producto):

| probe | resultado |
|---|---|
| P1 M predecesor | (CLASE-A: preflight INVALID; vía commit_unidad PREPARE→PREDECESSOR) |
| P2 M-only | **COMMIT_PENDIENTE** |
| P3 C exact/ack | **TARGET**, despachos 0, E igual |
| P4 partial (1/mitad/len-1) | **INVALID** (sin append, sin truncación) |
| P5 same id/wrong datos | **INVALID** |
| P6 correct C later | **INVALID** |
| P7 O>0+C+tail válido | **TARGET**, O estable, H solo prefix |
| P8 O>0+C+tail corrupto | ancla W3 OK, strict EOF **TRUNCADO** (K-M1) |
| P9 UTF-8 | O=86 bytes ≠ 79 chars |
| P10 retry 3× | 1 evento, ids únicos |
| P11 ts/id | T_SELLADO conservado, id estable |
| P12 stale U | ErrorUnidadDesincronizada, M intacto |
| P14 M visible post-replace | COMMIT_PENDIENTE en retry |
| P15 C visible | C byte-exacto, id OK |
| **PCAH** id colisión | INVALID |
| **PAJ** M==C.datos | 15/15 iguales |
| **PCOBERTURA** evento ajeno en [0:O] | **COMMIT OK = DEFECTO (K-C1)** |
| **PE-TER** NORMAL COMPLETA sin cierre | **COMMIT OK = DEFECTO (K-C2)** |

## 24. TEST SENSITIVITY (AM)

71 tests focales. **Presentes:** H excluye C, O byte, M→C crash, C present/ack, partial C, wrong C,
ts/id, no-duplicate, stale U, O>0+tail (parcial), cleanup crash. **FALTAN:** NK9.2 4-bis
(cobertura) — ningún test; NK6.4(C) `validar_U` en el COMMIT — ningún test; strict-EOF/corrupt-tail
definido como gate W11. Los dos huecos coinciden con los Critical.

## 25. GATES (AQ)

| gate | resultado |
|---|---|
| W5 focal (8 ficheros) | **71 passed** |
| W4 (`test_coordinador_*`, aborto) | 97 passed |
| W3 (7 ficheros) | 172 passed |
| W2b/W2a/W0b/W1 | 167 passed |
| audit rutas mutación | 63 passed |
| `ruff check` tracked (`git ls-files`) | **All checks passed!** |
| `ruff check` paths W5 | **All checks passed!** |
| `ruff check .` | 24 errores, **todos** en `.scratch/**` untracked (probes W4 + review) |
| `mypy src/dm_agent` | Success, 81 files |
| `check_linea_base` | ✓ |
| `check_perfil` | ✓ |
| `pytest -q` | **2674 passed** |

## 26-30. FINDINGS

### K-C1 — CRITICAL: NK9.2 paso 4-bis (COBERTURA CONTIGUA) no se ejecuta

- **Cláusula:** NK9.2 paso 4-bis (`cualquier byte NO explicado o evento VÁLIDO NO reclamado ->
  COMMIT BLOQUEADO: INVALID/UNDECIDABLE + RECOVERY_REQUIRED, cero escrituras`); NK7.2.
- **Reproducción (PCOBERTURA):** escribir un `Evento` ajeno (no reclamado) como primer registro de
  `E`; `commit_unidad(...)` ⇒ `COMMIT_OK preflight=PREDECESSOR`, `M.turno=1`. La función
  `cobertura_contigua_eventos` (implementada) devuelve `(False, "evento 'ajeno' no reclamado")`
  pero **nunca se llama** (grep = sólo definición/`__all__`).
- **Corrección mínima:** invocar `cobertura_contigua_eventos(u, self.raiz, o=O)` en `commit_unidad`
  (paso 4-bis) antes del despacho; si `not ok` ⇒ `RECOVERY_REQUIRED`, cero escrituras. Añadir test
  que bloquee un evento ajeno en `[0:O]`.

### K-C2 — CRITICAL: NK6.4(C) `validar_U` no se ejecuta en el COMMIT

- **Cláusula:** NK6.4(C) (`los invariantes vigentes de U se cumplen ahora (validar_U ⇒ VÁLIDO/CLASE_A)`);
  NK9.3 paso 0 (`exigir PREPARE_LEGAL(U)`); N2 (toda salida de productor durable pasa `validar_U`);
  NK12.2 e-ter.
- **Reproducción (PE-TER):** `U` `NORMAL` con `fase_ejecucion=COMPLETA` y **sin** el efecto de cierre
  `S.assistant`. `gate_completitud` ⇒ `(True, '')` (0 efectos ⇒ vacuously APPLIED);
  `validar_U` ⇒ `ok=False` (e-ter). `commit_unidad(...)` ⇒ `COMMIT_OK preflight=PREDECESSOR`,
  `M.turno=1`. Igual en `reconciliar_unidad_existente` ⇒ `RECONCILIADO`.
- **Corrección mínima:** invocar `validar_U(ContextoValidacion(campaña_id=...), u)` en
  `preparar_commit` (paso 0) y en `reconciliar_unidad_existente`; si no es `CLASE_A`/`CLASE_B` ⇒
  `ErrorPrepareIlegal`/`RECOVERY_REQUIRED`, cero escrituras. Añadir test e-ter.

### K-M1 — MODERATE: gate estructural 0.b (strict EOF) fuera de W5 pero W5 cierra como recovery

- **Cláusula:** NK8.3 paso 0.b / NK11.4-bis (A) / NK14 convención.
- **Reproducción (P8b):** cola corrupta tras C + U presente ⇒ `commit_unidad` ⇒ `COMMIT_OK TARGET`,
  U retirada, sin gate estructural. `validar_eventos_estricto` = TRUNCADO.
- **Corrección mínima:** documentar/garantizar que 0.b es propiedad de W11 y que `commit_unidad` no
  es el punto de entrada de recovery normativo; o bien prefijar `commit_unidad` con la validación
  estructural cuando se use como recovery. No es Critical (no propaga corrupción ni duplica C).

### K-min1 — MINOR: `preflight_commit` público sobre `CLASE-A` devuelve `INVALID`

- `preflight_commit(u)` con `U` `CLASE-A` devuelve `INVALID` (NK9.4 dice que una `CLASE-A` no entra
  aquí: se recupera por NK8.3). La ruta real (`commit_unidad`) PREPARA primero, así que no afecta
  comportamiento; es una ambigüedad de API (debería señalar «no aplicable»).

### False positives / referencias

- **C-W5-01:** FALSE POSITIVE (ver §11).
- **C-W5-02:** CLOSED (ver §17).
- `ruff check .` 24 errores: **no** finding W5 (sólo `.scratch/**` untracked).

## 31. ADJUDICATED VERDICT

**R1-05 W5: NO APROBADO.**

- K-C1 **CRITICAL** (cobertura contigua NK9.2 4-bis ausente).
- K-C2 **CRITICAL** (`validar_U` NK6.4(C)/N2 ausente).
- K-M1 MODERATE (strict EOF 0.b / frontera W11).
- K-min1 MINOR.
- C-W5-01 FALSE POSITIVE; C-W5-02 CLOSED.

El resto del COMMIT (M→C, R0-03, ancla, O/H, C.datos==M, timestamp/id, no-duplicado, partial/wrong
C, tail válido, cleanup, stale-U, W6/W9/W11) es correcto. Los 2674 tests pasan porque los dos gates
faltantes **no tienen cobertura**: los tests existentes no ejercitan cobertura contigua ni `validar_U`
sobre el COMMIT.

Frontera: **NO se editó producto. NO commit. NO W6.** Corregir K-C1/K-C2 (y, si se desea, K-M1/K-min1)
mediante la corrección mínima indicada y re-verificar.
