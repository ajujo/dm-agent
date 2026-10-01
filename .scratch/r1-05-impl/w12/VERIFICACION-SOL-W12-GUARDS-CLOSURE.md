# VERIFICACIÓN SOL — R1-05 W12 · GUARDS / ESCAPE-HATCH CLOSURE / PRODUCT-PATH HARDENING

> Revisor adversarial final de W12. **READ-ONLY**: no se editó producto, tests, evidence
> previo, kernel ni PLAN; no hay staging ni commit. Único artefacto creado: este fichero.
> Modelo: GPT-5.6 Sol (thinking high), contexto fresco, sin fallback.
>
> Autoridad primaria reconstruida **antes** de leer el mapa del implementer:
> `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK4.7-quater, NK4.8, NK11.1, NK11.8,
> N2, N3, I-W8, I-W13) y
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W12 (líneas 1332-1385).
> `MAPA-NORMATIVO-W12.md` / `SENSITIVITY-W12.md` / `VERIFICACION-W12-GUARDS.md` leídos
> **después**, como evidencia del implementer, nunca como autoridad.

---

## 0. VEREDICTO

**ROJO.**

- **0 Critical.**
- **2 Moderate** (F-01, F-02), ambos **STRUCTURAL GUARD GAP / TEST/SENSITIVITY GAP**,
  ninguno PRODUCT BUG.

El producto actual está limpio (no existe escape vivo; W9/W10/W11 intactas; suite
completa verde). Pero **dos guards de W12 no cubren la propiedad que el kernel/PLAN les
asigna**, y la aprobación exige `0 Moderate`:

- **F-01** — G-W12-3 no detecta un efecto durable fuera del coordinador escrito con
  `open(...)` (ni un writer conocido movido a un helper), pese a que
  `MAPA-NORMATIVO-W12.md` §G-W12-3 lista `open` explícitamente como objetivo.
- **F-02** — G-W12-1/R9 y G-W12-5 dejan **invisibles entrypoints futuros** (adaptador/
  factory nuevos; `CoordinadorUnidad` fuera de `turno_durable.py`) y no resisten alias,
  contra lo que exigen el dispatch §46/§47 y el propio comentario del guard.

No se corrige nada (política del dispatch).

---

## 1. PREFLIGHT

```
$ git rev-parse HEAD
13a82da09f5db1189174a56b62ba6960c9fe3c65          # == 13a82da ✔

$ git diff --stat
 src/dm_agent/nucleo/bucle.py           |  35 ++++++++++
 tests/test_auditoria_rutas_mutacion.py | 120 +++++++++++++++++++++++++++++++++

$ git diff --name-status
M  src/dm_agent/nucleo/bucle.py
M  tests/test_auditoria_rutas_mutacion.py
# + tests/test_auditoria_guards_r1_05.py (untracked, nuevo)

$ git diff --check          # vacío
$ git diff --cached --stat  # vacío (0 staged) ✔
```

HEAD == `13a82da`, 0 staged, 0 cambios del revisor en el repo. La lista de cambios
reportada por el implementer (`bucle.py +35`, `test_auditoria_rutas_mutacion.py +120`,
`test_auditoria_guards_r1_05.py` nuevo) **es completa**: `git diff` sólo lista esos dos
tracked y el tercero es el untracked. Los untracked `.scratch/`, `context.md`, etc. son
evidence histórica ajena a W12 y se preservan.

Hashes del repo tras toda la revisión (coinciden **byte a byte** con `SENSITIVITY-W12.md`
§5, lo que prueba que ninguna sonda tocó el repo):

```
f096816a...f906c4  src/dm_agent/nucleo/bucle.py
7edefae4...1d68    src/dm_agent/nucleo/turno_durable.py
fb977815...b14     src/dm_agent/herramientas/registro.py
a3456174...6e6c    tests/test_auditoria_rutas_mutacion.py
5a8ed92b...42340   tests/test_auditoria_guards_r1_05.py
```

---

## 2. CONTRATO W12 RECONSTRUIDO DESDE AUTORIDAD PRIMARIA

Tabla independiente (no copiada del MAPA). «Blanco» = árbol real verde; «negro» =
violación mínima inyectada que debe poner el guard RED.

| ID | requisito / cláusula exacta | escape prohibido | propiedad estructural a proteger | blanco requerido | negro requerido | clasificación |
|---|---|---|---|---|---|---|
| **G-W12-1** | NK4.8: «La vía directa … con `transiciones=None` … se **prohíbe en el borde productivo**. … la prohibición se aserta por AST: los módulos de `nucleo/` que construyen adaptadores deben cablear el conmutador». PLAN: «regla nueva que prohíbe que los módulos de `nucleo/` construyan adaptadores con `transiciones=None`». | `_crear_registro`/`crear_tools_*`/`Mutador*`/`AdaptadorTransicion` con `None` u omitido | todo `nucleo/*.py` construye con conmutador no nulo | árbol real pasa | mutación en `nucleo/` con `None`/omitido ⇒ RED | **COVERED** (parcial en robustez, ver F-02) |
| **G-W12-2** | NK4.8: «El borde construye **siempre** el conmutador y lo reparte **una vez**». NK11.8/I-W8: el escritor de `M` es `turno.confirmar` por el registro. | borde con registro sin `turno.confirmar` / conmutador no compartido | arranque productivo falla antes de trabajo durable | startup W11 normal verde | borde sin conmutador ⇒ E2E RED | **COVERED** |
| **G-W12-3** | NK4.7-quater: «Toda escritura real … **debe** aparecer como `EfectoPersistido` preinscrito … un writer directo oculto fuera del plan no está permitido». N3: INTENT durable precede a todo efecto físico. PLAN: «AST sobre efectos fuera del coordinator». | writer directo (`Sesion.*`, `GestorEstado.guardar_*`, `registrar_entrada`, `write_text`/`write_bytes`/`open`, `os.replace`…) junto al camino durable | ningún efecto físico fuera de los productores del coordinador | `nucleo/` real verde | writer directo junto a productores ⇒ RED | **PARTIAL** → **FAIL** (F-01) |
| **G-W12-4** | NK11.1: «una herramienta `INTERNAL` **jamás** es invocable por `/tool`, por los comandos cómodos ni por el LLM, tampoco `turno.confirmar`. … El gate cubre los **dos** vocabularios. … **Prohibido** una constante con forma de lista de nombres … Tools `INTERNAL` en R1-05: sólo `turno.confirmar`». I-W13. | exponer INTERNAL; degradar a PUBLIC; lista negra por nombre; JOIN-FASE-0 sin gate | filtro **por capacidad**, no por nombre; única INTERNAL | registro productivo verde | degradar capacidad / lista negra ⇒ RED | **COVERED** |
| **G-W12-5** | NK11.8: «El coordinador … llama **programáticamente** a una tool **registrada** del conmutador, `turno.confirmar`, por la vía normal del registro. **El coordinador NO escribe `M` directamente**». I-W8. | segunda instancia de `CoordinadorUnidad` / seam paralelo / `_coordinador` sin `despachador_interno` | un solo coordinador por owner + seam `dispatch_interno` | `turno_durable.py` real verde | segundo coordinador / seam ausente ⇒ RED | **PARTIAL** → **FAIL** (F-02) |
| **N2** | «Toda salida de un productor durable parsea y pasa `validar_U`». | productor directo que emite forma inválida | composición de G-W12-1/2/3 | — | — | **COVERED por composición** (no exige validador nuevo) |
| **N3** | «El INTENT durable precede a todo efecto físico». | efecto físico sin `U` | cubierto por G-W12-1/3 | — | — | **COVERED por composición** |

**Conclusión de contrato**: W12 asigna 5 guards; existen 5. No falta ningún guard
requerido. Los defectos son de **robustez del guard** (F-01/F-02), no de cobertura
nominal. NO HARD STOP por indeterminación.

---

## 3. CLASIFICACIÓN DEL DIFF

`bucle.py` (35 líneas): añade `self._verificar_cableado_conmutador()` en `__init__` y el
método homónimo (aserciones NK4.8/NK11.8). Clasificación: **guard runtime de borde**
(G-W12-2). No introduce estado, IO, feature flag ni semántica nueva: lee `self.transiciones`
y `self.registro`, no muta nada.

`test_auditoria_rutas_mutacion.py` (120 líneas): regla **R9** (G-W12-1): `ast` sobre
`nucleo/*.py`, descubre factories por firma, adaptadores/registro por nombre fijo, y
marca `Transiciones=None`/omitido. Clasificación: **guard estructural AST** + blancos y
negro. Sin scope creep (no toca otras reglas R1–R8 ni allowlists).

`tests/test_auditoria_guards_r1_05.py` (nuevo, 13 tests): G-W12-3 (co-ocurrencia
productor/writer), G-W12-5 (ownership/seam de coordinador), G-W12-4 (capacidad/INTERNAL).
Clasificación: **guards estructurales AST + un blanco funcional sobre el registro
productivo**. El blanco funcional de G-W12-4 (`_registro_productivo`) construye el registro
real con `transiciones`, lo cual es correcto.

No hay changeset productivo fuera de `bucle.py`. No hay cambios en W9/W10/W11 ni en
`estado/`, `persistencia/`, `memoria/`, `herramientas/` (R1-06/legacy preservados).

---

## 4. GUARDS LOAD-BEARING (reproducción independiente)

Sondas en copia aislada `/tmp/w12sol` (tar del árbol, sin `.git`/`__pycache__`), nunca
sobre el repo. Baseline de la copia: W12 focal **79 passed**.

| sonda | mutación inyectada | test objetivo | resultado observado |
|---|---|---|---|
| **S3** (reproducida) | `self.agente.gestor.guardar_estado_partida(None, None)` en `turno_durable.py::ejecutar_normal` (ya usa productores) | `test_w12_blanco_ningun_efecto_fuera_del_coordinador` | **RED** — «efecto fuera del coordinador … usa [...productores...] y escribe directo ['guardar_estado_partida']» ✔ |
| **S6** (reproducida) | `_crear_registro(..., transiciones=None)` en el borde | `tests/test_arranque_producto_e2e.py` | **RED 11 failed** — `AssertionError: NK4.8/NK11.8: el registro productivo no tiene turno.confirmar; el conmutador no se repartió a las factories` (`bucle.py:427`) ✔ |
| S1/S2 (R9) | — | `test_r9_...` | load-bearing por construcción AST + negros unitarios (no reproducida la copia byte a byte, pero el mecanismo es idéntico a S3/S6 y el negro unitario cubre las 4 formas) |
| **G-W12-4 capability** (sonda propia) | registro sintético: INTERNAL `interno.renombrado` + PUBLIC `publico.confirmar` | `dispatch_api` / `esquemas_disponibles` | INTERNAL renombrada **rechazada** externamente; PUBLIC con nombre «confirmar-like» **ejecutada**; listado omite INTERNAL. **Capacidad manda, no el nombre** ✔ (dispatch §15/§48) |

Los rojos S3/S6 se atribuyen al guard correcto (mensaje con cláusula + symbol/path), no a
SyntaxError/ImportError/fixture. Las mutaciones son sintácticamente válidas.

**G-W12-2 runtime**: la aserción se ejecuta en `SesionInteractiva.__init__` (una vez, no
cada turno), antes de resolver campaña/REPL y antes de trabajo durable; es read-only,
determinista y barata. Positivo (árbol sano) **GREEN**: W11 focal 49/49 y E2E de producto
verde. No crea un segundo modelo de autoridad. TOCTOU: el registro no se congela, pero
ninguna ruta productiva lo muta después del check; no hay TOCTOU productivo.

**Observación (no finding)**: el guard runtime usa `assert`, por lo que `python -O`/
`PYTHONOPTIMIZE` lo elimina. No hay entrypoint que corra con `-O` (`[project.scripts]
dm-agent = dm_agent.cli:main`), así que no es bypass productivo. El guard estructural R9
sigue actuando como test.

---

## 5. FINDINGS

### F-01 — MODERATE — STRUCTURAL GUARD GAP / TEST GAP

- **ID**: F-01
- **Severidad**: **Moderate** (dispatch §55: «AST guard solo detecta forma textual /
  trivial»).
- **Cláusula**: NK4.7-quater; N3; PLAN §W12 («ningún efecto fuera del coordinator», «AST
  sobre efectos fuera del coordinator»).
- **Guard afectado**: **G-W12-3** (`tests/test_auditoria_guards_r1_05.py`,
  `_efectos_fuera_del_coordinador` + `_WRITERS_DIRECTOS` + blanco
  `test_w12_blanco_ningun_efecto_fuera_del_coordinador`).
- **Path/línea**: `tests/test_auditoria_guards_r1_05.py:53-71` (`_WRITERS_DIRECTOS`),
  `:82-101` (`_efectos_fuera_del_coordinador`), `:104-113` (blanco).
- **Reproducción** (copia `/tmp/w12sol`, mutación sintácticamente válida y cerrada, sin
  ResourceWarning):

  ```python
  # src/dm_agent/nucleo/turno_durable.py :: ejecutar_normal, justo tras producir S.user
  with open(str(self.raiz / 'probe.txt'), 'w') as _f:
      _f.write('pwn')
  ```

  ```
  PYTHONPATH=/tmp/w12sol/src pytest \
    tests/test_auditoria_guards_r1_05.py tests/test_auditoria_rutas_mutacion.py \
    tests/test_auditoria_writers_directos.py tests/test_bucle_producto_e2e.py \
    tests/test_arranque_producto_e2e.py -q
  → 114 passed          # NINGÚN test detecta la escritura directa
  ```

  Variante equivalente: mover un writer **conocido** a un helper —
  `ejecutar_normal` llama `self._escribir_directo_probe()` y el helper define
  `contexto.guardar_estado_partida(None, None)`. El blanco de G-W12-3 **pasa** (el helper
  no contiene ningún productor del coordinador). (El guard W9
  `test_turno_durable_no_llama_writers_directos` sí lo caza, pero sólo porque escanea
  `turno_durable.py` entero; G-W12-3 —que dice ampliar la cobertura a todo `nucleo/`— no.)
- **Por qué el blanco/negro es insuficiente**:
  1. `_WRITERS_DIRECTOS` es una lista fija que **omite `open`/`os.open`/`os.replace`/
     `os.unlink`/`json.dump`**, aunque `MAPA-NORMATIVO-W12.md` (fila G-W12-3) declara
     explícitamente que el guard cubre `…write_text/write_bytes/open`. La evidencia del
     implementer sobre-afirma la cobertura real.
  2. El diseño es **co-ocurrencia en la misma `FunctionDef`**: basta que el writer viva en
     un helper (o nivel de módulo) para evadir el blanco, aunque el writer sea de la lista.
  3. El guard W9 tampoco cubre `open` (`_WRITERS_LEGACY` también lo omite), de modo que el
     sumidero crudo `open()` queda sin guarda en el camino durable.
- **Consecuencia**: una regresión futura que escriba estado durable fuera del coordinador
  usando `open()` (bajo la cabeza del propio MAPA del implementer) no rompe ningún test:
  el «escape W12» no queda cerrado a nivel de guard. Es la única sonda que produjo un
  efecto físico ilegítimo **sin RED en ningún test real** (las sondas con
  `guardar_estado_partida` sí caen, por S3 o por W9).
- **Corrección mínima**: añadir a la detección los sumideros crudos (`open`, `os.open`,
  `os.replace`, `os.unlink`, `json.dump`, `Path.open`) y evaluar por **módulo** (todo
  `nucleo/`) en lugar de exigir co-ocurrencia intra-función, o marcar directamente
  cualquier writer directo en el camino durable sin condicionarlo a un productor en la
  misma función. Añadir negro unitario para la forma `open()`.

> Nota de contexto: `test_auditoria_rutas_mutacion.py` documenta (§R1-04/G-S, líneas
> 3086-3092) que el modelo de amenaza del auditor es «bypass accidental, no código
> adversario» y que la detección general de `open(...,"w")` «excede el contrato». Esa
> eximente es legítima para G-S/R1-04, pero **no** para G-W12-3: el PLAN §W12 exige
> precisamente «ningún efecto fuera del coordinator» y el MAPA del implementer lista
> `open` como objetivo. La contradicción interna (MAPA sí lo pide, guard no lo hace)
> es el defecto.

### F-02 — MODERATE — STRUCTURAL GUARD GAP / NEW-ENTRYPOINT + ALIAS

- **ID**: F-02
- **Severidad**: **Moderate** (dispatch §46: «new entrypoint queda invisible cuando guard
  debe cubrir todo nucleo/»; §47: alias).
- **Cláusula**: NK4.8 («los módulos de `nucleo/` que construyen adaptadores deben cablear
  el conmutador»); NK11.8/I-W8 (writer único de `M`).
- **Guards afectados**:
  - **G-W12-1 / R9** (`tests/test_auditoria_rutas_mutacion.py`, `_ADAPTADORES_CON_CONMUTADOR`
    fijo, `_factories_con_conmutador` limitado a 7 módulos, `_violaciones_r9` por nombre).
  - **G-W12-5** (`tests/test_auditoria_guards_r1_05.py`, `_TURNO_DURABLE` sólo).
- **Path/línea**: `tests/test_auditoria_rutas_mutacion.py:936-960` (`_constructores_del_borde`,
  `_ADAPTADORES_CON_CONMUTADOR`), `:963-982` (`_violaciones_r9`); `test_auditoria_guards_r1_05.py:186-215`
  (`_coordinador_construido_fuera_de`, `_CONSTRUCTORES_DE_COORDINADOR`).
- **Reproducción**:
  1. Nuevo módulo `nucleo/_probe_new.py`:
     ```python
     from dm_agent.nucleo.mutaciones import MutadorNuevo
     def probe_new_adapter(gestor, eventos):
         return MutadorNuevo(gestor, eventos, transiciones=None)
     ```
     `test_r9_ningun_modulo_de_nucleo_construye_sin_conmutador` → **PASSED** (no detecta:
     `MutadorNuevo` no está en el frozenset fijo de adaptadores).
  2. Alias de factory en un módulo de `nucleo/`:
     ```python
     from dm_agent.herramientas.ficha import crear_tools_ficha as _ctf
     def probe_alias(g, e):
         return _ctf(g, e)          # sin transiciones=
     ```
     R9 → **PASSED** (no resuelve alias de import).
  3. `t = None; _crear_registro(..., transiciones=t)` → R9 **PASSED** (sólo detecta el
     literal `None`, no un `Name` que lo contiene).
  4. Segundo `CoordinadorUnidad` en `nucleo/bucle.py` (fuera de `turno_durable.py`) →
     **toda** la focal W12 (`test_auditoria_guards_r1_05.py`) → **13 passed** (G-W12-5
     sólo lee `turno_durable.py`).
- **Por qué el blanco/negro es insuficiente**: R9 enumera adaptadores por nombre fijo y
  descubre factories sólo dentro de 7 módulos hardcodeados de `herramientas/`; un
  adaptador/factory realmente nuevos y un alias quedan invisibles. G-W12-5 restringe el
  scan a `turno_durable.py`, de modo que un seam paralelo en otro módulo de `nucleo/`
  (p. ej. `bucle.py`/`arranque.py`) no se ve. Los negros unitarios sólo prueban el
  detector sobre fragmentos con los **nombres ya conocidos**, así que no cubren estas
  formas.
- **Consecuencia**: la propiedad que el PLAN asigna («que los **módulos** de `nucleo/`
  construyan con conmutador»; «un solo coordinador») no está protegida frente a
  entrypoints futuros, que es exactamente la clase que §46 ordena comprobar. El árbol
  actual es correcto; la garantía es incompleta.
- **Corrección mínima**: derivar adaptadores/clases por firma (`inspect` sobre
  `nucleo/mutaciones.py`) en lugar de listarlos; escanear `nucleo/**/*.py` en G-W12-5
  (no sólo `turno_durable.py`); añadir un test de exhaustividad con conjunto cerrado
  declarado; resolver alias de import o, como mínimo, negar la regla cuando la firma
  objetivo no aparezca (fail-closed) en lugar de saltarla en silencio. Añadir negros para
  módulo nuevo, alias y variable-`None`.

### Descartados tras verificación (no findings)

- **`despachador_interno=None` en `_coordinador`**: el blanco de G-W12-5 sólo comprueba que
  el kwarg exista, pero la degradación **sí** la caza el test funcional
  `tests/test_bucle_producto_e2e.py::test_e2e_commit_usa_seam_internal` (reproducido:
  1 failed). Propiedad cubierta ⇒ no es finding (defensa en profundidad suficiente).
- **`assert` eliminable con `-O`**: no hay entrypoint con `-O`; no es bypass productivo.
- **G-W12-4 por nombre**: probado que la capacidad manda (sonda §4). No depende del string.
- **Allowlists**: R9 deriva por firma; no se amplió `ALLOWLIST_PRIMITIVOS`,
  `ALLOWLIST_ESCRITORES`, `AUTORIZADOS_A_ESCRIBIR` ni `PERMITIDOS_GL`. Sin entradas
  fantasma ni wildcard. No hay negro de allowlist porque W12 no introduce ninguna.
- **Writer directo vivo**: `nucleo/` no contiene `open`/`write_text`/`os.replace`/etc. (sólo
  `json.dumps` de contenido de mensajes en `agente.py`/`bucle.py`/`turno_durable.py`). 0
  escapes vivos.

---

## 6. AUDITORÍA DIRECT-WRITER (dispatch §21/§22)

`grep` productivo sobre `src/dm_agent` (sin tests):

| clasificación | módulos | nota |
|---|---|---|
| owner legítimo | `estado/io.py`, `estado/gestor.py`, `estado/transicion.py`, `estado/eventos.py`, `estado/combate.py`, `estado/rol_apendice.py`, `memoria/entidades.py`, `memoria/narrativa.py`, `persistencia/sesion.py`, `config/validacion.py` | preexistentes R0/R1; no cambian en W12 |
| coordinador durable | `estado/coordinador.py` | dueño del camino durable (W4); W12 no lo toca |
| productivo `nucleo/` | **ninguno** | `nucleo/` sólo `json.dumps` |
| legacy permitido | `nucleo/agente.py`, ramas no-durables de `nucleo/bucle.py` | camino previo sin `M` v2, documentado W9/W11 |
| seam R1-06 | `persistencia/sesion.py` (`Sesion.ultima`), `campaña_activa` | PRESERVED BY DESIGN |

Ningún hit representa escape W12. La única laguna es que el **guard** no detectaría un
`open()` futuro (F-01), no que exista hoy.

Feature flags / env: `nucleo/bucle.py`, `nucleo/turno_durable.py` y los dos tests W12 no
contienen `getenv`/`environ`/`ALLOW_*`/`DISABLE_*`/`SKIP_*`/feature flags. El único
`os.environ` de `src/` es `llm/cliente.py` (`api_key_env`), preexistente y ajeno. Ningún
mecanismo desactiva durability/binding/capability/guards/recovery.

FASE 0 / planner: **OUT-OF-SCOPE de W12** (asignados a W8a/W8b/W9). W12 sólo reafirma el
bloque B de FASE 0 vía G-W12-4 (`_join_fase_0` debe referenciar `CAPACIDAD_INTERNAL`). No
se crea segunda FASE 0.

---

## 7. REGRESIÓN / FOCAL (counts reales reproducidos)

| grupo | comando | resultado |
|---|---|---|
| W12 focal | `pytest tests/test_auditoria_rutas_mutacion.py tests/test_auditoria_guards_r1_05.py -q` | **79 passed** ✔ (= esperado) |
| W11 focal | `pytest test_arranque_precedencia test_bootstrap test_bootstrap_abort test_arranque_producto_e2e test_arranque_crash -q` | **49 passed** ✔ |
| W10 focal | `pytest test_bitacora_proyeccion test_bitacora_crash -q` | **49 passed** ✔ |
| W8b / históricos | capacidad, binding, turno_confirmar, writers_directos, bucle_turno_confirmar, bucle_campana, legacy_campana, resolver, sesion_campana, stale_binding + auditorías | verde (el grupo nombrado por el implementer; mi superset dio 302 passed). No pude reconstruir exactamente la agrupación de 236, pero **no hay regresión**: 0 rojos |
| suite completa | `pytest -q` | **3176 passed** in 238.29s ✔ (baseline W11 3160; +16) |

Fronteras verificadas por `git diff --name-status` (sólo `bucle.py` +
`test_auditoria_rutas_mutacion.py`; nuevo `test_auditoria_guards_r1_05.py`):

- **W9** INTACTA (0 ficheros W9 modificados; `estado/planificacion.py`, planners,
  `turno_durable.py` sin cambios).
- **W10** INTACTA (`bitacora_proyeccion.py` 0 diff).
- **W11** INTACTA (`arranque.py`, bootstrap, precedencia 0 diff; focal 49/49).
- **R1-06** INTACTO (0 migración storage, 0 `M` v1, 0 backup, 0 retirada de fallbacks;
  `Sesion.ultima`/`campaña_activa` preservados).
- **W13** 0 (no hay matriz E2E acumulativa).
- **W14** 0 (no hay conformance global).

---

## 8. CALIDAD

```
ruff check src tests scripts           → All checks passed!
ruff format --check src tests scripts  → 295 files already formatted
mypy src/dm_agent                      → Success: no issues found in 90 source files
python scripts/check_linea_base.py     → ✓ contrato de regresión válido (0 rebaseline)
python scripts/check_perfil.py         → ✓ configuración válida
pytest -q                              → 3176 passed
```

No se debilitó baseline ni configuración para acomodar W12.

---

## 9. TABLA DE CIERRE

| elemento | resultado |
|---|---|
| W12 CONTRACT | **MATCH** (5/5 guards presentes; sin semántica nueva) |
| G-W12-1 | **FAIL** (load-bearing para S1/S2, pero gap F-02: entrypoints/alias invisibles) |
| G-W12-2 | **PASS** (runtime edge load-bearing; S6 reproducida; positivo verde) |
| G-W12-3 | **FAIL** (gap F-01: `open()`/helper no detectados) |
| G-W12-4 | **PASS** (capacidad ≠ nombre, verificado; única INTERNAL; no externa) |
| G-W12-5 | **FAIL** (gap F-02: coordinadores fuera de `turno_durable.py` invisibles) |
| ALL WHITES | **GREEN** (árbol real) |
| ALL NEGATIVES | **RED** (los inyectados por el implementer, S3/S6 reproducidos) |
| GUARDS LOAD-BEARING | **YES** para las mutaciones asignadas; **NO completos** frente a las clases §46/§47 (F-01/F-02) |
| RUNTIME EDGE GUARD | **PASS** (read-only, una vez, antes de trabajo durable; positivo verde) |
| NO DIRECT-WRITER BYPASS | **PASS** en el árbol vivo; **FAIL** a nivel de guard para `open()` (F-01) |
| CAPABILITY NOT NAME | **PASS** |
| COORDINATOR OWNERSHIP | **FAIL** (F-02, cobertura de módulos incompleta) |
| ALLOWLIST STRICTNESS | **PASS** (sin ampliaciones) |
| NEW ENTRYPOINT ATTACK | **FAIL** (F-02) |
| FEATURE-FLAG BYPASS | **ABSENT** |
| W9 | **INTACT** |
| W10 | **INTACT** |
| W11 | **INTACT** |
| R1-06 | **INTACT** |
| W13 | **0** |
| W14 | **0** |

---

## 10. DECLARACIÓN FINAL

**R1-05 W12 · CLOSURE REVIEW: NO APROBADO** (ROJO).

- **0 Critical**, **2 Moderate** (F-01 STRUCTURAL/TEST GAP; F-02 STRUCTURAL GAP).
- Contrato W12 nominalmente completo; guards load-bearing para las mutaciones que el
  implementer inyectó (S3/S6 reproducidas con el mensaje del guard correcto).
- El producto está limpio y W9/W10/W11/R1-06 están intactos; **no** hay escape vivo.
- Lo que falla es la **garantía estructural**: G-W12-3 no detecta un efecto durable fuera
  del coordinador vía `open()` (pese a que el MAPA del implementer lista `open`), y
  G-W12-1/R9 + G-W12-5 dejan invisibles entrypoints futuros y alias, contra §46/§47.
- No se corrige, no se commitea. W12 **no** cerrado a efectos de esta revisión.

Recomendación mínima para reintentar: cerrar F-01 (sumideros crudos + evaluación por
módulo) y F-02 (derivar adaptadores/clases por firma, escanear todo `nucleo/` en G-W12-5,
negar en vez de saltar ante nombres no reconocidos), con negros que ejerciten esas formas.

(NO commit. FIN.)
