# HOTFIX W3 — W6-C-01: atribución de tail con APPENDS `APPLIED` previos

> HEAD: `605301d08c7f12096d80e17af188639856093f95` (W6 sin commit, preservado).
> Baseline previo: `pytest -q` → 2757 passed. Tras el hotfix + regresiones: **2769 passed**.
> Autoridad: kernel R1-05 NK11.4-bis B / NK5.1 (nada de kernel/PLAN/SPEC fue modificado).
> Descubierto por: `VERIFICACION-SOL-PRODUCER-REPLAY-CRASH-REVIEW-W6.md` (Finding W6-C-01).

## 1. Bug descubierto por W6

El segundo `APPEND` de la **misma** `U` sobre el **mismo** stream no publicaba
`APPLIED`:

- NORMAL: `S.user` → `S.assistant`.
- TOOL: `S.tool_call` → `S.tool_result`.

Preparado correcto, `INTENT` durable, bytes físicos correctos; la publicación fallaba
con `UNDECIDABLE` → `ErrorPublicacionUnidad` / `RECOVERY_REQUIRED` (unidad atascada).

## 2. Root cause

`src/dm_agent/estado/coordinador.py:2204` — `clasificar_efecto` pasa
`prueba.offset_inicial` como `F` (correcto: es la frontera confirmada cuando se
clasifica el efecto pendiente).

`src/dm_agent/estado/atribucion.py` — `_efectos_append_replayable_sobre` devolvía
**todos** los `APPEND` del artifact, incluidos los ya `APPLIED` cuyo rango
`[offset_inicial, offset_final]` es **enteramente anterior o igual** a `F`. El bucle
de `atribuir_tail` arrancaba en `cursor=F` y comparaba el segmento del histórico `e1`
contra los bytes del tail `E[F:]`, que pertenecen a `e2` → mismatch → `UNDECIDABLE`.

## 3. Reproducción W3 pura (independiente de W6)

Añadida a `tests/test_atribuir_tail.py` (sin depender de ningún fichero W6):

```
prefijo = b"0" + s1        # F = len(prefijo) = 10
e1: APPEND APPLIED, rango [1:10] (offset_final_esperado == F)
e2: APPEND INTENT,  rango [10:10+|A2|]
artifact = prefijo + A2
atribuir_tail(u, artifact, F=10) -> pre-fix e1 reclama A2 -> UNDECIDABLE
```

- `test_historico_applied_antes_de_f_no_reclama_el_tail` (**fallaba pre-fix**)
- `test_historico_applied_exactamente_en_f_no_consume_tail` (**fallaba pre-fix**)
- `test_historico_applied_estrictamente_antes_de_f` (**fallaba pre-fix**)
- `test_tres_appends_dos_applied_historicos_y_uno_pendiente` (**fallaba pre-fix**)

Los 4 tests fallaron contra el W3 pre-fix (evidencia `pytest` de la sesión) y pasan
tras la corrección. Es una regresión **directa de W3**, no un test de resultado final W6.

## 4. Frontera F

`F` := frontera confirmada (bytes `[0:F]` ya cubiertos; `prefix_sha256` verificado).
`atribuir_tail` reparte el tail `E[F:]` entre los efectos de la misma `U` sobre el
mismo artifact, en orden `effect_seq`.

## 5. Regla corregida (geométrica)

```
participantes := [e : e.offset_final_esperado > F]        # puede reclamar E[F:]
invasores     := [e in participantes : e.offset_inicial < F]
si invasores (offset_inicial < F < offset_final_esperado):
    -> fail-closed: mapa {todos los participantes: UNDECIDABLE}, PARCIAL
si P == F:  participantes -> NOT_APPLIED
si no:      cursor := F; recorre `participantes` (no `todos`) y atribuye.
```

- `offset_final_esperado <= F` ⇒ efecto **enteramente cubierto** ⇒ **no participa**.
- `offset_inicial >= F` y `offset_final > F` ⇒ participa (empieza en/tras `F`).
- `offset_inicial < F < offset_final_esperado` ⇒ **invade** la frontera ⇒ fail-closed,
  **nunca** omitido en silencio.

## 6. Por qué geometría y no `estado != APPLIED`

Filtrar por estado sería incorrecto en dos direcciones:

1. un `APPLIED` con rango **cubierto** (`offset_final <= F`) debe omitirse igual que
   cualquier otro efecto cubierto — omitirlo por estado casualidad no basta;
2. un `APPLIED` cuyo rango **invade** `F` (`offset_inicial < F < offset_final`) **no**
   debe desaparecer por ser `APPLIED`: es una inconsistencia (la frontera corta su
   rango) y debe producir fail-closed.

La corrección usa `offset_inicial`/`offset_final_esperado` (geometría del rango
esperado), no el campo `estado`. El test adversarial
`test_applied_que_invade_la_frontera_no_se_oculta` congela que un `APPLIED` invasor
no se declara `APPLIED` ni se omite.

## 7. Regresiones de seguridad (no ocultar fallos)

- **`test_duplicate_append_exacto_no_colapsa_en_aplicado`** (CRÍTICO): `F + A + A` ⇒
  el cursor no llega a EOF ⇒ `PARCIAL`/`UNDECIDABLE`; **nunca** un `APPLIED` falso.
- **`test_unclaimed_tail_no_se_acepta_por_skip_de_historicos`** (CRÍTICO): tail ajeno
  sin efecto pendiente que lo reclame ⇒ sigue `PARCIAL` (el skip de históricos no
  convierte «ignorar lo anterior» en «aceptar cualquier tail»).
- **`test_wrong_bytes_same_length_no_aplicado`**: `A2` vs `B2` de igual longitud ⇒
  no `APPLIED`.
- **`test_partial_append_no_se_completa_por_heuristica`**: `A2[:k]` ⇒ no `APPLIED`.

## 8. W6 NORMAL chain (S.user → S.assistant)

Probe real `/tmp/w6_chain3.py` + test `test_s_cadena_normal_user_assistant_ambos_aplicados`:

```
h2 offset_inicial: 102  disk_len: 102
h2 publish: OK
frontier byte_offset: 190  disk_len: 190
frontier sha == sha(disk): True
```

Ambos efectos `APPLIED`; `U` no atascada.

## 9. W6 TOOL chain (S.tool_call → S.tool_result)

Probe real `/tmp/w6_chain2.py` + test `test_s_cadena_tool_call_result_ambos_aplicados`:

```
h2 offset_inicial: 146  disk_len: 146
h2 publish: OK
frontier byte_offset: 281  disk_len: 281
frontier sha == sha(disk): True
```

Sin `RECOVERY_REQUIRED`.

## 10. Alcance del cambio

- **Producto W3**: `src/dm_agent/estado/atribucion.py` (única ruta de atribución;
  helpers de geometría `_offset_final_esperado`/`_offset_inicial`). No se tocó
  `coordinador.py` (W4/W6), ni `clasificadores.py`, ni `fronteras.py`, ni el kernel.
- **Tests W3**: `tests/test_atribuir_tail.py` (+9 tests: 4 de reproducción + invasor +
  4 de seguridad).
- **Tests W6** (pertenecen a W6, no al hotfix): `tests/test_producer_sesion.py`
  (+3 chain tests).
- 0 cambios en W4/W5 para compensar. `effect_seq` intacto (no se renumera ni borra).
- Minors W6 (m-01 family swap, m-02 `_base_offset`, m-03 CREATE binding) **no** se
  tocaron.

## 11. Gates

| gate | resultado |
|---|---|
| W3 focal (atribución) | 30 passed |
| W3 completo | 161 passed |
| W4 | 97 passed |
| W5 | 95 passed |
| W6 focal | 72 passed |
| W2b/W2a/W0b/W1/audit | 265 passed |
| `ruff check src tests scripts` | All checks passed |
| `ruff format --check src tests scripts` | 247 already formatted |
| `mypy src/dm_agent` | Success (81 files) |
| `check_linea_base` | ✓ exit 0 |
| `check_perfil` | ✓ exit 0 |
| `pytest -q` | **2769 passed** |

## 12. Trazabilidad

La evidencia histórica de W3 y W6 **no** se reescribe: el finding W6-C-01 permanece
en `VERIFICACION-SOL-PRODUCER-REPLAY-CRASH-REVIEW-W6.md`. Este documento registra la
corrección del root cause y la regresión que impide su reaparición.
