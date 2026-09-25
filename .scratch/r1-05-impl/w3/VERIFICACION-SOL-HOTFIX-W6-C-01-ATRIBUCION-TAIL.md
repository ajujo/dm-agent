# VERIFICACIÓN SOL — W3 TAIL ATTRIBUTION HOTFIX (W6-C-01)

> HEAD: `605301d08c7f12096d80e17af188639856093f95`. Revisión **sin editar**.
> Baseline previo: 2757 passed. Tras hotfix: **2769 passed**.
> Autoridad: kernel R1-05 NK11.4-bis B / NK5.1 / NK1.6; PLAN R1-05. SPEC histórica no usada.
> Probes independientes: `/tmp/w3_hotfix_probe.py`, `/tmp/w3_overlap_probe.py`,
> `/tmp/w6_chain2.py` (TOOL), `/tmp/w6_chain3.py` (NORMAL).

## 1. Raw verdict

**APROBADO.** 0 Critical, 0 Moderate, 2 Minor. El hotfix es quirúrgico, correcto
geométricamente, no depende de `estado == APPLIED`, preserva `effect_seq`, no toca
W4/W5 y cierra W6-C-01; los cuatro casos peligrosos siguen fail-closed.

## 2. Definición de F

`F` := `frontier_byte_offset`, la **frontera confirmada**: `E[0:F]` ya está cubierto
(y su `prefix_sha256` verificado por el gate externo NK1.3); `E[F:]` es el tail
atribuible. El caller (`clasificar_efecto`, `coordinador.py:2204`) pasa
`prueba.offset_inicial` del efecto que se clasifica, que es exactamente la frontera
confirmada en el momento de adjudicarlo (para el primer pendiente y para el
siguiente tras el fold). Premisa **normativa** (NK11.4-bis B; NK8.3 paso 0.b-bis).

## 3. Old behavior (pre-fix)

`_efectos_append_replayable_sobre` devolvía **todos** los APPEND del artifact; el
bucle de `atribuir_tail` arrancaba en `cursor = F` y comparaba el segmento del
histórico `e1` (rango `<= F`) contra `E[F:]` → mismatch → `UNDECIDABLE`.

Reproducido contra el blob pre-fix (`git show HEAD:...`, cargado en `/tmp`):
`exact-F`, `before-F`, `2-hist+pending` devuelven **NO APPLIED** pre-fix y
**APPLIED** post-fix. La reproducción es W3 puro, sin depender de W6.

## 4. New geometric rule

```
todos         = _efectos_append_replayable_sobre(u, artifact_ref)   # inventario completo
efectos       = [e : offset_final_esperado(e) > F]                  # puede reclamar E[F:]
invasores     = [e in efectos : offset_inicial(e) < F]              # cruza F por la izquierda
si invasores: PARCIAL + {efectos: UNDECIDABLE}                      # fail-closed
si P == F:    {efectos: NOT_APPLIED}
si no:        cursor := F; recorre `efectos` en effect_seq y atribuye.
```

Cambio mínimo (44 líneas en `atribucion.py`, +3 helpers de geometría). 0 rediseño.

## 5. Exact-F

`offset_final_esperado == F` ⇒ excluido. Probe `exact-F`: e1 APPLIED `[1:F]`,
e2 pendiente `[F:F+|A2|]`, `E = A1 + A2` ⇒ e2 **APPLIED**; e1 no consume el tail.
Pre-fix: e2 `NO APPLIED`. Test `test_historico_applied_exactamente_en_f_no_consume_tail`.

## 6. Before-F

`offset_final_esperado < F` ⇒ excluido, sin mover cursor ni alterar `effect_seq`.
Probe `before-F` ⇒ e2 APPLIED; pre-fix NO APPLIED. Test
`test_historico_applied_estrictamente_antes_de_f`.

## 7. Invading-F

`offset_inicial < F < offset_final_esperado` ⇒ `PARCIAL`, **todos** los participantes
(bajo `efectos`, que incluye al invasor) `UNDECIDABLE`; nunca APPLIED y nunca omitido.
Probado con invasor `APPLIED` y con invasor `INTENT`:
`test_applied_que_invade_la_frontera_no_se_oculta` +
`test_applied_que_invade_la_frontera_no_se_oculta` (probe). El invasor no entra en
`efectos` como "cubierto" porque su `offset_final > F`; el check `invasores` lo captura.

## 8. Estado NO es la autoridad del skip

| caso | resultado |
|---|---|
| APPLIED + final `<= F` | skip (geometría) |
| PENDING + final `<= F` | excluido ⇒ `clasificacion_de` `None` ⇒ `UNDECIDABLE` (fail-closed) |
| APPLIED + cruza F | NO skip → `PARCIAL`/UNDECIDABLE |
| PENDING + cruza F | NO skip → `PARCIAL`/UNDECIDABLE |

Prueba de sensibilidad al filtro ingenuo: con `if estado == APPLIED: skip`, el test
de invasor APPLIED haría al pendiente `APPLIED` (probe `naive={1: APPLIED}`) y el
test fallaría. La regla implementada **no** equivale a `estado == APPLIED`.

## 9. Pre-fix sensitivity

Los 4 tests directos (exact-F, before-F, multi-histórico, segundo APPEND) fallan con
el módulo pre-fix (cargado desde `git show HEAD`) y pasan post-fix. No son tautológicos.
Los chain tests W6 (NORMAL/TOOL) fallan sin el filtro geométrico (W6-C-01).

## 10. Duplicate append (CRÍTICO)

`E = prefix + A + A`, un solo efecto que reclama `A` desde `F`: `participantes=[e]`;
el cursor avanza `len(A)` y no llega a EOF ⇒ `PARCIAL`/`UNDECIDABLE`. **Nunca** un
`APPLIED` único. Test `test_duplicate_append_exacto_no_colapsa_en_aplicado`.

## 11. Unclaimed tail (CRÍTICO)

Histórico cubierto + tail ajeno sin participante que lo reclame ⇒ `PARCIAL`. Test
`test_unclaimed_tail_no_se_acepta_por_skip_de_historicos`. El skip de históricos no
convierte «no quedan efectos» en «tail válido».

## 12. Wrong bytes same length

`e2` espera `A2`, tail `B2` con `len(B2)==len(A2)`, `B2 != A2` ⇒
`clasificacion_de(e2) != APPLIED`. Test `test_wrong_bytes_same_length_no_aplicado`.
La adjudicación no usa sólo offsets/longitud.

## 13. Partial append

`A2[:k]` para `k = 1, mid, len-1` ⇒ no APPLIED, sin completion heurística. Test
`test_partial_append_no_se_completa_por_heuristica` + probe (k=1,3,5).

## 14. Participant order

La selección preserva el orden `effect_seq` de `_efectos_append_replayable_sobre`
(filtrado de lista, sin reordenar). Probe «effect_seq order preserved» ⇒ e3 APPLIED.
No se ordena por offset; `effect_seq` intacto (no se renumera ni borra).

## 15. Gaps / overlaps

- **Gap** (primer participante empieza `> F`): bytes antes del primer segmento no
  explican ⇒ `PARCIAL`/`UNDECIDABLE`. Fail-closed. Probe OK.
- **Overlap por offsets entre participantes** (ambos `>= F`, rangos solapados pero
  bytes contiguos): `atribuir_tail` devuelve `COMPLETA` (descomposición por bytes,
  `effect_seq`). **Pre-existente**: idéntico pre-fix; **no** introducido por el
  hotfix. El kernel define `atribuir_tail` por bytes/cursor (NK11.4-bis B) y **no**
  exige `offset_inicial == cursor`; la inconsistencia de offsets la detecta el fold
  `frontier_objetivo_esperado` / `validar_U` con `bytes_objetivo` / COMMIT
  (`len(S) != target`). Se documenta como Minor de endurecimiento **fuera de
  W6-C-01** (no se reabre W3 completo). Ver §21/§23.

## 16. Boundary F=0

Sin históricos; el primer APPEND se adjudica igual que en W3 previo. Probe `F=0` ⇒
APPLIED. Sin regresión del primer efecto.

## 17. Boundary F=EOF

`F == len(E)`: los históricos tienen `offset_final <= F` ⇒ excluidos; un pendiente con
`offset_final > F` cae en `P == F` ⇒ NOT_APPLIED. Sin participante fantasma.
Probe `F=EOF` ⇒ `SIN_COLA`.

## 18. W6 NORMAL chain

`/tmp/w6_chain3.py` (real): `S.user` APPLIED → `S.assistant` INTENT → append físico →
clasificación desde F1 → APPLIED. `frontier.byte_offset == 190 == len(disk)`;
`prefix_sha256 == sha256(disk)`; ambos APPLIED; sin RECOVERY_REQUIRED.
Test `test_s_cadena_normal_user_assistant_ambos_aplicados`.

## 19. W6 TOOL chain

`/tmp/w6_chain2.py` (real): `S.tool_call` APPLIED → `S.tool_result` APPLIED;
`frontier.byte_offset == 281 == len(disk)`; hash correcto; sin atasco.
Tests `test_s_cadena_tool_call_result_ambos_aplicados` y
`test_s_cadena_recovery_segundo_pendiente_desde_f1`.

## 20. Tres appends (W3 puro)

e1 APPLIED cubierto + e2 APPLIED cubierto + e3 pendiente desde F ⇒ e3 APPLIED.
No es una excepción hardcoded para «segundo APPEND»:
`test_tres_appends_dos_applied_historicos_y_uno_pendiente`.

## 21. No cambio W4

`git diff` del hotfix toca **solo** `src/dm_agent/estado/atribucion.py` y los tests.
`coordinador.py` no fue modificado por el hotfix; no hay filtro adicional antes de
llamar W3; `F` llega por el mismo contrato (`prueba.offset_inicial`).

## 22. No cambio W5

`commit.py`, `reconciliacion.py`, `transicion.py` sin modificación del hotfix.
Semántica de ancla/commit intacta.

## 23. No compensación W6

Los tests de cadena usan los productores W6 sin cambios de inputs para esquivar nada;
el comportamiento correcto proviene de W3. No hay hack en el producer.

## 24. W6-M-01

La ausencia original de test multi-APPEND era un gap de cobertura. Con los chain tests
NORMAL/TOOL ⇒ **W6-M-01 CLOSED**; no requiere cambio productivo W6 adicional.

## 25. Minors W6

W6-m-01 (family swap APPEND), W6-m-02 (`_base_offset` no canónico), W6-m-03 (CREATE
binding) **no** tocados; el hotfix W3 no los afecta.

## 26. Gates

| gate | resultado |
|---|---|
| W3 focal (atribución) | 30 passed |
| W3 completo | 165 passed |
| W4 | 97 passed |
| W5 | 95 passed |
| W6 focal | 72 passed |
| W2b/W2a/W0b/W1/audit | 265 passed |
| `ruff check src tests scripts` | All checks passed |
| `ruff format --check src tests scripts` | 247 already formatted |
| `mypy src/dm_agent` | Success (81 files) |
| `check_linea_base` | ✓ |
| `check_perfil` | ✓ |
| `pytest -q` | **2769 passed** |

## 27. Test sensitivity

- Sin filtro geométrico: los 4 W3 directos + los 2 chain W6 fallan.
- Con filtro ingenuo `estado == APPLIED: skip`: `test_applied_que_invade_la_frontera_no_se_oculta`
  falla (el pendiente se vuelve APPLIED; probe `naive={1: APPLIED}`).

## 28. Findings

### Critical
Ninguno.

### Moderate
Ninguno (el caso overlap por offsets es pre-existente, kernel-literal para
`atribuir_tail`, no introducido por el hotfix y capturado por el fold/COMMIT; fuera
del alcance de W6-C-01, que el prompt prohíbe reabrir).

### Minor
- **W3-H-m-01**: `atribuir_tail` no auto-verifica `offset_inicial == cursor`; un U con
  dos participantes de offsets solapados y bytes contiguos devuelve `COMPLETA`. Es
  pre-existente (idéntico pre-fix); endurecimiento opcional futuro, no bloqueante.
- **W3-H-m-02**: el evidence del hotfix (`HOTFIX-W6-C-01-ATRIBUCION-TAIL.md`) reporta
  «W3 completo 161» y el conteo real post-adición de los 4 tests de seguridad es 165.
  Drift de conteo en evidencia, no en producto.

### False positives
- «Overlap no fail-closed» como defecto del hotfix: no lo es (ver §15/§28).

## Verdict

APROBADO. 0 Critical, 0 Moderate. Minor permitido.
