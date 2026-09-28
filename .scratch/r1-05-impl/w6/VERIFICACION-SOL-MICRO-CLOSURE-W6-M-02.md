# VERIFICACIÓN SOL — R1-05 W6 MICRO-CLOSURE W6-m-02

> HEAD: `02fba081cb99e3249b016b0793e1a4fcc7c5adfb` (hotfix W3 `ff26f06` + evidence `02fba08`).
> Revisión **sin editar**. W6 sigue **sin commit**. No se repiten reviews anteriores.
> Probes: `/tmp/w6_micro_probe.py`, `/tmp/w6_m01_sens.py`, `/tmp/w6_m02_postfix.py`.
> Baseline: **2773 passed**.

## 1. Raw verdict

**APROBADO.** 0 Critical, 0 Moderate, 2 Minor (W6-m-01, W6-m-03, preservados).
W6-m-02 **CLOSED** en PREPARE; W6-C-01 y W6-M-01 siguen cerrados.

## 2. Guard location

`src/dm_agent/estado/coordinador.py::_preparar_append` (punto común S/N). Guard único;
no hay guard en `Sesion`, `GestorMemoriaNarrativa`, `RegistroEventosEstado`, productores
W6 ni `EjecutorReplayReal`. `EVENT` no usa `_preparar_append` ⇒ no recibe el guard.

## 3. Guard ordering

Instrumentado `coordinador.actualizar_pending_atomico_durable` durante el 2.º prepare:
**0 llamadas** antes del rechazo. Orden real: CURRENT authority (lectura) → `_base_offset`
→ `datos_disco` → `if offset_inicial > len(datos_disco): raise ErrorPrepareIlegal` →
(solo después) `ctx.preparar_operacion_efecto`. El 2.º INTENT **no** llega a durable storage.

## 4. Zero-write

`/tmp/w6_micro_probe.py`: inventario **completo** del storage byte-idéntico antes/después
(`difs=set()`); `turno_pendiente.json` byte-idéntico; `effects_enrolled==1`;
`len(operaciones)==1` (sin operación fantasma); sin `.tmp`; stream físico intacto.

## 5. S NORMAL premature

`prepare S.user` → `prepare S.assistant` ⇒ `ErrorPrepareIlegal`. Tras `execute/publish
S.user` APPLIED, `prepare S.assistant` permitido → APPLIED; frontier
`prefix_sha256 == sha256(disk)`.

## 6. TOOL premature

`prepare tool_call` → `prepare tool_result` ⇒ `ErrorPrepareIlegal`. Tras APPLIED del
`tool_call`, `tool_result` permitido → APPLIED; frontier correcto.

## 7. N premature

`prepare N1` → `prepare N2` mismo artifact ⇒ `ErrorPrepareIlegal`. Tras APPLIED de N1,
N2 permitido → APPLIED. Guard común confirmado para N.

## 8. Cross-artifact

`prepare S.user` (pendiente) → `prepare N` permitido (`effects_enrolled==2`). La regla es
«prefix físico futuro del MISMO target», no «solo un pendiente en toda la U».

## 9. Boundary == len

`offset_inicial == len(datos_disco)` permitido (append canónico); `offset_inicial >
len(datos_disco)` rechazado. `offset_inicial < len(datos_disco)` sin reinterpretación
nueva (no ocurre con `_base_offset`, que parte de `disco`).

## 10. No prefix virtual

`prefijo = datos_disco[:offset_inicial]` y, tras el guard, `offset_inicial == len(datos_disco)`
⇒ `prefijo == datos_disco` (físico). No hay concatenación de `bytes_canonicos_hex` de
pendientes, ni cache, ni hash especulativo (grep de `coordinador.py`).

## 11. after_state sobre prefix físico

`prefijo_resultante = datos_disco + bytes_a`; `fin = len(datos_disco) + len(bytes_a)`;
`prefix_sha256 = sha256(prefijo_resultante)`. `len(prefix usado) == offset_inicial` en el
camino canónico; nunca `offset > len(prefix hasheado)`.

## 12-13. W6-C-01 / W6-M-01

Cadenas NORMAL/TOOL/`N` verdes (probes + tests). W6-M-01: con el W3 **pre-fix**
(`git show 605301d:…`) el 2.º append de la cadena falla (`ErrorPublicacionUnidad`)
⇒ tests sensibles. Ambos **CLOSED**.

## 14. W3 hotfix freeze

`git diff -- src/dm_agent/estado/atribucion.py tests/test_atribuir_tail.py` **vacío**.
Smoke W3 verde (W3 focal 30 / full 165): `final<=F` excluido, invasor fail-closed,
duplicate/unclaimed/wrong/partial fail-closed.

## 15. EVENT / CREATE smoke

`EVENT`: multi-evento en una subop ⇒ APPLIED; no pasa por `_preparar_append`.
`CREATE`: preexistente divergente ⇒ no overwrite.

## 16. W6-m-01 (Minor preservado)

Familia APPEND intercambiada: `ejecutar_efecto_fisico` escribe **los bytes exactos al
target correcto**; sin false APPLIED/corrupción/wrong target. Código sin cambios.

## 17. W6-m-03 (Minor preservado)

CREATE canónico: `payload_destino == cabecera_bytes_hex`; con `payload_destino`
manipulado la ejecución sigue creando los bytes de la `PruebaCreate`; sin false APPLIED.
Código sin cambios.

## 18. Boundaries

0 símbolos `LLMToolBatch`/`ToolInvocationPlan` en `src/`; `turno.confirmar` no registrado;
0 call sites de productores W6 en `nucleo/`/`cli.py`; 0 startup (K-M1 → W11).
`commit.py`/`reconciliacion.py`/`transicion.py` sin cambios (W5 congelado).

## 19. Test sensitivity

- W6-m-02: los 3 tests de rechazo (NORMAL/TOOL/N) fallaron pre-fix con
  `DID NOT RAISE ErrorPrepareIlegal` y pasan post-fix (evidencia de implementación).
- W6-M-01: cadena sensible al W3 pre-fix (probe `/tmp/w6_m01_sens.py`).
- Cross-artifact: permitido (no bloqueado).

## 20. Gates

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

## 21-23. Findings

- **Critical**: ninguno.
- **Moderate**: ninguno.
- **Minor**: W6-m-01, W6-m-03 (preservados; W6-m-02 **CLOSED**).

## 24. Final verdict

APROBADO. W6-m-02 cerrado; cadena secuencial NORMAL/TOOL/N verde; cross-artifact no
sobrebloqueado; zero-write y no-prefix-virtual confirmados; W3 congelado; 0 Critical,
0 Moderate. Listo para commit W6 (no ejecutado).
