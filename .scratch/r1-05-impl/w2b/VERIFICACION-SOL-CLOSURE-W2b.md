# VERIFICACIÓN SOL — MICRO CLOSURE REVIEW W2b (M-1/M-2/M-3)

Ticket: R1-05. Wave: **W2b**. Alcance: corrección de M-1/M-2/M-3 + no-regresión
directa de `inventario_productivo`, strict-to-EOF, `TestigoStorage` y boundary W2b/W3.
Reviewer: GPT-5.6 Sol (contexto fresco). Autoridad: kernel R1-05 + PLAN.

HEAD: `4051b6ec99e49de93972ea6796b18c2de9b99aa0`. `git status`: sólo
` M tests/test_r1_05_baseline.py` (cambio W2b previo) + untracked W2b.

**NO se editó. NO commit. NO W3. No se reabrió el review completo.**

---

## 1. RAW VERDICT

Las tres correcciones son **correctas y normativas**, con la frontera física/W3
intacta. `clasificar_autoritatividad` es clasificación **física** (autoritatividad +
forma), no un classifier W3. `inventario_productivo` sigue siendo la autoridad única.
Strict-to-EOF sin cambios. Los 11 tests M-3 son explícitos y los relevantes son
regression-sensibles. **0 Critical, 0 Moderate.** Minor de test no bloqueante.

---

## 2. M-1 — autoritativa / forma

**Código real** (`clasificacion_storage.py:218-252`):

```python
def clasificar_autoritatividad(tipo, nombre, datos) -> tuple[bool, str | None]:
    if tipo == "agregado" and nombre in {f"{n}.json" for n in NOMBRES_AGREGADO_ENTIDADES}:
        if _es_lista_vacia_bytes(datos):
            return False, FORMA_LISTA_VACIA
        return True, None
    if tipo == "stream":
        if datos == b"":
            return False, FORMA_STREAM_0_BYTES
        return True, None
    if tipo == "mixto" and nombre == "entradas.jsonl":
        if datos == b"": return False, FORMA_STREAM_0_BYTES
        return True, None
    if tipo == "raiz" and nombre == FICHERO_EVENTOS:
        if datos == b"": return False, FORMA_STREAM_0_BYTES
        return True, None
    return True, None
```

Constantes: `FORMA_LISTA_VACIA="lista_vacia"`, `FORMA_STREAM_0_BYTES="stream_0_bytes"`,
`FORMA_DIRECTORIO_SIN_ENTRADAS="directorio_sin_entradas"` (vocabulario literal de
NK8.5:2700-2701).

**Contraste con NK12.3 (tabla "vacío por clase"):**

| clase | kernel | código | veredicto |
|---|---|---|---|
| fichero por id (`fichas/`, `combates/`, `snapshots/`, `aventuras/`) | autoritativa **nunca** vacía (0 bytes/`{}`/`[]`/malformado ⇒ clase B) | `return True, None` (default) | conforme |
| agregado, sólo los 5 nombres reales | autoritativa salvo `[]` (y sólo `[]`) | `[]` ⇒ `False, lista_vacia`; resto ⇒ `True, None` | conforme |
| agregado, otro nombre | clase B por presencia | cae al default `True, None` | conforme |
| stream `E`/`N` | autoritativa salvo 0 bytes exactos | 0 bytes ⇒ `False, stream_0_bytes`; resto ⇒ `True, None` | conforme |
| directorio | vacío si no tiene entradas | no es `EntradaInventario` (el inventario enumera ficheros); P7 lo trata en `_hay_entrada_autoritativa` (skip dirs) | conforme |

**`directorio_sin_entradas`**: es un caso del **predicado P7**, no de una
`EntradaInventario` (el inventario sólo enumera ficheros). Verificado: `fichas/` y
`combates/` vacíos ⇒ `es_storage_nuevo_bootstrapeable == True` e inventario `{}`.
Que `FORMA_DIRECTORIO_SIN_ENTRADAS` esté definida y no usada por
`clasificar_autoritatividad` es correcto: ningún directorio fluye por ella.

**Snapshot coherente:** `_entrada_inventario` (`testigo.py:166-199`) hace **una**
`ruta_abs.read_bytes()` y de ese buffer deriva `bytes=len(datos)`, `sha256=_sha256_bytes(datos)`,
`sha256_cabecera=_sha256_cabecera(datos)`, `frontera_confirmada=_frontera_confirmada(clase, datos)`
y `autoritativa, forma = clasificar_autoritatividad(tipo_de_directorio(dir_rel), nombre, datos)`.
**No hay releído del artifact.** Probe: `pnj.json=b"[]"` ⇒ `bytes=2`,
`sha256==sha256(b"[]")`, `forma='lista_vacia'`, todos del mismo buffer.

**Probe (independiente, 6 entradas):**

| entrada | bytes | autoritativa | forma |
|---|---|---|---|
| `entidades/pnj.json`=`[]` | 2 | **False** | `lista_vacia` |
| `entidades/lugares.json`=`[{...}]` | — | True | None |
| `eventos.jsonl`=`""` | 0 | **False** | `stream_0_bytes` |
| `narrativa/entradas.jsonl`=`""` | 0 | **False** | `stream_0_bytes` |
| `fichas/tyr.json`=`""` | 0 | True | None |
| `combates/c1.json`=`{}` | 2 | True | None |

**Estado: M-1 CLOSED.**

## 3. `clasificar_autoritatividad` — boundary

Firma: `(tipo: TipoDirectorio, nombre: str, datos: bytes) -> tuple[bool, str | None]`.
- No recibe `EfectoPersistido` (0 imports en ambos ficheros).
- No devuelve `APPLIED`/`NOT_APPLIED`/`UNDECIDABLE`.
- No decide recovery/clean-abort/commit; no atribuye tail.
- Devuelve sólo hechos físicos: autoritatividad + forma normativa.
**Clasificación FÍSICA, no classifier W3. OK.**

## 4. M-2 — identidad exacta del target

**Código real** (`testigo.py:461`): `return any(ruta_rel == layout.get(clave) for clave in ("S_path", "N_path", "E_path"))`.
Sin `endswith`, basename, stem, subcadena, `resolve()`, ni cwd. La representación es
`ruta_rel` canónica relativa (str POSIX) y `layout` son rutas canónicas relativas
(NK8.5), así que la igualdad de strings es la identidad normativa.

## 5. Path collision probes (A-F)

`layout = {"N_path": "campañas/camp/narrativa/entradas.jsonl", "E_path": "campañas/camp/eventos.jsonl"}`

| probe | ruta_rel | resultado | esperado |
|---|---|---|---|
| A target exacto | `campañas/camp/narrativa/entradas.jsonl` | **True** | True |
| B misma basename otro dir | `campañas/camp/fichas/entradas.jsonl` | **False** | False |
| C sufijo con prefijo extra | `otra/campañas/camp/narrativa/entradas.jsonl` | **False** | False |
| D near-collision fichas/ | `campañas/camp/fichas/entradas.jsonl` | **False** | False |
| E campaña vecina | `campañas/OTRA/narrativa/entradas.jsonl` | **False** | False |
| F exacto canónico | `campañas/camp/narrativa/entradas.jsonl` | **True** | True |
| basename desnudo | `entradas.jsonl` | **False** | False |
| E_path exacto | `campañas/camp/eventos.jsonl` | **True** | True |

**Otros `endswith` adjudicados (fuera de M-2, no participan en identidad del target):**
`testigo.py:80` (`es_artefacto_protocolario_no_autoritativo`, sufijo `.tmp` de filename),
`testigo.py:154` (`_id_logico`, extensión `.json` de filename), `testigo.py:408`
("M apareció", rama inalcanzable: `M` nunca entra en `inventario_productivo`). Ninguno
decide identidad del stream objetivo. **Fuera de scope.**

**Estado: M-2 CLOSED.**

## 6. M-3 — tests

11 tests nuevos en `tests/test_inventario_testigo.py` con `expected` **explícito y
kernel-derivado** (literales `"lista_vacia"`/`"stream_0_bytes"`/`True`/`False`/`None`),
sin calcular el esperado con `clasificar_autoritatividad` (no tautológicos):

- A `test_autoritatividad_agregado_vacio`; B `test_autoritatividad_stream_0_bytes`;
  C `test_autoritatividad_entidad_no_vacia`/`_fichero_por_id_cero_bytes`/`_agregado_nombre_no_real`;
  D `test_autoritatividad_stream_no_vacio`; E `test_stream_objetivo_near_collision_no_exento`/
  `_suffix_no_exento`; F `test_stream_objetivo_identidad_exacta`;
  regresión `test_regresion_testigo_identico_tras_m1`/`_cambio_fisico_tras_m1`.

**Regression-sensitivity (probado simulando el código anterior, sin editar):**
- Tests A/B: con `autoritativa=True` hardcoded ⇒ `(True, None)` ≠ `(False,'lista_vacia')`/
  `(False,'stream_0_bytes')` ⇒ **FAIL** (confirmado).
- Test E-bis (`test_stream_objetivo_suffix_no_exento`): con `endswith`, `otra/{target}`
  ⇒ **True** (esperado `False`) ⇒ **FAIL** (confirmado).
- Test E (near-collision canónico): pasa en ambos códigos (el `endswith` de un path
  completo no exime `fichas/entradas.jsonl`); es adversarial válido pero no
  regression-sensible por sí solo — la sensibilidad la porta E-bis.

**Estado: M-3 CLOSED.**

## 7. `verificar_testigo` no-regression

M-1 **no** convierte NO autoritativa en "ignorar entrada": `pnj.json == []` sigue
presente en el inventario con `bytes=2`, `sha256` y `forma='lista_vacia'`. La
comparación de NK8.5 (`_CAMPOS_COMPARADOS`) no cambió. Probes: mismo disco ⇒ `OK`
(`test_regresion_testigo_identico_tras_m1`); `[] → {}` misma longitud ⇒ `ROTO`
(`test_regresion_testigo_cambio_fisico_tras_m1`). Sin clean-abort, sin
`APPLIED`/`NOT_APPLIED`/`UNDECIDABLE`.

## 8. Inventory authority

`rg 'def .*inventario|inventario_' src/dm_agent` ⇒ en `estado/` sólo
`inventario_productivo` (más `_entrada_inventario` helper). El resto son tools
(`herramientas/inventario.py`) y patrones de selección, ajenos. `clasificar_autoritatividad`
es un helper de clasificación física, **no** una segunda autoridad de inventario
(no enumera el disco; recibe bytes ya leídos). `test_autoridad_unica_de_inventario` verde.

## 9. Strict-EOF smoke

`validacion_estricta.py` sin cambios (mtime 06:57 < corrección 07:33). Smoke:
prefijo válido + tail truncado ⇒ `TRUNCADO` (fail-closed). Sin regresión.

## 10. W3 boundary

`rg 'validar_U|atribuir_tail|APPLIED|NOT_APPLIED|UNDECIDABLE|clean.abort|recovery|commit|EfectoPersistido|aborto'`
en `testigo.py` + `clasificacion_storage.py` ⇒ sólo 2 hits, ambos **docstring de
boundary** (`testigo.py:16` menciona `inventario_para_recovery` como prohibido;
`testigo.py:22` menciona los tres estados como W3). Cero lógica semántica W3.
0 `validar_U`, 0 `atribuir_tail`, 0 classifiers W3.

## 11. Gates

| gate | resultado |
|---|---|
| `pytest tests/test_inventario_testigo.py tests/test_clasificacion_storage.py -q` | **65 passed** |
| 5 ficheros W2b | **112 passed** |
| `ruff check .` | All checks passed |
| `mypy src/dm_agent` | Success: no issues found in 69 source files |
| `python scripts/check_linea_base.py` | ✓ válido |
| `python scripts/check_perfil.py` | ✓ válido |
| `pytest -q` | **2327 passed** |

## 12-15. Findings / Critical / Moderate / Minor

- **Findings**: ninguno nuevo que derive de M-1/M-2/M-3.
- **Critical**: 0.
- **Moderate**: 0.
- **Minor** (no bloqueante, no requiere corrección): `FORMA_DIRECTORIO_SIN_ENTRADAS`
  definida y no usada por `clasificar_autoritatividad` (correcto: ningún directorio
  fluye por ella); el test E (near-collision canónico) no es regression-sensible por
  sí solo, pero es adversarial válido y E-bis porta la sensibilidad.

## 16. Adjudicated verdict

M-1 CLOSED · M-2 CLOSED · M-3 CLOSED. `clasificar_autoritatividad` = clasificación
física (no classifier W3). `inventario_productivo` = autoridad única. Strict-to-EOF
intacto. 0 `validar_U` / 0 `atribuir_tail` / 0 classifiers W3. 0 Critical, 0 Moderate.

---

## HARD STOP

**R1-05 W2b CLOSURE APROBADO**

**M-1 / M-2 / M-3 CERRADOS**

**VALIDACIÓN FÍSICA AUTORITATIVA APROBADA**

**INVENTARIO_PRODUCTIVO AUTORITATIVO APROBADO**

**TESTIGOSTORAGE FÍSICO APROBADO**

**0 VALIDAR_U / 0 ATRIBUIR_TAIL / 0 CLASSIFIERS W3**

**W3 BOUNDARY INTACTO**

**LISTO PARA COMMIT W2b**

NO commit.
NO W3.
