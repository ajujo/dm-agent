# R3-RESIDUAL-LOWS — Hallazgos LOW supervivientes (W0–W8)

- **Base:** `6e19ccdba4da6c7adcee80e54db62c8433e3a707`.
- **Política W9:** no se arregla ningún LOW de producto. Los artefactos de revisión
  históricos se conservan. Se listan para trazabilidad; ninguno es Critical/Moderate.

| ID | Origen | Descripción | Por qué no bloquea | Owner futuro |
|---|---|---|---|---|
| **L1** | W8 (F1) | La proyección omitía inicialmente `procedencia`/`xp`/`condiciones`/`notas` del render Markdown (superficie de campos). | El `.md` es derivado; los campos canónicos viven en la `Ficha`. El renderer se aprobó con su superficie. | W10/limpieza documental si se decide ampliar la superficie |
| **L2** | W8 (F1) | `detectar_ficha_md_divergente` devuelve `bool` (no un enum con `AUSENTE`/`CORRUPTO`/`DIVERGENTE`). | Contrato W8 congelado; suficiente para reparar. | Backlog de ergonomía |
| **LOW-1** | W8 closure absoluto | El informe F3 decía `CREATE LIVE RETRY: N/A`; en realidad `personaje.crear` **sí** es alcanzable por el camino durable y está cubierto (verificado en W9). | El **producto** está correcto; era una imprecisión de evidencia. | Corregida de facto en `VERIFICACION-W9`; no se reescribe el histórico |
| **LOW-2** | W8 closure absoluto | `test_f3_live_commit_recovery_repara_proyeccion_md` nombra “recovery” pero ejercita el camino durable limpio (la inyección en `si.transiciones` no llega al coordinador). | El producto cubre ambos caminos; el test protege la causa raíz real. | Backlog de naming |

## LOW de W9

| ID | Descripción | Por qué no bloquea |
|---|---|---|
| **W9-L1** | El objetivo “5–10 minutos” de R3-02 no tiene benchmark de reloj mecánico en el plan. | El plan lo define como objetivo de interacción/walkthrough; se documenta la conformidad por pasos, sin inventar un cronómetro. |

**No hay LOW de producto que requiera acción en W9.** El cierre R3 no queda condicionado por
estos hallazgos.
