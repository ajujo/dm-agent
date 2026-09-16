# Nota de orquestador — tras W4: el PLAN contiene una instrucción imposible de ejecutar, y T-A-14 tiene una precondición que el PLAN no escribió

Aplicada como errata a `doc/plans/2026-09-15-r1-03-biblioteca-aventura-tools.md`. Toda afirmación
aquí está medida; se cita fichero y línea.

## 1. El cableado de W4 está hecho y es correcto

`src/dm_agent/nucleo/bucle.py`: import absoluto `:38`, bucle `:163-164` con
`transiciones=transiciones` **el mismo objeto**, docstring `:135` corregido de «siete» a «ocho»
familias. No se construye ningún conmutador dentro de `_crear_registro`:
`transiciones_de_bucle` aparece solo en `:60` (import) y `:237` (el de `AgenteDM`). Verificado por
el orquestador con `git diff`.

## 2. El rojo de T-A-14 **no cambia** con el cableado, y eso es un hallazgo, no un fallo del cableado

```
$ python -m pytest tests/test_aventura_tools.py::test_t_a_14_cableado_real_en_el_bucle -q   # antes
E   AttributeError: module 'dm_agent.nucleo.seleccion_tools' has no attribute 'TOOLS_AVENTURA'
$ python -m pytest tests/test_aventura_tools.py::test_t_a_14_cableado_real_en_el_bucle -q   # despues
E   AttributeError: module 'dm_agent.nucleo.seleccion_tools' has no attribute 'TOOLS_AVENTURA'
```

Rojo idéntico antes y después (`.scratch/r1-03/wave-4/{red,verde}-t-a-14.txt`; `sort -u` de las
dos líneas `E ` da **una** línea). El motivo es mecánico: T-A-14 abre con
`_capas_w4_w5_aun_ausentes()` (`tests/test_aventura_tools.py:157-175`), que evalúa en el mismo
`dict` los tres nombres — `bucle._crear_registro` (W4), `seleccion_tools.TOOLS_AVENTURA` (W5) y
`_PATRON_AVENTURA` (W5). El `AttributeError` salta al construir el diccionario, antes de que el
caso toque `_crear_registro`.

**Consecuencia de cierre:** T-A-14 no puede verdear dentro de W4 sin tocar un aserto (prohibido) o
adelantar W5. El **punto de vuelta al verde** de la rama es el de W5, y es una consecuencia del
banco único que fija SPEC §11.0, no una elección de esta wave. Registrada como errata en el PLAN.

## 3. El PLAN decía «Create: `tests/test_aventura_cableado.py`» y eso es imposible

`tests/test_aventura_tools.py` **ya** contiene `test_t_a_14_cableado_real_en_el_bucle`, escrito en
W3 con su rojo en `.scratch/r1-03/wave-3/pendiente-t-a-14.txt`. SPEC §11.0 fija el banco en la capa
que invoca, así que crear un segundo fichero duplicaría el caso. El Step 1 de W4 pasa a ser
*verificar y archivar el rojo actual*. Igual en W5: T-A-8/9/10 ya están escritos; el Step 1 deja de
decir «escribir».

## 4. El PLAN también decía «el conmutador del registro de cada una **es `T`** (`is`)» y nombraba mal el atributo

`herramientas/aventura.py` construye el adaptador **por dentro** de `_ToolAventuraBase` (Step 1 del
PLAN, `MutadorAventura(gestor, registro_eventos, transiciones=transiciones)`). Una tool cableada
expone `mutador`/`_mutar`, **nunca** `transiciones`. El aserto real del banco (`:645-644`) mira
`_mutar`/`mutador` y luego `.transiciones`. Errata aplicada: hay que leer «el conmutador del
adaptador de cada tool».

## 5. Precondición que el PLAN no escribió, y que **sí** hace rojo el aserto de producto

Medido con una sonda fuera del repo (`/tmp/sonda-w4-*`), sustituyendo el helper por `getattr(...)`
para poder llegar por fin al aserto de producto:

```
tests/test_aventura_tools.py:621: in test_t_a_14_cableado_real_en_el_bucle
    assert gestor.transiciones is T
E   assert None is <dm_agent.estado.transicion.GestorTransiciones object ...>
```

`gestor` viene de la fixture del banco (`:196-199`, `return GestorEstado(tmp_path)`), y
`GestorEstado.transiciones` vale `None` hasta que alguien llama a `cablear()`
(`estado/gestor.py:208-214`, y su docstring: «`nucleo/bucle.py` construye `GestorEstado` y luego
`GestorTransiciones` (…) y llama aquí para cerrar el ciclo»). **La fixture de T-A-14 no cablea.**

Ese `assert gestor.transiciones is T` es un aserto de **montaje** (regla 5 del PLAN: «cada negro
abre con aserto de montaje»). Como está escrito, es irrefutable: el `GestorEstado` del test nunca
pasa por `AgenteDM`, que es quien cablea en producción. Y no es un negro real del cableado: si se
cablea la fixture, la pregunta de producto («¿las cinco con el mismo objeto?») **sí** puede
fallar, y hoy pasaría.

No es invención de esta ronda: el banco está en el árbol **sin commitear** y su aserto de montaje
es así desde W3, cuando el banco se escribió sabiendo que su capa aún no existía.

**Lo que hay que hacer, y quién lo hace:** es un aserto, así que no lo toca el `implementer` de W4
(prohibición en vigor). Requiere una decisión explícita de edición de montaje — cablear la fixture
como hace `bucle.py:237` vía `gestor.cablear(T)` — tomada por el orquestador y **verificada por
AST contra el banco original** antes y después, igual que se hizo en el fix round 2 de W3
(`.scratch/r1-03/wave-3/fix2-verificacion-ast-asertos.txt`).

## 6. Cifras reales de la rama, medidas por el orquestador

```
$ python -m pytest -q                                        4 failed, 1857 passed
$ git diff --stat   (4 ficheros, +62/-5)
```

Gates scopeados: `ruff format --check` + `ruff check` limpios; `mypy src/dm_agent/nucleo` 0
issues; `check_linea_base.py` rc=0; `storage/` byte a byte contra la referencia real
(`wave-3/fix2-c8-storage.txt`). Nota: `.scratch/r1-03/wave-3/pre-w3-linea-base.txt` **no** es una
huella de `storage/` — es la salida de `check_linea_base.py` más `git status`. La referencia C-8 es
`fix2-c8-storage.txt`. Errata de nombres archivada.
