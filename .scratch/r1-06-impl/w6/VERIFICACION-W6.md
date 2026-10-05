# VERIFICACIÓN W6 — Retirada de fallbacks legacy (R1-06)

> Evidencia de implementación W6. **No commit, no stage.** Base:
> `897119c191791570d122d4b61395ea8f81939e76` (`main`, R1-06 W5 CLOSED AND COMMITTED).
> Contrato: `.scratch/r1-06-impl/w6/W6-CONTRACT.md`. Autoridad: PLAN R1-06 §8-W6/§7.2/§5.7,
> ADJUDICACION-R1-06 D3/§6, LEGACY-MATRIX, TEST-GAP, spec R1-05 §14.4 (`:3856-3872`).
> Modelo de implementación: subagente `worker` (sustituto del `implementer` de la política
> AGENTS.md, no registrado en este entorno). Parent orchestró, revisó y validó.

---

## 1. Base y estado

```
git rev-parse HEAD        -> 897119c191791570d122d4b61395ea8f81939e76
git branch --show-current -> main
git diff --cached --stat  -> (vacío)  0 staged
git status --short        -> M producto (2), M tests (9), ?? tests focal, ?? .scratch/w6/
```

Diff real:

```
M  src/dm_agent/estado/resolucion_campana.py   (- legado; nuevo vocabulario)
M  src/dm_agent/nucleo/bucle.py                (FB-2 borde + FB-1 continuar_ultima)
M  tests/test_arranque_reconciliacion_r1_06.py
M  tests/test_bucle_campana.py
M  tests/test_bucle_producto_e2e.py
M  tests/test_campana_resolver.py
M  tests/test_legacy_campana.py
M  tests/test_sesion_campana.py
M  tests/test_transicion_tools.py
M  tests/test_w9_tool_coverage.py
?? tests/test_retiro_fallbacks_r1_06.py        (focal W6, 17 casos)
?? .scratch/r1-06-impl/w6/                     (W6-CONTRACT.md + esta evidencia)
```

Sin `cli.py`, sin `persistencia/sesion.py` (método `Sesion.ultima` conservado **sin caller** de
selección), sin `config/proyecto.json`, sin W7, sin retirada de FB-3/FB-4/FB-7.

---

## 2. Contrato W6 (literal, PLAN §8-W6:619-638)

- **Objetivo:** retirar FB-1/FB-2 (y disponer FB-3/FB-4) sólo tras demostrar que el path current
  cubre los legacy soportados.
- **Salida:** path current sin `mtime`/`Sesion.ultima` como autoridad; `campaña_activa` ignorado.
- **Algoritmo:** sustituir el fallback por `M.sesion_id`/selector; degradar `campaña_activa` a
  input sólo en migración.
- **Invariantes:** `Sesion.ultima` fuera de todo camino de selección current; `campaña_activa`
  nunca autoridad de runtime; un selector S1 válido gana siempre (§5.3).
- **DoD:** disposición de cada fallback aplicada; arranque current sin heurística.

---

## 3. FALLBACK-MAP

| ID | lectura | path | clasificación | acción W6 |
|---|---|---|---|---|
| FB-2 | paso 3 `proyecto["campaña_activa"]` en resolución | `estado/resolucion_campana.py` | fallback de **selección runtime** | **RETIRADO**: eliminado el paso 3 y el parámetro `proyecto`; `ViaResolucion` pierde `"legacy"`. |
| FB-2 helper | `campaña_activa_legacy(...)` | `estado/resolucion_campana.py` | helper tolerante legacy | **ELIMINADO** (no era input de migración; sólo servía a la vía runtime retirada). |
| FB-2 borde | aviso por stderr + diagnóstico "no registrada" | `nucleo/bucle.py` | aviso de la vía legacy | **ELIMINADO** (la vía ya no existe). |
| FB-2 migración | `DiagnosticoStorage.campaña_activa_legacy` | `estado/migracion_deteccion.py` | **input sólo migración** (diagnóstico read-only) | **CONSERVADO**; no elige target ni clase. |
| FB-1 | `Sesion.ultima(dir_sesiones)` (mtime) | `persistencia/sesion.py:456` | fallback de **continuación runtime** | **RETIRADO del caller**; **ningún** path de selección lo usa. El método queda como API de persistencia sin autoridad (ver §5). |
| FB-1 borde | apertura de `M.sesion_id` + binding campaña | `nucleo/bucle.py::continuar_ultima` | autoridad de sesión current | **MANTENIDO**; la fuente pasa de `Sesion.ultima` a `M.sesion_id`. |

Referencias textuales a `Sesion.ultima`/`campaña_activa` que quedan: comentarios, docstrings,
`migracion_deteccion` (evidencia L6), `config/proyecto.json` (valor) y el cuerpo de
`Sesion.ultima` (API de persistencia). Ninguna es autoridad de runtime.

---

## 4. FB-2 — retirada exacta

`resolver_campaña(gestor, raiz_storage, *, campaña_explicita)` (antes
`(gestor, raiz_storage, proyecto, *, campaña_explicita)`):

```
1. --campaña explícita  → validar_registrada; inválida ⇒ ErrorResolucionCampaña (sin fallback)
2. selector persistido  → validar_registrada; inválido ⇒ error (sin fallback)
3. sin fuente           → (None, "ninguna") ⇒ error accionable en el borde
```

`ViaResolucion = Literal["explicita", "persistida", "ninguna"]`. El borde
(`SesionInteractiva.__init__`) convierte `"ninguna"` en `ErrorResolucionCampaña` accionable que
orienta a `--campaña`/`seleccion_campana.json` (no a editar `proyecto.json`). El bloque de aviso
legacy (4 literales) se elimina: esa vía ya no existe.

---

## 5. FB-1 — retirada exacta

`SesionInteractiva.continuar_ultima` (R1-05 §14.4):

```
1. m, motivo = arranque.leer_m(raiz, campaña_id)
2. m is None / m.sesion_id is None / fichero <sid>.jsonl ausente  ⇒ ErrorResolucionCampaña (fail-closed)
3. abrir <M.sesion_id>.jsonl, comprobar campaña_de_apertura:
     misma campaña ⇒ continúa ; distinta ⇒ error ; sin cabecera ⇒ aviso+continúa ; cabecera corrupta ⇒ error
```

**`Sesion.ultima` no se consulta.** `--nueva`/arranque por defecto siguen creando sesión y no
pasan por aquí. El método `Sesion.ultima` se **conserva** como API de persistencia (no es un
writer, no muta), pero **sin caller** en ningún camino de selección/continuación; un guard AST
(`test_guard_bucle_no_usa_sesion_ultima`) impide reintroducirlo en `bucle.py`.

> Nota de alcance (FB-3): una sesión pre-R1-04 **sin** cabecera de apertura no es un estado
> current admisible (la admisión exige `S` estructuralmente válida); su continuidad se resuelve en
> el **migrador** (disposición ADJUDICACION “MOVE TO MIGRATOR”), no en el arranque. La rama de
> aviso “sin registro de campaña” queda como defensa para un estado futuro admisible, no como
> camino alcanzable hoy.

---

## 6. Tabla de autoridad (antes → después)

| operación | ANTES | DESPUÉS W6 |
|---|---|---|
| fresh startup target | explícita > selector > `campaña_activa` | explícita > selector > **error** |
| `--campaña` explícita | validada y persistida | validada y persistida (sin cambios) |
| selector persistido | S1 | S1 (sin cambios) |
| `--nueva` | target resuelto | target resuelto (sin cambios) |
| `--continuar` (sesión) | `M.sesion_id` si M; si no `Sesion.ultima` | `M.sesion_id` siempre; sin M/None/dangling ⇒ fail-closed |
| identidad de campaña de sesión | binding por registro de apertura | binding (sin cambios; + exigido por admisión) |
| migration target | `--campaña`/`--todas` | `--campaña`/`--todas` (sin cambios) |
| migration input legacy | `campaña_activa` (diagnóstico) | `campaña_activa` (diagnóstico, sin autoridad) |

Runtime: `--campaña > selector > ERROR`. Migración: identidad explícita/`--todas`; `campaña_activa`
sólo evidencia.

---

## 7. Blast radius

| fichero | cambio | motivo |
|---|---|---|
| `tests/test_campana_resolver.py` | reescrito a API sin `proyecto`; eliminadas filas/§F3 legacy; +`test_el_resolver_no_acepta_proyecto` | FB-2 retirado |
| `tests/test_legacy_campana.py` | reescrito: la campaña_activa no resuelve; sin aviso de deprecación | aviso legacy retirado |
| `tests/test_bucle_campana.py` | helpers usan selector/explícita; continuación por `M.sesion_id` | FB-1/FB-2 |
| `tests/test_sesion_campana.py` | T-CLI-9/10/11 reescritos con estados coherentes del harness; N1 por `M.sesion_id` | FB-1 |
| `tests/test_arranque_reconciliacion_r1_06.py` | `test_fb2_...` → `test_seleccion_moderna_resuelve_target_pero_w4_no_admite` (selector) | FB-2 |
| `tests/test_bucle_producto_e2e.py` | construcciones pasan `campaña=` explícita | FB-2 |
| `tests/test_transicion_tools.py` | CAMP se registra; `_arranca_bucle` usa `campaña=CAMP` | FB-2 |
| `tests/test_w9_tool_coverage.py` | `campaña="c1"` explícita | FB-2 |
| `tests/test_retiro_fallbacks_r1_06.py` | **nuevo focal** (17 casos) | W6 |

Recuento de tests por fichero afectado: `test_campana_resolver` 24, `test_legacy_campana` 8,
`test_sesion_campana` 41, `test_bucle_campana` 17, `test_retiro_fallbacks_r1_06` 17. La
disminución neta del total (−1 sobre 3586) corresponde a tests cuya **materia ya no existe**
(resolución/aviso legacy de FB-2) y que no debían sobrevivir; la cobertura de selección/admisión/
continuación se conserva en los ficheros reescritos y en el focal.

---

## 8. Sensibilidades (copia aislada `/tmp/w6sens`, `PYTHONPATH` a la copia, restaurada)

| # | mutación | test RED |
|---|---|---|
| S-FB2 | reintroducir `campaña_activa` como fallback en el borde | `test_fb2_campana_activa_no_decide_el_arranque`, `test_fb2_runtime_readonly_y_config_byte_estable` (**2 RED**) |
| S-FB1 | reintroducir `Sesion.ultima` en `continuar_ultima` | `test_fb1_continuar_usa_m_sesion_id_no_mtime`, `test_guard_bucle_no_usa_sesion_ultima` (**2 RED**) |
| S-MIG-REACH | hacer `migrar_campaña_legacy` dependiente del resolver runtime | `test_migracion_explicita_alcanza_l3_no_registrada` (**RED**) |
| S-MIG-PREC | permitir que `campaña_activa` sobreescriba el target admin explícito | `test_legacy_input_no_sobreescribe_target_admin_explicito` (**RED**) |

Todas restauradas byte a byte (`diff -q` limpio).

---

## 9. Probe REAL storage (read-only)

```
runtime resolution (sin --campaña): ResultadoResolucion(campaña_id=None, via='ninguna')
campaña_activa real en config/proyecto.json: campana_demo     (IGNORADA por el runtime)
L3 alcanzables por admin (enumerar_legacy, read-only): campana_bench_a, campana_demo,
                                                       campana_qa_turno, campana_tyr
journals: 0    selectors: 0    storage git status: limpio
config/proyecto.json git status: limpio (bytes estables)
```

`campaña_activa=campana_demo` **no** se resuelve por vía legacy; las 4 L3 siguen alcanzables por
el admin. No se ejecutó migración mutadora sobre las reales.

---

## 10. Regresiones y gates (reales)

| gate | resultado |
|---|---|
| W0 `test_backup_r1_06.py` | **23** |
| W1 `test_migracion_deteccion_r1_06.py` | **38** |
| W2 `test_migracion_r1_06.py` | **39** |
| W3 `test_migracion_transforms_r1_06.py` | **44** |
| W4 `test_arranque_reconciliacion_r1_06.py` | **21** |
| W5 `test_migracion_interrumpida_r1_06.py` | **71** |
| **W6** `test_retiro_fallbacks_r1_06.py` | **17** |
| `test_arranque_precedencia.py` | **15** |
| startup/admission/binding (`arranque_crash` 12 + `arranque_producto_e2e` 11) | **23** |
| R1-05 crash (`commit_crash` 11 + `e2e_crash_matrix` 22) | **33** |
| R1-05 conformance | **128** |
| guards (`auditoria_rutas_mutacion` 70 + `auditoria_guards_r1_05` 25) | **95** |
| `ruff check src tests scripts` | All checks passed |
| `ruff format --check src tests scripts` | 316 files already formatted |
| `mypy src/dm_agent` | Success (97 files) |
| `check_perfil` / `check_linea_base` | ✓ / ✓ |
| full `pytest -q` | **3585 passed** |
| staged | **0** |

W4-A1=A preservado (admisión read-only y `MIGRATION_REQUIRED` blocking; full verde). W5 intacto.

---

## 11. DoD / self-check

```
FB-1: RETIRED (caller)                FB-2: RETIRED de runtime
campaña_activa runtime: IGNORED       campaña_activa migración: input diagnóstico (sin autoridad)
Sesion.ultima authority: GONE         selector moderno: PRESERVED
explicit --campaña: PRESERVED         invalid explicit: NO FALLBACK
invalid selector: NO FALLBACK         no modern selection: ERROR
migration explicit L3: REACHABLE      migration input: NO override explicit
M.sesion_id authority: USED           wrong session campaign: BLOCKED
W4-A1: A PRESERVED                    W5: INTACT
pristine L3: NO FABRICATION           PLAN RISK L3: TRACKED
runtime migration writes: 0           config mutation: 0
real storage: UNTOUCHED               W7: ABSENT
staged: 0
```

---

## 12. PLAN RISK / residuales

- **PLAN RISK L3: TRACKED.** Las 4 L3 reales siguen sin `M` y por tanto no jugables hasta migración
  con evidencia válida. W6 sólo retira autoridad de fallback; no resuelve continuidad ni inventa los
  13 campos de `M`.
- **F4 W5: TRACKED LOW**, no corregido.
- **Cobertura retirada por autoridad:** el aviso de deprecación legacy (R1-04 W7) y la continuación
  de sesiones pre-R1-04 sin cabecera desaparecen como caminos runtime; su tratamiento es del
  migrador (FB-3). Documentado, no es una pérdida accidental.

---

## 13. Validación del parent (orquestador)

Rol del parent: orquestar, revisar el diff del `worker` y validar de forma independiente. El
`implementer` de la política AGENTS.md no está registrado en este entorno; se usó el subagente
`worker` como sustituto (misma función: implementación de la wave). Validación real del parent
tras el dispatch:

- **Diff de producto revisado path por path.** Sólo `estado/resolucion_campana.py` (retirada del
  paso 3; `ViaResolucion = Literal["explicita", "persistida", "ninguna"]`; se retira el parámetro
  `proyecto`) y `nucleo/bucle.py` (eliminado el aviso legacy FB-2; `continuar_ultima` usa
  `M.sesion_id`). Sin cambios en `arranque.py`, `migracion.py`, `sesion.py`, `cli.py`,
  `config/proyecto.json`. F4 no corregido. 0 writers nuevos.
- **Corrección mínima del parent (test-only).** `tests/test_retiro_fallbacks_r1_06.py` tenía una
  aserción débil `pytest.raises((ErrorResolucionCampaña, Exception))` que capturaba cualquier
  excepción. Reproducido y corregido a `pytest.raises(ErrorSeleccionInvalida)` (import añadido).
  No toca producto.
- **Gates re-ejecutados por el parent (independientes del reporte del worker):**

| gate | real |
|---|---|
| W0 23 · W1 38 · W2 39 · W3 44 · W4 21 · W5 71 | ✅ |
| W6 focal `test_retiro_fallbacks_r1_06.py` | **17** |
| `test_arranque_precedencia.py` | 15 |
| `test_conformance_r1_05.py` | 128 |
| guards (`auditoria_rutas_mutacion` 70 + `auditoria_guards_r1_05` 25) | 95 |
| R1-05 crash (`commit_crash` 11 + `e2e_crash_matrix` 22) | 33 |
| `ruff check` / `ruff format --check` | All checks passed / 316 files |
| `mypy src/dm_agent` | Success (97 files) |
| `check_perfil` / `check_linea_base` | ✓ / ✓ |
| full `pytest -q` | **3585 passed** |
| staged | **0** |

- **Probe real storage (read-only, parent):** con `config/proyecto.json` real
  (`campaña_activa=campana_demo`), `resolver_campaña(GestorEstado(storage), storage,
  campaña_explicita=None)` devuelve `ResultadoResolucion(campaña_id=None, via='ninguna')`; no hay
  selector; `config/proyecto.json` y `storage/` quedan limpios (`git status` vacío). Las 4 L3
  siguen enumerables por el admin.
- **Sin staging ni commit.** HEAD sin mover (`897119c…`).

