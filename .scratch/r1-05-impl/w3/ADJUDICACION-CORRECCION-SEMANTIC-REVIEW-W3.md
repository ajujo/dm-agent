# ADJUDICACIÓN — CORRECCIÓN POST SEMANTIC ADJUDICATION REVIEW (R1-05 W3)

Ciclo de corrección sobre el review `VERIFICACION-SOL-SEMANTIC-ADJUDICATION-REVIEW-W3.md`
(no modificado). No W4, no commit, no tocar PLAN/kernel/SPEC, no reabrir W0-W2.

## Findings y disposición

| finding | severidad | disposición |
|---|---|---|
| F-W3-01 | CRITICAL/BLOCKER | **CLOSED** — corregido en `atribucion.py` |
| F-W3-02 | MODERATE | **CLOSED** — corregido en `fronteras.py` |
| F-W3-03 | MODERATE | **CLOSED** — rol derivado de bytes canónicos W1b (ver §resolución y `CIERRE-F-W3-03-ROL.md`) |
| F-W3-04 | MINOR | no corregido (dead code; sin necesidad directa) |
| F-W3-05 | MINOR | no corregido (explicado: evidencia W2b, no W3) |

False positives CLOSED por el review, no tocados: `INTEGRITY_ERROR` normativo y separado
del estado del efecto; `NAMESPACE_R1_05` en scope W3; format 32→33 explicado; M-3 propiedad
positiva.

## F-W3-01 CLOSED — false APPLIED en `atribuir_tail`

**Causa.** La rama final (`cursor < P` tras procesar todos los efectos) devolvía el mapa con
los matches ya materializados `APPLIED`, conservando `APPLIED` pese a bytes extra inexplicados.

**Corrección** (`src/dm_agent/estado/atribucion.py`). Los matches se registran
**provisionalmente** (`aplicados_provisionales`) y **sólo** se materializan `APPLIED` cuando la
cola entera queda explicada (`cursor == P`). Ramas:

- `cursor == P` al agotar efectos ⇒ provisionales `APPLIED` (`COMPLETA`);
- mismatch con `cursor == P` ⇒ provisionales `APPLIED`, el efecto actual `NOT_APPLIED`,
  posteriores `UNDECIDABLE` (regla dura 3);
- mismatch con `cursor < P` ⇒ provisionales + actual + posteriores `UNDECIDABLE` (fail-closed);
- `cursor < P` al agotar efectos ⇒ **todos** los provisionales `UNDECIDABLE` (nunca `APPLIED`).

Ningún match temprano es `APPLIED` irreversible.

**Kernel.** NK5.1 regla dura (N10); K-A.2 M23; K-A.3 K6; K-A.4 H4; NK11.4-bis B reglas 2/4.

**Tests** (`tests/test_atribuir_tail.py`):
- `test_ventana_correcta_mas_extra_inexplicado_undecidable` — **expected corregido**: ahora
  `UNDECIDABLE` (antes codificaba el bug como `APPLIED`);
- nuevos: `test_un_efecto_exacto_sin_extra_aplicado` (A), `test_dos_efectos_exactos_mas_tail_ningun_aplicado_dependiente` (C),
  `test_bytes_inexplicados_antes_del_primer_match` (D), `test_bytes_inexplicados_entre_dos_ventanas` (E),
  `test_descomposicion_exacta_completa_aplicado` (F), `test_reordenar_listas_conservando_effect_seq_misma_adjudicacion` (G).

## F-W3-02 CLOSED — una sola frontera autoritativa

**Causa.** `frontier_objetivo_esperado` devolvía `prefix_sha256` distinto según se aportara
`bytes_objetivo` (dos autoridades alternativas, sin cross-check).

**Corrección** (`src/dm_agent/estado/fronteras.py`). El **after_state sellado** (SESSION_PREFIX)
es la autoridad única de la frontera esperada; `bytes_objetivo` sólo **corrobora**:

- huella sellada presente + bytes coherentes ⇒ se devuelve la sellada (idéntica a la del camino
  sin bytes);
- huella sellada presente + bytes con hash distinto (mismo u otro length) ⇒ `ErrorFrontera`
  (fail-closed);
- huella sellada ausente ⇒ `ErrorFrontera` **con o sin** bytes (un `APPEND_BACKED` REPLAYABLE
  canónico siempre la tiene, NK1.7; sin ella no hay UNA semántica).

**Consecuencia.** La misma `U` ⇒ la misma frontera; `validar_U` y `construir_snapshot_aplicado`
comparten la interpretación (ambos pasan por `_huella_sellada`).

**Tests** (`tests/test_frontier_objetivo_esperado.py`): A `test_fold_sin_bytes_usa_huella_sellada`,
B `test_fold_bytes_coherentes_misma_frontera`, C `test_fold_bytes_contradictorios_mismo_length_fail_closed`,
D `test_fold_bytes_longitud_menor_fail_closed`, E `test_fold_una_sola_semantica_entre_llamadas`.

## F-W3-03 HARD STOP — CONTRADICCIÓN KERNEL ↔ SCHEMA W1b

**Cláusula exacta (NK12.2 e-ter):**
> «NORMAL con `COMPLETA` y sin `S.assistant` inscrito (**no existe un efecto `APPLIED` cuyo
> `prueba.artefacto`/`target` sea `S` con `after_state_esperado` del rol assistant**), o TOOL
> con `COMPLETA` y sin `tool_result` inscrito ⇒ INVALID».

**Estado del schema W1b (congelado).** `AfterStateSessionPrefix` = `{discriminator,
schema_version, writer_family, identidad, frontera_esperada}`. **No** existe campo de rol. El
único `rol` del kernel pertenece a `SessionFrontier` (`sesion_predecesora|sesion_objetivo|
narrativa|eventos`), no a `user/assistant`. `transition_kind` es una cadena libre sin vocabulario
normado (`# el nombre del hecho (p. ej. "escena.transicionar")`).

**Demostración (dos `U` idénticas en todo campo observable).**

| campo observable | U_A (canónica) | U_B (no canónica) |
|---|---|---|
| efecto 0: clase/estado/effect_seq | APPEND_BACKED/APPLIED/0 | APPEND_BACKED/APPLIED/0 |
| efecto 0: effect_kind / transition_kind | operacion / x | operacion / x |
| efecto 0: target_fisico / prueba.artefacto | sesiones/<sid>.jsonl | sesiones/<sid>.jsonl |
| efecto 0: after_state discriminator | SESSION_PREFIX | SESSION_PREFIX |
| efecto 1: (íd.) | APPEND_BACKED/APPLIED/1 | APPEND_BACKED/APPLIED/1 |
| **única diferencia** | bytes `{"tipo":"user"}` + `{"tipo":"assistant"}` | bytes `{"tipo":"user"}` + `{"tipo":"user"}` |

Las dos `U` tienen **idéntica firma** en todos los campos que `validar_U` observa. El único
discriminante es el **contenido de los bytes**, que el validador e-ter no lee (y que el kernel NO
declara como fuente del rol: exige el rol en `after_state_esperado`).

**Conclusión.** El kernel exige un discriminador de rol que el **esquema congelado W1b no porta**.
No existe predicado **inequívoco** construible con los campos existentes; la única vía sería una
heurística de subcadenas sobre `transition_kind`/`nombre`, **prohibida** por el propio kernel
(«nunca una heurística») y por el encargo. Por tanto:

- **no** se inventa heurística;
- **no** se reabre W1b;
- se **retira** el proxy cuantitativo «≥2 apéndices sobre `S`» (no demuestra el rol y podría
  aceptar `COMPLETA` sin el efecto de cierre);
- la sub-condición NORMAL/TOOL queda **NO implementada**, documentada y congelada por test
  (`test_eter_normal_tool_rol_no_decidible_documentado`).

**Mínima ampliación de esquema necesaria (para una wave autorizada, NO aquí):** añadir a
`AfterStateSessionPrefix` (o al `EfectoPersistido`/`ReplayEnvelope`) un campo de **rol de
apéndice de sesión** normado y cerrado, p. ej.
`rol_apendice: Literal["user","assistant","tool_call","tool_result"] | None`, sellado por el
productor y comprobado por `validar_U` e-ter. En W3 se mantienen implementadas las formas
**decidibles** de e-ter (`CONTROL_NUEVA`/`CONTROL_BOOTSTRAP` por `CREATE_BACKED`;
`CONTROL_CIERRE` por ≥2 `APPEND_BACKED` sobre `N`, que el kernel norma por ruta).

### RESOLUCIÓN (F-W3-03 CLOSED) — el rol SÍ es derivable; no hay contradicción de schema

La adjudicación `ADJUDICACION-SOL-F-W3-03-ROL.md` **refuta** la premisa de este HARD STOP. El
análisis de arriba es correcto en que `AfterStateSessionPrefix` no porta un campo de rol, pero
**falso** en que «la única diferencia son los bytes y el kernel NO los declara como fuente del
rol»:

- NK11.4 fija el **vocabulario cerrado** del `tipo` de un registro de sesión
  (`user`/`assistant`/`tool_call`/`tool_result`) y su forma por tipo. El **rol ES** ese `tipo`.
- Los bytes están **dentro de `U`**: `PruebaAppendReplayable.bytes_canonicos_hex` y
  `replay_envelope.payload_destino`, que NK1.5-ter obliga a coincidir. Interpretarlos es lógica
  pura W3.
- El binding al `after_state` del **mismo** efecto está sellado: `SESSION_PREFIX` cubre
  `sha256(prefix + A)` con `A` = los bytes de ese efecto (NK1.5-quater/NK7.4).
- NK1.11-bis fija `RESIDUE104_ALLOWED_WRITERS = ∅` y clasifica `Sesion._append` como REPLAYABLE:
  el rol no puede quedar sin bytes.

Los testigos U1/U2 no eran observacionalmente equivalentes: su firma **excluía**
`bytes_canonicos_hex` (campo W1b) que **sí difiere**. Corregido: `estado/rol_apendice.py`
(`tipo_registro_esperado`) + e-ter NORMAL/TOOL por rol en `validar_u.py`; tests en
`test_rol_apendice.py` y `test_validar_u.py`. **W1b CHANGE = NONE; MIGRATION = NONE.**

> No se añadió el campo `rol_apendice` propuesto arriba: no era necesario. El análisis de
> arriba queda conservado como registro de por qué se consideró, y por qué se descartó.

## Probes obligatorios (independientes)

| probe | input | resultado |
|---|---|---|
| P1 | 1 match + extra bytes | `{0: UNDECIDABLE}` · PARCIAL · no false APPLIED ✔ |
| P2 | 2 matches + extra bytes | `{0: UNDECIDABLE, 1: UNDECIDABLE}` ✔ |
| P3 | descomposición exacta | `{0: APPLIED, 1: APPLIED}` · COMPLETA ✔ |
| P4 | after_state + bytes coherentes | misma frontera (sin == con) ✔ |
| P5 | after_state + bytes contradictorios | `ErrorFrontera` (fail-closed) ✔ |
| P6 | `NORMAL` user+user COMPLETA | aceptada → **no decidible** (HARD STOP F-W3-03) |
| P7 | `NORMAL` user+assistant COMPLETA | aceptada (canónica) ✔ |

## Gates

| gate | antes | después |
|---|---|---|
| W3 focal (8 ficheros) | 141 | **154** |
| W2b | 112 | **112** |
| W2a | 41 | **41** |
| W1 | 68 | **68** |
| `ruff check .` | verde | **verde** |
| `mypy src/dm_agent` | verde | **verde** (75) |
| `check_linea_base` | verde | **verde** |
| `check_perfil` | verde | **verde** |
| `pytest -q` | 2465 | **2478** |

## Autorreview

1. `git diff` completo inspeccionado: 1 tracked modificado (baseline) + 15 nuevos.
2. `atribuir_tail` no conserva `APPLIED` ante bytes inexplicados (P1/P2, tests A-G).
3. Una sola semántica de frontera (P4, `_huella_sellada` autoridad única).
4. `bytes_objetivo` contradictorios no cambian la frontera silenciosamente (P5).
5. e-ter sin proxy cuantitativo débil (retirado; contradicción documentada).
6. Schemas W1 intactos (`git diff` vacío para `unidad.py`/`estado.py`).
7. W2 intacto (`validacion_estricta.py`/`testigo.py`/`clasificacion_storage.py` sin cambios).
8. `ancla_commit.py` intacto (no tocado).
9. `NAMESPACE_R1_05` intacto (no tocado).
10. 0 W4 (sin coordinador/recovery/aborto/publicación; 0 mutación filesystem).

## Estado

```
F-W3-01 CLOSED
F-W3-02 CLOSED
F-W3-03 CLOSED — rol derivado de bytes canónicos normativos (W1b CHANGE = NONE; MIGRATION = NONE)

0 FALSE APPLIED conocidos
0 MUTACIÓN W3
W4 BOUNDARY INTACTO

NO commit. NO W4.
```
