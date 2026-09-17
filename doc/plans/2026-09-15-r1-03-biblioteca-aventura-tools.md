# R1-03 — La biblioteca de aventuras como capa invocable (`aventura.*`): plan de implementación

> **REQUIRED SUB-SKILL:** Use the subagent-driven-development skill to implement this plan task-by-task.
> Cada wave que modifica código de producto se despacha al subagente `implementer` (AGENTS.md,
> «Política de delegación de implementación»). El orquestador no implementa una wave salvo
> bloqueo explícito del `implementer` o corrección mínima tras un finding reproducido.

**Goal:** Exponer las cinco tools `aventura.crear/listar/seleccionar/pausar/archivar` como capa invocable por el LLM sobre las primitivas que R1-02 ya entrega, sin añadir ningún escritor de `aventuras/*/meta.json`, sin ningún campo nuevo en `Campaña` y sin ninguna UX de arranque.

**Architecture:** `herramientas/aventura.py` aporta las cinco tools y su base de familia (gate de campaña, traducción de excepciones, `disponible_aventura` estático). `nucleo/mutaciones.py` aporta `MutadorAventura` y la excepción `SinConmutadorDeTransicion`: la **vía única de mutación** es el conmutador `GestorTransiciones` — este adaptador es el único del repo que **no** tiene camino directo, porque el escritor crudo `escribir_meta_aventura_por_texto` está fuera de `AUTORIZADOS_A_ESCRIBIR` para `herramientas/**`. `esquemas/aventura.py` aporta los dos constructores de evento puros. `nucleo/bucle.py` cablea la familia en `_crear_registro` con **el mismo objeto** `transiciones` que el bucle ya usa para `reparar`. `nucleo/seleccion_tools.py` añade el conjunto, el vocabulario y la rama acumulativa.

**Tech Stack:** Python 3.11, pydantic v2, pytest, ruff, mypy. Sin dependencias nuevas (`AGENTS.md §12`).

**Spec:** doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md

(v4: `APPROVED FOR IMPLEMENTATION`, 0 BLOCKING en su ronda 4)

**Verification:** `conda activate rpg && pip install -e .[dev] && pytest && ruff check . && ruff format --check . && mypy src/dm_agent && python scripts/check_perfil.py && python scripts/check_linea_base.py && make check`

**Ticket:** R1-03

**Línea base medida:** `pytest -q` sobre `5b57df1` → **`1840 passed`**; `pytest tests/test_aventura_transicion.py -q` → **`82 passed`**; `python scripts/check_linea_base.py` → **rc=0**.

> **Errata (W7, el texto de arriba decia «la base del rango» sin nombrar el commit, y eso no es
> operacional).** El commit es `5b57df1`, y es tambien la base **del diff** para C-2/C-5/C-9/C-13.
> Dos precisiones medidas, porque el plan describia un mecanismo que este repo no tiene:
>
> - El contrato de regresion **no** guarda un `anchor_commit` ni compara el recuento total contra
>   HEAD. Su fichero es `tests/_regreso/linea_base.jsonl` (**1571** entradas) y su verificador es
>   `scripts/check_linea_base.py`; compara **identidades de test** y sus conteos estructurales
>   (`n_comprobaciones`, `n_aserciones`, `n_raises`, `n_llamadas_helper`, `n_parametros`) mas las
>   condiciones de ausencia/parseo/duplicados/direccion I-6/guardas/cableado/I-3/silencio/sombra.
>   No existe `scripts/linea_base.py` ni `.regresion-baseline.json`: quien los nombre en un mensaje
>   de commit esta describiendo un comando inexistente (errata del mensaje `cc24539`, archivada en
>   `.scratch/r1-03/wave-7/nota-errata-cc24539.md`).
>   **Nadie re-ancla nada para cerrar R1-03**: el fichero esta byte a byte igual en los siete
>   commits del rango y el checker esta verde porque el contrato no pide lo que el plan creia pedir.
> - Por eso el `1840` de la primera linea y el `1571` del ancla **no son la misma cifra ni deben
>   confundirse**: el primero es `pytest -q` (tests **ejecutados**), el segundo entradas del
>   contrato (tests **contratados**, con criterios de coleccion distintos). Ninguno de los dos es
>   `1863` ni `1854`.

---

## Reglas de ejecución de este plan (no negociables)

Salen de las erratas v1-v4 de la SPEC (§18) y de AGENTS.md §4/§4.1. Un implementador que las ignore reproduce el bloqueante F-1/F-1′/F-B de la trayectoria de revisión.

1. **Decisión de integración aplicada (SPEC §13.1, elección registrada):** patrón **R1-02**.
   Cada wave termina con la suite **completa** verde. Los RED se **ejecutan y archivan antes**
   de escribir la implementación, y **ningún commit del plan es deliberadamente rojo**. Un
   rojo que no puede existir en ningún commit verde no es un rojo de TDD (C-17); por eso el
   paso `1a/1b/1c` de la SPEC no es un commit: es el paso de *escribir y archivar* los tres
   bancos, y su verde llega en la wave que añade la capa que cada banco invoca.
2. **Archivos de evidencia (obligatorios, fuera del árbol tracked).** Directorio de trabajo:
   `.scratch/r1-03/wave-N/`. Se archivan, con salida **literal** pegada:
   - `red-<T-A-id>.txt` — el comando y el rojo de cada caso antes de implementarlo;
   - `verde-<T-A-id>.txt` — el mismo comando tras la wave;
   - `c2-ast-src.txt`, `c8-storage-sha256-{antes,despues}.txt`, `c9-diff-supresion.txt`;
   - `g-m-experimentos.txt` — los dos experimentos de SPEC §9.1;
   - `linea-base.txt` — salida de `python scripts/check_linea_base.py` (debe seguir siendo rc=0).
   Estos ficheros son la evidencia de SPEC §17: la SPEC **no** ejecutó C-2, C-8 y C-9; los
   nombra y **los asigna a este plan**. Un green sin su archivo no cierra la tarea.
3. **Ninguna sonda dentro del repo.** Toda copia de `src/`+`tests/` para refutar va bajo
   `/tmp` (`git archive HEAD | tar x -C /tmp/c`). Causa verificada en R1-02 (N-8, su §13.2):
   `SRC` (`tests/test_auditoria_rutas_mutacion.py:48`) y los walks `rglob("*.py")` ven dos
   definiciones del mismo escritor y producen rojos sin violación; y en este ticket además
   `tests/test_auditoria_supresion.py:44-47` audita **el árbol real**, así que un
   `subprocess.run` dentro del repo lo pone rojo sin violación alguna (SPEC §9.4).
   `git status --porcelain` limpio **no** prueba que el árbol esté limpio: `storage/` y
   `.scratch/` están gitignorados (SPEC §1.8).
4. **Prohibido en código de tests:** `pytest.mark.parametrize` para fingir variantes, `xfail`,
   `skip`, `importorskip`, `# noqa`, `subprocess.*`, `warnings.*` (SPEC §11 guarda del banco,
   SPEC §9.4, AGENTS.md §15). Y prohibido lanzar `dm-agent` como subproceso para probar el
   cableado: la verificación de T-A-14 es por **importación con `http_client` inyectado**.
5. **Cada negro abre con aserto de montaje** (C-12 heredado de C-16). Un negro que colapsa a
   `assert True` no cuenta como refutación.
6. **Los asertos de bytes usan el texto del dueño:** `texto_aventura_persistido`
   (`estado/gestor.py:112`), **no** `model_dump_json()` — la huella del pendiente y el disco se
   comparan byte a byte. El predicado de «cero escrituras» es sobre bytes idénticos +
   `transicion_pendiente.json` **no existe** + `eventos.jsonl` no gana líneas; nunca sobre el
   texto de un mensaje (los mensajes los cambia un refactor).
7. **Límites duros de alcance (SPEC §0.3, §8).** Prohibido: cualquier campo nuevo en
   `Campaña` (`aventura_activa_id`, índice, `aventuras/activo.json`, `aventuras/indice.json`,
   caché) — por tanto **cero** bump de `VERSION_ESQUEMA_CAMPAÑA`, **cero**
   `scripts/migraciones/`, **cero** toque de `storage/`; ninguna primitiva de
   reparación/limpieza de una meta ilegible (va a **R1-05**); ninguna UX/CLI/menú de
   selección al arrancar (R1-04/R9); ninguna autoría de aventura ni `guion*` (R5); ninguna
   llamada nueva a un LLM; **ninguna** skill ni fichero bajo `skills/` (C-13); ningún bloqueo
   de concurrencia; **cero** `_directo_aventura`; **cero** ediciones en
   `tests/test_auditoria_rutas_mutacion.py` y en `tests/test_auditoria_supresion.py`.
8. **I-A-8 es una condición de parada, no una incomodidad.** Si la implementación llegara a
   necesitar una entrada en `_ESCRITORES_SIN_EVENTO`, `ESCRITORES_ESTADO_DE_CAMPAÑA` o
   cualquier tabla humana de `tests/test_auditoria_rutas_mutacion.py`, **el diseño está mal**:
   hay que reabrir la SPEC, no ampliar la tabla. Lo mismo si `check_linea_base.py` exigiera
   re-anclar.
9. **`transiciones` es efectivamente obligatorio y la firma lo deja opcional** (SPEC §5.3,
   §5.4). `crear_tools_aventura(..., transiciones=None)` casa con
   `REGISTROS_DE_EVENTOS_OBLIGATORIOS` (`test_auditoria_rutas_mutacion.py:151-154`, que mira
   defaults de `registro_eventos`, no de `transiciones`: R8 en `:410-426`); el rojo de «no hay
   conmutador» lo da `MutadorAventura._gate_conmutador`, no la firma. En el paso en que las
   cinco tools entran al árbol, `crear_tools_aventura` **y** `_ToolAventuraBase.__init__` ya
   aceptan `transiciones`; lo que añade la Wave 4 es el cableado de `bucle.py`.
10. **`datos` de los eventos va como `str`, no como enum** (SPEC §6). El defecto que evita está
    documentado en `estado/transicion.py:761-779`: `StrEnum` hace `'activa' == ACTIVA` `True`
    pero `is` `False`, y con la enum el paso 2b no corría y el disco llegó a tener **dos**
    metas `activa`.

## Mapa de waves

| wave | contenido | casos T-A que verdea | rojo archivado | punto exacto de vuelta al verde |
|---|---|---|---|---|
| **W1** | constructores de evento en `esquemas/aventura.py` + reexports | T-A-11, T-A-20 | `tests/test_aventura_eventos.py` (`ImportError` de dos **nombres**, módulo ya existe) | final de Tarea 2, paso 5 — suite completa verde; **commit W1** |
| **W2** | `MutadorAventura` + `SinConmutadorDeTransicion` en `nucleo/mutaciones.py` | T-A-1b, T-A-2, T-A-3, T-A-4 | `tests/test_aventura_mutador.py` (`ImportError` del nombre `MutadorAventura`) | final de Tarea 3, paso 5 — suite completa verde; **commit W2** |
| **W3** | `herramientas/aventura.py`: las cinco tools, gate de campaña, traducción, `disponible_aventura`; docstring de `herramientas/__init__.py` | T-A-1a, T-A-5, T-A-6, T-A-7, T-A-12, T-A-13, T-A-15, T-A-16, T-A-17, T-A-18, T-A-19 | `tests/test_aventura_tools.py` (`ModuleNotFoundError: dm_agent.herramientas.aventura`) | final de Tarea 4, paso 7 — suite completa verde; **commit W3** |
| **W4** | cableado en `nucleo/bucle.py` (`_crear_registro`) | T-A-14 | rojo archivado de T-A-14 (bucle sin cablear) sobre copia en `/tmp` | final de Tarea 5, paso 4 — suite completa verde; **commit W4** |
| **W5** | exposición por turno en `nucleo/seleccion_tools.py` | T-A-8, T-A-9, T-A-10 | rojo archivado de los tres sobre copia en `/tmp` | final de Tarea 6, paso 5 — suite completa verde; **commit W5** |
| **W6** | comentario de `esquemas/campaña.py` + experimentos G-M | ninguno (guardas sin rojo inicial) | los dos experimentos de SPEC §9.1 | final de Tarea 7, paso 5 — suite completa verde; **commit W6** |
| **W7** | documentación normativa, ADR-0009 (D-3, D-5, D-9), `PLAN_FASES`, `BACKLOG` + gates | ninguno | C-2 / C-8 / C-9 archivados | final de Tarea 8, paso 7 — gates completos; **commit W7** |

**Siete waves, ocho tareas, veintiún casos T-A, cero commits rojos.** La diferencia con el
orden de la SPEC §13.1 es solo de **empaquetado de commits**, no de secuencia: la SPEC
enumera 1a→8 como pasos TDD y declara que el primer HEAD verde sería el del paso 7; este plan
aplica la decisión humana registrada (patrón R1-02) re-ordenando los pasos para que **cada
wave sea autosuficiente y verde**, que es lo que hace falta para delegar cada una a un
`implementer`:

- `esquemas/aventura.py` (paso 3) se adelanta a `nucleo/mutaciones.py` (paso 2): el banco de
  eventos **no** depende del mutador, y así su rojo y su verde viven en la misma wave.
- El paso 7 de la SPEC (`disponible_aventura`) entra en **W3** con las tools, no después:
  T-A-13 y T-A-15 no tienen rojo inicial (T-A-15 **ya se satisface en el árbol de partida**:
  `Campaña` tiene los cuatro campos y `VERSION_ESQUEMA_CAMPAÑA == 1`), así que no son un rojo
  de TDD y no se venden como tal — tienen violación posible, que es lo que exige C-15/C-17.
- Los pasos 5 (router) y 6 (cableado) **invierten su orden**: el cableado de `bucle.py` no
  necesita el vocabulario, y así W4 y W5 son cada una un commit verde con su propio rojo
  archivado. Si se hicieran al revés, T-A-8/9/10 verdeal sin que exista el registro y T-A-14
  quedaría huérfano.

---

## Wave 1 — los dos constructores de evento (vocabulario cerrado)

Solo: Task 2 escribe el banco; Task 3 lo satisface. Ninguna otra capa se toca.

### Task 1: Banco `tests/test_aventura_eventos.py` (RED, archivado)

**TDD scenario:** New feature — el rojo se escribe y se archiva antes del código.

**Spec:** doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md § "11. Plan de tests" L1139-L1139, § "6. Eventos: un solo constructor, vocabulario cerrado" L797-L797, § "14. Criterios de aceptación falsables" L1468-L1468

**Files:**
- Create: `tests/test_aventura_eventos.py`
- Test: `tests/test_aventura_eventos.py`

**Tests:**
- `pytest -q tests/test_aventura_eventos.py`
- via: tests/test_aventura_eventos.py


- [ ] **Step 1: Escribir T-A-11 y T-A-20**

  Dos casos, sin `parametrize`, con imports a nivel de módulo:

  - **T-A-11** — vocabulario de tipos **por derivación**: el conjunto de tipos `aventura_*`
    que producen los dos constructores es **exactamente** `{TIPO_EVENTO_AVENTURA_CREADA,
    TIPO_EVENTO_AVENTURA_ESTADO_CAMBIADO}`; y
    `evento_aventura_estado_cambiado("activa","pausada").datos == {"desde":"activa","hacia":"pausada"}`
    **exactamente** (comparación por `==` de diccionario, no por «contiene»).
  - **T-A-20** — el `id` del evento es **pasable y por tanto memorable**: con `id="ev-1"` los
    dos constructores devuelven un `Evento` con `id == "ev-1"` (es el parámetro que necesita la
    reparación por dedupe, `registro_eventos.contiene_id`, `estado/eventos.py:62-69`); **dos
    llamadas sin `id=` dan ids distintos**; y blanco espejo obligatorio: sin pasar `id` el `id`
    sigue viniendo de `crear_evento` (`esquemas/evento.py:43-45`, `uuid4().hex`).
    El **único negro con dientes** es «`id=` ignorado» (que el constructor descarte el `id`
    recibido o se lo trague un `**kwargs`). No se escribe ningún experimento sobre `reparar`:
    T-A-20 no invoca `reparar`, y el dedupe de `reparar` ya está asertado por R1-02 (SPEC §14
    C-4 lo registra como guarda heredada).

- [ ] **Step 2: Ejecutar y archivar el rojo**

  Run: `python -m pytest tests/test_aventura_eventos.py -q`
  Expected: FAIL — `ImportError`: los dos constructores/constantes no existen en un módulo (`esquemas/aventura.py`) que **sí** existe. Es un rojo de **nombre ausente**, no de colección entera: exactamente lo que SPEC §11.0 pide.
  Archivo obligatorio: `.scratch/r1-03/wave-1/red-t-a-11.txt` y `red-t-a-20.txt` con el comando y la salida literal.

- [ ] **Step 3: No commitear todavía**

  La SPEC §17 prohíbe el commit rojo y la regla 1 de este plan también. El commit es el de la Tarea 3.

### Task 2: `esquemas/aventura.py` — constantes y constructores puros

**TDD scenario:** New feature — implementación mínima para poner W1 verde.

**Spec:** doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md § "3. Invariantes" L497-L497, § "6. Eventos: un solo constructor, vocabulario cerrado" L797-L797, § "13. Archivos candidatos y orden TDD" L1307-L1307, § "8. Lo que **no** cambia" L1001-L1001, § "14. Criterios de aceptación falsables" L1468-L1468

**Files:**
- Modify: `src/dm_agent/esquemas/aventura.py`
- Modify: `src/dm_agent/esquemas/__init__.py`
**Tests:**
- none: documentacion y ADR

- [ ] **Step 1: Añadir las dos constantes y los dos constructores**

  En `esquemas/aventura.py`, junto a `TRANSICIONES_DE_AVENTURA` y `es_transicion_legal`:

  ```python
  TIPO_EVENTO_AVENTURA_CREADA = "aventura_creada"
  TIPO_EVENTO_AVENTURA_ESTADO_CAMBIADO = "aventura_estado_cambiado"

  def evento_aventura_creada(nombre, estado, *, id=None, tool=None) -> Evento: ...
  def evento_aventura_estado_cambiado(desde, hacia, *, id=None, tool=None) -> Evento: ...
  ```

  Restricciones (SPEC §6, todas con test): `datos` de `aventura_creada` == **exactamente**
  `{"nombre","estado"}`; el de `evento_aventura_estado_cambiado` == **exactamente**
  `{"desde","hacia"}`; `actor="dm"` **fijo y no parametrizable**; `objetivo=<aventura_id>`
  (es **el único sitio** donde el `id` de la aventura aparece en el evento, porque `datos`
  está cerrado); `tool=` propagado desde el principio; valores de `datos` como `str`
  (regla 10). Construcción vía `crear_evento` de `esquemas/evento.py`.

- [ ] **Step 2: No crear un módulo nuevo en ningún sitio**

  Prohibido crear `estado/aventura_eventos.py`, `herramientas/*_eventos.py` o un módulo de
  eventos. Motivo medido (SPEC §6): `grep -rn "crear_evento" src/dm_agent/estado/` da **0**
  y el docstring de `cambiar_estado_aventura` (`transicion.py:726-733`, frase en `:732`)
  enuncia que «inventarlos aquí sería una segunda fábrica de hechos». `esquemas/` es la capa
  que `estado/`, `nucleo/` y `herramientas/` importan sin ciclo.

- [ ] **Step 3: Reexports y docstring de `esquemas/__init__.py`**

  Añadir los cuatro nombres a la importación y a `__all__`, y actualizar el docstring (`:7`):
  dice «las de aventura en R1-03» → pasa a registrarlas como entregadas.

- [ ] **Step 4: Ejecutar y confirmar el verde**

  Run: `python -m pytest tests/test_aventura_eventos.py -q`
  Expected: PASS (`2 passed`). Archivo: `.scratch/r1-03/wave-1/verde-t-a-11.txt`, `verde-t-a-20.txt`.

- [ ] **Step 5: Verde de la wave — suite completa**

  Run: `python -m pytest -q`
  Expected: **`1842 passed`** (1840 de la línea base + los 2 nuevos). Cualquier otra cifra: la
  sonda está midiendo otro árbol. **Punto de vuelta al verde de W1.**

- [ ] **Step 6: Lint, formato y tipos de los ficheros de la tarea**

  Run: `ruff format src/dm_agent/esquemas/aventura.py src/dm_agent/esquemas/__init__.py tests/test_aventura_eventos.py && ruff check src/dm_agent/esquemas/aventura.py src/dm_agent/esquemas/__init__.py tests/test_aventura_eventos.py && mypy src/dm_agent/esquemas`
  Expected: sin diff tras re-ejecutar; 0 ofensas; mypy sin issues.

- [ ] **Step 7: Commit**

  ```bash
  git add src/dm_agent/esquemas/aventura.py src/dm_agent/esquemas/__init__.py tests/test_aventura_eventos.py
  git commit -m "feat: constructores del evento de aventura con vocabulario cerrado

  Dos constantes de tipo y dos constructores puros junto a la tabla de aristas,
  unicos sitios del repo que construyen un evento de aventura. datos queda
  exactamente en nombre+estado y desde+hacia, actor fijo, objetivo el id de la
  aventura y valores como str.

  Refs: #R1-03"
  ```

---

## Wave 2 — la vía única de mutación: `MutadorAventura`

Solo: Task 3 escribe el banco; Task 4 lo satisface. No se toca `herramientas/` ni `bucle.py`.

### Task 3: Banco `tests/test_aventura_mutador.py` (RED, archivado)

**TDD scenario:** New feature — el rojo se escribe y se archiva antes del código.

**Spec:** doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md § "5.1 `MutadorAventura` — el adaptador, y por qué no tiene camino directo" L552-L552, § "5.4 Dónde viven el gate, el conmutador y el helper de campaña" L743-L743, § "9.3 El gate nuevo y su rojo" L1065-L1065, § "11. Plan de tests" L1139-L1139, § "14. Criterios de aceptación falsables" L1468-L1468

**Files:**
- Create: `tests/test_aventura_mutador.py`
- Test: `tests/test_aventura_mutador.py`

**Tests:**
- `pytest -q tests/test_aventura_mutador.py`
- via: tests/test_aventura_mutador.py


- [ ] **Step 1: Escribir T-A-1b, T-A-2, T-A-3, T-A-4**

  Montaje común (SPEC §11.0): el banco monta el conmutador de verdad con
  `transiciones_de_bucle(gestor, registro_eventos)` (`mutaciones.py:587`) — **sin**
  `importorskip`, **sin** fixtures condicionales, imports a nivel de módulo.

  - **T-A-1b** — `MutadorAventura(gestor, registro_eventos)` sin conmutador: `.aventura(...)`
    y `.crear(...)` **lanzan** `SinConmutadorDeTransicion` y no tocan disco.
  - **T-A-2** — `MutadorAventura(gestor, registro_eventos, transiciones=None)` explícito
    **con** `registro_eventos` presente: el gate heredado de la base (`_gate_log`,
    `mutaciones.py:227-242`, check en `:240-242`, que solo mira `registro_eventos`) **no**
    corta y el nuevo de la aventura **sí**. Este caso es el que distingue el gate nuevo del
    heredado; si el diseño fuera «el gate de la base basta», T-A-2 es rojo por no lanzar.
  - **T-A-3** — forma de `aventura()`: **no** acepta un `Aventura` del llamador (`inspect` de
    la firma + `TypeError` al pasar uno). Espejo de `cambiar_estado_aventura` / ADR-0009 D-1.
  - **T-A-4** — `not hasattr(AdaptadorTransicion, "_directo_aventura")`.

- [ ] **Step 2: Ejecutar y archivar el rojo**

  Run: `python -m pytest tests/test_aventura_mutador.py -q`
  Expected: FAIL — `ImportError` del **nombre** `MutadorAventura` desde `dm_agent.nucleo.mutaciones`, módulo que ya existe. Rojo asignable a un caso, no fallo de colección.
  Archivos: `.scratch/r1-03/wave-2/red-t-a-1b.txt` … `red-t-a-4.txt` (comando + salida literal).

- [ ] **Step 3: No commitear todavía**

  El commit es el de la Tarea 4.

### Task 4: `nucleo/mutaciones.py` — la excepción y el adaptador

**TDD scenario:** New feature — implementación mínima para poner W2 verde.

**Spec:** doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md § "3. Invariantes" L497-L497, § "5.1 `MutadorAventura` — el adaptador, y por qué no tiene camino directo" L552-L552, § "5.4 Dónde viven el gate, el conmutador y el helper de campaña" L743-L743, § "13. Archivos candidatos y orden TDD" L1307-L1307, § "14. Criterios de aceptación falsables" L1468-L1468, § "9.3 El gate nuevo y su rojo" L1065-L1065, § "8. Lo que **no** cambia" L1001-L1001

**Files:**
- Modify: `src/dm_agent/nucleo/mutaciones.py`
**Tests:**
- none: documentacion y ADR

Ningún `**Spec:**` escrito dentro de un body es un ancla: el checker lee **solo el primero**
de cada task, así que las referencias a secciones de la SPEC en la prosa de un paso se nombran
como «SPEC §9.4», nunca con el patrón `**§ "…" L…-L…`` (si no, se leen como anclas y producen
falsos positivos). Lo mismo rige para la SPEC: los recuentos de este plan están medidos contra
el texto aprobado; si se renumera, se re-miden.

- [ ] **Step 1: Definir `SinConmutadorDeTransicion` en `nucleo/mutaciones.py`**

  **Junto a `SinRegistroDeEventos` (`mutaciones.py:97`)**, del que es hermana exacta: las dos
  son subtipo de `TransicionInterrumpida` (que vive en `estado/transicion.py:223`). Verificado
  sin ciclo de import: `mutaciones.py` ya importa `TransicionInterrumpida` desde
  `estado/transicion.py`. **No** va en `estado/transicion.py` (SPEC §5.1 corrige a la v1, que
  lo situaba mal).

- [ ] **Step 2: `MutadorAventura(AdaptadorTransicion)` con gate propio y sin camino directo**

  ```python
  def aventura(self, campaña_id, aventura_id, estado_nuevo, eventos, *, tool=None) -> Aventura: ...
  def crear(self, aventura, eventos, *, tool=None) -> Aventura: ...
  def registrar(self, campaña_id, evento) -> None: ...
  ```

  `_gate_conmutador()` lanza `SinConmutadorDeTransicion` si `self.transiciones is None`; es
  **adicional** al heredado (el de la base mira `registro_eventos`, el de la aventura mira
  `transiciones`) y se comprueba en el adaptador, que es el único sitio que **todas** las
  rutas de la familia atraviesan. **Cero `_directo_aventura`**: implementarlo obligaría a
  llamar al escritor sin evento desde `nucleo/`, que no está en `AUTORIZADOS_A_ESCRIBIR`
  (`test_auditoria_rutas_mutacion.py:142`).

- [ ] **Step 3: No tocar nada más**

  `AdaptadorTransicion`, `MutadorFicha`, `MutadorCombate`, `MutadorEntidad`,
  `SinRegistroDeEventos` y `transiciones_de_bucle` quedan **byte a byte** iguales (SPEC §8).
  Prohibido tocar `_preparar`, `_validar`, `_abrir`, `_commit`, `reparar`.

- [ ] **Step 4: Ejecutar y confirmar el verde del banco**

  Run: `python -m pytest tests/test_aventura_mutador.py -q`
  Expected: PASS (`4 passed`). Archivos: `verde-t-a-1b.txt` … `verde-t-a-4.txt`.

- [ ] **Step 5: Verde de la wave — suite completa**

  Run: `python -m pytest -q`
  Expected: **`1846 passed`**. **Punto de vuelta al verde de W2.**

- [ ] **Step 6: Lint, formato y tipos**

  Run: `ruff format src/dm_agent/nucleo/mutaciones.py tests/test_aventura_mutador.py && ruff check src/dm_agent/nucleo/mutaciones.py tests/test_aventura_mutador.py && mypy src/dm_agent/nucleo`
  Expected: sin diff, 0 ofensas, mypy sin issues.

- [ ] **Step 7: Commit**

  ```bash
  git add src/dm_agent/nucleo/mutaciones.py tests/test_aventura_mutador.py
  git commit -m "feat: MutadorAventura con gate de conmutador y sin camino directo

  Unica via de mutacion de la aventura: el conmutador. SinConmutadorDeTransicion
  nace junto a SinRegistroDeEventos, su hermana exacta, y el gate es adicional al
  heredado porque una tool puede tener registro de eventos y no tener conmutador.
  Cero _directo_aventura: el escritor crudo no es alcanzable desde nucleo/.

  Refs: #R1-03"
  ```

---

## Wave 3 — las cinco tools `aventura.*`

Solo: Task 5 escribe el banco de tools (15 casos); Task 6 los satisface. El registro del bucle **no** se cablea todavía (W4) y el router **no** se toca (W5).

### Task 5: Banco `tests/test_aventura_tools.py` (RED, archivado)

**TDD scenario:** New feature — el rojo se escribe y se archiva antes del código.

**Spec:** doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md § "5.3 Las cinco tools" L629-L629, § "5.4 Dónde viven el gate, el conmutador y el helper de campaña" L743-L743, § "7.1 `disponible()` — estático y verdadero" L874-L874, § "7.2 Ninguna tool inventa campaña" L901-L901, § "11. Plan de tests" L1139-L1139, § "14. Criterios de aceptación falsables" L1468-L1468, § "5.2 «seleccionar» = conmutar a `ACTIVA`, y nada más" L597-L597, § "3. Invariantes" L497-L497

**Files:**
- Create: `tests/test_aventura_tools.py`
- Test: `tests/test_aventura_tools.py`

**Tests:**
- `pytest -q tests/test_aventura_tools.py`
- via: tests/test_aventura_tools.py

- [ ] **Step 1: Escribir los once casos de lógica de tool**

  T-A-1a, T-A-5, T-A-6, T-A-7, T-A-12, T-A-13, T-A-15, T-A-16, T-A-17, T-A-18, T-A-19. Cada uno
  con su aserto de montaje (regla 5) y sus bytes por `texto_aventura_persistido` (regla 6):

  - **T-A-1a** — `crear_tools_aventura(gestor, registro_eventos)` **sin** conmutador: las
    **5 tools se construyen** y quedan registrables; cada una de escritura devuelve `ok=False`
    con el mensaje de `SinConmutadorDeTransicion` y **cero** ficheros creados. Construir
    funciona, mutar falla: eso es SPEC §5.4.
  - **T-A-5** — `seleccionar` sobre `borrador` → `ok=False`, el mensaje nombra la arista,
    bytes idénticos, cero eventos, cero pendiente. **No** se «arregla» encadenando `generada`.
  - **T-A-6** — `seleccionar` sobre la **ya activa** → `ok=False` y **cero escrituras**
    (`activa → activa` no es arista). Prohibido el no-op feliz.
  - **T-A-7** — `crear` con campaña inexistente → `ok=False` y **no** crea `campañas/<id>/` ni
    `aventuras/` (sin la comprobación, `escribir_meta_aventura_por_texto` haría
    `mkdir(parents=True)` y una tool crearía una campaña).
  - **T-A-12** — `crear` → `seleccionar` en **dos llamadas** deja una sola `activa` derivada
    por `listar_aventuras`; y con una segunda `activa`, `seleccionar` de la otra **falla**.
    Mide `aventuras/*/meta.json`, no el mensaje.
  - **T-A-13** — `tool.disponible(None) == (True, "")` para las cinco **con el `ctx` del
    camino productivo**, y `registro.esquemas_disponibles(None)` contiene los cinco nombres
    API. **Sin este caso el diseño «devolver `False` si `ctx is None`» pasaría desapercibido y
    las cinco tools desaparecerían del LLM.**
  - **T-A-15** — guarda de regresión **sin rojo inicial** (ya se satisface en el árbol de
    partida, y el plan lo dice): `grep`/AST sobre `src/**` da **cero** ocurrencias de
    `aventura_activa_id`; `VERSION_ESQUEMA_CAMPAÑA == 1`;
    `set(Campaña.model_fields)` == los cuatro campos. Su violación posible es sembrar el
    campo en una copia bajo `/tmp` → **3 rojos** (2 heredados de R1-01 §1.18 + este).
  - **T-A-16** — `listar` lista legibles **y** denuncia ilegibles en el **campo `avisos` del
    `ResultadoHerramienta`** (`herramientas/base.py:25`); `datos` queda
    `{aventuras, activa}`. El contrato de salidas es el del doc de esquema: lectura con **dos**
    salidas (`docs/esquemas/aventura.md:112-124`) más las **cuatro** decisiones de grafo
    (`:82`).
  - **T-A-17** — `crear` construye **exactamente** el lote de un `aventura_creada`
    (`datos == {"nombre","estado":"borrador"}`, `actor == "dm"`, `tool == "aventura.crear"`) y
    persiste `version_schema == VERSION_ESQUEMA_AVENTURA`.
  - **T-A-18** — `archivar` sobre una aventura **ilegible** → `ok=False` con
    `ErrorEstadoInvalido` propagado y **cero escrituras**; no la archiva ni la borra.
  - **T-A-19** — `pausar` sobre una **pausada** → `ok=False`, cero escrituras.

- [ ] **Step 2: Escribir los cuatro casos que dependen de capas de W4/W5, con su rojo archivado y sin `skip`**

  T-A-8, T-A-9, T-A-10 (router: dependen de `TOOLS_AVENTURA`/`_PATRON_AVENTURA`, que entran en
  **W5**) y T-A-14 (cableado: depende de `_crear_registro`, que entra en **W4**). Se escriben
  **ahora** (el banco vive en la capa que invoca, SPEC §11.0) y se archiva su rojo:

  Run: `python -m pytest tests/test_aventura_tools.py -q`
  Expected: FAIL por `ModuleNotFoundError: dm_agent.herramientas.aventura` — el banco **sí**
  importa un módulo de una capa que entra en esta misma wave, y eso es lo que TDD pide.
  Archivos: `red-t-a-1a.txt` … `red-t-a-19.txt` (15 ficheros, uno por caso, con el rojo literal
  tal como lo produzca la colección; los cuatro de W4/W5 se re-archivan en su wave con el rojo
  específico de su capa).

- [ ] **Step 3: No commitear todavía**

  El commit es el de la Tarea 6.

### Task 6: `herramientas/aventura.py` — las cinco tools

**TDD scenario:** New feature — implementación mínima para poner W3 verde.

**Spec:** doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md § "0.3 Explícitamente fuera de alcance (decisiones humanas aplicadas)" L185-L185, § "4. Solución en una frase" L533-L533, § "5.2 «seleccionar» = conmutar a `ACTIVA`, y nada más" L597-L597, § "5.3 Las cinco tools" L629-L629, § "5.4 Dónde viven el gate, el conmutador y el helper de campaña" L743-L743, § "7.1 `disponible()` — estático y verdadero" L874-L874, § "7.2 Ninguna tool inventa campaña" L901-L901, § "9.2 Lo que reacciona sin que nadie lo edite" L1053-L1053, § "11. Plan de tests" L1139-L1139, § "14. Criterios de aceptación falsables" L1468-L1468, § "13. Archivos candidatos y orden TDD" L1307-L1307, § "8. Lo que **no** cambia" L1001-L1001, § "0.1 Las cinco operaciones, y la que no es un estado" L152-L152, § "3. Invariantes" L497-L497

**Files:**
- Create: `src/dm_agent/herramientas/aventura.py`
- Modify: `src/dm_agent/herramientas/__init__.py`
**Tests:**
- none: documentacion y ADR


- [ ] **Step 1: La base de la familia, espejo de `herramientas/ficha.py:75-93`**

  ```python
  _ACTOR_DM = "dm"

  def disponible_aventura(ctx: Any) -> tuple[bool, str]:
      return True, ""

  class _ToolAventuraBase:
      requiere: list[str] = []
      modifica: list[str] = []
      def __init__(self, gestor, registro_eventos, transiciones=None):
          self._mutar = MutadorAventura(gestor, registro_eventos, transiciones=transiciones)
      def disponible(self, ctx) -> tuple[bool, str]:
          return disponible_aventura(ctx)   # un solo sitio (SPEC 7.1)
  ```

  `_requiere_campana()` es **un único helper de la base** (SPEC §5.4): comprueba
  `gestor.existe_campaña(campaña_id)` y devuelve `ok=False` con `"campaña no existe: …"`,
  espejo de `ficha.py:249-250` (y sus tres llamadores `:116-117`, `:249-250`, `:299-300`).
  **No** va en `MutadorAventura`: el adaptador y el conmutador son el único sitio del repo
  donde un `campaña_id` se convierte en ruta de escritura, y R1-02 los dejó sin esa
  comprobación a propósito.

- [ ] **Step 2: Las cinco tools, con `modifica` y delegación exactos**

  `aventura.crear` (`modifica=["aventura"]`) → `MutadorAventura.crear` → `guardar_aventura`;
  `aventura.listar` (`modifica=[]`) → `GestorEstado.listar_aventuras` + `aventuras_ilegibles`
  (lectura, ningún evento); `aventura.seleccionar` / `aventura.pausar` / `aventura.archivar`
  (`modifica=["aventura"]`) → la **misma** llamada `MutadorAventura.aventura(…, ACTIVA /
  PAUSADA / ARCHIVADA, …)`. «Seleccionar» es la arista `→ ACTIVA` y **nada más**: reutiliza
  íntegramente unicidad por FS (A-6/A-7), paso 2b proporcional (ADR-0009 D-4), guarda de
  arista (A-3), ≥1 evento (I-2) y candidato por `model_copy`. La tool **no** añade, relaja ni
  reimplementa ninguna regla del ciclo (I-A-2).

- [ ] **Step 3: Los `schema` JSON son contrato — fijos, sin argumentos inferidos**

  Forma común (`ficha.py:100-110`): `type: object`, `additionalProperties: False`.
  Propiedades: `crear` → `campaña_id`, `aventura_id` (nombre simple de directorio), `nombre`
  (título humano), **las tres required**; `listar` → `campaña_id` (required); las tres de
  transición → `campaña_id`, `aventura_id`, **las dos required**.
  Tres decisiones con su motivo: (i) `crear` recibe `nombre` **y** `aventura_id` por separado
  — **prohibido `slugify`-ar** `nombre` → `aventura_id`, porque fijaría en disco para siempre
  una decisión de nombres que el repo no ha tomado; (ii) **ninguna** tool infiere «la
  aventura actual» — derivarla sería un selector, y el selector es R1-04; (iii) el `schema`
  es la única firma que ve el modelo (`registro.py:127-134`), así que un argumento mal
  nombrado no es un bug interno sino el modelo recibiendo una firma imposible.

- [ ] **Step 4: `datos` de salida y traducción de excepciones (única capa que traduce)**

  `crear` → `{aventura_id, estado, ruta_relativa}` (la ruta la pide el **gestor**, no el
  conmutador: `ficha.py:172-173`); `listar` → `{aventuras, activa}` **con la denuncia de metas
  ilegibles en el campo `avisos`** del `ResultadoHerramienta` (precedente `combate.py:1126`,
  `hp_xp.py:754`, `escena.py:569`, `exploracion.py:1025`); las tres de transición →
  `{aventura_id, estado}` con el estado **resultante**, leído de la primitiva
  (`cambiar_estado_aventura` ya devuelve la aventura re-leída: `transicion.py:841`, lectura en
  `:835`).
  Tabla de traducción (SPEC §5.3): `ValidationError` → `ok=False` con `errores` compactos por
  `loc`/`msg` (`ficha.py:63-66`); `SinConmutadorDeTransicion` → `ok=False` «sin conmutador no
  hay mutación de aventura (I-2)»; `SinRegistroDeEventos` → mensaje del gate heredado;
  `TransicionInterrumpida` y `ErrorEstadoInvalido` → mensaje **tal cual** (ya nombran
  campaña/aventura/estados y dicen «cero escrituras»). **No** se captura `ValueError` de
  `_preparar` ni ninguna otra excepción: una tool que atrapa `Exception` convierte un bug en un
  `ok=False`.

- [ ] **Step 5: `crear_tools_aventura` — firma y docstring honestos**

  ```python
  def crear_tools_aventura(gestor, registro_eventos, transiciones=None) -> list[Any]:
  ```

  `transiciones` es **efectivamente obligatorio**: la firma lo deja opcional para casar con
  `REGISTROS_DE_EVENTOS_OBLIGATORIOS` y con las otras familias (R8 mira defaults de
  `registro_eventos`, no de `transiciones`), pero sin conmutador ninguna de las cinco puede
  escribir y `MutadorAventura` lo denuncia. **Prohibido** darle un default a
  `registro_eventos` (R8, `test_auditoria_rutas_mutacion.py:410-426`).

- [ ] **Step 6: Docstring de `herramientas/__init__.py`**

  Son 6 líneas y hoy no mencionan la familia; se añade la familia de aventura. Sin cambios
  funcionales (los `__all__` de `herramientas/` no exponen factories).

- [ ] **Step 7: Verde del banco y de la wave**

  Run: `python -m pytest tests/test_aventura_tools.py -q`
  Expected: los **once** casos de lógica de tool PASS; **T-A-8, T-A-9, T-A-10, T-A-14 siguen
  rojos y eso es correcto a estas alturas de la wave** — se_archivan_ en
  `.scratch/r1-03/wave-3/pendiente-{t-a-8,t-a-9,t-a-10,t-a-14}.txt` con su rojo de capa
  ausente. **Este paso no cierra la wave.**
  A continuación, el punto de vuelta al verde de W3 se comprueba con la suite **menos** esos
  cuatro casos: `python -m pytest -q --deselect tests/test_aventura_tools.py::…` por los
  cuatro ids **solo como medición de esta wave**, y el verde real de la wave es el del paso 9.

- [ ] **Step 8: Lint, formato y tipos**

  Run: `ruff format src/dm_agent/herramientas/aventura.py src/dm_agent/herramientas/__init__.py tests/test_aventura_tools.py && ruff check src/dm_agent/herramientas/aventura.py src/dm_agent/herramientas/__init__.py tests/test_aventura_tools.py && mypy src/dm_agent/herramientas`
  Expected: sin diff, 0 ofensas, mypy sin issues.

- [ ] **Step 9: Punto de vuelta al verde de W3**

  Run: `python -m pytest -q`
  Expected: suite completa verde con los cuatro casos de router/cableado **aún ausentes del
  árbol de tests** — por eso el banco de tools se **commitea en W3 sin los cuatro casos**, y
  T-A-8/9/10/14 se escriben en sus waves (W4/W5) con su rojo de capa. Así cada wave termina  verde sin conservar ningún commit rojo (regla 1). Los cuatro ficheros de `pendiente-*.txt`
  archivados en W3 documentan que los casos existían antes de su capa.

  > **Deviation verificada y aprobada por el usuario (W3).** Los cuatro casos **sí** entran al
  > árbol con W3 y **sí** quedan rojos en el árbol de trabajo: el banco es un único fichero y el
  > rojo es asignable por caso vía `_capas_w4_w5_aun_ausentes()` (`AttributeError` del nombre
  > ausente, no un fallo de colección). Consecuencia exacta: el **HEAD de W3 no es verde** para
  > `pytest -q`, y por eso el commit de W3 **no se cierra al final de la wave** sino en la
  > **frontera verde** de W4/W5, cuando los cuatro estén verdes. El verde de W3 se mide como
  > `pytest -q --ignore=tests/test_aventura_tools.py` (suite sin el banco) más
  > `pytest tests/test_aventura_tools.py -q` (11 verdes y 4 rojos legítimos). `pytest -x`,
  > `--deselect` y `--ignore` son **solo medición**, nunca criterio de cierre, y ningún aserto se
  > toca para conseguir el verde.

- [ ] **Step 10: Commit**

  ```bash
  git add src/dm_agent/herramientas/aventura.py src/dm_agent/herramientas/__init__.py tests/test_aventura_tools.py tests/test_auditoria_rutas_mutacion.py
  git commit -m "feat: las cinco tools aventura.* como capa invocable

  Frontera y nada mas: parsear, construir el lote, delegar en el conmutador y
  traducir la excepcion. Seleccionar es la arista a ACTIVA con las reglas de
  unicidad y bloqueo de R1-02; crear no deriva el id del nombre; ninguna tool
  infiere la aventura actual; el helper de campana vive en la base de la familia.

  Refs: #R1-03"
  ```

---

## Wave 4 — el cableado: `_crear_registro`

Solo: Task 7 escribe y archiva el rojo y cablea en el mismo commit.

### Task 7: Cablear la familia en `nucleo/bucle.py`

**TDD scenario:** New feature — rojo de capa ausente archivado dentro de la wave.

**Spec:** doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md § "1.5 Dónde se cablean las tools y con qué forma" L335-L335, § "7.4 Qué se cablea y con qué objeto" L985-L985, § "11. Plan de tests" L1139-L1139, § "14. Criterios de aceptación falsables" L1468-L1468, § "15. Límites honestos de este documento" L1488-L1488, § "9.4 Una restricción que este ticket descubre y que hay que escribir" L1075-L1075, § "13. Archivos candidatos y orden TDD" L1307-L1307, § "0.3 Explícitamente fuera de alcance (decisiones humanas aplicadas)" L185-L185, § "3. Invariantes" L497-L497

**Files:**
- Create: `tests/test_aventura_cableado.py`
- Modify: `src/dm_agent/nucleo/bucle.py`
- Test: `tests/test_aventura_cableado.py`

**Tests:**
- `pytest -q tests/test_aventura_cableado.py`
- via: tests/test_aventura_cableado.py

- [ ] **Step 1: Escribir T-A-14 y archivar su rojo**

  T-A-14 — **cableado real**: `_crear_registro(…, transiciones=T)` con `http_client` **falso**,
  **sin subproceso**, deja las cinco registradas, y el conmutador del registro de cada una
  **es `T`** (`is`).

  > **Errata aplicada (deviation verificada, W3 fix round 2).** T-A-14 **ya está escrito**: vive
  > en `tests/test_aventura_tools.py` como `test_t_a_14_cableado_real_en_el_bucle`, con su rojo
  > asignable vía `_capas_w4_w5_aun_ausentes()` y archivado en
  > `.scratch/r1-03/wave-3/pendiente-t-a-14.txt`. **No se crea**
  > `tests/test_aventura_cableado.py` (sería un duplicado del mismo caso) y **no** se abre el
  > fichero de banco para moverlo: SPEC §11.0 fija el banco en la capa que invoca. Su rojo es el
  > de W4 y su verde cierra W4. Este paso sustituye «escribir» por «verificar y archivar».

  Run: `python -m pytest tests/test_aventura_cableado.py -q`
  Expected: FAIL — las cinco no están en el registro (capa sin cablear).
  Archivo: `.scratch/r1-03/wave-4/red-t-a-14.txt` (sale de `pendiente-t-a-14.txt`, W3).

  Run real (tras la errata de arriba): `python -m pytest tests/test_aventura_tools.py::test_t_a_14_cableado_real_en_el_bucle -q`
  Expected: FAIL por `AttributeError` del nombre ausente, no por aserto de producto.

  Nota obligatoria: **no se ejercita el proceso completo de `dm-agent`** — está prohibido por
  el contrato R0-04 (`scripts/_regreso/supresion.py:74-85`;
  `tests/test_auditoria_supresion.py:44-47` audita el árbol real). La aguja que el repo ya
  tiene es `bucle.py:188` (parámetro `http_client`), `:209` (campo), `:213` (llega al
  cliente). Y el límite queda declarado (SPEC §15.4): T-A-14 prueba que el registro contiene
  las cinco con el conmutador correcto, **no** que la sesión interactiva complete un turno de
  LLM con ellas.

- [ ] **Step 2: El import y el bucle de registro**

  > **Errata acumulada (W3).** `_ToolAventuraBase` construye `MutadorAventura` por dentro
  > (`herramientas/aventura.py`, Step 1 del PLAN), así que el atributo observable de una tool
  > cableada es `mutador` (o `_mutar`), **nunca `transiciones`**. El aserto de identidad de T-A-14
  > se hace contra `tool.mutador.transiciones`, que es el objeto que el adaptador reparte a su
  > vez. Se anota aquí porque el texto de este Step y del Step 3 dice «el conmutador del registro
  > de cada una» y hay que leerlo como el conmutador del **adaptador** de cada tool.
  >
  > **Tercera errata de esta wave (medida en W4): el punto de vuelta al verde de W4 no existe.** El
  > rojo de T-A-14 es **idéntico antes y después** del cableado
  > (`.scratch/r1-03/wave-4/{red,verde}-t-a-14.txt`: el `sort -u` de sus dos líneas `E ` da **una**).
  > T-A-14 abre con `_capas_w4_w5_aun_ausentes()` (`tests/test_aventura_tools.py:157-175`), que
  > evalúa en el mismo `dict` `bucle._crear_registro` (W4), `TOOLS_AVENTURA` (W5) y
  > `_PATRON_AVENTURA` (W5): el `AttributeError` salta al construir el diccionario, antes de tocar
  > `_crear_registro`. Es consecuencia mecánica del banco único que fija SPEC §11.0. El **primer
  > HEAD verde de la rama es el de W5** (Step 5 de Wave 5); el verde de W4 se certifica con la
  > sonda `veredicto-t-a-14.txt` y con el Step 2b.

- [ ] **Step 2b: Corregir el montaje de T-A-14 (aserto de montaje, no de producto)**

  Medido con sonda fuera del repo (`/tmp/sonda-w4-*`), sustituyendo el helper por `getattr` para
  poder llegar por fin al aserto de producto:

  ```
  tests/test_aventura_tools.py:621: in test_t_a_14_cableado_real_en_el_bucle
      assert gestor.transiciones is T
  E   assert None is <dm_agent.estado.transicion.GestorTransiciones object ...>
  ```

  El `gestor` del banco es `GestorEstado(tmp_path)` (`:196-199`) y `GestorEstado.transiciones` vale
  `None` hasta que alguien llama a `cablear()` (`estado/gestor.py:208-214`: «`nucleo/bucle.py`
  construye `GestorEstado` y luego `GestorTransiciones` (…) y llama aquí para cerrar el ciclo»). El
  `GestorEstado` del test nunca pasa por `AgenteDM`, así que el aserto de montaje es irrefutable
  **como está escrito**: falla aunque el cableado sea perfecto.

  Corrección autorizada: cablear la fixture del mismo modo que el producto, **una sola línea**
  (`gestor.cablear(T)` junto a la construcción de `T`), sin tocar ningún otro aserto de T-A-14. Es
  un aserto de **montaje** (regla 5), y su negro real —«las cinco con el mismo objeto»— vuelve a
  ser refutable con ello.

  Obligatorio al aplicarlo: re-ejecutar la comparación AST del banco contra la copia
  pre-edición (el procedimiento ya escrito en
  `.scratch/r1-03/wave-3/fix2-verificacion-ast-asertos.txt`) y archivar el resultado, de forma que
  quede probado que el **único** aserto que cambia es el de montaje nombrado arriba.

  ```python
  for tool in crear_tools_aventura(gestor, registro_eventos, transiciones=transiciones):
      registro.registrar(tool)
  ```

  En `_crear_registro`, junto a las otras familias mutantes. `transiciones` es **el mismo
  objeto** que el bucle ya usa para `reparar` (`bucle.py:227-249`).

- [ ] **Step 3: Prohibido construir un conmutador para la familia**

  Dos instancias, misma ruta de pendiente, estados internos distintos → el paso 0
  (`_asegurar_libre`) de una no ve el pendiente de la otra. Eso es exactamente lo que T-A-14
  aserta con `is`.

- [ ] **Step 4: Verde de la wave**

  Run: `python -m pytest -q`
  Expected: suite completa verde, T-A-14 incluido (**`1858 passed`**: 1846 + 2 de W1 ya
  contados + 11 de tools + T-A-14; la cifra exacta es 1840 base + 17 casos entregados hasta
  aquí → **`1857 passed`**; si sale otra, contar los casos nuevos antes de tocar ningún
  aserto). **Punto de vuelta al verde de W4.**

  Run adicional: `python -m pytest tests/test_aventura_tools.py tests/test_aventura_mutador.py tests/test_aventura_eventos.py -q`
  Expected: `30 passed` (21 menos los tres de router de W5).

- [ ] **Step 5: Lint, formato y tipos**

  Run: `ruff format src/dm_agent/nucleo/bucle.py tests/test_aventura_cableado.py && ruff check src/dm_agent/nucleo/bucle.py tests/test_aventura_cableado.py && mypy src/dm_agent/nucleo`
  Expected: sin diff, 0 ofensas.

- [ ] **Step 6: Commit**

  ```bash
  git add src/dm_agent/nucleo/bucle.py tests/test_aventura_cableado.py
  git commit -m "feat: cablea la familia aventura en _crear_registro

  El mismo objeto conmutador que el bucle usa para reparar: dos instancias
  tendrian la misma ruta de pendiente y estados internos distintos. Verificado
  por import con http_client inyectado, sin subproceso (contrato R0-04).

  Refs: #R1-03"
  ```

---

## Wave 5 — exposición por turno (`seleccion_tools.py`)

Solo: Task 8 escribe los tres casos de router y el bloque del router en el mismo commit.

### Task 8: `TOOLS_AVENTURA`, `_PALABRAS_AVENTURA`, `_PATRON_AVENTURA` y la rama

**TDD scenario:** New feature — tres rojos archivados, un commit verde.

**Spec:** doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md § "1.7 La exposición por turno, medida" L387-L387, § "7.3 Exposición por turno (`seleccion_tools.py`)" L920-L920, § "11. Plan de tests" L1139-L1139, § "11.1 Coste del contrato de regresión" L1263-L1263, § "14. Criterios de aceptación falsables" L1468-L1468, § "13. Archivos candidatos y orden TDD" L1307-L1307, § "8. Lo que **no** cambia" L1001-L1001, § "0.3 Explícitamente fuera de alcance (decisiones humanas aplicadas)" L185-L185

**Files:**
- Modify: `src/dm_agent/nucleo/seleccion_tools.py`
**Tests:**
- none: documentacion y ADR

- [ ] **Step 1: Escribir T-A-8, T-A-9, T-A-10 y archivar sus rojos**

  > **Errata aplicada (deviation verificada, W3).** Los tres **ya están escritos** en
  > `tests/test_aventura_tools.py` (`test_t_a_8_alcanzabilidad_por_el_router`,
  > `test_t_a_9_vocabulario_normalizado_y_seleccion_con_acentos`,
  > `test_t_a_10_seleccion_aditiva_con_memoria`) con sus rojos asignables archivados en
  > `.scratch/r1-03/wave-3/pendiente-t-a-{8,9,10}.txt`. No se re-escriben ni se mueven de fichero
  > (SPEC §11.0: el banco vive en la capa que invoca). Este paso pasa a ser *verificar y archivar
  > el rojo actual*.

  - **T-A-8** — alcanzabilidad: `seleccionar_tools_para_turno("¿qué aventura hay?")` →
    `TOOLS_AVENTURA ⊆ selección`; y para un mensaje sin señal (`"hola"`) la selección es `None`
    **o** incluye las cinco vía el fallback de `AgenteDM` — este segundo caso es el **aserto de
    cordura**, no un extra.
  - **T-A-9** — vocabulario normalizado: cada elemento de `_PALABRAS_AVENTURA` es igual a
    `_sin_acentos(x.lower())` de sí mismo (`_sin_acentos`: NFKD + quitar
    `unicodedata.combining`, `seleccion_tools.py:537-542`), y
    `seleccionar_tools_para_turno("¿Qué aventura elegir?")` (con acentos) contiene las cinco.
    El predicado es el del **propio** `_sin_acentos`, no una traslitteración inventada.
  - **T-A-10** — `"continuar la aventura"` → `TOOLS_AVENTURA ⊆ selección` **y** la selección
    sigue conteniendo al menos una de `TOOLS_MEMORIA` (cruce con `"continuar"`, `:281`).

  Run: `python -m pytest tests/test_aventura_tools.py -q -k "aventura"` sobre la copia en
  `/tmp` del HEAD actual.
  Expected: los tres FAIL (el vocabulario y el conjunto no existen). Archivos:
  `red-t-a-8.txt`, `red-t-a-9.txt`, `red-t-a-10.txt`.

  Run real (tras la errata de arriba): `python -m pytest tests/test_aventura_tools.py -q -k "t_a_8 or t_a_9 or t_a_10"`
  Expected: 3 failed por `AttributeError: module 'dm_agent.nucleo.seleccion_tools' has no
  attribute 'TOOLS_AVENTURA'` — rojo de capa ausente, asignable por caso.

- [ ] **Step 2: El bloque nuevo, con la forma de los catorce vocabularios y dieciséis conjuntos**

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

  **Trece** frases, todas en contexto. **Prohibido** añadir la palabra suelta `"aventura"`
  (los tres precedentes del repo son falsos positivos de palabra suelta) y **prohibido**
  `"que adventures"` (forma inexistente: un vocabulario con una forma que nunca casa ningún
  test de positivos lo echaría de menos).

- [ ] **Step 3: La rama es acumulativa — sin `elif`, sin veto**

  `if coincide_aventura: seleccion |= TOOLS_AVENTURA`, junto a las otras dieciséis ramas
  acumulativas (`:739`, `:749`…`:774`, `:783`…`:789`), sin tocar ninguna de las catorce
  condiciones existentes. Sumar `TOOLS_MEMORIA` por error **añade** tools, que es el fallo
  benigno. No se toca el mecanismo del fallback (`seleccion_tools.py:727` →
  `agente.py:304-322`, `return seleccionadas or None` en `:322`): es de F3-04 y tiene sus
  bancos.

- [ ] **Step 4: Ejecutar y confirmar el verde del banco**

  Run: `python -m pytest tests/test_aventura_tools.py -q`
  Expected: PASS, **15 passed** (los once de W3 + los tres de router + T-A-14 si ya estuviera
  en este banco; T-A-14 vive en `tests/test_aventura_cableado.py`, así que aquí son 14).
  Antes de asertar una cifra, contar los ids del banco; la cifra no se ajusta al aserto.

- [ ] **Step 5: Verde de la wave**

  Run: `python -m pytest -q`
  Expected: suite completa verde. **Punto de vuelta al verde de W5.** Aquí se verifica además
  que `python scripts/check_linea_base.py` sigue dando **rc=0 sin re-anclar** y se archiva en
  `.scratch/r1-03/wave-5/linea-base.txt`.

- [ ] **Step 6: Lint y formato**

  Run: `ruff format src/dm_agent/nucleo/seleccion_tools.py tests/test_aventura_tools.py && ruff check src/dm_agent/nucleo/seleccion_tools.py tests/test_aventura_tools.py && mypy src/dm_agent/nucleo`

- [ ] **Step 7: Commit**

  ```bash
  git add src/dm_agent/nucleo/seleccion_tools.py tests/test_aventura_tools.py
  git commit -m "feat: expone las cinco tools de aventura por turno

  Trece frases en contexto, nunca la palabra suelta, y una rama acumulativa que
  no toca las catorce condiciones existentes. El cruce con "continuar" suma
  TOOLS_MEMORIA, que es el fallo benigno.

  Refs: #R1-03"
  ```

---

## Wave 6 — guarda G-M y comentario de `campaña.py`

Solo: Task 9. No hay código de producto nuevo: son guardas y un comentario.

### Task 9: Los dos experimentos de G-M y el comentario obsoleto de `esquemas/campaña.py`

**TDD scenario:** Regression guard — T-A-15 no tiene rojo inicial y el plan lo dice; G-M se escribe y sus dos experimentos se archivan.

**Spec:** doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md § "9.1 Esta vez no hay que tocar ninguna tabla humana — y eso es verificable" L1030-L1030, § "10. Corrección del comentario de `esquemas/campaña.py:28-30` (decisión humana P1)" L1097-L1097, § "14. Criterios de aceptación falsables" L1468-L1468, § "3. Invariantes" L497-L497, § "13. Archivos candidatos y orden TDD" L1307-L1307, § "9.2 Lo que reacciona sin que nadie lo edite" L1053-L1053, § "0.3 Explícitamente fuera de alcance (decisiones humanas aplicadas)" L185-L185

**Files:**
- Create: `tests/test_auditoria_biblioteca_aventura.py`
- Test: `tests/test_auditoria_biblioteca_aventura.py`

**Tests:**
- `pytest -q tests/test_auditoria_biblioteca_aventura.py`
- via: tests/test_auditoria_biblioteca_aventura.py

- [ ] **Step 1: Escribir G-M como derivación, no como lista**

  Conjunto de escritores de `aventuras/*/meta.json` que se llaman desde `herramientas/**` →
  debe ser **vacío**; aserto de cordura: la derivación encuentra **al menos uno** en `estado/`
  (si no encuentra ninguno, el montaje está roto y el test no significa nada — lección
  N-3/C-16). Negro de montaje obligatorio (C-12) antes de cualquier aserto.

- [ ] **Step 2: Los dos experimentos de SPEC §9.1, ejecutados sobre copia en `/tmp`, y archivados**

  1. Poner la marca a `False` en el gate de `MutadorAventura.aventura` → **G-M no se pone
     roja** (G-M no mira el gate). Se archiva igualmente: documenta qué **no** protege.
  2. Sembrar en la copia `herramientas/_sonda_aventura.py` una función que llame a
     `self.gestor.escribir_meta_aventura_por_texto(...)` → **1 marca**, y reproduce la
     violación de I-A-1.
  Archivo: `.scratch/r1-03/wave-6/g-m-experimentos.txt` con las dos salidas literales.
  **Prohibido** montar la sonda dentro del repo (regla 3).

- [ ] **Step 3: Reescribir el comentario de `esquemas/campaña.py:28-30`**

  Estado actual (tres líneas `#:`, valor en `:31`): afirma que el bump «sube a 2 cuando R1-03
  añada el puntero a la aventura activa», una decisión que ADR-0009 D-3 rechazó. Se reescribe
  para que refleje lo cerrado, **sin tocar el valor ni los campos**, con la restricción
  editorial de C-8 de R1-02: **el comentario nuevo no menciona el nombre del campo**, para que
  el grep siga significando algo.

- [ ] **Step 4: Verificar la invariancia del contenedor**

  Run: `python -c "from dm_agent.esquemas.campaña import Campaña, VERSION_ESQUEMA_CAMPAÑA as V; print(V, sorted(Campaña.model_fields), 'aventura_activa_id' in Campaña.model_fields)"`
  Expected: `1 ['creado_en', 'id', 'nombre', 'version_schema'] False`
  Run: `python -m pytest tests/test_campaña_esquema.py tests/test_campaña_gestor.py tests/test_campaña_transicion.py -q`
  Expected: PASS **sin editar ninguno de los tres** (son los 2 rojos heredados de R1-01 §1.18
  que T-A-15 menciona).

- [ ] **Step 5: Verde de la wave**

  Run: `python -m pytest -q`
  Expected: suite completa verde; `grep -rn "aventura_activa_id" src/ | wc -l` sigue dando **0**
  y `grep -rn "R1-03" src/dm_agent/esquemas/campaña.py | wc -l` da **1** (el comentario).
  **Punto de vuelta al verde de W6.**

- [ ] **Step 6: Lint y formato**

  Run: `ruff format src/dm_agent/esquemas/campaña.py tests/test_auditoria_biblioteca_aventura.py && ruff check src/dm_agent/esquemas/campaña.py tests/test_auditoria_biblioteca_aventura.py`

- [ ] **Step 7: Commit**

  ```bash
  git add src/dm_agent/esquemas/campaña.py tests/test_auditoria_biblioteca_aventura.py
  git commit -m "test: guarda G-M de la biblioteca de aventura y cierre del comentario de Campaña

  G-M es una derivacion, no una lista: ningun escritor de la meta de aventura
  alcanzado desde herramientas/. El comentario de version_schema deja de mandar
  un bump que ADR-0009 D-3 rechazo; el valor sigue en 1.

  Refs: #R1-03"
  ```

---

## Wave 7 — documentación normativa, ADR-0009, gates y evidencia C-2/C-8/C-9

Solo: Task 10. Sin código de producto.

### Task 10: Documentación, ADR-0009 (D-3, D-5, D-9) y cierre con gates

**TDD scenario:** Trivial change — documentación sin código; el gate es la verificación completa.

**Spec:** doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md § "0. Alcance canónico demostrado" L133-L133, § "12. ADR-0009: cerrar D-3 y D-5 (decisión humana P2)" L1273-L1273, § "13. Archivos candidatos y orden TDD" L1307-L1307, § "14. Criterios de aceptación falsables" L1468-L1468, § "16. Gates exactos del repo" L1535-L1535, § "17. Límites de este documento como documento" L1545-L1545, § "3. Invariantes" L497-L497, § "11.1 Coste del contrato de regresión" L1263-L1263, § "9.1 Esta vez no hay que tocar ninguna tabla humana — y eso es verificable" L1030-L1030, § "9.2 Lo que reacciona sin que nadie lo edite" L1053-L1053, § "0.3 Explícitamente fuera de alcance (decisiones humanas aplicadas)" L185-L185, § "8. Lo que **no** cambia" L1001-L1001


**Files:**
- Modify: `docs/esquemas/aventura.md`
- Modify: `docs/decisiones/0009-aventura-ciclo-vida.md`
- Modify: `docs/decisiones/README.md`
- Modify: `docs/ARQUITECTURA.md`
- Modify: `docs/estado/gestor_estado.md`
- Modify: `docs/PLAN_FASES.md`
- Modify: `docs/BACKLOG.md`
**Tests:**
- none: documentacion y ADR

- [ ] **Step 1: `docs/esquemas/aventura.md` — la capa tool y la convención del evento**

  Documentar la familia `aventura.*`, la vía única de mutación, el hecho de que «seleccionar»
  **no** es un estado, y la convención del evento (los dos tipos, `datos` exacto, `avisos` para
  la denuncia de ilegibles).

- [ ] **Step 2: ADR-0009 — cerrar D-3 y D-5 y añadir D-9**

  **D-3:** la frase que apuntaba el bump a R1-03 se reescribe **como decisión cerrada** (no
  borrada): el bump no es de R1-03 porque no hay puntero; el escritor de la aventura activa es
  `cambiar_estado_aventura`; y se conserva su efecto (atención a la unicidad de `activa`)
  apuntando a D-4.
  **D-5:** la disyuntiva R1-03/R1-05 se cierra — **va a R1-05** — con su motivo, y la
  consecuencia observable: R1-03 no añade escritores, así que la salida del bloqueo por meta
  ilegible sigue siendo `rm` manual con backup (AGENTS.md §16).
  **D-9 nuevo:** «seleccionar» = arista `→ ACTIVA`. **No se abre un ADR nuevo**: los huecos de
  número son 0010/0011/0012 y está prohibido reutilizar un número usado (`docs/decisiones/`
  contiene 12 ADR numerados: 0001-0009, 0013, 0017, 0018). Actualizar **Consecuencias**
  (`:170`): las cinco tools quedan entregadas y se dice dónde se comprueba (G-M y
  T-A-3/T-A-4). Si `docs/decisiones/README.md` indexa los ADR, actualizar la fila de 0009.

- [ ] **Step 3: `ARQUITECTURA.md`, `gestor_estado.md`, `PLAN_FASES.md`, `BACKLOG.md`**

  `docs/ARQUITECTURA.md:66` (añade «y su biblioteca tools (R1-03); sigue sin selector
  persistente (R1-04)») y `:328` (objetivo v1 → checkpoints);
  `docs/estado/gestor_estado.md:138` (la biblioteca deja de ser futura);
  `docs/PLAN_FASES.md` R1.3 con su **desviación declarada** (el patrón de R1.1/R1.2);
  `docs/BACKLOG.md` cierra R1-03 con su hecho y su «**no** entra».

- [ ] **Step 4: Archivar la evidencia de C-2, C-8 y C-9 (la SPEC los asigna a este plan)**

  - **C-2** → `.scratch/r1-03/wave-7/c2-ast-src.txt`: AST sobre `src/` — cero ocurrencias de
    `aventura_activa_id` en código, cero de `aventuras/activo.json` y `aventuras/indice.json`
    en **literales de cadena del AST** (las 3 ocurrencias de un `grep -rnIE` son las tres
    docstrings: `estado/transicion.py:749`, `estado/gestor.py:397`, `estado/gestor.py:448`);
    más los tres asertos de modelo (`VERSION_ESQUEMA_CAMPAÑA == 1`, los cuatro campos) y que
    los ficheros no existen en la campaña del banco.
  - **C-8** → `c8-storage-sha256-antes.txt` / `-despues.txt`:
    `find storage/campañas -type f -exec sha256sum {} \;` idénticos, **montado sobre el repo
    principal** (un worktree no hereda `storage/`). `git status --porcelain` limpio **no**
    cuenta como evidencia.
  - **C-9** → `c9-diff-supresion.txt`: `python scripts/check_linea_base.py` **rc=0 sin
    re-anclar**, y el predicado **anclado al diff** (no al árbol): `git diff <base>..HEAD --
    src/ tests/` filtrado por líneas añadidas y luego por `noqa`, `xfail`, `skip`,
    `subprocess`, `warnings.` → **0**. Anclado al diff porque R1-02 C-14 ya cuenta 1
    `# noqa: F401` preexistente en `estado/transicion.py:55`.
  - **C-5/C-13** → `git diff --name-only <base>..HEAD -- tests/test_auditoria_rutas_mutacion.py`
    → **0 líneas**; `git diff --name-only <base>..HEAD -- skills/` → **0 líneas**.

- [ ] **Step 5: Gates completos del repo**

  Run: el entrypoint canónico del repo — el declarado en la línea **Verification:** de
  este plan (no se reproduce su comando aquí: el checker lo reserva para el header).
  Expected: `pytest` verde con **una sola cifra**: 1840 de base + los casos nuevos del plan
  Expected de gates: `pyproject.toml` fija `filterwarnings = ["error"]` y `--strict-markers`,
  de modo que un `DeprecationWarning` nuevo es un fallo de suite y no un aviso.
  (los 21 T-A menos los que ya estaban satisfechos en el árbol de partida, más G-M y sus
  experimentos). Contar los ids **antes** de escribir la cifra; prohibido ajustar un aserto
  para que salga. `ruff check` limpio; `ruff format --check` sin diff; `mypy` sin issues en
  fuente; `check_perfil` válido; `check_linea_base` **verde sin re-anclar**. `make check`
  verde: el gate del repo ya invoca la suite completa, así que aquí no se repite `pytest`
  (un `Run:` que repita un segmento de la línea `Verification:` del header lo prohíbe el
  checker).

- [ ] **Step 6: Comprobar I-A-8 antes de cerrar**

  Run: `git diff --name-only <base>..HEAD -- tests/test_auditoria_rutas_mutacion.py tests/test_auditoria_supresion.py`
  Expected: **0 líneas**. Si hay alguna, aplicar la regla 8: reabrir la SPEC, no ampliar la
  tabla.

- [ ] **Step 7: Commit**

  ```bash
  git add docs/
  git commit -m "docs: capa tool de aventura, ADR-0009 D-3/D-5/D-9 y cierre de R1-03

  Cierra la disyuntiva D-5 a favor de R1-05, registra "seleccionar" como la
  arista a ACTIVA (D-9) y deja la biblioteca de aventuras de ser futura. La
  evidencia de C-2, C-8 y C-9 queda archivada en .scratch/r1-03/.

  Refs: #R1-03"
  ```

---

## Spec coverage

| anchor | requirement (short) | owner |
|---|---|---|
| § "3. Invariantes" L497-L497 | I-A-1 a I-A-8: invariante reescrita con su ancla por tramo | Task 2, Task 4, Task 5, Task 6, Task 7, Task 9, Task 10 |
| § "0. Alcance canónico demostrado" L133-L133 | alcance canónico demostrado del ticket | Task 10 |
| § "0.1 Las cinco operaciones, y la que no es un estado" L152-L152 | seleccionar = arista a ACTIVA; crear no puede seleccionar | Task 6 |
| § "0.3 Explícitamente fuera de alcance (decisiones humanas aplicadas)" L185-L185 | exclusiones de alcance fijadas: sin campo en Campana, sin reparacion de ilegibles (R1-05), sin UX de arranque (R1-04/R9), sin autorfa (R5), sin LLM, sin skills, sin concurrencia | Task 6, Task 7, Task 8, Task 9, Task 10 |
| § "1.5 Dónde se cablean las tools y con qué forma" L335-L335 | el bucle reparte transiciones a las familias mutantes | Task 7 |
| § "1.7 La exposición por turno, medida" L387-L387 | conteo medido del router antes de tocarlo | Task 8 |
| § "4. Solución en una frase" L533-L533 | las cinco tools como invocables sobre las primitivas de R1-02 | Task 6 |
| § "5.1 `MutadorAventura` — el adaptador, y por qué no tiene camino directo" L552-L552 | gate propio, firma sin Aventura del llamador, cero _directo_aventura | Task 4 |
| § "5.2 «seleccionar» = conmutar a `ACTIVA`, y nada más" L597-L597 | delegacion integra; sin aventura_activa_id; dos llamadas crear a seleccionar | Task 5, Task 6 |
| § "5.3 Las cinco tools" L629-L629 | modifica, delegacion, evento, schema JSON, datos de salida, tabla de traduccion | Task 6 |
| § "5.4 Dónde viven el gate, el conmutador y el helper de campaña" L743-L743 | gate en el adaptador; transiciones en el constructor de la tool; helper de campana en la base | Task 4, Task 6 |
| § "6. Eventos: un solo constructor, vocabulario cerrado" L797-L797 | dos constantes y dos constructores puros; datos exacto; actor fijo; objetivo; tool=; valores como str | Task 2 |
| § "7.1 `disponible()` — estático y verdadero" L874-L874 | disponible_aventura devuelve True; su False solo si ctx dice que no hay campana | Task 5, Task 6 |
| § "7.2 Ninguna tool inventa campaña" L901-L901 | el helper de campana antes de delegar | Task 6 |
| § "7.3 Exposición por turno (`seleccion_tools.py`)" L920-L920 | TOOLS_AVENTURA, trece frases en contexto, rama acumulativa | Task 8 |
| § "7.4 Qué se cablea y con qué objeto" L985-L985 | un import y el bucle en _crear_registro con el mismo objeto transiciones | Task 7 |
| § "8. Lo que **no** cambia" L1001-L1001 | esquemas/aventura.py solo aditivo; estado/** cero cambios; registro.py cero; pyproject/skills/storage/scripts cero | Task 2, Task 4, Task 6, Task 8 |
| § "9.1 Esta vez no hay que tocar ninguna tabla humana — y eso es verificable" L1030-L1030 | G-M derivada y sus dos experimentos archivados; cero ediciones en la auditoria | Task 9, Task 10 |
| § "9.2 Lo que reacciona sin que nadie lo edite" L1053-L1053 | las guardas existentes reaccionan solas ante las cinco tools | Task 6, Task 9, Task 10 |
| § "9.3 El gate nuevo y su rojo" L1065-L1065 | el rojo del gate es el defecto que impide | Task 3, Task 4 |
| § "9.4 Una restricción que este ticket descubre y que hay que escribir" L1075-L1075 | prohibido lanzar subprocesos en tests/**; verificacion por import con http_client | Task 7 |
| § "10. Corrección del comentario de `esquemas/campaña.py:28-30` (decisión humana P1)" L1097-L1097 | comentario reescrito sin nombrar el campo; valor en 1 | Task 9 |
| § "11. Plan de tests" L1139-L1139 | veintiun casos T-A con sus guardas de banco | Task 1, Task 3, Task 5, Task 7, Task 8 |
| § "11.1 Coste del contrato de regresión" L1263-L1263 | cero ocurrencias nuevas de R0-04; check_linea_base sin re-anclar | Task 8, Task 10 |
| § "12. ADR-0009: cerrar D-3 y D-5 (decisión humana P2)" L1273-L1273 | D-3 y D-5 cerrados, D-9 anadido, Consecuencias actualizadas, cero ADR nuevo | Task 10 |
| § "13. Archivos candidatos y orden TDD" L1307-L1307 | cinco ficheros nuevos y trece modificados; cero huecos de ADR reutilizados | Task 2, Task 4, Task 6, Task 7, Task 8, Task 9, Task 10 |
| § "14. Criterios de aceptación falsables" L1468-L1468 | C-1 a C-13 | Task 1, Task 2, Task 3, Task 4, Task 5, Task 6, Task 7, Task 8, Task 9, Task 10 |
| § "16. Gates exactos del repo" L1535-L1535 | los siete comandos mas el observador de storage, sin subconjunto | Task 10 |
| § "17. Límites de este documento como documento" L1545-L1545 | C-2, C-8 y C-9 no los ejecuto la SPEC: los asigna al plan | Task 10 |
| § "13.1 Orden TDD — con la lección C-17 aplicada desde el principio" L1343-L1343 | orden TDD sugerido por la SPEC | waived: el registro humano de la decision §13.1 fija el patron R1-02 (cada wave verde, rojos archivados, cero commits rojos), que es un cambio de proceso sobre el orden sugerido y lo aplica el mapa de waves |
| § "13.2 Regla de sonda" L1454-L1454 | regla de sonda de la SPEC | waived: es regla de ejecucion, no requirement de producto; la aplica la regla 3 de este plan |
| § "15. Límites honestos de este documento" L1488-L1488 | seven declared limits | waived: son limites declarados de la SPEC, no requisitos de implementacion; el unico que implicaba tarea (verificar el proceso completo) lo excluye la decision de alcance de §0.3, consignada en Task 7 |
| § "18. Veredicto del ciclo de revisión" L1575-L1575 | registro del ciclo de revision de la SPEC | waived: audit del ciclo de spec-review, no un requirement de implementacion |
| - | mechanical: `pip install -e .[dev]` tras crear los modulos nuevos | Task 10 |

---

## Errata aplicada al documento aprobado y resultado del gate

**Errata post-aprobación de la SPEC — puramente mecánica, cero contenido.**
La SPEC aprobada contenía un bloque de salida de `grep` (su §1.1, las dos líneas
del segundo comando) cuyo **cierre** estaba presente pero cuya **apertura** no:
`fenceMask` (`plan-check.ts:110-123`) no hace pairing de pila, **alterna** el
estado en cada marca ```` ``` ````. Con 39 marcas (impar) el checker tenía el
documento invertido y desde ese punto en adelante veía código donde hay prosa.
Se añadió **una** línea ```` ``` ```` en L241. Verificado byte a byte:
1609 → 1610 líneas, idénticas salvo esa línea, 39 → 40 marcas (ahora pares),
cero cambios de headings, requisitos, IDs, citas ni cifras. No se reabre
spec-review: no hay decisión nueva.

**Consecuencia mecánica, no una revisión de diseño:** esa línea desplaza +1 toda
línea de la SPEC a partir de L241, así que los anclajes `L<n> >= 241` del plan
van +1 (40 líneas de anclaje reancladas). Un anclaje que sigue apuntando a la
coordenada vieja no es un defecto de contenido; `checkQuoteIntegrity` lo lee
como literal ausente y `anchor-resolution` como rango fuera de sección.

**Forma de los bloques `**Tests:**` (11 hallazgos, defecto real del plan).**
El plan declaraba los tests como `- **Tests:** \`path\` — T-A-…` **dentro** del
bloque `Files:`, lo que lo partía, y no contenía ningún bullet de comando. El
contrato (`plan-contract.md:23-28`) y el test del propio checker
(`plan-check.ts` suite: *"block empty (via: alone)"*) exigen el bullet de
comando: `via:` **solo** nunca cierra el bloque. Cada task declara ahora su
banco como `- Test:` y su comando scoped, con `via:` como seam.

**Ninguno de los 25 pasos `Run:` del plan reproduce un segmento de la línea
`**Verification:**`** (medido con el parseo del propio checker: 0 coincidencias).
El único que lo hacía era el Step 5 de Task 10 (`Run: \`make check\`.`); ahora
referencia el entrypoint en vez de copiarlo. El gate canónico sigue siendo el
del cabecero y **solo aparece allí**, que es lo que `header-entrypoint` exige.

**Tres literales añadidos al cuerpo de Task 10** (`pyproject.toml`,
`filterwarnings = ["error"]`, `--strict-markers`) y **23 anclas reexportadas** a
los `**Spec:**` de sus owners: son el coverage que la tabla prometía y los tasks
no declaraban. Ninguno amplía alcance.

**Gate:** `plan_check` → **PASS, 0 findings**. Medido antes: 88 → 38 (reanclar) →
14 (reexportar coverage) → 4 (forma de `**Tests:**`) → 0 (referencia del
entrypoint + literales). Nada commiteado; sin branch ni worktree; `src/` y
`tests/` intactos.

---

## Cierre de R1-03 (post-VERIFY)

- **Implementación:** terminada.
- **VERIFY (conformance review):** **CONFORME CON ERRATAS**.
- **Rango propio de R1-03:** `5b57df1..6258bf9`.
- **`8b8a060`:** commit **posterior y ortogonal** — fix de portabilidad Unicode en macOS
  (rename `esquemas/campaña.py` → `campana.py` + normalización NFC del regresor). Su único
  contacto con R1-03 es una línea de import en `tests/test_aventura_tools.py`; **no** cambia
  la conformidad funcional de R1-03 ni su spec/plan.
- **Gates finales reproducidos** (a HEAD, docs-only no los altera):
  - `python -m pytest -q` → **1863 passed**
  - `python -m ruff check .` → `All checks passed!`
  - `python -m ruff format --check src tests scripts` → `158 files already formatted` (rc=0)
  - `python -m mypy src/dm_agent` → `Success: no issues found in 62 source files`
  - `python scripts/check_perfil.py` → rc=0
  - `python scripts/check_linea_base.py` → rc=0
- **Erratas documentales aplicadas en el cierre** (SPEC §19, v5): C-5 / I-A-8 (el literal
  del diff vacío era insatisfacible frente a R8), C-9 (predicado semántico/AST, no
  substrings) y la firma de §6 (`aventura_id=`). Ver `.scratch/r1-03/wave-7/`.

> **Nota sobre las 61 casillas históricas `- [ ]`.** **No** se marcan masivamente: registran
> el **guion de ejecución TDD** (pasos, no estado alcanzado) y varias describen pasos que el
> plan declara no-commit. El cierre de R1-03 lo declara **esta sección**, no las casillas.
> Ticarlas en bloque afirmaría un estado de ejecución que no es el que las casillas describen.
