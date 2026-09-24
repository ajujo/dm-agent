# CIERRE — R1-05 W3 F-W3-03 (rol derivado de bytes canónicos)

- **Ticket**: R1-05, wave W3.
- **Objeto**: cerrar F-W3-03 implementando e-ter `NORMAL`/`TOOL` con el rol normativo real extraído de los BYTES canónicos del append replayable.
- **Autoridad**: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK11.4, NK12.2 e-ter, NK1.5-ter, NK1.6, NK1.7-bis, NK1.11-bis, NK7.4). PLAN §W3. No se toca PLAN/kernel/SPEC.
- **Precedentes**: F-W3-01 CLOSED, F-W3-02 CLOSED (no reabiertos). Adjudicación arquitectónica: `ADJUDICACION-SOL-F-W3-03-ROL.md` (preservada, no modificada).

---

## 1. Por qué no había contradicción

`ADJUDICACION-SOL-F-W3-03-ROL.md` refutó la premisa del HARD STOP:

- **El rol ES el campo `tipo`** del registro de sesión, con vocabulario cerrado fijado por NK11.4: `user`/`assistant`/`tool_call`/`tool_result` (más la cabecera `sesion`, que no es rol).
- **Los bytes están dentro de `U`**: `PruebaAppendReplayable.bytes_canonicos_hex` y `replay_envelope.payload_destino`, que NK1.5-ter obliga a coincidir. Interpretarlos es **lógica pura W3**, no filesystem.
- **Binding rol↔after_state**: `SESSION_PREFIX` sella `sha256(prefix + A)`, con `A` = los bytes de ese mismo efecto (NK1.5-quater/NK7.4).
- **NK1.11-bis**: `RESIDUE104_ALLOWED_WRITERS = ∅` y `Sesion._append` es REPLAYABLE ⇒ el rol nunca queda sin bytes.
- Los testigos U1/U2 no eran observacionalmente equivalentes: su firma **excluía** `bytes_canonicos_hex`, campo W1b que **sí difiere**.

---

## 2. Cambios (sólo W3)

| fichero | cambio |
|---|---|
| `src/dm_agent/estado/rol_apendice.py` (**nuevo**) | `tipo_registro_esperado(efecto) -> RolApendice`; `ErrorRolApendice`; `RolApendice = Literal["user","assistant","tool_call","tool_result"]`. Puro, sin filesystem. |
| `src/dm_agent/estado/validador_u.py` | e-ter `NORMAL`/`TOOL` por rol real (no por cardinalidad); retirado el HARD STOP; añadido f.3-bis de las igualdades de bytes del append (`payload_destino == bytes_canonicos_hex`, `bytes_len`, `payload_sha256`). |
| `tests/test_rol_apendice.py` (**nuevo**) | 19 tests: roles canónicos A-D, `tipo` inválido E, JSON/registro inválido F, hex inválido G, `payload_destino` contradictorio H, no-append, residuo FORMA B. |
| `tests/test_validar_u.py` | HARD STOP `test_eter_normal_tool_rol_no_decidible_documentado` **retirado**; añadidos tests e-ter NORMAL/TOOL por rol, near-miss, fail-closed, `effect_seq` y **observational difference**; `_u_clase_b` con bytes de sesión canónicos; test f.3-bis `payload_destino`. |

### Helper puro (contrato)

```
efecto (APPEND_BACKED REPLAYABLE sobre S)
  -> A = bytes_canonicos_hex == payload_destino   (NK1.5-ter)
  -> registro de sesión válido                    (NK11.4)
  -> `tipo` ∈ {user, assistant, tool_call, tool_result}
FAIL-CLOSED ante: clase ≠ APPEND_BACKED, FORMA B (residuo), hex inválido,
payload_destino contradictorio/ausente, no UTF-8, sin `\n` terminal, ≠1 línea,
no objeto JSON, sin `tipo`, `tipo` fuera del vocabulario, `tipo == "sesion"`,
forma por tipo no conforme.
```

Reutiliza el **contrato canónico** de W2b (`TIPOS_SESION` importado; la tabla de forma por tipo de NK11.4 factorizada localmente en W3 sin importar el símbolo privado `_forma_registro_valida`). **W2b no se modificó.**

### e-ter (literal, NK12.2)

| tipo | condición de cierre implementada |
|---|---|
| `NORMAL` | existe un efecto `APPLIED`, `APPEND_BACKED` REPLAYABLE sobre `S`, con `tipo_registro_esperado == "assistant"` |
| `TOOL` | existe un efecto `APPLIED`, `APPEND_BACKED` REPLAYABLE sobre `S`, con `tipo_registro_esperado == "tool_result"` |
| `CONTROL_NUEVA`/`CONTROL_BOOTSTRAP` | `CREATE_BACKED` del objetivo (sin cambios) |
| `CONTROL_CIERRE` | ≥2 `APPEND_BACKED` sobre `N` (cardinalidad de `N` que el kernel norma por ruta; **no** es proxy de rol para `S`) |

**No** se añaden requisitos que el kernel no escriba: e-ter no exige `S.user` para el cierre, ni un orden relativo, ni rechaza `assistant`+`assistant` (se documenta con test). El único orden semántico es `effect_seq` (NK1.5-bis-2), no el orden de las listas.

---

## 3. Autorreview

1. Ningún proxy «≥2 APPEND» representa `assistant`/`tool_result`: el único `>= 2` restante es la condición **literal de `CONTROL_CIERRE` sobre `N`** (NK12.2 e-ter). ✔
2. `tipo` procede de bytes canónicos normativos (NK11.4), no de `transition_kind`/`writer_family`/`nombre`/`effect_kind`. ✔
3. `payload_destino` y `bytes_canonicos_hex` no pueden discrepar en silencio (helper fail-closed + f.3-bis en `validar_U`). ✔
4. `after_state` corresponde al mismo append: rol derivado de `A`; binding sellado por `SESSION_PREFIX` y verificado por `_validar_fold_objetivo`. ✔
5. `NORMAL` usa el rol exacto de e-ter (`assistant`). ✔
6. `TOOL` usa el rol exacto de e-ter (`tool_result`). ✔
7. No se inventan requisitos (p. ej. `assistant`+`assistant` no se rechaza por e-ter). ✔
8. `effect_seq` sigue siendo el único orden (test con suboperación/operación cruzadas). ✔
9. F-W3-01 CLOSED: `atribucion.py` intacto; tests `atribuir_tail` verdes. ✔
10. F-W3-02 CLOSED: `fronteras.py` intacto; tests de frontera verdes. ✔
11. W1b diff = **vacío** (`git diff -- src/dm_agent/esquemas/unidad.py` vacío); sin `rol`/`role`/`tipo_registro` añadidos al schema. ✔
12. W2 diff = **vacío** (`validacion_estricta.py`/`testigo.py`/`clasificacion_storage.py`/`io.py` sin cambios). ✔
13. 0 mutación filesystem (test de pureza verde; el helper no abre artefactos). ✔
14. 0 W4 (`coordinador.py`/`aborto.py` ausentes). ✔

---

## 4. Gates

```
tests focales W3 (validar_u, matriz K-A, rol, classifiers, atribuir_tail, fronteras, pureza) .................. 181 passed
W2b (validacion_estricta E/S/N + inventario + clasificacion_storage) .......................................... 112 passed
W2a (io durable + crash) ...................................................................................... 41 passed
W1 (unidad/fronteras/testigo/estado_partida_v2) ............................................................... 47 passed
ruff check . .................................................................................................. OK
ruff format (paths W3 modificados) ............................................................................ OK
mypy src/dm_agent ..................................................................... Success: 76 source files
python scripts/check_linea_base.py ............................................................................ ✓
python scripts/check_perfil.py ................................................................................ ✓
pytest -q ............................................................................................... 2506 passed
```

Baseline previo: **2478 passed**. Total nuevo real: **2506 passed** (+28: 19 de `test_rol_apendice.py`, +9 netos de e-ter en `test_validar_u.py` [11 nuevos − 3 previos + 1 f.3-bis = +9], −1 del HARD STOP retirado).

---

## 5. Impacto

- **W1b CHANGE = NONE.** `esquemas/unidad.py` sin diff. No migration.
- **MIGRATION = NONE.** 0 writers R1-05, 0 coordinators R1-05; W1b nunca se publicó productivamente.
- **W3**: `rol_apendice.py` (nuevo) + `validador_u.py`; tests. Todo puro.
- `atribucion.py`, `fronteras.py`, `clasificadores.py`, `ancla_commit.py`, `identidad.py`: intactos.

---

## 6. Estado

```
F-W3-01 CLOSED
F-W3-02 CLOSED
F-W3-03 CLOSED — RESUELTA SIN CAMBIAR W1b
ROL DERIVADO DE BYTES CANÓNICOS NORMATIVOS
W1b CHANGE = NONE
MIGRATION = NONE
0 FALSE APPLIED conocidos
0 Critical conocidos
0 Moderate conocidos
0 MUTACIÓN W3
W4 BOUNDARY INTACTO
NO commit. NO W4.
```
