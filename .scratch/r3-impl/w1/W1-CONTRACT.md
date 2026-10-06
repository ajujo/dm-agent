# W1-CONTRACT — R3 Wave 1: esquema de catálogo + loader (forma)

- **Wave:** W1 del plan R3 (Task 2 + Task 3). **Ticket:** R3-01.
- **Base/worktree:** `3e742d7cd02761723cc4ffe312fbce7d17a4e6e2` · `~/Lab/Workspace/dm-agent-r3-w1` · rama `r3-w1`.
- **Autoridad:** plan R3 §"Wave 1"; `H2-FROZEN.md`; `PLAN-VERIFICATION-R3.md` (Frontera A);
  `TEST-MAP-R3.md` G1; `PLAN-CORRECTION-R3.md` (F-6); `BUG-BOUNDARY-R3-R4.md`;
  `RECON-R3.md §3`; `DECISION-H2.md §4`.
- **Modo:** implementación W1. Sin commit, sin staging.

## 1. Propósito

Fijar la **forma** del catálogo SRD-lite y su **carga**: qué campos tiene, cómo se valida
la metadata de fuente a nivel de catálogo (F-6) y cómo se lee de disco de forma
determinista y read-only. **No** materializa el contenido H2 (W2) ni introduce mecánica de
R4.

## 2. Ficheros

**Producto (creados):**
- `src/dm_agent/esquemas/catalogo.py` — modelos y validadores.
- `src/dm_agent/personaje/__init__.py` — marcador de paquete (docstring).
- `src/dm_agent/personaje/catalogo.py` — loader.

**Producto (modificado):**
- `src/dm_agent/esquemas/__init__.py` — reexporta los modelos de catálogo y
  `VERSION_ESQUEMA_CATALOGO` (19 líneas añadidas; sin otro cambio).

**Tests (creados):**
- `tests/test_catalogo_esquema.py` — 21 tests.
- `tests/test_catalogo_loader.py` — 17 tests.

## 3. Modelos (exactos)

`VERSION_ESQUEMA_CATALOGO = 1`.

| Modelo | Campos | Notas |
|---|---|---|
| `FuenteCatalogo` | `sistema`, `version`, `licencia`, `atribucion`, `idioma` (todos `CadenaNoVacia`) | Única, a nivel de catálogo (F-6). |
| `ItemEquipoInicial` | `objeto_id`, `nombre` (`CadenaNoVacia`), `cantidad` (`int ge=1`), `equipado` (`bool=False`) | Identidad de objeto; sin mecánica. |
| `PaqueteCreacion` | `equipo_inicial: list[ItemEquipoInicial]=[]`, `ca_base_equipo` (`int ge=0`), `tope_destreza` (`int ge=0`), `escudo` (`int ge=0`), `sugerencia_atributos: Atributos` | Datos de creación de nivel 1 (R3-A6); no calcula. |
| `EntradaClase` | `id`, `nombre`, `descripcion` (`CadenaNoVacia`), `dado_golpe` (`int gt=0`), `es_lanzador` (`bool`), `paquete_creacion` | `id` slug; identidad de lanzador sin conjuros (R3-A5). |
| `EntradaEspecie` | `id`, `nombre`, `descripcion` (`CadenaNoVacia`) | Mínimo H2 (C1). |
| `EntradaTrasfondo` | `id`, `nombre`, `descripcion` (`CadenaNoVacia`) | Mínimo H2 (C1). |
| `Catalogo` | `version_schema=1`, `fuente: FuenteCatalogo`, `clases: list[EntradaClase]=[]`, `especies: list[EntradaEspecie]=[]`, `trasfondos: list[EntradaTrasfondo]=[]` | Raíz versionada. |

Todos con `model_config = ConfigDict(extra="forbid")`.

**Validadores:**
- `id` de `EntradaClase`/`EntradaEspecie`/`EntradaTrasfondo`: slug `^[a-z][a-z0-9_]*$`
  (ID de máquina estable; el `nombre` es presentación).
- `Catalogo._validar_version`: `version_schema != 1` aborta (hacia arriba y hacia abajo),
  espejo de `Campaña`/`GuionAventura`.
- `Catalogo._validar_ids_unicos`: unicidad **por categoría** (dos categorías pueden repetir
  un id sin ambigüedad porque las búsquedas y los futuros `clase_id`/`especie_id`/
  `trasfondo_id` son separados).
- La unicidad de `objeto_id` **no** está en el esquema: la valida el loader
  (`validar_referencias_equipo`), que es donde el plan la sitúa (Task 3).

## 4. Formato en disco (contrato W1/W2)

```jsonc
// compendio/srd_5.2.1/clases.json
{ "version_schema": 1,
  "fuente": {"sistema": "srd_5.2.1", "version": "5.2.1", "licencia": "CC-BY-4.0",
             "atribucion": "...", "idioma": "es"},
  "clases": [ /* EntradaClase */ ] }

// compendio/srd_5.2.1/especies.json
{ "especies": [ /* EntradaEspecie */ ] }

// compendio/srd_5.2.1/trasfondos.json
{ "trasfondos": [ /* EntradaTrasfondo */ ] }
```

**Decisión de diseño (punto bajo-especificado del plan).** El plan fija el `Catalogo` con
`fuente` a nivel de catálogo y tres ficheros (`clases.json`, `especies.json`,
`trasfondos.json`) pero no dice en cuál vive la metadata. Se eligió que la metadata de
fuente exista **una sola vez**, en `clases.json` (el fichero raíz), de modo que
`Catalogo.fuente` tenga un único origen en disco y ninguna entrada la duplique (F-6). El
loader compone el `Catalogo` a partir de los tres documentos y **no** acepta `fuente` por
entrada (`extra="forbid"`). W2 debe escribir la metadata en `clases.json`.

## 5. API del loader (`personaje/catalogo.py`)

- `RUTA_CATALOGO_DEFECTO = <raíz repo>/compendio/srd_5.2.1` (`parents[3]` desde
  `src/dm_agent/personaje/catalogo.py`).
- `ErrorCatalogo(Exception)` — dominio único de error del loader.
- `cargar_catalogo(raiz: Path = RUTA_CATALOGO_DEFECTO) -> Catalogo`:
  - lee `clases.json`, `especies.json`, `trasfondos.json`;
  - falla con `ErrorCatalogo` si falta un fichero, el JSON es ilegible/no-UTF-8, falta la
    metadata de fuente, el `version_schema` no se entiende, hay IDs duplicados o hay
    `objeto_id` repetido en un paquete;
  - **no** cae a catálogo vacío; **no** repara; **no** escribe; **no** usa red.
- `obtener_clase(catalogo, clase_id) -> EntradaClase` (y `obtener_especie`,
  `obtener_trasfondo`): devuelven la entrada o `ErrorCatalogo` nombrando el id desconocido.
- `validar_referencias_equipo(catalogo) -> list[str]`: problemas de unicidad de `objeto_id`
  dentro de cada paquete (vacío si no hay). Invariante intrínseco; sin mecánica de equipo.

## 6. Non-goals (explícito)

- **No** materializa el conjunto H2 4+4+4 (W2). `compendio/srd_5.2.1/` sigue con solo el
  `README.md` de W0.
- **No** toca `Ficha` ni `clase_id`/`especie_id`/`trasfondo_id`/`historia`/`procedencia`
  (W3).
- **No** servicio de creación, `personaje_id`, HP/CA/proficiency calculados (W4).
- **No** tools `personaje.*`, planners (W5/W6), selección activa (W7), Markdown (W8),
  conformance (W9).
- **No** competencias (R4-01), conjuros (R4/H3), ni motor de equipo (R4-04).
- **No** import ni dependencia de R2 (`esquemas.guion`).

## 7. Frontera W1/W2 y split de G1

- **G1 (licencia/catálogo)** se cierra en tres tramos: W0 (artefactos de licencia/fuente),
  **W1 (forma: esquema + loader)**, W2 (contenido H2 materializado + IDs exactos +
  `Catalogo.fuente` de los datos reales). W1 cierra **solo** su tramo.
- W1 usa fixtures **sintéticos** en tests (`clase_x`, `especie_y`, `trasfondo_z`); no
  hardcodea los IDs H2 ni los envía al producto.
