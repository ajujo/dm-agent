# ADJUDICACIÓN — F-W14-02 (post-reboot)

> Documento **NO normativo**. Adjudicación del finding MODERATE **F-W14-02** y registro de la
> corrección recuperada. Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md`.
> Esta adjudicación **no** sustituye al Sol Product Closure: C1 está commiteado, C2 **no** creado.

---

## 1. Root cause

En el camino durable NORMAL, una entrada `transicion_escena` se representaba como subop
**genérica `n.registrar`** con **`escena_destino_normalizada = None`**. Consecuencias:

- `escena_target` (`estado/commit.py:420-438`) no reconocía la escena ⇒ devolvía siempre el predecesor.
- `M.escena_actual` quedaba `""` tras una escena `APPLIED`+commit.
- NK7.2 paso 2 no disparaba: la ventana de la escena entraba sólo por el paso 1 genérico.
- El campo `escena_destino_normalizada` era **código muerto** (todos los call-sites pasaban `None`).

Esto es una **divergencia kernel↔implementación**, no un defecto del test-gap F-W14-01. El kernel sí
exige el campo como **autoridad** del destino (NK9.5; R1-05-K1.10; R1-05-153; G-23).

## 2. Fix (C1)

En `src/dm_agent/estado/coordinador.py` se añade `_clasificar_entrada_n(entrada) -> (nombre, destino)`:

- si `entrada.tipo != "transicion_escena"` ⇒ `("n.registrar", None)` (comportamiento previo intacto);
- si `tipo == "transicion_escena"` ⇒ `("escena.transicionar", tags[1] si es str no vacío)`.

Los cuatro call-sites del camino durable pasan a usar:

```python
escena_destino_normalizada=_clasificar_entrada_n(entrada)[1],
nombre=_clasificar_entrada_n(entrada)[0],
```

La escritura física (familia `GestorMemoriaNarrativa.registrar_entrada`) **no** cambia: se preserva la
**identidad semántica del dueño del efecto** (NK9.5, one-effect-one-owner-one-proof). El resultado es
que `escena_target` y `M.escena_actual` avanzan y NK7.2 paso 2 reconoce la escena.

## 3. Tests de propiedad añadidos

`tests/test_scene_durable_ownership.py` (6 tests, owner W7/W9):

1. `test_escena_transicionar_inscribe_subop_semantica`
2. `test_escena_applied_conserva_identidad_y_destino`
3. `test_escena_target_solo_avanza_con_applied`
4. `test_escena_target_toma_la_de_mayor_effect_seq`
5. `test_commit_materializa_m_escena_actual`
6. `test_crash_tras_apply_antes_de_commit_recovery_m_escena`

Cubren: representación durable (subop/efecto), derivación de `escena_target`, materialización de
`M.escena_actual` tras commit y tras recovery, y la exclusión de `INTENT`/no aplicado.

## 4. Propiedades verificadas

| propiedad | veredicto |
|---|---|
| one-effect-one-owner-one-proof | subop `escena.transicionar` con `escena_destino_normalizada` |
| scene target | destino derivado de la subop `APPLIED` de mayor `effect_seq` |
| `M.escena_actual` | materializado en commit tras escena aplicada |
| retry / crash-recovery | recovery desde subop aplicada, sin rerun |
| ordinales (R1-05-13bis/I-22/G-28/G-33) | derivados de `effect_seq`, no de `len(lista)` |
| R1-06/R2 boundary | sin migración de `storage/` legacy; frontera intacta |

## 5. Sensibilidad (load-bearing)

La corrección es load-bearing: con la subop genérica `n.registrar` los tests de `escena_target`/
`M.escena_actual` fallan; con `_clasificar_entrada_n` pasan. La identidad del dueño manda sobre el
nombre físico de la familia de escritura.

## 6. Alcance y estado

- **0 src changes** fuera de `coordinador.py`; **0** kernel; **0** PLAN; **0** W14; **0** R1-06; **0** R2.
- C1 = `ccd2e4e150aeb6f4bac0738c1f12f7fb58f56cbd`.
- **C2 NO creado**: la evidencia se regeneró pero no se commiteó, para repetir antes el **Sol Product
  Closure** (el `VERIFICACION-SOL-F-W14-02-PRODUCT-CLOSURE.md` original se perdió con `/tmp` y **no**
  se fabrica).
