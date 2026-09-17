# R1-04 — evidencia del proceso de SPEC

Ticket: R1-04 "selector persistente de campaña". Fase: SPEC. NO PLAN, NO código.

- SPEC: `doc/specs/2026-09-17-r1-04-selector-persistente-campana.md` (v11, CERRADA).
- `spec-review-{1..10}.md`: veredictos literales de cada ronda del `spec-reviewer` independiente.
- `SPEC-v7-backup.md`: copia de la v7 aprobada (usada por la ronda 10 para verificar el núcleo).

## Resumen de rondas

| ronda | veredicto | BLOCKING | notas |
|---|---|---|---|
| 1 | CHANGES REQUIRED | 3 (F1-F3) | +7 non-blocking (F4-F10) |
| 2 | CHANGES REQUIRED | 0 | 8 CLOSED, F7/F8 PARTIAL, N1-N8 |
| 3 | CHANGES REQUIRED | 0 | 7 |
| 4 | CHANGES REQUIRED | 0 | 7 |
| 5 | CHANGES REQUIRED | 0 | 7 |
| 6 | CHANGES REQUIRED | 0 | 4 |
| **7** | **APPROVED FOR PLANNING** | **0** | diseño aprobado |
| 8 | CHANGES REQUIRED | 0 | 12 (cola de A-1..A-8) |
| 9 | CHANGES REQUIRED | 0 | 9 (cola de la 8) |
| **10** | **APPROVED FOR PLANNING** | **0** | **CERRADA** |

## Decisiones de autor A-1..A-8 (v8..v11)

A-1 ruta ASCII `storage/seleccion_campana.json` (campo `campaña_id`).
A-2 resolver: contrato fijo, ubicación a PLAN, sin superficie pública accidental.
A-3 solo `--campaña`, sin alias `--campana`.
A-4 `--continuar` con campaña distinta ⇒ error temprano; vínculo sesión↔campaña (D-13).
A-5 aviso legacy siempre por stderr (D-14).
A-6 `--campaña` NO acepta legacy; única excepción = fallback campaña_activa.
A-7/A-8 G-S protege cinco propiedades explícitas.
