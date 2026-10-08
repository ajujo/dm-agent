# VERIFICACION-SOL-W8-CLOSURE — Revisión de cierre de F1 (proyección productiva)

- **Rol:** reviewer adversarial de cierre · **Modelo:** GPT-5.6 Sol (thinking high) · **Contexto:** fresco, sin fallback.
- **Modo:** CLOSURE REVIEW ONLY. 0 ediciones de producto/tests/plan, 0 correcciones, 0 staging, 0 commit. Único artefacto: este fichero.
- **Base:** `443ecf8b27ddd65bb1800194526d4375c86b12ba` · `~/Lab/Workspace/dm-agent-r3-w8` · rama `r3-w8`.
- **Objeto:** cierre de F1 (MODERATE) tras `CORRECCION-W8-F1.md`.

---

## 0 — Preflight

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `443ecf8b27ddd65bb1800194526d4375c86b12ba` (== base) ✅ |
| branch | `r3-w8` ✅ |
| staged | 0 ✅ |
| commit | ninguno ✅ |
| `PYTHONPATH=src`; `dm_agent.__file__` | `.../dm-agent-r3-w8/src/dm_agent/__init__.py` ✅ |
| `VERIFICACION-SOL-W8.md` | intacto; contiene `R3-W8 SOL REVIEW — REJECT` ✅ |
| corrección producto | solo `src/dm_agent/nucleo/mutaciones.py` (+23/−2) |

## 1 — Cierre de F1 en el flujo normal: SOUND

`AdaptadorTransicion.guardar_ficha` (dueño único) regenera la proyección **tras** el commit
autoritativo. `personaje.crear`, `ficha.guardar`, `ficha.actualizar`, `hp_xp.*`, `inventario.*`,
`condiciones.*` y combate pasan por `MutadorFicha.ficha`. La matriz A–J (tests productivos)
verifica byte a byte `MD == render_ficha_markdown(gestor.cargar_ficha(...))` y divergencia
`False`; inválido/ajena/colisión ⇒ 0 MD o MD intacto; selección no toca MD. Sensibilidad
F/G/H/I RED. **F1 normal: CLOSED.**

## 2 — Hallazgo F2 · MODERATE · La recuperación R0-03 de una transición de `Ficha` no regenera la proyección

**Autoridad.** `docs/BACKLOG.md:263` R3-04 («Persistidos y disponibles al DM»); `docs/PLAN_FASES.md`
§R3 DoD; R0-03 `GestorTransiciones.reparar`; precedente del repo: `nucleo/arranque.py` paso 8
`reparar_proyeccion` regenera la proyección derivada (`bitacora`) al arrancar — pero **solo**
`bitacora`, no `fichas_md`.

**Ruta de mutación/recuperación (real).**
1. `personaje.crear`/`ficha.guardar` llama a `MutadorFicha` → `AdaptadorTransicion.guardar_ficha` →
   `GestorTransiciones.guardar_ficha` (pendiente → **estado** → eventos → `unlink` pendiente).
2. SIGKILL entre la escritura del estado y el append/limpieza: `Ficha` en disco **nueva**,
   `transicion_pendiente.json` vivo. El hook `_proyectar_ficha_md` **no** se ejecuta (la
   excepción sale de `guardar_ficha`).
3. `GestorTransiciones.reparar(c)` apenda los eventos del pendiente, replaya y limpia el
   pendiente, **sin pasar por el adaptador**; el hook W8 se salta.
4. `arranque.py` regenera `bitacora.md`, no `fichas_md/<pid>.md`.

**Sonda real (`PYTHONPATH=src:.`):** `_append_evento` forzado a fallar tras el estado + `reparar`:

```
tras crash  -> Ficha en disco: True  | MD: False | pendiente: True
reparar: recuperada
tras recovery -> Ficha: 11 | MD exists: False | divergente: True
```

**Estado actual/esperado.** Autoridad `Ficha` = nueva; transacción/evento = completos; sistema
listo; `Markdown` = **ausente**; ninguna ruta productiva lo detecta/regenera
(`detectar_ficha_md_divergente` no se llama en producción; `arranque` solo regenera `bitacora`).
Esperado según R3-04: proyección persistida/coherente tras el estado productivo completado.

**Impacto.** Un crash durante una transición de `Ficha` deja permanentemente la documentación
ausente/desactualizada hasta una **futura mutación manual** de la ficha; `ficha.leer`,
`personaje.seleccionar` y el arranque no la reparan. No hay corrupción de `Ficha`/`M` (no
Critical), pero F1 queda parcialmente abierto en el camino de recuperación R0-03.

**Corrección mínima (no implementada aquí).** Regenerar la proyección tras la recuperación de una
transición de `Ficha` usando el owner existente: extender el paso de `reparar_proyeccion` de
`nucleo/arranque.py` (o el post-`reparar` de R0-03 en el punto de composición) para regenerar
`fichas_md/` de la campaña con `regenerar_ficha_md`; alternativamente, un pequeño owner de
recuperación que detecte divergencia por `detectar_ficha_md_divergente` y regenere. **Sin** meter
Markdown en la transacción/huella/evento de R0-03 (el prompt §27 lo prohíbe) y sin journal nuevo.

## 3 — Resto de verificaciones

| Punto | Resultado |
|---|---|
| 4 Owner coverage | `personaje.crear`/`ficha.*`/`hp_xp.*`/`inventario.*`/`condiciones.*`/combate → `AdaptadorTransicion.guardar_ficha` ✅ |
| 5 One owner | `regenerar_ficha_md` solo en `nucleo/mutaciones.py` (producto) + renderer/tests ✅ |
| 6 Authoritative order | commit `Ficha` → luego `_proyectar_ficha_md` ✅ |
| 7 Authoritative input | `regenerar_ficha_md` recarga la `Ficha` persistida ✅ |
| 8/9 Invalid / wrong campaign | 0 MD; tests productivos ✅ |
| 10-14 Create/guardar/actualizar/HP/inventory | MD == render(Ficha fresca); divergencia `False` ✅ |
| 15 Conditions/non-rendered | el owner regenera; bytes deterministas ✅ |
| 17 Collision | MD existente byte-idéntico ✅ |
| 18 Create retry | W6 sin regresión (R0-03/R8) ✅ |
| 19 Selection | MD sin cambios ✅ |
| 20 MD non-authority | tamper no afecta `Ficha`; detector True; regenerar restaura ✅ |
| 21 R0-03 return | `guardar_ficha` retorna con estado/eventos/pending cerrados ✅ |
| 22-26 Crash/recovery | **F2 MODERATE** ❌ |
| 31 Atomic MD | `actualizar_pending_atomico_durable` ✅ |
| 33 Path | `campañas/<c>/fichas_md/<pid>.md` ✅ |
| 34 DM availability (normal) | artefacto en ruta estable tras crear ✅ |
| 35 W9 deferral | eliminada la afirmación; W9 = conformance/docs ✅ |
| 36/37 Authority | `Ficha`/`M` únicas; sin MD→`Ficha`; activo `M` only ✅ |
| 38-40 Mechanics/H2/R4 | sin recálculo; H2 4+4+4; sin leak R4 ✅ |
| 41 R1 W11 guard | intacto; docstring legítimo (`actualizar_pending_atomico_durable`) ✅ |
| 42 Writer tables/FAMILIAS | sin cambios ✅ |
| 43-46 Sens F/G/H/I | RED (8F / 5F / 8F / 1F) ✅ |
| 47 Recovery sens | **N/A/OPEN** — no hay regeneración automática post-recovery (F2) |
| 48 Original sens A-E | sin debilitar ✅ |
| 49/50 Productive matrix byte-equality | tests A–J usan byte-equality, no subcadena ✅ |

## 4 — Corridas, calidad y sensibilidad

| Suite | Resultado |
|---|---|
| W8 focal | **30 passed** |
| W7 focal | **24 passed** |
| Selector | **111 passed** |
| W6 | **48 passed** |
| W4 focal | **50 passed** |
| R1 recovery | **101 passed** |
| R2 | **138 passed** |
| Auditoría + coverage | **73 passed** |
| Full | **4084 passed** |

| Gate | Resultado |
|---|---|
| `ruff check` / `ruff format --check` | ✅ / ✅ 360 |
| `mypy src/dm_agent` | ✅ 113 |
| `check_perfil` / `check_linea_base` | ✅ / ✅ |

## 5 — Closure table

| Punto | Veredicto |
|---|---|
| IMPORT SOURCE | `…/dm-agent-r3-w8/src/dm_agent/__init__.py` |
| BASE | PASS |
| ORIGINAL REVIEW | PRESERVED |
| F1 (flujo normal) | **CLOSED** |
| PRODUCTIVE OWNER | AdaptadorTransicion.guardar_ficha |
| OWNER COVERAGE | create/guardar/actualizar/hp/inventory/condiciones/combate |
| CREATE / GUARDAR / ACTUALIZAR / HP / INVENTORY | MD CURRENT |
| INVALID / WRONG CAMPAIGN | 0 MD |
| COLLISION / SELECT | MD unchanged |
| AUTHORITATIVE ORDER / INPUT | FICHA → MD; recarga la Ficha |
| MARKDOWN AUTHORITY / MD→FICHA | NO / ABSENT |
| ATOMIC / IDEMPOTENT | SOUND / YES |
| DIVERGENCE AFTER SUCCESS | FALSE |
| R0-03 | UNCHANGED |
| **RECOVERY CALL PATH** | `reparar` apenda/limpia el pendiente; **no** pasa por el adapter |
| **RECOVERY PROJECTION** | **STALE (ausente) — F2 MODERATE** |
| POST-COMMIT CRASH | Ficha nueva, MD ausente; `arranque` solo regenera `bitacora` |
| PROJECTION FAILURE | propaga; Ficha íntegra (post-commit) |
| DM AVAILABILITY (normal) | SOUND |
| W9 DEFERRAL | REMOVED |
| ACTIVE AUTHORITY / MECHANICS / H2 / R4 | M only / no recalc / 4+4+4 / 0 |
| R1 GUARD / WRITER TABLES / FAMILIAS | UNCHANGED |
| SENS F/G/H/I | RED |
| RECOVERY SENS | OPEN (F2) |
| L1/L2 | TRACKED |
| W7/W6/R2 | NO REGRESSION |
| FOCAL / FULL / QUALITY | 30 / 4084 / GREEN |
| STAGED | 0 |

## 6 — Veredicto

**R3-W8 SOL CLOSURE — REJECT.**

- **0 Critical · 1 Moderate (F2).**
- **F1 normal está CLOSED**, pero la recuperación R0-03 de una transición de `Ficha` bypassa el
  hook y deja la proyección **permanentemente ausente** sin ninguna ruta productiva de
  detección/regeneración (`arranque.py` solo regenera `bitacora`). R3-04 exige la ficha
  persistida/documentada tras el estado productivo completado.
- **F2 (MODERATE).** Ruta: crash entre estado y eventos de `GestorTransiciones.guardar_ficha` →
  `reparar` completa sin pasar por `AdaptadorTransicion.guardar_ficha` → `Ficha` nueva, MD ausente;
  sonda reproducible. `Ficha`/`M` permanecen íntegras (no Critical).
- **Corrección mínima:** regenerar la proyección tras la recuperación de una transición de `Ficha`
  (extender el owner de `arranque.reparar_proyeccion` a `fichas_md/`, o post-`reparar` en el punto
  de composición) con `regenerar_ficha_md`, sin acoplar Markdown a la transacción/huella/evento de
  R0-03 y sin journal nuevo.

NO corrections made. Y PARA.
