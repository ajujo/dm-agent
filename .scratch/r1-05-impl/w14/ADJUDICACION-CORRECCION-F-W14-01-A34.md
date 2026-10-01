# ADJUDICACIÓN — CORRECCIÓN F-W14-01 / A34 (R1-05 W14)

> Rol: corrección dirigida post review ROJO. Read-only sobre producto/kernel. Sin commit.
> HEAD `8700ce588e50ba91bec60d9608ece119c34c9b0f` (0 staged).
> Autoridad normativa: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md`
> (NK15 A34 `:4709`; NK7.2 reglas 2 y 5 `:2162-2171`; R1-05-K1.10 `:1001-1017`).
> Finding origen: `.scratch/r1-05-impl/w14/VERIFICACION-SOL-W14-FINAL-CLOSURE.md` §25 F-W14-01
> (review ROJO preservado, NO editado).

## 0. Preflight

```
git rev-parse HEAD        → 8700ce588e50ba91bec60d9608ece119c34c9b0f  ✓
git diff --cached --stat  → (vacío)                                   ✓ 0 staged
git diff --stat -- src/   → (vacío)                                   ✓ 0 producto
git diff --check          → limpio
kernel 2026-09-22         → sin diff W14                              ✓
```

## 1. Finding

- **ID:** F-W14-01 (MODERATE, TRACEABILITY / SEMANTIC TEST GAP).
- **Criterio:** A34 — «contexto reconstruido con campos existentes: **una escena `APPLIED` aparece en
  el contexto**».
- **Claim previo:** A34 declarado `COVERED` en `tests/test_conformance_r1_05.py`, §11.1 del PLAN y
  `TRACEABILITY-R1-05.md`, mapeado a `test_dominio_apply_fisico_una_vez` y
  `test_incluye_personaje_id_real_del_combate_activo`.
- **Defecto:** ninguno de esos dos tests construye contexto ni asierta una escena `APPLIED`; el
  oráculo de conformidad sólo comprueba **existencia de nodeids**, por lo que el mapeo incorrecto no
  se detectaba. A1-A63 quedaba en 62/63 reproducibles.

## 2. Root cause

`nodeid exists` ≠ `semantic coverage`. El módulo de conformidad valida la forma de la matriz
(A1-A63 exactos + nodeid existente + sin duplicados), no que el test referenciado pruebe la
propiedad. Al no existir test semántico de A34, el mapeo cayó sobre dos tests adyacentes pero
incorrectos.

## 3. Recon productivo (paths reales)

| paso | path / símbolo |
|---|---|
| La escena se sella (INTENT) | `coordinador.publicar_invocacion_planificada` → `construir_efecto_n(entrada, ...)` (subop `n.registrar`, `APPEND_BACKED` sobre `N`) |
| Destino estructurado | `EntradaNarrativa.tags[1] == normalizar_destino(destino)` (R1-05-K1.10); verificado en probe: `tags[1] == "cripta_a34"` |
| Se marca `APPLIED` | `coordinador.ejecutar_invocacion` → `construir_snapshot_aplicado` (`fronteras.py:273`) |
| Ventana de `N` | bytes físicos de `campañas/<c>/narrativa/entradas.jsonl`; `PruebaAppendReplayable.bytes_canonicos_hex` |
| Contexto consumible real | `nucleo/agente.py::AgenteDM._messages_base` → `memoria/contexto.py::ConstructorContextoMemoria.construir_bloque_memoria` (lee `N` vía `GestorMemoriaNarrativa.listar_entradas`) |

**Hecho empírico (probe, repo intacto):** tras un turno `NORMAL` durable con `escena.transicionar`,
el bloque de memoria del turno siguiente contiene `Cripta A34`; con el efecto en `INTENT`, no.
`M.escena_actual` no se materializa (el camino durable no setea
`EfectoPersistido.escena_destino_normalizada`), pero el destino sí queda en `tags[1]` de la entrada y
su ventana de `N` es la que aparece en el contexto. Ver §7 residual.

## 4. Test añadido (propietario natural del turno NORMAL)

`tests/test_bucle_normal_unit.py`:

1. **`test_a34_escena_aplicada_aparece_en_contexto`** (positivo + causalidad).
   `TurnoDurable.ejecutar_normal` con la tool `escena.transicionar` y el planner reales; el cliente
   LLM falso **captura los `messages` reales** enviados al modelo. Asierta:
   - el destino `Cripta A34` **no** está en el primer envío del turno 1 (escena aún no aplicada);
   - **sí** está en el primer envío del turno 2 (ventana de `N` de la escena `APPLIED`);
   - `N` contiene `transicion_escena` y `cripta_a34` (destino sellado).

2. **`test_a34_escena_intent_only_no_aparece_en_contexto`** (negativo §6, `INTENT` vs `APPLIED`).
   Mismo disco, misma subop, mismo destino sellado (`plan.entradas_n[0].tags[1] == "cripta_a34"`):
   - con el efecto `INTENT`, `construir_bloque_memoria(CAMPAÑA)` **no** contiene `Cripta A34`;
   - tras `co.ejecutar_invocacion(inv)` (`APPLIED`), el contexto **sí** la contiene.

Ningún test usa un modelo paralelo ni replica el algoritmo: el `expected` es un valor conocido por
el setup (`cripta_a34`); el `actual` lo produce el camino productivo (turno durable / coordinador +
constructor de contexto).

## 5. Resultados

```
tests/test_bucle_normal_unit.py -q                       → 7 passed
  test_a34_escena_aplicada_aparece_en_contexto           → passed
  test_a34_escena_intent_only_no_aparece_en_contexto     → passed
tests/test_conformance_r1_05.py -q                       → 128 passed (A34 apunta a los dos nuevos)
pytest -q                                                → 3344 passed (baseline 3342 + 2)
ruff check src tests scripts                             → All checks passed!
ruff format --check src tests scripts                    → 299 files already formatted
mypy src/dm_agent                                        → Success: no issues found in 90 source files
python scripts/check_linea_base.py                       → ✓ (sin re-anclar)
python scripts/check_perfil.py                           → ✓
```

## 6. Sensibilidad load-bearing (copia aislada `/tmp/a34s`, repo intacto)

Baseline aislado (sin mutar): 130 passed (2 nuevos + 128 conformidad).

| mutación mínima | test | resultado |
|---|---|---|
| A: `memoria/contexto.py` excluye entradas `transicion_escena` de `recientes` | `test_a34_escena_aplicada_aparece_en_contexto` | **RED** |
| B: `coordinador.publicar_invocacion_planificada` apenda `N` físicamente al publicar el `INTENT` | `test_a34_escena_intent_only_no_aparece_en_contexto` | **RED** |

Restauración verificada por `sha256` (`contexto.py`, `coordinador.py` idénticos al repo).
`git diff --stat -- src/` vacío tras las sondas.

## 7. A34 traceability

- `tests/test_conformance_r1_05.py` `CONFORMIDAD["A34"]` → los dos nodeids nuevos.
- `TRACEABILITY-R1-05.md` fila A34 → writer/reader/recovery/tests/commit actualizados (`COVERED`).
- PLAN §11.1 fila A34 → referencia de tests actualizada (definición de A34 **sin cambios**).
- `VERIFICACION-W14-CONFORMIDAD-FINAL.md` §8 → corrección documentada sin borrar el estado previo.

## 8. Boundaries del diff

- `git diff -- src/` → **vacío** (0 producto).
- kernel `2026-09-22-*` → **sin diff** (autoridad intacta).
- `docs/ARQUITECTURA.md` → **sin cambios** por este fix.
- R1-06 → **intacto** (sin migración ni repair productivo).
- Review ROJO `VERIFICACION-SOL-W14-FINAL-CLOSURE.md` → **intacto** (histórico).
- Diff esperado total: tests (2 ficheros) + evidencia W14 + referencia A34 en PLAN.

## 9. Residual (no bloquea F-W14-01, no se corrige aquí)

El destino estructurado `EfectoPersistido.escena_destino_normalizada` (y `escena_target` positivo →
`M.escena_actual`) no lo materializa el camino durable de R1-05: la subop se llama `n.registrar` y
`escena_destino_normalizada` queda `None`; el destino sí está sellado en `EntradaNarrativa.tags[1]`
(R1-05-K1.10) y su ventana de `N` es la que entra en el contexto. A34 (la escena `APPLIED` aparece en
el contexto) queda demostrado. Cualquier alineación de `escena_target`/`M.escena_actual` tocaría
producto y queda fuera del mandato de esta corrección (W14 no cambia producto; el review final no lo
listó como finding).

## 10. Veredicto

```
R1-05 W14 — F-W14-01 / A34 CORREGIDO Y VERDE
F-W14-01 CLOSED
A34 SEMÁNTICAMENTE COVERED (positivo + negativo INTENT/APPLIED)
ORACLE SEMÁNTICO (messages/contexto reales, no existencia de nodeid)
TEST LOAD-BEARING (2 mutaciones ⇒ RED)
A1-A63 = 63/63 COVERED
0 src change · 0 kernel change · 0 goalpost shift
R1-06 intacto · waves previas intactas
NO commit
```

**PENDIENTE DE SOL MICRO-CLOSURE FINAL.**
