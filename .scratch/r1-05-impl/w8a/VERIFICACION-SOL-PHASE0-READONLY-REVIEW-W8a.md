# R1-05 W8a — PHASE-0 / READ-ONLY / ZERO-WRITE / PRE-BEGIN REVIEW

> Modelo: GPT-5.6 Sol · thinking: high · contexto fresco · sin fallback.
> Modo: **read-only**. No se editó ni commiteó nada durante el review.
> HEAD verificado: `ddd7d811c7111602cf45911ffdfc16eafec5e460`.
> Estado revisado: W8a implementada sin commit; staged vacío; únicos cambios tracked =
> `src/dm_agent/herramientas/registro.py` y `tests/test_r1_05_baseline.py`.
>
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK11.1 L3239-3315,
> NK11.5 L3851-3889, NK11.6 L3891-3920) y PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (tabla L141-144; §W8a
> L996-1056; §W8b L1058-1118; §W9 L1121+).

---

## 1. Ownership adjudication (kernel + PLAN actuales)

| elemento | kernel | PLAN (tabla + secciones) | **owner** |
|---|---|---|---|
| **raw parse** (`/tool`, args del LLM) | borde externo, antes de FASE 0 | main-loop/edge → `bucle.py`/`agente.py` | **W9** (borde); no W8a |
| **lookup** (nombre→tool, mismo registro) | prerequisito de bloque A | `registro.py` (fichero W8a) | **W8a** (resolución read-only); el **gate** de vocabulario, W8b |
| **schema** | NK11.5 `validar_argumentos_herramienta` | fila L141 → `validacion_schema.py` | **W8a** |
| **identity** (bloque C) | NK11.6 / NK11.1-C | fila L143 → `binding_campana.py` | **W8b** |
| **campaign** (bloques C/D) | NK11.6 / NK11.1-C-D | fila L143 + §W8b | **W8b** |
| **capability** (bloque B) | NK11.1-B / NK11.8 | fila L142 → `base.py`/`registro.py` | **W8b** |
| **productive dispatch wiring** | R1-05-145 («FASE 0 y el dispatch») | fila L142 (FASE 0 A/B/C/D + gate en `registro.py`) → W8b; §W8a rollback «sin consumidor productivo hasta W8b/W9»; §W8b pseudocódigo `dispatch_api` | **W8b** (cableado+gate); call-sites, **W9** |

**Resolución.** Contradicción interna del PLAN: el §W8a **objetivo** menciona «identidad/binding
(bloque C) y precondiciones (bloque D)» y sus tests nombran el dispatch, pero (a) la tabla de
ownership L141-144 asigna A/B/C/D + gate a W8b, (b) los «Ficheros previstos» de W8a son sólo
`validacion_schema.py`+`registro.py`, (c) «Invariantes» de W8a = NK11.5 + NK11.1 **bloque A**, (d)
el rollback dice «sin consumidor productivo hasta W8b/W9», y (e) §W8b reclama explícitamente binding
y gate. **Manda la tabla de ownership + el rollback del §W8a.** W8a = bloque A (validador + seam de
lookup read-only); B/C/D + gate + binding + cableado del dispatch = W8b; borde/parse = W9.

**Corroboración empírica del diferido.** Los 12 tests que rompían al cablear el validador en
`dispatch` usan *dispatch interno programático* (`test_tools_hp_xp.py`, `test_tools_consecuencia.py`,
`test_transicion_tools.py` → `reg.dispatch(...)` con kwargs internos `_hp_antes`) o dobles con
`schema={properties:{}, additionalProperties:False}` que reciben args (`test_cli.py:127`,
`test_agent_tool_robustness.py`). Validar el `dispatch` interno sería sobre-alcance; el borde
correcto es `dispatch_api` (W8b/W9). El diferido es correcto, no un defecto.

---

## 2. Review PHASE-0 / READ-ONLY / ZERO-WRITE / PRE-BEGIN

| dimensión | veredicto | evidencia |
|---|---|---|
| parse de forma raíz | ✅ | `validar_argumentos_herramienta` valida `type:object` contra `None`/lista/escalar |
| lookup interno + API, exacto, sin fuzzy | ✅ | `registro.resolver`; `HerramientaNoRegistrada` fail-closed; sin colisión (API names no llevan punto y colisión se rechaza en `registrar`) |
| schema / argumentos | ✅ | dialecto real, recursivo, `enum` por valor JSON, `integer`≠bool/float-frac, cotas, `items`, `additionalProperties:false`; keyword desconocido ⇒ `error_configuracion` |
| `validar_argumentos_herramienta` read-only | ✅ | módulo puro (sin imports de `estado`/`nucleo`/`os`); AST prohíbe `open/write/begin/ejecutar/publicar`; no muta `args`, no inyecta `default` |
| identidad / campaña | N/A W8a (**W8b**) | correctamente no implementadas; no se declaran |
| ZERO-WRITE válido | ✅ | inventario byte-a-byte + guardia de primitivas (`builtins.open`, `Path.write_*`, `os.replace/mkdir/...`) |
| ZERO-WRITE inválido | ✅ | required/adicional/tipo/enum/desconocida ⇒ sin bytes nuevos, sin `.tmp`, sin `turno_pendiente.json` |
| no BEGIN / INTENT / effect_seq | ✅ | sin `begin_unidad`/coordinador; AST puro; `test_dispatch_productivo_no_valida_aun_schema_w8b` guarda la frontera |
| no tool execution / no batch / no plan | ✅ | `portadora.ejecuciones==0`; sin `LLMToolBatch`/`ToolInvocationPlan`; W7 intacto |
| determinismo | ✅ | misma tupla ⇒ mismo veredicto; sin reloj/uuid/aleatoriedad |
| `turno.confirmar` no expuesta | ✅ | no registrada; `tests/test_turno_confirmar_no_expuesta.py` verde |
| W8b/W9 boundary intacto | ✅ | 0 hits de `PUBLIC/INTERNAL/capacidad/binding_campana`; `base.py`/`bucle.py`/`agente.py`/coordinador sin tocar |

**Esquema (dialecto real).** `type`, `properties`, `required`, `additionalProperties` (sólo
`false`), `enum`, `minimum`, `maximum`, `items` (sub-schema único); `description`/`default` no
validan. Fail-closed ante keyword desconocido (`error_configuracion`). Recursivo en objetos y
arrays/`items`. Sin inyección de `default`. Sin mutación de `args`.

**Semántica bool/int/enum.** `integer` rechaza `bool`; `number` admite `int`; `enum` compara por
valor JSON (no confunde `True` con `1`); `1.0` se acepta como `integer` (compatible con el kernel:
sólo se rechaza `float` con parte fraccionaria).

**Verificación independiente (no fiada del evidence).**
- Suite focal W8a + baseline + turno.confirmar: **60 passed**.
- Suite completa: **2878 passed**.
- Auditoría AST propia (50 schemas): **0 keywords no soportados**.
- `ruff check src tests scripts` limpio · `ruff format --check` 260 ok · `mypy src/dm_agent` limpio
  (84 ficheros).
- `git diff --stat` de W3/W5/W6/W7 (`agente`,`bucle`,`planificacion`,`coordinador`,`commit`,
  `reconciliacion`,`transicion`,`planificadores`): **vacío**.

---

## 3. Findings

**Critical: 0. Moderate: 0.**

**Minor / Informational (no bloquean W8a):**
1. **Desviación del texto del PLAN §W8a sobre el test de dispatch.** El PLAN describe
   `test_validacion_schema_fase0.py` como «el mismo validador en FASE 0 y dispatch»; la
   implementación prueba el seam y **guarda que el dispatch productivo aún no valida** (W8b). Es
   consecuencia de la contradicción interna del PLAN y de su propio rollback; la propiedad de
   equivalencia R1-05-145 queda como obligación de **W8b** al cablear `dispatch_api`, junto con el
   arreglo de los dobles de test con schema vacío (`test_cli.py`, `test_agent_tool_robustness.py`)
   y de los tests de dispatch interno. Documentado en `VERIFICACION` §16.2.
2. **`integer` acepta `1.0`.** Fiel al texto del kernel («no admite float **con parte
   fraccionaria**»), pero conviene dejarlo anotado por si un review futuro prefiere semántica
   estricta.
3. **Fuera de alcance W8a:** `ruff check .` reporta 28 errores preexistentes en `.scratch/` (probes
   de W4/W5) y `mypy scripts` falla por doble módulo `_regreso`; el gate del PLAN
   (`src tests scripts` / `mypy src/dm_agent`) está limpio.

---

## 4. Veredicto

# ✅ W8a APROBADA — 0 Critical, 0 Moderate

Ownership resuelto: **raw parse → W9 (borde); lookup+schema → W8a;
identity/campaña/capability/gate/binding/productive-dispatch-wiring → W8b**. W8a entrega
exactamente el bloque A (validador autoritativo + seam read-only) conforme a la tabla de ownership y
al rollback del PLAN, sin cambiar comportamiento productivo y con la frontera W8b/W9 intacta.

**Follow-ups no bloqueantes trasladados a W8b:** (1) `dispatch_api` usa el validador; (2)
equivalencia de veredicto FASE-0 / `dispatch_api`; (3) PUBLIC/INTERNAL; (4) capability; (5)
identity/campaign binding; (6) corregir dobles de test con schema vacío incompatible con sus args.

**NO commit. NO W8b. NO W9.**
