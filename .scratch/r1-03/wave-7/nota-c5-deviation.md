# Nota de orquestador — W7 Step 4/6: dos criterios de SPEC que el propio árbol contradice

Aplicada como deviation verificada. Todo lo afirmado aquí está medido con los comandos que la
propia SPEC nombra.

## D-1 · C-5 es insatisfacible tal como está escrita, y la SPEC se contradice a sí misma

C-5 (`doc/specs/…r1-03…:1476`) pide, como criterio ejecutable:

> «cero ediciones en `tests/test_auditoria_rutas_mutacion.py`», `git diff --name-only … -- tests/test_auditoria_rutas_mutacion.py` → **0 líneas**

Medido sobre el rango real del plan (`5b57df1..HEAD`, `5b57df1` = base de la línea base):

```
$ git diff --name-only 5b57df1..HEAD -- tests/test_auditoria_rutas_mutacion.py
tests/test_auditoria_rutas_mutacion.py
$ git diff --numstat  5b57df1..HEAD -- tests/test_auditoria_rutas_mutacion.py
7	0	tests/test_auditoria_rutas_mutacion.py
```

Las 7 líneas son **una sola cosa**: `"crear_tools_aventura",` añadido al set `FAMILIAS_MUTANTES`
(`:274-276`) más su comentario de 5 líneas. Es el commit `8114304`.

Las dos mitades de la SPEC no son simultáneamente ciertas:

| texto | qué pide |
|---|---|
| I-A-8 (`:525-529`) | «Cero entradas nuevas en `_ESCRITORES_SIN_EVENTO`, `ESCRITORES_ESTADO_DE_CAMPAÑA` **ni en ninguna de las tablas humanas**» |
| §9.2 (`:1057`) | «R8 (`:410-426`): `crear_tools_aventura(..., registro_eventos=<default>)` = marca → la factory **no** puede dar default al log» — es decir, **espera** que la familia nueva aparezca ante las guardas |
| `test_todas_las_factories_…` (`:1046-1070`) | descubre por convención `crear_tools_*` y **falla** contra un inventario fijo; su docstring: «añadir una familia y no pasar el filtro tiene que ser un fallo, no un hueco» |

`FAMILIAS_MUTANTES` es una **tabla humana** de ese fichero. Tres salidas posibles, y dos están
prohibidas: dejar el test rojo (viola §4 de AGENTS.md y la regla 1 del plan) o borrar la familia
del inventario (es exactamente el «hueco» que el test existe para impedir, y es falsificar el
criterio). Queda la edición hecha.

**Cómo hay que leer C-5, y es la lectura que registro:** su sujeto es *el árbol de escritura* — lo
que el propio I-A-8 dice: «no gana **escritor**», «R1-03 añade **consumidores**, no
**productores**». Las 7 líneas **no añaden ningún escritor ni ninguna entrada a
`_ESCRITORES_SIN_EVENTO` ni a `ESCRITORES_ESTADO_DE_CAMPAÑA`**. Verificado:

```
$ git diff 5b57df1..HEAD -- tests/test_auditoria_rutas_mutacion.py | grep -c "^+.*_ESCRITORES_SIN_EVENTO\|^+.*ESCRITORES_ESTADO_DE_CAMPAÑA"
0
```

Y la guarda que sí protege la propiedad material está verde y **refuta**: G-M
(`tests/test_auditoria_biblioteca_aventura.py`) con el negro sembrado en
`herramientas/_sonda_aventura.py` da 1 marca.

**Lo que hay que hacer con esto (documental, antes de conformance):** C-5 necesita una errata que
re-ubique su predicado. El predicado que **sí** puede cumplir R1-03 y que sigue teniendo violación
posible es:

> cero entradas nuevas en `_ESCRITORES_SIN_EVENTO` y en `ESCRITORES_ESTADO_DE_CAMPAÑA`
> (comprobable por diff de esas dos constantes, no del fichero), y cero ediciones en
> `tests/test_auditoria_supresion.py`.

La edición de `FAMILIAS_MUTANTES` **no** es una ampliación de tabla de escritores: es el
inventario de **factories** que la R8 ya pedía, y está justificada en el sitio. El paso de
conformance no debe registrar esto como «el implementer tocó una tabla prohibida»: el único
negro posible de esa regla (añadir una familia sin declararla) es precisamente el que se evitó.

## C-13 verificado, sin deviation

```
$ git diff --name-only 5b57df1..HEAD -- skills/ | wc -l
0
```

## D-2 · el rango de C-9/C-5 no estaba escrito en el plan

El Step 4 del plan dice `git diff <base>..HEAD` sin fijar `<base>`. Se fija en `5b57df1`, que es la
base con la que el propio plan declara la línea base medida (`Línea base medida: pytest -q sobre
5b57df1 → 1840 passed`). Usar otra base cambiaría los recuentos de C-9 sin que nada lo
corrigiera; se escribe aquí para que el criterio sea re-ejecutable.
