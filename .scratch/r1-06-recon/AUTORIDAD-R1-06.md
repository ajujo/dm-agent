# AUTORIDAD R1-06 — Recuperación tras cierre abrupto y migración del storage legacy

> Recon técnico R1-06. **No normativo** hasta que exista PLAN aprobado.
> Base `fc3b16b03fd52c8fc02e2c925ff309e2b23ec823` (R1-05 cerrado, 19/19 waves).
> Cita `fuente:línea` verificadas contra el árbol en esta base. R1-05 queda **FROZEN**.

---

## 0. Qué es R1-06 y qué NO (la frontera que ya está escrita)

La autoridad de más peso es la **tabla de frontera** ya congelada por R1-05:
`doc/specs/2026-09-21-r1-05-checkpoint-autosave-coherente.md:286-302` (§4.2) y
`doc/specs/2026-09-22-r1-05-kernel-normativo.md:47-58` (R1-05-K0.3).

> **Regla load-bearing (R1-05-39 / kernel `:2559-2562`):** «La recuperación **ES R1-05, no R1-06**.
> Adjudicar los efectos propios de la unidad dentro de `U`… lo que R1-06 aporta es la **política de
> producto** sobre los veredictos `RECOVERY_REQUIRED` y `DELEGADO_R1_06`, **no** la capacidad de
> reconciliar.»

Por tanto R1-06 **no reimplementa** el coordinador de unidad, ni el recovery de `U`, ni el commit
exactly-once, ni la reconciliación de evidencia propia de R1-05. R1-06 **consume** esas primitivas y
añade: ejecución de la migración productiva, reconciliación histórica/legada, bootstrap de storage
legado, retirada del fallback `Sesion.ultima`, y la política/UX de reanudación.

---

## 1. Tabla de autoridad

| # | cláusula | fuente (archivo:línea) | obligatorio | fuera de alcance | dependencia |
|---|---|---|---|---|---|
| A0 | «R1.6 Recuperación tras cierre abrupto y migración del storage existente con backup» | `docs/PLAN_FASES.md:188-189` | sí | — | R1 (R1-05) |
| A0b | DoD R1.6: «las campañas previas migran sin pérdida» | `docs/PLAN_FASES.md:191-193` | sí | — | — |
| A1 | R1-06 · Recuperación tras cierre abrupto · «Reanuda último checkpoint sin perder/multiplicar efectos» · dep. R1-05 · AUTO+RIESGO · P0 | `docs/BACKLOG.md:221` | sí | — | R1-05 |
| A2 | Frontera tabla §4.2 R1-05/R1-06 | spec R1-05 `:286-302` | sí | — | — |
| A2b | Frontera kernel K0.3 | kernel `:47-58` | sí | — | — |
| A3 | **Migrador `001` v1→v2**: esquema + primitiva idempotente con backup; R1-05 entrega la **forma**, R1-06 **la ejecuta sobre storage real** | spec R1-05 `:288`; kernel NK14.1 `:4619-4675` | sí | R1-05 no migra storage real | migrador `scripts/migraciones/001_*` |
| A3b | Migración v1→v2: backup **antes** de mutar en `storage/_backups/<c>/<timestamp>/`, backup verificado antes de retirar/reemplazar; idempotente; efecto sobre admisión `RECOVERY_REQUIRED` | spec §16.4 `:4265-4288`; NK14.1 `:4627-4631` | sí | — | AGENTS §16; primitiva §19.7 |
| A4 | **Reconciliación histórica/legada** (M v1 migrado con fronteras `null`, storage sin prueba) — «decisión de producto sobre datos sin prueba» | spec §16.5 `:4318-4333`; kernel `:3208`, `:4334` | sí | R1-05 **no** la hace: `RECHAZADO(legado)` | A3 |
| A5 | **No** reconciliación automática en arranque (ninguna fase por diseño): automatizarla sería «fabricar CLEAN» | spec §22.1 `:5158`; kernel `:4285` | sí (prohibición) | — | — |
| A6 | **Bootstrap de storage legado** (clase B): R1-05 devuelve `BOOTSTRAP_DELEGADO_A_R1_06`; R1-06 implementa el bootstrap | spec §4.2 `:297-299`; kernel `:3766`, `:3508` | sí | R1-05 sólo clase A (storage nuevo) | predicado `es_storage_nuevo_bootstrapeable` |
| A7 | **Retirada del fallback `Sesion.ultima`** (mtime global) | spec §4.2 `:300`; §14.4 `:3856-3871`; §22.1 `:5164` | sí | R1-05 lo **conserva** declarado sin autoridad | — |
| A8 | **Recuperación de producto tras cierre abrupto real** (más allá de U) | spec §17.2 `:4454`; §22.1 `:5165` | sí | R1-05 sólo entrega dato+política determinista+fail-closed | A3/A4/A6 |
| A9 | **UX de reanudación** | spec §4.2 `:301`; `:5345` | (R9?) — ver §24 decisiones | R1-05 no la implementa | — |
| A10 | **Consumo de backups/evidence de repair** | PLAN R1-05 `:1549`; spec §19.7 `:4767-4773` | sí | R1-05 no los consume | primitiva de metacorrección |
| A11 | **Migración de `storage/` real (4 campañas sin `meta.json`)** | PLAN R1-05 `:1541`; BACKLOG `:192` | sí | — | AGENTS §16 backup previo |
| A12 | Migración productiva legacy NO está en R1-05 | kernel `:53` | sí | — | — |
| A13 | `scripts/migraciones/001_*` se mantiene **exactamente** en el boundary: forma, cero migración real | PLAN R1-05 `:1552-1555` | sí (prohibición de tocarlo en R1-05) | — | — |
| A14 | Smoke R1 end-to-end («matar el proceso tras un turno → continuar exactamente») es criterio de cierre de R1-06 | spec R1-05 `:5121-5125` | sí | — | — |
| A15 | **Backup antes de mutar storage real** | `AGENTS.md §16`; ADR-0008 D-5; kernel NK14.1 `:4628` | sí | — | — |
| A16 | Migraciones de esquema: numeración correlativa, **idempotentes**, tests obligatorios | `AGENTS.md §10`; §16 | sí | — | — |
| A17 | Modelo de fallo **S1** (monoproceso, sin tolerancia a pérdida de alimentación) | `src/dm_agent/estado/transicion.py:31-33` | sí (límite) | concurrencia multi-proceso sin ticket | — |
| A18 | `M` ausente clase B ⇒ `DELEGADO_R1_06`; R1-05 **no** la resuelve | kernel `:3508`, `:3766`; spec `:2630` | sí | — | clasificación storage §12.3 kernel |
| A19 | A dónde va el próximo esquema de `M`: capítulo ⇒ `version_schema=3` es **R2**, no R1-06 | spec §23.3 `:5205`; kernel `:52` | sí (fuera de R1-06) | — | — |

---

## 2. Distinción A/B/C/D (no heredar suposiciones)

- **A. Requisito vigente documentado.** Todo lo de §1 con `fuente` en PLAN_FASES/BACKLOG/spec/kernel.
  R1-06 es **política/ejecución sobre storage legado**, no un segundo recovery de `U`.
- **B. Deuda histórica ya resuelta por R1-05.** El recovery de `U`, el commit exactly-once, el
  bootstrap clase A, el migrador de forma `001`, la primitiva de reconciliación de evidencia propia,
  la admisión y el arranque (`nucleo/arranque.py`). **Consumidos, no recreados.**
- **C. Comentario viejo supersedido.** `docs/ARQUITECTURA.md:356` mantenía `checkpoint.json`; R1-05 lo
  **revocó** (`checkpoint.json` no existe; `M` es el único manifest, kernel K0.4 `:58-60`). Cualquier
  mención a `checkpoint.json` como artefacto es histórica.
- **D. Hipótesis no comprobada (a verificar en waves).** (i) que las 4 campañas reales sean
  efectivamente «clase B» y nomezclen campañas demostrablemente vacías; (ii) que los backups de
  R1-02 (`storage/_backups/r1-02/`) sean «restaurables»/consumibles para R1-06; (iii) forma exacta de
  la política/UX de un `M` v1 migrado (no hay hoy ningún `estado_partida.json` real, ver §4).

---

## 3. Lo que R1-06 **no** es (anti-suposición)

- **No** es un segundo coordinador. `nucleo/arranque.py` ya es el owner único de la precedencia
  (NK11.2-bis) y `estado/coordinador.py` el del protocolo `U`.
- **No** es «auto-recuperar cualquier caída»: R1-05-117 lo declara **fuera de lo prometido** y lo
  asigna aquí como **política de producto** sobre veredictos ya existentes, no como capacidad nueva.
- **No** es R2 (capítulos/`version_schema=3`), ni R9 (UX interactiva en caliente) — §4.2.
- **No** es concurrencia multi-proceso (sin ticket; S1).

---

## 4. Decisiones humanas que la autoridad deja abiertas (candidatas)

1. **Alcance de la migración v1→v2 real**: no existe ni un solo `estado_partida.json` en `storage/`
   (ver `STORAGE-MAP-R1-06.md §1`). La autoridad describe el migrador y el caso B (`M` v1 migrado)
   pero la realidad es 0 campañas con `M`. ¿Se migra sólo `meta.json` (registro de campaña) y se trata
   «M ausente clase B» como el caso real dominante? **Recomendación:** sí; la migración v1→v2 queda
   como transformación probada por fixture y se aplica si aparece un `M` v1, pero el caso real es
   registro de campaña + bootstrap/reconciliación de historia sin `M`.
2. **Política de reanudación** (qué se le dice al jugador y cuándo se le ofrece reconciliar/continuar):
   requiere decisión de producto (A9). Ver `WAVES-PROPUESTAS-R1-06.md §Decisiones`.
3. **Campaña activa legacy**: hoy `config/proyecto.json` fija `campaña_activa: campana_demo`, una
   campaña **sin `meta.json`**. La retirada del fallback (§A7) y el registro de las 4 campañas
   interactúan: ¿se registran al migrar, o se exige `--campaña` explícita? **Recomendación:** registrar
   las 4 con backup verificado y degradar `campaña_activa` a residual de un solo ciclo.
