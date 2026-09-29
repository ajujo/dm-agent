# CIERRE D-W9-03 — IMPLEMENTATION BACKFILL (HOTFIX W6 + W7 + W9)

> HEAD de partida: `9c68eee909dadd4765f325e657ff3f1604eadb29`.
> Veredicto del review: **A — IMPLEMENTATION BACKFILL**
> (`VERIFICACION-SOL-D-W9-03-DOMAIN-TRANSITION-ARCH-REVIEW.md`).
> Sin commit. Sin W10+. Sin W11. Sin nueva wave. Sin W9-bis. F-08 congelada.

## Objetivo cumplido

Toda `PUBLIC` mutante alcanzable en `M` v2 tiene ahora:

```
PLAN puro → durable plan → effects INTENT → APPLY físico autorizado
→ adjudicación/recovery → S.tool_result
```

sin fallback legacy, sin `ErrorImpactoArquitecturaPlan` por deuda interna, sin schema
durable nuevo y sin wave nueva. El APPLY físico de dominio delega **íntegro** en
`GestorTransiciones` (R0-03), reutilizado sin cambios de protocolo.

## Change audit (paths)

### HOTFIX W6 (`estado/coordinador.py`) — necesidad exacta del review

- `_FAMILIAS_FISICAS += "GestorTransiciones"` (review §3/§40: la familia existía en el
  vocabulario cerrado y el executor la rechazaba).
- `_transiciones_fisicas` con `combate_gestor`/`entidades_gestor`.
- `_ejecutar_transicion_dominio` + rama en `ejecutar_efecto_fisico`.
- `_cross_check_dominio` en la clasificación `EVENT_BACKED`.
- `reparar_r0_03()` (paso 0.a) en `recover_effect` para transiciones de dominio.
- `doc/specs/2026-09-22-r1-05-kernel-normativo.md` NK5.1: nota mínima que **nombra** la
  adjudicación conjunta evento + `after_state` de dominio (residual Moderate del review),
  sin tipo ni schema nuevos.

### GENERALIZATION W7

- `esquemas/unidad.py`: `ToolInvocationPlan.appends_diferidos` (receta diferida para `N>1`;
  aditivo, no toca identidad/`effect_seq`/`validar_U`/F-08).
- `estado/planificacion.py`: `TransicionDominio` + `PlanInvocacion.dominios`.
- `estado/coordinador.py`: `construir_efecto_dominio`/`construir_efecto_evento`,
  `publicar_invocacion_planificada` 0..N, `_construir_tool_invocation_plan`,
  `_mismo_plan_semantico`, `inscribir_entrada_diferida`.

### PLANNERS W9

- `herramientas/`: `ficha`, `hp_xp`, `inventario`, `condiciones`, `entidades`, `aventura`,
  `combate`, `dados`, `narrativa`, `resumen`, `sesion` (extracción pura + planner +
  factory) y `planificadores.py` (registro completo).
- `herramientas/planificadores_dominio.py` (nuevo): recetas puras y `plan_dominio`.
- `nucleo/turno_durable.py`: registro con dependencias reales, skip-on-existing-plan,
  adaptador de recovery API→interno. `nucleo/bucle.py`: cableado.
- tests: `test_w6_domain_transition.py`, `test_w9_tool_coverage.py`,
  `test_w9_planificadores_append_llm.py`, `test_auditoria_writers_directos.py` (audit de
  pureza W9), más adaptaciones de `test_bucle_producto_e2e.py` y `test_w9_cierre_final.py`
  (la premisa «tool sin planner» ya no existe con D-W9-03 cerrado).

### Capas congeladas

`estado/transicion.py` (R0-03) **no** se tocó. `tool_batches`/identidad/`effect_seq`/
`validar_U`/`version_schema=2`/recovery multi-batch (F-08) **no** se tocaron.

## Gates

```
pytest -q                        → 3027 passed
ruff check src tests scripts     → All checks passed
ruff format --check src tests scripts → 282 files already formatted
mypy src/dm_agent                → Success (88 files)
python scripts/check_linea_base.py → ✓
python scripts/check_perfil.py     → ✓
```

Focales: `test_w6_domain_transition.py` 15 passed; `test_w9_tool_coverage.py` +
`test_w9_planificadores_append_llm.py` 10 passed; audit de writers 8 passed;
`-k "combate"` 154 passed.

## Inventario final

`TOTAL=62 PUBLIC=61 INTERNAL=1`: read-only routed 16, mutating routed 45,
**PUBLIC unsupported = 0**, future owner = 0, legacy mutating fallback = 0, W9-bis = 0.

## Residual honesto

- `combate.iniciar` sella un `id` de combate generado por `uuid4` en PLAN; es determinista
  por plan publicado y un re-plan (`recovery` de un batch sin plan) generaría otro id. No
  es identidad de la unidad (`effect_seq`/`invocation_id` no dependen de él) y es el
  comportamiento previo de la tool. No bloquea el cierre.
- La matriz de crash completa (W13) queda fuera de W9; se cubren las ventanas
  load-bearing de dominio con el test de `P` reparado (§63/§66) y el crash harness W0b
  existente para el plan-antes-de-apply.
- Sin commit: pendiente de review GPT-5.6 Sol.

---

## Post-review Sol (D-W9-03-F1 + M1-M4) — corrección

La `VERIFICACION-SOL-D-W9-03-CLOSURE-REVIEW.md` devolvió **0 Critical / 1 Moderate / 4
Minor**. Corrección acotada, sin commit y sin wave nueva:

- **D-W9-03-F1 (Moderate) — CLOSED.** `ToolInvocationPlan.appends_diferidos` se formaliza
  como parte del contrato durable **v2** (NK4.7-bis regla 9 + NK12.2 f-quater) y pasa a
  validarse en `validar_U` (`_validar_appends_diferidos`). No existe otra autoridad durable
  reutilizable (ver `ADJUDICACION-APPENDS-DIFERIDOS.md`). `version_schema` permanece **2**.
- **M1 — CLOSED.** Textos obsoletos de `nucleo/turno_durable.py` (N-only / «cuatro tools» /
  «D-W9-03 OPEN») corregidos.
- **M2 — CLOSED.** E2E real `sesion.cerrar_texto` (normal + recovery + ventana de crash) y
  caso `UNDECIDABLE` de dominio con 0 escrituras (`tests/test_w9_appends_diferidos.py`).
- **M3 — CLOSED.** Audit AST de pureza ampliado a `planificadores_dominio.py` y a funciones
  `plan_*`/`transicion_*`.
- **M4 — CLOSED.** S13-S18 ejecutadas en copia aislada: todas RED y restauradas.

Gates post-corrección: `pytest -q` **3050 passed**; `ruff check`/`format`, `mypy`,
`check_linea_base`, `check_perfil` verdes. F-08 intacta, PUBLIC unsupported = 0, 19 waves,
0 W9-bis. Sin commit: pendiente de micro-closure Sol.
