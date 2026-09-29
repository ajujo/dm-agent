# ADJUDICACIÓN ARQUITECTÓNICA — F-08: MULTI-BATCH DURABLE EN UNA `U NORMAL`

> Repair autorizado. HEAD `9c68eee909dadd4765f325e657ff3f1604eadb29`. Sin commit.
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md`; PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`; review Sol
> `.scratch/r1-05-impl/w9/VERIFICACION-SOL-MAIN-LOOP-ROUTING-REVIEW-W9.md` (F-08).

## 1. Contradicción exacta

- **Kernel §NK1.4 (línea 342):** `tool_batch: LLMToolBatch | None`, **inmutable**,
  «receta durable de **UNA** respuesta del LLM con `tool_calls`».
- **Kernel §NK12.2 f-quater (4166-4177):** `tool_batch` es `null` **o un** `LLMToolBatch`;
  `tool_plans` referencia invocaciones «**del** `tool_batch`».
- **Kernel §NK3-ter (1376):** `NORMAL: PREPARANDO → PRODUCIENDO → [EN_ESPERA_DE_TOOL →
  (TOOL_PLAN) → PRODUCIENDO]* → COMPLETA` (ciclo **repetible**).
- **Kernel §NK8.4 (2535):** «bucle del modelo … fase `PRODUCIENDO ↔ EN_ESPERA_DE_TOOL`».

El esquema admite **un** batch; la máquina de estados describe **varios** ciclos de tool
round dentro de una sola `U NORMAL` que sólo cierra con `S.assistant` (`turno+1`).

## 2. Opciones

- **A.** una `U NORMAL` = una respuesta LLM con batch; el siguiente round abre otra `U`.
  Inviable: cada `NORMAL` hace `turno+1` (NK1.10/NK3), un `NORMAL` intermedio no tiene
  `S.assistant` (`COMPLETA` sin assistant ⇒ `INVALID`, NK12.2 e-ter), y NK3 prohíbe
  unidades anidadas / abrir unidad fuera de un punto de entrada externo.
- **B.** una `U NORMAL` abarca todo el turno conversacional hasta `S.assistant`; **0..N**
  respuestas LLM con `tool_calls`; cada respuesta = **1** `LLMToolBatch` durable.
- **C.** otra regla explícita: **no existe** en el kernel.

## 3. Decisión (B)

**Una `U NORMAL` abarca TODO el turno conversacional hasta el assistant final; puede
contener 0..N respuestas LLM con `tool_calls`; cada respuesta con `tool_calls` produce
exactamente 1 `LLMToolBatch` durable.** El modelo durable pasa de `tool_batch` singular a
`tool_batches: list[LLMToolBatch]` **append-only**.

Propiedades preservadas:

- **turno único:** un solo `NORMAL`, un solo `turno+1` (NK1.10).
- **assistant final obligatorio:** `COMPLETA` sigue exigiendo `S.assistant` (NK3-bis,
  NK12.2 e-ter); un batch completo ≠ unidad completa.
- **no nested units:** los rounds viven dentro de la misma `U`/tx; no se abre otra unidad
  (NK3).
- **state machine NK3-ter:** `PRODUCIENDO ↔ EN_ESPERA_DE_TOOL` con `*` queda representable.
- **identidad NK4.7-ter:** intacta — `batch_id = uuid5(NAMESPACE_R1_05,
  f"{campaña_id}:{turno_tx_id}:batch:{response_identity}")`,
  `invocation_id = uuid5(NAMESPACE_R1_05, f"{turno_tx_id}:{batch_id}:{ordinal}")`. Ordinal
  **local por batch**; `effect_seq` **global** por `U`. Sin `uuid4`/reloj/contador de batch
  persistido: el orden de batches es la posición en la lista.

## 4. Consecuencia de implementación

Ver `VERIFICACION-F08-MULTI-BATCH.md`.
