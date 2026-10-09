# OPTIONS-H-COMPENDIO — Alternativas evaluadas

- **Base:** `d4f73c8…`. Acompaña a `ADR-0020`. Ninguna opción se implementa.

## HC-1 — Granularidad de almacenamiento

| Opción | Diffs/merge | Override/edición | Validación | Carga | Markdown | 10³ entidades | Veredicto |
|---|---|---|---|---|---|---|---|
| A: agregado por familia (R3) | malos (todo el fichero) | familia entera | familia entera | 1 parse/familia | agregado | ficheros de MB, conflictos | **RECHAZADA** como canónico |
| B: fichero por entidad | atómicos | por entidad | por entidad | N parses pequeños | por entidad + agregado derivado | escala bien | **ELEGIDA** |
| C: híbrido per-entidad + agregado canónico | atómicos, pero 2 autoridades | riesgo de divergencia | doble | doble | doble | dos fuentes | **RECHAZADA** (doble autoridad) |
| C′: per-entidad + agregado **derivado** | atómicos | por entidad | por entidad | 1 indexado | derivado | escala bien | **ELEGIDA** (el agregado nunca es autoridad) |

## HC-2 — Identidad / namespace

| Opción | Estable | Portable | Capas | Compatible R3 | Legible | Veredicto |
|---|---|---|---|---|---|---|
| `local_id` plano | sí | no (colisiona) | no | sí | sí | insuficiente |
| cadena cualificada `ns:kind:id` | sí | sí | sí | sí (id desnudo = built-in) | sí | **ELEGIDA** |
| objeto `{ns,kind,id}` | sí | sí | sí | con adaptador | verboso en JSON | equivalente; se prefiere la cadena por compacta |
| identidad derivada de ruta | no (renombrar la cambia) | sí | sí | sí | sí | **RECHAZADA** como autoridad |

## HC-3 — Capas

| Opción | Frontera legal | Homebrew | Privado | Veredicto |
|---|---|---|---|---|
| una raíz para todo | se mezcla | sí | no separado | RECHAZADA |
| raíces por capa + namespace (campaña con scope `campaign_<id>`) | limpia | sí | preparado | **ELEGIDA** |

## HC-4 — Colisiones / precedencia

| Opción | Determinista | Seguro | Override | Veredicto |
|---|---|---|---|---|
| last-file-wins | no | no | implícito | RECHAZADA |
| precedencia implícita por capa (`campaign>user>srd`) | sí | riesgo de shadowing silencioso | implícito | RECHAZADA como **default** |
| sin override; namespaces distintos + referencia cualificada | sí | alto | explícito por referencia | **ELEGIDA** |
| override declarativo explícito (`overrides`) | sí | alto si se valida | explícito | **DIFERIDO** (solo si se aprueba; preserva procedencia) |

## HC-5 — Loader

| Opción | Determinismo | Autoridad | Veredicto |
|---|---|---|---|
| descubrimiento FS ordenado + validación all-or-nothing | alto | única | **ELEGIDA** |
| manifest enumera entidades | alto | segunda lista manual | RECHAZADA |
| best-effort (salta inválidas) | sí | referencias colgantes | RECHAZADA |

## HC-7 — Versionado

| Opción | Ruido | Precisión | Veredicto |
|---|---|---|---|
| `version` por entidad | alto | baja | RECHAZADA |
| `version_schema` por familia (manifest) + `source`/edición | bajo | alta | **ELEGIDA** |

## HC-12 — Base de datos

| Opción | Coste | Necesidad v1 | Veredicto |
|---|---|---|---|
| FS + memoria | bajo | suficiente a 10³–10⁴ | **ELEGIDA** |
| SQLite/FTS | medio | no demostrada | **DIFERIDO** (umbrales) |
| vector DB | alto | no | **DIFERIDO** |

## Decisión de override (la que más difiere)

Se compara explícitamente:

- **Con precedencia implícita** (`campaign > user > srd`): una referencia desnuda
  `srd:equipo:longsword` resolvería al longsword de la campaña si existe, cambiando su mecánica
  según la capa cargada. Fácil para el usuario, peligroso para la reproducibilidad y el
  versionado; un cambio en homebrew altera silenciosamente el significado de datos guardados.
- **Sin override implícito** (elegido): el homebrew vive en su namespace y la referencia es
  cualificada; para usar una variante, la campaña referencia
  `campaign_<slug(campaña_id)>:equipo:longsword`. Explícito, reproducible, testeable. Coste: más
  verboso.

**IDs desnudos (post-Sol C1).** Un ID desnudo R3 no participa de esta decisión: resuelve
incondicionalmente a `srd` con el `kind` del sitio. No es una referencia desnuda «a resolver por
capas» sino sintaxis de compatibilidad legacy; las referencias nuevas son siempre cualificadas.

**Decisión:** sin override implícito. Un override explícito, si se pide en el futuro, se añade
como registro declarativo con procedencia preservada y precedencia documentada/testeada.
