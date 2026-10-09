# RECON-H-COMPENDIO — Realidad actual del compendio (R3 y precursores)

- **Base:** `d4f73c8bc470378050ced3be4079d1812e59f974`. Solo lectura; este gate no muta producto.
- **Fuentes leídas:** `compendio/*`, `src/dm_agent/esquemas/catalogo.py`,
  `src/dm_agent/personaje/{catalogo,identidad,creacion,markdown}.py`,
  `src/dm_agent/herramientas/personaje.py`, `docs/esquemas/catalogo.md`,
  `docs/decisiones/0019-personaje-srd-lite.md`, `docs/ARQUITECTURA.md`, `docs/BACKLOG.md`,
  `docs/PLAN_FASES.md`, `docs/ANALISIS_DND5E.md`, `compendio/srd_5.2.1/README.md`,
  `AGENTS.md`, y el compendio antiguo en `~/Lab/Workspace/dnd5e-framework/compendio/`
  (solo lectura).

## 1. Modelo R3 exacto (autoridad actual)

**Ficheros canónicos** (`compendio/srd_5.2.1/`), un **agregado JSON por familia**:

```text
compendio/
├── LICENSE                     # CC-BY-4.0 (texto legal)
├── ATTRIBUTION.md              # atribución exigida
├── README.md
└── srd_5.2.1/
    ├── README.md
    ├── clases.json             # {"version_schema":1,"fuente":{...},"clases":[...]}
    ├── especies.json           # {"especies":[...]}
    └── trasfondos.json         # {"trasfondos":[...]}
```

- `clases.json` es el único que porta `version_schema` y `fuente` (metadata de fuente **única**,
  F-6). `especies.json`/`trasfondos.json` sólo portan su lista.
- 12 entidades: 4 clases (`fighter/rogue/cleric/wizard`), 4 especies (`human/dwarf/elf/halfling`),
  4 trasfondos (`acolyte/criminal/sage/soldier`).

**Esquema** (`esquemas/catalogo.py`): `Catalogo{version_schema, fuente, clases[], especies[],
trasfondos[]}`; `FuenteCatalogo{sistema,version,licencia,atribucion,idioma}`;
`EntradaClase{id,nombre,descripcion,dado_golpe,es_lanzador,paquete_creacion}`;
`EntradaEspecie`/`EntradaTrasfondo{id,nombre,descripcion}`;
`PaqueteCreacion{equipo_inicial[],ca_base_equipo,tope_destreza,escudo,sugerencia_atributos}`.
`extra="forbid"` en todos; IDs validados como slug (`^[a-z][a-z0-9_]*$`); `_validar_version`
rechaza cualquier `version_schema != 1`; `_validar_ids_unicos` es **por categoría**.

**Loader** (`personaje/catalogo.py`): `cargar_catalogo(raiz=RUTA_CATALOGO_DEFECTO)`. Lee los
**tres ficheros fijos** por nombre, combina y valida como `Catalogo`, valida unicidad de
`objeto_id` dentro de cada paquete, y devuelve el agregado. Read-only, sin caché, sin red,
fail-closed (cualquier fallo ⇒ `ErrorCatalogo`). Helpers `obtener_clase/especie/trasfondo`
hacen búsqueda lineal por `id`. `RUTA_CATALOGO_DEFECTO` = `<repo>/compendio/srd_5.2.1`.

**Identidad → `Ficha`** (`personaje/identidad.py`, `creacion.py`): `Ficha.clase_id`/
`especie_id`/`trasfondo_id` son la autoridad; `clase`/`raza`/`trasfondo` son display derivado;
`validar_identidad_canonica` es el validador compartido. IDs desnudos (`fighter`), sin namespace.
Legacy sin IDs válido, sin inferencia.

**Proyección Markdown** (`personaje/markdown.py`): sólo para **fichas de personaje**
(`fichas_md/<pid>.md`), derivada/no canónica. **No** hay proyección Markdown del catálogo.

## 2. Supuestos embebidos (a superar antes de R4)

1. **Nombre de fichero fijo por familia** (`FICHERO_CLASES` etc.): no hay descubrimiento por
   directorio ni extensibilidad.
2. **Una sola raíz** (`compendio/srd_5.2.1`): no hay capas.
3. **Sin namespace**: los IDs desnudos no desambiguan capas/fuentes.
4. **Agregado por familia** como canónico: diffs/merges concentrados.
5. **Sin referencias entre entidades** más allá de `objeto_id` intra-paquete (que hoy es la
   propia clase).
6. **Sin modelo de override/homebrew/privado**.
7. **`fuente` única a nivel de catálogo**: correcto para una sola fuente, insuficiente para capas.
8. **Sin índice explícito**: búsqueda lineal (irrelevante a 12 entidades).

## 3. Precedente R2 (patrón reutilizable)

- `GuionAventura` (`esquemas/guion.py`) usa `version_schema` a nivel de documento con
  `_validar_version` (rechaza ≠ versión), IDs estables y validadores cruzados
  (`guion_validacion.py`): precedente de **familia tipada + gate de versión**.
- R1 (`Campaña`, `Aventura`) usa `meta.json` por entidad con `identidad + version_schema`,
  mutado sólo por `GestorTransiciones`: precedente de **fichero por entidad versionado**.

Conclusión: el repo ya tiene el patrón “modelo tipado + `version_schema` + fail-closed” y el
patrón “fichero por entidad + manifest”. H-COMPENDIO los generaliza.

## 4. Precedent antigo (lecciones, no puerto)

`~/Lab/Workspace/dnd5e-framework/compendio/`: agregados con `version` + `fuente` por fichero
(`armas.json`, `armaduras_escudos.json`, `conjuros.json`, `progresion_niveles.json`,
`monstruos.json` 327 entradas ~1.1 MB, `miscelanea.json`). `docs/ANALISIS_DND5E.md` decía
“migrar directo”, pero eso era el plan antiguo de reutilización literal; **no se porta**.
Lecciones: (a) los agregados grandes son incómodos de mantener; (b) separar `fuente`/`version`
del contenido es correcto; (c) `monstruos.json` muestra la escala futura (cientos).

## 5. Escala

- R3: 12 entidades.
- R4 estimado: habilidades (~18) + equipo (decenas) + hechizos (12–20) + rasgos (~10) +
  progresión ⇒ orden de 10² entidades.
- Futuro: monstruos/plantillas/NPC ⇒ orden de 10³.

Un filesystem + índices en memoria cubren 10³–10⁴ entidades cómodamente; la BD no se justifica
por especulación.

## 6. Consumidores futuros (mapa)

| Wave | Familia(s) | Necesidades de compendio |
|---|---|---|
| R4-01 | 18 habilidades | lookup por id, mapeo habilidad→atributo, enumeración |
| R4-02 | salvaciones | atributo base (no nueva familia grande) |
| R4-03 | resolución de prueba | habilidades + competencia |
| R4-04 | equipo rico | armas/armaduras/consumibles, atributos mecánicos, referencias |
| R4-05 | economía | objetos + precio |
| R4-06 | daño | arma→dado/tipo de daño; referencia tipada |
| R4-07 | hechizos/rasgos | H3: lista, escalado, referencias a daño |
| R4-08/09 | progresión | H4: tabla por nivel/clase |
| R4.5/R5/R6/R7 | aventura/escenas/monstruos | referencias aventura→compendio (autoridad distinta) |

Todas requieren: identidad estable, enumeración determinista, referencias cruzadas, override
por capa, inspección humana (Markdown), consumo mecánico y render a contexto LLM.

## 7. Discrepancias detectadas

- `compendio/README.md` sigue describiendo el estado **vacío/pre-F5** (“Vacío… en la Fase 5 se
  migrarán…”), obsoleto tras R3. Es una **discrepancia documental** (no producto). Se anota para
  el handoff; **no** se corrige en este gate (fuera de alcance).
- No existe sección “H-COMPENDIO” en `docs/BACKLOG.md`/`docs/PLAN_FASES.md`; el gate la introduce.
