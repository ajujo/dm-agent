# ADR-0020 — Compendio extensible: identidad, capas, carga y proyección

- **Estado:** Propuesta (H-COMPENDIO, 2026-10-09) — **correcciones post-Sol aplicadas**
  (AMARILLO → pendiente de re-revisión final de arquitectura GPT-5.6 Sol).
- **Base:** `d4f73c8bc470378050ced3be4079d1812e59f974` (R2/R3 congelados; R4 no iniciado).
- **Ámbito:** arquitectura de almacenamiento/carga/identidad/referencias/versionado/render del
  compendio de reglas y contenido. **No** decide mecánicas (H3/H4), ni el compendio privado (H5),
  ni implementa nada.
- **Relacionado:** `0013-licencia.md`, `0019-personaje-srd-lite.md`, `BUG-BOUNDARY-R3-R4.md`,
  `.scratch/h-compendio/VERIFICACION-SOL-H-COMPENDIO.md` (revisión adversarial que motivó
  las correcciones C1–C7).

## Contexto

R3 probó con éxito un catálogo mínimo (12 entidades: 4 clases + 4 especies + 4 trasfondos) en
3 ficheros agregados (`compendio/srd_5.2.1/{clases,especies,trasfondos}.json`), con `fuente` única
a nivel de catálogo y un `Catalogo` pydantic versionado. R4 materializará familias mucho mayores
(18 habilidades, equipo rico, consumibles, hechizos, rasgos, progresión) y más adelante
monstruos/plantillas. Antes de crear cientos de entradas hay que fijar identidad, capas,
colisiones, carga, referencias, versionado y proyección.

Este ADR cierra **HC-1…HC-12**. Cada decisión incluye alternativas rechazadas, invariantes,
impacto de migración y aceptación testeable futura. La autoridad final es este documento; la
implementación es una wave futura.

---

## HC-1 — Granularidad de almacenamiento

**CHOICE.** Datos canónicos **por entidad**: un fichero estructurado por entidad, agrupado por
familia dentro de una raíz de capa:

```text
compendio/<namespace>/<familia>/<local_id>.json
```

Ejemplo (nombres de familia se fijan por convención del repo en la implementación, no aquí):
`compendio/srd_5.2.1/clases/fighter.json`, `compendio/srd_5.2.1/especies/elf.json`.

**`kind`, familia y directorio (post-Sol C3).** `kind` es **contenido canónico**: toda entidad
canónica declara su `kind` en su envelope tipado. La **familia** es únicamente la **agrupación
de almacenamiento** de las entidades de un mismo `kind` dentro de una raíz de capa; no es un
concepto lógico independiente. El **directorio** de familia es una **pista de descubrimiento**
y un contrato de coherencia, nunca la identidad lógica. El loader verifica que el `kind`
declarado coincide con la familia/directorio esperado; una discrepancia **falla cerrado**. En
consecuencia, **renombrar una carpeta de familia no redefine la identidad** de sus entidades y
OD-2 (nombres exactos) sigue siendo una decisión de *naming* diferible.

**REJECTED.**
- *Un agregado JSON por familia* (modelo R3): un `clases.json` con todas las clases. Se rechaza
  como canónico a escala R4 porque produce diffs gigantes, conflictos de merge concentrados,
  impide overrides independientes y obliga a reescribir la familia entera por una edición.
- *Híbrido con agregado editado a mano*: doble autoridad; prohibido.

**RATIONALe.** Un fichero por entidad da diffs atómicos y legibles, merge sin colisiones
salvo identidad duplicada (que debe fallar), override/edición independiente por entidad y
validación por entidad. El agregado no es autoridad.

**INVARIANTS.** (1) La entidad canónica es el fichero por entidad. (2) Ningún agregado
mantenido a mano es autoridad. (3) Los agregados, si se materializan, son derivados/regenerables.
(4) `kind` vive en el contenido de la entidad; el directorio de familia es una pista de
almacenamiento validada por coherencia exacta y no forma parte de la identidad. (5) La familia
es solo la agrupación de almacenamiento por `kind`, sin semántica lógica añadida.

**MIGRATION IMPACT.** R3 permanece en agregados hasta una wave explícita (HC-10). El loader
futuro debe aceptar el formato R3 como entrada de compatibilidad mientras exista.

**TESTABLE ACCEPTANCE (futuro).** Cargar un árbol por entidad produce el mismo catálogo lógico
que el formato R3; duplicar `<local_id>.json` en la misma familia/capa falla cerrado; ningún
agregado escrito a mano sobrevive a un test que borra/regenera los derivados.

---

## HC-2 — Modelo de identidad / namespace

**CHOICE.** Identidad estructurada `(namespace, kind, local_id)`; serialización canónica como
cadena cualificada `namespace:kind:local_id` (p. ej. `srd:clase:fighter`). El `local_id` es un
slug estable (`^[a-z][a-z0-9_]*$`, reutilizando `_exigir_slug`). El **namespace** identifica la
capa/fuente (p. ej. `srd`, `user`, `private`; para campaña, `campaign_<slug(campaña_id)>`, ver
HC-3). El **kind** identifica la familia.

R3-compat y **regla uniforme de ID desnudo (post-Sol C1).** Para el namespace built-in
`srd`, el `local_id` **desnudo** (`fighter`, `elf`, `sage`) sigue siendo el ID público válido
almacenado en `Ficha.clase_id`/`especie_id`/`trasfondo_id`. La forma cualificada es una vista
interna, no un cambio de `Ficha`.

**LEGACY BARE-ID INVARIANT.** En todo sitio de referencia heredado de la semántica R3
congelada en el que el identificador persistido llega **sin cualificar**, `<local_id>` resuelve
de forma **determinista e incondicional** a `srd:<expected_kind>:<local_id>`, donde
`<expected_kind>` es el `kind` declarado por el sitio tipado. En particular, `fighter` en un
sitio de clase significa `srd:clase:fighter` (el token canónico de `kind` de la familia
congelada; ver abajo), **nunca** «busca en todas las capas visibles», «la entidad de mayor
precedencia», «la de campaña si existe», «la de usuario si existe» ni «ambigua si el mismo
`local_id` existe en otra capa». Una entidad `campaign_*:clase:fighter` **no puede** alterar el
significado de bytes R3 ya persistidos como `Ficha.clase_id="fighter"`.

Los IDs desnudos son, por tanto, **sintaxis de compatibilidad legacy**, no sintaxis genérica de
lookup ni de precedencia. Las **referencias nuevas y extensibles MUST usar identidad
cualificada**, salvo en los sitios de compatibilidad que preservan la semántica R3 congelada.

**Tokens canónicos de `kind` de las familias R3 congeladas:** `clase`, `especie`, `trasfondo`
(singular, slug). Son contenido/identidad, no nombres de directorio; el nombre de la carpeta de
familia sigue siendo decisión diferible (OD-2).

**Contrato de normalización e identidad canónica (post-Sol C7).** La clave canónica en memoria
es siempre la tupla `(namespace, kind, local_id)` **tras normalización canónica**, y su
serialización textual determinista es `namespace:kind:local_id`. Reglas mínimas:
- los tres componentes son no vacíos;
- el separador reservado `:` está **prohibido** dentro de cualquier componente;
- `local_id` y `kind` son slugs ASCII `^[a-z][a-z0-9_]*$` (se reutiliza `_exigir_slug`);
- `namespace` es un slug ASCII (para campaña, `campaign_<slug(campaña_id)>`, ver HC-3);
- **política de caso:** solo minúsculas ASCII; se rechaza mayúscula, no se hace *case folding*;
- **política Unicode:** los tokens de identidad son ASCII; el texto Unicode solo vive en campos
de display, nunca en `namespace`/`kind`/`local_id`;
- la clave canónica **nunca** incluye ruta física, precedencia de capa, orden de carga, nombre de
fichero Markdown ni posición en un agregado.

**NORMALIZATION IMPACT.** Ninguno: los IDs R3 (`fighter`, `elf`, `sage`) ya cumplen el contrato.

**REJECTED.**
- *Solo `local_id` plano*: colisiona entre capas/kinds y no permite homebrew.
- *Identidad derivada de la ruta del fichero*: frágil (renombrar el fichero cambia la
  identidad); prohibida como autoridad — la ruta sólo se valida como coherente con el id.
- *Solo objeto estructurado sin forma canónica*: dificulta referencias legibles y JSON.

**INVARIANTS.** (1) La identidad es determinista, estable, portable y segura como referencia y
como nombre de fichero. (2) `display`/`nombre` **no** es identidad. (3) Una referencia
cualificada sin ambigüedad no se resuelve por fuzzy matching. (4) `Ficha` conserva sus IDs R3.
(5) Todo ID desnudo procedente de R3 se resuelve **solo** a `srd` con el `kind` del sitio
(LEGACY BARE-ID INVARIANT); no hay resolución por capas ni ambigüedad para esos IDs. (6) La
identidad canónica es `(namespace, kind, local_id)` normalizada; `kind` es contenido canónico y
no se deriva del directorio.

**MIGRATION IMPACT.** Ninguno sobre `Ficha` (los IDs R3 siguen válidos). Los nuevos namespaces
requieren IDs cualificados internos.

**TESTABLE ACCEPTANCE.** Un id con `..`/`/`/absoluto falla; `srd:clase:fighter` y `fighter`
resuelven la misma entidad built-in; el mismo `local_id` en dos kinds/namespaces no colisiona;
el display puede cambiar sin cambiar la identidad.

---

## HC-3 — Capas

**CHOICE.** Cuatro capas conceptuales, cada una con su **raíz física** y su **namespace**:

| Capa | Raíz | Namespace | Autoridad |
|---|---|---|---|
| BUILT-IN / SRD | `compendio/` (repo, versionado) | `srd` | contenido legal SRD |
| CAMPAIGN | `storage/campañas/<c>/compendio/` | `campaign_<slug(<c>)>` | homebrew de una campaña |
| USER | `storage/compendio/` (usuario) | `user` | homebrew global del usuario |
| PRIVATE (futuro H5) | fuera del repo | `private` | material privado no redistribuible |

**REJECTED.** Una sola raíz para todo (mezcla legal/homebrew/privado, rompe la frontera de
licencia y el anti-spoiler). Capas implícitas “por convención de ruta sin namespace” (ambiguas).

**Identidad de campaña (post-Sol C2).** El namespace de campaña **codifica la identidad de la
campaña** para que la identidad sea determinista entre campañas: `campaign_<slug(campaña_id)>`.
La identidad canónica es `Campaña.id` de `campañas/<id>/meta.json`, y el invariante ya congelado
R1-01 es `id == nombre del directorio`; cambiar el nombre del directorio sin cambiar `id` ya es
un error de carga (rechazado por `cargar_campaña`), de modo que renombrar una carpeta **no puede**
mutar en silencio la identidad lógica. `slug(...)` es la normalización determinista ya existente
en el repo (NFKD, ASCII, minúsculas, no-`[a-z0-9]`→`_`, recorte). Dos campañas montadas cuyos
namespaces colisionen ⇒ **error fail-closed** (no se fusionan en silencio; ver C6). Una entidad
`campaign_A:k:longsword` y `campaign_B:k:longsword` son entidades distintas aunque `kind` y
`local_id` coincidan.

**Referencias cross-campaña.** En v1, una entidad de una capa de campaña solo puede referenciar
`su propio namespace de campaña`, `srd` y `user`; una referencia a **otra** campaña falla cerrado
salvo que una composición explícita futura lo autorice (no se diseña aquí).

**INVARIANTS.** (1) Ninguna capa asume la raíz de otra. (2) H5 no se cierra aquí: sólo se
define la frontera de extensión. (3) La capa privada nunca es descubrible desde el namespace
público (ver HC-11 para la partición de índice y el filtro de visibilidad). (4) El namespace
de campaña incluye la identidad de campaña (`campaign_<slug(id)>`); `campaign` a secas no es un
namespace válido. (5) Dentro de un contexto de resolución, un namespace canónico corresponde a
exactamente una raíz autoritativa (biyección namespace↔raíz, ver HC-5).

**MIGRATION IMPACT.** R3 vive sólo en `srd`. Las campañas actuales no tienen compendio propio
(no se crea ahora).

**TESTABLE ACCEPTANCE.** Cargar sólo `srd` no ve `user`/`private` ni ningún `campaign_*`; una
campaña A no ve el compendio de la campaña B.

---

## HC-4 — Colisiones y precedencia

**CHOICE.** **Fall-closed intra-capa y sin override implícito.** Dos entidades con la misma
identidad `(namespace, kind, local_id)` en la misma capa ⇒ error determinista. **No** hay
precedencia implícita `campaign > user > srd`. Una campaña que quiere una variante define una
entidad propia en su namespace (`campaign_<id>:equipo:longsword`) y **referencia explícitamente**
el id cualificado que desea. Un override explícito, si se aprueba en el futuro, deberá ser un registro
declarativo (`overrides`) con procedencia preservada y test de precedencia; no se adopta aquí.

**REJECTED.**
- *Last-file-wins*: no determinista y silenciosamente destructivo.
- *Precedencia implícita por capa*: hace que el significado de una referencia dependa del
  entorno de carga; rompe portabilidad y testabilidad.
- *Fusión de entidades*: ambigua; difícil de versionar/auditar.

**INVARIANTS.** (1) Duplicado en la misma capa siempre falla. (2) Sin override implícito, el
mismo id lógico resuelve siempre a la misma entidad dentro de una capa. (3) Un override
explícito, si existe, preserva la procedencia del original. (4) La resolución es determinista e
independiente del orden de ficheros. (5) **Duplicado de identidad canónica completa**
(`namespace`, `kind`, `local_id`), venga de donde venga dentro del mismo contexto de resolución,
falla cerrado. (6) No existe una categoría «referencia desnuda ambigua»: los IDs desnudos son
solo compatibilidad R3 y resuelven a `srd` (HC-2), y las referencias nuevas no cualificadas son
sintaxis inválida, no un caso de precedencia.

**MIGRATION IMPACT.** Ninguno para R3 (una sola capa).

**TESTABLE ACCEPTANCE.** Dos `srd:equipo:longsword` ⇒ error; `srd:equipo:longsword` vs
`campaign_<id>:equipo:longsword` coexisten sin shadowing; una referencia **nueva** sin
cualificar ⇒ error de sintaxis (no se resuelve por capas ni por orden); un ID desnudo R3
(`Ficha.clase_id="fighter"`) resuelve siempre a `srd:clase:fighter` aunque exista
`campaign_<id>:clase:fighter`.

---

## HC-5 — Loader / índice

**CHOICE.** Descubrimiento por **filesystem** determinista, sin enumeración manual:
`glob` de `<familia>/*.json` por capa, ordenado por la **clave canónica**
`(namespace, kind, local_id)`.
Despacho de esquema por `kind`, validación pydantic por entidad, verificación de coherencia
declarado↔familia, construcción de
índices **en memoria** por clave canónica `(namespace, kind, local_id)`: por id cualificado, por
`kind`, y por `local_id` dentro del namespace.
**Fail-closed all-or-nothing** para el catálogo activo: cualquier entidad inválida, duplicada,
descoherente con su familia o malformada aborta la carga con error determinista. No se cargan
subconjuntos parciales de contenido mecánicamente autoritativo.

**Namespace ↔ raíz (post-Sol C6).** Dentro de un contexto de resolución, **un namespace canónico
corresponde a exactamente una raíz autoritativa**. Montar el mismo namespace desde dos raíces es
un **error fail-closed** que aborta antes de completar el indexado. No hay *first wins*,
*last wins*, precedencia por ruta, fusión silenciosa ni overlay implícito. Varios namespaces
distintos pueden originarse bajo un mismo árbol físico mayor si las reglas de descubrimiento lo
permiten; la ambigüedad prohibida es *mismo namespace, múltiples raíces autoritativas, mismo
contexto*.

**REJECTED.** Manifest que enumere cada entidad (segunda lista a sincronizar a mano). Carga
“best-effort” que salta entidades inválidas (deja referencias colgantes silenciosas). Índice
construido por orden de iteración del SO (no determinista).

**INVARIANTS.** (1) Igual contenido ⇒ igual índice, independiente de orden/mtime/historial.
(2) Toda entidad cargada está validada. (3) Un error de carga es explícito y accionable.
(4) La clave de identidad/índice es `(namespace, kind, local_id)` normalizada y no contiene
ruta, capa, orden de carga, nombre Markdown ni posición de agregado. (5) Un namespace canónico
tiene exactamente una raíz autoritativa en el contexto (C6). (6) El `kind` declarado debe
coincidir con la familia/directorio; si no, falla cerrado (C3).

**MIGRATION IMPACT.** El loader R4 necesita un adaptador de compatibilidad para el formato R3
agregado (HC-10). El loader R3 actual no se modifica en este gate.

**TESTABLE ACCEPTANCE.** Reordenar ficheros/renombrar el filesystem no cambia el índice;
una sola entidad malformada aborta la carga; el mensaje nombra la entidad; el mismo namespace
montado dos veces aborta; un `kind` declarado que no casa con su familia aborta.

---

## HC-6 — Modelo de referencias

**CHOICE.** Referencia **tipada y cualificada** como cadena `namespace:kind:local_id`, con un
parser/validador dedicado. El sitio de la referencia declara el `kind` esperado; el loader
valida `kind` y existencia. Para R3/legacy, un id desnudo se interpreta **exclusivamente** en el
namespace built-in `srd` con el `kind` declarado por el sitio (LEGACY BARE-ID INVARIANT, HC-2);
**no** hay resolución por capas ni estado «ambiguo» para IDs desnudos. Errores deterministas:
referencia ausente, kind incorrecto, referencia nueva sin cualificar (sintaxis inválida) y
referencia a capa privada no autorizada.

**REJECTED.** Resolución semántica/fuzzy por display name (cambia según idioma/wording).
Objeto libre `{kind, id}` sin namespace (no desambigua capas). Referencias sin validar
(permiten colgar).

**INVARIANTS.** (1) Ninguna referencia se resuelve por nombre de display. (2) Toda referencia
se resuelve a una única entidad o falla. (3) Los ciclos se detectan en el consumidor
mecánico correspondiente, no en el loader genérico (el compendio no impone acyclicidad universal).
(4) Un ID desnudo solo es válido en sitios de compatibilidad R3 y resuelve incondicionalmente a
`srd`; en cualquier otro sitio, la falta de cualificación es error de sintaxis. (5) Un lookup de
bajo nivel puede saber que un objetivo existe sin hacerlo enumerable en un contexto público
(ver HC-11).

**MIGRATION IMPACT.** R3 no tiene referencias entre entidades (sólo `objeto_id` dentro de un
paquete). Sin impacto.

**TESTABLE ACCEPTANCE.** `srd:hechizo:fire-bolt` a un kind inexistente falla; una referencia a
un id ausente falla; una referencia nueva sin cualificar falla por sintaxis; un ID desnudo R3
resuelve a `srd`; una referencia a `private` desde un índice público falla.

---

## HC-7 — Versionado

**CHOICE.** Tres ejes **separados**, sin conflación:

| Eje | Dónde vive | Cambia cuando |
|---|---|---|
| `schema_version` | manifest de capa, por familia | cambia la **forma** de una familia (incompatible) |
| `content_revision` | opcional, por entidad | el contenido de esa entidad cambia (no migra esquema) |
| `source`/`source_version`/`license` | manifest de capa | cambia la fuente/edición/licencia |

No hay `version_schema` por entidad. Un cambio incompatible de forma exige bump + migración
(AGENTS §10). Una edición de contenido NO es una migración de esquema.

**REJECTED.** `version` por entidad (ruido y migraciones falsas). Un único número global
conflando esquema/fuente/contenido.

**INVARIANTS.** (1) El loader rechaza un `schema_version` que no entiende (ni mayor ni
menor). (2) La identidad y la procedencia no dependen del número de revisión de contenido.

**MIGRATION IMPACT.** R3 ya tiene `version_schema` a nivel de `Catalogo`; se conserva como
`schema_version` de la familia built-in en el manifest futuro.

**TESTABLE ACCEPTANCE.** Un manifest con `schema_version=N+1` aborta; editar `descripcion` no
exige migración; el catalog R3 sigue cargando.

---

## HC-8 — Proyección Markdown

**CHOICE.** Markdown **derivado, no canónico**, en dos formas: por entidad y agregada por
categoría. Contrato: `render_entidad(entidad) -> str` y `render_categoria(capa, familia) -> str`
deterministas; `detectar_divergencia`; `regenerar` idempotente y atómico (primitiva durable).
Físicamente bajo un árbol **derivado** (p. ej. `compendio/_generated/<namespace>/<familia>/<id>.md`
y `…/<familia>.md`), nunca mezclado como autoridad. **No MD→modelo.**

**REJECTED.** Markdown canónico. Parser Markdown→entidad. Agregado derivado tratado como
entrada.

**INVARIANTS.** (1) Sólo la entidad estructurada es autoridad. (2) El `.md` nunca se lee para
construir una entidad. (3) Mismo modelo ⇒ mismos bytes.

**MIGRATION IMPACT.** R3 no proyecta Markdown de catálogo (sólo fichas de personaje). Sin
impacto; la primitiva durable ya existe (`actualizar_pendiente_atomico_durable`).

**TESTABLE ACCEPTANCE.** Render idempotente; detectar divergencia por bytes; regenerar no
cambia la entidad; un `.md` manipulado no altera el modelo.

---

## HC-9 — Procedencia / licencia

**CHOICE.** Procedencia **heredada de la capa/manifest**; las entidades no repiten la prosa de
licencia. El manifest de capa declara `source`, `source_version`, `license`, `attribution` y la
clase de contenido. Una entidad sólo lleva `provenance` propio si difiere de su capa (p. ej.
una entidad importada de otra fuente). Distinción explícita: `sistema`, `source_version`,
`license`, `content_class` (built-in/homebrew/private).

**Procedencia efectiva por entidad (post-Sol C5).** La **procedencia efectiva** de una entidad
se obtiene de forma determinista como:

```text
procedencia_efectiva(entidad) = defaults(manifest de capa) ⊕ overrides(opcionales de la entidad)
```

Los campos gobernados al menos son: `source`, `source_version`, `license`, `attribution`,
`content_class` y **elegibilidad de redistribución**. Un campo de entidad, si está presente,
**sustituye** al de la capa para esa entidad; si no, se hereda. No se duplica la prosa de
licencia innecesariamente: una entidad homogénea con su capa no lleva nada. Los **agregados
públicos, Markdown derivado e índices exportados MUST usar la procedencia efectiva por entidad**
y **no pueden** incluir una entidad no redistribuible/privada solo porque su manifest padre sea
generalmente redistribuible.

**REJECTED.** Repetir el texto de licencia en cada entidad (duplicación y drift). Ausencia de
procedencia (imposible responder “de dónde salió esto”).

**INVARIANTS.** (1) Toda entidad resuelve a una procedencia efectiva. (2) La redistribución se
decide por la `content_class`/`license` **efectivas por entidad**, no por el manifest de capa
sin más. (3) La capa privada nunca se declara redistribuible. (4) La procedencia efectiva es
determinista: mismo contenido + mismo manifest ⇒ misma clasificación.

**MIGRATION IMPACT.** R3 ya tiene `Catalogo.fuente` única; se traslada al manifest built-in.

**TESTABLE ACCEPTANCE.** Toda entidad tiene procedencia efectiva; la licencia de una capa se
hereda; el conteo de textos de licencia crece con capas, no con entidades; una entidad con
excepción no redistribuible dentro de una capa redistribuible queda fuera de agregados/Markdown
públicos.

---

## HC-10 — Frontera de migración R3

**CHOICE.** **Los modelos lógicos y los IDs R3 se preservan.** La migración **física** del
formato agregado R3 al formato por entidad NO se hace en este gate: es una wave futura explícita
con tests de equivalencia byte/semántica. Mientras tanto, el loader futuro acepta el formato R3
agregado como adaptador de compatibilidad; los nuevos families usan el formato por entidad.

**REJECTED.** Reescribir R3 ahora (rompe el congelado). Dejar dos modelos lógicos en paralelo
(la lógica es la misma; sólo cambia el almacenamiento).

**INVARIANTS.** (1) `Ficha.clase_id="fighter"` etc. siguen válidos. (2) Los tests R3 siguen
pasando sin cambios. (3) La eventual migración física no cambia semántica. (4) Un ID desnudo R3
resuelve siempre a `srd` con el `kind` del sitio, con independencia de las capas homebrew
cargadas (LEGACY BARE-ID INVARIANT, HC-2).

**MIGRATION IMPACT.** Wave futura `H-COMPENDIO-MIG` (nombre a fijar) con compatibilidad total.

**TESTABLE ACCEPTANCE.** El catálogo lógico cargado desde R3 agregado == desde per-entidad;
ningún test R3 cambia; los IDs desnudos siguen resolviendo.

---

## HC-11 — Contenido privado (frontera de extensión)

**CHOICE.** Se define sólo la frontera: una capa `private` con raíz fuera del repo, namespace
`private`, `content_class=private`. El loader la **soporta pero no la exige**; los índices
públicos no la enumeran ni la resuelven desde aliases públicos. No se materializa contenido
privado en este gate.

**Partición de índice privado (post-Sol C4).** «Fuera del repo» **no** es aislamiento
suficiente. La arquitectura define dos espacios de índice distinguibles:
- **espacio visible público/redistribuible**, del que derivan catálogos, listados, búsqueda,
  diagnósticos y exportaciones;
- **espacio de índice privado/no público**.

Las entidades privadas **NUNCA** se insertan en el mismo índice enumerable público. Un lookup de
bajo nivel puede saber que un objetivo existe sin hacerlo enumerable en un contexto no autorizado.

**Política central de visibilidad.** Toda superficie de enumeración o diagnóstico que pueda
exponer identidad de entidad pasa por **una única decisión central de visibilidad**: catálogos,
listados, generación de agregados, generación de Markdown, generación de índice/búsqueda,
diagnósticos de «IDs conocidos», diagnósticos de error de referencia, recorrido de referencias
cruzadas y serialización destinada a redistribución.

**No fuga por errores.** Nunca se construyen listas públicas de «IDs conocidos» desde un índice
global sin restricción. Contrato futuro (no se modifica el código ahora): el patrón R3
`_conocidos` de `personaje/catalogo.py` **debe** enumerar solo entidades visibles en el contexto
de visibilidad del llamante. H5 decide formatos/visibilidad/UX; aquí solo se fija la frontera de
visibilidad arquitectónica, sin autenticación, cifrado, DRM, permisos ni tecnología de
almacenamiento.

**REJECTED.** Cerrar la UX/visibilidad/copyright de H5 aquí (fuera de ámbito). Hacer imposible
la capa privada por diseño (raíz única, sin namespaces).

**INVARIANTS.** (1) La capa privada puede permanecer fuera de git, fixtures, logs y evidencia.
(2) Ningún alias/id público resuelve a `private` sin autoridad explícita. (3) La procedencia
privada se separa de la pública. (4) Existe una partición de índice público/privado y el índice
público no contiene entidades privadas. (5) Toda enumeración/diagnóstico/serialización que
exponga identidad pasa por la decisión central de visibilidad. (6) Los mensajes de error enumeran
solo IDs visibles para el contexto del llamante. (7) La no enumerabilidad se garantiza por
partición y filtro, no por convención de raíz.

**MIGRATION IMPACT.** Ninguno ahora.

**TESTABLE ACCEPTANCE (futuro, H5).** Un índice público no descubre `private`; una referencia
pública a `private` falla; el contenido privado no aparece en evidencia; un diagnóstico
público de «IDs conocidos» no incluye ningún ID privado.

---

## HC-12 — Escala y base de datos

**CHOICE.** v1 = filesystem + índices en memoria. **SQLite/FTS/vector DB diferidos.** Umbrales
que justificarían reconsiderar (a medir, no especular): > ~5,000 entidades activas, o parse+índice
> ~250 ms en arranque, o > ~10 MB de JSON, o necesidad real de búsqueda full-text/fuzzy no
cubrible por alias.

**REJECTED.** Introducir SQLite/FTS/vector DB antes de tener evidencia. Fetch web en runtime.

**INVARIANTS.** (1) La carga es determinista y local. (2) Ninguna dependencia de DB en v1.
(3) La decisión se revisa con umbrales medidos.

**MIGRATION IMPACT.** Ninguno.

**TESTABLE ACCEPTANCE.** Índices en memoria construidos desde filesystem; un test de escala
(1,000 entidades) mide y documenta el coste.

---

## Manifest y descubrimiento

**CHOICE.** Cada capa tiene un `manifest.json` con: `namespace`, `schema_version` por familia,
`source`/`source_version`/`license`/`attribution`, `content_class`, y namespaces habilitados.
**No** enumera entidades: el descubrimiento es por filesystem. El manifest no es una segunda
lista de entidades.

**REJECTED.** Manifest con la lista completa de entidades (sincronización manual). Ausencia de
manifest (procedencia y versiones dispersas).

## Alias

**CHOICE.** Alias opcionales, **conveniencia de lookup, no identidad**. Un alias ambiguo
(repetido) ⇒ error explícito de ambigüedad. Un alias nunca cambia la identidad mecánica.

**REJECTED.** Alias como clave canónica. Resolución silenciosa del primero.

## Localización

**CHOICE.** `display`/`nombre` separados del id; una capa puede aportar display localizado sin
cambiar identidad. La localización completa no se implementa en el gate.

## Frontera de esquema

**CHOICE.** Sobre mínimo común (`id`, `kind`, metadata de display) + **payload tipado por
familia**. `kind` es un campo **obligatorio y canónico** del contenido (no se infiere del
directorio). Sin “UniversalEntity” con decenas de campos opcionales; sin `data: dict[str, Any]`
como sustituto de esquema.

## Anti-patrones rechazados

`compendium.json` gigante; agregado a mano como autoridad; last-file-wins; display como clave;
ruta como identidad no validada; Markdown canónico; mecánica en dicts libres;
`data: dict[str, Any]` genérico; DB antes de necesidad; fetch web en runtime; resolución de
referencias rotas por el LLM.

## Frontera de propiedad

H-COMPENDIO decide almacenamiento/identidad/refs/versión/render. **No** decide mecánicas:
H3 (lista de hechizos/rasgos), H4 (progresión), H5 (privado). R2 (guion/escena) permanece
separado: puede referenciar compendio, pero la autoridad es distinta.

## Consecuencias

- R3 no se toca; los IDs y la lógica se preservan.
- R4 necesita una **wave preliminar de fundación** de compendio antes de mecánicas.
- La identidad cualificada y las capas habilitan homebrew y privado sin romper R3.
- El coste de la decisión es mayor disciplina de manifest/procedencia, sin dependencias nuevas.

## Correcciones post-revisión Sol (C1–C7)

Esta sección deja constancia trazable de las correcciones acotadas aplicadas tras
`VERIFICACION-SOL-H-COMPENDIO.md` (veredicto AMARILLO, 0 CRITICAL, 0 BLOCKER, 5 MAJOR). Cada
corrección vive ya dentro de los contratos HC correspondientes; aquí solo se indexa.

| # | Corrección | MAJOR que cierra | Sección |
|---|---|---|---|
| C1 | Regla uniforme de ID desnudo: `<local_id>` R3 ⇒ `srd:<expected_kind>:<local_id>`, nunca por capas/ambigüedad; IDs desnudos son solo compatibilidad legacy | MAJOR-1 | HC-2, HC-4, HC-6, HC-10 |
| C2 | Identidad con scope de campaña: namespace `campaign_<slug(id)>`; campaña A ≠ campaña B; cross-campaña fail-closed en v1 | MAJOR-2 | HC-3 |
| C3 | `kind` es contenido canónico; familia/directorio es pista de almacenamiento validada por coherencia; discrepancia fail-closed | MAJOR-4 | HC-1, HC-5, Frontera de esquema |
| C4 | Partición de índice público/privado + política central de visibilidad + no fuga por diagnósticos (`_conocidos`) | MAJOR-3 | HC-11 |
| C5 | Procedencia efectiva por entidad = defaults de manifest ⊕ overrides; agregados/export usan clasificación efectiva | MAJOR-5 | HC-9 |
| C6 | Biyección namespace↔raíz; mismo namespace desde dos raíces falla cerrado | T17 / M2 | HC-3, HC-5 |
| C7 | Clave canónica `(namespace, kind, local_id)` normalizada; contrato de normalización/caso/Unicode/separador | M1 / Q2 | HC-2, HC-5 |

**Sin maquinaria nueva:** siguen prohibidos SQL/FTS/vector DB, plugin/package manager, ACL
genérico, overlay arbitrario, motor de grafo, registro de namespaces distribuido, solver
semántico, CAS genérico, event sourcing, framework de migración y registro dinámico de esquemas.
v1 sigue siendo filesystem + validación tipada + índices en memoria.

## Aceptación global (futura, no implementada)

Ver `TESTS-H-COMPENDIO-CONTRACT` en `.scratch/h-compendio/VERIFICACION-H-COMPENDIO.md`.
