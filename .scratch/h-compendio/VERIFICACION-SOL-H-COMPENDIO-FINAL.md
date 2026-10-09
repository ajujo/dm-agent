# VERIFICACION-SOL-H-COMPENDIO-FINAL — Re-revisión de cierre

- **Revisor:** GPT-5.6 Sol (gate de arquitectura, solo revisión).
- **Fecha:** 2026-10-09.
- **Worktree:** `~/Lab/Workspace/dm-agent-h-compendio` (rama `h-compendio`).
- **Base/HEAD:** `d4f73c8bc470378050ced3be4079d1812e59f974`.
- **Modo:** REVIEW-ONLY. No se implementa, no se edita la propuesta, no se toca `src/` ni
  `tests/`, no se inicia R4, no se comitea. Este informe es el único artefacto nuevo.

---

## 1. Verificación de base / procedencia

| Comprobación | Comando | Resultado |
|---|---|---|
| HEAD | `git rev-parse HEAD` | `d4f73c8bc470378050ced3be4079d1812e59f974` |
| `git status --short` | — | ` M docs/decisiones/README.md`, `?? .scratch/h-compendio/`, `?? docs/decisiones/0020-compendio-extensible.md` |
| `git diff --check` | — | limpio |
| `git diff <base> -- src` | — | **vacío** |
| `git diff <base> -- tests` | — | **vacío** |

HEAD es exactamente la base requerida; no hay commits nuevos. Los únicos cambios son de
documentación/diseño.

## 2. Verificación de alcance

| Delta | Esperado | Real |
|---|---|---|
| Producto | 0 | **0** |
| `src` | 0 | **0** |
| `tests` | 0 | **0** |
| Documentación/diseño | esperado | ADR-0020 (sin commitear) + índice README + `.scratch/h-compendio/*` |

No se modifica R2/R3, no se inicia R4, no se cierra H3/H4/H5, no se migra R3.

## 3. Resumen de cierre de la revisión previa

La revisión previa (`VERIFICACION-SOL-H-COMPENDIO.md`) dictaminó **AMARILLO** con
0 CRITICAL / 0 BLOCKER / 5 MAJOR y exigió 7 condiciones (S1–S7). La pasada de corrección
posterior aplicó C1–C7. Esta re-revisión verifica contra el **texto real** del ADR y de los
artefactos de diseño (la sección POST-SOL es evidencia, no autoridad).

Resultado: **las 5 MAJOR están cerradas, S1–S7 = 7/7 PASS, HC-1…HC-12 = 12/12 PASS,
T1…T20 = 20/20 PASS.** No se ha introducido ninguna contradicción nueva material.

## 4. Adjudicación MAJOR-1 … MAJOR-5

**MAJOR-1 — Semántica de ID desnudo: CERRADO.**
- ADR HC-2 «LEGACY BARE-ID INVARIANT»: un ID sin cualificar resuelve **determinista e
  incondicionalmente** a `srd:<expected_kind>:<local_id>`; enumera explícitamente lo que NO es
  («busca en todas las capas», «mayor precedencia», «la de campaña si existe», «la de usuario si
  existe», «ambigua si el mismo local_id existe en otra capa»). Añade que
  `campaign_*:clase:fighter` no puede alterar `Ficha.clase_id="fighter"`.
- ADR HC-2 INV (5): «no hay resolución por capas ni ambigüedad para esos IDs».
- ADR HC-4 INV (6): «No existe una categoría “referencia desnuda ambigua”».
- ADR HC-6 INV (4), HC-10 INV (4): reproducen la regla.
- `REFERENCE-MODEL.md` la fija como invariante 4 y elimina la fila `ReferenciaAmbigua`.
- Ningún documento vigente afirma ya que un ID desnudo se vuelva ambiguo por existir en otra
  capa. **No contradictorio.**

**MAJOR-2 — Identidad de campaña: CERRADO.**
- ADR HC-3 «Identidad de campaña (post-Sol C2)»: namespace `campaign_<slug(campaña_id)>`; la
  identidad canónica es `Campaña.id` de `campañas/<id>/meta.json` con el invariante R1-01
  `id == nombre del directorio`; cambiar el directorio sin cambiar `id` ya es error de carga.
- «Una entidad `campaign_A:k:longsword` y `campaign_B:k:longsword` son entidades distintas».
- Cross-campaña fail-closed en v1; colisión de namespace al montar dos campañas ⇒ fail-closed.
- La identidad lógica sigue siendo `(namespace, kind, local_id)`; la campaña participa vía
  namespace, sin cuarto componente ni contexto oculto.
- Coherente en `LAYERING-AND-PRECEDENCE.md`, `REFERENCE-MODEL.md`, `OPTIONS-H-COMPENDIO.md`.

**MAJOR-3 — Aislamiento privado: CERRADO.**
- ADR HC-11 «Partición de índice privado (post-Sol C4)»: dos espacios de índice distinguibles
  (público/redistribuible vs privado/no público); las entidades privadas **nunca** entran en el
  índice enumerable público.
- «Política central de visibilidad»: toda superficie enumerable/diagnóstica pasa por una **única**
  decisión central (catálogos, listados, agregados, Markdown, búsqueda, diagnósticos de «IDs
  conocidos», errores de referencia, recorrido de referencias, export).
- «No fuga por errores»: contrato explícito sobre `_conocidos` («debe enumerar solo entidades
  visibles en el contexto del llamante»).
- INV (4)–(7) fijan partición, filtro, no-leak y que la garantía es por partición/filtro, no por
  convención de raíz. Es una frontera arquitectónica testeable, no una convención de filesystem.
- H5 permanece OPEN: no se exige autenticación/cifrado/ACL.

**MAJOR-4 — `kind` / familia / directorio: CERRADO.**
- ADR HC-1 «`kind`, familia y directorio (post-Sol C3)»: `kind` es contenido canónico declarado en
  el envelope; familia = agrupación de almacenamiento, sin semántica lógica propia; directorio =
  pista de descubrimiento y contrato de coherencia; discrepancia ⇒ fail-closed; renombrar carpeta
  no redefine identidad.
- HC-5 INV (6) y CHOICE: verificación declarado↔familia fail-closed; HC-5 INV (4) excluye la ruta
  de la clave canónica.
- «Frontera de esquema»: `kind` obligatorio y canónico, no inferido del directorio.
- OD-2 es por tanto una decisión de *naming*, no de identidad.

**MAJOR-5 — Procedencia efectiva: CERRADO.**
- ADR HC-9 «Procedencia efectiva por entidad (post-Sol C5)»: `procedencia_efectiva(entidad) =
  defaults(manifest de capa) ⊕ overrides(opcionales de la entidad)`; campos gobernados
  `source`, `source_version`, `license`, `attribution`, `content_class` y elegibilidad de
  redistribución.
- «Los agregados públicos, Markdown derivado e índices exportados MUST usar la procedencia
  efectiva por entidad y no pueden incluir una entidad no redistribuible/privada solo porque su
  manifest padre sea generalmente redistribuible».
- INV (2)(4) fijan decisión por clasificación efectiva y determinismo.

## 5. Matriz S1 … S7 (con evidencia exacta)

| # | Condición | Veredicto | Evidencia |
|---|---|---|---|
| S1 | Regla uniforme de ID desnudo | **PASS** | ADR HC-2 «LEGACY BARE-ID INVARIANT» + INV (5); HC-4 INV (6); HC-6 INV (4); HC-10 INV (4); `REFERENCE-MODEL.md` §«Compatibilidad R3 / legacy» e invariante 4. |
| S2 | Namespace/identidad con scope de campaña | **PASS** | ADR HC-3 tabla (`campaign_<slug(<c>)>`) + «Identidad de campaña (post-Sol C2)» + INV (4); `LAYERING-AND-PRECEDENCE.md` §«Identidad de campaña»; `REFERENCE-MODEL.md` §Forma. |
| S3 | `kind` canónico; directorio no identidad | **PASS** | ADR HC-1 «kind, familia y directorio» + INV (4)(5); HC-5 INV (6); §«Frontera de esquema»; `MIGRATION-R3-BOUNDARY.md` §«Qué permanece». |
| S4 | Partición privada + filtro central + no-leak | **PASS** | ADR HC-11 «Partición de índice privado» + «Política central de visibilidad» + «No fuga por errores» + INV (4)–(7); `LAYERING-AND-PRECEDENCE.md` §«Frontera privada (H5) — post-Sol C4». |
| S5 | Procedencia efectiva + excepción por entidad | **PASS** | ADR HC-9 «Procedencia efectiva por entidad» + INV (1)(2)(4); `LAYERING-AND-PRECEDENCE.md` §«Procedencia / licencia (post-Sol C5)». |
| S6 | Biyección namespace↔raíz | **PASS** | ADR HC-5 «Namespace ↔ raíz (post-Sol C6)» + INV (5); HC-3 INV (5); `LAYERING-AND-PRECEDENCE.md` §«Biyección namespace↔raíz (post-Sol C6)». |
| S7 | Clave canónica `(namespace, kind, local_id)` | **PASS** | ADR HC-2 «Contrato de normalización e identidad canónica (post-Sol C7)» + HC-5 CHOICE e INV (4); `REFERENCE-MODEL.md` invariante 5. |

**S1–S7: 7/7 PASS.**

## 6. Matriz HC-1 … HC-12

| Decisión | Veredicto | Coherencia verificada |
|---|---|---|
| HC-1 autoridad estructurada per-entidad | **PASS** | Agregados solo derivados; `kind` contenido; sin doble autoridad con HC-8/HC-10. |
| HC-2 identidad / normalización | **PASS** | Regla bare-ID + clave canónica; coherente con HC-3 (namespace), HC-5 (índice), HC-6 (refs). |
| HC-3 capas / scope de campaña | **PASS** | `campaign_<slug(id)>`; cross-campaña fail-closed; biyección con HC-5. |
| HC-4 colisiones / sin override | **PASS** | Duplicado intra-capa y duplicado canónico completo fail-closed; ninguna operación depende de orden/precedencia. |
| HC-5 loader / índice | **PASS** | Orden por clave canónica; namespace↔raíz; coherencia kind↔familia; all-or-nothing. |
| HC-6 referencias | **PASS** | Tipadas, cualificadas salvo compat legacy; lookup de bajo nivel separable de enumerabilidad (HC-11). |
| HC-7 versionado | **PASS** | Tres ejes independientes; rechazo de `schema_version` desconocida. |
| HC-8 Markdown derivado | **PASS** | No MD→modelo; atómico/idempotente; coherente con OD-4. |
| HC-9 procedencia efectiva | **PASS** | Override por entidad; agregados usan clasificación efectiva. |
| HC-10 compatibilidad R3 / migración diferida | **PASS** | IDs/modelos preservados; adaptador no traduce identidad; sin segunda autoridad. |
| HC-11 frontera privada | **PASS** | Partición + filtro central + no-leak; H5 abierto. |
| HC-12 FS + memoria v1 | **PASS** | Sin DB/vector; umbrales medidos. |

**HC-1…HC-12: 12/12 PASS.** No se detectan contradicciones pairwise introducidas por C1–C7. En
particular: HC-2↔HC-3 (namespace de campaña es un slug válido y no rompe la normalización),
HC-4↔HC-2 (el duplicado canónico completo sustituye a la noción de ambigüedad desnuda),
HC-5↔HC-3 (biyección compatible con el modelo de capas), HC-6↔HC-11 (lookup de bajo nivel vs
enumerabilidad central).

## 7. Matriz T1 … T20

| # | Caso | Veredicto | Invariante |
|---|---|---|---|
| T1 | duplicado exacto en misma fuente | **PASS** | HC-4 intra-capa fail-closed. |
| T2 | duplicado exacto entre raíces/capas | **PASS** | C6 biyección; distinto namespace coexiste. |
| T3 | mismo local_id, distinto kind | **PASS** | Identidad incluye `kind`. |
| T4 | mismo local_id, mismo kind, distinto namespace | **PASS** | `campaign_<id>` distingue; refs cualificadas. |
| T5 | override implícito intentado | **PASS** | Sin precedencia; duplicado canónico fail-closed. |
| T6 | referencia tipada ausente | **PASS** | `ReferenciaAusente`. |
| T7 | referencia wrong-kind | **PASS** | `KindIncorrecto`. |
| T8 | identidad cualificada malformada | **PASS** | `ReferenciaInvalida` + contrato de separador/caso/Unicode. |
| T9 | ID desnudo R3 «ambiguo» | **PASS** | C1: resuelve incondicionalmente a `srd`; no existe ambigüedad. |
| T10 | rename / ID drift | **PASS** | `kind` contenido; coherencia ruta↔kind fail-closed; campaña = `Campaña.id`. |
| T11 | Markdown editado | **PASS** | Derivado no autoridad; divergencia detectada. |
| T12 | agregado obsoleto | **PASS** | Derivado/regenerable. |
| T13 | `schema_version` no soportada | **PASS** | Rechazo explícito. |
| T14 | entidad malformada entre válidas | **PASS** | All-or-nothing. |
| T15 | privado alcanzable desde público | **PASS** | C4 partición + filtro central + no-leak. |
| T16 | referencia cross-campaña | **PASS** | C2 fail-closed en v1. |
| T17 | mismo namespace desde dos raíces | **PASS** | C6 biyección fail-closed antes de indexar. |
| T18 | excepción de procedencia | **PASS** | C5 procedencia efectiva. |
| T19 | regeneración interrumpida | **PASS** | Primitiva atómica durable (HC-8). |
| T20 | recarga determinista de los mismos bytes | **PASS** | Clave canónica + normalización. |

**T1…T20: 20 PASS · 0 NEEDS CONSTRAINT · 0 BLOCKER.**

## 8. Clasificación final OD-1 … OD-4

| OD | Clasificación | Fundamento |
|---|---|---|
| OD-1 override declarativo | **SAFE TO DEFER** | Sin override implícito (HC-4); duplicado canónico completo fail-closed; mismo namespace/2 raíces fail-closed (HC-5). R4-W0 no implementa override; cualquier override futuro exige decisión/wave separada. |
| OD-2 naming de familia/directorio | **SAFE TO DEFER (naming)** | La identidad es independiente del path (C3: `kind` en contenido, coherencia fail-closed). Solo queda el nombre físico. |
| OD-3 migración física R3 | **SAFE TO DEFER** | R3 lógico/IDs preservados (HC-10); migración separada, explícita, con equivalencia y rollback. No se requiere migración para que la arquitectura exista. |
| OD-4 Markdown persistido | **SAFE TO DEFER** | Bajo cualquier política de persistencia, el Markdown es no canónico (HC-8). |

## 9. Confirmación de compatibilidad R2/R3

- **R3**: `Ficha.clase_id="fighter"` ⇒ `srd:clase:fighter` de forma uniforme; los IDs lógicos
  R3 se preservan; no se modifica `Ficha` v1, `selection` ni `catalog behavior`; no hay
  migración física ahora; ningún loader nuevo se vuelve autoritativo sobre los bytes R3 durante
  este gate.
- **R2**: la autoridad guion/escena permanece separada; el compendio puede referenciarla pero no
  la sustituye.
- La compatibilidad depende de un invariante de implementación futura (adaptador legacy con
  equivalencia lógica y una única autoridad por entidad), ya declarado en HC-10 y
  `MIGRATION-R3-BOUNDARY.md`. Es correcto que sea futuro; no cambia comportamiento congelado.
- También verificado empíricamente en la revisión previa: el subconjunto congelado de
  catálogo/identidad pasa (101 passed) con `PYTHONPATH=src`.

## 10. Confirmación de aislamiento privado / no público

La corrección convierte la frontera en arquitectónica:
- **Partición de índice**: público/redistribuible ≠ privado/no público; las entidades privadas
  nunca entran en el índice enumerable público.
- **Filtro central de visibilidad** sobre toda superficie enumerable/diagnóstica/serializable.
- **No-leak en errores**: contrato explícito sobre `_conocidos`.
- **Referencias**: el recorrido respeta visibilidad; ref pública a `private` falla.
Puede implementarse y testearse contra él. H5 permanece OPEN (no se exige autenticación, cifrado,
DRM, ACL ni tecnología de almacenamiento). **Sin fuga material detectada.**

## 11. Minimalidad / fuga a R4

- Las correcciones **no** introdujeron SQL/FTS/vector DB, plugin/package manager, ACL genérico,
  overlay arbitrario, motor de grafo, registro distribuido, solver semántico, CAS, event sourcing,
  framework de migración ni registro dinámico de esquemas. El ADR lo prohíbe explícitamente en
  «Correcciones post-revisión Sol (C1–C7) → Sin maquinaria nueva».
- v1 sigue siendo filesystem + validación tipada + índices en memoria (HC-12).
- Los documentos definen **contratos arquitectónicos** (invariantes, errores, aceptación futura),
  no un plan de implementación de R4-W0. R4 permanece **NOT STARTED**.

## 12. Hallazgos nuevos

No se eleva ningún CRITICAL/MAJOR nuevo: las correcciones no crearon contradicciones y no se
detectó ningún defecto material diferido.

Observaciones no bloqueantes (no requieren acción en este gate):

- **LOW (editorial).** En `RISK-MAP-H-COMPENDIO.md`, la fila C16 queda separada de la tabla por
  una línea en blanco y renderiza fuera de ella. Es cosmético; no afecta al contenido.
- **LOW (editorial).** En HC-1 el path de ejemplo usa `compendio/srd_5.2.1/…` mientras el
  namespace es `srd`. Inconsistencia de ejemplo preexistente, no introducida por C1–C7.
- **MINOR (futuro).** HC-7 no fija monotonía de `content_revision`; se resolverá en
  implementación. No afecta a identidad ni autoridad.
- **MINOR (futuro).** Un `campaña_id` que normalice a slug vacío/colidente debe fallar cerrado;
  la colisión ya está cubierta por C6 (mismo namespace ⇒ fail-closed). No bloquea.

## 13. Veredicto final

**VERDE — H-COMPENDIO APROBADO.**

Se cumplen todas las condiciones de aprobación: 0 CRITICAL, 0 MAJOR; MAJOR-1…MAJOR-5 cerradas;
S1–S7 7/7 PASS; HC-1…HC-12 12/12 PASS; T1…T20 20/20 PASS; OD-1…OD-4 seguras; R2 congelado; R3
congelado y compatible; delta de producto/src/tests = 0; R4 no iniciado; sin fuga material de
contenido privado; sin doble autoridad; sin override implícito; sin ambigüedad de identidad no
resuelta.

```
H-COMPENDIO CLOSED / APPROVED
ARCHITECTURE FROZEN FOR R4 FOUNDATION
R4 MAY BE PLANNED
R4 NOT STARTED
```

### Contrato arquitectónico mínimo heredado por R4-W0 (no es un diseño de R4-W0)

1. Autoridad canónica = entidad estructurada per-entidad; agregados y Markdown derivados y no
   autoritativos.
2. Identidad = `(namespace, kind, local_id)` normalizada; serialización `namespace:kind:local_id`;
   `kind` contenido canónico; el path no es identidad.
3. Namespace de campaña = `campaign_<slug(campaña_id)>`; cross-campaña fail-closed en v1.
4. Sin override implícito; duplicado de identidad canónica completa fail-closed; un namespace ⇒
   una raíz dentro de un contexto de resolución.
5. IDs desnudos R3 ⇒ `srd:<kind del sitio>:<id>` incondicional; no hay ambigüedad por capas.
6. Referencias tipadas y cualificadas (salvo compat legacy); fallo determinista por ausencia,
   wrong-kind o falta de cualificación.
7. Procedencia efectiva por entidad = defaults de capa ⊕ overrides; los derivados públicos usan
   la clasificación efectiva.
8. Frontera de visibilidad: partición de índice público/privado + filtro central + no-leak en
   diagnósticos; H5 decide UX/formatos.
9. Versionado por tres ejes (`schema_version`, `content_revision`, `source`/`source_version`).
10. R3 lógico/IDs preservados; migración física diferida a wave separada con equivalencia y
    rollback.
11. v1 = filesystem + validación tipada + índices en memoria; sin DB/vector/plugin/ACL/overlay.

## 14. Resumen compacto final

```
BASE:            d4f73c8bc470378050ced3be4079d1812e59f974
HEAD:            d4f73c8bc470378050ced3be4079d1812e59f974 (sin cambios; sin commit)
PRODUCT DELTA:   0
SRC DELTA:       0
TESTS DELTA:     0
CRITICAL:        0
MAJOR:           0
MINOR:           2
LOW:             2
MAJOR-1:         CLOSED
MAJOR-2:         CLOSED
MAJOR-3:         CLOSED
MAJOR-4:         CLOSED
MAJOR-5:         CLOSED
S1-S7:           7/7 PASS
HC-1..HC-12:     12/12 PASS
T1..T20:         20/20 PASS
OD-1:            SAFE TO DEFER (R4-W0 no implementa override)
OD-2:            SAFE TO DEFER (naming; identidad independiente del path)
OD-3:            SAFE TO DEFER (equivalencia + rollback para migración futura)
OD-4:            SAFE TO DEFER (Markdown nunca autoridad)
R2:              CLOSED / FROZEN (sin cambios)
R3:              CLOSED / FROZEN / INTEGRATED (compatible; sin cambios de semántica)
H-COMPENDIO:     CLOSED / APPROVED
R4:              NOT STARTED; MAY BE PLANNED
NEXT:            Planificar la fundación de R4 (W0) bajo el contrato heredado; no iniciar R4 sin plan
```
