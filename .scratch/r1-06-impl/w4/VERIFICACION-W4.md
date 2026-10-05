# VERIFICACIÓN W4 — Reconciliación legacy clase B + integración de arranque (R1-06)

> Evidencia de implementación **corregida** (ronda W4-A1-M1). **No commit, no stage.**
> Producto: `nucleo/arranque.py` + `nucleo/bucle.py`. Test focal:
> `tests/test_arranque_reconciliacion_r1_06.py`.
> Base: `c79b30fe25cef76de6f0b8843580a681f16734ba` (`main`, R1-06 W3 CLOSED).
> Corrección y adjudicación: `CORRECCION-W4-A1-M1.md`. Review Sol: `VERIFICACION-SOL-W4.md`
> (**no se edita**).

---

## 1. Base y estado

```
git rev-parse HEAD        -> c79b30fe25cef76de6f0b8843580a681f16734ba   (sin cambios)
git branch --show-current -> main
git diff --cached --stat  -> (vacío)  0 staged
```

W0/W1/W2/W3 cerrados y verdes. R1-05 FROZEN. W5-W7 no implementadas.

## 2. Adjudicación W4-A1 (frozen) — resumen

`W4-A1 = A`. Se separan dos operaciones que el pass-through confundía:

- **TARGET RESOLUTION** (R1-04): `--campaña` > selector S1 > `campaña_activa` legacy (FB-2). W6 es el
  owner de su retirada; W4 **no** la toca.
- **STORAGE ADMISSION** (W4): una vez resuelto el target, si la reconciliación devuelve
  `MIGRATION_REQUIRED` (clase B/L3 sin load-bearing evidence) el target **no entra en gameplay**.
  Sólo `READY` continúa.

## 3. Startup call graph (implementado)

```
cli.main
 └─ SesionInteractiva.__init__
     ├─ resolver_campaña (R1-04: explícita > persistida > campaña_activa)   # FB-2 intacto
     ├─ _arranque_normativo (constructor; antes de Sesion.crear)
     │   ├─ _reparar_arranque (R0-03)
     │   ├─ admitir_unidad (read-only)
     │   │   ├─ BOOTSTRAP_REQUERIDO → bootstrap (intacto)
     │   │   ├─ RECUPERAR           → recovery R1-05 (intacto)
     │   │   ├─ ADMITIDO            → READY
     │   │   ├─ RECOVERY_REQUIRED ─┐
     │   │   └─ DELEGADO_R1_06    ─┴─► reconciliar_arranque (W4, read-only)
     │   │                              ├─ U física primero (D6)   → RECOVERY_REQUIRED
     │   │                              ├─ corrupto                → CORRUPT
     │   │                              ├─ interrupted/mixed      → DELEGATE_W5
     │   │                              ├─ unknown                → UNDECIDABLE
     │   │                              ├─ L3/clase B             → MIGRATION_REQUIRED
     │   │                              ├─ L4/L5                  → MIGRATION/RECOVERY
     │   │                              └─ otro                   → RECOVERY_REQUIRED
     │   └─ sólo READY continúa; el resto ⇒ ErrorResolucionCampaña (fatal, cero REPL)
     └─ self.sesion = None
```

**Regla load-bearing:** ninguna de `Sesion.crear`, `nueva_sesion`, `continuar_ultima`, tool ni write
de gameplay ocurre antes de `READY`. `MIGRATION_REQUIRED` **no** es un estado de éxito (corrección
W4-A1-M1): es fatal accionable.

## 4. Resolución del target (preservada)

Preservada sin cambios (R1-04): `--campaña` explícita > selección persistida (S1) > `campaña_activa`
legacy > `"ninguna"`→error. Sin `mtime`, sin `Sesion.ultima`, sin orden de directorio. `--campaña`
inválida ⇒ error, sin fallback. W4 no publica selector ni retira fallbacks (owner W6).

## 5. Integración del clasificador W1 + W3

`reconciliar_arranque` (arranque.py) llama **una sola vez** a `diagnosticar_storage` (W1) y consume la
adjudicación **pura** de W3 (`extraer_evidencia`/`adjudicar_campos`/`campos_bloqueantes`) sin
publicar. No duplica taxonomía ni reglas 15/15. No auto-invoca la adopción W2 (el surface es el entry
point administrativo `migrar-storage`).

## 6. Máquina de estados de reconciliación

`EstadoReconciliacion`: `READY`, `MIGRATION_REQUIRED`, `RECOVERY_REQUIRED`, `UNDECIDABLE`, `CORRUPT`,
`DELEGATE_W5`. `ResultadoReconciliacion` conserva `motivo`, `admision` final, `diagnostico` (W1),
`outcome_transformacion`, `campos_bloqueantes`, `mutado` (siempre `False`). Nunca `bool`.

**Semántica (W4-A1=A):** `MIGRATION_REQUIRED` = **NO ADMISSION** hasta la migración/recovery
administrativa con backup verificado.

## 7. Precedencia de errores

`U` física (D6) → `corrupto` (CORRUPT) → `interrupted|mixed` (DELEGATE_W5) → `DELEGADO_R1_06`
(MIGRATION_REQUIRED) → `unknown` (UNDECIDABLE) → `L4/L5` → `RECOVERY_REQUIRED` (R1-05). El error de
resolución de campaña (R1-04) precede a cualquier gate.

## 8. Precedencia de `U`

`reconciliar_arranque` revalida `ruta_u(raiz, campaña_id)` **primero** (`exists() or is_symlink()`).
Si hay `U`, devuelve `RECOVERY_REQUIRED` sin mirar W1/W3 y sin mutar. W3 (si se invocara) también
revalida físicamente. No se migra por debajo de `U`. (Preserva W3 M-1.)

## 9. Composición W1 + W2(precondición) + W3

W1 clasifica; W3 decide si hay `M` publicable; W2 (meta) es precondición de W3 y **entry point** de la
acción. W4 **no** auto-invoca W2. No se publica `M` antes de identity/meta; W4 no publica selector.

## 10. ¿W4 muta?

**No.** `reconciliar_arranque` es read-only en todas las clases (decide, no aplica). R1-05
§22.1/§16.5 prohíbe la reconciliación automática en arranque; el PLAN §7.2 la permite sólo si D2 se
cumple, y ninguna forma legacy alcanzable produce un `M` current. **0 writes**; la migración es
administrativa.

## 11. Backup

W4 no muta ⇒ no crea backup. Si se autorizara una mutación, reutilizaría W0 `crear_backup` VERIFIED
vía W2/W3. W4 nunca es writer físico.

## 12. Validación post-reconciliación

No hay mutación, por lo que no hay revalidación física que hacer. Si se autorizara una publicación,
habría que re-admitir con `admitir_unidad` y sólo `ADMITIDO` sería `READY`.

## 13. Gateamiento de arranque (corregido)

- `CURRENT` (`ADMITIDO`) arranca.
- `DELEGADO_R1_06` clase B: `reconciliar_arranque` ⇒ `MIGRATION_REQUIRED` ⇒ **fatal accionable**
  (`ErrorArranque` en `arrancar`, `ErrorResolucionCampaña` en el bucle). **No** es READY.
- `CORRUPT`/`DELEGATE_W5`/`UNDECIDABLE`/`L4`/`L5`/`U` ⇒ no admisión.
- Sólo `READY` (re-admisión física `ADMITIDO`) continúa a proyección + bucle.

## 14. Prueba de “no gameplay antes del gate”

El gate corre dentro del constructor, antes de `Sesion.crear`/`continuar_ultima`. Para un target
clase B/L3 sin `M`: `test_bucle_target_registrado_sin_m_fail_closed_sin_sesion`,
`test_no_gameplay_before_gate_sin_u_sin_sesion` y `test_fb2_resuelve_target_pero_w4_no_admite`
verifican **0 sesión**, 0 `turno_pendiente.json`, 0 `estado_partida.json`, 0 `.jsonl`. Sensibilidad A2
(pass-through en el bucle) ⇒ 2 RED. Sensibilidad A1 (pass-through en `arrancar`) ⇒ 1 RED.

## 15. `--nueva` / `--continuar` / `--campaña`

- `--continuar`: no salta el gate (corre antes en el constructor); binding R1-04/R1-05 intacto.
- `--nueva`: no bootstrapea storage legacy inseguro; el gate decide antes. Sensibilidad en tests CLI.
- `--campaña X`: target estable; el gate se aplica a X; no se redirige. `test_target_explicito_a_unsafe_no_redirige_a_b_current`.

## 16. Crash windows W4

Corte entre el gate y la proyección/bucle ⇒ el retry reclasifica. Corte entre `M` v1 y su transform ⇒
W5. W4 no implementa reanudación; reconoce `interrupted`/`mixed` y delega (`DELEGATE_W5`, 0 writes).

## 17. Frontera W5

Sin journal, ni fases, ni markers, ni resume tokens, ni matriz fase × artefacto. `interrupted`/
`mixed_schema` ⇒ `DELEGATE_W5`, 0 writes.

## 18. Sonda real de storage (read-only) — GAMEPLAY ADMITTED: NO

```
BEFORE/AFTER fingerprint: 76a286bffde94eb45fd22ff37a449d30ad1b13fea8032370a6260c21144e5781
files: 49   UNCHANGED: True
campana_bench_a: clase=L3 adm=DELEGADO_R1_06 W4=MIGRATION_REQUIRED GAMEPLAY_ADMITTED=NO bloqueantes=13
campana_demo:    clase=L3 adm=DELEGADO_R1_06 W4=MIGRATION_REQUIRED GAMEPLAY_ADMITTED=NO bloqueantes=13
campana_qa_turno:clase=L3 adm=DELEGADO_R1_06 W4=MIGRATION_REQUIRED GAMEPLAY_ADMITTED=NO bloqueantes=13
campana_tyr:     clase=L3 adm=DELEGADO_R1_06 W4=MIGRATION_REQUIRED GAMEPLAY_ADMITTED=NO bloqueantes=13
meta: 0   M: 0   selector: False
```

Las 4 reales quedan bloqueadas temporalmente en W4 (correcto según `W4-A1=A`).

## 19. Sensibilidades ejecutadas (copia `/tmp`, restauración byte-idéntica)

| # | neutralización | test(s) | resultado |
|---|---|---|---|
| A1 | `arrancar()` `MIGRATION_REQUIRED → READY` | `test_arrancar_l3_fail_closed_no_fabrica_m` | **1 RED** |
| A2 | `_arranque_normativo()` `MIGRATION_REQUIRED → return` | `test_bucle_target_registrado_sin_m_fail_closed_sin_sesion`, `test_no_gameplay_before_gate_sin_u_sin_sesion` | **2 RED** |
| A3 | eliminar `campaña_activa` del resolver | `test_fb2_resuelve_target_pero_w4_no_admite` | **1 RED** |

## 20. Gates (counts reales)

| gate | resultado |
|---|---|
| W0 `test_backup_r1_06.py` | **23 passed** |
| W1 `test_migracion_deteccion_r1_06.py` | **38 passed** |
| W2 `test_migracion_r1_06.py` | **39 passed** |
| W3 `test_migracion_transforms_r1_06.py` | **44 passed** |
| W4 `test_arranque_reconciliacion_r1_06.py` | **21 passed** |
| `test_arranque_precedencia.py` | **15 passed** |
| R1-05 startup/admission/binding | **38 passed** |
| guards `test_auditoria_rutas_mutacion.py` | **70 passed** |
| R1-05 crash | **33 passed** |
| `ruff check` / `ruff format --check` | All checks passed / 312 formatted |
| `mypy src/dm_agent` | Success (96 files) |
| `check_perfil` / `check_linea_base` | ✓ / ✓ |
| full `pytest -q` | **3515 passed** |

## 21. Diff

```
M  src/dm_agent/nucleo/arranque.py
M  src/dm_agent/nucleo/bucle.py
M  tests/test_arranque_precedencia.py
M  tests/test_bucle_campana.py
M  tests/test_cli_campana.py
M  tests/test_legacy_campana.py
M  tests/test_sesion_campana.py
M  tests/test_smoke.py
M  tests/test_transicion_tools.py
?? tests/test_arranque_reconciliacion_r1_06.py
?? .scratch/r1-06-impl/w4/  (W4-CONTRACT, VERIFICACION-W4, CORRECCION-W4-A1-M1)
```

Producto: sólo `arranque.py` y `bucle.py`. `resolucion_campana.py` **no** se toca. Sin journal, sin
retirada de fallbacks, sin W7, sin storage real mutado. **0 staged, 0 commit.**

## 22. Cobertura de los casos exigidos

| caso | test |
|---|---|
| current startup | `test_arrancar_current_ready_byte_stable` |
| L3/class B fail-closed (arrancar) | `test_arrancar_l3_fail_closed_no_fabrica_m` |
| L3/class B fail-closed (bucle) | `test_bucle_target_registrado_sin_m_fail_closed_sin_sesion` |
| FB-2 resuelve + no admite | `test_fb2_resuelve_target_pero_w4_no_admite` |
| selector resuelve + no admite | `test_selector_persistido_resuelve_pero_w4_no_admite` |
| migration-required | `test_l3_insuficiente_migration_required_sin_writes`, `test_l4_sin_meta_migration_required`, `test_registrado_sin_m_migration_required_sin_writes` |
| recovery-required / L5 | `test_l4_con_meta_recovery_required_sin_writes`, `test_l5_recovery_required_sin_writes` |
| pending U precedence | `test_pending_u_recovery_required_sin_migracion` |
| corrupt | `test_meta_corrupto_corrupt_sin_writes` |
| mixed/interrupted (W5) | `test_backup_presente_delegate_w5`, `test_meta_adoptado_m_ausente_no_fabrica_m` |
| target isolation | `test_target_explicito_a_unsafe_no_redirige_a_b_current` |
| `--nueva` / `--continuar` | `test_cli_nueva_no_crea_sesion_si_el_gate_falla`, `test_cli_continuar_no_salta_gate` |
| no gameplay before gate | `test_no_gameplay_before_gate_sin_u_sin_sesion` |
| `admitir_unidad` read-only | `test_admitir_unidad_sigue_read_only_y_sin_cambios` |
| retry idempotente | `test_retry_idempotente` |
