# SPEC FINAL — R0-04: Contrato de regresión del baseline

> Estado: **APROBADA PARA IMPLEMENTACIÓN** por el spec-reviewer (pasada 5).
> Trayectoria: planner (v1) → spec-reviewer **BLOCKED** (F1–F5) → v2 → **NEEDS_REWORK**
> (F1–F16) → v3 → **BLOCKED** (F1, F2) → v4 → **BLOCKED** (F3, `BLE001`) → v5 →
> **APPROVED FOR IMPLEMENTATION** (F-1…F-4 a reparar durante la implementación,
> incorporadas ya a esta versión).
> HEAD de especificación: `9de9f36` (main). Baseline: **1381 tests passed**.
> Cambios respecto a v4 marcados como `[v5:F-n]`.

---

## Errata R0-04-E1 — el cardinal de la línea base no es normativo

**Descubierta antes de Wave B, al implementar.** Esta SPEC fija en varios puntos
la cifra «1264 entradas» para `linea_base.jsonl` (§2, §5, §12 paso 5) y «1381
`tests passed`» en la cabecera. Ninguna de las dos es un invariante, y tratarlas
como tal **contradice el propio §6/§14**, que prohíben fijar un total de tests.

- **1264** es únicamente la observación histórica del número de `def test_*` en
  `tests/**` **en el momento de redactar la SPEC** (HEAD `9de9f36`).
- **1334** era ya solo una observación temporal tras materializar Wave A (que
  añade sus propios tests legítimos).
- **Ningún cardinal es invariante.** Ningún test debe asertar un número total de
  tests, ni el de la línea base ni el de la suite recolectada.

**Regla correctiva (normativa):** `linea_base.jsonl` se **materializa desde el
descubrimiento estructural real** (§3/§5) en el momento en que el conjunto de
tests propio de R0-04 queda estable —no se congela en 1334 si Wave B/C añaden
tests legítimos—. Sus consecuencias:

1. **crecer el árbol es libre**: una `def test_*` nueva sin entrada en la base es
   `nuevo` ⇒ verde, sin exigir igualdad de conteo (§6 I-6, dirección ya fijada).
2. **degradar un elemento protegido** por la base ⇒ rojo (§6 I-1/I-2/I-7).
3. **ninguna aserción de número total** de tests existe, ni como constante ni como
   mensaje de fallo (§14.1).

Los datos históricos **1264** y **1381** se **preservan** en §2 como descripción
fiel del árbol al redactar la SPEC, pero **no son un objetivo que la guarda
fuerce**. Esta errata no amplía el ticket: corrige una contradicción interna
detectada antes de construir sobre ella. La justificación y la evidencia van
también en ADR-0007.

### Extensión E1.b — el cardinal de `NOQA_ZONA_B` tampoco es normativo

§14.5 fija «el inventario es exactamente los 5 actuales» para `NOQA_ZONA_B`. Es
la misma clase de observación histórica que 1264/1381: el tamaño del inventario
Zona B depende de cuántos entrypoints con `sys.path.insert` añada el propio
R0-04 (los entrypoints `check_linea_base.py`/`actualizar_linea_base.py`/etc. son
Zona B legítima según §8/[v5:F-4]). El **invariante** no es el recuento 5, sino:
(i) **cero** directivas en Zona A (`tests/**`, `scripts/_regreso/**`) — ese sí es
invariante duro, §8; (ii) cada directiva de Zona B está en el inventario
congelado y justificada por re-diagnóstico de Ruff/AST (DEF-1); (iii) el
inventario se **congela por igualdad de multiconjuntos** (`==`, no `≥`), así que
anadir una directiva nueva sin registrarla es rojo. El número concreto de pares
es consecuencia de los entrypoints existentes, no un objetivo.

---

## 0. La lección que gobierna todo el diseño

R0-03 falló **tres veces con la suite en verde**, siempre por el mismo patrón, que su
propio apéndice del review R2 enuncia así:

> una lista de nombres en el sitio de la comprobación es el mismo error que una lista
> de nombres en el código.

1. La tabla `ESCRITORES_ESTADO` de la auditoría no conocía `escribir_ficha_por_texto`:
   un doble escritor pasó inadvertido y el "backup" contenía el estado post-mutación.
2. El test que exigía `registro_eventos` a las factories **enumeraba tres familias** y
   dejaba fuera `ficha`, `entidad` y `crear_tools_combate` (doce herramientas mutantes).
3. Las reglas R1–R7 miraban `ast.Call`: una **firma con default** era invisible y hubo
   que añadir R8.

Toda comprobación de R0-04 se somete por tanto a cuatro preguntas obligadas: ¿es
**derivada** o escrita a mano?, ¿cuál es su **fuente de verdad**?, ¿cómo se detecta
automáticamente un miembro **nuevo** que nadie registró?, ¿qué **test rojo** demuestra
que detecta una **omisión** y no solo una presencia?

Los cuatro bloqueantes que esta spec recibió en revisión **fueron una recaída de ese
mismo patrón**, y se cerraron derivando: el descubrimiento que solo veía funciones de
nivel-módulo (§3), el estado `huérfano` definido sobre una lista de prefijos de helper
que solo casaban con dos nombres reales (§5), la legalidad de `# noqa` "derivada del
`select`" cuando `BLE001` no pertenece a ninguna familia seleccionada (§8), y la regla
anti-decoratividad K3 comparando recuentos contra una constante escrita a mano (§9).

---

## 1. Alcance exacto

**Qué ES.** Hacer **mecánicamente refutable** la aceptación de `docs/BACKLOG.md:118`:
*"la suite existente permanece verde; eliminar/debilitar una prueba exige justificación
documental. No se congela el número de tests"*, y la de `docs/PLAN_FASES.md:138`
(*"Congelar la suite de regresión del baseline como contrato … no se congela un número
literal de tests"*). El §"Baseline implementado" del backlog añade *"y no reducirse sin
justificación explícita"*. Es una tarea de **guardas estáticas sobre el árbol de tests
más una línea base versionada**, no de funcionalidad de producto.

**Qué NO ES.** No es congelar `1381` (el backlog y el plan lo prohíben dos veces). No
es levantar CI ni pre-commit (no hay `.github/` y la restricción exige que el mecanismo
sirva **sin** CI). No es mejorar cobertura, ni escribir tests de producto, ni reabrir
R0-03 (R1–R8 quedan intactas), ni tocar R1/R2. No es un sistema de aprobación humana ni
un bot.

**[v4, mantenido] Tesis: "o no empeora, o el build se para".** R0-04 no ofrece ninguna
vía programática para autorizar un debilitamiento. La *"justificación documental"* del
backlog es la condición que un **humano** usa para rechazar un cambio, no un permiso que
la guarda valida. Es la lectura que hace la guarda refutable: cualquier otro diseño
necesita un verbo "autorizar" y, con él, un `--sobrescribir` que se acaba usando sin
pensar — la ruta exacta a la guarda decorativa. Por eso no existen
`refuerzo_justificado`, ni `degradaciones`, ni `MAX_DEGRADACIONES_ACUMULADAS`, ni
`--sobrescribir` en ningún script.

**Límite aceptado (a demostrar en el ADR):** un `git rm` de un test **junto con** su
línea base no es detectable. Ningún contrato ejecutado por `pytest` es infalsificable
sin CI. Sí lo son: borrar un test dejando la base intacta, y **borrar la base entera**
(el gate no-pytest del §8 la echa de menos).

---

## 2. Estado actual probado

Todo verificado por AST/`tokenize` sobre el árbol, dos agentes por separado, y por el
orquestador. Las cifras son hechos del árbol, no hipótesis.

| Hecho | Valor verificado |
|---|---|
| `def test_*` en `tests/**` | **1264** = 988 nivel-módulo + **276 métodos** en 37 defs de clase (36 qualnames distintos) |
| nodeids recolectados | **1381**, 133 parametrizados, **1264** nombres distintos sin corchetes |
| `async def test_*` | 0 (y ningún plugin async en `dev`) |
| `skip` / `xfail` / `markers` declarados / hooks `pytest_*` | 0 / 0 / 0 / 0 |
| `@pytest.fixture` | **58** (9 `autouse`, 2 en `conftest.py`, **0 con comprobación propia**) |
| `ast.Assert` en `tests/` / `pytest.raises` | 2881 / 111 |
| defs con 0 `assert` | 73 = 60 con `pytest.raises` + 12 delegando a helper + **1 con `raise` manual** |
| defs con métrica 0/0/0 (sin brazos de `raise`) | **exactamente 1**: `tests/test_orden_mensajes_llm.py:96::test_assert_dispara_si_se_intenta_meter_system_tras_historial` |
| defs con `n_comprobaciones == 0` (incluido `raise`) | **0** ⇒ el suelo universal del §6 aguanta hoy |
| helpers por clausura transitiva | **6** (§5) |
| claves `[tool.pytest.ini_options]` | `addopts`, `filterwarnings`, `testpaths` |
| `addopts` / `filterwarnings` | `"-ra --strict-markers"` / `["error"]` |
| configs rivales | `pytest.ini`, `tox.ini`, `setup.cfg`, `pytest.toml`, `setup.py`, `tests/__init__.py`: **ninguno** |
| `subprocess` en `tests/` | **0** |
| directivas `# noqa` | **5** (2 BLE001, 2 E402, 1 F401); **0** en `tests/**` |
| `select` de ruff | `["E","F","W","I","UP","B","C4","SIM"]`; `ignore = ["E501"]` |
| `Makefile:22` | `check: lint test check-config` (**no** corre `ruff format --check .` ni `mypy`) |
| gate no-pytest preexistente | `scripts/check_perfil.py` con `validar_directorio_config(...) -> list[str]`, probado **in-process** por `tests/test_check_perfil.py` (0 `subprocess` en `tests/`) |
| CI / pre-commit | **no existe** |

Tres de estas filas son las que dan forma al diseño y no se ven desde la prosa del
backlog:

- **el 22 % de la suite son métodos de clase** — una regla de descubrimiento que solo
  mira nivel-módulo registraría 988 de 1264 y dejaría 276 tests fuera del contrato;
- **el 5,8 % de los tests no tiene un solo `assert` propio** — su comprobación es
  `pytest.raises`, un helper o un `raise` manual; una métrica de "número de aserciones"
  es ciega a los 73;
- **`# noqa` aparece en prosa** dentro de docstrings y comentarios de
  `tests/test_auditoria_rutas_mutacion.py:34/590/636/681` — un extractor por subcadena
  de línea declararía la zona de cero-tolerancia no vacía y pondría el build rojo el
  día 1.

---

## 3. Identidad, descubrimiento y candado de paridad

`scripts/_regreso/descubrimiento.py` descubre **toda** `ast.FunctionDef` o
`ast.AsyncFunctionDef` cuyo nombre empiece por `test_`, **a cualquier profundidad**:
nivel-módulo, método de clase, o anidada. La versión v1 de esta spec decía
"funciones de nivel-módulo" y se habría saltado 276 tests; el error solo se descubrió
en revisión, con la suite en verde y la cifra de "1264 entradas" imposible de producir.

**Identidad:** `<ruta relativa a tests/>::<qualname relativo al módulo>`. Se incluye el
módulo porque `TestPromptTransicion` existe en dos ficheros distintos; sin el módulo,
renombrar o mover un test sería invisible. Se usa el **qualname** y no el nodeid
parametrizado porque la parametrización es una **métrica** del test, no su identidad
(§6). Por la misma razón no hay hash: el identificador canónico ya es único y legible
en el `.jsonl`, y un `sha256(...)[:16]` solo añadiría una discusión de colisiones y un
diff ilegible.

**Parámetro `excluir: frozenset[str] = frozenset()`** — vacío, y vacío por diseño: hace
falta que esté vacío, porque ningún módulo de la guarda vive bajo `tests/` (§8). La v1
ponía el auditor en `tests/_contrato/`, y eso hacía que el auditor se auditara a sí
mismo: el AST vería sus funciones y `--collect-only` no, porque el fichero no casa
`test_*.py`. Auto-referencia sin declararse.

**Candado de paridad (comprobación externa, nunca fuente).** `scripts/_regreso/paridad.py`
ejecuta

```
[sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"]
```

con `cwd` fijo a la raíz del repo y entorno saneado, y **aborta** si `rc != 0`, si la
última línea no casa `^(\d+) tests? collected`, o si el recuento del summary no coincide
con el número de nodeids parseados. Compara `len(defs AST)` con
`len({nodeid sin corchetes})` y cualquier diferencia es un aborto con mensaje, nunca un
aprobado. Tres detalles sin los cuales el candado metería un falso rojo y no un falso
verde: `cwd` fijo, `-p no:cacheprovider` (no pisar la caché de la pasada madre) y abortar
ante salida vacía (un parser que devuelve `[]` sobre una salida corrupta es un contrato
que aprueba por no leer nada).

El candado **no es la fuente del universo**: el universo sale del AST. El candado existe
para demostrar que el AST no es ciego a una categoría, que es exactamente el bug de v1.

---

## 4. Línea base y registro

**Formato.** `tests/_regreso/linea_base.jsonl`, una entrada por test con su identidad
del §3 y sus métricas del §6. **`tests/_regreso/` y no `tests/_contrato/`** para que el
glob de recolección (`test_*.py`) no recolecte nada de ahí. Las rutas de datos quedan
bajo `tests/`; la lógica, bajo `scripts/` (§8).

**Carga estricta — y por qué es lo contrario que en el log de campaña.**
`tests/_regreso/registro.py` hace `json.loads` por línea; cualquier error, cualquier
`id` duplicado o cualquier esquema inválido aborta con `LineaBaseIleal`; se verifica
`n(líneas no vacías) == n(entradas parseadas)`.

No se reutiliza `RegistroEventosEstado`, y conviene decir por qué en el docstring para
no volver a afirmar que se "reutiliza" algo que no se reutiliza: su `registrar()` dice
literalmente *"No deduplica"* (la dedupe la aplica `GestorTransiciones` con
`contiene_id`), su ruta está fijada a `campañas/<campaña_id>/eventos.jsonl`, y su
`_lineas_crudas()` **omite en silencio las líneas ilegibles**. Esa tolerancia es una
virtud en un log de campaña —una escritura a medias no debe cegar la reparación— y es
exactamente el agujero en un contrato: una línea truncada borra un test del pasado y su
borrado queda verde. Lo único que se reutiliza es el **patrón** (append-only, `O_EXCL`,
`fsync`, dedupe por `id`), y ~30 líneas en el lado de tests lo implementan sin arrastrar
el dominio de campaña. `Evento` tampoco se reutiliza: no tiene `campaña_id` una línea
base, no vive en `storage/` y no la repara `GestorTransiciones`.

**Scripts, y lo que deliberadamente no hacen.**

- `scripts/actualizar_linea_base.py` — **solo añade**. Aborta si una entrada histórica
  ha perdido su def. No tiene `--sobrescribir` ni ninguna forma de retirar. Por tanto
  **no es el validador del borrado**: el que borra un test no puede usar este script para
  borrar su entrada, y el diff del manifiesto nunca es unidireccional, de modo que una
  eliminación es una bandera visible en la revisión.
- `scripts/retirar_prueba.py` — la única vía de retirada: `--id` obligatorio, `--ref`
  obligatorio y no vacío; apenda a `tests/_regreso/retiradas.jsonl`; nunca toca
  `linea_base.jsonl`. Ámbito: tests y helpers (§5). Con `nuevo` definido como "id jamás
  retirado", el estado `retirada_reintroducida` ("presente, sin entrada viva, id ya
  retirado") es rojo y tiene negro y blanco: retirar y reintroducir sin decisión.

**Estados del diferencial.** `nuevo` (verde; el contrato prohíbe congelar), `sin_cambio`,
`cambiado_no_debil` (verde: cualquier refactor que no empeore métrica), `debilitado`
(**rojo**), `ausente` (**rojo**: registrado cuya def ya no existe),
`retirada_reintroducida` (**rojo**), `linea_base_ausente` (**rojo**). Cada estado es
alcanzable y tiene su refutación; ninguno es decorativo. El `huérfano` de v2 fue
eliminado por el reviewer: su predicado era idéntico al de `nuevo` y su discriminador
("ver límite") no existía en el documento. Un estado sin negro es una regla sin negro.

---

## 5. Universos derivados

Ninguno lleva nombres humanos en el sitio de la comprobación. Ningún tamaño de universo
aparece en un assert de contrato: **crecer es libre; encoger sin retirada es rojo.**

| Universo | Derivación | Hoy |
|---|---|---|
| **tests** | toda def `test_*` en `tests/**`, a cualquier profundidad | 1264 |
| **helpers** | toda def (módulo o método) con ≥1 `ast.Assert` o llamada a `pytest.raises`/`fail`, **transitivamente alcanzable** desde un `def test_*` por cadenas de llamada dentro de `tests/**` (punto fijo) | **6** |
| **fixtures** | toda def decorada con `@pytest.fixture` | 58 (0 con comprobación) |
| **hooks** | toda def `pytest_*` en cualquier `conftest.py` | 0 |
| **marcadores** | todo `@pytest.mark.X` en `tests/**`, frente a declarados + builtin | — |
| **`# noqa`** | token `COMMENT` con la gramática anclada del §8 | 5 |

**Por qué clausura transitiva y no invocación directa.** Con invocación directa, mover
`_verificar_sin_dano` para que solo lo llame otro helper lo saca del universo y permite
vaciarlo en verde: el helper se sale del contrato por el lado de la llamada. El punto
fijo lo cierra, y es el mismo defecto que R0-03 cerró al descubrir familias por
convención en vez de enumerarlas. Crecer es verde, así que no hay falso rojo por
crecimiento; los ciclos terminan (el recorrido es sobre un conjunto, y A↔B se añade
una vez).

Inventario verificado de los 6: `_auditar_fragmento` (`test_auditoria_rutas_mutacion.py:657`),
`TestPlantillasSinDano._verificar_sin_dano` (`test_exploracion_tirada_f592b.py:106`),
`_assert_orden_valido` (`test_orden_mensajes_llm.py:20`), `_crear_ficha`
(`test_tools_hp_xp.py:78`), `_crear_ficha_con_campos` (`test_tools_hp_xp.py:460`),
`_pendiente_huerfano` (`test_transicion_tools.py:596`).

Las **fixtures entran por decorador**, no por nombre. La v2 las descubría por una
convención `_verificar|_aserta|_assert|_espera|_comprueba`, que es una lista de los dos
nombres que hizo falta y nada más: `_aserta`, `_espera` y `_comprueba` no casaban con
**nada** del árbol, y cuatro helpers con aserciones contractuales (`_auditar_fragmento`,
`_crear_ficha`, `_crear_ficha_con_campos`, `_pendiente_huerfano`) se quedaban fuera.
Eso es la lección de R0-03 en su forma más pura: una convención diseñada a partir de los
dos casos que el autor tenía delante.

**Las fixtures no necesitan tombstone propio.** Una fixture solo es alcanzable desde un
test que la consume: borrarla con su test queda registrado como retirada del test, y el
delta de la fixture es visible en el diff del manifiesto; una fixture que desaparece
**dejando** los tests que la usaban es roja por I-7a, que es justo el caso que se quiere
rojo.

---

## 6. Invariantes

Cada uno con enunciado, comprobación mecánica y refutación. Ninguno se comprueba contra
una lista humana del universo que protege: los universos salen del AST, de claves de
`pyproject.toml`, de campos de un `dataclass`, de comentarios del árbol y de la propia
línea base.

**I-1 — Toda def de test registrada sigue existiendo con el mismo nombre canónico, o
hay una retirada referenciada.** · diff de identidades · *refutación:* borrar un
**método** de `class Test*` (el caso que v1 no veía).

**I-2 — Ninguna def registrada puede bajar ninguna de sus métricas ni ganar una aserción
trivial, y toda def —registrada o nueva— cumple el suelo.** Métricas por def:

```
n_comprobaciones = #ast.Assert + #pytest.raises/fail + #llamadas a helper + #ast.Raise
n_aserciones · n_raises · n_llamadas_helper · n_parametros
```

El suelo `n_comprobaciones ≥ 1` es **universal**, no una regla sobre estrenos: la v3 lo
limitaba a entradas `nuevo` y dejaba fuera el único test que hoy se sostiene solo por un
`raise` manual. La comprobación no-degradación mira cada métrica **por separado**, no
una escala compuesta.
*Refutaciones (cuatro):* `assert True`; quitar un `with pytest.raises(...)`; quitar una
llamada a `_verificar_sin_dano`; poner `pass` en
`test_orden_mensajes_llm.py:96::test_assert_dispara_...`, que hoy vale 1 solo por el
brazo `raise`.

Se retiró deliberadamente la escalera de "formas de aserción" (`assert_true <
assert_none < assert_in < assert_compare < assert_eq < assert_expr`). Razón: contra las
**9** formas que hay en el árbol (eq 1088, in 568, is-none 300, expr 260, call-only 192,
not-none 177, compare 149, boolop 67, not 72) estaba mal ordenada —declaraba una
igualdad más débil que una expresión arbitraria—, no clasificaba `BoolOp` ni `Call`, y
`max_forma_rank` saturaba en el cubo más alto para una fracción grande de la suite. Una
métrica sin poder de discriminación es numerología con falsos positivos. Su coste,
declarado en H.4: `assert a == b` → `assert a is not None` con recuento constante no se
detecta.

**I-3 — Ninguna construcción de supresión en `tests/**.** Cuatro familias, con negro
propio cada una: marcadores de supresión (`skip`, `skipif`, `xfail`) y marcadores
no declarados; llamadas de supresión (`pytest.skip`, `importorskip`, `exit`, `fail`);
API de warnings desde el código (`warnings.simplefilter`/`filterwarnings`/
`resetwarnings`, `warnings.catch_warnings`, `@pytest.mark.filterwarnings`) —
`filterwarnings = ["error"]` no vale de nada si un test llama a `simplefilter`; y
**ejecución de subprocesos** (`subprocess.run/Popen/check_output/call`, `os.system`,
`os.popen`, `os.spawn*`, `os.exec*`, `pty.spawn`, `asyncio.create_subprocess*`).
*Refutación:* una por variante.

La cuarta familia es la que cierra el único camino a falso verde que **no toca ningún
archivo**: `PYTEST_ADDOPTS="-m not x"` o `--deselect` debilitan la pasada sin tocar una
línea, y ninguna guarda de configuración lo ve. Hoy hay **0** ocurrencias de subprocess
en `tests/`, así que el coste de prohibirlo es cero y el motivo es legítimo (los tests
deben ser deterministas e in-process, como fija el patrón de `tests/test_check_perfil.py`,
que prueba `validar_directorio_config` **in-process** y no por subprocess).

**I-4 — La configuración que hace que `pytest` signifique algo no puede reducirse.**
Todo **endurecimiento es legal**; solo la **reducción** es roja. Cuatro superficies: el
conjunto de claves de `[tool.pytest.ini_options]`; los tokens de `addopts`, con
whitelist **por token** (`-v` legal; `--deselect`, `-m`, `-k`, `--ignore`,
`--ignore-glob`, `-c`, `-o`, `-p`, `--override-ini`, `--disable-warnings`,
`--continue-on-collection-errors` prohibidos); la ausencia de ficheros de config rival
(`pytest.ini`, `tox.ini`, `setup.cfg`, `pytest.toml`); el inventario de hooks
(una tabla autoritativa hoy **vacía**, así que cualquier hook nuevo es rojo); y los
ignorados de ruff que alcancen a `tests/**` (`per-file-ignores`,
`extend-per-file-ignores`, `extend-exclude`).

La v1 especificaba esto como *lista negra de flags* y estaba mal en los dos sentidos:
incluía `-D` y `-P`, que **no existen** en pytest 9.1, y dejaba fuera `-m`,
`--ignore-glob`, `-c`, `-o`, `-p` y `--disable-warnings` — que sí permiten omitir tests o
neutralizar `filterwarnings = ["error"]` sin tocar la clave. Una lista negra de flags es
una lista de olvidos: el flag que nadie recordó pasa. La whitelist por token invierte la
carga.
*Refutación:* por clave, por flag, por hook, por ignorado.

**I-5 — El verificador de línea base está cableado en `check:` del `Makefile`.** · se
**lee** el `Makefile` como texto y se exige el token del target en la lista de
dependencias de `check` — sin ejecutar `make`, que es lo que lo hace verificable desde
`pytest` · *negro:* quitar el token de la dependencia. *blanco:* añadirlo.

Se retiró la regla v2 "ninguna de las cuatro órdenes canónicas puede aparecer acotada a
un subconjunto": no la pide el ticket, exigía reescribir el `Makefile`, y su inventario
de cuatro órdenes no era derivable de nada. El endurecimiento de `check:` con
`ruff format --check .` y `mypy src/dm_agent` es deuda del gate común
(`docs/PLAN_FASES.md:23-26` los exige; `Makefile:22` solo da dos) achacable a **R0-02**:
queda como nota del ADR para un `chore:` y **fuera** de R0-04.

**I-6 — La línea base existe, parsea estrictamente, no tiene `id` duplicado, y su
dirección es correcta.** Dirección: *toda entrada viva corresponde a una def existente*
y *toda def del árbol está viva o retirada*. · `validar_linea_base` + carga estricta ·
*negro:* truncar una línea; borrar la base entera; borrar una def sin retirar.

La desigualdad va en la dirección que la v1 no fijó. Su I-6 decía
`n(entradas) == n(defs)`, lo que contradice frontalmente "`nuevo` no bloquea" y hacía
falsa su propia aceptación "añadir un test nuevo es verde": con igualdad, cada test que
R1 escriba pone el build rojo hasta que alguien regenere.

**I-7a — Ningún miembro de los universos derivados (tests, helpers, fixtures, hooks)
desaparece sin retirada referenciada.** · diff de universos · *negro:* borrar
`_verificar_sin_dano`; borrar una fixture de `conftest.py`.

**I-7b — Ningún miembro con comprobaciones puede debilitarse, y el inventario de
miembros con `n_comprobaciones > 0` no puede perder miembros.** · métricas por miembro +
inventario derivado · *negro:* vaciar `_verificar_sin_dano` (9 aserciones dentro).
*blanco declarado y obligatorio:* **hoy 0 fixtures tienen comprobaciones**, y un test
fija ese 0. Está prohibido publicar una refutación sin ejemplar: el plan de la v3
mandaba escribir "vaciar la fixture con aserción ⇒ rojo" y ese test era
inconstruible, porque ninguna de las 58 fixtures tiene un `assert`, un `raise` o una
llamada a helper.

**I-8 — Ninguna regla del regresor puede ser decorativa.** Las reglas son `dataclass`
**estructurales**:

```python
@dataclass(frozen=True)
class Regla:
    nombre: str
    descripcion: str
    negro: str   # código que DEBE violar la regla
    blanco: str  # código que NO debe violarla

class ReglasR004:            # los campos SON el inventario
    ...
```

`dataclasses.fields()` deriva el conjunto: una regla sin `negro` o sin `blanco` es un
`TypeError` **en import**, no un test rojo que nadie mira. El test exige **igualdad** de
conjuntos (no `≥`) y **ejecuta** cada negro (debe disparar) y cada blanco (no debe).

Esto es la corrección del F3 de la primera pasada, que era una recaída literal: K3
comparaba `n(NEGRO_* en globals()) ≥ len(REGLAS_R004)` siendo `REGLAS_R004` una
constante escrita a mano por el mismo autor que añade la regla, con `≥`. Añadir una
regla sin negro no cambiaba ninguno de los dos recuentos. El precedente estaba a la
vista: `tests/test_auditoria_rutas_mutacion.py` tiene `_CODIGO_NEGRO` (:596) y
`_CODIGO_NEGRO_DE_LA_SPEC` (:751) y **ningún** test iguala el conjunto de reglas del
auditor al conjunto cubierto por negros. R0-04 no puede copiar ese hueco y llamar a eso
"introspección".

**I-9 — Las guardas no pueden silenciarse.** Ver §8, que es donde este invariante
resultó ser falso tal como estaba escrito.

---

## 7. Caminos a falso verde: cubiertos y declaradamente no cubiertos

| Camino | Guarda |
|---|---|
| borrar fichero, borrar def (a cualquier profundidad), renombrar o mover para que deje de colectar | entrada viva sin def ⇒ rojo (la identidad incluye el módulo) |
| **borrar la línea base** | `validar_linea_base`, condición 1 |
| corromper, truncar o duplicar la base | carga estricta + `n(líneas) == n(parseadas)` + `id` duplicado ⇒ aborta |
| vaciar cuerpo, quitar aserciones, quitar un `raises`, quitar una llamada a helper, reducir un `parametrize` | no-degradación de cada métrica por separado |
| aserción trivial (`assert True`, `1 == 1`) | regla por def |
| **test con 0 comprobaciones**, incluido el preexistente 0/0/0 | suelo `n_comprobaciones ≥ 1` **universal** |
| vaciar un helper o una fixture con comprobaciones | el helper/fixture es nodo del contrato (I-7b) |
| desaparecer un helper, una fixture o un hook | I-7a |
| test nuevo decorativo | el mismo suelo universal |
| `skip`/`xfail`/`skipif`/`importorskip`/`exit` | auditoría de supresión, negro por variante |
| marcador no declarado | universo de marcadores derivados |
| suprimir warnings desde el código | auditoría de supresión con negro |
| debilitar la pasada invocando pytest desde un test | prohibición de subprocess (I-3) |
| hook de `conftest.py` que descarte `items` | inventario de hooks (hoy vacío) |
| clave nueva o eliminada en `[tool.pytest.ini_options]` | tabla autoritativa de claves |
| `addopts` con flag de omisión | whitelist por token (`-v` es legal) |
| fichero de config rival | aserción de ausencia |
| `per-file-ignores`/`extend-exclude` de ruff sobre `tests/**` | inventario de ignorados |
| `# noqa` que silencie una guarda | zona de cero-tolerancia del §8 |
| `tests/dm_agent.py` que tape el paquete | ningún `.py` de `tests/**` con nombre de módulo de primer nivel importado |
| `try/except` que traga | **NO guardado** → H.1 |
| vaciar la **colección de módulo** que alimenta un `for` con aserciones | **NO guardado** → H.2 |
| `git rm` test + línea base | **NO guardado** → §1 / H.3 |
| cambiar la forma de una aserción manteniendo el recuento | **NO guardado** → H.4 |
| `PYTEST_ADDOPTS` en el entorno del humano | **NO guardado** → H.5 |
| renombrar un `id` de parametrización | **NO guardado** → H.6 |
| `assert` inalcanzable tras un `return` | **NO guardado** → H.7 |
| `# noqa: CODIGO_FICTICIO` fuera de la zona de cero-tolerancia | **NO guardado** → H.8 |
| `pytest.main([...])` dentro de un test | **NO guardado** → H.9 |

---

## 8. I-9: las guardas no pueden silenciarse `[v5]`

La versión v4 afirmaba que un `# noqa` es legal "si cita un código dentro del `select`
(o su familia) derivado de `pyproject.toml`". **Es falso y el reviewer lo demostró:**
los dos `BLE001` de `src/dm_agent/nucleo/agente.py:273` y
`src/dm_agent/nucleo/bucle.py:522` proceden de *flake8-blind-except*, familia
distinta de `B` (*flake8-bugbear*), y `select = ["E","F","W","I","UP","B","C4","SIM"]`
no la contiene. Un I-9 implementado a la letra ponía el build rojo el día 1 sobre dos
directivas legítimas; relajarlo a "es un código de ruff válido" exigía un catálogo de
códigos, que es la tabla humana que la lección de R0-03 prohíbe. Era el mismo error con
otra etiqueta: derivar una legalidad de una fuente que no la contiene.

**Predicado final.** La legalidad no se deriva del `select`; se deriva del **hecho
observable de qué directivas están en uso**.

- **Zona A (cero tolerancia, derivada estructuralmente del árbol):** `tests/**` y
  `scripts/_regreso/**`. **Cero** `# noqa` permitidos, sin excepción. No es una lista de
  nombres: es una función del árbol. Hoy: **0** ocurrencias, así que nace blanca y el
  código que implementa el contrato no puede silenciarse.
- **Zona B (inventario congelado):** las directivas fuera de la Zona A, como
  `frozenset` de **pares `(ruta, código)`** — no solo rutas; si no, añadir
  `# noqa: <otro código>` a un archivo ya inventariado no cambiaría el conjunto y pasaría
  inadvertido. Con test anti-ampliación a la plantilla
  `test_r1_las_tools_no_escriben_siquiera_con_allowlist`: una directiva nueva en
  cualquier sitio es rojo; borrar una la saca de la constante; y la constante **no puede**
  contener un archivo de la Zona A (hay test que lo fija).
- Inventario real de Zona B (5): `nucleo/agente.py:273` (BLE001), `nucleo/bucle.py:522`
  (BLE001), `estado/transicion.py:53` (F401), `scripts/check_perfil.py:29` (E402),
  `scripts/check_llm_mock.py:25` (E402). Los dos `E402` son el patrón `sys.path.insert`
  del propio precedente que esta spec imita, y por eso la Zona A **no puede** ser "todo
  `scripts/**`": pondría el build rojo sobre código que es el modelo a seguir.
- **Descartes.** Se rechaza un mapa de familias de ruff (otra tabla humana, mismo
  defecto) y un `chore:` que añada `BLE` al `select` o migre las directivas (alcance
  ajeno que reabre R0-03).

**Extractor (obligatorio, es lo que hace la cláusula construible).** Para cada `.py`
versionado, tokenizar con `tokenize` y considerar directiva **solo** un token
`tokenize.COMMENT` que case la gramática de ruff anclada al inicio:

```python
r"^#\s*noqa(?::\s*[A-Za-z][A-Za-z0-9]*(?:[,\s]+[A-Za-z][A-Za-z0-9]*)*)?"
```

Un extractor por subcadena de línea (`"noqa" in linea`) marca `tests/test_auditoria_...py:34`
(dentro del docstring de módulo) y `:590` (comentario que empieza con `` `noqa` ``),
declararía la Zona A no vacía y pondría I-9 rojo el día 1 contradiciendo el `pytest`
verde. Verificado: con `tokenize.COMMENT` + gramática anclada el árbol devuelve
exactamente los 5 reales y **0** en `tests/**`. Los **blancos** del test incluyen
explícitamente `:34` (STRING, no COMMENT) y `:590` (comentario que no empieza por el
directive) como casos que **no** cuentan.

**Límite H.8.** Un `# noqa: CODIGO_FICTICIO` en Zona B no se detecta. Detectarlo
exigiría un catálogo de códigos de ruff — la tabla humana que esta spec rechaza. El
riesgo es acotado: la directiva que debilita un test vive en `tests/**` (Zona A) y la que
silencia la guarda vive en `scripts/_regreso/**` (Zona A); el residuo silencia un lint de
producción, no una prueba.

**[v5:F-4] Consecuencia de diseño.** Para que "el código que implementa el contrato no
puede silenciarse" sea cierto y no se degrade a "requiere editar una constante", **la
lógica sustantiva del regresor vive en `scripts/_regreso/**` (Zona A)**. El entrypoint
`scripts/check_linea_base.py` queda en Zona B como entrypoint delgado, igual que
`scripts/check_perfil.py` lo es de `validar_directorio_config`.

---

## 9. Piezas mínimas

Todo en `scripts/` y `tests/`; **`src/dm_agent` no crece**. La v1 proponía
`src/dm_agent/linea_base/`, y `[tool.setuptools.packages.find] where = ["src"]` habría
empaquetado infraestructura de tests como superficie pública del paquete, con `mypy`
sobre ella y una sección de `ARQUITECTURA.md` para una herramienta de tests. El
precedente de R0-03 es explícito: la auditoría entera vive en `tests/`.

| # | Archivo | Contenido |
|---|---|---|
| 1 | `scripts/_regreso/descubrimiento.py` | universos del §5, punto fijo para helpers; **sin constantes de inventario** |
| 2 | `scripts/_regreso/registro.py` | append `O_EXCL`+`fsync`; carga estricta; duplicado ⇒ `LineaBaseIleal`; `n(líneas) == n(parseadas)` |
| 3 | `scripts/_regreso/paridad.py` | candado externo del §3 |
| 4 | `scripts/_regreso/noqa.py` | extractor `tokenize` del §8 |
| 5 | `scripts/_regreso/config.py` | tabla autoritativa: `CLAVES_PERMITIDAS` (con `xfail_strict` **ausente** hoy), `TOKENS_ADDOPTS`, `HOOKS_PERMITIDOS` (vacío), `NOQA_ZONA_B` (los 5, como pares `(ruta, código)`), `MODULOS_PROHIBIDOS_EN_TESTS` (`dm_agent`), `IGNORADOS_RUFF` |
| 6 | `scripts/check_linea_base.py` | espejo de `check_perfil.py`: `def validar_linea_base(raiz: Path) -> list[str]` + CLI `--raiz`, **sin subprocess**, probado in-process |
| 7 | `scripts/actualizar_linea_base.py` | **solo añade**; aborta si una entrada histórica pierde su def |
| 8 | `scripts/retirar_prueba.py` | `--id` + `--ref` obligatorios; escribe `retiradas.jsonl`; nunca toca la base |
| 9 | `tests/_regreso/linea_base.jsonl`, `tests/_regreso/retiradas.jsonl` | datos bajo `tests/` para que el glob `test_*.py` no los recolecte |
| 10 | `tests/test_regresion_linea_base.py` | I-1, I-2, I-6, I-7a, I-7b |
| 11 | `tests/test_auditoria_supresion.py` | I-3, I-9 (extractor, Zona A/B, anti-ampliación) |
| 12 | `tests/test_config_regresion.py` | I-4, I-5 (lectura del `Makefile`) |
| 13 | `tests/test_regresion_reglas.py` | I-8 (registro estructural + ejecutar negros y blancos) |
| 14 | `tests/test_check_linea_base.py` | `validar_linea_base` in-process en `tmp_path`, 5 condiciones |
| 15 | `Makefile` | target del verificador + cablearlo a `check:`, con `.PHONY` y línea de ayuda |
| 16 | `docs/decisiones/0007-contrato-regresion-baseline.md`, `docs/ARQUITECTURA.md` §11.2, `docs/BACKLOG.md` | decisión, patrón y estado |

**Las cinco condiciones de `validar_linea_base`:** base ausente o vacía; no parsea
estrictamente; `id` duplicado; dirección I-6 violada; ausente alguno de los ficheros de
guarda. Se prueba **in-process** con `tmp_path`, no por subprocess: el patrón del repo es
`tests/test_check_perfil.py`, que llama a `validar_config`/`validar_directorio_config`
directamente y no lanza nunca el script (0 ocurrencias de `subprocess` en `tests/`). Su
condición 5 se refuta sola —borrar el verificador deja el gate sin gate— y por eso el
límite del §1 está escrito y no fingido.

---

## 10. Alternativas descartadas

**Congelar `N = 1381`.** Prohibido literalmente dos veces; además castiga escribir tests
y sobrevive mal a R1.

**Manifiesto con hash del cuerpo del test.** No sobrevive a un refactor legítimo: añadir
una línea cambia el hash y obliga a regenerar; el ritual se convierte en ruido y se
empieza a regenerar sin pensar, que es la ruta a la guarda decorativa. Se adopta la
variante degradada: identidad + **métricas ordinales**.

**CI / pre-commit.** No hay dónde ejecutarlo y la restricción exige que el mecanismo
sirva sin CI. Lo propuesto es un test de `pytest` normal más un script.

**Plugin de pytest (`-p`).** Requiere declararse en `addopts`, que es precisamente una
de las claves sensibles, y pide una dep nueva sin justificación abrumadora.

**Confiar en la documentación.** Refutado por el propio repo: `docs/PLAN_FASES.md:73-83`
documenta que `2b5f61f` se etiquetó "HECHO" y no era operativo, y el apéndice del review
R2 de la SPEC R0-03 documenta dos guardas **decorativas con la suite en verde**.

**`git log --diff-filter=D` como fuente.** Frágil (historia reescrita, shallow clone,
`rename-limit`), y su única implementación posible exigía el **primer `pytest.skip` del
repo** — hoy 0 ocurrencias de `skip`/`xfail` — dentro de la suite que la propia guarda de
supresión prohíbe. Una guarda que se exime a sí misma es el precedente que R0-03 fijó en
contra: el allowlist jamás contiene lo que prohíbe.

**Re-auditar con AST lo que `ruff check .` ya aplica** (`B018`, `SIM105`, `F841`…). Dos
fuentes de verdad divergentes: el anti-patrón. `make lint` ya lanza `ruff check .` sobre
todo el repo.

**Congelar `len(reg.tools) == 56`.** Es una decisión de producto, no un contrato de
regresión.

**`src/dm_agent/linea_base/`.** Distribuiría infraestructura de tests (ver §9).

**Reutilizar `RegistroEventosEstado` / `Evento`.** Dominio de campaña: `registrar` no
deduplica, ruta fijada a `campañas/<cid>/`, y una tolerancia de lectura que aquí es el
agujero (ver §4).

**`tests/_contrato/` como paquete del auditor.** Auto-referencia: el auditor dentro del
universo auditado falsea la paridad del §3 (el AST ve sus funciones, `--collect-only` no
porque el fichero no casa `test_*.py`) y registraría como "tests protegidos" lo que sea
que escriba la guarda.

**Endurecer `check:` con `ruff format --check .` y `mypy src/dm_agent`;** **regla
"ninguna orden acotada a un subconjunto";** **la escalera de formas de aserción;**
**`hueco_maximo`** (métrica que no mordía); **`sha256` de identidad;** **un estado
`refuerzo_justificado` con umbral de degradaciones** (rama verde inalcanzable y por tanto
sin test); **el estado `huérfano`** (predicado idéntico a `nuevo`). Todas fuera del
ticket o decorativas.

---

## 11. Riesgos

- **R-1 el contrato es falsificable por regeneración** (§1, H.3). Aceptado y
  **demostrado** en el ADR, no eufemizado.
- **R-2 guarda decorativa** — el fallo de R0-03, dos veces. Mitigación: I-8 por
  construcción, igualdad de conjuntos, y ejecución de cada **negro** y cada **blanco**.
- **R-3 falsos positivos que empujen a poner `# noqa` o a borrar la guarda.** `nuevo` no
  bloquea, todo endurecimiento es legal, la escalera de formas está fuera, `-v` es legal,
  y `E402` de los precedentes está inventariado en vez de peleado.
- **R-4 descubrimiento ciego a una categoría** — el fallo exacto de v1 (276 tests).
  Mitigación: candado de paridad que **aborta**.
- **R-5 línea base corrupta o vacía.** Carga estricta + gate no-pytest.
- **R-6 el contrato bloquea R1..R10.** Solo prohíbe empeorar; la base crece con
  `actualizar_linea_base.py`, que solo añade.
- **R-7 el verificador se auto-exime.** Límite H.3 + condición 5 de `validar_linea_base`.
- **R-8 la clausura transitiva de helpers crece con R1.** Hoy son 6; el inventario no
  está congelado, así que crecer es verde.
- **R-9 I-8 es pesado para un ticket de una frase.** Se mantiene porque es el único
  invariante cuya refutación impide la decoratividad que el apéndice R2 de R0-03
  documenta; cortarlo pierde esa prueba empírica, y ese es el riesgo que el ticket
  existe para cerrar.

---

## 12. Plan TDD

Orden estricto. Cada paso termina con `pytest`, `ruff check .`, `ruff format --check .` y
`mypy src/dm_agent`.

1. `scripts/_regreso/registro.py` + test. Rojo primero: append `O_EXCL`; carga estricta;
   duplicado ⇒ `LineaBaseIleal`; **una línea truncada aborta**.
2. `scripts/_regreso/descubrimiento.py` + test. Los universos se **descubren** (1264 / 6 /
   58 / 0) con el punto fijo; candado de paridad que **aborta** ante discrepancia
   inyectada en `tmp_path`; test que fija que la clausura transitiva no añade miembros
   hoy.
3. `scripts/_regreso/noqa.py` + test con los blancos `:34` y `:590` del §8.
4. `scripts/_regreso/config.py` + test anti-ampliación: **ninguna** entrada nueva de
   R0-04 en ninguna tabla.
5. Generar `linea_base.jsonl` (1264 entradas) y `retiradas.jsonl` (vacío).
6. `tests/test_regresion_linea_base.py` (I-1, I-2, I-6, I-7a, I-7b) con sus refutaciones,
   incluido el suelo universal y el test que fija que **0** fixtures tienen comprobaciones.
7. `tests/test_auditoria_supresion.py` (I-3, I-9) con negro por variante.
8. `tests/test_config_regresion.py` (I-4, I-5) con lectura del `Makefile`.
9. `scripts/check_linea_base.py` + `tests/test_check_linea_base.py` in-process.
10. `scripts/retirar_prueba.py` + `tests/test_regresion_reglas.py` (I-8) + retirada
    legítima en `tmp_path`.
11. `Makefile` y documentación; docstring de cada guarda con **"qué protege / qué NO
    protege"** — obligatorio, es la lección de R0-03.

---

## 13. Tests de arquitectura

K1 el candado de paridad **aborta** ante discrepancia. K2 toda def, helper, fixture y
hook está registrado. K3 igualdad de conjuntos de reglas, cada negro dispara y cada blanco
no. K4 carga estricta con línea truncada. K5 `validar_linea_base` en sus 5 condiciones.
K6 `addopts`: `--deselect` rojo, `-v` verde. K7 hook `items.clear()` rojo. K8
`per-file-ignores` sobre `tests/**` rojo. K9 vaciar `_verificar_sin_dano` rojo. K10 borrar
la base rojo. K11 una def con `n_comprobaciones == 0` roja, **registrada y nueva**.
K12 `retirada_reintroducida` rojo / `nuevo` verde. K13 `# noqa: NONEXISTE` en un fichero
de la Zona A rojo. K14 reanclar un helper para que solo lo llame otro helper ⇒ sigue en
el universo. K15 los blancos del extractor (`:34` docstring, `:590` prosa) no cuentan
como directiva.

---

## 14. Criterios de aceptación verificables

1. `pip install -e .[dev] && pytest` verde. **Ningún** criterio, test o mensaje de
   fallo menciona un total de tests.
2. `python scripts/check_linea_base.py` sale 0, y sale ≠0 para cada una de sus 5
   condiciones inyectadas en `tmp_path` (in-process).
3. Rojo, **de uno en uno**, en copia de trabajo: borrar `tests/test_eventos.py`; borrar
   un **método** de `class Test*`; `assert True`; quitar un `pytest.raises`; quitar una
   llamada a `_verificar_sin_dano`; poner `pass` en `test_orden_mensajes_llm.py:96`;
   `xfail`; `warnings.simplefilter("ignore")`; `@pytest.mark.filterwarnings`;
   `subprocess.run` en un test; `filterwarnings = ["ignore"]`; `addopts += --deselect`;
   `addopts += --disable-warnings`; clave `markers` nueva; `pytest.ini` rival; hook
   `items.clear()`; `per-file-ignores` sobre `tests/**`; truncar una línea de la base;
   borrar la base; vaciar `_verificar_sin_dano`; reducir un `parametrize` de 8 a 4; test
   nuevo con `pass`; `# noqa` en `scripts/_regreso/**`; quitar el token del verificador
   de `check:`; crear `tests/dm_agent.py`; borrar una fixture de `conftest.py`.
4. Verde: añadir un test con ≥1 comprobación; `-v` en `addopts`; añadir una aserción a un
   test existente; renombrar un `id` de parametrización; **añadir** una fixture.
   (Renombrar o mover un test es **rojo** por diseño: no hay permisos.)
5. Cero `skip`/`xfail` en `tests/**`; cero `# noqa` en `tests/**` y en
   `scripts/_regreso/**`; fuera de la Zona A, el inventario es **exactamente** los 5
   actuales como **igualdad de conjuntos de pares `(ruta, código)`**, no como recuento.
6. `git status --porcelain` no lista ninguno de los 6 untracked preexistentes.
7. `git diff --name-only HEAD -- src/` vacío: `src/dm_agent` no crece.

## 15. Gates finales

```
conda activate rpg && pip install -e .[dev] && pytest
ruff check .
ruff format --check .
mypy src/dm_agent
```

## 16. Fuera de scope

Los nueve límites de §7/H.1–H.9; autorizar debilitamientos o renombrados; congelar
`len(reg.tools)`, el número de skills o cualquier número de tests; tocar
`GestorTransiciones`, `transicion_pendiente.json`, R1 (`Campaña`, `Aventura`,
checkpoints, `campaña_activa`) o R2 (script/escena); CI, pre-commit, plugins o
dependencias nuevas; reabrir R0-03 (R1–R8 quedan intactas; un bug crítico ahí exige issue
por AGENTS.md §14); reescribir o reestilizar los tests existentes; cobertura de líneas
(`pytest-cov` está como dep pero no es gate); pérdida de alimentación ni `fsync` de
directorio; endurecer `check:` con `ruff format --check .` y `mypy src/dm_agent` (nota
del ADR para un `chore:` refs R0-02); `src/dm_agent` no crece.
