# LAYERING-AND-PRECEDENCE — Capas del compendio

- **Base:** `d4f73c8…`. Contrato de diseño (ADR-0020 HC-3/HC-4/HC-9/HC-11). No implementado.

## Capas

| Capa | Namespace | Raíz física | `content_class` | Versionado en git |
|---|---|---|---|---|
| BUILT-IN / SRD | `srd` | `compendio/` (repo) | `srd` | sí |
| CAMPAIGN | `campaign_<slug(campaña_id)>` | `storage/campañas/<c>/compendio/` | `homebrew` | no (storage) |
| USER | `user` | `storage/compendio/` del usuario | `homebrew` | no |
| PRIVATE (futuro H5) | `private` | fuera del repo | `private` | nunca |

Cada capa tiene su `manifest.json` (namespace, `schema_version` por familia, procedencia,
`content_class`, namespaces habilitados). El manifest **no** enumera entidades.

**Biyección namespace↔raíz (post-Sol C6).** Dentro de un contexto de resolución, **un namespace
canónico corresponde a exactamente una raíz autoritativa**. Montar el mismo namespace desde dos
raíces ⇒ **error fail-closed** antes de completar el indexado. No hay *first/last wins*,
precedencia por ruta, fusión silenciosa ni overlay implícito. Varios namespaces distintos pueden
originarse bajo un mismo árbol físico si el descubrimiento lo permite.

## Precedencia

- **Intra-capa:** identidad duplicada ⇒ **fail-closed** (sin last-file-wins).
- **Inter-capa:** **sin override implícito**. El mismo `local_id` en namespaces distintos coexiste
  como entidades distintas (`srd:equipo:longsword` vs `campaign_<id>:equipo:longsword`).
- **Duplicado de identidad canónica completa** (`namespace`, `kind`, `local_id`) ⇒ **fail-closed**,
  venga de donde venga dentro del mismo contexto.
- **IDs desnudos:** solo son compatibilidad legacy R3 y resuelven **solo** a `srd` con el `kind`
  del sitio (post-Sol C1); una referencia **nueva** sin cualificar es un error de sintaxis. **No**
  existe resolución por capas ni estado «ambiguo» para IDs desnudos.
- Una referencia **cualificada** resuelve exactamente ese namespace/kind/id.

## Identidad de campaña (post-Sol C2)

- El namespace de campaña es `campaign_<slug(campaña_id)>`; **campaña A ≠ campaña B** aunque
  `kind` y `local_id` coincidan.
- La identidad canónica de campaña es `Campaña.id` de `campañas/<id>/meta.json` (R1-01: `id ==
  nombre del directorio`). Renombrar la carpeta sin cambiar `id` ya es un error de carga, así que
  **no muta en silencio** la identidad lógica.
- `slug(...)` = normalización determinista ya existente (NFKD, ASCII, minúsculas,
  no-`[a-z0-9]`→`_`, recorte).
- **Referencias cross-campaña:** prohibidas en v1 (fail-closed), salvo composición explícita
  futura, que no se diseña aquí.
- Dos campañas montadas cuyos namespaces colisionen ⇒ **fail-closed** (no fusión silenciosa).

## Override declarativo (diferido, no adoptado)

Si el producto pide editar una entidad SRD sin duplicarla, la única forma admisible será un
registro **explícito** (p. ej. `compendio/<capa>/overrides/<kind>/<id>.json`) que:
- declara `{target: "srd:kind:id", patch/rederivación}`,
- preserva la procedencia del original,
- define precedencia **documentada y testeada**,
- no cambia la identidad ni el significado de referencias cualificadas.

No se adopta ahora; se deja como decisión futura explícita.

## Procedencia / licencia (post-Sol C5)

- La procedencia se **hereda** de la capa/manifest. Una entidad sólo lleva `provenance` propio
  si difiere de su capa.
- **Procedencia efectiva por entidad** = defaults del manifest de capa ⊕ overrides opcionales de
  la entidad, para `source`, `source_version`, `license`, `attribution`, `content_class` y
  elegibilidad de redistribución.
- `license`/`attribution`/`content_class` viven en el manifest; no se repiten por entidad salvo
  excepción. La redistribución se decide por la clasificación **efectiva por entidad**.
- Agregados públicos, Markdown derivado e índices exportados usan procedencia efectiva y **no
  incluyen** una entidad no redistribuible/privada solo porque su manifest padre sea
  redistribuible. `private` nunca es redistribuible.

## Frontera privada (H5, sólo interfaz) — post-Sol C4

- La capa `private` tiene namespace y raíz propios, fuera del repo.
- El loader la **soporta** pero no la exige; los índices públicos **no** la enumeran.
- **Partición de índice:** las entidades privadas nunca entran en el índice enumerable
  público/redistribuible; viven en un espacio de índice privado/no público.
- **Política central de visibilidad:** toda enumeración/diagnóstico/serialización que exponga
  identidad (catálogos, listados, agregados, Markdown, búsqueda, diagnósticos de «IDs conocidos»,
  errores de referencia, recorrido de referencias, export) pasa por una única decisión de
  visibilidad.
- Un alias/id público **no** resuelve a `private`; un lookup de bajo nivel puede conocer la
  existencia sin hacerla enumerable.
- **No fuga por errores:** el patrón R3 `_conocidos` (lista de IDs en el mensaje) debe enumerar
  solo entidades visibles para el contexto del llamante.
- El contenido privado puede permanecer fuera de git, fixtures, logs y evidencia.
- H5 decide formatos/visibilidad/UX; H-COMPENDIO garantiza la **partición y el filtro**, no la UX.

## Aislamiento de campaña

El compendio de la campaña A vive bajo `storage/campañas/A/` con namespace
`campaign_<slug(A)>` y no es visible desde la B ni desde `srd`. Las referencias cross-campaña
fallan cerrado en v1. La selección/lectura R3 (`M.personaje_activo_id`, fichas) no cambia.
