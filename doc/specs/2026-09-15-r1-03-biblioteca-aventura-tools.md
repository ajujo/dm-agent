# SPEC R1-03 — La biblioteca de aventuras como capa invocable (`aventura.*`)

- **Ticket:** R1-03 (BACKLOG R1), R1.3 (PLAN_FASES)
- **Depende de:** R1-02 ✅ (`8109711`), R1-01 ✅, R0-03 ✅, R0-04 ✅
- **Estado:** **v5 — CERRADO Y ENTREGADO tras VERIFY (CONFORME CON ERRATAS, 2026-09-17).**
  El código de R1-03 se implementó y se verificó en conformance review; el veredicto fue
  **CONFORME CON ERRATAS** y las erratas C-5 / I-A-8 / C-9 / firma de §6 se aplicaron a
  este documento **después**. Ver §19 para el registro completo. Rango propio de R1-03:
  `5b57df1..6258bf9`; gates finales: `1863 passed`.
- **Estado histórico (v4, se conserva):** cuatro rondas de `spec-reviewer`: las tres primeras `CHANGES REQUIRED`
  (21 hallazgos: ronda 1 F-1…F-6 + M-1…M-3 + E-1…E-4; ronda 2 F-1′…F-9′; ronda 3 F-A, F-B,
  F-C) y la cuarta devolviendo **`APPROVED FOR IMPLEMENTATION` con 0 BLOCKING y 8 NON-BLOCKING**
  (F-1…F-8 de la errata de la v4, más un noveno — F-9 — añadido por esta v4 al parsear las tablas). Los **30 hallazgos** se reprodujeron contra el árbol **antes** de
  aceptarlos y los 30 eran válidos. Cada ronda verificó además las correcciones de la
  anterior: la 3 confirmó 14 de 18; la 4 confirmó las 3 de la 3.
  **La aprobación es del `spec-reviewer` de la ronda 4, no de este documento**: el
  documento la registra con su veredicto literal y con el archivo de evidencia
  `.scratch/r1-03/spec-review-4.md`. Precedente cumplido: R1-02 se aprobó en su ronda 4 con
  residuales no bloqueantes, y aquí esos residuales están barridos y auditados.
- **HEAD de partida:** `5b57df1` (main, tracked tree limpio)
- **ADRs implicados:** ADR-0006 (mutación + evento), ADR-0008 (contenedor), **ADR-0009 D-3 y D-5 (este ticket los cierra)**

---

## Errata de la v1 — qué cambió y por qué

Las nueve refutaciones del review se reprodujeron **antes** de aceptarlas (ninguna se
incorporó de oídas); las nueve resultaron válidas. Una es del tipo que este repo ya sabe
que es bloqueante; el resto son citas y predicados.

| id | hallazgo | verificación propia | qué cambió |
|---|---|---|---|
| **F-1** | **BLOCKING** (ronda 1; reapareció como F-1′). §13.1 prometía verdes imposibles: un único fichero de tests con `import dm_agent.herramientas.aventura` a nivel de módulo da **error de colección** y mata los casos de ese banco, así que ningún «pone verdes T-A-1…4» del paso 2 ni el «pasan ya en el árbol de partida» del paso 7 podían ser ciertos a la vez. Es el defecto que R1-02 nombra N-9 («sin artefacto asignable → ningún commit verde posible») | reproducido por lectura: T-A-1 estaba escrito invocando `crear_tools_aventura`, o sea la capa del paso 4, y el rojo anunciado era un `ModuleNotFoundError` de módulo | **§11.0 nuevo: tres bancos** en vez de uno, cada uno importando solo la capa que ya existe en su paso; T-A-1 dividido en T-A-1a (herramientas) / T-A-1b (mutador); §13.1 reescrito con rojo y verde por paso y con la lista de los cinco casos que **deben** seguir rojos en el paso 4 |
| F-2 | §1.1 decía «0 ocurrencias» de `aventura` en `herramientas/` y «14 módulos» | `grep -rn "aventura" src/dm_agent/herramientas/` → **1** (`inventario.py:21`, docstring); `ls -1 .../*.py \| wc -l` → **16** | corregidos ambos números; la afirmación que sí es 0 se re-ubica en §1.3 (cero llamadores productivos de las primitivas fuera de `estado/`) |
| F-3 | §2.1 citaba `test_aventura_transicion.py:187` (línea **en blanco**) y decía «únicamente en un helper de test» | `sed -n '187p'` → vacío; el literal está en `:112`; y hay un literal de **producto**: `transicion.py:683` (`_nombre_tool(..., "aventura.crear")`) | reescrito con las líneas reales y con la distinción que importa: «el nombre está, la herramienta no» |
| F-4 | «los 19 casos» sobre una tabla de 20 filas, con T-A-20 sin paso que lo pusiera verde | contado con `awk`: 20 filas; T-A-20 no aparecía en ningún «pone verdes» | recuento corregido y **llevado a 21** al dividir T-A-1; cada caso tiene banco y paso asignados en las dos tablas de §11.0 |
| F-5 | §5.1 justificaba la excepción nueva «junto a `SinRegistroDeEventos`» situándola en `estado/transicion.py` | `grep -rn "class SinRegistroDeEventos" src/` → única ocurrencia en `nucleo/mutaciones.py:97`; en `estado/transicion.py:223` vive `TransicionInterrumpida` | **cambio de diseño adoptado**: la excepción nueva nace en `nucleo/mutaciones.py`, junto a su hermana y con su mismo padre; `estado/transicion.py` pasa a **cero ediciones** (§8, §13) |
| F-6 | C-3 usaba `grep -c es_transicion_legal src/` como si diera un escalar, y C-8 usaba `sha2566sum` | el `grep` recursivo emite recuento **por fichero** (7 líneas en 3 ficheros: 4/2/1); `which sha2566sum` → rc=1 | C-3 pasa a predicado **AST de llamadas** (1 real, `transicion.py:811`); C-8 usa `sha256sum` y se retira «copiado aquí corregido», que era falso |
| M-1 | §7.2 citaba `ficha.py:145-146` para el espejo `existe_campaña` | las comprobaciones reales están en `ficha.py:116`, `:249`, `:299` | citadas las tres, con la nota de que son **tres** llamadores del mismo `if` |
| M-2 | §1.7 citaba `:727` como el fallback `None` | `:727` es `return frozenset()`; el `return None` está en `:728` | corregido, y añadida la consecuencia no escrita del mecanismo (`agente.py:324`: `seleccionadas or None` revira a exposición total) |
| M-3 | §1.5 decía «reparte a las siete familias mutantes» | `_crear_registro` reparte `transiciones=` a **seis** familias en HEAD | «seis … y siete a partir de este ticket», con las seis líneas de cableado citadas |
| E-1 | `"que adventures"` figuraba en el vocabulario propuesto y no es una forma de nada | verificado por lectura del español y de los vocabularios del fichero | retirado de `_PALABRAS_AVENTURA`, y nombrado en §7.3 porque un vocabulario con una forma inexistente es un patrón que nunca casa |
| E-2 | **la palabra «aventura» no aparece en `seleccion_tools.py` en absoluto**, y la v1 afirmaba lo contrario | `grep -in aventura src/dm_agent/nucleo/seleccion_tools.py` → **0** ocurrencias; normalizar «próxima sesión» da «proxima sesion», que no la contiene | §1.7 reescrito: se retira la afirmación falsa y se sustituye por el hecho que sí sostiene el argumento (`"continuar"` sí está, `_PALABRAS_MEMORIA:281` → de ahí T-A-10) |
| E-3 | T-A-9 usaba un predicado de normalización inventado (`re.sub(NFKD…)`) | `_sin_acentos` (`:537-542`) es NFKD + descartar `unicodedata.combining` | el predicado del test pasa a ser el del propio `_sin_acentos`; y se corrige la consecuencia: como `_compilar_patron` normaliza **por dentro**, escribir la forma con tilde **sí funciona**, así que el caso ataca un vocabulario engañoso para quien lo lea, no un patrón muerto |
| E-4 | los `schema` JSON de las cinco tools no estaban especificados, y §11 los aserta de refilón | — | §5.3 fija propiedades, `required` y `datos` de salida de las cinco, con el motivo de **no** `slugify`-ar `nombre` → `aventura_id` |

---

## Errata de la v2 — qué cambió tras el spec-review 2

El review 2 confirmó los nueve hallazgos de la ronda 1 como corregidos y devolvió
`CHANGES REQUIRED` con **1 BLOCKING + 8 NON-BLOCKING** (F-1′ a F-9′). Reproduje los nueve contra el
árbol antes de aceptarlos; **los nueve eran válidos**. Dos son del tipo que este repo ya
tiene tipificado: F-1′ es el de ºbervere imposible en el commit» y F-6′ es el de
ºbun rojo que la mutación nombrada no produce».

| id | hallazgo | verificación propia | qué cambió |
|---|---|---|---|
| **F-1′** | **BLOCKING.** La reparación de tres bancos no conseguía lo que prometía: el HEAD de los pasos **1a, 1b, 1c, 2 y 3 es suite roja** (el banco de herramientas importa `dm_agent.herramientas.aventura`, que no existe hasta el 4, y un `ModuleNotFoundError` hace que el **proceso** salga rojo), y los HEADs de los pasos **4, 5 y 6 son rojos por diseño** porque cinco casos *deben* seguir rojos hasta el 7. §13.1 seguía prometiendo «cada paso 2-7 verde» en la misma página donde listaba esos cinco rojos | reproducido por lectura del orden + de las dos tablas de §11.0; el hecho decisivo es que «verde» es una propiedad del proceso `pytest`, no del test mirado | §13.1 reescrito con el encabezado «Verificación por commit»: **ningún paso 1a-6 deja verde la suite; el primer HEAD verde es el del paso 7**, y se elige **explícitamente** entre los dos caminos que el repo ya usa (un solo commit verde con rojos archivados, precedente R1-02 / histórico con nota de intermediario por commit, precedente R1-01 + §4.1). §11.0 re-rotulado como **proceso vs banco**, y se retira el principio falso «cada banco importa solo capas que ya existen» |
| F-2′ | El banco de herramientas decía **16** casos y son **15**; con 16 la suma por bancos daba **22** contra el «21» que el propio documento proclamaba | contado sobre la enumeración: 1 + 6 + 8 = **15**; y el propio paso 4 lo confirma (10 verdes + 5 rojos = 15) | las dos cifras corregidas, y el recuento se escribe ahora en **las dos formas** (por ids: 1+1+18+1 = 21; por banco: 4+2+15 = 21) para que la inconsistencia sea visible si vuelve |
| F-3′ | «los **dieciséis** vocabularios» es falso: hay **14** vocabularios `_PALABRAS_*`, **16** conjuntos `TOOLS_*` y **16** ramas acumulativas con acumulación sobre `seleccion`; el propio documento usaba 16 y 14 para estructuras distintas | `grep -cE` con el patrón de definiciones de `_PALABRAS_*` → **14**; con el patrón de conjuntos `TOOLS_*` → **16**; `grep -oE` con el patrón `seleccion` + barra-vertical + `TOOLS_[A-Z_]+` → **16** (16 conjuntos distintos) y AST → **16** `AugAssign` | **la v2 corrigió el 16 de los vocabularios pero escribió 15 ramas, y el comando que ofreció como prueba no podía dar 15**: en BRE la barra invertida antes de la barra vertical es **alternancia** (`seleccion` **o** `=`) y devuelve **104**. Ver F-A y §1.7, donde quedan la cifra y la lección del comando no verificable |
| F-4′ | La cuenta de ficheros modificados aparecía como **14** (cabecera), **13** (tabla) y **11** (§17) | contadas las filas de la tabla: **13**, con una sola fila `ARQUITECTURA.md` que tiene dos sub-ediciones | unificada a **13** en los tres sitios |
| F-5′ | §15 decía «**11 frases** en contexto» y `_PALABRAS_AVENTURA` tiene **13** elementos | contado sobre la lista de §7.3: 13 | «13 frases» |
| F-6′ | **T-A-20 no era ejecutable**: invocaba `id=` cuando las firmas de §6 (`*, tool=None`) no lo admiten, y su «rojo demostrado» mutaba `reparar`, que el caso no invoca — o sea la mutación nombrada no lo ponía roja | leído §6 contra §11: firma sin `id`; y `reparar` vive en `estado/transicion.py`, que T-A-20 no ejercita | los constructores pasan a `*, id=None, tool=None` (es el parámetro que la reparación por dedupe necesita); el negro se re-ancla a la única mutación con dientes (**`id=` ignorado**); el dedupe de `reparar` se registra en C-4 como guarda heredada de R1-02, no como rojo de este ticket |
| F-7′ | Seis citas **nuevas** de la v2 desviadas, varias sosteniendo decisiones: `agente.py:324`→**:322**; la cita textual «Dos conmutadores distintos…» atribuida a `bucle.py:227-249` cuando está en **`:137-138`**; `_gate_log` en «`:233-246`»/`244-246» cuando está en **`:227-242`** (el check en `:240-242`); la comilla «Sin conmutador se aplica el mismo contrato…» en «`:283-303`» cuando está en **`:255-266`**; la aguja `http_client` en «`:198/:208/:186`» cuando es **`:188/:209/:213`**; la nota `ruta_relativa` en «`:174-175`» cuando es **`ficha.py:172-173`** | cada una verificada con `sed -n` sobre el árbol real; en los seis casos el **hecho material** citado es cierto y la línea no | las seis recolocadas. El patrón (varias desviaciones en citas recién reescritas) se nombra aquí para que el plan no vuelva a citar de memoria tras un reindexado |
| F-8′ | §12 afirmaba «`docs/decisiones/` llega a 0018 pero **0009…0012 están libres**» — falso: **0009 existe** y es el ADR que el propio ticket edita; y se contradecía con §13, que sí daba 0010/0011/0012 | listado real: 0001-0009, 0013, 0017, 0018 | corregido en los dos sitios, con el conteo explícito |
| F-9′ | §5.3 fijaba la clave `ilegibles` para `aventura.listar`, pero §15 y el negro de T-A-16 hablaban de `avisos`: un negro que nombra una clave que el contrato no define | `herramientas/base.py:19-25`: `ResultadoHerramienta` tiene **cinco** campos y `avisos` **existe** como campo de éxito no bloqueante, con precedente real en cuatro familias (`combate.py:1126-1240`, `hp_xp.py:318/:754`, `escena.py:477/:495/:569`, `exploracion.py:970/:1025`) | **unificado a `avisos`** (el campo del dataclass), no a `ilegibles`: es el sitio que el repo ya usa para «pasó, y además…». `datos` de `listar` queda como `{"aventuras": [...], "activa": <id \| null>}` y la denuncia va en `avisos`. §5.3, §15 y T-A-16 actualizados |
| M-10 | Los dos puntos de ambigüedad que el review 2 listó como «lo resolvería el implementador» — (i) el `descripcion` de cada tool, (ii) dónde vive el helper de campaña — queda **cerrado** en el documento: §5.4 fija el helper en la base de la familia y no en el adaptador, con el motivo de capas | — | §5.4 nuevo |

**La lección de la ronda 2, en una línea:** la v2 arregló el rojo **del test** y creyó
haber arreglado el rojo **del commit**. «Verde» es una propiedad del proceso `pytest`, y
eso no se repara reordenando bancos: se repara **eligiendo cómo se integra** y
escribiéndolo.

---

## Errata de la v3 — qué cambió tras el spec-review 3

La ronda 3 confirmó **14 de las 18** correcciones de la v2 como efectivamente aplicadas en
el cuerpo (F-1′ núcleo, F-2′, F-4′…F-9′, C-2, C-3, C-8, E-2, M-2, M-3) y devolvió
`CHANGES REQUIRED` con **1 BLOCKING + 2 NON-BLOCKING**. Reproduje los tres contra el árbol;
**los tres eran válidos**, y los tres son recuentos o autoafirmaciones de esta propia
cadena de revisiones — que es el punto ciego predecible de una spec corregida dos veces.

| id | hallazgo | verificación propia | qué cambió |
|---|---|---|---|
| **F-B** | **BLOCKING.** La errata de F-1′ autoafirmaba «se retira el principio falso «cada banco importa solo capas que ya existentes»», y **no se retiró**: §11.0 lo conservaba re-anchado («cada import apunta a una capa que **ya existe** en el paso en que el banco entra en el árbol»), en contradicción textual con la segunda tabla de la misma sección («este banco **sí** importa un módulo inexistente») | leído §11.0 entero: las dos frases están a ~50 líneas de distancia en la misma sección; el banco de herramientas entra en 1a e importa un módulo que no existe hasta el 4 | §11.0 reescrito: se afirma solo lo que es cierto por banco (los de mutador y esquemas sí apuntan a capas existentes en su paso de entrada; **el de herramientas no**, y eso es lo que TDD pide y lo que hace rojo el proceso de 1a a 3), con la referencia a la nota «proceso vs banco» y a la verificación por commit de §13.1 |
| F-A | El recuento de ramas que la **v2 introdujo al corregir** F-3′ era **15** y es **16**; y el comando que la v2 ofrecía como prueba, `grep -c` con el patrón `seleccion` seguido de barra-invertida y barra-vertical, en BRE lee esa barra invertida como **alternancia** (`seleccion` **o** `=`) y devuelve **104**. Los vecinos 14 (`_PALABRAS_*`) y 16 (`TOOLS_*`) sí casaban | `grep -oE` con el patrón `seleccion` + barra-vertical + `TOOLS_[A-Z_]+` → **16** (16 conjuntos distintos, uno por rama); AST → **16** `AugAssign` sobre `seleccion` en `:739`, `:749`…`:774`, `:783`…`:789` | **la v2 corrigió el 16 de los vocabularios pero escribió 15 ramas, y el comando que ofreció como prueba no podía dar 15: en BRE la barra invertida antes de la barra vertical es alternancia, y da 104**. Misma enfermedad que el F-6 de la ronda 1, traída por la corrección de otro recuento. Ver §1.7, donde queda la cifra y el comando literal. **Y la v3 añadió aquí un sub-comando roto propio**, que la ronda 4 cazó: ofreció `grep -cF` con la barra invertida escapada, y eso da **0** porque con `-F` la barra invertida es literal; la forma que da 16 es `grep -cF` con el patrón sin escapar |
| F-C | §13 decía «Contado, no supuesto: **13** entradas de ADR» | `ls docs/decisiones/` filtrado por nombre que empieza por cero → **12** (0001-0009, 0013, 0017, 0018); recuento total del directorio → **22** = 12 ADR + 9 `D-VISION-*` + `README.md` | corregido a **12**, con los tres conteños explícitos. Hierro particular: la frase presumía de estar contada y no lo estaba |

**La lección de la ronda 3, en una línea:** en una spec que se corrige a sí misma, el
riesgo no está en los hallazgos que llegan de fuera sino en **las correcciones**, que
entran como cifras nuevas sin medir. Tres de tres hallazgos de esta ronda eran números
puestos por la ronda 2 al reparar números de la ronda 1.

---

## Errata de la v4 — qué cambió tras el spec-review 4

La ronda 4 verificó las tres correcciones de la v3 como **aplicadas** y devolvió
**`APPROVED FOR IMPLEMENTATION` con 0 BLOCKING + 8 NON-BLOCKING** — la primera ronda de
este ticket que no bloquea, y la que la precedente del repo sitúa como la de aprobación
(R1-02 se aprobó igualmente en su ronda 4). **Añadí un noveno hallazgo propio** al auditar
las tablas con conteo de separadores (§14 C-9, F-9 abajo). Reproduje los nueve; **los nueve
eran válidos**. La forma del residualeo es la misma clase de defecto en las
cuatro rondas (recuentos, anclas de una línea, estructura de tabla), que es lo que una v4
barre y no algo que deba decidir una persona: ninguna de las 30 observaciones toca las
cinco tools, el diseño de `MutadorAventura`, «seleccionar» = `→ ACTIVA`, los 21 casos
T-A ni los criterios C-1…C-13.

| id | hallazgo | verificación propia | qué cambió |
|---|---|---|---|
| F-1 | La **celda de evidencia** de la errata F-3′ ofrecía `grep -cE "^_PALABRAS_[A-Z_]+ = \{\{"` (doble llave escapada) → **0**, no 14 | el fichero escribe `= {`; con una llave el mismo comando da **14** | comando corregido; es la tercera vez que este documento se tropieza con el mismo defecto **dentro de una celda que denuncia ese defecto** |
| F-2 | La **celda de evidencia** de la errata F-A ofrecía `grep -cF` con la barra invertida escapada → **0**, no 16 | con `-F` la barra invertida es literal; el patrón sin escapar da **16** | corregido, con la nota del porqué |
| F-3 | La fila **T-A-20** de la tabla de §11 tenía **5 celdas** contra una cabecera de 3, y la quinta era el **rojo desautorizado** que F-6′ había retirado («quitar el `id` del lote al reconstruirlo en `reparar`») | `awk` de recuento de pipes por fila: todas las filas de §11 dan 4, T-A-20 da 5 | residuo eliminado; la fila deja **una sola** columna `rojo` con el negro correcto (`id=` ignorado) |
| F-4 | El negro de **T-A-16** decía «suprimir el `avisos` de `datos`», localización que la corrección F-9′ ya había movido al campo `avisos` del `ResultadoHerramienta` | §5.3 fija `datos == {"aventuras","activa"}` y la denuncia en `avisos`; y «las cuatro salidas del esquema v1» no es una frase del doc de esquema, que habla de **dos salidas** de lectura | negro reescrito con la localización real del contrato |
| F-5 | §1.8 listaba cuatro campañas bajo el encabezado «ejecutado contra el árbol, no recordado», y **tres de los cuatro nombres no existen** en `storage/campañas/` | `ls storage/campañas/` real da `campana_bench_a campana_demo campana_qa_turno campana_tyr`; y `storage/` está **gitignorado**, así que ningún `git archive` puede reproducir la lista | re-etiquetado: lo que el encabezado puede garantizar es el **invariante** (cuatro campañas, ninguna con `meta.json` ni `aventuras/`), no nombres de un directorio que no está en el repo. Lista regenerada con el `ls` real y la advertencia de que es mutable |
| F-6 | §1.1 anclaba «R1-02 declaró el agujero como suyo» a `aventura-ciclo-vida.md:187-192` en un ADR de **188** líneas, rango que cae en *Coste* (concurrencia) y no en *Consecuencias*, y contradecía a §0 del propio documento (que sí cita `:170`) | `wc -l` → 188; el hecho está en `:168-170` | reapuntado a `:168-170` con la nota de la contradicción interna |
| F-7 | El comentario de `campaña.py` aparecía como `:28-29` (título de §10 y §8) y como `:28-30` (tabla de §13) para el mismo objeto; `:28-29` deja fuera la línea «(AGENTS.md §10).» | `sed -n '26,32p'`: el bloque `#:` ocupa **28-30** y el valor está en `:31` | unificado a **`:28-30`** en los tres sitios |
| F-8 | Dos anclas de una línea: el docstring de `cambiar_estado_aventura` citado como `:726-731` cuando la línea citada es `:732`; y `return escrita` citado como `:840` cuando es `:841` (la lectura `:835` sí casaba) | `sed -n` sobre `estado/transicion.py` | las dos recolocadas |
| F-9 | La fila **C-9** de la tabla de §14 tenía **6** separadores contra una cabecera de 3: escribía el pipeline de verificación con barras verticales **sin escapar** dentro de la celda, así que Markdown partía por la mitad el único criterio de subprocesos | recuento de separadores por fila: todas las filas de §14 dan 4, C-9 daba 6 | reescrito **sin** barras dentro de la celda, con la forma canónica delegada al plan. **Cazado por conteo de separadores, no por lectura**: tres rondas de review leyeron la fila sin ver que estaba rota — la lección es que un documento que se autocorrige también hay que **parsearlo** |

**La lección de la ronda 4, en una línea:** cuando un documento se autocorrige tres veces,
los nueve defectos restantes ya no están en el diseño sino en **la evidencia del
documento**: tres comandos que no reproducen su propia cifra, dos rangos de línea
desviados, una fila de tabla que resucitaba un rojo desautorizado, una lista de un
directorio gitignorado presentada como «ejecutada» y una fila de criterio partida en dos
por una barra vertical sin escapar. Nada de eso es una decisión; todo es lo que la v4
barre.

**Y una lección de método que añade esta v4:** los nueve no se encontraron leyendo. Se
encontraron **ejecutando los comandos y contando separadores**. Un documento que se
corrige a sí mismo tres veces deja de ser auditable por lectura. desde la ronda 4,
verificar este documento es un script, no una relectura.

---

## 0. Alcance canónico demostrado

Fuentes, en el orden de autoridad de `docs/BACKLOG.md:1-4` (`VISION.md` → `D-VISION-*` →
`GLOSARIO.md`; `PLAN_FASES`/`BACKLOG` como derivados operativos):

| Fuente | Qué dice de R1-03 |
|---|---|
| `docs/BACKLOG.md:215` | **R1-03 — Biblioteca de aventuras** · aceptación «Crear/listar/seleccionar/pausar/archivar» · dep. R1-02 · AUTO · P0 |
| `docs/PLAN_FASES.md:173` (R1.3) | «**R1.3 [AUTO]** Biblioteca: crear, listar, seleccionar, pausar y archivar.» |
| `docs/ARQUITECTURA.md:328` | toolset `campaña`/`aventura` — estado «Implementado (R1-01/R1-02)», objetivo v1 «**Biblioteca (tools)** y checkpoints» |
| `docs/ARQUITECTURA.md:378` | «**Ninguna herramienta escribe estado por su cuenta.** Todas pasan por…» |
| `doc/specs/2026-09-14-r1-02-…:172` | R1-03 = «el **toolset** `aventura.*` (las cinco como **tools** invocables por el LLM)» |
| `doc/specs/2026-09-14-r1-02-…:184-185` | «**Lo que R1-03 no debe hacer** (va al ADR): duplicar la lógica; sus tools auditan y envuelven las primitivas.» |
| `doc/specs/2026-09-14-r1-02-…:191-192` | «El ticket no significa «el jugador puede elegir aventura»: eso es R1-03.» |
| `docs/decisiones/0009-aventura-ciclo-vida.md:170` (Consecuencias) | «**Ninguna tool `aventura.*` existe en este ticket** (C-15). Las primitivas (…). Son materia para las cinco tools de R1-03, que deben **auditar y envolverlas, no duplicarlas**.» |
| `docs/decisiones/0009:113` (D-5) | La operación de reparación/limpieza de una meta podrida «va a **R1-03** … **o** a **R1-05** con el checkpoint» |
| `docs/decisiones/D-VISION-03` | «Biblioteca de aventuras persistida **por campaña**, elegible al arrancar.» |
| `docs/DECISIONES_ABIERTAS.md` | solo abre H1–H8 (gates R2–R9): **nada humano bloquea R1-03** |

### 0.1 Las cinco operaciones, y la que no es un estado

La aceptación nombra cinco verbos. Cuatro son transiciones del ciclo de ADR-0009 y uno no:

| verbo | qué es | primitiva de R1-02 |
|---|---|---|
| crear | nacer en `borrador` | `GestorTransiciones.guardar_aventura` |
| listar | lectura del universo | `GestorEstado.listar_aventuras` (+ `aventuras_ilegibles`) |
| **seleccionar** | **arista `→ ACTIVA`** | `GestorTransiciones.cambiar_estado_aventura(…, ACTIVA, …)` |
| pausar | arista `ACTIVA → PAUSADA` |同上 |
| archivar | arista `→ ARCHIVADA` (terminal) |同上 |

**«seleccionar» no es un séptimo estado ni un puntero.** Es el nombre del verbo de
usuario para la arista `generada → activa` (y, con el mismo mecanismo, `pausada →
activa`). Un problema que este documento se ve obligado a resolver explícitamente
porque R1-02 lo deja cerrado: R1-02 **prohíbe nacer jugado** —
`guardar_aventura` rechaza `estado is not BORRADOR` con `TransicionInterrumpida`
(`estado/transicion.py:673-678`, y el rechazo está fixado por tests)—, así que
`aventura.crear` **no puede** entregar una aventura activa. La aceptación de BACKLOG
dice «crear/seleccionar» como dos verbos, y esa es exactamente la razón por la que son
dos: crear abre el registro en `borrador`, seleccionar lo lleva a `activa`. Ver §5.2.

### 0.2 Frontera con las subfases hermanas

| Ticket | Entrega | Qué **no** es de R1-03 |
|---|---|---|
| R1-01 ✅ | contenedor `Campaña` versionado, vía única de `meta.json` | puntero a campaña |
| R1-02 ✅ | esquema `Aventura` + ciclo de 11 aristas + `aventuras/<aid>/meta.json` con un solo escritor | ninguna tool (`aventura.*` es R1-03), ninguna llamada productiva a `guardar_aventura`/`cambiar_estado_aventura` |
| **R1-03** | **las cinco tools `aventura.*` invocables por el LLM**, su registro, su exposición por turno | ver §0.3 |
| R1-04 | selector persistente de **campaña**; `campaña_activa` deja de ser mecanismo principal | menú/flujo interactivo al arrancar, cambiar `campaña_id`, `--campaña` |
| R1-05 | checkpoint/autosave coherente | `checkpoint.json`; **la reparación de una meta de aventura ilegible (decisión humana, §0.4)** |
| R1-06 | reanudar último checkpoint + migrar storage real con backup | registrar las 4 campañas reales |

### 0.3 Explícitamente fuera de alcance (decisiones humanas aplicadas)

1. **Ningún campo nuevo en `Campaña`.** Ni `aventura_activa_id`, ni índice, ni
   `aventuras/activo.json`, ni caché equivalente. La aventura activa **se deriva** de
   `aventuras/*/meta.json` (ADR-0009 D-3). Por tanto: **cero** bump de
   `VERSION_ESQUEMA_CAMPAÑA`, **cero** `Campaña` v2, **cero** `scripts/migraciones/`,
   **cero** toque de las cuatro campañas reales de `storage/`.
2. **Ninguna primitiva de reparación/limpieza de una meta ilegible.** Decisión humana
   P2: se difiere a **R1-05**, donde el checkpoint/recovery da el contexto para
   definirla. Consecuencias operative: R1-03 **no** añade escritores de
   `aventuras/*/meta.json`, **no** reabre `_ESCRITORES_SIN_EVENTO` ni G-E1 ni G-L por
   ese motivo, y `aventura.archivar` significa **solo** la transición legal a
   `ARCHIVADA` sobre una aventura **legible**. El ADR-0009 D-5 se actualiza para
   eliminar la disyuntiva R1-03/R1-05 (§12).
3. **Ninguna UX de selección al arrancar** (decisión humana P4). R1-03 entrega la capa
   tool/API: tools invocables por el LLM, registro en `RegistroHerramientas`, e
   integración con la selección/exposición de tools conforme a la arquitectura
   existente. **Excluye**: menú/UI/CLI para elegir aventura, selector persistente de
   campaña, cambio de `campaña_activa`, cualquier flujo interactivo de arranque. La
   aceptación «seleccionar» significa: **el LLM puede invocar `aventura.seleccionar`**.
   D-VISION-03 («elegible al arrancar») es R1-04/R9, no autorización para inventar UX.
4. **Nada de autoría de aventura** (guión, `guion.md`, `guion_estructurado.json`,
   versiones, pipeline de §7.1 de ARQUITECTURA): es **R5** (`docs/ARQUITECTURA.md:341`
   «crear aventura (R5)»). R1-03 crea el **registro** (`meta.json`), no el contenido.
   El campo `nombre` es el título del episodio, no un guión.
5. **Ninguna llamada a un LLM.** Las cinco tools son deterministas; la única llamada
   nueva a un modelo en el bucle sería exponer la tool al turno (§7), que ya existe.
6. **Ninguna skill nueva.** Ningún paso de este plan toca `skills/` ni
   `CargadorSkills`; una afirmación sobre skills no tendría violación posible (lección
   C-15 de R1-02, que retiró la mitad de su propio criterio por exactamente esto).
7. **Ningún bloqueo de concurrencia.** Un proceso por campaña (R0-03 R-4, ADR-0009
   Coste). Dos procesos pueden seguir activando dos aventuras; el coste se nombra, no
   se resuelve aquí.

### 0.4 Lo que el título de este documento promete y no promete

Promete: la capa invocable, con sus guardas, sus eventos, su exposición al router y su
prueba de que cada guarda tiene un rojo.

No promete: que el jugador «elija aventura». El verbo de D-VISION-03 necesita el
selector de campaña (R1-04) y la interfaz (R9). Decirlo aquí con la palabra
«biblioteca» sería la afirmación sin rojo que C-17 prohíbe.

---

## 1. Estado actual probado

Todo lo de esta sección es **ejecutado contra el árbol en `5b57df1`**, no recordado.

### 1.1 R1-02 ya entrega la materia; no tiene ni un llamador productivo

```
$ grep -rn "guardar_aventura\|cambiar_estado_aventura" src/ --include=*.py | grep -v "^src/dm_agent/estado/"
(sin resultados)
```

```
$ grep -rn "aventura" src/dm_agent/herramientas/ --include=*.py
src/dm_agent/herramientas/inventario.py:21:(objetos de aventura, llaves, pociones, armas…). NO hay peso/carga, oro/economía,
```

**Una** ocurrencia, y es un docstring de `inventario.py` describiendo el contenido de un
inventario: el toolset `aventura.*` no existe. Contado tal cual, el comando da **1**, no
0 —escribir «0 ocurrencias» habría sido el mismo defecto de predicado que R1-02 corrigió
en C-7/C-13/C-14 (un criterio que ejecutado no da el número que promete). Más abajo
(§1.3) la afirmación que sí importa y que sí es 0: ningún llamador productivo de
`guardar_aventura`/`cambiar_estado_aventura` fuera de `estado/`.

`src/dm_agent/herramientas/` contiene **16** módulos `.py` (`ls -1
src/dm_agent/herramientas/*.py | wc -l` → 16), y ninguno es de aventura; la lista:
`base.py combate.py condiciones.py consecuencia.py dados.py entidades.py escena.py
exploracion.py ficha.py hp_xp.py __init__.py inventario.py narrativa.py registro.py
resumen.py sesion.py`.

Es decir: **el agujero de R1-03 es exactamente la capa de invocación**, y R1-02 lo
declaró como suyo (`aventura-ciclo-vida.md:168-170`, ADR-0009 Consecuencias; **corrección de la v3**, que citó `:187-192`, rango que en un ADR de 188 líneas cae en la sección *Coste* —concurrencia— y no en *Consecuencias*, y que además contradecía a la propia §0 de este documento, donde el mismo hecho está bien anclado a `:170`).

### 1.2 Las primitivas, con sus contratos reales

| primitiva | firma实测 | qué rechaza |
|---|---|---|
| `GestorTransiciones.guardar_aventura(aventura, eventos, *, tool=None)` (`estado/transicion.py:632`) | devuelve `Aventura` releída | lote vacío (`ValueError` de `_preparar`), `id` divergente, meta ya existente, `estado is not BORRADOR`, texto inválido |
| `GestorTransiciones.cambiar_estado_aventura(campaña_id, aventura_id, estado_nuevo, eventos, *, tool=None)` (`:705`) | devuelve `Aventura` releída | aventura ausente (`TransicionInterrumpida`), ilegible (`ErrorEstadoInvalido` **se propaga**), `estado_nuevo` que no es estado, segunda `activa`, meta ilegible que aún puede afirmar `activa` (paso 2b), arista ilegal |
| `GestorEstado.listar_aventuras(campaña_id)` (`estado/gestor.py:394`) | `list[Aventura]`, glob ordenado, **descarta ilegibles** | nada (una campaña inexistente → `[]`) |
| `GestorEstado.aventuras_ilegibles(campaña_id)` (`:416`) | `list[Path]` | — |
| `GestorEstado.cargar_aventura(cid, aid)` (`:361`) | `Aventura \| None`; `None` = ausencia | id/campaña_id que no casa con el directorio → `ErrorEstadoInvalido` |
| `GestorEstado.estado_en_crudo_aventura(ruta)` (`:437`) | `str \| None` pre-esquema | — |
| `GestorEstado.escribir_meta_aventura_por_texto(cid, aid, texto)` (`:327`) | único escritor | **no es para tools**: es el escritor sin evento; llamarlo desde `herramientas/` es marca G-L (§9) |

### 1.3 El adaptador que las tools deben usar, y su hueco

`src/dm_agent/nucleo/mutaciones.py` define `AdaptadorTransicion` (`:190`) y **tres**
subclases (`grep -n "^class Mutador" src/dm_agent/nucleo/mutaciones.py`, medido):

```
508:class MutadorFicha(AdaptadorTransicion):
540:class MutadorCombate(AdaptadorTransicion):
567:class MutadorEntidad(AdaptadorTransicion):
```

**No hay `MutadorAventura`.** R1-02 entregó la transición pero no el adaptador, porque
no tenía tools que lo necesitaran. Consecuencia medida: las primitivas de aventura hoy
solo son llamables desde `estado/transicion.py` (o desde un test, que es lo que hacen
los 3 bancos de R1-02). No hay ningún camino por el que una tool llegue a ellas
respetando la política del repo. **R1-03 tiene que añadir el adaptador**, y ese es el
sitio donde la política «la tool no escribe, pide» se hace cumplir por tipo (§5.1).

Lo que el adaptador aporta, en sus propias palabras (`mutaciones.py:190-196`): *«Cómo
escribe una tool: con conmutador si lo hay, con su writer si no»*, y su `transiciones`
es `None` **a propósito** cuando quien cablea no pasó conmutador (`:255-266`), con este
contrato: *«Sin conmutador se aplica el mismo contrato (escribir estado, appender con
dedupe por `id`, en ese orden) pero sin pendiente»*.

Aquí hay una decisión de diseño obligada y se toma en §5.1: **para la aventura el
camino sin conmutador no existe.** `AdaptadorTransicion` no tiene un `_directo_aventura`
y no se le añade uno, porque el único «escalón» que sabe escribir `aventuras/*/meta.json`
es `escribir_meta_aventura_por_texto`, y llamarlo desde fuera de `estado/` es
exactamente la marca G-L que la auditoría busca (§9). Las tools de aventura son las
primeras cuya viabilidad **exige** el conmutador, y eso hace que el gate existente
`_gate_log` (`:227-242`) se quede corto: mira `registro_eventos`, no `transiciones`
(§9.3).

### 1.4 Cómo se construye hoy el evento de aventura (convención, no fábrica)

`GestorTransiciones` **no fabrica eventos**; los recibe. La convención está fijada por
dos tests de R1-02 y sus helpers (`tests/test_aventura_transicion.py:184-199`):

```python
crear_evento("aventura_creada",          actor="dm", datos={"nombre": …, "estado": …})
crear_evento("aventura_estado_cambiado", actor="dm", datos={"desde": …, "hacia": …})
```

Fijado por `test_guardar_aventura_emite_el_evento_con_nombre_y_estado_inicial`
(`:1196-1211`: `datos == {"nombre": …, "estado": "borrador"}`) y
`test_cambiar_estado_emite_desde_y_hacia_como_datos` (`:1217-1226`: `datos == {"desde":
…, "hacia": …}`, **«y nada más»**). El tipo `aventura_estado_cambiado` y su payload son
del **llamador**; el mutador lo dice en su propio docstring (`transicion.py:726-733`, con la frase citada en `:732`):
*«inventarlos aquí sería una segunda fábrica de hechos»*. **Y está medido, no inferido:**
`grep -rn "crear_evento" src/` da 0 ocurrencias en `src/dm_agent/estado/**` y todas las
llamadas reales viven en `src/dm_agent/herramientas/**` (`ficha.py:156`, `hp_xp.py:214`,
`condiciones.py:190`, `entidades.py:162`, `combate.py:427`, `dados.py:169`). O sea: la
capa que construye eventos **ya es la capa tool** en todo el repo; el conmutador las
recibe. R1-03 no inventa un patrón al poner ahí la fábrica de la aventura: aplica el
que el repo usa desde F3.

**Consecuencia para R1-03:** la fábrica de eventos pasa a ser responsabilidad de la
capa tool. Si cada tool reimplementa el `crear_evento(...)` a mano, el repo tiene tres
sitios (2 bancos de test + 5 tools) que se supone que casan y ningún `==` que los case.
§6 fija la convención en **un** sitio y §11 la aserta.

### 1.5 Dónde se cablean las tools y con qué forma

`_crear_registro` (`nucleo/bucle.py:121-171`) construye el `RegistroHerramientas` y
recibe `transiciones: GestorTransiciones | None = None`, que reparte a las **seis**
familias mutantes que hay en HEAD (ficha, hp_xp, inventario, condiciones, entidades,
combate: `bucle.py:142, 144, 146, 148, 156, 160`) y a las **siete** que hay a partir de
este ticket. Se le pasa **el mismo objeto** que el bucle usa para `reparar`
(`bucle.py:137-138`, comentario explícito: *«Dos conmutadores distintos (uno para el
gestor, otro para las tools) escribirían pendientes que el otro no sabe recuperar»*).

Las factories mutantes comparten esta forma (`grep -n "^def crear_tools"`, medido):

```python
def crear_tools_ficha(gestor, registro_eventos, transiciones=None) -> list[Any]   # ficha.py:306
def crear_tools_condiciones(gestor, registro_eventos, transiciones=None)          # condiciones.py:414
def crear_tools_entidades(entidades_narrativas, registro_eventos, transiciones=None)
def crear_tools_combate(combate, registro_eventos, gestor, transiciones=None)
```

Y las tools mutantes comparten esta base (`herramientas/ficha.py:75-93`):

```python
class _ToolFichaBase:
    requiere: list[str] = []
    modifica: list[str] = []
    def __init__(self, gestor, registro_eventos, transiciones=None):
        self._mutar = MutadorFicha(gestor, registro_eventos, transiciones=transiciones)
    def disponible(self, ctx) -> tuple[bool, str]: return True, ""
```

### 1.6 Tres hechos que condicionan el diseño y que son fáciles de pasar por alto

**(a) `disponible(ctx)` se llama con `ctx=None` en el camino productivo.** Medido:
`nucleo/bucle.py:405-408`, `:519`, `:662-664` pasan `ctx=None`;
`RegistroHerramientas.esquemas_disponibles(ctx)` (`herramientas/registro.py:127-134`)
llama `h.disponible(ctx)` y descarta lo que devuelva `False`. Por tanto un
`disponible()` que devolviera `False, "…"`, cuando `ctx is None` **escondería las cinco
tools del LLM para siempre en producción**, y ese fallo es silencioso: no hay error, no
hay test que lo vea si los tests siempre pasan un `ctx` sintético. §7.1 lo convierte en
un criterio con rojo.

**(b) `esquemas_disponibles` cachea.** `registro.py:128-129`: `if self._esquemas_cache
is not None: return self._esquemas_cache`, invalidado solo en `registrar` (`:98`). Un
`disponible()` que dependa del estado del mundo no se reevalúa. §7.1 decisión: el
`disponible()` de estas tools es **estático**.

**(c) `crear_campaña_si_no_existe` crea `fichas/`, no `aventuras/`.** `gestor.py:261-264`.
Y `escribir_meta_aventura_por_texto` sí hace `destino.parent.mkdir(parents=True,
exist_ok=True)` (`:355`), de modo que la **creación** de la aventura abre su directorio.
Esto importa para `aventura.crear`: la campaña **puede no tener `fichas/`** y la
creación debe funcionar igualmente — pero no debe poder inventarse una campaña (§7.2).

### 1.7 La exposición por turno, medida

`nucleo/seleccion_tools.py`: 16 conjuntos `TOOLS_*` (`:36-186`) y un patrón por
categoría. Dos cosas de ahí son decisivas:

- El fallback `None` de `seleccionar_tools_para_turno` está en `:728` (`return None`);
  la línea de encima, `:727`, es `return frozenset()`, y **son dos cosas distintas que el
  propio fichero se ocupa de distinguir en su comentario** («selección vacía (no `None`):
  el agente no debe convertirlo en exposición total de tools»). Confundirlas en una cita
  sería citar la rama que **no** expone nada justo en el argumento de T-A-8, que es el
  caso que depende de que `None` sí exponga todas. `AgenteDM` lo aplica **salvo**
  `TOOLS_CONDICIONES` (docstring `:642-646`), y esa es la razón por la que las cinco
  tools de aventura son alcanzables con el fallback: **no** están en
  `TOOLS_CONDICIONES` (§7.3, T-A-8).
- **El vocabulario de aventura está ausente del fichero, y eso lo hace terreno vírgen.**
  Medido: `grep -in aventura src/dm_agent/nucleo/seleccion_tools.py` → **0
  ocurrencias**, ni en `_PALABRAS_MEMORIA` (`:274-283`) ni en `_PALABRAS_DESCANSO`
  (`:362-373`) ni en ninguno de los **catorce** vocabularios `_PALABRAS_*`.
  (Contado, y **no** con el comando que la v2 citaba: `grep -oE "seleccion \|=
  TOOLS_[A-Z_]+"` → **16**, cada uno a un `TOOLS_*` **distinto** (los 16), y contrastado por
  AST: 16 nodos `AugAssign` sobre el nombre `seleccion`, en `:739`, `:749`…`:774` y
  `:783`…`:789`. Tres cifras para tres estructuras distintas: **14** vocabularios
  `_PALABRAS_*`, **16** conjuntos `TOOLS_*`, **16** ramas acumulativas. Las dos primeras
  casaban ya en la v2; la tercera no.
  **Este recuento lo escribió mal la v2, y hay que decir cómo** porque la corrección
  reproducía el defecto que pretendía cerrar: afirmó **15** ramas y ofreció como prueba
  `grep -c "seleccion \|="`, que en BRE lee `\|` como **alternancia** (`seleccion` **o** `=`) y
  devuelve **104**, no 15. Es la misma enfermedad del F-6 de la ronda 1 — un predicado de
  recuento que no reproduce su propia cifra — introducida por la corrección de otro recuento,
  y es la razón por la que toda cifra de §1 lleva ahora el comando **literal** que la produce.
  La v1 había usado «dieciséis» para los vocabularios y «catorce» para las ramas.)
  **Corrección de la v1**,
  que afirmaba lo contrario en esta misma sección («la palabra «aventura» ya aparece en
  `_PALABRAS_MEMORIA`»): era falso, y el paréntesis que lo acompañaba (`"próxima
  sesion"`, `_sin_acentos` mediante) tampoco lo sostenía: normalizar «próxima sesión» da
  «proxima sesion», que no contiene «aventura».

  **La consecuencia que la v1 quería decir y no dijo es la que importa**: aunque la
  palabra no esté hoy, **un vocabulario sí puede solaparse con otro**, y eso ya ocurrió
  tres veces en el repo (F5.8.1b «curación declarativa», F6.5.2b «acción explícita», G3
  «falso positivo meteorológico»). El caso paradigmático es medible sin conjetura:
  `_PALABRAS_FICHA` contiene la palabra suelta `"ficha"` (`:191`) y lo paga con un patrón
  compensatorio (`_PATRON_ACCION_FICHA_EXPLICITA`, `:514-519`) y con una rama de
  supresión en la función (`coincide_ataque and not accion_ficha_explicita`, `:735-739`);
  y `_PALABRAS_MEMORIA` (`:274-283`) contiene `"continuar"`, que es justo la palabra con
  la que un usuario pide «continuar la aventura» — de ahí T-A-10. §7.3 fija vocabulario
  mínimo y §11 lo aserta con contraejemplos.

### 1.8 Las campañas reales y su estado

```
$ ls storage/campañas/
campana_bench_a  campana_demo  campana_qa_turno  campana_tyr
```

**Qué garantiza y qué no garantiza este bloque**, porque el encabezado de §1 dice
«ejecutado contra el árbol, no recordado» y aquí hay una excepción que hay que escribir:
`storage/` está **gitignorado**, así que ningún `git archive` ni ninguna copia en `/tmp`
puede reproducir esta lista, y los nombres los mueve el uso del producto entre rondas de
revisión. La v3 listó cuatro nombres de los cuales **tres ya no existían** (los había
copiado de una lista anterior; la ronda 4 lo cazó). Lo que sí es conmutable y verificado:

- **cuatro** campañas, y cuatro son las que C-8 protege;
- **ninguna** tiene `meta.json` ni `aventuras/` — `find` sobre el árbol real devuelve
  **0** ocurrencias —, que es lo que coincide con R1-02 §1.2;
- R1-03 **no debe cambiar ni un byte** de ahí, y el observador es el `sha256sum` de §14
  C-8 montado sobre el repo principal (no sobre un worktree: un worktree no hereda
  `storage/`).

---

## 2. Problema exacto

Hay un ciclo cerrado, un escritor, un conmutador y una auditoría. **No hay forma de
que el LLM los use.** Concretamente:

1. **Cinco verbos de aceptación sin superficie invocable.** El nombre `aventura.crear`
   ya existe en el repo, pero **ninguna de sus ocurrencias es una herramienta
   registrada**: como literal de **producto** es solo el `default` del pendiente
   (`estado/transicion.py:683`: `tool=tool or self._nombre_tool(eventos_lista,
   "aventura.crear")`), y en los bancos de test es el valor de `tool=` del helper
   (`tests/test_aventura_transicion.py:112`, y además `:265`, `:337`, `:606`, `:611`,
   `:704`, `:1493`) más la prosa de docs. El `RegistroHerramientas` no contiene ninguna
   herramienta con ese nombre: `dispatch_api("aventura_crear", …)` lanza
   `HerramientaNoRegistrada`. **Esta es la distinción que importa, y no la puede dar un
   `grep` del nombre: el nombre está, la herramienta no.**
2. **Las primitivas son inalcanzables por política.** No hay `MutadorAventura`; y el
   único camino que una tool tiene hoy para escribir `aventuras/*/meta.json` es
   `GestorEstado.escribir_meta_aventura_por_texto`, que es el escritor sin eventos que
   G-L marca. O sea: **una tool que «funcione» copiando el patrón de `ficha.guardar`
   sería una violación del invariante I-4**, y solo se vería al pasar la auditoría.
3. **La convención del evento está en tres sitios y no en ninguno.** El tipo y su
   `datos` los fijan dos tests; el mutador los recibe; no hay un único constructor
   compartido. Dos tools que construyan `aventura_estado_cambiado` con un `datos`
   distinto dan dos historias auditables que no se pueden consultar juntas.
4. **«seleccionar» no tiene semántica escrita en ningún documento.** BACKLOG lo lista
   como verbo; R1-02 dice que «el jugador puede elegir aventura» **es** R1-03; y ADR-0009
   D-3 dice que no hay puntero. Las tres frases son compatibles solo si «seleccionar» =
   *conmutar a `activa`*, y eso **no está escrito en ningún sitio**. Sin escribirlo, el
   próximo agente que lo lea puede razonar legítimamente «hace falta `aventura_activa_id`»
   y reabrir el invariante cerrado por D-3. §5.2 lo fija y lo ancla a un rojo.
5. **`_gate_log` no cubre esta familia.** El gate comprueba `registro_eventos is None`
   (`mutaciones.py:240-242`). Para aventura el requisito es distinto: **sin conmutador no
   hay escritura posible**. Un `MutadorAventura` que no exija `transiciones` caería en el
   camino directo y, o bien lanza `AttributeError` en runtime, o bien —si alguien añade
   un `_directo_aventura` más adelante— escribe sin evento. §9.3 cierra la guarda antes de
   necesitar el `_directo_*`.

---

## 3. Invariantes

Numerados `I-A-*` para no colisionar con los I-1…I-7 de R0-03 ni los A-1…A-11 de R1-02.

- **I-A-1 — La tool no escribe; pide.** Ningún módulo de `herramientas/` llama a
  `escribir_meta_aventura_por_texto`. Su único llamador no-test sigue siendo
  `estado/transicion.py`. Es el invariante que la auditoría G-L ya caza (no se añade
  guarda nueva, §9.1), y es la materialización de `ARQUITECTURA.md:378`.
- **I-A-2 — Cinco tools, cinco verbos, cero lógica propia.** Cada `aventura.*` es una
  frontera: parsear, construir el lote de eventos, delegar en la primitiva, traducir la
  excepción a `ResultadoHerramienta`. Ninguna arista del ciclo se decide en la tool: la
  única autoridad es `TRANSICIONES_DE_AVENTURA`.
- **I-A-3 — Un solo constructor del evento de aventura.** El tipo y el payload de
  `aventura_creada` / `aventura_estado_cambiado` se construyen en un sitio. Una tool que
  invente una variante es visible por `==` contra el vocabulario de §6.
- **I-A-4 — No hay segunda fuente de verdad de «cuál está activa».** La respuesta sale
  de `listar_aventuras` (o de `cambiar_estado_aventura` al activar). Prohibido: campo en
  `Campaña`, `aventuras/activo.json`, `aventuras/indice.json`, caché en memoria que
  sobreviva a la llamada.
- **I-A-5 — Toda llamada de escritura deja ≥1 evento o no cambia nada.** Ya lo da
  `_preparar`, y aquí lo da además el **adaptador de aventura**, que rechaza el lote
  vacío **antes** de tocar el conmutador (§9.3).
- **I-A-6 — Las cinco tools nunca se suprimen en silencio.** `disponible()` devuelve
  `True` unconditionalmente (§7.1), y su `False` solo existe cuando `ctx` dice
  explícitamente que no hay campaña. El rojo de este invariante es el de §11 T-A-13.
- **I-A-7 — El contrato R0-04 no se debilita.** Cero `# noqa`, `pytest.skip`, `xfail`,
  `importorskip`, `warnings.*` o `subprocess.*` nuevos en `tests/**`, y
  `python scripts/check_linea_base.py` verde **sin re-anclar**.
- **I-A-8 — El árbol de auditoría no gana escritor.** Cero entradas nuevas en
  `_ESCRITORES_SIN_EVENTO` y cero entradas nuevas en `ESCRITORES_ESTADO_DE_CAMPAÑA`
  (predicado: el diff de esas dos constantes → 0 líneas). R1-03 añade **consumidores**,
  no **productores**. **Salvedad (errata de cierre v5, §19):** las tablas de
  **inventario de consumidores** — `FAMILIAS_MUTANTES` de
  `tests/test_auditoria_rutas_mutacion.py` — **sí** crecen con una familia nueva, y
  deben hacerlo: la guarda R8 (`:1046-1070`) descubre las factories por convención
  `crear_tools_*` y **falla cerrada** (`assert set(encontradas) == FAMILIAS_MUTANTES`),
  así que declarar `crear_tools_aventura` allí es obligatorio, no una ampliación del
  árbol de escritores. Añadir un **escritor** (una entrada en `_ESCRITORES_SIN_EVENTO`
  o en `ESCRITORES_ESTADO_DE_CAMPAÑA`) sí reabre este documento.

---

## 4. Solución en una frase

Un `MutadorAventura(AdaptadorTransicion)` + un `herramientas/aventura.py` con las cinco
clases que delegan en las primitivas de R1-02, cableadas en `_crear_registro` y
expuestas por turno con un conjunto `TOOLS_AVENTURA` nuevo.

Tres piezas, todas aditivas, ninguna toca una primitiva:

```
nucleo/mutaciones.py        + MutadorAventura        (el adaptador; exige conmutador)
herramientas/aventura.py    + crear_tools_aventura   (las cinco tools)
nucleo/bucle.py             + cablear la familia     (una línea de import, un bucle)
nucleo/seleccion_tools.py   + TOOLS_AVENTURA + _PALABRAS_AVENTURA + patrón (exposición)
```

---

## 5. Diseño

### 5.1 `MutadorAventura` — el adaptador, y por qué no tiene camino directo

```python
class MutadorAventura(AdaptadorTransicion):
    """Adaptador de las tools que crean o conmutan una `Aventura`.

    A diferencia de las otras tres familias, este adaptador NO tiene camino directo:
    el unico escritor de `aventuras/<aid>/meta.json` es
    `GestorEstado.escribir_meta_aventura_por_texto`, y llamarlo desde `herramientas/`
    es la marca G-L que la auditoria caza. Sin conmutador no hay escritura posible,
    y eso se comprueba aqui, en el unico sitio que todas las rutas de la familia
    atraviesan.
    """

    def aventura(self, campaña_id, aventura_id, estado_nuevo, eventos, *, tool=None) -> Aventura: ...
    def crear(self, aventura, eventos, *, tool=None) -> Aventura: ...
    def registrar(self, campaña_id, evento) -> None: ...
```

Tres decisiones, cada una con su motivo y su prueba:

1. **Gate propio, adicional al heredado.** `_gate_conmutador()` lanza
   `SinConmutadorDeTransicion` si `self.transiciones is None`. La excepción nueva se
   define en **`nucleo/mutaciones.py`, junto a `SinRegistroDeEventos`**, que es donde de
   verdad vive su hermana: `mutaciones.py:97` → `class SinRegistroDeEventos
   (TransicionInterrumpida)`. **Corrección de la v1**, que la situaba «junto a
   `SinRegistroDeEventos` en `estado/transicion.py`» y estaba mal: en
   `estado/transicion.py` vive `TransicionInterrumpida` (`:223`) y en `estado/gestor.py`
   vive `ErrorEstadoInvalido` (`:74`); los dos subtipos de `nucleo/` están en
   `mutaciones.py`. Nacer en el mismo módulo y con el mismo padre que la excepción que
   ya lanza `_gate_log` es lo que hace la familia coherente. El gate de la base mira
   `registro_eventos`; el de la aventura mira `transiciones`. No basta con el de la base
   porque una tool puede tener `registro_eventos` y **no** tener conmutador (es
   exactamente el caso de las fixtures que montan herramientas sueltas,
   `mutaciones.py:287-290`), y ahí `_directo_ficha` tiene un camino y `_directo_aventura`
   no lo tiene. Prueba: §11 T-A-1b/T-A-2.
2. **La firma de `aventura()` no admite un `Aventura` del llamador.** Espejo exacto de
   `cambiar_estado_aventura` (ADR-0009 D-1): así es imposible llegar a un estado
   escribiendo un modelo entero. Prueba estructural: el negro §11 T-A-3 pasa un
   `Aventura` y el `TypeError` es el rojo.
3. **No se añade `_directo_aventura` a `AdaptadorTransicion`.** Es la tentación obvia
   («sigue el patrón de las otras tres») y es una trampa: para implementarlo habría que
   llamar al escritor sin evento desde `nucleo/`, que **no** está en
   `AUTORIZADOS_A_ESCRIBIR` (`tests/test_auditoria_rutas_mutacion.py:142`: `{"estado/gestor.py", "estado/transicion.py"}`). Rojo demostrado: §11 T-A-4.

### 5.2 «seleccionar» = conmutar a `ACTIVA`, y nada más

**Definición normativa, que este documento es el primer sitio que escribe:**

> `aventura.seleccionar(campaña_id, aventura_id)` es una operación **semántica** cuyo
> efecto es la arista `→ ACTIVA`. Delega íntegramente en
> `GestorTransiciones.cambiar_estado_aventura(campaña_id, aventura_id,
> AventuraEstado.ACTIVA, eventos, tool="aventura.seleccionar")` y **reutiliza
> íntegramente sus reglas**: unicidad derivada del sistema de ficheros (A-6/A-7), paso
> 2b proporcional por meta ilegible (ADR-0009 D-4), guarda de arista (A-3), ≥1 evento
> (I-2), candidato por `model_copy` y revalidación (A-5). La tool no añade, relaja ni
> reimplementa ninguna de esas reglas.

Consecuencias, todas falsables:

- **No hay `aventura_activa_id`** (§0.3.1) y por tanto el `SELECTOR DE AVENTURA` se
  resuelve por `listar_aventuras` filtrando `estado is ACTIVA`. Cero puntero, cero
  caché (§14 C-2 con negro).
- **La creación no puede seleccionar.** R1-02 prohíbe nacer jugado
  (`transicion.py:673-678`). «Crear y jugar» son **dos llamadas**: `aventura.crear` →
  `aventura.seleccionar`. El documento de R1-02 ya lo insinuaba (`:191-192`: «el ticket
  no significa «el jugador puede elegir aventura»»); aquí queda escrito. §11 T-A-12.
- **Los estados intermedios son los del ciclo, no los de la tool.** `seleccionar` sobre
  una aventura en `borrador` **falla** (no hay arista `borrador → activa`) con el
  mensaje del mutador, **sin** escrituras. §11 T-A-5. No se «arregla» encadenando
  `generada` internamente: eso sería una arista que el árbol no tiene y una regla del
  ciclo decidida en la capa tool, violando I-A-2.
- **`seleccionar` es reentrante sobre la propia aventura activa**: `activa → activa` no
  es una arista, así que devuelve error. Se documenta y se aserta, porque «seleccionar
  la que ya está seleccionada» es el caso donde un puntero «habría» dado `ok` y donde
  una implementación perezosa habría escrito un evento de no-op (§11 T-A-6).

### 5.3 Las cinco tools

| tool | `modifica` | delegación | evento |
|---|---|---|---|
| `aventura.crear` | `["aventura"]` | `MutadorAventura.crear` → `guardar_aventura` | `aventura_creada` `datos={"nombre","estado":"borrador"}` |
| `aventura.listar` | `[]` | `GestorEstado.listar_aventuras` + `aventuras_ilegibles` | ninguno (lectura) |
| `aventura.seleccionar` | `["aventura"]` | `MutadorAventura.aventura(…, ACTIVA, …)` | `aventura_estado_cambiado` `datos={"desde","hacia"}` |
| `aventura.pausar` | `["aventura"]` | la misma llamada, con `PAUSADA` | el mismo tipo |
| `aventura.archivar` | `["aventura"]` | la misma llamada, con `ARCHIVADA` | el mismo tipo |

Forma del módulo (espejo de `herramientas/ficha.py:75-93`, que es la base canónica del
repo para una familia mixta):

```python
_ACTOR_DM = "dm"          # misma razón que ficha.py:69-73: `actor` nullable y un null no diría quién escribió

class _ToolAventuraBase:
    requiere: list[str] = []
    modifica: list[str] = []
    def __init__(self, gestor, registro_eventos, transiciones=None):
        self._mutar = MutadorAventura(gestor, registro_eventos, transiciones=transiciones)
    def disponible(self, ctx) -> tuple[bool, str]:
        return disponible_aventura(ctx)        # §7.1, un solo sitio

def crear_tools_aventura(
    gestor: GestorEstado,
    registro_eventos: RegistroEventosEstado,
    transiciones: GestorTransiciones | None = None,
) -> list[Any]:
    """Las cinco tools de la biblioteca de aventuras.

    `transiciones` es **efectivamente obligatorio**: la firma lo deja opcional para
    casar con `REGISTROS_DE_EVENTOS_OBLIGATORIOS` y con las otras cuatro familias
    (R8 mira defaults de `registro_eventos`, no de `transiciones`:
    `test_auditoria_rutas_mutacion.py:151-154`), pero sin conmutador ninguna de las
    cinco puede escribir, y `MutadorAventura` lo denuncia con
    `SinConmutadorDeTransicion` en cuanto se le pide una mutación.
    """
```

**Por qué `transiciones=None` en la firma aunque sea obligatorio de hecho.** Porque
`crear_tools_ficha/condiciones/inventario/hp_xp/entidades/combate` tienen todas
`transiciones=None`, y R8 (`test_auditoria_rutas_mutacion.py:409-426`) solo exige sin
default a `registro_eventos`; una firma con `transiciones` posicional-obligatoria sería
la única del repo y no aportaría un rojo que el gate de §5.1 no dé ya. El docstring lo
dice, y el rojo lo da `MutadorAventura`. Es la misma relación que la nota del repo entre
«la firma miente» y «el rojo es de verdad» (`ficha.py:313-327`).

**Los `schema` JSON de las cinco tools son contrato, y esta v1 los fija.** Pertenecen a
la especificación por dos razones: `esquemas_disponibles` los envía **tal cual** al modelo
(`registro.py:127-134`), así que el `schema` es la única firma que el modelo ve; y un
argumento mal nombrado no es un bug interno, es el modelo recibiendo una firma que no
puede cumplir. Forma común, espejo de `ficha.py:100-110`: `type: object`,
`additionalProperties: False`, y todo argumento desconocido es un error que vuelve al
modelo, no un `kwargs` que se ignora en silencio.

| tool | propiedades | `required` |
|---|---|---|
| `aventura.crear` | `campaña_id`, `aventura_id` (nombre simple de directorio), `nombre` (título humano) | las tres |
| `aventura.listar` | `campaña_id` | `campaña_id` |
| `aventura.seleccionar` | `campaña_id`, `aventura_id` | las dos |
| `aventura.pausar` | `campaña_id`, `aventura_id` | las dos |
| `aventura.archivar` | `campaña_id`, `aventura_id` | las dos |

Tres decisiones de contrato, cada una con su motivo y su prueba:

1. **`aventura.crear` recibe `nombre` y `aventura_id` por separado.** Sería más corto
   derivar el `id` del `nombre` (`slugify`), y es una trampa: `Aventura._validar_id` exige
   nombre simple y `Aventura._validar_fecha` es estricta, así que un `slugify` con
   acentos («La cueva del cristal» → `la-cueva-del-cristal` o `la_cueva_del_cristal`) es
   una decisión de nombres que el repo no ha tomado y que **queda escrita en disco para
   siempre**. Ninguna primitiva de R1-02 elige el `id`: `guardar_aventura` lo toma de
   `aventura.id` y su docstring dice que «no hay parámetro `aventura_id` a propósito»
   dentro del mutador — que es exactamente la razón por la que **la tool sí tiene que
   pedirlo**. Fijar el `id` en el argumento deja la decisión donde puede discutirse, y el
   esquema la valida antes de tocar disco. Rojo: T-A-17.
2. **Cuatro de las cinco tools piden `aventura_id` explícito y ninguna lo infiere.** No
   hay «la aventura actual»: derivarla sería un selector, y el selector es R1-04 (§0.3.3).
   El error de olvidar el `id` es un `ok=False` con el nombre del argumento, que es el
   comportamiento que el repo prefiere (`ficha.py:143-144`).
3. **`datos` de salida, fijado para que el modelo pueda encadenar llamadas:** `crear` →
   `{"aventura_id", "estado", "ruta_relativa"}` (espejo de `ficha.py:175-178`, que
   devuelve `ruta_relativa` para que el lector sepa dónde quedó el dato, y con la misma
   nota de `ficha.py:172-173`: la ruta la pide el **gestor**, no el conmutador, porque
   `ruta_relativa` es una presentación de `GestorEstado`); `listar` →
   `{"aventuras": [...], "activa": <id \| null>}` **con la denuncia de metas ilegibles en
   el campo `avisos` del `ResultadoHerramienta`** (`base.py:25`), que es el sitio del repo
   para «la operación tuvo éxito y además hay algo que decir»: precedente en `combate.py:1126`,
   `hp_xp.py:754`, `escena.py:569` y `exploracion.py:1025`. Ponerla dentro de `datos` habría
   sido inventar una clave propia cuando el dataclass ya tiene el campo; las tres de
   transición → `{"aventura_id", "estado"}` con el estado **resultante**, leído de la
   primitiva (`cambiar_estado_aventura` ya devuelve la aventura re-leída: `return escrita`
   en `transicion.py:841`, con la lectura en `:835`). `"activa"` es la respuesta a
   «¿cuál está activa?» derivada en el momento por `listar_aventuras`, y **es la única
   superficie del repo donde esa pregunta se responde**: no hay campo, ni puntero, ni tool
   que lo guarde (I-A-4). Es también la razón por la que `listar` **no** es una tool
   trivia: sin ella el modelo no tiene forma de saber qué `aventura_id` pasar a
   `seleccionar`, y encadenar `crear`→`seleccionar` exigiría que el usuario recuerde un
   identificador de directorio.

Traducción de errores (única capa que traduce, en el base de la familia):

| excepción | `ResultadoHerramienta` |
|---|---|
| `ValidationError` | `ok=False`, `errores=[…]` compactos por `loc`/`msg` (espejo `ficha.py:63-66`) |
| `SinConmutadorDeTransicion` | `ok=False`, «sin conmutador no hay mutación de aventura (I-2)» |
| `SinRegistroDeEventos` | `ok=False`, mensaje del gate heredado |
| `TransicionInterrumpida` | `ok=False`, mensaje **tal cual** (ya nombra campaña/aventura/estados y dice «cero escrituras») |
| `ErrorEstadoInvalido` | `ok=False`, mensaje tal cual (nombra «migración» / directorio equivocado) |
| `ValueError` de `_preparar` (lote vacío) | no alcanza a darse: la tool siempre construye ≥1 evento; **no se captura** (un `except ValueError` aquí ocultaría otros `ValueError`) |
| cualquier otra | **no se captura** — que suba: una tool que atrapa `Exception` convierte un bug en un `ok=False` |

---

### 5.4 Dónde viven el gate, el conmutador y el helper de campaña

**El gate.** `_gate_conmutador()` es un método de `MutadorAventura`, y
`SinConmutadorDeTransicion` es una excepción nueva definida en `nucleo/mutaciones.py`
junto a `SinRegistroDeEventos` (`mutaciones.py:97`), de la que es hermana exacta: las dos
son subtipos de `TransicionInterrumpida` (que vive en `estado/transicion.py:223`) y las dos
las lanza el mismo tipo de adaptador. Verificado que no hay ciclo de import:
`mutaciones.py` ya importa `TransicionInterrumpida` desde `estado/transicion.py`, que es
precisamente el único motivo por el que `SinRegistroDeEventos` puede existir ahí.

**El conmutador: `transiciones` es argumento del *constructor de la tool*, no de la
factory.** Hay un defecto del patrón existente que solo se ve cuando un banco de tests
necesita construir tools **antes** de que exista el cableado, y es el que este ticket
encontró al reparar su propio F-1. Los tres hechos, medidos:

1. `_ToolFichaBase.__init__` (`herramientas/ficha.py:84-90`) construye
   `MutadorFicha(gestor, registro_eventos, transiciones=transiciones)` **al construir la
   tool**.
2. `crear_tools_ficha(..., transiciones=None)` (`ficha.py:306-310`) pasa `None` **salvo que
   el llamador lo pase**, y el llamador productivo (`bucle.py:142`) sí lo pasa.
3. `AdaptadorTransicion.transiciones` (`nucleo/mutaciones.py:255-266`) documenta que **sin
   conmutador se aplica el mismo contrato** «escribir estado, appender con dedupe por
   `id`, en ese orden» **pero sin pendiente**, y que quien decide si hay transición es quien
   cablea el bucle, no cada llamada.

De (1)+(2) se sigue el defecto: **una tool de escritura construida sin conmutador no puede
mutar**, porque el adaptador elige su ruta en tiempo de construcción y para la aventura no
existe un `_directo_aventura` que sepa escribir `aventuras/*/meta.json`. Para las familias
que sí tienen `_directo_*` esto es una degradación; para la aventura es un muro. Y el
síntoma hoy sería un `AttributeError` dentro del adaptador: no es un error de negocio, no
nombra la I-2 y no devuelve `ok=False`. Convertirlo en error de negocio es exactamente lo
que hace `_gate_conmutador()`, así que **el gate es la reparación de (3) para esta
familia**, no una paranoia añadida.

De ahí la regla que fija el orden de §13.1: **en el paso en que las cinco tools entran al
árbol, `crear_tools_aventura` y `_ToolAventuraBase.__init__` ya aceptan `transiciones`; lo
que añade el paso 7 es el cableado de `bucle.py`.** Al revés, el banco de tools del paso 4
no podría montar las tools de escritura ni para probar el gate. Consecuencia observable y
asertada por T-A-1a: construir las cinco sin conmutador **funciona** (no lanza al
construir) y mutar **falla** con `SinConmutadorDeTransicion` traducido a `ok=False`.

**El helper de campaña vive en la tool, no en el adaptador.** La comprobación
`existe_campaña` va en un único `_requiere_campana()` de la base de la familia
(`herramientas/aventura.py`), **no** en `MutadorAventura`. El motivo es de capas y es
firme: el adaptador y el conmutador son el único sitio del repo donde un `campaña_id`
llega a convertirse en una ruta de escritura, y R1-02 los dejó sin esa comprobación a
propósito. `aventura.crear` es la puerta que puede **crear** una campaña
(`escribir_meta_aventura_por_texto` hace `mkdir(parents=True)`, §1.6c), mientras que
`seleccionar`/`pausar`/`archivar` no pueden crear nada porque `cargar_aventura` del previo
aborta antes. Meter un `existe_campaña` en el conmutador habría cambiado el contrato de
tres primitivas de R1-02 para resolver un problema que ya tiene dónde resolverse.

---

## 6. Eventos: un solo constructor, vocabulario cerrado

Nuevo módulo `src/dm_agent/esquemas/…` **no**: el constructor va en
`src/dm_agent/estado/aventura_eventos.py`… **tampoco**. Se decide y se justifica:

**Decisión: los constructores viven en `src/dm_agent/esquemas/aventura.py` como
funciones de módulo puras**, junto a `TRANSICIONES_DE_AVENTURA` y
`es_transicion_legal`:

```python
TIPO_EVENTO_AVENTURA_CREADA = "aventura_creada"
TIPO_EVENTO_AVENTURA_ESTADO_CAMBIADO = "aventura_estado_cambiado"

def evento_aventura_creada(nombre, estado, *, id=None, tool=None, aventura_id=None) -> Evento: ...
def evento_aventura_estado_cambiado(desde, hacia, *, id=None, tool=None, aventura_id=None) -> Evento: ...
```

> **Errata de cierre v5 (§19) — omisión del pseudocódigo.** El código entregado añade el
> parámetro keyword-only `aventura_id: str | None = None` a **ambos** constructores. Ese
> `aventura_id` alimenta `objetivo=`, **no** `datos`: `datos` sigue siendo exactamente
> `{"nombre", "estado"}` / `{"desde", "hacia"}`, como exige T-A-11. La prosa de esta
> misma sección (§6, más abajo: `objetivo=<aventura_id>`) ya lo requería; el pseudocódigo
> lo omitía, y la firma se alinea aquí con el código, que no cambia.

Razones, y por qué no las otras dos opciones:

- No en `herramientas/aventura.py`: los **bancos de test de R1-02**
  (`tests/test_aventura_transicion.py:184-199`) tienen que poder usar el mismo
  constructor, y `tests/` no deben importar `herramientas/` para probar el conmutador
  (el conmutador no conoce las tools; un test que importe tools para construir el lote
  acopla las dos capas).
- No en `estado/`: **medido, `estado/` no construye ningún evento** —
  `grep -rn "crear_evento" src/dm_agent/estado/` da **0** ocurrencias, y las llamadas
  reales del repo viven todas en `herramientas/**`. La regla no es una inferencia de
  este documento: es el docstring de `cambiar_estado_aventura` (`transicion.py:726-733`, frase citada en `:732`; **la v3 citó `:726-731`, rango que no contiene la línea citada**)
  enunciándola en voz alta («inventarlos aquí sería una segunda fábrica de hechos en el
  conmutador»). Un módulo `estado/*.py` que construyera eventos sería esa segunda
  fábrica con un nombre distinto, y rompería la asimetría que hace legible el repo: las
  cuatro ocurrencias de `estado/transicion.py` en un `grep` ingenuo serían
  exactamente el ruido que C-7/C-13/C-14 de R1-02 aprendieron a no contar.
- `esquemas/` es la capa de abajo: la importan `estado/`, `nucleo/` y `herramientas/`
  sin crear ciclo, y ya hoy aloja `crear_evento` (`esquemas/evento.py:43`). El
  constructor de un evento **de un esquema concreto** es dato del esquema, igual que su
  tabla de aristas (`TRANSICIONES_DE_AVENTURA`) y que su consulta (`es_transicion_legal`),
  que viven en el mismo fichero.

**Contrapartida honesta, y es un riesgo de este diseño:** el precedente más próximo en
el repo **no** es este. `herramientas/condiciones.py:177-197` tiene su `_evento(...)`
privado de clase, y el único constructor compartido que existe hoy es el genérico
`crear_evento`. O sea: el repo tiene **una** familia con constructor propio por toolset y
**ninguna** con constructor en la capa de esquemas. §15 límite 7 dice qué se pierde si
algún día ese precedente pesa más que este argumento; lo que no se puede perder en
ningún caso es el contrato que aserta T-A-11.

Restricciones (todas con test, §11):

- `datos` de `aventura_creada` == **exactamente** `{"nombre", "estado"}`; el de
  `aventura_estado_cambiado` == **exactamente** `{"desde", "hacia"}`. Es la convención
  que los dos tests de R1-02 ya fixan; el constructor no puede añadir claves (p. ej.
  `aventura_id`), porque entonces los eventos históricos y los nuevos no tienen la misma
  forma.
- `actor="dm"` **fijo y no parametrizable**, con el mismo motivo que `ficha.py:69-73`
  (`_ACTOR_DM`): `actor` es nullable y un `null` allí no diría quién escribió la ficha.
- `objetivo=<aventura_id>`: espejo de las familias de escritura existentes
  (`ficha.py:159` `objetivo=ficha.id`, `entidades.py:165` `objetivo=entidad.id`,
  `combate.py:430`). Es **el único sitio** donde el `id` de la aventura aparece en el
  evento, precisamente porque `datos` está cerrado (§14 C-6): abrir `datos` para ello
  sería romper la forma de los eventos que R1-02 ya escribió en `eventos.jsonl`.
- `tool=` propagado: el pendiente y el evento dicen **qué tool** escribió, y va puesto
  desde el principio — `condiciones.py:185-188` lo justifica: un evento «construido sin
  `tool` y rotulado más tarde sería un evento que viajó por el sistema sin dueño», y
  `_nombre_tool` (`transicion.py:1213-1219`) es quien lo lee para nombrar el pendiente.
- Los valores de `datos` van como **`str`**, no como enum: `datos` es `dict[str, Any]`
  persistido en JSON, y el defecto que esto evita es el que R1-02 encontró y cerró en el
  mutador (`transicion.py:761-779`): `StrEnum` hace `'activa' == ACTIVA` `True` pero `is`
  `False`, y con la cadena el paso 2b no corría y el disco llegó a tener **dos** metas
  `activa`. El evento **es** la frontera JSON; sus valores van normalizados.
- El vocabulario de tipos se aserta por derivación (§11 T-A-11): los únicos tipos
  `aventura_*` que cualquier test del repo produce son esos dos.

---

## 7. Integración con el bucle y con el router

### 7.1 `disponible()` — estático y verdadero

```python
def disponible_aventura(ctx: Any) -> tuple[bool, str]:
    return True, ""
```

**Es un no-op deliberado, y se justifica por su rojo (I-A-6).** Tres candidatos
descartados, cada uno con su defecto concreto:

1. *Devolver `False` cuando `ctx is None`*: con `ctx=None` productivo
   (`bucle.py:405-408`, `:519`, `:662`) las cinco tools **desaparecen del LLM**, sin
   error ni test. §11 T-A-13 es el rojo que prohíbe este diseño.
2. *Comprobar `gestor.existe_campaña(ctx.campaña_id)`*: hace que la exposición dependa
   del mundo y **cacheada** además (`registro.py:128-129`), o sea una respuesta vieja; y
   convierte una pregunta de disponibilidad en una lectura de disco por turno. La
   validación de campaña ya existe **en la tool**, vía el segmento de ruta.
3. *Comprobar `transiciones is not None`*: haría invisible la familia en fixtures
   sueltas, y el error útil («no hay conmutador») lo da ya `MutadorAventura` con un
   mensaje que nombra I-2.

Qué hay que escribir para que el rojo exista: el `ctx` sintético de los tests de tools
debe tener un caso en el que `disponible` se llama con el `ctx` **del camino
productivo** (`None`) y el resultado asertado es `True`. Y el test de registro debe
incluir las cinco en `esquemas_disponibles(None)`. Sin ese test, la fila de la tabla
sería prosa: se dice aquí y se cumple en §11.

### 7.2 Ninguna tool inventa campaña

`aventura.crear` valida `campaña_id` **antes** de delegar contra
`gestor.existe_campaña(campaña_id)` y, si no existe, devuelve `ok=False` con
`"campaña no existe: …"` — espejo exacto de la comprobación de `_ToolFichaGuardar`
(`ficha.py:249-250`; en `_ToolFichaLeer` está en `:116-117` y en `_ToolFichaListar` en
`:299-300`: **tres** llamadores del mismo `if` en el mismo fichero).

Sin esa comprobación pasaría lo que §1.6(c) describe: `escribir_meta_aventura_por_texto`
hace `mkdir(parents=True)`, o sea **una tool crearía una campaña**. Crear una campaña
es la operación de R1-04/R1-01 (`guardar_campaña`, que además está abierta: R1-01 §18
R-14 dice que no tiene llamador productivo). R1-03 no debe crear campañas
silenciosamente. §11 T-A-7.

Se **añade** un helper de campaña al base: la familia lo necesita en tres tools (crear,
seleccionar, pausar) y copiar el `if not self.gestor.existe_campaña(...)` tres veces es
el patrón que la revisión de standards de R1-02 ya señaló (mismo literal en tres
sitios).

### 7.3 Exposición por turno (`seleccion_tools.py`)

Nuevo bloque con la forma de los catorce vocabularios (`_PALABRAS_*`) y sus dieciséis
conjuntos (`TOOLS_*`) existentes:

```python
# R1-03: la biblioteca de aventuras.
TOOLS_AVENTURA = frozenset({
    "aventura_crear", "aventura_listar", "aventura_seleccionar",
    "aventura_pausar", "aventura_archivar",
})

_PALABRAS_AVENTURA = {
    "la aventura", "esta aventura", "nueva aventura", "otra aventura",
    "que aventura", "que aventuras", "aventuras",
    "cargar la aventura", "continuar la aventura", "pausar la aventura",
    "archivar la aventura", "elegir aventura", "cual aventura",
}
_PATRON_AVENTURA = _compilar_patron(_PALABRAS_AVENTURA)
```

Tres decisiones, todas por evidencia del propio fichero:

1. **La palabra suelta «aventura» NO entra.** Los tres precedentes del repo
   (`F5.8.1b`, `F6.5.2b`, G3 en `seleccion_tools.py:336-338`, `:703-741`, `:566-573`)
   son falsos positivos de palabra suelta. `_PALABRAS_FICHA` contiene `"ficha"` y paga
   por ello con `_PATRON_ACCION_FICHA_EXPLICITA` (`:514`). Aquí se evita el coste:
   forma en contexto.
2. **`_sin_acentos` normaliza el patrón por dentro, no por convención** — medido en
   `:545-548`: `_compilar_patron` aplica `{_sin_acentos(p.lower()) for p in palabras}`
   antes de escapar, así que escribir `"qué aventura"` **funciona** (se normaliza a
   `"que aventura"` al compilar) y escribir `"que aventura"` da el mismo patrón. No hay
   por tanto un patrón muerto que evitar: hay un **vocabulario engañoso para quien lo
   lea**, que es lo que T-A-9 ataca, y el predicado tiene que ser el del propio
   `_sin_acentos` (NFKD + quitar combining, `:537-542`), no una traslitteración
   inventada. **Y hay un segundo typo de la v1 que hay que retirar de verdad:** el
   vocabulario proponía `"que adventures"`, una forma que no existe en español ni es
   variante de nada; ya no está en la lista de arriba. Se nombra porque un vocabulario de
   router con una forma inexistente es un patrón que nunca casa y ningún test de
   positivos lo echaría de menos.
3. **La selección es aditiva y no toca ninguna de las catorce condiciones existentes**:
   `if coincide_aventura: seleccion |= TOOLS_AVENTURA`, sin `elif` ni veto. El único
   cruce que importa es `"continuar la aventura"` vs `_PALABRAS_MEMORIA`
   `"continuar"` (`:281`) → los dos conjuntos se suman, que es el comportamiento de la
   función hoy (`seleccion |= …` acumulativo, `:735-760`). Sumar `TOOLS_MEMORIA` por
   error no suprime nada: añade tools, que es el fallo benigno. §11 T-A-10.

El fallback `None` hace el resto, y su mecanismo está en
`nucleo/agente.py:304-322` (método `_tools_para_turno`): `todas = registro.esquemas_disponibles(ctx=None)` —obsérvese el
`ctx=None` **escrito literalmente en el llamador**, que es la confirmación de §1.6(a)—;
luego `if nombres_relevantes is None: seleccionadas = [t for t in todas if nombre not in
TOOLS_CONDICIONES]`. Las cinco tools de aventura entran por ese brazo **porque no están en
`TOOLS_CONDICIONES`**, y por eso el vocabulario puede fallar sin dejar la familia
inutilizable. §11 T-A-8 lo aserta positivamente sobre `esquemas_disponibles(None)`.

**Y hay una consecuencia de este mecanismo que hay que escribir porque es un riesgo, no
una curiosidad:** `seleccionar_tools_para_turno` devuelve `frozenset()` (no `None`) en el
brazo negativo (`seleccion_tools.py:727`), y en `_tools_para_turno` eso cae en el `else`,
cuya consecuencia es `seleccionadas == []`, que la función convierte en
`return seleccionadas or None` (`agente.py:322`) → **vuelve a ser «todas»**. Es decir: el
veto negativo de un vocabulario **no oculta tools**, revira a la exposición total. Eso es
aceptable aquí y se dice en lugar de arreglarlo: R1-03 no toca ese mecanismo (es de F3-04
y tiene sus tres bancos de tests), la familia de aventura no introduce veto negativo
alguno, y el efecto de un veto sería exponer **más**, nunca romper estado.

### 7.4 Qué se cablea y con qué objeto

`nucleo/bucle.py`: un import, y en `_crear_registro`, junto a las otras mutantes:

```python
for tool in crear_tools_aventura(gestor, registro_eventos, transiciones=transiciones):
    registro.registrar(tool)
```

`transiciones` es **el mismo objeto** que el bucle ya usa para `reparar`
(`bucle.py:227-249`). No se construye un conmutador para la familia. Si alguien lo
hiciera: dos instancias, misma ruta de pendiente, estados internos distintos → el paso 0
(`_asegurar_libre`) de una no ve el pendiente de la otra. §11 T-A-14.

---

## 8. Lo que **no** cambia

- `esquemas/aventura.py`: **solo se añaden** los dos constructores y las dos constantes
  de tipo. `Aventura`, `AventuraEstado`, `TRANSICIONES_DE_AVENTURA`,
  `es_transicion_legal`, `VERSION_ESQUEMA_AVENTURA`, `_nombre_simple` y los tres
  validadores quedan byte a byte iguales.
- `esquemas/campaña.py`: **solo el comentario** `:28-30` (§10). Ni el valor, ni los
  campos, ni los bytes.
- `estado/gestor.py`: **cero cambios**. Los siete métodos de aventura ya existen.
- `estado/transicion.py`: **cero ediciones**, incluida la excepción nueva: nace en
  `nucleo/mutaciones.py` junto a su hermana `SinRegistroDeEventos` (`mutaciones.py:97`, y
  su padre `TransicionInterrumpida` vive en `estado/transicion.py:223`). `guardar_aventura`
  y `cambiar_estado_aventura` **no se tocan** (son la autoridad; tocarlas para que una tool
  quede contenta es el defecto).
- `nucleo/mutaciones.py`: **solo se añaden** `SinConmutadorDeTransicion` y
  `MutadorAventura`; `AdaptadorTransicion`, `MutadorFicha`, `MutadorCombate`,
  `MutadorEntidad`, `SinRegistroDeEventos` y `transiciones_de_bucle` quedan
  byte a byte iguales. En particular: **cero `_directo_aventura`**.
- `herramientas/registro.py`: cero cambios (el mapeo `<toolset>.<accion>` →
  `aventura_crear` ya lo hace `nombre_interno_a_api`; la colisión de nombres API se
  detecta sola, `registro.py:89-95`).
- `tests/test_auditoria_rutas_mutacion.py`: **cero cambios** (§9.1).
- Cero cambios en `pyproject.toml`, `skills/`, `storage/`, `scripts/`,
  `scripts/migraciones/` (no existe y no se crea), `config/`, `.scratch/`.

---

## 9. Guardas: qué se pone roja al tocar qué

### 9.1 Esta vez no hay que tocar ninguna tabla humana — y eso es verificable

R1-02 necesitó **5 sitios / 6 ediciones** en `tests/test_auditoria_rutas_mutacion.py`
porque **añadió un escritor**. R1-03 añade **consumidores**. Comprobación ejecutable:

```
$ grep -n "_ESCRITORES_SIN_EVENTO\|ESCRITORES_ESTADO_DE_CAMPAÑA" tests/test_auditoria_rutas_mutacion.py | wc -l   # y su == contra el árbol
```

**Guarda R1-03 (G-M, nueva, y es la única nueva):** las cinco `aventura.*` escriben su
estado **exclusivamente** por el conmutador. Su formulación es una derivación, no una
lista: el conjunto de escritores de `aventuras/*/meta.json` que se llaman desde
`herramientas/**` debe ser **vacío**, y el aserto de cordura es que la derivación
encuentra al menos uno en `estado/` (si no encuentra ninguno, el montaje está roto y el
test no significa nada — es la lección N-3/C-16 de R1-02).

Rojo demostrado de G-M (ejecutar sobre copia en `/tmp`, §13.2): poner la marca a `False`
en el gate de `MutadorAventura.aventura` **no** pone G-M roja (no la mira); lo que la
pone roja es sembrar en `herramientas/_sonda_aventura.py` una función que llame a
`self.gestor.escribir_meta_aventura_por_texto(...)`, lo que además reproduce la
violación de I-A-1. Los dos experimentos van en el plan y ambos son necesarios: el
primero dice qué **no** protege G-M, el segundo que **sí** la viola.

### 9.2 Lo que reacciona sin que nadie lo edite

| guarda | cómo reacciona ante R1-03 |
|---|---|
| G-L / `PERMITIDOS_GL` (`test_auditoria_rutas_mutacion.py:142, :706`) | una tool que pida escribir la meta a otro dueño = 1 marca (los únicos permitidos son `estado/gestor.py` y `estado/transicion.py`) |
| R1/R2/R3 (`ALLOWLIST_ESCRITORES`, sin `herramientas/**`: `:650`) | una tool que llame a un escritor crudo directamente = marca |
| R4 (`:429-433`) | importar un primitivo de `estado.io` fuera del allowlist = marca |
| R5/R6 (`:399-407`) | `getattr(self.gestor, "escribir_…")` = marca; R7 `setattr` = marca |
| R8 (`:410-426`) | `crear_tools_aventura(..., registro_eventos=<default>)` = marca → la factory **no** puede dar default al log |
| G-E1 (`:2624`, `:2648`) | una entrada nueva de escritor sin fila = rojo |
| `test_arbol_real_sin_supresion` (`test_auditoria_supresion.py:44-47`) | `pytest.skip`/`importorskip`/`subprocess.run` en un test nuevo = **rojo**, ver §9.4 |

### 9.3 El gate nuevo y su rojo

`MutadorAventura._gate_conmutador()`: sin conmutador, `SinConmutadorDeTransicion`. Es
**la única guarda de producto nueva de R1-03**. Su rojo no es un test que afirme «lanza»:
es el defecto que impide, y el defecto es concreto: **una tool de aventura construida
sin conmutador** —que es lo que hacen hoy las fixtures sueltas del repo— escribiría por
el camino directo… si algún día existiera, y hoy lanzaría `AttributeError` dentro de la
tool. Ambos desenlaces son malos y ninguno dice «sin conmutador no hay mutación de
aventura». Rojos: §11 T-A-1b, T-A-2.

### 9.4 Una restricción que este ticket descubre y que hay que escribir

R0-04 prohíbe en `tests/**` toda ejecución de subprocesos
(`scripts/_regreso/supresion.py:74-85`: `subprocess.run|Popen|check_output|call`,
`os.system|popen|spawn*|exec*`, `pty.spawn`, `asyncio.create_subprocess*`) y
`tests/test_auditoria_supresion.py:44-47` aserta `auditar_supresion(raíz_del_proyecto())
== []` sobre **el árbol real**.

Consecuencia que no está escrita en ningún documento del repo y que el plan de
implementación **tropezará**: el modo natural de probar que una tool queda alcanzable
por el LLM, o de ejercitar el arranque del REPL con las cinco tools nuevas, es lanzar
`dm-agent` como subproceso. **No se puede**: cada uno de esos lanzamientos añade una
ocurrencia y pone roja la auditoría del árbol real, sin que haya un `# noqa` disponible
(I-A-7). Así que la verificación del cableado tiene que ser por importación del módulo y
construcción de `SesionInteractiva`/`_crear_registro` con `http_client` inyectado (el
repo ya tiene la aguja: `bucle.py:188` (parámetro), `:209` (campo) y `:213` (llega al
   cliente), y lo que se prueba con eso está
acotado en §15 límite 4. §11 T-A-14 es el test que ejercita el cableado real sin
subproceso.

---

## 10. Corrección del comentario de `esquemas/campaña.py:28-30` (decisión humana P1)

Estado actual (literal, medido):

```python
#: Versión del formato de `meta.json`. Sube a 2 cuando R1-03 añada el puntero a la
#: aventura activa, y ese bump lleva su migración en `scripts/migraciones/`
#: (AGENTS.md §10).
VERSION_ESQUEMA_CAMPAÑA = 1
```

Está **obsoleto**: afirma una decisión que ADR-0009 D-3 rechazó. Se reescribe para que
el comentario refleje lo cerrado, **sin tocar el valor ni el esquema**:

```python
#: Versión del formato de `meta.json`. Sube solo cuando un campo nuevo lo exija, con su
#: migración en `scripts/migraciones/` (AGENTS.md §10). R1-03 **no** la sube: la aventura
#: activa se deriva de `aventuras/*/meta.json` y no hay puntero en este esquema
#: (ADR-0009 D-3). Mantener el comentario anterior era dejar una instrucción de diseño
#: contraria al invariante.
VERSION_ESQUEMA_CAMPAÑA = 1
```

Y hay que **preservar la propiedad que hace útil al grep** (C-8 de R1-02: «el comentario
no menciona el nombre del campo para que el grep de C-8 siga significando algo»), con el
mismo compromiso editorial exacto que adoptó R1-02 en el texto sustituto:

```
$ grep -rn "aventura_activa_id" src/ | wc -l      # sigue siendo 0
$ grep -rn "R1-03" src/dm_agent/esquemas/campaña.py | wc -l   # 1 (el comentario)
$ python -c "…Campaña.model_fields" # == {id, nombre, creado_en, version_schema}
```

**El grep de C-8 se re-ancla a `src/` completo, no al fichero**: el motivo de mover el
comentario es precisamente que su contenido era una instrucción, así que el criterio
tilde tiene que ser «el **código** del repo no menciona el puntero», que es lo que
C-8 de R1-02 pretendía decir y decía peor. Si el plan quisiera escribir la palabra en
prosa en otro sitio de `src/`, el grep dejaría de dar 0: la restricción es **ni una
ocurrencia en `src/`**, y se comprueba con el negro (§11 T-A-15).

---

## 11. Plan de tests

### 11.0 Tres bancos, y por qué no uno solo

La v1 de este documento ponía **los 20 casos en un único fichero**
(`tests/test_aventura_tools.py`) y a la vez prometía verdes parciales en los pasos 2, 3 y
7 de §13.1. **Las dos cosas son incompatibles y el review lo cazó (F-1):** con un
`import dm_agent.herramientas.aventura` a nivel de módulo, el árbol sin
`herramientas/aventura.py` no da un rojo limpio sino un **error de colección**
(`ModuleNotFoundError` al importar el banco), y un error de colección mata **los 20**
casos: ningún test del fichero puede estar verde antes del paso 4. Y con import
perezoso dentro de cada test, el rojo del paso 1 deja de ser el `ModuleNotFoundError`
que la v1 anunciaba. Es el mismo defecto de predicado que R1-02 registró como N-9: un
orden TDD que no deja «artefacto asignable» entre pasos.

**La reparación es mover la frontera, no abandonar el rojo** (la misma que aplicó R1-02
en su §13.1): cada caso vive en el banco de la capa que invoca, así que su rojo es
funcionalidad ausente de **esa** capa y su verde llega con el paso que la añade. Las dos
tablas siguientes cuentan cosas distintas y **ambas** hablan del paso en el que el banco
entra en el árbol: la primera dice **dónde vive cada caso**, la segunda dice **cuándo
entra y cuándo verdea el banco**. La v2 tenía «4» en la primera y «1a» en la segunda para
el mismo banco, lo que el review 2 contó como contradicción interna (F-1′ punto 4).

| banco | capa que invoca | casos | aparece en el árbol en el paso |
|---|---|---|---|
| `tests/test_aventura_mutador.py` | `MutadorAventura` / `AdaptadorTransicion` / la excepción | T-A-1b, T-A-2, T-A-3, T-A-4 (**4**) | **1b** (verde en el 2) |
| `tests/test_aventura_eventos.py` | `esquemas/aventura.py` (constructores) | T-A-11, T-A-20 (**2**) | **1c** (verde en el 3) |
| `tests/test_aventura_tools.py` | las cinco tools, el registro y el router | T-A-1a, T-A-5…T-A-10, T-A-12…T-A-19 (**15**) | **1a** (los diez casos de lógica de tool se ponen verdes en el 4, los tres de router en el 5, T-A-14 en el 6 y T-A-13 en el 7; ver la nota de «proceso vs banco» en la segunda tabla) |

Nomenclatura: los tres siguen la convención `test_<dominio>_<capa>.py` que los bancos de
R1-02 ya fijan (`test_aventura_esquema/gestor/transicion.py`). **No**
`test_tools_aventura.py`: el dominio `aventura` ya tiene tres bancos y este ticket añade
una capa, no un dominio.

**T-A-1 se divide** (`T-A-1a` / `T-A-1b`) precisamente por esto: el gate es una cosa con
dos mitades observables, y la v1 las había fundido en un caso que no podía ejecutarse
antes de que existiera la capa tool.

Convención de montaje común: **los bancos montan el conmutador de verdad** —
`transiciones_de_bucle(gestor, registro_eventos)` (`mutaciones.py:587`) — porque es lo que
hace el bucle, y montándolo no existe el riesgo de «probar la tool contra un mutador de
juguete». No hay `pytest.importorskip` ni fixtures condicionales (§9.4). Los imports de
los bancos son a nivel de módulo, **sin perezas y sin `importorskip`**, y de ahí se sigue
una consecuencia que la v2 escribió al revés: **los dos bancos de mutador y de esquemas**
sí apuntan, en el paso en que entran, a capas que ya existen (`nucleo.mutaciones` y
`esquemas.aventura`); el **banco de herramientas no** — entra en el paso 1a e importa
`dm_agent.herramientas.aventura`, un módulo que no existe hasta el paso 4, y eso es
exactamente lo que TDD pide (test primero, código después) y lo que hace que el **proceso**
salga rojo de 1a a 3. Ver la nota «proceso vs banco» más abajo y la verificación por commit
de §13.1.

| id | prueba | rojo |
|---|---|---|
| T-A-1a | (herramientas) `crear_tools_aventura(gestor, registro_eventos)` sin conmutador → las **5 tools se construyen** y quedan registrables; cada una de escritura devuelve `ok=False` con el mensaje de `SinConmutadorDeTransicion` y **cero** ficheros creados | quitar el `_gate_conmutador` → `AttributeError` (no el error de negocio) → rojo por aserción de tipo/mensaje |
| T-A-1b | (mutador) `MutadorAventura(gestor, registro_eventos)` sin conmutador: `.aventura(...)` y `.crear(...)` **lanzan** `SinConmutadorDeTransicion` y no tocan disco | mismo negro: el `AttributeError` en vez de la excepción de negocio |
| T-A-2 | (mutador) `MutadorAventura(gestor, registro_eventos, transiciones=None)` explícito **con** `registro_eventos` presente: el gate heredado de la base **no** corta y el nuevo de la aventura sí | el gate heredado solo mira `registro_eventos` → si el diseño fuera «el gate de la base basta», T-A-2 es rojo por no lanzar la excepción de aventura |
| T-A-3 | (mutador) forma de `MutadorAventura.aventura`: no acepta un `Aventura` del llamador (`inspect` de la firma + `TypeError` al pasar uno) | cambiar la firma a `(…, aventura: Aventura, …)` → rojo |
| T-A-4 | no hay `_directo_aventura`: `not hasattr(AdaptadorTransicion, "_directo_aventura")` | añadir `_directo_aventura` (la tentación del patrón) → rojo |
| T-A-5 | `aventura.seleccionar` sobre `borrador` → `ok=False`, mensaje nombra la arista, bytes idénticos, cero eventos, cero pendiente | relajar el ciclo en la tool (encadenar `borrador→generada→activa`) → los bytes cambian y hay 2 eventos → rojo |
| T-A-6 | `aventura.seleccionar` sobre la **ya activa** → `ok=False` y **cero escrituras** | implementar un no-op feliz → rojo |
| T-A-7 | `aventura.crear` con campaña inexistente → `ok=False` y **no** crea `campañas/<id>/` ni `aventuras/` | quitar la comprobación de campaña → `mkdir` crea la campaña → rojo |
| T-A-8 | **alcanzabilidad**: con `seleccionar_tools_para_turno("¿qué aventura hay?")` → `TOOLS_AVENTURA ⊆ selección`; y para un mensaje sin señal (`"hola"`) la selección es `None` o incluye las cinco vía el fallback de `AgenteDM` | borrar `_PATRON_AVENTURA` de la función → primer caso rojo; y el segundo caso es el aserto de cordura de que no se depende del patrón |
| T-A-9 | (herramientas) vocabulario normalizado: cada elemento de `_PALABRAS_AVENTURA` es igual a `_sin_acentos(x.lower())` de sí mismo (`_sin_acentos` = NFKD + quitar `unicodedata.combining`, ´537-542`), y `seleccionar_tools_para_turno("¿Qué aventura elegir?")` (con acentos) → contiene las cinco | escribir una palabra con tilde en el vocabulario → rojo por el predicado del vocabulario, no por el de la selección |
| T-A-10 | (herramientas) `"continuar la aventura"` → `TOOLS_AVENTURA ⊆ selección` **y** la selección sigue conteniendo al menos una de `TOOLS_MEMORIA` | poner el nuevo bloque como `elif` → primero rojo |
| T-A-11 | (esquemas) vocabulario de tipos derivado: el conjunto de tipos `aventura_*` que construyen los dos constructores es **exactamente** los dos; y `evento_aventura_estado_cambiado("activa","pausada").datos == {"desde":"activa","hacia":"pausada"}` **exactamente** | añadir una clave a `datos` (p. ej. `aventura_id`) → rojo |
| T-A-12 | (herramientas) `crear` → `seleccionar` en dos llamadas deja una sola `activa` derivada por `listar_aventuras`; y con una segunda activa, `seleccionar` de la otra falla (unicidad de R1-02, ejercitada **por la capa tool**) | suprimir el paso 2b / la unicidad → 2 activas en disco → rojo (mide `aventuras/*/meta.json`, no el mensaje) |
| T-A-13 | (herramientas) `disponible()` es verdadero con el `ctx` del **camino productivo**: `tool.disponible(None) == (True, "")` para las cinco; y `registro.esquemas_disponibles(None)` contiene los cinco nombres API | hacer `disponible` depender de `ctx`/del mundo → rojo |
| T-A-20 | (esquemas) el `id` del evento es **pasable y por tanto memorable**: con `id="ev-1"` los dos constructores devuelven un `Evento` con `id == "ev-1"` (es el parámetro que necesita la reparación por dedupe, `registro_eventos.contiene_id`, `estado/eventos.py:62-69`), y **dos llamadas sin `id=` dan ids distintos**. Blanco espejo obligatorio: sin pasar `id`, el `id` sigue viniendo de `crear_evento` (`esquemas/evento.py:43-45`, `uuid4().hex`) | **el único negro con dientes es `id=` ignorado**: hacer que el constructor descarte el `id` recibido (o se lo trague el `**kwargs`) → el primer aserto falla. **Corrección de la v2:** el rojo anunciado era «quitar el `id` del lote al reconstruirlo en `reparar`», y ese experimento **no** ponía roja esta prueba porque T-A-20 no invoca `reparar`: un rojo que la mutación nombrada no produce es el criterio C-17, y por eso se re-ancló. El dedupe de `reparar` ya está asertado por R1-02 y este ticket lo registra en §14 C-4, no aquí  |
| T-A-14 | (herramientas) **cableado real**: `_crear_registro(…, transiciones=T)` (con `http_client` falso, **sin subproceso**) deja las cinco registradas, y el conmutador del registro de cada una **es `T`** (`is`) | crear el conmutador dentro de `_crear_registro` → `is` falla → rojo |
| T-A-15 | (herramientas) **C-8 re-anclado**: `grep`/AST sobre `src/**` da **cero** ocurrencias de `aventura_activa_id`; `VERSION_ESQUEMA_CAMPAÑA == 1`; `set(Campaña.model_fields)` == los cuatro | añadir el puntero → 3 rojos (2 de R1-01 §1.18 + este) |
| T-A-16 | (herramientas) `aventura.listar` lista legibles **y** denuncia las ilegibles, y no escribe. El contrato de salidas es el del doc de esquema, que no conoce «cuatro salidas»: lectura con **dos** salidas (`cargar_aventura` → `Aventura` o `ErrorEstadoInvalido`; `None` silencioso si no hay fichero, `docs/esquemas/aventura.md:112-124`) más las **cuatro** decisiones de grafo (`:82`). `datos` queda `aventuras` + `activa`, y la denuncia va en el campo `avisos` del `ResultadoHerramienta` (`base.py:25`, §5.3) | suprimir la denuncia del campo `avisos` → rojo. **Corrección de la v4:** el negro de la v3 decía «suprimir el `avisos` de `datos`», una localización que la propia corrección F-9′ de la v2 había dejado de definir, y el caso hablaba de «las cuatro salidas del esquema v1», una frase que el doc de esquema no contiene |
| T-A-17 | (herramientas) `aventura.crear` construye **exactamente** el lote de un `aventura_creada` (`datos == {"nombre","estado":"borrador"}`, `actor=="dm"`, `tool=="aventura.crear"`) y persiste `version_schema == VERSION_ESQUEMA_AVENTURA` | construir el evento a mano con otra forma → rojo |
| T-A-18 | (herramientas) `aventura.archivar` sobre una aventura ilegible → `ok=False` con `ErrorEstadoInvalido` propagado y **cero escrituras**; y **no** la archiva ni la borra | añadir limpieza (la tentación de R-9) → rojo |
| T-A-19 | (herramientas) `aventura.pausar` sobre una **pausada** → `ok=False`, cero escrituras (no hay `pausada → pausada`) | silenciar un estado ya alcanzado → rojo |

**Reconteo y matriz de dependencias (21 casos, no 19, ni 20, ni 22).** Dos formas de
contar los mismos 21, y las dos tienen que dar 21 o el documento miente en una:

- **Por ids:** 1 (`T-A-1a`) + 1 (`T-A-1b`) + 18 (`T-A-2`…`T-A-19`) + 1 (`T-A-20`) = **21**.
- **Por banco:** 4 (mutador: T-A-1b, 2, 3, 4) + 2 (esquemas: T-A-11, 20) + **15**
  (herramientas: T-A-1a, 5, 6, 7, 8, 9, 10, 12, 13, 14, 15, 16, 17, 18, 19) = **21**.

La v2 escribió **16** en el banco de herramientas, y con esa cifra la suma por bancos
daba 22 mientras el documento proclamaba 21: es la misma clase de defecto que el review 2
contó (F-2′), y por eso el recuento se escribe ahora **en las dos formas**, no en una. Lo
que la v1 llamó «los 19 casos» era un conteo **de ids** (1…19) sobre una tabla que ya
tenía 20 filas y que además había dividido T-A-1. Cada caso tiene banco asignado, así que
ninguno es un paso con `verde = —`, que es la definición de decorativo que usa R1-02.

Rojo/verde por banco. **Y Léase con el encabezado de verificación por commit de §13.1:
«queda verde» es *el banco*, no el proceso `pytest`.** Los HEADs de los pasos 1a-6 son
suite roja (los tres primeros por el banco de tools ausente; los tres últimos por los
cinco casos que **deben** seguir rojos), y el primer HEAD verde es el del paso 7. Eso es
lo que la v2 negaba y el review 2 refutó (F-1′):

| banco | entra en el árbol en el paso | su rojo es | queda verde en el paso |
|---|---|---|---|
| `test_aventura_mutador.py` | **1b** | `ImportError` de un **nombre** (`MutadorAventura`) desde `nucleo.mutaciones`, módulo que ya existe: rojo de nombre ausente, no de colección entera | **2** |
| `test_aventura_eventos.py` | **1c** | `ImportError` de los dos constructores desde `esquemas/aventura.py`, módulo que ya existe | **3** |
| `test_aventura_tools.py` | **1a** | `ModuleNotFoundError: dm_agent.herramientas.aventura` — este banco **sí** importa un módulo inexistente, y por eso el proceso sale rojo desde 1a hasta el paso 3 (no solo el banco). Su división en tres bancos arregla la **asignabilidad** de cada rojo, no el color del proceso | el banco: **4**; T-A-8/9/10 en el **5**, T-A-14 en el **6**, T-A-13 en el **7**. **Proceso verde por primera vez: paso 7** |

Los casos marcados `(mutador)` son los del primer banco; los marcados `(esquemas)`, los
del segundo; `(herramientas)`, los del tercero. La regla que repara el F-1 es esta y se
enuncia una vez: **un banco de tests nunca importa un módulo de una capa que entra más
adelante en el orden**, porque un `ModuleNotFoundError` a nivel de módulo no es un rojo
asignable a un caso, es la colección entera.

Guardas del banco, con los criterios del repo aplicados a este banco:

- Cada negro se monta sobre una **copia** en `tmp_path`/`/tmp`, nunca dentro del repo
  (R1-02 §13.2: una sonda dentro del árbol mide un árbol distinto del que protege).
- Todo negro empieza con un **aserto de montaje** (C-16): p. ej.
  `assert _ruta_meta_aventura(tmp, AV).is_file()` antes de asertar bytes. Un negro que
  colapsa a `assert True` no cuenta como refutación.
- Los asertos de bytes usan el **texto del dueño**: `texto_aventura_persistido`
  (`estado/gestor.py:112`), no `model_dump_json()`. Razón documentada allí: la huella del
  pendiente y el disco se comparan byte a byte.
- El predicado del lote vacío es sobre **`transicion_pendiente.json` no existe** y
  `eventos.jsonl` no gana líneas, no sobre un texto de mensaje (los mensajes los cambia
  un refactor).
- Prohibido: `pytest.mark.parametrize` para fingir variantes, `xfail`, `skip`,
  `# noqa`, `subprocess.*`, `warnings.*` (§9.4 y `AGENTS.md §15` «no `xfail` para
  arreglar luego»).

### 11.1 Coste del contrato de regresión

**Cero** ocurrencias nuevas de las cuatro familias de R0-04: ningún test de
`tests/test_aventura_tools.py` lanza subprocesos, silencia ni filtra warnings, y
`scripts/check_linea_base.py` queda **verde sin re-anclar** (los nuevos tests no
disminuyen el recuento de línea base porque no retiran coverage de ninguna ruta
existente; si lo hicieran, se re-ancla con su nota explícita y se dice, no en silencio).

---

## 12. ADR-0009: cerrar D-3 y D-5 (decisión humana P2)

**D-3** — la frase *«El bump de `VERSION_ESQUEMA_CAMPAÑA` pasa a apuntar a **R1-03**
(el ticket del selector, cuyo escritor sería `aventura.seleccionar`)»* queda refutada
por lo cerrado en §0.3.1. Se reescribe en el ADR **como decisión cerrada** (no
silenciosamente, no borrada): el bump **no** es de R1-03 porque no hay puntero; el
escritor de la aventura activa es `cambiar_estado_aventura`; y se conserva el efecto que
esa frase tenía (dirigir la atención a la unicidad de `activa`) apuntando ahora a
ADR-0009 D-4, que es donde vive.

**D-5** — hoy dice, literal (`docs/decisiones/0009:106-114`): *«la operación va a
**R1-03** como operación de biblioteca (archivar/limpiar una meta ilegible) **o** a
**R1-05** con el checkpoint»*. La disyuntiva se cierra: **va a R1-05**, y se añade el
motivo (el checkpoint/recovery es lo que define qué «recuperar» significa para una meta
podrida; definirla sin ese contexto habría producido la primitiva de limpieza que R1-03
declara fuera de alcance, §0.3.2). Y la consecuencia observable: **R1-03 no añade
escritores**, así que la salida del bloqueo por meta ilegible sigue siendo `rm` manual
con backup (`AGENTS.md §16`), **declarado** como límite (§15 límite 3).

**Consecuencias** de ADR-0009 (`:170`) se actualiza: donde dice «las cinco tools de
R1-03… deben auditar y envolverlas, no duplicarlas», R1-03 queda **entregado** y se
añade dónde se comprueba (guarda G-M §9.1 y T-A-3/T-A-4).

Nuevo ADR: **no hace falta**. R1-03 aplica decisiones de R1-02; no abre una decisión
arquitectónica nueva. El único contenido nuevo que merece ADR («seleccionar» =
`→ ACTIVA`) se añade a **ADR-0009 como D-9** — numeración honesta: `docs/decisiones/`
llega a 0018, **0009 está ocupado** (es el ADR-0009 que este ticket está editando, no un
hueco), y los huecos reales son **0010/0011/0012**; D-1…D-8 de ADR-0009 están usados, así
que **D-9** es el hueco correcto y no un ADR nuevo que duplique el árbol de decisiones.
**Corrección de la v2**, que escribió «0009…0012 están libres» contradiciendo a §13 del
propio documento, que sí lista 0010/0011/0012.

---

## 13. Archivos candidatos y orden TDD

**Nuevos (5):** `src/dm_agent/herramientas/aventura.py` ·
`tests/test_aventura_tools.py` · `tests/test_aventura_mutador.py` ·
`tests/test_aventura_eventos.py` ·
`doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md` (este documento).

**Modificados (13):**

| archivo | cambio |
|---|---|
| `src/dm_agent/nucleo/mutaciones.py` | + `MutadorAventura` (+ helper de gate) + `SinConmutadorDeTransicion`, **los dos aquí**, junto a `SinRegistroDeEventos` (`:97`); **cero** `_directo_aventura` |
| `src/dm_agent/esquemas/aventura.py` | + 2 constantes de tipo + 2 constructores de evento |
| `src/dm_agent/esquemas/__init__.py` | + reexport de las constantes/constructores; actualizar el docstring (`:7`: «las de aventura en R1-03» → entregado) |
| `src/dm_agent/herramientas/__init__.py` | docstring (6 líneas; hoy no menciona la familia) |
| `src/dm_agent/nucleo/bucle.py` | import + bucle de registro en `_crear_registro` |
| `src/dm_agent/nucleo/seleccion_tools.py` | + `TOOLS_AVENTURA` + `_PALABRAS_AVENTURA` + `_PATRON_AVENTURA` + rama |
| `src/dm_agent/esquemas/campaña.py` | **solo comentario** `:28-30` (§10) |
| `docs/esquemas/aventura.md` | capa tool y convención del evento |
| `docs/ARQUITECTURA.md` | `:66` (añade «y su biblioteca tools (R1-03); sigue sin selector persistente (R1-04)») y `:328` (objetivo v1 → checkpoints) |
| `docs/decisiones/0009-aventura-ciclo-vida.md` | D-3, D-5, D-9 nuevo, Consecuencias (§12) |
| `docs/estado/gestor_estado.md` | `:138` (la biblioteca de aventuras deja de ser futura) |
| `docs/PLAN_FASES.md` | R1.3 con su desviación declarada (el patrón de R1.1/R1.2) |
| `docs/BACKLOG.md` | cerrar R1-03 con su hecho y su «**no** entra» |

**Numeración de ADRs**: no se abre número nuevo; se usa **D-9** dentro de ADR-0009. Si
el plan lo hiciera, los huecos son **0010/0011/0012** y **está prohibido** reutilizar un
número usado (`docs/decisiones/` contiene **12** ADR numerados: 0001-0009, 0013, 0017 y
0018). Contado con `ls | grep -c '^0'`, no supuesto: **12** ADR + 9 `D-VISION-*` + el
`README.md` = **22** entradas en el directorio. La v2 escribió 13 y lo presentó como
«contado».

**La cuenta de modificados es 13 y no 14 ni 11** (v2 decía 14 en la cabecera, 13 en la
tabla y 11 en §17; tres cifras para el mismo conjunto). La tabla tiene 13 filas, y la de
`docs/ARQUITECTURA.md` cuenta **una** fila con dos sub-ediciones (`:66` y `:328`).

### 13.1 Orden TDD — con la lección C-17 aplicada desde el principio

La regla que R1-02 aprendió a golpes: *un rojo que no puede existir en ningún commit
verde no es un rojo de TDD*. El encargo de R1-03 **no añade escritores**, así que no
hay tablas humanas que sincronizar y el orden es lineal y rojo-por-funcionalidad-
ausente en cada paso de tests. **Los pasos 1a/1b/1c son los tres bancos de §11.0, y el
orden está determinado por ellos.** Rojo y verde por paso, con dos precisiones que la v2
no supo enunciar y que el review 2 tuvo que corregirle:

1. **El banco de herramientas sí importa una capa que entra más adelante** (`herramientas/
   aventura.py` entra en el paso 4 y el banco entra en el 1a), y eso **es deliberado y no
   reparable reordenando**: escribir los tests antes que el código con un `pytest` que es
   rojo si *algo* falla implica que los HEADs de los pasos 1a-3 son suite roja. Lo que la
   división en tres bancos consigue no es que el proceso sea verde, es que **cada rojo sea
   asignable a un caso** y que ningún rojo sea un fallo de colección que arrastre casos
   ajenos. §13.1 lo dice ahora con la palabra «proceso» y no con «banco».
2. **Los pasos 4, 5 y 6 son suite roja por diseño**, porque cinco casos *deben* seguir
   rojos hasta el 7 (T-A-8/9/10, T-A-13, T-A-14). El primer HEAD verde es el del **paso 7**,
   y la sección «Verificación por commit» de §13.1 es la que dice cómo se integra eso sin
   violar AGENTS.md §4.1.

1a. `tests/test_aventura_tools.py` (**15 casos**: T-A-1a + T-A-5…T-A-10 +
    T-A-12…T-A-19), capa tool → rojo por
    `ModuleNotFoundError: dm_agent.herramientas.aventura`. Es un rojo **de este banco**,
    no de los 21 casos del ticket: los otros dos bancos aún no están en el árbol. Rojo de
    tests, no de contrato.
1b. `tests/test_aventura_mutador.py` (**4 casos**: T-A-1b, T-A-2, T-A-3, T-A-4) → rojo
    por `ImportError` del **nombre** `MutadorAventura` desde `nucleo/mutaciones`, módulo
    que **ya existe**: por eso es un rojo de nombre ausente y no un fallo de colección que
    se lleve por delante otros casos.
1c. `tests/test_aventura_eventos.py` (**2 casos**: T-A-11, T-A-20) → rojo por
    `ImportError` de los dos constructores desde `esquemas/aventura.py`, módulo que ya
    existe.
2. `MutadorAventura` en `nucleo/mutaciones.py` + `SinConmutadorDeTransicion` en
   `nucleo/mutaciones.py` (junto a `SinRegistroDeEventos`, §5.1) → **pone verde el banco
   `test_aventura_mutador.py` entero** (T-A-1b, T-A-2, T-A-3, T-A-4). Los cuatro van sobre
   el adaptador directamente; ninguno toca `herramientas/`.
3. `esquemas/aventura.py`: 2 constantes de tipo + 2 constructores (+ reexports en
   `esquemas/__init__.py`) → **pone verde el banco `test_aventura_eventos.py` entero**
   (T-A-11, T-A-20). **No** pone verde T-A-17: T-A-17 aserta el lote que construye la
   **tool**, y la tool no existe hasta el paso 4 (la v1 lo atribuía aquí y estaba mal).
4. `herramientas/aventura.py` con las cinco tools, `_crear_registro` **aún sin cablear**
   → pone verdes T-A-1a, T-A-5, T-A-6, T-A-7, T-A-12, T-A-15, T-A-16, T-A-17, T-A-18,
   T-A-19. Quedan rojos en este banco, y **deben** seguir rojos aquí, los cinco de router
   y cableado (T-A-8, T-A-9, T-A-10, T-A-13, T-A-14): si el paso 4 los pusiera verdes, el
   banco estaría asertando algo que aún no está construido.
5. `seleccion_tools.py`: `TOOLS_AVENTURA` + `_PALABRAS_AVENTURA` + `_PATRON_AVENTURA` +
   la rama → pone verdes T-A-8, T-A-9, T-A-10.
6. cablear en `nucleo/bucle.py` (`import` + bucle de registro en `_crear_registro`) →
   pone verde T-A-14.
7. `disponible_aventura` → pone verde T-A-13. **Este paso no promete un rojo para T-A-15
   y lo dice**: T-A-15 es una guarda de regresión que **ya se satisface en el árbol de
   partida** (verificado: `Campaña` tiene hoy los cuatro campos y
   `VERSION_ESQUEMA_CAMPAÑA == 1`), así que no es un rojo de TDD y no se vende como tal.
   Sí tiene violación posible (añadir el campo la pone roja: 3 rojos, 2 de ellos
   heredados de R1-01 §1.18), que es el requisito de C-15/C-17; lo que no tiene es *rojo
   inicial*. Encaja aquí porque este paso escribe el comentario de `campaña.py` (§10), el
   único cambio de `src/` que podría romperla.
8. Comentarios y docs: `campaña.py` (§10), `aventura.md`, `ARQUITECTURA.md`, ADR-0009,
   `gestor_estado.md`, `PLAN_FASES.md`, `BACKLOG.md` + gates de §14.

**Verificación por commit (AGENTS.md §4.1) — y una corrección que este paso le debe al
encargo.** La v2 prometía «cada uno de los pasos 2-7 debe dejar la suite verde en el HEAD
del commit» y **eso es falso**, como cazó el review 2 (F-1′): con `pytest`, un único
`ModuleNotFoundError` en la colección de un fichero hace que el **proceso** salga con
código distinto de cero, así que un «commit verde» es una propiedad del **proceso**, no
del test que se mira. Con el orden de arriba, el banco de tools entra en el árbol en el
paso 1a y su módulo no existe hasta el paso 4: los HEADs de los pasos **1a, 1b, 1c, 2 y 3
son suite roja**, y además los HEADs de los pasos **4, 5 y 6 son suite roja por diseño**
porque cinco casos deben seguir rojos hasta el 7. Es decir: **ningún paso 1a-6 deja verde
la suite**, y el primer HEAD verde es el del paso 7. La v2 decía lo contrario en la misma
página en la que listaba los cinco rojos deliberados.

Dividir los tests en tres bancos **no** arregla eso, y hay que decir qué arregla y qué no,
porque la distinción es la lección de esta ronda:

- Lo que **sí** arregla la división: que cada rojo sea **asignable a un caso concreto** y
  que ningún rojo sea un fallo de colección que se lleve por delante casos ajenos. Un
  `ImportError` de un nombre en un banco que importa un módulo existente es un rojo con
  artefacto; un `ModuleNotFoundError` que mata 15 casos no lo es. Y arregla el rojo
  inicial de los bancos mutador y eventos, que **sí** quedan enteramente verdes en los
  pasos 2 y 3.
- Lo que **no** arregla: la suites-roja de los pasos 1a-6. Eso no es reparable con
  reordenar tests: es una consecuencia de escribir los tests antes que el código con un
  `pytest` que es rojo si **algo** falla.

**Cómo se integra entonces, elegido y no improvisado.** Dos caminos legítimos, y el
cambio tiene que tomar uno explícitamente:

1. **Un solo commit verde para el paso producto** (preferido, precedente **R1-02**): los
   pasos 1a-7 forman **un** commit cuyo HEAD es verde completo, y cada rojo queda
   archivado como artefacto ejecutado en `/tmp` (R1-02 §17 lo hizo así con sus N-*). El
   histórico no es bisectable dentro de ese rango porque no hay nada que bisecar: un solo
   commit.
2. **Histórico con rojos declarados** (precedente **R1-01** y la nota de §4.1): se
   conservan los commits de los pasos 1a-6 y **cada uno de esos mensajes lleva en el
   cuerpo** la nota de intermediario nombrando qué commit lo pone verde. Un commit rojo sin
   esa nota es una violación de §4.1, no un intermediario.

Prohibido en los dos casos: fusionar en silencio, y prohibir en el documento lo que el
propio documento ordena. Lo que **no** se ofrece como camino es «entrar el banco de tools
en el paso 4 para que los pasos 2-3 queden verdes»: dejaría los pasos 4-6 igual de rojos,
así que no repara la promesa, solo la estrecha.

Comprobación, siempre **fuera del repo** (§13.2):

```bash
git archive <c> | (mkdir -p /tmp/c && tar x -C /tmp/c)
PYTHONPATH=/tmp/c/src conda run -n rpg python -m pytest -q   # en la copia
```

### 13.2 Regla de sonda

Toda sonda de refutación se monta en `/tmp`, **nunca dentro del repo**. R1-02 lo midió
con su propia herramienta de verificación produciendo rojos falsos (su §13.2,
`2026-09-14-r1-02-aventura-ciclo-vida.md:1369-1379`: una copia bajo `.scratch/` produjo
`2 failed, 52 passed` con `Extra items in the right set:
'escribir_meta_aventura_por_texto'` **sin ninguna violación**, porque `SRC` y los walks de
proyecto-completo veían dos definiciones del escritor). Este ticket tiene la misma trampa
agravada: `tests/test_auditoria_supresion.py:44-47` audita
**el árbol real**, y una sonda de subproceso dentro del repo pondría roja esa auditoría
sin violación alguna (§9.4).

---

## 14. Criterios de aceptación falsables

| id | criterio | rojo que lo demuestra |
|---|---|---|
| C-1 | **Las cinco tools existen, están registradas y son invocables por el LLM.** `RegistroHerramientas` contiene `aventura.crear/listar/seleccionar/pausar/archivar` con sus nombres API, y `esquemas_disponibles(None)` los devuelve | T-A-14 (cableado) + T-A-13 (`disponible`); rojo: retirar la línea de `_crear_registro` → `HerramientaNoRegistrada` en T-A-14 |
| C-2 | **No hay segunda fuente de verdad de la aventura activa**, y el predicado es sobre el árbol, no sobre prosa: `VERSION_ESQUEMA_CAMPAÑA == 1`, `set(Campaña.model_fields)` == los cuatro campos, cero ocurrencias de `aventura_activa_id` en **`src/**`** (AST/código), cero ocurrencias de `aventuras/activo.json` y `aventuras/indice.json` en los **literales de cadena del AST de `src/`** (excluyendo docstrings: las **3** ocurrencias que encuentra un `grep -rnIE` de esas dos cadenas son **las tres** docstrings y **ninguna** es literal de cadena del AST — desglose medido por la ronda 4: `estado/transicion.py:749`, `estado/gestor.py:397`, `estado/gestor.py:448 —`, tal como midió C-7 de R1-02), y los ficheros `aventuras/activo.json` / `aventuras/indice.json` no existen en la campaña del banco | T-A-15 (+ 2 rojos heredados de R1-01 §1.18); rojo demostrado: sembrar el campo en una copia → 3 rojos. Nota honesta, misma forma que C-7/C-13 de R1-02: **el grep de una cadena ausente sobre prosa no es un criterio** — por eso el predicado está acotado a `src/**` y acompañado de los tres asertos de modelo |
| C-3 | **`aventura.seleccionar` delega íntegramente en `cambiar_estado_aventura`.** No reimplementa ninguna regla del ciclo: se comprueba que la tool no contiene ninguna decisión de aristas, que el único llamador **de código** de `es_transicion_legal` en `src/` sigue siendo `estado/transicion.py`, y que `tests/test_aventura_transicion.py` (los **82** casos del ciclo heredados de R1-02; recuento ejecutado por la ronda 4: `pytest tests/test_aventura_transicion.py -q` → `82 passed`) sigue **verde sin editar** | T-A-5/T-A-6 + recuento **por AST de llamadas**, no por `grep`: `ast.walk` sobre `src/**/*.py` contando `ast.Call` a `es_transicion_legal` excluyendo su propio módulo de definición (`esquemas/aventura.py`) → **1** hoy, la de `estado/transicion.py:811`. **Por qué no el `grep`:** ejecutado `grep -c es_transicion_legal` recursivo emite un recuento **por fichero** (7 líneas en 3 ficheros: 4 en `estado/transicion.py` —1 import, 2 docstrings/comentario, 1 llamada—, 2 en `esquemas/__init__.py` —import y `__all__`—, 1 en `esquemas/aventura.py` —la `def`—), o sea no produce un escalar comparable y **no cuenta llamadas**: el mismo defecto de palabra/predicado que R1-02 cerró en C-7 y G6. Rojo demostrado: implementar una arista en `herramientas/aventura.py` → el recuento por AST sube a **2** **y** T-A-5 se pone rojo |
| C-4 | **Toda escritura deja ≥1 evento; ninguna escritura ocurre sin conmutador** | T-A-1a/T-A-1b/T-A-2 (cero ficheros + error de negocio), T-A-5/T-A-6/T-A-19 (cero escrituras con bytes idénticos); R8 ya aserta que la factory no puede dar default al log (`test_auditoria_rutas_mutacion.py:410-426`) |
| C-5 | **Ningún módulo de `herramientas/**` escribe `aventuras/*/meta.json`** (I-A-1) y el árbol de escritura no cambia: G-E1 y G-L verdes sobre el árbol real, y **cero entradas nuevas** en `_ESCRITORES_SIN_EVENTO` y en `ESCRITORES_ESTADO_DE_CAMPAÑA` (errata de cierre v5, §19). **No** se exige diff vacío de `tests/test_auditoria_rutas_mutacion.py` | G-M (§9.1) sembrando `herramientas/_sonda_aventura.py` con el escritor → 1 marca; y el predicado de escritores: `git diff <base>..HEAD -- tests/test_auditoria_rutas_mutacion.py` filtrado por `_ESCRITORES_SIN_EVENTO` y `ESCRITORES_ESTADO_DE_CAMPAÑA` → 0 líneas. **Por qué no se exige el diff vacío del fichero:** `FAMILIAS_MUTANTES` es el inventario de factories **consumidoras** que R8 descubre por convención `crear_tools_*`, y `test_todas_las_factories_de_tools_mutantes_exigen_registro_de_eventos` **falla cerrada** si una familia nueva no se declara (`assert set(encontradas) == FAMILIAS_MUTANTES`). Revertir las 7 líneas para satisfacer el predicado literal pone ese test en `1 failed, 54 passed`; el literal y §9.2/R8 son mutuamente insatisfacibles, de modo que el defecto estaba en el criterio, no en el árbol |
| C-6 | **El evento de aventura se construye en un único sitio** con el payload exacto de R1-02 | T-A-11 (derivado, no literal copiado) + T-A-17; rojo: una variante de payload en una tool → los dos tipos ya no son exactos |
| C-7 | **Alcanzabilidad real por el router**: una frase de aventura activa las cinco, una frase sin señal no las suprime, y el vocabulario está normalizado | T-A-8/T-A-9/T-A-10; el segundo caso de T-A-8 es el aserto de cordura (sin él, «ninguna categoría reconocida → `TOOLS_AVENTURA` via fallback» no tiene verificación) |
| C-8 | **Las cuatro campañas reales no cambian ni un byte** | observador: `find storage/campañas -type f -exec sha256sum {} \;` antes y después, **idéntico**. **Corrección de esta v1:** la celda decía «copiado aquí corregido» y **no** estaba corregido: reproducía el typo de R1-02 (`sha2566sum`), que ejecutado da `command not found` (`which sha2566sum` → rc=1). Un criterio de aceptación «falsable» cuyo comando literal no corre no es falsable. Y como en R1-02: un worktree **no** hereda `storage/`, así que el verde se monta sobre el repo principal; `git status --porcelain` limpio **no** cuenta como evidencia (§1.8: `storage/` está gitignorado, luego `git status` no puede verlo cambiar nunca) |
| C-9 | **R0-04 intacto**: `python scripts/check_linea_base.py` verde sin re-anclar, y **cero supresiones ejecutables nuevas** en el diff (errata de cierre v5, §19) | `test_arbol_real_sin_supresion` sobre el árbol real + el predicado del diff, **semántico sobre el AST, no por subcadena**: `git diff <base>..HEAD -- src/ tests/` filtrado por líneas añadidas y analizado con `ast` para constructos ejecutables de las cinco familias (`noqa`, `xfail`, `skip`/`importorskip`, `subprocess.*`, `warnings.*`) → **0**. Un filtro de subcadena sobre `grep "^+"` da **6** en este rango y las 6 son prosa dentro de docstrings que **niegan** la supresión («sin `skip`», «no es un `importorskip`», «sin `subprocess`»): no distinguen *usar* `skip` de *prometer no usarlo*, que es el defecto de predicado que C-9 castiga. Anclado al **diff**, no al árbol (R1-02 C-14: hay 1 `# noqa: F401` preexistente en `estado/transicion.py:55`). **Corrección de la v4 que se mantiene:** las celdas no llevan barras verticales sin escapar dentro de la tabla |
| C-10 | **Ninguna primitiva de reparación de meta ilegible** (alcance §0.3.2): `aventura.archivar` sobre ilegible falla sin tocar disco, y `GestorEstado`/`GestorTransiciones` no ganan ningún método nuevo | T-A-18 + predicado estructural: `grep -c "def " src/dm_agent/estado/gestor.py` y `.../transicion.py` (menos la nueva excepción) == los valores de la base; rojo demostrado: añadir `reparar_meta_aventura` → el recuento sube |
| C-11 | **Cero UX de arranque** (alcance §0.3.3): el flujo de arranque del REPL no cambia de forma observable | T-A-14 ejercita `_crear_registro` con `http_client` falso (sin subproceso, §9.4); rojo: añadir un prompt interactivo de selección al arranque → un test de `test_f441_robustez.py` (12 tests) o de transición de tools se queda esperando stdin → rojo |
| C-12 | **Un negro colapsado no cuenta como refutación** (C-16 heredado) | cada negro del banco abre con un aserto de montaje; rojo demostrado en el plan: desmontar el `tmp_path` del banco → `AssertionError` **sobre el montaje** |
| C-13 | **Ningún paso del plan contempla skills** | ningún fichero bajo `skills/` en el diff (`git diff --name-only … -- skills/` → 0 líneas). Se enuncia así, y no como «`CargadorSkills` no la elige», porque R1-02 retiró precisamente esa mitad de su C-15 por no tener violación posible |

---

## 15. Límites honestos de este documento

1. **No se verifica que el modelo elija la tool.** La selección por turno es heurística
   de vocabulario con el diseño del repo; probar que un LLM real la llama requiere el
   perfil y la latencia de R9. Lo que sí se prueba: el conjunto está en el `tools[]` que
   se manda al modelo (T-A-8/T-A-13/T-A-14).
2. **No hay bloqueo de concurrencia.** Dos procesos pueden activar dos aventuras (coste
   de ADR-0009). La comprobación es lectura-pre-escritura, y R1-03 no cambia el modelo
   de ejecución.
3. **La meta ilegible sigue sin salida programática.** Bloqueo proporcional (D-4) +
   denuncia (`aventura.listar` → campo `avisos` del `ResultadoHerramienta`, §5.3) + `rm`
   con backup. Es el límite más delicado
   del ticket y es **elegido**, no heredado por descuido: la operación va a R1-05
   (§12).
4. **No se ejercita el proceso completo de `dm-agent`.** Está **prohibido** por el
   contrato R0-04 de subprocesos (§9.4); la verificación es por importación con
   `http_client` inyectado. Consecuencia exacta: T-A-14 prueba que el registro
   contiene las cinco con el conmutador correcto, **no** que la sesión interactiva
   complete un turno de LLM con ellas.
5. **El vocabulario del router es una apuesta pequeña.** 13 frases en contexto; su
   cobertura no es un hecho medible aquí. Su fallo es benigno por construcción
   (añade/suprime exposición, nunca corrompe estado).
6. **No hay checkpoint ni «continuar exactamente desde el turno».** R1-05/R1-06. La
   palabra «biblioteca» de D-VISION-03 se entrega en su parte de registro, no en su
   parte de reanudación.
7. **`esquemas/aventura.py` gana funciones de construcción de eventos** y eso es una
   extensión de la capa de esquemas hacia un papel que antes no tenía (allí no se
   construía ningún evento). Es la opción menos mala de §6 y se declara como límite, no
   como acierto: si un futuro ticket mueve los constructores a otro sitio, T-A-11 es el
   que le dice qué contrato debe conservar.

---

## 16. Gates exactos del repo

```bash
conda activate rpg
pip install -e .[dev] && pytest          # AGENTS.md §4 (canónico)
ruff check .
ruff format --check .
mypy src/dm_agent
python scripts/check_perfil.py
python scripts/check_linea_base.py       # sin re-anclar
make check                                # lint + test + check-config + check-regresion
find storage/campañas -type f -exec sha256sum {} \;   # C-8: idéntico antes y después
```

`pyproject.toml` fija `filterwarnings = ["error"]` y `--strict-markers`: un
`DeprecationWarning` nuevo es un fallo. No hay `datetime.utcnow()` en el código nuevo:
se usa el `_ahora_utc()` de `esquemas/aventura.py`.

Y la regla de verificación heredada (§13.2): **toda sonda va a `/tmp`**. Un `pytest`
sobre una copia dentro del árbol produce rojos que no corresponden a ninguna violación,
y en este ticket además produce **rojos de supresión** que no existen (§9.4).

---

## 17. Límites de este documento como documento

- **La cuenta de ficheros modificados es 13** (la de la tabla de §13). La v2 la
  equivocó tres veces en el mismo documento (14 / 13 / 11). El número importa poco y
  por eso importa decirlo: si la implementación encuentra que `esquemas/__init__.py` o
  `herramientas/__init__.py` no necesitan edición, el diff es menor y no hay problema.
  La cuenta no es una promesa de tamaño.
- **El documento no ejecuta los experimentos de refutación del §11/§14: los nombra y los
  asigna al plan.** Las cifras «rojo demostrado» de este documento son de diseño, no
  reproducidas. Lo que **sí** está reproducido son las cifras de estado: los recuentos,
  ocurrencias, firmas y conductas de pydantic de §1 y §11, ejecutados sobre el árbol en
  las cuatro rondas de revisión, y la línea base de tests medida por la ronda 4 —
  `pytest -q` sobre `5b57df1` → **`1840 passed`**, y
  `pytest tests/test_aventura_transicion.py -q` → **`82 passed`**. En R1-02 este mismo
  punto se convirtió en erratas (los predicados de C-7/C-13/C-14 daban cifras imposibles
  ejecutados tal cual). Por eso los tres predicados con riesgo de dar un número falso —
  C-2 (grep de una cadena ausente), C-8 (`git status` / worktree), C-9 (anclaje del
  diff) — están escritos con su observador y su advertencia, y **el plan debe ejecutarlos
  y archivar la salida antes de cerrar la fase**.
- **Ninguna de las cuatro rondas de revisión ejecutó la suite completa sobre el árbol**
  salvo la ronda 4, y eso es un límite del proceso, no del diseño: las rondas 1-3 fueron
  `read-only` con sondas `grep`/AST. El valor de esa diferencia es medible — las tres
  cifras que la ronda 4 obtuvo ejecutando (1840, 82, y que `check_linea_base.py` da
  `rc=0`) no aparecieron en las tres rondas anteriores.
- No hay nada humano que decidir: `docs/DECISIONES_ABIERTAS.md` abre H1–H8 con gates
  R2–R9. Las cuatro decisiones que R1-03 necesitaba de una persona ya las proveyó el
  encargo (§0.3) y quedan registradas aquí.

---

## 18. Veredicto del ciclo de revisión

| ronda | veredicto devuelto | hallazgos | qué verificaba | evidencia |
|---|---|---|---|---|
| 1 | `CHANGES REQUIRED` | 1 BLOCKING (F-1) + 5 NON-BLOCKING + 3 menores + 4 extras | el diseño y el orden TDD | `.scratch/r1-03/spec-review-1.md` |
| 2 | `CHANGES REQUIRED` | 1 BLOCKING (F-1′) + 8 NON-BLOCKING | las 9 correcciones de la v1 + cifras y citas nuevas | `.scratch/r1-03/spec-review-2.md` |
| 3 | `CHANGES REQUIRED` | 1 BLOCKING (F-B) + 2 NON-BLOCKING | las 18 correcciones previas; **3 de 3 hallazgos eran cifras puestas por la ronda 2 al reparar cifras de la 1** | `.scratch/r1-03/spec-review-3.md` |
| 4 | **`APPROVED FOR IMPLEMENTATION`** | **0 BLOCKING** + 8 NON-BLOCKING (+1 añadido por la v4 al parsear tablas) | las 3 correcciones de la v3, **todos** los recuentos y comandos, **todas** las citas de línea, la falsabilidad de los 21 T-A y de C-1…C-13, y las invariantes cerradas | `.scratch/r1-03/spec-review-4.md` |

**Los 30 hallazgos de las cuatro rondas se reprodujeron contra el árbol antes de
aceptarlos, y los 30 eran válidos.** Ninguno de los 30 contradice el contrato: ni las
cinco tools, ni `MutadorAventura` sin camino directo, ni «seleccionar» = `→ ACTIVA`, ni
la distribución de los 21 casos en tres bancos, ni C-1…C-13, ni ADR-0009 D-3/D-5, ni
ninguna de las invariantes A-*/I-*/R-*. Los 30 son recuentos, comandos, anclas de línea y
estructura de tabla.

Lo que **no** ha pasado en las cuatro rondas: ninguna corrigió una decisión. Lo que sí
pasó es que las correcciones introdujeron defectos nuevos tres veces seguidas — el F-6 de
la ronda 1 (un predicado de recuento que no reproduce su cifra) apareció reimplementado
por la ronda 2, por la ronda 3 y por la propia errata de la v4, cuatro veces en cuatro
capas distintas del mismo documento.

**Estado operativo tras la ronda 4:** el documento está aprobado para **empezar**
implementación. Eso significa, y solo eso:

- hay un plan de 21 casos con rojo y verde asignables por banco, y un orden de §13.1 que
  sabe que ningún HEAD 1a-6 es verde y que el primero es el del paso 7;
- hay que **elegir y declarar** uno de los dos caminos de integración de §13.1 antes del
  primer commit (precedente R1-02: un solo commit verde con los rojos archivados;
  precedente R1-01 + AGENTS.md §4.1: histórico con nota de intermediario por commit).
  Prohibido fusionar en silencio;
- los tres predicados que el documento **no** ejecutó — C-2, C-8, C-9 — tienen que
  ejecutarse y archivarse durante la implementación, no después (§17);
- y la verificación de este documento a partir de ahora **es un script, no una relectura**:
  recuentos con su comando literal y conteo de separadores por fila de tabla.

**Actualización de estado (errata de cierre v5, §19):** ese estado operativo quedó superado.
El documento **no** describe ya un ticket por empezar: R1-03 está **CERRADO Y ENTREGADO**
tras VERIFY. Ver §19.

---

## 19. Errata de cierre v5 — correcciones aplicadas tras el VERIFY (2026-09-17)

> **Trazabilidad.** Esta sección se añade **después** de la implementación y **después** de
> una fase VERIFY (conformance review). El documento **no** pretende que dijera esto desde
> el principio: la v4 aprobada para implementación decía, para C-5 / I-A-8, que el diff de
> `tests/test_auditoria_rutas_mutacion.py` tenía que estar **vacío**, y para C-9, que el
> predicado era un filtro de **subcadena** sobre el diff. Ambas cosas se corrigen aquí.

### 19.1 Qué pasó

| paso | resultado |
|---|---|
| Implementación | terminada (rango propio **`5b57df1..6258bf9`**) |
| Conformance review (VERIFY) | **CONFORME CON ERRATAS** |
| Adjudicación | Para **C-5 / I-A-8 / C-9**, el equivocado era **este documento**, no el código |
| Consecuencia | El código **no** se toca; se enmienda el criterio |

### 19.2 C-5 / I-A-8 — el literal era insatisfacible, y está medido

C-5 exigía «cero ediciones» en `tests/test_auditoria_rutas_mutacion.py`, y I-A-8 extendía la
prohibición a «ninguna de las tablas humanas» de ese fichero. El árbol real cumple I-A-8 en
**escritores** (cero entradas nuevas en `_ESCRITORES_SIN_EVENTO` y en
`ESCRITORES_ESTADO_DE_CAMPAÑA`) pero **sí** añade `crear_tools_aventura` a `FAMILIAS_MUTANTES`,
que es el inventario de factories **consumidoras** que R8 descubre por convención
`crear_tools_*`.

**Prueba empírica (no argumento):** revertir las 7 líneas de `FAMILIAS_MUTANTES` para
satisfacer el literal de C-5 pone en rojo
`test_todas_las_factories_de_tools_mutantes_exigen_registro_de_eventos`
(`1 failed, 54 passed`), porque su cierre es `assert set(encontradas) == FAMILIAS_MUTANTES`.
Es decir: **el literal de C-5 y §9.2/R8 son mutuamente insatisfacibles**. Un criterio que
ningún diseño correcto puede cumplir es un defecto del criterio (misma clase que C-17).

Evidencia trackeada: `.scratch/r1-03/wave-7/nota-c5-deviation.md` §D-1 y
`.scratch/r1-03/wave-7/c5-c13-diff.txt`.

### 19.3 C-9 — el predicado gobernante es el semántico

Filtro literal sobre `grep "^+"` en `5b57df1..HEAD`: **6** coincidencias. Las 6 son **prosa
dentro de docstrings que niega la supresión** («sin `skip`», «no es un `importorskip`»,
«sin `subprocess`»). El recuento **ejecutable por AST** es **0**, y
`python scripts/check_linea_base.py` sigue verde sin re-anclar. El predicado se redefine
sobre supresiones **ejecutables**, no sobre coincidencia textual de substrings.

Evidencia trackeada: `.scratch/r1-03/wave-7/c9-diff-supresion.txt`.

### 19.4 Firma de §6 — omisión del pseudocódigo

El código entregado añade `aventura_id: str | None = None` (keyword-only) a los dos
constructores, alimentando `objetivo=`, **no** `datos` (que permanece cerrado). La prosa de
§6 ya lo exigía (`objetivo=<aventura_id>`); el pseudocódigo lo omitía y se alinea con el
código sin tocarlo.

### 19.5 Alcance

Esta errata es **exclusivamente documental**. No cambia `src/`, ni `tests/`, ni ADRs, ni
BACKLOG, ni PLAN_FASES. El código de R1-03 es el mismo que pasó la suite.
