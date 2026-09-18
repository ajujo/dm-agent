# R1-04 — Selector persistente de campaña: plan de implementación

> **REQUIRED SUB-SKILL:** Use the subagent-driven-development skill to implement this plan task-by-task.
> Cada wave que modifica código de producto se despacha al subagente `implementer` (AGENTS.md,
> «Política de delegación de implementación»). El orquestador no implementa una wave salvo
> bloqueo explícito del `implementer` o corrección mínima tras un finding reproducido.

**Goal:** Introducir el selector persistente de campaña (`--campaña` > selección persistida >
`campaña_activa` legacy) con el artefacto `storage/seleccion_campana.json`, su escritor único
auditado (G-S), la resolución con precedencia sin fallback silencioso, el cableado de
`SesionInteractiva` y el vínculo sesión↔campaña, **sin** tocar `Campaña` v1, **sin** migrar campañas
heredadas (R1-06), **sin** reparar `meta.json` (R1-05) y **sin** UX interactiva (R9).

**Architecture:** `esquemas/seleccion_campana.py` aporta el modelo versionado
(`{version_schema, campaña_id}`, `extra="forbid"`, gate estricto, sin `actualizado_en`) y
`texto_seleccion_persistido`. `estado/seleccion.py` es el **dueño único** del artefacto: escritor
`guardar_seleccion_de_campaña` (sin forma `*_por_texto`, atómico por `estado/io._escribir_json_atomico`),
lector `cargar_seleccion_de_campaña`, y `ErrorSeleccionInvalida`/`ErrorResolucionCampaña`.
`estado/gestor.py` gana `listar_campañas`/`campañas_ilegibles` (enumeradores del dueño). El
**resolver de precedencia** (contrato en la SPEC §5.2, ubicación decidida aquí) devuelve un resultado
**etiquetado** `(campaña_id, via)`. `nucleo/bucle.py` resuelve en `SesionInteractiva.__init__`,
persiste por el escritor del dueño, emite el aviso legacy por stderr, y comprueba el desajuste de
`--continuar`. `persistencia/sesion.py` gana el registro de apertura con `campaña_id`. `cli.py` gana
`--campaña` y el `except` que convierte los errores de arranque en mensaje + `return 2`.
`tests/test_auditoria_rutas_mutacion.py` gana la categoría **G-S** y `ALLOWLIST_PRIMITIVOS` gana
`estado/seleccion.py`.

**Tech Stack:** Python 3.11, pydantic v2, pytest, ruff, mypy. Sin dependencias nuevas (AGENTS.md §12).

**Spec:** doc/specs/2026-09-17-r1-04-selector-persistente-campana.md

(v11, CERRADA, ronda 10 `APPROVED FOR PLANNING`, 0 BLOCKING.)

**Línea base medida (SPEC §17.1 / §14):** en `ba66634` (fuera del árbol: `git archive ba66634 | tar x
-C /tmp/base-check`, y las sondas con `PYTHONPATH=/tmp/base-check/src` para no resolver el paquete del
workspace — lección N-8 de R1-02), `pytest -q` → **`1863 passed`**, `ruff check .` limpio,
`ruff format --check src tests scripts` → rc=0, `mypy src/dm_agent` limpio, `check_perfil.py` rc=0,
`check_linea_base.py` rc=0.
**Re-verificaciones V-1…V-5 (SPEC §14), asignadas:** V-1 (único lector `campaña_activa`, `test_config.py`
silencioso) **W4 antes de retirar el default**; V-2 (`storage/` gitignorado) **W1**; V-3 (forma del
escritor vs G-L/G-E1/G-L3) **W1**; V-4 (`test_smoke.py:20` único monkeypatch de `_dir_sesiones`) **W5**;
V-5 (no existe `seleccion_campana.json` en `storage/`) **W1**. Cada una se re-ejecuta en el HEAD del
plan y se archiva como `.scratch/r1-04/wave-N/v-<n>.txt`.

**Verification:** `conda activate rpg && pip install -e .[dev] && pytest && ruff check . && ruff format --check src tests scripts && mypy src/dm_agent && python scripts/check_perfil.py && python scripts/check_linea_base.py && make check`

> **Desviación de baseline declarada (deriva de entorno, no de R1-04).** `ruff format --check .`
> (sobre el árbol **íntegro**, incluidos `*.md`) está **rojo en `ba66634`**: `9 files would be reformatted`,
> y los nueve son Markdown ajenos a R1-04 (`AGENTS.md`, cuatro specs cerradas
> `doc/specs/2026-09-{10,12,14,15}-…`, `doc/plans/2026-09-15-r1-03-…`, `.scratch/r1-03/dispatch-w1-t1.md`,
> `docs/ANALISIS_HERMES.md`, `docs/decisiones/0006-…`). Evidencia reproducida fuera del árbol:
> `git archive ba66634 | tar x -C /tmp/base-check && ruff format --check .` → 9. La gate de formato
> de este plan se **acota a `src tests scripts`** (el alcance de `make format`, `Makefile:17`), que es
> **verde en `ba66634`** (`158 files already formatted`, rc=0). Re-formatear los nueve Markdown ajenos
> sería violar AGENTS.md §14/§15 (tocar ficheros de otras fases y specs cerradas). El drift queda
> **fuera de alcance** de R1-04 y se registra aquí. **R-PLAN-1 — RATIFICADA por el autor:** la gate de
> R1-04 es **`python -m ruff format --check src tests scripts`** (SPEC §17 queda acotada a este alcance);
> la razón (Markdown/untracked ajenos hacen rojo el árbol ambiental y están fuera de alcance) se conserva
> documentada aquí. **No se hace housekeeping** de `.qwen/`, `.claude/` ni otros untracked en esta feature.

> **R-PLAN-2 — D-13 (semántica autoritativa, sin relajación).** La semántica es: *toda sesión nueva del
> flujo productivo R1-04 queda vinculada a la campaña resuelta; `campaña_id` aparece en la primera
> línea/registro según D-13; `nueva_sesion`/`SesionInteractiva` lo proporcionan siempre.* `Sesion.crear`
> mantiene `campaña_id` opcional **solo** como **excepción de API interna** para los 71 callers históricos
> de test (demostrados en W6/Task 7 Step 3), y un **guard (T-CLI-14)** prueba que ningún camino productivo
> crea una sesión sin `campaña_id`. **No se cambia la SPEC. No hay desviación en D-13.**

> **R-PLAN-3 — variante del `try` de `cli.py` — ACEPTADA** como detalle de implementación (W4/Task 5
> Step 3), conservando el contrato observable: captura `ErrorSeleccionInvalida`/`ErrorResolucionCampaña`
> donde corresponde, mensaje accionable, `return 2`, **sin traceback** para el usuario, y **sin capturar**
> excepciones inesperadas de forma amplia (el `except` nombra las dos clases, no `Exception`).

> **Registro de cierre del PLAN.** `plan_check` → **PASS, 0 findings** (el gate mecánico que
> «estampa» el plan para implement-start). Las tres decisiones R-PLAN-1/2/3 quedan **cerradas** y se
> registran en `## Ratificaciones del PLAN R1-04 (cerradas)` de `.scratch/r1-04/README.md`.

**Ticket:** R1-04

**Base de rama (línea base):** `ba66634`. **SPEC cerrada (HEAD de partida del plan):** `ff3b2cf`
(`docs: fija la SPEC de R1-04 para planificación`).

---

## Reglas de ejecución de este plan (no negociables)

Salen de la SPEC §13.1, §8.2 y de AGENTS.md §4/§4.1. Un implementador que las ignore reproduce el
bloqueante F1/F2/F3 de la trayectoria de revisión de la SPEC.

1. **Decisión de integración aplicada (SPEC §13.1, elección registrada): patrón R1-02.**
   Cada wave termina con la suite **completa** verde. Los RED se **ejecutan y archivan antes** de
   escribir la implementación, y **ningún commit del plan es deliberadamente rojo**. La SPEC §13.1
   describía pasos A/B/C con un HEAD candidato a verde en C; este plan **reordena el empaquetado**
   (es lo único que cambia) para que **cada** wave sea autosuficiente y verde, que es lo que hace
   falta para delegar cada una a un `implementer`. El primer HEAD verde es el de W0.
   **Operacionalización (NB-3):** el paso «verde» de **cada** wave W0–W7 no basta con el banco
   tocado: antes del commit, el implementer ejecuta la **entrada de la cabecera
   `**Verification:**`** (suite completa + `ruff check .` + `ruff format --check src tests scripts`
   + `mypy` + `check_perfil` + `check_linea_base`, sin `pip install`) y la archiva como
   `.scratch/r1-04/wave-N/verde-suite.txt`. **El formato se acota a `src tests scripts`** (alcance de
   `make format`) porque `ruff format --check .` está rojo en la base por Markdown ajeno (ver desviación
   de baseline arriba). W8 la ejecuta como gate final. Sin ese archivo, la wave no cierra. Dentro de
   las tareas solo se citan los bancos nuevos o tocados (para no repetir el entrypoint de cabecera).
2. **Archivos de evidencia (obligatorios).** Directorio de trabajo: `.scratch/r1-04/wave-N/`.
   **Nota (N-2 de la ronda 2):** `.scratch/` **no** está gitignorado y el repo versiona su evidencia
   (precedente `65b6092` de R1-03: «archiva la evidencia de las waves 6 y 7»). La evidencia es
   **fuera del árbol de producto** (`src/`+`tests/`), pero **sí** se commitea: W8 incluye un commit
   de evidencia, de modo que un revisor futuro pueda leerla desde la rama. Se archiva, con salida
   **literal** pegada:
   - `red-<id>.txt` — el comando y el rojo de cada caso antes de implementarlo;
   - `verde-<id>.txt` — el mismo comando tras la wave;
   - `verde-suite.txt` (**obligatorio por wave**, regla 1) — la entrada de cabecera
     `**Verification:**` completa;
   - `c2-ast-src.txt` (**producido en W0**, guarda C-2 sobre `Campaña` v1), `c9-diff.txt`
     (**producido en W8**), `gs-experimentos.txt` (W1) — evidencia de C-2/C-9 y de los negros
     de G-S;
   - `linea-base.txt` — salida de `python scripts/check_linea_base.py` (**rc=0**, sin re-anclar);
   - `v-<n>.txt` — cada re-verificación V-1…V-5 de la SPEC §14, en su wave (regla 1 del encabezado);
   - `format-drift.txt` — salida de `ruff format --check .` (árbol íntegro) reproducida sobre
     `git archive ba66634` (los 9 Markdown ajenos), base documental de R-PLAN-1 (W8, regla 1).
   Un green sin su archivo no cierra la tarea.
3. **Ninguna sonda dentro del repo.** Toda copia de `src/`+`tests/` para refutar va bajo `/tmp`.
   La **copia de auditoría en tests** se hace con `shutil.copytree` (patrón del repo,
   `_montar_copia` en `tests/test_auditoria_rutas_mutacion.py:1281-1300`); `git archive HEAD | tar x
   -C /tmp/c` es una **sonda manual del orquestador o del implementer que la necesite** (p. ej. W5
   Step 2), no código de test (regla 4 prohíbe
   `subprocess.*`). Causa verificada en R1-02 (N-8) y R1-03 (§9.4): `SRC` y los `rglob("*.py")` ven
   dos definiciones del mismo escritor y producen rojos sin violación. Aplica a los **cuatro negros
   de G-S**, que montan copia del árbol.
4. **Prohibido en los bancos NUEVOS de R1-04:** `pytest.mark.parametrize` para fingir variantes,
   `xfail`, `skip`, `importorskip`, `# noqa`, `subprocess.*`, `warnings.*` (regla de supresión del
   repo; R0-04 las mide como regresión, `scripts/_regreso/reglas.py`). El alcance es **solo** los
   bancos que crea este plan: el auditor `tests/test_auditoria_rutas_mutacion.py` **ya contiene**
   `@pytest.mark.parametrize` (`:981`) y W1 lo **edita**; «limpiarlo» sería una regresión bajo R0-04
   (una supresión preexistente no se toca). Y prohibido lanzar `dm-agent` como subproceso para
   probar la CLI: la verificación es por **importación de `main`/`SesionInteractiva` con
   `http_client` y `storage_dir` inyectados**.
5. **Cada negro abre con aserto de montaje.** Un negro que colapsa a `assert True` no cuenta como
   refutación. El patrón del repo es `_montar_copia`/`_renombrar_por_derivación` sobre copia en
   `/tmp`.
6. **Los asertos de bytes usan el texto del dueño:** `texto_seleccion_persistido`
   (`esquemas/seleccion_campana.py`), **no** `model_dump_json()` del llamador. El predicado de
   escritura es sobre bytes exactos + ausencia de `.tmp`.
7. **Límites duros de alcance (SPEC §0.3, §4.4, §5.7).** Prohibido: cualquier campo nuevo en
   `Campaña` (cero bump de `VERSION_ESQUEMA_CAMPAÑA`, cero `scripts/migraciones/`, cero toque de
   `storage/`; SPEC §0.3.1); registrar/migrar campañas heredadas (R1-06); reparar `meta.json`
   (R1-05); menú/listado interactivo (R9); escribir `config/proyecto.json` en runtime (cero
   escrituras); tocar `estado/transicion.py`, `esquemas/campana.py`, `src/dm_agent/config/validacion.py`
   (cero cambios, C-9); ninguna tool `campaña.*`; ninguna skill.
8. **G-S es una condición de parada, no una incomodidad.** Si la implementación llegara a necesitar
   añadir `guardar_seleccion_de_campaña` a `ESCRITORES_ESTADO_DE_CAMPAÑA`, o a `_ESCRITORES_SIN_EVENTO`,
   o cualquier tabla humana del auditor, **el diseño está mal**: hay que reabrir la SPEC, no ampliar
   la tabla (SPEC §4.3, §8.1, D-3). Lo mismo si `check_linea_base.py` exigiera re-anclar.
9. **El aviso legacy lo emite el BORDE, no el resolver.** `resolver_campaña` devuelve un valor, no
   imprime (SPEC §5.2.1, §6.1). El borde (`SesionInteractiva`) conoce la vía por el resultado
   **etiquetado** `(campaña_id, via)` (SPEC §6.1, F1/F2 de la ronda 10), sin releer la selección.
10. **Un solo sitio de resolución.** El resolver de precedencia **no** se duplica en `cli.py`
    (SPEC §5.4.1/N4, A-2): `cli.py` solo pasa `--campaña` y captura errores; `SesionInteractiva.__init__`
    resuelve, persiste y fija `self.campaña_id`.
11. **`Campaña` v1 y sus tests no se tocan** (C-2): `tests/test_campaña_esquema.py` debe seguir verde
    **sin cambios**.

---

## Mapa de waves

| wave | contenido | casos que verdea | rojo archivado | punto exacto de vuelta al verde |
|---|---|---|---|---|
| **W0** | `esquemas/seleccion_campana.py`: modelo versionado + `texto_seleccion_persistido` | T-ES-1..T-ES-5 | `tests/test_seleccion_esquema.py` (`ModuleNotFoundError` del módulo) | final de Tarea 1 — commit W0 |
| **W1** | `estado/seleccion.py` (escritor/lector/errores) + `ALLOWLIST_PRIMITIVOS` + **G-S** (blanco + negros) | T-SEL-1..T-SEL-6, T-AUD (G-S) | `tests/test_seleccion_estado.py` (`ModuleNotFoundError`) | final de Tarea 2 — commit W1 |
| **W2** | `estado/gestor.py`: `listar_campañas` + `campañas_ilegibles` | T-RES-1, T-RES-2 | `tests/test_campanas_enumeracion.py` (`AttributeError`) | final de Tarea 3 — commit W2 |
| **W3** | resolver de precedencia (`(campaña_id, via)`) + `validar_registrada` | T-RES-3..T-RES-8 | `tests/test_campana_resolver.py` (`ModuleNotFoundError`/`NameError`) | final de Tarea 4 — commit W3 |
| **W4** | `cli.py` `--campaña` y `except` (mensaje y `return 2`, sin traza); `SesionInteractiva` resuelve, **retira el default legacy de `bucle.py:258`** y **persiste** | T-CLI-1, T-CLI-1b, T-CLI-2, T-CLI-6, T-CLI-7, T-CLI-8, T-CLI-13 | `tests/test_cli_campana.py` (`SystemExit`/`TypeError`) | final de Tarea 5 — commit W4 |
| **W5** | `SesionInteractiva`: **confirma** la estabilidad de `campaña_id` (I-R1-04-1) y la ortogonalidad con `--nueva`/`--continuar` (test-only; el producto lo dejó W4) | T-CLI-3 (guarda), T-CLI-4, T-CLI-5 | `tests/test_bucle_campana.py` (rojo sobre copia pre-W4) | final de Tarea 6 — commit W5 |
| **W6** | vínculo sesión↔campaña: `Sesion.crear` + registro de apertura + desajuste de `--continuar` + guard T-CLI-14 (ningún camino productivo sin campaña) | T-CLI-9, T-CLI-10, T-CLI-11, T-CLI-14 + re-baseline medido de `tests/test_sesion_jsonl.py`/`tests/test_agente_minimo.py`/`tests/test_cli.py` si procede | `tests/test_sesion_campana.py` (`TypeError` de `crear`) | final de Tarea 7 — commit W6 |
| **W7** | degradación de `campaña_activa`: aviso legacy por stderr (D-14) y frontera R1-05/R1-06/R9 (el retiro del default legacy lo hizo W4) | T-CLI-12 | rojo archivado del aviso (ejecución sobre HEAD) | final de Tarea 8 — commit W7 |
| **W8** | documentación normativa, `ARQUITECTURA`/`BACKLOG`/`memoria`, doc del esquema + gates finales (C-9, `check_linea_base.py`, conformance) | ninguno (docs y gates) | C-9 archivado | final de Tarea 9 — gates completos; **commit W8** |

**Nueve waves, nueve tareas, diez commits** (nueve de wave + uno de evidencia), **cero commits rojos.** El empaquetado difiere del «A/B/C»
de la SPEC §13.1 solo en granularidad; la **secuencia** respeta el orden de dependencias real
(`esquema → escritor → enumeradores → resolver → CLI/persistencia → bucle → sesión → legacy → docs`).
Cada wave es un commit **verde** con su rojo archivado, según la decisión R1-02 registrada. Cada
wave tiene **una** tarea que hace el RED y la implementación juntos (así el rojo y el verde viven en
el mismo commit y ninguna wave toca dos veces el mismo fichero).

**Dependencia entre waves (grafo):**

```
W0 ──► W1 ──► W3 ──► W4 ──► W5 ──► W6 ──► W7 ──► W8
        │       ▲
        └──► W2 ┘
```

- W0 (esquema) es prerequisito de W1 (escritor usa el modelo) y de W3 (resolver lee el modelo).
- W2 (enumeradores en `gestor.py`) es prerequisito de W3 (`validar_registrada` usa `cargar_campaña`
  y los enumeradores para los mensajes).
- W1 y W2 son independientes entre sí (pueden ir en cualquier orden); se fijan W1→W2 por cercanía
  de capa.
- W4 depende de W3 (resolver) y W1 (escritor); W5/W6/W7 dependen de W4.
- W8 depende de las ocho anteriores (documenta el estado final).

---

## Wave 0 — el schema del artefacto de selección

Solo: el modelo pydantic, su serializador y su banco. Nada lee ni escribe todavía.

### Task 1: Schema `esquemas/seleccion_campana.py` y su banco

**TDD scenario:** New feature — el rojo se escribe y se archiva antes del código.

**Spec:** doc/specs/2026-09-17-r1-04-selector-persistente-campana.md § "4.6 Schema del artefacto (decisión cerrada D-4)" L643-L700, § "13.3 Casos (mínimos)" L1273-L1340

**Files:**
- Create: `tests/test_seleccion_esquema.py`
- Create: `src/dm_agent/esquemas/seleccion_campana.py`
- Modify: `src/dm_agent/esquemas/__init__.py`
- Test: `tests/test_seleccion_esquema.py`

**Tests:**
- `python -m pytest tests/test_seleccion_esquema.py -q`

- [ ] **Step 1: Escribir T-ES-1..T-ES-5** (sin `parametrize`, imports a nivel de módulo)

  - **T-ES-1** — round-trip: `texto_seleccion_persistido(modelo)` es contrato; `model_validate_json`
    recupera el modelo y el texto round-tripea byte a byte (patrón `tests/test_campaña_esquema.py:75-85`).
  - **T-ES-2** — `version_schema=2` y `=0` ⇒ `ValidationError` que nombra «migración» (rechaza
    arriba y abajo, patrón `tests/test_campaña_esquema.py:64-72`).
  - **T-ES-3** — campo de más (`aventura_activa_id="x"`) ⇒ `ValidationError` (`extra="forbid"`).
  - **T-ES-4** — nombre simple: `"a/b"`, `"../evil"`, `"/abs"`, `"."`, `".."` ⇒ `ValidationError`
    «nombre simple»; **separado**, `""` ⇒ `ValidationError` de `CadenaNoVacia` («no puede estar
    vacío», `src/dm_agent/esquemas/comun.py:10-13`). Los dos casos se asertan **por separado**
    (SPEC §13.3 H-5).
  - **T-ES-5** — `set(model.model_fields) == {"version_schema", "campaña_id"}`: **no** existe
    `actualizado_en` (D-4).

- [ ] **Step 2: Ejecutar y archivar el rojo**

  Run: `python -m pytest tests/test_seleccion_esquema.py -q`
  Expected: FAIL — `ModuleNotFoundError: dm_agent.esquemas.seleccion_campana`.
  Archivo: `.scratch/r1-04/wave-0/red-t-es.txt` con el comando y la salida literal.

- [ ] **Step 3: Crear el modelo**

  Modelo **nuevo** (no reusa `Campaña`), con:
  - `class CampañaSeleccionada(BaseModel)` con `model_config = ConfigDict(extra="forbid")`;
  - `VERSION_ESQUEMA_SELECCION = 1`;
  - `version_schema: int = VERSION_ESQUEMA_SELECCION`;
  - `campaña_id: CadenaNoVacia` con un `field_validator` que **replica la regla de nombre simple**
    de `Campaña._validar_id` (`src/dm_agent/esquemas/campana.py:52-79`): `partes = Path(valor).parts`
    y rechazo si `len(partes) != 1 or partes[0] != valor or partes[0] in {".", ".."}`;
  - un `model_validator(mode="after")` que rechaza `version_schema != VERSION_ESQUEMA_SELECCION`
    nombrando «migración» (patrón `Campaña._validar_version`, `src/dm_agent/esquemas/campana.py:112-127`).
  - `def texto_seleccion_persistido(seleccion: CampañaSeleccionada) -> str` que devuelve
    `seleccion.model_dump_json(indent=2)` (dueño del formato, patrón `texto_meta_persistido`).

  **Nota de nombre (SPEC N1):** el módulo es **ASCII** (`seleccion_campana.py`), por el rename
  `8b8a060`. **No** se replica el validador importándolo de `campana.py` (evita acoplamiento);
  se replica la **regla**, como hace el propio repo.

- [ ] **Step 4: Reexportar en `esquemas/__init__.py`**

  Añadir `CampañaSeleccionada`, `VERSION_ESQUEMA_SELECCION` y `texto_seleccion_persistido` a imports
  y `__all__`.

- [ ] **Step 5: Ejecutar el banco y archivar el verde + C-2**

  Run: `python -m pytest tests/test_seleccion_esquema.py -q`
  Expected: PASS. Archivo: `.scratch/r1-04/wave-0/verde-t-es.txt`.
  **C-2 (evidencia `c2-ast-src.txt`):** archiva el volcado AST de `src/dm_agent/esquemas/campana.py`
  que prueba que `Campaña` v1 conserva exactamente cuatro campos y `VERSION_ESQUEMA_CAMPAÑA == 1`
  (R1-04 no lo toca).

- [ ] **Step 6: Commit W0**

  `feat: versiona el esquema del artefacto de selección`

---

## Wave 1 — el escritor único del artefacto y G-S

Solo: `estado/seleccion.py` (escritor/lector/errores), su banco y la guarda G-S con sus negros.
No toca `gestor.py` (eso es W2) ni el resolver (W3).

### Task 2: `estado/seleccion.py`, allowlist y G-S

**TDD scenario:** New feature — rojo archivado antes del código.

**Spec:** § "4.3 Escritor, owner único y relación con las guardas" L545-L616, § "8.2 Guard nuevo de R1-04: categoría «estado de selección de proyecto sin evento»" L1087-L1128, § "13.3 Casos (mínimos)" L1273-L1340

**Files:**
- Create: `tests/test_seleccion_estado.py`
- Create: `src/dm_agent/estado/seleccion.py`
- Modify: `tests/test_auditoria_rutas_mutacion.py`
- Test: `tests/test_seleccion_estado.py`
- Test: `tests/test_auditoria_rutas_mutacion.py`

**Tests:**
- `python -m pytest tests/test_seleccion_estado.py -q`
- `python -m pytest tests/test_auditoria_rutas_mutacion.py -q`

- [ ] **Step 1: Escribir T-SEL-1..T-SEL-6**

  - **T-SEL-1** — ausente ⇒ `cargar_seleccion_de_campaña(raiz)` devuelve `None`.
  - **T-SEL-2** — fichero no-JSON ⇒ `ErrorSeleccionInvalida` nombrando la ruta.
  - **T-SEL-3** — `version_schema=2` en disco ⇒ `ErrorSeleccionInvalida` «migración».
  - **T-SEL-4** — `campaña_id="a/b"` en disco ⇒ `ErrorSeleccionInvalida` «nombre simple».
  - **T-SEL-5** — escritura atómica: tras `guardar_seleccion_de_campaña` no queda `*.tmp` en `raiz`;
    el contenido es **exactamente** `texto_seleccion_persistido(modelo)`.
  - **T-SEL-6** — sobrescritura permitida: segunda escritura cambia el id; un solo fichero.

  Con un `tmp_path` como `raiz` (fixture aislada, AGENTS.md §16: nunca `storage/`).

- [ ] **Step 2: Escribir G-S en el auditor (blanco y cuatro negros)**

  Añadir a `tests/test_auditoria_rutas_mutacion.py`:
  - **Blanco G-S:** exactamente un módulo (`estado/seleccion.py`) escribe la ruta; exactamente una
    ruta del árbol es `seleccion_campana.json`; el escritor termina en `_escribir_json_atomico`;
    ningún otro módulo escribe esa ruta; el nombre no está en `ESCRITORES_ESTADO_DE_CAMPAÑA` ni en
    `ESCRITORES_ESTADO`/`ESCRITORES_AUTORIZADOS`. **La derivación clave sobre la ruta, no sobre
    menciones (N1):** G-S persigue el **valor de ruta pasado a `_escribir_json_atomico`** (el camino
    de escritura), nunca cualquier aparición del literal `seleccion_campana.json` en el árbol: el
    aviso de D-14 (W7) menciona el nombre en `nucleo/bucle.py` y **no** debe contar como segunda
    ruta. **No** puede ser rama sujeta al `ALLOWLIST_PRIMITIVOS` global (sería ciega a
    `estado/seleccion.py`); se implementa como **test dedicado** que lee el módulo por AST/rglob
    (patrón `_permitidores_escribir_sin_log`, `:532-558`).
  - **Negro 1 (segundo escritor no autorizado):** inyectar en copia `/tmp` un segundo módulo que
    escriba el artefacto ⇒ G-S marca.
  - **Negro 2 (escape por primitivo):** inyectar en copia `/tmp` un módulo que importe
    `_escribir_json_atomico` y escriba **`seleccion_campana.json`** sin pasar por
    `estado/seleccion.py` ⇒ R4 (import) o G-S (ruta) marcan; el test aserta **cuál** marca, para que
    la guarda no sea vacua (SPEC §8.2).
  - **Negro 3 (tablas intactas):** inyectar `guardar_seleccion_de_campaña` en
    `ESCRITORES_ESTADO_DE_CAMPAÑA` ⇒ la igualdad del vocabulario (`:2746`) o `len == 6` (`:2748`)
    marca; y para `AUTORIZADOS_A_ESCRIBIR` inyecta además una **llamada ajena** a un escritor del
    dueño (que sí dispara G-L), porque G-L2 sola no da rojo (H-2).
  - **Negro 4 (hueco de la exención):** el módulo del dueño (`estado/seleccion.py`) escribe **otra
    ruta** (p. ej. `fichas/*.json`) o define un `*_por_texto` ⇒ G-S marca (el allowlist global lo
    exime de R1–R8/GL, y sin este negro el módulo quedaría sin cobertura).
  - Cada negro abre con aserto de montaje (regla 5).

- [ ] **Step 3: Ejecutar y archivar el rojo**

  Run: `python -m pytest tests/test_seleccion_estado.py -q`
  Expected: FAIL — `ModuleNotFoundError: dm_agent.estado.seleccion`.
  Run: `python -m pytest tests/test_auditoria_rutas_mutacion.py -q`
  Expected: FAIL — G-S no existe o el blanco falla.
  Archivo: `.scratch/r1-04/wave-1/red-t-sel.txt`, `red-g-s.txt`.

- [ ] **Step 4: Crear el módulo `estado/seleccion.py`**

  - `RUTA_SELECCION = "seleccion_campana.json"` y helper `ruta_seleccion(raiz_storage) -> Path`
    (prohibido que el literal se disperse; G-S lo deriva).
  - `def cargar_seleccion_de_campaña(raiz_storage: Path) -> CampañaSeleccionada | None`: ausente ⇒
    `None`; no-JSON/schema/versión/`campaña_id` inválido ⇒ `ErrorSeleccionInvalida` nombrando ruta y
    causa.
  - `def guardar_seleccion_de_campaña(raiz_storage: Path, seleccion: CampañaSeleccionada) -> Path`:
    valida con round-trip `texto_seleccion_persistido` **antes** de escribir y llama a
    `estado/io._escribir_json_atomico` (import del primitivo; por eso entra al allowlist).
  - `class ErrorSeleccionInvalida(ErrorEstado)` (familia (a), SPEC §4.6/D-10) y
    `class ErrorResolucionCampaña(ErrorEstado)` (familia (b); la usa W3/W4/W6, se define aquí porque
    es error de esta capa).

  **Nombre (D-3):** `guardar_seleccion_de_campaña`, **sin** forma `*_por_texto`. **No** entra en
  `ESCRITORES_ESTADO_DE_CAMPAÑA` ni en `AUTORIZADOS_A_ESCRIBIR` ni define ninguna función de `GestorEstado`.

- [ ] **Step 5: Añadir al allowlist**

  `ALLOWLIST_PRIMITIVOS` (`tests/test_auditoria_rutas_mutacion.py:74-87`) gana `estado/seleccion.py`.
  **Alternativa registrada (SPEC §4.3):** si el implementador prefiere exención por regla
  (`allowlist_por_regla["R4"]`), la usa y entonces G-S puede ser más laxa; el plan elige la
  exención **global y G-S** (menor diff) y lo deja escrito en el test.

- [ ] **Step 6: Ejecutar banco y auditoría y archivar el verde**

  Run: `python -m pytest tests/test_seleccion_estado.py tests/test_auditoria_rutas_mutacion.py -q`
  Expected: PASS (blanco G-S verde; los cuatro negros, en su forma de experimento, marcan).
  Archivo: `.scratch/r1-04/wave-1/verde-t-sel.txt`, `gs-experimentos.txt`.
  Además, `python scripts/check_linea_base.py` se ejecuta y se archiva en `linea-base.txt`
  (debe dar rc=0, sin re-anclar).
  **V-2 / V-3 / V-5 (SPEC §14):** ejecuta y archiva `v-2.txt` (`git check-ignore` sobre `storage/`),
  `v-3.txt` (el nombre `guardar_seleccion_de_campaña` no tiene forma `*_por_texto` y el módulo no
  está en las tablas de campaña) y `v-5.txt` (`ls storage/*.json` → sin `seleccion_campana.json`).

- [ ] **Step 7: Commit W1**

  `feat: añade el escritor único del artefacto y la guarda G-S`

---

## Wave 2 — enumeración de campañas registradas

Solo: `estado/gestor.py` gana las dos funciones de enumeración. No toca el resolver ni la CLI.

### Task 3: `listar_campañas` y `campañas_ilegibles` en `gestor.py`

**TDD scenario:** New feature — rojo archivado antes del código.

**Spec:** § "5.1 Enumeración de campañas (interna)" L710-L740, § "8.3 Precedente de enumeración" L1133-L1149

**Files:**
- Create: `tests/test_campanas_enumeracion.py`
- Modify: `src/dm_agent/estado/gestor.py`
- Test: `tests/test_campanas_enumeracion.py`

**Tests:**
- `python -m pytest tests/test_campanas_enumeracion.py -q`

- [ ] **Step 1: Escribir T-RES-1 y T-RES-2**

  - **T-RES-1** — montar en `tmp_path/campañas/`: una registrada (con `meta.json` válido por
    `escribir_meta_por_texto`), una legacy (dir sin `meta.json`), una corrupta (`meta.json` no-JSON).
    `listar_campañas()` devuelve **solo** la registrada; `campañas_ilegibles()` devuelve la `Path`
    de la corrupta (la legacy **no** aparece en ninguna de las dos).
  - **T-RES-2** — crear `tmp_path/seleccion_campana.json` (fichero suelto en la raíz de storage) y
    asertar que **no** aparece en `listar_campañas()`.

- [ ] **Step 2: Ejecutar y archivar el rojo**

  Run: `python -m pytest tests/test_campanas_enumeracion.py -q`
  Expected: FAIL — `AttributeError: 'GestorEstado' object has no attribute 'listar_campañas'`.
  Archivo: `.scratch/r1-04/wave-2/red-t-res-1-2.txt`.

- [ ] **Step 3: Implementar las dos funciones de enumeración**

  Junto a `listar_fichas`/`aventuras_ilegibles`:
  - `def listar_campañas(self) -> list[str]`: globa **directorios** bajo `self.raiz / "campañas"`
    (o `iterdir()` filtrando `is_dir()`), intenta `cargar_campaña` en cada uno, devuelve `sorted`
    de los legibles; un directorio sin `meta.json` o ilegible se omite (tolerante).
  - `def campañas_ilegibles(self) -> list[Path]`: devuelve las `Path` de `meta.json` de campañas
    que existen y **no** se entienden (`ErrorEstadoInvalido`), patrón `aventuras_ilegibles`
    (`src/dm_agent/estado/gestor.py:416`). **`list[Path]`, no `list[tuple]`** (F7/H-4).

  No duplica la lógica de `cargar_campaña` (§5.3): la **usa**.

  **Consumidor productivo (N8, AGENTS.md §15):** estas dos funciones **no** son decorativas. Su consumidor
  en R1-04 es el **mensaje accionable de resolución**: cuando el paso 1 o 2 falla, el error nombra
  las campañas **registradas** disponibles (`listar_campañas()`) y, si hay corruptas, las señala
  (`campañas_ilegibles()`), reusando el canal de denuncia del repo (§5.5, R-7). La SPEC los declara
  «selector interno para validar y para mensajes accionables» (§5.1); el resolver de W3 los invoca
  **solo** en la construcción del mensaje de error, no en la decisión de precedencia.

- [ ] **Step 4: Ejecutar el banco y archivar el verde**

  Run: `python -m pytest tests/test_campanas_enumeracion.py -q`
  Expected: PASS. Archivos `verde-t-res-1-2.txt`.

- [ ] **Step 5: Commit W2**

  `feat: enumera las campañas registradas en GestorEstado`

---

## Wave 3 — el resolver de precedencia

Solo: el resolver y `validar_registrada`. Contrato fijo (SPEC §5.2), ubicación decidida aquí:
módulo nuevo `src/dm_agent/estado/resolucion_campana.py` (capa `estado/`, junto al artefacto; no se
exporta en `__init__.py`, no es tool, no entra al allowlist — A-2, SPEC §8.3).

### Task 4: el resolver de precedencia

**TDD scenario:** New feature — rojo archivado antes del código.

**Spec:** § "5.2 Algoritmo de resolución" L745-L784, § "5.3 La regla de oro: nunca fallback silencioso" L789-L809, § "6.1 Excepción legacy, acotada" L960-L991, § "6.2 Si el legacy falta" L996-L1000

**Files:**
- Create: `tests/test_campana_resolver.py`
- Create: `src/dm_agent/estado/resolucion_campana.py`
- Test: `tests/test_campana_resolver.py`

**Tests:**
- `python -m pytest tests/test_campana_resolver.py -q`

- [ ] **Step 1: Escribir T-RES-3..T-RES-8** (casos separados, sin `parametrize`)

  - **T-RES-3 (CORE)** — `--campaña` inexistente y `campaña_activa` válida ⇒ **error**, no fallback.
  - **T-RES-4 (CORE)** — selección persistida que apunta a legacy o corrupta y `campaña_activa`
    válida ⇒ **error**, no fallback.
  - **T-RES-5** — sin `--campaña`, sin selección, con `campaña_activa` ⇒ vía `legacy`, tolerante a
    no registrada (aviso aparte); **C-10 (nivel resolver):** el resolver devuelve la vía `legacy` **sin**
    crear `storage/seleccion_campana.json` y **sin** escribir `meta.json` (la campaña sigue sin
    registrar). El aserto «tras el arranque» completo es de T-CLI-12 en W7 (N4 de la ronda 5).
  - **T-RES-6** — sin las tres ⇒ `(None, "ninguna")`; D-6 lo convierte en error el llamador.
  - **T-RES-7** — precedencia completa en los tres órdenes: `--campaña` > persistida > legacy.
  - **T-RES-8** — `--campaña <id legacy existente>` ⇒ `ErrorResolucionCampaña` cuyo mensaje contiene
    «no registrada» y «migración (R1-06)» (aserción de **subcadena**, F3/C-13), **no** arranca.

- [ ] **Step 2: Ejecutar y archivar el rojo**

  Run: `python -m pytest tests/test_campana_resolver.py -q`
  Expected: FAIL — `ModuleNotFoundError: dm_agent.estado.resolucion_campana`.
  Archivo: `.scratch/r1-04/wave-3/red-t-res-3-8.txt`.

- [ ] **Step 3: Implementar el contrato**

  - `@dataclass(frozen=True) class ResultadoResolucion` con `campaña_id: str | None` y
    `via: Literal["explicita","persistida","legacy","ninguna"]` (SPEC §6.1, F1/F2 ronda 10: el
    resultado es **etiquetado**, no `str | None`).
  - `def resolver_campaña(gestor, raiz_storage, proyecto, *, campaña_explicita) -> ResultadoResolucion`:
    - paso 1: si `campaña_explicita is not None`, `validar_registrada(gestor, campaña_explicita)`
      ⇒ `(id, "explicita")`; inválida ⇒ `ErrorResolucionCampaña`.
    - paso 2: `sel = cargar_seleccion_de_campaña(raiz_storage)` (**una sola lectura**); si `None`,
      ir a 3; si inválida ⇒ `ErrorSeleccionInvalida` (no fallback); si válida,
      `validar_registrada(gestor, sel.campaña_id)` ⇒ `(id, "persistida")`.
    - paso 3: `campaña_activa = proyecto.get("campaña_activa")`; si existe ⇒
      `(campaña_activa_legacy(gestor, campaña_activa), "legacy")`; si no ⇒ `(None, "ninguna")`.
    - El resolver **no imprime** y **no** levanta por `None` (§5.2.1).
  - `def validar_registrada(gestor, id) -> str`: reusa `cargar_campaña`; ausente ⇒
    `ErrorResolucionCampaña` «campaña no encontrada»; legacy ⇒ «no registrada; requiere migración
    (R1-06)»; corrupta ⇒ «`meta.json` ilegible; reparación pendiente (R1-05)»; registrada ⇒ `id`.
  - `def campaña_activa_legacy(gestor, id) -> str`: la vía tolerante del paso 3 (no exige
    `meta.json`), **marcada** como legacy/deprecada (nombre y comentario) para que su retirada sea
    un `grep` (§6.1, §6.4).

  **Prohibido** (SPEC §8.3/A-2): exportarlo en `esquemas/__init__.py` o `estado/__init__.py`; es
  función de módulo, no tool, no entra al allowlist.

- [ ] **Step 4: Ejecutar el banco y archivar el verde**

  Run: `python -m pytest tests/test_campana_resolver.py -q`
  Expected: PASS. Archivos `verde-t-res-3-8.txt`.

- [ ] **Step 5: Commit W3**

  `feat: resuelve la campaña con precedencia explícita`

---

## Wave 4 — CLI `--campaña`, persistencia y errores de arranque

Solo: `cli.py` gana `--campaña` (y nada más, A-3) y el `except`; `SesionInteractiva` gana el
parámetro `campaña` y **persiste** tras resolver. No toca el vínculo de sesión (W6) ni el aviso
legacy (W7).

### Task 5: `--campaña`, persistencia y errores sin traza

**TDD scenario:** New feature — rojo archivado antes del código.

**Spec:** § "5.4 Contrato de `--campaña`" L812-L873, § "5.4.1 `--campaña` **persiste** la selección (F1)" L814-L840, § "7. Contrato de `SesionInteractiva`" L1035-L1054

**Files:**
- Create: `tests/test_cli_campana.py`
- Modify: `src/dm_agent/cli.py`
- Modify: `src/dm_agent/nucleo/bucle.py`
- Test: `tests/test_cli_campana.py`

**Tests:**
- `python -m pytest tests/test_cli_campana.py -q`

- [ ] **Step 1: Escribir los casos** (con `tmp_path` como `storage_dir`/`config_dir`; sin subproceso)

  - **T-CLI-1** — `--campaña` sin argumento ⇒ `SystemExit` (argparse). **T-CLI-1b (C-19):** el parser
    **no** acepta `--campana` (el alias ASCII no existe en R1-04), con aserto sobre
    `parser._option_string_actions` o `parse_args(["--campana", "x"])` ⇒ `SystemExit`.
  - **T-CLI-2** — `--campaña <id registrada>` ⇒ `SesionInteractiva.campaña_id == id` **y** el
    artefacto queda escrito con ese id. **C-1:** leer los **bytes** del `config/proyecto.json`
    **inyectado** (`config_dir=tmp_path`) antes y después del arranque y asertar que son idénticos;
    la gate fuerte de C-1 es el `git diff config/proyecto.json` del repo real (fila C-1 de la matriz).
  - **T-CLI-6 (C-15)** — `--campaña <inexistente>` ⇒ `main` devuelve **2**, imprime «No se pudo
    iniciar» y **no** imprime `Traceback`; espejo de `tests/test_cli.py:102-108`.
  - **T-CLI-7 (D-11)** — si la escritura del artefacto falla tras resolver, el arranque falla con
    `ErrorResolucionCampaña`; **no** arranca sin persistir. **Inyección del fallo (N6):** NO usar
    `chmod` (bajo root/macOS no bloquea); la vía **primaria** es pasar una `raiz_storage` cuyo padre
    sea un **fichero** (no directorio), que falla determinístamente; alternativa: `monkeypatch` del
    símbolo **en el módulo que lo usa** (no re-vincula una importación absoluta) para que levante
    `OSError`.
  - **T-CLI-8** — `--campaña <id registrada>` **crea** `storage/seleccion_campana.json`; un segundo
    arranque sin `--campaña` resuelve por el paso 2 con ese id.
  - **T-CLI-13 (A-1)** — la ruta escrita es ASCII; no existe el fichero con la enie en el nombre.

  Nota: `cli.main` construye `SesionInteractiva` sin `config_dir`; para inyectar `tmp_path` los casos
  **construyen `SesionInteractiva`** con `config_dir`/`storage_dir`/`http_client` y llaman a los
  funciones, o hacen `monkeypatch` de `cli.SesionInteractiva`. **No** se lanza ningún subproceso.

- [ ] **Step 2: Ejecutar y archivar el rojo**

  Run: `python -m pytest tests/test_cli_campana.py -q`
  Expected: FAIL — `SystemExit`/`TypeError` (`--campaña` no existe; `campaña=` no es parámetro).
  Archivo: `.scratch/r1-04/wave-4/red-t-cli.txt`.

- [ ] **Step 3: `cli.py`**

  - Añadir `--campaña` (dest `campaña`, metavar `ID`; **exige argumento**; no mutex con
    `--nueva`/`--continuar`). **Sin** alias `--campana` (A-3).
  - Pasar `campaña=args.campaña` a `SesionInteractiva`.
  - **Variante fija (F2 de la ronda 4, SPEC §5.6.1 L924 pide al PLAN decidir):** el `try` de
    `cli.py` se **amplía para cubrir también el despacho** `--nueva`/`--continuar` (hoy fuera,
    `cli.py:50-53`), de modo que un `ErrorResolucionCampaña` (o `ErrorSeleccionInvalida`) levantado
    en `continuar_ultima` sale como mensaje + `return 2`, **sin traza** (C-15). Se elige esta variante
    (no un `try` propio en `continuar_ultima`) para no duplicar el manejo de error. `SesionInteractiva`
    **no** imprime; `cli.py` **no** resuelve (I-6). El `except` captura **las dos** clases:
    `except (ErrorResolucionCampaña, ErrorSeleccionInvalida) as e:` — la SPEC §10 exige ambas, y sin
    `ErrorSeleccionInvalida` un `seleccion_campana.json` malformado en el arranque imprimiría traza
    (L3 de la ronda 6). Se añade **T-CLI-6b**: artefacto no-JSON en `storage/` ⇒ `main` devuelve **2**,
    mensaje «No se pudo iniciar», sin `Traceback`.

- [ ] **Step 4: `SesionInteractiva.__init__`**

  - Nuevo parámetro keyword-only `campaña: str | None = None`.
  - Tras `self.gestor` y antes de `_reparar_arranque`: `resultado = resolver_campaña(...)`; si
    `resultado.via == "ninguna"` ⇒ `ErrorResolucionCampaña` (D-6, §5.2.1); si
    `resultado.via == "explicita"`, escribir el artefacto con `guardar_seleccion_de_campaña`
    (§5.4.1 paso 2; si la escritura falla ⇒ `ErrorResolucionCampaña`, D-11).
  - Asignar `self.campaña_id` **una sola vez** desde el resolver, **y eliminar en este mismo paso**
    la línea legacy `self.campaña_id = self.proyecto.get("campaña_activa", "campana_demo")`
    (`bucle.py:258`). Es **W4** el dueño de la retirada del default (el resolver la sustituye aquí; si
    la línea legacy sobreviviera *después* de la asignación, sobrescribiría el id resuelto con
    `campana_demo` y C-4/C-14 serían insatisfacibles). **No** se retira la **clave**
    `campaña_activa` del JSON (eso es §6.4, no R1-04): sigue siendo el fallback del paso 3.
  - El resolver es el **único** sitio de resolución (regla 10).

- [ ] **Step 5: Ejecutar el banco y archivar el verde + V-1**

  Run: `python -m pytest tests/test_cli_campana.py -q`
  Expected: PASS. Archivos `verde-t-cli.txt`.
  **V-1 (SPEC §14):** **antes** de retirar el default de `bucle.py:258` (es decir, entre Step 3 y
  Step 4), ejecuta y archiva `v-1.txt`:
  `grep -rn campaña_activa src/` devuelve **una** lectura productiva (`bucle.py:258`); los hits en
  `tests/` (`test_transicion_tools.py:698`, `test_cierre_sesion_integration.py:94`,
  `test_f441_robustez.py:77`) son **escrituras** de fixture, no lectores; `test_config.py` no la
  menciona.

- [ ] **Step 6: Commit W4**

  `feat: cablea --campaña, la persistencia y errores sin traza`

---

## Wave 5 — estabilidad de la campaña en la sesión

Solo: confirma `I-R1-04-1` y la ortogonalidad con `--nueva`/`--continuar`. No introduce el vínculo
de sesión (W6).

### Task 6: estabilidad de `campaña_id` y ortogonalidad

> **Clasificación de dispatch:** W5 es **test-only** en el caso normal; el producto lo dejó W4.
> `src/dm_agent/nucleo/bucle.py` figura en `Files:` **solo** para la contingencia de Step 3 (un
> consumidor que reasigne `self.campaña_id`): si esa contingencia no se activa, el commit de W5 no
> toca `src/`. Si se activa, el mensaje del commit pasa a reflejar el cambio de producto.

**TDD scenario:** New feature — rojo archivado antes del código.

**Spec:** § "7. Contrato de `SesionInteractiva`" L1035-L1054, § "6.3 Qué se retira de verdad en R1-04" L1005-L1008, § "13.3 Casos (mínimos)" L1273-L1340

**Files:**
- Create: `tests/test_bucle_campana.py`
- Modify: `src/dm_agent/nucleo/bucle.py`
- Test: `tests/test_bucle_campana.py`

**Tests:**
- `python -m pytest tests/test_bucle_campana.py -q`

- [ ] **Step 1: Escribir los casos**

  - **T-CLI-3** — `main([])` sigue verde sin campaña persistida ni `--campaña` (con `storage_dir`
    temporal y `campaña_activa` en config): `tests/test_smoke.py` intacto.
  - **T-CLI-4** — `--nueva`/`--continuar` **no** alteran la campaña resuelta: tras `nueva_sesion()`
    y tras `continuar_ultima()`, `self.campaña_id` es el resuelto.
  - **T-CLI-5 (I-R1-04-1)** — `self.campaña_id` **no se reasigna**: una lectura tras arrancar es
    igual a la del arranque; y aserto estructural de que la línea
    `self.campaña_id = self.proyecto.get(...)` **ya no existe** (AST o `grep`).

- [ ] **Step 2: Ejecutar y archivar el rojo**
  **W5 no tiene rojo contra su propio HEAD** (es una wave de verificación; el producto lo dejó W4).
  Su rojo se produce sobre una copia del árbol **con el producto revertido a pre-W4**: `git archive
  ba66634 | tar x -C /tmp/c`, se **copia dentro** el banco nuevo (`cp tests/test_bucle_campana.py
  /tmp/c/tests/`) y se ejecuta **con `cwd=/tmp/c`** y `PYTHONPATH=/tmp/c/src` (para no resolver el
  paquete del workspace ni recolectar el banco del workspace — lección N-8 de R1-02): `cd /tmp/c &&
  PYTHONPATH=/tmp/c/src python -m pytest tests/test_bucle_campana.py -q` → FAIL. El banco deriva su
  `src/` de `__file__` (`SRC = Path(__file__).resolve().parents[1] / "src" / "dm_agent"`, patrón
  `test_auditoria_rutas_mutacion.py:48`); una ruta absoluta al workspace haría leer el árbol post-W4
  y vaciaría el rojo. **Qué falla primero (y por qué es rojo real, no de colección):** con el producto
  pre-W4, `SesionInteractiva(campaña=…)` levanta `TypeError` (el parámetro no existe) y, con él
  inyectado, falla el aserto estructural de T-CLI-5 (la línea `bucle.py:258` legacy **sí** existe) y
  T-CLI-4
  (la campaña se resolvía por config). Archivo: `.scratch/r1-04/wave-5/red-t-cli-3-5.txt`.
  **T-CLI-3 es guarda de regresión** (`main([])` sigue verde): verde por construcción pre- y
  post-W4, **no** se lista como rojo. El plan lo declara para no vender un rojo inexistente
  (lección R1-03 §13.1).

- [ ] **Step 3: Confirmar la estabilidad (W5 no cambia producto)**

  W5 es una wave de **verificación estructural**: el producto lo dejó W4 (resolver asigna y retira
  el default). Aquí **no** se edita `bucle.py` de producto; se confirma que
  `nueva_sesion`/`continuar_ultima`/`_construir_agente` y los 18 consumidores usan `self.campaña_id`
  sin reasignarlo, y que el aserto estructural de T-CLI-5 (la línea `bucle.py:258` legacy **ya no
  existe**) pasa. Si el implementer encuentra que W4 dejó un consumidor reasignando, la corrección
  es un cambio de producto de W5 y el commit lo declara; si no, W5 es test-only.

  **RED honesto de W5:** el aserto estructural «la línea legacy no existe» es **rojo** contra el
  árbol **anterior a W4**, no contra el HEAD de W5. Su rojo se archiva sobre la **copia pre-W4** en
  `/tmp` (patrón del repo), no sobre HEAD. T-CLI-4 (resolución por config en
  `nueva_sesion`/`continuar_ultima`) también es rojo contra la copia pre-W4; **T-CLI-3 no**, es
  guarda de regresión (verde en ambos). El plan lo declara para no vender un rojo inexistente
  (lección R1-03 §13.1).

  **Alcance del aserto estructural (N5 de la ronda 5):** el aserto «no se reasigna» es sobre
  `src/` y **solo** sobre la línea legacy `bucle.py:258`; **no** es un barrido del árbol, porque
  `tests/test_cli.py:651` (preexistente, que el plan **no** debilita) hace
  `sesion_interactiva.campaña_id = …` por `object.__new__`. El aserto es: la línea legacy no existe
  en `src/dm_agent/nucleo/bucle.py` (AST/regex, regla 4 prohíbe `subprocess`).

- [ ] **Step 4: Ejecutar banco y smoke y archivar el verde + V-4**

  Run: `python -m pytest tests/test_bucle_campana.py tests/test_smoke.py -q`
  Expected: PASS. Archivos `verde-t-cli-3-5.txt`.
  **V-4 (SPEC §14):** ejecuta y archiva `v-4.txt` (`tests/test_smoke.py:20` sigue siendo el único
  monkeypatch de `_dir_sesiones`, y `main([]) == 0` en `:26`).

- [ ] **Step 5: Commit W5**

  `test: fija la campaña estable por sesión y sin default`

---

## Wave 6 — continuidad: vínculo sesión↔campaña y conflicto con `--continuar`

Solo: `Sesion.crear` gana el registro de apertura; `continuar_ultima` comprueba el desajuste; se
ajustan los dos bancos que el registro desplaza. No toca la resolución (W4) ni el aviso legacy (W7).

### Task 7: vínculo sesión↔campaña y desajuste de `--continuar`

**TDD scenario:** New feature — rojo archivado antes del código.

**Spec:** § "5.6.1 `--continuar` con campaña distinta ⇒ error (decisión de autor A-4)" L889-L936, § "14. Hechos que el plan debe re-verificar (lecciones de R1-02/R1-03)" L1372-L1391

**Files:**
- Create: `tests/test_sesion_campana.py`
- Modify: `src/dm_agent/persistencia/sesion.py`
- Modify: `src/dm_agent/nucleo/bucle.py`
- Modify: `tests/test_sesion_jsonl.py`
- Modify: `tests/test_agente_minimo.py`
- Modify: `tests/test_cli.py`
- Test: `tests/test_sesion_campana.py`
- Test: `tests/test_sesion_jsonl.py`
- Test: `tests/test_agente_minimo.py`
- Test: `tests/test_cli.py`

**Tests:**
- `python -m pytest tests/test_sesion_campana.py -q`
- `python -m pytest tests/test_sesion_jsonl.py tests/test_agente_minimo.py tests/test_cli.py -q`

- [ ] **Step 1: Escribir los casos**

  - **T-CLI-9** — `--continuar` sobre una sesión con registro de apertura `campaña_id=B` y campaña
    resuelta `A` ⇒ `ErrorResolucionCampaña` accionable, **no** abre; y el error sale como **mensaje
    y `return 2`, sin `Traceback`** (C-15, misma ventana).
  - **T-CLI-10** — `--continuar` sobre una sesión **sin** registro de apertura (pre-R1-04) ⇒
    **avisa por stderr** y continúa.
  - **T-CLI-11** — `--continuar` con el mismo `campaña_id` ⇒ continúa normal (sin error ni aviso).
  - **T-CLI-14 (R-PLAN-2.3, guard)** — ningún camino productivo crea una sesión sin `campaña_id`:
    (a) **AST sobre `src/dm_agent/**/*.py`**: `Sesion.crear` solo se llama en `nucleo/bucle.py`, y esa
    llamada pasa `campaña_id=self.campaña_id` (la derivación liga el **nombre importado de `Sesion`**,
    no el literal, para que un alias no escape); (b) **conductista**: `SesionInteractiva(...).nueva_sesion()`
    produce un `.jsonl` cuya primera línea tiene `campaña_id` **igual al resuelto** (`self.campaña_id`),
    no solo no nulo. Un camino productivo nuevo que cree una sesión sin campaña ⇒ rojo en (a) o (b).
    (Límite honesto: un `.jsonl` creado sin `Sesion.crear` —`Sesion(ruta)` + `touch`— escapa a (a); la
    cobertura real es el camino productivo tal como existe hoy.)
  - Aserto de «primera línea»: **toda sesión nueva creada por el camino productivo R1-04**
    (`nueva_sesion`, y `continuar_ultima` cuando delega en ella) **empieza** por el registro de
    apertura con `campaña_id`; un fichero existente **no** gana una segunda cabecera. Conciliación con
    SPEC §5.6.1: la semántica autoritativa es **«toda sesión nueva del flujo productivo R1-04 queda
    vinculada a la campaña resuelta»**; `Sesion.crear` mantiene `campaña_id` **opcional** únicamente
    como **excepción de API interna** para los callers históricos de test (ver Step 3), y **un guard**
    cierra el hueco de que un camino productivo nuevo naciese sin campaña (ver Step 3). **Ratificado
    como R-PLAN-2**: no se relaja D-13; no se debilita la SPEC; no hay desviación.

- [ ] **Step 2: Ejecutar y archivar el rojo**

  Run: `python -m pytest tests/test_sesion_campana.py -q`
  Expected: FAIL — `TypeError` (`Sesion.crear` no acepta campaña) o no hay registro.
  Archivo: `.scratch/r1-04/wave-6/red-t-cli-9-11.txt`.

- [ ] **Step 3: Registro de apertura (D-13) — semántica autoritativa (R-PLAN-2)**

  **Semántica:** *toda sesión nueva creada por el flujo productivo R1-04 queda vinculada a la campaña
  resuelta; `campaña_id` aparece en la primera línea/registro según D-13; `nueva_sesion` /
  `SesionInteractiva` lo proporcionan **siempre**.* No se relaja D-13 ni se debilita la SPEC.

  **Evidencia de los callers (R-PLAN-2.1).** `grep -rn 'Sesion.crear' src/ tests/` (reproducido):
  - **productivo: 1**, `src/dm_agent/nucleo/bucle.py:334` (`nueva_sesion`), que pasa `self.campaña_id`;
    `continuar_ultima` lo hereda cuando no hay sesión previa (delega en `nueva_sesion`).
  - **históricos: 71** llamadas en `tests/**`, **todas** ajenas al camino productivo (la mayoría de
    montaje de escenario; diez en `tests/test_sesion_jsonl.py` ejercitan `Sesion.crear` como SUT de la
    propia API). Ninguna es un camino productivo nuevo. (El `grep` literal emite además un hit binario
    de `__pycache__`; excluyéndolo, son 1 + 71.)

  **Implementación:**
  - `Sesion.crear` gana `campaña_id: str | None = None` y escribe la cabecera
    (`{"tipo": "sesion", "campaña_id": <id>}`) **solo si el fichero no existía Y `campaña_id` no es
    `None`**. `campaña_id=None` es la **excepción de API interna** que mantiene verdes a los 71
    callers históricos de test (documentada en el docstring de `crear`, ver abajo).
  - `nueva_sesion` (`nucleo/bucle.py:334`) pasa `self.campaña_id` (**nunca `None`**: lo garantiza el
    resolver, §7). `continuar_ultima` no crea sesión salvo por delegación en `nueva_sesion`.
  - **Guard (R-PLAN-2.3):** nuevo banco `tests/test_sesion_campana.py` (T-CLI-14) que prueba que
    **ningún camino productivo puede crear una sesión sin `campaña_id`**: (a) aserto **estático** por
    AST de que `Sesion.crear` solo se llama desde `src/dm_agent/nucleo/bucle.py`, y en la única
    llamada se pasa `campaña_id=self.campaña_id`; (b) aserto **conductista** de que
    `SesionInteractiva(...).nueva_sesion()` produce un `.jsonl` cuya primera línea tiene
    `campaña_id` no nulo. Si un camino productivo nuevo llamara a `Sesion.crear` sin campaña, (a) o
    (b) van rojos.

  **Documentación de la excepción (R-PLAN-2.2):** el docstring de `Sesion.crear` dirá que
  `campaña_id=None` es **excepción de API interna para callers históricos de test y montaje de
  escenario**, no un modo productivo, y que el camino productivo (`nueva_sesion`) siempre lo pasa.

  - Fichero existente ⇒ **no** reescribe ni añade cabecera (§5.6.1, «primera línea»).
  - Lector: helper que extrae la campaña del registro de apertura o `None` si no existe.
  - **Superficie (§10 de la SPEC):** `tests/test_sesion_jsonl.py` y `tests/test_agente_minimo.py`
    **solo cambian si la medición de Step 5 los marca rojos**; `tests/test_cli.py` se toca **solo**
    por la misma razón (sus `Sesion.crear` no pasan campaña, así que lo probable es que **no** cambie;
    se deja en `Files:` como precaución medida, no como cambio supuesto).

- [ ] **Step 4: Comprobación del desajuste**

  - Variante **ya fijada en W4** (Task 5 Step 3): el `try` de `cli.py` envuelve el despacho de
    `--nueva`/`--continuar`. En `continuar_ultima` se **compara** la campaña de la sesión con
    `self.campaña_id`: distinta ⇒ `ErrorResolucionCampaña` accionable (lo captura el `try` de
    `cli.py`, mensaje + `return 2`, sin traza); sin registro ⇒ aviso stderr y continuar; igual ⇒
    normal (§5.6.1/F3). T-CLI-9 aserta el camino sin traza.

- [ ] **Step 5: Ajustar los bancos desplazados (conservando fuerza)**

  Con el trigger de Step 3 (`campaña_id is None` ⇒ sin cabecera; excepción de API interna para los 71
  callers históricos de test) **el blast radius real es acotado**: los bancos que crean sesiones
  **sin** campaña no cambian. Los que **sí** se ven afectados y hay que
  re-basar son los que crean una sesión con campaña o cuentan líneas de una sesión de `nueva_sesion`.
  **Antes de tocar nada, medir y archivar** (B2): `grep -n 'Sesion.crear' tests/` **y** correr la suite
  (el grep no ve las sesiones creadas por `nueva_sesion()`, que es la vía que ahora escribe la
  cabecera; la corrida sí) y archivar los rojos reales. Los candidatos citados por la SPEC §14 y por la revisión
  del plan (`tests/test_sesion_jsonl.py:13,:24,:36,:46,:70,:83,:92,:104,:113`;
  `tests/test_agente_minimo.py:67,:90`; `tests/test_cli.py:203`) se re-basan **solo si** la medición
  los marca rojos, **sin relajar** a `>=`/subconjunto (re-baseline `cambiado_no_debil`, SPEC §14,
  R0-04). El aserto estructural de fuerza es: cada fichero conserva el mismo número de comprobaciones
  y ninguna pasa a subconjunto.

- [ ] **Step 6: Ejecutar bancos y archivar el verde**

  Run: `python -m pytest tests/test_sesion_campana.py tests/test_sesion_jsonl.py tests/test_agente_minimo.py tests/test_cli.py -q`
  Expected: PASS. Ejecuta además la entrada de cabecera `**Verification:**` completa y archívala
  como `verde-suite.txt` (regla 1); `check_linea_base.py` es parte de ella (no se copia aquí).
  Archivos `verde-t-cli-9-11.txt`, `verde-suite.txt`.

- [ ] **Step 7: Commit W6**

  `feat: vincula sesión y campaña y falla al continuar otra`

---

## Wave 7 — degradación de `campaña_activa` y frontera legacy

Solo: el aviso legacy por stderr (D-14) y el cierre de la frontera. La retirada del default legacy
ya ocurrió en W4 (`bucle.py:258`).

### Task 8: aviso de deprecación del fallback `campaña_activa`

**TDD scenario:** New feature — rojo archivado antes del código.

**Spec:** § "6.1 Excepción legacy, acotada" L960-L991, § "5.7 Límite operativo: `--campaña` no acepta ninguna campaña real hasta R1-06 (F3)" L939-L953

**Files:**
- Create: `tests/test_legacy_campana.py`
- Modify: `src/dm_agent/nucleo/bucle.py`
- Test: `tests/test_legacy_campana.py`

**Tests:**
- `python -m pytest tests/test_legacy_campana.py -q`

- [ ] **Step 1: Escribir T-CLI-12**

  Con solo `campaña_activa` (paso 3), el arranque emite **siempre** el aviso por stderr, **sin**
  `--debug`, y el aviso contiene los literales `campaña_activa`, `transitoria`, `no crea` y
  `seleccion_campana.json` (aserto de subcadena). Lo emite el borde, no el resolver. **C-10:**
  tras el arranque legacy, `storage/seleccion_campana.json` **no** existe y la campaña sigue sin
  `meta.json`. Aserto de D-14:
  con `--debug` **y** sin él, el aviso aparece igual.

- [ ] **Step 2: Ejecutar y archivar el rojo**

  Run: `python -m pytest tests/test_legacy_campana.py -q`
  Expected: FAIL — el aviso no existe. Archivo: `.scratch/r1-04/wave-7/red-t-cli-12.txt`.

- [ ] **Step 3: Emitir el aviso en el borde**

  En `SesionInteractiva.__init__`, cuando `resultado.via == "legacy"`, imprimir por **stderr** el
  aviso fijo (literales de T-CLI-12), **siempre**, sin `--debug` (D-14). **No** resuelve ni
  reescribe el artefacto (no crea `seleccion_campana.json`, no registra la campaña; §6.1). Marcar el
  nombre `campaña_activa_legacy` como deprecado para el `grep` de §6.4.

- [ ] **Step 4: Ejecutar el banco y archivar el verde**

  Run: `python -m pytest tests/test_legacy_campana.py -q`
  Expected: PASS. Archivos `verde-t-cli-12.txt`.

- [ ] **Step 5: Commit W7**

  `feat: avisa la deprecación del fallback campaña_activa`

---

## Wave 8 — documentación, gates finales y conformance

Solo: documentación y cierre. Ningún cambio de producto nuevo.

### Task 9: documentación normativa y gates finales

**TDD scenario:** N/A — documentación y verificación.

**Spec:** § "10. Superficies públicas afectadas" L1177-L1201, § "17. Gates exactos del repo (F10)" L1452-L1482

**Files:**
- Create: `docs/esquemas/seleccion_campana.md`
- Modify: `docs/ARQUITECTURA.md`
- Modify: `docs/BACKLOG.md`
- Modify: `docs/memoria/cierre_sesion.md`
- Modify: `docs/memoria/contexto.md`

**Tests:**
- none: documentación y verificación de gates de cierre

- [ ] **Step 1: `docs/esquemas/seleccion_campana.md`**

  Doc del esquema (AGENTS.md §7): `{version_schema, campaña_id}`, gate estricto, sin
  `actualizado_en`, dueño `estado/seleccion.py`, ruta `storage/seleccion_campana.json`.

- [ ] **Step 2: Actualizar los docs falsificados por el cambio**

  - `docs/ARQUITECTURA.md` §3 `:66`: «sigue sin selector persistente (R1-04)» → estado con selector.
  - `docs/BACKLOG.md` `:187-190`: ratificar «itera solo `meta.json`» y ceder a R1-06 el registro.
  - `docs/memoria/cierre_sesion.md:70,184` y `docs/memoria/contexto.md:78-87`: el default
    `campana_demo` ya no existe; actualizar o marcar obsoletos.

- [ ] **Step 3: Gates exactos (el entrypoint de cabecera, una sola vez)**

  Ejecuta el entrypoint completo de `**Verification:**` (cabecera de este documento), una sola vez,
  y archiva la salida literal en `.scratch/r1-04/wave-8/verde-suite.txt`. Expected: verde;
  `check_linea_base.py` rc=0 sin re-anclar. **R-PLAN-1:** archiva además `format-drift.txt` con la
  salida de `ruff format --check .` sobre la copia `git archive ba66634` (los 9 Markdown ajenos),
  evidencia de por qué la gate se acota a `src tests scripts`.

- [ ] **Step 4: C-9 archivado**

  Run: `git diff --stat ba66634..HEAD -- src/dm_agent/estado/transicion.py src/dm_agent/esquemas/campana.py src/dm_agent/config/validacion.py`
  Expected: vacío. Archivo: `.scratch/r1-04/wave-8/c9-diff.txt`.

- [ ] **Step 5: Commit W8 (documentación y gates)**

  `docs: cierra R1-04 con docs, gates y conformidad`

- [ ] **Step 6: Commit de evidencia (N-2 de la ronda 2)**

  Commitea `.scratch/r1-04/` (reds, verdes, verde-suite, c2/c9, gs-experimentos, linea-base) para
  que un revisor futuro pueda leerla desde la rama (precedente `65b6092` de R1-03).

  `test: archiva la evidencia de las waves de R1-04`

---

## Matriz criterio C-* → wave / test / gate

| Criterio | Wave | Test | Gate |
|---|---|---|---|
| C-1 `config/proyecto.json` no se modifica | W4 | T-CLI-2 (bytes de `config/proyecto.json` antes/después del arranque) | `git diff config/proyecto.json` vacío |
| C-2 `Campaña` v1, 4 campos | — | `tests/test_campaña_esquema.py` sin cambios | suite verde |
| C-3 artefacto fuera de enumeración | W2 | T-RES-2 | G-S blanco (ruta exacta) |
| C-4 explícita/persistida inválida ⇒ error, nunca fallback | W3 | T-RES-3, T-RES-4 | suite |
| C-5 dos familias de estados distinguibles | W0, W1, W3, W4 | T-ES-2..4, T-SEL-1..4, T-CLI-7, T-RES-8 | suite |
| C-6 `--campaña` exige argumento | W4 | T-CLI-1 | suite |
| C-7 `self.campaña_id` estable | W5 | T-CLI-5 | suite |
| C-8 un solo escritor, sin hueco de exención | W1 | G-S blanco y cuatro negros | G-S en auditoría |
| C-9 cero cambios en transicion/campana/validacion | W8 | — | `git diff --stat` vacío |
| C-10 legacy no crea selección ni registra | W3, W7 | T-RES-5, T-CLI-12 + aserto de ausencia de `seleccion_campana.json` y `meta.json` (Task 8 Step 1) | suite + G-S (propiedades 2/4) |
| C-11 errores nombran el ticket | W3, W4 | T-RES-8 y subcadenas | suite |
| C-12 suite completa verde | todas | — | cabecera `**Verification:**` |
| C-13 §5.7 declarado y testeado | W3 | T-RES-8, T-RES-5 | suite |
| C-14 `--campaña` persiste y sobrevive | W4 | T-CLI-8 | suite |
| C-15 error de arranque = mensaje y `return 2`, no traza | W4, W6 | T-CLI-6, T-CLI-9 | suite |
| C-16 ruta ASCII y campo `campaña_id` | W0, W4 | T-ES-5, T-CLI-13 | suite |
| C-17 `--continuar` distinto ⇒ error, y ningún camino productivo sin campaña | W6 | T-CLI-9..11, T-CLI-14 | suite |
| C-18 aviso legacy siempre por stderr | W7 | T-CLI-12 | suite |
| C-19 solo `--campaña` (sin alias) | W4 | T-CLI-1b (parser rechaza `--campana`) | suite |
| C-20 G-S cubre las cinco propiedades | W1 | G-S blanco y cuatro negros | G-S en auditoría |

## Matriz decisión D-* → wave

| Decisión | Wave(s) |
|---|---|
| **D-1** ruta `storage/seleccion_campana.json` | W1 (escritor), W2 (no enumerada) |
| **D-2** sin evento | W1 (escritor no apenda) |
| **D-3** escritor sin forma `*_por_texto` y G-S | W1 |
| **D-4** schema `{version_schema, campaña_id}` sin `actualizado_en` | W0 |
| **D-5** nunca fallback silencioso | W3 |
| **D-6** sin fuentes ⇒ error, no default | W3 (`ninguna`), W4 (levanta) |
| **D-7** guarda G-S | W1 |
| **D-8** `--campaña` exige argumento, sin UX | W4 |
| **D-9** no registra legacy ni repara `meta.json` | W3 (tolerante), W7 (no promueve) |
| **D-10** dos clases de error de `ErrorEstado` | W1 (definición), W4/W6 (captura) |
| **D-11** fallo de escritura ⇒ arranque falla | W4 |
| **D-12** `--campaña` persiste | W4 |
| **D-13** vínculo sesión↔campaña (semántica autoritativa R-PLAN-2; guard T-CLI-14) | W6 |
| **D-14** aviso legacy siempre por stderr | W7 |
| **A-1** ruta ASCII | W0, W1, W4 |
| **A-2** resolver: contrato fijo, ubicación a PLAN, no superficie pública | W3 |
| **A-3** solo `--campaña`, sin alias | W4 |
| **A-4** `--continuar` distinto ⇒ error | W6 |
| **A-5** aviso legacy siempre | W7 |
| **A-6** `--campaña` no acepta legacy | W3 |
| **A-7 y A-8** G-S cinco propiedades | W1 |

## Guards nuevos y modificados

| guarda | dónde | qué hace | wave |
|---|---|---|---|
| **G-S (nueva)** | `tests/test_auditoria_rutas_mutacion.py` (test dedicado, no rama sujeta al allowlist global) | blanco (5 propiedades de A-8) y 4 negros: (1) segundo escritor, (2) escape por primitivo, (3) tablas intactas, (4) hueco de la exención | W1 |
| `ALLOWLIST_PRIMITIVOS` (modificada) | `tests/test_auditoria_rutas_mutacion.py:74-87` | `estado/seleccion.py` añadido (exención global, compensada por G-S) | W1 |
| G-E1, G-L, G-L2, G-L3, G-C1, G-C2, G-B1, G-B2, G-X | sin cambios | deben seguir verdes | W1 |

## Riesgos de bisectabilidad

| id | riesgo | mitigación |
|---|---|---|
| B-1 | Un commit rojo intermedio rompe `git bisect` | cada wave termina en suite completa verde (regla 1); sin excepciones |
| B-2 | Los negros de G-S montan copia dentro del repo y contaminan | toda sonda va a `/tmp` (regla 3) |
| B-3 | W1 mete `estado/seleccion.py` al allowlist y deja el módulo ciego | G-S cubre el hueco (blanco y negro 4); si el implementador elige exención por regla, lo declara |
| B-4 | W6 ajusta `tests/test_sesion_jsonl.py`/`tests/test_agente_minimo.py` y debilita asertos | re-baseline que **conserva fuerza** (`cambiado_no_debil`); `check_linea_base.py` rc=0 |
| B-5 | W4 y W5 comparten fichero (`nucleo/bucle.py`) pero son waves distintas | cada wave es su propio commit verde; W4 deja `self.campaña_id` por el resolver y W5 solo confirma estabilidad (no cambia producto) |
| B-6 | `check_linea_base.py` pide re-anclar por los tests nuevos | los bancos nuevos son `nuevo`/`cambiado_no_debil` en VERDE; si pidiera re-anclar, condición de parada (regla 8) |

## Conformance final

Tras W8, el cierre verifica contra la SPEC, con evidencia archivada:
- C-1..C-20 verdes con su gate;
- D-1..D-14 y A-1..A-8 cubiertas por su wave;
- G-S con blanco y cuatro negros **ejecutados**;
- `check_linea_base.py` rc=0 sin re-anclar;
- cero cambios en `estado/transicion.py`/`esquemas/campana.py`/`config/validacion.py` (C-9);
- frontera intacta: R1-05 (no repara `meta.json`), R1-06 (no registra legacy), R9 (sin UX).

## Spec coverage

| anchor | requirement | owner |
|---|---|---|
| - | mechanical: wave W0 fija el schema del artefacto y su serializador | Task 1 |
| - | mechanical: wave W1 crea el escritor único, el allowlist y la guarda G-S | Task 2 |
| - | mechanical: wave W2 añade la enumeración de campañas registradas | Task 3 |
| - | mechanical: wave W3 implementa el resolver de precedencia | Task 4 |
| - | mechanical: wave W4 cablea `--campaña`, la persistencia y los errores de arranque | Task 5 |
| - | mechanical: wave W5 confirma la estabilidad de `self.campaña_id` | Task 6 |
| - | mechanical: wave W6 introduce el vínculo sesión↔campaña y el desajuste de `--continuar` | Task 7 |
| - | mechanical: wave W7 emite el aviso legacy y cierra la frontera de deprecación | Task 8 |
| - | mechanical: wave W8 actualiza documentación y ejecuta los gates finales | Task 9 |

## Trazabilidad informativa SPEC ↔ task (no la lee el gate)

| anchor | requirement | owner |
|---|---|---|
| § "4.6 Schema del artefacto (decisión cerrada D-4)" L643-L700 | schema del artefacto y gate de versión | Task 1 |
| § "4.3 Escritor, owner único y relación con las guardas" L545-L616 | escritor único y su perímetro de auditoría | Task 2 |
| § "8.2 Guard nuevo de R1-04: categoría «estado de selección de proyecto sin evento»" L1087-L1128 | guarda G-S y sus negros | Task 2 |
| § "5.1 Enumeración de campañas (interna)" L710-L740 | enumeración de campañas registradas | Task 3 |
| § "5.2 Algoritmo de resolución" L745-L784 | algoritmo de resolución y precedencia | Task 4 |
| § "5.3 La regla de oro: nunca fallback silencioso" L789-L809 | regla de oro sin fallback silencioso | Task 4 |
| § "5.4 Contrato de `--campaña`" L812-L873 | contrato de la CLI | Task 5 |
| § "5.6.1 `--continuar` con campaña distinta ⇒ error (decisión de autor A-4)" L889-L936 | continuidad y desajuste de campaña | Task 7 |
| § "6.1 Excepción legacy, acotada" L960-L991 | excepción legacy y aviso de deprecación | Task 8 |
| § "10. Superficies públicas afectadas" L1177-L1201 | superficies públicas afectadas | Task 9 |

---

## Cierre de R1-04 (post-VERIFY, W8)

- **Implementación:** terminada. Nueve waves W0–W7 (ocho de wave) + W8 (docs y gates); el commit de
  evidencia aparte (N-2). **+1 commit correctivo extraordinario W8c** (ver nota abajo). Ningún commit rojo.
- **Rango propio de R1-04:** `ba66634..13abfba` (W8c = `13abfba`).
- **Gates finales reproducidos** (W8, entrada de cabecera **Verification:**, `.scratch/r1-04/wave-8c/verde-suite.txt`):
  - `python -m pytest -q` → **2035 passed**
  - `python -m ruff check .` → `All checks passed!` (rc=0)
  - `python -m ruff format --check src tests scripts` → `169 files already formatted` (rc=0)
  - `python -m mypy src/dm_agent` → `Success: no issues found in 65 source files`
  - `python scripts/check_perfil.py` → rc=0
  - `python scripts/check_linea_base.py` → rc=0 (**sin re-anclar**)
- **Línea base medida** (`ba66634`, fuera del árbol): `pytest -q` → **1863 passed**. R1-04 añade
  **172** tests nuevos (160 en los ocho bancos nuevos + 8 G-S en el auditor + 4 de W8c/N1),
  1863 + 172 = **2035**, sin un solo rojo. `check_linea_base.py` verde sin re-anclar (los nuevos son
  `nuevo`, R0-04 VERDE).
- **R-PLAN-1 (gate de formato):** ratificada y **cerrada**; el drift de los 9 Markdown ajenos queda
  reproducido en `.scratch/r1-04/wave-8/format-drift.txt`. La gate de R1-04 es
  `python -m ruff format --check src tests scripts`.
- **R-PLAN-2 (D-13):** cerrada sin desviación; guard T-CLI-14 (AST + conducta) verde.
- **R-PLAN-3 (variante del `try` de `cli.py`):** aceptada, implementada sin `except Exception`.
- **C-9 archivado:** `git diff --stat ba66634..HEAD` vacío para
  `src/dm_agent/estado/transicion.py`, `src/dm_agent/esquemas/campana.py` y
  `src/dm_agent/config/validacion.py` (`.scratch/r1-04/wave-8/c9-diff.txt`).
- **Erratas de implementación declaradas** (ver la sección «Cierre de R1-04» de la SPEC):
  (1) gate de versión `field_validator` en lugar de `model_validator` (garantía observable);
  (2) W6 con run huérfano `8d0f5009` descartado y repetido desde baseline (evidencia forense en
  `.scratch/r1-04/wave-6/recovery-orphan-run/`). Ninguna es no-conformidad del producto final.
- **Veredicto de conformance:** ver el informe final de W8 y la revisión adversarial independiente.

> **Nota sobre las casillas históricas `- [ ]` del PLAN.** **No** se marcan masivamente: registran
> el guion de ejecución TDD (pasos, no estado alcanzado) y varias describen pasos no-commit. El
> cierre lo declara esta sección, no las casillas (precedente R1-03 `ba66634`). Ticarlas en bloque
> afirmaría un estado de ejecución que las casillas no describen.

### Hallazgos de producto abiertos (detenidos, no corregidos en W8)

La revisión adversarial de conformidad (rondas 1 y 2) devolvió dos hallazgos de **producto**.
**Estado final (post-W8c):** **N1 resuelto** (W8c), **G1 = deuda/handoff aceptada**. Esta subsección se conserva
como **registro histórico** del hallazgo, antes de autorizarse la micro-wave; el estado final está en
«Micro-wave W8c» (abajo). Quedan registrados también en `.scratch/r1-04/wave-8/matriz-conformance.md`:

- **G1** — `listar_campañas`/`campañas_ilegibles` sin consumidor productivo (SPEC §5.1/§0.3.3 ↔
  producto; PLAN Task 3 N8). Severidad Minor. **Disposición final:** deuda/handoff aceptada — la
  enumeración es una **superficie productiva/API de R1-04** con su contrato medible (T-RES-1/T-RES-2)
  cubierto; **no** se crea un consumidor artificial; su consumo/UX se difiere a R9.
- **N1** — `ErrorSesionInvalida` puede escapar como traza por el borde `nueva_sesion` (borde
  estrecho de C-15). Severidad Minor. **Resuelto en W8c** (ver abajo).

El cierre de R1-04 **no** oculta ninguno de los dos. La W6 válida (`eb30520`) ya contenía el borde N1
desde su commit.

### Micro-wave W8c (corrección de N1)

Autorizada tras verificar N1 **end-to-end** (violaba C-15). Alcance estricto:
- `src/dm_agent/nucleo/bucle.py`: `nueva_sesion` traduce `ErrorSesionInvalida` → `ErrorResolucionCampaña`
  (misma frontera que `continuar_ultima`); **sin** `except Exception`; **sin** añadir la clase a la
  tupla de `cli.py`.
- `src/dm_agent/persistencia/sesion.py`: **solo** el docstring N2 (cero cambio funcional).
- `tests/test_sesion_campana.py`: tests N1 (E2E determinista, frontera, sensibilidad de stderr,
  regresión de `continuar_ultima`).

Gates W8c: `pytest -q` → **2035 passed**; ruff/format/mypy/perfil/línea-base verdes (sin re-anclar).
Code review fresco (GPT-5.6 Sol): **SHIP**, 0 Critical / 0 Moderate. Evidencia en
`.scratch/r1-04/wave-8c/`.

### Nota de cierre: commit correctivo extraordinario W8c (append-only)

> **El plan original NO preveía W8c.** La frase histórica «**Nueve waves, nueve tareas, diez
> commits** (nueve de wave + uno de evidencia)» (arriba, en el Mapa de waves) **se conserva tal
> cual**: es el plan tal como se escribió y aprobó (`plan_check` PASS), y **no** se reescribe para
> fingir que W8c estaba prevista.

**Qué pasó realmente, en orden:**

1. W0–W7 se implementaron según el plan (ocho commits verdes, `ae7f638..5ed3f1f`).
2. Durante **W8** (documentación + conformance final), la revisión adversarial descubrió **N1**:
   `ErrorSesionInvalida` podía escapar de `cli.main` como **traceback** al crear una sesión nueva
   cuya cabecera quedó incompleta (colisión de id), violando la letra de C-15.
3. N1 se **reprodujo end-to-end** de forma real (`cli.main → SesionInteractiva → nueva_sesion →
   Sesion.crear → ErrorSesionInvalida`), no solo estructuralmente.
4. **W8 se detuvo** (no se corrigió producto dentro del cierre documental).
5. Se autorizó una **micro-wave correctiva W8c** de alcance estricto.
6. W8c se implementó RED→GREEN, se revisó (code review fresco: SHIP) y se **corrigió antes del
   cierre**, como commit **`13abfba`**.

**Consecuencia para el número de commits:** el resultado real de R1-04 **añade +1 commit
correctivo extraordinario (W8c)** al esquema original. El total efectivo es:

```
8 commits de wave (W0–W7) + 1 correctivo (W8c) + 1 de cierre documental W8 + 1 de evidencia
```

Cero commits rojos. El commit W8c es **correctivo y posterior al conformance inicial**, no parte del
plan aprobado; esta nota lo registra para que el histórico no se lea como si el plan lo hubiera
previsto.
