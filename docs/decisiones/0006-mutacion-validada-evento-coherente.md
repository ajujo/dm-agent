# ADR-0006 — Mutación validada con evento coherente (intention-log)

- **Estado:** Aceptada (R0.3, 2026-09-10)
- **Decisión abierta original:** F3-05 / F3-06 (vía única de mutación y validador central)
- **Implementación:** `estado/transicion.py`, `estado/entidades.py`, `nucleo/mutaciones.py`
- **Spec:** [`../specs/2026-09-09-r0-03-mutacion-validada-evento-coherente.md`](../specs/2026-09-09-r0-03-mutacion-validada-evento-coherente.md)

## Contexto

Hasta R0-03 cada tool escribía su estado y después appendaba su evento:

```python
self.gestor.guardar_ficha(campaña_id, actualizada)   # 1. estado
self.eventos.registrar(campaña_id, evento)           # 2. evento
```

Eso deja tres agujeros:

1. **Agujero de evento.** `ficha.guardar`, `ficha.actualizar` y
   `entidad.guardar_*` escribían estado **sin** emitir evento: la auditoría no
   contaba esas mutaciones.
2. **Ventana de crash.** Un `SIGKILL` entre 1 y 2 deja estado nuevo sin evento, y
   no hay forma de saberlo: al reabrir, el evento sencillamente no está.
3. **Sin vía única.** Treinta y un call sites escribían por su cuenta, y dos de
   ellos (`herramientas/entidades.py`) elegían el método del gestor con
   `getattr(self.gestor, nombre)`, que no valida ni el nombre ni el tipo.

No se puede hacer un commit atómico de dos ficheros con `os.replace`, y meter una
base de datos o un bus de eventos para esto sería una dep nueva y un segundo
modelo de persistencia. Lo que sí se puede es escribir un **registro de
intención** antes del estado.

## Decisión

- **D-1 — Intention-log, no transacción.** Antes de mutar se escribe
  `campañas/<cid>/transicion_pendiente.json` con el objetivo (`ruta_rel`), la
  **huella** (`sha256`) del texto que se va a escribir y los 1–2 eventos
  pendientes. El orden es fijo:

  `0. asegurar libre → 1. validar candidato → 2. escribir pendiente (O_EXCL) →
  3. escribir estado → 4. referencia → 5. append de eventos (fsync, dedupe) →
  6. unlink del pendiente`

  Un crash en cualquier punto deja información suficiente para decidir.
- **D-2 — Auto-reparación de la campaña activa en el arranque.**
  `SesionInteractiva.__init__` llama a `reparar(campaña_id)` y reporta por
  stderr. El paso 0 de cada transición también repara, así que una campaña
  bloqueada se desbloquea sola al primer uso. `ausente` no imprime nada: un aviso
  en cada arranque entrenaría para ignorar los avisos que sí importan.
  `TransicionPendienteNoResolvible` (pendiente ilegible) **no** se captura: se
  para y se pide intervención manual antes que adivinar.
- **D-3 — `entidad.guardar_*` pasa por la vía central, y la selección de método
  es una tabla, no `getattr`.** `estado/entidades.py` declara
  `LECTORES_ENTIDAD`/`ESCRITORES_ENTIDAD` y verifica en runtime (a) que la clave
  existe y (b) que el subtipo de la entidad concuerda con el fichero de destino.
- **D-4 — `except Exception` en los dos entrypoints de despacho.** Un fallo del
  commit se convierte en un resultado de tool `ok=False`, no en una sesión muerta.
  El pendiente queda vivo para la reparación.

### Decisiones menores derivadas

- **Un solo pendiente por campaña.** Cardinalidad máxima 1, garantizada con
  `os.open(..., O_EXCL)`: un pendiente vivo nunca se sobrescribe.
- **El escritor puro no exige evento.** `GestorEstado.guardar_ficha` delega en el
  conmutador pero **no** abre pendiente ni pide eventos: la obligación de evento
  es del contrato que muta (la tool), no del escritor. Los ~97 fixtures que
  montan escenario con `guardar_ficha` no ensucian el log.
- **`activo.json` es una referencia, no un segundo estado.** Su replay es
  condicionado: `marcar` es incondicional (reescritura idéntica inocua), `limpiar`
  solo si el activo tiene el mismo `combate_id`.

## Consecuencias

- Un `SIGKILL` entre escribir el estado y appendar el evento deja **exactamente un
  evento** tras reparar, ni cero ni dos. Comprobado inyectando un `OSError` en el
  `append` desde las tools reales (`combate.iniciar`, `combate.terminar`).
- Ninguna tool puede escribir estado sin evento: la auditoría AST
  (`tests/test_auditoria_rutas_mutacion.py`, reglas R1–R7) lo verifica
  estáticamente sobre todo `src/dm_agent`, con allowlist y con tests de falsos
  positivos en ambos sentidos.
- **Coste: dos escrituras extra por mutación** (el pendiente y su `unlink`) más un
  `fsync` por evento. Aceptable a escala de una sesión de mesa.
- **Límite conocido (S1):** el modelo de fallo cubre excepciones entre pasos y
  `SIGKILL`; **no** cubre la pérdida de alimentación, porque `estado/io.py` no hace
  `fsync` de directorio. Una garantía de power-loss sería un ticket futuro con
  evidencia de que hace falta.
- El `except Exception` amplio puede ocultar bugs. Mitigación: el mensaje lleva el
  detalle, se registra en `logs/errores.log`, y hay un test de contrato que fija
  que el fallo se traduce a `ok=False` con el estado viejo intacto.
- La tabla de entidades sustituye precisión de tipos por homogeneidad: los
  cinco `guardar_*` se ven desde la tabla como `Callable[..., object]`. El
  `cast` va **detrás** de `_verificado_tipo`, que es la comprobación real.
- El conmutador conoce los nombres de fichero de cada tipo a través del dueño
  (`GestorEntidadesNarrativas.ruta_entidades`), no recomponiendo rutas: si el
  gestor cambia de estructura, la huella del pendiente sigue apuntando al
  fichero que se escribe.

## Consecuencias del review (2026-09-10)

Cuatro hallazgos del review posterior al cierre, ninguno visible desde los
invariantes I-1..I-9 y sí desde la auditoría que supuestamente los protegía:

- **La auditoría AST estaba decorada, no verde.** `_hoja` resolvía la **raíz** de
  la cadena del receptor en lugar del último `Attribute`, así que
  `self.gestor.guardar_ficha` producía `self` y R1/R2/R3 comparaban `self` contra
  `gestor*`: ninguna de las tres formas que la spec fija como violación marcaba.
  El fallo es instructivo porque se autocumplía: para que los ejemplos negativos
  saltaran, se reescribieron a la forma que el recolector roto sí veía
  (`def f(gestor, …)`, una variable local) en vez de la forma real de una tool
  (`self.gestor.…`). Un test que se adapta al observador es peor que no tenerlo:
  dos herramientas escribían estado autoritativo por su cuenta con el árbol en
  verde. La hoja es ahora el último `Attribute` del receptor —el criterio que R6
  siempre usó— y las cuatro reglas comparten esa noción.
- **El camino directo es un primitivo de módulo, no un método de tool.** Once
  herramientas necesitaban el mismo "escribe estado y apenda con dedupe"; tenerlo
  copiado en cada clase duplicaba la política de I-2 y dejaba a la auditoría sin
  un sitio único al que exigirle cuenta. Vive en
  `nucleo/mutaciones.py::guardar_ficha_sin_conmutador` bajo el mismo allowlist
  que el conmutador.
- **El dedupe por `id` era también un agujero intra-lote.** `assert_no_divergentes`
  compara contra el log persistido; dos eventos del **mismo** commit con el mismo
  `id` escribían solo el primero y el pendiente se fazia, dejando un estado mutado
  con la mitad de sus hechos y sin nada que reparar. La comprobación del lote
  contra sí mismo va en el paso 1, con cero escrituras.
- **Las claves de tabla son de dominio, no nombres de Python.** `GuardarEntidad`
  indexaba `guardar_pnj` y existían dos copias de la correspondencia a cada lado
  del ciclo de imports mantenidas alineadas por un test. Ahora la única fuente del
  nombre del método es `METODO_DE_ESCRITOR` y su inversa se deriva; el nombre
  largo sigue entrando por `escritor_de` porque es lo que un operador lee en un
  log. Lo que se persiste en `transicion_pendiente.json` siempre fue la
  `ruta_rel`, así que renombre no es un cambio de formato.

### El agujero que la auditoría no podía ver (segunda pasada del review)

Los cuatro hallazgos de arriba los encontró el review leyendo. El quinto no lo
encontró nadie hasta que se preguntó qué pasa cuando **no hay**
`RegistroEventosEstado`, y es el único que escribía un estado autoritativo sin
ningún hecho con `pytest` verde y los dos `grep` de aceptación de la spec en 0:

- el primitivo del camino directo escribía la ficha y saltaba el `append`;
- `crear_tools_ficha` no pedía el registro y `MutadorFicha.from_gestor` lo
  improvisaba a `None`, con lo que "tool sin log" era un modo soportado por la
  firma;
- `crear_tools_entidades` tenía default en `registro_eventos` y estaba eximida de
  la regla que lo habría pillado, con el argumento de que su escritor interno no
  depende del log.

Ninguna de las tres cosas es una llamada, y las siete reglas de la auditoría
miran llamadas. De ahí R8: audita la **firma** de las factories
(`_default_de` sobre `FunctionDef`), con la tabla de exenciones vaciada y
asertada vacía, porque la exención decorativa fue exactamente cómo la familia de
entidades se daba permiso a sí misma.

Lo que cuesta, y es el precio correcto: `crear_tools_ficha` y
`crear_tools_entidades` ahora exigen el registro, y ~15 fixtures de test que
montaban el escenario llamando a `ficha.guardar` han pasado a montarlo con
`GestorEstado.guardar_ficha`, el escritor sin auditoria que siempre existió para
eso. El argumento en contra era "son muchas fixtures"; el argumento a favor es
que esas fixtures estaban asertando una escritura que en producción no ocurre
así, y que un test que aserta un comportamiento que la producción no tiene es un
test del defecto (spec §10, R-3).

Lección de proceso, y es la que hay que llevarse a R0-04: **un `grep` de
aceptación y una auditoría de llamadas no prueban la invariante, prueban que no
hubo una escritura visible.** I-2 dice "toda mutación tiene su evento", y la
mitad que se escapaba es la mutación que no encontró dónde escribir el evento y
siguió adelante. La pregunta que faltó no era "¿quién escribe sin pasar por el
conmutador?" sino "¿qué hace el código cuando el registro de eventos es `None`?".

### La guarda de la guarda (segunda ronda del review)

Dos fallos encontrados en la ronda que arreglaba el primer agujero, los dos con la
suite en verde y los dos del mismo tipo: **una comprobacion que se escribe sobre una
lista de nombres en lugar de sobre el concepto**.

1. `guardar_ficha_sin_conmutador` llamaba a `GestorEstado.guardar_ficha` y despues a
   `GestorEstado.escribir_ficha_por_texto`, o sea el mismo fichero dos veces. La
   regla que supuestamente contaba los escritores del primitivo los filtraba por
   `ESCRITORES_ESTADO`, una tabla con los metodos de mutacion
   (`guardar_ficha`, `guardar_estado_partida`, …) que no conocia al escritor atomico
   `escribir_ficha_por_texto`. El dano no era estetico: con `snapshots=True` el segundo
   `escribir_ficha_por_texto` tomaba su snapshot del fichero **recien sobrescrito**, así
   que el respaldo mas reciente contenia el estado post-mutacion y restaurarlo deshacia
   lo que la tool acababa de hacer. El docstring que lo justificaba decia que un spy
   puesto en `guardar_ficha` tenia que seguir viendo la escritura —ya la veia, porque
   `guardar_ficha` termina en ese escritor.
   El fix anade `ESCRITORES_CRUDOS` a la tabla de la auditoria y, sobre todo, fija la
   **consecuencia** y no el numero: un test que lee el fichero de respaldo y exige que
   contenga el valor anterior.
2. `test_los_entrypoints_de_tools_mutantes_exigen_registro_de_eventos` enumeraba tres
   factories y dejaba fuera `ficha` y `entidad` con un racional apoyado en un metodo que
   se borro en la misma ronda. `crear_tools_combate` (doce herramientas mutantes) nunca
   estuvo en ninguna lista. El test ahora descubre las familias por convencion de
   nombre y las compara contra un inventario fijo: agregando un default a
   `crear_tools_combate` el test se pone rojo (verificado), y agregando una sexta
   familia el inventario la reclama.

Leccion para el resto del proyecto, y es la misma en los dos casos: **lo que se
comprueba tiene que cubrir el concepto, no la lista de sitios donde se acordaron**. Un
`grep` de aceptacion, una tabla de nombres de escritor y una lista de modulos en un test
son la misma clase de guarda, y fallan de la misma manera: por el lado que nadie incluyo.

### La guarda de la guarda (segunda ronda del review)

Dos fallos encontrados en la ronda que arreglaba el primer agujero, los dos con la
suite en verde y los dos del mismo tipo: una comprobacion que se escribe sobre una
**lista de nombres** en lugar de sobre el concepto.

1. `guardar_ficha_sin_conmutador` llamaba a `GestorEstado.guardar_ficha` y despues a
   `GestorEstado.escribir_ficha_por_texto`, o sea el mismo fichero dos veces. La regla
   que supuestamente contaba los escritores del primitivo los filtraba por
   `ESCRITORES_ESTADO`, una tabla con los metodos de mutacion (`guardar_ficha`,
   `guardar_estado_partida`, ...) que no conocia al escritor atomico
   `escribir_ficha_por_texto`. El dano no era estetico: con `snapshots=True` el segundo
   `escribir_ficha_por_texto` tomaba su snapshot del fichero **recien** sobrescrito, así
   que el respaldo mas reciente contenia el estado post-mutacion y restaurarlo deshacia
   lo que la tool acababa de hacer. El docstring que lo justificaba decia que un spy
   puesto en `guardar_ficha` tenia que seguir viendo la escritura; ya la veia, porque
   `guardar_ficha` termina en ese escritor. El fix anade `ESCRITORES_CRUDOS` a la tabla
   de la auditoria y fija la **consecuencia** en un test (el respaldo contiene el valor
   anterior), no el numero de llamadas.
2. El test que exigia `registro_eventos` a las factories enumeraba tres familias y dejaba
   fuera `ficha`, `entidad` y `crear_tools_combate` —doce herramientas mutantes que nunca
   estuvieron en ninguna lista—, con un racional apoyado en un metodo que se borro en la
   misma ronda. El test ahora descubre las familias por convencion de nombre
   (`crear_tools_*` con `transiciones`) y las compara contra un inventario fijo:
   devolver el default a `crear_tools_combate` lo pone rojo (verificado), y anadir una
   sexta familia hace que el inventario la reclame.

Leccion para el resto del proyecto, y es la misma en los dos casos: lo que se comprueba
tiene que cubrir el concepto, no la lista de sitios donde se acordaron.
