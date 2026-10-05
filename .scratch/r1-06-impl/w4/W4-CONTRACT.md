# W4-CONTRACT — Reconciliación legacy clase B + integración de arranque (R1-06)

> **Extracción literal** del PLAN R1-06 congelado
> (`doc/plans/2026-10-01-r1-06-recuperacion-migracion-storage-legacy.md`), de
> `ADJUDICACION-R1-06.md`, `PLAN-FREEZE-R1-06.md`, `LEGACY-MATRIX-R1-06.md`,
> `TEST-GAP-R1-06.md`, y de los cierres W1/W2/W3.
> **No crea autoridad nueva.** Donde el PLAN y el prompt de wave difieran, **gana el PLAN** y la
> discrepancia se registra en §13.

Base de implementación: `c79b30fe25cef76de6f0b8843580a681f16734ba`
(R1-06 W3 CLOSED AND COMMITTED, `main`).

---

## 1. Objetivo W4 (literal, PLAN §8 W4:556-590)

- **ID:** W4.
- **Objetivo:** integrar campañas legacy en el arranque current con orden canónico y **decisión por
  evidencia**, no por “bootstrap” vacío. Consume **sólo** el resultado de W3: `RECONCILIABLE`
  (todos los campos required demostrables) o `UNDECIDABLE` (algún required UNKNOWN ⇒ fail-closed).
  W4 **no** inventa campos ni completa `M` por su cuenta.
- **Nombre conceptual:** **RECONCILIACIÓN LEGACY CLASE B** (se abandona “bootstrap B” para no inducir
  a un `M` vacío).
- **Authority:** kernel NK11.2-bis/NK11.3; spec §4.2, §12.4 (R1-05-144); D6; §5.4 del PLAN.

### 1.1 Owners (literal)

- **Owner modules:** `src/dm_agent/nucleo/arranque.py`, `src/dm_agent/nucleo/bucle.py`.
- **New files:** ninguno (extensión de `arranque.py`).
- **Modified files:** `nucleo/arranque.py` (decisión clase B; **no** escritura dentro de
  `admitir_unidad`), `nucleo/bucle.py` (orden de arranque).

### 1.2 Invariantes (literal)

- Orden `R0-03 → admit U → recovery U (R1-05) → detección → adopción/backup/reconciliación → M
  current o fail-closed → bitácora → bucle`.
- **`U` precede a migración.**
- No duplica bootstrap clase A.
- `admitir_unidad` **sigue siendo read-only** (la mutación vive en el orquestador).

### 1.3 Algoritmo (literal)

> En el orquestador, clase B ⇒ verificar journal/current → si migrable y sin `U` y D2 se cumple,
> ejecutar adopción/reconciliación (W2/W3) → si procede, `M` reconciliado; si `U` presente, recovery
> primero; si `M` no deriva ⇒ fail-closed accionable.

### 1.4 Crash windows (literal)

- Startup interrumpido entre migración y reconciliación; reintento.

### 1.5 Tests (literal)

- filesystem, startup integration, ordering con `U`.
- **Negative tests:** `U` pendiente + migración ⇒ no migra; historia no demostrable ⇒ fail-closed;
  historia con algún campo `UNKNOWN` ⇒ **no** `M` vacío ⇒ rojo si se crea.
- **Sensitivity:** invertir el orden (migrar antes de `U`) ⇒ rojo; crear `M` vacío ⇒ rojo.
- **Focal regression:** `test_arranque_precedencia.py`, `test_bootstrap.py`,
  `test_bootstrap_abort.py`, `test_e2e_crash_matrix.py`.

### 1.6 DoD (literal)

- Campaña clase B con todos los campos load-bearing demostrables arranca; sin ellos, fail-closed;
  R1-05 intacto.

### 1.7 Dependencies / Non-goals (literal)

- **Dependencies:** W0-W3.
- **Non-goals:** no reescribe bootstrap A; no toca recovery de `U`.

---

## 2. Contexto normativo adicional (PLAN §7, §5, §6)

### 2.1 Startup normal — PLAN §7.2:402-408

> El startup **no** usa el entry point administrativo como heurística de selección. Mantiene la
> precedencia R1-04 (explícita > selector S1 > `campaña_activa` legacy) y `admitir_unidad` de R1-05.
> **Puede auto-reconciliar** únicamente casos inequívocos y seguros que cumplan **D2** (clasificación
> inequívoca ∧ transformación segura ∧ idempotente ∧ **historia demostrable**). En cualquier otro
> caso: `RECOVERY_REQUIRED`/`DELEGADO_R1_06` accionable. La migración administrativa (A) existe
> **aunque** el startup no auto-migre.

### 2.2 D6 — `U` precede a la migración (ADJUDICACION:47; PLAN §4:68-71)

Orden exacto `R0-03 (reparar_transiciones) → admitir_unidad`; si hay `U` presente, **recovery R1-05
primero**. **No se migra por debajo de una `U` pendiente**; si el recovery no converge ⇒ fail-closed,
sin migración.

### 2.3 Frontera R1-05 (spec §4.2:286-302)

| entrega | R1-05 | R1-06 |
|---|---|---|
| Reconciliación **automática/implícita** de un `M` migrado en el arranque | **no** | **sí** (política + comando) |
| Bootstrap de storage **legado** | **no** (`BOOTSTRAP_DELEGADO_A_R1_06`) | **sí** |
| Retirada del fallback `Sesion.ultima` | conserva | **sí** (W6) |
| Migración real de `storage/` | **no** | **sí** (W2/W4) |

### 2.4 `admitir_unidad` (kernel NK11.2 / `arranque.py:352-518`)

Veredictos: `ADMITIDO`, `RECUPERAR`, `BOOTSTRAP_REQUERIDO`, `DELEGADO_R1_06`, `RECOVERY_REQUIRED`.

- `BOOTSTRAP_REQUERIDO` = clase A (storage demostrablemente nuevo, `meta.json` válido, P1-P8).
- `DELEGADO_R1_06` = **clase B** = `M` ausente con storage pre-existente.
- `RECOVERY_REQUIRED` = `M` v1 / `M` inválido / `U` INVALID / prefijo roto / etc.

---

## 3. Precondiciones W4

- W0 (backup verificado), W1 (clasificador), W2 (adopción/entry point/selector), W3 (transforms)
  cerrados y verdes.
- `admitir_unidad` read-only intacto.
- R1-04/W2: precedencia del selector (`explicita > persistida > campaña_activa legacy`) intacta.
- R1-05 `U`/C2-LITE/effect ownership/proofs/`ConfirmedEventAnchor` intactos.
- Storage real read-only para todos los tests y sondas.

---

## 4. Inputs / Outputs W4

- **Input:** storage de la campaña **target** (resuelta por R1-04) + `ResultadoAdmision` de
  `admitir_unidad` + (para composición) `meta.json` W2 + `M` v1/v2 si existen.
- **Output:** `ResultadoReconciliacion` **estructurado** (nunca `bool`) con, como mínimo, el estado
  de la taxonomía de §5 y el `ResultadoAdmision` final.

---

## 5. Taxonomía de fallo W4 (estructurada, no colapsada)

`EstadoReconciliacion` (StrEnum, nombres exactos a fijar por implementación; semántica congelada):

| estado | significado | mutación permitida | acción de arranque |
|---|---|---|---|
| `READY` | el estado final re-admitido es `ADMITIDO` | sólo si D2-safe (M v1) | continuar a proyección + bucle |
| `MIGRATION_REQUIRED` | legacy migrable pero sin evidencia suficiente para `M` current; el entry point administrativo es la acción | **0** | fail-closed accionable `migrar-storage --campaña <id>` |
| `RECOVERY_REQUIRED` | R1-05 (U/recovery/prefijos) manda; no es reconciliación de storage | **0** | fail-closed accionable (R1-05) |
| `UNDECIDABLE` | W1 `unknown` / W3 `UNDECIDABLE` / evidencia en conflicto | **0** | fail-closed |
| `CORRUPT` | `meta.json`/`M` ilegible (D4) | **0** (W4 no repara) | fail-closed accionable |
| `DELEGATE_W5` | `mixed_schema`/`interrupted` (journal/matriz fase×artefacto W5) | **0** | fail-closed; W5 owner |

**No colapsar** `UNKNOWN`, `CONFLICT`, `CORRUPT`, `pending U`, `partial migration`, `legacy clean` en
un error genérico: el `ResultadoReconciliacion` conserva además el `DiagnosticoStorage` (W1) y, si
aplica, el `OutcomeTransformacion` (W3) + `campos_bloqueantes`.

---

## 6. Orden de arranque: ACTUAL vs OBJETIVO W4

### 6.1 ACTUAL (trazado real, base `c79b30f`)

```
cli.main
 └─ (si argv[0] == "migrar-storage") _main_migrar_storage      # admin, NO startup
 └─ SesionInteractiva.__init__ (bucle.py:205)
     ├─ config/proyecto.json, cliente, gestores, conmutador, registro
     ├─ resolver_campaña(gestor, raiz, proyecto, campaña_explicita)   # R1-04
     │    └─ explicita > persistida > campaña_activa (legacy) > "ninguna"→error
     ├─ guardar_seleccion_de_campaña (sólo si vía explícita)
     └─ _arranque_normativo (bucle.py:463)
         ├─ _reparar_arranque(campaña_id)                # R0-03
         ├─ admitir_unidad(raiz, campaña_id)             # read-only
         │    ├─ BOOTSTRAP_REQUERIDO → bootstrap_campaña
         │    ├─ RECOVERY_REQUIRED  → raise ErrorResolucionCampaña
         │    ├─ RECUPERAR          → M v2: difiere a TurnoDurable; M ausente+CONTROL_BOOTSTRAP: recupera
         │    ├─ DELEGADO_R1_06     → return  (SILENCIO: legado preservado)
         │    └─ ADMITIDO           → cae a proyección
         └─ reparar_proyeccion(raiz, campaña_id)         # escalón 8
     └─ self.sesion = None  (la sesión se crea en nueva_sesion/continuar_ultima, ya en CLI)
```

**Punto de no-retorno:** `_arranque_normativo` corre **dentro del constructor**, antes de que el CLI
invoque `nueva_sesion()`/`continuar_ultima()`; por tanto antes de `Sesion.crear`/`Sesion.ultima`.

### 6.2 OBJETIVO W4

```
_arranque_normativo
 ├─ _reparar_arranque                # R0-03 (escalón 1)
 ├─ admitir_unidad                   # read-only (escalón 2-3)
 │   ├─ BOOTSTRAP_REQUERIDO → bootstrap_campaña (W11, intacto)
 │   ├─ RECUPERAR           → recovery R1-05 (intacto)
 │   ├─ ADMITIDO            → proyección (intacto)
 │   ├─ DELEGADO_R1_06  ─┐
 │   └─ RECOVERY_REQUIRED ┴─► reconciliar_arranque (W4, NUEVO)
 │                              ├─ U física primero (D6)         → RECOVERY_REQUIRED (0 writes)
 │                              ├─ W1 diagnosticar_storage
 │                              ├─ corrupto                       → CORRUPT            (0 writes)
 │                              ├─ interrupted/mixed             → DELEGATE_W5        (0 writes)
 │                              ├─ unknown                       → UNDECIDABLE        (0 writes)
 │                              ├─ L3 / sin meta                 → MIGRATION_REQUIRED (0 writes)
 │                              ├─ L4 con meta (D2-safe)         → W3 transform (backup W0)
 │                              │     └─ re-admitir → ADMITIDO? READY : RECOVERY_REQUIRED
 │                              ├─ L5 (M v2 válido)              → W3 YA_ACTUAL → re-admitir
 │                              └─ otro                         → RECOVERY_REQUIRED (R1-05)
 └─ reparar_proyeccion             # sólo si READY/RECOVERED/BOOTSTRAPPED
```

**Regla load-bearing:** ninguna de `Sesion.crear`, `nueva_sesion`, `continuar_ultima`, tool ni write
de gameplay puede ocurrir antes de que `reconciliar_arranque` devuelva `READY` (o `admitir_unidad`
haya dado `ADMITIDO`/`RECUPERAR`/`BOOTSTRAP`).

---

## 7. Resolución del target (preservada)

- Autoridad: `resolver_campaña` (R1-04): `--campaña` explícita > selección persistida (S1) >
  `campaña_activa` legacy > `"ninguna"` (error accionable en el borde).
- `--campaña` inválida ⇒ `ErrorResolucionCampaña`; **nunca** fallback.
- W4 **no** reintroduce `mtime`, orden de directorio, `Sesion.ultima`, `campaña_activa` como
  autoridad superior, ni ningún “más reciente”.
- W4 **no** redirige a otra campaña arrancable si el target explícito es unsafe.
- `campaña_activa` **no** se retira (owner W6). No se promociona.

---

## 8. Reconciliación legacy clase B (decisión W4)

W4 **consume** W1/W3; **no** duplica clasificación ni semántica de transform. **No** implementa
journal ni matriz fase×artefacto (W5).

### 8.1 Clases tratadas (ADJUDICACIÓN FINAL W4-A1)

**`reconciliar_arranque` es READ-ONLY: decide, no aplica. 0 mutación de storage legacy en el
arranque.** La autoridad R1-05 §22.1/§16.5 prohíbe la reconciliación automática en arranque
(«fabricar CLEAN»); el PLAN §7.2 sólo permite auto-reconciliar casos D2-safe, y para las formas
legacy alcanzables ninguno produce un `M` current (L3 bloquea 13 campos; el form v1→v2 deja
fronteras `FORMA_V2_NULL` no arrancables). La migración se delega al entry point administrativo
(W2/W3/W5).

| clase / admisión | estado W4 | mutación | decisión de arranque |
|---|---|---|---|
| `BOOTSTRAP_REQUERIDO` (clase A) | (no llega) | — | W11 bootstrap, intacto |
| `ADMITIDO` / `RECUPERAR` | (no llega) | — | R1-05, intacto |
| `DELEGADO_R1_06` clase B, no corrupta/no mixed | `MIGRATION_REQUIRED` | **0** | **preserva** el handoff legacy R1-05 (README: FB-2 y camino legacy son de **W6**) + diagnóstico accionable; sonda de adjudicación pura W3 (13 bloqueantes) |
| `DELEGADO_R1_06` con target inexistente (tolerancia legacy R1-04) | `MIGRATION_REQUIRED` | **0** | preserva (el target se materializa después) |
| `L8_HISTORIA_CORRUPTA` (`corrupto`) | `CORRUPT` | **0** | fail-closed; W4 no repara (D4; W3/W6) |
| `mixed_schema`/`interrupted` | `DELEGATE_W5` | **0** | fail-closed; W5 owner |
| `L4_M_V1` | `MIGRATION_REQUIRED`/`RECOVERY_REQUIRED` | **0** | fail-closed accionable `migrar-storage` |
| `L5_M_V2_LEGACY` | `RECOVERY_REQUIRED` | **0** | fail-closed accionable |
| `unknown` en `RECOVERY_REQUIRED` | `UNDECIDABLE` | **0** | fail-closed |
| `U` física | `RECOVERY_REQUIRED` | **0** | R1-05 recovery primero (D6) |

El **único** cambio de arranque es que `DELEGADO_R1_06` deja de ser un `return` mudo: pasa por el
gate, que clasifica, expone la razón y emite `MIGRATION_REQUIRED`. El handoff legacy se preserva
(W6), de modo que las 4 campañas reales y la config embarcada siguen arrancando por la vía
transitoria mientras la migración administrativa las registra. No se retira ningún fallback.

### 8.2 Empty/unknown-evidence policy (PLAN §5.7)

- L3: W3 publica **campaña_id + version_schema** y deja **13 campos UNKNOWN** ⇒ `M` **no** se
  publica. `RECOVERY_REQUIRED`/`MIGRATION_REQUIRED`, nunca `M` parcial ni defaults.
- `UNKNOWN` required ⇒ **no** `M`. `CONFLICT`/`INVALID` ⇒ fail-closed. `PROVEN_NULL` ≠ `UNKNOWN`.
- `FORMA_V2_NULL` es semántica de transform autorizada (W3-I1 = A), **no** prueba histórica. W4
  **no** la reinterpreta como `PROVEN_NULL`.

### 8.3 D2 gate (decisión) — adjudicación W4-A1

El PLAN §7.2 dice “**puede**” auto-reconciliar casos D2-safe; no lo obliga. La autoridad R1-05
§22.1/§16.5 prohíbe la reconciliación **automática** en el arranque. D2 exige “historia resultante
demostrable”, y **ninguna** forma legacy alcanzable la cumple sin evidencia nueva: L3 bloquea 13
requeridos, y el form `M` v1→v2 deja fronteras `FORMA_V2_NULL` que la admisión/proyección de R1-05
no arranca. Por tanto W4 **decide sin mutar**: `0 writes` en todas las clases. La transformación
administrativa (`migrar-storage`) es la acción. `admitir_unidad` **no** se modifica y sigue
read-only.

**Consecuencia deliberada:** `DELEGADO_R1_06` (clase B) se preserva como arranque legacy
transitorio con diagnóstico `MIGRATION_REQUIRED`; su retirada es **W6** (PLAN §8-W6). Esto evita
retirar FB-2 en W4 (hard-stop) y mantiene el DoD R1.6 (“las campañas previas migran sin pérdida”) y
la config embarcada.

### 8.4 Composición W1 + W2(precondición) + W3

1. W1 `diagnosticar_storage` decide la clase.
2. `meta.json` (resultado de W2) es **precondición** de W3 (`transformar_estado_legacy._exigir_meta`).
   W4 **no** invoca W2 como auto-adopción (la evidencia L3 bloquea); el surface de W2 es el entry
   point administrativo `migrar-storage --campaña <id>`.
3. W3 `transformar_estado_legacy` decide+publica; W4 **no** reimplementa `AdjudicacionCampo`,
   `CLASES_PUBLICABLES` ni el gate all-or-nothing.
4. Nunca `M` publication antes de identity/meta.
5. Nunca selector publication hacia un target incompleto (W4 no publica selector).

---

## 9. Backup (PLAN §6; W0)

- Toda mutación (sólo L4-D2-safe) ocurre **después** de un `ManifestBackup` **VERIFIED** de la misma
  campaña (`crear_backup` W0, invocado por W3 `transformar_estado_legacy`).
- W4 **no** crea un sistema de backup nuevo; **no** confía en “ya hubo un backup” sin re-verificar
  (`_exigir_backup_verificado`).
- Semántica adjudicada: W4 **reutiliza** el backup W0 producido por W3 (un solo `crear_backup` por
  operación); no exige un snapshot adicional. Se registra aquí (encargo §18).

---

## 10. Post-reconciliación (obligatorio)

- Tras cualquier publicación de W3 (`PUBLICADO`/`YA_ACTUAL`), W4 **re-admite físicamente** con
  `admitir_unidad`. Sólo `ADMITIDO` ⇒ `READY`. Cualquier otro veredicto ⇒ `RECOVERY_REQUIRED`
  (sin gameplay). No se asume éxito por `PUBLICADO` (W3 `PUBLICADO` incluye el form no-current).
- Tras cualquier fallo parcial, **no** se entra en gameplay; el estado queda para W5 si es
  migración interrumpida.

---

## 11. `--nueva` / `--continuar` / `--campaña` (preservado)

- `--continuar`: no salta el gate W4; binding campaña/sesión R1-04/R1-05 vigente; mismatch ⇒
  fail-closed. El gate corre en el constructor, antes de `continuar_ultima`.
- `--nueva`: no bootstrapea storage legacy que necesita migración. El gate decide antes.
- `--campaña X`: target estable; el gate se aplica a X; **no** se redirige.

---

## 12. Guards / allowlists

- `nucleo/arranque.py` es **caller/orquestador** de W2/W3; **no** es un writer físico nuevo.
- No se llama `GestorEstado.escribir_meta_por_texto` ni `escribir_estado_partida_por_texto` desde
  W4; se delega en `adopcion_legacy`/`migracion_transforms` (ya en `AUTORIZADOS_A_ESCRIBIR`).
- No se amplía `PRIMITIVOS_ATOMICOS`. No se añade fila a `_ESCRITORES_SIN_EVENTO`.
- Sin tools para el LLM. El admin command W2 sigue siendo la superficie explícita.
- Importaciones de W1/W3 desde `arranque.py` **lazy** (evitar ciclo: `migracion_deteccion` importa
  `nucleo.arranque`).

---

## 13. Discrepancias prompt ↔ PLAN (PLAN gana)

| # | prompt W4 | PLAN congelado | adjudicación |
|---|---|---|---|
| D-1 | “NO asumir que W4 debe auto-migrar legacy” (encargo §9); R1-05 §22.1: “reconciliación automática NO EXISTE en ninguna fase” | §7.2: “**Puede** auto-reconciliar … D2”; §8 W4 algoritmo: “si … D2 se cumple, ejecutar W2/W3” | **PLAN gana**: W4 auto-reconciliaría **sólo** una clase D2-safe, pero **ninguna** forma legacy alcanzable cumple D2 (L3 bloquea; el form v1→v2 no es current). Adjudicación **W4-A1**: el gate es read-only, `0 writes`; clase B preserva el handoff R1-05 (W6) con `MIGRATION_REQUIRED`. Ver §8.1/§8.3. |
| D-2 | Owner: “orchestrator de reconciliation, no replicar reglas en CLI/bucle” | §8 W4: owner `nucleo/arranque.py` + `bucle.py`; new files: ninguno | Sin contradicción material: el orchestrator vive en `arranque.py` (extensión) y `bucle` sólo lo consume. Imports lazy por el ciclo. |
| D-3 | `AUTORIDAD-R1-06.md` A5: “No reconciliación automática en arranque … fabricar CLEAN” | spec R1-05 §4.2: R1-06 **sí** hace “reconciliación automática/implícita”; PLAN §7.2 la autoriza con D2 | **PLAN gana**. A5 es recon pre-PLAN, no autoridad. La restricción D2 es la salvaguarda contra “fabricar CLEAN”. |
| D-4 | §14 exige distinguir `INTERRUPTED/DELEGATE_W5` etc. | §8 W5 posee journal/interrupted/mixed-schema | W4 **reconoce la frontera** vía `diagnostico.interrupted/mixed_schema` y **delega**; no implementa journal ni matriz. |
| D-5 | §16 “W2+W3 composition” | W2 capability `adoptar_campaña_legacy` sólo acepta L3 | W4 consume la adjudicación pura de W3 (sin publicar) y **no** auto-invoca W2. W2 aparece como **entry point** de la acción accionable (`migrar-storage`). |
| D-6 | Encargo §52: “legacy L3 ⇒ NO gameplay” | PLAN §7.2 conserva `DELEGADO_R1_06` accionable; §8-W6 retira FB-2 tras registrar | **PLAN gana**: clase B preserva el arranque legacy transitorio (W6) con diagnóstico `MIGRATION_REQUIRED`. Fail-closed sólo para CORRUPT/MIXED/UNDECIDABLE y para `M` v1/v2-null. Discrepancia registrada. |

---

## 14. Crash windows W4 (las que introduce)

- Corte **después** del backup y **antes/después** de publicar `M` v1→v2 (W3 ya cubre la ventana
  física `tmp+fsync+replace+fsync_dir`; W4 sólo la invoca). Retry: W1 reclasifica L4 (si `M` v1) o
  L5 (si `M` v2 publicado) → idempotente (`YA_ACTUAL`).
- Corte **entre** `reconciliar_arranque` y la proyección/bucle: el retry vuelve a reclasificar y
  re-admitir; no hay segunda migración ni segundo backup.
- W4 **no** implementa reanudación de migración interrumpida (W5). Si detecta
  `interrupted`/`mixed_schema` ⇒ `DELEGATE_W5`, **0 writes**.

---

## 15. W5 handoff (frontera explícita)

W5 posee (W4 **no** implementa):

- journal de migración (`storage/campañas/<c>/migracion/`);
- matriz fase × artefacto y adjudicación física exhaustiva (`INTENDED`/`PHYSICALLY_*`/`AMBIGUOUS`);
- reanudación de migración interrumpida y `mixed_schema`/L9;
- resume/recovery idempotente multi-fichero;
- restore-required.

W4 **sí** hace: comprobación mínima de `U` física; clasificación W1; decisión W4; delegación a W5
cuando el estado es interrumpido/mixto.

---

## 16. Test-gap ownership (TEST-GAP-R1-06)

- W4 cierra/ataca: **G4** (reconciliación clase B: `M` reconciliado o fail-closed, sin vacío),
  contribuye a **G13** (política/UX: mensaje + acción + exit code).
- Siguen abiertos y **no** se tocan: G5 (E2E W7), G6 (W6), G7 (W6), G8 (W5), G11 marcador/journal
  (W5), G12 reparación `meta.json` (W3/W6), y la matriz exhaustiva de W5.

---

## 17. Tests W4 (plan de cobertura)

Archivo focal nuevo: `tests/test_arranque_reconciliacion_r1_06.py` (nombre a fijar por
implementación). Debe cubrir, como mínimo:

1. CURRENT válido arranca (READY; 0 migration diagnostics; byte-stability).
2. L3 legacy con evidencia insuficiente: fail-closed accionable, **0 writes**, sin sesión, sin
   traceback en CLI.
3. L3 realista (copia aislada) misma conducta.
4. `M` v1 con meta (D2-safe): v1→v2 + re-admisión; `READY` si admite, `RECOVERY_REQUIRED` si no.
5. `UNKNOWN`/`CONFLICT`: no publication, no gameplay.
6. `pending U`: R1-05 primero, 0 migración por debajo.
7. Target explícito unsafe A + B current: no redirección; B byte-idéntica.
8. `--nueva`/`--continuar`: no saltan el gate ni crean sesión para storage no arrancable.
9. Post-reconciliación: revalidación obligatoria (sensibilidad quitar revalidación ⇒ rojo).
10. No gameplay-before-gate (spy/guard: 0 writes de gameplay en startup que termina fail-closed).
11. Idempotencia de reintento (segunda ejecución: 0 segunda migración/backup).
12. `interrupted`/`mixed_schema` ⇒ `DELEGATE_W5`, 0 writes.

Sensibilidades obligatorias (encargo §73-78): bypass gate ⇒ rojo; `UNKNOWN` como READY ⇒ rojo;
migrar bajo `U` ⇒ rojo; fallback a otra campaña ⇒ rojo; gameplay write antes del gate ⇒ rojo; omitir
revalidación post-reconciliación ⇒ rojo. Todas **temporales** y restauradas con `diff` idéntico.

### 17.1 Tests pre-W4 que cambian de semántica (autorizado por W4)

- `tests/test_arranque_precedencia.py::test_arrancar_delegado_no_escribe_m`: la campaña es L3
  (`fichas/pj…` ⇒ clase B). El invariante “no se fabrica `M`” se **preserva**; el veredicto pasa de
  `READY` silencioso a `ErrorArranque`/`MIGRATION_REQUIRED` accionable, con `M` ausente. Actualizar la
  aserción al contrato W4, documentando el porqué.
- `tests/test_arranque_precedencia.py::test_m_v1_recovery_required` y
  `test_arrancar_recovery_required_es_fatal`: tras W4, un `M` v1 **con meta** es D2-safe y la
  startup lo reconcilia (`v1→v2` + re-admisión). Si la re-admisión no converge, sigue siendo fatal.
  Ajustar las aserciones a la nueva semántica sin perder el invariante fail-closed.
- `test_m_ausente_clase_b_delegado` prueba `admitir_unidad` **directamente**: **NO** cambia
  (`admitir_unidad` sigue read-only y devolviendo `DELEGADO_R1_06`).

Ningún otro test de R1-05 debe cambiar de semántica. `test_e2e_crash_matrix.py`,
`test_bootstrap*.py` deben seguir verdes sin edición.

---

## 18. Verificación / gates

- W0 focal **23 passed**, W1 **38**, W2 **39**, W3 **44**, W4 focal `<n>`, R1-05 relevantes, guards.
- `ruff check src tests`, `ruff format --check src tests`, `mypy src/dm_agent`,
  `check_perfil`, `check_linea_base`, `pytest -q`.
- Baseline de la suite: **3494 passed**.
- Storage real: sonda **read-only**, fingerprint before==after, 4×L3, 13 bloqueantes, 0 meta/0 M/0
  selector, 49 ficheros. **UNTOUCHED.**
- **0 staged, 0 commit.**

---

## 19. Evidencia requerida

`.scratch/r1-06-impl/w4/VERIFICACION-W4.md` con: base SHA; contrato; call-graph before/after;
target resolution; classifier integration; reconciliation state machine; error precedence; pending-U
precedence; W2/W3 composition; si W4 muta y clases exactas; backup; post-reconciliation; startup
gating; no-gameplay-before-gate proof; `--nueva`/`--continuar`; crash windows; W5 boundary;
real-storage read-only result; sensitivities; gates; diff.
