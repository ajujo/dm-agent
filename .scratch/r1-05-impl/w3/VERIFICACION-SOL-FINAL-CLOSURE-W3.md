# VERIFICACIÓN SOL — R1-05 W3 FINAL CLOSURE REVIEW

Revisor: GPT-5.6 Sol (contexto fresco, sin fallback). **NO editar. NO commit. NO W4.**
Alcance: **solo** cierre de W3 (F-W3-01 / F-W3-02 / F-W3-03 post-corrección). No es un
tercer review general de W3.

Autoridad: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK1.3, NK1.5-ter, NK1.6,
NK1.7-bis, NK1.11-bis, NK3-bis/NK3-ter, NK5.1, NK6.4, NK7.3/NK7.4, NK11.4/NK11.4-bis,
NK12.2). PLAN `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W3.
SPEC v9: no normativa.

HEAD observado: `fd08127` (`test: registra evidencia de cierre W2b R1-05`). Árbol de trabajo
con 6 módulos producto W3 + 8 tests + helper untracked, y 1 tracked modificado
(`tests/test_r1_05_baseline.py`, retirada de símbolos W3). **No se editó nada.**

Los cuatro invariantes load-bearing congelados: (1) tail inexplicado nunca conserva falso
`APPLIED`; (2) `after_state` sellado y `bytes_objetivo` no producen dos fronteras distintas;
(3) e-ter NORMAL/TOOL usa el rol REAL `tipo` derivado de bytes canónicos sellados;
(4) `ConfirmedEventAnchor` O/H/C intacto y no autorreferencial.

---

## 1. Raw verdict

```
R1-05 W3 FINAL CLOSURE APROBADO

F-W3-01 CERRADO  (reproducción independiente: A1-A5 verdes; el test corregido HABRÍA
                  fallado con el código anterior — probado por simulación de la rama
                  antigua: APPLIED -> UNDECIDABLE)
F-W3-02 CERRADO  (reproducción independiente: B1-B6 verdes; autoridad única = after_state
                  sellado; bytes contradictorios/de longitud menor/ausencia de huella ⇒
                  ErrorFrontera, con o sin bytes)
F-W3-03 CERRADO  (reproducción independiente: F1-F10, G1-G3, H1-H4, E1-E5 verdes; rol =
                  campo `tipo` de bytes canónicos sellados, sin proxy cuantitativo)

0 FALSE APPLIED CONOCIDOS
0 CRITICAL  0 MODERATE  2 MINOR (documentación/dead-code, ya adjudicados)

W1b diff = VACÍO. W2 diff = VACÍO. MIGRATION = NONE. NAMESPACE_R1_05 en scope W3 (retirada
legítima del baseline). 0 MUTACIÓN FILESYSTEM. 0 COORDINADORES / 0 WRITERS. W4 BOUNDARY
INTACTO.

Gates: W3 focal 182 passed · W2b 112 · W2a 41 · ruff OK · mypy 76 OK · check_linea_base ✓ ·
check_perfil ✓ · pytest -q 2506 passed · ruff format W3 17/17 OK (global 33 preexistentes, 0 W3).
```

---

## 2. F-W3-01 closure — `atribuir_tail`

**Inspección del código real** (`src/dm_agent/estado/atribucion.py`). Los matches se acumulan
en `aplicados_provisionales` (lista de `effect_seq`); la materialización `APPLIED` sólo ocurre
si `cursor == p` (cola enteramente explicada). Ramas:

- `p == f` ⇒ `SIN_COLA`, todos `NOT_APPLIED` (sin provisionales).
- mismatch con `cursor == p` ⇒ provisionales `APPLIED`, actual `NOT_APPLIED`, posteriores
  `UNDECIDABLE` (regla dura 3).
- mismatch con `cursor < p` ⇒ provisionales + actual + posteriores `UNDECIDABLE`.
- **rama final `cursor < p` tras agotar efectos ⇒ todos los provisionales `UNDECIDABLE`**
  (motivo `"bytes extra no explicados (nunca APPLIED…)"`).
- `cursor == p` al agotar ⇒ provisionales `APPLIED`, estado `COMPLETA`.

Ningún match temprano es `APPLIED` irreversible. Correcto frente a NK5.1 (N10), NK11.4-bis B
reglas 2/4, N31, K6/H4/M23.

**Reproducción independiente** (probes sobre los módulos reales, fixtures sin usar el helper
bajo prueba):

| caso | input | resultado |
|---|---|---|
| A1 | 1 APPEND casa, sin bytes extra | `COMPLETA {0: APPLIED}` ✔ |
| A2 | 1 APPEND casa + bytes posteriores | `PARCIAL {0: UNDECIDABLE}` ✔ |
| A3 | 2 APPEND casan + bytes posteriores | `PARCIAL {0: UNDECIDABLE, 1: UNDECIDABLE}` ✔ |
| A4 | bytes inexplicados antes del siguiente efecto | `PARCIAL {0: UNDECIDABLE, 1: UNDECIDABLE}` ✔ |
| A5 | descomposición exacta completa | `COMPLETA {0: APPLIED, 1: APPLIED}` ✔ |
| A6 | listas reordenadas, `effect_seq` igual | mismo mapa (test `test_reordenar_listas…` + determinismo) ✔ |

**Test defectuoso localizado.** `tests/test_atribuir_tail.py::test_ventana_correcta_mas_extra_inexplicado_undecidable`
ahora espera `UNDECIDABLE` para `effect_seq=0` y `estado PARCIAL` (ya no codifica el bug).

**Sensibilidad del test (obligatorio).** Simulando la rama ANTIGUA (provisionales materializados
`APPLIED` en la rama final) con el mismo input `PREFIJO + seg + b"EXTRA"`:

```
ACTUAL : PARCIAL {0: 'UNDECIDABLE'}   (test pasa)
ANTIGUO: PARCIAL {0: 'APPLIED'}       (test HABRÍA FALLADO)
```

⇒ al menos un test por finding habría fallado con la implementación anterior. **F-W3-01 CLOSED.**

---

## 3. F-W3-02 closure — `frontier_objetivo_esperado`

**Inspección del código real** (`src/dm_agent/estado/fronteras.py`). `_huella_del_fold` toma la
autoridad del **estado sellado** (`_huella_sellada` → `after_state_esperado` SESSION_PREFIX) y
`bytes_objetivo` **sólo corrobora**:

- huella sellada ausente ⇒ `ErrorFrontera` **incondicional** (con o sin bytes);
- `bytes_objetivo` presente y `nuevo_offset > len(bytes)` ⇒ `ErrorFrontera`;
- `bytes_objetivo` presente y `sha256(bytes[:offset]) != sellada` ⇒ `ErrorFrontera`;
- en caso coherente se devuelve **la sellada** (idéntica al camino sin bytes).

No existe código equivalente a `if bytes_objetivo: return recomputada else: return sellada`.
Ni `validar_U` (f-bis.2) ni `construir_snapshot_aplicado` tienen una segunda interpretación:
ambos pasan por `_huella_sellada`.

**Reproducción independiente** (probes):

| caso | input | resultado |
|---|---|---|
| B1 | `after_state` sin bytes | frontera `F` (offset 15, huella sellada) ✔ |
| B2 | mismo `after_state` + bytes coherentes | **exactamente** `F` (`sin == con`, == `sha256(bytes)`) ✔ |
| B3 | bytes misma longitud, hash distinto | `ErrorFrontera` (fail-closed) ✔ |
| B4 | longitud distinta (menor) | `ErrorFrontera` (fail-closed) ✔ |
| B5 | huella sellada ausente (kernel la exige) ± bytes | `ErrorFrontera` **en ambos** casos ✔ |
| B6 | `validar_U` (con bytes) vs `construir_snapshot_aplicado` (sin bytes) | misma frontera (`15 6bfba15b8312`) ✔ |

Las huellas de los probes se calcularon con `hashlib` independiente. **F-W3-02 CLOSED.**

---

## 4. F-W3-03 closure — rol e-ter desde bytes canónicos

**Inspección.** `src/dm_agent/estado/rol_apendice.py` deriva el rol EXCLUSIVAMENTE del campo
normativo `tipo` del registro de sesión, con vocabulario cerrado de NK11.4
(`user`/`assistant`/`tool_call`/`tool_result`; `sesion` es cabecera, no rol). El wiring en
`validador_u.py` (`_roles_apéndices_sobre` → `tipo_registro_esperado`) NO usa `transition_kind`,
`writer_family`, `Operacion.nombre`, `effect_kind`, posición ordinal ni cantidad de APPEND como
autoridad del rol.

**Cadena de binding (D).** `EfectoPersistido` → `prueba.bytes_canonicos_hex` (bytes A) →
`replay_envelope.payload_destino` (obligado == A por NK1.5-ter) → registro canónico →
`campo tipo` → rol → `after_state_esperado` del **mismo** efecto (`SESSION_PREFIX` sella
`sha256(prefix + A)`). Confirmado: un solo `A` en toda la cadena; `payload_destino` no es
autoridad alternativa (contradicción ⇒ fail-closed); no se lee filesystem; no se usa estado
observado W2b para descubrir intención. Puro.

---

## 5. f.3-bis (E) — igualdades de bytes del APPEND

`_validar_bytes_append` (en `validar_u.py`) obliga a que no diverjan silenciosamente
`bytes_canonicos_hex` (autor único), `bytes_len`, `payload_sha256`, `payload_destino` y
`offset_final_esperado` (este último en el esquema).

| caso | input | resultado |
|---|---|---|
| E1 | todo coherente | válido (`ok=True`) ✔ |
| E2 | `payload_destino` distinto | `INVALID` — `"payload_destino != bytes_canonicos_hex (dos autoridades…)"` ✔ |
| E3 | `bytes_len` incorrecto | `INVALID` — `"bytes_len != len(bytes_canonicos_hex)"` ✔ |
| E4 | `payload_sha256` incorrecto | `INVALID` — `"payload_sha256 != sha256(…)"` ✔ |
| E5 | hex inválido | `INVALID` — `"bytes_canonicos_hex no es hex válido"` ✔ |

Ningún campo se convierte en autoridad alternativa. **f.3-bis OK.**

---

## 6. Role parser fail-closed (F)

Ataque directo a `tipo_registro_esperado`:

| caso | input | resultado |
|---|---|---|
| F1 | `tipo=user` | `'user'` ✔ |
| F2 | `tipo=assistant` | `'assistant'` ✔ |
| F3 | `tipo=tool_call` (nombre_api+argumentos) | `'tool_call'` ✔ |
| F4 | `tipo=tool_result` (nombre_api+ok+resultado) | `'tool_result'` ✔ |
| F5 | `tipo` desconocido (`system`) | `ErrorRolApendice` (fuera de vocabulario) ✔ |
| F6 | JSON inválido | `ErrorRolApendice` ✔ |
| F7 | header `sesion` | `ErrorRolApendice` (no es rol de append) ✔ |
| F8 | APPEND FORMA B / residuo 104 | `ErrorRolApendice` (sin bytes ⇒ no demuestra rol) ✔ |
| F9 | efecto no APPEND (CREATE) | `ErrorRolApendice` ✔ |
| F10 | contradicción `payload_destino`/bytes canónicos | `ErrorRolApendice` ✔ |

Sin fallback a `UNKNOWN`, `None`, ni «primer tipo parecido». Todos fail-closed. **OK.**

---

## 7. NORMAL (G) — NK12.2 e-ter literal

La implementación exige, para `NORMAL COMPLETA`, la **inscripción** de un append sobre `S` cuyo
`tipo` (rol) sea `assistant`. Probes con MISMA forma estructural / counts, cambiando sólo el
`tipo` en los bytes:

| caso | bytes de cierre | resultado |
|---|---|---|
| G1 | `user`+`assistant` | `ok=True` ✔ |
| G2 | `user`+`user` | `ok=False`, motivo `assistant` ✔ |
| G3 | `user`+`tool_result` (near-miss) | `ok=False`, motivo `assistant` ✔ |
| GX | `assistant` solo | `ok=True` (el kernel NO exige `S.user`) ✔ |
| GX | `assistant`+`assistant` | `ok=True` (el kernel NO lo prohíbe) ✔ |

No se añaden requisitos que el kernel no escriba. **OK.**

## 8. TOOL (H) — NK12.2 e-ter literal

Exige la inscripción de un append sobre `S` con rol `tool_result`:

| caso | bytes de cierre | resultado |
|---|---|---|
| H1 | `tool_call`+`tool_result` | `ok=True` ✔ |
| H2 | `assistant` en su lugar | `ok=False` ✔ |
| H3 | `user` en su lugar | `ok=False` ✔ |
| H4 | mismos counts / effect kinds, sólo cambia `tipo` | el resultado e-ter cambia correctamente (H1 vs H2/H3) ✔ |

No se infiere rol por posición (test `test_eter_effect_seq_ordena_roles_no_el_orden_fisico`:
rol `assistant` en suboperación con `effect_seq=0` y `user` como operación con `effect_seq=1`
⇒ e-ter satisfecha). **OK.**

**Nota normativa (docstring vs comportamiento).** El docstring de `_validar_cierre_observable`
dice «`APPLIED`», pero el código no filtra por `estado` (filtra por **inscripción** de rol). Se
verificó que un `NORMAL COMPLETA` con el append `assistant` inscrito en `INTENT`/`NOT_APPLIED`/
`UNDECIDABLE` (CLASE-A, frontera del fold coherente) es **aceptado** (`ok=True`). Esto es
**correcto** frente a NK3-ter («producido ... TODOS sus efectos obligatorios ... pendiente de
**inscribir**») y NK6.4 punto 5 («la fase puede ser `COMPLETA` con efectos aún no adjudicados
(crash entre ambas) ... recuperación normal, no forma inválida»). Exigir `APPLIED` en e-ter
habría **rechazado un estado durable legal**, el error opuesto. La imprecisión es de redacción
del docstring, no normativa. → Minor (ver §13).

---

## 9. No proxy cuantitativo (I)

`rg '>= *2|len\(|count\('` en `validador_u.py` y `rol_apendice.py` — adjudicación de cada hit:

| hit | adjudicación |
|---|---|
| `validador_u.py:235/238` `len(op_seqs)/len(sub_seqs)` | contigüidad de ordinales (f-bis.1), no rol |
| `validador_u.py:264` (docstring f.3-bis) | igualdades de bytes, no rol |
| `validador_u.py:306/307` `bytes_len != len(bytes)` | f.3-bis (longitud de bytes), no rol |
| **`validador_u.py:403`** `len(_apéndices_replayable_sobre(u, _ruta_narrativa(u)))` con `n_apends < 2` | **condición LITERAL de `CONTROL_CIERRE` sobre `N`** (kernel NK12.2 e-ter: «CONTROL_CIERRE con `COMPLETA` y con menos de dos `APPEND_BACKED` sobre `N`»; NK3-ter línea 1260: «2 × `APPEND_BACKED` a `N`»). Acotada a `N`; **no** sustituye `assistant`/`tool_result` sobre `S`. PERMITIDA |
| `validador_u.py:462` `len(planes_ord)` | ordinales de planes, no rol |
| `validador_u.py:494` `len(seqs) != len(set(seqs))` | unicidad de `effect_seq` (C8), no rol |
| `rol_apendice.py:172` `texto.count("\n") != 1` | unicidad de línea del registro (NK1.6), no rol |

El proxy «≥2 APPEND sobre `S`» de NORMAL/TOOL está **retirado**. **I OK.**

---

## 10. Observational difference (J)

Test `test_eter_normal_observational_difference_bytes` congela que U1 (`user`+`assistant`) y U2
(`user`+`user`) **no** son observacionalmente equivalentes. Probe independiente:

```
model_dump differs        : True
bytes_canonicos_hex differ: True
payload_destino differ    : True
bytes_len differ          : True
payload_sha256 differ     : True
validar_U distinguishes   : True  vs  False
```

Los cuatro campos de bytes (W1b) difieren ⇒ **NO observational equivalence**. Por tanto
**W1b CHANGE = NONE** (no hizo falta ampliar el esquema; confirmado también por `git diff` vacío
en §11).

---

## 11. Test sensitivity (R)

| finding | test de regresión | ¿habría fallado con la impl. anterior? |
|---|---|---|
| false APPLIED | `test_ventana_correcta_mas_extra_inexplicado_undecidable` (+ A3/A4) | **SÍ** — probado por simulación de la rama antigua: `APPLIED` vs `UNDECIDABLE` |
| frontier contradiction | `test_fold_bytes_contradictorios_mismo_length_fail_closed` / `…_longitud_menor…` | **SÍ** — la impl. anterior devolvía la recomputada sin cross-check (findings reproducidos en el review previo: `5322fe…` vs `6bfba1…`); ahora `ErrorFrontera` |
| assistant vs user | `test_eter_normal_completa_mismos_effects_user_en_lugar_de_assistant_invalid` | **SÍ** — el proxy ≥2 aceptaba U2 (`user`+`user`); ahora `INVALID` |
| tool_result vs otro tipo | `test_eter_tool_completa_sin_tool_result_invalid` | **SÍ** — el proxy ≥2 aceptaba `tool_call`+`tool_call`; ahora `INVALID` |
| f.3-bis | `test_validar_u_payload_destino_contradictorio_invalid` | **SÍ** — el check no existía; ahora `INVALID` |

Probado por lógica/probe sin editar código.

---

## 12. Anchor smoke (L)

`ancla_commit.py` **no editado** (mtime 09:14, el más antiguo; CIERRE §5). Cuatro propiedades
congeladas (tests `test_ancla_*`, 17 passed):

- **L1** O = inicio EXACTO de C (`test_ancla_o_es_inicio_no_fin`: `O + len(C) < len(E)`).
- **L2** H = `sha256(bytes BEFORE C)` (`test_anti_autorreferencia_hash_excluye_c`).
- **L3** `C.datos == M` campo a campo (`test_ancla_datos_mutados_campo_a_campo_roto`,
  `…_campo_omitido_roto`, `…_campo_extra_informativo_no_rompe`).
- **L4** tail válido posterior a C no invalida el anchor (`test_ancla_con_tail_posterior_valido_ok`).

**Anti-regresión:** `H == sha256(prefijo)` **y** `H != sha256(P + C)` (inclusivo) ⇒
`sha256(prefix + C)` NO valida como `eventos_prefix_sha256` (`test_anti_autorreferencia_hash_excluye_c`).
No autorreferencial. **OK.**

---

## 13. Findings

### Critical
Ninguno.

### Moderate
Ninguno.

### Minor

- **N-1 (documentación).** El docstring de `_validar_cierre_observable` (`validador_u.py:376-388`)
  redacta el cierre NORMAL/TOOL como «existe un efecto **`APPLIED`** cuyo append … rol
  `assistant`/`tool_result`», pero el código no filtra por `estado` (filtra por **inscripción**
  de rol). El comportamiento es **correcto** (NK3-ter «inscribir»; NK6.4 punto 5 permite
  `COMPLETA` con efectos no adjudicados), y exigir `APPLIED` sería un error. No es defecto de
  comportamiento; es imprecisión de redacción. No bloquea.
- **N-2 (dead code, F-W3-04 previo).** `_BaseFold` (`fronteras.py:91`) y `_efectivo_por_seq`
  (`fronteras.py:264`) no se usan. Ya adjudicado como Minor no corregido; dead code previo, fuera
  de las tres correcciones.

### Adjudicados como no-reabribles (según encargo)
- `INTEGRITY_ERROR` permanece como resultado de clasificador, separado del enum de estado del
  efecto (`ESTADOS_EFECTO_VALIDOS = {INTENT, APPLIED, NOT_APPLIED, UNDECIDABLE}`; `INTEGRITY_ERROR`
  ∉). **Verificado**, sin finding.
- `NAMESPACE_R1_05` en scope W3 (baseline lo retiró legítimamente). **Verificado**.
- Format global 32→33 explicado (0 W3). **Verificado** (global 33, 0 W3).

---

## 14. Gates

| gate | resultado |
|---|---|
| W3 focal (validar_u, matriz K-A, rol, classifiers, attribuir_tail, fronteras, pureza, ancla, identidad) | **182 passed** |
| W2b (`validacion_estricta_*`, `inventario_testigo`, `clasificacion_storage`) | **112 passed** |
| W2a (`io_durable`, `io_durable_crash`) | **41 passed** |
| `ruff check .` | **All checks passed** |
| `mypy src/dm_agent` | **Success: 76 source files** |
| `python scripts/check_linea_base.py` | **✓** |
| `python scripts/check_perfil.py` | **✓** |
| `pytest -q` | **2506 passed** |
| `ruff format --check` (17 paths W3) | **17 files already formatted** |
| `ruff format --check .` (global) | 33 preexistentes, **0 W3** |

Nota: el reporte declaraba 181 focales; el subset ejecutado aquí (9 ficheros) da 182. Diferencia
por composición del subset, no por regresión; se adjudica por paths ejecutados.

---

## 15. Purity / W1b / W2 / W4 boundary

- **Purity (O).** `grep -E 'open\(|\.write|replace|link|unlink|fsync|mkdir|touch'` en los 6
  módulos producto W3 ⇒ único hit: un **comentario** en `fronteras.py:14` («la escritura atómica
  (`fsync` + `replace` + `fsync(dir)`) la hará W4»). **0 mutación filesystem**.
  `test_w3_no_muta_filesystem` + `test_snapshot_no_toca_el_u_original` verdes. Interpretar bytes
  contenidos en `U` = permitido.
- **W1b/W2 frozen (P).** `git diff -- src/dm_agent/esquemas/unidad.py` ⇒ **vacío**.
  `git diff -- validacion_estricta.py testigo.py clasificacion_storage.py io.py` ⇒ **vacío**.
  **Sin nueva migración** (`scripts/migraciones/` sólo `001_estado_partida_v1_a_v2.py`).
- **W4 boundary (Q).** Ausentes coordinador, orquestación de recovery, persistencia de pending,
  ejecución de clean-abort, publicación atómica efecto/frontera, ciclo de vida del commit,
  writers S/N/E. Los hits de `PUBLICAR_EFECTO_APLICADO`/`recovery`/`coordinador` son
  **docstrings/comentarios** (`fronteras.py`, `unidad.py` frozen) o del W2b congelado
  (`testigo.py`); ninguno es código W4. Todo W3 es lógica pura.
- **F-W3-01/F-W3-02 no regresión (K).** `atribucion.py` y `fronteras.py` con mtime 09:47, anteriores
  a los ficheros F-W3-03 (`validador_u.py` 10:10, `rol_apendice.py` 10:13); el CIERRE §5 los
  declara intactos y los probes A (F-W3-01) y B (F-W3-02) re-ejecutados aquí pasan. No reabrir
  diseño.

---

## 16. Adjudicated verdict

```
F-W3-01 CLOSED
F-W3-02 CLOSED
F-W3-03 CLOSED
```

- tail inexplicado ⇒ fail-closed (`UNDECIDABLE`, nunca `APPLIED`): **confirmado** (A1-A5 + simulación antigua).
- frontier sellada es autoridad única: **confirmado** (B1-B6).
- bytes contradictorios ⇒ fail-closed: **confirmado** (B3-B5, E2-E4).
- rol e-ter deriva de `tipo` en bytes canónicos sellados: **confirmado** (F1-F10, G, H).
- f.3-bis impide autoridades de bytes divergentes: **confirmado** (E1-E5).
- NORMAL/TOOL implementan NK12.2 literal sin gramática adicional: **confirmado** (G, H).
- `ConfirmedEventAnchor` O/H/C intacto y no autorreferencial: **confirmado** (L1-L4 + anti-regresión).
- W1b unchanged · W2 unchanged · **confirmado** (diff vacío).
- 0 mutación · 0 W4 · **confirmado**.

**0 Critical · 0 Moderate · 2 Minor (N-1 documentación, N-2 dead-code previo).**

```
R1-05 W3 FINAL CLOSURE APROBADO

F-W3-01 / F-W3-02 / F-W3-03 CERRADOS

0 FALSE APPLIED CONOCIDOS

VALIDAR_U APROBADO
ATRIBUIR_TAIL APROBADO
CLASSIFIERS SEMÁNTICOS APROBADOS
ROL e-ter DERIVADO DE BYTES CANÓNICOS APROBADO
CONFIRMED PREFIX / CONFIRMED EVENT ANCHOR APROBADOS

0 MUTACIÓN W3
0 COORDINADORES / 0 WRITERS
W4 BOUNDARY INTACTO

LISTO PARA COMMIT W3
```

**NO se editó ningún fichero. NO commit. NO W4.**
