# VERIFICACIÓN SOL — R1-05 W12 · MICRO-CLOSURE FINAL POST-REVIEW (F-01 / F-02)

> Revisor adversarial final de W12. **READ-ONLY**: no se editó producto, tests, helpers,
> evidence previo, kernel, PLAN ni storage; no hay staging ni commit. Único artefacto
> creado: este fichero. Modelo: GPT-5.6 Sol (thinking high), contexto fresco, sin
> fallback.
>
> Autoridad: `VERIFICACION-SOL-W12-GUARDS-CLOSURE.md` (review rojo original),
> `ADJUDICACION-CORRECCION-W12-F01-F02.md`, `SENSITIVITY-W12.md`,
> `VERIFICACION-W12-GUARDS.md`, `MAPA-NORMATIVO-W12.md`; y relectura de las cláusulas
> afectadas NK4.7-quater, NK4.8, NK11.8, N3, I-W8 y PLAN §W12.
>
> Objetivo único: decidir si F-01/F-02 están realmente cerrados y si W12 puede
> declararse CLOSED con 0 Critical / 0 Moderate.

---

## 0. VEREDICTO

**ROJO.**

- **0 Critical.**
- **1 Moderate** — **F-03 (residual de F-02)**: el resolver de aliases de
  `tests/_auditoria_w12_ast.py` **no expande un submódulo importado con
  `from paquete import submodulo`** (ni imports relativos) usado como prefijo de la
  llamada. En consecuencia **R9/G-W12-1 y G-W12-5 dejan GREEN** un adaptador construido
  con `transiciones=None` y un segundo `CoordinadorUnidad`, si se accede vía ese alias.
  Es exactamente la clase «alias trivial evade R9/G-W12-5» de §37 y el fallo de
  *fail-closed* que §21 ordena comprobar.

**F-01: CLOSED.** Los cuatro sumideros crudos, el helper writer y los alias de sumidero
son RED con el mensaje del guard correcto; lecturas y `json.dumps` son GREEN. Exenciones
legacy símbolo a símbolo, estrechas.

**F-02: NO CERRADO DEL TODO.** Los seis repros originales de Sol son RED (incluido el
alias `… as X`), pero **queda un hueco de alias** que hace GREEN las mismas violaciones.

La aprobación exige `0 Moderate` y `F-02 CLOSED`; ninguna de las dos se cumple. El
producto vivo sigue limpio (no hay escape vivo); el defecto es de **garantía
estructural** del guard.

---

## 1. PREFLIGHT

```
$ git rev-parse HEAD
13a82da09f5db1189174a56b62ba6960c9fe3c65          # == 13a82da ✔
$ git status --short (W12)
 M src/dm_agent/nucleo/bucle.py
 M tests/test_auditoria_rutas_mutacion.py
?? tests/_auditoria_w12_ast.py
?? tests/test_auditoria_guards_r1_05.py
$ git diff --cached --stat        # vacío (0 staged) ✔
$ git diff --check                # vacío ✔
$ git diff --stat
 src/dm_agent/nucleo/bucle.py           | 35 +++++++++++
 tests/test_auditoria_rutas_mutacion.py | 108 +++++++++++++++++++++++++++++++++
 2 files changed, 143 insertions(+)
```

HEAD == `13a82da`, **0 staged**, sin commit. El revisor no tocó nada del repo; sólo creó
este report. (Los `??` de `.scratch/`, `context.md`, etc. son evidence histórica ajena a
W12 y se preservan.)

sha256 del árbol revisado:

```
f096816aedf704ab287323f2200d962bfedabe420e5c84e1a5c3c47129f906c4  src/dm_agent/nucleo/bucle.py
6d67b41cc496188441bb7308a7bde6d50a423a28de4a0daa53c73574fb2fee9c  tests/test_auditoria_rutas_mutacion.py
4affff9c1de874f4a673247453d17dad12c8422249c9134f8f289e070cf2f6e2  tests/test_auditoria_guards_r1_05.py
bc8f3c654b82ec7ffe2bb7c679e7eb35606f65570a5f21ba7315191e2def0f89  tests/_auditoria_w12_ast.py
```

`bucle.py` conserva el hash exacto de `SENSITIVITY-W12.md` §5
(`f096816a…f906c4`): **ningún cambio nuevo de producto**.

---

## 2. DIFF POST-REVIEW

Cambios **posteriores** al closure rojo (esperados y confirmados):

| fichero | estado | contenido |
|---|---|---|
| `tests/_auditoria_w12_ast.py` | **NUEVO** (untracked) | helpers AST: `Aliases`, `es_sink_raw`, `nombres_none`, `universo_conmutador`, `universo_local`, `violaciones_conmutador`, `construcciones_coordinador`. |
| `tests/test_auditoria_rutas_mutacion.py` | ampliado (`+108`) | R9 reescrito: universo por firma + alias + `Name=None` + posición + fail-closed intra-unidad. |
| `tests/test_auditoria_guards_r1_05.py` | **NUEVO** (untracked) | G-W12-3 por módulo/función con sumideros crudos y exención legacy símbolo a símbolo; G-W12-5 escanea todo `nucleo/` y resuelve alias; + negros/blancos. |
| `src/dm_agent/nucleo/bucle.py` | `+35` (W12 original) | **sin cambios nuevos**. |

**0 cambios nuevos de producto.** `bucle.py` sigue exactamente con los `+35` W12
originales (hash idéntico a la evidence previa).

---

## 3. F-01 — REPRO `open("w")` Y SUMIDEROS CRUDOS

Todos los casos se aplicaron sobre **copia aislada** (`/tmp/w12base` → `/tmp/w12cases/<caso>`,
`tar` sin `.git`/`__pycache__`, `PYTHONPATH` a la copia). Baseline de la copia: W12 focal
**87 passed**. Test objetivo: `test_auditoria_guards_r1_05.py::test_w12_blanco_ningun_efecto_fuera_del_coordinador`.
Se comprobó que el rojo es del guard correcto (mensaje `sumidero físico` / `writer directo`
con símbolo), **no** de SyntaxError/ImportError/fixture/ruff.

| # | mutación inyectada en `turno_durable.py::ejecutar_normal` | resultado | mensaje observado |
|---|---|---|---|
| 3 | `with open(str(self.raiz/'probe.txt'), 'w') as _f: _f.write('pwn')` | **RED** | `turno_durable.py:293 sumidero físico open(write) (NK4.7-quater)` |
| 4 | writer conocido movido a helper: `ejecutar_normal` llama `_probe_helper(co)`; helper hace `co.gestor.guardar_estado_partida(None, None)` | **RED** | `turno_durable.py:_probe_helper:302 writer directo guardar_estado_partida (NK4.7-quater)` |
| 5 | `(self.raiz/'probe.txt').open('w').write('pwn')` | **RED** | `turno_durable.py:293 sumidero físico *.open(write) (NK4.7-quater)` |
| 6 | `import os as _os` + `_os.open(..., O_WRONLY|O_CREAT)` + `_os.replace(...)` + `_os.unlink(...)` | **RED** | `turno_durable.py:294 sumidero físico os.open(write)`; `:296 os.replace`; `:297 os.unlink` |

Los cuatro son **RED por el guard de sumideros** (no por ruff ni excepción). El helper
writer (#4) demuestra que la antigua dependencia de **co-ocurrencia productor+writer en la
misma `FunctionDef`** está eliminada: el writer en un helper no evade.

### 3.1 Negativos (falsos positivos)

| # | mutación | resultado |
|---|---|---|
| 7 | `open(str(...), 'r')` + `(self.raiz/'x.txt').open('r').read()` + `json.dumps({'a':1})` en `ejecutar_normal` | **GREEN** (blanco pasa) |
| 8 | `json.dumps(...)` (ya presente en `nucleo/`) | **GREEN** |
| 9 | alias de sumidero **writer**: `from builtins import open as _open; _open(..., 'w')` | **RED** (`sumidero físico open(write)`) |
| 9 | alias de sumidero **read**: `from builtins import open as _open; _open(..., 'r')` | **GREEN** |
| — | helper writer con alias: `_probe_helper` con `from builtins import open as _open; _open(...,'w')` | **RED** |

`open("r")`, `Path.open("r")`, `json.dumps` **no** se clasifican como writer físico. Los
alias de sumidero declarados (`from builtins import open as _open`, `import os as _os`) se
resuelven y no generan ni evasión ni falso positivo. Tests blancos in-suite que lo fijan:
`test_w12_blanco_lecturas_y_json_dumps_no_son_sinks`.

### 3.2 Exenciones legacy (§25)

`_LEGACY_WRITER_EXEMPT` = `{(agente.py, responder), (bucle.py, _cerrar_fallback),
(bucle.py, _dispatch_y_formatear)}`. Verificado por AST sobre el árbol real:

- son **símbolos concretos**, no módulos completos; sin wildcard;
- contienen exactamente los writers legacy (agente.responder: `registrar_usuario/asistente/
  tool_call/tool_result`; bucle: línea 873 `registrar_entrada`; líneas 914-915
  `registrar_tool_call/tool_result`);
- **un writer añadido en otro símbolo del mismo módulo → RED**: inyectar
  `self.memoria_narrativa.registrar_entrada('x')` en un método nuevo de `bucle.py` ⇒
  `bucle.py:_probe_writer_no_exento:413 writer directo registrar_entrada` (RED);
- **un sumidero crudo dentro de una función exenta también marca** (la exención sólo cubre
  `_WRITERS_DIRECTOS`, no la suma cruda): `open('w')` dentro de `_cerrar_fallback` ⇒
  `bucle.py:874 sumidero físico open(write)` (RED).

F-01 **CLOSED**.

---

## 4. F-02 — REPROS R9 Y COORDINADOR

Test objetivos: `test_r9_ningun_modulo_de_nucleo_construye_sin_conmutador`
(`test_auditoria_rutas_mutacion.py`) y `test_w12_blanco_un_solo_coordinador_y_seam_internal`
(`test_auditoria_guards_r1_05.py`). Módulos de sonda nuevos en `nucleo/` sobre copia aislada.

### 4.1 Los repros originales de Sol (todos RED)

| # | repro | resultado | mensaje |
|---|---|---|---|
| 10 | `nucleo/_probe_new.py`: `class MutadorNuevo: __init__(..., transiciones=None)` + `probe_new_adapter` sin conmutador | **RED** | `nucleo/_probe_new.py probe_new_adapter: R9 linea 7: MutadorNuevo con transiciones=None (NK4.8)` |
| 11 | `nucleo/_probe_alias.py`: `from ...ficha import crear_tools_ficha as _ctf` + `_ctf(g, e)` | **RED** | `… probe_alias: R9 linea 5: crear_tools_ficha sin transiciones= (NK4.8)` |
| 12 | `t = None; _crear_registro(..., transiciones=t)` | **RED** | `… probe_var: R9 linea 3: _crear_registro con transiciones=None (NK4.8)` |
| 13 | `crear_tools_ficha(g, e)` (omisión) | **RED** | `… probe_omitido: R9 linea 5: crear_tools_ficha sin transiciones= (NK4.8)` |
| 14 | `_crear_registro(..., None)` posicional | **RED** | `… probe_pos: R9 linea 2: _crear_registro con transiciones posicional = None (NK4.8)` |
| 15 | alias **con** conmutador real: `_ctf(g, e, transiciones=conmutador)` | **GREEN** | — (no penalti por alias per se) |
| 16 | segundo `CoordinadorUnidad(...)` en `nucleo/bucle.py` (método fuera de owner) | **RED** | `bucle.py:_probe_extra_coordinador:414 CoordinadorUnidad fuera de owner (I-W11/NK11.8)` |
| 17 | segundo coordinador en módulo nuevo `nucleo/_probe_coord.py` | **RED** | `_probe_coord.py:probe:5 CoordinadorUnidad fuera de owner` |
| 18 | alias `from ...coordinador import CoordinadorUnidad as _CU; _CU(...)` | **RED** | `_probe_coord_alias.py:probe:5 CoordinadorUnidad fuera de owner` |
| 19 | coordinadores legítimos del árbol real | **GREEN** | 3 construcciones en `turno_durable.py` (`bootstrap_campaña:130`, `recuperar_bootstrap_campaña:154`, `_coordinador:242`), todas con `despachador_interno`. |

Los seis repros que abrió Sol quedan **RED** con el guard correcto. El paso posicional
existe físicamente en `_crear_registro` y se reproduce.

### 4.2 Owner model (§20) y no-singleton

`_OWNERS_DEL_COORDINADOR` es una allowlist **por función** (no por fichero):
`(turno_durable.py, _coordinador | bootstrap_campaña | recuperar_bootstrap_campaña)`,
explicable desde NK11.8/I-W8/I-W11 (dueño del turno durable y las dos operaciones de
bootstrap/recovery). El árbol real tiene exactamente esas 3 construcciones, cada una con
`despachador_interno`. G-W12-5 **no** impone un singleton global erróneo. PASS.

### 4.3 Fail-closed y aliases triviales (§21/§22/§23) — **HALLAZGO**

**`Aliases.resolver` no resuelve un submódulo importado con `from paquete import submodulo`
cuando se usa como prefijo de llamada**, ni imports relativos. `universo_local` sí cubre
clases/factories **declaradas en la propia unidad**, pero no un adaptador/factory/c
oordinador importado por esa vía.

Repros exactos (módulos nuevos en `nucleo/`, copia aislada):

```python
# nucleo/_probe_fp.py  (R9)
from dm_agent.nucleo import mutaciones
def probe_fp(gestor, eventos):
    return mutaciones.MutadorFicha(gestor, eventos, transiciones=None)
```
```
test_r9_ningun_modulo_de_nucleo_construye_sin_conmutador  →  PASSED  (GREEN)
```
Variantes también GREEN: `from .mutaciones import MutadorFicha` (relativo),
`from . import mutaciones`, y `from .bucle import _crear_registro` + `transiciones=None`.

```python
# nucleo/_probe_coord_fp.py  (G-W12-5)
from dm_agent.estado import coordinador
def probe(raiz, c):
    return coordinador.CoordinadorUnidad(raiz, c)
```
```
test_w12_blanco_un_solo_coordinador_y_seam_internal  →  PASSED  (GREEN)
```
Variante relativa `from ..estado.coordinador import CoordinadorUnidad` también GREEN.

**Focal completa con ambos módulos presentes**: `pytest tests/test_auditoria_rutas_mutacion.py
tests/test_auditoria_guards_r1_05.py -q` → **87 passed**. Ningún otro test del focal los
caza.

Contraste: la forma canónica **absoluta** sí se detecta —
`from dm_agent.nucleo.mutaciones import MutadorFicha` + `transiciones=None` ⇒ **RED**. Es
decir, el hueco no es «código adversario», es una **forma de import trivial y natural**
(`from X import sub; sub.Symbol(...)`), la misma que la adjudicación afirma cubrir
(«Un alias trivial de import no puede hacer GREEN», §2.3).

---

## 5. FINDING

### F-03 — MODERATE — ALIAS DE SUBIMPORTACIÓN / FAIL-OPEN (residual de F-02)

- **ID**: F-03 (residual de F-02).
- **Severidad**: **Moderate** (dispatch §37: «alias trivial evade R9/G-W12-5», «new
  entrypoint sigue invisible»).
- **Cláusula**: NK4.8 (los módulos de `nucleo/` que construyen adaptadores deben cablear
  el conmutador), NK11.8/I-W8 (un solo coordinador / seam `dispatch_interno`), PLAN §W12.
  Dispatch §21 (fail-closed), §23 (alias triviales), §37.
- **Path/línea**:
  - `tests/_auditoria_w12_ast.py:88-104` — `Aliases.resolver`: en `:100` sólo consulta
    `self.modulos`, **nunca `self.simbolos`**, al expandir el prefijo de una llamada
    `prefijo.Simbolo`; un `from pkg import sub` queda como módulo literal `"sub"` y no
    compone con el paquete.
  - `tests/_auditoria_w12_ast.py:347-360` — `_espec_de`: cuando `modulo` no es `None` pero
    no casa con el universo, `candidatos` exige `m == modulo` y, al no encontrarlo,
    devuelve `None`. La llamada **se salta en silencio** (fail-open), en lugar de fallar
    explícitamente (§21).
  - `tests/_auditoria_w12_ast.py:434-436` — `construcciones_coordinador`: descarta toda
    construcción cuyo módulo resuelto no sea exactamente `dm_agent.estado.coordinador`;
    un alias de submódulo/relativo resuelto a `"coordinador"`/`"..estado.coordinador"`
    no se registra.
- **Repro exacto**: ver §4.3 (módulos `nucleo/_probe_fp.py` y `nucleo/_probe_coord_fp.py`;
  focal 87 passed).
- **Consecuencia**: la propiedad que F-02 debía garantizar («los **módulos** de `nucleo/`
  construyan con conmutador»; «un solo coordinador») sigue siendo evadible por una forma de
  import trivial y estándar. La afirmación de cierre «Un alias trivial de import no puede
  hacer GREEN» es **falsa** para `from paquete import submodulo; submodulo.Simbolo(...)`.
- **Corrección mínima** (sólo tests/helpers; no producto): en `Aliases.resolver`, si
  `aplanado[0]` está en `self.simbolos` y su `(módulo, nombre)` apunta a un módulo,
  componer `modulo + "." + nombre` con el resto de la cadena; normalizar módulos relativos
  (`"."`, `".."`) contra el paquete de la unidad escaneada. En `_espec_de` y
  `construcciones_coordinador`, fail-closed cuando el prefijo resuelva a un módulo del
  universo aunque el nombre final no case (no saltar en silencio). Añadir negros R9 y
  G-W12-5 con `from X import sub; sub.Symbol(...)` y con import relativo.

---

## 6. G-W12 — SPOT-CHECKS

| guard | prueba | resultado |
|---|---|---|
| **G-W12-1 / R9** | árbol real (blanco), 10 negros unitarios in-suite, S1/S2 reproducidos | **PASS** para las formas declaradas; **FAIL** residual F-03 (alias de subimportación) |
| **G-W12-2** | S6 reproducido: `transiciones=None` en el borde `_crear_registro` ⇒ `test_arranque_producto_e2e.py` **11 failed** con `AssertionError: NK4.8/NK11.8: el registro productivo no tiene turno.confirmar…` (`bucle.py:427`). Startup sano (base) verde. | **PASS** |
| **G-W12-3** | sumideros crudos + helper + alias (RED), lecturas/`json.dumps` (GREEN); exenciones estrechas | **PASS** |
| **G-W12-4** | sonda de capacidad propia: registro sintético con INTERNAL `interno.renombrado` + PUBLIC `publico.confirmar`. `dispatch_api("interno_renombrado")` / `("interno.renombrado")` → `HerramientaNoAccesible`; `dispatch_api("publico_confirmar")` → ejecuta; `esquemas_disponibles` omite INTERNAL e incluye PUBLIC. Capacidad manda, no el nombre. | **PASS** |
| **G-W12-5** | árbol real (GREEN, 3 owners), segundos coordinadores RED, alias `as` RED | **PASS** para las formas declaradas; **FAIL** residual F-03 (alias de subimportación) |

`test_w12_blanco_unica_internal_y_no_expuesta` (registro **productivo**: única INTERNAL
`turno.confirmar`, `esquemas_disponibles` la omite, `dispatch_api` EXTERNAL la rechaza)
pasa en el focal.

---

## 7. REGRESIÓN / FOCAL (counts reales)

| grupo | comando | resultado |
|---|---|---|
| **W12 focal** | `pytest tests/test_auditoria_rutas_mutacion.py tests/test_auditoria_guards_r1_05.py -q` | **87 passed** ✔ (= reportado; baseline 79, +8) |
| **W11 focal** | precedencia + bootstrap + bootstrap_abort + producto_e2e + crash | **49 passed** ✔ |
| **W10 focal** | `test_bitacora_proyeccion` + `test_bitacora_crash` | **49 passed** ✔ |
| **W9 focal** (6 ficheros) | `test_bucle_producto_e2e`, `test_bucle_reanudacion`, `test_w9_cierre_final`, `test_w9_appends_diferidos`, `test_w9_planificadores_append_llm`, `test_w9_tool_coverage` | **58 passed** ✔ |
| **guards históricos** | writers_directos + rutas_mutacion + guards_r1_05 | **95 passed** ✔ |
| **W8b / históricos** | capacidad, binding, turno_confirmar, bucle_turno_confirmar, bucle_campana, legacy_campana, resolver, sesion_campana, stale_binding | **190 passed** ✔ |
| **suite completa** | `pytest -q` | **3184 passed** in 235.20s ✔ (= reportado) |

Sin regresión; **no hay nuevos falsos positivos** en los guards históricos (full suite
verde). El **hueco F-03** no se manifiesta en el árbol real (no usa relative imports ni
`from pkg import sub` para esos símbolos), pero la focal con los módulos de sonda pasa
(§4.3), lo que prueba que la garantía es incompleta.

---

## 8. CALIDAD

```
ruff check src tests scripts           → All checks passed!
ruff format --check src tests scripts  → 296 files already formatted
mypy src/dm_agent                      → Success: no issues found in 90 source files
python scripts/check_linea_base.py     → ✓ contrato de regresión válido (0 rebaseline)
python scripts/check_perfil.py         → ✓ configuración válida
pytest -q                              → 3184 passed
```

Baseline W11 3160 → W12 3184 (+24). `check_linea_base` **no** pidió rebaseline. No se
debilitó ningún guard histórico ni allowlist.

---

## 9. FRONTERAS

| frontera | estado |
|---|---|
| W9 | **INTACTA** (0 ficheros W9 modificados; focal 58/58) |
| W10 | **INTACTA** (`bitacora_proyeccion.py` 0 diff; focal 49/49) |
| W11 | **INTACTA** (`arranque.py`/bootstrap/precedencia 0 diff; focal 49/49) |
| R1-06 | **INTACTO** (0 migración storage, 0 `M` v1, 0 backup, 0 retirada de fallbacks; `Sesion.ultima`/`campaña_activa` preservados) |
| W13 | **0** (no hay matriz E2E acumulativa) |
| W14 | **0** (no hay conformance global) |

Sólo `tests/` + helper nuevo; `src/` limitado a los `+35` W12 de `bucle.py`. Sin scope
creep.

---

## 10. TABLA DE CIERRE

| elemento | resultado |
|---|---|
| F-01 | **CLOSED** |
| F-02 | **OPEN** (residual F-03) |
| F-03 | **OPEN — MODERATE** |
| `open("w")` | **RED** |
| helper writer | **RED** |
| `Path.open("w")` | **RED** |
| raw os sink | **RED** |
| `open("r")` | **GREEN** (no falso positivo) |
| `Path.open("r")` | **GREEN** (no falso positivo) |
| `json.dumps` | **GREEN** (no falso positivo) |
| alias de sumidero writer / read | **RED / GREEN** |
| new adapter unknown name | **RED** |
| factory import alias (`… as _ctf`) | **RED** |
| `Name=None` | **RED** |
| omitted `transiciones` | **RED** |
| positional `None` | **RED** |
| good alias + real conmutador | **GREEN** (no falso positivo) |
| second coordinator `bucle.py` | **RED** |
| second coordinator arranque/new module | **RED** |
| coordinator alias (`… as _CU`) | **RED** |
| legitimate coordinators | **GREEN** (no falso positivo) |
| **`from paquete import submodulo; submodulo.Symbol(...)` (R9)** | **GREEN — HOLE (F-03)** |
| **`from paquete import submodulo; submodulo.CoordinadorUnidad(...)`** | **GREEN — HOLE (F-03)** |
| **relative imports (R9 y G-W12-5)** | **GREEN — HOLE (F-03)** |
| G-W12-1 | **FAIL** (residual F-03) |
| G-W12-2 | **PASS** |
| G-W12-3 | **PASS** |
| G-W12-4 | **PASS** |
| G-W12-5 | **FAIL** (residual F-03) |
| W9 | **INTACT** |
| W10 | **INTACT** |
| W11 | **INTACT** |
| R1-06 | **INTACT** |
| W13 | **0** |
| W14 | **0** |

---

## 11. DECLARACIÓN FINAL

**R1-05 W12 · FINAL MICRO-CLOSURE: NO APROBADA** (ROJO).

- **0 Critical**, **1 Moderate** — **F-03**: el resolver de aliases no expande
  `from paquete import submodulo` (ni imports relativos) usado como prefijo, y `_espec_de`
  salta en silencio en vez de fallar (fail-open). R9/G-W12-1 y G-W12-5 quedan GREEN ante
  adaptadores con `transiciones=None` y segundos `CoordinadorUnidad` escritos con esa forma
  de import, **contra §21 y §37** y contra la afirmación de cierre «un alias trivial de
  import no puede hacer GREEN».
- **F-01 CLOSED**: sumideros crudos (`open`, `Path.open`, `os.open`/`replace`/`unlink`),
  helper writers y alias de sumidero son RED con el mensaje correcto; lecturas y
  `json.dumps` no son falsos positivos; exenciones legacy símbolo a símbolo.
- Los **seis repros originales de Sol son RED** (incluido el alias `… as X`), pero el
  cierre de F-02 es incompleto.
- El producto vivo sigue limpio; W9/W10/W11 y R1-06 intactos; 0 W13; 0 W14.
- No se corrige, no se commitea. Recomendación mínima: expandir alias de submódulo y
  normalizar relativos en `Aliases.resolver`, y fail-closed en `_espec_de` /
  `construcciones_coordinador`, con negros que ejerciten esas formas.

(NO commit. FIN.)
