# A1 — F3-04 Tools `condiciones.*`

## Estado y autoridad

Esta es la primera especificación autoritativa de F3-04. El heading de `docs/BACKLOG.md`
y el inventario objetivo de `docs/ARQUITECTURA.md` son antecedentes e intención, no
contrato; esta spec es el contrato para implementar A1.

## Objetivo

Añadir tools deterministas para aplicar, retirar y listar condiciones sobre
`Ficha.condiciones`, con validación local, persistencia validada, eventos auditables,
registro en el bucle y selección contextual conservadora.

## Arquitectura

Se creará `src/dm_agent/herramientas/condiciones.py` como módulo hermano dedicado, siguiendo
el patrón de `inventario.py`. Expondrá una factoría
`crear_tools_condiciones(gestor, registro_eventos)` y una implementación por cada API
canónica:

- `condiciones.aplicar_condicion`
- `condiciones.retirar_condicion`
- `condiciones.listar_condiciones`

No habrá aliases cortos. `Ficha.condiciones: list[str]` seguirá siendo la única fuente de
verdad y no cambiará su esquema. Las tools cargarán mediante `GestorEstado`; toda mutación
efectiva reconstruirá y validará una `Ficha` antes de guardarla.

A1 inyectará `RegistroEventosEstado` y registrará directamente los eventos, igual que las
tools hermanas actuales. Esta decisión resuelve explícitamente la diferencia entre la vía
ideal descrita en `AGENTS.md` y el runtime vigente. La unificación obligatoria mediante el
bus queda fuera de A1 y reservada para A3 / F3-05.

No se extraerán abstracciones compartidas, no se harán refactors transversales y
`ficha.actualizar` permanecerá intacta.

## Contrato de entrada y normalización

Las tres tools exigirán IDs `str`, no vacíos tras `valor.strip()` y seguros: no podrán ser
rutas absolutas, `.` o `..`, ni contener separadores de ruta. Esta corrección de seguridad
derivada del review fallará de forma controlada sin persistencia ni eventos. Para acceder al
estado se usará el ID válido original, sin `strip()`, minúsculas ni otra normalización.
Aplicar y retirar exigirán `condicion`; `motivo` sólo aceptará `None` o `str` y se validará antes de cargar o persistir.

La condición solicitada:

1. debe ser de tipo `str`; `None`, booleanos y números son inválidos;
2. se normaliza mediante `strip().lower()`;
3. es inválida si queda vacía tras `strip()`;
4. puede ser una condición casera: no se aplicará catálogo cerrado ni validación SRD.

Las entradas inválidas devolverán un `ResultadoHerramienta` de error controlado, sin
persistencia ni eventos. Campaña inexistente, ficha ausente y ficha inválida también se
traducirán a errores controlados sin traceback al LLM.

## Semántica de las operaciones

### Aplicar

`condiciones.aplicar_condicion` comparará la condición canónica solicitada con cada valor
almacenado mediante `valor.strip().lower()`.

- Si ya existe cualquier equivalente semántico, devolverá éxito con `cambio: false`, sin
  guardar ni emitir evento y sin reescribir la lista heredada.
- Si no existe, añadirá al final el valor canónico, validará y guardará la nueva `Ficha`, y
  emitirá exactamente un evento `condicion_aplicada`.

### Retirar

`condiciones.retirar_condicion` comparará con la misma normalización.

- Si no existe ningún equivalente, devolverá éxito con `cambio: false`, sin guardar ni emitir
  evento.
- Si existe, eliminará todas las entradas semánticamente equivalentes, preservará el orden
  relativo del resto, validará y guardará la nueva `Ficha`, y emitirá exactamente un evento
  `condicion_retirada`.

Eliminar todas las variantes equivalentes permite retirar de forma determinista duplicados
heredados sin normalizar ni migrar otras entradas.

### Listar

`condiciones.listar_condiciones` devolverá los valores almacenados tal cual y en el mismo
orden. Será estrictamente de lectura: no validará o normalizará retroactivamente la lista, no
guardará y no emitirá eventos.

## Contrato de salida

Toda respuesta satisfactoria incluirá:

- `personaje_id` con el ID de la ficha;
- `condiciones` con la lista resultante o leída.

Aplicar y retirar incluirán además:

- `condicion` con el valor solicitado ya normalizado;
- `cambio: bool`, verdadero sólo si hubo mutación efectiva.

## Auditoría

Sólo una mutación con `cambio: true` persistirá y generará evento. Cada evento efectivo
incluirá en `datos`:

- `personaje_id`;
- `condicion` normalizada;
- `condiciones_antes`, copia exacta de la lista previa;
- `condiciones_despues`, copia exacta de la lista posterior;
- `motivo`, incluido aunque sea `None`.

El evento canónico tendrá `actor="dm"`, `objetivo` igual a `personaje_id`, `tool` igual al
nombre interno de la tool y `motivo` igual al argumento opcional. El orden será guardar
primero y registrar después, conforme al patrón vigente; resolver atomicidad conjunta
estado/evento pertenece a trabajo posterior.

## Integración en el agente

`src/dm_agent/nucleo/bucle.py` registrará las tres tools producidas por la factoría.
`src/dm_agent/nucleo/agente.py` reconocerá el prefijo OpenAI-safe `condiciones_` en el
detector de pseudo-llamadas textuales.

`src/dm_agent/nucleo/seleccion_tools.py` expondrá `condiciones_*` sólo ante intención
mecánica explícita sobre condiciones de un personaje:

- aplicar o imponer una condición;
- retirar, eliminar o terminar una condición;
- listar o consultar las condiciones del personaje.

Ante los cuatro casos negativos acordados —«condiciones de acceso», «condiciones del
lugar», «condiciones del acuerdo» y «en qué condiciones está la puerta»— el selector
excluirá siempre `TOOLS_CONDICIONES`, conservará cualquier otro toolset seleccionado por una
intención independiente y devolverá `frozenset()` en vez de `None` si no queda otra intención
reconocida. Así se evita que `AgenteDM` convierta el fallback en exposición total. La
selección seguirá siendo determinista y tolerante a tildes, como el router existente.

**Contrato de exposición conservadora (G1).** `condiciones_*` solo se expone ante
intención mecánica explícita sobre condiciones de un personaje: además del veto
contextual anterior, `AgenteDM` excluye `TOOLS_CONDICIONES` del fallback genérico cuando
`seleccionar_tools_para_turno` devuelve `None`; el fallback conserva la exposición de
todas las demás tools registradas. El selector incluye también un veto estrecho contra el
falso positivo meteorológico («condiciones meteorológicas»), que coincidía con el patrón
positivo lista/consultar + condiciones sin intención sobre el personaje.

`src/dm_agent/prompts/system_dm_minimo.md` indicará que aplicar o retirar condiciones exige
usar las tools reales y no narrar la mutación como si hubiera ocurrido.

## Pruebas

Se creará `tests/test_tools_condiciones.py` con almacenamiento temporal real para cubrir:

- factoría, nombres internos y nombres API;
- aplicación y retirada efectivas, incluida persistencia validada;
- salida exacta y contenido canónico de `condicion_aplicada` y `condicion_retirada`;
- listado sin persistencia ni evento;
- aplicar una condición presente y retirar una ausente como no-op idempotente;
- `strip().lower()` para entradas nuevas y aceptación de nombres caseros;
- equivalencia con valores heredados en mayúsculas o con espacios;
- eliminación de todos los duplicados semánticos y preservación del orden restante;
- rechazo de condiciones inválidas y de un `motivo` que no sea `None` o `str`, sin tocar ficha ni eventos;
- IDs inseguros, campaña inexistente, ficha ausente y ficha inválida;
- ausencia de cambios en ficha y eventos tras errores o no-op.

`tests/test_tool_selection.py` se ampliará con las tres intenciones mecánicas positivas
listadas arriba y los cuatro casos negativos citados en la sección Integración, verificando
tanto el router (`seleccionar_tools_para_turno`) como la exposición real del agente. Cubrirá
expresamente que «transiciona si cumple las condiciones de acceso» conserva las tools de
escena sin `TOOLS_CONDICIONES`, y que «¿en qué condiciones está la puerta?» devuelve
`frozenset()` sin ninguna tool de condiciones.
`tests/test_agent_tool_robustness.py` se ampliará con pseudo-llamadas del prefijo
`condiciones_` (p. ej. `condiciones_aplicar_condicion(...)`). Un test nuevo en
`tests/test_tools_condiciones.py` construirá el registro vía `_crear_registro`
de `src/dm_agent/nucleo/bucle.py` y verificará que los tres nombres internos quedan
registrados. No se cambiarán tests o modelos de esquema salvo para corregir una regresión
causada por A1; una contradicción material exige detenerse y consultar.

La verificación de cierre se ejecutará dentro del entorno conda `rpg`:

- `pytest` sobre el repositorio completo;
- `ruff check .` sobre el repositorio completo;
- `ruff format --check` sobre todos los archivos Python tocados por A1;
- `mypy` sobre todos los archivos Python tocados por A1.

Además se ejecutarán `ruff format --check .` y `mypy src/dm_agent` globales como diagnóstico.
Sus fallos preexistentes se documentarán por separado y no se corregirán ni atribuirán a A1.
A1 sólo podrá cerrar si no introduce fallos respecto al baseline y todas sus verificaciones
scoped quedan verdes.

## Documentation impact
- Feature / user-facing docs introduced: `docs/tools/condiciones.md`
- Materially amended existing docs: `README.md`
- Derived / memory docs invalidated: `docs/BACKLOG.md`, `docs/PLAN_FASES.md`

La clasificación sigue la barra de materialidad de
`brainstorming/reference/documentation-impact.md`. `docs/tools/condiciones.md` documentará
la API, persistencia, eventos, errores, idempotencia, compatibilidad heredada y límites.
`README.md` añadirá el toolset donde enumera capacidades reales. `docs/BACKLOG.md` y
`docs/PLAN_FASES.md` marcarán F3-04 como completada. `docs/ARQUITECTURA.md` no cambiará salvo
que aparezca una contradicción material; en ese caso se detendrá el workflow para consultar.

## Fuera de alcance

- Cambios de esquema o migraciones de `Ficha.condiciones`.
- Catálogo SRD, efectos reglamentarios, duración, fuente o metadatos de condiciones.
- Uso obligatorio del bus de eventos, atomicidad conjunta estado/evento o trabajo de F3-05.
- Cambios en `ficha.actualizar`.
- Abstracciones compartidas o refactors transversales.
- A2 y cualquier fase posterior.
- Dependencias nuevas.

## Criterios de aceptación

1. Las tres APIs canónicas están registradas y disponibles en el bucle, sin aliases.
2. Las tools rechazan IDs inseguros; aplicar/retirar validan `motivo` y normalizan la condición conforme al contrato.
3. Sólo las mutaciones efectivas guardan una `Ficha` validada y generan exactamente un evento
   auditable con el payload acordado.
4. Los no-op idempotentes y las lecturas no persisten ni generan eventos.
5. Los datos heredados se comparan semánticamente sin migración retroactiva; retirar elimina
   todos los equivalentes y conserva el orden restante.
6. La selección contextual expone las tools para intención mecánica explícita y evita los
   falsos positivos acordados.
7. El detector de pseudo-llamadas y el prompt mínimo reconocen/exigen las nuevas tools.
8. La documentación indicada refleja la capacidad entregada y F3-04 queda marcada completa.
9. `pytest` y `ruff check .` globales finalizan sin errores; `ruff format --check` y `mypy`
   finalizan sin errores sobre todos los archivos Python tocados por A1, en conda `rpg`.
10. Los diagnósticos globales `ruff format --check .` y `mypy src/dm_agent` se ejecutan y sus
    fallos preexistentes se reportan como deuda separada; A1 no introduce regresiones respecto
    a ese baseline.
11. No hay cambios de esquema, migraciones, dependencias nuevas, A2 ni ampliaciones silenciosas.
