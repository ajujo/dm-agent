# Revisión de especificación — SPEC v2 de R1-03 (ronda 2)

**Objeto:** `doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md` (1290 líneas; leído ENTERO con offsets 1/301/601/901/1201; agotado). Documento SIN implementar; no hay diff.
**HEAD verificado:** `5b57df11707c8c6e7b81cc8426188a5e2c4288f6` (main). `git status --porcelain --untracked-files=no` → 0 líneas (tracked tree limpio). El propio fichero de spec está untracked (`??`), como se espera.
**Recuento de round-1 (los nueve):** todos los hallazgos de cita/predicado (F-2, F-3, F-4, F-5, F-6 y las tres menores y los extras) quedaron **efectivamente** corregidos y verificados contra el árbol real (no auto-afirmados). El **F-1 BLOCKING no quedó remediado**: la reparación de tres bancos no produce commits verdes en los pasos que prometía. Ver F-1'.
**Recuento: 1 BLOCKING, 8 NON-BLOCKING.**

---

## Verificación de los nueve hallazgos de la ronda 1 (eje a)

Reproducidos contra el árbol real, no por la errata:

- **F-2 CORREGIDO:** `grep -rn "aventura" src/dm_agent/herramientas/` → **1** (`inventario.py:21`, docstring); `ls -1 src/dm_agent/herramientas/*.py | wc -l` → **16**. §1.1 (líneas 145, 156) dice 1 y 16. La lista de 16 nombres cuadra. ✔
- **F-3 CORREGIDO:** `tests/test_aventura_transicion.py:187` está **en blanco** (`cat -A` → `$`); el literal `tool=` está en `:112` (`kwargs.setdefault("tool", "aventura.crear")`), y la lista `:265,:337,:606,:611,:704,:1493` cuadra **al dedillo** con `grep`. Y el literal de **producto** en `estado/transicion.py:683` (`tool=tool or self._nombre_tool(eventos_lista, "aventura.crear")`) es real. §2.1 (líneas 346–350) reescrito correctamente. ✔
- **F-4 CORREGIDO (total):** el recuento total es 21 y es correcto (`1+1+18+1`). Cada caso tiene banco asignado. ✔ (pero ver F-2' por el «16» del banco tools).
- **F-5 CORREGIDO:** `SinRegistroDeEventos` vive en `nucleo/mutaciones.py:97` (`class SinRegistroDeEventos(TransicionInterrumpida)`), `TransicionInterrumpida` en `estado/transicion.py:223`. §5.1 ahora sitúa `SinConmutadorDeTransicion` en `nucleo/mutaciones.py` junto a su hermana y con el mismo padre; `estado/transicion.py` pasa a «cero ediciones» (§8). No hay ciclo de import: `mutaciones.py:60-65` ya importa `TransicionInterrumpida`, igual que hace `SinRegistroDeEventos`. ✔
- **F-6 CORREGIDO:** C-8 usa `sha256sum` (binario real, `/usr/bin/sha256sum`); `which sha2566sum` → rc=1 (la errata de C-8 es veraz). C-3 pasa a AST de llamadas; **ejecutado** `ast.walk` sobre `src/**/*.py` contando `ast.Call` a `es_transicion_legal` excluyendo su módulo de definición → **1**, `estado/transicion.py:811`. Exactamente lo que C-3 promete. ✔
- **menor 1 (existe_campaña) CORREGIDO:** tres llamadores del mismo `if` en `ficha.py:116`, `:249`, `:299`. §7.2 cita las tres. ✔
- **menor 3 (seis familias) CORREGIDO:** `_crear_registro` reparte `transiciones=` a **seis** familias en HEAD: `bucle.py:142,144,146,148,156,160`. §1.5 cita exactamente esas seis líneas. ✔
- **extra 1 («que adventures») CORREGIDO:** retirado de `_PALABRAS_AVENTURA` (línea 753 tiene `que aventura`/`que aventuras`, no `que adventures`). ✔
- **extra 2 (aventura ausente de seleccion_tools) CORREGIDO:** `grep -in aventura src/dm_agent/nucleo/seleccion_tools.py` → **0**; `"continuar"` sí está en `_PALABRAS_MEMORIA:281`. §1.7 reescrito con esos hechos. ✔

La errata **no** autoafirma correcciones no aplicadas: cada una de las casillas «qué cambió» se corresponde con el texto del cuerpo (§1.1, §1.5, §2.1, §5.1, C-3, C-8). No se detectó ningún F3-1-style «la errata dice que corrigió X y no se aplicó».

---

## F-1' — BLOCKING — La reparación de F-1 (tres bancos) NO consigue el objetivo de F-1: los pasos 2 y 3 siguen siendo suite-roja, y los pasos 4/5/6 son rojos por diseño, mientras §13.1 re-promete «cada paso 2-7 verde»

- **Cláusula:** §13.1 «Verificación por commit (AGENTS.md §4.1). **Cada uno de los pasos 2-7 debe dejar la suite verde en el HEAD del commit**» (líneas 1178-1179) + §11.0 principio rector declarado (línea 1029-1031): «un banco de tests **nunca importa un módulo de una capa que entra más adelante** en el orden… porque un `ModuleNotFoundError` a nivel de módulo no es un rojo asignable a un caso, es la colección entera» y «cada import apunta a una capa que **ya existe** en el paso en que el banco entra en el árbol» (línea 997-998).
- **Hecho (ejecutado por lectura del orden de §13.1 + las dos tablas de §11.0):**
  1. §13.1 paso **1a** (línea 1139) mete `tests/test_aventura_tools.py` en el árbol con `import dm_agent.herramientas.aventura` a nivel de módulo. Ese módulo no existe hasta el paso **4**. Por tanto el banco tools es un **error de colección** desde 1a hasta el paso 3. Un error de colección en *un* fichero hace que `pytest` salga distinto de cero → el commit HEAD de los pasos **1a, 1b, 1c, 2 y 3 es SUITE ROJA**. Es exactamente el predicado por el que F-1 fue BLOCKING, ahora reducido a «mata 15-16 casos del banco tools» en vez de «mata los 21», pero sigue dejando la suite roja en los pasos 2 y 3, que son precisamente los que la reparación juraba dejar verdes (§13.1 paso 2: «pone verde el banco `test_aventura_mutador.py` entero»; el banco mutador queda verde, pero la suite entera no).
  2. Aun si los pasos 2/3 se perdonaran, el paso **4** es rojo **por diseño**: §13.1 línea 1160 dice «Quedan rojos en este banco, y **deben** seguir rojos aquí, los cinco… (T-A-8, T-A-9, T-A-10, T-A-13, T-A-14)». Eso son 5 tests **fallando** en el HEAD del commit del paso 4. El paso 5 deja 2 rojos (T-A-13, T-A-14) y el paso 6 deja 1 rojo (T-A-13). La suite solo queda verde por primera vez en el paso 7. Contradicción frontal con «cada paso 2-7 verde en el HEAD del commit».
  3. El principio rector que la reparación enuncia es **falso para el banco tools**: el banco entra en el árbol en el paso 1a, pero importa `dm_agent.herramientas.aventura`, capa que entra en el paso 4. «cada import apunta a una capa que ya existe en el paso en que el banco entra» no se cumple (1a < 4).
  4. Contradicción interna sobre *cuándo* entra el banco tools: la **primera** tabla de §11.0 (línea 980, columna «aparece en el árbol en el paso») dice **4**; la **segunda** tabla de §11.0 (línea ~1035, «entra en el árbol en el paso») y §13.1 paso 1a dicen **1a**. Las dos lecturas no son compatibles. Con la lectura «4» se evitaría el rojo en 2/3, pero §13.1 —que es el orden operativo— lo pone en 1a y anuncia el `ModuleNotFoundError` de paso 1a. Es decir: la reparación **sabía** la solución correcta (entrar el banco tools en el paso 4) y la escribió en una tabla, pero el orden de §13.1 la contradice.
  5. El párrafo §4.1 (líneas 1181-1184) sí ofrece la nota de intermediario / squash, pero **contradice** su propia frase anterior «Cada uno de los pasos 2-7 debe dejar la suite verde» y **nunca** nombra los pasos 2-6 como los rojos que requieren esa nota. La ronda 1 calificó esta situación (verde prometido imposible en el HEAD del commit + «prohibido fusionar en silencio») como BLOCKING; la v2 reproduce la frase de promesa literalmente y, además, no alcanza el objetivo de F-1 (pasos 2/3 verdes).
- **Impacto:** el defecto por el que la v1 fue devuelta (`CHANGES REQUIRED` por F-1) **persiste**. El §11.0 «repaired» no es asignable a commits verdes en los pasos 2-6. Un implementador que siga §13.1 literal produce cinco commits rojos sin la nota de intermediario que el propio §13.1 prohíbe omitir, o bien se ve forzado a re-arquitectar el orden por su cuenta (lo que invalida el «orden lineal, rojo-por-funcionalidad-ausente en cada paso»). Es el punto D del encargo y está refutado empíricamente por lectura del orden.
- **Remediación:** (a) entrar `test_aventura_tools.py` en el árbol en el **paso 4** (cuando `herramientas/aventura.py` ya existe), eliminando el paso 1a; los bancos mutador y eventos entran en 1b/1c y quedan verdes en 2/3 → pasos 2 y 3 **sí** verdes (solo existen esos dos bancos y ya están verdes). (b) los cinco casos que verdean tarde (T-A-8/9/10 → paso 5, T-A-14 → paso 6, T-A-13 → paso 7) o bien se escriben en el paso que los pone verdes, o bien se declaran **guardas de regresión sin rojo inicial** a la manera de T-A-15 (C-15/C-17), para que ningún commit 4/5/6 tenga un test deliberadamente rojo. (c) corregir la primera tabla de §11.0 y el paso 1a de §13.1 para que digan lo mismo, y **o** retirar la frase «cada paso 2-7 verde» nombrando qué pasos son rojos intermedios con su nota, **o** garantizar que todos son verdes. Prohibido dejar las dos frases contradictorias (líneas 1160 y 1178).

---

## F-2' — NON-BLOCKING — Recuento de casos del banco tools: «16» es falso; son 15 (y 4+2+16 = 22 ≠ el «21» que el propio doc proclama)

- **Cláusula:** §11.0 primera tabla (línea 980): «`test_aventura_tools.py` | … | T-A-1a, T-A-5…T-A-10, T-A-12…T-A-19 (**16**)»; §13.1 paso 1a (línea 1139): «`tests/test_aventura_tools.py` (**16 casos**, capa tool)».
- **Hecho (contado sobre la propia enumeración):** T-A-1a (1) + T-A-5,6,7,8,9,10 (6) + T-A-12,13,14,15,16,17,18,19 (8) = **15**. T-A-11 y T-A-20 pertenecen al banco eventos; T-A-1b/2/3/4 al mutador. La suma por bancos real es 4 + 2 + 15 = **21** (coherente con el total honesto), pero **4 + 2 + 16 = 22** contradice el «21 casos» que §11.0 y el «Reconteo» del mismo §11.0 juran. El paso 4 del propio doc confirma 15: pone verdes 10 (T-A-1a,5,6,7,12,15,16,17,18,19) + deja 5 rojos (T-A-8,9,10,13,14) = 15.
- **Impacto:** una de las cifras nuevas que el encargo (eje B) pidió ejecutar es falsa. El «Reconteo» del doc oculta el error porque usa otra fórmula (1+1+18+1). No invalida el diseño pero el doc se autodeclara medido.
- **Remediación:** cambiar «16» → **15** en las dos apariciones, o reasignar un caso real al banco tools (ninguno sobra).

---

## F-3' — NON-BLOCKING — «los dieciséis vocabularios» es falso: hay 14 `_PALABRAS_*`; el propio doc usa 14/16/15 para la misma estructura de categorías

- **Cláusula:** §1.7 (línea 307): «…ni en `_PALABRAS_DESCANSO`… ni en ningún otro de los **dieciséis vocabularios**»; §7.3 (línea 742): «Nuevo bloque con la forma de los **dieciséis** existentes»; §7.3 decisión 3 (línea 779): «no toca ninguna de las **catorce** condiciones existentes».
- **Hecho (ejecutado):** `grep -cE "^_PALABRAS_[A-Z_]+ = \{" seleccion_tools.py` → **14** vocabularios. `grep -cE "^TOOLS_[A-Z_]+ ?(:|=)"` → **16** conjuntos `TOOLS_*`. `grep -E "seleccion \|="` → **15** ramas acumulativas. Es decir: 16 son los conjuntos `TOOLS_*`, no los vocabularios; y «dieciséis vocabularios» (307) contradice «catorce condiciones existentes» (779) del mismo documento. La afirmación material (§1.7: la palabra `aventura` no está en ningún vocabulario) es verdad; el recuento que la acompaña no.
- **Impacto:** el §1 se declara «ejecutado contra el árbol… no recordado»; un recuento medido falso en la sección de evidencia es el mismo género de defecto (C-7/C-13/C-14) que el repo aprendió a cazar. NON-BLOCKING.
- **Remediación:** «los **catorce** vocabularios» en 307 y 742 (o «los dieciséis conjuntos `TOOLS_*`» si se refiere a conjuntos); unificar con «catorce condiciones» de 779.

---

## F-4' — NON-BLOCKING — Recuento de ficheros modificados dado de tres maneras incompatibles: 14 / 13 / 11

- **Cláusula:** §13 «**Modificados (14):**» (línea 1108); la tabla bajo esa cabecera; §17 (línea 1274) «La cuenta de ficheros modificados **(11)** es la que da el diseño de §4».
- **Hecho (contado):** la tabla «Modificados» tiene **13** filas (`mutaciones.py`, `esquemas/aventura.py`, `esquemas/__init__.py`, `herramientas/__init__.py`, `bucle.py`, `seleccion_tools.py`, `campaña.py`, `docs/esquemas/aventura.md`, `docs/ARQUITECTURA.md`, `docs/decisiones/0009`, `docs/estado/gestor_estado.md`, `docs/PLAN_FASES.md`, `docs/BACKLOG.md`). Cabecera dice 14; §17 dice 11. Tres cifras para el mismo conjunto. La tabla sí lista 13 (una sola fila `ARQUITECTURA.md` con dos sub-ediciones `:66`/`:328`).
- **Impacto:** §17 se cubre («la cuenta no es una promesa de tamaño»), pero eso no reconcilia 14-vs-13 en la propia cabecera/tabla. NON-BLOCKING (es un recuento, no un invariante).
- **Remediación:** poner la cabecera en 13 (o 14 si se separa ARQUITECTURA en dos filas) y alinear §17.

---

## F-5' — NON-BLOCKING — «11 frases en contexto» es falso: `_PALABRAS_AVENTURA` tiene 13 elementos

- **Cláusula:** §15 límite 5: «**11 frases** en contexto; su cobertura no es un hecho medible aquí».
- **Hecho (contado sobre §7.3 líneas 751-756):** `"la aventura","esta aventura","nueva aventura","otra aventura","que aventura","que aventuras","aventuras","cargar la aventura","continuar la aventura","pausar la aventura","archivar la aventura","elegir aventura","cual aventura"` = **13**.
- **Impacto:** cifra nueva falsa del propio doc. NON-BLOCKING.
- **Remediación:** «13 frases».

---

## F-6' — NON-BLOCKING — T-A-20 no es ejecutable tal como está escrito: invoca un `id=` que los constructores de §6 no admiten, y su «rojo demostrado» muta `reparar`, que el caso no ejercita (género C-17)

- **Cláusula:** §11 T-A-20: «el mismo `id` sale de llamar al constructor dos veces **pasando `id=`**… y es distinto entre dos llamadas sin `id=`»; rojo: «quitar el `id` del lote al reconstruirlo en `reparar` → el dedupe falla y hay dos líneas del mismo hecho → rojo».
- **Hecho:** las firmas declaradas en §6 son `evento_aventura_creada(nombre, estado, *, tool=None)` y `evento_aventura_estado_cambiado(desde, hacia, *, tool=None)`: **ninguna acepta `id=`**. El predicado «llamar al constructor… pasando `id=`» no compila contra la firma que el propio §6 fija. Y el «rojo demostrado» ataca `reparar` (en `estado/transicion.py`, que R1-03 **no** toca), mientras T-A-20 ejercita solo el constructor del banco `esquemas/aventura.py`: mutar `reparar` **no** pone rojo T-A-20 (el caso no invoca `reparar`). Un caso que no puede ponerse rojo con la mutación que se anuncia = criterio que no falsanada.
- **Impacto:** un criterio/construcción del contrato de eventos del ticket es Prosáico/no-ejecutable (C-17). Es el único de los 21 casos T-A-* con un predicado que no puede correr tal como está. (El resto de los 21 tienen árbol de rojo plausible: verificados por lectura los negros de T-A-1a/b/2/3/4/5/6/7/12/16/17/18/19 y los asertos de selección T-A-8/9/10/13/14.)
- **Remediación:** añadir `id` a la firma de los constructores (`*, id=None, tool=None`) y anclar el rojo a *quitar* ese `id` del lote que construye la tool, o reescribir T-A-20 como aserto del `id` estable del `crear_evento` existente y retirarlo del banco «eventos» por no ser una propiedad del constructor nuevo.

---

## F-7' — NON-BLOCKING — Citas de línea nuevas/cambiadas de la v2 sistemáticamente desviadas, varias sosteniendo decisiones de diseño

- **Cláusula/Hecho (cada una verificada con `sed -n` contra el árbol real):**
  - §7.3 último párrafo y errata «menor 2»: «`return seleccionadas or None` (`agente.py:324`)» y «`agente.py:304-324`». El `return seleccionadas or None` real está en **`agente.py:322`**; el método `_tools_para_turno` abarca 304–322. Off-by-2 sobre una cita que sustenta el argumento «el veto negativo revira a exposición total».
  - §1.5 y §7.4: la cita textual «**Dos conmutadores distintos** (uno para el gestor, otro para las tools) escribirían pendientes…» se atribuye a `bucle.py:227-249`. Ese literal está en **`bucle.py:137-138`** (docstring de `_crear_registro`); el bloque `:227-249` contiene un comentario **distinto** («Un solo conmutador… Se construye aquí y no dentro de `_crear_registro`…»). Cita textual deslocalizada sobre la decisión del conmutador único (T-A-14).
  - §1.3 «el gate existente `_gate_log` (`:233-246`)» y §2.5 «El gate comprueba `registro_eventos is None` (`mutaciones.py:244-246`)»: el método `_gate_log` está en **`mutaciones.py:227-242`** y el check `if self.registro_eventos is not None: return` está en **`:240-242`**; `:244-246` es el `@property def transiciones`, no el gate. La premisa material (_gate_log mira `registro_eventos`, no `transiciones`) sí es cierta; la línea no.
  - §1.3 comilla «*Sin conmutador se aplica el mismo contrato (escribir estado, appender con dedupe por `id`, en ese orden) pero sin pendiente*» adjunta a «(`:283-303`)». La comilla está en **`mutaciones.py:260-262`** (docstring de la propiedad `transiciones`).
  - §9.4: «el repo ya tiene la aguja: `bucle.py:198`, `:208`, `:186`» para el `http_client` inyectado. El `http_client` real (parámetro, campo y arg al cliente) está en **`bucle.py:188, 209, 213`**; `:186/:198/:208` son líneas de `config_dir`/`storage_dir`/`dir_sesiones`.
  - §5.3 punto 3: «con la misma nota de `:174-175`: la ruta la pide el gestor, no el conmutador». Esa nota está en **`ficha.py:172-173`** (el `ruta_relativa` se devuelve en `:175-178`, correcto).
- **Impacto:** cada una es un off-by-2/off-by-pocas en citas **nuevas** de la v2; el patrón sugiere un reindexado de líneas al reescribir. Ninguna cambia el diseño (los hechos materiales citados —conmutador único, gate sobre `registro_eventos`, propiedad `transiciones`–None, needle `http_client`, `ruta_relativa` vía gestor— son todos ciertos). NON-BLOCKING, pero erosiona la premisa §1 «ejecutado, no recordado».
- **Remediación:** recolocar `:322`, `:137-138`, `:227-242`/`:240-242`, `:260-262`, `:188/209/213`, `:172-173`.

---

## F-8' — NON-BLOCKING — §12 afirma que «0009…0012 están libres», pero 0009 está ocupado (es el propio ADR-0009); contradice a §13

- **Cláusula:** §12 (línea 1096): «numeración honesta: `docs/decisiones/` llega a 0018 pero **0009…0012 están libres**, y D-1…D-8 de ADR-0009 están usados».
- **Hecho (listado real):** `docs/decisiones/` = 0001–0009, 0013, 0017, 0018. Los huecos son **0010/0011/0012**; **0009 existe** (es `0009-aventura-ciclo-vida.md`, el fichero que §12 está editando). §13 (línea 1130) dice correctamente «los huecos son 0010/0011/0012». Autcontradicción + error factual.
- **Impacto:** NON-BLOCKING (el doc finalmente usa D-9 dentro de 0009, no abre fichero ADR nuevo); pero la frase «0009…0012 están libres» es falsa tal cual.
- **Remediación:** «0010/0011/0012 están libres».

---

## F-9' — NON-BLOCKING — Clave de salida de `aventura.listar`: §5.3 la fija como `ilegibles`, pero §15 y T-A-16 se refieren a `avisos` (el negro de T-A-16 nombra una clave que el contrato no define)

- **Cláusula:** §5.3 punto 3 fija `listar` → `{"aventuras", "activa", "ilegibles"}`. §15 límite 3: «denuncia (`aventura.listar` → `avisos`)». §11 T-A-16 rojo: «suprimir **`avisos`** de ilegibles → rojo».
- **Hecho:** el `ResultadoHerramienta` real tiene `ok/datos/errores` (`herramientas/base.py:20-24`); la forma del payload `datos` la fija §5.3 y usa la clave `ilegibles`. No hay ninguna `avisos` especificada. El rojo de T-A-16 («suprimir `avisos`») apunta a una clave que el contrato no define, así que el caso no puede asertar la supresión de una clave inexistente. (El resto de §5.3/§5.2 sí es coherente con `nombre_interno_a_api`: `aventura.seleccionar`→`aventura_seleccionar`, verificado `registro.py:59-83`; y `esquemas_disponibles` envía `h.schema` tal cual, `registro.py:139`.)
- **Impacto:** NON-BLOCKING; el implementador resolvería «avisos = ilegibles» por contexto, pero un caso T-A-* con nombre de clave contradictorio debilita su falsabilidad.
- **Remediación:** unificar a `ilegibles` en §15 y T-A-16.

---

## Verificado CORRECTO en la v2 (muestreo estratificado: >50 citas; todas las de decisión de diseño, obligatorias)

- **Eje E (ciclo de import / capas / schema):** `SinConmutadorDeTransicion(TransicionInterrumpida)` en `nucleo/mutaciones.py` **no** crea ciclo ni choca con la auditoría — `mutaciones.py:60-65` ya importa `TransicionInterrumpida` y `SinRegistroDeEventos:97` ya es subtipo ahí. `herramientas/aventura.py → MutadorAventura(nucleo)` **es** el patrón establecido (`ficha.py:43` importa `MutadorFicha` de `nucleo.mutaciones`); `ALLOWLIST_ESCRITORES` (`registro.py`/audit `:649-650`) no prohíbe *importar* un adaptador, y R5/R6/R7 castigan llamadas dinámicas al escritor crudo, no importar la clase. `ResultadoHerramienta(ok,datos,errores)` y `nombre_interno_a_api` coherentes con §5.2/§5.3 (salvo el `ilegibles`/`avisos` de F-9').
- **Recuentos ciertos (eje B):** 16 conjuntos `TOOLS_*` (`:36-180`, el `:186` del rango es el cierre del frozenset de `TOOLS_CONDICIONES`) ✔; 1 ocurrencia `aventura` en `herramientas/` ✔; 16 módulos en `herramientas/` ✔; 6 familias cableadas `transiciones=` (142/144/146/148/156/160) ✔; 3 subclases de `AdaptadorTransicion` (MutadorFicha:508, Combate:540, Entidad:567), no hay `MutadorAventura` ✔; 0 `crear_evento` en `estado/` ✔ y todas las llamadas en `herramientas/**` ✔; **1** llamada AST real de `es_transicion_legal` (`transicion.py:811`) ✔ (ejecutado con `ast.walk`); 0 `aventura_activa_id` en `src/` ✔; `Campaña` 4 campos + `VERSION_ESQUEMA_CAMPAÑA==1` ✔; `12` tests en `test_f441_robustez.py` ✔; 0 `aventura` en `seleccion_tools.py` ✔; 21 casos total ✔; los `4`/`2` de los bancos mutador/eventos ✔.
- **Citas de primitivas correctas:** `guardar_aventura` `transicion.py:632`; rechazo `estado is not BORRADOR` `:674`; `cambiar_estado_aventura` `:705`; docstring «segunda fábrica de hechos» `:726-731`; `return escrita`/lectura `:835`; `_nombre_tool` `:1213-1219`; comentario StrEnum `:761`. `gestor.py`: `listar_aventuras:394`, `aventuras_ilegibles:416`, `cargar_aventura:361`, `estado_en_crudo_aventura:437`, `escribir_meta_aventura_por_texto:327` + `mkdir parents :355`, `crear_campaña_si_no_existe:261-264` (crea `fichas/`), `texto_aventura_persistido:112`, `ErrorEstadoInvalido:74`. `registro.py`: cache `:128-129`, invalida `:98`, colisión `:89-95`, `disponible(ctx)` descarta `False` `:132-134`. `seleccion_tools.py`: `_PALABRAS_MEMORIA:274-283` (con `continuar:281`, `próxima sesión:282`), `_PALABRAS_FICHA` con `"ficha":191`, `_PATRON_ACCION_FICHA_EXPLICITA:514`, `_sin_acentos:537-542` (NFKD+quitar combining), `_compilar_patron:545-548`, `coincide_ataque and not accion_ficha_explicita:736`, `seleccion |=` acumulativo `:740-760`, fallback `None:728`/`frozenset():727`, docstring `:642-646`. `bucle.py` ctx=None en `:407,:519,:663`. `ficha.py`: `_ACTOR_DM:69-73`, `_error_validacion:63-66`, base `:75`, `disponible True,:92-93`, `crear_evento:156`, `objetivo=ficha.id:159`. `condiciones.py:_evento:177-197` + justificación `tool:185-188`. `esquemas/evento.py:43`, `estado/eventos.py:62-69` (`contiene_id`). `esquemas/__init__.py:7`.
- **Auditoría/supresión (citas correctas):** `AUTORIZADOS_A_ESCRIBIR {estado/gestor.py, estado/transicion.py}` `:142`; `REGISTROS_DE_EVENTOS_OBLIGATORIOS {registro_eventos}` `:154`; R5/R6 `:399-407`; R8 `:410-426`; R4 `:429-433`; ALLOWLIST sin `herramientas/` `:649-650`; `PERMITIDOS_GL:706`; G-E1 `:2624,:2648`; `test_arbol_real_sin_supresion` `test_auditoria_supresion.py:44-47`; `_SUBPROCESO` en `scripts/_regreso/supresion.py:74-83` + asyncio `:86,:194`.
- **ADR/BACKLOG/PLAN/ARQUITECTURA/R1-02-spec:** `BACKLOG:215`, `PLAN_FASES:173`, `ARQUITECTURA:66,328,341,378`, `R1-02 spec:172,184-185,191-192,1371` — todas correctas. `docs/decisiones/` llega a 0018, huecos 0010/0011/0012, D-1..D-8 usados, no existe D-9 (salvo el desliz de §12 de F-8'). ADR-0009: D-3 `:63`, frase de bump `:70-71`, D-5 disyuntiva `:113-114`, Consecuencias `:170` — todas correctas.
- **C-1..C-13 falsabilidad:** C-1(T-A-14/13), C-2(AST/AST-negros), C-3(AST real =1, verificado), C-4, C-5, C-6, C-7(T-A-8/9/10), C-9, C-10, C-12, C-13 tienen violación posible escrita como predicado ejecutable. C-8 (observador `sha256sum`) y C-11 (ausencia de prompt de arranque) son observadores honestos. Ninguno aserta pura prosa **salvo** la aserción de T-A-20 (F-6') y la promesa de verde por commit (F-1').

## Ambigüedades que un implementador resolvería por su cuenta (no las cuento como hallazgos independientes)
(i) dónde vive `disponible_aventura` (base vs helper) y qué devuelve `disponible` en el paso 4 antes del paso 7 para que el banco no falle al importar; (ii) si `MutadorAventura` reutiliza el helper de campaña del §7.2 o el de la base — §7.2 dice «añade un helper» pero no dónde; (iii) el `descripcion` (texto libre) de cada tool. Ninguna rompe invariante; §5.3 ya cerró los `schema`/`datos` (lo pedido en la ronda 1).

## Working tree:
```
$ git status --porcelain --untracked-files=no
(0 líneas)
$ git status --porcelain | wc -l
40
```
Ningún fichero tracked modificado (read-only respetado). Sondas solo por `sed`/`grep`/`ast` **sobre el árbol** en modo lectura; **no** se montó ninguna copia dentro del repo, **no** se ejecutó `pytest`/`ruff`/`mypy`.

CHANGES REQUIRED
