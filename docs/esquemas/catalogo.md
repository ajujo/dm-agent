# Esquema: `Catalogo`

> Módulo: `dm_agent.esquemas.catalogo` · Fase: R3 (W1/W2) · `version_schema = 1`

## Propósito

Forma del **catálogo SRD-lite** de R3: el subconjunto congelado de H2 (4 clases, 4
especies, 4 trasfondos) que W4 consume para construir una `Ficha` válida. Es
**solo forma** en W1; W2 materializa el contenido en `compendio/srd_5.2.1/*.json`.

Límite R3/R4: el catálogo transporta **hechos mínimos de creación** (identidad del
equipo inicial, la aritmética de CA de nivel 1 y una sugerencia de atributos). No es
un motor de equipo (R4-04), ni de competencias (R4-01), ni de conjuros (R4-07).

## Fuente

La identidad de la fuente vive **una sola vez** en `Catalogo.fuente` (F-6). Las
entradas **no** la duplican (`extra="forbid"` rechaza una `fuente` por entrada).
Condiciones de cierre R3-01: `sistema`, `version`, `licencia`, `atribucion`, `idioma`.

| Modelo `FuenteCatalogo` | Tipo | Ejemplo |
|---|---|---|
| `sistema` | str | `srd_5.2.1` |
| `version` | str | `5.2.1` |
| `licencia` | str | `CC-BY-4.0` |
| `atribucion` | str | texto de atribución CC-BY-4.0 |
| `idioma` | str | `es` |

## Modelos

### `ItemEquipoInicial`
Identidad de un objeto del equipo inicial. Sin mecánica (R4-04).

| Campo | Tipo | Validación |
|---|---|---|
| `objeto_id` | str | no vacío |
| `nombre` | str | no vacío |
| `cantidad` | int | ≥ 1 |
| `equipado` | bool | por defecto `false` |

### `PaqueteCreacion`
Datos de creación de nivel 1 que el catálogo aporta por clase.

| Campo | Tipo | Validación |
|---|---|---|
| `equipo_inicial` | list[`ItemEquipoInicial`] | por defecto `[]` |
| `ca_base_equipo` | int | ≥ 0 |
| `tope_destreza` | int | ≥ 0 |
| `escudo` | int | ≥ 0 |
| `sugerencia_atributos` | `Atributos` | seis valores 1–30 |

### `EntradaClase`

| Campo | Tipo | Validación |
|---|---|---|
| `id` | str | slug (`^[a-z][a-z0-9_]*$`) |
| `nombre` | str | no vacío |
| `descripcion` | str | no vacía |
| `dado_golpe` | int | > 0 (entero; `10` = d10) |
| `es_lanzador` | bool | identidad; R3 no modela conjuros |
| `paquete_creacion` | `PaqueteCreacion` | — |

### `EntradaEspecie` / `EntradaTrasfondo`

| Campo | Tipo | Validación |
|---|---|---|
| `id` | str | slug |
| `nombre` | str | no vacío |
| `descripcion` | str | no vacía |

### `Catalogo`

| Campo | Tipo | Validación |
|---|---|---|
| `version_schema` | int | `1` (se rechaza cualquier otro valor) |
| `fuente` | `FuenteCatalogo` | única |
| `clases` | list[`EntradaClase`] | IDs únicos por categoría |
| `especies` | list[`EntradaEspecie`] | IDs únicos por categoría |
| `trasfondos` | list[`EntradaTrasfondo`] | IDs únicos por categoría |

Se prohíben campos extra (`extra="forbid"`). La unicidad de IDs es **por categoría**
(la `Ficha` guarda cada identidad en un campo distinto: `clase_id`/`especie_id`/
`trasfondo_id`).

## Contenido H2 congelado (`compendio/srd_5.2.1/`)

- **Clases (4):** `fighter`, `rogue`, `cleric`, `wizard`.
- **Especies (4):** `human`, `dwarf`, `elf`, `halfling`.
- **Trasfondos (4):** `acolyte`, `criminal`, `sage`, `soldier`.

`paladin` y cualquier otra entrada **no** forman parte del catálogo distribuido.
Solo material SRD 5.2.1 (CC-BY-4.0). La licencia/atribución viven en
`compendio/LICENSE` y `compendio/ATTRIBUTION.md`.

## Qué NO cubre todavía (frontera R4)

- `competencias` / 18 habilidades (R4-01).
- Salvaciones por atributo con resolución (R4-02).
- Equipo rico: daño, tipo, alcance, CA derivada de armadura (R4-04).
- Oro/comercio/capacidad (R4-05).
- Hechizos, espacios y cantrips (R4-07). `es_lanzador` es solo identidad.
- Progresión / subida de nivel / subclases (R4-08/09).
