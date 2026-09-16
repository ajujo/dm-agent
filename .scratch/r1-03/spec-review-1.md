# Revisión de especificación — SPEC v1 de R1-03

**Objeto:** `doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md` (1078 líneas, leído ENTERO, 1-1078).
**HEAD verificado:** `5b57df1` (main, tracked tree limpio). Documento SIN implementar; no hay diff.
**Evidencia:** lectura directa del repo + `grep` ejecutado contra el árbol real (sin montar en `/tmp` porque no se ejecutó la suite, solo se contaron ocurrencias estáticas del árbol tracked; ninguna sonda se montó dentro del repo).
**No se ejecutó** `pytest`/`ruff`/`mypy` (fuera del objeto de esta revisión y no requerido para refutar las citas).

## Recuento: 1 BLOCKING, 5 NON-BLOCKING

---

## F-1 — BLOCKING — El orden TDD de §13.1 promete verdes imposibles: pasos 2 y 3 afirman «pone verdes T-A-1…T-A-4» y «pone verde T-A-17» cuando esos tests necesitan el paso 4

- **Cláusula:** §13.1 paso 2: *«MutadorAventura … + SinConmutadorDeTransicion … → pone verdes T-A-1…T-A-4 (las tools aún no existen; los cuatro casos van sobre el adaptador directamente)»*; paso 3: *«… → pone verde T-A-11, T-A-17 y los `datos` de los demás»*. Y el encabezado de §13.1: *«El encargo de R1-03 **no** añade escritores … el orden es lineal y rojo-por-funcionalidad-ausente en cada paso de tests»* + §13.1 cierre: *«Cada uno de los pasos 2-7 debe dejar la suite verde en el HEAD del commit»*.
- **Hecho:** la definición de los casos en §11 contradice el paso que dice ponerlos verdes:
  - T-A-1 (línea 938 del spec) está escrito explícitamente como *«`crear_tools_aventura(gestor, registro_eventos)` (sin conmutador) → las 5 tools existen; cada una de escritura devuelve `ok=False` … y **cero** ficheros creados»*. Eso invoca la **factory de tools**, que solo existe en el paso 4 (`herramientas/aventura.py`). §11 también lo ancla a las tools, no al adaptador. Es incoherente con el paso 2 que dice ponerlo verde «con las tools aún no existiendo».
  - T-A-2 (línea 939) es idéntico: *«igual con `transiciones=None` explícito y `registro_eventos` presente: el gate de la base no corta, el de la aventura sí»* — sobre las tools construidas.
  - T-A-17 (línea 848) está escrito como *«`aventura.crear` construye exactamente el lote … y persiste `version_schema == VERSION_ESQUEMA_AVENTURA`»* — es una aserción sobre la TOOL `aventura.crear`, no sobre el constructor del esquema. El paso 3 (solo `esquemas/aventura.py`) no la puede poner verde; la pone verde el paso 4.
  - Agrava el punto: el rojo del paso 1 se declara *«por `ModuleNotFoundError: dm_agent.herramientas.aventura`»* (un import a nivel de módulo). Con un import de módulo de `dm_agent.herramientas.aventura`, **ningún** test del fichero puede importar (y por tanto estar verde) hasta el paso 4; eso contradice a la vez los «pone verdes» de los pasos 2 y 3 y la afirmación del paso 7 (*«los dos tests de C-8/T-A-15 pasan ya en el árbol de partida»*), que solo es cierta si el import es perezoso. Los dos relatos (rojo-total-por-import-de-módulo vs. verdes-parciales-en-pasos-2/3/7) son mutuamente excluyentes.
- **Impacto:** el plan, seguido literalmente, produce commits rojos en los pasos 2-3 sin la nota de intermediario que exige AGENTS.md §4.1 — el mismo defecto que §13.1 dice estar corrigiendo («un rojo que no puede existir en ningún commit verde no es un rojo de TDD»). Es el criterio explícito que esta revisión debe cazar (ítem E del encargo). Es BLOCKING porque el implementador no puede dejar verde la suite en el HEAD del commit 2 ni del 3 sin reordenar o reescribir los casos, y el propio documento se ha atado a «cada paso 2-7 verde en su commit» y a «prohibido fusionar en silencio».
- **Remediación:** (a) mover T-A-1/T-A-2 (y T-A-17) al paso 4, dejando en el paso 2 solo casos que ejerciten `MutadorAventura` directamente (p. ej. reescribir T-A-1/T-A-2 sobre el adaptador, no sobre `crear_tools_aventura`); (b) decidir e escribir el mecanismo de import: si el fichero usa `from dm_agent.herramientas.aventura import …` a nivel de módulo, el paso 1 es rojo-total y ningún test está verde hasta el paso 4 — en ese caso el paso 7 no puede decir que T-A-15/T-A-13 «pasan ya»; si se quieren verdes parciales en pasos 2-3, los tests de adaptador/esquema deben importar perezosamente y el rojo del paso 1 no puede ser un `ModuleNotFoundError` de módulo. Elegir UNO y alinearlo con los «pone verdes» de cada paso. Recontar además contra F-4.

---

## F-2 — NON-BLOCKING — §1.1 afirma «0 ocurrencias» de `aventura` en `herramientas/` y «14 módulos»: ambos son falsos

- **Cláusula:** §1.1: *«Verificado además: `grep -rn "aventura" src/dm_agent/herramientas/ --include=*.py` → **0 ocurrencias**. `src/dm_agent/herramientas/` contiene 14 módulos y ninguno es de aventura»*.
- **Hecho:** ejecutado en el árbol real: `grep -rn "aventura" src/dm_agent/herramientas/ --include=*.py` devuelve **1** ocurrencia (`src/dm_agent/herramientas/inventario.py:21`, un docstring). Y `ls -1 src/dm_agent/herramientas/*.py | wc -l` = **16**, no 14; la propia lista del §1.1 enumera 16 nombres (base, combate, condiciones, consecuencia, dados, entidades, escena, exploracion, ficha, hp_xp, __init__, inventario, narrativa, registro, resumen, sesion). La cifra del prosa contradice a la lista que la acompaña.
- **Impacto:** §1 se autodeclara *«ejecutado contra el árbol en 5b57df1, no recordado»*; un recuento medido falso en la primera sección erosiona la premisa de verificabilidad. No invalida el diseño (la conclusión material —no existe un toolset de aventura— es cierta; la única ocurrencia es un docstring de inventario y el módulo `aventura.py` no está en la lista). Es NON-BLOCKING.
- **Remediación:** corregir a «1 ocurrencia (docstring en `inventario.py:21`), 0 módulos de toolset de aventura» y «16 módulos».

---

## F-3 — NON-BLOCKING — §2.1 cita una línea en blanco y afirma que `aventura.crear` aparece «únicamente» en un helper de test, siendo también un default del producto

- **Cláusula:** §2.1: *«El nombre `aventura.crear` aparece hoy en el repo únicamente como valor de `tool=` en un helper de test (`tests/test_aventura_transicion.py:187`) y como prosa en docs»*.
- **Hecho:** `tests/test_aventura_transicion.py:187` está **en blanco** (verificado con `sed -n '187p' | cat -A` → `$`). El valor `tool="aventura.crear"` del helper está en la **línea 112** (`kwargs.setdefault("tool", "aventura.crear")` dentro de `_evento_creada`, def en 104). Y el «únicamente … en un helper de test» es falso: `aventura.crear` es además un literal del **producto** en `src/dm_agent/estado/transicion.py:683` (`tool=tool or self._nombre_tool(eventos_lista, "aventura.crear")`, el default del pendiente).
- **Impacto:** cita de línea incorrecta + sobre-afirmación («únicamente test») que un lector usaría para razonar que el nombre no tiene presencia de producto. NON-BLOCKING (la tesis —no hay herramienta registrada con ese nombre— se sostiene: `RegistroHerramientas` no la contiene).
- **Remediación:** citar `:112` y añadir que `aventura.crear` es también el default de `_nombre_tool` en `estado/transicion.py:683`.

---

## F-4 — NON-BLOCKING — Contradicción de recuento: «los 19 casos» vs. 20 tests definidos, y T-A-20 no tiene paso que lo ponga verde

- **Cláusula:** §13.1 paso 1: *«`tests/test_aventura_tools.py` **entero, con los 19 casos**»*. §11 define la tabla con T-A-1…T-A-19 **y** T-A-20 (20 filas; T-A-20 en la línea 848).
- **Hecho:** la tabla de §11 tiene 20 filas. Los pasos 2-7 reparten T-A-1..4, 11, 17, 5-7, 12, 16, 18, 19, 8-10, 14, 13, 15 — **T-A-20 no aparece en ningún «pone verdes»**. El conteo «19 casos» es inferior a los 20 tests definidos.
- **Impacto:** el plan autoimpone «cada paso nombra su rojo y su verde» y deja un caso huérfano; el conteo del paso 1 no cuadra con el banco. NON-BLOCKING (no rompe invariantes ni hace indecidible un rojo; es un descuelgue de plan).
- **Remediación:** poner «20 casos» y asignar T-A-20 a un paso (probablemente paso 4, donde `aventura.crear`/`seleccionar` producen el lote con `id=`), o declararlo explícitamente guarda heredada.

---

## F-5 — NON-BLOCKING — §5.1 justifica la ubicación de `SinConmutadorDeTransicion` («junto a SinRegistroDeEventos») con una localización falsa de `SinRegistroDeEventos`

- **Cláusula:** §5.1.1: *«`_gate_conmutador()` lanza `SinConmutadorDeTransicion` (nueva excepción en `estado/transicion.py`, **junto a `SinRegistroDeEventos`**)»*.
- **Hecho:** `SinRegistroDeEventos` **no** vive en `estado/transicion.py`; se define en `src/dm_agent/nucleo/mutaciones.py:97` (`class SinRegistroDeEventos(TransicionInterrumpida)`). En `estado/transicion.py` solo viven `TransicionInterrumpida` (`:223`) y `ErrorEstadoInvalido` vive en `estado/gestor.py:74`. Verificado con `grep -rn "class SinRegistroDeEventos" src/` → única coincidencia en `nucleo/mutaciones.py:97`.
- **Impacto:** la justificación de diseño («ponerla junto a su hermana») apunta a un fichero equivocado. Agrava la coherencia de capas: `MutadorAventura` (la nueva clase) vivirá en `nucleo/mutaciones.py`, exactamente junto a `SinRegistroDeEventos`; poner la excepción-hermana en `estado/transicion.py` es una asimetría arbitraria no justificada. La colocación **funciona** (nucleo importa estado/transicion.py ya — mutaciones.py:60-65), pero la razón escrita en el spec es falsa. NON-BLOCKING.
- **Remediación:** o definir `SinConmutadorDeTransicion` en `nucleo/mutaciones.py` junto a `SinRegistroDeEventos` (coherente con la localización real de la hermana y con la familia que la lanza), o, si se prefiere `estado/transicion.py`, corregir la frase (que no afirme que está «junto a SinRegistroDeEventos»).

---

## F-6 — NON-BLOCKING — Predicados de recuento/observador que no son escalares o reproducen un comando inexistente: C-3 (`grep -c`) y C-8 (`sha2566sum`)

- **Cláusula C-3:** *«reconto: `grep -c es_transicion_legal src/` → el mismo que hoy»*. **Cláusula C-8:** *«mismo observador que R1-02 C-13(b): `find storage/campañas -type f -exec sha2566sum {} \;` antes y después … copiado aquí corregido»*.
- **Hecho C-3:** `grep -c es_transicion_legal src/` (recursivo) emite un recuento **por fichero**, no un escalar: 7 líneas en total (`estado/transicion.py` 4 —incluye import, docstring y comentario—, `esquemas/__init__.py` 2 —import y `__all__`—, `esquemas/aventura.py` 1 —la def—), con la **única llamada real** en `estado/transicion.py:811`. El predicado tal como está escrito no produce un número comparable, y el recuento no cuenta «llamadas». La parte material del criterio («el único llamador de `es_transicion_legal` sigue siendo `estado/transicion.py`») **sí es cierta** a HEAD.
- **Hecho C-8:** `sha2566sum` (con «6») no es un binario existente; `sha2566sum` falla con *command not found*. El §16 sí usa el correcto `sha256sum` (línea 1049), así que la afirmación de C-8 «copiado aquí **corregido**» es falsa: la celda de C-8 **no** corrigió el typo de R1-02, lo reprodujo.
- **Impacto:** el observador de C-8 tal cual no es ejecutable (no puede producir «idéntico antes y después»); el de C-3 no es el predicado comparable que describe. Ambos son observadores de criterios de aceptación, no rojos de TDD, y ambos son trivialmente enmendables; por eso NON-BLOCKING. Pero C-8 es un criterio de aceptación «falsable» cuyo comando literalmente no corre.
- **Remediación:** C-3 → `grep -rn es_transicion_legal src/ --include=*.py | grep -vE "def |import|__all__|#|docstring" | wc -l` o contar la llamada real (`grep -rn "es_transicion_legal(" src/... | wc -l` → 1) y decir qué se compara. C-8 → escribir `sha256sum` y borrar la frase «copiado aquí corregido» (o corregir de verdad la celda).

---

## Hallazgos no-blockers menores de citas (consolidados, verificados)

- **§7.2 — cita `_ToolFichaGuardar` en `ficha.py:145-146` para el espejo `existe_campaña`:** en esa línea `_ToolFichaGuardar` está validando args (`if not campaña_id` / `isinstance(datos_ficha, dict)`); la comprobación `existe_campaña` de `_ToolFichaGuardar` está en `ficha.py:249-250` (y en `_ToolFichaLeer:116-117`, `_ToolFichaListar:299-300`). El espejo existe, pero la línea citada es incorrecta.
- **§1.7 — «El fallback `None` de `seleccionar_tools_para_turno` (`:727`)»:** el `return None` (el fallback que significa «ofrecer todas») está en la **línea 728**; la 727 es `return frozenset()` (la selección vacía que el propio comentario distingue de `None`). Off-by-one en una cita que justifica una decisión (T-A-8).
- **§1.5 — «reparte a las **siete** familias mutantes»:** en HEAD `_crear_registro` reparte `transiciones=` a **seis** familias (ficha:142, hp_xp:144, inventario:146, condiciones:148, entidades:156, combate:160); «siete» solo es cierto *después* de añadir aventura. Descripción en presente inexacta.

---

## Verificado CORRECTO (muestreo estratificado, ≥35 citas + cifras)

Las siguientes afirmaciones del spec fueron verificadas contra el árbol real y son **ciertas**:
- §1.1 grep primitivas fuera de `estado/`: 0 resultados. §1.3: tres subclases de `AdaptadorTransicion` (`MutadorFicha:508`, `MutadorCombate:540`, `MutadorEntidad:567`), no hay `MutadorAventura`.
- §1.4 / §6: `crear_evento` → **0** ocurrencias en `estado/**`; llamadas reales en `ficha.py:156`, `hp_xp.py:214`, `condiciones.py:190`, `entidades.py:162`, `combate.py:427`, `dados.py:169`. `esquemas/evento.py:43` (`def crear_evento`). `estado/eventos.py:62` (`contiene_id`).
- §1.5: `_crear_registro` (`bucle.py:121-171`) recibe `transiciones=None`; comentario del conmutador único `bucle.py:227-249`; `disponible()` estático `ficha.py:92-93`; `_ACTOR_DM` `ficha.py:69-72`; `_error_validacion` `ficha.py:63-66`; `transiciones_de_bucle` `mutaciones.py:587`.
- §1.6: `ctx=None` productivo `bucle.py:405-408`, `:519`, `:662-664`; `esquemas_disponibles` + cache `registro.py:127-134`/`:128-129`, invalida en `registrar:98`, colisión API `registro.py:89-95`.
- §1.7: 16 conjuntos `TOOLS_*` (`:36-180`/186); `_PALABRAS_MEMORIA:274-283` (incluye «continuar» en `:281`, «próxima sesión» en `:282`); `_PALABRAS_FICHA` con «ficha» suelta `:191`; `_PATRON_ACCION_FICHA_EXPLICITA:514-518`; `_compilar_patron`/`_sin_acentos:545-548`; `coincide_ataque and not accion_ficha_explicita:736`; `seleccion |=` acumulativo `:740-760`; docstring fallback «ofrecer todas … salvo TOOLS_CONDICIONES» `:642-646`.
- §1.8 / §14 C-8: `storage/campañas` tiene 4 campañas y **0** `meta.json` (verificado).
- §5.1: `guardar_aventura` (`transicion.py:632`), rechazo `estado is not BORRADOR` (`:674-678`), `cambiar_estado_aventura` (`:705`), `es_transicion_legal` en `:811`, `_nombre_tool:1213-1219`, comentario StrEnum `:761-779`; `AUTORIZADOS_A_ESCRIBIR={"estado/gestor.py","estado/transicion.py"}` `test_auditoria_rutas_mutacion.py:142`; `REGISTROS_DE_EVENTOS_OBLIGATORIOS={"registro_eventos"}` (comentario «transiciones NO está») `:151-154`; R8 `:410-426`; ALLOWLIST sin `herramientas/` `:649-650`; GL/PERMITIDOS_GL `:706`; G-E1 `_ESCRITORES_SIN_EVENTO` `:2624,:2648`.
- §5.2/§1.4: `test_guardar_aventura_emite_…` (def `:1190`, aserto `datos=={nombre,estado:borrador}` en `:1208`); `test_cambiar_estado_emite_desde_y_hacia_…` (`:1211`, aserto `datos=={desde,hacia}` `:1225`).
- §8/§10: `campaña.py:28-30` el comentario obsoleto afirma literalmente «Sube a 2 cuando R1-03 añada el puntero a la aventura activa»; `Campaña` tiene exactamente 4 campos (`id`,`nombre`,`creado_en`,`version_schema`); `VERSION_ESQUEMA_CAMPAÑA=1`.
- §12: ADR-0009 D-3 (`:63`), D-5 (`:109-114`), Consecuencias (`:170`), frase del bump (`:70-71`) — todas las citas del spec cuadran. `docs/decisiones/` llega a 0018 con huecos 0010/0011/0012; D-1..D-8 usados en 0009, **no** existe D-9.
- §0/§13: BACKLOG `:215`; PLAN_FASES `:173`; ARQUITECTURA `:66`, `:328`, `:341`, `:378`; `esquemas/__init__.py:7` («…las de aventura en R1-03»); `condiciones.py:177-197` (`_evento`) y `:185-188` (justificación `tool`); `es_transicion_legal` = 1 llamada real. `scripts/migraciones/` no existe. `test_f441_robustez.py` = 12 tests. `# noqa: F401` preexistente en `transicion.py:55`.
- Decidibilidad C-1..C-13 / T-A-1..T-A-19 (salvo lo de F-1/F-3/F-4/F-6): cada uno tiene un árbol en el que puede estar rojo; ninguno es un «rojo que no puede existir». C-13 y el re-anclaje de C-8/T-A-15 se declaran honestamente como guardas de regresión, no rojos de TDD, en línea con la lección C-15/C-17.
- No encontré contradicción con invariantes cerrados: la spec **respeta** D-3 (cero puntero/cero bump), D-4/D-5 (bloqueo proporcional, reparación diferida a R1-05), A-6/A-7 (universo=FS, derivado), I-A-1/I-A-4/I-A-8 (consumidores no productores, cero tablas nuevas). El diseño `herramientas/aventura.py → MutadorAventura (nucleo)` replica el patrón establecido (`herramientas/ficha.py:43` ya importa `MutadorFicha` de `nucleo/mutaciones`); no choca con `AUTORIZADOS_A_ESCRIBIR` (que es para GL/escritores, no para importar un adaptador) ni con R1/R2/R3 (allowlist sí incluye `nucleo/mutaciones.py`).

## Ambigüedades que un implementador resolvería por su cuenta (para F-1, NO son hallazgos independientes pero agravan el F-1/F-4)

La spec no especifica, y §11 los aserta indirectamente: (i) el `schema` JSON y `descripcion` de cada una de las cinco tools y qué argumentos admite cada `ejecutar` (p. ej. ¿`aventura.crear` pide `nombre` y cómo deriva el `id` de la aventura?); (ii) la forma de `datos` que devuelve cada tool (¿cómo conoce el LLM cuál está activa desde `aventura.listar`?); (iii) la relación entre el `campaña_id` de argumento y `self.campaña_id` del bucle. Ninguno rompe invariantes; son decisiones que el implementador tomará espejando `ficha.py`, pero conviene escribir el `schema`/`datos` de las cinco en §5.3 antes de implementar, porque la spec se apoya en «cero lógica propia» y un `schema` mal definido es superficie de contrato no asertada.

## Working tree:
(0 líneas = árbol tracked limpio)
total (incl. untracked): 40

## Parallel-safe (fix-concurrency)
Todos los hallazgos (F-1..F-6) se remedian editando el mismo documento bajo revisión
(`doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md`); no tocan código, recursos de
runtime ni fixtures. Por tanto:
Parallel-safe: F-1,F-2,F-3,F-4,F-5,F-6 no son paralelos entre sí (todos confluyen sobre el
mismo fichero de spec); touched-resources: none para todos.

Confidence: high (las seis citas refutadas se verificaron leyendo el fichero real /
ejecutando grep sobre el árbol tracked; no se montó ninguna sonda dentro del repo).

CHANGES REQUIRED
