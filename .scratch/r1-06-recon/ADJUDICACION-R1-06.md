# ADJUDICACIÓN R1-06 — recovery + migración del storage legacy

> Fase de **planificación**. No normativo por sí solo: la autoridad primaria es
> `docs/PLAN_FASES.md:188-193`, `docs/BACKLOG.md:221`, el kernel R1-05
> (`doc/specs/2026-09-22-r1-05-kernel-normativo.md:47-58`) y la frontera §4.2 de la spec R1-05.
> Base `fc3b16b03fd52c8fc02e2c925ff309e2b23ec823`. **R1-05 FROZEN.** Sin implementar, sin commit.

---

## 0. Hallazgo central (dominante real)

El storage real **no** contiene ningún `M`:

- **4 campañas reales** (`campana_bench_a`, `campana_demo`, `campana_qa_turno`, `campana_tyr`),
  **todas legacy**: **sin `meta.json`**, **sin `M`**.
- **0** `estado_partida.json` y **0** `meta.json` en `storage/`.
- **0** `storage/seleccion_campana.json`; `config/proyecto.json` fija `campaña_activa: campana_demo`.
- La historia existe (sesiones, `eventos.jsonl`, `fichas/`, `combates/`, `narrativa/`) pero sin
  registro de campaña current ni manifest.

⇒ **Caso dominante = L3 (legacy sin `M` ni registro current)**, no `M` v1→v2. El plan parte de esa
realidad. El migrador `001` (v1→v2) entra **porque existe y tiene evidencia**, pero **no es el eje
arquitectónico**.

---

## 1. Decisiones adjudicadas

### D1 — Scope legacy (formatos demostrados)
Sólo se soportan formatos **demostrados** por repo/fixtures/historia Git/storage inspeccionado:
`meta.json` v1 (`Campaña`), `EstadoPartida` v1 (sólo forma, vía `001`), sesión `.jsonl` sin cabecera
(pre-R1-04), selección persistente v1. **No se inventan schemas históricos hipotéticos.** `M` v1→v2
es secundario.

### D2 — Recovery policy
Recovery automático **sólo** si: clasificación inequívoca **∧** transformación segura única **∧**
idempotente **∧** historia resultante demostrable. En cualquier otro caso **FAIL-CLOSED**. La UX debe
declarar: qué se detectó, por qué no puede continuarse automáticamente, qué evidencia existe y qué
acción se requiere. **No se fabrica historia.**

### D3 — `campaña_activa`
Puede usarse como **input legacy** durante la migración/registro. Tras publicar el mecanismo current,
**deja de ser autoridad runtime**; el path current la **ignora**. No se elige campaña por `mtime` ni
por `Sesion.ultima`. No se exige borrar físicamente el campo en esta fase.

### D4 — `meta.json` corrupto
**No** reconstrucción por heurística. **Backup antes** de cualquier reparación. Auto-repair sólo de
campos **derivables inequívocamente** de autoridad física ya validada. Ambigüedad ⇒ **FAIL-CLOSED**.

### D5 — Retención de backup
R1-06 produce backup **pre-migración verificable** con manifest suficiente (qué, de qué campaña,
desde qué estado, hashes/tamaños, restaurabilidad). **Sin borrado automático**; se conserva al menos
el backup original pre-migración.

### D6 (derivada) — Orden frente a `U` pendiente
La autoridad R1-05 sobre `U` precede a toda migración. Orden exacto:
`R0-03 (reparar_transiciones)` → `admitir_unidad` → si `U` presente, **recovery R1-05 primero**;
**no se migra por debajo de una `U` pendiente**. Si la recuperación de `U` no converge (p. ej. `U`
no-bootstrap con `M` ausente), es **fatal de arranque** y la migración **no procede**. Documentado en
el plan (§Migration model).

### D7 (derivada) — Migración ≠ gamepla U
R1-06 usa un **journal administrativo de migración** (`storage/campañas/<c>/migracion/`), **separado**
de `TurnoPendiente`: no reutiliza `effect_seq`, proof classes ni `ConfirmedEventAnchor`. No se crea un
segundo coordinador de gameplay.

---

## 2. Por qué L3 es dominante y M v1→v2 secundario

- `find storage -name "estado_partida*.json"` → 0. `meta.json` → 0. El único trabajo mutador real es
  **registrar** las 4 campañas legacy y, si procede, **reconciliar** su estado.
- `M` v1→v2 sólo puede aparecer si el operador importa un `M` v1; hoy no existe. Sigue soportado por
  el migrador `001` (forma + backup) y por la política de reconciliación, pero **no** vertebra las waves.
- Coherente con PLAN_FASES DoD R1.6: «las campañas previas migran sin pérdida» (registro + continuidad),
  no «conversión de manifests v1».

---

## 3. Waves (8)

| wave | objetivo | deps |
|---|---|---|
| **W0** | Backup verificado + harness/fixtures legacy | — |
| **W1** | Detección/clasificación read-only (state machine de entrada) | W0 |
| **W2** | Registro legacy de campaña (L3) + selector current | W0, W1 |
| **W3** | Transforms + reconciliación histórica (L4/L5, meta corrupto, sesión sin cabecera) | W0-W2 |
| **W4** | Reconciliación legacy clase B + startup integration (orden canónico) | W0-W3 |
| **W5** | Migración interrumpida + reanudación idempotente (journal + crash windows) | W0-W4 |
| **W6** | Retirada de fallbacks legacy (FB-1, FB-2, …) | W0-W5 |
| **W7** | E2E crash matrix + conformance final | W0-W6 |

**Wave count = 8.** `backup before mutation` es load-bearing: ninguna wave de W2+ puede mutar storage
legacy antes de que W0 publique la primitiva verificable. **W0 permanece unificada** (OQ2 cerrada); un
split posterior sólo procedería ante nueva evidencia de no-bisectabilidad durante la implementación,
no como pregunta abierta actual.

---

## 4. Boundary R1-05 (INTACT — no tocar)

R1-05 conserva el ownership de: **C2-LITE**, `TurnoPendiente` (semántica, `effect_seq`, proofs,
fases), effect ownership, `ConfirmedEventAnchor`, W13 crash matrix, W14 conformance, admisión/
precedencia de arranque (`nucleo/arranque.py`), bootstrap clase A, reconciliación de evidencia propia.
R1-06 **extiende** (clase B, registro, reconciliación histórica) sin rediseñar. Sin conflicto
detectado. Si apareciera uno reproducible ⇒ **HARD STOP** y reporte (no corrección).

## 5. Boundary R2+ (INTACT)

Fuera de R1-06: `EscenaActual` rica, capítulos/timeline/script, `version_schema=3` de `M`, generador de
personajes, expansión de reglas, UX no relacionada, concurrencia multi-proceso.

---

## 6. Fallback disposition draft

| fallback | disposición R1-06 | wave |
|---|---|---|
| FB-1 `Sesion.ultima` (mtime) | **REMOVE** del path current; input legacy sólo en migrador | W6 |
| FB-2 `campaña_activa` | **KEEP AS LEGACY INPUT ONLY**; ignorado por current tras publicación | W2/W6 |
| FB-3 sesión sin cabecera | **MOVE TO MIGRATOR** (se detecta/registra; current exige `M.sesion_id`) | W3/W6 |
| FB-4 fronteras `null` | **MOVE TO MIGRATOR** (reconciliación histórica) | W3 |
| FB-7 bootstrap clase A | **KEEP** (comportamiento current, no legacy) | — |
| FB-8 `meta.json` corrupto | **MOVE TO MIGRATOR** (reparación con backup, D4) | W3/W6 |
| FB-9 `storage/personajes/` | **OUT OF SCOPE** (limpieza no funcional) | — |
| FB-5 defaults de esquema / FB-6 `transiciones=None` | **OUT OF SCOPE** (forma/fixture, no legacy) | — |

---

## 7. Risk → mitigation mapping

| risk | mitigación | wave | proof |
|---|---|---|---|
| **RC-1** pérdida de datos | backup VERIFIED + RESTORABLE (manifest no autoreferente) + publicación durable `fsync_dir` | W0/W2/W3 | restore test + ENOSPC |
| **RC-2** campaña equivocada | entry point por identidad explícita; selector S1 con precedencia; nunca `mtime`/`Sesion.ultima` | W1/W2/W6 | negative test mtime/legacy |
| **RC-3** fabricar historia | adopción administrativa sin eventos (C-1) + `UNKNOWN ⇒ FAIL-CLOSED` | W2/W3/W4 | `eventos.jsonl` sin cambios + campo UNKNOWN |
| **RC-4** backup no restaurable | contrato RESTORABLE + `manifest.sha256` companion + restore a temp re-verificado | W0 | restore + re-verify |
| **RM-1** doble migración/mixed-schema | journal + adjudicación física + fases + L9 detectable | W5 | crash windows |
| **RM-2** fallback enmascara corrupción | retirada FB-1/FB-2 | W6 | startup tests |
| **RM-3** orden de arranque | orden canónico en orquestador (no dentro de `admitir_unidad`) | W4 | integration |
| **RM-4** aislamiento cross-campaña | estado per-campaign + selector dueño único | W2/W5 | isolation tests |
| **RM-5** `meta.json` corrupto | reparación con backup / fail-closed | W3/W6 | fixture corrupta |
| **RM-6** idempotencia sin marcador | journal `migracion_id` + adjudicación física | W2/W5 | retry tests |
| **RM-7** migrar con `U` pendiente | `U` precede a migración | W4 | ordering tests |

**4/4 Critical y 7/7 Moderate tienen owner de wave y proof**, ahora con los mecanismos corregidos
(C-1/M-1…M-7).

---

## 8. Test gap → owner mapping

| gap | owner wave | oracle | sensitivity |
|---|---|---|---|
| G1 migración L3 real | W2 | campaña registrada + backup | mutar registro ⇒ rojo |
| G2 backup reusable | W0 | manifest verificado + restore | romper hash ⇒ rojo |
| G3 reconciliación L4/L5 | W3 | `UNDECIDABLE`→fail-closed / reconciliado | fabricar frontera ⇒ rojo |
| G4 reconciliación legacy clase B | W4 | `M` reconciliado o fail-closed (sin vacío) | quitar gate ⇒ rojo |
| G5 E2E recuperación producto | W7 | kill → continue exact | noop recovery ⇒ rojo |
| G6 retirada `Sesion.ultima` | W6 | sin `mtime` en current | reintroducir mtime ⇒ rojo |
| G7 retirada `campaña_activa` | W6 | current ignora legacy | reactivar legacy ⇒ rojo |
| G8 migración interrumpida | W5 | resume exactly once | doble migración ⇒ rojo |
| G9 aislamiento cross-campaña | W2/W5 | per-campaign state | mezclar campañas ⇒ rojo |
| G10 consumo/restore backups | W0 | verificado/restaurable | backup incompleto ⇒ rojo |
| G11 marcador/versión migrada | W2/W5 | idempotencia multi-fichero | borrar marker ⇒ rojo |
| G12 `meta.json` corrupto | W3/W6 | reparación/fail-closed | heurística ⇒ rojo |
| G13 política/UX reanudación | W4/W7 | mensaje + acción | UX muda ⇒ rojo |

**G1-G13: 13/13 con owner.**

---

## 9. Open questions reales

**Ninguna.** Tras la review Sol (`.scratch/r1-06-recon/VERIFICACION-SOL-R1-06-PLAN.md`) y su
corrección (`.scratch/r1-06-recon/CORRECCION-PLAN-SOL-R1-06.md`), las dos preguntas de metadatos
quedan **cerradas por decisión**:

1. **OQ1 (cerrada):** R1-06 es **un único ticket/fase** con waves **W0-W7**; no se crean sub-IDs
   preventivos.
2. **OQ2 (cerrada):** **Wave count = 8**; W0 permanece **unificada**. Sólo se parte si la
   implementación demuestra empíricamente que una única W0 no cierra verde y bisectable.

No queda ninguna pregunta humana abierta. Las decisiones D1-D7 están cerradas por este documento.

---

## 10. Correcciones tras review Sol (C-1…M-7)

> Reflejo de las correcciones aplicadas al PLAN en `doc/plans/2026-10-01-r1-06-…md`. Detalle por
> finding en `CORRECCION-PLAN-SOL-R1-06.md`.

### 10.1 C-1 — Registro legacy sin fabricar historia

**Regla cerrada:** `REGISTRO ADMINISTRATIVO LEGACY ≠ CREACIÓN HISTÓRICA DE CAMPAÑA`. El registro de
una campaña legacy (`meta.json`) usa una **capability administrativa** (`estado/adopcion_legacy.py`,
`adoptar_campaña_legacy`) que **delega en el único writer físico `escribir_meta_por_texto`**. La
capability (ronda 2, R-1):

- **no** usa `transicion.guardar_campaña` (exige ≥1 `Evento` y apenda `campaña_creada`);
- **no** usa `gestor.escribir_meta_por_texto` (test/conmutador, cubierto por G-L);
- **no** apenda ningún evento ni modifica `eventos.jsonl`;
- se autoriza explícitamente en la allowlist G-L como excepción de migración;
- publica durablemente (`tmp + fsync + replace + fsync_dir`), es idempotente y exige backup VERIFIED;
- deriva sólo campos demostrables (`id`, `nombre` administrativo, `creado_en` de la historia física)
  y es **fail-closed** si `creado_en` no es derivable.

### 10.2 D8 (derivada) — Entry point administrativo vs startup

Existe un entry point productivo (`dm-agent migrar-storage --campaña <id>`) que migra una campaña
legacy **por identidad**, sin depender de `meta.json`, selector, `Sesion.ultima` ni `mtime`. El
startup normal **no** lo usa como heurística; mantiene la precedencia R1-04 y sólo auto-reconcilia
casos inequívocos que cumplan D2.

### 10.3 D9 (derivada) — Adjudicación física y mixed-schema

El journal declara **intención**, no prueba física. La reanudación inspecciona cada artefacto
(`PHYSICALLY_ABSENT / PRESENT_VALID / PRESENT_INVALID / AMBIGUOUS`) y cubre explícitamente
*physical write succeeds → process dies → journal not advanced*: si el artefacto coincide con la
salida esperada, se considera aplicado y **no se reescribe**; si no, fail-closed/restore-required.
MIXED_SCHEMA/L9 se clasifica por invariantes de fase, no por 2^N.

### 10.4 D10 (derivada) — Contrato de backup no autoreferente

`ManifestBackup` **no** contiene su propia huella; se publica `manifest.sha256` companion. Se definen
CREATED/COMPLETE/VERIFIED/RESTORABLE, restore a root explícito con verificación en root temporal,
path safety y taxonomía de fallo (`BACKUP_IO_ERROR`, `BACKUP_ENOSPC`, `BACKUP_HASH_MISMATCH`,
`BACKUP_MANIFEST_INVALID`, `BACKUP_RESTORE_VERIFY_FAILED`). ENOSPC ⇒ source intacto y restart seguro.

### 10.5 D11 (derivada) — `001` como transform de referencia, no writer productivo

`scripts/migraciones/001_estado_partida_v1_a_v2.py` deja de considerarse camino de escritura
productivo porque publica con `replace` sin `fsync`/`fsync_dir`. W3 reutiliza su **transformación
pura** y publica con writer durable bajo el backup unificado.

### 10.6 Tabla de cierre de findings

| finding | estado | decisión / mecanismo |
|---|---|---|
| C-1 | **CLOSED** | capability administrativa sin eventos que delega en el writer único (§10.1/§10.7) |
| M-1 | **CLOSED** | entry point `migrar-storage` (§10.2) |
| M-2 | **CLOSED** | reconciliación clase B por evidencia; sin `M` vacío |
| M-3 | **CLOSED** | state machine de selector S0-S5 (PLAN §5.3) |
| M-4 | **CLOSED** | contrato backup/restore + ENOSPC (§10.4) |
| M-5 | **CLOSED** | `001` transform de referencia (§10.5) |
| M-6 | **CLOSED** | adjudicación física + mixed-schema (§10.3) |
| M-7 | **CLOSED** | OQ1/OQ2 cerradas; wave count 8 (§9) |

### 10.7 R-1 (ronda 2) — Un solo writer físico de `meta.json`

`adopcion_legacy.py` **no** es un writer: es una **capability/orquestador administrativo** que delega
en el único writer físico `GestorEstado.escribir_meta_por_texto`
(`gestor.py:305`). G-E1 sigue derivando `meta.json -> {escribir_meta_por_texto}`; no se añade un
segundo writer ni se amplían `PRIMITIVOS_ATOMICOS`. `PERMITIDOS_GL` autoriza a
`estado/adopcion_legacy.py` **sólo como caller administrativo**. `eventos.jsonl` permanece
byte-idéntico (bytes/size/sha256; si no existía, sigue ausente).

### 10.8 R-2 (ronda 2) — Matriz de evidencia por campo de `EstadoPartida`

El PLAN §5.7 enumera los campos reales del schema y fija, para cada uno, `REQUIRED?`, fuente legacy,
clasificación (DIRECTLY_PRESENT / DERIVABLE / DERIVABLE_LOWER_BOUND / PROVEN_BY_PHYSICAL_HISTORY /
UNKNOWN), proof y fallo. Regla **all-or-nothing**: si **algún** campo required es `UNKNOWN` ⇒ no se
publica `M`; ningún default convierte `UNKNOWN` en current. Salida L3: no `M` ⇒
`RECOVERY_REQUIRED`/`UNDECIDABLE`.

### 10.9 Observaciones LOW adjudicadas

- **TOCTOU/S1:** migración administrativa single-process y exclusiva por campaña; source cambiado
  entre inventario y verificación ⇒ backup `NOT VERIFIED` ⇒ no mutación.
- **Terminología:** W4 se denomina **Reconciliación legacy clase B** (se retira “bootstrap clase B”).
- **W0a/W0b:** retirada como alternativa abierta; W0 unificada.
- **`creado_en`:** cota inferior explícita (`DERIVABLE_LOWER_BOUND`), no instante exacto.
- **W2:** cierre interno W2.a/W2.b/W2.c dentro de una sola wave.
- **M-6:** contrato mínimo fase × artefacto en el PLAN; matriz exhaustiva en W5.
