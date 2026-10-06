# PLAN-VERIFICATION-R2 — checklist de validación del PLAN (corregido)

> Para la review de cierre Sol. Base `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`.
> Estado: **CORRECTED** tras `.scratch/r2-plan/VERIFICACION-SOL-PLAN-R2.md` (0C/3M/13L).
> Cierres: `.scratch/r2-plan/PLAN-CORRECTION-R2.md`.

---

## 0. Estado de los findings

| finding | severidad | estado |
|---|---|---|
| M1 W6 consistencia/recovery/legacy | Moderate | **CLOSED BY PLAN** (contrato M1.1–M1.14) |
| M2 8 escenas enriquecidas | Moderate | **CLOSED BY PLAN** (R2-A5=A, equivalencia estricta) |
| M3 retirada de tests | Moderate | **CLOSED BY PLAN** (`TEST-RETIREMENT-MAP-R2.md`, 112 defs) |
| **M2/M3-01** equivalencia no representable + property accounting | Moderate | **CLOSED BY PLAN #2** (§4.7 proyección/alias; `PROPERTY-EQUIVALENCE-MAP-R2.md`, P_before==P_after=45) |
| LOW-1…LOW-13 | Low | **dispositioned** (ver `PLAN-CORRECTION-R2.md`) |
| LOW-A (48/42 vs 44/46), LOW-B (18 vs 20; filas 80/84), LOW-C (L4 v1) | Low | **FIXED** (`PLAN-CORRECTION2-R2.md`) |

---

## 1. Coherencia con H1 (FROZEN)

- [x] Fuente canónica = modelo estructurado.
- [x] Sin parser MD→modelo ni round-trip.
- [x] Render unidireccional y determinista.
- [x] El `.md` no entra al prompt (guarda LOW-4).

## 2. Contratos existentes

- [x] `Aventura` no recibe campos de guión.
- [x] Escritor nuevo usa `escribir_*_por_texto` + atómico.
- [x] Vocabulario de auditoría cubre el escritor (G20).
- [x] `escena.transicionar` preserva subop `APPEND_BACKED`, `escena_destino_normalizada`,
      `tags[1]` y `M.escena_actual`.
- [x] Sin segundo owner de ningún dato.

## 3. R1-05 / R1-06

- [x] Localizada la reserva v3 (kernel `:54`, spec §5.2/§23.3) y decidida A.
- [x] Invariante `I-M1` escena↔capítulo (M1.1).
- [x] Mismo efecto APPLIED para escena y capítulo (M1.2).
- [x] Atomicidad en el COMMIT único (M1.3).
- [x] Crash matrix A/B/C/D (M1.4).
- [x] Divergencia fail-closed (M1.5); vacío UNKNOWN (M1.6).
- [x] Migrador 002 idempotente, deriva solo inequívoco, backup (M1.7).
- [x] Cadena 001→002 unívoca (M1.8).
- [x] L3/L4/L5 preservan disposición R1-06 (M1.9–M1.11).
- [x] Solo current recibe capítulo sin perder garantías (M1.12).
- [x] Suite R1-05 (conformance, crash, recovery) verde + review Sol (M1.14).

## 4. Script vs runtime

- [x] Cada campo clasificado script o runtime.
- [x] Ningún campo script mutable por runtime.
- [x] Runtime de escena (puertas/objetos/descubrimiento) fuera de R2 (R6).

## 5. IDs y referencias

- [x] Toda referencia durable por ID.
- [x] Tests de dangling, wrong scope, duplicate, cross-adventure, ciclos.
- [x] Escenas conservan slugs; binding a `Aventura` (LOW-11).

## 6. Validadores

- [x] Puros, deterministas, error tipado, sin mutación.
- [x] Referencias, alcance, timeline, conexiones, requisitos imposibles.
- [x] `CONDICION` con semántica determinista y validador (LOW-12).

## 7. Anti-spoiler

- [x] Un único boundary antes de construir mensajes.
- [x] Matriz AS-1…AS-10 + superficie narrativa (LOW-5).
- [x] Denominador declarado (4 superficies) (LOW-2).
- [x] Guarda de `GuionAventura` crudo (LOW-3).
- [x] Guarda de `guion.md` (LOW-4).
- [x] No depende de «el LLM no mencionará spoilers».

## 8. Migración de las 8 escenas

- [x] R2-A5 = A; equivalencia estricta.
- [x] Formalización documentada (incl. `obj:llave`).
- [x] No se inventan hechos; capacidades nuevas en fixtures B separadas.
- [x] `riesgos`/`opciones_sugeridas`/`efectos_de_entrada` representados en `Escena`; iluminación
      `None` = NOT SPECIFIED; `aliases_destino` global (§4.7).
- [x] Proyección de compatibilidad exacta (`datos["escena"]`) §4.7.1; rotación md5 preservada.
- [x] `estado="activa"` es proyección derivada, no campo canónico.
- [x] `PROPERTY-EQUIVALENCE-MAP-R2.md`: P_before = P_after = 45; 0 pérdida inexplicada.
- [x] `ESCENAS` se retira con guarda sensible (LOW-7); oráculo test-only A-oracle.

## 9. Waves

- [x] 8 waves coherentes (W0–W7).
- [x] Cada wave: objective, preconditions, files, tests, invariants, negative tests, gate,
      expected output, owner.
- [x] Orden por dependencia real.
- [x] W4/W5/W6 con review gate dedicado.
- [x] Ninguna wave commitea roja salvo guarda que viaja con su verde.

## 10. Gaps y riesgos

- [x] G1–G20 mapeados; ninguno en «later».
- [x] 14 riesgos con mitigación y owner (actualizados: +R-13 salida legacy, +R-14 alias).
- [x] M3: mapa test-por-test (112 defs) **y** mapa de propiedades (45), 0 pérdida inexplicada.

## 11. Gates de cierre

- [x] `pytest` verde, `ruff`, `mypy`, `check_linea_base` sin re-anclar, `check_perfil`,
      `make check`.
- [x] Documentación/ADR (W7).
- [x] W7 conformance only (LOW-6).

---

## 12. Adjudicaciones (resueltas)

1. `M` v3: **AUTHORIZED (A)** + contrato M1.
2. `ContextoDM`/`ContextoJugador`: contrato §10 (secretos de escena actual sí; futuro no).
3. Sin writer productivo de guion en R2: **conforme** (R2-A4).
4. Sin runtime mutable de escena en R2: **conforme** (R6).
