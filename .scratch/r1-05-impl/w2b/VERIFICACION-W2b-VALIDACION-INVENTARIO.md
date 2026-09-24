# VERIFICACIÓN W2b — VALIDADORES ESTRICTOS + TESTIGO + CLASIFICACIÓN DE STORAGE

Ticket: R1-05. Wave: W2b del PLAN aprobado
`doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`.
Autoridad normativa ÚNICA: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (kernel).
La SPEC v9 (`doc/specs/2026-09-21-…`) es histórica/no normativa.

---

## 0. HEAD inicial

```
$ git rev-parse HEAD
4051b6ec99e49de93972ea6796b18c2de9b99aa0
$ git log -6 --oneline
4051b6e test: registra evidencia de cierre W2a R1-05
ad77afa feat: añade primitivas durables de filesystem para R1-05
7aed01e test: registra evidencia de cierre W1b R1-05
74f9485 feat: añade TurnoPendiente y efectos persistidos de R1-05
09e4292 test: registra evidencia de cierre W1a R1-05
419121b feat: añade EstadoPartida v2 y fronteras de R1-05
```

`git status --short`: 0 tracked modifications. Untracked preexistentes preservados.

---

## 1. Mapa normativo (PASO 0)

| cláusula kernel | primitive W2b | input | observable físico | output | error / fail-closed | test |
|---|---|---|---|---|---|---|
| NK11.4 detectores `E` (1,1-bis,2,3,4,5,6) | `validar_eventos_estricto` | ruta `E` + `E_campaña` | bytes reales a EOF; líneas físicas | `ResultadoValidacionE` | `INVALIDO`/`VERSION_NO_SOPORTADA`/`TRUNCADO`/`BYTES_EXTRA`/`DUPLICADO`/`DIVERGENTE`/`ESPERADO_AUSENTE` | `test_validacion_estricta_eventos.py` |
| NK11.4 `E` ausente | idem | ruta inexistente | ausencia | `VACIO` | no se crea fichero | idem |
| NK11.4 pasos 1-8 `S` | `validar_sesion_estricto` | ruta `S` + `S_campaña` + `frontera` | bytes a EOF; prefijo `[0:frontera]` | `ResultadoValidacionS` | `AUSENTE`/`TRUNCADO`/`BYTES_EXTRA`/`NO_UTF8`/`TRUNCADO_SIN_NL`/`LINEA_VACIA`/`NO_OBJETO`/`REGISTRO_SIN_TIPO`/`TIPO_DESCONOCIDO`/`FORMA_REGISTRO`/`SESION_AJENA`/`APERTURA_DUPLICADA`/`APERTURA_NO_PRIMERA` | `test_validacion_estricta_sesion.py` |
| NK11.4 narrativa | `validar_narrativa_estricta` | ruta `N` + `N_campaña` + `frontera` | bytes a EOF; `EntradaNarrativa` por línea | `ResultadoValidacionN` | `NO_ENTRADA`/`ENTRADA_AJENA`/`VERSION_NO_SOPORTADA`/`DESTINO_NO_ESTRUCTURADO`/… | `test_validacion_estricta_narrativa.py` |
| NK11.4-bis (A) | los tres validadores anteriores | — | integridad física a EOF, **sin mirar la frontera como veredicto** | OK/ROTO | fail-closed | los tres ficheros de tests |
| NK8.5 / NK12.3 (4) | `inventario_productivo(scope)` | raíz storage + `scope` campaña | entradas reales de directorio | `dict[ruta_rel → EntradaInventario]` ordenado | fail-closed (no mapa parcial) | `test_inventario_testigo.py` |
| NK8.5 / NK11.3 / N33 | `es_artefacto_protocolario_no_autoritativo(path)` | ruta relativa | — | bool (regla FIJA derivada) | — | `test_inventario_testigo.py` |
| NK8.5 | `verificar_testigo(c, U)` | raíz + `U` con `TestigoStorage` | inventario actual vs `medida_en_begin.inventario` | `OK`/`ROTO` | ROTO exacto | `test_inventario_testigo.py` |
| NK12.3 | `CONTRATO_DE_DIRECTORIOS` | — | constante | tabla (dir, tipo) | — | `test_clasificacion_storage.py` |
| NK12.3 S0-S5 | `clase_sesion(raiz, sid)` | raíz + sid | bytes de `sesiones/<sid>.jsonl` | `SIN_HISTORIA`/`HISTORIA`/`INDETERMINADA` | fail-closed (INDETERMINADA) | `test_clasificacion_storage.py` |
| NK12.3 P1-P8/P6′ | `es_storage_nuevo_bootstrapeable(raiz, campaña_id)` | raíz + campaña | disco real | bool | False ante ambigüedad | `test_clasificacion_storage.py` |

### Distinción explícita VALIDADOR FÍSICO vs CLASIFICADOR SEMÁNTICO

- **Validador físico** (W2b): responde «¿el artefacto está íntegro físicamente hasta EOF?».
  Nombres: `validar_eventos_estricto`, `validar_sesion_estricto`, `validar_narrativa_estricta`,
  `inventario_productivo`, `verificar_testigo`, `clase_sesion`, `es_storage_nuevo_bootstrapeable`.
- **Clasificador semántico** (W3, NO en W2b): responde «¿este EfectoPersistido está
  APPLIED/NOT_APPLIED/UNDECIDABLE?» o «¿a qué unidad pertenece esta cola?». Nombres reservados:
  `validar_U`, `atribuir_tail`, `clasificar_prueba_evento`, `clasificar_append`, `clasificar_create`,
  `clasificar_residuo104`, `frontier_objetivo_esperado`, `construir_snapshot_aplicado`,
  `verificar_commit_event_confirmado`.

W2b **no** importa `EfectoPersistido` ni emite `APPLIED`/`NOT_APPLIED`/`UNDECIDABLE`.

---

## 2. Rutas reales del storage (PASO 2)

Verificadas en el árbol, no asumidas:

| artefacto | ruta canónica relativa REAL | fuente |
|---|---|---|
| `M` | `campañas/<c>/estado_partida.json` | `estado/gestor.py:36` |
| `E` | `campañas/<c>/eventos.jsonl` | `estado/eventos.py:42,47` |
| `N` | `campañas/<c>/narrativa/entradas.jsonl` | `memoria/narrativa.py:20,48,55` |
| `S` | `sesiones/<sid>.jsonl` (GLOBAL, hermano de `campañas/`) | `persistencia/sesion.py:222` |
| `fichero_por_id` | `campañas/<c>/fichas/<id>.json`, `combates/<id>.json`, `snapshots/*`, `aventuras/<id>/meta.json` | `estado/gestor.py:41-43`, `estado/combate.py:26` |
| `agregado` | `campañas/<c>/entidades/<nombre>.json` | `memoria/entidades.py:35` |
| protocolo | `campañas/<c>/turno_pendiente.json`, `transicion_pendiente.json`, `.{nombre}.{uuid}.tmp` | NK8.5 |

**`sesiones/` NO se anida dentro de la campaña.** El inventario lo trata como scope global por layout
(`campaña_id=None` en su `ArtifactRef`, NK1.5-ter).

---

## 3. `validar_eventos_estricto` — hasta EOF

Firma: `validar_eventos_estricto(ruta_eventos, *, E_campaña) -> ResultadoValidacionE`.

- Lee el fichero **entero en bytes** (`read_bytes`), nunca un lector tolerante.
- Ausencia ⇒ `VACIO` (no se hace `stat` a ciegas ni se crea el fichero).
- Si no termina en `\n` (y hay bytes) ⇒ `TRUNCADO` (detector 2).
- Línea vacía intermedia ⇒ `INVALIDO` (línea no parseable, detector 1).
- JSON inválido en cualquier línea (incluida la última) ⇒ `INVALIDO(nº de línea)`.
- `version_schema != 1` ⇒ `VERSION_NO_SOPORTADA`.
- `id` duplicado ⇒ `DUPLICADO`; mismo `id` con payload distinto ⇒ `DIVERGENTE`.
- `commit_event_id` esperado ausente ⇒ `ESPERADO_AUSENTE`.
- **`BYTES_EXTRA` es una MEDIDA, no un veredicto** (detector 3): sólo se emite si el kernel/W2b lo
  asigna. La adjudicación de la cola es de W3.

## 4. Tolerant vs authoritative

| lector | propósito | autoridad |
|---|---|---|
| `RegistroEventosEstado._lineas_crudas` (omite líneas ilegibles) | **reparación** R0-03 | tolerante, NO autoritativo |
| `GestorMemoriaNarrativa.listar_entradas` | contexto/lectura | tolerante |
| `validar_eventos_estricto` (W2b) | gate de recovery (NK8.3 paso 0.b) | **AUTORITATIVO** |
| `validar_sesion_estricto` (W2b) | idem | **AUTORITATIVO** |
| `validar_narrativa_estricta` (W2b) | idem | **AUTORITATIVO** |

Los lectores tolerantes **no** se modifican (siguen teniendo su propósito). W2b **no** los sustituye.

## 5. Byte offsets

Todo offset/longitud en W2b es **byte offset** sobre bytes reales: `len(bytes)` / `read_bytes()[a:b]`.
Prohibido `len(text)`. Cubierto con UTF-8 multibyte en los tests de `S`/`N`/`E`.

## 6. Hashes

Cuando W2b calcula huellas (`EntradaInventario.sha256`, `sha256_cabecera`) lo hace sobre los **bytes
exactos** del artefacto (`hashlib.sha256(bytes)`), sin normalizar newlines/encoding/whitespace y sin
reserializar objetos.

## 7. Header validation

`validar_sesion_estricto` valida el header REAL de sesión: `{"tipo":"sesion","campaña_id":…,
"timestamp":…}`, **sin** `sesion_id` (verificado en `persistencia/sesion.py:234-237`). W2b **no**
exige `session_id` en la cabecera ni lo inventa. `clase_sesion` usa la **primera línea física** y
respeta la distinción de `campaña_de_apertura` (histórica sin cabecera ⇒ `HISTORIA`, no `None`).

## 8. `inventario_productivo` — autoridad única

Firma: `inventario_productivo(raiz_storage, *, scope) -> dict[str, EntradaInventario]`.

- Enumera el **disco** vía `CONTRATO_DE_DIRECTORIOS`, sin glob de ids esperados.
- Filtra con la regla FIJA `es_artefacto_protocolario_no_autoritativo(path)`.
- Orden canónico por `ruta_rel` (dict de Python preserva orden de inserción; se construye ordenado).
- Fail-closed: directorio ilegible / entrada no legible ⇒ excepción, nunca mapa parcial.
- **UNA sola** función de inventario. `rg 'inventario_' src/dm_agent tests` → sólo `inventario_productivo`
  (y `inventario_productivo` invocada desde `verificar_testigo`/tests).

## 9. `TestigoStorage` mapping

`inventario_productivo` devuelve `EntradaInventario` con: `ruta_rel`, `kind`, `id_logico`,
`campaña_id`, `clase_artefacto`, `existe`, `bytes`, `sha256` (obligatoria si existe),
`sha256_cabecera` (cuando la clase la define), `frontera_confirmada`, `forma`, `autoritativa`.
`verificar_testigo` compara **exactamente** `current == medida_en_begin.inventario` (misma longitud
con distinto `sha256` ⇒ `ROTO`, N23).

## 10. Temp / residue policy

- Los `.tmp` de publicación (`.<nombre>.<uuid>.tmp`) son **artefactos de protocolo** ⇒ excluidos del
  inventario por ROL (`es_artefacto_protocolario_no_autoritativo`).
- W2b **no borra** residuos: sólo observa.
- `turno_pendiente.json` / `transicion_pendiente.json` (P abierto por esta unidad) ⇒ excluidos por ROL.

## 11. Tests adversariales

`test_validacion_estricta_eventos.py`: vacío, 1 evento, varios, UTF-8 multibyte, línea truncada EOF,
JSON inválido medio/final, bytes basura tras el último evento, newline final presente/ausente,
schema inválido, línea en blanco, offset/longitud física exactos, prefix bytes exactos.

`test_validacion_estricta_sesion.py`: frontera, UTF-8, forma por tipo, apertura duplicada/no-primera,
`SESION_AJENA`, `S` ausente ⇒ fail-closed, header sin `sesion_id` ⇒ válido.

`test_validacion_estricta_narrativa.py`: `NO_ENTRADA`, `ENTRADA_AJENA`, `DESTINO_NO_ESTRUCTURADO`,
frontera, UTF-8.

`test_inventario_testigo.py`: storage vacío, 1 artefacto, varios, orden de creación distinto ⇒ mismo
inventario, nested, ruido incluido/excluido, temp residue, unicode, segunda ejecución idéntica,
mutación ⇒ cambio exacto, misma longitud distinto sha256 ⇒ ROTO, truncado/crecido/desaparecido ⇒ ROTO,
sesión objetivo nueva permitida, autoridad única.

`test_clasificacion_storage.py`: `clase_sesion` S0-S5; P1-P8; bootstrap por campaña (sesión de otra
campaña no bloquea; misma campaña bloquea; histórica sin cabecera bloquea; INDETERMINADA bloquea).

## 12. W2a regression

W2a primitivas intactas (`fsync_dir`, `crear_pending_durable_exclusivo`,
`actualizar_pending_atomico_durable`, `eliminar_pending_durable`, `_escribir_bytes_durables`,
`longitud_fisica`). W2b **no** añade funciones a `estado/io.py`: los validadores leen directamente con
`Path.read_bytes`/`read_text`. 0 writes productivos.

## 13. W3 boundary

0 `validar_U`, 0 `atribuir_tail`, 0 `APPLIED`/`NOT_APPLIED`/`UNDECIDABLE`, 0 clasificadores, 0
`NAMESPACE_R1_05`, 0 coordinadores, 0 writers.

## 14. Writer activation

0 writers R1-05 activados. 0 coordinadores R1-05 activados.

## 15-bis. Corrección post Physical Validation Review (M-1/M-2/M-3)

Tras el Physical Validation Review (0 Critical, 3 Moderate), se corrigieron los tres
Moderate **sin ampliar scope**:

- **M-1 CLOSED** — `EntradaInventario.autoritativa`/`forma` ahora se derivan de la
tabla NK12.3 (`clasificar_autoritatividad` en `clasificacion_storage.py`), sobre los
**mismos bytes** leídos una vez. `entidades/<n>.json == []` ⇒ `autoritativa=False,
forma='lista_vacia'`; stream 0 bytes ⇒ `autoritativa=False, forma='stream_0_bytes'`.
La entrada **sigue en el inventario** con sus observables físicos.
- **M-2 CLOSED** — `_es_stream_objetivo` usa igualdad **exacta** de `ruta_rel` contra
`testigo.layout`; sin `endswith`/basename/stem/sufijo.
- **M-3 CLOSED** — 11 tests nuevos en `tests/test_inventario_testigo.py` congelan
autoritatividad/forma por clase, la identidad exacta del stream objetivo
(near-collision) y la regresión de `verificar_testigo`.

Detalle en `ADJUDICACION-CORRECCION-PHYSICAL-REVIEW-W2b.md`.

## 15. Gates

| gate | comando | resultado |
|---|---|---|
| tests W2b | `pytest tests/test_validacion_estricta_*.py tests/test_inventario_testigo.py tests/test_clasificacion_storage.py -q` | **101 passed** |
| W2a regression | `pytest tests/test_io_durable.py tests/test_io_durable_crash.py -q` | verde (no tocado) |
| W1 schemas | `pytest tests/test_unidad_schemas_fronteras.py tests/test_turno_pendiente_schema.py tests/test_estado_partida_v2.py -q` | verde |
| suite completa | `pytest -q` | **2327 passed** (baseline 2216 + 111) |
| lint | `ruff check .` | All checks passed |
| type-check | `mypy src/dm_agent` | Success: no issues found in 69 source files |
| línea base | `python scripts/check_linea_base.py` | ✓ válido |
| perfil | `python scripts/check_perfil.py` | ✓ válido |
| format | `ruff format --check .` | 32 would-reformat (preexistentes; conteo no creció) |

## 16. Ficheros

**Nuevos (producto):**
- `src/dm_agent/estado/validacion_estricta.py`
- `src/dm_agent/estado/testigo.py`
- `src/dm_agent/estado/clasificacion_storage.py`

**Nuevos (tests):**
- `tests/test_validacion_estricta_eventos.py` (18 tests)
- `tests/test_validacion_estricta_sesion.py` (18 tests)
- `tests/test_validacion_estricta_narrativa.py` (11 tests)
- `tests/test_inventario_testigo.py` (35 tests; 11 nuevos tras la corrección M-1/M-2/M-3)
- `tests/test_clasificacion_storage.py` (30 tests)

**Modificado:**
- `tests/test_r1_05_baseline.py` — retirado `inventario_productivo` del inventario de
  símbolos ausentes (W2b lo introduce legítimamente). `validar_U`/`atribuir_tail`
  permanecen (W3).

## 17. Autorreview

1. **Strict validator llega a EOF**: `validar_eventos_estricto` lee el fichero
   entero en bytes; una cola corrupta (`TRUNCADO`/`INVALIDO`) se detecta. Probe
   adversarial: `good + b'{"truncado'` ⇒ `TRUNCADO`; `good + b'garbage\n'` ⇒
   `INVALIDO`; `good + b'\x00\x01\x02'` ⇒ `TRUNCADO`. Un lector tolerante los
   ignoraría; el estricto no.
2. **Corrupción final no se ignora**: cubierto (arriba).
3. **Offsets son bytes**: `longitud_fisica == len(bytes reales)`; test con UTF-8
   multibyte que distingue bytes de codepoints.
4. **Hashes sobre bytes físicos**: `sha256` de `read_bytes()`, sin normalizar.
5. **Inventario determinista**: orden canónico por `ruta_rel`; test de orden de
   creación distinto ⇒ mismo inventario.
6. **Una sola autoridad de inventario**: `test_autoridad_unica_de_inventario`.
7. **0 writes productivos**: `rg` de `write_bytes|write_text|os.write|os.replace|
   os.link|os.unlink|fsync` en los tres módulos W2b ⇒ 0 hits.
8. **0 `validar_U`**, **0 `atribuir_tail`**, **0 `NAMESPACE_R1_05`**, **0
   clasificadores**: `rg` ⇒ 0 hits.
9. **W2a primitives intactas**: `git diff --name-only` no incluye `io.py`.
10. **Schemas W1 intactos**: `git diff --name-only` no incluye `esquemas/`.

## 18. W3 boundary / writer activation

- 0 writers R1-05 activados.
- 0 coordinadores R1-05 activados.
- `validar_U`, `atribuir_tail`, clasificadores, `NAMESPACE_R1_05`: ausentes.
- W2b **no** importa `EfectoPersistido` ni emite `APPLIED`/`NOT_APPLIED`/`UNDECIDABLE`.

## 19. Deviations / Critical / Moderate conocidos

- **Deviación menor (adjudicada)**: `verificar_testigo` incluye la excepción
  declarada del stream OBJETIVO (S/N/E del `layout`) y de la sesión objetivo,
  decidida por identidad de ruta/id (no por clasificación de efecto). Es la única
  excepción que el kernel declara en NK8.5 paso 2; **no** es clasificación W3.
- **Deviación menor (adjudicada)**: `bitacora.md` **sí** entra en el inventario
  productivo (NK8.4bis regla 2: es contenido productivo del testigo), aunque no
  sea autoridad de adjudicación. La clasificación P7 sí lo trata como productivo.
- **Sin Critical / Moderate conocidos** pendientes.

---

## RESULTADO

R1-05 W2b **IMPLEMENTADA Y VERDE**.
- Validación física autoritativa disponible.
- Inventario productivo autoritativo disponible.
- 0 `validar_U` / 0 `atribuir_tail` / 0 classifiers.
- 0 writers R1-05 activados.
- W3 boundary intacto.

NO commit. NO W3.
