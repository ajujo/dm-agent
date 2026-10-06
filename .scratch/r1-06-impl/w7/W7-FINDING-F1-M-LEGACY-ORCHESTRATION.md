# W7-FINDING-F1 — `M` legacy (L4/L5): rama de transform muerta en el orquestador

> Finding descubierto por la conformance W7. **No se corrige** (W7 es tests-only; el fix es de
> W2/W5). Base: `e389bbf6bc2410f0039503748312ddaf028fba71`.
> Autoridad W7: PLAN §8-W7 (E2E «M legacy», «M-5: crash-safe M migration»); PLAN §7.1 (flujo del
> entry point: `W1 → W0 → adopción → **transforms/reconciliación (W3)** → journal (W5)`);
> PLAN §8-W3 («M v1→v2 durable»); AUTORIDAD A3 («R1-06 la ejecuta sobre storage real»).

---

## 1. Hecho reproducido

El transform `M` v1→v2 (`migracion_transforms.transformar_estado_legacy`) está **implementado y
probado** (W3, ~40 tests unit), pero **ningún camino productivo lo invoca**.

`_resolver_m` (`src/dm_agent/estado/migracion.py:865-895`) sólo intenta el transform si:

```python
estado = _estado_m_fisico(raiz, campaign_id)
if estado is not EstadoArtefacto.PHYSICALLY_ABSENT:
    return estado                      # <-- corta ANTES del transform
...
if diagnostico.clase not in (L4_M_V1, L5_M_V2_LEGACY):
    return EstadoArtefacto.PHYSICALLY_ABSENT
transformar_estado_legacy(...)         # <-- inalcanzable
```

`_estado_m_fisico` (`migracion.py:388-402`) devuelve `PHYSICALLY_PRESENT_VALID` para cualquier
`estado_partida.json` físico no corrupto, incluido `version_schema=1`. Pero `diagnosticar_storage`
sólo clasifica `L4_M_V1`/`L5_M_V2_LEGACY` **cuando el fichero existe** (`version_m == 1/2`).
Por tanto `estado is PHYSICALLY_ABSENT` y `clase in (L4, L5)` son **mutuamente excluyentes**:
la rama del transform es **dead code**.

Además, el entry point `migrar_campaña_legacy`:

1. `L4` + sin `meta.json` ⇒ `ErrorNoAdoptable` (`clase != L3`) ⇒ **rc 2, M queda v1**.
2. `L4` + con `meta.json` ⇒ `resultado_si_ya_registrada` ⇒ **no-op idempotente, M queda v1**.
3. `reanudar_migracion` con journal no-`DONE` y `M` v1 físico ⇒ `_resolver_m` devuelve
   `PRESENT_VALID` ⇒ **M queda v1**.

## 2. Reproducción (sonda read-only sobre `tmp_path`)

```
# L4 + sin meta
clase=L4
$ dm-agent migrar-storage --storage <tmp> --campaña cx
migrar-storage: la campaña 'cx' no es adoptable por W2: clase=L4 ... (rc=2)
M.version_schema == 1

# L4 + meta (migrada antes)
$ dm-agent migrar-storage --storage <tmp> --campaña cx
migrar-storage cx: ya registrada (no-op) (rc=0)
M.version_schema == 1

# transform directo (W3) SÍ funciona
mt.transformar_estado_legacy(...) -> outcome=PUBLICADO, M.version_schema == 2,
                                    7 fronteras PROVEN/FORMA_V2_NULL
```

## 3. Autoridad incumplida

- PLAN §7.1: el flujo del entry point incluye «transforms/reconciliación (W3)».
- PLAN §8-W3 DoD: «M v1→v2 durable».
- AUTORIDAD A3/A3b: el migrador v1→v2 se ejecuta sobre storage.
- PLAN §8-W7 tests E2E: «M legacy», «M-5: crash-safe M migration».

## 4. Owner / severidad / impacto

- **Owner:** W2/W5 (`estado/migracion.py`, `_resolver_m`/orquestación del phase machine). El
  primitivo es W3 y está correcto.
- **Severidad: MODERATE** (categoría «migration legacy campaigns made unreachable»).
- **Impacto real:** **0 campañas reales** (storage real: 0 `M`; los 4 reales son L3). No hay
  pérdida de datos (fail-closed; L4/L5 quedan `RECOVERY_REQUIRED`). El único efecto es que un
  `M` v1/L5 hipotético **no se convierte** a la forma v2 durable.
- **No es Critical:** no hay selección de campaña equivocada, ni fabricación, ni mutación.

## 5. Corrección mínima propuesta (NO aplicada)

En `_resolver_m`, transformar cuando el artefacto físico es un `M` **legacy** (v1 o v2 con
fronteras `null`) en vez de devolverlo `PRESENT_VALID`; p. ej.:

- Calcular primero `diagnostico.clase`.
- Si `clase in (L4_M_V1, L5_M_V2_LEGACY)` y el artefacto físico es la **forma legacy**,
  invocar `transformar_estado_legacy` (idempotente) antes de adjudicar `PRESENT_VALID`.
- Para `L5` con `M` v2 ya actual, `transformar_estado_legacy` devuelve `YA_ACTUAL` (no-op).

Alternativa: exponer en el entry point una ruta para `L4/L5` que, tras el backup W0,
invoque el transform W3 y cierre el journal.

## 6. Acción W7

**NO se parchea producto** (fuera de scope W7; PLAN §8-W7 «Modified files: ninguno productivo»).
Se reporta para adjudicación. La fila E-MLEG/E-M5 de la matriz E2E queda **BLOCKED** y no se
declara DoD final satisfecho.
