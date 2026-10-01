# SENSIBILIDAD W12 — R1-05 · GUARDS / ESCAPE HATCHES

> Cada guard load-bearing de W12 se probó con una **mutación aislada** aplicada sobre
> una **copia en `/tmp`** (`/tmp/w12sens/`), nunca sobre el repo. Para cada caso: se
> corrió el test objetivo, se exigió **RED** y se comprobó que el rojo es del guard
> correcto (el mensaje nombra el invariante y el path/símbolo), no un error de import o
> sintaxis. El repo queda **byte a byte** intacto (ver §5).
>
> Autoridad: kernel NK4.7-quater, NK4.8, NK11.1, NK11.8; N2, N3; PLAN §W12.
> Producido tras `MAPA-NORMATIVO-W12.md` y antes de la revisión de cierre.

## 1. Tabla de sensibilidad

| ID | guard | mutación inyectada (copia `/tmp`) | fichero mutado | sha256 mutado | test objetivo | resultado | mensaje del guard |
|---|---|---|---|---|---|---|---|
| **S1** | G-W12-1 / R9 | `_crear_registro(..., transiciones=None)` en el borde | `src/dm_agent/nucleo/bucle.py` | `75a8f1d1…6da3` | `test_r9_ningun_modulo_de_nucleo_construye_sin_conmutador` | **RED** | `nucleo/bucle.py R9 linea 272: _crear_registro con transiciones=None (NK4.8)` |
| **S2** | G-W12-1 / R9 | omitir `transiciones=` en `crear_tools_ficha(...)` | `src/dm_agent/nucleo/bucle.py` | `538ac246…fc3c` | `test_r9_ningun_modulo_de_nucleo_construye_sin_conmutador` | **RED** | `nucleo/bucle.py R9 linea 161: crear_tools_ficha sin transiciones= (NK4.8)` |
| **S3** | G-W12-3 | `self.gestor.guardar_estado_partida(...)` dentro de `ejecutar_normal` (que ya usa el coordinador) | `src/dm_agent/nucleo/turno_durable.py` | `95c4a2c6…f649` | `test_w12_blanco_ningun_efecto_fuera_del_coordinador` | **RED** | `NK4.7-quater/N3: efecto fuera del coordinador … turno_durable.py ejecutar_normal: usa [begin_unidad, …] y escribe directo ['guardar_estado_partida']` |
| **S4** | G-W12-5 | segundo `CoordinadorUnidad(...)` en `_extra_coordinador` | `src/dm_agent/nucleo/turno_durable.py` | `9eed229f…7a84` | `test_w12_blanco_un_solo_coordinador_y_seam_internal` | **RED** | `turno_durable.py construye un CoordinadorUnidad fuera de sus owners (I-W11)` → `_extra_coordinador:813` |
| **S5** | G-W12-4 | lista negra `_TOOLS_OCULTAS = {"turno_confirmar"}` en el registro | `src/dm_agent/herramientas/registro.py` | `022edea5…718b` | `test_w12_blanco_gate_por_capacidad_no_por_nombre` | **RED** | `registro.py hardcodea nombres de tools: el gate debe ser por capacidad (NK11.1)` → `['turno_confirmar']` |
| **S6** | G-W12-2 (runtime) | `transiciones=None` en el borde ⇒ registro sin `turno.confirmar` | `src/dm_agent/nucleo/bucle.py` | `75a8f1d1…6da3` | `tests/test_arranque_producto_e2e.py` (smoke productivo, **no** AST) | **RED** (11 failed) | `AssertionError: NK4.8/NK11.8: el registro productivo no tiene turno.confirmar; el conmutador no se repartió a las factories` (`bucle.py:426`) |

## 2. Negros unitarios (fragmentos, dentro de la suite)

Además de las mutaciones sobre copia, cada guard lleva su negro unitario en la propia
suite (fragmento aislado, sin tocar `src/`):

| guard | negro unitario | aserción |
|---|---|---|
| R9 | `test_r9_negro_construir_sin_conmutador_marca` | 4 formas: factory sin kwarg, factory `None`, `_crear_registro` `None`, `MutadorFicha` `None` |
| G-W12-3 | `test_w12_negro_un_writer_directo_junto_al_coordinador_marca` | productor + `registrar_usuario` |
| G-W12-3 (ctx) | `test_w12_negro_contexto_construido_a_mano_marca` | `ContextoUnidad(...)` a mano |
| G-W12-5 | `test_w12_negro_segundo_coordinador_marca` | segundo coordinador |
| G-W12-5 | `test_w12_negro_commit_sin_seam_internal_marca` | `_coordinador` sin `despachador_interno` |
| G-W12-4 | `test_w12_negro_lista_negra_de_nombres_marca` | `{'turno_confirmar'}` / `== 'turno.confirmar'` |
| G-W12-4 | `test_w12_negro_join_fase0_sin_gate_marca` | `_join_fase_0` sin `CAPACIDAD_INTERNAL` |
| G-W12-4 | `test_w12_negro_capacidad_public_expone_internal` | degradar `TurnoConfirmar.capacidad` a `PUBLIC` |

## 3. Cómo se aisló cada mutación

1. `tar` del árbol de trabajo (`src`, `tests`, `config`, `scripts`, `pyproject.toml`),
   **excluyendo** `__pycache__` y `*.pyc`, a `/tmp/w12sens/base` (fuera del repo, §13.2 de
   las specs).
2. Baseline de la copia: `PYTHONPATH=/tmp/w12sens/base/src pytest tests/test_auditoria_*`
   → **79 passed** (mismo que el repo).
3. Por caso: `cp -a base mutN`, se aplica **una** edición mínima con `pathlib` (sin
   reescribir imports/sintaxis), se corre el test objetivo y se exige `exit != 0`.
4. Se capturó el mensaje del guard para descartar rojos por import/sintaxis.

## 4. Cierre abierto→cerrado (dispatch §32)

| escape | ANTES (cómo se reintroduciría sin guard) | DESPUÉS (mutación) |
|---|---|---|
| Camino directo productivo | editar `bucle.py` y pasar `transiciones=None` (o omitirlo) a `_crear_registro`/factory | **S1/S2 → RED** (R9) + **S6 → RED** (aserción runtime) |
| Efecto fuera del coordinador | añadir un `gestor.guardar_*`/`sesion.registrar_*` en una función que ya usa el coordinador | **S3 → RED** |
| Segundo coordinador / segundo contexto | construir otro `CoordinadorUnidad`/`ContextoUnidad` en el turno | **S4 → RED** |
| `INTERNAL` por lista negra | esconder `turno.confirmar` por nombre en vez de por capacidad | **S5 → RED** |

## 5. Restauración byte a byte

Las mutaciones viven **sólo** en `/tmp/w12sens/*`; el repo nunca se modificó por este
harness. Hashes de los ficheros del repo tras el harness:

```
f096816aedf704ab287323f2200d962bfedabe420e5c84e1a5c3c47129f906c4  src/dm_agent/nucleo/bucle.py
7edefae474d8d8b0bc4b7c0ebc841a604f34af5a74f45b82cd9a4c020c751d68  src/dm_agent/nucleo/turno_durable.py
fb977815bcef3f1ef3026a73feceeb135164be4a04fd25e61230b1cbece86b14  src/dm_agent/herramientas/registro.py
a34561742740430b70fbfe4ac49f36a4908676efdb96656f73e2894546a76e6c  tests/test_auditoria_rutas_mutacion.py
5a8ed92b10d70eda44b54c052a465544f363f9e66e0dfd9b7a02a8e3e0142340  tests/test_auditoria_guards_r1_05.py
```

`git diff --name-only` en el repo lista sólo los ficheros W12 previstos
(`src/dm_agent/nucleo/bucle.py`, `tests/test_auditoria_rutas_mutacion.py`) más el
fichero nuevo (`tests/test_auditoria_guards_r1_05.py`, untracked). Ninguna mutación
sobrevivió al repo.

## 6. Mutaciones **no** incluidas (y por qué)

- **Cambiar commit/recovery/planner/proyección/startup**: fuera de W12 (HARD STOP); no se
  mutan.
- **Debilitar un guard histórico** (allowlist, GL, G-S): no forma parte de W12; no se toca.
- **Nuevo estado durable / feature flag**: prohibido por el dispatch §8/§21; no se muta.

---

## 7. Sensibilidad de la corrección post-closure (F-01/F-02)

> Mutaciones aplicadas sobre copia aislada (`/tmp/w12base` → `/tmp/w12case`), nunca
> sobre el repo. Cada caso se corre desde dentro de la copia mutada
> (`cd /tmp/w12case && PYTHONPATH=/tmp/w12case/src pytest ...`) para que el guard lea
> el árbol correcto. Baseline de la copia: W12 focal **86** (antes del blanco extra) /
> **87** en el repo tras la corrección.

| ID | guard | mutación inyectada | test objetivo | resultado | mensaje del guard |
|---|---|---|---|---|---|
| **S7** | G-W12-3 | `with open(str(self.raiz/'probe.txt'),'w') as _f: _f.write('x')` en `turno_durable.py::ejecutar_normal` | `test_w12_blanco_ningun_efecto_fuera_del_coordinador` | **RED** | `turno_durable.py:293 sumidero físico open(write) (NK4.7-quater)` |
| **S8** | G-W12-3 | writer conocido movido a helper: `_probe_helper(ctx)` en `ejecutar_normal` + `def _probe_helper(ctx): ctx.guardar_estado_partida(...)` | idem | **RED** | `turno_durable.py:_probe_helper:814 writer directo guardar_estado_partida (NK4.7-quater)` |
| **S9** | G-W12-1 / R9 | nuevo módulo `nucleo/_probe_new.py` con `class MutadorNuevo: __init__(..., transiciones=None)` y llamada sin conmutador | `test_r9_ningun_modulo_de_nucleo_construye_sin_conmutador` | **RED** | `nucleo/_probe_new.py f: R9 linea 6: MutadorNuevo sin transiciones= (NK4.8)` |
| **S10** | G-W12-1 / R9 | `from ...ficha import crear_tools_ficha as _ctf` + `_ctf(g, e)` en módulo de `nucleo/` | idem | **RED** | `nucleo/_probe_alias.py f: R9 linea 4: crear_tools_ficha sin transiciones= (NK4.8)` |
| **S11** | G-W12-1 / R9 | `t = None; _crear_registro(..., transiciones=t)` en módulo de `nucleo/` | idem | **RED** | `nucleo/_probe_var.py f: R9 linea 3: _crear_registro con transiciones=None (NK4.8)` |
| **S12** | G-W12-5 | segundo `CoordinadorUnidad` en `nucleo/bucle.py` | `test_w12_blanco_un_solo_coordinador_y_seam_internal` | **RED** | `bucle.py:__init__:292 CoordinadorUnidad fuera de owner (I-W11/NK11.8)` |
| **S13** | G-W12-5 | alias `from ...coordinador import CoordinadorUnidad as _CU` + `_CU(...)` en `nucleo/bucle.py` (misma S12, import aliasado) | idem | **RED** | resuelve `_CU` → `CoordinadorUnidad` y marca fuera de owner |

**Sensibilidad in-suite** (`test_auditoria_rutas_mutacion.py::test_r9_negro_construir_sin_conmutador_marca`,
`test_auditoria_guards_r1_05.py::test_w12_negro_*`): 10 formas R9 (omisión, `None`,
alias de símbolo, alias de módulo, `Name=None`, posición, adaptador heredado nuevo,
adaptador sin clasificar) + 6 formas G-W12-3 (`open`, `Path.open`, `os.open`/
`os.replace`/`os.unlink`, `json.dump`, helper, writer junto a productor) + 3 formas
G-W12-5 (segundo coordinador, alias, commit sin seam).

**No-falsos-positivos**: `test_w12_blanco_lecturas_y_json_dumps_no_son_sinks`
(`open("r")`, `Path.open("r")`, `json.dumps`) y
`test_r9_blanco_alias_y_none_no_marcan_si_el_conmutador_es_real` (alias + `Name` con
conmutador real) pasan. El árbol real entero pasa.

---

## 8. Sensibilidad de la corrección F-03 (package-import / relative / fail-closed)

> Mutaciones sobre copia aislada (`/tmp/w12base` → `/tmp/w12cases/<caso>`), nunca sobre el
> repo. Cada caso se corre desde dentro de la copia mutada con `PYTHONPATH` a su `src`.
> Baseline de la copia: W12 focal **95 passed**. Tests objetivo:
> `test_r9_ningun_modulo_de_nucleo_construye_sin_conmutador` y
> `test_w12_blanco_un_solo_coordinador_y_seam_internal`.

| ID | guard | mutación inyectada (módulo nuevo en `nucleo/`) | resultado | mensaje del guard |
|---|---|---|---|---|
| **S14** | G-W12-1 / R9 | `from dm_agent.nucleo import mutaciones` + `mutaciones.MutadorFicha(..., transiciones=None)` | **RED** | `nucleo/_probe_fp.py probe_fp: R9 linea 5: MutadorFicha con transiciones=None (NK4.8)` |
| **S15** | G-W12-5 | `from dm_agent.estado import coordinador` + `coordinador.CoordinadorUnidad(raiz, c)` | **RED** | `_probe_coord_fp.py:probe:5 CoordinadorUnidad fuera de owner (I-W11/NK11.8)` |
| **S16** | G-W12-1 / R9 | relativos: `from . import mutaciones` + `mutaciones.MutadorFicha(..., transiciones=None)`; `from .mutaciones import MutadorFicha`; `from .bucle import _crear_registro` + `transiciones=None` | **RED** | `nucleo/_probe_relmod.py probe_relmod: R9 linea 5: MutadorFicha con transiciones=None`; `_probe_rel.py …`; `_probe_relreg.py … _crear_registro con transiciones=None` |
| **S17** | G-W12-5 | relativos: `from ..estado import coordinador` + `coordinador.CoordinadorUnidad(...)`; `from ..estado.coordinador import CoordinadorUnidad` | **RED** | `_probe_coord_rel.py:probe:5 CoordinadorUnidad fuera de owner (I-W11/NK11.8)` |
| **S18** | R9 fail-closed | `misterio.MutadorFicha(..., transiciones=None)` (prefijo no resoluble) | **RED** | `nucleo/_probe_unres.py probe_unres: R9 linea 2: MutadorFicha no resoluble/clasificado (NK4.8 fail-closed)` |
| **S19** | G-W12-5 fail-closed | `misterio.CoordinadorUnidad(raiz, c)` (prefijo no resoluble) | **RED** | `_probe_coord_unres.py probe:2 CoordinadorUnidad no resoluble/clasificado (NK11.8 fail-closed)` |
| — | R9 no overreach | `misterio.helper_normal(1, 2)` (call desconocido irrelevante) | **GREEN** | — (no dispara fail-closed) |
| — | R9 / G-W12-5 positivos | package-import/relativo **con** conmutador real o owner + `despachador_interno` | **GREEN** | — (sin falsos positivos) |

**Sensibilidad in-suite** (`test_auditoria_rutas_mutacion.py::test_r9_negro_construir_sin_conmutador_marca`,
`test_auditoria_guards_r1_05.py::test_w12_negro_*`): +4 formas R9 (`from pkg import sub`,
`from . import sub`, `from .mod import X`, símbolo relevante no resoluble) + 4 formas G-W12-5
(package-import, relativo, no resoluble) + 5 blancos nuevos (package/relativo con
conmutador, call irrelevante, coordinador package-import con seam).

**No-falsos-positivos**: `test_r9_blanco_package_import_con_conmutador_no_marca`,
`test_r9_blanco_relative_import_con_conmutador_no_marca`,
`test_r9_blanco_call_irrelevante_desconocido_no_marca`,
`test_w12_blanco_coordinador_package_import_con_seam_no_marca`,
`test_w12_blanco_call_irrelevante_desconocido_no_marca` y el árbol real entero pasan.
