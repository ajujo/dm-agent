# SPEC v5 — R1-02: Metadatos y ciclo de vida de `Aventura`

> Estado: **aprobada para implementación** (spec-review 4: `APPROVED FOR IMPLEMENTATION`;
> 8 hallazgos no bloqueantes aplicados como §F3-1…F3-9; **v5 = enmienda B-1/F3-10
> surgida de la verificación de plan**: los literales de §9 son **5 sitios / 6
> ediciones**, no «cinco literales»). Sin cambio de diseño funcional.
> HEAD de especificación: `cd0ffb5` (main). Baseline verificado: **1690 passed**,
> `ruff check .`, `ruff format --check .` (146 ficheros), `mypy src/dm_agent`
> (60 ficheros), `scripts/check_perfil.py`, `scripts/check_linea_base.py` (sin
> re-anclar) y `make check` verdes; tracked tree limpio.
> Trayectoria: planner → **v1** → review **BLOCKED (F-1…F-4 + 15 no bloqueantes)** →
> **v2** → review **BLOCKED (F1-1 + 4 no bloqueantes)** → **v3** → review
> **BLOCKED (F2-1 + 5 no bloqueantes)** → **v4** → review 4 **APPROVED** (8 no
> bloqueantes, aplicados como §F3-1…F3-9) → **v5** (este documento): enmienda **B-1 /
> F3-10** desde la verificación de plan, sin cambio de diseño.
> Crudo de las refutaciones archivado en `.scratch/r1-02/refutaciones/` (N1…N11 +
> `pydantic-version.txt` + estado del árbol). Recon: `.scratch/r1-02/planner-recon.md`.
> Informes: `.scratch/r1-02/spec-review-{1,2,3,4}.md`.
> Correcciones respecto a v3 marcadas `[v4:F2-n]`; respecto a v2, `[v3:F1-n]` /
> `[v3:nuevo-n]`.

## Errata de la v3 — qué cambió

Revisión 3: **1 bloqueante y 5 no bloqueantes.** El bloqueante era un defecto **de la
reparación que la propia v3 introdujo**: el predicado de bloqueo del paso 2b no era
decidible con la API que la misma v3 definía.

| id | hallazgo | verificación ejecutada | v4 |
|---|---|---|---|
| **F2-1** (bloq.) | §7.2 paso 2b / T-17 / C-18: el predicado «ilegible y **no archivada**» **no es decidible** con la API de §6.4. Las tres lecturas que observan una meta ilegible son `cargar_aventura` (lanza, no expone `estado`), `listar_aventuras` (la **descarta**) y `aventuras_ilegibles` (**solo la ruta**). «El registro que sí se entiende» y «el glob de ficheros vecinos» **no existen**: nombrarlos sería el índice que A-6/A-7/§5 prohíben | reproducido: vecinos = solo paths, `¿estado de x recuperable de los vecinos? False`. Y el pseudocódigo era **infalsable tal cual**: `[r for r in ilegibles if r != ruta_de(aid)]` compara `str` contra `Path` (`str != Path` es **siempre True** ⇒ el filtro que excluye la propia `aid` es un **no-op**), y `for a in ilegibles si a.estado` itera rutas que no tienen `.estado` | **Aceptado.** Nueva primitiva **`estado_en_crudo_aventura(ruta: Path) -> str \| None`**: *peek* pre-esquema **del mismo fichero** (`json.loads` → `dict.get("estado")` si es `str`; `None` ante `JSONDecodeError`/`UnicodeDecodeError`/ausente). No es una segunda fuente de verdad: lee el mismo `meta.json`, antes del esquema, y **no lo almacena**. Bloqueo = `peek != "archivada"`. Decidibilidad ejecutada (§17 N-11) |
| F2-2 | Los «cinco literales» estaban mal citados y auto-contradicdos: `:2612` es el assert del **blanco** (`test_ge1_el_universo…`, def `:2593`), **no** del negro; el negro es `test_ge1_refuta_…` (def `:2615`). §10 decía «los cinco cambian de valor (dos a derivación)» | `awk` sobre el árbol: `:2593` def del blanco, `:2612` su assert, `:2615` def del negro, `:2636`/`:2644` sus comparaciones, `:2648` el dict a derivar. Build verde del paso 5 medido por el review: **55 passed** editando **cuatro** valores + **una** derivación, y `:2612` **no se edita** (deriva solo) | **Aceptado.** §9 re-enumera: **cuatro** literales cambian de valor (`:556-563`, `:446-452`+`len==6` `:2723`, `:1141-1145`) y **uno** pasa a derivación (`:2648-2652`); `:2612`/`:2636` derivan solos. §10 y §1.0 reescritos para no contradecirlo |
| F2-3 | §9.1(b) afirmaba el verde del árbol conciliado **sin medirlo**, y §17 N-2 etiquetaba como árbol conciliado un árbol **sin reconciliar**; y N-1 decía «52 deselected» donde es «52 passed» | medido fuera del repo: árbol reconciliado del paso 5 → **55 passed**; «3 failed, 52 passed» corresponde al árbol **sin** reconciliar los literales (un rojo intermedio que §13.1 dice que no debe existir); N-1 real → `2 failed, 52 passed` | **Aceptado.** Cifras corregidas y **reetiquetadas por árbol**: N-2 pasa a nombrarse como el estado *sin reconciliar* de los literales, no como «escritor + literales» |
| F2-4 | §13.1 se auto-contradecía: «los pasos 1-4 son `tests/` solo y verde», cuando el propio §13.1 los etiqueta «rojo» y un fichero de tests que importa un módulo inexistente no puede estar verde | leído §13.1: paso 1 «Rojo…», paso 2 «(rojo: módulo inexistente)», paso 4 «(rojo)» | **Aceptado.** Se retira «y verde»; la separabilidad se enuncia **solo** por artefacto (cada rojo ejecutado y archivado), que es el criterio de C-17 |
| F2-5 | §1.5 describía mal la causa del rojo falso N-8: afirmaba que `_escritores_de_gestor_estado` **camina `SRC`** vía `_archivos` y que el `blanco` sale de `_métodos_de_gestor_estado` — las dos mitades del `==` **invertidas** | `grep -n "_archivos("` → llamadores en `:482,:503,:615,:853,:1934,:2074,:2187,:2519`, **ninguno** en `:2576`. `_escritores_de_gestor_estado` (`:2576`) usa `_métodos_de_gestor_estado(raiz)`; el `blanco` es `set(_ESCRITORES_SIN_EVENTO)`, un dict humano. Reproducido: copia de `estado/gestor.py` bajo `SRC` → rojos falsos **de R4/GL**, con `test_ge1_el_universo…` **y `test_gb1…` verdes** | **Aceptado, y ampliado `[v4:F3-3]`.** §1.5 reescrito: G-E1 y GB1 **no** caminan el proyecto (ambos usan `_métodos_de_gestor_estado`, `:1313`, fichero único). El walk culpable es el del auditor (`_archivos` `:118`, aplicado por `_auditar` `:604`) más `_dueno_del_escritor` (`:491`). Además se retira la cifra de rojos y la imputación a GB1 que **la propia v4** añadió: son el mismo defecto de método que N-8 denuncia. Es la misma clase de error que F-17 corrigió en los ADRs |
| F2-6 | `target.ruta_rel` citado en `_texto_pendiente:1083` | `sed` real: `:1083` es `"tool": tool,`; el dict `target` abre en `:1085` y `"ruta_rel"` está en **`:1086`** | **Aceptado.** Cita corregida en §1.0 y en T-13 |
| (revisión) | El review 3 **confirmó como ciertos**: la fórmula de reparación de §9.1 (v2 → permanentemente rojo; v3 → verde), `slots=True`, pydantic (`model_copy` sin revalidación, verificado en 2.12.3 y 2.13.4), el rediseño de dos salidas de §6.4, la ausencia de **sexta literal** (4-8 esqueletos de lectores → `54 passed`, ningún nombre casa con `_VERBO_ESCRITOR`), R-10 (doble glob = partición de un universo, no dos fuentes), la aritmética 11/36/25, la frontera tools/primitivas, y **ninguna regresión** en los 16 fixes de v1/v2 | — | conservado |

### Errata de la pasada 4 (review 4: `APPROVED FOR IMPLEMENTATION` + 8 no bloqueantes)

El review 4 **aprobó** el documento: el núcleo que bloqueó tres rondas quedó verificado
como decidible y el ataque de «segunda fuente de verdad» **no lo refutó**. Sus ocho
hallazgos son de precisión y se aplicaron; ninguno cambiaba el diseño:

| id | hallazgo | evidencia | disposición |
|---|---|---|---|
| F3-1 | F2-6 se aplicó a medias: la errata decía «citado en §1.0 y T-13» pero §1.0 seguía en `:1083` | `sed`: `:1083` = `"tool": tool,` | corregido a `:1085`/`:1086` |
| F3-2 | El documento citaba **2.12.3** como hecho; el review 4 midió **2.13.4** en el mismo `cd0ffb5` | `python -c` en ambas rondas | **corregido de forma estructural**: el documento deja de citar una versión exacta y cita el restativo `pydantic>=2.6` (`pyproject.toml:25`) + los cinco comportamientos verificados **en ambas** |
| F3-3 | La corrección de F2-5 **repetía el defecto que corregía**: imputaba GB1 (`test_gb1:1505` usa el lector de fichero único, como G-E1) y fijaba una cifra («8 rojos») | contado por el review 4 | reescrito §1.5/§9.1/§17; **ninguna cifra de rojos de sonda** en el documento |
| F3-4 | `:2612` seguía etiquetado como literal del **negro** en §1.0 y §11.4, contradiciendo a §9/§10 | def `:2593` = blanco; `:2615` = negro | re-etiquetado en los dos sitios |
| F3-5 | A-11 quedaba cortada a mitad y con paréntesis desbalanceado tras reescribirla in-place | 4 `(` vs 5 `)` | frase restaurada con su predicado |
| F3-6 | `str \| None` **sin escapar** dentro de una celda de tabla (justo la fila de errata de F2-1) | el resto del doc sí escapa | escapado |
| F3-7 | El paso 6 del plan omitía `estado_en_crudo_aventura` aunque §6.4/§12 la declaran y los pasos 7-8 dependen de ella | comparado §13.1 vs §12 | añadida |
| F3-8 | El paso 2b seguía pasando `str` a una primitiva que hace `ruta.read_text()` (`AttributeError`), en la línea siguiente de haber corregido `Path` vs `Path` | verificado por el review 4 | **cerrado en la raíz**: `aventuras_ilegibles` pasa a `list[Path]`, lo que además elimina la reapertura que R-10 nombraba |
| **F3-9** | `[hallazgo propio del orquestador, no del review]` N-12 afirmaba `55 passed` para el árbol conciliado, pero el árbol conciliado **sin el negro nuevo** da `54 passed`; el `55` pertenece al árbol que ya incluye el negro del ticket | medido: 54 defs conciliado → verde; +1 def del negro → verde | ambos árboles nombrados en §9/§9.1/N-12. **Un documento que corrige cifras de otros no puede fijar la suya sin medirla** |

| **F3-10** | `[verificación de plan, no del reviewer]` La v4 contaba **cinco** ediciones donde el árbol exige **seis**: los «sitios 4 y 5» de §9 son el **mismo literal estructural** en dos funciones con **papeles distintos**, y la v4 trataba ambos como un solo punto. Su afirmación «el paso 5 es verde completo» estaba sin ejecutar | `grep -n "_escritores_sin_evento_por_escritor() == {"` → `:1141` **y** `:2648`; `t.count(dict_literal)` → **2**. Aplicando exactamente lo que la v4 mandaba (4 valores + solo `:2648`) sobre copia limpia: **`1 failed, 53 passed`**, `FAILED test_los_escalones_sin_log_no_decan_a_un_escritor_por_duplicado`. Con las seis ediciones: **`54 passed`**; + el negro nuevo: **`55 passed`** | **Aceptado.** §9 reenumerado como **5 sitios / 6 ediciones**; nuevo §9.0 con el invariante del **blanco** (sitio 4), la prohibición de reemplazo global ciego y la tabla de papeles; §9.1/§10/§11.4/§13.1/C-10/C-17/N-12 coherentes. **Ningún cambio de diseño funcional** |

**El patrón de esta ronda, y no es casual:** los tres bloqueantes de la trayectoria
(F1-1, F2-1 y el rojo falso N-8) aparecieron **dentro de la reparación del bloqueante
anterior**, no en el diseño original. Un arreglo de guarda es un cambio de guarda y se
refuta como tal. §18.8 enuncia esto como límite del documento.
> Dependencia: R1-01 (`doc/specs/2026-09-12-r1-01-campana-contenedor-versionado.md`,
> shipped en `e260830`, enmienda E2 en `cd0ffb5`).

## Errata de la v2 — qué cambió

Revisión 2: **1 bloqueante y 4 no bloqueantes**, más **tres hallazgos nuevos del
orquestador** que la sonda de verificación destapó sobre el propio plan de la spec.
Los once puntos de la errata de v1 se conservan abajo (§0.0) y el review 2 los
validó uno a uno (§19.2).

| id | hallazgo | verificación ejecutada | v3 |
|---|---|---|---|
| **F1-1** (bloq.) | La fórmula de reparación que v2 dio para el cuarto literal era **incorrecta**: «`dict(_ESCRITORES_SIN_EVENTO)` menos la fila que el negro está retirando» da 3 claves contra 4 reales, así que un implementador que la siga obtiene un test **permanentemente** rojo | reproducido: `claves actuales 4 / claves 'menos la fila' 3 / ¿coinciden? False / ¿coinciden con global? True`. Causa leída en `:584-601`: el filtro es `func.name in _ESCRITORES_SIN_EVENTO`, la **variable de módulo**, no la local `con_escritor_sin_tabla` del negro | **Aceptado.** Fórmula corregida en §6 E/§9/§11.4: se deriva del **global completo** + aserto de cordura de no-vacuidad. **Y reforzado:** el dict literal interno del negro (`:2648-2652`) es la **quinta** copia manual del mismo vocabulario y se **deriva igual** `[v3:nuevo-3]` |
| F1-2 | `@dataclass(frozen=True)` sin precedente: los cinco dataclasses del repo usan `slots=True` | `grep`: `herramientas/{dados,base,combate}.py`, `skills/cargador.py`, `estado/transicion.py:217` → todos `@dataclass(slots=True)`, ninguno `frozen` | **Aceptado.** §6.4 pasa a `@dataclass(slots=True, frozen=True)`, con la razón de por qué añade `frozen` |
| F1-3 | La spec citaba una versión de pydantic que no era la del entorno en ese momento | `python -c "import pydantic; print(pydantic.__version__)"` → `2.12.3` en el review 3; **2.13.4** en el review 4, sobre el mismo HEAD `cd0ffb5`; `pyproject.toml:25` fija `pydantic>=2.6` sin pin | **Aceptado, y ampliado `[v4:F3-2]`: el hallazgo real es que la versión instalada deriva entre mediciones.** El documento deja de citar una versión exacta como hecho y cita el restativo + los comportamientos verificados en ambas |
| F1-4 | `LecturaMetaAventura` **no tiene precedente**: `cargar_activo` y `entidad_en_disk` devuelven `None` por las dos razones, `cargar_campaña` lanza | leído `estado/combate.py:143-154`, `estado/entidades.py:407-419`, `estado/gestor.py:255-282` | **Aceptado y ampliado `[v3:nuevo-1]`.** El review tenía razón en que no hay precedente… y aun así **lo pasa por alto**: los tres precedentes tienen **exactamente dos salidas** (`X \| None`). Un tipo de retorno de **tres** salidas no solo es nuevo: **rompe la forma del único predicado de no-contraste del repo**, `x is None ⇒ sin dato`. §6.4 se rediseña para no inventar una cuarta forma de preguntar |
| F1-5 | El bloqueo conservador por meta ilegible (R-9) **no declara ruta de salida**: sin primitiva de reparación, el único camino es `rm` a mano en `storage/` | análisis del plan: ningún paso de §13 crea una operación de limpieza | **Aceptado y ampliado `[v3:nuevo-2]`.** No es solo que falte documentar el `rm`: el bloqueo es sobre **cualquier** meta ilegible de la campaña, **incluida una que no puede estar activa** (p. ej. una `archivada` corrupta), así que una sola meta podrida **congela todo el ciclo de la campaña para siempre**. §7.2 paso 2b se reescribe para que el bloqueo cubra lo que puede afirmar `activa` y no lo que no puede |
| **nuevo-1** | `[orquestador]` `LecturaMetaAventura` con `legible`+`causa`+`aventura` introduce una **tercera semántica de `None`** en un repo donde `None` significa «no está» en sus tres lecturas tolerantes | leído `estado/gestor.py:255-282`, `estado/combate.py:143-154`, `estado/entidades.py:407-419` | **Rediseñado.** §6.4: `cargar_aventura` devuelve `Aventura \| None` **igual que `cargar_campaña` devuelve `Campaña`** (misma forma, sin tipo nuevo), y la distinción ausente/ilegible pasa a ser **excepción vs ausencia** — que es el mecanismo que el repo ya usa para la pregunta de unicidad (`herramientas/combate.py:480` decide con `cargar_activo`, sin tipo de tres salidas). Cero tipos nuevos en `gestor.py` |
| **nuevo-2** | `[orquestador]` El paso 2b bloquea por **toda** meta ilegible, con bloqueo **perpetuo** y sin salida | construido el escenario: `aventuras/x/meta.json` podrido, cualquier estado → `incoherentes` ≠ ∅ → ninguna activación futura | **Reescrito.** El bloqueo se ajusta a lo que puede afirmar `activa`: ilegible **y** no-archivable por el árbol ⇒ bloquea; ilegible pero recuperable como `archivada`/`borrador` por su propio `estado` persistido ⇒ no bloquea y **se reporta**. Se conserva el rojo original (ilegible que podría estar afirmando `activa`) y se añade el blanco que la v2 bloqueaba mal |
| **nuevo-3** | `[orquestador]` El plan TDD de la v2 **no deja ningún commit verde**: el paso 1-2 pone rojos **cuatro** literales y el paso 6 los apaga, así que ningún CI pasaría en el commit A y la promesa «commit A = guardas rojas / commit B = implementación» es incumplible | ejecutado sobre copia limpia en `/tmp`: árbol con escritor + cuatro filas + derivación + negro → `2 failed, 53 passed` entre los pasos 2 y 6 | **Reordenado.** §13: cada cambio de literal **viaja con la adición al árbol que lo exige** (un `==` entre derivado y tabla solo se desincroniza en el árbol que tiene **ambas** mitades). El rojo se preserva **por guarda con su artefacto** (§17 N-1…N-5 ya son rojos ejecutados individuales), no por un commit intermedio roto |
| **nuevo-4** | `[orquestador]` Las sondas de refutación montadas **dentro del repo** dan rojos falsos | primera sonda (copia bajo `.scratch/…/probe/`) → `2 failed, 52 passed` con `Extra items in the right set: 'escribir_meta_aventura_por_texto'`. Causa: `SRC = Path(__file__).resolve().parents[1]/"src"/"dm_agent"` (`:48`) y los walks de proyecto-completo (`:476`, `:524`, `:566`, `:584`) caminan `SRC` y ven **dos** definiciones del escritor, mientras `_escritores_de_gestor_estado` (`:2576`) usa `_métodos_de_gestor_estado` (`:1313`) con raíz explícita y no camina el proyecto | **Regla nueva en §11 y §16.** «Toda sonda se monta **fuera del repo**». Y su corolario honesto: **`git status --porcelain` limpio no prueba que el árbol esté limpio** (`storage/` está gitignorado y una sonda bajo `.scratch/` tampoco aparece) |
| F1-1/nuevo-3 conjuntos | ¿Cuántos literales cambia realmente R1-02? | contado sobre el árbol real | **Cinco**, no cuatro: §9. La v2 dijo cuatro y el review 2 solo corrigió la fórmula de uno de ellos |

## 0.0 Errata de la v1 — conservada

| id | hallazgo (v1) | resolución en v2, validada por el review 2 |
|---|---|---|
| F-1 | faltaba un cuarto literal derivado | válidamente corregido, **pero su reparación era falsa** → F1-1 |
| F-2 | aritmética 6/30 → **11 legales / 36 pares / 25 ilegales** | correctamente corregido |
| F-3 | C-2 verde sin el contraste `id` vs directorio | correctamente corregido (dos mitades) |
| F-4 | C-1 pedía a un `None` un mensaje que la tolerancia tragaba | correctamente corregido (dos rojos); su tipo de retorno se rediseña en v3 `[nuevo-1]` |
| F-5 | motivo falso para rechazar `aventuras/activo.json` | correctamente corregido |
| F-6 | §2.3 se equivocaba de guarda (`write_text` → 0 marcas) | correctamente corregido |
| F-7 | las auto-llamadas del dueño **sí** se marcan; las silencia el allowlist | correctamente corregido |
| F-8 | E-8 infalsable | correctamente corregido |
| F-9 | T-13 comparaba dos expresiones propias | correctamente corregido |
| F-10 | C-7 y C-15 sin rojo | correctamente corregidos |
| F-11 | C-13 sin observador; `storage/` gitignorado | correctamente corregido |
| F-12 | C-8 dependía de la redacción de un comentario | correctamente corregido |
| F-13 | dos greps citados como 0 que no lo son | correctamente corregidos; los tres tests pasan a evidencia positiva |
| F-14 | §1.2 describía mal el árbol real | correctamente corregido |
| F-15 | recuentos de rojo no reproducibles | **rechazado con razón**: el review midió 54 defs sin el negro; v1 midió 55 con él |
| F-16 | afirmaciones de proceso sin artefacto; «7 untracked» | **rechazado en parte con razón**: el octavo untracked es la propia spec |
| F-17 | ADR-0008 D-4/D-1 citados a la inversa | correctamente corregido |
| F-18 | once citas de línea mal | correctamente corregido y re-verificado |
| F-19 | frontera R1-02/R1-03 | correctamente corregida (tools vs primitivas) |

## 1.0 Tabla de citas re-anclada

Toda cita es del árbol `cd0ffb5`. Re-ancladas en v2 y **re-verificadas por el
review 2** (25+ comprobadas, todas correctas salvo la versión de pydantic, que va
corregida en v3).

| afirmación | sitio real |
|---|---|
| `SRC` de la auditoría (define qué ve cada derivación) | `tests/test_auditoria_rutas_mutacion.py:48` |
| comentario del bump de `VERSION_ESQUEMA_CAMPAÑA` **(objetivo de edición de §10/§13)** | `esquemas/campaña.py:28-29` |
| `_validar_id` / `_validar_fecha` / `_validar_version` | `esquemas/campaña.py:47-77` / `:79-107` / `:109-124` (fichero: 124 líneas) |
| `ESCRITOR_CAMPAÑA` + cita «una tabla de rutas capaz de resolver…» | `transicion.py:100-107` (literal en `:103-104`) |
| `ESCRITORES_AUTORIZADOS` | `transicion.py:124-129` |
| narración del negro ejecutado por el review de R1-01 | `transicion.py:136-149` (negro en `:139-144`) |
| dataclass existente del conmutador (convención `slots=True`) | `transicion.py:217` |
| reescritura prohibida de `meta.json` | `transicion.py:574-578` (mensaje en `:576`) |
| `_validar` / `_preparar` / `_asegurar_libre` / `ValueError` de ≥1 evento | `:902` / `:918` / `:926` / `:928-932` |
| `def _ruta_del_pendiente` / su caída | `:983` / `:1022` |
| forma del pendiente (`target.ruta_rel`) | `_texto_pendiente` `:1069-1096` (`target` abre en `:1085`; `"ruta_rel"` en **`:1086`**) `[v4:F3-1]` |
| `_reparar` y su comparación de huella | `:693`, lectura `:796-821`, huella `:823-832`, `sanear_cola` `:729` |
| `CAMPOS_CRITICOS` | `tests/test_auditoria_rutas_mutacion.py:104-115` |
| `ESCRITORES_ESTADO_DE_CAMPAÑA` | `:446-452` |
| `_definiciones_de_escritores` / `_permitidores_escribir_sin_log` / `_escalones_sin_log` / `_escritores_sin_evento_por_escritor` / `_archivos` | `:476` / `:524` / `:566` / `:584-601` / `:118` |
| `_dueno_del_escritor` y su `ValueError` de permiso huérfano | `:491`, error en `:510` |
| `PERMITIDOS_GL` y su montaje en `_auditar` | `:142`, `:701` |
| `_ESCRITORES_SIN_EVENTO` / su fila `meta` | `:556-563` |
| assert del **blanco** (`:2612`, def `:2593`) / literal del **negro** (`:2648-2652`, def `:2615`) | `:2612` **deriva solo y no se edita**; `:2648-2652` pasa a derivación `[v4:F3-4]` |
| `_métodos_de_gestor_estado` (lee el **fichero único**, raíz explícita) / `_escritores_de_gestor_estado` (la usa; **no** camina el proyecto `[v4:F2-5]`) | `:1313` / `:2576` |
| walks de **proyecto-completo** (`raiz.rglob("*.py")`) — los únicos que ven dos definiciones de un escritor inyectado | `:476`, `:524`, `:566`, `:584` (via `_archivos`/`rglob`, `:118-119`) |
| `_marca` / `_modulo` / `_pareja_de_marca` | `:1284` / `:1289` / `:1294` |
| `_montar_copia` / `_auditar_copia` / trampa de `_auditar_fragmento` | `:1262-1281` / `:1304-1310` / `:1258-1259` |
| lecturas de dos salidas existentes (sin precedente de tres) | `estado/gestor.py:255-282`, `estado/combate.py:143-154`, `estado/entidades.py:407-419` |
| quién decide «¿hay un combate activo?» | `herramientas/combate.py:480` (lee `activo.estado`), `:496`, `:728` |
| `CombateNarrativo.estado` | `esquemas/combate.py:136` |
| `Makefile` gates | `:10-25` (29 líneas) |
| `esquemas/evento.py` `tipo` / `docs/esquemas/evento.md` «sin catálogo cerrado» | `:34` / `:64` |
| campos rechazados de `Campaña` (`tono`/`mundo`/`nivel de juego`) | `docs/esquemas/campaña.md:45`; «aventura activa» `:43` |
| identidad de def y métricas del contrato R0-04 | `_regreso/diferencial.py:140-149` (identidad), `:173-186` (`debilitado`/`sin_cambio`), `:39` (`VERDE`), `:196` (suelo); `registro.py:30-31`; `descubrimiento.py:21-27` |
| numeración de ADRs | `docs/decisiones/` llega a **0018**; 0009…0012, 0014, 0015, 0016 libres |

---

## 0. Alcance canónico demostrado

Fuentes, en el orden de autoridad de `docs/BACKLOG.md:1-4`:

| Fuente | Qué dice de R1-02 |
|---|---|
| `docs/BACKLOG.md:214` | **R1-02 — Metadatos/ciclo de `Aventura`** · aceptación «Estados borrador→archivada validados» · dep. R1-01 · AUTO · P0 |
| `docs/PLAN_FASES.md:167-168` (R1.2) | «Metadatos/ciclo de vida de `Aventura`: borrador, generada, activa, pausada, completada, archivada» |
| `docs/ARQUITECTURA.md:127-135` | «episodio versionado con ciclo»; «contiene metadatos, guión, timeline y referencias» |
| `docs/ARQUITECTURA.md:356-359` | layout objetivo `campañas/<cid>/aventuras/<aid>/{meta.json, guion.md, guion_estructurado.json, versiones/}` |
| `docs/ARQUITECTURA.md:328` | toolset `campaña`/`aventura` = «Ausente» |
| `docs/estado/gestor_estado.md:137-139` | «el ciclo de `Aventura` es R1-02 y su biblioteca R1-03» |
| `docs/decisiones/D-VISION-03` | «Biblioteca de aventuras persistida **por campaña**, elegible al arrancar» |
| `docs/DECISIONES_ABIERTAS.md` | solo abre H1 (R2) y H2 (R3): **nada humano bloquea R1-02** |

### Frontera con las subfases hermanas

| Ticket | Entrega | Qué **no** es de R1-02 |
|---|---|---|
| R1-01 ✅ | contenedor `Campaña` versionado + vía única | — |
| **R1-02** | esquema `Aventura` + ciclo validado + su persistencia | — |
| R1-03 | el **toolset** `aventura.*` (las cinco como **tools** invocables por el LLM) | las cinco **tools**, no las operaciones |
| R1-04 | `campaña_activa` deja de ser mecanismo principal | selector |
| R1-05 | checkpoint/autosave | `checkpoint.json` |
| R1-06 | reanuda último checkpoint + migra storage con backup | registro de las 4 campañas reales |

**R1-02 no entrega ninguna tool.** La **superposición es deliberada**
(`docs/BACKLOG.md:215` pone las cinco operaciones en R1-03, y R1-02 ya entrega la
materia de cuatro como primitivas: `guardar_aventura`=crear,
`listar_aventuras`=listar, `cambiar_estado_aventura(PAUSADA/ARCHIVADA)`): no es
scope creep porque `listar_aventuras` lo **exige** la unicidad de «cuál está
activa» (A-6) y `cambiar_estado_aventura` **es** el ciclo, que es la aceptación del
ticket. Lo que R1-02 no entrega es la capa invocable: esquema, evento y permiso.
**Lo que R1-03 no debe hacer** (va al ADR): duplicar la lógica; sus tools auditan y
envuelven las primitivas.

**Asimetría heredada y nombrada**: R1-02 produce otro mutador **sin llamador
productivo**, como `GestorTransiciones.guardar_campaña` (verificado: `grep -rn
"guardar_campaña" src/dm_agent` → 7 ocurrencias, todas en `estado/transicion.py`:
la definición `:531` y prosa). R1-01 lo documenta como §18 R-14 y ADR-0008 D-6;
este ticket declara el suyo en §14 R-1. **El ticket no significa «el jugador puede
elegir aventura»**: eso es R1-03.

---

## 1. Estado actual probado

1. **No existe el tipo `Aventura`.** `grep -rnI "Aventura" src/dm_agent/esquemas/`
   devuelve **1** coincidencia y es **prosa de un docstring**
   (`esquemas/campaña.py:8`). No hay `aventura.py`, ni enum de estados, ni tabla de
   aristas, ni escritor, ni lector.
2. **No existe `aventuras/` en disco.** Listing real de `storage/campañas/`:

   | campaña | contenido |
   |---|---|
   | `campana_bench_a` | `combates/`, `eventos.jsonl` |
   | `campana_demo` | `combates/`, `eventos.jsonl`, `fichas/`, `narrativa/` |
   | `campana_qa_turno` | `combates/`, `eventos.jsonl`, `fichas/` |
   | `campana_tyr` | `combates/`, `eventos.jsonl`, `fichas/` |

   Ninguna tiene `entidades/`, ninguna tiene `meta.json`, **ninguna** tiene
   `aventuras/`. Conclusión: **R1-02 no migra nada**; no hay datos que migrar.
3. **El contenedor existe y está cerrado por dentro.** `esquemas/campaña.py` define
   `Campaña` (4 campos, `extra="forbid"`, gate de `version_schema` en el modelo),
   `VERSION_ESQUEMA_CAMPAÑA = 1` (`:30`). Único mutador productivo:
   `GestorTransiciones.guardar_campaña` (`transicion.py:531`), cuyo paso 2 rechaza
   reescribir `meta.json` (`:574-578`, «una campaña se registra una sola vez y sus
   metadatos no se reescriben por esta vía»).
4. **El token del contenedor está fuera de la tabla de rutas a propósito.**
   `ESCRITOR_CAMPAÑA = "meta"` (`:107`) no está en `ESCRITORES_AUTORIZADOS`
   (`:124-129`, 4 tokens) ni en `ESCRITORES_ESTADO` (`:150`, 2 tokens). Literal del
   árbol (`:103-104`): «una tabla de rutas capaz de resolver `meta.json` es una vía
   capaz de registrar una campaña con **cero** eventos, y eso es I-4».
5. **El universo de escritores de `GestorEstado` está casado con una tabla humana por
   `==`.** G-E1 (`:2593`, assert `:2612`):
   `_escritores_de_gestor_estado() == set(_ESCRITORES_SIN_EVENTO)`, tabla en
   `:556-563` (3 filas). El universo se deriva por AST sobre el **fichero único**
   `estado/gestor.py` vía `_métodos_de_gestor_estado(raiz)` (`:1313`); el `blanco` es
   `set(_ESCRITORES_SIN_EVENTO)`, un dict humano.
   `[v4:F2-5]` **Aclaración importante:** `_escritores_de_gestor_estado` **no** camina
   el proyecto (verificado: `grep -n "_archivos("` → `:482,:503,:615,:853,:1934,:2074,
   :2187,:2519`, ninguno en `:2576`): lee el fichero único con
   `_métodos_de_gestor_estado` (`:1313`). Por eso el rojo falso de §17 N-8 **no** lo
   produjo G-E1. Lo produjo el **walk del auditor**: `_archivos` (`:118`,
   `raiz.rglob("*.py")`) aplicado por `_auditar` (`:604`), que al ver **dos** ficheros
   con el mismo nombre de escritor produce marcas duplicadas, y `_dueno_del_escritor`
   (`:491`) al dudar entre dos dueños. Reproducido con una copia de `estado/gestor.py`
   bajo `SRC`: rojos falsos **de R4/GL**, con `test_ge1_el_universo…` y `test_gb1…`
   **verdes**. La v3 invertía las dos mitades del `==` al explicarlo; y **la v4 cometió
   el mismo error de método al corregirla**, al imputar GB1 (`test_gb1` `:1505` usa el
   mismo lector de fichero único que G-E1, así que no puede dispararse) y al fijar una
   cifra `[v4:F3-3]`. De ahí la regla: **no se fija cuántos rojos produce una sonda**;
   el número depende del árbol de la sonda, que es justo lo que este documento aprendió
   a no afirmar sin nombrar el árbol.
6. **El vocabulario de G-L también está casado por `==`.**
   `test_gl_el_vocabulario_humano_casa_…` (`:2698`) aserta
   `_definiciones_de_escritores() == ESCRITORES_ESTADO_DE_CAMPAÑA` (`:2721`) y
   `len(...) == 5` (`:2723`). Forma `_VERBO_ESCRITOR =
   ^(?:guardar|escribir)(?:_.+)?_por_texto$` (`:467`) + literal `escribir_lista_en`
   (`:468`). `escribir_meta_aventura_por_texto` **casa** con la forma (verificado).
7. **Cómo funciona el permiso de G-L.** `visit_Call` (`:344`) **sí** emite marca para
   la auto-llamada del dueño (la hoja `self` nunca es el dueño derivado). Ejecutado:
   `GL estado/gestor.py:319 self.escribir_ficha_por_texto`, `:349 …` antes del filtro.
   Lo que las borra es `allowlist_por_regla["GL"] = PERMITIDOS_GL` (`:701`, aplicado
   en `_auditar` `:604-625`), con `PERMITIDOS_GL = AUTORIZADOS_A_ESCRIBIR =
   {"estado/gestor.py", "estado/transicion.py"}` (`:142`). Verificado:
   `_auditar_arbol({"GL"}) == []` **con** el filtro. La contención de A-4 es por
   tanto **`PERMITIDOS_GL`**, y G-L2 (`:2798`) es la guarda de ese permiso.
8. **No hay catálogo cerrado de tipos de evento.** `esquemas/evento.py:34` declara
   `tipo: CadenaNoVacia`; `docs/esquemas/evento.md:64`: «No define un catálogo
   cerrado de `tipo`». Ninguna guarda mira tipos de evento (los vocabularios
   auditados son de escritores y de `CAMPOS_CRITICOS`, `:104-115`).
9. **La reparación resuelve rutas de varios segmentos.** `_ruta_del_pendiente`
   (`:983`) tiene ramas para `combates`, `entidades` y `estado_partida`, y cae en
   `ruta_campaña(cid) / ruta_rel` (`:1022`). R1-01 lo fijó para `meta.json` con un
   test (`tests/test_campaña_transicion.py:437`). `_reparar` (`:693`) lee por esa
   ruta (`:796-821`) y compara la huella **byte a byte** (`:823-832`) **sin
   reconstruir el modelo**; `_abrir`/`_texto_pendiente` (`:1037-1096`) **no validan la
   forma de `ruta_rel`**.
10. **`_preparar` (`:918`) es reutilizable tal cual**: `_asegurar_libre` **primero**
    (`:926`), luego ≥1 evento (`:928-932`), luego `id` únicos y cero divergencia —
    todo antes de la primera escritura. `_validar` (`:902`) hace round-trip del
    **texto**.
11. **Precedentes reutilizables**: `FaseActual(StrEnum)` (`esquemas/estado.py:17`);
    `texto_meta_persistido` (`gestor.py:81`); `_texto_meta_validado` (`gestor.py:95-107`,
    que **renombra** el fallo de versión a `ErrorEstadoInvalido` nombrando la
    migración); `_crear_exclusivo` (`estado/io.py`).
12. **Contrato R0-04 es aditivo-compatible** (verificado por el review ejecutándolo
    sobre copias): la identidad de una def es `"<ruta-rel-a-tests/>::<qualname>"`
    (`diferencial.py:140-149`), la base guarda solo `id` + 5 métricas
    (`registro.py:30-31`; `descubrimiento.py:21-27`) y el diferencial compara
    métricas, nunca el cuerpo (`:173-186`). **No hay hash de cuerpo en ninguna parte**,
    así que cambiar el **valor literal** que aserta una guarda es `sin_cambio` (verde).
    Defs nuevas salen `nuevo` (`:199`) con `VERDE = {"nuevo","sin_cambio",
    "cambiado_no_debil"}` (`:39`); el suelo `n_comprobaciones ≥ 1` es universal
    (`:196`).
13. **El árbol de auditoría recolecta hoy 54 defs**
    (`pytest tests/test_auditoria_rutas_mutacion.py --co -q` → `54 tests collected`);
    §13 añade una → **55**.
14. **El combate ya es un precedente de doble afirmación de «cuál está activo».**
    `esquemas/combate.py:136`: `estado: CadenaNoVacia = "activo"` en
    `CombateNarrativo`; `herramientas/combate.py:496` lo escribe `"activo"`; `:480`
    lee `activo.estado not in ("terminado","cancelado")` para rechazar un segundo
    combate; `:728` hace `model_copy(update={"estado":"terminado"})`. La respuesta a
    «¿qué combate está activo?» ya vive en **dos** sitios.
    `estado/combate.py:10-13` justifica `activo.json` como «solo una **referencia**».
15. **Cómo lee el repo hoy (relevante para §6.4) `[v3:nuevo-1]`.** Las tres lecturas
    tolerantes existentes tienen **dos salidas**, no tres:

    | lectura | devuelve | «no está» | «no lo entiendo» |
    |---|---|---|---|
    | `GestorEstado.cargar_campaña` (`gestor.py:255-282`) | `Campaña` | `ErrorEstadoNoEncontrado` nombrando la migración | `ErrorEstadoInvalido` |
    | `GestorCombateNarrativo.cargar_activo` (`estado/combate.py:143-154`) | `CombateNarrativo \| None` | `None` | **`None`** (las dos razones aplastadas) |
    | `estado/entidades.py:407-419` `entidad_en_disk` | `Entidad \| None` | `None` | **`None`** |

    En todo el repo no hay **ningún** tipo de retorno que distinga tres estados, y
    el predicado universal es `x is None ⇒ no dato`. Un tipo `Lectura…` con
    `legible`+`causa`+`aventura` sería la única excepción a esa forma.
16. **Los dataclasses del repo usan `slots=True`** `[v3:F1-2]`:
    `herramientas/dados.py:32`, `herramientas/base.py:19`,
    `herramientas/combate.py:217`, `skills/cargador.py:19`,
    `estado/transicion.py:217`. Ninguno usa `frozen=True`.
17. **pydantic: restativo `>=2.6` sin pin** (`pyproject.toml:25`). `[v4:F3-2]` La
    versión instalada **deriva entre mediciones**: el review 3 midió 2.12.3, el review 4
    midió **2.13.4** en el mismo HEAD. Por eso este documento **no cita una versión
    exacta como hecho**: cita el restativo y afirma que los cinco comportamientos que
    necesita su diseño (StrEnum serializa como cadena, round-trip al miembro, enum
    desconocido → `ValidationError`, `extra="forbid"`, `model_copy` **no** revalida) se
    verificaron en **ambas**. Un documento que fija «la versión del entorno» fija una
    observación, no una propiedad del repo.

### Lo que R1-01 deja dicho sobre este ticket (resuelto en §5)

- `esquemas/campaña.py:28-29`: «Sube a 2 cuando R1-02 añada `aventura_activa_id`, y
  ese bump lleva su migración en `scripts/migraciones/` (AGENTS.md §10)».
- Spec R1-01 §12 `:634`: «R1-02/R1-03 introducirán `aventura_activa_id` ⇒ bump a 2
  con su migración».
- Spec R1-01 §5.2 `:313` y `docs/esquemas/campaña.md:43`: «hoy sería un puntero sin
  validador».
- Spec R1-01 §22: `scripts/migraciones/` y `storage/_backups/` son de R1-06.

### 1.18 Evidencia positiva: tres tests de R1-01 ya fixan que el campo no existe

`grep -rnI "aventura_activa_id" tests/` → 3 coincidencias, y las tres son tests que
**ya asertan que el campo está prohibido**: `test_campaña_esquema.py:44-51`
(`extra="forbid"`), `:44` (el `model_fields` de 4), `test_campaña_gestor.py:81`.
`[v2:F-13 → verificado por el review 2]` **Ejecutado**: añadiendo
`aventura_activa_id: str | None = None` a `Campaña` sobre una copia →
`3 failed, 25 passed` (`test_campana_existe_con_cuatro_campos_y_version_uno`,
`test_extra_forbid_rechaza_un_campo_desconocido`,
`test_un_meta_con_campo_de_mas_es_error_invalido`). La decisión de §5 no es una
preferencia de esta spec: es lo que la suite de R1-01 ya afirma.

---

## 2. Problema exacto

1. **`Aventura` no existe como entidad.** `ARQUITECTURA.md` §5 la define como el
   episodio con ciclo y `PLAN_FASES.md` la pone en el DoD de R1 («se puede
   crear/elegir campaña **y aventura**»), pero no hay tipo, ni estados, ni
   transiciones legalmente definidas, ni fichero donde vivir. R1-03 (biblioteca),
   R1-05 (checkpoint) y R5 (autoría) necesitan un `aventura_id` con un ciclo que
   alguien valide, y hoy no hay dónde anclarlo.
2. **Sin ciclo, cualquier secuencia de estados es válida por omisión.** Nada impide
   pasar de archivada a activa, ni dos aventuras activas a la vez, ni nacer en estado
   completado. No es un bug: la pregunta «¿es legal este cambio de estado?» no es
   formulable.
3. **Sin escritor propio, no hay nada que auditar.** Ejecutado: una tool que escriba
   `aventuras/<aid>/meta.json` a mano (`Path.write_text` y `open`) produce **cero
   marcas** en las nueve reglas (`MARCAS: []`). R1 filtra por `ESCRITORES_ESTADO`
   (`:52-57`), R2 por `{guardar}`, R3 por `registrar`, **R4 solo casa `ast.Name`** de
   `PRIMITIVOS_ATOMICOS` (`:383`) o `import …estado.io` (`:429-433`) — y
   `gestor.escribir_meta_aventura_por_texto(...)` es `ast.Attribute`; R8 es una firma
   de factory. Y **G-L es un test estático: su violación es un rojo de CI**, no una
   excepción de runtime. Lo que contiene la escritura lateral es **tener un escritor
   con nombre del vocabulario y G-L encima**, así que el escritor nombrado es un
   **requisito del ticket**, no una preferencia de diseño.
4. **El riesgo propio es la segunda fuente de verdad de «cuál está activa».** El repo
   **ya** tiene dos para el combate (§1.14). Añadir una tercera para aventura sin
   borrar la primera sería el defecto que ADR-0008 D-1 generalizó.
5. **…y el riesgo que la v2 no vio venir `[v3:nuevo-2]`: la tolerancia mal ajustada
   compra un bloqueo perpetuo.** Un lector que no distinga «no está» de «no lo
   entiendo» permite activar una segunda aventura mientras otra afirma el estado activo en un
   fichero ilegible; un lector que bloquee por **toda** meta ilegible congela el
   ciclo de la campaña para siempre con una sola meta podrida. Las dos son
   consecuencias del mismo dato y **la v2 elegía la segunda mal**. §6.4 y §7.2
   resuelven el ajuste.

---

## 3. Invariantes

Numerados **A-*** para no colisionar con los I-* de R1-01, que siguen vigentes.

- **A-1 — `Aventura` versiona su formato y el gate vive en el modelo.**
  `VERSION_ESQUEMA_AVENTURA = 1`; un `version_schema` distinto de 1 aborta nombrando
  «migración». Es el mecanismo del ADR sobre gate de versión en el modelo.
  Consecuencia honesta:
  por el camino de **escritura** el gate es ruidoso (aborta); por el de **lectura** se
  **denuncia** (el error de estado inválido
  del gestor, nombrando «migración»), exactamente como el lector de campaña, y
  «ausente» sigue siendo una salida distinta y silenciosa.
- **A-2 — `id` == nombre del directorio, y `id` es un nombre simple.** Replica **I-1
  de R1-01** (`spec R1-01:176`: «por construcción al escribir… y por validación al
  leer») y el `_validar_id` de `esquemas/campaña.py:47-77`. **No** es ADR-0008 D-4.
- **A-3 — Ciclo cerrado.** Un cambio de estado solo puede ser una arista de
  `TRANSICIONES_DE_AVENTURA` (§6.2). No hay parámetro «estado nuevo» que llegue de un
  `dict`, ni forma de escribir un `Aventura` en un estado que el ciclo no permita.
  `ARCHIVADA` es terminal.
- **A-4 — Un solo escritor de `aventuras/<aid>/meta.json`, y su universo se deriva.**
  El escritor es único en el árbol; lo que lo contiene es
  `allowlist_por_regla["GL"] = PERMITIDOS_GL` (`:701`) más la derivación del dueño por
  AST. No es «el dueño no se marca a sí mismo»: **sí** se marca y el permiso lo borra
  (§1.7). Las tablas `_ESCRITORES_SIN_EVENTO` y `ESCRITORES_ESTADO_DE_CAMPAÑA` **no
  son la fuente de verdad**: son el inventario humano que G-E1 y G-L respectivamente
  obligan por `==` a casar con el árbol (§9).
- **A-5 — El estado de una aventura es estado crítico y solo se mueve con al menos un
  evento.** Su único escritor es el mutador del conmutador, que ejecuta el paso de
  preparación **antes** de cualquier escritura. La tabla de escalones sin log no gana
  entrada nueva: no hay escalón en el gestor que escriba aventuras.
- **A-6 — Una sola autoridad por dato** (I-6 de R1-01, intacto). «¿Qué aventura está
  activa?» se **deriva** del `estado` en cada `aventuras/<aid>/meta.json`; no hay
  campo en `Campaña`, ni `aventuras/activo.json`, ni índice, ni tipo de retorno que
  lo cachee.
- **A-7 — El universo de aventuras es el sistema de ficheros.** No hay
  `aventuras/indice.json`. `listar_aventuras` es un glob de
  `aventuras/*/meta.json`. Un índice sería un inventario humano que se queda obsoleto
  en silencio — la lección que G-B1/G-E1 existen para cazar.
- **A-8 — `meta.json` de campaña no se toca:** ni esquema, ni bytes, ni
  `version_schema`, ni la prohibición de reescribirlo (`transicion.py:574-578`).
- **A-9 — Ningún token de ruta nuevo entra en la tabla del conmutador.**
  `ESCRITOR_AVENTURA = "aventuras"` es **informativo** y vive fuera de
  `ESCRITORES_ESTADO`/`ESCRITORES_AUTORIZADOS`. Verificado por el review: declararlo
  fuera de las dos tablas, y también `guardar_aventura`/`cambiar_estado_aventura` y
  los cuatro lectores públicos como esqueletos → **`54 passed`** (ninguna guarda
  reacciona, que es exactamente el criterio de que el diseño es el correcto).
- **A-10 — El contrato R0-04 no se debilita.** Ninguna aserción existente baja
  métricas; cero supresiones de lint, cero marcas de omisión, cero warnings, cero
  subprocesos nuevos, la configuración de pytest queda intacta y ningún total de tests
  queda asertado. Los literales que cambian son los que un aserto de igualdad **exige**
  cambiar, y son **5 sitios / 6 ediciones**: **cuatro** cambian de valor mientras **dos**
  son cambios de forma (uno en el blanco de guarda y otro en el negro, véase §9.0).
  Ninguno cambia de **fuerza**.
- **A-11 — Garantías honestas.** Se promete: coherencia ante excepción entre pasos;
  interrupción dura entre pasos con reparación por un conmutador nuevo; ciclo cerrado;
  cero dobles aventuras activas en una campaña **incluso cuando la otra activa se
  esconde tras un fichero ilegible** (un peek distinto de archivada **bloquea**); y que
  **ninguna meta ilegible que el propio fichero declara archivada bloquea el ciclo**. La
  garantía se enuncia en términos de lo que el
  **fichero alcanza a decir**, no de lo que «era»: el sistema no puede saber qué contenía
  un fichero podrido, y prometer lo contrario sería una garantía falsa. No se promete:
  elección de aventura por
  `docs/estado/gestor_estado.md:141`), migración de las cuatro campañas reales
  (R1-06), operación de reparación de una meta podrida (R1-03/R1-05), ni que
  `Aventura` contenga el guión (R2).

---

## 4. Diseño mínimo

```
src/dm_agent/esquemas/aventura.py       ← Aventura, AventuraEstado,
                                          TRANSICIONES_DE_AVENTURA,
                                          es_transicion_legal,
                                          VERSION_ESQUEMA_AVENTURA        (nuevo)
src/dm_agent/estado/gestor.py           ← texto_aventura_persistido /
                                          ruta_meta_aventura /
                                          escribir_meta_aventura_por_texto /
                                          cargar_aventura (X | None + excepción) /
                                          listar_aventuras / aventuras_ilegibles /
                                          estado_en_crudo_aventura
src/dm_agent/estado/transicion.py       ← token informativo ESCRITOR_AVENTURA +
                                          guardar_aventura + cambiar_estado_aventura
tests/test_auditoria_rutas_mutacion.py  ← los 5 sitios / 6 ediciones que los
                                          asertos de igualdad exigen (§9)
```

**Rechazado explícitamente, con el motivo:**

- **Un puntero a la aventura activa en el esquema de campaña con bump de versión.** §5, con la
  contradicción documental resuelta y **tres tests de R1-01 como evidencia positiva**
  (§1.18). Un puntero sin escritor productivo es la creación parcial que `AGENTS.md
  §15` prohíbe; materializarlo exigiría reabrir la reescritura de `meta.json`
  (`transicion.py:574-578`), un cambio de invariante del contenedor mayor que la
  aceptación de este ticket.
- **`aventuras/activo.json`.** Motivo **corregido** (v1 daba uno falso, F-5):
  `activo.json` es una **referencia** — no contiene el estado — y el `estado` del
  combate **no está cerrado por ningún ciclo**, así que la duplicación que ya existe
  en el combate no molesta. Un `aventuras/activo.json` **sí** duplicaría un dato que
  este ticket **sí** cierra (A-3). Se consigna sin motivo inventado: **el caso del
  combate es un precedente *de* doble afirmación, no en contra** (§1.14, límite R-7).
- **Un índice de aventuras.** A-7.
- **Un gestor de aventuras nuevo con raíz propia.** El gestor de campaña de R1-01 otra
  vez (spec R1-01 §4). Coste concreto: un escritor público en un módulo nuevo es
  **invisible a la guarda de escritores sin evento**, cuyo universo se deriva de los
  métodos del gestor de estado, así que habría que escribir una guarda nueva **más**
  una entrada en la lista de primitivos permitidos. Pagar una guarda para cerrar un
  hueco que la ubicación correcta no abre es la asimetría que el review de R1-01
  castigó en la extensión B′.
- **Una rama delegable en el guardado del estado de partida para el token de
  aventuras.** Es el agujero que R1-01 documentó con su negro ejecutado.
- **La tabla de guardado de entidades.** Está pensada para **listas completas en un
  fichero**; las aventuras son un fichero por instancia con validación por instancia.
- **Un mutador `GestorEstado.guardar_aventura.** La guarda que cierra el conjunto de
  mutadores del gestor se pondría roja, y la única salida honesta sería ampliar el
  vocabulario de mutadores de R1/R2 — superficie que ningún código necesita. Por eso
  la creación de aventuras vive en el conmutador y no en el gestor.
- **Un catálogo de tipos de evento.** Un vocabulario humano sin **ninguna** guarda
  que lo case contra el árbol: el patrón que G-E1 repara. Este ticket **documenta** los
  dos tipos que emite (§8) y no abre vocabulario.
- **Un dataclass solo inmutable, sin la ranura de atributos.** Sería el único
  dataclass del repo sin ranura de atributos (§1.16). Si se declara alguno, se declara
  con ranura e inmutabilidad (§6.5).
- **Un tipo de retorno de tres salidas.** Es lo que la v2 proponía y se retira.
  Razones: (a) los tres lectores del repo tienen **dos** salidas (§1.15) y su predicado
  universal es la ausencia silenciosa; un tipo de tres salidas sería la única excepción,
  y una guarda no lo sabría — un llamador futuro aplicaría el predicado del repo y leería
  «no hay activa» donde hay «no lo sé», que **es exactamente el bug que la v2 estaba
  intentando cerrar**; (b) el lector de campaña ya resuelve la misma pregunta con
  **excepción frente a ausencia** y **sin tipo nuevo**; (c) el repo decide «¿hay algo
  activo?» con una carga que puede no devolver nada más el estado persistido, es decir
  con dos salidas. Cero tipos nuevos en el gestor.
- **Bloquear el ciclo por *toda* meta ilegible.** Era la reparación de la v2; se
  rechaza por congelar la campaña con una sola meta podrida (§7.2).

---

## 5. Decisión: `Campaña` **no** gana `aventura_activa_id` en R1-02

Cuatro fuentes, incompatibles entre sí; se resuelve con evidencia:

| # | Fuente | Afirma |
|---|---|---|
| 1 | `esquemas/campaña.py:28-29` | el bump es de R1-02 |
| 2 | spec R1-01 §12 `:634` | «R1-02/**R1-03** introducirán `aventura_activa_id`» (disyuntiva) |
| 3 | spec R1-01 §5.2 `:313` + `docs/esquemas/campaña.md:43` | «hoy sería un puntero sin validador» |
| 4 | spec R1-01 §22 | `scripts/migraciones/` es de R1-06 |

1. **La fuente 1 es un comentario, no un requisito**: no es criterio §19 de ninguna
   spec y ningún test lo aserta.
2. **La fuente 3 es el principio del ticket**, y el escritor del puntero se llama
   `aventura.seleccionar`, asignado a **R1-03** (`docs/BACKLOG.md:215`).
3. **Tres tests de R1-01 ya fixan que el campo no existe** (§1.18, ejecutado:
   añadirlo → `3 failed`).
4. **Materializarlo exigiría reabrir un invariante de R1-01** (la reescritura de
   `meta.json`, `transicion.py:574-578`) con su guarda y su negro propios.
5. **Y crear la primera migración sin nada que migrar** (`scripts/migraciones/` no
   existe; R1-01 lo asignó a R1-06). Un `version_schema` 2 sin lector y sin migración
   es un formato futuro declarado por adelantado.
6. **El dato no necesita el puntero**: con `estado` en cada meta y un glob, la
   pregunta se responde sin segunda fuente (A-6). El puntero **añade** una fuente.

**Aplicado**: `esquemas/campaña.py:28-29` pasa a «Sube a 2 cuando **R1-03** añada el
puntero a la aventura activa, y ese bump lleva su migración en
`scripts/migraciones/` (AGENTS.md §10)». Solo el comentario. **Restricción de
redacción** `[v2:F-12]`: el comentario nuevo **no menciona** el nombre del campo,
para que el grep de C-8 siga significando algo; y C-8 se ancla al modelo.

**Si el orquestador decide lo contrario**, el alcance crece con: reescritura de
`meta.json`, guarda y negro de esa reescritura, `scripts/migraciones/001_*.py`, bump
a 2, y re-apertura de §5 de la spec R1-01. Este documento lo declara **cambio de
invariante de R1-01**, no alcance de R1-02.

---

## 6. Modelo propuesto y propiedad de cada dato

### 6.1 Esquema

```python
VERSION_ESQUEMA_AVENTURA = 1

class AventuraEstado(StrEnum):          # precedente: FaseActual, esquemas/estado.py:17
    BORRADOR = "borrador"
    GENERADA = "generada"
    ACTIVA = "activa"
    PAUSADA = "pausada"
    COMPLETADA = "completada"
    ARCHIVADA = "archivada"

class Aventura(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: CadenaNoVacia                    # + _validar_id (nombre simple de directorio)
    campaña_id: CadenaNoVacia            # el fichero declara la campaña a la que pertenece
    nombre: CadenaNoVacia
    estado: AventuraEstado = AventuraEstado.BORRADOR
    creado_en: CadenaNoVacia = Field(default_factory=_ahora_utc)
    version_schema: int = VERSION_ESQUEMA_AVENTURA
```

Cada validador replica uno que ya existe:

| validador | réplica de | por qué es el mismo problema |
|---|---|---|
| `_validar_id` | el validador de id de `esquemas/campaña.py` | el `id` se convierte en componente de ruta; una ruta con separadores escribe fuera |
| `_validar_fecha` | el validador de fecha de `esquemas/campaña.py` | un valor por defecto no valida lo que llega del disco |
| `_validar_version` | el validador de versión de `esquemas/campaña.py` (gate de versión en el modelo) | una versión futura reinterpretada como v1 se corrompe en silencio |
| `AventuraEstado` | el enum de cadena de `esquemas/estado.py` | enum persistido como cadena |

**Comportamiento de pydantic verificado sobre el restativo real del repo** (la
versión instalada deriva entre mediciones del entorno), **porque el diseño depende
de ello:**
El enum de cadena serializa como su valor, el viaje de ida y vuelta desde JSON devuelve el
miembro, un valor de enum desconocido es un error de validación de enum, y
la configuración del modelo rechaza campos extra. **Y la copia con actualización NO
revalida**:
ni `field_validator` ni `model_validator` corren, y no hay coerción de tipos
(`n = 'not-an-int'`). Consecuencia para §7.2: el candidato que sale de `model_copy`
es **no validado**, así que la única red es el paso de validación del candidato (paso 6
del flujo de §7.2), que **sí** corre los validadores al revalidar el texto y va **antes**
de abrir el pendiente. Es también la razón de que T-8 compare bytes.

**`campaña_id` en el modelo — por qué está.** `aventuras/<aid>/meta.json` se carga
por su ruta, y sin el campo nada ata la meta a la campaña que la contiene; y un
pendiente que sobrevive a un arranque de otra campaña se resuelve contra
`ruta_campaña(cid)` en `_ruta_del_pendiente`, donde sin el campo la reparación no
puede denunciar una meta ajena (T-15).

**Campos rechazados, con la razón:**

| campo | por qué no |
|---|---|
| `actualizado_en` | sin lector: la historia de cambios **ya** es `eventos.jsonl` (`docs/esquemas/evento.md`, `AGENTS.md §17`). Sería una segunda copia del mismo hecho |
| `aventura_activa_id` / cualquier puntero | A-6 / §5 |
| `guion`, `sinopsis`, `capítulos`, `timeline`, `npcs`, `tesoro`, `finales` | su escritor es R5 y su esquema es R2 con el gate humano **H1 sin cerrar** (`docs/DECISIONES_ABIERTAS.md`); hoy serían creación parcial (`AGENTS.md §15`) |
| `tono` / `mundo` / `nivel de juego` | los tres exactamente rechazados en `docs/esquemas/campaña.md:45` con «hoy sería un campo muerto»; viven en `config/proyecto.json`; moverlos es R1-04/R9 |

### 6.2 Ciclo y tabla de aristas

```python
TRANSICIONES_DE_AVENTURA: dict[AventuraEstado, frozenset[AventuraEstado]] = {
    BORRADOR:   frozenset({GENERADA, ARCHIVADA}),
    GENERADA:   frozenset({ACTIVA, ARCHIVADA}),
    ACTIVA:     frozenset({PAUSADA, COMPLETADA, ARCHIVADA}),
    PAUSADA:    frozenset({ACTIVA, COMPLETADA, ARCHIVADA}),
    COMPLETADA: frozenset({ARCHIVADA}),
    ARCHIVADA:  frozenset(),                       # terminal
}

def es_transicion_legal(desde: AventuraEstado, hasta: AventuraEstado) -> bool: ...
```

**Aritmética ejecutada** (verificada por el review 2 de forma independiente):

| desde | salidas legales |
|---|---|
| `borrador` | 2 (`generada`, `archivada`) |
| `generada` | 2 (`activa`, `archivada`) |
| `activa` | 3 (`pausada`, `completada`, `archivada`) |
| `pausada` | 3 (`activa`, `completada`, `archivada`) |
| `completada` | 1 (`archivada`) |
| `archivada` | 0 (terminal) |
| **total** | **11 legales**, 36 pares ordenados, **25 ilegales** |

El ticket se aplica el patrón que le exige a G-L: aserto de cordura
`len(aristas_legales) == 11` (espejo de `len(…)==5`, `:2723`).

Decisiones del grafo, declaradas porque `ARQUITECTURA.md:131` no las fija:

- **`ACTIVA → COMPLETADA` directa: SÍ.** Un ASCII de una línea no especifica aristas,
  y exigir pasar por `pausada` obligaría a emitir dos eventos describiendo una
  transición que no ocurrió: dos eventos falsos son peor registro que una arista.
- **`GENERADA → PAUSADA`: NO.** `pausada` significa «estuvo activa y se interrumpió»;
  sin `activa` previa la palabra no significa nada. Para salir de `generada` sin
  jugarla está `archivada`.
- **`COMPLETADA → ACTIVA`: NO.** Reabrir una aventura terminada es un cambio de
  esquema (hay que decidir qué pasa con el progreso ya aplicado), no una arista.
- **`ARCHIVADA` terminal, y alcanzable desde cualquier estado no archivado.** Archivar
  es «retirar del juego», con sentido desde cualquier estado (especialmente desde
  `borrador`). `docs/BACKLOG.md:215` asigna la **operación** a R1-03; la **arista** es
  ciclo, o sea R1-02. **Y esta arista es la que hace que el bloqueo de §7.2 no sea
  perpetuo** `[v3:nuevo-2]`: `archivada` es el único estado desde el que una meta ya
  no puede afirmar `activa`.

### 6.3 Propiedad de cada dato

| dato | dueño único | escritor crudo (sin evento) | vía productiva (≥1 evento) | lectores |
|---|---|---|---|---|
| fichero `aventuras/<aid>/meta.json` | `GestorEstado` | `escribir_meta_aventura_por_texto` | `guardar_aventura` (crear) · `cambiar_estado_aventura` (ciclo) | `cargar_aventura`; tests |
| universo de aventuras de la campaña | `GestorEstado` | — (nunca) | `listar_aventuras` (glob) | chequeo de unicidad de §7.2; R1-03 |
| campo `estado` | — | no hay | **solo** `cambiar_estado_aventura` | el propio mutador (previo), `guardar_aventura` (creación), el glob de unicidad |
| `id`, `campaña_id`, `nombre`, `creado_en`, `version_schema` | — | no hay | inmutables por vía de transición: `cambiar_estado_aventura` **no admite un `Aventura` del llamador**, solo `(campaña_id, aventura_id, estado_nuevo, eventos)` | `cargar_aventura` |
| «¿cuál está activa?» | — | **no se almacena** | se **deriva** por glob sobre `estado` + el bloqueo de §7.2 | cualquier llamador de `listar_aventuras` |
| `peek` pre-esquema de `estado` `[v4:F2-1]` | — | **no se almacena ni se cachea** | `estado_en_crudo_aventura` lo **relee** del mismo fichero en cada llamada | solo el paso 2b de §7.2 |
| `meta.json` de campaña | `GestorEstado` (R1-01) | sin cambios | sin cambios (A-8) | sin cambios |

### 6.4 Lectura con dos salidas

La v2 proponía un tipo de **tres** salidas (un registro con modelo, marca de
legibilidad y causa). Se retira por las tres razones de §4 (la principal: los tres
lectores del repo tienen dos salidas y su predicado universal es «ausencia
silenciosa»; un tipo de tres salidas sería la única excepción y una guarda no lo
sabría). El rediseño usa **el mecanismo que el repo ya tiene para esta misma
pregunta**: el lector de campaña distingue «no está» de «no lo entiendo» con dos tipos
de salida distintos y sin tipo nuevo.

```python
def cargar_aventura(self, campaña_id: str, aventura_id: str) -> Aventura | None:
    """None == sin fichero (no registrada). ErrorEstadoInvalido == no lo entiendo."""
    ruta = self.ruta_meta_aventura(campaña_id, aventura_id)
    if not ruta.is_file():
        return None                       # ausencia: silenciosa, es el caso normal
    aventura = _texto_aventura_validado(_leer_json(ruta), ruta)   # renombra, como _texto_meta_validado
    if aventura.id != aventura_id or aventura.campaña_id != campaña_id:
        raise ErrorEstadoInvalido(...)    # disonancia: NO es ausencia
    return aventura

def listar_aventuras(self, campaña_id: str) -> list[Aventura]:
    """Glob ordenado; descarta las ilegibles (misma política tolerante que el repo)."""

def aventuras_ilegibles(self, campaña_id: str) -> list[Path]:
    """Rutas de `aventuras/*/meta.json` que existen y NO se entienden.
    Es la denuncia que la tolerancia necesita para no convertirse en un 'no hay'.

    `[v4:F3-8]` Devuelve `Path`, **no `str`**, y eso es portante: el paso 2b compara
    esas rutas contra `ruta_meta_aventura` (un `Path`) y las pasa a
    `estado_en_crudo_aventura` (que hace `ruta.read_text()`). Con `str`, la primera
    comparación sería `str != Path` (**siempre True**: el exclusor de la propia
    aventura sería un no-op silencioso) y la segunda lanzaría `AttributeError`. La v3
    cometió el primer error; la v4 lo corrigió a medias en el pseudocódigo.
    """

def estado_en_crudo_aventura(self, ruta: Path) -> str | None:
    """`estado` **pre-esquema** del MISMO fichero, o None si no lo dice.

    `[v4:F2-1]` Existe porque la pregunta del paso 2b («¿puede esta aventura volver a
    estar activa?») tiene que decidirse con lo que el sistema realmente tiene, y las
    tres lecturas de §6.4 no lo dan: `cargar_aventura` lanza sin exponer `estado`,
    `listar_aventuras` descarta la ilegible y `aventuras_ilegibles` devuelve solo la
    **ruta**.

    **No es una segunda fuente de verdad** (A-6), y la comprobación es que no lo es:
    lee el **mismo** `meta.json` que le pasa `aventuras_ilegibles`, **antes** del
    esquema, y **no persiste nada**. Un índice o un `activo.json` serían una segunda
    fuente porque *escriben* la respuesta; esto la *vuelve a leer*. La v3 nombraba un
    «registro que sí se entiende» y un «glob de ficheros vecinos» que **no existen**:
    nombrarlos sería precisamente el índice que A-6/A-7/§5 prohíben.

    Regla: `json.loads(read_text)` → `crudo["estado"]` solo si el documento es `dict`
    y el valor es `str`; `None` ante `JSONDecodeError`, `UnicodeDecodeError`, `OSError`,
    documento no-`dict` o campo ausente/no-cadena. Es deliberadamente **tolerante por
    debajo** del esquema: su verde no afirma que la meta sea válida, solo que el
    fichero **alcanza a decir** qué estado pretendía.
    """
```

| estado en disco | resultado |
|---|---|
| sin fichero de meta de aventura | valor vacío (silencioso) |
| json ilegible, bytes no decodificables, esquema inválido, identificador disonante o versión no entendida | **`ErrorEstadoInvalido`** nombrando la causa (y «migración» si es la versión) |
| fichero válido | el modelo de aventura |

El validador de texto de meta de aventura es la réplica del validador del texto de meta
que ya tiene
el gestor: no añade una política de versión propia y **renombra** el error de
validación al error de persistencia. Poner la comprobación de versión aparte en el
lector crearía dos políticas de versión para el mismo fichero, y la del modelo seguiría
siendo la que nadie consulta.

Y esto **conserva el rojo que la v2 perseguía**: una meta ilegible ya no puede
confundirse con una ausencia, porque la ausencia es el valor vacío y la ilegibilidad
es una excepción. La pregunta de unicidad se responde en el conmutador (§7.2 paso 2b)
con el listado y el canal de ilegibles, que es la misma forma en que el resto del repo
responde las suyas sin tipo nuevo.

### 6.5 Regla condicional para cualquier dataclass

Todos los dataclasses del repo usan la ranura de atributos y ninguno es inmutable. Si
este ticket declarara un dataclass —tras el rediseño de §6.4 no es el caso, pero la
regla aplica a cualquiera que se añada después— se declararía con ranura e
inmutabilidad: la ranura por convención del repo y la inmutabilidad porque un tipo de
retorno de lectura no debe ser mutable.

---

## 7. Flujos

### 7.1 Creación

```
_preparar(cid, eventos)                 ≥1 evento, ids únicos, cero divergencia   → A-5
destino = gestor.ruta_meta_aventura(cid, aventura.id)
  si destino.exists(): TransicionInterrumpida        (cero sobrescritura: crear es un hecho único)
  si aventura.estado is not BORRADOR: TransicionInterrumpida   (no se nace ya jugado)
texto = _validar(aventura, texto_aventura_persistido(aventura))   round-trip del TEXTO → A-1
_abrir(cid, ruta_rel=f"aventuras/{aventura.id}/meta.json", huella=_huella(texto))
gestor.escribir_meta_aventura_por_texto(cid, aventura.id, texto)
_commit(paso, eventos)
return gestor.cargar_aventura(cid, aventura.id)
```

Sin un parámetro de identificador de aventura a propósito: el destino se deriva del
identificador del candidato, exactamente como hace el guardado de campaña con el suyo y
con su nota de honestidad ya documentada en el conmutador.

### 7.2 Ciclo

```
1  previo = gestor.cargar_aventura(cid, aid)         ErrorEstadoInvalido → se propaga (no es ausencia)
   previo is None  → TransicionInterrumpida «aventura no registrada»
2  if estado_nuevo is ACTIVA:                        unicidad derivada del FS (A-6/A-7), DOS hechos
       propia = gestor.ruta_meta_aventura(cid, aid)                  # Path
       ilegibles   = [r for r in gestor.aventuras_ilegibles(cid)     # list[Path]
                      if r != propia]                                # Path vs Path
       sospechosas = [r for r in ilegibles
                      if gestor.estado_en_crudo_aventura(r) != "archivada"]
       sospechosas → TransicionInterrumpida nombrando las rutas     (cero escrituras)
       activas = [a for a in gestor.listar_aventuras(cid) if a.estado is ACTIVA and a.id != aid]
       activas → TransicionInterrumpida nombrando la aventura en conflicto (cero escrituras)
3  _preparar(cid, eventos)                           ≥1 evento ANTES de cualquier escritura
4  if not es_transicion_legal(previo.estado, estado_nuevo):
       TransicionInterrumpida nombrando el par de estados                    (cero escrituras)
5  candidato = previo.model_copy(update={"estado": estado_nuevo})
6  texto = _validar(candidato, texto_aventura_persistido(candidato))   ← el TEXTO es del CANDIDATO
7  _abrir(cid, ruta_rel=f"aventuras/{aid}/meta.json", huella=_huella(texto))
8  gestor.escribir_meta_aventura_por_texto(cid, aid, texto)
9  _commit(paso, eventos)
```

**El paso 2b.** La v2 bloqueaba por **toda** meta ilegible de la campaña. Ejecitado
contra el grafo de §6.2, eso congela el ciclo **para siempre**: una sola meta podrida
(aunque sea una archivada, que no puede estar activa) hace que ninguna activación
futura sea posible, y **no hay ninguna primitiva de reparación en el repo** — ni tool
ni ruta en el conmutador. La v3 intentó arreglarlo con el predicado «ilegible y **no
archivada**», y el review 3 lo tumbó con razón: **no era decidible con la API de la
propia v3**. Las tres lecturas que observan una meta ilegible son el lector (lanza sin
exponer el estado), el listado (la descarta) y el canal de ilegibles (solo devuelve la
ruta). El «registro que sí se entiende» y el «glob de ficheros vecinos» que la v3
invocaba **no existen**, y crearlos sería el índice que A-6/A-7/§5 prohíben. Su
pseudocódigo era además **infalsable tal cual**: comparaba cadenas contra rutas, así
que el filtro que se suponía excluía la propia aventura era un no-op silencioso, e
iterar rutas buscando un estado no tiene sentido.

El criterio decidible es un peek **pre-esquema del mismo fichero**
(`estado_en_crudo_aventura`, §6.4), no un registro paralelo:

El peek de la meta ilegible decide así:

| peek | ¿bloquea? | por qué |
|---|---|---|
| archivada | **no**, y la meta se reporta en el canal de ilegibles | el estado archivado es **terminal** (A-3): esa aventura no puede volver a estar activa, así que bloquear por ella es un falso positivo que castiga a toda la campaña por una meta muerta |
| cualquier otro valor de estado | **sí** | su estado pretendido **aún puede** afirmar el estado activo, y «no sé si hay una activa» no puede responder «no hay ninguna» |
| vacío (json roto, bytes no decodificables, documento que no es diccionario, campo ausente) | **sí** (default seguro) | el fichero no alcanza a decir qué pretendía: es exactamente el caso que la tolerancia convertiría en un «no hay» silencioso |

Ejecutado (§17 N-11): archivada con versión no entendida → peek archivada → no
sospechosa; archivada con campo extra → peek archivada → no sospechosa; activa con
versión no entendida → peek activo → sospechosa; json roto → peek vacío → sospechosa.

**Conservador por construcción, y se dice:** el estado completado tampoco puede
alcanzar el estado activo según el grafo de §6.2, así que eximirlo también sería
correcto y **más corto de bloqueo**. Se excluye **solo** el estado archivado porque es
la terminal del ciclo y porque cada exención extra es una decisión de ticket sobre un
estado que el fichero ilegible afirma por sí mismo. Registrarlo como decisión, no
como hallazgo: la lista de exenciones es **una** y vive en un solo sitio.

El rojo que la v2 perseguía **se conserva**: una meta ilegible cuyo peek no sea
archivada sigue siendo un bloqueo de transición con cero escrituras (T-16). Lo que
cambia es que el bloqueo deja de ser perpetuo. **Límite declarado (R-9)**: la salida
del bloqueo es una operación que **no existe en este ticket**; el listado la reporta y
R-9 nombra a qué ticket va.

Cuatro propiedades del orden, cada una con su test (§11):

- **Toda la validación va delante.** Una transición ilegal deja el fichero con los
  **mismos bytes**, cero eventos apendados y cero pendiente: la guarda de ciclo no es
  decorativa porque su negro mide bytes.
- **El candidato se deriva del modelo leído de disco.** Como la copia con
  actualización **no revalida** (§6.1), la validación del candidato vive **solo** en el
  paso de validación (paso 6), que sí corre los validadores y va antes de abrir el
  pendiente. Y el texto que se seriazliza en el paso 6 se aplica al **candidato**, no al
  valor previo: si fuera el previo, la huella del pendiente nunca coincidiría con el
  disco y **toda transición sana se descartaría**.
- **La unicidad del estado activo se comprueba antes de escribir** contra el universo
  derivado del sistema de ficheros, nunca contra un índice ni un puntero.
- **El bloqueo es proporcional al riesgo**: cubre lo que puede afirmar el estado
  activo y no lo que no puede. Un bloqueo que no distingue es un bloqueo perpetuo.

### 7.3 Lectura, carga y reanudación

- Los tres lectores de aventura son **lectura**, no transición (igual que los
  lectores de campaña y de ficha): ni abren pendiente ni apendan.
- Tras el rediseño de §6.4 la semántica **ya no es distinta** de la del contenedor: lo
  ilegible da el mismo error de estado inválido, y la única diferencia es que la
  **ausencia** de una aventura es normal (valor vacío) mientras la ausencia del
  fichero de meta de campaña es un error que nombra la migración. Eso no es una
  asimetría arbitraria: la comprobación de existencia de campaña es una puerta
  productiva con siete llamadas repartidas por los toolsets de ficha, puntos de golpe y
  experiencia, inventario, condiciones y combate, cuya semántica congeló R1-01 (I-5),
  mientras que una aventura puede legítimamente no existir.
- El listado es un glob ordenado de los ficheros de meta de aventura cargado con el
  lector, descartando las ilegibles. **Nunca** lee un índice (A-7). Y por eso existe el
  canal de ilegibles: el glob tolerante **necesita** un canal de denuncia aparte, o la
  tolerancia se convierte en un «no hay» silencioso.

### 7.4 Persistencia

`texto_aventura_persistido` vive en `estado/gestor.py`, junto al dueño del fichero,
exactamente como el serializador de la meta de campaña que ya vive ahí, con sangrado de
dos espacios (el formato del repo). Es el único serializador: lo que se valida,
lo que se huella y lo que queda en disco son los mismos bytes, o `reparar` descartaría
transiciones sanas.

### 7.5 Fallo y recuperación

Cero cambios de código en el camino de reparación, y eso es una afirmación que este
ticket tiene que **demostrar**, no suponer. Verificada en el código por el review 2:
`_ruta_del_pendiente` (`:983`) no tiene rama para `aventuras` y cae en
`ruta_campaña(cid) / ruta_rel` (`:1022`) → resuelve los dos segmentos; `_reparar`
(`:693`) lee por esa ruta (`:796-821`) y compara la huella byte a byte (`:823-832`)
**sin reconstruir el modelo**; para creación vs cambio el comportamiento es idéntico
(ausente ≠ huella → `descartada`, con `sanear_cola` antes, `:729`).

- Caída con `OSError` inyectado en el `append` → pendiente abierto, meta escrita, cero
  eventos; un **conmutador nuevo** la repara con **exactamente 1** evento; `reparar`
  ×3 es idempotente; huella alterada en disco ⇒ **descartada** sin inventar eventos.
- **Cardinalidad 1 de pendiente** (I-8 de R0-03): transición de aventura abierta +
  `guardar_ficha` en la misma campaña → `_preparar` → `_asegurar_libre` (`:926`) repara
  la de la aventura primero. Semántica existente; este ticket la prueba y no la cambia.
- No hay recovery de «meta escrita a medias»: `_escribir_json_atomico` es
  `tmp + fsync + replace`, así que una interrupción deja el fichero anterior o ausente
  (caso ya cubierto por R0-03 §6-2).
- **Hueco**: `_abrir`/`_texto_pendiente` (`:1037-1096`) **no validan la forma de
  `ruta_rel`**, así que un `ruta_rel` mal escrito en el `_abrir` haría que la
  reparación buscara en otro sitio y descartara una transición sana. Por eso T-13 no
  puede comparar dos expresiones propias: lee la `ruta_rel` que el **disco** guarda.

---

## 8. Eventos

Dos tipos, y **ninguna** tabla ni vocabulario nuevos (razón en §4):

| tipo | emisor | `datos` |
|---|---|---|
| `aventura_creada` | `guardar_aventura` | `nombre` del candidato y `estado` inicial |
| `aventura_estado_cambiado` | `cambiar_estado_aventura` | `desde` y `hacia` |

**Una sola regla, deliberada:** las aristas son **datos** del evento, no tipos nuevos.
Un esquema con un tipo por arista (activado, pausado, completado, archivado…) sería
un vocabulario de N nombres que hay que sincronizar con la tabla de aristas sin que
**ninguna** guarda lo case contra el árbol — el patrón exacto que G-E1 repara para
escritores. Con el par `desde`/`hacia` dentro de `datos`, la tabla de aristas tiene un
solo sitio en el producto.

Convención de nombres de evento del proyecto (snake_case en participio), precedente
`campaña_creada`. El campo `tool` se resuelve con el mismo helper de nombre de tool
que usan los emisores existentes, con el prefijo de aventura como valor por defecto; el
motivo del evento lo pone el llamador.

---

## 9. Guardas: qué se pone roja al tocar qué

Este ticket **no añade ninguna guarda nueva**. Añade datos al árbol, y las guardas de
R1-01 reaccionan. Regla anti-decoración: **ninguna entrada nueva en ninguna lista sin
un `==` que la case contra el árbol.**

**No son «cinco literales»: son 5 SITIOS / 6 EDICIONES `[v5:B-1]`.** La cuenta evolucionó
así: la v2 dijo cuatro; el review 2 corrigió la fórmula de uno y apareció el quinto;
el review 4 confirmó cinco sitios y **los cinco sitios son correctos** — lo que estaba
mal era la **clasificación** del sitio 4 y la consecuencia operativa de esa
clasificación. Lo que el plan de implementación tiene que ejecutar son **seis
ediciones**, no cinco, y **una de ellas es el blanco de una guarda existente, no un
negro**.

| # | sitio | rol | qué hay que poner | lo fuerza |
|---|---|---|---|---|
| 1 | `_ESCRITORES_SIN_EVENTO` (fila), `:556-563` | **tabla humana** (la fuente que las guardas casan) | `"escribir_meta_aventura_por_texto": "aventuras/<aventura_id>/meta.json"` | G-E1, assert del **blanco** `:2612` (def `:2593`) |
| 2 | `ESCRITORES_ESTADO_DE_CAMPAÑA` (nombre), `:446-452` | **vocabulario humano** | el nombre del escritor | G-L, assert `:2721` |
| 3 | `len(ESCRITORES_ESTADO_DE_CAMPAÑA) == 5` → `== 6`, `:2723` | **cardinal del vocabulario** | el nuevo recuento | G-L, assert `:2723` |
| 4 | dict de `test_los_escalones_sin_log_no_decan_a_un_escritor_por_duplicado`, `:1141-1145` | **BLANCO de una guarda existente** | la fila nueva del patrón, o la misma derivación de §9.1 | su propio `==` contra `_escritores_sin_evento_por_escritor` |
| 5 | dict del **negro** de G-E1 (def `:2615`), `:2648-2652` | **NEGRO / refutación** | **derivación** (fórmula §9.1), no código manual | `_escritores_sin_evento_por_escritor` (`:584-601`) |

### 9.0 Los sitios 4 y 5: mismo literal estructural, papeles distintos

**Evidencia, no lectura.** Los sitios 4 y 5 contienen el `assert` **byte a byte
idéntico**. Medido:

```
$ grep -n "_escritores_sin_evento_por_escritor() == {" tests/test_auditoria_rutas_mutacion.py
1141:    assert _escritores_sin_evento_por_escritor() == {
2648:    assert _escritores_sin_evento_por_escritor() == {

$ python -c "print(t.count(dict_literal))"   # el dict de 3 claves, tal cual
2
```

Y sin embargo **no son la misma cosa**:

| | sitio 4 (`:1141`) | sitio 5 (`:2648`) |
|---|---|---|
| def contenedora | `test_los_escalones_sin_log_no_decan_a_un_escritor_por_duplicado` | `test_ge1_refuta_un_escritor_sin_fila_en_la_tabla` |
| rol | **BLANCO**: es la guarda | **NEGRO**: es la refutación |
| qué afirma | cada patrón de `_ESCRITORES_SIN_EVENTO` tiene **exactamente un** escritor en el árbol | el mismo árbol, visto por la guarda **antigua** (`⊆`), queda verde: es la ceguera que G-E1 repara |
| si se olvida editarlo | la guarda se queda **roja de verdad** | el negro se queda **permanentemente rojo** (afirma un `==` contra un dict fijo que el árbol ya no reproduce) |

**Consecuencias operativas, las tres medidas:**

1. **Los dos literales son idénticos de verdad: está prohibido el reemplazo global
   ciego.** Un `str.replace` sin anclar, o un `edit` cuyo `oldText` sea el dict a secas,
   toca **ambas** ocurrencias y produce un diff que parece correcto y **no es** el diff
   que este documento describe. Cada edición va **anclada a su función** (texto único
   de la def contenedora incluido en el `oldText`).
2. **El paso 2 (W2) no queda verde con cinco ediciones.** Ejecutado en `/tmp` sobre una
   copia limpia del árbol entregado, aplicando **exactamente** lo que la v4 mandaba (4
   valores + solo el dict de `:2648`):

   ```
   FAILED …::test_los_escalones_sin_log_no_decan_a_un_escritor_por_duplicado
   1 failed, 53 passed
   ```

   Con las **seis** ediciones (los dos dictados): **`54 passed`**; y con el negro nuevo de
   §11.4 además: **`55 passed`**. Los números de la v4 estaban mal porque la v4 **contó
   una edición menos de las que ejecutó**.
3. **Ambos dictados evolucionan en el MISMO diff** que añade el escritor. No es
   redundancia: son dos preguntas distintas sobre el mismo derivado, y la cuarta
   edición del vocabulario (`:2723`) esconde el mismo riesgo de olvido.

**El invariante del sitio 4, explícito (antes la SPEC solo lo insinuaba).**
`test_los_escalones_sin_log_no_decan_a_un_escritor_por_duplicado` afirma:

> **cada patrón (fichero) de `_ESCRITORES_SIN_EVENTO` tiene exactamente UN escritor en el
> árbol**, y el conjunto de pares `(patrón → {escritor})` que el árbol deriva es **igual**
> a la tabla humana: ni un patrón con dos escritores (eso sería un permiso lateral que
> la auditoría no ve), ni un patrón sin escritor (eso sería una fila que miente).

Con la fila de aventura, el par nuevo es
`"aventuras/<aventura_id>/meta.json" → {"escribir_meta_aventura_por_texto"}`. Su rojo
es **N-5** (escritor presente, fila ausente: `Left contains 1 more item:
{'aventuras/<aventura_id>/meta.json': {…}}`). Su blanco es W2. **Este invariante es tan
obligatorio como el de G-E1 y ninguna tarea de §11 lo enuncia: §11.4 pasa a
enunciarlo.**

**Y lo que no se edita, dicho para que no se edite:** `:2612` (assert del **blanco** de
G-E1, def `:2593`) y `:2636`/`:2644` (comparaciones del **negro**) **derivan solos** de
`set(_ESCRITORES_SIN_EVENTO)`; tocarlos sería escribir la guarda para contentar el
árbol. Verificado con builds medidos en `/tmp` `[v5:B-1]`: el árbol de W2 sale **`54
passed`** sin el negro nuevo del ticket y **`55 passed`** con él, aplicando las **seis**
ediciones de la tabla anterior.

### 9.1 El sitio 5 y la fórmula de derivación
**Hallazgo.** v2 mandó derivar así: «esperado = `dict(_ESCRITORES_SIN_EVENTO)` **menos
la fila que el negro está retirando**». Es incorrecto. Reproducido:

```
claves actuales        : 4
claves 'menos la fila'  : 3
¿coinciden?             : False      -> F1-1 confirmado
¿coinciden con global?  : True
```

**Por qué.** `_escritores_sin_evento_por_escritor` (`:584-601`) filtra por
`func.name in _ESCRITORES_SIN_EVENTO`, la **variable de módulo**, no por la variable
local `con_escritor_sin_tabla` del negro. El negro retira una fila de su **copia** para
simular la ceguera, pero lo que mide sigue siendo el árbol con la tabla completa. Un
implementador que siguiera la fórmula de la v2 obtendría un test **permanentemente
rojo**: `.scratch/r1-02/refutaciones/N7-*.txt`.

**Fórmula correcta** (ejecutada: `2 passed`, y sigue siendo roja ante ceguera):

```python
esperado = {patrón: {nombre} for nombre, patrón in _ESCRITORES_SIN_EVENTO.items()}
assert len(esperado) >= 3                       # aserto de cordura: la derivación no es vacía
assert _escritores_sin_evento_por_escritor() == esperado
```

Es correcta porque (a) si toda fila tiene su escritor en el árbol, la derivación
devuelve las N claves; (b) si alguien añade una fila sin escritor, falla; (c) si
alguien añade un escritor sin fila, G-E1 lo caza en el assert `:2612` del mismo test;
(d) el `len(...) >= 3` impide la degeneración en `assert True`.

**Y el hallazgo que el review 2 no vio `[v3:nuevo-3]`:** el negro de G-E1 contiene **dos**
comparaciones manuales del mismo vocabulario, no una: `:2636`/`:2644` (sobre
`blanco`/`con_escritor_sin_tabla`, que **derivan solos**) y el dict de
`_escritores_sin_evento_por_escritor` en `:2648-2652` (que **sí** hay que derivar). El
review 2 corrigió la fórmula del segundo; el review 3 corrigió a qué def pertenece cada
cual (`:2612` es el **blanco**, def `:2593`; el negro empieza en `:2615`); **y la
verificación de plan corrigió el alcance del hallazgo `[v5:B-1]`: el dict de `:2648` no
está solo — el mismo literal vive en `:1141` como BLANCO de otra guarda, y ese segundo
sitio también hay que editarlo.** Con la fórmula correcta aplicada a solo una de las
dos, el árbol intermedio sigue dando `2 failed, 53 passed`
(`.scratch/r1-02/refutaciones/N9-*.txt`); con cinco de las seis ediciones da
`1 failed, 53 passed` (F3-10).

**Ejecutado, no predicho. Cada cifra nombra el árbol con el que se midió** `[v4:F2-3]`.
Crudo archivado en `.scratch/r1-02/refutaciones/` (N1…N11) y enlazado desde §17. El
árbol de auditoría recolecta **54** defs hoy; el negro nuevo de §11.4 añade una →
**55**:

```
$ # (a) fila en _ESCRITORES_SIN_EVENTO sin escritor en el árbol          [54 defs]
2 failed, 52 passed     # Extra items in the right set: 'escribir_meta_aventura_por_texto'

$ # (b) escritor + negro nuevo, literales humanos SIN reconciliar        [55 defs]
3 failed, 52 passed     # el rojo intermedio de N-2: NO es un estado de commit válido

$ # (c) escritor + los literales reconciliados, SIN negro nuevo          [54 defs]
54 passed              # el árbol del paso 5: verde completo
$ # (c2) el mismo árbol + el negro nuevo del ticket                         [55 defs]
55 passed              # N-12: el mismo verde en un árbol con una def más
```

La v3 escribía «54 passed» en (c) **sin haberlo medido** y «3 failed, 52 passed» como
si (b) fuera el árbol reconciliado; ambas estaban mal. (b) es un estado **intermedio** del que §13.1 dice
expresamente que no debe existir en ningún commit, y así se etiqueta ahora en N-2.

**Helper fijado `[v2:F-18]`:** el negro nuevo aserta con `{(_modulo(v), _marca(v)) …}`
(`:1289`/`:1284`), **no** con `_pareja_de_marca` (`:1294`) — los dos existen y
`_pareja_de_marca` recorta el prefijo `gestor.`. Los negros hermanos de R1-01 usan uno
y otro, así que fijar cuál es parte de que el negro sea reproducible.

**Detalle de montaje que es portante:** el negro **tiene que añadir el escritor al
árbol de la copia**. Sin eso el fallo es `ValueError: nadie define el escritor
'escribir_meta_aventura_por_texto': permiso huérfano (ver GB2)`
(`_dueno_del_escritor`, `:510`) — un negro **colapsado**, no una refutación (N-3).
`_montar_copia` (`:1262-1281`) copia el árbol completo a propósito.

**Regla nueva `[v3:nuevo-4]`, con su causa corregida `[v4:F2-5]`: toda sonda se monta
FUERA del repo.** `SRC` es
`Path(__file__).resolve().parents[1]/"src"/"dm_agent"` (`:48`). Lo que rompe una copia
montada dentro del repo son las **derivaciones de proyecto-completo**, que recorren
`raiz.rglob("*.py")`: el del propio auditor (`_archivos` `:118`, aplicado en `_auditar`
`:604`) y las derivaciones `_definiciones_de_escritores` (`:476`),
`_permitidores_escribir_sin_log` (`:524`), `_escalones_sin_log` (`:566`) y
`_escritores_sin_evento_por_escritor` (`:584`), que además usan `setdefault`/`dict` y
por eso **disparan solo condicionalmente** (con una copia idéntica del mismo fichero
dedupan por nombre). Al ver dos definiciones del mismo escritor producen rojos sin
violación alguna. G-E1 **no** está entre ellas, y **GB1 tampoco** `[v4:F3-3]`: los dos
leen el fichero único vía `_métodos_de_gestor_estado(raiz)` (`:1313`) y su `blanco` es un
dict humano. Reproducido
con una copia de `estado/gestor.py` bajo `SRC`: **rojos falsos de R4/GL** con
`test_ge1_el_universo…` y `test_gb1…` **verdes** (N-8). La imputación de GB1 y la cifra
«8» eran de la v4 y están mal `[v4:F3-3]`. Corolario honesto y que este ticket aplica a
C-13: **`git status --porcelain` limpio no prueba que el árbol esté limpio** (`storage/`
está gitignorado y una sonda bajo `.scratch/` tampoco aparece).

---

## 10. Qué **no** cambia

- **`Campaña` no cambia**: ni campos, ni bytes, ni `VERSION_ESQUEMA_CAMPAÑA`, ni la
  prohibición de reescribir `meta.json`. Única línea tocada: el comentario
  `esquemas/campaña.py:28-29` (§5).
- **`existe_campaña` no cambia de semántica** (I-5 de R1-01). Sus 7 llamadas
  productivas (lista exacta en §7.3) no se tocan.
- **`crear_campaña_si_no_existe` no escribe `aventuras/`.** Un `mkdir` lateral de
  metadato sería la creación parcial que R1-01 combate escrita desde dentro del
  contenedor.
- **Ningún comportamiento observable cambia.** `nucleo/bucle.py` no crea, elige ni
  lista aventuras; `cli.py` no gana flags; no hay tools `aventura.*`;
  `config/proyecto.json` no se toca (ni `campaña_activa` —R1-04—, ni
  `tono_por_defecto`, ni `auditoria.snapshots_por_turno`). Los 1690 tests de hoy pasan
  exactamente como pasaban, más los nuevos de este ticket.
- **`_preparar`, `_validar`, `_abrir`, `_texto_pendiente`, `_commit`,
  `reparar`/`_reparar`, `_ruta_del_pendiente`, `_escribir_referencia`,
  `_validar_referencia`: sin cambios.** Ni una línea.
- **Sin cambios**: `herramientas/**`, `nucleo/**`, `persistencia/**`, `memoria/**`,
  esquemas `combate/entidades/evento/ficha/estado/narrativa/comun`, `config/**`,
  `pyproject.toml`, `Makefile`, `scripts/**`, `tests/_regreso/**`,
  `tests/conftest.py`, `storage/**`.
- **Ninguna aserción existente se relaja.** De los **5 sitios / 6 ediciones** de §9,
  **cuatro** cambian de **valor**, el **blanco** de
  `test_los_escalones_sin_log_no_decan_a_un_escritor_por_duplicado` (`:1141-1145`) gana
  su fila, y el **negro** de G-E1 (`:2648-2652`) pasa a **derivación** `[v5:B-1]`; el
  assert del blanco de G-E1 `:2612` y las comparaciones del negro `:2636`/`:2644` **no
  se tocan** (derivan solos). Ninguno cambia de **fuerza**. R0-04 lo comprueba: la
  identidad es por qualname y el diferencial compara métricas, nunca el cuerpo
  (§1.12), así que cambiar un valor literal es `sin_cambio` (verde) — verificado por el
  review 2 ejecutándolo sobre copia y por el review 3 sobre el build completo (`55
  passed`).
- **No entra**: el toolset `aventura.*` (R1-03), `aventura_activa_id` y el bump (§5),
  selector ni `--campaña` (R1-04), `checkpoint.json`/autosave/`escena_actual.json`
  (R1-05), `scripts/migraciones/`, `storage/_backups/` y el registro de las 4 campañas
  reales (R1-06), `guion`/capítulos/timeline (R2, gate H1), autoría (R5),
  `GestorAventura` (§4), `aventuras/activo.json`, `aventuras/indice.json`, catálogo de
  tipos de evento, `ESCRITORES_CRUDOS` extendido, **y una operación de reparación de
  meta ilegible** `[v3:nuevo-2]` (R-9 la nombra; no es de este ticket).

---

## 11. Plan de tests

Regla de montaje: los tests de guardas usan `_montar_copia` + `_auditar_copia` (árbol
real copiado), **nunca** `_auditar_fragmento` para una guarda de árbol (trampa
documentada en `:1258-1259`). **Y toda sonda/manualidad de verificación va fuera del
repo** (`/tmp`), por §9.1 `[v3:nuevo-4]`.

### 11.1 Pruebas de esquema

| id | aserción |
|---|---|
| E-1 | un identificador con separadores, puntos, vacío o absoluto → `ValidationError` |
| E-2 | un nombre vacío → `ValidationError` |
| E-3 | una marca de creación sin zona horaria o no parseable → rechaza; con otro desplazamiento → acepta (réplica del validador de fecha del esquema de campaña) |
| E-4 | una versión de esquema distinta de la soportada → rechaza y el mensaje contiene «migración» |
| E-5 | un campo extra → `ValidationError` (la configuración del modelo prohíbe campos no declarados) |
| E-6 | el estado activo serializa como su cadena, el round-trip devuelve el miembro y un valor de enum desconocido da `ValidationError` (verificados sobre la versión instalada del entorno, §1.17) |
| E-7 | **matriz 6×6 = 36 pares**: bucle sobre los seis estados contra un literal de aristas legales, **y** un aserto de cordura sobre el recuento de aristas legales: el número no puede divergir del grafo |
| E-8 | **puridad con rojo posible**: (a) por análisis del árbol sintáctico — el cuerpo de la consulta de transición no contiene ninguna llamada a los primitivos de escritura atómica declarados en las guardas, ni a las primitivas de exploración o lectura del sistema de ficheros, y **sí** referencia la tabla de aristas; (b) conductual — la misma llamada contra un gestor cuya raíz no existe devuelve el mismo resultado **y** no crea ficheros, medido contra el directorio temporal aislado del banco de pruebas. («mismo resultado tras mutar nada» era infalsable) |
| E-9 | smoke de reexport desde el paquete de esquemas (mitiga R-5, que ninguna guarda cubre) |

### 11.2 Pruebas de gestor

| id | aserción |
|---|---|
| G-1 | la ruta de la meta de aventura deriva de la ruta de la campaña y de la ruta definida para el fichero de meta de aventura |
| G-2 | escribir y cargar: round-trip byte a byte contra el serializador de meta de aventura |
| G-3 | **las dos salidas del lector, distinguidas por tipo y no por un flag**: (a) una meta válida bajo su directorio devuelve el modelo; (b) la misma meta escrita bajo un directorio cuyo nombre no coincide con el identificador que declara → `ErrorEstadoInvalido` nombrando la disonancia; (c) una aventura sin fichero → el valor vacío, **sin excepción**. Las tres aserciones son necesarias: con dos de ellas no se distingue ausencia de disonancia |
| G-4 | una meta que declara una campaña distinta de la que la contiene → `ErrorEstadoInvalido` |
| G-5 | json roto, versión de esquema no entendida, o bytes no decodificables → `ErrorEstadoInvalido` con causa, y **no** el error crudo de decodificación (el lector de json del gestor ya lo traduce); el listado la descarta pero el canal de ilegibles **la devuelve** |
| G-6 | `listar_aventuras` deriva del glob: orden estable; directorio sin fichero de meta aparece como ausente; y se aserta que **no existe ningún fichero de índice** en el directorio de aventuras |
| G-7 | el listado de una campaña inexistente devuelve la lista vacía |
| G-8 | el canal de ilegibles denuncia por ruta: una meta corrupta **no** desaparece silenciosamente; con cero corruptas devuelve la lista vacía (el blanco no es trivial: una lista no vacía ante una corrupta y la vacía ante una sana son dos observaciones distintas) |
| G-9 | el peek de estado en crudo **solo mira el mismo fichero**, cuatro casos: json válido que declara archivada con versión no entendida → archivada; json válido con campo extra y estado archivada → archivada; json válido que declara activa → activa; y el valor vacío ante json roto, bytes no decodificables, documento que no es diccionario, o campo ausente. **Y su prueba de que no es una segunda fuente**: no escribe nada (cero escrituras tras llamarlo) y su valor para una meta **sana** coincide con el estado que devuelve el lector |

### 11.3 Pruebas de transición

Espejo de los catorce casos del banco de transiciones de campaña.

| id | aserción |
|---|---|
| T-1 | happy path: orden observable pendiente → meta → evento → retirada del pendiente |
| T-2 | sin eventos → el `ValueError` que ya lanza el paso de preparación, **cero** escrituras y **cero** directorio de aventuras |
| T-3 | crear dos veces → los **mismos bytes** en disco y un solo evento |
| T-4 | crear con un estado inicial distinto de borrador → `TransicionInterrumpida`, cero escrituras |
| T-5 | las **11 aristas legales** se conmutan cada una con exactamente un evento |
| T-6 | **las 25 ilegales** → `TransicionInterrumpida` y los **mismos bytes**, cero eventos, cero pendiente |
| T-7 | pasar al estado activo cuando otra aventura ya lo está → `TransicionInterrumpida` nombrando el conflicto, cero escrituras |
| T-8 | cambiar el estado no rearma fecha de creación, nombre ni identificador (bytes por campo); fuerte porque la copia con actualización no revalida (§6.1) |
| T-9 | la huella del pendiente coincide con la huella del texto y con los bytes del disco |
| T-10 | `OSError` inyectado en el append → pendiente vivo; el conmutador nuevo repara con exactamente 1 evento |
| T-11 | tres reparaciones consecutivas idempotentes (mismo log, sin pendiente) |
| T-12 | huella alterada en disco → descarte sin inventar eventos |
| T-13 | **en dos pasos, midiendo el disco**: (1) abrir una transición de aventura y abortarla con un fallo de sistema inyectado en el append, leer el fichero del pendiente **de disco** y extraer la ruta relativa que declara su destino (la forma del json del pendiente está verificada en el serializador del pendiente del conmutador); (2) comprobar que esa ruta leída **es el fichero que el paso de escritura dejó** y que la sha de esos bytes coincide con la huella guardada en el propio pendiente. (Comparar dos expresiones propias era verde por construcción) |
| T-14 | transición de aventura abierta al invocar el guardado de una ficha → la de la aventura se repara primero (cardinalidad 1 del paso de comprobación de pendiente libre). El fallo de sistema inyectado y los tipos de excepción son los mismos que espeja el banco de transiciones de campaña |
| T-15 | aventura de otra campaña declarada en el pendiente → `TransicionInterrumpida` |
| T-16 | **el rojo que la v2 perseguía, ahora decidible**: otra aventura cuyo fichero de meta está ilegible y cuyo peek **no es archivada** → activar una segunda es `TransicionInterrumpida` nombrando la ruta, con cero escrituras. **Dos casos, dos mecanismos**: (a) peek vacío, por json roto o bytes no decodificables; (b) peek activo, por json **válido** que declara el estado activo y es inválido por **otra** causa (versión no entendida o campo extra). Un «json roto declarando activa» (redacción de la v3) es incoherente: un json roto no declara nada |
| T-17 | **el blanco que la v2 bloqueaba mal, ahora escribible**: otra aventura con json **válido** que declara archivada pero resulta **rechazado por el esquema** por otra causa (versión no entendida, campo extra, o identificador disonante) → aparece en el canal de ilegibles, su peek es archivada, **no bloquea**, y activar la segunda **sí** funciona. Sin esta prueba el paso 2b era un bloqueo perpetuo con verde. La v3 especificó «archivada según el registro que sí se entiende», que **no es escribible** con su API: no hay ningún registro que sostenga esa frase |

### 11.4 Pruebas de auditoría

**5 sitios / 6 ediciones**, ninguna de ellas un cambio de fuerza.
Cuatro cambios de **valor**: fila en `_ESCRITORES_SIN_EVENTO` (`:556-563`); nombre en
`ESCRITORES_ESTADO_DE_CAMPAÑA` (`:446-452`); `len == 5` → `== 6` (`:2723`). Dos ediciones
sobre **el mismo literal estructural en dos funciones distintas** (§9.0 prohíbe el
reemplazo global ciego entre ellas): **(a) el BLANCO**
`test_los_escalones_sin_log_no_decan_a_un_escritor_por_duplicado` (`:1141-1145`) gana la
fila `"aventuras/<aventura_id>/meta.json": {"escribir_meta_aventura_por_texto"}` — su
invariante, que §11.4 de la v4 **no enunciaba**, es *cada patrón de
`_ESCRITORES_SIN_EVENTO` tiene exactamente un escritor en el árbol*: ni dos (permiso
lateral que la auditoría no vería), ni cero (fila que miente); y **(b) el NEGRO**
`test_ge1_refuta_un_escritor_sin_fila_en_la_tabla` (`:2648-2652`, def `:2615`) pasa a
**derivación** con su aserto de cordura de no-vacuidad (fórmula exacta en §9.1). Ambas
ediciones van en el **mismo** diff que añade el escritor; olvidar (a) deja el blanco
rojo de verdad y olvidar (b) deja el negro permanentemente rojo (rojo medido: **F3-10**,
`1 failed, 53 passed`). El assert `:2612` pertenece al **blanco**
`test_ge1_el_universo…` (def `:2593`), **deriva solo y no se edita**. **Un negro nuevo**:
`test_gl_refuta_una_tool_que_escribe_meta_aventura` con la receta de §9 y su aserto de
montaje incluido (para que un montaje roto sea un `AssertionError` **sobre el montaje**
y no una excepción suelta — C-16).

### 11.5 Coste del contrato de regresión

Defs nuevas: el diferencial las clasifica como `nuevo` y eso es verde, siempre que
toda def nueva lleve al menos una aserción real (el suelo universal del diferencial).
Las defs cuyo literal de valor cambia siguen existiendo con el mismo qualname y las
mismas métricas, así que salen `sin_cambio`: verificado por el review 2 ejecutándolo
sobre copia con los literales cambiados y una def nueva añadida (contrato de regresión
válido, sin re-anclar). El script de línea base debe seguir verde **sin re-anclar**; si
no lo está, el diseño está mal, no la base.

---

## 12. APIs afectadas

| superficie | cambio |
|---|---|
| `dm_agent.esquemas.aventura` | **nuevo**: `Aventura`, `AventuraEstado`, `TRANSICIONES_DE_AVENTURA`, `es_transicion_legal`, `VERSION_ESQUEMA_AVENTURA` |
| `dm_agent.esquemas.__all__` | +5 nombres (aditivo; verificado: ningún test aserta el conjunto — el único `__all__` citado en `tests/` es un comentario en `test_auditoria_rutas_mutacion.py:85`). Riesgo R-5 mitigado por E-9, **no** por una guarda |
| `dm_agent.estado.gestor` | + `texto_aventura_persistido`, `estado_en_crudo_aventura` `[v4:F2-1]`, `GestorEstado.ruta_meta_aventura`, `.escribir_meta_aventura_por_texto`, `.cargar_aventura`, `.listar_aventuras`, `.aventuras_ilegibles`. **Cero tipos nuevos** `[v3:nuevo-1]`: `estado_en_crudo_aventura` devuelve `str \| None`, la forma que el repo ya usa (`cargar_activo`, `entidad_en_disk`). Verificado con las regex reales del árbol: **ninguno** de estos nombres casa con `_VERBO_ESCRITOR` ni con los vocabularios R1/R2/R3/R4 — solo `escribir_meta_aventura_por_texto` casa con G-L, que es el literales 1-3 de §9 |
| `dm_agent.estado.transicion` | + `ESCRITOR_AVENTURA` (informativo, **fuera** de las dos tablas), `GestorTransiciones.guardar_aventura`, `.cambiar_estado_aventura` |
| `dm_agent.estado.__init__` | **sin cambios** (R1-01 ya decidió no reexportar ahí nada del camino de `meta`) |
| `GestorTransiciones.__init__` | sin cambio de firma (los escalones usan el `gestor` ya inyectado) |

Sin dependencias nuevas (`AGENTS.md §12`).

---

## 13. Archivos candidatos y orden TDD

**Nuevos**: `src/dm_agent/esquemas/aventura.py` · `tests/test_aventura_esquema.py` ·
`tests/test_aventura_gestor.py` · `tests/test_aventura_transicion.py` ·
`docs/esquemas/aventura.md` · **ADR 0009** ·
`doc/specs/<fecha>-r1-02-aventura-ciclo-vida.md`.

**Numeración de ADRs** `[v2:F-18]`: `docs/decisiones/` **llega a 0018**
(`0013-licencia.md`, `0017-dnd55-narrativo-solitario.md`,
`0018-combate-dnd-narrativo.md`); 0009…0012, 0014, 0015 y 0016 están libres. La v1
decía «0009 está libre; la numeración llega a 0008», falso. **Se toma 0009** (el
primer hueco libre): enuncia `aventura`, su ciclo, el rechazo del puntero y el ajuste
del bloqueo (§7.2), y se añade a `docs/decisiones/README.md`.

**Modificados**: `src/dm_agent/esquemas/__init__.py` (reexports) ·
`src/dm_agent/estado/gestor.py` · `src/dm_agent/estado/transicion.py` ·
`src/dm_agent/esquemas/campaña.py` (**solo el comentario** `:28-29`) ·
`tests/test_auditoria_rutas_mutacion.py` (los **5 sitios / 6 ediciones** de §9 +
negro) ·
`docs/ARQUITECTURA.md` (`:66`, `:328`) · `docs/estado/gestor_estado.md`
(`:137-139`) · `docs/decisiones/README.md` · `docs/PLAN_FASES.md` (R1.2) ·
`docs/BACKLOG.md` (cierre de R1-02).

### 13.1 Orden TDD

**El problema del orden de la v2, ejecutado.** La v2 ponía los cinco sitios en el
paso 1-2 («contrato en rojo») y la implementación en el paso 6. Sobre copia limpia en
`/tmp`, ese árbol intermedio da:

```
$ PYTHONPATH=src python -m pytest tests/test_auditoria_rutas_mutacion.py -q   # entre pasos 2 y 6
2 failed, 53 passed
```

Es decir: **ningún estado verde entre el paso 2 y el 6**, así que la promesa de la v2
(«commit A = guardas rojas, commit B = implementación») era **incumplible**: ningún CI
pasaría en el commit A, y un rojo que no puede existir en ningún commit verde no es un
rojo de TDD, es ruido. Es la misma clase de fallo que el encargo prohíbe (lección 5:
la evidencia del rojo debe poder separarse de la del verde).

**La reparación no es abandonar el rojo, es mover la frontera.** Un `==` entre un
derivado del árbol y una tabla humana solo se desincroniza en un árbol que tenga **una
mitad**. Así que **cada cambio de literal viaja con la adición al árbol que lo exige**,
y el rojo se demuestra **por guarda** (con su artefacto), no con un commit intermedio
roto:

1. **Negro nuevo de G-L** (`tests/` solo, árbol sin el escritor). Rojo **por ausencia de
   la marca**, y con su aserto de montaje para no colapsar con `ValueError` (N-3 es la
   prueba de que sin ese aserto el negro colapsa). Verde en el paso 6.
2. `tests/test_aventura_esquema.py` (rojo: módulo inexistente).
3. `src/dm_agent/esquemas/aventura.py` + reexports → pone verde 2.
4. `tests/test_aventura_gestor.py` (rojo).
5. **`escribir_meta_aventura_por_texto` en `GestorEstado` + las SEIS ediciones de §9 en
   el mismo diff** `[v5:B-1]`: su fila en `_ESCRITORES_SIN_EVENTO` (sitio 1), su nombre en
   `ESCRITORES_ESTADO_DE_CAMPAÑA` (sitio 2), `len == 6` (sitio 3), la fila del **blanco**
   `test_los_escalones_sin_log_no_decan_a_un_escritor_por_duplicado` (sitio 4) y la
   **derivación** del dict del **negro** de G-E1 (sitio 5, fórmula §9.1). Los sitios 4 y 5
   son el mismo literal y **no** son la misma edición: véase §9.0, que prohíbe el
   reemplazo global ciego. **Ese diff es verde completo: `54 passed`** (y `55 passed` con
   el negro de W0 ya montado). Sus **rojos demostrados** son **N-1** (sitio 1 sin el
   escritor) y **N-5** (escritor sin el sitio 1: `Left contains 1 more item`), ambos
   ejecutados y archivados; **F3-10** es el rojo de dejar el sitio 5 sin editar. Un `==`
   que se satisface en el árbol final y **falla** en los árboles intermedios no es
   decorativo: es exactamente el criterio de G-E1 sobre la fila de `meta.json` de R1-01
   (`:559-561`: «esta fila **la exige G-E1**… con `⊆` olvidar la fila sería invisible»).
6. El resto de `GestorEstado` (`texto_aventura_persistido`, `ruta_meta_aventura`,
   `cargar_aventura`, `listar_aventuras`, `aventuras_ilegibles`,
   **`estado_en_crudo_aventura`** `[v4:F3-7]`) → pone verdes 1 y 4. Verificado por los
   reviews 2 y 4: **los lectores públicos no entran en ningún universo derivado** (son
   lectura: no llaman a `_escribir_json_atomico`), inyectados
   como esqueletos → `54 passed`.
7. `tests/test_aventura_transicion.py` (rojo), con **T-16 y T-17 escritos antes** de
   implementar el paso 2b.
8. `GestorTransiciones`: `ESCRITOR_AVENTURA`, `guardar_aventura`,
   `cambiar_estado_aventura` → pone verde 7.
9. Docs (esquema, ADR-0009, ARQUITECTURA, gestor_estado, README de decisiones,
   comentario de `campaña.py`, BACKLOG) + gates de §16.

**Corte del diff y qué se puede verificar en cada commit `[v3:nuevo-3, v4:F2-4]`:** el
criterio de separabilidad **no** es «un commit con la suite roja», es **«cada rojo
existe como estado ejecutado y archivado, y ningún commit verde puede satisfacer una
guarda que aún no sabe de la adición»**. Los pasos 1, 2, 4 y 7 son `tests/` solo y sus
tests **fallan** por funcionalidad ausente (no por contrato de arquitectura roto); el
paso 5 es el diff de contrato y sale **verde completo** con sus dos rojos archivados
(N-1, N-5); los pasos 3, 6 y 8 son aditivos y verdes. La v3 añadía «los pasos 1-4 son
`tests/` solo **y verde**», que se contradice con su propia lista (pasos 2 y 4
etiquetados «rojo»): un fichero de tests que importa un módulo inexistente da error de
recolección, no verde. Retirado.

### 13.2 Regla de sonda

Toda sonda de refutación se monta **fuera del repo**. Ejecutado: una copia de
`src/`+`tests/` bajo `.scratch/…/probe/` produjo `2 failed, 52 passed` con
`Extra items in the right set: 'escribir_meta_aventura_por_texto'` **sin que hubiera
ninguna violación** — `SRC` (`:48`) y los walks de proyecto-completo (`:476`, `:524`,
`:566`, `:584`) vieron dos definiciones del escritor mientras
`_escritores_de_gestor_estado` (`:2576`, vía `_métodos_de_gestor_estado` `:1313` con
raíz explícita) veía la legítima. Una sonda dentro del repo **mide un árbol distinto
del que pretende proteger**, que es la lección 3 del encargo, y aquí la produjo la
herramienta de verificación, no el diseño.

---

## 14. Riesgos residuales

- **R-1 — Ningún mutador tiene llamador productivo.** `guardar_aventura` y
  `cambiar_estado_aventura` no son alcanzables desde el bucle ni desde una tool.
  Idéntico al §18 R-14 de R1-01 y documentado igual. El ticket **no** significa «el
  jugador puede elegir aventura»: eso es R1-03.
- **R-2 — `_ruta_del_pendiente` no tiene guarda que enumere sus ramas.** G-C2 solo
  inspecciona `_ruta_del_escritor`/`_escribir_por_texto`. Si alguien reclama el prefijo
  `aventuras` ahí (o en `GestorCombateNarrativo` con otra raíz), la reparación de
  aventuras se rompe **en silencio**. T-13 (re-fortalecido por F-9) es la única defensa
  real, y es un test, no una guarda. No se tapa: cerrarlo sería una guarda nueva sobre
  el conmutador, o sea reabrir R0-03.
- **R-3 — La contención es una lista de módulos, no una imposibilidad estructural.**
  `escribir_meta_aventura_por_texto` sigue llamable en directo, y lo que autoriza a los
  dos módulos es `allowlist_por_regla["GL"] = PERMITIDOS_GL` (`:701`) — no «el dueño no
  se marca» (**sí** se marca; verificado en §1.7). Si alguien redujera `PERMITIDOS_GL`,
  el árbol sería rojo; y G-L2 (`:2798`) es la guarda del permiso.
- **R-4 — La unicidad de `ACTIVA` se comprueba en lectura-antes-de-escritura** sin
  bloqueo de concurrencia (`docs/estado/gestor_estado.md:141`: un proceso por campaña).
  Dos procesos podrían activar dos aventuras. Coste del chequeo: O(n) con load de cada
  meta. Fuera del modelo de ejecución actual; se nombra, no se resuelve.
- **R-5 — `esquemas/__all__` no está asertado por ninguna guarda.** Olvidar el reexport
  no es rojo. Mitigación: E-9 (smoke). No se crea una guarda para `__all__`: sería un
  vocabulario sin `==` contra el árbol.
- **R-6 — El `mkdir` lateral sigue existiendo.** `crear_campaña_si_no_existe` sigue sin
  escribir `meta.json` ni `aventuras/`, y su retirada sigue siendo una **propuesta**
  sin ticket que la tenga aceptada (R1-01 §21 D-3). Un `aventuras/<aid>/` vacío
  aparece como ausente en `listar_aventuras` (no en `aventuras_ilegibles`: no hay
  fichero que entender), comportamiento elegido en §6.4 y asertado en G-6.
- **R-7 — El combate ya duplica «cuál está activo» y este ticket no lo repara.**
  `combates/activo.json` y `CombateNarrativo.estado` (`esquemas/combate.py:136`) ya son
  dos afirmaciones revisables a mano de la misma pregunta, y ya pueden desincronizarse
  (§1.14). R1-02 **no** abre ese hueco ni lo cierra; lo nombra para que ADR-0009 no
  herede un motivo inventado. Si alguien copia el patrón de `activo.json` para
  aventuras: allí el `estado` **sí** está cerrado por un ciclo, así que la duplicación
  sería comprobable y molesta.
- **R-8 — Un `write_text` directo desde una tool sigue sin regla.** Ejecutado: escribir
  `aventuras/<aid>/meta.json` a mano desde `herramientas/` produce **cero marcas** en
  las nueve reglas (`MARCAS: []`). R4 solo casa `ast.Name` de `PRIMITIVOS_ATOMICOS`.
  R1-02 no abre ni cierra este hueco (es anterior y afecta igual a fichas y
  `estado_partida.json`); lo enuncia porque la v1 apoyó un argumento de diseño en la
  afirmación contraria.
- **R-9 — La salida del bloqueo por meta ilegible no existe en este ticket.**
  `[v3:nuevo-2, v4:F2-1]` El paso 2b puede rechazar una activación porque el `peek` de
  una meta ilegible dice `"activa"` o no dice nada (`None`), y en ese caso su estado
  pretendido no puede descartarse. `aventuras_ilegibles` **la reporta**, pero en R1-02 no
  hay ninguna primitiva que la repare ni la retire: la salida de hoy es `rm` manual
  (que `AGENTS.md §16` condiciona a backup previo). La exención de `archivada` reduce
  este bloqueo a los casos en que realmente puede haber una `activa` escondida, pero no
  lo elimina. **Va a R1-03** como operación de biblioteca (archivar/limpiar una meta
  ilegible) o a R1-05 con el checkpoint; se enuncia en ADR-0009 para que no se decida en
  silencio.
- **R-10 — El universo de aventuras se recorre más de una vez** (listar, denunciar, y el
  `peek` del paso 2b vuelve a abrir cada fichero ilegible). `[v4:F2-1]` Son **lecturas
  del mismo universo**, no fuentes de verdad: todas derivan del mismo glob y del mismo
  fichero. El `peek` **no** se cachea en un campo ni en un índice, y esa es la prueba de
  que no es una segunda fuente. Se nombra porque es el punto por donde una
  implementación perezosa reintroduciría el bug que §6.4 cierra: cachea la denuncia o el
  `peek` en un campo y vuelves a violar A-6. Coste: O(n) con una lectura extra por meta
  ilegible, en una operación que ya es O(n).

---

## 15. Criterios de aceptación falsables

Cada criterio nombra su **rojo demostrable**: no vale si no hay una violación que lo
ponga rojo.

| id | criterio | rojo que lo demuestra |
|---|---|---|
| C-1 | **dos rojos separados**: (a) *modelo* — `Aventura.model_validate` sobre texto con `version_schema: 2` lanza y el mensaje contiene «migración»; (b) *lector* — `cargar_aventura` sobre ese fichero **lanza `ErrorEstadoInvalido`** con «migración» | (a) E-4; (b) G-5. La v1 pedía a un `None` un mensaje que la tolerancia tragaba; tras `[v3:nuevo-1]` el lector **sí** tiene mensaje porque la ilegibilidad es una excepción, no un `None` |
| C-2 | `id` == nombre del directorio, **distinguido de la ausencia por tipo de salida** | G-3: meta con `"id": "av-1"` en `aventuras/otra/` → `cargar_aventura(cid,"otra")` lanza `ErrorEstadoInvalido`; blanco espejo: la misma meta en `aventuras/av-1/` **sí** carga; y la ausencia devuelve `None` **sin** excepción. Las tres aserciones: con dos no se distinguen los dos casos |
| C-3 | El ciclo está cerrado: solo las **11** aristas legales son conmutables | las **25** ilegales quedan bloqueadas con los **mismos bytes**, cero eventos y cero pendiente (T-6), y el recuento de aristas legales se aserta explícitamente (E-7) |
| C-4 | No hay dos aventuras `activa` a la vez | T-7 |
| C-5 | Toda mutación del ciclo exige ≥1 evento | T-2 (`ValueError` de `_preparar`, `transicion.py:928-932`, cero escrituras) |
| C-6 | El ciclo no reescribe metadatos inmutables | T-8. Rojo real porque `model_copy(update=…)` **no revalida** (verificado en 2.12.3 y 2.13.4): sin derivar el candidato del modelo leído de disco, la deriva es observable en bytes |
| C-7 | El universo se deriva del FS: ni índice ni puntero | **`[v5:cierra el gap G-1 del cierre]`** El predicado es sobre **código ejecutable**, no sobre prosa: ningún literal de cadena del AST de `src/dm_agent` contiene `aventuras/indice.json` ni `aventuras/activo.json`, **y** G-6 aserta la ausencia de los dos ficheros en disco. Medido: la cadena **no** aparece como literal (AST: 0 de 5506 literales no-doc); las **tres** ocurrencias de `grep -rnIE` son **docstrings** (`estado/gestor.py:395`, `:438`, `estado/transicion.py:714`) que explican por qué esos ficheros **no** existen. Un grep que falla porque un comentario **niega** el índice es el mismo defecto de predicado que este ticket documentó como F2-1: el criterio no puede ejecutarse y dar lo que promete. Rojo demostrado y **reproducido**: sembrar `_ = "aventuras/activo.json"` en el cuerpo de `_rutas_meta_aventura` de una copia bajo `/tmp` → `1 failed` (el aserto de cordura del negro —5506 literales, `meta.json` presente— impide que sea decorativo, y el castigo del AST es sobre código, no sobre comentario) |
| C-8 | `Campaña` no gana el puntero, **anclado al modelo** | `VERSION_ESQUEMA_CAMPAÑA == 1` **y** `set(Campaña.model_fields) == {"id","nombre","creado_en","version_schema"}` **y** `"aventura_activa_id" not in Campaña.model_fields`; **y los tres tests de §1.18 pasan sin editarlos** (ejecutado: con el campo añadido fallan 3). El grep queda como nota con su restricción de redacción |
| C-9 | Ninguna vía sin evento escribe la meta de aventura | negro de §9 ejecutado: **1** marca GL sobre copia productiva con el escritor en su dueño, y `_auditar_arbol({"GL"}) == ∅` sobre el árbol real |
| C-10 | El escritor nuevo está nombrado en las tablas humanas | G-E1 y G-L verdes con `==` (no `⊆`) tras los **5 sitios / 6 ediciones** de §9. Rojos demostrables y archivados: **N-1** (sitio 1 sin escritor), **N-5** (escritor sin sitio 1) y **F3-10** (los dos dictados menos el del negro → `1 failed, 53 passed`); con **tres** ediciones el árbol da `1 failed, 53 passed` |
| C-11 | Recuperación con un conmutador nuevo | T-10, T-11 y T-12, que espejan tres casos ya existentes en el banco de transiciones de campaña |
| C-12 | La reparación busca **donde el pendiente dice** | T-13 en dos pasos: la `ruta_rel` se lee del `transicion_pendiente.json` **de disco** y se comprueba que apunta al fichero escrito y que su sha es la `huella` del propio pendiente. Rojo posible: si `_abrir` escribiera otro `ruta_rel`, el paso 1 lo delata |
| C-13 | Cero cambio observable en las cuatro campañas reales, **con observador** | (a) *por AST* — **`[v5:cierra el gap G-8]`** el predicado es `grep -c storage` (sin barra: el literal del banco es `tmp_path / "storage"`, `tests/test_aventura_esquema.py:353`), acotado a los tres bancos nuevos → **1**. Ejecutada tal como estaba escrita —`grep -c 'storage/'`— devolvía **0** en los tres ficheros, o sea el criterio contaba una cadena que no existe y su cifra `1` no era reproducible: el mismo defecto de palabra/predicado que G1 cerró en C-7 y G6 en C-14. Y se dice el límite: **(a) es un criterio de revisión, no un test** — sembrar un test que sí use `storage/campañas` como raíz pasa en verde y ningún test de la suite lo pone rojo (reproducido). Se retira por tanto la palabra «AST» de la fila: no hay negro que la sostenga. Lo que **sí** es falsable por test es C-15 (`grep -rnI "aventura\." src/dm_agent/herramientas/` → 0 hoy, **1** sembrando `herramientas/_sonda_aventura.py` con `"aventura.crear"`, reproducido) y la mitad (b); (b) *por comando, ejecutado en corrida* — el observador es **`.scratch/r1-02/refutaciones/C-13b-observador.sh`**: `0` idénticas / `1` distintas / `2` **no medido** / `3` argumento no reconocido, con las cuatro propiedades reproducidas (base truncada vía `ANTES_BASE` en `/tmp` → `1`; sin base → `2` y **no** crea el fichero; cualquier corrida deja `git status` en **0** líneas). La base vive en `storage/_backups/r1-02/` — ruta que `AGENTS.md §16` asigna a las copias de `storage/`, gitignorado. Un worktree **no** hereda `storage/`, así que el verde se monta sobre el repo principal (`REPO_PRINCIPAL`). `[v3:nuevo-4]` Y explícitamente: **`git status --porcelain` limpio NO cuenta como evidencia** — ni el observador lo usa ni lo ensucia |
| C-14 | Contrato R0-04 intacto | `python scripts/check_linea_base.py` verde **sin re-anclar** (verificado por el review sobre copia, con los literales cambiados y una def nova); **cero `# noqa`/`skip`/`xfail` introducidos polo diff**, e o predicado é executabe tal cal: `git diff 6df68f1..HEAD -- src/ tests/ \| grep -E "^\+" \| grep -cE "noqa\|xfail\|skip"` → **0**. `[v5:cierra el gap G-6 do cierre]` A redacción anterior anclaba a `git diff 6df68f1..HEAD \| grep -c noqa` → 0, e **executada daba 2**: as dúas coincidencias eran o **texto da propia SPEC** (a fila vella borrada e a nova, ambas conteñen a palabra `noqa`). É o mesmo defecto de predicado que G1 pechou en C-7 — un criterio que non pode executarse e dar o que promete — así que o predicado se acouta a `src/` e `tests/` (código executable) e á marxe dos ficheiros de documentación. Existe **1** `# noqa: F401` **preexistente** en `estado/transicion.py:55`, introducido en `9de9f36` (R0-03), e ese é xustamente o motivo de anclar ao diff en vez de ao reconto do árbol; cero aserciones de total de tests |
| C-15 | R1-02 no entrega tools | `grep -rnI "aventura\." src/dm_agent/herramientas/` → 0 hoy, y un `herramientas/aventura.py` con `"aventura.crear"` lo pondría rojo. (Se retiró la mitad de `CargadorSkills`: ningún paso del plan contempla skills, así que no tenía violación posible) |
| C-16 | Un negro colapsado no cuenta como refutación | El negro de §9 empieza con un aserto de montaje (`assert "escribir_meta_aventura_por_texto" in _definiciones_de_escritores(copia)`), así que un montaje roto es un `AssertionError` **sobre el montaje** y no un `ValueError` suelto; y el aserto de cordura de §9.1 impide que la derivación del negro se vuelva `assert True`. Rojo demostrado: **N-3** es exactamente el colapso que C-16 prohíbe |
| C-17 | Un rojo que no puede existir en ningún commit verde no es un rojo de TDD | Cada uno de los **5 sitios / 6 ediciones** tiene un árbol donde su ausencia es roja (**N-1** sitio 1, **N-5** sitio 1 ausente, **F3-10** sitio 5 sin derivar) **y** el árbol con las seis es verde (`54`/`55 passed`, medidos). Rojo demostrado del criterio: el orden de la v2, ejecutado, deja `2 failed, 53 passed` sin artefacto asignable |
| C-18 | El bloqueo por meta ilegible es **proporcional** y **decidible**, no perpetuo | T-16 (peek `None` y peek `"activa"` → `TransicionInterrumpida`, cero escrituras, dos casos) **y** T-17 (meta JSON válida que declara `archivada` pero rechazada por el esquema → activar la segunda **sí**, y la corrupta aparece en `aventuras_ilegibles`). Rojo demostrado: con el paso 2b de la v2, T-17 era rojo (bloqueo perpetuo); con el predicado de la v3, **T-17 no era ni escribible**. Y el filtro `Path != Path` del paso 2b: con `str != Path` el exclusor de la propia `aid` es un no-op |

---

## 16. Gates exactos del repo

Los del repo, no un subconjunto (`AGENTS.md §4`, `Makefile:10-25`, spec R1-01 §20):

```bash
conda activate rpg
pip install -e .[dev] && pytest          # AGENTS.md §4 (comando canónico)
ruff check .
ruff format --check .
mypy src/dm_agent
python scripts/check_perfil.py
python scripts/check_linea_base.py       # sin re-anclar
make check                                # lint + test + check-config + check-regresion
find storage/campañas -type f -exec sha256sum {} \;   # C-13(b): igual antes y después
```

`pyproject.toml` fija `filterwarnings = ["error"]` y `--strict-markers`: un
`DeprecationWarning` nuevo (p. ej. `datetime.utcnow()`) es un fallo; se usa
`_ahora_utc()` del módulo de esquema, como hace `esquemas/campaña.py`.

**Y una regla de verificación `[v3:nuevo-4]`: toda sonda de refutación se monta en
`/tmp`, nunca dentro del repo** (§13.2). `pytest` sobre una copia de `src/`+`tests/`
dentro del repo da rojos que no corresponden a ninguna violación.

---

## 17. Refutaciones ejecutadas durante el diseño

**Crudo archivado** en `.scratch/r1-02/refutaciones/`. Cada medición nombra cuántas
defs tenía el árbol (54 entregado; §13 añade una → 55).

| id | violación | guarda | salida **ejecutada** |
|---|---|---|---|
| **N-1** | fila en `_ESCRITORES_SIN_EVENTO` sin escritor en el árbol | G-E1 | `2 failed, 52 passed` `[v4:F2-3]` · `Extra items in the right set: 'escribir_meta_aventura_por_texto'` |
| **N-2** `[v4:F2-3]` | escritor + negro nuevo **sin reconciliar los literales humanos** (estado **intermedio**, no un commit válido) | G-E1 + G-L | `3 failed, 52 passed` sobre **55** defs. Sobre **54** defs (árbol sin el negro nuevo) da `3 failed, 51 passed`: las dos cifras son correctas en su árbol. La etiqueta de la v3 («escritor + los cinco literales») estaba mal: ese árbol reconciliado es **N-12** |
| **N-3** | negro de G-L en copia **sin** definir el escritor en el árbol | G-L | `ValueError: nadie define el escritor 'escribir_meta_aventura_por_texto': permiso huérfano (ver GB2)` (`:510`) → **COLAPSO**, no refutación |
| **N-4** | negro de G-L **con** el escritor en su dueño + llamada foránea | G-L | `1 passed` · marca exacta `("herramientas/_negro_aventura.py", "gestor.escribir_meta_aventura_por_texto")` y `_auditar_arbol({"GL"}) == ∅` |
| **N-5** | solo los **tres** literales de la v1 + escritor en `GestorEstado` | G-E1 (negro propio) | `1 failed, 53 passed` · `Left contains 1 more item: {'aventuras/<aventura_id>/meta.json': {…}}` — el rojo que ningún criterio de la v1 predecía |
| **N-6** | otra aventura con `estado:"activa"` en meta **ilegible**, y activar una segunda | A-6 / §7.2 2b | en la v2 esto **pasaba en verde**; cerrado por §6.4/§7.2 y asertado en T-16 |
| **N-7** `[v3:F1-1]` | la fórmula de reparación de la v2 («`dict(…)` menos la fila retirada») | G-E1 (negro propio) | `claves actuales 4 / claves 'menos la fila' 3 / ¿coinciden? False / ¿coinciden con global? True` → la fórmula de la v2 deja el test **permanentemente rojo**. Reparación ejecutada: derivación del global + `len(esperado) >= 3` → `2 passed`, y sigue roja ante ceguera |
| **N-8** `[v3:nuevo-4, v4:F2-5, v4:F3-3]` | sonda con una copia de `estado/gestor.py` **bajo `SRC`** y el árbol por lo demás correcto | walk del **auditor**, **no** G-E1 ni GB1 | **Rojos falsos de R4/GL** con `test_ge1_el_universo…` y `test_gb1…` **VERDES**. La v3 lo atribuía a G-E1 (mal: `:2576` lee el fichero único) y la v4 añadía GB1 y la cifra «8» (también mal: `test_gb1` usa el mismo lector de fichero único). El walk culpable es `_archivos` (`:118`) aplicado por `_auditar` (`:604`), más `_dueno_del_escritor` (`:491`). **Un rojo falso, y es la lección 3 del encargo producida por la propia verificación — dos veces, una por versión del documento** |
| **N-9** `[v3:nuevo-3]` | el orden TDD de la v2 (los cinco sitios en el paso 1-2, implementación en el 6) | contrato del plan | `2 failed, 53 passed` en el árbol intermedio, sin artefacto asignable → ningún commit verde posible entre los pasos 2 y 6. Base de §13.1 y C-17 |
| **N-10** `[v2:nuevo]` | otra aventura con meta ilegible **archivada**, y activar una segunda | §7.2 2b | en la v2 esto quedaba **bloqueado** (bloqueo perpetuo sin primitiva de salida). Reparado por §7.2 de la v4 con `estado_en_crudo_aventura` |
| **N-11** `[v4:F2-1]` | **decidibilidad del predicado del paso 2b** | §7.2 2b | con la API de la v3: vecinos = solo paths, `¿estado de x recuperable de los vecinos? False` → el predicado de la v3 **no era decidible**. Con `estado_en_crudo_aventura`, ejecutado sobre el mismo fichero: `archivada + version_schema=99` → `peek="archivada"` (no sospechosa); `archivada + campo extra` → `peek="archivada"` (no sospechosa); `activa + version_schema=99` → `peek="activa"` (sospechosa); `JSON roto` → `peek=None` (sospechosa). **Cuatro casos, cuatro resultados decididos** |
| **N-12** `[v4:F2-3, v4:F3-9, v5:B-1]` | árbol **reconciliado** de W2: escritor + los **seis** sitios/ediciones de §9 | G-E1 + G-L + el blanco del duplicado | **`54 passed`** sin el negro nuevo del ticket, **`55 passed`** con él (el negro añade una def). Queda **demostrado**, no predicho: la v3 afirmaba «54 passed» sin haberlo medido, y la v4 afirmaba ese verde con **cinco** ediciones cuando necesita **seis** (véase F3-10). Las dos cifras son el mismo verde en dos árboles, y el árbol de cada cifra va nombrado |

Refutaciones **ejecutadas por los spec-reviewers 2 y 3** y confirmadas por el
orquestador:

- esqueletos de `ESCRITOR_AVENTURA` + `guardar_aventura`/`cambiar_estado_aventura` + los
  **lectores públicos** (incluido `estado_en_crudo_aventura`, comprobado con las regex
  reales del árbol) → **`54 passed`**: ningún lector entra en ningún universo derivado,
  así que **no hay un sexto literal** (riesgo P-1 del encargo; es la afirmación que
  sostiene §9). El review 3 repitió la inyección con 6-8 esqueletos y obtuvo el mismo
  resultado.
- `check_linea_base.py` verde sobre copia con literales cambiados y def nueva, sin
  re-anclar; mecanismo leído (`diferencial.py:140-149`, `:173-186`; `registro.py:30-31`;
  `descubrimiento.py:21-27`): **no hay hash de cuerpo**.
- `model_copy(update=…)` **no revalida**, verificado en 2.12.3 y 2.13.4 (§6.1, C-6).
- aritmética `11 / 36 / 25` verificada de forma independiente.
- **los tres tests de §1.18 sí irían rojos**: `aventura_activa_id` en `Campaña` →
  `3 failed, 25 passed` (nombres de los tres en §1.18).
- `grep -rnIE "aventuras/(indice|activo)\.json" src/dm_agent` → 0;
  `grep -rnI "aventura\." src/dm_agent/herramientas/` → 0.

Distingo que este documento respeta: N-1…N-12 demuestran que **las guardas de R1-01
reaccionan al árbol de R1-02**, que la fórmula de reparación de la v2 era falsa, que el
predicado de bloqueo de la v3 **no era decidible** y que el de la v4 **sí lo está**
(N-11), y que el plan de la v2 no dejaba ningún commit verde. **No** afirman que los
tests de R1-02 nazcan rojos: eso es la fase de implementación (§13.1) y su evidencia se
producirá allí, con su artefacto por guarda.

---

## 18. Límites honestos de este documento

1. Especifica **R1-02 y solo R1-02**. No diseña la biblioteca de R1-03, salvo lo
   indispensable para no bloquearla (§0 frontera tools/primitivas, §5, R-7, R-9).
2. No toca `storage/`. Las cuatro campañas reales (§1.2, listing real) siguen sin
   `meta.json` y sin `aventuras/`, ilegibles a propósito.
3. Las decisiones de grafo §6.2 son **decisiones de ticket**, no hechos documentados
   (`ARQUITECTURA.md:131` no las fija). Van a ADR-0009 igual que el bloqueo de §7.2 y su
   exención única (`archivada`), para que un humano pueda rechazarlas sin reabrir el
   código. En particular: si se prefiere eximir también `completada` (que según §6.2
   tampoco alcanza `activa`), eso cambia una línea del paso 2b y T-17, no el diseño.
4. §5 resuelve una contradicción documental con evidencia y con **tres tests de R1-01
   como evidencia positiva** (§1.18, ejecutado). Si el orquestador la rechaza, el
   alcance cambia sustancialmente (reescritura de `meta.json`, guarda y negro propios,
   `scripts/migraciones/001_*.py`, bump a 2) y este documento debe **reescribirse**, no
   enmendarse.
5. No se toca el mecanismo de auditoría más allá de los **5 sitios / 6 ediciones** de §9
   que un `==` exige (cuatro de valor, uno para el **blanco** del duplicado, uno a
   derivación para el **negro** de G-E1) `[v5:B-1]`. Añadir una guarda sobre
   `_ruta_del_pendiente` (R-2) o sobre `write_text` (R-8) sería reabrir R0-03 con su
   propio ticket.
6. Este documento **no** fija recuentos de archivos no controlados: la v2 dijo «7
   untracked» y hoy son 8 porque el octavo es la propia spec. Un documento no enuncia
   un número que su propia existencia cambia.
7. Toda cifra de rojo nombra el árbol con el que se midió (54 o 55 defs), y toda cifra
   de verde también: el árbol reconciliado de W2 es **`54 passed`** sin el negro nuevo y
   **`55 passed`** con él (N-12). La v4 citaba `55` para «el paso 5» sin nombrar el árbol
   y sin haberlo medido con seis ediciones; F3-10 existe por eso. **Ninguna cifra de este
   documento se enuncia sin el árbol que la produjo.**
8. `[v3:nuevo-4, v4:F2-1]` Este documento declara un límite sobre **su propia
   verificación**: los tres bloqueantes de su trayectoria aparecieron **dentro de la
   reparación del bloqueante anterior**, no en el diseño original — F1-1 (la fórmula de
   reparación de F-1), y F2-1 (el predicado de bloqueo que se inventó para reparar
   N-6/R-9). Un arreglo de guarda **es** un cambio de guarda y hay que refutarlo como
   tal. A ello se suma N-8, un rojo falso producido por la propia herramienta de
   medición. Consecuencia operativa: **ningún rojo de sonda es una prueba hasta saber
   qué árbol midió**, y `git status` limpio no lo dice.
9. `[v4:F2-1]` El documento **no** afirma saber qué contenía un fichero podrido. Todo lo
   que afirma sobre metas ilegibles está en términos del `peek` pre-esquema del propio
   fichero (`None` = «no alcanza a decirlo»). Cualquier redacción posterior que hable de
   «lo que la meta era» en vez de «lo que la meta alcanza a decir» vuelve a meter el
   defecto de la v3 por la puerta.



---

## Apéndice A — Invariantes A-* con anclaje por tramo

El plan de implementación ancla cada fila de su tabla de cobertura a un tramo exacto de
§3. Este apéndice reproduce **byte a byte** cada uno de esos tramos bajo su propio
encabezado, de modo que el anclaje granular resuelva a una sección real del documento.
**No añade ni cambia ninguna afirmación**: mismo texto, nuevo anclaje.

### A-1 — `Aventura` versiona y el gate vive en el modelo

Tramo anclado: § "3. Invariantes" L1606-L1613 (reproducido abajo, byte a byte).

- **A-1 — `Aventura` versiona su formato y el gate vive en el modelo.**
  `VERSION_ESQUEMA_AVENTURA = 1`; un `version_schema` distinto de 1 aborta nombrando
  «migración». Es el mecanismo del ADR sobre gate de versión en el modelo.
  Consecuencia honesta:
  por el camino de **escritura** el gate es ruidoso (aborta); por el de **lectura** se
  **denuncia** (el error de estado inválido
  del gestor, nombrando «migración»), exactamente como el lector de campaña, y
  «ausente» sigue siendo una salida distinta y silenciosa.

### A-2 — `id` == nombre de directorio y nombre simple

Tramo anclado: § "3. Invariantes" L1619-L1621 (reproducido abajo, byte a byte).

- **A-2 — `id` == nombre del directorio, y `id` es un nombre simple.** Replica **I-1
  de R1-01** (`spec R1-01:176`: «por construcción al escribir… y por validación al
  leer») y el `_validar_id` de `esquemas/campaña.py:47-77`. **No** es ADR-0008 D-4.

### A-3 — ciclo cerrado, `ARCHIVADA` terminal

Tramo anclado: § "3. Invariantes" L1627-L1630 (reproducido abajo, byte a byte).

- **A-3 — Ciclo cerrado.** Un cambio de estado solo puede ser una arista de
  `TRANSICIONES_DE_AVENTURA` (§6.2). No hay parámetro «estado nuevo» que llegue de un
  `dict`, ni forma de escribir un `Aventura` en un estado que el ciclo no permita.
  `ARCHIVADA` es terminal.

### A-4 — un solo escritor, universo derivado

Tramo anclado: § "3. Invariantes" L1636-L1642 (reproducido abajo, byte a byte).

- **A-4 — Un solo escritor de `aventuras/<aid>/meta.json`, y su universo se deriva.**
  El escritor es único en el árbol; lo que lo contiene es
  `allowlist_por_regla["GL"] = PERMITIDOS_GL` (`:701`) más la derivación del dueño por
  AST. No es «el dueño no se marca a sí mismo»: **sí** se marca y el permiso lo borra
  (§1.7). Las tablas `_ESCRITORES_SIN_EVENTO` y `ESCRITORES_ESTADO_DE_CAMPAÑA` **no
  son la fuente de verdad**: son el inventario humano que G-E1 y G-L respectivamente
  obligan por `==` a casar con el árbol (§9).

### A-5 — `estado` es critico y solo se mueve con >=1 evento

Tramo anclado: § "3. Invariantes" L1648-L1651 (reproducido abajo, byte a byte).

- **A-5 — El estado de una aventura es estado crítico y solo se mueve con al menos un
  evento.** Su único escritor es el mutador del conmutador, que ejecuta el paso de
  preparación **antes** de cualquier escritura. La tabla de escalones sin log no gana
  entrada nueva: no hay escalón en el gestor que escriba aventuras.

### A-6 — una sola autoridad por dato

Tramo anclado: § "3. Invariantes" L1657-L1660 (reproducido abajo, byte a byte).

- **A-6 — Una sola autoridad por dato** (I-6 de R1-01, intacto). «¿Qué aventura está
  activa?» se **deriva** del `estado` en cada `aventuras/<aid>/meta.json`; no hay
  campo en `Campaña`, ni `aventuras/activo.json`, ni índice, ni tipo de retorno que
  lo cachee.

### A-7 — el universo es el sistema de ficheros

Tramo anclado: § "3. Invariantes" L1666-L1669 (reproducido abajo, byte a byte).

- **A-7 — El universo de aventuras es el sistema de ficheros.** No hay
  `aventuras/indice.json`. `listar_aventuras` es un glob de
  `aventuras/*/meta.json`. Un índice sería un inventario humano que se queda obsoleto
  en silencio — la lección que G-B1/G-E1 existen para cazar.

### A-8 — `meta.json` de campana no se toca

Tramo anclado: § "3. Invariantes" L1675-L1676 (reproducido abajo, byte a byte).

- **A-8 — `meta.json` de campaña no se toca:** ni esquema, ni bytes, ni
  `version_schema`, ni la prohibición de reescribirlo (`transicion.py:574-578`).

### A-9 — ningun token de ruta nuevo en la tabla del conmutador

Tramo anclado: § "3. Invariantes" L1682-L1687 (reproducido abajo, byte a byte).

- **A-9 — Ningún token de ruta nuevo entra en la tabla del conmutador.**
  `ESCRITOR_AVENTURA = "aventuras"` es **informativo** y vive fuera de
  `ESCRITORES_ESTADO`/`ESCRITORES_AUTORIZADOS`. Verificado por el review: declararlo
  fuera de las dos tablas, y también `guardar_aventura`/`cambiar_estado_aventura` y
  los cuatro lectores públicos como esqueletos → **`54 passed`** (ninguna guarda
  reacciona, que es exactamente el criterio de que el diseño es el correcto).

### A-10 — contrato R0-04 no se debilita

Tramo anclado: § "3. Invariantes" L1693-L1699 (reproducido abajo, byte a byte).

- **A-10 — El contrato R0-04 no se debilita.** Ninguna aserción existente baja
  métricas; cero supresiones de lint, cero marcas de omisión, cero warnings, cero
  subprocesos nuevos, la configuración de pytest queda intacta y ningún total de tests
  queda asertado. Los literales que cambian son los que un aserto de igualdad **exige**
  cambiar, y son **5 sitios / 6 ediciones**: **cuatro** cambian de valor mientras **dos**
  son cambios de forma (uno en el blanco de guarda y otro en el negro, véase §9.0).
  Ninguno cambia de **fuerza**.

### A-11 — garantias honestas (peek y bloqueo proporcional)

Tramo anclado: § "3. Invariantes" L1705-L1716 (reproducido abajo, byte a byte).

- **A-11 — Garantías honestas.** Se promete: coherencia ante excepción entre pasos;
  interrupción dura entre pasos con reparación por un conmutador nuevo; ciclo cerrado;
  cero dobles aventuras activas en una campaña **incluso cuando la otra activa se
  esconde tras un fichero ilegible** (un peek distinto de archivada **bloquea**); y que
  **ninguna meta ilegible que el propio fichero declara archivada bloquea el ciclo**. La
  garantía se enuncia en términos de lo que el
  **fichero alcanza a decir**, no de lo que «era»: el sistema no puede saber qué contenía
  un fichero podrido, y prometer lo contrario sería una garantía falsa. No se promete:
  elección de aventura por
  `docs/estado/gestor_estado.md:141`), migración de las cuatro campañas reales
  (R1-06), operación de reparación de una meta podrida (R1-03/R1-05), ni que
  `Aventura` contenga el guión (R2).
