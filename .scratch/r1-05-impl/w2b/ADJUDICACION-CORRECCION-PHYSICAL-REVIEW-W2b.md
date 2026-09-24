# ADJUDICACIÓN — CORRECCIÓN POST PHYSICAL VALIDATION REVIEW W2b

Ticket: R1-05. Wave: **W2b**. Corrección de los 3 Moderate adjudicados por el
Physical Validation Review (`VERIFICACION-SOL-PHYSICAL-VALIDATION-REVIEW-W2b.md`,
NO modificado). 0 Critical. Sin ampliar scope. Sin W3, sin commit.

HEAD base: `4051b6ec99e49de93972ea6796b18c2de9b99aa0`.

---

## Alcance

Sólo se corrigieron M-1, M-2 y M-3. Todo lo demás del review se considera CERRADO y
no se reabrió. No se tocaron Minors.

## Archivos modificados en la corrección

- `src/dm_agent/estado/clasificacion_storage.py` — M-1: `clasificar_autoritatividad`
  (tabla NK12.3, ÚNICA autoridad), constantes `FORMA_*`, `tipo_de_directorio`,
  `_es_lista_vacia_bytes`; `_entrada_autoritativa_por_tipo` delega en la nueva función.
- `src/dm_agent/estado/testigo.py` — M-1: `_entrada_inventario` deriva
  `autoritativa`/`forma` de `clasificar_autoritatividad` sobre los mismos bytes; M-2:
  `_es_stream_objetivo` con igualdad exacta.
- `tests/test_inventario_testigo.py` — M-3: 11 tests nuevos.

`src/dm_agent/estado/validacion_estricta.py`, W2a (`io.py`), schemas W1 y W0b **sin
tocar**.

---

## M-1 CLOSED — `autoritativa` / `forma` por la tabla NK12.3

**Defecto (review):** `_entrada_inventario` hardcodeaba `autoritativa=True` y nunca
poblaba `forma`. NK12.3 dice que `entidades/<n>.json == []` y un stream de 0 bytes
**no** son autoritativos; NK8.5 define `autoritativa` ("clasificada por la tabla") y
`forma` ("forma exacta cuando la entrada es NO autoritativa: `lista_vacia`,
`stream_0_bytes`, `directorio_sin_entradas`").

**Corrección:** `clasificar_autoritatividad(tipo, nombre, datos) -> (autoritativa, forma)`
en `clasificacion_storage.py` es la ÚNICA autoridad de la tabla. `_entrada_inventario`
la invoca sobre los **mismos bytes** (`read_bytes()` único) que producen
`bytes`/`sha256`/`sha256_cabecera`/`frontera_confirmada` ⇒ una sola observación.
`FORMA_LISTA_VACIA = "lista_vacia"`, `FORMA_STREAM_0_BYTES = "stream_0_bytes"`,
`FORMA_DIRECTORIO_SIN_ENTRADAS = "directorio_sin_entradas"` (vocabulario del kernel).

**Política de inclusión intacta:** una entrada NO autoritativa **sigue en el
inventario** con sus observables físicos. M-1 cambia el observable normativo, no la
inclusión.

**Probe (independiente):**

| entrada | bytes | autoritativa | forma |
|---|---|---|---|
| `entidades/pnj.json` = `[]` | 2 | **False** | `lista_vacia` |
| `eventos.jsonl` = `""` | 0 | **False** | `stream_0_bytes` |
| `narrativa/entradas.jsonl` = `""` | 0 | **False** | `stream_0_bytes` |
| `fichas/tyr.json` = `{}` | 2 | True | None |
| `entidades/pnj2.json` = `{}` (nombre no real) | 2 | True | None |
| `combates/c1.json` = `{}` | 2 | True | None |

**Tests:** `test_autoritatividad_agregado_vacio`, `test_autoritatividad_stream_0_bytes`,
`test_autoritatividad_entidad_no_vacia`, `test_autoritatividad_stream_no_vacio`,
`test_autoritatividad_fichero_por_id_cero_bytes`,
`test_autoritatividad_agregado_nombre_no_real`.

**Estado: M-1 CLOSED.**

---

## M-2 CLOSED — identidad EXACTA del stream objetivo

**Defecto (review):** `_es_stream_objetivo` usaba
`ruta_rel.endswith(ruta_layout) or ruta_rel == ruta_layout`, un eximente por sufijo
que podía eximir un artefacto ajeno del control de crecimiento bajo un `layout` no
canónico.

**Corrección:** la excepción se activa **sólo** por identidad canónica exacta:

```python
return any(ruta_rel == layout.get(clave) for clave in ("S_path", "N_path", "E_path"))
```

Sin `endswith`, basename, stem, subcadena, `resolve()` ni dependencia del cwd. La
representación ya es `ruta_rel` canónica relativa (str POSIX) y `layout` son rutas
canónicas relativas (NK8.5), así que la igualdad de strings es la identidad
normativa.

**Probe (independiente):** `layout = {"N_path": "campañas/camp/narrativa/entradas.jsonl"}`

| ruta_rel | antes (`endswith`) | ahora (exacto) |
|---|---|---|
| `campañas/camp/narrativa/entradas.jsonl` (target) | True | **True** |
| `campañas/camp/fichas/entradas.jsonl` (near-collision) | True | **False** |
| `otra/campañas/camp/narrativa/entradas.jsonl` (sufijo) | True | **False** |
| `entradas.jsonl` (basename) | True | **False** |

Con `layout` no canónico (`"entradas.jsonl"`): sólo `"entradas.jsonl"` exacto ⇒ True;
`campañas/camp/narrativa/entradas.jsonl` ⇒ False. Sin exención amplia.

**Tests:** `test_stream_objetivo_identidad_exacta`,
`test_stream_objetivo_near_collision_no_exento`, `test_stream_objetivo_suffix_no_exento`.

**Estado: M-2 CLOSED.**

---

## M-3 CLOSED — tests de la propiedad normativa

**Defecto (review):** `autoritativa`/`forma` carecían de cobertura.

**Corrección:** 11 tests nuevos en `tests/test_inventario_testigo.py`:

- A: `test_autoritatividad_agregado_vacio` (`[]` ⇒ inventariada, `False`, `lista_vacia`).
- B: `test_autoritatividad_stream_0_bytes` (`E`/`N` 0 bytes ⇒ `False`, `stream_0_bytes`).
- C: `test_autoritatividad_entidad_no_vacia`, `test_autoritatividad_fichero_por_id_cero_bytes`,
  `test_autoritatividad_agregado_nombre_no_real` (autoritativas ⇒ `True`, `None`).
- D: `test_autoritatividad_stream_no_vacio` (`True`, `None`).
- E: `test_stream_objetivo_near_collision_no_exento`, `test_stream_objetivo_suffix_no_exento`.
- F: `test_stream_objetivo_identidad_exacta`.
- Regresión: `test_regresion_testigo_identico_tras_m1` (mismo disco ⇒ `OK`),
  `test_regresion_testigo_cambio_fisico_tras_m1` (`[]` → `{}`, misma longitud ⇒ `ROTO`).

Los `expected` de contenido físico se derivan de `hashlib`/bytes escritos manualmente,
no de la implementación bajo prueba (no tautológicos). Los dos tests de regresión usan
`inventario_productivo` como medida del BEGIN (es lo que hará W4), verificando que la
comparación exacta sigue coincidiendo/discordando correctamente.

**Estado: M-3 CLOSED.**

---

## Autorreview

1. **No queda `autoritativa=True` hardcoded:** `rg 'autoritativa=True' src/dm_agent/estado/testigo.py`
   ⇒ 0 hits.
2. **`forma` se puebla sólo en los estados que el kernel define:** `forma=forma` en
   `_entrada_inventario`; valores `lista_vacia`/`stream_0_bytes` (y `directorio_sin_entradas`
   definido pero no usado porque los directorios no son entradas de fichero del inventario).
3. **`endswith` en `testigo.py` adjudicados:**
   - L80 `es_artefacto_protocolario_no_autoritativo` → sufijo `.tmp` de **filename** (correcto).
   - L154 `_id_logico` → extensión `.json` de **filename** (correcto).
   - L408 "M apareció" → `endswith(estado_partida.json)`; **fuera de M-2** y **no
     load-bearing**: `M` nunca entra en `inventario_productivo` (excluido en la raíz),
     luego la rama es inalcanzable. No se tocó (scope).
4. **Identidad del target exacta:** confirmado por probe y tests E/F.
5. **`inventario_productivo` sigue siendo la única autoridad:** `test_autoridad_unica_de_inventario`
   verde; `rg 'def inventario' src/dm_agent/estado` ⇒ sólo `inventario_productivo`.
6. **Strict-to-EOF no cambió:** `validacion_estricta.py` sin tocar; probe
   truncado/garbage/binario ⇒ `TRUNCADO`/`INVALIDO`/`TRUNCADO`.
7. **W3 boundary intacto:** `rg 'validar_U|atribuir_tail|APPLIED|NOT_APPLIED|UNDECIDABLE'
   src/dm_agent/estado` ⇒ sólo la mención de boundary en `testigo.py:22`.
8. **`git diff`:** sólo `tests/test_r1_05_baseline.py` (cambio W2b previo) + los 8
   untracked W2b. `io.py`/schemas/W0b sin tocar.

## Gates

| gate | resultado |
|---|---|
| `pytest tests/test_inventario_testigo.py tests/test_clasificacion_storage.py -q` | **65 passed** |
| 5 ficheros W2b | **112 passed** |
| W2a (`test_io_durable*.py`) | 41 passed |
| W1 (`test_unidad_schemas_fronteras`/`test_turno_pendiente_schema`/`test_estado_partida_v2`) | 56 passed |
| `ruff check .` | All checks passed |
| `mypy src/dm_agent` | Success: no issues found in 69 source files |
| `python scripts/check_linea_base.py` | ✓ válido |
| `python scripts/check_perfil.py` | ✓ válido |
| `ruff format --check .` | 32 would-reformat (preexistentes; no creció) |
| `pytest -q` | **2327 passed** (2316 + 11) |

## Resultado

- **M-1 CLOSED**
- **M-2 CLOSED**
- **M-3 CLOSED**
- 0 Critical conocidos. 0 Moderate conocidos.
- `inventario_productivo` sigue siendo autoridad única.
- 0 `validar_U` / 0 `atribuir_tail` / 0 classifiers W3.
- W3 boundary intacto.
- **NO commit. NO W3.**
