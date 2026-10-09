# VERIFICACION-SOL-H-COMPENDIO — Revisión de arquitectura adversarial final

- **Revisor:** GPT-5.6 Sol (gate de arquitectura, solo revisión).
- **Fecha:** 2026-10-09.
- **Worktree:** `~/Lab/Workspace/dm-agent-h-compendio` (rama `h-compendio`).
- **Base declarada:** `d4f73c8bc470378050ced3be4079d1812e59f974`.
- **Modo:** REVIEW-ONLY. No se implementa, no se toca producto, tests ni historia. Este
  informe es el único artefacto nuevo.

---

## 1. Base / verificación de procedencia

| Comprobación | Comando | Resultado |
|---|---|---|
| HEAD | `git rev-parse HEAD` | `d4f73c8bc470378050ced3be4079d1812e59f974` |
| Rama | `git branch --show-current` | `h-compendio` |
| `git status --short` | — | ` M docs/decisiones/README.md`, `?? .scratch/h-compendio/`, `?? docs/decisiones/0020-compendio-extensible.md` |
| `git diff --check` | — | limpio |
| `git diff <base> -- src` | — | **vacío** |
| `git diff <base> -- tests` | — | **vacío** |
| `git diff <base> --stat` | — | `docs/decisiones/README.md | 1 +` |

El commit base es el de integración de R3 (`test: cierra conformidad y documentación de R3`,
`Fri Oct 9 07:26:17 2026 +0200`). HEAD **es exactamente** la base requerida: **no hay commits
adicionales**; todo el material H-COMPENDIO vive como cambios de documentación sin commitear.

**Corrección de nomenclatura del material.** El brief lista `REFERENCE-MODEL-H-COMPENDIO.md`,
`LAYERING-AND-PRECEDENCE-H-COMPENDIO.md` y `MIGRATION-R3-BOUNDARY-H-COMPENDIO.md`; los ficheros
reales son `REFERENCE-MODEL.md`, `LAYERING-AND-PRECEDENCE.md` y `MIGRATION-R3-BOUNDARY.md`. Son
los mismos documentos; se anota solo como discrepancia de nombres (LOW).

**Apoyo empírico de compatibilidad R3 (no destructivo).** El `dm_agent` instalado en el entorno
`rpg` resuelve a otro worktree, así que la suite completa colecciona con errores de import si se
lanza tal cual. Con `PYTHONPATH=src` sobre este worktree, el subconjunto congelado de catálogo e
identidad pasa:

```
PYTHONPATH=src python -m pytest tests -q -k "catalogo or identidad"
101 passed, 4003 deselected
```

Esto confirma que R3 (esquema `Catalogo`, loader, `Ficha`/identidad) está verde en la base. El
rojo de colección por defecto es un artefacto de entorno (paquete editable apuntando a otro
árbol), no un defecto del repo ni del diseño.

---

## 2. Verificación de alcance

| Delta | Esperado | Real |
|---|---|---|
| Producto | 0 | **0** (no hay cambios fuera de `docs/` salvo `.scratch/`) |
| `src` | 0 | **0** |
| `tests` | 0 | **0** |
| Documentación | ADR-0020 (nuevo, sin commitear) + índice README | confirmado |

No se reabre R2 ni R3. No se inicia R4. No se resuelve ningún LOW de forma oportunista.

---

## 3. Veredicto ejecutivo

**La dirección arquitectónica de H-COMPENDIO es válida y es la mínima razonable para la escala
objetivo.** La autoridad única (per-entidad JSON, agregados/Markdown derivados), la identidad
`(namespace, kind, local_id)` serializada como `namespace:kind:local_id`, el «sin override
implícito», el loader FS determinista all-or-nothing y la separación de ejes de versión están
bien fundados y son compatibles con R2/R3 congelados.

Sin embargo, la revisión adversarial encuentra **cinco invariantes de borde subespecificadas**
que tocan precisamente las áreas que el propio prompt marca como no degradables: identidad
global determinista, resolución de IDs desnudos en la frontera R3, aislamiento privado/no-SRD,
procedencia efectiva por entidad y unicidad de namespace entre raíces. Ninguna es un fallo
fundacional; todas requieren una corrección documental/acotada antes de aprobar. **No hay
CRITICAL ni BLOCKER.**

**Veredicto: AMARILLO — H-COMPENDIO APROBABLE TRAS CORRECCIONES ACOTADAS.**

Hallazgo central: el diseño dice simultáneamente (a) «un id desnudo se interpreta en `srd`»
(HC-2/REFERENCE) y (b) «un id desnudo presente en >1 capa ⇒ error de ambigüedad»
(HC-4/HC-6/REFERENCE). Para `Ficha.clase_id="fighter"` las dos reglas se contradicen en cuanto
existe `campaign:clase:fighter`; sin fijar cuál gobierna, hay riesgo de resolución
contexto-dependiente — exactamente lo que el gate prohíbe.

---

## 4. Hallazgos ordenados por severidad

### CRITICAL / BLOCKER

Ninguno.

### MAJOR

**MAJOR-1 — Doble semántica del ID desnudo rompe la frontera R3.**
- Evidencia: `REFERENCE-MODEL.md` («Compatibilidad R3 / legacy»): «Un id desnudo (`fighter`) se
  interpreta en el namespace built-in (`srd`)» y, unas líneas después, «Un id desnudo presente
  en >1 capa ⇒ **error de ambigüedad**». HC-4 y HC-6 repiten la ambigüedad. HC-2 afirma que el
  ID desnudo sigue siendo el valor almacenado en `Ficha.clase_id`.
- Hecho R3 verificado: `src/dm_agent/esquemas/ficha.py:97-99` (`clase_id`/`especie_id`/
  `trasfondo_id` son `str | None` **sin namespace**); `personaje/identidad.py` resuelve por
  pertenencia al catálogo único. En R3 no hay capas, por eso es determinista; con `campaign` y
  `user` deja de serlo.
- Escenario de fallo: una campaña crea `campaign:clase:fighter`. Entonces `Ficha.clase_id=
  "fighter"` es simultáneamente «srd fighter» (regla de compat) y «ambiguo» (regla de colisión).
  Según qué regla gane, o se rompe la ficha congelada, o el significado del ID desnudo depende
  del conjunto de capas cargado (contexto-dependiente).
- Impacto: identidad + compatibilidad R3 congelada.
- Corrección requerida (invariante, no implementación): fijar **una única** regla uniforme para
  IDs desnudos. La única compatible con R3 congelado es: los IDs desnudos almacenados en campos
  de identidad de `Ficha` resuelven **incondicionalmente a `srd`**, sin ambigüedad, con
  independencia de las capas homebrew cargadas. Las referencias internas del compendio deben o
  bien exigir cualificación completa, o bien usar la misma regla fija (`srd`), nunca una
  resolución «a veces desnuda = X». Prohibido que la resolución de un ID desnudo dependa del
  contexto de carga.

**MAJOR-2 — El namespace `campaign` no incluye la identidad de campaña ⇒ identidad no
globalmente determinista.**
- Evidencia: HC-2 define `namespace ∈ {srd, campaign, user, private}`; HC-3 mapea `campaign` a
  `storage/campañas/<c>/compendio/`. La representación canónica `campaign:eq:longsword` es la
  **misma** cadena para la campaña A y la B.
- Escenario de fallo: cualquier proceso que cargue/valide dos campañas a la vez (herramientas,
  tests, validación cruzada) produce colisión de identidad exacta para entidades distintas
  (T16/T17).
- Impacto: la afirmación «identidad globalmente determinista» (HC-2, Q2) es falsa tal cual.
- Corrección requerida: o el namespace de campaña incorpora el identificador de campaña
  (`campaign:<campaign_id>` o equivalente), o se declara explícitamente que la identidad
  cualificada es **scope-local** a una única campaña activa, con prohibición y fallo cerrado de
  toda operación cross-campaña y con esa restricción documentada como parte del contrato de
  identidad.

**MAJOR-3 — El aislamiento privado/no-SRD está afirmado, no arquitectado.**
- Evidencia: HC-11 y `LAYERING-AND-PRECEDENCE.md` afirman que los índices públicos «no la
  enumeran ni la resuelven desde aliases públicos», pero no definen el mecanismo. `RISK-MAP`
  enumera vías de fuga (índices públicos, agregados, Markdown, diagnósticos, mensajes de error,
  serialización, referencias cruzadas) y solo las afirma como mitigadas.
- Hecho R3 verificado que ya es una fuga en miniatura: `personaje/catalogo.py` construye errores
  con `_conocidos([...])` que listan todos los IDs conocidos. Un loader de H5 que reutilice ese
  patrón filtraría IDs privados por el canal de error/diagnóstico.
- Escenario de fallo: contenido privado cargado en el mismo índice que el público; una
  enumeración de catálogo, un mensaje de error, un agregado generado o un log de evidencia
  exponen el ID o el contenido privado (T15).
- Impacto: frontera H5 / anti-spoiler (AGENTS §18 declara P0).
- Corrección requerida: la capa privada debe vivir en una **partición de índice separada** que
  nunca se fusione con los índices públicos, y toda ruta de enumeración/serialización/
  diagnóstico/mensaje de error debe aplicar un **filtro central de visibilidad por namespace
  autorizado**. «Fuera del repo» no es aislamiento suficiente. Los mensajes de error deben
  acotarse a los namespaces autorizados para el llamante.

**MAJOR-4 — `kind` / familia / directorio no están separados de forma explícita (borde de
OD-2).**
- Evidencia: HC-1 usa `<familia>` en la ruta; REFERENCE identifica `kind = familia`;
  `MIGRATION-R3-BOUNDARY.md` escribe directorio `clases/` (plural) mientras el `kind` esperado
  es `clase` (singular). El envelope («Frontera de esquema») menciona `kind` como campo, pero
  ningún documento fija la procedencia canónica de `kind` ni la coherencia ruta↔kind.
- Escenario de fallo: si el `kind` se infiere del nombre del directorio, renombrar la carpeta
  muta la identidad lógica — violando el rechazo explícito de «identidad derivada de la ruta» y
  convirtiendo OD-2 en una decisión de identidad.
- Corrección requerida: `kind` es **contenido canónico declarado en la entidad**; el directorio
  es solo una pista de descubrimiento validada por **coherencia exacta** (discrepancia ⇒
  fail-closed). El nombre de familia/directorio no participa en la identidad. Con este
  invariante, OD-2 (nombres) queda realmente diferible.

**MAJOR-5 — La procedencia a nivel de entidad no cubre la redistribución.**
- Evidencia: HC-9 coloca `content_class` y `license` en el manifest de capa y dice que una
  entidad solo lleva `provenance` propio «si difiere». No se especifica que una excepción de
  entidad pueda cambiar `content_class`/`license` ni cómo se computan los artefactos derivados.
- Escenario de fallo: una entidad no redistribuible dentro de una capa redistribuible acaba en
  un agregado Markdown/JSON público porque el agregado se computa desde el manifest de capa
  (T18). Choca con la prohibición de copyright de AGENTS §15/§18.
- Corrección requerida: la procedencia **efectiva** es por entidad (override de entidad
  reemplaza al de capa para `license`/`content_class`); todo artefacto derivado/agregado se
  computa usando procedencia efectiva y una entidad no redistribuible **no puede** aparecer en
  un agregado público.

### MINOR

- **M1 — Clave de ordenación del índice incompleta.** HC-5 ordena por `(familia, local_id)`.
  Con capas, dos entidades pueden compartir `(familia, local_id)` en namespaces distintos; la
  clave determinista debe ser `(namespace, kind, local_id)`. No rompe la autoridad, pero es
  impreciso para «igual contenido ⇒ igual índice».
- **M2 — Biyección namespace↔raíz no exigida.** T17 (mismo namespace montado desde dos raíces)
  no está cubierto por «duplicado intra-capa»; falta el invariante de que cada namespace tiene
  exactamente una raíz y que un namespace repetido falla cerrado.
- **M3 — Duplicados de descubrimiento.** Symlinks/hardlinks/`INode` repetidos y variantes de
  mayúsculas en FS case-insensitive no están tratados. El slug es ASCII-minúscula, lo que ayuda,
  pero el discovery debe fallar cerrado ante dos rutas que resuelven el mismo `(namespace, kind,
  local_id)`.
- **M4 — `content_revision` sin invariante de monotonía.** HC-7 lo declara opcional por entidad
  sin decir que un cambio de contenido deba incrementarlo ni que un decremento sea error.
- **M5 — Deuda documental.** `VERIFICACION-H-COMPENDIO.md` §8 dice que «este ADR introduce» una
  sección en `BACKLOG`/`PLAN_FASES`, pero `git status`/`rg` no muestran ninguna sección
  H-COMPENDIO en esos ficheros. `compendio/README.md` sigue describiendo el estado pre-F5
  («Vacío»). Son deuda documental, no arquitectura.

### LOW

- Nombres de fichero del material distintos de los declarados en el brief (ver §1).
- Conceptos de alias/localización/override declarativo están correctamente diferidos; no
  bloquean.
- Umbrales de escala (~5.000 entidades, ~250 ms, ~10 MB) son arbitrarios pero inofensivos y
  están marcados como «a medir».

---

## 5. Adjudicación HC-1 … HC-12

| Decisión | Adjudicación | Razón |
|---|---|---|
| HC-1 Almacenamiento per-entidad canónico, agregados derivados | **PASS** | Autoridad única clara; agregados explícitamente no autoritativos. |
| HC-2 Identidad `(namespace, kind, local_id)` / `namespace:kind:local_id` | **NEEDS CONSTRAINT** | Separador `:` no está en el slug ⇒ parseo unívoco y FS-safe; pero falta la regla uniforme del ID desnudo (MAJOR-1) y la unicidad de namespace `campaign` (MAJOR-2). |
| HC-3 Capas srd/campaign/user/private | **NEEDS CONSTRAINT** | Separación conceptual correcta; `layer`/`namespace` son 1:1 (redundancia aceptable), pero falta biyección namespace↔raíz (M2) y scope de campaña (MAJOR-2). |
| HC-4 Colisiones / sin override implícito | **PASS (condicionado)** | «Sin override implícito» es coherente con el resto; la única operación que aparentemente rompe la regla es la resolución de IDs desnudos (MAJOR-1), que hay que fijar. |
| HC-5 Loader determinista all-or-nothing | **NEEDS CONSTRAINT** | All-or-nothing y validación tipada correctos; clave de ordenación incompleta (M1) y duplicados de discovery (M3). |
| HC-6 Referencias tipadas fail-closed | **PASS (condicionado)** | Errores tipados y no-fuzzy bien definidos; hereda MAJOR-1 en IDs desnudos y MAJOR-3 en refs a privado. Sin motor de grafo universal: correcto. |
| HC-7 Versionado por tres ejes | **PASS** | `schema_version`/`content_revision`/`source_version` genuinamente independientes; rechazo de versión desconocida fail-closed. Menor: monotonía de `content_revision` (M4). |
| HC-8 Markdown derivado, idempotente y atómico | **PASS** | No MD→modelo; primitiva atómica real verificada (`estado/io.py:actualizar_pending_atomico_durable`). OD-4 es política de almacenamiento, no autoridad. |
| HC-9 Procedencia / licencia por manifest | **NEEDS CONSTRAINT** | Herencia correcta y evita duplicación; falta que la excepción de entidad cubra redistribución (MAJOR-5). |
| HC-10 Migración R3 diferida | **PASS** | Preserva modelos/IDs lógicos; migración física no se cuela. Exactamente el invariante requerido. |
| HC-11 Frontera privada | **NEEDS CONSTRAINT** | Es una frontera de API plausible, pero hoy está afirmada, no arquitectada (MAJOR-3). H5 permanece abierto; este gate solo debe fijar el aislamiento. |
| HC-12 FS + índices en memoria; DB diferida | **PASS** | Adecuado y acotado a la escala 10³–10⁴; sin sobreingeniería de DB/vector. |

---

## 6. Matriz adversarial T1 … T20

| # | Caso | Clase | Justificación |
|---|---|---|---|
| T1 | Duplicado exacto en la misma fuente física | **PASS** | Colisión intra-capa ⇒ fail-closed (HC-4). |
| T2 | Duplicado exacto entre raíces/capas | **NEEDS CONSTRAINT** | Distinto namespace ⇒ coexisten (PASS); mismo namespace desde dos raíces queda indefinido (M2). |
| T3 | Mismo `local_id`, distinto `kind` | **PASS** | La identidad incluye `kind`; el sitio de la referencia declara el `kind`. |
| T4 | Mismo `local_id`, mismo `kind`, distinto namespace | **PASS** | Coexisten; referencia cualificada resuelve exacto. |
| T5 | Override implícito intentado | **PASS** | Sin precedencia por capa; requiere referencia cualificada/override explícito. |
| T6 | Referencia tipada ausente | **PASS** | `ReferenciaAusente` determinista. |
| T7 | Referencia tipada a `kind` incorrecto | **PASS** | `KindIncorrecto` determinista. |
| T8 | Identidad cualificada malformada | **PASS** | `ReferenciaInvalida`; path safety antes de tocar disco. |
| T9 | Referencia legacy desnuda ambigua | **NEEDS CONSTRAINT** | Contradicción de reglas para `Ficha.*_id` (MAJOR-1). |
| T10 | Rename / ID drift | **PASS (condicionado)** | ID desde contenido; ruta revalidada. Falta coherencia ruta↔`kind` (MAJOR-4). |
| T11 | Markdown derivado editado a mano | **PASS** | Divergencia detectada; nunca es autoridad. |
| T12 | Agregado obsoleto | **PASS** | Derivado y regenerable; no autoridad. |
| T13 | `schema_version` no soportada | **PASS** | Rechazo explícito, sin fallback. |
| T14 | Entidad malformada entre válidas | **PASS** | All-or-nothing aborta la carga. |
| T15 | Entidad privada/no-SRD alcanzable desde índice público | **NEEDS CONSTRAINT** | Falta partición de índice + filtro central (MAJOR-3). |
| T16 | Referencia cross-campaña | **NEEDS CONSTRAINT** | Namespace `campaign` sin id de campaña (MAJOR-2). |
| T17 | Mismo namespace montado desde dos raíces | **NEEDS CONSTRAINT** | Biyección namespace↔raíz no exigida (M2). |
| T18 | Excepción de procedencia/licencia dentro de manifest heredado | **NEEDS CONSTRAINT** | Override de entidad no cubre redistribución (MAJOR-5). |
| T19 | Regeneración de artefacto derivado interrumpida | **PASS** | Primitiva atómica `tmp+fsync+replace+fsync dir` verificada; `.md` no es entrada. |
| T20 | Recarga determinista de los mismos bytes | **PASS** | Orden explícito e independiente de mtime/SO; refinar clave a `(namespace, kind, local_id)` (M1). |

**Resumen:** PASS 14; NEEDS CONSTRAINT 6; BLOCKER 0.

---

## 7. Clasificación OD-1 … OD-4

**OD-1 — Override declarativo explícito: SAFE TO DEFER.**
El «sin override implícito» ya está fijado y es suficiente para R4-W0. Un override explícito
futuro no altera la identidad ni la resolución cualificada. Condición de borde: la regla
uniforme del ID desnudo (MAJOR-1) debe fijarse **ahora**, porque el override no la resuelve y su
ausencia sí bloquea la carga de fichas R3.

**OD-2 — Nombres exactos de familia/directorio: MUST BE CONSTRAINED NOW (el naming en sí sigue
diferido).**
Los nombres concretos (español/inglés) pueden diferirse, pero **antes de aprobar** hay que fijar
que `kind` es contenido canónico y que el directorio es solo pista de descubrimiento validada
por coherencia exacta (MAJOR-4). Sin ese invariante, OD-2 deja de ser cosmético y se convierte en
decisión de identidad.

**OD-3 — Momento/colocación de la migración física R3: SAFE TO DEFER.**
HC-10 preserva modelos lógicos e IDs y prohíbe el smuggled migration. Invariante de
compatibilidad exigido (ver §9). El adaptador legacy debe producir el mismo objeto lógico y no
puede ser una segunda autoridad: por entidad, o formato agregado R3, nunca ambos.

**OD-4 — Persistencia del Markdown derivado: SAFE TO DEFER.**
Es política de almacenamiento, no de autoridad. HC-8 garantiza que el `.md` nunca es entrada y
que su regeneración es idempotente/atómica. Persistir o generar on-demand no cambia la
autoridad. No requiere constraint adicional para R4-W0.

---

## 8. Respuestas explícitas Q1 … Q14

**Q1. ¿Existe exactamente una autoridad canónica?** Sí. Per-entidad JSON es la única autoridad;
agregados y Markdown son derivados no leídos como entrada (HC-1/HC-8). Sin trayectoria de doble
autoridad, siempre que se respete el invariante del adaptador R3 (OD-3).

**Q2. ¿Identidad globalmente determinista e independiente del layout físico?** Parcialmente.
El parseo `namespace:kind:local_id` es unívoco (slug ASCII sin `:`) y la ruta no es identidad.
Pero la identidad **no** es globalmente determinista mientras `campaign` no incluya el id de
campaña (MAJOR-2), y la resolución de IDs desnudos no es uniforme (MAJOR-1).

**Q3. ¿Namespace, kind/familia y capa suficientemente separados?** Conceptual y necesariamente
sí; `layer` y `namespace` son 1:1. Falta (a) fijar `kind` como contenido y no como directorio
(MAJOR-4) y (b) la biyección namespace↔raíz (M2).

**Q4. ¿Puede diferirse el override explícito?** Sí (OD-1), condicionado a fijar antes la regla
uniforme del ID desnudo.

**Q5. ¿Puede diferirse el naming de directorios/familias?** Sí, pero solo tras fijar el
invariante de independencia identidad↔directorio (MAJOR-4/OD-2).

**Q6. ¿Puede diferirse la migración física R3?** Sí. R3 lógico e IDs se preservan; el adaptador
legacy es una wave futura explícita con equivalencia y rollback. Invariante exacto en §9.

**Q7. ¿Puede diferirse la política de persistencia del Markdown?** Sí (OD-4); no afecta a la
autoridad.

**Q8. ¿Pueden R3 IDs y comportamiento permanecer congelados sin doble autoridad?** Sí, **si y
solo si** se fija la regla uniforme del ID desnudo (MAJOR-1) y el adaptador no coexiste con el
formato per-entidad para la misma entidad (HC-10). Hoy la contradicción de reglas lo pone en
riesgo.

**Q9. ¿Son las referencias deterministas y fail-closed?** Sí en forma general (tipadas,
sin fuzzy, errores nombrados). Heredan las dos lagunas de borde: IDs desnudos (MAJOR-1) y refs a
privado (MAJOR-3).

**Q10. ¿Es el aislamiento privado/no-SRD una frontera arquitectónica y no una convención de
ficheros?** Todavía no: hoy es una convención con intención arquitectónica. Debe añadirse la
partición de índice + filtro central de visibilidad + errores acotados (MAJOR-3) para ser una
frontera real.

**Q11. ¿La procedencia/licencia está modelada suficientemente?** Casi: la herencia por manifest
es correcta y evita duplicación, pero la excepción por entidad debe cubrir `content_class`/
`license` y regir los derivados (MAJOR-5).

**Q12. ¿Es FS + índices en memoria adecuado y acotado para v1?** Sí. Cubre 10³–10⁴ entidades
holgadamente; DB/FTS/vector diferidos con umbrales medidos. Sin dependencias nuevas.

**Q13. ¿La arquitectura es mínima o sobreingenierada?** Mayormente mínima. Alias, localización y
override están correctamente diferidos. No introduce SQLite/vector/plugin manager. El único
concepto que roza la sobreespecificación son los umbrales de escala, marcados como aproximados e
inofensivos. No hay sobreingeniería que bloquee.

**Q14. ¿Está H-COMPENDIO suficientemente cerrado para autorizar planificación de R4-W0?**
No todavía. Con las cinco correcciones acotadas (MAJOR-1…MAJOR-5) y las menores M1/M2, sí.

---

## 9. Evaluación de compatibilidad con R2/R3 congelados

- **R3 verificada en la base:** `esquemas/catalogo.py` (`Catalogo`, `extra="forbid"`, gate
  `version_schema==1`, unicidad **por categoría**), `personaje/catalogo.py` (3 ficheros fijos,
  fail-closed, sin caché) y `personaje/identidad.py` (IDs como autoridad, display derivado).
  El subconjunto de tests de catálogo/identidad pasa (101 passed).
- **Compatibilidad de IDs:** `Ficha.clase_id`/`especie_id`/`trasfondo_id` son IDs desnudos. La
  arquitectura afirma preservarlos; la contradicción MAJOR-1 es el único riesgo real. La unicidad
  por categoría de R3 ya coincide con «mismo `local_id`, distinto `kind` no colisiona» (T3).
- **Ficha v1 / selection / catalog:** no se tocan. R3 no proyecta Markdown de catálogo; el
  Markdown de fichas de personaje no cambia.
- **R2 script/scene:** permanece autoridad separada; el compendio se referencia pero no la
  sustituye.
- **Adaptador legacy:** admisible solo si (a) produce el mismo objeto lógico que el formato
  per-entidad, (b) nunca coexiste con per-entidad para la misma entidad (una autoridad por
  entidad), (c) R3 agregado se lee como capa `srd` en modo legado y (d) se elimina cuando la
  migración física `H-COMPENDIO-MIG` cierre. No debe crear un segundo loader permanente ni deuda
  de traducción de identidad: la traducción es de **formato de almacenamiento**, no de identidad.

**Invariante de compatibilidad exacto exigido para diferir la migración:**
> Mientras existan agregados R3, `cargar_catalogo` debe devolver un catálogo lógico
> byte-equivalente (mismos IDs, mismos valores, mismo gate de versión) y los tests R3 deben
> pasar sin cambios. Ninguna entidad puede existir simultáneamente en formato agregado y
> per-entidad. Los IDs desnudos R3 siguen resolviendo de forma fija a `srd`.

---

## 10. Evaluación de aislamiento privado / no-SRD

- La raíz fuera del repo es **necesaria pero no suficiente**. El diseño actual no define cómo se
  impide que la capa privada entre en índices públicos, agregados, Markdown, serialización,
  diagnósticos, logs o **mensajes de error**.
- Punto ciego concreto y verificable: `personaje/catalogo.py` ya construye errores con la lista
  de IDs conocidos (`_conocidos`). Reutilizar ese patrón en el loader nuevo filtra identidades
  privadas por el canal de error. Esto convierte MAJOR-3 en un hallazgo material, no teórico.
- Veredicto de aislamiento: **frontera plausible pero incompleta**. Debe existir una partición de
  índice privada (nunca fusionada) y un filtro central de visibilidad aplicado en TODA ruta de
  enumeración/serialización/diagnóstico/error. H5 decide formatos/UX/visibilidad; este gate debe
  fijar el aislamiento. Una vez añadido, el boundary es arquitectónico, no una convención.

---

## 11. Evaluación de sobreingeniería / fuga a R4

- **Sobreingeniería:** no material. La arquitectura evita DB/FTS/vector, no introduce motor de
  grafo, no crea «UniversalEntity» ni `data: dict[str,Any]`. Alias/localización/override están
  explícitamente diferidos. Apropiada para 10³–10⁴ entidades.
- **Fuga a R4:** `VERIFICACION-H-COMPENDIO.md` §6 propone una «R4-W0 — COMPENDIUM FOUNDATION»
  con seis componentes y supuestos por wave (R4-01/04/07). Es un **handoff/contrato**, no
  implementación, y ADR-0020 respeta la frontera («no decide mecánicas»). No hay leakage de
  mecánicas H3/H4/H5. Aceptable. Punto a vigilar: no confundir el contrato de handoff con una
  autorización implícita para empezar R4; la autorización es este veredicto.
- **Frontera R4/H3/H4/H5 bien declarada** en ADR-0020 («Frontera de propiedad»).

---

## 12. Condiciones exactas requeridas para la aprobación

Correcciones de documentación/arquitectura acotadas (NO se implementan aquí):

1. **Regla uniforme del ID desnudo (MAJOR-1).** Fijar que los IDs desnudos de identidad R3
   (`Ficha.*_id`) resuelven incondicionalmente a `srd`, independientes de capas homebrew, y que
   las referencias internas del compendio usan una sola regla (cualificación obligatoria o
   fallback fijo), sin resolución contexto-dependiente.
2. **Unicidad global de identidad de campaña (MAJOR-2).** O namespace de campaña con id
   (`campaign:<campaign_id>`), o contrato explícito de scope de campaña única con fallo cerrado
   cross-campaña.
3. **`kind` canónico en contenido, directorio como pista coherente (MAJOR-4).** Discrepancia
   ruta↔`kind` ⇒ fail-closed; el naming de directorio no afecta a la identidad. Esto desbloquea
   OD-2.
4. **Partición privada + filtro central de visibilidad (MAJOR-3).** Índice privado separado,
   nunca fusionado; filtro en enumeración/serialización/diagnóstico/error; mensajes de error
   acotados a namespaces autorizados.
5. **Procedencia efectiva por entidad (MAJOR-5).** El override de entidad cubre `license`/
   `content_class`; los derivados se computan con procedencia efectiva; no redistribuible ⇒
   fuera de agregados públicos.
6. **Biyección namespace↔raíz (M2).** Un namespace, una raíz; namespace repetido ⇒ fail-closed.
7. **Clave de índice `(namespace, kind, local_id)` (M1).**

Tras estas correcciones, OD-1/OD-3/OD-4 permanecen diferidas; OD-2 difiere el naming pero su
invariante de identidad queda fijado.

---

## 13. Recomendación final

**AMARILLO — H-COMPENDIO APROBABLE TRAS CORRECCIONES ACOTADAS.**

La arquitectura es la correcta: mínima, determinista en su núcleo, compatible con R2/R3
congelados y sin fuga material a R4. No hay ningún defecto fundacional que exija reconsiderar la
elección (per-entidad canónico, agregado derivado, sin override implícito, FS + memoria). Los
cinco MAJOR son invariantes de borde que deben quedar escritos en ADR-0020 y los documentos de
diseño antes de aprobar; ninguno requiere código de producto ni reabrir R2/R3.

No se aprueba todavía, no se cierra H-COMPENDIO, no se autoriza R4-W0, no se inicia R4. No se
modifica el material revisado ni se comitea este informe.

```
BASE:            d4f73c8bc470378050ced3be4079d1812e59f974
PRODUCT DELTA:   0
SRC DELTA:       0
TESTS DELTA:     0
CRITICAL:        0
MAJOR:           5  (MAJOR-1 ID desnudo, MAJOR-2 namespace campaign,
                     MAJOR-3 aislamiento privado, MAJOR-4 kind/directorio,
                     MAJOR-5 procedencia efectiva)
MINOR:           5  (M1 orden de índice, M2 namespace<->raíz, M3 discovery,
                     M4 monotonía content_revision, M5 deuda documental)
LOW:             3
HC-1..HC-12:     PASS 6 (HC-1,4*,6*,7,8,10,12) / NEEDS CONSTRAINT 5 (HC-2,3,5,9,11)
                 [HC-4 y HC-6 condicionados a MAJOR-1]
T1..T20:         PASS 14 / NEEDS CONSTRAINT 6 / BLOCKER 0
OD-1:            SAFE TO DEFER (fijar antes la regla del ID desnudo)
OD-2:            MUST BE CONSTRAINED NOW el invariante; naming diferible
OD-3:            SAFE TO DEFER (invariante de equivalencia exigido)
OD-4:            SAFE TO DEFER (no afecta autoridad)
R2:              CONGELADO — sin impacto
R3:              CONGELADO — compatible solo tras MAJOR-1
H-COMPENDIO:     NO APROBADO TODAVÍA (AMARILLO)
R4:              NOT STARTED / NO AUTORIZADO TODAVÍA
NEXT:            Aplicar condiciones 1..7 en ADR-0020 y docs de diseño; re-revisión acotada
```
