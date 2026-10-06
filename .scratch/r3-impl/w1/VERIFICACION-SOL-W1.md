# VERIFICACION-SOL-W1 — Revisión adversarial de implementación (R3 Wave 1)

- **Rol:** reviewer adversarial de implementación · **Modelo:** GPT-5.6 Sol (thinking high) · **Contexto:** fresco.
- **Base:** `3e742d7cd02761723cc4ffe312fbce7d17a4e6e2` · `~/Lab/Workspace/dm-agent-r3-w1` · rama `r3-w1`.
- **Modo:** REVIEW ONLY. 0 ediciones de producto/tests, 0 staging, 0 commit. Único artefacto: este fichero.

## 0. Preflight e import provenance

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `3e742d7cd02761723cc4ffe312fbce7d17a4e6e2` ✅ |
| `git branch --show-current` | `r3-w1` ✅ |
| staged | 0 ✅ |
| tracked modificado | solo `src/dm_agent/esquemas/__init__.py` (+19) ✅ |
| `which python` | `/home/ajujo/miniconda3/envs/rpg/bin/python` |
| `import dm_agent; __file__` | `/home/ajujo/Lab/Workspace/dm-agent-r3-w1/src/dm_agent/__init__.py` ✅ |
| `PYTHONPATH=src` en todas las corridas | ✅ (import explícito desde este árbol, no de estado editable ambiental) |

Diff real = 4 ficheros de producto (1 modificado tracked + 3 nuevos) + 2 tests + evidencia. W0 intacto (`git diff 3e742d7 -- compendio/` vacío).

## 1. Método

Lectura completa del plan R3 (§Wave 1 Task 2/Task 3, §Decisiones, §Tabla de valores
iniciales, §Riesgos), `H2-FROZEN.md`, `PLAN-VERIFICATION-R3.md` (Frontera A),
`TEST-MAP-R3.md` (G1), `RISK-MAP-R3.md`, `PLAN-CORRECTION-R3.md` (F-6),
`BUG-BOUNDARY-R3-R4.md`, `VERIFICACION-SOL-PLAN-R3-CLOSURE.md`, el RECON R3, W0
(implementación + Sol review) y W1 (`W1-CONTRACT.md`, `VERIFICACION-W1.md`). Inspección
real de los modelos, el loader, los 38 tests y los mutantes. Corridas con provenance
explícita.

## 2. Adjudicaciones primarias

### R3-W1-A1 — Formato físico de almacenamiento

**Decisión: C (tres ficheros con `clases.json` como dueño del metadata) — plan-consistente;
el portador concreto del metadata queda bajo-especificado pero es un detalle no
load-bearing, documentado.**

Evidencia de autoridad:

- El plan lista **exactamente tres** ficheros en W2: `compendio/srd_5.2.1/clases.json`,
  `especies.json`, `trasfondos.json` (§Wave 2, Files). No lista `catalogo.json`, ni
  manifest, ni agregado.
- El plan dice literalmente que el loader **«lee los tres JSON»** (Task 3 Step 1).
- El plan exige `Catalogo.fuente` **una sola vez** a nivel de catálogo, y que las
  **entradas no la dupliquen** (F-6).

Consecuencia: las opciones **A** (un único documento agregado) y **B** (manifest/raíz +
ficheros de categoría) requieren un **cuarto fichero que el plan no autoriza**. La opción
**C** usa exactamente los tres ficheros autorizados y honra «una sola vez». Entre las
variantes de C (metadata en uno de los tres, p. ej. `clases.json`, o replicada idéntica en
los tres validando igualdad), la implementación eligió la que respeta «ÚNICA» de forma
literal: **un único origen en disco**.

- **Lo especificado por el plan:** el layout de tres ficheros y «lee los tres JSON».
- **Lo bajo-especificado:** *cuál* de los tres transporta `version_schema`/`fuente`.
- **Impacto:** el portador es un detalle de contrato W1/W2, no una decisión de
  arquitectura: no crea doble autoridad, no duplica source, no impide que W2 materialice
  4+4+4 y no exige reescribir el esquema. Se documenta en `W1-CONTRACT.md §4` («W2 debe
  escribir la metadata en `clases.json`»).
- **Autoridad canónica:** los tres ficheros bajo `compendio/srd_5.2.1/`; `Catalogo.fuente`
  existe **una vez** (transportada por `clases.json`); el loader compone **un** `Catalogo`.
- **Atomicidad / consistencia multi-fichero:** la R3 no tiene writer runtime de catálogo;
  la publicación es un commit de datos de W2, y el loader falla cerrado si falta cualquier
  fichero. No hay fingerprint de generación compartido entre los tres (LOW L-2).
- **Feasibilidad W2:** W2 puede escribir `{"version_schema","fuente","clases":[4]}` en
  `clases.json` y `{"especies":[4]}` / `{"trasfondos":[4]}` en los otros dos, sin tocar el
  esquema. Sin gap.

Se registra como **LOW L-1** (portador bajo-especificado, documentado). **No** es Moderate:
el formato de tres ficheros está autorizado, y el sub-detalle no es arquitectónicamente
load-bearing.

### R3-W1-A2 — Frontera de datos R3/R4

**Decisión: todos los campos son explicitados por el plan; SEPARATED.**

Los campos no son inventados: están **literalmente** en el plan W1 Task 2 Step 1:

> `EntradaClase {id, nombre, descripcion, dado_golpe, es_lanzador, paquete_creacion}`;
> `PaqueteCreacion {equipo_inicial, ca_base_equipo, tope_destreza, escudo,
> sugerencia_atributos}`; `ItemEquipoInicial {objeto_id, nombre, cantidad, equipado}`;
> `EntradaEspecie`/`EntradaTrasfondo` mínimo.

- `dado_golpe` — requerido para el `hp_max` source-backed de R3-A6 (tabla de valores
  iniciales). Schema-only, sin cálculo. OK.
- `es_lanzador` — identidad de clase (R3-A5): booleano sin conjuros, sin slots. La
  docstring lo dice y no hay `spell`/`conjuro` funcional. OK.
- `ca_base_equipo` / `tope_destreza` / `escudo` — datos de creación del `PaqueteCreacion`
  para la fórmula R3-A6 `ca_base_equipo + min(mod, tope) + escudo` (o 10+mod); R4-04
  generaliza. No es motor de CA. OK.
- `sugerencia_atributos: Atributos` — autorizado por decisión 8 («puede proponer
  `sugerencia_atributos` del catálogo»), la tabla de valores iniciales (`atributos` ←
  usuario/`sugerencia_atributos`) y W2 Step 3. No impone asignación: es sugerencia. OK.
- `ItemEquipoInicial` — exactamente `{objeto_id, nombre, cantidad, equipado}`; sin daño,
  coste, peso ni mecánica de armadura. OK.

Sin competencias, sin skills, sin hechizos, sin progresión. **R3/R4: SEPARATED.**

### R3-W1-A3 — `validar_referencias_equipo`

**Decisión: validación estructural local (unicidad de `objeto_id` dentro del paquete de
cada clase); no inventa registro de objetos; SOUND con nota de nombre (LOW L-3).**

- R3 no tiene catálogo de objetos; el paquete de la clase **es** el conjunto de
  referencia. La única ambigüedad intrínseca es un `objeto_id` repetido dentro del mismo
  `equipo_inicial`.
- No crea namespace/registro de items ni importa mecánica de R4-04.
- W4 (`validar_elecciones`) será quien compruebe `objeto_id` inexistente contra el paquete.
- El nombre es más amplio que el comportamiento (LOW L-3): sugiere referencias cruzadas
  que hoy no existen.

## 3. Resto de comprobaciones

| # | Punto | Resultado |
|---|---|---|
| 3 | Modelos | Los 7 + `VERSION_ESQUEMA_CATALOGO`; sin campos futuros ocultos. |
| 4 | `extra="forbid"` | Presente en `FuenteCatalogo`, `ItemEquipoInicial`, `PaqueteCreacion`, `EntradaClase`, `EntradaEspecie`, `EntradaTrasfondo`, `Catalogo`. |
| 5 | Versión | `=1`; gate en `Catalogo` (0/2/negativos fallan). Físicamente en `clases.json` (ver A1). |
| 6 | Source metadata | Exactamente una en `Catalogo.fuente`; entrada con `fuente` ⇒ `ValidationError` por `extra="forbid"` (sin maquinaria de licencia por entrada). |
| 7 | Valores de fuente | El loader valida **forma**, no los valores H2 exactos (`srd_5.2.1`/`5.2.1`/`CC-BY-4.0`/`es`). Correcto: el plan asigna los valores exactos a **W2** (`test_catalogo_contenido.py`); W1 es forma. No se exige validación de contenido temprano. |
| 8 | Contenido H2 | 0. `compendio/srd_5.2.1/` = solo `README.md` de W0; sin IDs H2 en `src/` ni en tests. |
| 9 | Forma de ID | `^[a-z][a-z0-9_]*$`; los 12 IDs congelados casan; sin guiones en H2; mismo criterio que `guion.py` (R2) y R11. |
| 10 | Unicidad | Por categoría, documentada; el plan no exige unicidad global y las búsquedas/campos son por categoría. |
| 11 | Display | `nombre` es presentación; `id` autoridad; 0 integración con `Ficha`. |
| 12-18 | Campos R3/R4 | Ver A2. |
| 19 | `objeto_id` | Ver A3. |
| 20 | Competencias | Sin campo operativo; B-1 sigue R4-01. |
| 21 | Hechizos | Sin datos funcionales; `es_lanzador` solo identidad. |
| 22 | Progresión | Sin tablas/niveles. |
| 23 | Pureza del loader | 0 escrituras, 0 caché, 0 reparación, 0 red (`grep` de escritores/red = NONE; test de huella ×2). |
| 24 | Fallback vacío | No existe: fichero ausente/JSON/schema/versión ⇒ `ErrorCatalogo`. |
| 25 | Ficheros parciales | Falla cerrado: lee los tres; cualquiera ausente ⇒ `ErrorCatalogo`. |
| 26 | Consistencia multi-fichero | Sin fingerprint de generación común (LOW L-2); publicación = commit W2; sin writer runtime. |
| 27 | Ruta | `RUTA_CATALOGO_DEFECTO` = `<raíz repo>/compendio/srd_5.2.1` vía `parents[3]`; resuelta desde `__file__`, sin `cwd`. |
| 28 | Binding de licencia | El loader **no** revalida W0; el plan no lo pide. Sin doble autoridad. |
| 29 | Errores | `ErrorCatalogo` determinista para ausente/JSON/no-UTF8/schema/versión/duplicados. |
| 30 | Getters | `obtener_*` exactos; desconocido ⇒ `ErrorCatalogo`; sin fuzzy match. |
| 31 | Autoridad de getters | Sin tools; no vuelven el catálogo autoridad runtime fuera del servicio futuro. |
| 32 | Fixtures sintéticos | `clase_x`/`especie_y`/`trasfondo_z`/`objeto_a`/`dup`; 0 IDs H2. |
| 33 | No W2 | 0 IDs H2 en producto/tests. |
| 34 | No Ficha | `git diff 3e742d7 -- src/dm_agent/esquemas/ficha.py` vacío. |
| 35 | No tools | Sin `herramientas` en `personaje/`. |
| 36 | No R2 | Sin import de `esquemas.guion`. |
| 37 | `__init__.py` | Reexporta 8 símbolos; sin ciclo (suite completa verde); sin contenido W2. |
| 38 | Calidad de test | 38 tests; los del loader codifican el formato A1 (ver L-1); cubren errores, pureza, unicidad, slug, versión, getters. |
| 39 | Sensibilidad | 5 mutantes aislados en `/tmp/w1-sens`: extra, duplicado, versión, slug, refs; cada uno RED en su guarda exacta; control verde. |
| 40 | Duplicación de fuente | Rechazo por `extra="forbid"`, no por maquinaria custom. |
| 41-42 | Regresiones | W0 3 passed; R2-W0 34 passed (mismo árbol integrado, `PYTHONPATH=src`). |
| 43 | Full | 3707 passed con provenance explícita. |
| 44 | Calidad | Ver §4. |
| 45 | Install editable | Efecto de entorno, no de repo (L-4); provenance de tests verificada. |
| 46 | G1 | W1 cierra solo el tramo forma (esquema+loader); W2 conserva contenido/IDs/fuente real. |
| 47 | Feasibilidad W2 | Sin gap: el esquema representa 4+4+4 sin reescritura. |

## 4. Calidad y corridas (provenance explícita)

| Gate | Resultado |
|---|---|
| `PYTHONPATH=src pytest -q tests/test_catalogo_licencia.py` | **3 passed** |
| `PYTHONPATH=src pytest -q tests/test_guion_esquema.py` | **34 passed** |
| `PYTHONPATH=src pytest -q tests/test_catalogo_esquema.py tests/test_catalogo_loader.py` | **38 passed** |
| `PYTHONPATH=src pytest -q` | **3707 passed** (0:04:55) |
| `ruff check src tests scripts` | ✅ |
| `ruff format --check src tests scripts` | ✅ 327 files |
| `mypy src/dm_agent` | ✅ 101 files |
| `python scripts/check_perfil.py` | ✅ |
| `python scripts/check_linea_base.py` | ✅ |

`import dm_agent.__file__` = `.../dm-agent-r3-w1/src/dm_agent/__init__.py` en todas las corridas.

## 5. Hallazgos

**0 Critical. 0 Moderate.**

Residuales LOW (no bloqueantes):

- **L-1 (LOW) · Portador físico del metadata bajo-especificado.** El plan autoriza tres
  ficheros y «lee los tres JSON» pero no dice cuál transporta `version_schema`/`fuente`;
  W1 eligió `clases.json` y lo documentó. No crea doble autoridad ni bloquea W2.
  Autoridad: PLAN §Wave 1/§Wave 2 + F-6. Corrección mínima: ninguna; W2 debe seguir
  `W1-CONTRACT.md §4`.
- **L-2 (LOW) · Sin fingerprint de generación común.** `especies.json`/`trasfondos.json`
  no llevan versión; un snapshot mezclado no es detectable al cargar. Mitigado por ser
  datos estáticos publicados en un commit de W2 y sin writer runtime. No load-bearing hoy.
- **L-3 (LOW) · Nombre de `validar_referencias_equipo`** más amplio que su comportamiento
  (unicidad local de `objeto_id`). Sin registro de items inventado.
- **L-4 (LOW, entorno) · `pip install -e .`** dejó el entorno `rpg` apuntando a este
  worktree. Es estado de entorno, no de repo; la revisión no lo «arregla». La provenance
  de tests se forzó con `PYTHONPATH=src`.
- **L-5 (LOW) · `RUTA_CATALOGO_DEFECTO` vía `parents[3]`** asume checkout editable/repo;
  una instalación no editable resolvería a site-packages. El flujo canónico del repo es
  editable (`AGENTS §4`), así que no aplica hoy.

## 6. Tabla de cierre

| Punto | Veredicto |
|---|---|
| IMPORT SOURCE | `/home/ajujo/Lab/Workspace/dm-agent-r3-w1/src/dm_agent/__init__.py` |
| BASE | **PASS** (`3e742d7`) |
| MODELS | **SOUND** |
| SOURCE META | **CATALOG LEVEL** |
| R3-W1-A1 | **C — plan-consistente** (tres ficheros del plan; `clases.json` portador) |
| PHYSICAL FORMAT | **AUTHORIZED** (portador bajo-especificado, L-1) |
| CANONICAL AUTHORITY | tres ficheros `compendio/srd_5.2.1/*`; `Catalogo.fuente` única vía `clases.json`; loader compone un `Catalogo` |
| PARTIAL FILE SET | **FAIL-CLOSED** |
| R3-W1-A2 | **plan-authorized** |
| R3/R4 | **SEPARATED** |
| R3-W1-A3 | **unicidad local; sin registro** |
| EQUIPMENT REFS | **SOUND** (L-3 nombre) |
| LOADER | **SOUND** |
| WRITES | **0** |
| SHIPPED H2 | **0** |
| FICHA | **UNCHANGED** |
| COMPETENCIES | **R4-01** |
| SPELLS | **R4/H3** |
| R2 COUPLING | **0** |
| G1 W1 | **CLOSED** (tramo forma) |
| W0 | **3** |
| R2-W0 | **34** |
| W1 | **38** |
| FULL | **3707** |
| QUALITY | **GREEN** |
| STAGED | **0** |

## 7. Veredicto

**R3-W1 SOL REVIEW — APPROVED**

- **0 Critical**
- **0 Moderate**
- **W1: CATALOG SCHEMA + LOADER — CLOSED**
- **R3-W1-A1:** C — tres ficheros del plan; `version_schema`/`fuente` una sola vez en
  `clases.json`; el portador es un detalle bajo-especificado, documentado, no load-bearing.
- **PHYSICAL CATALOG FORMAT:** `compendio/srd_5.2.1/{clases,especies,trasfondos}.json`;
  `clases.json = {version_schema, fuente, clases}`, `especies.json = {especies}`,
  `trasfondos.json = {trasfondos}`.
- **R3-W1-A2:** campos plan-authorized; **R3/R4 SEPARATED**.
- **R3-W1-A3:** validación local de referencias de equipo (sin registro de items).
- **SOURCE METADATA:** CATALOG LEVEL
- **SHIPPED H2 CONTENT:** 0
- **FICHA:** UNCHANGED
- **G1:** W1 PORTION CLOSED
- **FOCAL:** 38 · **FULL:** 3707
- **QUALITY:** GREEN

READY TO COMMIT R3-W1.

NO corrections made.

Y PARA.
