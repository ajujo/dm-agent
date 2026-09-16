# SPEC-REVIEW 4 — R1-03 «La biblioteca de aventuras como capa invocable»

- **Objeto:** `doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md` (1505 líneas). **Leído ENTERO** (offsets 1-400, 401-800, 801-1200, 1201-1505); agotado.
- **HEAD:** `5b57df1`. Todas las sondas se ejecutaron **fuera del repo** sobre `git archive HEAD | tar x -C /tmp/r103d`.
- **Ronda 4.** Precedente R1-02: aprobación en su ronda 4.

**Recuento: 0 BLOCKING, 8 NON-BLOCKING.**

Las tres correcciones que la v3 debió aplicar (F-B, F-A, F-C) **están aplicadas y verificadas**.
Ningún hallazgo de esta ronda toca el contrato vinculante (las cinco tools, el diseño de
`MutadorAventura`, los 21 casos T-A, los criterios C-1…C-13, ni las citas que sostienen una
decisión). Todos son erratas reproductibles / anclas de línea de una línea / estructura de
tabla que el plan debe barrer a una v4.

---

## (1) Verificación de las 3 correcciones de la v3

### F-B — §11.0 «cada banco importa solo capas existentes» → **MET**
El principio falso ya **no** está en la afirmación viva de §11.0. La línea 1128-1129 dice ahora
la verdad por banco, verificado por lectura:

> (1128) sí apuntan, en el paso en que entran, a capas que ya existen (`nucleo.mutaciones` y
> (1129) `esquemas.aventura`); el **banco de herramientas no** — entra en el paso 1a e importa …

`grep -niE 'cada banco importa|cada import apunta|capas que ya existen'` sólo devuelve
prosa histórica de las tablas de errata (líneas 25, 51, 79), no la afirmación viva de §11.0.
Coherente con la segunda tabla («este banco **sí** importa un módulo inexistente»). **No hay
hallazgo.**

### F-C — recuento de ADRs = 12, y 12+9+1=22 → **MET**
```
$ ls docs/decisiones/ | grep -c '^0'      → 12
$ ls docs/decisiones/ | wc -l             → 22
```
12 ADR = 0001-0009, 0013, 0017, 0018 (verificado `ls`). 9 `D-VISION-*` (01-09). 1 `README.md`.
12+9+1 = 22. §13 dice exactamente «12 ADR + 9 D-VISION-* + README.md = 22». **No hay hallazgo.**

### F-A — ramas `seleccion |=` = 16 en errata y cuerpo; el comando citado lo reproduce → **MET (headline) con sub-comando roto (F2)**
- Comando primario del cuerpo (§1.7): `grep -oE "seleccion \|= TOOLS_[A-Z_]+"` → **16** ✓ (16
  conjuntos distintos, verificado con `sort|uniq -c`).
- AST: `AugAssign` sobre `seleccion` → **16** ✓.
- Narrativa BRE: `grep -c "seleccion \|="` (una barra invertida, una barra) → **104** ✓
  (verificado: lee `\|` como alternancia `seleccion ` OR `=`; 104 líneas contienen `=`).
- **PERO** el sub-comando que la propia celda F-A ofrece como prueba, `grep -cF "seleccion \|="`
  → **0**, no 16 (verificado). Ver **F2**.

La cifra de ramas (16) es correcta en errata, cuerpo y comandos primarios; la cifra es **MET**.

---

## (2) Cifras y comandos reproducibles — lista explícita con valor medido

| cifra afirmada | comando | medido | estado |
|---|---|---|---|
| T-A por ids = 21 | 1+1+18(T-A-2…19)+1 | **21** | ✓ |
| T-A por banco = 21 | 4 mutador + 2 esquemas + 15 herramientas | **21** | ✓ |
| banco de herramientas = 15 | enumerate T-A-1a,5-10,12-19 | **15** | ✓ |
| vocabularios `_PALABRAS_*` = 14 | `grep -cE '^_PALABRAS_[A-Z_]+ ='` | **14** | ✓ (el comando **de la celda** da 0 → F1) |
| conjuntos `TOOLS_*` = 16 | `grep -cE '^TOOLS_[A-Z_]+'` | **16** | ✓ |
| ramas `seleccion |=` = 16 | `grep -oE`/AST | **16** | ✓ (sub-celda `-cF` da 0 → F2) |
| `_PALABRAS_AVENTURA` elementos = 13 | §7.3 propuesta | **13** (todos distintos) | ✓ (coincide §15 «13 frases») |
| ficheros modificados = 13 | filas tabla §13 | **13** | ✓ (§17 también 13) |
| ficheros nuevos = 5 | §13 «Nuevos (5)» | **5** | ✓ |
| 12 ADR + 9 D-VISION + README = 22 | `ls` | **22** | ✓ |
| `existe_campaña` en ficha.py = 3 | `:116/:249/:299` | **3** (claim acotado a ficha.py) | ✓ |
| 16 módulos en `herramientas/` | `ls -1 *.py \| wc -l` | **16** | ✓ |
| 11 aristas del ciclo | suma `TRANSICIONES_DE_AVENTURA` (2+2+3+3+1+0) | **11** | ✓ |
| `es_transicion_legal` grep por fichero | 4 transicion / 2 `esquemas/__init__` / 1 esquemas/aventura | **7 en 3 ficheros (4/2/1)** | ✓ |
| `es_transicion_legal` llamadas por AST (excl. módulo def) | `ast.walk` | **1** (`transicion.py:811`) | ✓ |
| `aventura_activa_id` en `src/` = 0 | `grep -rn` | **0** | ✓ |
| `activo.json`/`indice.json` grep = 3, todos docstring | `grep -rnIE` | **3** (`transicion:749`, `gestor:397`, `gestor:448`, los tres prosa) | ✓ |
| `VERSION_ESQUEMA_CAMPAÑA == 1` | `campaña.py:31` | **1** | ✓ |
| `check_linea_base.py` verde sin re-anclar (C-9) | `python scripts/check_linea_base.py` | **rc=0** «contrato de regresión válido» | ✓ |
| `# noqa` preexistente en transicion.py:55 (C-9) | `grep -n` | **:55 único** | ✓ |
| suite completa sobre copia (baseline) | `PYTHONPATH=… pytest -q` | **1840 passed** | ✓ |
| auditoría supresión + aventura_transicion | `pytest -q` | **111 passed** | ✓ |

**Baselines verdes** confirman que R1-02 entrega lo que el documento afirma de sus primitivas,
y que C-3 («los cinco rojos del ciclo de R1-02 siguen verdes sin editar») y §9.2 son ciertas.

### Comandos del documento que **no** reproducen su cifra

**F-1 (NON-BLOCKING)** — **Cláusula:** celda F-3′, columna «verificación propia»: «el comando
con el que se midió» el recuento de vocabularios. **Hecho:** el comando escrito literal en la
celda (línea 53) es `grep -cE "^_PALABRAS_[A-Z_]+ = \{\{"` (doble llave). Ejecutado sobre la
copia → **0**, no 14:
```
$ grep -cE "^_PALABRAS_[A-Z_]+ = \{\{" src/dm_agent/nucleo/seleccion_tools.py   → 0
$ grep -cE "^_PALABRAS_[A-Z_]+ = \{"  src/dm_agent/nucleo/seleccion_tools.py   → 14
```
El fichero usa `= {` (una llave). La cifra (14) es correcta por otros medios; el **comando
ofrecido no la reproduce**. Es exactamente la enfermedad que F-3′/F-A/F-C existen para cerrar
(«un predicado de recuento que no reproduce su propia cifra»), y contradice la promesa de
standing de F-A: «A partir de ahora **toda** cifra del documento lleva el comando con el que se
midió». **Impacto:** no vinculante (la cifra material 14 es cierta y §1.7 la re-verifica con el
número correcto); es una autoafirmación falsa en columna de evidencia. **Remediación:** cambiar
`\{\{` → `\{` en la celda F-3′ (y en cualquier otro sitio que la repita).

**F-2 (NON-BLOCKING)** — **Cláusula:** celda F-A, «verificación propia»: «`grep -cF
"seleccion \|="` → 16». **Hecho:** con `-F` la barra invertida es literal; el fichero contiene
`seleccion |=` (sin barra), así que el patrón fijo `seleccion \|=` no casa nada:
```
$ grep -cF "seleccion \||=" ...   (backslash-pipe, fijo)   → 0
$ grep -cF "seleccion |=" ...     (sin backslash)          → 16
$ grep -cF '\|' ...                                        → 0   (ningún backslash-pipe en el fichero)
```
La cifra 16 es correcta (AST y `grep -oE` la dan); el sub-comando `-cF` **de la celda F-A** da 0.
Ironía exacta: el hallazgo que denuncia «un predicado que no reproduce su cifra» introduce otro
en su propia columna de prueba. **Impacto:** no vinculante. **Remediación:** escribir
`grep -cF "seleccion |="` (sin backslash) → 16, o retirar el sub-comando.

**F-5 (NON-BLOCKING)** — **Cláusula:** §1 encabezado: «Todo lo de esta sección es **ejecutado
contra el árbol en `5b57df1`**, no recordado»; §1.8 muestra `ls storage/campañas/` con nombres
concretos. **Hecho:** el árbol de trabajo real contiene campañas **distintas**:
```
$ ls storage/campañas/   (real)
campana_bench_a  campana_demo  campana_qa_turno  campana_tyr
```
§1.8 lista `campana_demo  campana_demo_2  campana_la_ruina_olvidada  campana_la_vigilia_del_trono`
— sólo 1 de 4 nombres (`campana_demo`) casa. Ninguno de los tres nombres divergentes aparece
tampoco en la spec de R1-02 (grep sin resultados), luego no es cita heredada. **Nota de
alcance:** `storage/` está gitignorado, así que `git archive HEAD` (el entorno de sonda
sancionado) **no lo contiene**; §1.8 no es reproducible contra HEAD por construcción.
**Impacto:** no vinculante — los invariantes materiales sí se sostienen y están verificados:
son **cuatro** campañas (§1.8/§0.3.1 «cuatro campañas reales»), **ninguna** tiene `meta.json`
ni `aventuras/` (verificado `find`), y R1-03 no debe tocarlas. El defecto es que una
afirmación etiquetada «ejecutado, no recordado» no reproduce contra el árbol. **Remediación:**
regenerar §1.8 con el `ls` real actual, o reetiquetarlo como «estado mutable de `storage/` (no
conmutable); el número (4) y la ausencia de `meta.json`/`aventuras/` son lo que fija el
invariante, no los nombres».

---

## (3) Re-anclaje de citas de línea

**Todas las citas de la lista de prioridad del encargo casan contra `5b57df1`** (verificado con
`sed -n` sobre la copia):

- `mutaciones.py:97` (`SinRegistroDeEventos(TransicionInterrumpida)`) ✓
- `:227-242` (`_gate_log`; docstring 229-239, check 240-242) ✓
- `:240-242` (el check `if self.registro_eventos is not None: return / raise`) ✓
- `:255-266` (comilla «Sin conmutador se aplica el mismo contrato (escribir estado, appender
  con dedupe por `id`, en ese orden) pero sin pendiente» — en 260-262) ✓
- `:587` (`transiciones_de_bucle`) ✓; clases `MutadorFicha:508`/`Combate:540`/`Entidad:567` ✓;
  no existe `_directo_aventura` ✓
- `bucle.py:137-138` (cita textual «Dos conmutadores distintos …») ✓ (la frase completa termina
  en `:139`; la línea 137 empieza «Dos conmutadores» — rango correcto para el material) ✓
- `bucle.py:188/:209/:213` (aguja `http_client`: parámetro / campo / llega al cliente) ✓
- `bucle.py:227-249` (§7.4 — ancla **distinta y legítima**: dónde se construye `self.transiciones`
  para `reparar`) ✓
- `agente.py:304-322` (`_tools_para_turno`; `esquemas_disponibles(ctx=None)` en `:311`) ✓;
  `:322` (`return seleccionadas or None`) ✓
- `ficha.py:84-90` (`__init__` construye `MutadorFicha`) ✓; `:116/:249/:299` (tres
  `existe_campaña`) ✓; `:172-173` (nota «ruta la pide el gestor») ✓; `:175-178` (`return` con
  `ruta_relativa`) ✓; `:306-310` (`crear_tools_ficha`) ✓
- `estado/gestor.py:394` (`listar_aventuras`) ✓; `:416` (`aventuras_ilegibles`) ✓; `:258`
  (`existe_campaña`) ✓; `:261-264` (`crear_campaña_si_no_existe` crea `fichas/`, no
  `aventuras/`) ✓; `:327/:355/:361/:437/:112` ✓; `:74` (`ErrorEstadoInvalido`) ✓
- `estado/transicion.py:673-678` (rechazo nacer jugado: `if aventura.estado is not BORRADOR:
  raise TransicionInterrumpida`) ✓; `:811` (`if not es_transicion_legal(previo.estado,
  estado_nuevo)`) ✓ y **única** llamada por AST ✓; `:223` (`TransicionInterrumpida`) ✓; `:632`
  (`guardar_aventura`) ✓; `:683` (`_nombre_tool(…, "aventura.crear")`) ✓; `:705`
  (`cambiar_estado_aventura`) ✓; `:761-779` (StrEnum/dos metas activa) ✓; `:1213-1219`
  (`_nombre_tool`) ✓
- `seleccion_tools.py:537-542` (`_sin_acentos` NFKD + quitar combining) ✓; `:545-548`
  (`_compilar_patron` normaliza por dentro; `def` en 546) ✓; ramas `:739`, `:749`…`:774`,
  `:783`…`:789` ✓; fallback `:727` `return frozenset()` / `:728` `return None` ✓;
  `TOOLS_CONDICIONES` docstring `:642-646` ✓; `_PALABRAS_MEMORIA:274-283` con `"continuar"` en
  `:281` ✓; `_PALABRAS_FICHA` `"ficha"` en `:191` ✓; `_PATRON_ACCION_FICHA_EXPLICITA:514` y
  rama `coincide_ataque and not accion_ficha_explicita` en `:736` ✓
- `base.py:19-25` (`ResultadoHerramienta` cinco campos, `avisos` en `:25`) ✓
- `esquemas/evento.py:43-45` (`crear_evento`, `uuid4().hex` en `:45`) ✓
- `estado/eventos.py:62-69` (`contiene_id`) ✓
- `test_auditoria_rutas_mutacion.py:142` (`AUTORIZADOS_A_ESCRIBIR = {"estado/gestor.py",
  "estado/transicion.py"}`) ✓; `:151-154` (`REGISTROS_DE_EVENTOS_OBLIGATORIOS`) ✓; `:410-426`
  (visitante R8) ✓; `:429-433` (R4) ✓; `:399-407` (R5/R6 `_getattr`) ✓; `:650` (ALLOWLIST sin
  `herramientas/`) ✓; `:706` (`"GL": PERMITIDOS_GL`) ✓; `:2624`/`:2648` (asertos G-E1) ✓
- `docs/decisiones/0009:170` (Consecuencias «las cinco tools de R1-03 … auditar y envolverlas») ✓;
  `:113-114` (D-5 disyuntiva R1-03/R1-05) ✓; `:71` (D-3 bump apunta a R1-03) ✓; ADR-0009 tiene
  **D-1…D-8, no D-9** → «D-9 es el hueco correcto» ✓
- `r1-02 spec:172/:184-185/:191-192` ✓; `BACKLOG.md:215` ✓; `PLAN_FASES.md:173` ✓;
  `ARQUITECTURA.md:328/:378/:341/:66` ✓; `esquemas/__init__.py:7` ✓; `herramientas/__init__.py`
  6 líneas ✓; `gestor_estado.md:138` ✓; `D-VISION-03:23` ✓

Tres anclas están **desviadas** — hallazgos F-6, F-7, F-8:

**F-6 (NON-BLOCKING)** — **Cláusula:** §1.1, cierre: «el agujero de R1-03 es exactamente la capa
de invocación, y R1-02 lo declaró como suyo (`aventura-ciclo-vida.md:187-192`, ADR-0009
Consecuencias)». **Hecho:** ADR-0009 tiene **188** líneas; `:187-192` cae en la sección *Coste*
(concurrencia: «dos procesos podrían activar dos aventuras … se nombra, no se resuelve»), no en
Consecuencias. Las Consecuencias que declaran el agujero como de R1-03 están en `:168-170` — y la
**propia §0** del documento cita correctamente `:170`. Es decir, §1.1 y §0 anclan el **mismo
hecho** a líneas incompatibles, y la de §1.1 es errónea (y parcialmente fuera del fichero).
**Impacto:** no vinculante (el hecho es cierto y correctamente anclado en §0/`:170`). **Impacto
de decisión:** nulo, pero es una cita que «sostiene una decisión» y está mal. **Remediación:**
reapuntar §1.1 a `:168-170`.

**F-7 (NON-BLOCKING)** — **Cláusula:** §10 título y §8: «Corrección del comentario de
`esquemas/campaña.py:28-29`» / «solo el comentario `:28-29`». **Hecho:** el bloque de comentario
`#:` ocupa las líneas **28-30** (tres líneas: «Sube a 2 cuando R1-03 añada el puntero a la» /
«…y ese bump lleva su migración…» / «(AGENTS.md §10).»; el valor está en `:31`). §13 cita el
mismo comentario como `:28-30`. El documento da **dos rangos distintos** (`:28-29` vs `:28-30`)
para el mismo objeto, y `:28-29` es incompleto (deja fuera «(AGENTS.md §10).»). **Impacto:** no
vinculante. **Remediación:** unificar a `:28-30`.

**F-8 (NON-BLOCKING, dos anclas de una línea, material correcto en ambos casos):**
1. §6/§1.4 citan «el docstring de `cambiar_estado_aventura` (`transicion.py:726-731`)» para la
   frase «inventarlos aquí sería una segunda fábrica de hechos». La frase está en **:732**, una
   línea fuera del rango citado (el rango contiene la regla circundante pero no la línea citada).
2. §5.3 punto 3: «`return escrita` en `transicion.py:840`, con la lectura en `:835`». Verificado:
   `escribir_meta_aventura_por_texto(…)` en `:833`, `escrita = self.gestor.cargar_aventura(…)`
   (la lectura) en **:835** (correcto), `return escrita` en **:841** (no 840). Off-by-one en el
   `return`; la lectura `:835` es correcta.
**Impacto:** cosmetic-of-record; ninguna cambia una decisión. **Remediación:** `:726-731`→ incluye
`:732`; `:840`→`:841`.

---

## (4) Falsabilidad de los 21 T-A y de C-1…C-13

**Falsables y con rojo asignable** (verificado por lectura de la firma/mutación nombrada contra
el código): T-A-1a, T-A-1b, T-A-2, T-A-3, T-A-4, T-A-5, T-A-6, T-A-7, T-A-8, T-A-9, T-A-10,
T-A-11, T-A-12, T-A-13, T-A-14, T-A-17, T-A-18, T-A-19.

- **T-A-1a/1b** — montables sin conmutador (verificado: `_ToolFichaBase`/`crear_tools_*` aceptan
  `transiciones=None`, `no _directo_aventura` existe); el negro (quitar `_gate_conmutador` →
  `AttributeError` en vez del error de negocio) es un rojo real de aserción de tipo/mensaje. ✓
- **T-A-2** — caso bien construido: el gate heredado `_gate_log` sólo mira `registro_eventos`
  (`:240-242`), así que con `registro_eventos` presente y `transiciones=None` el gate heredado
  **no** corta; el rojo (no lanzar `SinConmutadorDeTransicion`) es real y distingue el gate nuevo
  del heredado. ✓
- **T-A-11** — vocabulario derivado; negro «añadir clave a `datos`» → el `==` exacto falla. ✓
- **T-A-13** — `disponible(None)==(True,"")` + `esquemas_disponibles(None)` contiene los cinco;
  negro «hacer `disponible` depender de `ctx`/mundo» → rojo. ✓
- **T-A-15** — **no** es un rojo de TDD inicial (ya se satisface en el árbol de partida:
  verificado `VERSION_ESQUEMA_CAMPAÑA==1`, `Campaña` 4 campos, `aventura_activa_id` 0 en `src/`),
  y **§13 paso 7 lo dice explícitamente** («Este paso no promete un rojo para T-A-15 y lo dice»).
  Sí tiene violación posible (añadir el campo → 3 rojos). Cumple C-15/C-17 sin autoafirmación
  falsa. **No es hallazgo** — es el patrón honesto. ✓

**T-A-20** y **T-A-16** tienen defectos → F-3, F-4.

**C-1…C-13** — todos con predicado ejecutable o negro con dientes:
- **C-2** — predicados verificados: `VERSION==1`, `Campaña` 4 campos, `aventura_activa_id` 0 en
  `src/`, `activo/indice.json` 0 en literales del AST (3 ocurrencias grep, las tres docstring —
  verificado), ficheros no existen. Honesto: acota a `src/**` + 3 asertos de modelo, y declara
  que «el grep de una cadena ausente sobre prosa no es un criterio». ✓
- **C-3** — AST llamadas a `es_transicion_legal` excluyendo módulo def = **1** (verificado);
  desglose grep 4/2/1 = 7 (verificado). ✓
- **C-4** — ≥1 evento / sin-conmutador; negro sobre bytes + ceros. ✓
- **C-8** — observador `find storage/campañas -type f -exec sha256sum {} \;` (comando **ejecutable**,
  `sha256sum` existe; `sha2566sum` ya no aparece en la celda — verificado). Nota de worktree
  correcta (`storage/` no heredado). ✓
- **C-9** — `check_linea_base.py` rc=0 (verificado); predicado del **diff**; ancla `# noqa`
  preexistente en `transicion.py:55` verificada. ✓
- **C-12** — negro «desmontar `tmp_path` → AssertionError sobre el montaje». Falsable. ✓
- **C-13** — `git diff --name-only … -- skills/` → 0; redactado como predicado de diff (no como
  «`CargadorSkills` no la elige», que R1-02 retiró por sin-violación-posible). ✓

**F-3 (NON-BLOCKING)** — **Cláusula:** §11, fila T-A-20. **Hecho:** la fila tiene **4 celdas**
(5 `|`) contra una cabecera de **3 columnas** (`| id | prueba | rojo |`, 4 `|`). Verificado:
```
T-A-20 pipes: 5   |   T-A-1a pipes: 4   |   T-A-11 pipes: 4   (header: 4)
```
La cuarta celda (basura) es el fragmento huérfano «del lote al reconstruirlo en `reparar` → el
dedupe falla y hay dos líneas del mismo hecho → rojo (ya cubierto por R1-02…)», que **resucita el
mismo rojo que F-6′ retiró** («quitar el `id` del lote al reconstruirlo en `reparar`» … «ese
experimento **no** ponía roja esta prueba»). El negro **corregido** (`id=` ignorado) **sí** está
presente como columna `rojo` correcta. Un implementador que lea la tabla a ciegas ve dos «rojo»
competitivos para T-A-20. **Impacto:** no vinculante (la columna `rojo` canónica es la correcta);
es un residuo estructural de la reparación de F-6′. **Remediación:** borrar la cuarta celda de la
fila T-A-20; dejar una sola columna `rojo` = «`id=` ignorado».

**F-4 (NON-BLOCKING)** — **Cláusula:** §11, negro de T-A-16: «suprimir el `avisos` de `datos` →
rojo». **Hecho:** contradice §5.3 y la corrección F-9′, que **mover** la denuncia de metas
ilegibles **fuera** de `datos` **al campo `avisos`** del `ResultadoHerramienta` (`base.py:25`,
verificado que `avisos` es campo del dataclass, no clave de `datos`). §5.3: «la denuncia va en
`avisos`… `datos` de `listar` queda como `{"aventuras": [...], "activa": …}`». No hay `avisos`
dentro de `datos`. La falsabilidad se sostiene (suprimir la denuncia pone rojo el caso «denuncia
ilegibles»), pero el negro nombra una localización (`avisos` de `datos`) que el contrato ya no
define. Además «las cuatro salidas del esquema v1» es vago (docs/esquemas/aventura.md habla de
«dos salidas» de lectura y «cuatro decisiones de grafo», no de «cuatro salidas»). **Impacto:** no
vinculante; residual pre-F-9′. **Remediación:** reescribir el negro como «suprimir la denuncia
del campo `avisos` del `ResultadoHerramienta` → rojo».

---

## (5) Coherencia de §13.1 (Verificación por commit)

Verificada por lectura + grep:
- §13.1 «Verificación por commit» afirma **ningún paso 1a-6 deja verde la suite; el primer HEAD
  verde es el del paso 7** (línea 1357). No hay ninguna frase en ninguna sección que siga
  prometiendo verde en 1a-6: `grep -niE 'paso 2-7|cada paso 2-7|debe dejar la suite verde'` sólo
  devuelve la prosa de errata que **cita** la promesa falsa de v2 para corregirla. ✓
- Coherencia §11.0 ↔ §13.1: §11.0 segunda tabla («el banco: 4; T-A-8/9/10 en el 5, T-A-14 en el 6,
  T-A-13 en el 7; proceso verde por primera vez: paso 7») casa con §13 pasos 5/6/7 y con el paso 4
  («pone verdes 10 … quedan rojos los cinco … T-A-8,9,10,13,14»). 10 verdes + 5 rojos = 15 = tamaño
  del banco de tools. ✓
- Coherencia con AGENTS.md §4/§4.1: los dos caminos ofrecidos (un solo commit verde = precedente
  R1-02 / histórico con nota de intermediario = precedente R1-01 + §4.1) son los dos que AGENTS.md
  §4.1 ya documenta, y la prohibición de «fusionar en silencio» replica §4.1. ✓
- La regla de sonda §13.2 (todo en `/tmp`, `test_auditoria_supresion.py:44-47` audita árbol real →
  sonda interna produce rojos falsos) es cierta: verificado que el test aserta
  `auditar_supresion(raíz)==[]` sobre el árbol real, y que la suite verde en la copia (1840 passed)
  no se vería afectada por sondas fuera del repo. ✓

**Sin hallazgo** en §13.1.

---

## (6) Contradicciones con invariantes cerrados

Ninguna contradicción material encontrada:
- **ADR-0009 D-1…D-8** verificados como usados y **D-9** libre → la afirmación de §12 «D-9 es el
  hueco correcto, no un ADR nuevo» es cierta. Uso de D-3 (bump apunta a R1-03, `:71`) y D-5
  (disyuntiva `:113-114`) correcto. ✓
- **A-5/A-6/A-7/A-9** (R1-02): «unicidad derivada del FS (A-6/A-7)» replica la propia línea 791 de
  R1-02; A-6 «una sola autoridad por dato», A-7 «universo = FS», A-9 «ningún token de ruta nuevo»
  son consistentes con I-A-1/I-A-4/I-A-8. ✓
- **I-2/I-4/I-5/I-7** (R0-03): I-2 «mutación persistida ⇒ ≥1 evento» (verificado en spec R0-03:57)
  usado correctamente en §5.2/§5.3; I-A-7 (no debilitar R0-04) alinea con §9.4. ✓
- **R-8/R-14** (R1-01): R-8 («R1 no audita el receptor `transiciones`») alinea con la nota
  `REGISTROS_DE_EVENTOS_OBLIGATORIOS` (transiciones opcional a propósito); R-14 (mutador de
  `GestorEstado` sin llamador productivo) — verificado: `guardar_campaña` no tiene llamador fuera
  de `estado/` (`grep` sin resultados), soporte de §7.2. ✓
- **AGENTS.md §15/§16/§17/§19**: §15 (no `xfail`) respetado por prohibición explícita en §11.0;
  §16 (backup antes de `storage/`) citado como salida del bloqueo D-5; §17 (logs append-only) sin
  conflicto; §19 (nombres: tools `<toolset>.<accion>` → `aventura.crear`, API `aventura_crear`)
  coherente con `nombre_interno_a_api`. ✓
- **contrato R0-04** (`scripts/_regreso/supresion.py:74-85`): familias de subproceso verificadas
  (subprocess.run/Popen/check_output/call, os.system/popen/spawn*/exec*, pty.spawn,
  asyncio.create_subprocess*); §9.4/§13.2/T-A-14 (verificación por import con `http_client`, sin
  subproceso) respetan el contrato. ✓
- **guardas `test_auditoria_rutas_mutacion.py`**: I-A-8 («cero entradas nuevas») y la promesa de
  «cero ediciones» del fichero son coherentes con `AUTORIZADOS_A_ESCRIBIR` y G-L/G-E1 (consumidores,
  no productores). ✓

**Sin hallazgo** en §6.

---

## Conclusión

Las tres correcciones que la v3 estaba obligada a aplicar (**F-B, F-A, F-C**) están **aplicadas y
verificadas contra `5b57df1`**. El contrato vinculante (cinco tools, `MutadorAventura` sin camino
directo, «seleccionar» = `→ ACTIVA`, los 21 T-A con banco/paso/rojo asignables, los criterios
C-1…C-13, y **todas** las citas de línea que sostienen una decisión) **casa**.

Los ocho hallazgos son **NON-BLOCKING**: dos comandos de recuento rotos **dentro de columnas de
evidencia de errata** (cuyas cifras materiales 14 y 16 son ciertas por otros medios), una fila de
tabla malformada que resucita un rojo ya desautorizado (el negro corregido sí está en su columna),
un negro de T-A-16 con localización residual pre-F-9′ (falsabilidad intacta), nombres de campaña
de `storage/` obsoletos bajo una etiqueta «ejecutado» (invariante material preservado), y tres
anclas de línea desviadas (hechos materiales correctos y anclados correctamente en otro sitio).
Ninguno es un verde imposible, un rojo no-falsable, ni una autoafirmación falsa sobre el contrato
o una decisión — que es el umbral que el repo reserva para BLOCKING (F-1/F-1′/F-B).

Precedente R1-02: aprobado en su ronda 4 con no-blocking residuales a errata. Esta ronda 4 de
R1-03 **no encuentra ningún defecto BLOCKING**. Los 8 hallazgos deben barrerse a una v4 errata
pero no bloquean la implementación.

Working tree:
- `git status --porcelain --untracked-files=no` → **0 líneas** (tracked tree limpio; el árbol de producto no se tocó)
- `git status --porcelain | wc -l` → **40** (untracked: `.scratch/` + este informe; `storage/` gitignorado no aparece)

APPROVED FOR IMPLEMENTATION
