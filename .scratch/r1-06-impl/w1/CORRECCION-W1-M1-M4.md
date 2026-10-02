# CORRECCIÓN R1-06 W1 — cierre de M-1..M-4

> Ronda de corrección 1 sobre la review histórica
> `.scratch/r1-06-impl/w1/VERIFICACION-SOL-W1.md` (**no editada**). No se amplió scope,
> no se implementó W2+, no hubo commit ni staging. Base `2c003c75…` (W0 CLOSED).
>
> Producto: `src/dm_agent/estado/migracion_deteccion.py`.
> Tests: `tests/test_migracion_deteccion_r1_06.py`.

Ronda solicitada: cerrar **exclusivamente** los 4 Moderate (M-1..M-4). L-1/L-2 se mantienen
**TRACKED LOW** (ver final).

---

## M-1 — frontera equivocada en la firma L5

**Root cause.** `_FRONTERAS_OFFSET` era una lista local de 3 campos que contenía
`evento_confirmado_id` y omitía la frontera real `eventos_byte_offset` (y los tres
`*_prefix_sha256`). Un `M` v2 con `eventos_byte_offset` no nulo y el resto a `null` se
clasificaba `L5_M_V2_LEGACY` / `migrable=True`, aunque no es la firma del migrador `001`.

**Product fix.** `_fronteras_todas_null` (`migracion_deteccion.py:216-222`) ahora recorre
`CAMPOS_FRONTERA_V2` —la tupla del propio schema `esquemas/estado.py`—, es decir **las 7
fronteras reales**: `sesion_bytes_confirmados`, `sesion_prefix_sha256`,
`evento_confirmado_id`, `eventos_byte_offset`, `eventos_prefix_sha256`,
`narrativa_bytes_confirmados`, `narrativa_prefix_sha256`. Se elimina la lista `_FRONTERAS_OFFSET`
y no se replica ningún nombre a mano.

**Tests.**
- `test_m1_eventos_byte_offset_no_null_no_es_l5` (público): `M` con `eventos_byte_offset=0`
  + `eventos_prefix_sha256` ⇒ **no L5**, `mixed_schema=True`, `migrable=False`.
- `test_m1_fronteras_table_driven_son_siete`: por cada uno de los 7 campos, ponerlo a no-null
  ⇒ `_fronteras_todas_null` es `False`; todo-null ⇒ `True`. Construido con
  `EstadoPartida.model_construct` (los `*_prefix_sha256` no son expresables individualmente
  como payload schema-válido por la coherencia offset⇔huella).

**Sensitivity.** Revertir `CAMPOS_FRONTERA_V2` a la tupla parcial
`('sesion_bytes_confirmados','evento_confirmado_id','narrativa_bytes_confirmados')`
⇒ `test_m1_eventos_byte_offset_no_null_no_es_l5` **RED** (1 failed); restaurado ⇒ verde.

**Authority.** `LEGACY-MATRIX §2 L5`; `W1-CONTRACT §5`; `esquemas/estado.CAMPOS_FRONTERA_V2`.

**Boundary.** Solo lectura/observación de `M`; no se toca el migrador `001` ni W3.

## M-2 — selector S1 sin campaña registrada

**Root cause.** `_estado_selector` trataba como `S1_CURRENT` cualquier target que fuese
directorio, sin exigir **registro**. PLAN §5.3 exige para S1 `campaña_id` válido **y
registrado**; S3 cubre “sin directorio/**registro**”.

**Product fix.** `_estado_selector` (`migracion_deteccion.py:225-245`) exige, tras
comprobar directorio no-symlink, `_leer_registro(raiz, seleccion.campaña_id)` verdadero;
si no, devuelve `S3_DANGLING`. Reutiliza la misma definición de registro que ya usa el
clasificador (valida `Campaña` y `id == directorio`); no inventa predicado. Sin rescate
heurístico. También se marca `CORRUPTO` si el propio `seleccion_campana.json` es un symlink.

**Tests.**
- `test_selector_current` **corregido**: usa campaña registrada (`_fresca`), no legacy.
- `test_m2_selector_target_existente_sin_registro_es_dangling` (nuevo): dir existente sin
  `meta.json` ⇒ `S3_DANGLING`.
- `test_selector_dangling` (inexistente) y `test_selector_corrupto` (S2) se conservan.

**Sensitivity.** Quitar el bloque `registrado, _ = _leer_registro(...)` y devolver
`CURRENT` tras `is_dir()` ⇒ `test_m2_…_es_dangling` **RED**; restaurado ⇒ verde.

**Authority.** PLAN §5.3 (S1/S3); `estado/seleccion.py`.

**Boundary.** No selecciona target, no usa `campaña_activa`/`mtime`/otro directorio para
rescatar el selector.

## M-3 — symlink evidence leak

**Root cause.** Los lectores seguían symlinks (`_leer_blog_bytes`, `_leer_registro`,
`_leer_m_cruda`, y el delegado `_hay_entrada_autoritativa`), de modo que un symlink de A
hacia B contaminaba la clasificación de A (p. ej. `A/eventos.jsonl -> B/eventos.jsonl` ⇒ A
como L3).

**Product fix.**
- Guard estrecho `_hay_symlink_en_evidencia(dir_campana)` (`:142-153`): recorre la campaña
  con `os.walk(..., followlinks=False)` y detecta cualquier entrada symlink sin seguirla.
  Si hay symlink, `diagnosticar_storage` va a **fail-closed**: `L8_HISTORIA_CORRUPTA`,
  `corrupto=True`, `migrable=False` (rama `0` del clasificador), y **no** consulta
  `es_storage_nuevo_bootstrapeable`/`_hay_historia` (que seguirían links).
- Defensa en profundidad: `_leer_blog_bytes` y `_leer_m_cruda` devuelven no-evidencia y
  `_leer_registro` devuelve `(False, True)` si la ruta es symlink; `_es_fichero_regular`
  para `U`; se saltan sesiones symlink en L7/historia; `_hay_backup_de_campana` ignora
  backup base/manifest symlink. Política aplicada a **todos** los artefactos de evidencia
  de campaña, no solo `eventos.jsonl`.

**Tests.** `test_m3_symlink_eventos_no_es_evidencia`, `test_m3_symlink_meta_no_eleva_current`,
`test_m3_symlink_interno_fail_closed` (symlink interno), `test_m3_symlink_purity_y_aislamiento`
(fingerprint A+B idéntico, B intacto).

**Sensitivity.** Neutralizar `symlink_evidencia = False` ⇒
`test_m3_symlink_eventos_no_es_evidencia` **RED** (A vuelve a L3 por B); restaurado ⇒ verde.

**Authority.** encargo §36; aislamiento cross-campaña; path policy.

**Boundary.** Nunca se muta el symlink ni se “repara”; solo se rechaza como evidencia.

## M-4 — evidencia L6 (`campaña_activa`) no surfaceada

**Root cause.** `DiagnosticoStorage` no exponía la evidencia legacy `campaña_activa`
(FB-2); `selector_estado` modela el artefacto §5.3, no L6.

**Product fix.** `diagnosticar_storage` acepta un parámetro **keyword-only opcional**
`campaña_activa` (valor legacy observado) y lo expone en el nuevo campo
`DiagnosticoStorage.campaña_activa_legacy: str | None`. No introduce `ClaseStorage` nueva
(L6 es ortogonal). `campaña_activa` **no** es autoridad: no cambia `clase`, no elige target
y no rescata un selector dangling/corrupto. El dato solo se normaliza (cadena no vacía) y
se surfacea; puede coexistir `L3` + `campaña_activa_legacy`.

**Tests.** `test_m4_l3_sin_campaña_activa_l6_false`, `test_m4_l3_con_campaña_activa_l6_true`,
`test_m4_campaña_activa_no_es_autoridad_de_target`,
`test_m4_campaña_activa_no_rescata_selector_dangling`,
`test_m4_selector_current_mas_campaña_activa_conserva_ambos` (selector S1 y L6 coexisten,
sin ocultar la contradicción).

**Sensitivity.** Devolver `campaña_activa_legacy=None` ⇒
`test_m4_l3_con_campaña_activa_l6_true` **RED**; restaurado ⇒ verde.

**Authority.** `LEGACY-MATRIX §2 L6` + FB-2; `resolucion_campana.campaña_activa_legacy`.

**Boundary.** El valor lo aporta el caller (W2/W6). W1 no lee `config/proyecto.json`
(evita ampliar el root y la heurística); el caller que ya resuelve la campaña pasa el dato.

---

## L-1 / L-2 — TRACKED LOW (no corregidos)

- **L-1**: `interrupted=True` por manifest de backup sin “parte migrada”. No era blocker;
  owner probable **W5** (adjudicación física/journal). El guard M-3 no lo toca
  (`_hay_backup_de_campana` ahora además ignora backups symlink). Sigue **TRACKED LOW**.
- **L-2**: `L8` colapsa causas no-históricas de `RECOVERY_REQUIRED` (p. ej. `U INVALID`).
  No se corrige: PLAN permite L8 como umbrella fail-closed con flags. No se perdió
  información necesaria para W2 (sigue `corrupto=True` + `M v2 no admitido` en `motivos`).
  Sigue **TRACKED LOW**.

---

## Gates (reales)

```
pytest -q tests/test_migracion_deteccion_r1_06.py    -> 38 passed   (26 base + 12 nuevos)
pytest -q tests/test_backup_r1_06.py                 -> 23 passed
pytest -q tests/test_auditoria_guards_r1_05.py       -> 25 passed
audit guards (conjunto 6 ficheros)                   -> 141 passed
pytest -q                                            -> 3411 passed (3399 + 12)
ruff check src tests                                 -> All checks passed!
ruff format --check src tests                        -> 276 files already formatted
mypy src/dm_agent                                    -> Success: no issues found (93 files)
check_perfil / check_linea_base                      -> ✓ / ✓
```

Audit estático del producto y call-graph (`arranque`, `clasificacion_storage`, `seleccion`,
validadores): **0** primitivas de escritura.

Probe real read-only (`campaña_activa` = `campana_demo` de `config/proyecto.json`):
`campana_bench_a`, `campana_demo`, `campana_qa_turno`, `campana_tyr` ⇒ **4× L3**,
`L6='campana_demo'` en las cuatro, `sel=S0_AUSENTE`, `migrable=True`;
`TREE UNCHANGED: True` (49 ficheros). **No se forzó ningún resultado.**

## Final diff / boundary

- `git diff --cached --stat` ⇒ vacío (**0 staged**).
- `git diff --name-status` ⇒ vacío (**0 tracked modificados**).
- Dirty solo: `src/dm_agent/estado/migracion_deteccion.py`,
  `tests/test_migracion_deteccion_r1_06.py`, `.scratch/r1-06-impl/w1/`.
- `tests/_r1_06_harness.py` sin modificar.
- W2+ ausente (`migracion.py`, `adopcion_legacy.py`, `esquemas/migracion.py`,
  `migracion_transforms.py` no existen). Sin `001`, sin journal, sin writer nuevo.

## Self-check

```
M-1: CLOSED            (7 fronteras = CAMPOS_FRONTERA_V2)
M-2: CLOSED            (S1 exige registro; legacy -> S3)
M-3: CLOSED            (symlink evidence rejected/fail-closed)
M-4: CLOSED            (L6 surfaceado; campaña_activa no autoridad)
7 REAL FRONTIERS:      EXACT
SELECTOR LEGACY TARGET: NOT CURRENT
SYMLINK EVIDENCE LEAK:  BLOCKED
L6:                    SURFACED
campaña_activa:        LEGACY EVIDENCE ONLY / AUTHORITATIVE: NO
READ-ONLY:             YES
REAL STORAGE:          UNTOUCHED
W2+:                   ABSENT
STAGED:                0 / COMMIT: NONE
```
