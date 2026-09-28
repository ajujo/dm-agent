# VERIFICACIÓN SOL — R1-05 W6 FINAL CLOSURE (post hotfix W3 W6-C-01)

> HEAD: `02fba081cb99e3249b016b0793e1a4fcc7c5adfb`.
> Historia: `ff26f06` (fix tail attribution) ← `02fba08` (evidence hotfix).
> Revisión **sin editar**. W6 sigue **sin commit** en working tree.
> Baseline: **2769 passed**.
> Autoridad: kernel R1-05 (NK11.4-bis B, NK1.6, NK1.7-bis, NK6.4, NK7.3, NK7.4);
> PLAN R1-05. No se repite el review completo de W6 (solo smoke de no-regresión).
> Probes: `/tmp/w6_closure_probe.py`, `/tmp/w6_m02_probe.py`, `/tmp/w6_chain2.py`,
> `/tmp/w6_chain3.py`.

## 1. Raw verdict

**ROJO — NO APROBADO.** 0 Critical, **1 Moderate** (W6-m-02 **escalado**),
2 Minor (W6-m-01, W6-m-03 preservados). W6-C-01 y W6-M-01 **cerrados**; todo el
resto de W6-GREEN intacto. El hotfix W3 es correcto; su interacción con la rama no
canónica de W6 (`_base_offset`) convierte un fallo-cerrado en la **publicación de una
`U` con `sesion_objetivo_frontier` cuyo `prefix_sha256` contradice el disco**.

## A. Estado de paths

- **W3 hotfix congelado**: `src/dm_agent/estado/atribucion.py`,
  `tests/test_atribuir_tail.py`, evidence W3 (`ff26f06`, `02fba08`).
- **W6 sin commit**: `coordinador.py`, `eventos.py`, `herramientas/narrativa.py`,
  `memoria/narrativa.py`, `persistencia/sesion.py` (modificados) + 5 tests,
  `tests/_r1_05_harness/w6.py`, `scripts/r1_05/escenarios_producers_w6.py`,
  `.scratch/r1-05-impl/w6/**` (untracked). W6 no absorbió workaround del hotfix.
- **Untracked preexistentes** ajenos: intactos.

## 2-3. W6-C-01 NORMAL / TOOL

- **NORMAL** (`/tmp/w6_chain3.py`): `S.user` APPLIED → `S.assistant` APPLIED;
  frontier `{190, sha(disk)}`; sin RECOVERY_REQUIRED.
  `test_s_cadena_normal_user_assistant_ambos_aplicados`.
- **TOOL** (`/tmp/w6_chain2.py`): `S.tool_call` APPLIED → `S.tool_result` APPLIED;
  frontier `{281, sha(disk)}`; sin atasco.
  `test_s_cadena_tool_call_result_ambos_aplicados`.
- **CERRADO** en root cause.

## 4. W6-M-01 sensitivity

Monkeypatch de `dm_agent.estado.atribucion.atribuir_tail` con el módulo **pre-fix**
(`git show HEAD~1^:...` cargado en `/tmp/atribucion_prefix.py`): la cadena NORMAL
falla en el 2.º APPEND (`ErrorPublicacionUnidad`). Probe `D -> OK`. Los chain tests
son sensibles ⇒ el gap era real. **W6-M-01 CERRADO**.

## 5. Integración tail geométrico

`atribuir_tail` excluye `offset_final_esperado <= F` y falla cerrado ante invasor
`offset_inicial < F < offset_final`. Las dos cadenas canónicas publican correctamente.
Probe `E -> OK` (histórico `final==F` no reclama tail).

## 6. Invader fail-closed

Probe `F -> OK`: un `APPLIED` con rango `[5,15)` y `F=10` no se declara `APPLIED`
ni oculta al pendiente; `PARCIAL`/UNDECIDABLE. No hay vía de aceptación falsa.

## 7. Duplicate append

`prefix + A + A`, un solo efecto ⇒ `PARCIAL`/no `APPLIED`.
`test_duplicate_append_exacto_no_colapsa_en_aplicado`. Sigue fail-closed.

## 8. Unclaimed tail

Tail válido sin participante ⇒ `PARCIAL`.
`test_unclaimed_tail_no_se_acepta_por_skip_de_historicos`. Sigue fail-closed.

## 9. Wrong / partial bytes

Wrong same-length ⇒ no `APPLIED`; `A[:k]` (k=1/mid/len−1) ⇒ no `APPLIED`, sin
heurística. Tests `test_wrong_bytes_same_length_no_aplicado`,
`test_partial_append_no_se_completa_por_heuristica`. Siguen fail-closed.

## 10. Normal / replay smoke

Un solo `ejecutar_efecto_fisico`; `EjecutorReplayReal` es adaptador. Smoke de cadena
normal (probe) + `test_s_cadena_recovery_segundo_pendiente_desde_f1` (replay del 2.º
append desde F1, sin duplicar). No hay writer específico de replay. Sin regresión.

## 11. Sealed bytes smoke

S: `payload_destino == prueba.bytes_canonicos_hex` y físico `== CAB+A` (W6 focal).
N/E/CREATE: tests de bytes exactos + `test_producer_create`. Sin regresión.

## 12. Commit event C

`preparar_evento` rechaza `id == commit_event_id` y `tipo == TIPO_COMMIT_POR_CLASE`
(probe `M -> OK`). `commit.py`/`reconciliacion.py`/`transicion.py` sin cambios.
W5 sigue único writer de `C`.

## 13. Current / reentrancia

Probe `N -> OK`: efecto físico, CURRENT cambia, `publicar_efecto_aplicado(U0)` ⇒
`ErrorUnidadDesincronizada`; `U1` intacta; sin rollback físico.

## 14. CREATE smoke

Probe `O -> OK`: preexistente divergente ⇒ no overwrite (`ErrorCreacionSesion`).
`test_writer_aplica_y_lanza_create_recovery_no_duplica` (apply+throw) verde.

## 15. `narrativa.py` scope

Adjudicación previa preservada: **SCOPE W6 CONFORME** (PLAN W6 exige rechazo de
`transicion_escena`; W7 lo presupone «ya en W6»). Guard puro, 0 registry/capability.
Sin evidencia contradictoria.

## 16. W6-m-01 (preservado Minor)

Familia APPEND intercambiada: `ejecutar_efecto_fisico` **no** rechaza, pero escribe
**los bytes exactos al target correcto** (`sesiones/...`); probe `m-01 -> OK`,
`threw=False`, `s == CAB + A`. Sin corrupción, sin false APPLIED, sin wrong target.
**MINOR preservado**.

## 17. W6-m-02 (**ESCALADO a Moderate**)

- **Cláusula**: NK1.7-bis (`SESSION_PREFIX` = prefijo confirmado esperado), NK7.4
  (fold objetivo), NK6.4 (C) / NK12 (`validar_U` con `bytes_objetivo`).
- **file:line**: `src/dm_agent/estado/coordinador.py:1253-1328` (`_base_offset` /
  `_preparar_append`).
- **Reproducción** (`/tmp/w6_m02_probe.py`): preparar `S.user` y, **sin ejecutarlo**,
  preparar otro `S.user`; ejecutar/publicar ambos.
  - **PRE-FIX W3**: 2.º `producir_efecto` ⇒ `ErrorPublicacionUnidad` (fail-closed);
    `U` queda con el 1.º APPLIED y el 2.º INTENT; `validar_U` con `bytes_objetivo`
    `ok=True`.
  - **POST-FIX W3**: el 2.º **publica** (`publicado=True`); frontier
    `byte_offset=178 == len(disk)` pero `prefix_sha256` **NO** coincide con
    `sha256(disk)` (`fr_hash_ok=False`); `validar_U` con `bytes_objetivo` ⇒
    `ok=False` («bytes_objetivo contradicen el after_state sellado», NK7.4).
- **Causa**: con dos append pendientes, `offset_inicial > len(datos_disco)`; el
  productor hashea `datos_disco + A2` pero sella `byte_offset = F1 + |A2|` ⇒
  `prefix_sha256` de un prefijo que no es el real (`CAB+A2` en vez de `CAB+A1+A2`).
- **Consecuencia nueva por el hotfix**: pre-fix el fallo-cerrado impedía publicar el
  `after_state` erróneo; post-fix ese `after_state` se materializa en
  `U.sesion_objetivo_frontier`. `validar_u_gate` (`commit.py:808`) llama a `validar_U`
  **sin** `bytes_objetivo`, así que la `U` inválida pasaría la condición (C) y, una vez
  que un cierre publique `COMPLETA`, el `TARGET` copiaría el `sesion_prefix_sha256`
  erróneo a `M` (path latente, no alcanzable hoy sin el productor de cierre). Rama
  **no canónica** (el protocolo NK8.4 prepara/ejecuta cada append antes del siguiente).
- **Escalado**: la política del review marca «Minors anteriores escalan» como Moderate;
  el caso ya no falla cerrado y permite corrupción durable del frontier.
- **Minimal correction (en W6, no W3)**: en `_preparar_append`, si
  `offset_inicial > len(datos_disco)`, reconstruir el prefijo concatenando los
  `bytes_canonicos_hex` de los `APPEND_BACKED` pendientes previos sobre el mismo
  artifact en orden `effect_seq` (o fallar cerrado en `prepare` si existe un append
  pendiente previo). No tocar W3.

## 18. W6-m-03 (preservado Minor)

CREATE: en canónico `payload_destino == cabecera_bytes_hex` (probe `m-03 -> OK`).
Con `payload_destino` manipulado, la ejecución sigue usando la `PruebaCreate` y crea
**los bytes de la prueba** (no los del sobre); no hay overwrite ni false APPLIED; el
classifier usa la prueba. Defensa en profundidad pendiente (binding explícito), pero
sin consecuencia explotable conocida. **MINOR preservado**.

## 19. Boundaries W7/W8/W9/W11

- W7: 0 `LLMToolBatch`/`ToolInvocationPlan`/planner en `src/` (grep = 0).
- Registry/capability: 0 (`turno.confirmar` no registrado).
- Main-loop: 0 call sites de productores W6 en `nucleo/`/`cli.py`.
- Startup: 0. K-M1 diferido a W11.

## 20. Gates

| gate | resultado |
|---|---|
| W6 focal | 72 passed |
| W3 focal | 30 passed |
| W3 full | 165 passed |
| W4 | 97 passed |
| W5 | 95 passed |
| W2b/W2a/W0b/W1/audit | 265 passed |
| `ruff check src tests scripts` | All checks passed |
| `ruff format --check src tests scripts` | 247 already formatted |
| `mypy src/dm_agent` | Success (81 files) |
| `mypy scripts/r1_05/escenarios_producers_w6.py` | Success |
| `check_linea_base` | ✓ |
| `check_perfil` | ✓ |
| `pytest -q` | **2769 passed** |

## 21-23. Findings

### Critical
Ninguno.

### Moderate
- **W6-m-02 (escalado)**: la rama no canónica de dos append pendientes publica una
  `U` con `sesion_objetivo_frontier.prefix_sha256` incoherente con el disco
  (`validar_U` con `bytes_objetivo` la rechaza); pre-fix fallaba cerrado. Corrección
  mínima en W6 `_preparar_append`. Ver §17.

### Minor
- **W6-m-01**: familia APPEND intercambiada; bytes exactos al target correcto.
- **W6-m-03**: binding CREATE `payload_destino == cabecera_bytes_hex` no explícito.

## 24. Final verdict

**NO APROBADO** (ROJO): W6-C-01 y W6-M-01 cerrados, pipeline/producers/boundaries
intactos, pero W6-m-02 escaló a Moderate por interacción con el hotfix W3. Se requiere
corrección mínima en W6 antes del commit de W6.
