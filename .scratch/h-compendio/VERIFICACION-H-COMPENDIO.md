# VERIFICACION-H-COMPENDIO — Diseño, contrato de tests, adversariales y handoff

- **Base:** `d4f73c8bc470378050ced3be4079d1812e59f974` · **rama** `h-compendio`.
- **Modo:** diseño/recon/documentación. **0 cambios de producto.**

## 1. Política de cambio (verificado)

| Comando | Resultado esperado | Real |
|---|---|---|
| `git diff <base> -- src` | vacío | **vacío** |
| `git diff <base> -- tests` | vacío | **vacío** |
| `git diff <base> --check` | clean | **clean** |
| `git status --short` | solo `.scratch/h-compendio/` + `docs/decisiones/0020-…` + índice README | esperado |

No se ejecutó una campaña de tests de producto: no hay cambio de producto, y no es recon útil.

## 2. Contrato de tests futuros (NO implementados) — `TESTS-H-COMPENDIO-CONTRACT`

| # | Test requerido | Qué prueba |
|---|---|---|
| T1 | entity load | una entidad per-file carga y valida |
| T2 | duplicate ID rejection | dos ficheros misma identidad en una capa ⇒ fail-closed |
| T3 | layer collision | mismo local_id en `srd` y `campaign` coexisten; referencia desnuda ambigua ⇒ error |
| T4 | reference resolution | referencia cualificada resuelve la entidad correcta |
| T5 | wrong-kind reference | id existe con otro kind ⇒ error determinista |
| T6 | deterministic discovery | reordenar/renombrar FS no cambia el índice |
| T7 | stable ordering | enumeración estable por `(familia, local_id)` |
| T8 | source/license inheritance | la entidad hereda procedencia del manifest de capa |
| T9 | schema version rejection | `schema_version` desconocido ⇒ error (mayor y menor) |
| T10 | per-entity Markdown | render determinista + detección de divergencia |
| T11 | aggregate Markdown | render de categoría determinista |
| T12 | R3 compatibility | catálogo lógico desde agregado R3 == per-entidad; tests R3 verdes |
| T13 | campaign/homebrew isolation | campaña A no ve compendio de B |
| T14 | private-root non-leak (H5) | índice público no descubre `private`; alias público no resuelve a privado |

## 3. Escenarios adversariales (15/15 adjudicados)

| # | Escenario | Comportamiento exigido |
|---|---|---|
| 1 | dos ficheros SRD con el mismo ID | fail-closed (colisión intra-capa) |
| 2 | `srd` longsword + homebrew longsword | coexisten (`srd:eq:longsword` / `campaign:eq:longsword`); sin shadowing |
| 3 | mismo local_id en dos kinds | válido (identidad incluye kind); ref desnuda ambigua solo si falta kind |
| 4 | versión de campaña sobre entidad global | requiere referencia cualificada/override explícito; sin override implícito |
| 5 | referencia a hechizo inexistente | error determinista `ReferenciaAusente` |
| 6 | referencia a kind incorrecto | error determinista `KindIncorrecto` |
| 7 | entidad schema v2 con loader v1 | fail-closed; exige migración |
| 8 | display cambiado, mismo ID | identidad estable; render cambia; refs intactas |
| 9 | fichero renombrado, ID igual | si la ruta no casa con el id ⇒ error de coherencia ruta/id |
| 10 | ID cambiado, fichero igual | id canónico = contenido; la ruta se revalida ⇒ error/actualización explícita |
| 11 | Markdown editado a mano | no afecta al modelo; `divergencia=True`; regenerar restaura |
| 12 | agregado derivado obsoleto | regenerable; no es autoridad |
| 13 | contenido privado presente | índice público no lo enumera; ref pública falla |
| 14 | 1000 entidades | FS+memoria; medir parse+índice; documentar coste |
| 15 | una entidad malformada entre válidas | fail-closed all-or-nothing del catálogo activo (contenido mecánico) |

## 4. Filosofía de fallo y determinismo

- **Fail-closed all-or-nothing** para el catálogo activo de contenido mecánico: una entidad
  inválida aborta la carga; no se sirve un catálogo parcial con referencias colgantes.
- **Determinismo:** igual contenido ⇒ igual índice, independiente de orden de directorio, SO,
  mtime o historial. Ordenar por `(familia, local_id)`; los índices se construyen desde esa
  secuencia.

## 5. Seguridad / path safety

- IDs/referencias no admiten `..`, separadores de ruta ni rutas absolutas; se validan antes de
  tocar disco.
- La capa privada no es descubrible desde aliases/índices públicos.
- Test contract: T5/T14 + validación de slug.

## 6. Handoff a R4

- **Fundación necesaria:** SÍ. R4 necesita una **wave preliminar** antes de mecánicas.
- **R4-W0 propuesta — `COMPENDIUM FOUNDATION`** (nombre a fijar):
  1. identidad `(namespace,kind,local_id)` + parser de referencias;
  2. manifest de capa + procedencia/licencia heredada;
  3. descubrimiento FS determinista + loader all-or-nothing con adaptador legado R3;
  4. envelope mínimo + payload tipado por familia;
  5. proyección Markdown derivada (entidad + agregado);
  6. tests T1–T14.
- **Qué puede asumir cada wave:**
  - **R4-01 (habilidades):** familia tipada `habilidad`; lookup por id; enumeración estable;
    referencia habilidad→atributo.
  - **R4-04 (equipo):** familia `equipo` con atributos mecánicos; referencias tipadas
    arma→propiedades; separación identidad/valores (H-COMPENDIO no decide la mecánica).
  - **R4-07 (hechizos):** familia `hechizo`; H3 decide la lista y la mecánica; la arquitectura
    soporta escalado y referencias a daño.
- **Frontera:** H-COMPENDIO decide almacenamiento/identidad/refs/versión/render; H3/H4 deciden
  contenido/mecánica/progresión; H5 decide privado.

## 7. Decisiones humanas abiertas

- **OD-1:** ¿se aprueba el override declarativo explícito (HC-4, diferido) o se mantiene
  “sin override, sólo namespaces distintos” como definitivo?
- **OD-2:** nombres exactos de directorios/familias (español vs inglés) — se fijan en la
  implementación según convención del repo; este gate no los pre-decide.
- **OD-3:** ¿la wave de migración física R3 (`H-COMPENDIO-MIG`) se planifica dentro de R4-W0 o
  como wave separada posterior?
- **OD-4:** ¿la proyección Markdown del compendio se persiste en el repo/derivado o se genera
  on-demand? (contrato fijado; ubicación definitiva a decidir).

## 8. Discrepancias y deuda documental

- `compendio/README.md` describe el estado pre-F5 (“Vacío”): obsoleto tras R3. Anotado; se
  corrige en la wave de implementación (fuera de este gate).
- No existía sección “H-COMPENDIO” en `BACKLOG`/`PLAN_FASES`; este ADR la introduce como gate.

## 9. Veredicto

H-COMPENDIO **DESIGN COMPLETE — PENDING SOL REVIEW**. 0 delta de producto; 0 delta de tests;
HC-1…HC-12 cerrados en `ADR-0020`; 15/15 escenarios adjudicados; handoff R4 y contrato de tests
futuros definidos. **No se comitea** hasta la revisión de arquitectura GPT-5.6 Sol.

---

# POST-SOL BOUNDED CORRECTION PASS

> **Trazabilidad.** Las secciones 1–9 anteriores son el estado **BEFORE SOL CORRECTION**
> (diseño original tal como lo revisó GPT-5.6 Sol, veredicto AMARILLO). Esta sección es el
> estado **AFTER SOL CORRECTION**. No se ha borrado ni reescrito la evidencia anterior.
> Revisión de origen: `.scratch/h-compendio/VERIFICACION-SOL-H-COMPENDIO.md`.

## 0. Alcance de esta pasada

Pasada de **documentación/arquitectura únicamente**. No se toca `src/` ni `tests/`, no se
inicia R4, no se cierra H3/H4/H5, no se migra R3, no se comitea.

## 1. Veredicto Sol consumido

- Veredicto: **AMARILLO — H-COMPENDIO APROBABLE TRAS CORRECCIONES ACOTADAS**.
- CRITICAL: 0 · BLOCKER: 0 · MAJOR: 5.
- Matriz adversarial Sol: 14 PASS / 6 NEEDS CONSTRAINT / 0 BLOCKER.
- Condiciones S1–S7 exigidas para aprobación.

## 2. Disposición MAJOR-1 … MAJOR-5

| MAJOR | Descripción Sol | Corrección aplicada | Disposición |
|---|---|---|---|
| MAJOR-1 | Doble semántica del ID desnudo (`srd` vs «ambiguo en >1 capa») incompatible con `Ficha.clase_id="fighter"` | **C1**: LEGACY BARE-ID INVARIANT. ID desnudo R3 ⇒ incondicionalmente `srd:<expected_kind>:<local_id>`; nunca por capas/precedencia/ambigüedad. IDs desnudos = compatibilidad legacy; refs nuevas MUST cualificarse. | **RESUELTO** |
| MAJOR-2 | `campaign:<kind>:<id>` no es determinista entre campañas | **C2**: namespace de campaña `campaign_<slug(campaña_id)>`; identidad = `Campaña.id` (R1-01 `id == directorio`); A ≠ B; cross-campaña fail-closed v1; colisión de namespace ⇒ fail-closed. | **RESUELTO** |
| MAJOR-3 | Aislamiento privado afirmado, no arquitectado; fuga por diagnósticos `_conocidos` | **C4**: partición de índice público/privado + política central de visibilidad + no fuga por errores (`_conocidos` acotado al contexto). H5 sigue abierto. | **RESUELTO** |
| MAJOR-4 | `kind`/familia/directorio sin separación explícita; riesgo de identidad derivada de ruta | **C3**: `kind` es contenido canónico obligatorio; familia = agrupación de almacenamiento; directorio = pista validada por coherencia; discrepancia fail-closed; renombrar carpeta no redefine identidad. OD-2 queda como *naming*. | **RESUELTO** |
| MAJOR-5 | Herencia de manifest no cubre redistribución mixta | **C5**: procedencia efectiva por entidad = defaults de capa ⊕ overrides; agregados/export usan clasificación efectiva; no redistribuible nunca entra en agregado público. | **RESUELTO** |

## 3. Matriz de evidencia S1 … S7

| # | Condición Sol | Estado | Evidencia |
|---|---|---|---|
| S1 | Regla uniforme de ID desnudo | **SATISFIED** | `docs/decisiones/0020-compendio-extensible.md` HC-2 «LEGACY BARE-ID INVARIANT» + HC-4 INVARIANTS (5)(6) + HC-6 CHOICE/INVARIANTS (4) + HC-10 INVARIANTS (4); `.scratch/h-compendio/REFERENCE-MODEL.md` «Compatibilidad R3 / legacy (post-Sol C1)»; `MIGRATION-R3-BOUNDARY.md` «Qué permanece»; `LAYERING-AND-PRECEDENCE.md` Precedencia. |
| S2 | Identidad con scope de campaña | **SATISFIED** | ADR HC-3 «Identidad de campaña (post-Sol C2)» + tabla de capas `campaign_<slug(id)>`; `LAYERING-AND-PRECEDENCE.md` «Identidad de campaña (post-Sol C2)»; `REFERENCE-MODEL.md` namespace; `OPTIONS-H-COMPENDIO.md` HC-3/HC-4. |
| S3 | `kind` canónico en contenido; directorio no identidad | **SATISFIED** | ADR HC-1 «`kind`, familia y directorio (post-Sol C3)» e INVARIANTS (4)(5); HC-5 INVARIANTS (6); «Frontera de esquema»; `MIGRATION-R3-BOUNDARY.md` kinds R3 congelados. |
| S4 | Partición de índice privado + filtro central de visibilidad | **SATISFIED** | ADR HC-11 «Partición de índice privado (post-Sol C4)» + «Política central de visibilidad» + «No fuga por errores» + INVARIANTS (4)–(7); `LAYERING-AND-PRECEDENCE.md` «Frontera privada (H5, sólo interfaz) — post-Sol C4». |
| S5 | Procedencia efectiva con excepción por entidad | **SATISFIED** | ADR HC-9 «Procedencia efectiva por entidad (post-Sol C5)» + INVARIANTS (1)(2)(4); `LAYERING-AND-PRECEDENCE.md` «Procedencia / licencia (post-Sol C5)». |
| S6 | Biyección namespace↔raíz | **SATISFIED** | ADR HC-5 «Namespace ↔ raíz (post-Sol C6)» + INVARIANTS (5); HC-3 INVARIANTS (5); `LAYERING-AND-PRECEDENCE.md` «Biyección namespace↔raíz (post-Sol C6)». |
| S7 | Clave canónica `(namespace, kind, local_id)` | **SATISFIED** | ADR HC-2 «Contrato de normalización e identidad canónica (post-Sol C7)» + HC-5 CHOICE/INVARIANTS (4); `REFERENCE-MODEL.md` Invariante 5. |

## 4. Re-adjudicación HC-1 … HC-12 (AFTER SOL)

| Decisión | Before Sol | After Sol | Motivo del cambio |
|---|---|---|---|
| HC-1 Almacenamiento per-entidad canónico | PASS | **PASS** | Añadido invariante `kind` contenido / directorio pista (C3). |
| HC-2 Identidad / namespace | NEEDS CONSTRAINT | **PASS** | Regla uniforme de ID desnudo (C1) + contrato de normalización y clave canónica (C7). |
| HC-3 Capas | NEEDS CONSTRAINT | **PASS** | Scope de campaña `campaign_<slug(id)>` (C2) + biyección namespace↔raíz (C6). |
| HC-4 Colisiones / precedencia | PASS | **PASS** | Cierra duplicado de identidad canónica completa; elimina la categoría «ambiguo» para IDs desnudos. |
| HC-5 Loader / índice | NEEDS CONSTRAINT | **PASS** | Clave `(namespace, kind, local_id)`, biyección namespace↔raíz, coherencia kind↔familia. |
| HC-6 Referencias | PASS | **PASS** | Cualificación obligatoria salvo compat legacy; lookup de bajo nivel vs enumerabilidad (C4). |
| HC-7 Versionado | PASS | **PASS** | Sin cambios; tres ejes independientes. |
| HC-8 Markdown derivado | PASS | **PASS** | Sin cambios; nunca autoridad (OD-4). |
| HC-9 Procedencia / licencia | NEEDS CONSTRAINT | **PASS** | Procedencia efectiva por entidad (C5). |
| HC-10 Frontera migración R3 | PASS | **PASS** | Invariante bare-ID explícito; adaptador no traduce identidad. |
| HC-11 Contenido privado | NEEDS CONSTRAINT | **PASS** | Partición de índice + filtro central de visibilidad + no fuga por errores (C4). |
| HC-12 Escala / DB | PASS | **PASS** | Sin cambios; FS + memoria v1. |

**HC-1…HC-12: 12 PASS · 0 NEEDS CONSTRAINT · 0 BLOCKER.**

## 5. Re-adjudicación T1 … T20 (AFTER SOL)

| # | Caso | Before Sol | After Sol | Invariante que lo cierra |
|---|---|---|---|---|
| T1 | Duplicado exacto en misma fuente | PASS | **PASS** | Intra-capa fail-closed (HC-4). |
| T2 | Duplicado exacto entre raíces/capas | NEEDS CONSTRAINT | **PASS** | C6 biyección; distinto namespace coexiste, mismo namespace+2 raíces fail-closed. |
| T3 | Mismo `local_id`, distinto `kind` | PASS | **PASS** | Identidad incluye `kind`. |
| T4 | Mismo `local_id`, mismo `kind`, distinto namespace | PASS | **PASS** | Refs cualificadas; `campaign_<id>` distingue. |
| T5 | Override implícito intentado | PASS | **PASS** | Sin precedencia; duplicado canónico fail-closed. |
| T6 | Referencia tipada ausente | PASS | **PASS** | `ReferenciaAusente`. |
| T7 | Referencia kind incorrecto | PASS | **PASS** | `KindIncorrecto`. |
| T8 | Identidad cualificada malformada | PASS | **PASS** | `ReferenciaInvalida` + contrato de separador/normalización. |
| T9 | Referencia legacy desnuda ambigua | NEEDS CONSTRAINT | **PASS** | C1: ID desnudo ⇒ `srd` incondicional; no existe ambigüedad. |
| T10 | Rename / ID drift | PASS | **PASS** | `kind` contenido; coherencia ruta↔kind fail-closed; campaña = `Campaña.id`. |
| T11 | Markdown editado a mano | PASS | **PASS** | Derivado, divergencia detectada, no autoridad. |
| T12 | Agregado obsoleto | PASS | **PASS** | Derivado/regenerable. |
| T13 | `schema_version` no soportada | PASS | **PASS** | Rechazo explícito. |
| T14 | Entidad malformada entre válidas | PASS | **PASS** | All-or-nothing. |
| T15 | Privado alcanzable desde índice público | NEEDS CONSTRAINT | **PASS** | C4 partición + filtro central + no fuga por errores. |
| T16 | Referencia cross-campaña | NEEDS CONSTRAINT | **PASS** | C2 cross-campaña fail-closed v1. |
| T17 | Mismo namespace desde dos raíces | NEEDS CONSTRAINT | **PASS** | C6 biyección fail-closed. |
| T18 | Excepción de procedencia/licencia | NEEDS CONSTRAINT | **PASS** | C5 procedencia efectiva por entidad. |
| T19 | Regeneración interrumpida | PASS | **PASS** | Primitiva atómica durable. |
| T20 | Recarga determinista de los mismos bytes | PASS | **PASS** | Clave canónica + contrato de normalización. |

**T1…T20: 20 PASS · 0 NEEDS CONSTRAINT · 0 BLOCKER.**

## 6. Estado final OD-1 … OD-4

| OD | Before Sol | After Sol | Invariante exigido |
|---|---|---|---|
| OD-1 override declarativo | SAFE TO DEFER | **SAFE TO DEFER** | R4-W0 NO implementa override. La conducta bare-ID ya está fijada (C1), el duplicado canónico completo falla cerrado y el mismo namespace desde dos raíces falla cerrado; ninguna precedencia de capa actúa como override implícito. Cualquier override futuro exige decisión/wave arquitectónica separada. |
| OD-2 naming de familia/directorio | MUST CONSTRAIN identity now | **SAFE TO DEFER (naming) + invariante cerrado** | `kind` es contenido canónico; el directorio de familia es pista de almacenamiento validada por coherencia (C3). El naming sigue diferido. |
| OD-3 migración física R3 | SAFE TO DEFER | **SAFE TO DEFER** | R3 lógico/IDs preservados; la arquitectura no requiere migración para existir; toda migración es separada, explícita, con equivalencia y rollback. |
| OD-4 Markdown persistido | SAFE TO DEFER | **SAFE TO DEFER** | Sea cual sea la política de persistencia, el Markdown nunca es entrada/autoridad (HC-8). |

## 7. Confirmación de congelación R2/R3

- **R2:** CLOSED / FROZEN — sin cambios. El compendio puede referenciar R2 pero R2 no cambia.
- **R3:** CLOSED / FROZEN / INTEGRATED — sin cambios de semántica. No se modifican modelos,
  IDs, loader, `Ficha`, `selection` ni `catalog behavior`. El invariante de compatibilidad es
  explícito: `Ficha.clase_id="fighter"` ⇒ `srd:clase:fighter` (C1), y el adaptador legacy no
  traduce identidad (HC-10).
- **R4:** NOT STARTED — no se inicia ni se diseña R4-W0 más allá de las invariantes heredadas.

## 8. Verificación de delta producto/src/tests

Ejecutado tras las correcciones (solo se tocaron ficheros de documentación/diseño):

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `d4f73c8bc470378050ced3be4079d1812e59f974` (sin cambios) |
| `git status --short` | ` M docs/decisiones/README.md`, `?? .scratch/h-compendio/`, `?? docs/decisiones/0020-compendio-extensible.md` |
| `git diff --check` | limpio |
| `git diff <base> -- src` | **vacío** |
| `git diff <base> -- tests` | **vacío** |
| Ficheros modificados | ADR-0020 y artefactos `.scratch/h-compendio/*` (documentación/diseño) |

`PRODUCT DELTA = 0`, `SRC DELTA = 0`, `TESTS DELTA = 0`.

## 9. Problemas no resueltos

Ninguno de arquitectura. Deuda **documental menor** (no bloquea la aprobación), ya anotada:

- `compendio/README.md` sigue describiendo el estado pre-F5 («Vacío»). Se corrige en la wave
  de implementación, fuera de este gate.
- No existe todavía sección H-COMPENDIO en `docs/BACKLOG.md`/`docs/PLAN_FASES.md`; este ADR la
  introduce conceptualmente pero el índice formal puede actualizarse al integrar.
- `content_revision` (HC-7) no tiene aún invariante de monotonía; se fijará en implementación.
- Nombres físicos de familia/directorio (OD-2) permanecen diferidos por diseño.

## 10. Readiness para la re-revisión final de Sol

- Las cinco MAJOR están resueltas y trazables a contratos concretos.
- Las siete condiciones S1–S7 están satisfechas con evidencia documental.
- HC-1…HC-12: 12 PASS. T1…T20: 20 PASS.
- OD-1/OD-3/OD-4 siguen diferidas de forma segura; OD-2 cerró el invariante de identidad y
  mantiene el naming diferido.
- R2/R3 congelados; R4 no iniciado; delta de producto/src/tests = 0.
- Sin maquinaria nueva: FS + validación tipada + índices en memoria sigue siendo v1.

**Estado:** `H-COMPENDIO CORRECTIONS COMPLETE — READY FOR FINAL SOL RE-REVIEW`.
La clausura pertenece al gate revisor; no se declara CLOSED aquí. No se inicia R4-W0.
