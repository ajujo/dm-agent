# R3 — Generador de personajes asistido: plan de implementación

> **REQUIRED SUB-SKILL:** Use the subagent-driven-development skill to implement this plan task-by-task.
> Cada wave que modifica código de producto se despacha al subagente `implementer` (AGENTS.md,
> «Política de delegación de implementación»). El orquestador no implementa una wave salvo
> bloqueo explícito del `implementer` o corrección mínima tras un finding reproducido.

**Goal:** Entregar la sesión 0 del walkthrough: catálogos SRD-lite (4 clases / 4 especies /
4 trasfondos) con IDs canónicos y licencia documentada, un flujo rápido asistido y un flujo
completo editable que producen una `Ficha` válida, persistida, asociada a campaña y con
**selección explícita de personaje activo** (R3.5), documentada con ficha + trasfondo
Markdown, sin adelantar el motor de reglas de R4.

**Architecture:** `esquemas/catalogo.py` declara la forma del catálogo con metadata de
**fuente a nivel de catálogo** y gate de `version_schema`; `esquemas/personaje.py` declara el
borrador; `personaje/` (paquete nuevo, espejo de `memoria/`) aporta carga de catálogo,
validación canónica ID↔display compartida, generación determinista de `personaje_id`,
cálculo puro de valores iniciales con procedencia, construcción de `Ficha` y proyección
Markdown. `herramientas/personaje.py` expone las tools `personaje.*` (lectura + escritura +
selección); `personaje.crear` reutiliza **la cadena única de mutación**
(`MutadorFicha` → `GestorTransiciones.guardar_ficha` → `GestorEstado.escribir_ficha_por_texto`);
`personaje.seleccionar` actualiza `personaje_activo_id` **solo** por el COMMIT/coordinador
R1-05. `Ficha` evoluciona con campos **opcionales** (`clase_id`/`especie_id`/`trasfondo_id`,
`historia`, `procedencia`) sin bump. La proyección Markdown vive en
`campañas/<id>/fichas_md/<pid>.md` y es derivada/regenerable.

**Tech Stack:** Python 3.11, pydantic v2, pytest, ruff, mypy. Sin dependencias nuevas
(`AGENTS.md §12`).

**Authority:** `.scratch/r3-recon/RECON-R3.md`, `DECISION-H2.md`, `TEST-GAPS-R3.md`,
`DEPENDENCY-MAP-R3.md`; `.scratch/r3-plan/H2-FROZEN.md`, `PLAN-VERIFICATION-R3.md`,
`TEST-MAP-R3.md`, `RISK-MAP-R3.md`, `BUG-BOUNDARY-R3-R4.md`, `PLAN-CORRECTION-R3.md`,
`ACTIVE-CHARACTER-CONTRACT-R3.md`; `docs/PLAN_FASES.md §R3`; `docs/BACKLOG.md` R3-01…R3-06;
`docs/VISION.md` walkthrough sesión 0.

**Ticket:** R3 (R3-01…R3-06)

**Línea base medida:** `pytest -q` sobre `3ea02ec1` → **3632 passed**.

**Verification:** `conda activate rpg && pip install -e .[dev] && pytest && ruff check . && ruff format --check . && mypy src/dm_agent && python scripts/check_perfil.py && python scripts/check_linea_base.py && make check`

> **Corrección R3 (post-revisión Sol).** Este plan sustituye la versión rechazada. Las
> adjudicaciones y los hallazgos F-1…F-11 se resuelven según
> `.scratch/r3-plan/VERIFICACION-SOL-PLAN-R3.md` y se registran en
> `.scratch/r3-plan/PLAN-CORRECTION-R3.md`. Resumen: IDs canónicos con display derivado y
> validación compartida (F-1); `competencias` diferido a R4-01 (F-2); selección activa real
> por COMMIT/coordinador (F-3); auditoría de familias actualizable (F-4); planificadores
> read-only (F-5); metadata a nivel de catálogo (F-6); `personaje_id` determinista (F-7);
> CA respaldada por fuente (F-8); G13 reetiquetado (F-9); procedencia simplificada (F-10);
> W5 repartido en 10 waves (F-11).

---

## Decisiones congeladas (no re-litigar en ejecución)

1. **H2 congelado** (`.scratch/r3-plan/H2-FROZEN.md`): SRD 5.2.1, CC-BY-4.0, IDs
   `fighter/rogue/wizard/cleric`, `human/dwarf/elf/halfling`,
   `acolyte/criminal/sage/soldier`. Sin material no-SRD.
2. **Sin bump de `Ficha` en R3** (R3-A2 = A). Campos nuevos opcionales; `version_schema = 1`;
   desambiguación por presencia/ausencia. Sin gate nuevo (G13 reetiquetado).
3. **IDs canónicos** (R3-A1 = A). Para personajes R3, `clase_id`/`especie_id`/`trasfondo_id`
   son la autoridad y `clase`/`raza`/`trasfondo` son proyección derivada del catálogo.
   Los writers (`ficha.guardar`, `ficha.actualizar`, `personaje.crear`) comparten
   **una** validación canónica ID↔display. Mismatch ⇒ falla. Legacy free-text solo permitido
   cuando el ID está ausente; R3 no infiere IDs por string-matching (Tyr no se auto-migra).
4. **HP/CA/competencia con procedencia source-backed** (R3-A6). Ver § "Tabla de valores
   iniciales". `competencias` NO se introduce (R3-A3 = A; B-1 es de R4-01).
5. **Cardinalidad:** N fichas por campaña, ≤1 activa. Sin party manager.
6. **Selección activa real** (R3-A4 = A): `personaje.seleccionar` fija `personaje_activo_id`
   por COMMIT/coordinador R1-05; nunca escritura directa de `M`. Contrato en
   `ACTIVE-CHARACTER-CONTRACT-R3.md`.
7. **Markdown derivado, no canónico** (R3-A5 = A para caster: identidad de clase sin conjuros).
   `historia` vive en la `Ficha`; el `.md` se regenera.
8. **Atributos:** R3 acepta seis valores validados y puede proponer `sugerencia_atributos`
   del catálogo. Sin motor de point-buy/dados (Open Question O-2).
9. **Nivel:** R3 crea nivel 1. R4 posee progresión.
10. **Sin writers paralelos.** `personaje.crear` usa la cadena existente; `personaje.seleccionar`
    usa COMMIT. Planner puro obligatorio (D-W9-03).

---

## Reglas de ejecución de este plan (no negociables)

1. **Cada wave termina con la suite completa verde.** Los RED se ejecutan y archivan antes
   de la implementación; ningún commit es deliberadamente rojo (patrón R1-02/R1-03).
2. **Evidencia obligatoria** en `.scratch/r3-plan/evidencia/wave-N/` (ver
   `PLAN-VERIFICATION-R3.md §2`). Un verde sin su archivo no cierra la tarea.
3. **Ninguna sonda dentro del repo.** Copias para refutar bajo `/tmp`
   (`git archive HEAD | tar x -C /tmp/c`). `storage/` y `.scratch/` están gitignorados.
4. **Prohibido en tests:** `parametrize`, `xfail`, `skip`, `importorskip`, `# noqa`,
   `subprocess.*`, `warnings.*` (AGENTS §15, R0-04). Cada negro abre con aserto de montaje.
5. **Límites duros:** ningún campo de hechizos/oro/rasgos/progresión; ningún motor de 18
   skills, competencias, daño o economía; ninguna edición de `tests/test_auditoria_supresion.py`;
   cero cambios en `M`/`U`/R0-03 **salvo** la extensión autorizada de W7; cero `storage/` real;
   cero material no-SRD.
6. **Auditoría de familias:** W6 **sí** añade `crear_tools_personaje` a `FAMILIAS_MUTANTES`
   de `tests/test_auditoria_rutas_mutacion.py` (edición legítima de inventario). I-A-8 sigue
   vigente para `_ESCRITORES_SIN_EVENTO`, `ESCRITORES_ESTADO_DE_CAMPAÑA` y
   `ALLOWLIST_ESCRITORES`: no se amplían. W7 no añade writer nuevo.
7. **`compendio/LICENSE` es bloqueante** de W0/W2. Sin él, R3-01 no avanza.

---

## Tabla de valores iniciales (R3-A6)

| Campo | Fuente | Fórmula/método R3 | Consumidor R4 |
|---|---|---|---|
| `atributos` | usuario / `sugerencia_atributos` de catálogo | seis valores validados 1–30; sin point-buy | R4-01 (modificadores) |
| `hp_max` | SRD 5.2.1 | `dado_golpe(clase) + mod(constitucion)` a nivel 1 | R4-08 (progresión) |
| `hp_actual` | R3 | `= hp_max` en creación | R4-06 (daño) |
| `ca` | SRD 5.2.1 (equipo inicial) | `ca_base_equipo + min(mod(destreza), tope_destreza) + escudo`; sin armadura: `10 + mod(destreza)` | R4-04 (equipo rico) |
| `bonificador_competencia` | SRD 5.2.1 | `2` a nivel 1 | R4-08 (progresión) |
| `equipo_inicial` | catálogo (SRD) | lista de `ObjetoInventario` (id, nombre, cantidad, equipado) | R4-04 (mecánica) |

- `ca_base_equipo`, `tope_destreza` y `escudo` son datos del **paquete de creación** de la
  clase, derivados del equipo inicial del SRD; R3 solo aplica la aritmética SRD mínima para
  que `Ficha.ca` sea válida. R4-04 generaliza a todo el equipo.
- **Prohibido** que el LLM aporte números mecánicos. `procedencia` registra `fuente` y
  `metodo` por valor (sin `dict` de componentes, F-10).

---

## Algoritmo de `personaje_id` (F-7)

Entrada `personaje_id` opcional en `EleccionesPersonaje`.

1. **Si viene dado:** se valida `^[a-z0-9_]{1,64}$` (ASCII). Si ya existe
   `fichas/<id>.json` en la campaña → error tipado `personaje_id_ocupado`.
2. **Si no viene:** se deriva de `nombre`: normalización NFKD, se eliminan marcas
   diacríticas, `lower()`, todo carácter fuera de `[a-z0-9]` → `_`, colapso de `_`
   repetidos, recorte de `_` en extremos. Si el resultado es vacío →
   `nombre_no_derivable` (exige `personaje_id` explícito).
3. **Colisión:** error tipado `personaje_id_ocupado` que **exige un id alternativo
   explícito**. **No** se regenera en silencio, **no** se añade sufijo aleatorio.
4. **Prohibido:** `mtime`, timestamp como autoridad de unicidad, aleatoriedad.
5. **Idempotencia:** el reintento de una publicación interrumpida se resuelve por la
   transacción R0-03 (huella/dedupe); el reintento de una creación ya completada vuelve a
   dar `personaje_id_ocupado` (no duplica). Sobrescribir no forma parte del flujo R3.

---

## Files

**Create:**
- `src/dm_agent/esquemas/catalogo.py`
- `src/dm_agent/esquemas/personaje.py`
- `src/dm_agent/personaje/__init__.py`
- `src/dm_agent/personaje/catalogo.py`
- `src/dm_agent/personaje/identidad.py` (slug + validación canónica ID↔display)
- `src/dm_agent/personaje/creacion.py`
- `src/dm_agent/personaje/markdown.py`
- `src/dm_agent/herramientas/personaje.py`
- `compendio/LICENSE`, `compendio/ATTRIBUTION.md`, `compendio/srd_5.2.1/README.md`
- `compendio/srd_5.2.1/clases.json`, `especies.json`, `trasfondos.json`
- `tests/test_catalogo_licencia.py`, `test_catalogo_esquema.py`, `test_catalogo_loader.py`,
  `test_catalogo_contenido.py`
- `tests/test_personaje_identidad.py`, `test_personaje_creacion.py`,
  `tests/test_tools_personaje.py`, `tests/test_personaje_markdown.py`,
  `tests/test_seleccion_personaje.py`, `tests/test_conformance_r3.py`
- `docs/esquemas/catalogo.md`

**Modify:**
- `src/dm_agent/esquemas/ficha.py` (IDs, `historia`, `procedencia`; **sin `competencias`**)
- `src/dm_agent/esquemas/__init__.py`
- `src/dm_agent/herramientas/ficha.py` (validación canónica compartida en guardar/actualizar)
- `src/dm_agent/nucleo/bucle.py` (`_crear_registro` + paso de `personaje_seleccionado` al COMMIT)
- `src/dm_agent/nucleo/seleccion_tools.py` (`TOOLS_PERSONAJE`)
- `src/dm_agent/herramientas/planificadores.py` (`personaje.crear`, `personaje.seleccionar`)
- `src/dm_agent/herramientas/planificadores_lectura.py` (`TOOLS_LECTURA` + read planners)
- `src/dm_agent/estado/commit.py` (`derivar_ejes_vivos`/`recomponer_target`/`resolver_target_para_preflight` + `personaje_seleccionado`)
- `src/dm_agent/estado/coordinador.py` (transporte de `personaje_seleccionado` + derivación desde `U`)
- `src/dm_agent/estado/validador_u.py` (reconocer/validar la operación de selección)
- `docs/esquemas/ficha.md` (B-2/B-3 + campos nuevos)
- `docs/ARQUITECTURA.md` §9/§11 (toolset `personaje`, `fichas_md/`, B-4)
- `docs/PLAN_FASES.md`, `docs/BACKLOG.md`
- `docs/decisiones/00XX-personaje-srd-lite.md`
- **`tests/test_auditoria_rutas_mutacion.py`** (W6: añadir `crear_tools_personaje` a `FAMILIAS_MUTANTES`)

**Delete:** ninguno.

---

## Mapa de waves

| Wave | Contenido | Gaps | Cierra con |
|---|---|---|---|
| **W0** | Licencia + metadata de fuente | G1 | suite verde + evidencia licencia |
| **W1** | Esquema y loader del catálogo (fuente a nivel de catálogo) | G1 | suite verde |
| **W2** | Catálogo SRD-lite materializado | G1 | suite verde + IDs exactos |
| **W3** | `Ficha` canónica: IDs, `historia`, `procedencia` (sin `competencias`) | G13, G14 | suite verde + compat |
| **W4** | Creación: borrador, `personaje_id`, validación, valores iniciales | G2, G3, G7, G11 | suite verde |
| **W5** | Tools read-only `personaje.*` + planificadores read-only | G2, G3 | suite verde + pureza |
| **W6** | `personaje.crear` + familia mutante + binding de campaña | G4, G5, G7, G9, G11, G12 | suite verde + auditoría |
| **W7** | Selección activa vía COMMIT/coordinador | G9, G12 | suite verde + recovery |
| **W8** | Proyección Markdown ficha/trasfondo | G8 | suite verde |
| **W9** | Integración, conformance y docs/ADR | G6, G10, G11, G12, G14 | gates completos |

**Diez waves.** Dependencias: W0→W1→W2→W3→W4; W5 depende de W2+W4; W6 depende de W3+W4+W5;
W7 depende de W6; W8 depende de W6; W9 depende de W5–W8.

---

## Wave 0 — Licencia y metadata de fuente (gate R3-01)

### Task 1: `compendio/LICENSE`, atribución y README de fuente

**TDD scenario:** New feature — test de existencia de licencia (RED).

**Authority:** `H2-FROZEN.md`; `docs/decisiones/0013-licencia.md`; `compendio/README.md`.

**Files:**
- Create: `compendio/LICENSE`, `compendio/ATTRIBUTION.md`, `compendio/srd_5.2.1/README.md`
- Create: `tests/test_catalogo_licencia.py`

**Tests:**
- `pytest -q tests/test_catalogo_licencia.py`
- via: `tests/test_catalogo_licencia.py`

- [ ] **Step 1: Banco (RED)** — `compendio/LICENSE` existe, no vacío, menciona
  `Creative Commons Attribution 4.0` y `CC-BY-4.0`; `ATTRIBUTION.md` menciona `SRD 5.2.1`,
  `Wizards of the Coast`, `CC-BY-4.0`; `srd_5.2.1/README.md` menciona `5.2.1` y `CC-BY-4.0`.
- [ ] **Step 2: Rojo archivado.** `wave-0/red-licencia.txt`.
- [ ] **Step 3: Crear artefactos** (texto legal CC-BY-4.0 + atribución + source/version/scope).
- [ ] **Step 4: Verde.** `wave-0/verde-licencia.txt`.
- [ ] **Step 5: Formatear/lint + commit.** `data: documenta licencia CC-BY-4.0 y fuente SRD 5.2.1 (ref R3-01)`

---

## Wave 1 — Esquema y loader del catálogo (forma)

### Task 2: `esquemas/catalogo.py` — forma del catálogo, fuente a nivel de catálogo

**TDD scenario:** New feature — RED por import.

**Authority:** `H2-FROZEN.md`; `RECON-R3.md §3`; patrón de gate `esquemas/campana.py`.

**Files:**
- Create: `src/dm_agent/esquemas/catalogo.py`; Modify: `src/dm_agent/esquemas/__init__.py`
- Create: `tests/test_catalogo_esquema.py`

**Tests:**
- `pytest -q tests/test_catalogo_esquema.py`
- via: `esquemas/catalogo.py`

- [ ] **Step 1: Banco (RED)** — `FuenteCatalogo {sistema, version, licencia, atribucion, idioma}`
  (F-6: **única** en `Catalogo.fuente`; las entradas **no** la duplican); `Catalogo
  {version_schema=1, fuente, clases, especies, trasfondos}` con gate de versión («migración»)
  y unicidad de IDs; `EntradaClase {id, nombre, descripcion, dado_golpe, es_lanzador,
  paquete_creacion}`; `PaqueteCreacion {equipo_inicial, ca_base_equipo, tope_destreza, escudo,
  sugerencia_atributos}`; `ItemEquipoInicial {objeto_id, nombre, cantidad, equipado}`;
  `EntradaEspecie`/`EntradaTrasfondo` mínimo; `extra="forbid"`.
- [ ] **Step 2: Rojo archivado.** `wave-1/red-esquema.txt`.
- [ ] **Step 3: Implementar** los modelos y validadores.
- [ ] **Step 4: Verde.** `wave-1/verde-esquema.txt`.
- [ ] **Step 5: Formatear/lint + commit.** `data: esquema de catálogo SRD-lite con fuente única (ref R3-01)`

### Task 3: `personaje/catalogo.py` — loader y validaciones

**TDD scenario:** New feature.

**Files:**
- Create: `src/dm_agent/personaje/__init__.py`, `src/dm_agent/personaje/catalogo.py`
- Create: `tests/test_catalogo_loader.py`

**Tests:**
- `pytest -q tests/test_catalogo_loader.py`
- via: `cargar_catalogo()`

- [ ] **Step 1: Banco (RED)** — `cargar_catalogo(raiz)` lee los tres JSON; `ErrorCatalogo` si
  falta archivo/JSON/metadata; `obtener_clase/especie/trasfondo`; `validar_referencias_equipo`.
- [ ] **Step 2: Rojo archivado.** `wave-1/red-loader.txt`.
- [ ] **Step 3: Implementar** loader + errores tipados + `RUTA_CATALOGO_DEFECTO`.
- [ ] **Step 4: Verde.** `wave-1/verde-loader.txt`.
- [ ] **Step 5: Formatear/lint + commit.** `feat: loader de catálogo SRD-lite (ref R3-01)`

---

## Wave 2 — Catálogo SRD-lite materializado (contenido H2)

### Task 4: JSON con IDs exactos de H2

**TDD scenario:** New feature.

**Authority:** `H2-FROZEN.md`; `compendio/README.md`.

**Files:**
- Create: `compendio/srd_5.2.1/clases.json`, `especies.json`, `trasfondos.json`
- Create: `tests/test_catalogo_contenido.py`

**Tests:**
- `pytest -q tests/test_catalogo_contenido.py`
- via: `cargar_catalogo()`

- [ ] **Step 1: Banco (RED)** — IDs exactos `{fighter,rogue,wizard,cleric}`,
  `{human,dwarf,elf,halfling}`, `{acolyte,criminal,sage,soldier}`; `Catalogo.fuente` exacta
  (`sistema=="srd_5.2.1"`, `licencia=="CC-BY-4.0"`, `atribucion` no vacía, `idioma=="es"`);
  `fighter`/`rogue` no lanzadores, `wizard`/`cleric` lanzadores; **negativo**: `paladin` no
  está en el catálogo distribuido. F-6: **no** se exige `fuente` por entrada.
- [ ] **Step 2: Rojo archivado.** `wave-2/red-contenido.txt`.
- [ ] **Step 3: Materializar** hechos del subset H2: IDs, nombres, `dado_golpe`,
  `es_lanzador`, `paquete_creacion` (equipo inicial + `ca_base_equipo`/`tope_destreza`/`escudo`
  derivados del equipo SRD + `sugerencia_atributos`). Sin texto reglamentario extenso.
  Evidencia `wave-2/catalogo-ids.txt`.
- [ ] **Step 4: Verde.** `wave-2/verde-contenido.txt`.
- [ ] **Step 5: Formatear/lint + commit.** `data: catálogo SRD 5.2.1 subset H2 (ref R3-01)`

---

## Wave 3 — `Ficha` canónica (IDs, historia, procedencia; sin competencias)

### Task 5: Campos canónicos y validación compartida

**TDD scenario:** Modifying tested code — correr tests existentes primero.

**Authority:** F-1/F-2/F-10; R3-A1/A2/A3.

**Files:**
- Modify: `src/dm_agent/esquemas/ficha.py`, `src/dm_agent/esquemas/__init__.py`
- Create: `src/dm_agent/personaje/identidad.py`
- Test: `tests/test_esquemas_f3.py` (no debilitar) + `tests/test_personaje_identidad.py`

**Tests:**
- `pytest -q tests/test_esquemas_f3.py tests/test_tools_ficha.py tests/test_personaje_identidad.py`
- via: `esquemas/ficha.py`

- [ ] **Step 1: Correr tests existentes.** `pytest -q tests/test_esquemas_f3.py tests/test_tools_ficha.py` → PASS.
- [ ] **Step 2: Campos opcionales.** `Ficha`: `clase_id: str | None = None`,
  `especie_id: str | None = None`, `trasfondo_id: str | None = None`, `historia: str = ""`,
  `procedencia: ProcedenciaMecanica | None = None`. `version_schema` sigue en 1.
  **NO** se añade `competencias` (F-2). `ProcedenciaValor {fuente: str, metodo: str}` y
  `ProcedenciaMecanica {fuente: str, hp_max, ca, bonificador_competencia: ProcedenciaValor}`
  (F-10: sin `componentes`).
- [ ] **Step 3: Validación canónica compartida** en `personaje/identidad.py`:
  `validar_identidad_canonica(ficha, catalogo) -> list[str]`. Reglas: si `*_id` presente ⇒
  el catálogo debe contenerlo y el display debe igualar `catalogo.nombre`; si `*_id` ausente
  ⇒ display legacy permitido (compatibilidad, sin inferencia). `ficha.guardar` y
  `ficha.actualizar` (`herramientas/ficha.py`) cargan el catálogo por ruta por defecto y
  aplican el mismo validador; al actualizar un `*_id`, el display se **deriva** del catálogo.
- [ ] **Step 4: Tests.** Compat: ficha legacy sin IDs y con `version_schema=1` válida; ficha
  nueva con IDs válidos; mismatch `clase_id="wizard", clase="Guerrero"` **falla**; mismo
  mismatch vía `ficha.actualizar` falla; `ficha.actualizar` con solo `clase_id` deriva display;
  **negativo F-2/G14**: `Ficha` rechaza `competencias` por `extra="forbid"` y el plan no la
  introduce.
- [ ] **Step 5: Verde completo.** `pytest -q` → 3632 + nuevos.
- [ ] **Step 6: Formatear/lint + commit.** `feat: IDs canónicos, historia y procedencia en Ficha; validación canónica compartida (ref R3-01)`

---

## Wave 4 — Creación: borrador, `personaje_id`, validación y valores iniciales

### Task 6: `esquemas/personaje.py` + `personaje/identidad.py` (slug)

**TDD scenario:** New feature.

**Authority:** F-7.

**Files:**
- Create: `src/dm_agent/esquemas/personaje.py`
- Modify: `src/dm_agent/personaje/identidad.py`
- Create: `tests/test_personaje_creacion.py`

**Tests:**
- `pytest -q tests/test_personaje_creacion.py`
- via: `esquemas/personaje.py`

- [ ] **Step 1: Banco (RED)** — `EleccionesPersonaje {campaña_id, personaje_id: str | None,
  nombre, clase_id, especie_id, trasfondo_id, nivel=1, atributos, equipo_inicial}`;
  `BorradorPersonaje {elecciones, faltantes, valido}`; `generar_personaje_id(nombre)` con
  normalización y errores `nombre_no_derivable`/`personaje_id_ocupado`; sin timestamp/random.
- [ ] **Step 2: Rojo archivado.** `wave-4/red-borrador.txt`.
- [ ] **Step 3: Implementar** modelos + algoritmo de id (F-7).
- [ ] **Step 4: Verde.** `wave-4/verde-borrador.txt`.
- [ ] **Step 5: Formatear/lint + commit.** `data: borrador de personaje e id determinista (ref R3-02)`

### Task 7: `personaje/creacion.py` — validación, valores iniciales y `Ficha`

**TDD scenario:** New feature.

**Authority:** tabla de valores iniciales (R3-A6); F-2/F-8.

**Files:**
- Create: `src/dm_agent/personaje/creacion.py`
- Test: `tests/test_personaje_creacion.py`

**Tests:**
- `pytest -q tests/test_personaje_creacion.py`
- via: `construir_ficha()`

- [ ] **Step 1: Banco (RED)** — `construir_borrador`; `validar_elecciones` (clase/especie/
  trasfondo desconocidos, incompleto, `objeto_id` inexistente); `calcular_valores_iniciales`
  con `hp_max=dado_golpe+mod_con`, `ca=ca_base_equipo+min(mod_destreza,tope)+escudo` (o
  `10+mod_destreza` sin armadura), `bonif=2`, y `ProcedenciaMecanica` `fuente`/`metodo`;
  `construir_ficha` coherente (IDs + display derivado + `historia` + `inventario`); lanzador
  = solo identidad, **sin** campos de hechizo; F-8: `ca` trazable a SRD, sin LLM.
- [ ] **Step 2: Rojo archivado.** `wave-4/red-creacion.txt`.
- [ ] **Step 3: Implementar** funciones puras, sin escritura.
- [ ] **Step 4: Verde.** `wave-4/verde-creacion.txt`.
- [ ] **Step 5: Formatear/lint + commit.** `feat: cálculo puro de creación de personaje (ref R3-02)`

---

## Wave 5 — Tools read-only `personaje.*` + planificadores read-only

### Task 8: Tools read-only y planificadores (D-W9-03)

**TDD scenario:** New feature.

**Authority:** F-5; `planificadores_lectura.py`.

**Files:**
- Create: `src/dm_agent/herramientas/personaje.py`
- Modify: `src/dm_agent/herramientas/planificadores_lectura.py`
- Create: `tests/test_tools_personaje.py`

**Tests:**
- `pytest -q tests/test_tools_personaje.py`
- via: `TOOLS_LECTURA`

- [ ] **Step 1: Banco (RED)** — tools read-only `personaje.catalogo`, `personaje.proponer`,
  `personaje.validar`, `personaje.obtener_activo` (F-5.1: `obtener_activo` es lectura; la
  mutación se llama `personaje.seleccionar` y llega en W7). Añadir las cuatro a `TOOLS_LECTURA`
  y a `crear_registro_planificadores_lectura`; test de pureza (fixture congelado, 0 bytes
  alterados, plan determinista, sin eventos).
- [ ] **Step 2: Rojo archivado.** `wave-5/red-readtools.txt`.
- [ ] **Step 3: Implementar** tools + registro read planners.
- [ ] **Step 4: Verde + pureza.** `wave-5/verde-readtools.txt`.
- [ ] **Step 5: Formatear/lint + commit.** `feat: tools personaje.* read-only con planificadores (ref R3-02)`

---

## Wave 6 — `personaje.crear` + familia mutante + binding de campaña

### Task 9: Tool de creación, planner y auditoría de familia

**TDD scenario:** New feature — reutiliza la cadena de mutación.

**Authority:** F-4; R3-A1; `RECON §7.2`.

**Files:**
- Modify: `src/dm_agent/herramientas/personaje.py` (`personaje.crear`)
- Modify: `src/dm_agent/herramientas/planificadores.py` (`crear_planificador_personaje_crear`)
- Modify: `src/dm_agent/nucleo/bucle.py` (`_crear_registro`)
- Modify: `src/dm_agent/nucleo/seleccion_tools.py` (`TOOLS_PERSONAJE`)
- Modify: `tests/test_auditoria_rutas_mutacion.py` (F-4.1: `FAMILIAS_MUTANTES` += `crear_tools_personaje`)
- Test: `tests/test_tools_personaje.py`

**Tests:**
- `pytest -q tests/test_tools_personaje.py tests/test_auditoria_rutas_mutacion.py`
- via: `crear_tools_personaje()`

- [ ] **Step 1: Banco (RED)** — `personaje.crear` valida (incl. identidad canónica compartida),
  construye `Ficha`, persiste por `MutadorFicha`, emite `personaje_creado`; rechaza id
  ocupado con `personaje_id_ocupado`; **no publica** si `validar_elecciones` falla; binding de
  campaña por despacho (`validar_binding_de_despacho`); planner puro
  `planificar_personaje_crear`; `crear_tools_personaje(gestor, registro_eventos, transiciones=None)`
  sin default en `registro_eventos`.
- [ ] **Step 2: Rojo archivado.** `wave-6/red-crear.txt`.
- [ ] **Step 3: Implementar** tool/planner/registro. `personaje.crear` **no** escribe JSON
  directamente; delega en `MutadorFicha`. Editar `FAMILIAS_MUTANTES` (F-4.1). **No** ampliar
  tablas de permisos (F-4.2).
- [ ] **Step 4: Verde + auditoría.** `wave-6/audit-rutas.txt`.
- [ ] **Step 5: Formatear/lint + commit.** `feat: creación transaccional de personaje y familia auditada (ref R3-02,R3-03)`

---

## Wave 7 — Selección activa vía COMMIT/coordinador

### Task 10: `personaje.seleccionar` y extensión controlada de R1-05

**TDD scenario:** Modifying tested code — RED de selección sobre COMMIT real.

**Authority:** F-3; `ACTIVE-CHARACTER-CONTRACT-R3.md`.

**Files:**
- Modify: `src/dm_agent/herramientas/personaje.py` (`personaje.seleccionar`)
- Modify: `src/dm_agent/herramientas/planificadores.py`
- Modify: `src/dm_agent/estado/commit.py` (`derivar_ejes_vivos`/`recomponer_target`/`resolver_target_para_preflight` + `personaje_seleccionado`)
- Modify: `src/dm_agent/estado/coordinador.py` (transporte + derivación desde `U`)
- Modify: `src/dm_agent/estado/validador_u.py`
- Modify: `src/dm_agent/nucleo/bucle.py` (pasar la selección al COMMIT)
- Create: `tests/test_seleccion_personaje.py`

**Tests:**
- `pytest -q tests/test_seleccion_personaje.py`
- via: `derivar_ejes_vivos()`

- [ ] **Step 1: Banco (RED)** — con dos fichas A y B en la misma campaña: seleccionar A →
  `M.personaje_activo_id == A`; seleccionar B → `B`; reinicio → `B`; selección de ficha de
  otra campaña → falla antes de mutar; `personaje_activo_id` nullable (campaña nueva);
  recuperación tras interrupción (COMMIT pendiente) idempotente; el planner sella la
  intención y el APPLY es COMMIT.
- [ ] **Step 2: Rojo archivado.** `wave-7/red-seleccion.txt`.
- [ ] **Step 3: Implementar** el contrato de `ACTIVE-CHARACTER-CONTRACT-R3.md`:
  `derivar_ejes_vivos` gana `personaje_seleccionado` con **máxima precedencia** validado
  contra `fichas` de la campaña; el coordinador lo deriva de la operación APPLIED de `U`;
  `personaje.seleccionar` produce la intención planificada; `M` se escribe **solo** por
  `turno.confirmar`. **Prohibido** cualquier writer directo de `M`.
- [ ] **Step 4: Verde + recovery.** `wave-7/verde-seleccion.txt`.
- [ ] **Step 5: Formatear/lint + commit.** `feat: selección explícita de personaje activo por COMMIT (ref R3-05)`

---

## Wave 8 — Proyección Markdown ficha/trasfondo

### Task 11: `personaje/markdown.py`

**TDD scenario:** New feature.

**Authority:** `RECON §16`; patrón `memoria/bitacora_proyeccion.py`; decisión 7.

**Files:**
- Create: `src/dm_agent/personaje/markdown.py`
- Create: `tests/test_personaje_markdown.py`

**Tests:**
- `pytest -q tests/test_personaje_markdown.py`
- via: `render_ficha_markdown()`

- [ ] **Step 1: Banco (RED)** — render determinista (sin reloj/uuid) con secciones ficha
  (IDs, atributos, HP/CA, equipo) y trasfondo (`historia`); `ruta_ficha_md` =
  `campañas/<id>/fichas_md/<pid>.md`; `regenerar_ficha_md` idempotente/atómico;
  `detectar_ficha_md_divergente`; aislamiento por campaña; los `.md` no son autoridad
  (0 lecturas de `.md` para construir `Ficha`).
- [ ] **Step 2: Rojo archivado.** `wave-8/red-markdown.txt`.
- [ ] **Step 3: Implementar** renderer + regeneración (patrón bitácora).
- [ ] **Step 4: Verde + roundtrip.** `wave-8/markdown-roundtrip.txt`.
- [ ] **Step 5: Formatear/lint + commit.** `feat: proyección Markdown de ficha y trasfondo (ref R3-04)`

---

## Wave 9 — Integración, conformance y documentación

### Task 12: `tests/test_conformance_r3.py`

**TDD scenario:** New feature — integración.

**Authority:** `PLAN_FASES §R3.6`; `TEST-MAP-R3.md` G6/G10/G11/G12.

**Files:**
- Create: `tests/test_conformance_r3.py`

**Tests:**
- `pytest -q tests/test_conformance_r3.py`

- [ ] **Step 1: Casos** — flujo rápido y completo (paridad G6); marcial `fighter`/`rogue`
  sin competencias operativas (G10); lanzador `wizard`/`cleric` identidad sin conjuros
  (G11); persistencia + reinicio (G12); **G9**: dos fichas → `personaje.seleccionar` →
  reinicio conserva el activo; reintento de creación no duplica; `ficha.leer` válida.
- [ ] **Step 2: Verde.** `wave-9/verde-conformance.txt`.
- [ ] **Step 3: Formatear/lint + commit.** `test: casos integrados R3 marcial/lanzador rápido/completo (ref R3-06)`

### Task 13: Documentación, ADR y bugs B-2/B-3/B-4

**TDD scenario:** Trivial change — cierre documental.

**Files:**
- Create: `docs/esquemas/catalogo.md`, `docs/decisiones/00XX-personaje-srd-lite.md`
- Modify: `docs/esquemas/ficha.md` (B-2/B-3 + campos), `docs/ARQUITECTURA.md` §9/§11
  (toolset `personaje`, `fichas_md/`, B-4), `docs/PLAN_FASES.md`, `docs/BACKLOG.md`
- Test: `tests/test_catalogo_licencia.py`

**Tests:**
- `pytest -q tests/test_catalogo_licencia.py`

- [ ] **Step 1: Actualizar docs/ADR**, corrigiendo B-2/B-3/B-4. No resucitar
  `storage/personajes/`.
- [ ] **Step 2: Gate completo.** `pytest && ruff check . && ruff format --check . &&
  mypy src/dm_agent && python scripts/check_linea_base.py`; `wave-9/linea-base.txt`.
- [ ] **Step 3: Commit.** `docs: cierra documentación R3 y corrige desajustes B-2/B-3/B-4 (ref R3-01)`

---

## Cobertura de gaps G1–G14 (remapeada)

| Gap | Owner wave(s) | Cómo cierra |
|---|---|---|
| G1 licencia/catálogo | W0, W1, W2 | `compendio/LICENSE` + `Catalogo.fuente` + IDs exactos |
| G2 ID inválido | W4, W5, W6 | `validar_elecciones` + tools + creación |
| G3 incompleto | W4, W5 | `faltantes` + `personaje.validar` |
| G4 flujo rápido | W6 | `personaje.proponer→crear` |
| G5 flujo completo | W6 | mismas tools con todas las elecciones |
| G6 paridad | W9 | `test_conformance_r3` |
| G7 equipo inicial | W4, W6 | `paquete_creacion` → `inventario` |
| G8 Markdown drift | W8 | proyección determinista/idempotente |
| G9 asociación + selección | W6 (asociación) + **W7 (2 fichas → seleccionar → reinicio)** | COMMIT/coordinador |
| G10 marcial | W9 | `fighter`/`rogue` sin competencias |
| G11 lanzador | W4, W6, W9 | identidad, sin hechizos |
| G12 persistencia/reinicio/idempotencia | W6, W7, W9 | R0-03 + COMMIT |
| G13 no-bump | W3 | presencia/ausencia; **sin** test de gate falso |
| G14 boundary guard | W3, W9 | R3 **no** introduce `competencias`; B-1 R4-owned |

## R3/R4 boundary (reforzada)

- **R3:** identidad, elecciones de creación, atributos base, identidad del equipo inicial,
  números requeridos por `Ficha` respaldados por fuente, binding, selección activa, historia.
- **R4:** competencias, 18 habilidades, salvaciones, mecánica de equipo, hechizos, daño,
  progresión.

## Riesgos → mitigación

Ver `.scratch/r3-plan/RISK-MAP-R3.md`. Los 12 riesgos del RECON tienen owner; F-3 introduce
el riesgo de extensión de R1-05, acotado por `ACTIVE-CHARACTER-CONTRACT-R3.md` y W7.

## Open Questions

- **O-1** Métodos SRD de atributos: R3 acota a seis valores validados + `sugerencia_atributos`.
  Point-buy sería decisión humana adicional.
- **O-2** Extensión de R1-05 para la selección: W7 toca `commit.py`/`coordinador.py`/
  `validador_u.py`. Es una extensión controlada y testeada; si el cierre Sol la considera
  fuera de alcance, la alternativa mínima es restringir R3 a un personaje por campaña
  (rechazar el segundo). Se prefiere la extensión porque R3.5 exige selección real.

## Revisión

La corrección responde a `VERIFICACION-SOL-PLAN-R3.md` (0 Critical / 8 Moderate / 3 Low).
Antes de ejecutar, **GPT-5.6 Sol** realiza la revisión de cierre. Los hallazgos se adjudican
por escrito en este documento.
