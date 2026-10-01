# VERIFICACIÓN SOL — R1-05 W12 · MICRO-CLOSURE FINAL F-03 (PACKAGE / RELATIVE IMPORT + FAIL-CLOSED)

> Revisor adversarial final de W12. **READ-ONLY**: no se editó producto, tests, helpers,
> evidence previo, kernel, PLAN ni storage; no hay staging ni commit. Único artefacto
> creado: este fichero. Modelo: GPT-5.6 Sol (thinking high), contexto fresco, sin fallback.
>
> Autoridad leída: `VERIFICACION-SOL-W12-F01-F02-MICRO-CLOSURE.md` (review rojo que abrió
> F-03), `ADJUDICACION-CORRECCION-W12-F03-IMPORT-RESOLUTION.md`,
> `SENSITIVITY-W12.md` §8, `VERIFICACION-W12-GUARDS.md`; y relectura de NK4.8, NK11.8/I-W8
> y PLAN §W12. No se re-reviewó W12 completo.
>
> Objetivo único: decidir si **F-03 está realmente CLOSED** —si
> `from package import submodule` y los imports relativos ya no evaden R9/G-W12-1 ni
> G-W12-5, y si el resolver fail-closed no produce falsos positivos— y por tanto si W12
> puede cerrarse.

---

## 0. VEREDICTO

**APROBADA — VERDE.**

- **0 Critical.**
- **0 Moderate.**
- **F-01 CLOSED. F-02 CLOSED. F-03 CLOSED.**

`from pkg import sub` (con y sin alias `as`), los relativos (`, .`, `..`, `module=None`) y
el fail-closed de símbolo relevante no resoluble **ya no evaden** R9/G-W12-1 ni G-W12-5.
Todos los casos válidos quedan GREEN (sin falsos positivos) y un call desconocido
**irrelevante** sigue siendo invisible. Suite completa **3192 passed**; quality green.

La corrección vive exclusivamente en `tests/` (helper + dos ficheros de test). `src/`
conserva **0 cambios nuevos**: sólo los `+35` W12 originales de `nucleo/bucle.py`, con el
hash exacto de `SENSITIVITY-W12.md` §5.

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
$ git diff --cached --stat        # vacío → 0 staged ✔
$ git diff --check                # vacío ✔
$ git diff --stat
 src/dm_agent/nucleo/bucle.py           | 35 +++++++++++
 tests/test_auditoria_rutas_mutacion.py | 160 +++++++++++++++++++++++++++++++++
 2 files changed, 195 insertions(+)
```

HEAD == `13a82da`, **0 staged**, sin commit. W12 aún sin commitear (cambios en working
tree). El revisor no tocó nada del repo; sólo creó este report.

sha256 del árbol revisado (estable tras la revisión):

```
f096816aedf704ab287323f2200d962bfedabe420e5c84e1a5c3c47129f906c4  src/dm_agent/nucleo/bucle.py
5297d8c0af955d91d07eed0eb48c515e3116bc2e3194e52b99151db5762a4f20  tests/_auditoria_w12_ast.py
b25545ec79a9758efbe9c7b0ebe94c77f06639cf1435a08512351ede11ea0370  tests/test_auditoria_rutas_mutacion.py
77b36ce0316bcc36bf5f5139907442125e19d8ca9274bffe5c5c8ec6aea51e5b  tests/test_auditoria_guards_r1_05.py
```

`bucle.py` = `f096816a…f906c4`, idéntico a `SENSITIVITY-W12.md` §5: **ningún cambio nuevo
de producto**.

---

## 2. DIFF POST-F03

Sólo `tests/`. Confirmado con `git diff --stat` + `git diff --name-only`:

| fichero | estado | contenido |
|---|---|---|
| `tests/_auditoria_w12_ast.py` | untracked (helper) | `Aliases` con `_modulo_absoluto`/`_construir`/`resolver` normalizados; `_prefijo_resoluble`, `_motivo_no_resoluble`, `fallos_coordinador_no_resuelto` (fail-closed); resto W12. |
| `tests/test_auditoria_rutas_mutacion.py` | `+160` | R9: negros `factory_package_import`, `factory_package_import_crear_tools`, `factory_relative_import`, `factory_relative_symbol`, `simbolo_relevante_no_resoluble` + blancos package/relativo/call irrelevante. |
| `tests/test_auditoria_guards_r1_05.py` | untracked | G-W12-5: negros `coordinador_package_import`, `coordinador_relative_import`, `coordinador_no_resoluble` + blancos package-con-seam y call irrelevante. |
| `src/dm_agent/nucleo/bucle.py` | `+35` (W12 original) | **sin cambios nuevos.** |
| evidence W12 | sin cambios | `bucle.py` conserva el hash de la evidence previa. |

**0 cambios nuevos de producto.** `git diff --stat -- src/` → sólo `bucle.py +35`.

---

## 3. ROOT CAUSE FIX (inspección)

`tests/_auditoria_w12_ast.py`:

- `_modulo_absoluto(module, level, paquete)` — normaliza relativos contra el paquete de
  la unidad: `from . import x` → `paquete.x`; `from ..estado import x` →
  `padre.estado`; `from .mutaciones import X` → `paquete.mutaciones`. `module is None`
  (p. ej. `from . import sub`) se trata como sufijo vacío. **Correcto.**
- `_construir` — registra **todo** `ImportFrom` (ya no exige `nodo.module is not None`);
  `Import` con alias guarda el módulo punteado completo. **Correcto.**
- `resolver` — expande el primer componente de una cadena `a.b.f` desde `self.modulos`
  **y** desde `self.simbolos`: `sub.Symbol` → `pkg.sub.Symbol`. Todo AST, sin `substring`
  textual. **Correcto.**
- `_espec_de` — resuelve `(módulo, nombre)`; si no casa en el universo devuelve `None`
  (y el fail-closed se evalúa aparte, no en silencio).
- `_motivo_no_resoluble` — emite fallo sólo si el **nombre final** ∈ universo R9 y el
  prefijo **no** es resoluble (`R9 linea N: <nombre> no resoluble/clasificado (NK4.8
  fail-closed)`).
- `fallos_coordinador_no_resuelto` — análogo para `CoordinadorUnidad` con
  `(NK11.8 fail-closed)`.

---

## 4–11. REPROS EXACTOS (copia aislada `/tmp/w12rev/base` → `.../<caso>`)

Método: `tar` del árbol sin `.git`/`__pycache__`, módulo de sonda nuevo en
`src/dm_agent/nucleo/`, corrida desde **dentro** de la copia con `PYTHONPATH=<copia>/src`,
tests objetivo = los **reales** (`test_r9_ningun_modulo_de_nucleo_construye_sin_conmutador`
y `test_w12_blanco_un_solo_coordinador_y_seam_internal`), nunca mocks del helper.

| # | import form exacta | guard | resultado | mensaje observado |
|---|---|---|---|---|
| 4 | `from dm_agent.nucleo import mutaciones; mutaciones.MutadorFicha(g,e,transiciones=None)` | R9 | **RED** | `nucleo/_probe_fp.py probe_fp: R9 linea 5: MutadorFicha con transiciones=None (NK4.8)` |
| 5 | `from dm_agent.estado import coordinador; coordinador.CoordinadorUnidad(raiz,c)` | G-W12-5 | **RED** | `_probe_coord_fp.py:probe:4 CoordinadorUnidad fuera de owner (I-W11/NK11.8)` |
| 6 | `from . import mutaciones; mutaciones.MutadorFicha(...,transiciones=None)` | R9 | **RED** | `… R9 linea 4: MutadorFicha con transiciones=None (NK4.8)` |
| 7 | `from .mutaciones import MutadorFicha; MutadorFicha(...,transiciones=None)` | R9 | **RED** | `… R9 linea 4: MutadorFicha con transiciones=None (NK4.8)` |
| 8 | `from ..estado import coordinador; coordinador.CoordinadorUnidad(...)` | G-W12-5 | **RED** | `_probe_rel3.py:probe:4 CoordinadorUnidad fuera de owner` |
| 9 | `from ..estado.coordinador import CoordinadorUnidad; CoordinadorUnidad(...)` | G-W12-5 | **RED** | `_probe_rel4.py:probe:4 CoordinadorUnidad fuera de owner` |
| 10 | `from dm_agent.nucleo import mutaciones as m; m.MutadorFicha(...,transiciones=None)` | R9 | **RED** | `… R9 linea 4: MutadorFicha con transiciones=None (NK4.8)` |
| 11 | `from dm_agent.estado import coordinador as cmod; cmod.CoordinadorUnidad(...)` | G-W12-5 | **RED** | `_probe_a2.py:probe:4 CoordinadorUnidad fuera de owner` |

Ningún RED es `SyntaxError`/`ImportError`: el mensaje nombra `MutadorFicha` +
`transiciones=None`, o `CoordinadorUnidad fuera de owner`. Ningún rojo unrelated.

**§19 relative level** (complementario): `from . import mutaciones` (`module=None`,
`level=1`) → RED correcto; `from .. import estado` (`module=None`, `level=2`) +
`estado.coordinador.CoordinadorUnidad(...)` → **RED** (`_probe_l2.py:probe:4`). El cálculo
de `ImportFrom.level` con `module` opcional `None` es correcto.

---

## 12–13. CASOS VÁLIDOS (NO falsos positivos)

| # | caso | resultado |
|---|---|---|
| 12 | `from dm_agent.nucleo import mutaciones; mutaciones.MutadorFicha(..., transiciones=conmutador)` | **GREEN** (`1 passed`) |
| 13 | `from . import mutaciones; mutaciones.MutadorFicha(..., transiciones=conmutador)` | **GREEN** (`1 passed`) |
| — | `from dm_agent.estado import coordinador` en owner `turno_durable.py::_coordinador` con `despachador_interno` (test in-suite) | **GREEN** |

El import relativo **no** se penaliza por sí mismo: sólo la ausencia de conmutador / el
coordinador fuera de owner.

---

## 14–15. FAIL-CLOSED (precisión)

| # | caso | resultado | mensaje |
|---|---|---|---|
| 14 | `misterio.MutadorFicha(g,e,transiciones=None)` (prefijo no resoluble) | **RED (fail-closed)** | `R9 linea 2: MutadorFicha no resoluble/clasificado (NK4.8 fail-closed)` |
| 14b | `misterio.CoordinadorUnidad(raiz,c)` | **RED (fail-closed)** | `_probe_u2.py probe:2 CoordinadorUnidad no resoluble/clasificado (NK11.8 fail-closed)` |
| 15 | `misterio.helper_normal(1,2)` (irrelevante, fuera del universo) | **GREEN** | — |

No hay skip silencioso para el símbolo relevante, y el fail-closed **no** se convierte en
“todo Call desconocido falla”.

---

## 16. ORIGINAL F-02 REPROS (smoke, copia aislada)

Los seis repros originales siguen **RED** con el mensaje correcto:

| repro | resultado |
|---|---|
| new adapter unknown name (`MutadorNuevo(g)` con `__init__(..., transiciones=None)`) | **RED** `R9 linea 7: MutadorNuevo sin transiciones= (NK4.8)` |
| direct import alias (`from …ficha import crear_tools_ficha as _ctf` + `_ctf(g,e)`) | **RED** `R9 linea 4: crear_tools_ficha sin transiciones=` |
| `Name=None` (`t=None; _crear_registro(..., transiciones=t)`) | **RED** `R9 linea 5: _crear_registro con transiciones=None` |
| omitted transiciones | **RED** `R9 linea 4: crear_tools_ficha sin transiciones=` |
| positional None | **RED** `R9 linea 4: _crear_registro con transiciones posicional = None` |
| second `CoordinadorUnidad` en `bucle.py` (fuera de owner) | **RED** `bucle.py:_probe_extra_coordinador:1237 CoordinadorUnidad fuera de owner` |

In-suite: `test_r9_negro_construir_sin_conmutador_marca` **1 passed** (todos los negros
del dict marcan) y los 16 negros G-W12-5 **pasan**. F-02 no regresó.

---

## 17. F-01 SMOKE

| caso | resultado |
|---|---|
| `open(p,"w")` en módulo de `nucleo/` | **RED** `sumidero físico open(write) (NK4.7-quater)` |
| helper writer (`_helper(co) → co.gestor.guardar_estado_partida`) | **RED** `_helper:2 writer directo guardar_estado_partida` |
| `open(p,"r")` + `json.dumps(x)` | **GREEN** (`1 passed`) |

F-01 sigue CLOSED.

---

## 18. ALIAS RESOLVER ROBUSTNESS

Renombrado trivial de alias, contra la **misma** sonda real:

| alias | resultado |
|---|---|
| `from dm_agent.nucleo import mutaciones as m1; m1.MutadorFicha(...,transiciones=None)` | **RED** `MutadorFicha con transiciones=None` |
| `from dm_agent.estado import coordinador as c1; c1.CoordinadorUnidad(raiz,c)` | **RED** `CoordinadorUnidad fuera de owner` |

El resolver no depende del nombre local exacto `mutaciones`/`coordinador`, ni de
`substring` textual: las claves son el alias del AST.

---

## 20. PACKAGE CONTEXT

Todas las sondas se ejecutaron desde copias en `/tmp`, con `PYTHONPATH` a la copia. El
resolver usa el paquete de la unidad (`Aliases.PAQUETE_DEFAULT = "dm_agent.nucleo"`), no
el `cwd`; los relativos se normalizan contra él. Funciona fuera del repo. ✔

---

## 21. NO DYNAMIC IMPORT OVERREACH

El helper **no** intenta soportar `importlib.import_module` dinámico, `__import__`,
monkeypatch ni metaprogramación. `importlib.import_module` aparece **una sola vez**
(`_auditoria_w12_ast.py:287`) y sólo en `universo_conmutador()` para importar los módulos
reales al derivar el universo por firma; no es resolución de imports. Fuera de alcance
declarado, y no se introdujo parser/import system general. ✔

---

## 22. FAIL-CLOSED PRECISION

- `_motivo_no_resoluble` sólo dispara cuando `nombre_llamada` ∈ universo R9 **y** el
  prefijo no es resoluble (`_prefijo_resoluble`); un call irrelevante no dispara (probado
  §15).
- `fallos_coordinador_no_resuelto` sólo dispara para el símbolo `CoordinadorUnidad` con
  prefijo no resoluble; un alias resoluble a un módulo distinto o un call irrelevante no
  dispara.
- No hay `continue` silencioso para el símbolo relevante: el caso no resoluble se
  materializa como finding.

---

## 23–24. UNIVERSOS

- **Constructor universe (R9)**: derivado **por firma** (`inspect.signature`) escaneando
  `nucleo/` y `herramientas/` vía `pkgutil`; `nombres_universo` se deriva de él. **No** se
  añadió una segunda lista manual de nombres para pasar F-03. `universo_local` cubre
  constructores declarados en la propia unidad (fail-closed).
- **Coordinador (G-W12-5)**: identidad canónica única
  `COORDINADOR = ("dm_agent.estado.coordinador", "CoordinadorUnidad")` y detección por
  **símbolo resuelto**, incluidos direct import, alias, package import, package alias,
  relative direct y relative package. **No** depende del string source.

---

## 25. TEST QUALITY

Los tests W12 llaman a los **mismos** helpers que los guards productivos:
`violaciones_conmutador`/`universo_conmutador` (R9) y
`construcciones_coordinador`/`fallos_coordinador_no_resuelto` (G-W12-5). No hay mock del
resolver ni test de una función distinta al guard. Los negros de F-03 se ejercen tanto por
fragmento in-suite como por sonda real en copia (§4–11). Sin false green. ✔

---

## 26–32. REGRESIÓN / FOCAL (counts reales)

| grupo | comando | resultado |
|---|---|---|
| **W12 focal** | `pytest tests/test_auditoria_rutas_mutacion.py tests/test_auditoria_guards_r1_05.py -q` | **95 passed** ✔ |
| **W11 focal** | `precedencia + bootstrap + bootstrap_abort + arranque_producto_e2e + arranque_crash` | **49 passed** ✔ |
| **W10 focal** | `test_bitacora_proyeccion + test_bitacora_crash` | **49 passed** ✔ |
| **W9 focal** | `bucle_producto_e2e + bucle_reanudacion + w9_cierre_final + w9_appends_diferidos + w9_planificadores_append_llm + w9_tool_coverage` | **58 passed** ✔ |
| **guards históricos** | W8b (9 files) + `writers_directos` | **198 passed** ✔ |
| **guards núcleo** | `writers_directos + rutas_mutacion + guards_r1_05` | **103 passed** ✔ |
| **suite completa** | `pytest -q` | **3192 passed** in 238.75s ✔ |

Sin regresión; **no** hay falsos positivos en los guards históricos (suite completa verde).
No se rebaselinó `check_linea_base`.

### 27. G-W12-2 (spot-check)
- Startup sano: `test_arranque_producto_e2e.py` → **11 passed** (GREEN).
- Sensibilidad S6 (copia aislada, `transiciones=None` en `_crear_registro` del borde)
  → `test_arranque_producto_e2e.py` → **11 failed**, `AssertionError: NK4.8/NK11.8: el
  registro productivo no tiene turno.confirmar…` (`bucle.py`). **RED correcto.**

### 28. G-W12-4 (spot-check)
`-k "capacidad or internal or lista_negra or join or unica"` → **8 passed**.
INTERNAL renombrada / por capacidad rechaza fuera de owner y omite en
`esquemas_disponibles`; PUBLIC confirmar-like permitida. **PASS.**

---

## 33. QUALITY

```
ruff check src tests scripts           → All checks passed!
ruff format --check src tests scripts  → 296 files already formatted
mypy src/dm_agent                      → Success: no issues found in 90 source files
python scripts/check_linea_base.py     → ✓ contrato de regresión válido (0 rebaseline)
python scripts/check_perfil.py         → ✓ configuración válida
pytest -q                              → 3192 passed
```

---

## 34. FRONTERAS

| frontera | estado |
|---|---|
| W9 | **INTACTA** (0 ficheros productivos W9 modificados; focal 58/58) |
| W10 | **INTACTA** (focal 49/49) |
| W11 | **INTACTA** (focal 49/49) |
| R1-06 | **INTACTO** (0 storage, 0 migración, 0 backup, 0 retirada de fallbacks) |
| W13 | **0** |
| W14 | **0** |
| kernel/PLAN/docs | **0 cambios** (`git status --short` no lista `doc/specs`, `PLAN`, `docs/`) |

---

## 35. STATUS FINAL

```
$ git rev-parse HEAD
13a82da09f5db1189174a56b62ba6960c9fe3c65          # == 13a82da ✔
$ git diff --cached --stat                         # vacío → 0 staged ✔
$ git diff --check                                 # vacío ✔
$ git diff --name-only
src/dm_agent/nucleo/bucle.py
tests/test_auditoria_rutas_mutacion.py
```

El revisor sólo creó este report. `src/dm_agent/nucleo/bucle.py` sigue con los `+35` W12
originales (hash `f096816a…f906c4`).

---

## 36. CLOSURE TABLE

| elemento | resultado |
|---|---|
| F-01 | **CLOSED** |
| F-02 | **CLOSED** |
| F-03 | **CLOSED** |
| package-import adapter | **RED** |
| package-import coordinator | **RED** |
| package-import alias adapter | **RED** |
| package-import alias coordinator | **RED** |
| relative package adapter | **RED** |
| relative direct adapter | **RED** |
| relative package coordinator | **RED** |
| relative direct coordinator | **RED** |
| good package import | **GREEN** |
| good relative import | **GREEN** |
| unknown relevant | **FAIL-CLOSED** |
| unknown irrelevant | **GREEN** |
| original F02 repros | **RED** |
| open write | **RED** |
| helper writer | **RED** |
| open read | **GREEN** |
| json.dumps | **GREEN** |
| G-W12-1 / R9 | **PASS** |
| G-W12-2 | **PASS** |
| G-W12-3 | **PASS** |
| G-W12-4 | **PASS** |
| G-W12-5 | **PASS** |
| W9 | **INTACT** |
| W10 | **INTACT** |
| W11 | **INTACT** |
| R1-06 | **INTACT** |
| W13 | **0** |
| W14 | **0** |

---

## 37. SEVERITY

**0 Critical. 0 Moderate.** Ningún escape productivo real, ninguna evasión de
package/relative/alias, ningún skip silencioso de símbolo relevante, ningún falso positivo
sobre imports válidos, ninguna regresión de F-01/F-02.

---

## 38. DECLARACIÓN FINAL

**R1-05 W12 · FINAL MICRO-CLOSURE F-03 · APROBADA.**

0 Critical · 0 Moderate · F-01 CLOSED · F-02 CLOSED · F-03 CLOSED.
PACKAGE IMPORT PROTEGIDO · RELATIVE IMPORT PROTEGIDO · PACKAGE ALIAS PROTEGIDO ·
RELATIVE DIRECT IMPORT PROTEGIDO · UNKNOWN RELEVANT SYMBOL FAIL-CLOSED · UNKNOWN
IRRELEVANT CALL GREEN · NO FALSE POSITIVES · G-W12-1..5 PASS · W9/W10/W11 INTACTAS ·
R1-06 INTACTO · 0 W13 · 0 W14.

**W12 CLOSED — LISTO PARA INTEGRACIÓN GIT BISECTABLE.**

**NO commit. Y PARA.**
