# WAVES PROPUESTAS R1-06 — descomposición mínima y bisectable

> Propuesta **post-recon**. No es PLAN autoritativo. Nº de waves mínimo que la evidencia sostiene.
> Base `fc3b16b`. Cada wave debe dejar HEAD verde (AGENTS §4).

---

## 0. Criterio de descomposición

Las fronteras naturales que impone el código:

1. **Backup antes de mutar** es transversal: ninguna wave mutadora puede ir antes que la primitiva
   productiva de backup verificado (FB/§2 LEGACY-MATRIX §3).
2. **Detección** y **migración** de una campaña legacy son separables (leer vs escribir).
3. **Registro de campaña** (`meta.json`, L3) y **manifest `M`** (L4/L5) son transformaciones distintas
   con idempotencia propia.
4. **Bootstrap clase B** es un camino de arranque distinto del registro/migración.
5. **Retirada de fallbacks** sólo puede ir al final (rompería el arranque real antes de migrar).
6. **E2E + conformance** cierran la fase.

---

## 1. Waves

### W0 — Backup verificado + harness/fixtures legacy
- **Objetivo:** primitiva productiva `backup → verificar → mutar` + fixtures sintéticas L3/L4/L5/L9.
- **Owner files:** `src/dm_agent/estado/` (nuevo `backup.py` o primitiva en `io.py`), `tests/…`.
  Reutiliza el patrón de `scripts/migraciones/001_*.py::migrar_archivo`.
- **Preconditions:** ninguna.
- **Tests:** unit (backup verificado, mismatch ⇒ fail-closed), filesystem (fixtures legacy).
- **Crash windows:** backup escrito, mutación aún no; reintento idempotente.
- **DoD:** existe una primitiva reutilizable, con backup verificado byte a byte, y fixtures legacy
  reproducibles; cero cambios en producto existente.
- **Deps:** ninguna.

### W1 — Detección y plan de migración (read-only)
- **Objetivo:** clasificar el storage real (clase A/B, campañas legacy, presencia de `M` v1/v2,
  sesiones, selector) y emitir un **plan** de migración sin escribir.
- **Owner files:** `estado/clasificacion_storage.py` (reuso), nuevo `estado/migracion_plan.py`.
- **Preconditions:** W0.
- **Tests:** unit (clases L3/L4/L5/L6/L9 detectadas), filesystem (storage mixto).
- **Crash windows:** ninguno (no muta).
- **DoD:** plan determinista, fail-closed ante ambigüedad; **cero escrituras**.
- **Deps:** W0.

### W2 — Migración de registro de campaña (L3) con marcador
- **Objetivo:** registrar las campañas legacy (`meta.json` v1) con backup verificado, aislamiento
  cross-campaña y marcador de campaña migrada; idempotente.
- **Owner files:** `estado/gestor.py` (escritor `meta.json`), nuevo orquestador de migración.
- **Preconditions:** W0, W1.
- **Tests:** migration fixture (registro + backup), filesystem (idempotencia, marker), unit.
- **Crash windows:** entre backup y `meta.json`; entre `meta.json` y marcador; reejecución.
- **DoD:** las 4 campañas quedan registradas sin pérdida; reaplicar ⇒ 0 cambios; cero doble registro.
- **Deps:** W1.

### W3 — Migración productiva `M` v1→v2 + política de reconciliación legada (L4/L5)
- **Objetivo:** consumir `001` sobre `M` real; definir y aplicar la **política** para `M` migrado
  (fronteras `null`), incluida la reconciliación histórica o el fallo cerrado accionable.
- **Owner files:** `scripts/migraciones/001_*.py` (**consumido, no reescrito**), `estado/coordinador.py`
  o nuevo `estado/reconciliacion_legada.py`, `nucleo/arranque.py` (política).
- **Preconditions:** W0, W1, W2.
- **Tests:** migration fixture, startup integration, unit (política), hard-kill (crash a mitad).
- **Crash windows:** migración a medias; reconciliación a medias; reintento.
- **DoD:** `M` v1 migra idempotente con backup; el caso B tiene una salida explícita y fail-closed
  donde no hay prueba.
- **Deps:** W2.

### W4 — Bootstrap de storage legado (clase B) + integración de arranque
- **Objetivo:** convertir `DELEGADO_R1_06` en un camino ejecutable de bootstrap para historia
  demostrable; integrarlo en `arranque.admitir_unidad`/`bucle._arranque_normativo`.
- **Owner files:** `nucleo/arranque.py`, `nucleo/bucle.py`, `nucleo/turno_durable.py`.
- **Preconditions:** W0-W3.
- **Tests:** filesystem, startup integration, hard-kill.
- **Crash windows:** bootstrap legado a medias; reintento tras crash.
- **DoD:** una campaña clase B con historia demostrable arranca sin perder efectos; sin historia
  demostrable ⇒ fail-closed.
- **Deps:** W3.

### W5 — Recuperación de migración interrumpida (L9) + retirada de fallbacks
- **Objetivo:** detección/reanudación de migración interrumpida (marker/backup) y retirada de
  `Sesion.ultima` (FB-1) y `campaña_activa` legacy (FB-2) una vez registradas las campañas.
- **Owner files:** `persistencia/sesion.py`, `nucleo/bucle.py`, `estado/resolucion_campana.py`,
  `config/proyecto.json` (degradación), orquestador de migración.
- **Preconditions:** W0-W4, todas las campañas registradas.
- **Tests:** filesystem (L9), startup integration (sin mtime, sin legacy), unit.
- **Crash windows:** reanudación de migración; arranque sin fallback.
- **DoD:** L9 se reanuda idempotentemente; `continuar_ultima` deja de usar `mtime`; `campaña_activa`
  deja de resolver.
- **Deps:** W4.

### W6 — Smoke E2E R1 + conformidad
- **Objetivo:** «crear/elegir campaña y aventura → jugar → **matar el proceso** tras un turno →
  continuar exactamente desde el checkpoint» (spec R1-05 `:5121-5125`) + matriz de conformidad R1-06.
- **Owner files:** `tests/test_e2e_…`, `scripts/r1_06/…`, `tests/test_conformance_r1_06.py`.
- **Preconditions:** W0-W5.
- **Tests:** hard-kill E2E, conformance.
- **Crash windows:** el propio kill del smoke.
- **DoD:** smoke verde sobre storage legacy migrado; conformance `n/n`.
- **Deps:** W5.

---

## 2. Orden recomendado (mapeo A–H del encargo)

| letra | wave(s) |
|---|---|
| A harness/legacy fixtures | **W0** |
| B detection/classification | **W1** |
| C backup primitive/policy | **W0** (primitiva) + **W2** (política de backup por campaña) |
| D migration transforms | **W2** (registro) + **W3** (`M`) |
| E startup integration | **W4** |
| F interrupted migration recovery | **W5** (o sub-wave propia si W2/W3 no la absorben) |
| G fallback retirement | **W5** |
| H E2E/conformance | **W6** |

La evidencia **exige** separar B (read-only) de D (mutadora) y F (reanudación) de D: sin marcador, una
migración interrumpida quedaría a medias (L9). No se fuerza la partición A-H si alguna wave resulta
demasiado grande; en particular **F** puede promoverse a wave propia si W2/W3 no cubren bien el
crash mid-migration.

---

## 3. Boundary R1-05 (FROZEN — no tocar)

| R1-05 OWNS (FROZEN) | R1-06 OWNS |
|---|---|
| `U` + protocolo de unidad + commit exactly-once | (consume) |
| `M` v2 + puerta de versión | (consume) |
| Admisión/precedencia `nucleo/arranque.py` (NK11.2-bis) | extiende clase B (bootstrap legado) |
| Reconciliación de evidencia propia (`reconciliar_unidad_existente`) | reconciliación histórica/legada + política |
| Bootstrap clase A | bootstrap clase B |
| Migrador `001` (forma) | ejecución sobre storage real |
| Predicado `es_storage_nuevo_bootstrapeable` | (consume) |
| C2-LITE / TurnoPendiente / effect ownership / ConfirmedEventAnchor / W13 / W14 | (no tocar) |

Prohibido: reescribir **C2-LITE**, semántica `TurnoPendiente`, effect ownership, `ConfirmedEventAnchor`,
W13 crash matrix, W14 conformance. Si aparece un bug real reproducible durante R1-06 ⇒ **reportar, no
corregir** en recon.

---

## 4. Boundary R2+ (fuera de R1-06)

- `EscenaActual` rica, modelo de guión/capítulos/timeline, `version_schema=3` de `M` → **R2**.
- Generador de personajes → **R3**.
- Expansión de reglas → R4+.
- UX interactiva de selección/reanudación en caliente → **R9** (matizado por §5).
- Concurrencia multi-proceso → sin ticket (S1).

---

## 5. Decisiones humanas (mínimas, no técnicas)

1. **Alcance real de la migración v1→v2.** No existe **ningún** `estado_partida.json` en `storage/`.
   ¿Se implementa la migración `M` como camino probado por fixture (se ejecuta si aparece un v1) y se
   trata L3 (registro de campaña) como el caso real dominante? *Opciones:* (a) sí [recomendada];
   (b) priorizar sólo L3 y dejar L4/L5 como fail-closed documentado.
   *Impacto:* tamaño de W3.
2. **Política/UX de reanudación.** ¿Qué se le ofrece al jugador ante `RECOVERY_REQUIRED`/historia
   legada: reconciliar automáticamente con aviso, comando explícito, o sólo mensaje? *Recomendación:*
   comando explícito + aviso (nunca automático: kernel §A5 lo prohíbe). *Impacto:* W3/W4/W6.
3. **Registro vs retirada de `campaña_activa`.** ¿Se registran las 4 campañas legacy (con backup) y
   luego se retira FB-2, o se exige `--campaña` explícita sin registrar? *Recomendación:* registrar
   (DoD R1.6 «migran sin pérdida»). *Impacto:* W2/W5.
4. **`meta.json` corrupto (FB-8).** El mensaje del resolver dice «reparación pendiente (R1-05)», pero
   R1-05 **no** la implementó y su handoff la incluye en «startup repair general … R1-06». ¿Es de
   R1-06? *Recomendación:* sí, como reparación explícita con backup. *Impacto:* W2/W5 + una nota de
   corrección de mensaje.
5. **Retención de backups.** ¿Cuántos backups se conservan y por cuánto tiempo? *Recomendación:*
   conservar todos los de migración (append-only) al menos hasta cerrar R1-06. *Impacto:* política W0.
