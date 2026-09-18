# W6 — run huérfano rechazado (8d0f5009): diagnóstico forense

## Qué pasó

- **Run id:** `8d0f5009` (implementer, dispatch de correcciones ronda 4 sobre W6).
- El run quedó **sin actividad observada > 600 s** y luego **desapareció** (el `status` posterior
  devolvió «Async run not found»). Se dio por wedged y se abandonó.
- Antes de morir, el run **sí** había aplicado ediciones al árbol (no eran vacías). Por eso se trató
  todo como **trabajo huérfano** hasta verificarlo.

## Paths que había tocado (los tres de W6, ninguno de W7/W8)

```
 M src/dm_agent/nucleo/bucle.py
 M src/dm_agent/persistencia/sesion.py
?? tests/test_sesion_campana.py
```
`git diff --stat`: bucle.py +46, sesion.py +270 inserts. HEAD seguía en `8b84a8a` (no commiteó).

## Diagnóstico del deadlock (stack real vía faulthandler sobre el proceso colgado)

El banco focal **colgaba** (`python -m pytest tests/test_sesion_campana.py -q` sin terminar a los
180 s). Stack autoritativo:

```
Thread (ganador):
  tests/test_sesion_campana.py:413 in _open_retenido  ->  liberar_ganador.wait()   # BLOQUEADO
  src/dm_agent/persistencia/sesion.py:256 in crear
  tests/test_sesion_campana.py:419 in _ganador
MainThread:
  tests/test_sesion_campana.py:437 in test_f1_el_perdedor_espera_la_cabecera_y_no_puede_apendar_antes
      ->  hilo_ganador.join()                                                       # BLOQUEADO
```

Causa raíz en `test_f1_el_perdedor_espera_la_cabecera_y_no_puede_apendar_antes`:

- El doble de `os.open` **retiene al ganador** en `liberar_ganador.wait()` **antes** de que `crear`
  escriba la cabecera (ventana crítica «fichero creado, cabecera aún no escrita»).
- El hilo perdedor llama `Sesion.crear(..., campaña_id=OTRA)`: el fichero ya existe (lo creó el
  ganador) ⇒ `_esperar_cabecera` agota su techo (1.0 s) sin ver cabecera ⇒ **lanza
  `ErrorSesionInvalida`**.
- El cuerpo de `_perdedor` **no tenía `try/finally`**: al lanzar la excepción, **nunca** se ejecutaba
  `liberar_ganador.set()` ⇒ el ganador quedaba bloqueado para siempre ⇒ `hilo_ganador.join()` colgaba
  ⇒ **pytest colgaba indefinidamente**.
- El hilo perdedor **capturaba/contenía una excepción esperada sin comunicarla de forma determinista**
  al hilo principal y sin liberar al ganador. Ese es el patrón prohibido por la lección de W6.

Confirmación de alcance: **deseleccionando solo ese test**, los otros 32 pasaban:
```
$ python -m pytest tests/test_sesion_campana.py -q --deselect "...::test_f1_el_perdedor_espera_la_cabecera_y_no_puede_apendar_antes"
32 passed, 1 deselected in 1.45s
```

## Segunda señal de corrección incompleta

El formateo también quedó a medias (el run murió a mitad del trabajo):
```
$ python -m ruff format --check src tests scripts
1 file would be reformatted  -->  tests/test_sesion_campana.py:454
```

## Otras observaciones (no bloqueantes, del diff huérfano)

- El producto (`bucle.py`, `sesion.py`) `parecía` coherente, pero no se conserva nada como base.
- `sesion.py` incluía un helper de escritura completa (bucle anti short-write) y tolerancia a
  `ErrorSesionInvalida`. Esa **cuestión es válida** (os.write puede escribir menos bytes), pero su
  implementación **no se copia**: la nueva W6 se deriva de SPEC/PLAN + tests.

## Conclusión

**Snapshot RECHAZADO y NO usado como base.** Corrección incompleta (test de concurrencia que
deadlockea + formateo pendiente) dejada por un run que quedó wedged. Se restauran los tres paths a
`8b84a8a` y se repite W6 desde cero.
