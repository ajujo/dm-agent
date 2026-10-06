# VERIFICACIÓN W7 — FINAL (R1-06)

> **Evidencia de la wave W7 reanudada.** No commit, no stage. Base:
> `038c1860869a275517bd0b03a5f9aac41f0f2b12` (`main`; W0-W6 CLOSED + W7-F1 OWNER CORRECTION).
>
> Evidencia histórica del primer intento (BLOCKED) **preservada intacta**:
> `W7-CONTRACT.md`, `W7-FINDING-F1-M-LEGACY-ORCHESTRATION.md`, `CONFORMANCE-MATRIX-R1-06.md`,
> `VERIFICACION-W7.md`, `probes/sonda_f1_m_legacy.py` y sus salidas pre-fix.
> Matriz final: `CONFORMANCE-MATRIX-R1-06-FINAL.md`. Reanudación: `W7-RESTART.md`.
>
> Autoridad: PLAN R1-06 §5.7/§7.1/§8-W2/W3/W5/W7/§9; AUTORIDAD A3/A4; ADJUDICACION; LEGACY-MATRIX;
> TEST-GAP (G1-G13); W7-CONTRACT; cierres Sol W0-W6 + W7-F1.

---

## 0 — Preflight

```
git rev-parse HEAD        -> 038c1860869a275517bd0b03a5f9aac41f0f2b12   ✔
git branch --show-current -> main                                        ✔
git diff --cached --stat  -> (vacío)                                     ✔ 0 staged
tracked                   -> clean
```

## 1 — Smoke de la corrección W7-F1 (nueva base)

| propiedad | resultado |
|---|---|
| E-MLEG (`M` v1 → v2 por CLI) | **PASS** |
| E-M5 (hard-kill en publicación W3 → resume exactly-once) | **PASS** |
| G3 (primitive + integración) | **CLOSED** |
| L4 fresh/adopted/resume | **M v2 alcanzable** |
| L5 (`M` v2 null) | **YA_ACTUAL, 0 rewrite** |
| L3 | **0 fabricación de `M`** |
| CURRENT (`M` v2 válido) | **0 rewrite / 0 W3 calls** |

Sonda post-fix reproducida independientemente (`.scratch/r1-06-impl/w7/probes/sonda_f1_m_legacy.py`):
`caso1 L4-sin-meta rc=0 M.version=2`; `caso2 L4-con-meta rc=0 M.version=2`;
`caso3 resume-L4 rc=0 M.version=2`; `caso4 primitivo-W3 PUBLICADO M.version=2`.

## 2 — Matriz final

G1-G13, E2E §8-W7 (18 filas), auditoría real, L0-L9 y DoD Q1-Q8 en
`CONFORMANCE-MATRIX-R1-06-FINAL.md`. Resumen: **13/13 G PASS · 18/18 E2E PASS · 0 BLOCKED**.

## 3 — Real storage (read-only)

Fingerprint `76a286bffde94eb45fd22ff37a449d30ad1b13fea8032370a6260c21144e5781`
**before == after**; 49 ficheros; 0 `meta`/`M`/selector/journal/`U`. Las 4 campañas son **L3**
con **13 campos bloqueantes UNKNOWN**. `enumerar_legacy` = las 4. **UNTOUCHED.**

### 3.1 Real-copy L3 (no muta el source real)

Copia de `campana_demo` a `tmp` → `migrar-storage --campaña campana_demo`:
`rc=0`, `meta.json` adoptado, **`M` no creado**, `eventos.jsonl` byte-idéntico, arranque
`ErrorArranque` fail-closed accionable. Source real intacto. Demuestra **W7-A1=B**.

## 4 — Migrate→startup y crash→resume

- **migrate→startup (L3)**: post-migración `arrancar` ⇒ `ErrorArranque`
  («adjudicación fina de W5; M ausente»): fail-closed accionable, 0 mutación.
- **migrate→startup (L4)**: `admitir_unidad`/`reconciliar_arranque` ⇒ `RECOVERY_REQUIRED`;
  `arrancar` ⇒ `ErrorArranque`; bytes de `M` estables.
- **crash→resume (E-M5)**: kill justo antes del writer W3 ⇒ `M` v1 completo + journal
  `RECONCILIANDO`; resume ⇒ v2 exactly-once, journal `DONE`, segunda pasada estable.
- **ciso abrupto R1-05**: 33 tests (commit_crash 11 + e2e_crash_matrix 22) verdes; last committed
  checkpoint, sin efectos duplicados/perdidos.

## 5 — Exactly-once | isolation | fallbacks

- `effect_seq`/eventos/fronteras/sesión/estado: matrices W5 + R1-05 verdes.
- Aislamiento: migrar A no toca B (current) ni C (L3); `--todas` no toca current/corrupt.
- FB-1 (`Sesion.ultima`) y FB-2 (`campaña_activa`): **retirados como autoridades** (0 callers
  runtime; G6/G7). Precedencia runtime `--campaña > selector > ERROR`.

## 6 — Sensitivities (copia aislada `/tmp/w7sens`, repo intacto)

| id | mutación | resultado real |
|---|---|---|
| **S-F1** | restaurar predicado imposible (`estado is not ABSENT → return`) | **7 RED** |
| **current rewrite** | conducir `L1` a W3 | **1 RED** |
| **L3 fabrication** | `UNKNOWN` en `CLASES_PUBLICABLES` | **2 RED** |
| **pending-U bypass** | neutralizar `_exigir_sin_u_pendiente` | **3 RED** |

Inherited (validadas en sus cierres, guard-site referenciado): S-FB1/S-FB2 (W6 Sol review),
CW2/published-invalid (W5 Sol closure), physical-ahead replay (W5 focal). Copias eliminadas;
0 mutaciones residuales.

## 7 — Test quality

Sin `skip`/`xfail`/`raises(Exception)` nuevos; los tests entran por el camino real
(`cli.main`/`migrar_campaña_legacy`/`arranque.arrancar`), no por estado fabricado. Snapshot de
storage real intacto.

## 8 — Gates (reales, árbol final)

| gate | resultado |
|---|---|
| W0 `test_backup_r1_06.py` | **23** |
| W1 `test_migracion_deteccion_r1_06.py` | **38** |
| W2 `test_migracion_r1_06.py` | **50** |
| W3 `test_migracion_transforms_r1_06.py` | **44** |
| W4 `test_arranque_reconciliacion_r1_06.py` | **21** |
| W5 `test_migracion_interrumpida_r1_06.py` | **72** |
| W6 `test_retiro_fallbacks_r1_06.py` | **17** |
| **W7 `test_conformance_r1_06.py` + `test_e2e_r1_06.py`** | **35** |
| R1-05 conformance `test_conformance_r1_05.py` | **128** |
| R1-05 crash `test_commit_crash.py` + `test_e2e_crash_matrix.py` | **33** |
| guards `test_auditoria_guards_r1_05.py` + `test_auditoria_rutas_mutacion.py` | **95** |
| **full `pytest -q`** | **3632 passed** |

Quality: `ruff check src tests scripts` All checks passed; `ruff format --check` 319 files
formatted; `mypy src/dm_agent` Success (97 files); `check_perfil` ✓; `check_linea_base` ✓.

## 9 — Diff W7

```
?? tests/test_conformance_r1_06.py    (nuevo, conformance G1-G13)
?? tests/test_e2e_r1_06.py            (nuevo, E2E producto)
?? .scratch/r1-06-impl/w7/W7-RESTART.md
?? .scratch/r1-06-impl/w7/CONFORMANCE-MATRIX-R1-06-FINAL.md
?? .scratch/r1-06-impl/w7/VERIFICACION-W7-FINAL.md
PRODUCT CHANGES W7: 0
```

## 10 — LOW accounting (único, sin doble conteo)

**W7-F1 propio (1):**
- **W7-L1** — `test_w2b_enumerar_legacy_incluye_l3_l4_l5` sobre-declara L5 (sólo testea L3/L4);
  la enumeración de L5 funciona (verificada); el test no la lockea. No bloqueante.

**Heredados de W7-F1 closure (2, mapean a W3 — no son nuevos):**
- **W7-L2 = W3 scope** — L5 no reconcilia fronteras (esperado por `W3-I1=A`; no es defecto).
- **W7-L3 = W3-L2** — `OSError` de `fsync_dir` se propaga (residuo W3 M-2).

**W5 (2):**
- **W5-F4** (LOW TRACKED) — `_adj_tras_backup`/`_adopcion_completa` no exigen backup VALID con
  `meta` current (roll-forward bookkeeping).
- **W5-inconsistencia** — `BACKUP_VERIFICADO` + `meta` ausente + backup ausente ⇒ `RESUMABLE`
  pero resume falla cerrado (lado seguro).

**W6 (4):** guard AST nominal; input migratorio `campaña_activa_legacy` no cableado; docstrings
de test citan vía retirada; ramas defensivas inalcanzables en `continuar_ultima`.

**W3 (2):** `diagnostico.corrupto` inyectable (sin bypass de publicación); `fsync_dir` `OSError`
(=`W7-L3`, no se re-cuenta).

`W7-L2`+`W7-L3` son residuos heredados: el total **único** es **1 (W7) + 2 (W5) + 4 (W6) +
2 (W3)** = 9 LOW, 0 Critical, 0 Moderate.
