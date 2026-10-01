# ADJUDICACIÓN — CORRECCIÓN POST-CLOSURE W12 · F-01 / F-02

> Ticket: R1-05 W12 (guards/escape-hatch closure). HEAD `13a82da`, 0 staged, sin commit.
> Review que abrió los findings: `.scratch/r1-05-impl/w12/VERIFICACION-SOL-W12-GUARDS-CLOSURE.md`
> (0 Critical, 2 Moderate). Autoridad: NK4.7-quater, NK4.8, NK11.1, NK11.8, N2, N3,
> I-W8, I-W13; PLAN §W12.
>
> Regla aplicada: corregir **sólo** F-01/F-02 y sus tests/evidence. No se toca la
> semántica de W9/W10/W11, ni G-W12-2/G-W12-4, ni los seams R1-06. `src/` no cambia
> más allá de los +35 ya W12 de `nucleo/bucle.py`.

---

## 0. Resumen

| finding | severidad | clasificación | estado |
|---|---|---|---|
| F-01 — G-W12-3 no detecta sumideros crudos ni writers movidos a helper | Moderate | STRUCTURAL GUARD GAP / TEST GAP | **CLOSED** |
| F-02 — R9/G-W12-5 dependen de nombres/rutas conocidas; alias y entrypoints futuros invisibles | Moderate | STRUCTURAL GUARD GAP / TEST GAP | **CLOSED** |

Cero cambios de producto. Nuevo helper de tests `tests/_auditoria_w12_ast.py`.
`nucleo/bucle.py` permanece en `+35` (`git diff --stat`).

---

## 1. F-01 — ROOT CAUSE

**Síntoma (review Sol).** Inyectar `open(..., "w")` en
`turno_durable.py::ejecutar_normal` dejaba **114 tests GREEN** (W12 focal + W9 writers
+ producto E2E). Un writer conocido movido a un helper también evadía.

**Causa raíz (dos defectos independientes).**

1. **Lista de sumideros incompleta.** `_WRITERS_DIRECTOS` enumeraba métodos de producto
   (`registrar_*`, `guardar_estado_partida`, `write_text`, …) pero **no** primitivas
   físicas crudas: `open`, `Path.open`, `os.open`, `os.replace`, `os.unlink`,
   `json.dump`. El MAPA del implementer (`MAPA-NORMATIVO-W12.md` §G-W12-3) ya listaba
   `open` como objetivo: la evidencia sobre-afirmaba la cobertura real.
2. **Autoridad mal definida.** El blanco exigía co-ocurrencia `producer`+`writer` **en
   la misma `FunctionDef`** (`_efectos_fuera_del_coordinador` intersección por
   función). Mover el writer a un helper —o a nivel de módulo— dejaba el módulo sin
   productor y sin writer en la misma función ⇒ GREEN. Un helper local no puede
   ocultar el writer.

**Corrección.** Se evalúa el **módulo/función** como unidad estructural:

- **Sumideros crudos** en TODO `nucleo/*.py`, con detección AST de modo/flags (no
  `grep` textual):
  - `open(file, mode)` y `Path(...).open(mode)`: sólo si el modo contiene
    `w`/`a`/`x`/`+` (default `"r"` = lectura).
  - `os.open(path, flags)`: sólo si los flags incluyen
    `O_WRONLY`/`O_RDWR`/`O_TRUNC`/`O_APPEND`/`O_CREAT`.
  - `os.replace`/`os.rename`/`os.unlink`/`os.remove`/`os.rmdir`, `json.dump`,
    `shutil.copy*`/`move`/`rmtree`, `Path.write_text`/`write_bytes`.
- **Writers productivos conocidos** en cualquier función de `nucleo/`, con exención
  **símbolo a símbolo** de los seams legacy pre-W12:
  - `("agente.py", "responder")`
  - `("bucle.py", "_cerrar_fallback")`
  - `("bucle.py", "_dispatch_y_formatear")`

  No se exime ningún módulo entero (§7 del dispatch). Cualquier writer nuevo fuera de
  esas funciones es RED (fail-closed).

**No-falsos-positivos.** `open("r")`, `Path.open("r")`, `json.dumps` y lecturas no
marcan. El blanco `test_w12_blanco_ningun_efecto_fuera_del_coordinador` recorre el
árbol real y pasa.

---

## 2. F-02 — ROOT CAUSE

**Síntomas (review Sol).** Cuatro bypass reproducidos, todos invisibles:

1. adaptador/factory **nuevo** en módulo nuevo de `nucleo/`;
2. `alias` de import de `crear_tools_*`;
3. `t = None` pasado como `transiciones=t`;
4. segundo `CoordinadorUnidad` **fuera de `turno_durable.py`**.

**Causa raíz.**

- R9 (`test_auditoria_rutas_mutacion.py`) definía el universo con
  `_ADAPTADORES_CON_CONMUTADOR` (frozenset manual) y `_factories_con_conmutador`
  limitado a 7 módulos hardcodeados; comparaba por **nombre textual** de llamada; no
  resolvía alias ni dataflow.
- G-W12-5 (`test_auditoria_guards_r1_05.py`) leía **sólo** `_TURNO_DURABLE` y buscaba
  el literal `CoordinadorUnidad`.

**Corrección — nuevo helper `tests/_auditoria_w12_ast.py`.**

### 2.1 Universo derivado por firma (no lista manual)

`universo_conmutador()` (cacheado) importa todos los módulos de `dm_agent.nucleo` y
`dm_agent.herramientas` y toma todo callable/clase con parámetro `transiciones`,
registrando `(módulo, nombre)`, índice posicional y si es keyword-only. Una
clase/factory nueva que acepte `transiciones` **entra sola**. No hay frozenset paralelo.

### 2.2 Fail-closed intra-unidad (§17)

`universo_local()` descubre constructores con `transiciones` **definidos en la propia
unidad de traducción** (funciones y `__init__`), y las clases que heredan de un
constructor del universo sin redefinir `__init__` heredan su espec. Un adaptador nuevo
sin clasificar, declarado en el módulo escaneado, entra solo.

### 2.3 Aliases de import (§18/§19)

`Aliases` resuelve: `from M import N [as K]` → `K`/`N` → `(M, N)`; `import M as x` /
`import a.b.c` → módulo punteado; llamadas `foo.f` y `a.b.f`. Un alias trivial de
import no puede hacer GREEN.

### 2.4 Dataflow mínimo `Name -> None` (§20)

`nombres_none(func)` recoge los nombres locales cuyo **único** valor asignado en el
cuerpo es `None` (excluyendo funciones anidadas). `valor_es_none` reconoce
`Constant(None)` y `Name` en ese conjunto. No es análisis de flujo completo; es el
mínimo para cerrar `t = None`.

### 2.5 Posicional y omisión (§21/§22)

`_motivo_conmutador` usa el índice posicional derivado por firma: detecta
`f(..., None)` en la posición de `transiciones`, la omisión (default `None`) y
`*args`/`**kwargs` no verificables (fail-closed). Para keyword-only exige
`transiciones=`.

### 2.6 G-W12-5 — todo `nucleo/` + alias (§23/§24)

`construcciones_coordinador()` escanea `nucleo/**/*.py` (funciones y nivel de módulo),
resuelve alias y compara contra la identidad canónica
`("dm_agent.estado.coordinador", "CoordinadorUnidad")`. Owners autorizados:
`(turno_durable.py, _coordinador | bootstrap_campaña | recuperar_bootstrap_campaña)`;
cada uno debe pasar `despachador_interno`. Cualquier otra construcción es RED.

> Nota: `despachador_interno=None` sigue cubierto por el test funcional
> `test_bucle_producto_e2e.py::test_e2e_commit_usa_seam_internal` (no se duplica).

---

## 3. LOS SEIS REPROS DE SOL, INVERTIDOS

Reproducidos sobre copia aislada (`/tmp/w12base` → `/tmp/w12case`), corriendo desde
dentro de la copia mutada. Todos **RED** con el guard correcto.

| # | repro original | antes | ahora | guard / mensaje |
|---|---|---|---|---|
| 1 | `open(...,"w")` en `turno_durable.py::ejecutar_normal` | GREEN | **RED** | G-W12-3 `turno_durable.py:293 sumidero físico open(write)` |
| 2 | writer conocido movido a helper | GREEN | **RED** | G-W12-3 `turno_durable.py:_probe_helper:814 writer directo guardar_estado_partida` |
| 3 | adaptador nuevo sin nombre conocido | GREEN | **RED** | R9 `_probe_new.py f: R9 linea 6: MutadorNuevo sin transiciones=` |
| 4 | alias `crear_tools_ficha as _ctf` sin conmutador | GREEN | **RED** | R9 `_probe_alias.py f: R9 linea 4: crear_tools_ficha sin transiciones=` |
| 5 | `t = None; _crear_registro(..., transiciones=t)` | GREEN | **RED** | R9 `_probe_var.py f: R9 linea 3: _crear_registro con transiciones=None` |
| 6 | segundo `CoordinadorUnidad` en `nucleo/bucle.py` | GREEN | **RED** | G-W12-5 `bucle.py:__init__:292 CoordinadorUnidad fuera de owner` |

Caso 6 con alias (`import CoordinadorUnidad as _CU`) también **RED** (S13): el
resolver identifica `_CU` como `CoordinadorUnidad`.

**No-falsos-positivos** verificados: `open("r")`, `Path.open("r")`, `json.dumps`
(GREEN); alias con conmutador real (GREEN); árbol real de `nucleo/` (GREEN);
coordinadores legítimos de turno durable/bootstrap/recovery (GREEN).

---

## 4. DIFF Y FRONTERAS

```
M  src/dm_agent/nucleo/bucle.py           +35   (sin cambios nuevos; W12 original)
M  tests/test_auditoria_rutas_mutacion.py +108  (R9 por firma + alias + dataflow)
?? tests/_auditoria_w12_ast.py            nuevo (helpers AST W12)
?? tests/test_auditoria_guards_r1_05.py   nuevo/ampliado (G-W12-3/5 + negros)
```

- W9/W10/W11: 0 ficheros productivos modificados; focal 49/49 (W11), 49/49 (W10).
- R1-06: 0 migración storage, 0 `M` v1, 0 backup, 0 retirada de fallbacks; seams
  `Sesion.ultima`/`campaña_activa` preservados.
- W13/W14: 0.
- G-W12-2/G-W12-4: intactos; sus blancos/negros siguen verdes.

## 5. RESULTADOS

```
W12 focal (rutas_mutacion + guards_r1_05)   → 87 passed   (baseline 79; +8)
W11 focal                                    → 49 passed
W10 focal                                    → 49 passed
guards históricos                            → 198 passed
pytest -q                                    → 3184 passed (baseline 3176; +8)
ruff check / format --check                  → green (296 files formatted)
mypy src/dm_agent                            → green (90 files)
check_linea_base / check_perfil              → green, sin rebaseline
```

HEAD `13a82da`, 0 staged, sin commit. Pendiente micro-closure de Sol.

## 6. HARD STOP — no disparado

Ninguna de las condiciones de parada se activó: no se cambió C2-LITE, estado durable,
runtime semantics, coordinador, W9 planning, W11 startup, capability model, ni se tocó
legacy R1-06; no se introdujo allowlist amplia ni framework estático desproporcionado.
La corrección es mínima y vive en tests/helpers.

## 7. Addendum — micro-closure Sol y corrección F-03

La micro-closure final de Sol
(`.scratch/r1-05-impl/w12/VERIFICACION-SOL-W12-F01-F02-MICRO-CLOSURE.md`) confirmó F-01
CLOSED y los seis repros originales RED, pero abrió **F-03 (Moderate)**: `Aliases.resolver`
no expandía un submódulo importado con `from pkg import sub` ni los relativos, y el
detector saltaba en silencio (fail-open). Corregido en
`ADJUDICACION-CORRECCION-W12-F03-IMPORT-RESOLUTION.md` (sólo tests/helpers).

Estado tras F-03: F-01/F-02/F-03 CLOSED, W12 focal **95 passed**, suite completa
**3192 passed**, HEAD `13a82da`, 0 staged, sin commit.
