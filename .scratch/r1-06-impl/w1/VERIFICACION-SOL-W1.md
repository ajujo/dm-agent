# VERIFICACIÓN SOL — R1-06 W1 (detección + clasificación read-only)

> Review adversarial e independiente de W1. **MODO: REVIEW ONLY.** No se corrigió producto,
> no se modificaron tests, no se hizo staging ni commit. Único artefacto creado:
> `.scratch/r1-06-impl/w1/VERIFICACION-SOL-W1.md`.
>
> Modelo: GPT-5.6 Sol (thinking high), contexto fresco, sin fallback.

---

## 0. Preflight

```
$ git rev-parse HEAD
2c003c758513540f832f7a1ee24717e49d4f5459          # == base declarada W0 CLOSED

$ git branch --show-current
main

$ git status --short | grep -E "migracion_deteccion|_r1_06|r1-06-impl"
?? .scratch/r1-06-impl/w1/
?? src/dm_agent/estado/migracion_deteccion.py
?? tests/test_migracion_deteccion_r1_06.py

$ git diff --cached --stat
(vacío)                                             # 0 staged

$ git diff --name-status
(vacío)                                             # 0 tracked modificados
```

Preflight **OK**. W1 dirty sólo en paths esperados. Harness `tests/_r1_06_harness.py`
tracked y **sin modificar**. `tests/test_backup_r1_06.py` tracked y sin modificar.

## 1. Diff boundary

- Producto nuevo: `src/dm_agent/estado/migracion_deteccion.py` (383 líneas).
- Tests nuevos: `tests/test_migracion_deteccion_r1_06.py` (307 líneas, 26 tests).
- Evidencia: `.scratch/r1-06-impl/w1/{W1-CONTRACT,VERIFICACION-W1}.md`.
- W2–W7 ausentes (comprobado): `estado/migracion.py`, `estado/adopcion_legacy.py`,
  `esquemas/migracion.py`, `estado/migracion_transforms.py` **no existen**.
- Sin `migrar-storage` en `cli.py`, sin journal, sin meta writer nuevo, sin selector writer,
  sin retirada de fallbacks, sin integración de arranque.

## 2. Paridad PLAN/MATRIZ L0–L9

Extraído literalmente de `LEGACY-MATRIX-R1-06.md §2` y PLAN §8 W1.

| clase | significado PLAN/MATRIZ | evidencia física requerida | resultado W1 | test |
|---|---|---|---|---|
| L0 | fresh current (clase A) | P1–P8 (`es_storage_nuevo_bootstrapeable`) | `L0_FRESH` | `test_l0_fresh_current` |
| L1 | current clean (`M` v2 admitido, `U` ausente) | `M` v2 + `meta.json` válido + `admitir_unidad==ADMITIDO` | `L1_CURRENT_CLEAN` | `test_l1_current_clean` |
| L2 | current + `U` | `M` v2 + `U` válida | `L2_CURRENT_U` | `test_l2_current_con_u` |
| L3 | legacy sin `meta.json`, con historia, sin `M` | sin registro + sin `M` + historia | `L3_LEGACY_SIN_META`, `migrable=True` | `test_l3_legacy_dominante` |
| L4 | `M` v1 | `version_schema==1` | `L4_M_V1`, `migrable=True` | `test_l4_m_v1` |
| L5 | `M` v2 migrado, **offsets/huellas null** | los **tres offsets** de frontera `None` | `L5_M_V2_LEGACY` (**parcial ver M-1**) | `test_l5_m_v2_fronteras_null` |
| L6 | selector legacy: sin `seleccion_campana.json`, **con `campaña_activa`** | `resolver_campaña` paso 3 (`via="legacy"`) | **NO representado** (se modela §5.3) | **GAP** |
| L7 | sesión histórica sin cabecera | `.jsonl` con `clase_sesion==HISTORIA` y `campaña_de_apertura is None` | flag `sesion_sin_cabecera` | `test_sesion_sin_cabecera` |
| L8 | historia corrupta | `meta`/`M` ilegibles o `M` v2 no admitido | `L8_HISTORIA_CORRUPTA`, `corrupto=True` | 3× `test_l8_*` |
| L9 | migración interrumpida (mixed-schema) | backup **+ parte migrada + parte no** / journal | `interrupted`+`mixed_schema` provisional (**ver L-1**) | `test_candidato_l9_interrupted_no_current` |

**No acepto “10/10 addressed”.** Hay paridad para L0–L5, L7, L8 (con matiz M-1) y L9
provisional; **L6 literal no tiene evidencia ni test**.

## 3. L6/L7 ortogonalidad

- **L7: correcto.** Es una dimensión ortogonal global (sesiones), detectada por evidencia
  física exacta (`clase_sesion` + `campaña_de_apertura`), no por `mtime`/nombre. `test_mtime_no_influye`.
- **L6: mismodeled.** La MATRIZ define L6 por `campaña_activa` legacy de `config/proyecto.json`
  (FB-2). `selector_estado` modela el artefacto `storage/seleccion_campana.json` (§5.3 S0–S3),
  que es **otro** objeto. `DiagnosticoStorage` **no tiene ningún campo** que observe
  `campaña_activa`. → **M-4**.
- ¿Pueden coexistir con L0–L5/L8/L9? Sí, como flags; la API los conserva para L7 y para el
  estado del selector, **no** para el contenido semántico de L6.

## 4. Result type

`DiagnosticoStorage` es `@dataclass(frozen=True)`, determinista, con enum `ClaseStorage`/
`EstadoSelector` (no string libre), y campos suficientes para W2 (clase, flags, `migrable`,
`motivos`). No incluye acciones mutadoras. Salvo los defaults que ocultan contradicciones
(M-2 selector; M-1 L5), el tipo es adecuado. `corrupto`, `unknown`, `mixed_schema`,
`interrupted` son explícitos.

## 5. Estático read-only (call graph)

- `migracion_deteccion.py`: **0** coincidencias de `mkdir|touch|write_text|write_bytes|open(w)|
  replace|rename|unlink|fsync|crear_backup|restaurar_backup|escribir_|guardar_|_escribir|shutil.copy|rmtree`.
- Transitivos auditados: `nucleo/arranque.py` (`admitir_unidad`, `leer_m`,
  `validar_estructura_fisica`, `verificar_prefijos_confirmados`), `validacion_estricta.py`,
  `validador_u.py`, `clasificacion_storage.py`: **0** primitivas de escritura.
- `estado/seleccion.py` **importa** `_escribir_json_atomico` pero sólo lo usa en
  `guardar_seleccion_de_campaña`; W1 sólo llama a `cargar_seleccion_de_campaña`.
- No importa `scripts/migraciones/001_*` ni `migrar_archivo`.

**Sin writes reales en el call graph.**

## 6. Runtime read-only (fingerprint)

Fingerprint `(path, size, sha256)` (helper `_r1_06_harness.inventario_ficheros`). Probes
externos en `/tmp` (fuera del árbol, AGENTS §13.2):

```
A selector-unregistered : unchanged=True
B M E-frontier           : unchanged=True
C L6 config              : unchanged=True
E error-path            : unchanged=True
REAL STORAGE            : TREE UNCHANGED: True (49 ficheros)
```

## 7. Error-path purity

Entradas inválidas `../evil`, `.`, `..`, `""`, `a/b`, `a\\b` ⇒ `ErrorCampanaIdInvalido`;
`no_existe` ⇒ `ErrorCampanaInexistente`. Fingerprint idéntico antes/después. Sin residuo temp.

## 8. Input confinement

`_validar_campana_id` rechaza vacío, `.`/`..`, `/`, `\\`. `dir_campana.is_symlink()` ⇒
`ErrorCampanaInexistente`. **Pero** la evidencia interna (`_leer_blog_bytes`,
`_hay_entrada_autoritativa`) sigue symlinks → **M-3**.

## 9. Sin heurística de selección de campaña

`diagnosticar_storage(raiz, campana_id)` recibe identidad explícita. No usa `mtime`, `ctime`,
`Sesion.ultima`, `campaña_activa` ni orden de directorio para elegir target. Confirmado por
lectura y por `test_mtime_no_influye`.

## 10–14. CURRENT, sensibilidades, default fabrication, fresh/legacy, L3

- **CURRENT sound.** L1 exige `M` v2 + `meta.json` válido + `admitir_unidad==ADMITIDO`.
  No “meta existe ⇒ current”; no “schema parsea ⇒ current”. `test_sensitivity_current_requires_evidencia`
  (borra `M` ⇒ deja de ser L1/UNKNOWN). Borrar registro ⇒ `mixed_schema`; borrar sesión ⇒ L8.
- **Default fabrication.** `EstadoPartida.model_validate` rellena defaults, pero L1 depende de
  `admitir_unidad` (autoridad R1-05); W1 no publica current por defaults. Mitigado.
- **Fresh vs legacy.** `test_unknown_campana_vacia` (campaña vacía sin registro) ⇒ `unknown`,
  no L0/L3. L3 exige historia real.
- **L3 dominante.** Fixture exacta ⇒ L3 sin meta/M/selector. Probe real: 4×L3.
- **L8 CORRUPT:** `test_l8_historia_corrupta_e/m_ilegible/meta_corrupto`, `corrupto=True`,
  `migrable=False`. Distinto de fresh/legacy.
- **L8 precisión:** W1 colapsa **todo** `admitir_unidad` no-ADMITIDO/no-RECUPERAR en L8
  (`migracion_deteccion.py:300-303`), incl. `U INVALID`. Es fail-closed (no degrada a known),
  pero `L8` no significa exactamente “historia corrupta”. **LOW** (no bloqueante).

## 15. Real storage probe

`storage/` real: `campana_bench_a`, `campana_demo`, `campana_qa_turno`, `campana_tyr`
→ **4× L3**, `reg=False`, `M=False`, `historia=True`, `migrable=True`, `sel=S0_AUSENTE`.
Fingerprint antes==después (**49 ficheros**, 0 symlinks). **UNTOUCHED.**

## 16–21. CORRUPT / precedence / UNKNOWN / MIXED / marker attack

- Corrupt precedence: `meta` corrupto + legacy ⇒ L8; `M` corrupto + otros válidos ⇒ L8;
  selector corrupto + current ⇒ `unknown` (`test_selector_corrupto_no_eleva_current_clean`).
- UNKNOWN: `test_unknown_campana_vacia`, `test_unknown_m_ausente_con_registro` ⇒ fail-closed.
- MIXED_SCHEMA: `test_unknown_m_v2_sin_registro_es_mixed` ⇒ `mixed_schema`, no current.
- Marker attack: añadir sólo `meta.json` a legacy ⇒ `unknown`; sólo `M` all-null ⇒ L5
  (no current). Nunca current de un solo marker. **OK** (salvo la debilidad L5 de M-1).

## 22–25. L9, no-journal, pending U

- **L9 provisional:** la única evidencia que activa `interrupted` es `_hay_backup_de_campana`
  + estado no clasificado (`migracion_deteccion.py:332-338`). En probe: campaña **vacía** +
  `manifest.json` ⇒ `interrupted=True` sin parte migrada. No inventa `intent/phase/applied/resume`,
  y es fail-closed (`migrable=False`). → **L-1 (LOW): evidencia más amplia que “parte migrada”.**
- **Pending U (detection only):** `tiene_u` por presencia; `admitir_unidad` decide L2/recovery.
  W1 no recupera, no aborta, no confirma, no modifica `U`. **DETECTED ONLY.** D6/R1-05 no se toca.

## 26–29. Selector S0–S5

- Representados: S0/S1/S2/S3. **S4/S5 no representados** (requieren `--campaña` explícita y
  `campaña_activa`; fuera del input de W1).
- **S1/S3 conflated (M-2):** `_estado_selector` sólo comprueba `destino.is_dir()`, **no** que
  la campaña esté **registrada** (PLAN §5.3 S1 = “válido y registrado”; S3 = “sin
  directorio/registro”). Probe: selector → campaña legacy sin `meta.json` ⇒ `S1_CURRENT`.
  `test_selector_current` **codifica** esa desviación (usa campaña sin registro).
- S2 corrupto ≠ absent: OK (`ErrorSeleccionInvalida` ⇒ `S2_CORRUPTO`).
- S3 dangling (dir inexistente): OK (`test_selector_dangling`). Dir existente sin registro: **GAP**.
- Cross-campaign: clasificar A con selector apuntando B no cambia la `clase` de A
  (selector es evidencia global). OK.

## 30–33. Legacy config, sesión sin cabecera, legacy M, versión

- **L6/`campaña_activa`:** W1 no lo convierte en autoridad, pero **tampoco lo reporta** (M-4).
- `sesion_sin_cabecera`: detectado por evidencia física exacta, no por mtime/nombre.
- `M` v1: detectado (L4), **no** transformado; 001 no se ejecuta.
- `version_schema` desconocida ⇒ `m_corrupto` ⇒ L8 fail-closed.

## 34–38. Heurística, aislamiento, symlink, readers reutilizados

- `mtime`/orden/creación no cambian clasificación (`test_mtime_no_influye`).
- Aislamiento por clase entre A=L3 y B=L0: OK (`test_cross_campaign_isolado`).
- **Symlink evidence leak (M-3):** A con `eventos.jsonl` symlink → B se clasifica L3 con
  `historia=True`. `_leer_blog_bytes`/`_hay_entrada_autoritativa` siguen symlinks.
- `admitir_unidad`: read-only (docstring + auditoría). No muta, no recovery.
- `cargar_seleccion_de_campaña`, `clase_sesion`, `campaña_de_apertura`,
  `es_storage_nuevo_bootstrapeable`: read-only confirmado.

## 39–41. Error taxonomy, determinismo, evidencia declarada

- Errores físicos se elevan; estados legacy/corrupt se devuelven estructurados. OK.
- Determinismo: dataclass frozen, enums, `motivos` tuple, sin orden no determinista
  (`_entradas_sesiones` usa `sorted`). OK.
- `DiagnosticoStorage` no declara evidencia no comprobada: `corrupto` sólo con `meta`/`M`
  inválidos; `interrupted` sí es algo amplio (L-1); `migrable` sólo en L3/L4/L5.

## 42–45. Matriz de tests, sensibilidad, pureza

- 26 tests ejecutables; cubren L0–L5, L7, L8, UNKNOWN, MIXED, selector, pureza, mtime,
  cross-campaign, sensibilidad current, inputs inválidos. **GAP:** L6 y S3-con-registro.
- Sensibilidades load-bearing: CURRENT ✔, L3 ✔, CORRUPT ✔, UNKNOWN ✔, MIXED ✔.
- Fingerprint cubre paths + size + sha256; mtime no es autoridad. Suficiente.

## 46–50. Gates

```
pytest -q tests/test_backup_r1_06.py                 -> 23 passed
pytest -q tests/test_migracion_deteccion_r1_06.py    -> 26 passed
pytest -q tests/test_auditoria_guards_r1_05.py       -> 25 passed
pytest -q tests/test_auditoria_*.py (conjunto)       -> 141 passed
pytest -q                                            -> 3399 passed in 252.75s
ruff check src tests                                 -> All checks passed!
ruff format --check src tests                        -> 276 files already formatted
mypy src/dm_agent                                    -> Success: no issues found (93 files)
python scripts/check_perfil.py                       -> ✓
python scripts/check_linea_base.py                   -> ✓
```

## 51–54. Boundaries y usabilidad W2

- R1-05 **FROZEN**: sin cambios en C2-LITE/`TurnoPendiente`/effect ownership/proofs/
  `ConfirmedEventAnchor`. Detection only.
- W2–W7 **ausentes**.
- Real storage intacto.
- Usabilidad W2: el result type permite decidir `adoptable` (L3 + `migrable`),
  `fail-closed` (`mixed/unknown/corrupto`) y estado de selector. **Salvo** M-2 (S1 falso con
  target no registrado) y M-4 (sin evidencia L6), W2 podría consumirlo. No exige rediseño
  estructural, pero debería resolverse M-2 antes de que W2 confíe en `selector_estado`.

---

## FINDINGS

### M-1 — MODERATE — L5 false positive: la firma del migrador no comprueba `eventos_byte_offset`

- **authority:** `LEGACY-MATRIX §2 L5`; `W1-CONTRACT §5` (“tres offsets de frontera `None`”);
  comentario del propio módulo `migracion_deteccion.py:52-57`.
- **file:line:** `src/dm_agent/estado/migracion_deteccion.py:53-57` y `:187-189`.
- **reproduction:** payload `{"id":"m1","campaña_id":"C","version_schema":2,
  "eventos_byte_offset":0,"eventos_prefix_sha256":"00..0"}` (resto default). `EstadoPartida.model_validate`
  lo acepta. `diagnosticar_storage` ⇒ `clase=L5_M_V2_LEGACY`, `migrable=True`,
  `mixed_schema=False`.
- **expected:** no-L5: la firma 001 pone **los siete** `CAMPOS_FRONTERA_V2` a `null`
  (incl. `eventos_byte_offset`); un `M` con offset de E no nulo debería ser `mixed/unknown`.
- **actual:** L5 (`migrable=True`).
- **impact:** un `M` v2 parcial/incoherente se trata como legacy migrado; W3 podría
  reconciliar sobre una frontera de E ya presente. “legacy conocido falso”.
- **minimal correction:** usar `eventos_byte_offset` en `_FRONTERAS_OFFSET`, o exigir los
  siete `CAMPOS_FRONTERA_V2` a `None`.

### M-2 — MODERATE — Selector S1 no exige registro: S3 no se detecta

- **authority:** PLAN §5.3 S1 = “esquema v1 + `campaña_id` válido **y registrado**”;
  S3 = “sin directorio/**registro**”.
- **file:line:** `src/dm_agent/estado/migracion_deteccion.py:192-204`;
  `tests/test_migracion_deteccion_r1_06.py:198` (`test_selector_current`).
- **reproduction:** campaña legacy (sin `meta.json`) + `seleccion_campana.json` que apunta a
  ella ⇒ `selector_estado=S1_CURRENT`, `tiene_selector=True` (probe A).
- **expected:** `S3_DANGLING` (directorio existe pero sin registro).
- **actual:** `S1_CURRENT`.
- **impact:** W2 consume el selector para decidir publicación/reparación; un target legacy
  no registrado se reporta como autoridad current válida, ocultando la contradicción.
- **minimal correction:** verificar registro (`_meta_valido`) antes de `CURRENT`, si no
  `DANGLING`.

### M-3 — MODERATE — Symlink evidence leak cross-campaña

- **authority:** encargo §36; aislamiento cross-campaña R1-06; path policy.
- **file:line:** `src/dm_agent/estado/migracion_deteccion.py:141-147`
  (`_leer_blog_bytes`), `:220-241` (`_hay_historia`); delegado
  `src/dm_agent/estado/clasificacion_storage.py:316` (`_hay_entrada_autoritativa`, sigue links).
- **reproduction:** A sin historia local, con `campañas/A/eventos.jsonl -> campañas/B/eventos.jsonl`;
  `diagnosticar_storage(A)` ⇒ `clase=L3`, `historia=True`, `migrable=True` (probe).
- **expected:** el symlink no es evidencia de A; fail-closed/`unknown`.
- **actual:** L3 por contenido de B.
- **impact:** la clasificación de A depende de B; una campaña fresh puede parecer legacy.
  Viola aislamiento y path-safety.
- **minimal correction:** excluir entradas no regulares (`is_symlink`) del inventario de
  evidencia o validar el realpath bajo `campañas/<A>/`.

### M-4 — MODERATE — L6 reinterpretado: `campaña_activa` legacy no se surfacea

- **authority:** `LEGACY-MATRIX §2 L6` (sin `seleccion_campana.json`, **con `campaña_activa`**);
  encargo §3.
- **file:line:** `src/dm_agent/estado/migracion_deteccion.py:79-99` (dataclass) y `:192-204`;
  no hay lectura de `config/proyecto.json`.
- **reproduction:** `DiagnosticoStorage` no tiene campo con `campaña_activa`; con
  `config/proyecto.json: "campaña_activa":"campana_demo"` y selector ausente, W1 sólo reporta
  `selector_estado=S0_AUSENTE` (estado del artefacto §5.3), no la evidencia L6 (probe C).
- **expected:** flag ortogonal con la evidencia L6, o constancia explícita de que W2/W6 la poseen.
- **actual:** `selector_estado` modela §5.3, no L6; S4/S5 tampoco representados.
- **impact:** el diagnóstico pierde el fallback FB-2; paridad L0–L9 incompleta.
- **minimal correction:** añadir campo explícito de selector legacy (`campaña_activa`) o
  documentar L6 como fuera de W1 con owner W2/W6.

### L-1 — LOW — `interrupted` se activa con backup solo, sin “parte migrada”

- **authority:** `LEGACY-MATRIX §2 L9` (“backup presente, **parte del árbol migrado, parte no**”).
- **file:line:** `src/dm_agent/estado/migracion_deteccion.py:332-338`.
- **reproduction:** campaña vacía + `_backups/C/mig1/manifest.json` ⇒ `interrupted=True`,
  `mixed_schema=True`, sin artefacto migrado alguno.
- **expected:** evidencia más fuerte (artefacto current/parcial) o `unknown`/`mixed` sin
  afirmar `interrupted`.
- **actual:** `interrupted=True` con sólo el manifest.
- **impact:** bajo: `migrable=False`, fail-closed; W5 adjudica. Puede inducir a W5 a buscar
  una reanudación inexistente.
- **minimal correction:** exigir evidencia de fase parcial (p. ej. `meta` current + `M`
  ausente) además del backup.

### L-2 — LOW — L8 colapsa causas no-históricas de `RECOVERY_REQUIRED`

- **file:line:** `src/dm_agent/estado/migracion_deteccion.py:300-303`.
- **impact:** `U INVALID` u otras causas de recovery se etiquetan `L8_HISTORIA_CORRUPTA`
  (`corrupto=True`). Fail-closed y no degrada a known, pero la etiqueta es imprecisa.
- **minimal correction:** distinguir motivo de recovery de corrupción histórica.

---

## CLOSURE TABLE

```
W1 SCOPE:                    PASS
MODE:                        READ-ONLY
L0-L9:                       GAP            (L6 literal sin representación; resto con matiz M-1)
L6/L7:                       MISMODELED     (L7 correcto; L6 reinterpretado)
L9:                          SAFE PROVISIONAL (over-broad -> L-1)
CURRENT:                     SOUND
L3:                          SOUND
CORRUPT:                     DISTINCT       (L-2 LOW de precisión)
UNKNOWN:                     FAIL-CLOSED
MIXED_SCHEMA:                FAIL-CLOSED
SELECTOR:                    GAP            (S1/S3 conflated; S4/S5 no representados)
PENDING U:                   DETECTED ONLY
LEGACY M:                    DETECTED ONLY
HEURISTIC HISTORY:           NONE
TREE PURITY:                 PROVEN
ERROR PURITY:                PROVEN
CROSS-CAMPAIGN:              GAP (symlink evidence leak, M-3)
REAL STORAGE:                UNTOUCHED (4x L3, 49 ficheros, TREE UNCHANGED)
W0:                          23 PASS
W1 FOCAL:                    26 PASS
AUDIT GUARDS:                141 PASS (25 en test_auditoria_guards_r1_05.py)
FULL:                        3399 PASS
QUALITY:                     GREEN
R1-05:                       FROZEN
W2-W7:                       NOT IMPLEMENTED
STAGED:                      0
```

---

## VEREDICTO

**R1-06 W1 SOL REVIEW — RECHAZADA (ROJO).**

- **0 Critical** (classifier genuinamente read-only; sin mutaciones; sin cross-campaign mutation).
- **4 Moderate**: M-1 (L5 falso), M-2 (selector S1/S3), M-3 (symlink leak), M-4 (L6 no surfaceado).
- 2 LOW (L-1, L-2).

No se alcanza el APPROVAL BAR (requiere 0 Moderate). No se corrige producto, no se hace
staging ni commit. W1 **no está listo para commit**.

**NO product edits. Y PARA.**
