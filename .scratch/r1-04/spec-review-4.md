# spec-review ronda 4 — CHANGES REQUIRED (0 BLOCKING + 7 NON-BLOCKING)

G-6 residual: §1.8 :851-865 → :853-865.
G-7 residual: literal en gestor.py:496-498; §5.3/C-13 a subcadena.
H-1: §9 numeraba I-1..I-8 como serie de R1-01 y no casaba. → ids reales.
H-2: negro 3 con rama vacua en AUTORIZADOS_A_ESCRIBIR. → solo ESCRITORES_ESTADO_DE_CAMPAÑA.
H-3: tests que escriben el artefacto debían aislar storage. → §17 storage_dir temporal.
H-4: §5.1 ofrecía list[tuple[Path,str]]. → descartado.
H-5: citas con guillemets. → subcadenas.
