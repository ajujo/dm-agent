# SPEC R1-04 — Selector persistente de campaña y retirada de `campaña_activa` como mecanismo principal

- **Ticket:** R1-04 (BACKLOG R1), R1.4 (PLAN_FASES)
- **Depende de:** R1-01 ✅ (`e260830`…), R1-02 ✅ (`3f8ef5b`…), R1-03 ✅ (`5b57df1..6258bf9`), R0-03 ✅, R0-04 ✅
- **Estado:** **v7 — `APPROVED FOR PLANNING` por el spec-review de la ronda 7 (0 BLOCKING).**
  Siete rondas de review adversarial: ronda 1 `CHANGES REQUIRED` (3 BLOCKING + 7 NON-BLOCKING), ronda 2
  (8 CLOSED + 2 PARTIAL + 8 nuevos N1–N8), ronda 3 (0 BLOCKING + 7), ronda 4 (0 BLOCKING + 7),
  ronda 5 (0 BLOCKING + 7), ronda 6 (0 BLOCKING + 4), y **ronda 7 `APPROVED FOR PLANNING`**
  (0 BLOCKING + 1 PARTIAL de higiene + 4 NON-BLOCKING). **Ningún hallazgo de ninguna ronda tocó el
  diseño**; desde la ronda 4 los hallazgos fueron exclusivamente de texto. La aprobación es del
  `spec-reviewer` de la ronda 7, no de este documento: se registra con su veredicto literal. El
  precedente del repo (R1-01/02/03 aprobadas con residuales no bloqueantes) se cumple con margen:
  aquí los residuales de las rondas 5–7 están barridos y auditados. **Frontera: la SPEC queda
  aprobada; el PLAN es el siguiente artefacto y NO se ha escrito.**

- **HEAD de partida:** `ba66634` (rama `feat/r1-04-selector-campana`; `main` con R1-03 fusionado)
- **ADRs implicados:** ADR-0008 (contenedor `Campaña` y su perímetro de mutación) — este ticket
  lo **respeta y no lo modifica**; ADR-0006 (mutación validada + evento) — se **cita** para el
  límite del nuevo escritor. No se crea ADR nuevo en este ticket: las dos decisiones de diseño
  (§4, §5) son de forma, no de patrón global, y el roadmap las retira (R1-06 / R9).

---

## Errata de la v1 — qué cambió tras el spec-review 1

La ronda 1 devolvió `CHANGES REQUIRED` con **3 BLOCKING + 7 NON-BLOCKING**. Reproduje los diez
contra el árbol; **los diez eran válidos**. Los tres bloqueantes eran conceptuales (un camino de
escritura inexistente, un error que no llega a la CLI, y una consecuencia de producto no
declarada); los siete restantes eran mecánica de guardas, conteos y citas.

| id | hallazgo | verificación propia | qué cambió |
|---|---|---|---|
| **F1** | **BLOCKING.** La spec prometía un *selector persistente* que «sobrevive entre arranques» pero **ningún camino productivo escribía el artefacto**: el resolver solo lo lee, `--campaña` no lo persiste, y §6.1 prohíbe al legacy promoverlo. El defecto de §2 («no hay forma de elegir campaña sin editar a mano un fichero») se **trasladaba** de `config/proyecto.json` a `seleccion_campaña.json` en vez de eliminarse. Además dejaba G-S con blanco insatisfacible (`grep -n guardar_seleccion …` en la spec → solo definición y menciones, cero llamadores) | `grep -n "guardar_seleccion_de_campaña"` sobre la spec: 4 líneas, ninguna un llamador; y el resolver (§5.2) solo invoca `cargar_seleccion_de_campaña` | **§5.4 reescrito: `--campaña` PERSISTE la selección** tras resolverla con éxito (§5.4.1), con contrato de fallo de escritura (§5.4.2); G-S blanco pasa a «exactamente un módulo **escribe** el artefacto y es `estado/seleccion.py`» (§8.2); §0.1 alinea la promesa con el mecanismo |
| **F2** | **BLOCKING.** §7 afirmaba que `cli.py` «captura» el error de resolución; `cli.py:45` captura **solo** `ErrorLLM`, y `ErrorEstado` **no** deriva de `ErrorLLM` (`gestor.py:66`, `cliente.py:39`). Un `--campaña` inválido imprimiría **traceback**, contra §5.5 y contra el precedente `tests/test_cli.py:102-108` («No se pudo iniciar», sin `Traceback`, `code == 2`) | `sed -n '43,48p' src/dm_agent/cli.py` → un solo `except ErrorLLM`; `grep class ErrorEstado` → padre `Exception` | **§5.4.3 nuevo**: `cli.py` gana `except ErrorLLM` **y** el error de resolución, con `return 2` y sin traceback; el padre de `ErrorSeleccionInvalida` **se decide en la spec** (D-10), no se deja al plan; T-CLI-6 nuevo espejo de `test_cli.py:102-108` |
| **F3** | **BLOCKING.** `--campaña` exige `meta.json` válido (§5.3) y **las cuatro campañas reales son legacy** (§1.5): el flag rechaza el 100% de los datos reales, mientras `main([])` arranca con ellas por el paso 3. La spec no lo declaraba como limitación ni lo ponía en §11/§12 | `for d in storage/campañas/*/; do ls "$d"; done` → ninguna con `meta.json` | **§5.7 nuevo**: «hasta R1-06, `--campaña` no acepta ninguna campaña real»; **R-9** en §12; **C-13** de aceptación; y la decisión de producto sobre aceptar legacy en el paso 1 se **señala en §11.6** (no se elige arbitrariamente) |
| F4 | §1.8 decía «un módulo con escritor `*_por_texto` **entra** en `ESCRITORES_ESTADO_DE_CAMPAÑA`, **hace fallar `len == 6`**, **mueve `_MARCAS_ESCRITURA_SIN_LOG`**, rompe G-L3». Falso en tres puntos: el vocabulario es **literal humano** (`:453-460`); lo que se pone rojo es la **igualdad** `_definiciones_de_escritores() == vocabulario` (`:2746`), no el literal; `len == 6` (`:2748`) aserta **el literal**, y solo falla **después** de editarlo; `_MARCAS_ESCRITURA_SIN_LOG` (`:529`) contiene los seis literales y `_permitidores_escribir_sin_log` (`:532-556`) escanea **texto**, así que un módulo nuevo con otro nombre **no mueve** el conjunto de seis módulos | `sed -n '2743,2749p'` y lectura de `:529`,`:532-556` | §1.8 cierre reescrito con el mecanismo real; §8.1 parentética alineada |
| F5 | `ALLOWLIST_PRIMITIVOS` **no** es «el permiso de R4»: `_auditar` (`:616-631`) **salta el fichero entero** (`continue`) para todo archivo del allowlist, así que la entrada exime de **R1–R8 y GL**, no solo de R4. La spec lo presentaba como permiso de R4 y ofrecía «R4/G-X lo reconocen» como mitigación de R-2, cuando R4 **deja de mirar** el módulo | `sed -n '616,631p'` → `if _relativo(...) in allowlist: continue`; `_auditar_arbol` pasa `ALLOWLIST_PRIMITIVOS` como allowlist global (`:702-706`) | §4.3/§8.1 declaran el **alcance de la exención** y por qué es aceptable (módulo de lectura sobre un artefacto); G-S pasa a **cubrir el hueco** (blanco exige que el módulo escriba **solo** el artefacto y ningún `*_por_texto`/mutador); se cita `test_las_seis_familias_mutantes_quedan_auditadas` (`:851-865`) como el guard que en `herramientas/` impide exactamente esto |
| F6 | La taxonomía de errores se contradecía: §4.6 decía «cinco estados» y «cuatro tipos», C-5 «cinco estados de error», y §5.1/§12 R-7 usaban **otra** taxonomía de cuatro estados de campaña. En realidad hay **dos familias** (estados de lectura del artefacto vs estados de campaña) y **una o dos** clases de excepción, no cuatro | lectura de §4.6/§5.1/C-5 | §4.6 reescrito: **dos tablas** (lectura del artefacto / resolución de campaña), **D-10** fija el número de tipos de excepción; C-5 reformulado como «salidas distinguibles» |
| F7 | El algoritmo de §5.2 no era implementable tal cual: `-> str` pero el paso 3 devuelve `None` (y D-6 depende de ese `None`); `seleccion_guardada` se declaraba como parámetro y el paso 2 lo ignoraba (relee con `cargar_...`); `listar_campañas`/`campañas_ilegibles` se declaraban **sin receptor ni raíz**, aunque §8.3 se apoyaba en métodos de `GestorEstado` | lectura de §5.2/§5.1/§8.3 vs `gestor.py:551-556`,`:416` | §5.2 reescrito: `-> str \| None`, **quién** levanta el error de D-6 (el llamador, §5.2.1), se **elimina** `seleccion_guardada` (una sola fuente), y los enumeradores pasan a métodos con `self`/raíz; §8.3 alinea el precedente con lo que `aventuras_ilegibles` **devuelve** (`list[Path]`, no pares) |
| F8 | Nueve citas desviadas, dos de ellas con consecuencia: `config/validacion.py` (ruta real `src/dm_agent/config/validacion.py`; el comando citado **no ejecuta**) y **C-9 vacuo** (`git diff --stat config/validacion.py` pasa aunque cambie el validador real); «ARQUITECTURA §11» cuando el texto está en `:66`, sección **§3**; «19 lecturas» de `self.campaña_id` cuando son **18 lecturas + 1 asignación = 19**; `AUTORIZADOS_A_ESCRIBIR` exacto-2 atribuido a G-L2 cuando es de `ALLOWLIST_ESCRITORES` (`:648-659`); el invariante llamado **H7** colisiona con la decisión abierta H7 (`DECISIONES_ABIERTAS.md:33`) y no existe en R1-01/02/03 | todas con `sed -n`/`grep -c` | las nueve recolocadas; C-9 re-anclado a la ruta real; H7 → **I-9**; los conteos corregidos a 18 lecturas |
| F9 | Superficies documentales no enumeradas: R1-01 R-12 pidió que la obligación de registrar las cuatro campañas «quede escrita en el backlog» y `docs/BACKLOG.md:187-190` sigue diciendo «se propone, no está aceptado»; y D-6 (quitar `campana_demo`) falsifica `docs/memoria/cierre_sesion.md:70,184` y `docs/memoria/contexto.md:78-87`, ninguno listado en §10 | `sed -n '187,190p' docs/BACKLOG.md`; `grep -rn campaña_activa docs/memoria/*.md` | §10 gana `docs/BACKLOG.md` (ratificar la regla + ceder el registro a R1-06) y los **dos** `docs/memoria/*` |
| F10 | Faltaban las **gates exactas del repo** (ruff/mypy/`check_perfil`/`check_linea_base`/`make check`) y el **coste R0-04** de los bancos nuevos, que R1-02/R1-03 sí declaran. La única gate de R1-04 era `pytest` (C-12) | `grep -c ruff\|mypy\|check_linea_base` en la spec → 0, contra R1-03 §16 | **§17 nuevo** («Gates exactos del repo») y **§17.1** (coste R0-04: los bancos nuevos no re-anclan, con el motivo del diferencial) |

**La lección de la ronda 1, en una línea:** la spec acertó casi todas sus citas pero falló en lo
que definía su titular — **quién escribe** la selección — y en que un error de diseño se vea como
tal en la CLI (traza vs mensaje). Los siete no bloqueantes son, otra vez, mecánica de guardas y
conteos: el punto ciego predecible de un documento que se apoya en números de línea.

## Errata de la v2 — qué cambió tras el spec-review 2

La ronda 2 verificó las diez correcciones de la v1 y devolvió `CHANGES REQUIRED` con **8 CLOSED, 2
PARTIAL + 8 defectos nuevos**. Reproduje los diez estados y los ocho nuevos; **todos válidos**. La
lección es la de R1-03: en un documento que se autocorrige, el defecto se muda a **las correcciones**
— y aquí siete de los ocho nuevos son cifras, rutas o nombres puestos al reparar.

| id | hallazgo | verificación propia | qué cambió |
|---|---|---|---|
| **N1** (HIGH) | El módulo nuevo se llamaba `seleccion_campaña.py` (con ñ). Su propio commit base `8b8a060` **había renombrado** `esquemas/campaña.py → campana.py` por exactamente este defecto: en macOS el FS expone la ñ en NFD y el módulo deja de importarse | `git show --stat 8b8a060` → renombra `campana.py` por NFD; `ls src/dm_agent/esquemas/` → solo `campana.py`; cero nombres no-ASCII en `src/` | módulo renombrado a **`esquemas/seleccion_campana.py`** (ASCII); el artefacto de datos `storage/seleccion_campaña.json` conserva la ñ (se crea/lee con el mismo literal, no se importa) |
| **N2** | D-11 asignaba un fallo de **escritura** (disco/permisos) a `ErrorSeleccionInvalida`, que §4.6 define como clase de **lectura** de un fichero malformado | contraste D-11 (§5.4.2) vs la tabla (a) de §4.6 | D-11 pasa a **`ErrorResolucionCampaña`**; C-5 y §5.4.3 alineados |
| **N3** | C-13 decía «con solo campañas legacy, `--campaña` falla» pero medía con T-RES-3 (campaña **inexistente**) y T-RES-5 (paso 3), sin el caso central de F3: el flag apuntando a una legacy **existente** | lectura de C-13 vs T-RES-1..7 | **T-RES-8 nuevo** (`--campaña` → legacy existente ⇒ «no registrada; requiere migración (R1-06)»); C-13 lo nombra |
| **N4** | §5.4.1/§5.4.2 situaban la escritura «antes de construir la sesión» mientras §5.4.3/§7 sitúan la resolución **dentro de `__init__`** — implementado literal daría dos sitios de resolución (I-6) | contraste de §5.4.1 con §5.4.3/§7/§5.2.1 | §5.4.1 aclara que los tres pasos viven **dentro de `__init__`**; `cli.py` solo pasa y captura |
| **N5** | §4.5 citaba «§1.6 de io», que no existe (el módulo `io.py` no tiene secciones numeradas) | `grep §1.6 src/dm_agent/estado/io.py` → nada | reemplazado por la cita `estado/io.py:10-19` |
| **N6** | `\scambiado_no_debil` con una barra invertida espuria introducida por la corrección F10, corrompiendo el literal del conjunto de R0-04 | `python repr` de la línea → `'\\scambiado_no_debil...'` | corregido a `cambiado_no_debil` |
| **N7** | La parentética del `allowlist_por_regla` repetía `:616-620` y «exento de R1/R2» cuando el dict de `_auditar_arbol` concede R1/R2/**R3** | `sed -n '708,710p'` → el dict concede R1, R2 y R3 | actualizado a R1/R2/R3 exento, R4–R8+GL auditado, cita `:616-631` |
| **N8** | R-7 decía «cuatro estados de campaña, cuatro mensajes»; el cuarto estado (registrada) **no** produce mensaje | contraste R-7 con §5.1/§4.6(b) | R-7 → «tres estados de fallo, tres mensajes» |
| **F7 PARTIAL** | El fix quitó `seleccion_guardada` y arregló `-> str \| None`, pero §8.3/§11.2 seguían dejando la ubicación de los enumeradores «al plan» mientras §5.1/§10 ya los ponían en `gestor.py`; y T-RES-1 decía «`campañas_ilegibles` … con motivo» aunque el fix la dejó `list[Path]` | contraste interno §5.1/§8.3/§10/§11.2/T-RES-1 | §8.3 **fija** los enumeradores en `gestor.py` (solo el resolver queda a criterio); §5.1 aclara que el motivo lo deriva quien presenta; T-RES-8 cierra F3 |
| **F8 PARTIAL/REGRESSED** | C-9 seguía usando rutas sin `src/dm_agent/` (git falla o pasa en vacío); §1.1/§4.4 mantenían el comando no ejecutable `config/validacion.py`; y el renombre H7→**I-9** colisionó: R1-01 ya tiene un I-9 (`2026-09-12-r1-01-…:216`) | `git diff --stat estado/transicion.py` → exit 128; `grep -n I-9` en la spec R1-01 → `:216` | C-9 con rutas reales de `src/`; §1.1/§4.4 con la ruta real; invariante renombrado a **`I-R1-04-1`** (espacio de nombres propio, sin colisión posible) |

**La lección de la ronda 2, en una línea:** el defecto grave lo introdujo la corrección de un
defecto grave — el nombre ñ del módulo repetía el bug que el propio HEAD acababa de arreglar —, y el
resto de N's son cifras y rutas que las correcciones movieron sin medir. Es exactamente el patrón que
R1-03 nombró: en una spec que se autocorrige, verificar es un script, no una relectura.

## Errata de la v3 — qué cambió tras el spec-review 3

La ronda 3 cerró F8 y N1–N8, dejó F7 PARTIAL y devolvió `CHANGES REQUIRED` con **7 NON-BLOCKING**
(0 BLOCKING). Reproduje los siete; **los siete eran válidos**, y otra vez son **texto**: una
contradicción admitida y no corregida, una puerta a un segundo sitio de resolución, un span de
Markdown roto, una ruta corta superviviente y cuatro rangos de línea desviados. Cero impacto de
diseño.

| id | hallazgo | verificación propia | qué cambió |
|---|---|---|---|
| **G-1 (F7 residual)** | T-RES-1 seguía pidiendo `campañas_ilegibles` «con motivo» mientras §5.1 firma `-> list[Path]` **y** §5.1 ya admitía la contradicción sin corregirla | `sed -n '955p'` vs `:480-481` | T-RES-1 reescrito: el enumerador devuelve `Path`, el motivo lo deriva quien presenta |
| **G-2** | §5.2 ofrecía «o si el paso 3 se resuelve en `SesionInteractiva`», contradiciendo §5.2.1/§6.2/§11.2 y creando un segundo sitio de precedencia (I-6) | contraste §5.2:531-532 con §5.2.1/§11.2 | §5.2 fija que el resolver es el único sitio; solo el nombre del parámetro queda a criterio |
| **G-3** | G-S como rama del escáner sujeta al allowlist global **nunca vería** `estado/seleccion.py`, así que el Negro 4 sería insatisfacible | `_auditar` hace `continue` antes de aplicar reglas (`test_auditoria:627-629`) | §8.2 exige que G-S sea test dedicado o use `allowlist_por_regla` sin el módulo |
| **G-4** | La corrección de N6 rompió el span inline: `` `{nuevo, sin_cambio, `` / `` `cambiado_no_debil}` `` partidos por un salto de línea | lectura de la línea 1086-1087 | span unido en una línea |
| **G-5** | §0.3.2 (línea 121) seguía con `config/validacion.py` sin el prefijo `src/dm_agent/` (F8 anotó §1.1 y §4.4 pero no §0.3.2) | `ls config/` → sin `validacion.py` | ruta real |
| **G-6** | Cuatro rangos de línea desviados: `bucle.py:177-178` (real 178-179), `:185-190` (real 185-193), `:293-320` (real 293-315), `test_auditoria:851-865` (def en 853) | `sed -n`/`awk` | los cuatro recolocados |
| **G-7** | T-RES-8/C-13 daban el mensaje con guillemets como si fuera literal; el literal del árbol no lleva esa puntuación | `gestor.py:492-496` | T-RES-8 pasa a **aserto de subcadena** de dos fragmentos |

**La lección de la ronda 3, en una línea:** con los bloqueantes ya cerrados, la ronda 3 solo
encontró lo predecible en un documento autocorregido tres veces — una contradicción que la propia
corrección nombró sin arreglar, una ruta corta que sobrevivió a su propia errata y cuatro rangos
movidos—. Ningún hallazgo tocó el diseño: el modelo de selección, el resolver, la precedencia, las
decisiones D-1…D-12 y G-S se mantienen intactos desde la v2.

## Errata de la v4 — qué cambió tras el spec-review 4

| id | hallazgo | verificación propia | qué cambió |
|---|---|---|---|
| **G-6 residual** | §1.8 seguía con `test_auditoria:851-865` (def en 853), mientras §4.3 ya decía `:853-865` | `grep -n 'def test_las_seis_familias'` → 853 | §1.8 recolocado a `:853-865` |
| **G-7 residual** | La cita del literal pasó a `gestor.py:492-496` pero el texto está en **496-498**; y §5.3/C-13 mantenían el mensaje con guillemets como si fuera literal | `sed -n '492,498p'` | cita `496-498`; §5.3/C-13/T-RES-8 pasan a **aserto de subcadena** |
| **H-1** | §9 numeraba `I-1…I-8` como serie de R1-01 y no casaba: «I-2» decía el gate de versión (R1-01 **I-7**), «I-3» decía el primer tercio de R1-01 **I-5** | `sed -n '176,198p'` de la spec R1-01 | §9 re-etiquetado con el **id real** de su spec (`R1-01 I-n` o `AGENTS.md §n`) + nota de la corrección |
| **H-2** | El negro 3 de G-S ofrecía «o en `AUTORIZADOS_A_ESCRIBIR`», rama que **no** da rojo propio en G-L2 (G-L2 solo prohíbe `herramientas/` y exige `PERMITIDOS_GL == AUTORIZADOS_A_ESCRIBIR`, y ambos son el mismo objeto `:149`) | `sed -n '2823,2837p'` | negro 3 usa **solo** `ESCRITORES_ESTADO_DE_CAMPAÑA` (rojo real); la rama de `AUTORIZADOS_A_ESCRIBIR` se retira o exige una llamada ajena |
| **H-3** | Ningún banco que escribe el artefacto estaba obligado a aislar el storage; un test dejaba `seleccion_campaña.json` en `./storage` y `test_smoke.py:26` pasaba a fallar de forma no determinista | `test_smoke.py:20` es el único monkeypatch de `_dir_sesiones` | §17 exige `storage_dir` temporal para T-SEL/T-CLI-2/7/8 (AGENTS.md §16) |
| **H-4** | §5.1 seguía ofreciendo «el enumerador devuelve `list[tuple[Path, str]]`», contradiciendo T-RES-1 y la firma | contraste §5.1 vs T-RES-1 | tuplas **descartadas**; el enumerador devuelve `list[Path]` |
| **H-5** | Dos citas del mensaje con puntuación de guillemets que el árbol no tiene | `gestor.py:496-498` | todas las citas del mensaje pasan a subcadenas |

**La lección de la ronda 4, en una línea:** con los bloqueantes cerrados desde la v2, las rondas 3 y
4 solo encuentran lo predecible en un documento que se autocorrige — una etiqueta de invariante que
nunca fue la de su fuente, un negro que se creía rojo y era verde, un test que contaminaba el storage
compartido y citas movidas—. Cero diseño. Es exactamente el patrón que R1-03 nombró en su ronda 4.

## Errata de la v5 — qué cambió tras el spec-review 5

| id | hallazgo | verificación propia | qué cambió |
|---|---|---|---|
| **I-1** | §0.3.1 seguía citando los ids retirados `(I-1, I-2, I-3.)`, que en v5 §9 ya no existen y colisionan con la serie de R1-01 | `grep -n '(I-1, I-2, I-3'` | §0.3.1 cita el id real (`esquemas/campana.py` v1) |
| **I-2** | §9 fila 4 etiquetaba con `I-2` un texto que es R1-01 **I-3** («mutación por conmutador con evento»); R1-01 I-2 es «un escritor, solo dos módulos» | `sed -n '180p;185p'` de la spec R1-01 | fila re-etiquetada `R1-01 I-4` / **`I-3`** |
| **I-3** | La nota de §9 decía «verificado en `:176-198; I-7 gate de versión`», pero **I-7 está en `:206`** (fuera del rango) | `grep -n 'I-7'` → :206 | nota re-anclada a las líneas exactas (`I-1 :176` … `I-7 :206`, `I-8 :209`) |
| **I-4** | Cross-references «`F4/F5/F6/F7 de la ronda 4`», un espacio de ids que no existe: la ronda 4 usa `H-1…H-5` | contraste con la errata v4 | las referencias vivas pasan a `H-n` |
| **I-5** | §17 reiteraba el defecto de span roto que G-4 había cerrado en la ronda 3: `` (F6 de la ronda 4,` `` / `` `aislamiento`). `` | lectura de la línea | span unido |
| **I-6** | La errata F9 decía «los **tres** `docs/memoria/*`» y §10 lista **dos** | `grep -rn campana_demo docs/memoria/` → 2 ficheros | corregido a **dos** |
| **I-7** | T-ES-4 agrupaba `""` bajo «nombre simple», pero `""` lo atrapa `CadenaNoVacia` antes que el validador de nombre simple | `esquemas/comun.py:10-13`; precedente `tests/test_campaña_esquema.py:56-62` | T-ES-4 separa los dos casos y sus dos mensajes |

**La lección de la ronda 5, en una línea:** es la misma que la de la ronda 3 — corregir un defecto de
etiquetado (`H-1`) introduce otro (una sub-fila mal etiquetada y una cita que no cubre su invariante),
y una corrección de texto (`§17`) reintroduce el span roto que la ronda antes había arreglado. Cero
diseño tocado en cinco rondas.

## Errata de la v6 — qué cambió tras el spec-review 6

| id | hallazgo | verificación propia | qué cambió |
|---|---|---|---|
| **J-1** (I-5 residual) | La propia errata de v6 introdujo el defecto que denunciaba: la celda I-3 tenía 11 backticks (impar) y partía el span | `pandoc -f gfm` sobre la celda | span reequilibrado |
| **J-2** | Tres cross-refs vivas citaban `F-n de la ronda 3`, espacio que no existe (la ronda 3 usa `G-1…G-7`); además colisionaban con los `F-n` de la ronda 1 | contraste con las tablas de errata | `F2/F3/F1 de la ronda 3` → `G-2/G-3/G-1` |
| **J-3** | Ids de invariante desnudos (`/ I-6`, `(I-6)`, `(I-4)`, el segundo id de la fila 4) colisionan con el espacio de la propia errata (I-1…I-7 = ronda 5) | `grep -n` | prefijados `R1-01 ` donde son de R1-01 |
| **J-4** | El preámbulo (`HEAD de partida`, `ADRs implicados`) estaba varado entre tablas de errata, y las errata no eran cronológicas | `grep -n '^## Errata'` | preámbulo movido al encabezado; errata en orden v1→v6 |
| **J-5** | Observaciones del review: «seul» (galicismo), `§5.4.1.2` inexistente, y la errata I-4 afirmaba una referencia `H-5` que no existe | `grep -n` | los tres corregidos |

**La lección de la ronda 6, en una línea:** idéntica a la 3 y la 5 — la errata que documenta un
defecto reintroduce el defecto — y confirma el patrón de R1-03: superada la ronda 4, verificar un
documento que se autocorrige es un script (contar backticks, resolver ids, parsear tablas), no una
relectura.

## Errata de la v7 — aprobación y barrido final (spec-review 7)

El spec-review de la ronda 7 devolvió **`APPROVED FOR PLANNING` con 0 BLOCKING, 1 PARTIAL de
higiene y 4 NON-BLOCKING**. Los cinco se reprodujeron contra el árbol y **los cinco eran válidos**;
se aplicaron todos:

| id | hallazgo | qué cambió |
|---|---|---|
| F1 (J-3 residual) | Cuatro ids `I-6`/`I-4` desnudos en prosa viva colisionaban con el espacio de la errata de la ronda 5 | prefijados `R1-01 ` |
| F2 | §16 seguía listando la «ronda 6» como pendiente | §16 marcado como cerrado hasta la ronda 7 y el paso 8 declarado no-bloqueante |
| F3 | §0 citaba `BACKLOG.md:187-189` para un texto que llega a `:190` | `:187-190`, con el desglose del rango |
| F4 | Falta línea en blanco entre la errata v1 y el encabezado de la v2; la errata J-4 decía «v1→v5» habiendo seis | los dos corregidos |
| F5 | El namespace `G-n` se usa en §14 (re-verificación) **y** en la errata de la ronda 3 (hallazgos), con contenidos distintos | se deja constancia (las referencias vivas desambiguán «§14 G-n» vs «G-n de la ronda 3») |

**Veredicto literal de la ronda 7: `APPROVED FOR PLANNING`.** El diseño (D-1…D-12, §4.6, §5.2/§5.3,
§8.2, §8.3) se re-verificó intacto y mutuamente consistente; las 66 citas `file:line` resuelven y
están en rango; 15 tablas sin filas inconsistentes; cero spans inline sin cerrar. **La SPEC queda
aprobada; el siguiente artefacto es el PLAN, que NO se ha escrito en este ticket.**

---

## 0. Alcance canónico demostrado

Fuentes, en el orden de autoridad de `docs/BACKLOG.md:1-4` (`VISION.md` → `D-VISION-*` →
`GLOSARIO.md`; `PLAN_FASES`/`BACKLOG` como derivados operativos):

| Fuente | Qué dice de R1-04 |
|---|---|
| `docs/BACKLOG.md:216` | **R1-04 — Selector de campaña** · aceptación «`campaña_activa` deja de ser mecanismo principal» · dep. R1-01 · AUTO · P0 |
| `docs/PLAN_FASES.md:184-185` | «**R1.4 [AUTO]** Selector **persistente** de campaña; retirar `campaña_activa` hardcodeada como mecanismo principal.» |
| `docs/BACKLOG.md:187-190` | «**Heredado por R1-04 (se propone, no está aceptado):** el selector itera solo [directorios con `meta.json`]» (`:187-188`). «Heredado por R1-06: las cuatro campañas reales … no tienen `meta.json`.» (`:189-190`) |
| `docs/ARQUITECTURA.md:66` | Estado actual: «sigue sin selector persistente (R1-04); `campaña_activa` en config» |
| `doc/specs/2026-09-12-r1-01-…:203` (I-5) | «Requisito que este ticket le deja a R1-04 (§11): **el selector itera solo directorios con `meta.json`**; `existe_campaña` es una puerta de validación de escritura, no un listado.» |
| `doc/specs/2026-09-12-r1-01-…:612,621-622` | «el selector itera **solo directorios con `meta.json`**… la obligación de *registrar* las campañas heredadas se **propone**». «No entra: … selector persistente ni `--campaña` (R1-04), `checkpoint.json`/autosave (R1-05) … `storage/_backups/` (R1-06).» |
| `doc/specs/2026-09-12-r1-01-…:890-892` (R-12) | «El handoff a R1-04 es honesto pero **incompleto por diseño**: si R1-04 filtra el selector por `meta.json` y nadie acepta la obligación de registrar, las 4 campañas reales no aparecerán.» |
| `doc/specs/2026-09-15-r1-03-…:186,207-210` | R1-04 = «selector persistente de **campaña**». **No** entra en R1-03: menú/flujo interactivo al arrancar, cambiar `campaña_id`, `--campaña`. D-VISION-03 («elegible al arrancar») es R1-04/R9. |
| `docs/BACKLOG.md:411` | R9-05 «Selector runtime · Cambiar perfil sin editar config» — la UX/selección en caliente es **R9**, no R1-04. |
| `docs/DECISIONES_ABIERTAS.md` | solo abre H1–H8 (gates R2–R9): **nada humano bloquea R1-04** |

### 0.1 Qué promete el título y qué no

Promete: un **selector persistente** (el jugador/operador puede fijar qué campaña se juega con
`--campaña`, y ese hecho **sobrevive entre arranques** — §5.4.1 define la escritura), la **retirada
de `campaña_activa` como mecanismo principal**, la resolución de campaña al arrancar con
precedencia explícita y errores accionables, y el cableado de `SesionInteractiva` para consumir la
campaña resuelta.

**Límite operativo declarado (§5.7):** hasta que R1-06 registre las campañas reales, `--campaña`
**no acepta** ninguna de las cuatro campañas existentes (todas legacy, §1.5). La vía operativa
hasta entonces sigue siendo el fallback legacy (paso 3).

No promete: una **UI** de selección (menú, listado interactivo). Eso es R9. No promete cambiar de
campaña **dentro** de una sesión (§7). No promete reparar `meta.json` corruptas (R1-05) ni
**registrar** las campañas heredadas (R1-06).

### 0.2 Fronteras con las subfases hermanas

| Ticket | Entrega | Qué **no** es de R1-04 |
|---|---|---|
| R1-01 ✅ | contenedor `Campaña` v1, `meta.json`, `existe_campaña`/`cargar_campaña`/`ruta_meta` | la elección de qué campaña se juega |
| R1-02 ✅ / R1-03 ✅ | ciclo de `Aventura` y sus cinco tools | — (ortogonales) |
| **R1-04** | **selección persistente + resolución + `--campaña` + retirada de `campaña_activa` como mecanismo principal** | ver §0.3 |
| R1-05 | checkpoint/autosave coherente | reparación/limpieza de una `meta.json` ilegible |
| R1-06 | reanudar último checkpoint + migrar storage real con backup | **registrar** las cuatro campañas heredadas (crear su `meta.json`) |
| R9 | selector runtime / cambio en caliente / UI | **cualquier UX interactiva de selección** |

### 0.3 Explícitamente fuera de alcance

1. **Ningún campo nuevo en `Campaña`.** Sin `activa`, sin `seleccionada`, sin puntero. Cero bump
   de `VERSION_ESQUEMA_CAMPAÑA`, cero `Campaña` v2, cero `scripts/migraciones/` de `Campaña`.
   (§0.3.1; cero campo nuevo, cero bump, cero migración de `Campaña`, coherente con el id real
   `esquemas/campana.py` v1 de §9).
2. **Ningún cambio a `config/proyecto.json`** ni a su `version`; en particular **no** se escribe
   `campaña_activa` en runtime (§4.4, §6). `src/dm_agent/config/validacion.py` **no** gana validación de
   `campaña_activa`: la clave se vuelve legacy, no se promueve.
3. **Ningún menú/listado interactivo de selección.** `--campaña` exige argumento; sin argumento,
   error estándar de `argparse`. La enumeración existe **interna** para validar y para mensajes
   accionables (§5), no como UX.
4. **Ningún cambio de campaña en una sesión ya iniciada.** Una instancia de `SesionInteractiva`
   resuelve su campaña **una vez**, al construir, y permanece estable (§7).
5. **Ninguna reparación de `meta.json` ilegible** (R1-05), **ningún registro** de campañas
   heredadas (R1-06). R1-04 las **informa**, no las toca.
6. **Ninguna tool `campaña.*`.** Ni toolset nuevo, ni tool invocable por el LLM. La selección es
   una decisión de **arranque**, no una acción de juego.
7. **Ninguna skill nueva**; ningún toque a `skills/`.
8. **Ninguna llamada a un LLM** por este mecanismo.

### 0.4 Diferencia entre «deja de ser principal» y «se elimina»

La aceptación literal es «`campaña_activa` **deja de ser mecanismo principal**». R1-04 la
degrada a **fallback legacy de transición**, acotado (§6). Retirarla del todo es R1-06 (cuando
las campañas estén registradas y exista una selección persistida real) o un ticket de limpieza
posterior; §6.4 fija la **condición de retirada**. Decir aquí «se elimina» sería la afirmación
sin rojo que este repo ya sabe que no se sostiene.

---

## 1. Estado actual probado

Todo lo de esta sección es **ejecutado contra el árbol en `ba66634`**, no recordado.

### 1.1 El único lector productivo de `campaña_activa`

```
$ grep -rn "campaña_activa" src/
src/dm_agent/nucleo/bucle.py:258:        self.campaña_id = self.proyecto.get("campaña_activa", "campana_demo")
```

**Una** ocurrencia, y es la asignación del único `self.campaña_id` del proceso. El comentario de
`:256` ya la nombra: `# Memoria narrativa inyectable (F4.3). Campaña activa: config o "campana_demo".`

La clave está fijada a mano en `config/proyecto.json:8` (`"campaña_activa": "campana_demo"`).
`src/dm_agent/config/validacion.py` **no** la valida (`grep -n "campañ\|campana"
src/dm_agent/config/validacion.py` → sin resultados; el comando de la v1 usaba la ruta corta
`config/validacion.py`, que **no existe** y por tanto no ejecutaba — F8b). `tests/test_config.py:11-16`
**no** la menciona (solo exige `version==1` y las claves
`nombre_proyecto`, `perfil_por_defecto`, `max_iter_turno`, `rutas`). Es decir: la clave es
**retirable del JSON real sin romper ningún test** (§14 G-1).

### 1.2 `SesionInteractiva`: la campaña se fija una vez y no se mueve

`SesionInteractiva.__init__` (`bucle.py:185-193`) es keyword-only:
`(*, perfil=None, config_dir=None, debug=False, http_client=None, storage_dir=None)`.
**No** recibe campaña. Su única asignación de campaña es `bucle.py:258`. Las **18 lecturas** de `self.campaña_id` (más **1** asignación, `:258`, = 19 ocurrencias de
`self.campaña_id`; `grep -c` da 19) son: `:271` (`_reparar_arranque`), `:329` (`AgenteDM(campaña_id=…)`), `:390`,
`:411`, `:466`, `:484`, `:501` (cierre de sesión y display), `:552`, `:571`, `:579`, `:589`,
`:599`, `:612`, `:623`, `:634`, `:648`, `:660`, `:666` (comandos de conveniencia del REPL). **Ninguna
la reasigna** (§7 hecho probado).

### 1.3 La CLI actual no conoce campañas

`cli.py:17-36` declara exactamente `--version` (`:22`), `--perfil` (`:23-27`), el grupo mutuamente
excluyente `--nueva`/`--continuar` (`:28-34`) y `--debug` (`:35`). `main()` (`:39-55`) construye
`SesionInteractiva(perfil=args.perfil, debug=args.debug)` (`:44`) **sin** campaña, captura solo
`ErrorLLM` (`:45`, mensaje + `return 2`) y luego `if args.continuar: ctx.continuar_ultima() else:
ctx.nueva_sesion()` (`:50-53`), y `repl(ctx)` (`:55`).

`--nueva`/`--continuar` son **ortogonales** a la campaña: las sesiones viven **por proyecto**, no
por campaña (`_dir_sesiones` = `_raiz_storage(...) / "sesiones"`, `bucle.py:178-179`; `storage/sesiones/`
es plano). `--campaña` solo cambia qué campaña leen/escriben el `AgenteDM` construido y los
comandos de conveniencia.

### 1.4 Enumeración: no existe

`GestorEstado` (`gestor.py`) tiene `ruta_campaña` (`:249`: `raiz / "campañas" / id`),
`existe_campaña` (`:258`: `ruta_campaña(id).is_dir()`), `cargar_campaña` (`:479`), y accessors
por id. **No** existe `listar_campañas` ni ningún código que itere `campañas/`. El precedente de
enumeración más cercano es `listar_fichas` (`:551-556`), que globa `fichas/*.json` **dentro** de
una campaña, no contenedores.

### 1.5 Las cuatro campañas reales son legacy

```
$ ls storage/campañas/
campana_bench_a  campana_demo  campana_qa_turno  campana_tyr
```

**Ninguna** tiene `meta.json` ni `aventuras/` (verificado dir a dir). `storage/` está
**gitignorado** (`.gitignore`: `storage/` bajo «Runtime data»), así que esta lista es
**mutable y de máquina**: un `git archive` no la reproduce. Lo que sí es invariante de diseño es
que **existen campañas sin `meta.json`** y que `cargar_campaña` sobre una de ellas lanza
`ErrorEstadoNoEncontrado` nombrando «migración» (`gestor.py:491-497`), nunca «corrupta».

### 1.6 No hay artefacto de estado de aplicación

```
$ grep -rn "seleccion\.json\|activa\.json\|state\.json\|\.dm-agent" src/ config/
(sin resultados)
```

`storage/` no tiene ningún `.json` suelto en su raíz (`find storage -maxdepth 1 -type f` → vacío);
tiene `campañas/`, `personajes/`, `sesiones/`, `_backups/`. `config/` tiene `modelos.json`,
`perfiles.json`, `proyecto.json`, `tonos/`. **No existe precedente** de un fichero de estado de
proyecto. R1-04 lo introduce (§4).

### 1.7 El sumidero de eventos es **por campaña**

`RegistroEventosEstado.ruta_eventos(campaña_id)` = `raiz / "campañas" / campaña_id /
"eventos.jsonl"` (`src/dm_agent/estado/eventos.py:49-50`). **No hay log de eventos a nivel de
proyecto** (`src/dm_agent/nucleo/eventos.py` es un bus en memoria, no un log en disco). «Qué campaña
está seleccionada» es un hecho de **proyecto**, sin log donde auditarse hoy (§4.2).

### 1.8 El perímetro de mutación está auditado

`tests/test_auditoria_rutas_mutacion.py` es un escáner AST con las guardas G-B1, G-B2, G-C1,
G-C2, G-E1, G-L, G-L2, G-L3, G-X y las reglas R1–R8. Los hechos que R1-04 tiene que respetar:

- **R4** (`:390-391` llamada; `:435-440` import): importar
  `_escribir_json_atomico`/`_escribir_lista_atomico` fuera de `ALLOWLIST_PRIMITIVOS` (`:74-87`) →
  marca. Cualquier llamada a los primitivos en un módulo no listado → marca. **Es la única regla
  que dispara por importar/llamar el primitivo**: R1/R2/R3/R5/R6/R7/R8 y GL miran otras formas
  (`GL` solo dispara con nombres que casan `_VERBO_ESCRITOR`, `:475`) — verificado leyendo el
  `visitor` entero.
- **`ALLOWLIST_PRIMITIVOS` es una exención de fichero ENTERO, no «el permiso de R4».**
  `_auditar` (`:616-631`) hace `if _relativo(archivo, raiz) in allowlist: continue`: el archivo
  listado **no se mira con ninguna regla** (ni R1–R8 ni GL). `_auditar_arbol` pasa
  `ALLOWLIST_PRIMITIVOS` como ese allowlist global (`:702-706`). Consecuencia: meter
  `estado/seleccion.py` ahí lo vuelve **invisible a todo el escáner**, y por eso el §8.2 **tiene**
  que cubrir el hueco con G-S (no basta con «R4 lo reconoce»: R4 deja de mirarlo).
- **G-X** (`:2680-2691`): toda ruta de `ALLOWLIST_PRIMITIVOS` debe **existir** en disco.
- **G-E1** (`:2612-2631`): `_escritores_de_gestor_estado()` (públicos de `GestorEstado` que
  terminan en un primitivo atómico, `:2595-2610`) **`==`** `set(_ESCRITORES_SIN_EVENTO)` (`:564-575`).
- **G-L** (regla `:377-388`; blanco `:2708-2721`): una llamada `X.<escritor>` donde `<escritor>`
  casa `_VERBO_ESCRITOR = ^(?:guardar|escribir)(?:_.+)?_por_texto$` (`:475`) y `X` no es el dueño →
  marca; una llamada de módulo (`node.func.id` con la misma forma) fuera de `AUTORIZADOS_A_ESCRIBIR`
  (`:142`) → marca.
- **G-L3** (`:2762-2802`): `_permitidores_escribir_sin_log(SRC)` **`==`** el conjunto exacto de seis
  módulos `{estado/gestor.py, estado/transicion.py, estado/combate.py, estado/entidades.py,
  nucleo/bucle.py, nucleo/mutaciones.py}`. Ese conjunto se deriva de `_MARCAS_ESCRITURA_SIN_LOG`
  (`:529`), que es un literal `("transiciones_de_bucle",) + tuple(sorted(ESCRITORES_ESTADO_DE_CAMPAÑA))`
  y se busca **por texto** (subcadena) en líneas de código (`:532-556`).
- **G-L2** (`:2823-2837`): `PERMITIDOS_GL == AUTORIZADOS_A_ESCRIBIR` y ningún miembro empieza por
  `herramientas/`. **No** aserta que `AUTORIZADOS_A_ESCRIBIR` tenga exactamente dos miembros: la
  aserción `{"estado/transicion.py", "nucleo/mutaciones.py"} == ALLOWLIST_ESCRITORES` es de **otra**
  tabla (`:648-659`).
- **G-C2** (`:2418-2483`): el token `"meta"` **no** está en `ESCRITORES_ESTADO` ni en
  `ESCRITORES_AUTORIZADOS`; esta última es exactamente `{"fichas", "combates", "entidades",
  "estado_partida"}` (`:2477`).
- **Vocabulario humano** `ESCRITORES_ESTADO_DE_CAMPAÑA` (`:453-460`), **seis** literales con
  `len == 6` asertado en `:2748`, y `_definiciones_de_escritores()` (derivación por forma,
  `:484`) **`==`** ese vocabulario en `:2746`.
- **Guard análogo para tools** `test_las_seis_familias_mutantes_quedan_auditadas` (`:853-865`):
  aserta que ninguna familia mutante de `herramientas/` está en `ALLOWLIST_PRIMITIVOS`. Es el
  precedente de que «estar en el allowlist» = «no auditado por nada», y por eso §8.2 exige G-S.

**Consecuencia medida (no deducida):** un módulo nuevo cuyo escritor se llame
`*_por_texto` **no cambia el literal** `ESCRITORES_ESTADO_DE_CAMPAÑA` (es humano) ni hace fallar
`len == 6` (`:2748`) — lo que se pone rojo es la **igualdad** `_definiciones_de_escritores() ==
vocabulario` en `:2746`, porque la derivación por forma incluye el nombre nuevo. Y
`_MARCAS_ESCRITURA_SIN_LOG` / el conjunto exacto de seis módulos de G-L3 **solo se mueven si el
nombre nuevo se añade al vocabulario** (entonces su propia línea de código lleva la marca): un
módulo con otro nombre que no se añada no mueve G-L3. Un módulo nuevo cuyo escritor **no** tenga
forma `*_por_texto` no dispara G-L/G-E1/G-L3, pero **sí dispara R4** si importa el primitivo
atómico → obliga a una entrada en `ALLOWLIST_PRIMITIVOS` (G-X la valida y, por F5, lo exime de
todo el escáner). Ver §4.3, donde esta asimetría **decide** el diseño y no se esquiva.

---

## 2. Problema

Hoy no hay forma de elegir campaña sin editar a mano un fichero **versionado** de
configuración (`config/proyecto.json:campaña_activa`). Eso tiene tres defectos:

1. **La elección no es del jugador ni persiste por sí misma.** `--campaña` no existe; el valor
   está cableado en el repo (`"campana_demo"`).
2. **`config/` es artefacto de código, no estado de partida.** Escribirlo en runtime mezclaría
   configuración versionada con estado local de máquina, y lo obligaría a estar en `.gitignore`
   (hoy `config/proyecto.json` **no** lo está).
3. **No hay resolución validada.** La campaña activa se toma del config sin comprobar que exista
   como campaña **registrada** (`meta.json`); el fallback `"campana_demo"` es silencioso.

## 3. Objetivos

- **O-1** Introducir una **selección persistente** de campaña, en un artefacto de estado local
  separado de `config/` (§4).
- **O-2** Resolver la campaña al arrancar con una **precedencia explícita** y errores accionables
  (§5).
- **O-3** Añadir `--campaña <id>` a la CLI (§5.4).
- **O-4** Cablear `SesionInteractiva` para **consumir** la campaña resuelta en vez de leer
  `campaña_activa` (§7).
- **O-5** Degradar `campaña_activa` a **fallback legacy de transición**, acotado y retirable
  (§6), que **nunca** enmascara una selección explícita o persistida inválida (§5.3).
- **O-6** Introducir el escritor del artefacto **dentro de las auditorías**, con guarda y negros
  propios, sin añadirlo a las tablas de escritores de estado de campaña (§4.3, §8).

---

## 4. Modelo de persistencia de la selección

### 4.1 Artefacto y ruta física

Nuevo artefacto **estado de selección de campaña**, dueño único nuevo:

```
<raiz_storage>/seleccion_campaña.json
```

- Es **estado local de proyecto**, no configuración versionada: vive bajo `storage/` (ya
  gitignorado) y **nunca** bajo `config/`.
- **No es una campaña.** No lleva `meta.json`, no es directorio, **nunca** entra en la
  enumeración de campañas (§5.1): el enumerador globa **directorios** (`campañas/*/`), y un
  fichero suelto en la raíz de `storage/` no es directorio. Se deja esto escrito como invariante
  porque un fichero llamado `seleccion_campaña.json` junto a `campañas/` invita a confundirlo.
- **Decisión cerrada D-1:** se elige `storage/seleccion_campaña.json` (raíz de storage) y **no**
  `storage/campañas/_seleccion.json`, porque la selección es estado **global del proyecto** y no
  una entidad `Campaña`. El coste que esto evita: un artefacto dentro de `campañas/` obligaría a
  cada enumerador futuro a recordar excluirlo.

### 4.2 Sin evento

La escritura de la selección **no emite evento**. Motivo (decisión cerrada D-2): el único sumidero
de eventos es **por campaña** (`eventos.jsonl` de una campaña, §1.7), y «qué campaña está
seleccionada» es un hecho de **proyecto**. Fabricar un evento de campaña sería semánticamente
incorrecto (¿de qué campaña, si la selección es lo que la determina?). No se crea un log de
proyecto en R1-04: sería alcance nuevo sin caso de uso en este ticket.

**Esto se declara, no se esconde:** el artefacto de selección es un escritor **sin evento** y por
tanto **tiene que quedar reconocido por las auditorías** (§4.3, §8). No es una vía lateral.

### 4.3 Escritor, owner único y relación con las guardas

Nuevo módulo dueño del artefacto: **`src/dm_agent/estado/seleccion.py`** (capa `estado/`, junto a
`gestor.py`; no en `herramientas/`, no en `nucleo/`).

**Decisión cerrada D-3 — nombre y forma del escritor:**
`guardar_seleccion_de_campaña(raiz_storage, seleccion) -> Path` (y su lectura
`cargar_seleccion_de_campaña(raiz_storage) -> CampañaSeleccionada | None`).

- El escritor **no** se llama `escribir_..._por_texto` **por una razón semántica**, no para esquivar
  una guarda: el vocabulario `*_por_texto` (`test_auditoria:475`) nombra escritores de **estado
  autoritativo de una campaña** (`fichas/*.json`, `estado_partida.json`, `meta.json`,
  `aventuras/<aid>/meta.json`, `combates/<id>.json`, `entidades/*.json`). La selección **no es
  estado de campaña**, así que **no pertenece** a ese vocabulario ni a
  `ESCRITORES_ESTADO_DE_CAMPAÑA` ni a `ESCRITORES_ESTADO_DE_CAMPAÑA`-derived marks.
- El escritor **sí** escribe con el primitivo atómico `estado/io._escribir_json_atomico` (§4.5).
- **Consecuencia obligatoria, declarada:** el módulo `estado/seleccion.py` **debe** añadirse a
  `ALLOWLIST_PRIMITIVOS` (`test_auditoria:74-87`) para satisfacer R4; G-X valida que la ruta
  exista. **No** se añade a `AUTORIZADOS_A_ESCRIBIR` (G-L2 exige que `PERMITIDOS_GL ==
  AUTORIZADOS_A_ESCRIBIR`, y el conjunto exacto de dos miembros es de `ALLOWLIST_ESCRITORES`), **no**
  se añade a `ESCRITORES_ESTADO_DE_CAMPAÑA` (len 6 intacto), **no** define un método público de
  `GestorEstado` (G-E1 intacto).
- **Alcance real de esa entrada (F5):** `ALLOWLIST_PRIMITIVOS` **no** es «el permiso de R4»; es una
  **exención de fichero entero**. `_auditar` (`test_auditoria:616-631`) hace `continue` para todo
  archivo del allowlist antes de aplicar **ninguna** regla (R1–R8 ni GL), y `_auditar_arbol` pasa
  `ALLOWLIST_PRIMITIVOS` como ese allowlist global (`:702-706`). Es decir: meter
  `estado/seleccion.py` ahí lo vuelve **invisible al escáner entero**. Esto **es aceptable** y se
  declara: el módulo es pequeño, hace una cosa (un artefacto, un escritor) y no define ningún
  `*_por_texto` ni método de `GestorEstado`; pero **no** es aceptable dejarlo sin cobertura, así que
  §8.2 exige que **G-S cubra el hueco** que la exención abre (blanco: el módulo escribe **solo**
  `seleccion_campaña.json` y ningún otro fichero de estado; ningún otro módulo escribe esa ruta).
  El precedente de que esto es el modo de fallo conocido está en `herramientas/`:
  `test_las_seis_familias_mutantes_quedan_auditadas` (`:853-865`) aserta que ninguna familia
  mutante está en `ALLOWLIST_PRIMITIVOS`, precisamente porque estar en él = no auditado.
- **Alternativa que el plan puede elegir si prefiere no eximir el fichero entero:** mover la
  exención a un `allowlist_por_regla` de R4 (el mecanismo ya existe, `test_auditoria:616-631`:
  `nucleo/mutaciones.py` está exento de R1/R2/R3 pero sigue auditado por R4–R8 y GL — el dict de
  `_auditar_arbol` le concede R1, R2 y R3, `:708-710`). En ese caso R1–R8 y GL
  siguen corriendo sobre `estado/seleccion.py` y G-S puede ser más laxa. La spec **no** decide el
  mecanismo; decide que **o bien** hay exención global **con** G-S que cubra, **o bien** hay
  exención por regla **sin** hueco. Las dos son válidas; la primera es la de menor diff.

### 4.4 Qué NO se toca

- `config/proyecto.json`: **cero** escrituras. No se cambia su `version` ni su contenido.
- `config/validacion.py`: **cero** cambios (no gana validación de `campaña_activa`). *(Ruta real:
  `src/dm_agent/config/validacion.py`; ver F8b.)*
- `Campaña` / `VERSION_ESQUEMA_CAMPAÑA` / `scripts/migraciones/`: **cero** cambios.
- `estado/transicion.py`: **cero** cambios. El token del artefacto **no** entra en
  `ESCRITORES_ESTADO` ni `ESCRITORES_AUTORIZADOS` (G-C2 intacto); la selección no pasa por
  `GestorTransiciones`.

### 4.5 Lectura, escritura atómica y errores

- **Escritura:** `_escribir_json_atomico` (`estado/io.py:10-19`: tmp `mkstemp` en el mismo directorio +
  `flush` + `fsync` + `os.replace`). Sobrescritura **permitida** (la selección cambia a lo largo
  del tiempo): a diferencia de `guardar_campaña`, aquí reescribir es el caso normal, así que **no**
  hay `O_EXCL` ni snapshot (no hay bytes previos que valgan la pena respaldar más de lo que ya
  cubre el control de versiones del usuario).
- **Schema (§4.6):** validado por el modelo **antes** de escribir (round-trip del texto, como
  `_validar` de R1-01), de modo que no se puede escribir una versión que no se sabe leer.
- **Lectura:** `cargar_seleccion_de_campaña(raiz)` devuelve el modelo o `None`; **los estados de
  error no se colapsan** (§4.6).

### 4.6 Schema del artefacto (decisión cerrada D-4)

Modelo pydantic estricto, `extra="forbid"`, en `src/dm_agent/esquemas/seleccion_campana.py`
(**nombre ASCII, sin ñ**: el módulo es Python y lo importan los tests; `8b8a060` renombró
`esquemas/campaña.py → campana.py` precisamente porque en macOS el FS expone la ñ en NFD y el módulo
dejaba de importarse — ver N1; el artefacto de datos `storage/seleccion_campaña.json` **sí** lleva
ñ, porque se crea y se lee con el mismo literal y no se importa):

```json
{
  "version_schema": 1,
  "campaña_id": "<id de campaña>"
}
```

- `version_schema: int = 1`, con `model_validator` que rechaza **cualquier** valor ≠ 1 nombrando
  «migración» (precedente exacto: `Campaña._validar_version`, `esquemas/campana.py`). Se rechaza
  `> 1` **y** `0`/negativo, igual que R1-01.
- `campaña_id: CadenaNoVacia` con el **mismo validador de nombre simple** que `Campaña._validar_id`
  (rechaza separadores, `.`, `..`, `/abs`), porque el id se resolverá a `campañas/<id>/`.
- **Sin `actualizado_en`** (decisión D-4 explícita): no hay requisito real que lo necesite; un
  timestamp no sustituye un log y no se amplía el contrato «por si acaso» (AGENTS.md §15: nada de
  campos sin escritor y lector identificables hoy).
- Serializador `texto_seleccion_persistido(modelo)` definido junto al dueño del fichero, con el
  mismo patrón que `texto_meta_persistido` (`gestor.py`): validar y escribir usan los mismos bytes.

**Dos familias de estados, no una (F6).** No se mezclan:

**(a) Estados de LECTURA del artefacto** — los produce `cargar_seleccion_de_campaña`:

| Estado | Cuándo | Salida |
|---|---|---|
| **ausente** | no existe el fichero | `None` (**no** es error) |
| **JSON ilegible** | existe, no es JSON | `ErrorSeleccionInvalida` (mensaje: ruta + causa del parseo) |
| **schema/version incorrecta** | `version_schema ≠ 1`, campo de más o de menos | `ErrorSeleccionInvalida` (mensaje: nombra «migración») |
| **`campaña_id` inválido** | no es nombre simple | `ErrorSeleccionInvalida` (mensaje: regla de nombre simple) |

Los tres casos no-`None` comparten **una sola clase** `ErrorSeleccionInvalida` y se distinguen por
**mensaje** (T-SEL-2/3/4 asertan la subcadena). **No** se crean tres clases: pedirían tres acciones
distintas que en realidad son la misma («el artefacto está roto: bórralo o reescríbelo»).

**(b) Estados de RESOLUCIÓN de campaña** — los produce `validar_registrada` (§5.3) y son **cuatro**:
registrada (éxito), ausente (no existe el directorio), legacy (existe sin `meta.json`), corrupta
(existe con `meta.json` ilegible). Los tres de fallo se distinguen por **mensaje** y por **el ticket
que los resuelve** (R1-06 / R1-05) y comparten tipo con la resolución (ver D-10).

**D-10 — tipos de excepción (decisión cerrada, no diferida al plan).** Hay **dos** clases nuevas
de error, y su padre **no** es libre, porque de él depende que la CLI muestre un mensaje y no una
traza (F2, §5.4.3):

- `ErrorSeleccionInvalida` — artefacto ilegible/inválido (familia (a)). Deriva de `ErrorEstado`
  (está en `estado/`, es error de estado en disco).
- `ErrorResolucionCampaña` — campaña explícita/persistida/legacy que no puede usarse (familia (b)).
  Deriva de `ErrorEstado` (por coherencia de capa), y **la CLI la captura explícitamente** (§5.4.3),
  porque **`ErrorEstado` no deriva de `ErrorLLM`** (`gestor.py:66`, `cliente.py:39`) y por tanto el
  `except ErrorLLM` actual **no** la atraparía.
- **El invariante es:** las dos familias producen **salidas distinguibles** (tipos + mensajes), y
  ningún fallo de resolución se presenta como éxito ni como fallback.

---

## 5. Resolución de campaña y precedencia

### 5.1 Enumeración de campañas (interna)

Nuevos métodos del **dueño del directorio de campañas** (`GestorEstado`), junto a `listar_fichas`
(§8.3); por eso reciben `self` y resuelven su raíz contra `self.raiz`:

```
GestorEstado.listar_campañas() -> list[str]                 # ids registrados (meta.json legible)
GestorEstado.campañas_ilegibles() -> list[Path]             # dirs con meta.json ilegible
```

- **Precedente exacto y su límite (F7):** `listar_fichas(campaña_id) -> list[str]` (`gestor.py:551-556`)
  globa y devuelve `sorted` stems; `aventuras_ilegibles(campaña_id) -> list[Path]` (`gestor.py:416`)
  devuelve **rutas**, no pares `(id, motivo)`. La v1 prometía `list[(id, motivo)]`, que **no** casa
  con ese precedente; se corrige a `list[Path]`. **Coherencia con el motivo:** T-RES-1 dice que
  «`campañas_ilegibles` recoge las corruptas **con motivo**»; el motivo **no** lo devuelve el
  enumerador (que da `Path`) sino quien presenta el mensaje, leyendo el fichero (p. ej. via
  `cargar_campaña`, como hace el resolver). **Decisión cerrada (H-4 de la ronda 4):** el enumerador
  devuelve `list[Path]` (como `aventuras_ilegibles`), **no** `list[tuple[Path, str]]`; el motivo se
  deriva al presentar. T-RES-1 (§13.3) aserta esa forma. La alternativa de tuplas queda **descartada**:
  la v3 la ofrecía y se contradecía con T-RES-1 (H-4 de la ronda 4).
- Enumera **directorios** bajo `campañas/` (`ruta_campaña` de cada entrada `is_dir()`), nunca
  ficheros sueltos → `storage/seleccion_campaña.json` **nunca** aparece (§4.1).
- **Registrada** = directorio **con** `meta.json` que `cargar_campaña` puede leer. Requisito
  heredado I-5 de R1-01 (§0). **Se ratifica aquí** (la regla estaba «propuesta, no aceptada» en
  BACKLOG:187): R1-04 la adopta porque la resolución necesita distinguir registrada de legacy.
- **Legacy** = directorio **sin** `meta.json` (`existe_campaña` True, `cargar_campaña` →
  `ErrorEstadoNoEncontrado`). **No** se registran automáticamente; su registro es R1-06 (§0.2).
- **Ausente** = no existe el directorio.
- **Corrupta** = directorio con `meta.json` que **no** se puede leer (JSON roto, campo de más,
  `version_schema` futuro, `id` ≠ directorio). **No** se repara (R1-05). Aparece en
  `campañas_ilegibles()`.

La enumeración **existe para validar y para mensajes accionables**, no para UX (§0.3.3): su único
consumidor productivo en R1-04 es el resolver de §5.2 y los mensajes de error de §5.5.

### 5.2 Algoritmo de resolución

`resolver_campaña(gestor, raiz_storage, *, campaña_explicita) -> str | None`

```
1. si campaña_explicita is not None:                 # --campaña
       return validar_registrada(gestor, campaña_explicita)  # §5.3: inválida ⇒ error, NUNCA fallback
2. sel = cargar_seleccion_de_campaña(raiz_storage)   # §4.6, UNA sola lectura
   si sel is None (ausente):
       ir a 3 (legacy)
   si sel es ilegible/inválida:                      # JSON/schema/campaña_id
       raise ErrorSeleccionInvalida                  # NUNCA fallback
   return validar_registrada(gestor, sel.campaña_id) # inválida ⇒ error, NUNCA fallback
3. legacy: campaña_activa de proyecto.json           # §6
   si existe la clave:  return campaña_activa_legacy(gestor, proyecto["campaña_activa"])  # §6.2
   si no:               return None                  # sin explícita, sin persistida, sin legacy
```

- **`-> str \| None`**, no `-> str`: el `None` del paso 3 es el que consume **D-6** (§6.2).
- **Se elimina el parámetro `seleccion_guardada` de la v1** (F7): el paso 2 lee con
  `cargar_seleccion_de_campaña` y esa es la **única** fuente. Tener el valor por parámetro *y*
  releerlo era dos fuentes para el mismo dato (`R1-01 I-6`). Un test puede usar un `raiz_storage` temporal,
  no un valor paralelo.
- **El paso 3 necesita `campaña_activa`**, que vive en el `proyecto` que ya tiene el llamador; el
  plan decide el **nombre del parámetro de entrada** (el `dict` de `proyecto`). El paso 3 **no** se
  muda a `SesionInteractiva`: el resolver es el único sitio de resolución de precedencia (§5.2.1,
  §11.2; moverlo daría dos sitios y violaría `R1-01 I-6`, G-2 de la ronda 3).
- **`validar_registrada(gestor, id)`** (§5.3) usa `cargar_campaña` para decidir registrada/legacy/
  corrupta; no duplica esa lógica (§8.3).

**§5.2.1 — quién levanta el error de D-6.** El resolver devuelve `None`; **el llamador**
(`SesionInteractiva.__init__`, §7) convierte `None` en `ErrorResolucionCampaña` accionable
(«no hay campaña seleccionada: usa `--campaña`»). El resolver **no** imprime ni levanta por el
`None`: devuelve un valor y el borde de arranque decide el mensaje, igual que `cargar_campaña`
devuelve un modelo y es el llamador quien lo usa.

**`validar_registrada(id)`** (§5.3) es el único punto que comprueba que la campaña elegida está
**registrada**:
- ausente (no existe el directorio) → error «campaña no encontrada»;
- legacy (existe sin `meta.json`) → error «campaña no registrada; se requiere migración (R1-06)»;
- corrupta (meta ilegible) → error «campaña con `meta.json` ilegible; reparación pendiente
  (R1-05)»;
- registrada → `id`.

### 5.3 La regla de oro: nunca fallback silencioso

**Una selección explícita (`--campaña`) o persistida inválida produce error temprano y
accionable. Nunca cae al fallback legacy.** Esta es la decisión cerrada D-5 y es la que impide
que un `campaña_activa` obsoleto esconda una configuración rota (§0, pedido explícito del
ticket).

Solo el **paso 3** (legacy) admite una campaña **no registrada**, y solo por la excepción
transitoria de §6.1. Los pasos 1 y 2 **siempre** exigen `meta.json` válido.

`validar_registrada(gestor, id) -> str` es el único punto que comprueba el estado de la campaña
elegida, reusando `cargar_campaña` (no duplica su lógica):
- ausente (no existe el directorio) → `ErrorResolucionCampaña` «campaña no encontrada»;
- legacy (existe sin `meta.json`) → `ErrorResolucionCampaña` «campaña no registrada; requiere
  migración (R1-06)»;
- corrupta (meta ilegible) → `ErrorResolucionCampaña` «campaña con `meta.json` ilegible; reparación
  pendiente (R1-05)»;
- registrada → `id`.

**Los mensajes reusan el texto de `cargar_campaña` y los tests asertan subcadenas (G-7).** El
literal del árbol para legacy es «campaña no registrada ({ruta}); se requiere migración (R1-06)
antes de poder usarla» (`gestor.py:496-498`); los tests asertan `"no registrada"` y
`"migración (R1-06)"`, **no** la puntuación con guillemets que usa esta prosa (H-5 de la ronda 4).
C-13 se lee igual.

### 5.4 Contrato de `--campaña`

#### 5.4.1 `--campaña` **persiste** la selección (F1)

Para que el ticket cumpla su nombre («selector **persistente**»), `--campaña <id>` **no** se limita
a seleccionar para esta sesión: tras **resolver con éxito** `<id>` (§5.3, exige `meta.json` válido),
**escribe** `seleccion_campaña.json` con `guardar_seleccion_de_campaña`. Orden y garantías:

1. resolver `<id>` → si falla (**ausente/legacy/corrupta**), **error** (§5.3) y **cero** escritura
   del artefacto: una selección inválida nunca se persiste.
2. si resuelve, escribir el artefacto (atómico, §4.5).
3. construir la sesión con ese `<id>`.

**Dónde ocurre (N4).** Los tres pasos viven **dentro de** `SesionInteractiva.__init__` (§7), que es
donde §5.4.3 sitúa el error y donde `cli.py` lo puede capturar: `__init__` resuelve (§5.2), escribe
(§5.4.1, paso 2) y deja `self.campaña_id` listo. `cli.py` **no** resuelve ni escribe por su cuenta — si lo
hiciera habría **dos** sitios de resolución (violando `R1-01 I-6`). `cli.py` solo pasa `campaña=args.campaña`
y captura el error (§5.4.3). El paso 3 («construir la sesión» en sentido estricto) es
`nueva_sesion`/`continuar_ultima`, que ocurren después de `__init__`; el texto de arriba ordena la
aplicación lógica dentro de `__init__`, no dos funciones distintas.

Así el defecto de §2 desaparece de verdad: el operador fija la campaña con un flag, no editando un
fichero a mano. Sin esto, el artefacto tendría **lector y ningún escritor productivo**, que es el
«archivo decorativo» que AGENTS.md §15 prohíbe y el mismo defecto que D-4 usa para rechazar
`actualizado_en`.

**Consecuencia de G-S:** la escritura **es** un camino productivo, así que el blanco de G-S (§8.2)
—«exactamente un módulo **escribe** el artefacto»— es satisfacible (no vacuo): el módulo es
`estado/seleccion.py` y su llamador es `cli.py`/`SesionInteractiva`, que **no** escriben el artefacto
ellos mismos (solo invocan al escritor del dueño).

#### 5.4.2 Fallo de la escritura de la selección

Decisión de producto cerrada **D-11**: si la resolución tiene éxito pero la **escritura** del
artefacto falla (disco lleno, permisos), el arranque **falla** con **`ErrorResolucionCampaña`**
(no `ErrorSeleccionInvalida`: la clase de lectura del artefacto describe un fichero **malformado**,
no una escritura que no pudo completarse — N2). El plan decide el punto exacto (dentro de
`SesionInteractiva.__init__`, tras resolver, §5.4.1/N4) y lo testea (T-CLI-7).

#### 5.4.3 El error de resolución llega a la CLI como mensaje, no como traza (F2)

`cli.py:45` captura **solo** `ErrorLLM`, y `ErrorEstado` **no** deriva de `ErrorLLM`
(`gestor.py:66`, `cliente.py:39`). Un `--campaña` inválido levanta `ErrorResolucionCampaña`
(§4.6) desde `SesionInteractiva.__init__`; sin capturarla, `main()` imprimiría **traceback**,
contra §5.5. Por tanto `cli.py` gana un `except` para el error de resolución (y `ErrorSeleccionInvalida`
si puede surgir en el arranque) con el **mismo** tratamiento que el existente: mensaje «No se pudo
iniciar dm-agent: …», `return 2`, **sin** traceback. El precedente exacto y su test rojo son
`tests/test_cli.py:102-108` (`test_perfil_inexistente_error_claro`: `code == 2`, «No se pudo
iniciar» en stdout, `"Traceback" not in out`).

#### 5.4.4 Resto del contrato

- `cli.py` gana `--campaña <id>` (nombre con tilde; el alias ASCII `--campana` solo si el plan lo
  juzga necesario por portabilidad de terminal — **decisión del plan**; si se añade, se aserta que
  ambos apuntan al mismo destino).
- **Exige argumento siempre.** Sin argumento → error estándar de `argparse` (`SystemExit` con el
  uso). **No** hay listado interactivo (§0.3.3).
- No entra en el grupo mutuamente excluyente de `--nueva`/`--continuar`: es ortogonal (§1.3).
- El valor se pasa a `SesionInteractiva` y, tras resolver, se persiste (§5.4.1).
- `test_smoke.py:12-26` llama `main([])` con `input` sustituido por `EOFError`: **sin** `--campaña`
  el flujo debe seguir funcionando (precedencia paso 2/3), y este test debe seguir verde.

### 5.5 Mensajes accionables

Cada error de §5.3 nombra: la campaña o la ruta implicada, **qué** falló (no encontrada / no
registrada / ilegible), y **qué ticket** lo resuelve (R1-05 reparar, R1-06 registrar). Reusar el
tono de `cargar_campaña` (`gestor.py:491-497`) que ya nombra «migración (R1-06)».

### 5.6 Interacción con `--nueva` y `--continuar`

- La resolución de campaña ocurre **al construir `SesionInteractiva`**, antes de que
  `--nueva`/`--continuar` decidan qué sesión abrir (§7). Por tanto la campaña está disponible
  para **ambos** caminos.
- `--campaña` + `--nueva` / `--campaña` + `--continuar` son combinaciones válidas y **no** cambian
  la semántica de sesión: las sesiones siguen siendo por proyecto (`sesiones/` plano, §1.3). Si
  el plan detecta que «continuar la última sesión» con una campaña distinta es ambiguo, **no** lo
  resuelve aquí: lo señala como ambigüedad (§11.4). R1-04 no introduce sesiones por campaña.

### 5.7 Límite operativo: `--campaña` no acepta ninguna campaña real hasta R1-06 (F3)

Hecho medido: las **cuatro** campañas de `storage/campañas/` son **legacy** (sin `meta.json`,
§1.5). Como el paso 1 exige `meta.json` válido (§5.3), `--campaña campana_demo` **falla hoy**
mientras `main([])` (paso 3 legacy) **arranca** con la misma campaña. Es decir: el flag insignia del
ticket es **inerte sobre el 100% de los datos reales** hasta que R1-06 registre las campañas.

Esto **no** se resuelve en R1-04 (registrar es R1-06, §0.3.5), y se declara aquí, en §12 (R-9) y en
C-13. La decisión de si el paso 1 debería, **excepcionalmente**, aceptar una campaña legacy con
aviso fuerte (como hace el paso 3) es una **ambigüedad de producto** que se señala en §11.6, **no**
se elige arbitrariamente. La v1 la había dejado implícita; eso era una omisión, no una decisión.

---

## 6. Degradación de `campaña_activa` y compatibilidad transitoria

### 6.1 Excepción legacy, acotada

`campaña_activa` de `config/proyecto.json` **deja de ser mecanismo principal**. Solo se consulta
como **paso 3** del resolver (§5.2), y solo cuando **no** hay `--campaña` **ni** selección
persistida. Ese camino legacy:

- **se marca explícitamente como legacy/deprecado** en el código (un comentario y/o un nombre de
  función `campaña_activa_legacy`), de forma que su retirada sea un `grep` y no una arqueología;
- **conserva el comportamiento previo**, incluida la tolerancia a campañas **heredadas aún no
  registradas**: hoy `bucle.py:258` no comprueba `meta.json`, así que una campaña legacy arranca.
  Retirar esa tolerancia en R1-04 rompería el arranque real (`storage/` está todo legacy, §1.5).
  Por eso el paso 3 **no** pasa por `validar_registrada` **en el sentido estricto de exigir
  `meta.json`**: avisa si la campaña no está registrada, pero no aborta;
- **no crea `seleccion_campaña.json` automáticamente** (no «promueve» el legacy a persistido);
- **no registra** la campaña (no escribe `meta.json`);
- **desaparece** según §6.4.

### 6.2 Si el legacy falta

Si no hay `--campaña`, no hay selección persistida y `proyecto.json` **no** tiene
`campaña_activa`: el resolver devuelve `None`. Decisión de producto cerrada D-6: `None` ⇒
**error accionable** al arrancar (`ErrorResolucionCampaña`, §4.6; «no hay campaña seleccionada:
usa `--campaña <id>`»), **no** un default cableado. El `"campana_demo"` por defecto de
`bucle.py:258` **no** sobrevive a R1-04 (§6.3). (No se sugiere «edita un fichero a mano»: la vía
es `--campaña`, que además persiste, §5.4.1.)

### 6.3 Qué se retira de verdad en R1-04

- El **default cableado** `"campana_demo"` de `bucle.py:258`: se elimina. (No hay test que lo
  fije; §14 G-1.)
- `bucle.py:258` como **mecanismo principal**: se sustituye por el resolver.
- **No** se retira la *clave* `campaña_activa` de `config/proyecto.json` en R1-04 (sigue siendo el
  fallback legacy); su retirada del JSON es §6.4.

### 6.4 Condición de retirada del fallback legacy (bounded)

El fallback legacy se retira cuando se cumple **cualquiera** de:

- (a) **R1-06** ha registrado las campañas reales (todas con `meta.json`) y existe al menos una
  selección persistida en uso; o
- (b) existe una campaña registrada y el uso del fallback legacy deja de ser alcanzable en la
  práctica (no hay ninguna `campaña_activa` en config que resuelva a una campaña **no registrada**).

La spec **no** fija un número de versiones; fija el **predicado**. La retirada efectiva (borrar
la clave del JSON, borrar el paso 3, endurecer `--campaña`/persistida) es un ticket de limpieza que
R1-06 o un follow-up de R1 abren. R1-04 deja el `grep` de la marca legacy para que ese ticket lo
encuentre.

**Acoplamiento declarado (F3):** mientras el fallback legacy exista, `config/proyecto.json:campaña_activa`
es **portante** para `tests/test_smoke.py:26` (`assert main([]) == 0`), porque `main([])` resuelve por
el paso 3. Retirar la clave del JSON y el paso 3 **a la vez** rompe ese test; retirar solo uno de
los dos también (clave sin paso 3 ⇒ `None` ⇒ D-6 error; paso 3 sin clave ⇒ defecto removido ⇒ D-6
error). El ticket de limpieza de §6.4 debe, por tanto, tocar test y producto juntos.

---

## 7. Contrato de `SesionInteractiva`

- `SesionInteractiva.__init__` gana un parámetro keyword-only **`campaña: str | None = None`**
  (la campaña **explicita**, si la hay). El resto de la firma no cambia (`perfil`, `config_dir`,
  `debug`, `http_client`, `storage_dir`).
- En `__init__`, tras construir `self.gestor` y antes de `_reparar_arranque` (`bucle.py:271`), se
  **resuelve** la campaña (§5.2) y se asigna **una sola vez** a `self.campaña_id: str`. La línea
  `self.campaña_id = self.proyecto.get("campaña_activa", "campana_demo")` (`:258`) **desaparece**.
- **Invariante I-R1-04-1 (heredado y probado; antes llamado «H7» y luego «I-9», renombrado porque
  «H7» colisiona con la decisión abierta H7 de `DECISIONES_ABIERTAS.md:33` e «I-9» ya existe en la
  serie de R1-01, `2026-09-12-r1-01-…:216`, «El contrato R0-04 no se debilita» — ver F8c):**
  `self.campaña_id` se asigna **una sola vez** y **nunca** se reasigna. Sigue habiendo **18**
  lecturas y **cero** escrituras posteriores. Cambiar de campaña en caliente es R9 (§0.3.4).
- Los **18** consumidores (`_reparar_arranque`, `AgenteDM`, cierre de sesión, comandos del REPL) **no
  cambian**: consumen `self.campaña_id` que ahora viene del resolver. El bloque de contexto
  operativo (`contexto_operativo.py:45`, `- campaña_id activa: <id>`) sigue imprimiendo el id
  resuelto, así que el LLM sigue viendo la campaña correcta.
- El parámetro `campaña` **no** crea una segunda fuente de verdad: es la entrada explícita del
  paso 1 del resolver. Si `campaña` es inválida, `__init__` falla con `ErrorResolucionCampaña`
  (§5.3); si no hay ninguna fuente, falla con la de D-6 (§5.2.1). **Ambos errores los captura
  `cli.py` como mensaje y `return 2`, no como traza (§5.4.3, F2).**

---

## 8. Guards, auditoría y regression gates

### 8.1 Guards existentes que R1-04 **no** puede romper (verificados, §1.8)

- **R4 + G-X, con el alcance real (F5):** `estado/seleccion.py` entra en `ALLOWLIST_PRIMITIVOS` y
  la ruta existe. Esa entrada **exime el fichero de R1–R8 y GL** (no solo de R4); por eso §8.2
  exige que G-S cubra lo que la exención deja ciego. Alternativa equivalente: exención por regla
  (`allowlist_por_regla["R4"]`) sin exención global, y entonces G-S puede ser más laxa.
- **G-E1:** `_escritores_de_gestor_estado()` sigue **`==`** `_ESCRITORES_SIN_EVENTO`. El escritor
  de la selección **no** es método de `GestorEstado` → tabla intacta.
- **G-L:** ninguna llamada `*_por_texto` nueva fuera de los dueños. El escritor
  `guardar_seleccion_de_campaña` **no** tiene esa forma → no dispara G-L. (Si el plan, contra D-3,
  le diera forma `*_por_texto`, **la spec exige** — en el **mismo diff** — añadir el nombre a
  `ESCRITORES_ESTADO_DE_CAMPAÑA`, subir el literal `len == 6` (`:2748`) a 7, y actualizar
  `_MARCAS_ESCRITURA_SIN_LOG`/G-L3; y saber que lo que se pone rojo de forma automática es la
  **igualdad** `_definiciones_de_escritores() == vocabulario` en `:2746`. D-3 lo descarta por
  semántica y evita todo esto.)
- **G-L2:** `PERMITIDOS_GL == AUTORIZADOS_A_ESCRIBIR` se mantiene; `estado/seleccion.py` **no** entra
  en `AUTORIZADOS_A_ESCRIBIR`. (La igualdad exacta de dos miembros del conjunto es de
  `ALLOWLIST_ESCRITORES`, `:648-659`, otra tabla que R1-04 **no** toca.)
- **G-L3:** el conjunto exacto de seis módulos de `_permitidores_escribir_sin_log` **no** cambia:
  la marca es un literal (`transiciones_de_bucle` + vocabulario de campaña, `:529`) buscado por
  texto (`:532-556`), y el escritor de selección no está en ese vocabulario ni su módulo contiene
  esas subcadenas.
- **G-C1/G-C2:** `ESCRITORES_ESTADO` y `ESCRITORES_AUTORIZADOS` intactos; token `meta` fuera.
- **G-B2:** ningún nombre del vocabulario es fantasma.
- **G-B1:** el universal exacto de mutadores `{guardar_ficha, guardar_estado_partida}` intacto.

### 8.2 Guard nuevo de R1-04: categoría «estado de selección de proyecto sin evento»

**Decisión cerrada D-7.** R1-04 **no** se conforma con que el escritor caiga fuera del alcance de
las guardas por su forma; **añade una guarda explícita** de la categoría nueva. Nombre propuesto
**G-S**, con:

- **Blanco:** exactamente **un** módulo del árbol **escribe** el artefacto (`estado/seleccion.py`)
  —y su llamador productivo es `cli.py`/`SesionInteractiva`, que invocan al escritor del dueño sin
  escribir la ruta ellos mismos (§5.4.1)—, y **exactamente una** ruta del árbol escribe
  `seleccion_campaña.json` (por AST: derivación de llamadas + derivación de literales de ruta). El
  blanco es **satisfacible y no vacuo** porque `--campaña` **persiste** (§5.4.1, F1): hay un camino
  productivo real que llama al escritor. **G-S no puede implementarse como rama del escáner sujeta
  al `ALLOWLIST_PRIMITIVOS` global** (esa rama nunca vería `estado/seleccion.py`, G-3 de la ronda 3):
  o es un **test dedicado** que lee el módulo directamente (como `_permitidores_escribir_sin_log`
  deriva por `rglob` sin saltar el allowlist, `:532-556`), o corre bajo su propio
  `allowlist_por_regla` que **no** incluya el módulo.
- **Negro 1 (nuevo escritor ilegítimo):** inyectar en una copia del árbol un segundo módulo que
  escriba el artefacto → G-S marca (rojo medido).
- **Negro 2 (vía de escape por primitivo):** inyectar en una copia un módulo que importe
  `_escribir_json_atomico` y escriba `seleccion_campaña.json` sin pasar por
  `estado/seleccion.py` → R4 (import) **o** G-S (ruta) marcan; el test aserta **cuál** marca,
  para que la guarda no sea vacía.
- **Negro 3 (tablas intactas):** inyectar el escritor en `ESCRITORES_ESTADO_DE_CAMPAÑA` **hace rojo**
  la igualdad `_definiciones_de_escritores() == vocabulario` (`:2746`) y, si sube el literal, el
  `len == 6` (`:2748`) — rojo determinista. **Aviso (H-2 de la ronda 4):** el segundo blanco que la v1
  ofrecía («o en `AUTORIZADOS_A_ESCRIBIR`») **no** da un rojo propio en G-L2 — G-L2 solo prohíbe
  `herramientas/` y exige `PERMITIDOS_GL == AUTORIZADOS_A_ESCRIBIR`, y ambos son el mismo objeto
  (`:149`), así que añadir un módulo a los dos los mueve juntos y la guarda queda verde. Por tanto el
  negro 3 usa **solo** la rama `ESCRITORES_ESTADO_DE_CAMPAÑA` (rojo real), y para cubrir
  `AUTORIZADOS_A_ESCRIBIR` inyecta además una **llamada ajena** a un escritor del dueño (que sí
dispara G-L), o no lo cubre y lo declara.
- **Negro 4 (hueco de la exención, F5):** como `estado/seleccion.py` queda **exento de todo el
  escáner** por estar en `ALLOWLIST_PRIMITIVOS`, G-S debe marcar si el módulo **escribe otra ruta**
  que no sea el artefacto (p. ej. `fichas/*.json`) o define un `*_por_texto`. Sin este negro, la
  exención global dejaría el módulo sin cobertura real. Si el plan elige la exención **por regla**
  (`allowlist_por_regla["R4"]`), este negro se sustituye por correr R1–R8/GL sobre el módulo.

El plan decide si G-S vive como rama del escáner (`test_auditoria_rutas_mutacion.py`) o como test
dedicado; la spec fija la **categoría, el nombre, el blanco y los cuatro negros**, no el fichero.

### 8.3 Precedente de enumeración

**Ubicación (resuelto por F7):** `listar_campañas`/`campañas_ilegibles` son métodos de
`GestorEstado` en `gestor.py`, **junto a** `listar_fichas`/`aventuras_ilegibles`. Es la ubicación
coherente con §5.1 (que ya los declara métodos del dueño) y con §10 (que los pone en
`estado/gestor.py`); la v1 dejaba «quizá en `seleccion.py`» en §8.3/§11.2 y se contradecía con §5.1.
Lo que queda a criterio del plan es solo **dónde vive el resolver de §5.2** (que es lógica de
precedencia, no de enumeración).

Siguen el patrón de `listar_fichas`/`aventuras_ilegibles` (`gestor.py:551-556, :416`): glob de
directorios, orden estable (`sorted`), ausencia de directorio ⇒ lista vacía (nunca excepción), y
prohibido duplicar la lógica de `cargar_campaña`.

---

## 9. Invariantes heredados de R1-01/R1-02/R1-03

**Corrección de etiquetado (H-1 de la ronda 4):** la v1 numeraba filas `I-1…I-8` como si fueran la
serie de R1-01, y **no** lo eran (p. ej. la fila «I-2» decía «gate de versión estricto», que en
R1-01 es **I-7**; la fila «I-3» decía lo que en R1-01 es el primer tercio de **I-5**). Se re-etiqueta
con el **id real de su spec de origen**; donde la fuente es un invariante de R1-01 se cita su id
(`R1-01 I-n`), verificado en `doc/specs/2026-09-12-r1-01-…` (I-1 `:176`, I-2 `:180`, I-3 `:185`,
I-4 `:194`, I-5 `:198`, I-7 `:206`, I-8 `:209`).

| id (real) | Invariante | Cómo R1-04 lo respeta |
|---|---|---|
| `esquemas/campana.py` v1 | `Campaña` v1 = 4 campos exactos, `extra="forbid"` | **No** se toca `Campaña` (§0.3.1); cero bump, cero migración |
| `R1-01 I-7` | Gate de versión estricto (`≠1` ⇒ error que nombra migración), al leer y al escribir | El nuevo esquema **replica** el gate para sí mismo (§4.6); no altera el de `Campaña` |
| `R1-01 I-5` | `existe_campaña` no cambia de semántica; sin `meta.json` = «no registrada», nunca «corrupta» | Se **usa** tal cual; el resolver distingue legacy de corrupta (§5.1) |
| `R1-01 I-4` / `R1-01 I-3` | Toda mutación de estado de campaña pasa por conmutador con evento; nadie escribe `meta.json` sin validación | R1-04 **no** muta estado de campaña: la selección es estado de proyecto, fuera del perímetro de `GestorTransiciones` (§4.4). Se declara la excepción y se guarda (G-S) |
| `R1-01 §11` (handoff) | El selector itera solo directorios con `meta.json`; `existe_campaña` es puerta de escritura, no listado | **Ratificado** en §5.1 |
| `AGENTS.md §8` / `R1-01 I-6` | Una sola autoridad por dato | El artefacto tiene dueño único `estado/seleccion.py`; un solo sitio de resolución (§5.2.1) |
| `R1-01 I-8` | Todo vocabulario de auditoría se deriva del árbol y con su operador | G-S se deriva por AST (§8.2), no por lista a mano |
| `R1-03 §0.3.1` | Cero bump de `VERSION_ESQUEMA_CAMPAÑA`, cero migraciones de `Campaña` | **Igual** en R1-04 |
| `AGENTS.md §4.1` | Un commit rojo intermedio solo con nota; integración decidida por escrito | §13 (verificación por commit) |

---

## 10. Superficies públicas afectadas

| Superficie | Cambio |
|---|---|
| `cli.py` | **+** `--campaña <id>` (obligatorio argumento); **+** `except` para `ErrorResolucionCampaña`/`ErrorSeleccionInvalida` con mensaje + `return 2`, sin traza (§5.4.3) |
| `SesionInteractiva.__init__` | **+** parámetro `campaña: str \| None = None`; resuelve y asigna `self.campaña_id`; levanta D-6 |
| `SesionInteractiva.campaña_id` | **cambia** su origen (resolver, no config); misma semántica de estabilidad (I-R1-04-1) |
| `nuevo` `esquemas/seleccion_campana.py` | modelo + `texto_seleccion_persistido` + constante de versión (nombre ASCII, N1) |
| `nuevo` `estado/seleccion.py` | `cargar_seleccion_de_campaña`, `guardar_seleccion_de_campaña`, `ErrorSeleccionInvalida` |
| `nuevo` `ErrorResolucionCampaña` | error de resolución (§4.6 D-10), en `estado/` |
| `estado/gestor.py` | **+** `listar_campañas`, `campañas_ilegibles` (§8.3) |
| `nuevo` resolver | función de precedencia (§5.2), ubicación a decidir por el plan |
| `test_auditoria_rutas_mutacion.py` | **+** `ALLOWLIST_PRIMITIVOS` gana `estado/seleccion.py` (o exención por regla, §4.3); **+** guarda G-S y sus cuatro negros |
| `config/proyecto.json` | **sin cambios** en R1-04 |
| `src/dm_agent/config/validacion.py` | **sin cambios** (ruta real; ver F8) |
| `estado/transicion.py` | **sin cambios** |
| `esquemas/campana.py` | **sin cambios** |
| `docs/ARQUITECTURA.md` | **§3** (no §11) actualiza «sigue sin selector persistente (R1-04)» en `:66` al cerrar |
| `docs/BACKLOG.md` | `:187-190` — ratificar la regla «itera solo `meta.json`» y ceder a R1-06 la obligación de registrar (lo pidió R1-01 R-12) |
| `docs/memoria/cierre_sesion.md` | `:70,184` quedan falsos al quitar el default: actualizar o marcar obsoletos |
| `docs/memoria/contexto.md` | `:78-87` ídem |
| `docs/esquemas/seleccion_campaña.md` | **nuevo** doc del esquema (AGENTS.md §7) |

---

## 11. Ambigüedades declaradas (no resueltas por evidencia del repo)

Las siguientes **no** se deciden arbitrariamente en la spec; el plan las resuelve o el autor las
ratifica:

1. **~~Padre de `ErrorSeleccionInvalida`~~ — CERRADA por F2/D-10 (§4.6):** deriva de `ErrorEstado`,
   y la CLI la captura explícitamente. La v1 la dejaba al plan, pero el padre decide si el usuario
   ve un mensaje o una traza, así que no puede quedar abierta.
2. **Ubicación de `listar_campañas`/resolver.** Resuelto en §8.3 para los **enumeradores** (métodos
   de `GestorEstado` en `gestor.py`). Queda a criterio del plan **solo** dónde vive el resolver de
   precedencia (§5.2), prohibiendo duplicar lógica de `cargar_campaña`.
3. **Alias ASCII `--campana`.** Portabilidad de terminal vs superficie mínima. **Decisión del
   plan** (§5.4.4).
4. **`--continuar` + campaña distinta a la última sesión.** §5.6 dice que R1-04 no lo resuelve; si
   el plan encuentra que hoy es ambiguo en la práctica, lo **señala** en el plan, no lo inventa.
5. **¿El aviso de legacy no registrado en el paso 3 va a stderr siempre o solo con `--debug`?**
   Precedente: `_reparar_arranque` avisa por stderr solo cuando hay algo que reparar
   (`bucle.py:293-315`); el aviso de legacy es análogo. **Decisión del plan**, con el criterio de
   «no entrenar a ignorar avisos».
6. **¿El paso 1 (`--campaña`) debe aceptar una campaña legacy con aviso, como hace el paso 3?**
   (F3). La spec fija que **hoy no** (exige `meta.json`, §5.3) y declara el límite (§5.7), pero
   aceptar legacy en el paso 1 con aviso fuerte haría `--campaña` usable **hoy** sobre las cuatro
   campañas reales. Es una decisión de **producto** con dos lecturas válidas (estricta hasta R1-06
   vs usable ya con aviso), así que **no se elige aquí**: la ratifica el autor o la resuelve el
   plan con su consecuencia en C-13.

---

## 12. Riesgos

| id | Riesgo | Mitigación en esta spec |
|---|---|---|
| R-1 | Un fallback silencioso oculta una selección inválida | §5.3: pasos 1 y 2 **nunca** caen a legacy; test negativo T-S-3 |
| R-2 | El nuevo escritor se convierte en vía lateral (`R1-01 I-4`) | §4.3/§8.2: G-S con cuatro negros; owner único; la entrada en el allowlist **exime de todo el escáner** (F5) y por eso G-S cubre el hueco; ver también `test_las_seis_familias_mutantes_quedan_auditadas` |
| R-3 | Romper el arranque real (todo `storage/` es legacy, §1.5) | §6.1: el paso legacy conserva tolerancia a no registradas, avisando |
| R-4 | Ampliar sin querer el perímetro del conmutador | §4.4/§8.1: cero cambios en `transicion.py`, G-C1/G-C2 intactos, con negro de regresión |
| R-5 | `listar_campañas` itera el artefacto creyéndolo campaña | §4.1/§5.1: globa **directorios**; el fichero está en la raíz de storage, no en `campañas/` |
| R-6 | Cambiar el formato de un `meta.json` ajeno | Prohibido: R1-04 no escribe `meta.json` (§0.3.5) |
| R-7 | El mensaje de error no distingue ausente/legacy/corrupta | §5.1/§5.5: **tres** estados de fallo con **tres** mensajes (el cuarto, registrada, no falla) |
| R-8 | El plan introduce UX de selección (R9) | §0.3.3: `--campaña` exige argumento; enumeración interna |
| R-9 | `--campaña` es **inerte sobre el 100% de los datos reales** hasta R1-06 (F3, §5.7) | Declarado en C-13 y en §11.6; la mitigación (aceptar legacy en el paso 1) es una decisión de producto que se señala, no se toma |
| R-10 | El ticket no cumple su nombre si nada escribe la selección | §5.4.1: `--campaña` **persiste**; G-S blanco exige un escritor productivo |
| R-11 | Un error de resolución sale como traza | §5.4.3: `cli.py` captura; T-CLI-6 espejo de `test_cli.py:102-108` |

---

## 13. Estrategia de tests rojos/negros

### 13.1 Verificación por commit (proceso, no banco)

Como el repo ya aprendió en R1-02/R1-03: «verde» es una propiedad del **proceso `pytest`**, no del
test mirado. R1-04 se implementará por pasos; cada paso declara **el estado del proceso** tras él,
y la integración elige explícitamente:

- **Paso A** (schema + `estado/seleccion.py` + tests del artefacto): la suite **puede** quedar roja
  por el nuevo módulo aún no cableado (imports de tests que no existen); el commit lo declara
  intermediario con `Hasta:` por §4.1 de AGENTS.md.
- **Paso B** (enumeración + resolver + tests): **primer HEAD candidato a verde** si A y B entran
  juntos; si no, se declara intermediario.
- **Paso C** (CLI + `SesionInteractiva` + cableado): el paso que deja el proceso verde.
- **Alternativa explícita:** *squash* del rango (precedente R1-01) si se prefiere un único commit
  verde. Prohibido fusionar en silencio con rojos sin nota (§4.1 AGENTS.md). El plan fija la
  elección.

### 13.2 Bancos y casos

| banco | importa solo | rojo en su paso | verde en |
|---|---|---|---|
| **T-ES** (esquema) | `dm_agent.esquemas.seleccion_campana` | no existe el módulo | tras paso A |
| **T-SEL** (`estado/seleccion.py`) | `dm_agent.estado.seleccion` | no existe el módulo | tras paso A |
| **T-RES** (resolver + enumeración) | `dm_agent.estado.gestor`, resolver | resolver no existe | tras paso B |
| **T-CLI** (`cli.py` + `SesionInteractiva`) | `dm_agent.cli`, `dm_agent.nucleo.bucle` | `--campaña` no existe | tras paso C |
| **T-AUD** (G-S) | `test_auditoria_rutas_mutacion` | G-S no existe | tras paso A/B |

### 13.3 Casos (mínimos)

**T-ES — schema del artefacto**
- T-ES-1: round-trip `texto_seleccion_persistido` byte a byte; `model_validate_json` recupera el
  modelo.
- T-ES-2: `version_schema=2` y `=0` ⇒ `ValidationError` que nombra «migración».
- T-ES-3: campo de más ⇒ `ValidationError` (`extra="forbid"`).
- T-ES-4: `campaña_id=""` ⇒ `ValidationError` de `CadenaNoVacia` («no puede estar vacío»,
  `esquemas/comun.py:10-13`); `"a/b"`, `"../evil"`, `"/abs"`, `"."`, `".."` ⇒ `ValidationError`
  **«nombre simple»** (el validador de campo, §4.6). Los dos casos se asertan **por separado**: el
  vacío lo atrapa `CadenaNoVacia` antes que el validador de nombre simple (precedente exacto:
  `tests/test_campaña_esquema.py:56-62`), así que agrupar `""` bajo «nombre simple» daría un falso
  rojo.
- T-ES-5: **no** existe `actualizado_en` (`model_fields` exacto = `{version_schema, campaña_id}`).

**T-SEL — escritura/lectura y estados de lectura (familia (a))**
- T-SEL-1: ausente ⇒ `cargar_...` devuelve `None`.
- T-SEL-2: JSON ilegible ⇒ `ErrorSeleccionInvalida` nombrando la ruta.
- T-SEL-3: schema/version incorrecta ⇒ `ErrorSeleccionInvalida` «migración».
- T-SEL-4: `campaña_id` inválido en disco ⇒ `ErrorSeleccionInvalida` «nombre simple».
- T-SEL-5: escritura atómica: no queda `.tmp` tras `guardar_...`; el contenido es exactamente
  `texto_seleccion_persistido`.
- T-SEL-6: sobrescritura permitida (segunda escritura cambia el id; un solo fichero).

**T-RES — enumeración y precedencia**
- T-RES-1: `listar_campañas` solo devuelve dirs con `meta.json` legible; legacy fuera;
  `campañas_ilegibles` devuelve las `Path` de las corruptas (**el motivo lo deriva quien presenta
  el mensaje**, no el enumerador: §5.1 firma `-> list[Path]`, G-1 de la ronda 3).
- T-RES-2: el artefacto en la raíz de storage **no** aparece como campaña.
- T-RES-3 (negativo **CORE**): `--campaña` inexistente + `campaña_activa` válida ⇒ **error**, no
  fallback (R-1).
- T-RES-4 (negativo **CORE**): selección persistida que apunta a legacy/corrupta + `campaña_activa`
  válida ⇒ **error**, no fallback.
- T-RES-5: sin `--campaña`, sin selección, con `campaña_activa` ⇒ legacy (paso 3), con aviso si no
  registrada.
- T-RES-6: sin las tres ⇒ `None` ⇒ error accionable (D-6), **no** `"campana_demo"`.
- T-RES-7: precedencia completa: `--campaña` > persistida > legacy, en los tres órdenes.
- T-RES-8 (C-13, F3): `--campaña <id legacy existente>` (existe el directorio, no hay `meta.json`)
  ⇒ `ErrorResolucionCampaña` cuyo mensaje contiene las subcadenas «no registrada» y
  «migración (R1-06)» (**aserción de subcadena**, no igualdad: el literal del árbol es «campaña no
  registrada (…); se requiere migración (R1-06) antes de poder usarla», `gestor.py:496-498`), **no**
  arranca. Es el caso central de §5.7 y prueba que el paso 1 **no** tolera legacy.

**T-CLI — CLI y sesión**
- T-CLI-1: `--campaña` sin argumento ⇒ `SystemExit` (argparse).
- T-CLI-2: `--campaña <id registrada>` ⇒ `SesionInteractiva.campaña_id == id` **y** el artefacto queda
  escrito con ese id (§5.4.1).
- T-CLI-3: `main([])` sigue verde sin campaña persistida ni `--campaña` (test_smoke intacto).
- T-CLI-4: `--nueva`/`--continuar` no alteran la campaña resuelta.
- T-CLI-5: `self.campaña_id` no se reasigna (**I-R1-04-1**): una lectura tras arrancar == la del arranque.
- T-CLI-6 (F2): `--campaña <inexistente>` ⇒ `main` devuelve **2**, imprime «No se pudo iniciar» y
  **no** imprime `Traceback`; espejo exacto de `tests/test_cli.py:102-108`.
- T-CLI-7 (F1/D-11): si la escritura del artefacto falla tras resolver, el arranque falla con error
  accionable; **no** arranca sin persistir.
- T-CLI-8 (F1): `--campaña <id registrada>` **crea** `seleccion_campaña.json`; un segundo arranque sin
  `--campaña` resuelve por el paso 2 con ese id (la persistencia "sobrevive entre arranques").

**T-AUD — guardas** (§8.2): blanco G-S + los **cuatro** negros (escritor ilegítimo, escape por
primitivo, tablas intactas, hueco de la exención).

### 13.4 Criterios de aceptación medibles

| id | Criterio | Medible con |
|---|---|---|
| C-1 | `config/proyecto.json` no se modifica en runtime | `git diff config/proyecto.json` vacío tras una selección; test que corre el flujo y compara bytes |
| C-2 | `Campaña` sigue v1, 4 campos | `test_campaña_esquema.py` verde sin cambios |
| C-3 | El artefacto vive en `storage/seleccion_campaña.json` y **no** en `campañas/` | test de ruta; `listar_campañas` no lo incluye |
| C-4 | Selección explícita/persistida inválida ⇒ error, nunca fallback | T-RES-3, T-RES-4 |
| C-5 | Las **dos familias** de estados producen salidas distinguibles (artefacto: 3 mensajes de lectura + `None`; campaña: 4 estados, 3 de fallo; + el fallo de **escritura** de D-11, bajo `ErrorResolucionCampaña`, N2) | T-ES-2..4, T-SEL-1..4, T-CLI-7, §4.6 |
| C-6 | `--campaña` exige argumento | T-CLI-1 |
| C-7 | `self.campaña_id` estable durante la sesión | T-CLI-5 (I-R1-04-1) |
| C-8 | Un solo escritor del artefacto, reconocido por auditoría, y la exención no deja hueco | G-S blanco + cuatro negros |
| C-9 | Cero cambios en `src/dm_agent/estado/transicion.py`, `src/dm_agent/esquemas/campana.py`, `src/dm_agent/config/validacion.py` | `git diff --stat src/dm_agent/estado/transicion.py src/dm_agent/esquemas/campana.py src/dm_agent/config/validacion.py` vacío **con las rutas reales** (F8: la v1 citaba `config/validacion.py` y `transicion.py` sin el prefijo `src/dm_agent/`, que no existen desde la raíz, así que el criterio pasaba con error de git o en vacío) |
| C-10 | Legacy tolerante a no registradas; no crea selección ni registra | T-RES-5 + aserto de que no aparece `seleccion_campaña.json` ni `meta.json` |
| C-11 | Errores nombran el ticket que resuelve (R1-05/R1-06) | aserto de subcadena en los mensajes |
| C-12 | Suite completa verde en el HEAD de la rama | `pytest` sin `PYTHONPATH` tras `pip install -e .[dev]` |
| C-13 | El límite de §5.7 está declarado y testeado: `--campaña <id legacy existente>` **falla** con un mensaje que **contiene** «no registrada» y «migración (R1-06)» (aserto de subcadena, G-7) y el paso 3 arranca con esa campaña | T-RES-3 (ausente), **T-RES-8** (`--campaña` apuntando a una campaña legacy **existente**, el caso central de F3) y T-RES-5; el texto de §5.7/C-13 se actualiza si el autor ratifica la excepción de §11.6 |
| C-14 | `--campaña` **persiste** y la selección sobrevive entre arranques | T-CLI-8 |
| C-15 | Un error de arranque sale como mensaje + `return 2`, nunca como traza | T-CLI-6 |

---

## 14. Hechos que el plan debe re-verificar (lecciones de R1-02/R1-03)

1. **G-1:** confirmar con `grep` que `campaña_activa` solo se lee en `bucle.py:258` y que
   `test_config.py:11-16` no la menciona, **antes** de retirar el default cableado. (Verificado en
   esta spec; el plan lo re-ejecuta porque el árbol cambia.)
2. **G-2:** confirmar que `storage/` está gitignorado y que el artefacto nuevo no necesita entrada
   en `.gitignore` (está bajo `storage/`).
3. **G-3:** confirmar la relación exacta entre el nombre del escritor y G-L/G-E1/G-L3 **en el HEAD
   del plan**, no en el de esta spec (D-3 depende de que la forma no sea `*_por_texto`).
4. **G-4:** confirmar que `test_smoke.py:20` sigue siendo el único monkeypatch de `_dir_sesiones` y
   que `main([])` sigue siendo ejercitable con `--campaña` ausente.
5. **G-5:** confirmar que no existe ya un `seleccion_campaña.json` ni equivalente en `storage/`
   (hoy vacío, §1.6 de §1-Estado) antes de fijar la ruta.

---

## 15. Decisiones cerradas

| id | Decisión | Motivo | Fuente |
|---|---|---|---|
| **D-1** | Artefacto en `storage/seleccion_campaña.json` | estado local de proyecto, no config versionada; no es entidad `Campaña` | §4.1 |
| **D-2** | Escritura **sin evento** | no hay sumidero de evento de proyecto; evento de campaña sería incorrecto | §4.2, §1.7 |
| **D-3** | Escritor `guardar_seleccion_de_campaña`, **sin** forma `*_por_texto`; módulo `estado/seleccion.py`; entra en `ALLOWLIST_PRIMITIVOS` (exención de fichero entero, §4.3), **no** en las tablas de campaña | semántica (no es estado de campaña) + perímetro de auditoría | §4.3, §8.1 |
| **D-4** | Schema `{version_schema:1, campaña_id}`, `extra="forbid"`, gate estricto, **sin** `actualizado_en` | precedente R1-01; no ampliar contrato sin requisito | §4.6 |
| **D-5** | Explícita/persistida inválida ⇒ error temprano, **nunca** fallback | pedido del ticket; R-1 | §5.3 |
| **D-6** | Sin las tres fuentes ⇒ error accionable, **no** default cableado | retirar `"campana_demo"` es «deja de ser principal» | §6.2, §6.3 |
| **D-7** | Guarda nueva **G-S** con blanco y **cuatro** negros, categoría «estado de selección sin evento» | caer fuera de las guardas por forma **no basta** (R4/G-L no lo ven, y la exención del allowlist lo deja ciego a todo, F5); hay que reconocer la categoría | §8.2 |
| **D-8** | `--campaña` exige argumento; sin UX interactiva | R9 es el dueño de la UX | §5.4.4 |
| **D-9** | R1-04 **no** registra legacy ni repara `meta.json` | R1-06 / R1-05 | §0.2, §0.3.5 |
| **D-10** | **Dos** clases de error (`ErrorSeleccionInvalida`, `ErrorResolucionCampaña`), ambas de `ErrorEstado`; la CLI las captura (F2) | el padre decide si el usuario ve mensaje o traza; no puede diferirse | §4.6, §5.4.3 |
| **D-11** | Si la escritura de la selección falla tras resolver, el arranque **falla**; no arranca sin persistir | un `--campaña` no persistido es el fallback silencioso que D-5 prohíbe | §5.4.2 |
| **D-12** | `--campaña` **persiste** la selección tras resolver (F1) | sin esto el artefacto tiene lector y ningún escritor productivo, y el ticket no cumple su nombre | §5.4.1 |

---

## 16. Pendiente antes de PLAN

1. ~~Spec-review independiente (ronda 1)~~ ✅ — veredicto `CHANGES REQUIRED` (3 BLOCKING + 7
   NON-BLOCKING), los diez reproducidos y aceptados; ver la errata de la v1 arriba.
2. ~~Spec-review independiente (ronda 2)~~ ✅ — veredicto `CHANGES REQUIRED` (8 CLOSED, 2 PARTIAL
   + 8 nuevos N1–N8), los diez estados y los ocho nuevos reproducidos y aceptados; ver la errata de
   la v2 arriba.
3. ~~Spec-review independiente (ronda 3)~~ ✅ — veredicto `CHANGES REQUIRED` (0 BLOCKING + 7
   NON-BLOCKING: F7 residual, G-1…G-7), los siete reproducidos y aceptados; ver la errata de la v3
   arriba.
4. ~~Spec-review independiente (ronda 4)~~ ✅ — veredicto `CHANGES REQUIRED` (0 BLOCKING + 7
   NON-BLOCKING: G-6/G-7 residuales + H-1…H-5), los siete reproducidos y aceptados; ver la errata de
   la v4 arriba.
5. ~~Spec-review independiente (ronda 5)~~ ✅ — veredicto `CHANGES REQUIRED` (0 BLOCKING + 7
   NON-BLOCKING: H-1 PARTIAL + I-1…I-7), los siete reproducidos y aceptados; ver la errata de la v5
   arriba.
6. ~~Spec-review independiente (ronda 6)~~ ✅ — veredicto `CHANGES REQUIRED` (0 BLOCKING + 4
   NON-BLOCKING: J-1…J-4-junto-con-J-5), los cuatro reproducidos y aceptados; ver la errata de la v6
   arriba.
7. ~~Spec-review independiente (ronda 7)~~ ✅ — veredicto **`APPROVED FOR PLANNING`** (0 BLOCKING +
   1 PARTIAL en J-3 + 4 NON-BLOCKING de higiene), ver la errata de la v7 arriba. **Bucle
   cerrado.**
8. **No** pasar a PLAN hasta que el review no bloquee — **ya no bloquea**; la SPEC queda aprobada
   para PLAN.

---

## 17. Gates exactos del repo (F10)

La verificación de cada wave, y del HEAD final, usa las gates del repo (como R1-03 §16), no solo
`pytest`:

```
conda activate rpg                             # AGENTS.md §1
pip install -e .[dev]                          # instalación editable, sin PYTHONPATH
pytest                                         # suite completa
ruff check .                                   # lint
ruff format --check .                          # formato
mypy src/dm_agent                              # tipos (gradual)
python scripts/check_perfil.py                 # config de perfiles coherente
python scripts/check_linea_base.py             # SIN re-anclar (R0-04)
make check                                     # si existe el target
```

Notas que R1-02/R1-03 ya fijaron y que R1-04 hereda:

- `filterwarnings=["error"]` en la config de pytest: un warning nuevo es rojo.
- **Toda sonda de auditoría va a `/tmp`**, nunca dentro del árbol: una sonda dentro del repo
  contamina la suite (lección N-8 de R1-02). Aplica a los cuatro negros de G-S, que montan copia
  del árbol.
- **Aislamiento obligatorio del storage para los bancos que escriben el artefacto (H-3 de la
  ronda 4).** T-SEL, T-CLI-2, T-CLI-7 y T-CLI-8 escriben **`seleccion_campaña.json`**. Si lo
  hacen contra el `storage/` real del repo (gitignorado y compartido), un test deja una selección
  persistida que el siguiente `main([])` resuelve por el paso 2; si esa campaña es legacy, el
  arranque da `ErrorResolucionCampaña` y `tests/test_smoke.py:26` (`assert main([]) == 0`) pasa a
  fallar **de forma no determinista**. Todo banco que escriba el artefacto usa un `storage_dir`
  temporal (`tmp_path`, como ya hacen los tests de reparación de `bucle.py`) y `monkeypatch` de
  `bucle._dir_sesiones` si construye `SesionInteractiva`; **ninguno** toca `./storage`. Es el mismo
  invariante que AGENTS.md §16 exige para los tests («fixtures aislados, nunca tocan `storage/`»).
- El pipeline de verificación con barras se delega al plan (no se escribe dentro de una celda).

### 17.1 Coste R0-04 de los bancos nuevos

Los bancos **T-ES/T-SEL/T-RES/T-CLI/T-AUD** son **nuevos**, y el diferencial de R0-04
(`scripts/_regreso/diferencial.py:40`) clasifica un test nuevo como `VERDE` (`{nuevo, sin_cambio, cambiado_no_debil}`), así que **no** obligan a re-anclar `tests/_regreso/linea_base.jsonl`. Lo que
sí exige R0-04 es que **cero** tests preexistentes **debilienten** (se borren, se `xfail`-len, se
salten o pierdan asertos) y que no aparezcan supresiones ejecutables nuevas en el diff (criterio
semántico sobre AST, no por subcadena: R1-03 C-9). La suite debe pasar de `1863 passed`
(HEAD de R1-03) a `1863 + N` sin un solo rojo.

El principio de la verificación por commit (§13.1) se mantiene: «verde» es del **proceso**, y la
integración (squash vs histórico con nota) se decide por escrito, no en silencio (§4.1 AGENTS.md).

**El conteo «1863 passed» es el de R1-03 (`6258bf9`), no el del HEAD de partida `ba66634`** (dos
commits más tarde). El plan **re-mide** en `ba66634` antes de fijar el número de partida; hasta
entonces «1863 + N» es una estimación, no un aserto.
