# Nota de orquestador — wave 3, tras el fix round 1

Medido por el orquestador, no aceptado del reporte. Estado del árbol de trabajo (sin commitear):
`src/dm_agent/herramientas/aventura.py` (nuevo, 370 líneas) + docstring de `herramientas/__init__.py`.

```
$ python -m pytest tests/test_aventura_tools.py -q     ->  5 passed, 10 failed
$ python -m pytest -q                                  -> 11 failed, 1850 passed
$ git status --porcelain --untracked-files=no          ->  M src/dm_agent/herramientas/__init__.py
```

---

## A) Verificado: F-1 es real y está corregido

`aventura.py:174` llama `_requiere_campana()` **antes** de construir el modelo y antes de
delegar, espejo del orden de `_ToolFichaGuardar`. T-A-7 verde y con su evidencia archivada:

```
$ python -m pytest tests/test_aventura_tools.py::test_t_a_7_crear_con_campana_inexistente_no_crea_campana -q
1 passed
```

`listar` no escribe: reproducido aquí (bytes de `meta.json` idénticos, sin
`transicion_pendiente.json`, `eventos.jsonl` no gana líneas).

## B) Verificado: el rojo de auditoría NO era preexistente

El reporte lo llama `pre-existing`; **no lo es**. Antes de esta wave la suite era
`1846 passed` (`.scratch/r1-03/wave-2/fix3-suite-completa.txt`), y el rojo aparece al entrar
`herramientas/aventura.py` al árbol:

```
AssertionError: familias mutantes descubiertas {..., 'crear_tools_aventura', ...}
             != {'crear_tools_combate', 'crear_tools_ficha', 'crear_tools_hp_xp',
                 'crear_tools_inventario', 'crear_tools_condiciones', 'crear_tools_entidades'}
(tests/test_auditoria_rutas_mutacion.py:1068)
```

El test descubre por convención `crear_tools_*` y compara contra un inventario fijo
(`:263-270`). Su propio docstring dice qué hacer con una familia nueva: *añadir una familia y
no pasar el filtro tiene que ser un fallo, no un hueco*. Es una edición de **inventario**
autorizada por el propio test, no una relajación de la guarda.

Hecho material que la hace segura: `crear_tools_aventura` (`aventura.py:347-351`) **no** da
default a `registro_eventos`, así que la aserción de R8 ya pasa; solo falla el inventario.

## C) Verificado: T-A-17 no está solo — son seis montajes y tres defectos

La alegación del implementer («T-A-17 tiene el mismo defecto que T-A-5/6/12/16/19») es cierta
e incompleta. Reproducido en copia **fuera del repo** con el `src/` del árbol de trabajo:

| defecto | qué hace el montaje | casos |
|---|---|---|
| **M-1** | `assert res_crear.ok is True` llamando a `aventura.crear` con una campaña que `existe_campaña` declara inexistente. Los tres asertos son verdaderos a la vez **solo si la tool no hace** la comprobación de campaña que F-1 / SPEC §7.2 le acaba de imponer | T-A-5, 6, 12, 16, 17, 19 (**6**) |
| **M-2** | Llama a `aventura.seleccionar` para pasar `borrador → activa`, pero el ciclo de R1-02 es `borrador → generada → activa`: no hay arista directa | T-A-6, 12, 16, 19 (**4**) |
| **M-3** | Dos `GestorEstado`/`RegistroEventosEstado` distintos sobre el mismo `tmp_path` en un mismo test | T-A-5, 12, 17 (**3**) |

Los seis rojos actuales son por M-1. Reproducción mínima (copia en `/tmp`, mismo `src/`):

```
sonda: campana pre-creada en el montaje
  test_t_a_5_...  -> 1 passed
  test_t_a_17_... -> 1 passed
```

O sea: en esos seis casos el banco **no ataca ningún negro real**. El rojo que se archivó como
`defecto-banco-t-a-*.txt` es el rojo de un escenario mal montado, no de una implementación
ausente.

## D) Defecto propio del banco: `transiciones_de_bucle` dos veces por test

`test_aventura_tools.py:62` importa `transiciones_de_bucle` y `_montado` lo llama **dentro de
cada test**. Eso contradice el contrato escrito del propio helper, fijado por R1-02 en su
docstring (`nucleo/mutaciones.py:700-706`):

> «Llamado **una vez por sesión** (`nucleo/bucle.py`). Devuelve el **mismo** objeto que después
> resuelven los adaptadores de las tools: si se crearan dos, dos instancias compartirían ruta de
> pendiente pero no su estado interno, y el paso 0 no vería el pendiente que abrió la otra.»

No es teoría: mi primera sonda lo midió en T-A-15 (`:583`), que hace
`raiz_src = Path(__file__).resolve().parents[1] / "src"` y fuera del repo no existe
(`assert False where is_dir()` sobre `/tmp/sonda…/src/dm_agent/esquemas`); tuve que inyectar la
raíz por variable de entorno para poder ejecutar el banco. Ese es el mecanismo que R1-02
registró como N-8 (su §13.2) y que el PLAN de este ticket repite como regla 3 («**Ninguna sonda
dentro del repo**»). El banco lo reproduce por dentro.

Montaje correcto: la fixture de conmutador que R1-02 ya fija en
`tests/test_aventura_transicion.py:288-295` — `return GestorTransiciones(gestor,
registro_eventos)`, con su nota de por qué sin `combate_gestor`. `transiciones_de_bucle` queda
solo para el cableado real (`bucle.py:234`).

## E) Corrección de una creencia propia: no hay `transicion_pendiente.json` en juego

El nombre **no aparece** en `src/` ni en los tres bancos de aventura. La guarda real que hay
que preservar al tocar el montaje es **C-8** (`storage/` byte a byte). Quien escriba el lote C
no debe inventar una comprobación de pendiente.

## F) Línea base y C-8 con el trabajo de W3 en el árbol

```
$ python scripts/check_linea_base.py   -> rc=0
$ find storage -type f | wc -l         -> 49   (C-8 intacto)
```

No existe `linea-base.txt` en `.scratch/r1-03/wave-1/` ni `wave-2/` (listado real); la regla 2
del PLAN pide archivarlo por wave. Se archiva con este lote.

## G) Corrección de mi propio plan: el árbol actual SÍ es el HEAD verde del paso 4

Mi división en C-1 → C-2 estaba mal y hay que decir por qué, porque el error es exactamente el
que la SPEC de este ticket nombra (F-1′: «confundir el rojo del test con el rojo del commit»).

Medido: **sin** `aventura.py` en el árbol, el banco da `15 failed` y **todos** los rojos son
`ModuleNotFoundError: No module named 'dm_agent.herramientas.aventura'` (`red-banco-completo.txt`,
`.scratch/r1-03/wave-3/`). Un `import` que falla a nivel de módulo **mata la colección**, así que
los seis montajes mal escritos (M-1/M-2/M-3, sección C) estaban **ocultos** detrás de ese rojo y
no daban ninguna señal. Mi razonamiento «primero arreglar el banco para que los rojos refuten»
no puede ejecutarse en el orden que propuse: con la capa ausente, ningún rojo de montaje es
visible ni asignable.

Consecuencia: el árbol de trabajo **ya es** el HEAD verde del paso 4 salvo por el inventario de
auditoría (sección B). Los seis rojos de montaje no son un rojo de TDD sino el costo real de la
reparación, y su evidencia es un **delta exacto**, no una decisión de diseño:

```
antes de F-1/F-2 (sonda con el mismo src, sin la comprobacion de campana):
  T-A-7  pasa (ok=True y campana creada)   <- el defecto F-1
  T-A-17 pasa
despues de F-1/F-2:
  T-A-7  pasa (ok=False, cero escrituras)  <- verde legitimo
  T-A-17 FALLA                             <- defecto de montaje M-1
```

## H) Decisión de integración (reemplaza la sección G)

Un solo commit verde, precedente R1-02 (PLAN regla 1), con el trabajo ya hecho íntegro:

1. `herramientas/aventura.py` (F-1 y F-2) + docstring de `herramientas/__init__.py`.
2. `tests/test_auditoria_rutas_mutacion.py`: `crear_tools_aventura` a `FAMILIAS_MUTANTES` —
   edición de inventario que el propio test ordena, con nota del rojo observado y de por qué es
   segura (`crear_tools_aventura` no da default a `registro_eventos`, R8 ya pasa).
3. `tests/test_aventura_tools.py`: reparación de montaje **conservando los tres bloques de
   prueba exactos** de T-A-5/12/17 (los asertos que la SPEC fija como su blanco: lote exacto de
   un `aventura_creada`, unicidad de la activa derivada, arista del ciclo), más helpers de
   escenario espejo de `test_aventura_transicion.py:246-295` y la fixture de una sola instancia
   de conmutador (sección D). Prohibido: `parametrize`, `skip`, `xfail`, `importorskip`,
   `noqa`, `subprocess`, debilitar un aserto, o montar escenario llamando a la tool bajo prueba.
4. Evidencia archivada del ticket (rojos previos, verdes, suites, línea base, C-8).

El commit se cierra solo si `pytest -q` sale **1861 passed 0 failed** (o el número equivalente
tras la reparación, con el delta contado y explicado). Si algún rojo de montaje resiste, se
archiva su rojo con diagnóstico y **no** se cierra la wave.

