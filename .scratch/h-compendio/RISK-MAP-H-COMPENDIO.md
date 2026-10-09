# RISK-MAP-H-COMPENDIO — Riesgos y mitigaciones

- **Base:** `d4f73c8…`. Diseño; sin implementación.

| # | Riesgo | Mitigación (ADR-0020) | Severidad si no se mitiga |
|---|---|---|---|
| C1 | Identidad ambigua (mismo local_id en capas/kinds) | Identidad `(namespace,kind,local_id)`; IDs desnudos solo compatibilidad R3 ⇒ `srd` con el kind del sitio (regla uniforme, sin ambigüedad); refs nuevas cualificadas | CRITICAL |
| C2 | Doble autoridad (agregado + per-entidad) | Agregado sólo derivado; per-entidad canónico | CRITICAL |
| C3 | Corrupción cross-campaña | Namespace de campaña `campaign_<slug(id)>`; refs cross-campaña fail-closed en v1; sin enumeración cruzada | CRITICAL |
| C4 | Contenido no-SRD/privado redistribuido | Procedencia efectiva por entidad; `private` fuera del repo; agregados/export usan clasificación efectiva y no materializan no redistribuible | CRITICAL |
| C5 | Override implícito silencioso | Sin precedencia implícita; duplicado de identidad canónica completa fail-closed; override sólo explícito y diferido | MODERATE |
| C6 | Referencias colgantes | Validación tipada en el loader: ausente / wrong-kind / nueva sin cualificar ⇒ error fail-closed | MODERATE |
| C7 | No determinismo de carga | Descubrimiento ordenado; igual contenido ⇒ igual índice | MODERATE |
| C8 | Migración R3 que rompe IDs/semántica | R3 lógico preservado; migración física futura con equivalencia + rollback | MODERATE |
| C9 | Markdown como autoridad | MD derivado/no canónico; sin MD→modelo | MODERATE |
| C10 | Fuga del compendio privado | Partición de índice público/privado + filtro central de visibilidad + no fuga por diagnósticos (`_conocidos` acotado al contexto) | MODERATE |
| C11 | Sobreingeniería (DB/vector antes de necesidad) | FS+memoria; umbrales medidos para reconsiderar | LOW |
| C12 | Familia de esquema monolítica | Envelope mínimo + payload tipado por familia | LOW |
| C13 | Conflación de versiones (esquema/fuente/contenido) | Tres ejes separados | LOW |
| C14 | `compendio/README.md` obsoleto (dice “vacío”) | Discrepancia documental anotada; corregir en implementación | LOW |
| C15 | R4 decide mecánicas demasiado pronto | Frontera R4/H3/H4 explícita; sólo arquitectura aquí | LOW |

| C16 | Mismo namespace montado desde dos raíces | Biyección namespace↔raíz: mismo namespace + múltiples raíces ⇒ fail-closed antes de indexar | MODERATE |

## Riesgos de omisión del gate

- Si no se decide la identidad/namespace antes de R4, los IDs R3 se vuelven ambiguos y la
  migración sería rompedora ⇒ C1.
- Si no se decide la capa/homebrew, R5 (privado) heredaría una arquitectura incapaz de aislar
  contenido ⇒ C10.

## Riesgos aceptados

- Mayor disciplina (manifest/procedencia/refs cualificadas) a cambio de reproducibilidad.
- Verbosidad de referencias sin override implícito.

Ninguno requiere acción en este gate (es diseño puro).
