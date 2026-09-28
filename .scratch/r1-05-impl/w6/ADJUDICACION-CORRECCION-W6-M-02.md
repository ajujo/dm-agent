# ADJUDICACIÓN — CORRECCIÓN W6-m-02 (pending APPEND chain / after_state)

> HEAD: `02fba081cb99e3249b016b0793e1a4fcc7c5adfb` (hotfix W3 `ff26f06` + evidence `02fba08`).
> W6 sigue **sin commit** en working tree. **NO** se tocó W3. **NO** se reabrió W6-C-01.
> Autoridad: kernel R1-05 NK8.4 (prepare→execute→publish secuencial), NK1.7-bis
> (`SESSION_PREFIX`), NK7.4 (fold), NK6.4(C)/NK12 (`validar_U`).
> Reproducción: `/tmp/w6_m02_probe.py` (pre/post hotfix), `/tmp/w6_m02_postfix.py`.

## 1. Reproducción

Con `S.user` (A1) preparado y **sin ejecutar**, preparar un segundo `S.user`/`S.assistant`
(A2) sobre el mismo stream:

- pre-hotfix W3: el 2.º `producir_efecto` fallaba cerrado (`ErrorPublicacionUnidad`).
- post-hotfix W3 (W6-m-02 escalated): el 2.º **publicaba**; `sesion_objetivo_frontier`
  `byte_offset == len(disk)` pero `prefix_sha256 != sha256(disk)`; `validar_U` con
  `bytes_objetivo` ⇒ `ok=False`.

Causa: `_base_offset` devolvía `offset_inicial = offset_final_esperado(A1) > len(datos_disco)`
(A1 aún no materializado), y `_preparar_append` hasheaba el prefijo recortado
(`datos_disco`, sin A1) pero sellaba `byte_offset = len(datos_disco) + |A1| + |A2|`.

## 2. Root cause

`src/dm_agent/estado/coordinador.py` `_preparar_append`: la rama
`prefijo = datos_disco[:offset] if offset <= len(datos_disco) else datos_disco`
**recortaba silenciosamente** el prefijo cuando el offset anticipaba bytes futuros,
sellando un `after_state` cuyo `prefix_sha256` no correspondía a su `byte_offset`.

## 3. Decisión: fail-closed en PREPARE (sin prefix virtual)

NK8.4 es **secuencial**: cada `prepare` sigue a la ejecución/publicación del anterior.
Por tanto, un `APPEND` que requiera asumir bytes de un `APPEND` previo **no materializado**
es un PREPARE ILEGAL. Se **rechaza en el punto común de preparación** (`_preparar_append`),
antes de publicar el `INTENT`:

```
offset_inicial = _base_offset(u, artefacto, len(datos_disco))
if offset_inicial > len(datos_disco):
    raise ErrorPrepareIlegal(...)          # cero writes, cero segundo INTENT
prefijo = datos_disco[:offset_inicial]     # == datos_disco (prefijo físico real)
```

No se implementa **prefix virtual**: no se concatenan `bytes_canonicos_hex` de efectos
pendientes, no se cachea un stream futuro, no hay speculative hash chain. El `after_state`
se sella **siempre** sobre un prefijo que existe físicamente en el momento del prepare.

## 4. Punto único

El guard vive en `_preparar_append` (común a S y N). No se añadieron guards en
`Sesion`, `GestorMemoriaNarrativa`, `RegistrosEventosEstado`, productores W6 ni
`EjecutorReplayReal`. `EVENT` no usa `_preparar_append` ⇒ no se impone por analogía.
`_base_offset` se conserva como autoridad del offset (item 18); solo se usa su
resultado para detectar el prefijo futuro.

## 5. Sensibilidad (pre-fix rojo / post-fix verde)

Los 3 tests nuevos (NORMAL, TOOL, N) **fallan** contra el W6 pre-fix
(`DID NOT RAISE ErrorPrepareIlegal`) y **pasan** post-fix. Evidencia `pytest` de la
sesión. No son tautológicos: el rechazo es una conducta nueva.

## 6. Zero-write

Tras el rechazo del 2.º prepare:
- `turno_pendiente.json` **byte-idéntico** al estado tras A1 (`/tmp/w6_m02_postfix.py`:
  `zero-write pending: True`);
- `effects_enrolled == 1`, `len(operaciones) == 1` (sin efecto fantasma; `effect_seq`
  no se consume);
- stream físico `S` intacto (`== CABECERA`).

## 7. Secuencia canónica (no regresión)

- **NORMAL**: `prepare user → execute/publish APPLIED → prepare assistant → execute/publish
  APPLIED`; frontier `{190, sha(disk)}`.
- **TOOL**: `prepare tool_call → APPLIED → prepare tool_result → APPLIED`; frontier
  `{281, sha(disk)}`.
- **N**: `prepare n1 → APPLIED → prepare n2 → APPLIED`.
- Artifactos distintos: un pendiente en `S` no bloquea preparar `N`.

## 8. Tests añadidos (W6)

`tests/test_producer_sesion.py`:
- `test_s_segundo_append_pendiente_mismo_stream_rechazado`
- `test_s_tool_result_antes_de_ejecutar_tool_call_rechazado`
- `test_append_pendiente_en_otro_artefacto_no_se_bloquea`

`tests/test_producer_narrativa.py`:
- `test_n_segundo_append_pendiente_mismo_stream_rechazado`

W6 focal: 72 → **76 passed**.

## 9. Intactos

- **W3 hotfix**: `git diff --stat -- src/dm_agent/estado/atribucion.py tests/test_atribuir_tail.py`
  vacío. W6-C-01 y W6-M-01 siguen cerrados.
- **W6-m-01** (familia APPEND intercambiada) y **W6-m-03** (CREATE binding) sin tocar.
- Evidence previa (`VERIFICACION-SOL-PRODUCER-REPLAY-CRASH-REVIEW-W6.md`,
  `VERIFICACION-SOL-FINAL-CLOSURE-W6.md`) preservada intacta.

## 10. Gates

| gate | resultado |
|---|---|
| W6 focal | 76 passed |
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
| `pytest -q` | **2773 passed** |

## 11. Resultado

**W6-m-02 CLOSED** (ya no Minor). 0 Critical, 0 Moderate conocidos. W6 pendiente de
micro-closure Sol de W6-m-02. Sin commit.
