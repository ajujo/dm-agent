# ADJUDICACIÓN DE CIERRE — F-W14-02 (R1-05 W14)

> Documento **NO normativo** de la wave W14. Autoridad: kernel
> `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (APPROVED/CANONICAL) y PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`.
> Estado: **F-W14-02 CLOSED**. Sin commit de W14 (pendiente Sol final micro-closure).

---

## 1. Finding

- **ID:** F-W14-02.
- **Severidad:** MODERATE.
- **Tipo:** KERNEL / IMPLEMENTATION MISMATCH (identidad durable de la transición de escena).

## 2. Autoridad

- **NK9.5**: `applied_scene_subops := nombre == "escena.transicionar"` con `APPLIED`;
  `escena_target := escena_destino_normalizada` de la de **MAYOR `effect_seq`**;
  `escena_actual := escena_target`, materializada **sólo en el COMMIT**.
- **NK7.2** reglas 2 y 5: la escena `APPLIED` entra en el contexto; `INTENT`/`NOT_APPLIED` no.
- **R1-05-K1.10 / R1-05-153**: `tags[1] == escena_destino_normalizada` (posición fija); subop
  `APPEND_BACKED` con `PruebaAppend` propia, sellada antes del efecto.
- **G-23**: `transicion_escena` tiene **UN** productor (`escena.transicionar`);
  `narrativa.registrar` lo rechaza.

## 3. Owner

**W9** (planning/adaptador durable): `git blame` sitúa la inscripción productiva de los appends a
`N` (`publicar_invocacion_planificada`, `inscribir_entrada_diferida`) en `1ef93b7`. W7 `91386fb`
aporta el constructor genérico `construir_efecto_n` con `nombre="n.registrar"` (infra/default), no
el mapeo productivo.

## 4. Root cause

El camino durable normal inscribía **toda** entrada `N`, incluida `transicion_escena`, como subop
genérica `n.registrar` con `escena_destino_normalizada=None`. `escena_target`
(`estado/commit.py:420-438`) no hallaba escena `APPLIED` y devolvía el predecesor ⇒
`M.escena_actual` no avanzaba.

## 5. Corrección (owner W9)

`src/dm_agent/estado/coordinador.py` añade `_clasificar_entrada_n(entrada)`:
`tipo == "transicion_escena"` ⇒ `("escena.transicionar", tags[1] no vacío)`; en otro caso
`("n.registrar", None)`. Los call-sites del camino durable pasan a usarla para el nombre de la
subop y para `escena_destino_normalizada`. **Writer/clase/prueba sin cambio** (`APPEND_BACKED` +
`PruebaAppend`, familia `GestorMemoriaNarrativa.registrar_entrada`).

## 6. Evidencia

| elemento | valor |
|---|---|
| **C1 product** | `ccd2e4e150aeb6f4bac0738c1f12f7fb58f56cbd` |
| **C2 evidence** | `49d624b73c293e70fbdda77bcbd14be13505f2a5` |
| **Sol post-reboot closure** | `.scratch/r1-05-impl/f-w14-02/VERIFICACION-SOL-F-W14-02-PRODUCT-CLOSURE-POST-REBOOT.md` — **0 Critical / 0 Moderate**, APROBADO |
| Recovery | blobs `e1af70a…` / `4e9bd79…` rescatados del índice huérfano; árbol C1 == árbol del índice |
| **A34 observable** | `test_a34_escena_aplicada_aparece_en_contexto`, `test_a34_escena_intent_only_no_aparece_en_contexto` |
| **A34 durable** | `test_scene_durable_ownership.py::{test_escena_transicionar_inscribe_subop_semantica, test_escena_target_solo_avanza_con_applied, test_commit_materializa_m_escena_actual}` |

## 7. Boundaries

- **Kernel:** unchanged (0 diff).
- **PLAN semantics:** unchanged (sólo referencia de evidence A34 ampliada).
- **R1-06:** intacto (0 migración/legacy repair).
- **R2:** 0.
- **Product W14:** 0 (`git diff $FIX_HEAD -- src/` vacío).

## 8. Estado

**F-W14-02: CLOSED.** A34 COVERED por dos capas (observable + durable).

---

## F-W14-02-INTEGRATION-01

- **Clasificación:** **STALE W14 TEST COUPLING.**
- **NO PRODUCT BUG.**
- **NO KERNEL GAP.**
- **NO GOALPOST SHIFT.**
- **Severidad:** blocker de integración de W14 (no regresión de producto).

### Hecho

El W14 original se reconstruyó desde el main **byte-identical** (tracked sha256 3/3; untracked
`sha256sum -c` 10/10). Ese snapshot era **anterior** al fix F-W14-02 y contenía, en
`tests/test_bucle_normal_unit.py`, dos búsquedas del identificador histórico:

```python
s.nombre == "n.registrar"
```

El Product Closure Sol aprobó como normativa la identidad durable `escena.transicionar`. Por tanto:

- el **producto** (bajo W14) es correcto;
- el **test W14** había quedado obsoleto frente al fix productivo que ahora está debajo.

### Adaptación autorizada (mínima)

Sólo `tests/test_bucle_normal_unit.py`, dos ocurrencias:

```diff
- s.nombre == "n.registrar"
+ s.nombre == "escena.transicionar"
```

Sin cambios en setup, assertions, flujo `INTENT`, flujo `APPLIED`, destino, contexto, planner,
fixtures ni mensajes. **El oráculo A34 no cambia**; sólo cambia la identidad de la subop observada.

### Prueba de reconstrucción (preservada)

1. El **snapshot original W14 se reconstruyó byte-identical** (`W14 ORIGINAL RECONSTRUCTED
   BYTE-IDENTICAL`) — válido **antes** de esta adaptación.
2. **Después** se aplica la adaptación mínima autorizada.

No se afirma que el estado post-fix siga siendo byte-identical al main: la afirmación de identidad
corresponde al snapshot reconstruido **previo** a la adaptación.

### Resultado

- A34 observable: **2 passed**.
- `tests/test_bucle_normal_unit.py`: **7 passed**.
- `test_scene_durable_ownership.py`: **6 passed**.
