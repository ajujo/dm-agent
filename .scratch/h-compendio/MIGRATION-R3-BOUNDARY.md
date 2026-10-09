# MIGRATION-R3-BOUNDARY — Esbozo de migración (NO implementado)

- **Base:** `d4f73c8…`. Este documento **no ejecuta** ninguna migración. R3 está congelado.

## Estado actual (R3)

```text
compendio/srd_5.2.1/clases.json       # agregado + fuente + version_schema
compendio/srd_5.2.1/especies.json     # agregado
compendio/srd_5.2.1/trasfondos.json   # agregado
```

`cargar_catalogo(raiz)` lee esos tres ficheros y devuelve `Catalogo`. Los IDs (`fighter`, `elf`,
`sage`) llegan a `Ficha.clase_id`/`especie_id`/`trasfondo_id`.

## Estado futuro (arquitectura H-COMPENDIO)

```text
compendio/
├── manifest.json                       # namespace=srd, schema_version por familia, fuente/licencia
└── srd_5.2.1/
    ├── clases/fighter.json …
    ├── especies/elf.json …
    └── trasfondos/sage.json …
compendio/_generated/…                  # Markdown derivado (entidad + agregado)
storage/campañas/<c>/compendio/         # capa campaign (homebrew)
storage/compendio/                      # capa user
<fuera del repo>/…                      # capa private (H5)
```

## Qué permanece (lógico)

- **Modelos:** `EntradaClase`/`EntradaEspecie`/`EntradaTrasfondo` (o equivalentes tipados por
  familia) siguen siendo el contrato semántico.
- **IDs:** `fighter`/`elf`/`sage` siguen válidos y siguen siendo lo que se guarda en `Ficha`.
  Un ID desnudo R3 resuelve **incondicionalmente** a `srd:<kind del sitio>:<id>`
  (`Ficha.clase_id="fighter"` ⇒ `srd:clase:fighter`), con independencia de capas homebrew
  cargadas. Una entidad de campaña llamada `fighter` **no** vuelve ambiguo ni cambia el
  significado de los bytes R3 persistidos (LEGACY BARE-ID INVARIANT, post-Sol C1).
- **Kinds R3 congelados:** `clase`, `especie`, `trasfondo` (contenido canónico; el nombre del
  directorio de familia es una pista de almacenamiento, no identidad — post-Sol C3).
- **Semántica de valores:** `dado_golpe`, `es_lanzador`, `paquete_creacion`, `sugerencia_atributos`
  se preservan.
- **Frontera R3/R4:** sin `competencias`/conjuros en `Ficha`.

## Qué se adapta

- **Loader:** un adaptador de compatibilidad acepta el formato agregado R3 **y** el formato por
  entidad, produciendo el mismo `Catalogo` lógico. Decisión: el adaptador vive en la wave de
  implementación, no en H-COMPENDIO.
- **`cargar_catalogo`:** se generaliza a “descubrimiento por familia + adaptador legado”; su
  contrato público puede mantenerse para no tocar R3.
- **Proyección:** el catálogo gana Markdown derivado; las fichas de personaje (R3) no cambian.

## Qué se mueve (sólo en la wave de migración, no ahora)

- Los 3 agregados R3 → ficheros por entidad, con **equivalencia byte/semántica** demostrada.
- La fuente/versión de `clases.json` → `manifest.json`.

## Puente de compatibilidad

- Mientras existan agregados R3, el loader los lee como capa `srd` en modo legado.
- Los nuevos families (equipo, hechizos, …) nacen ya en per-entidad.
- No hay doble autoridad: o el formato es legado (agregado) o es per-entidad; nunca ambos para
  la **misma** entidad.
- La traducción del adaptador es de **formato de almacenamiento**, nunca de **identidad**: los
  IDs lógicos no se traducen y los IDs desnudos R3 siguen resolviendo solo a `srd`.
- Debe existir una única autoridad por entidad en todo momento; el adaptador no es un segundo
  loader permanente ni introduce deuda de traducción de identidad.

## Tests necesarios (futuros, no implementados)

1. Catálogo lógico desde agregado R3 == desde per-entidad (mismos IDs, mismos valores).
2. Todos los tests R3 siguen verdes sin cambios.
3. `Ficha` con IDs desnudos sigue cargando/renderizando.
4. El adaptador rechaza un agregado malformado (fail-closed).
5. Migración idempotente y reversible: rollback a los agregados no cambia semántica.

## Rollback

- La wave de migración debe poder **abortarse** dejando los agregados R3 intactos (o restaurarlos
  desde backup `storage/_backups/` según AGENTS §16). La migración no debe borrar los agregados
  hasta que la equivalencia esté verde y revisada.

## Decisión de este gate

**No se migra nada ahora.** La migración física es una wave futura explícita
(`H-COMPENDIO-MIG`, nombre a fijar) con tests de equivalencia y rollback. H-COMPENDIO sólo
garantiza que la arquitectura elegida la hace posible sin romper R3.
