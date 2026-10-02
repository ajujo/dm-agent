# RECON R1-06 — Recuperación tras cierre abrupto y migración del storage legacy

> Recon técnico inicial. **READ-ONLY** sobre producto/tests/docs. Base
> `fc3b16b03fd52c8fc02e2c925ff309e2b23ec823` (R1-05 CLOSED, 19/19). R1-05 FROZEN.
> Este documento resume; el detalle vive en los otros cinco artefactos de `.scratch/r1-06-recon/`.

---

## 0. Objetivo y método

Reconstruir con evidencia (no suposición) el alcance real de R1-06: qué autoridad existe, qué storage
hay, qué schemas/fallbacks/migradores existen, qué cubre la suite y qué decisiones son humanas.
Sin implementar, sin tocar `src/`, `tests/`, `docs/`, `doc/`.

---

## 1. Autoridad (resumen)

La frontera ya congelada por R1-05
(`doc/specs/2026-09-21-r1-05-…:286-302` §4.2; kernel `:47-58` R1-05-K0.3) define R1-06 como:

1. **Ejecución** de la migración v1→v2 sobre `storage/` real (el migrador `001` sólo fija la forma).
2. **Reconciliación histórica/legada** (`M` v1 migrado con fronteras `null`, o storage sin prueba) +
   su **política**.
3. **Bootstrap de storage legado** (clase B; hoy `BOOTSTRAP_DELEGADO_A_R1_06`).
4. **Retirada del fallback `Sesion.ultima`** (y, por ARQUITECTURA `:66`, del `campaña_activa` legacy).
5. **Recuperación de producto** tras cierre abrupto real + **UX de reanudación**.
6. **Consumo de backups/evidence de repair**.

La autoridad load-bearing (R1-05-39, kernel `:2559-2562`): **la recuperación de `U` ES R1-05**; R1-06
aporta la **política de producto** sobre los veredictos existentes, no una segunda capacidad de
reconciliar. **R1-05 no se reabre.** El smoke E2E de R1 («matar tras un turno y continuar») es de
R1-06 (spec `:5121-5125`). Detalle en `AUTORIDAD-R1-06.md`.

---

## 2. Storage actual (resumen)

- **4 campañas reales**, todas **legacy** (sin `meta.json`): `campana_bench_a`, `campana_demo`,
  `campana_qa_turno`, `campana_tyr`.
- **0** ficheros `estado_partida.json` (`M`) en todo `storage/`. **0** `meta.json`.
- **0** `storage/seleccion_campana.json`; `config/proyecto.json` fija `campaña_activa: campana_demo`.
- `storage/_backups/` contiene **1** manifest manual de R1-02 (no copias).
- `storage/personajes/` vacío (path legacy). Detalle en `STORAGE-MAP-R1-06.md`.

**Consecuencia:** el caso real dominante es **L3** (campaña legacy sin `meta.json`, sin `M`, con
historia parcial), no el `M` v1 (que no existe hoy).

---

## 3. Schemas versionados e inventario

| modelo | versión | gate | legacy aceptado | rechazado |
|---|---|---|---|---|
| `EstadoPartida` (`M`) | **v2** (`VERSION_ESQUEMA_ESTADO=2`) | `_validar_version` rechaza `!= 2` | v1 **no** se lee (→ `RECOVERY_REQUIRED`) | `0`, negativos, `>2` |
| `Campaña` (`meta.json`) | v1 | gate en el modelo | — | ≠1 |
| `Aventura` (`aventuras/<aid>/meta.json`) | v1 | gate en el modelo | — | ≠1 |
| `CampañaSeleccionada` (`seleccion_campana.json`) | v1 | `field_validator` | — | ≠1, campos de más/menos |
| `TurnoPendiente` (`U`) | esquema `unidad.py` | validador `validar_U` | — | INVALID |

Migrador existente: **1** (`scripts/migraciones/001_estado_partida_v1_a_v2.py`). No hay
`src/**/migr*`. No hay `upgrade` inline en loaders (los gates son del modelo).

---

## 4. Fallbacks / clases legacy

- **Fallbacks inventariados: 9** (FB-1…FB-9); **activos en producto: 5** (FB-1 `Sesion.ultima`,
  FB-2 `campaña_activa` legacy, FB-3 sesión sin cabecera, FB-4 fronteras `null`, FB-7 bootstrap clase A).
  FB-1 y FB-2 son los retirables por autoridad.
- **Clases legacy→current: 10** (L0 fresh … L9 migración interrumpida). La **L9 no tiene hoy detección
  ni comportamiento definido**. Detalle e invariantes de atomicidad en `LEGACY-MATRIX-R1-06.md`.

---

## 5. Startup (traza actual)

```
cli.py:main  --campaña/--nueva/--continuar
 └─ SesionInteractiva.__init__
     ├─ resolver_campaña (precedencia: explícita > persistida > campaña_activa legacy)
     └─ _arranque_normativo:
        1. _reparar_arranque (R0-03, `transicion_pendiente.json`)
        2. arranque.admitir_unidad → ADMITIDO | RECUPERAR | BOOTSTRAP_REQUERIDO | DELEGADO_R1_06 | RECOVERY_REQUIRED
        3. BOOTSTRAP (clase A) → bootstrap_campaña → reparar_proyeccion
           RECUPERAR → TurnoDurable.recovery (R1-05) → reparar_proyeccion
           DELEGADO_R1_06 → **return** (preserva legacy, no repara)
           RECOVERY_REQUIRED → ErrorResolucionCampaña (fatal, return 2)
 └─ repl
```

Puntos legacy/degradados: el paso 3 `DELEGADO_R1_06` es un **no-op** (handoff); `continuar_ultima`
usa `Sesion.ultima` (mtime) cuando no hay `M`.

---

## 6. Crash sin `U`

| situación | comportamiento actual | autoridad R1-06 |
|---|---|---|
| fresh campaign (clase A) | `BOOTSTRAP_REQUERIDO` → bootstrap | consume (R1-05) |
| current clean (`M` v2) | `ADMITIDO` | consume |
| current + `U` | `RECUPERAR` (R1-05 exactly-once) | consume |
| **legacy (clase B, sin `M`)** | `DELEGADO_R1_06` **no-op**; `--campaña` rechaza («migración R1-06») | **R1-06**: bootstrap/migración |
| `M` v1 | `RECOVERY_REQUIRED` (gate de esquema) | **R1-06**: migrar + política |
| `M` v2 migrado (fronteras `null`) | `RECOVERY_REQUIRED`; `reconciliar_unidad_existente` → `RECHAZADO(legado)` | **R1-06**: reconciliación histórica |
| historia corrupta | `RECOVERY_REQUIRED` (fail-closed) | R1-06: fail-closed / reparación explícita |

Probe empírico confirmado (ver `STORAGE-MAP-R1-06.md §6`).

---

## 7. Backups

No hay **API productiva** de backup. Existen tres mecanismos parciales: snapshots por campaña
(`GestorEstado`, **desactivado** en producto y sin verificación), backup **verificado** del migrador
`001` (archivo único, no invocado desde producto), y el manifest manual de R1-02. La autoridad pide que
R1-06 **consuma** la primitiva `backup → verificar → mutar`. Detalle en `STORAGE-MAP-R1-06.md §4`.

---

## 8. Riesgos

**Critical (4):**
- **RC-1 Pérdida de datos** al migrar/registrar las campañas reales sin backup verificado ni
  escritura atómica.
- **RC-2 Campaña equivocada**: `Sesion.ultima` (mtime) + `campaña_activa` legacy pueden reanudar una
  campaña/sesión ajena; la migración podría enlazar historia incorrecta.
- **RC-3 Fabricar historia**: cualquier reconciliación automática o invención de fronteras violaría el
  fail-closed y «fabricaría CLEAN» (prohibido por kernel §A5).
- **RC-4 Backup no restaurable/verificado**: sólo el migrador verifica; los snapshots de `GestorEstado`
  no.

**Moderate (7):**
- RM-1 Migración doble / árbol mixed-schema (L9) sin detección.
- RM-2 Fallback legacy enmascarando corrupción (mtime elige lo más reciente, no lo correcto).
- RM-3 Orden de arranque: migrar antes de admisión/recovery; un orden erróneo admitiría estado obsoleto.
- RM-4 Aislamiento cross-campaña de la migración.
- RM-5 Frontera ambigua de reparación de `meta.json` corrupto (FB-8: mensaje dice R1-05; handoff lo
  asigna a R1-06).
- RM-6 Idempotencia del registro de campaña sin marcador.
- RM-7 Migrar `M` con `U` pendiente (no debe pisar el recovery).

**Unknowns (3):** U1 ausencia de `M` v1 real (¿aparecerá?); U2 consumibilidad de los backups R1-02;
U3 forma exacta de la UX/política.

---

## 9. Gaps de startup y de tests

- **Startup gaps (5):** bootstrap clase B (G4), retirada de FB-1 (G6) y FB-2 (G7), reparación de
  `meta.json` (G12), smoke E2E de recuperación de producto (G5).
- **Test gaps (13):** ver `TEST-GAP-R1-06.md` (G1-G13), clasificados unit/filesystem/migration
  fixture/startup integration/hard-kill E2E/conformance.

---

## 10. Propuesta de waves (resumen)

**7 waves** (W0-W6), ver `WAVES-PROPUESTAS-R1-06.md`:
W0 backup+fixtures · W1 detección read-only · W2 registro de campaña (L3) · W3 `M` v1→v2 +
reconciliación legada · W4 bootstrap clase B + startup · W5 recuperación de migración interrumpida +
retirada de fallbacks · W6 smoke E2E + conformance.

---

## 11. Decisiones humanas

**5** (ver `WAVES-PROPUESTAS-R1-06.md §5`): alcance real v1→v2; política/UX de reanudación;
registro vs retirada de `campaña_activa`; asignación de `meta.json` corrupto (FB-8); retención de
backups.

---

## 12. Cierre de recon

- **R1-06 PRODUCT DIFF: 0** (no se tocó `src/`, `tests/`, `docs/`, `doc/`).
- **STAGED: 0.**
- Artefactos creados: los seis de §25 del encargo, todos bajo `.scratch/r1-06-recon/`.
