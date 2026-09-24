# VERIFICACIÓN SOL — PHYSICAL VALIDATION REVIEW W2b

Ticket: R1-05. Wave revisada: **W2b** (validadores estrictos + testigo + clasificación de storage).
Reviewer: GPT-5.6 Sol (contexto fresco).
Autoridad normativa: `doc/specs/2026-09-22-r1-05-kernel-normativo.md`.
PLAN: `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`.

HEAD: `4051b6ec99e49de93972ea6796b18c2de9b99aa0` (4051b6e). `git status --short`:
sólo ` M tests/test_r1_05_baseline.py` tracked + 8 untracked W2b.

**NO se editó nada. NO commit. NO W3.**

---

## 1. RAW VERDICT

W2b entrega observables físicos **autoritativos** con la frontera W2b/W3 intacta:
strict-to-EOF real, offsets en bytes, hashes sobre bytes físicos, headers reales,
inventario único y determinista, `verificar_testigo` con comparación exacta de los
9 campos del kernel, fail-closed real y cero mutación. Se detectan **0 Critical** y
**3 Moderate** (observable normativo `autoritativa`/`forma`; identidad de ruta débil
en la excepción de crecimiento; propiedad normativa sin test negativo). Ninguno
produce un falso-OK en `verificar_testigo` bajo un BEGIN canónico. **Minor** varios.

---

## 2. W2b SYMBOL MAP

| símbolo | kernel/PLAN | input | observable físico | fail-closed | consumidor previsto |
|---|---|---|---|---|---|
| `validar_eventos_estricto` | NK11.4 (E) | ruta `E` + `E_campaña` | bytes a EOF, `Evento` parseados, `longitud_fisica` | `INVALIDO`/`TRUNCADO`/`VERSION_NO_SOPORTADA`/`DUPLICADO`/`DIVERGENTE` | gate recovery (NK8.3 0.b) |
| `validar_sesion_estricto` | NK11.4 (S) | ruta + `S_campaña` + `frontera` | bytes a EOF, prefijo `[0:frontera]` | `AUSENTE`/`TRUNCADO`/`BYTES_EXTRA`/`NO_UTF8`/`TRUNCADO_SIN_NL`/`LINEA_VACIA`/`NO_OBJETO`/`REGISTRO_SIN_TIPO`/`TIPO_DESCONOCIDO`/`FORMA_REGISTRO`/`SESION_AJENA`/`APERTURA_DUPLICADA`/`APERTURA_NO_PRIMERA` | gate recovery |
| `validar_narrativa_estricta` | NK11.4 (N) | ruta + `N_campaña` + `frontera` | bytes a EOF, `EntradaNarrativa` | `VACIO`/`TRUNCADO`/`BYTES_EXTRA`/`NO_UTF8`/`NO_ENTRADA`/`ENTRADA_AJENA`/`VERSION_NO_SOPORTADA`/`DESTINO_NO_ESTRUCTURADO` | gate recovery |
| `inventario_productivo` | NK8.5/NK12.3 | raíz + `scope` | mapa `{ruta_rel→EntradaInventario}` | `ErrorInventario` | `verificar_testigo` (W2b), W3/W4 |
| `es_artefacto_protocolario_no_autoritativo` | NK8.5/NK11.3 | `ruta_rel` | bool (regla FIJA) | — | `inventario_productivo` |
| `verificar_testigo` / `verificar_testigo_de` | NK8.5 | raíz + `U`/`TestigoStorage` | `ResultadoTestigo(ok, motivo)` | `ROTO` | W4 clean-abort |
| `CONTRATO_DE_DIRECTORIOS` | NK12.3 | — | constante | — | `inventario_productivo` |
| `clase_sesion` | NK12.3 S0-S5 | raíz + `sid` | `SIN_HISTORIA`/`HISTORIA`/`INDETERMINADA` | `INDETERMINADA` | `es_storage_nuevo_bootstrapeable` |
| `campaña_de_apertura` | NK12.3 | raíz + `sid` | `str|None` | `None` | P6′ |
| `es_storage_nuevo_bootstrapeable` | NK12.3 P1-P8/P6′ | raíz + `campaña_id` | bool | `False` | bootstrap NK11.3 (W11) |
| `FilaContrato` | NK12.3 | — | dataclass | — | contrato |

## 3. `clasificacion_storage.py` — BOUNDARY

Inspeccionado completo (325 líneas). Outputs = **hechos físicos**: `SIN_HISTORIA`/
`HISTORIA`/`INDETERMINADA` (clase de sesión por contenido productivo), `bool` de
storage nuevo (P1-P8), `campaña_de_apertura` (str|None). **No** recibe
`EfectoPersistido`; **no** devuelve `APPLIED`/`NOT_APPLIED`/`UNDECIDABLE`; **no**
decide commit/abort; **no** atribuye tail. `es_storage_nuevo_bootstrapeable` decide
clase A/B del **storage**, no la adjudicación de una unidad. Boundary **OK**.

## 4. STRICT-TO-EOF

`read_bytes()` del fichero entero en los tres. Probe AE-1/2: prefijo válido +
`{"truncado` ⇒ `TRUNCADO`; + `garbage\n` ⇒ `INVALIDO`; + `\x00\x01\x02\xff`
(sin NL) ⇒ `TRUNCADO`; + `\x00\x01\x02\xff\n` ⇒ `INVALIDO`; + `\n` en blanco ⇒
`INVALIDO`. Nunca se retorna prefijo parcial: `ResultadoValidacionE.eventos == []`
ante cualquier no-OK. **OK.**

## 5. NEWLINE / EOF

Formato real: `json.dumps(...) + "\n"`. `_lineas_fisicas` divide por `b"\n"` y
descarta el último vacío. Fichero vacío `E`/`N` ⇒ `OK`/`VACIO` legal; `S` ausente ⇒
`AUSENTE`. Última línea sin `\n` ⇒ `TRUNCADO` (detector 2). CRLF (`\r\n`): el
terminador es `\n` ⇒ pasa; `json.loads` tolera el `\r` residual. El kernel **no**
prohíbe `\r`, así que aceptar CRLF es conforme (no se inventó regla). `S` con
frontera `<`/`>` ⇒ `TRUNCADO`/`BYTES_EXTRA` (orden del kernel: paso 2 antes del 4).

## 6. BYTE OFFSETS

`longitud_fisica == len(read_bytes())`. Probe AE-3: evento con `ñandú 🎲` ⇒
`len(bytes)=55`, `len(str)=49`, `longitud_fisica=55`. `S` con frontera 44 ⇒
`longitud_fisica=44`. **Bytes reales, no codepoints. OK.**

## 7. PHYSICAL HASHES

`_sha256_bytes(datos)` sobre el buffer leído una vez. Probe AE-4: `{"hp": 10}` vs
`{"hp": 99}` (misma longitud) ⇒ sha256 distintos. No hay `json.dumps`/`decode→encode`/
`strip`/`rstrip` en la ruta de hash. **OK.**

## 8. HEADER VALIDATION

`validar_sesion_estricto` valida el header REAL `{"tipo":"sesion","campaña_id":…,
"timestamp":…}` y **no** exige `sesion_id`. Probe: header válido sin `sesion_id` ⇒
`OK`; campaña distinta ⇒ `SESION_AJENA`; tipo distinto ⇒ `TIPO_DESCONOCIDO`;
campo requerido ausente ⇒ `FORMA_REGISTRO`; segunda línea corrupta ⇒ `NO_OBJETO`.
Header válido + tail corrupta **no** se acepta si la frontera llega a EOF
(`NO_OBJETO`); con frontera = len(header) se emite `BYTES_EXTRA` (medida, correcto).
**OK.**

## 9. `sha256_cabecera`

`_sha256_cabecera` = `sha256(datos[:find(b"\n")+1])` ⇒ **incluye** el `\n`; `None` si
no hay `\n` o el fichero está vacío. Cálculo independiente con `hashlib` confirma
`impl == sha256(header+NL)`. Coincide con la convención del producto
(`cabecera + "\n"`, `persistencia/sesion.py`) y con NK7.4 (`sha256(cabecera_bytes_hex)`).
**OK.**

## 10. INVENTORY AUTHORITY

`rg 'inventario_' src/dm_agent` ⇒ sólo `inventario_productivo` (testigo) y los
nombres de **tool** `inventario_listar`/`inventario_anadir`/… (`nucleo/seleccion_tools.py`),
ajenos al inventario de storage. `test_autoridad_unica_de_inventario` confirma que en
`testigo.py` sólo existe `inventario_productivo`. **Una sola autoridad. OK.**

## 11. DIRECTORY CONTRACT

`CONTRATO_DE_DIRECTORIOS` = fichas/combates/snapshots (fichero_por_id), entidades
(agregado), aventuras (fichero_por_id), narrativa (mixto), "" (raiz). Contra el
layout real del árbol (`gestor.py`, `combate.py`, `memoria/entidades.py`,
`memoria/narrativa.py`): coincide. `entidades/otro.json` (no uno de los 5 nombres)
⇒ `fichero_por_id` autoritativo (NK12.3 "cualquier otro nombre ⇒ clase B por
presencia"). **OK.**

## 12. `bitacora.md`

NK8.4bis regla 2: "`bitacora.md` … es contenido PRODUCTIVO para el testigo del
bootstrap: existe si y sólo si hay entradas; un `bitacora.md` sin `entradas.jsonl`
correspondiente es evidencia de uso ⇒ clase B". Probe AE-8: `bitacora.md` **sí**
entra en `inventario_productivo`. **CLOSED** (normativo). Nota: en P7
(`_hay_entrada_autoritativa`) `bitacora.md` se **excluye** del bloqueo de clase A —
correcto, porque la proyección derivada no es "estado productivo" para el predicado
de storage nuevo (NK8.4bis regla 1: no es autoridad). Inclusión en inventario y
exclusión en P7 son coherentes con las dos cláusulas.

## 13. EXCLUSIONS (tmp / pending)

`es_artefacto_protocolario_no_autoritativo` excluye por ROL: `turno_pendiente.json`,
`transicion_pendiente.json`, y `.{nombre}.{uuid}.tmp` (startswith "." **y** endswith
".tmp"). Probe AE-7: `foo.tmp` ⇒ False, `foo.tmp.json` ⇒ False, `not_tmp` ⇒ False,
`fichas/real.json` ⇒ False. No hay exclusión accidental por substring. **OK.**

## 14. DETERMINISM

`return {clave: inventario[clave] for clave in sorted(inventario)}` ⇒ orden canónico
por `ruta_rel`. Probe AE-5: creación en orden z,a,m ⇒ keys `a,m,z` (sorted). Sin
`mtime`/`inode`. **OK.**

## 15. SCOPES

Probe AE-10: `scope="camp"` no filtra `camp_x`; `scope="camp_x"` no filtra `camp`;
`scope=""` ⇒ `{}`. Aislamiento por path exacto `campañas/<scope>/`. **OK.**

## 16. TESTIGOSTORAGE

`_CAMPOS_COMPARADOS` = los **9** campos que NK8.5 paso 2 enumera (`ruta_rel`, `kind`,
`id_logico`, `campaña_id`, `clase_artefacto`, `bytes`, `sha256`, `sha256_cabecera`,
`frontera_confirmada`). Comparación exacta; eliminado ⇒ ROTO; nuevo no autorizado ⇒
ROTO; truncado ⇒ ROTO; crecimiento ⇒ ROTO salvo excepción. **OK** en comparación.
Ver Finding M-1 sobre `autoritativa`/`forma` (no comparados por el kernel tampoco).

## 17. TARGET EXCEPTION

`_es_ruta_sesion_objetivo` = match **exacto** `sesiones/<objetivo_id>.jsonl` (OK).
`_es_stream_objetivo` = exact session id **o** `ruta_rel.endswith(ruta_layout)` para
`S_path/N_path/E_path`. Probe AE-7/S: con `layout` canónico
(`campañas/<c>/narrativa/entradas.jsonl`) no hay falso positivo dentro del scope.
Con `layout` **no canónico** (p.ej. `"entradas.jsonl"` o `"narrativa/entradas.jsonl"`)
el `endswith` exime un artefacto ajeno ⇒ **Finding M-2**.

## 18. PATH IDENTITY

`ruta_rel` es canónica relativa al storage (`campañas/<scope>/...`). No hay
comparación por basename/stem en la ruta de sesión objetivo (match exacto). La
debilidad está en el `endswith` de `_es_stream_objetivo` (Finding M-2). No depende de
`cwd` (todo es `ruta_rel`).

## 19. FAIL-CLOSED

Probe AE-6/V: fichero no legible ⇒ `ErrorInventario`; directorio no legible ⇒
`ErrorInventario`; nunca mapa parcial. `verificar_testigo_de` captura `ErrorInventario`
⇒ `ROTO`. Ausencia de scope ⇒ `{}` (campaña sin directorios, correcto). **OK.**

## 20. SNAPSHOT CONSISTENCY

`_entrada_inventario` hace **una** `read_bytes()` y deriva de ese único buffer
`bytes`, `sha256`, `sha256_cabecera`, `frontera_confirmada`. Coherente. `_clase_de_fila`
usa `ruta_abs.name` (sin stat). No hay `stat→read→stat`. **OK.**

## 21. MUTATION AUDIT

`rg 'write|replace|rename|link|unlink|truncate|mkdir|touch|fsync|open\('` en los 3
módulos ⇒ único hit `ruta.open("rb")` (lectura). Cero escrituras, cero `mkdir`, cero
`unlink`. **0 mutación. OK.**

## 22. BASELINE

`git diff tests/test_r1_05_baseline.py` ⇒ sólo se retira `inventario_productivo`.
`validar_U`, `atribuir_tail`, `validar_argumentos_herramienta`, `NAMESPACE_R1_05`
permanecen ausentes (rg ⇒ 0 hits). Sin debilitamiento adicional. **OK.**

## 23. W3 BOUNDARY

`rg 'def validar_U|def atribuir_tail|def validar_argumentos_herramienta|NAMESPACE_R1_05|def aborto_limpio|def storage_limpio|def clasificar_|def recover|def recuperar'`
en `src/dm_agent` ⇒ 0 hits. Los 3 módulos W2b no importan `EfectoPersistido` ni
emiten `APPLIED`/`NOT_APPLIED`/`UNDECIDABLE` (única mención: docstring de boundary en
`testigo.py:22`). **0 validar_U / 0 atribuir_tail / 0 classifiers. OK.**

## 24. EMPIRICAL PROBES

| # | probe | resultado |
|---|---|---|
| AE-1 | prefijo válido + JSON truncado | `TRUNCADO` |
| AE-2 | prefijo válido + garbage / binario | `INVALIDO`/`TRUNCADO` |
| AE-3 | offset con Unicode multibyte | `longitud_fisica=55` (bytes) |
| AE-4 | misma longitud, distinto contenido | sha256 distintos |
| AE-5 | inventario en orden inverso | keys sorted idénticas |
| AE-6 | corrupción/ilegible en último artifact | `ErrorInventario` (fail-closed) |
| AE-7 | tmp/pending exclusions | sólo `.x.json.abc.tmp` y pendientes |
| AE-8 | `bitacora.md` | incluida (NK8.4bis r.2) |
| AE-9 | `autoritativa`/`forma` | **`True`/`None` siempre** (Finding M-1) |
| AE-10 | scope aislamiento | sin fuga entre `camp`/`camp_x` |

## 25. REGRESSIONS

- W2a: `pytest tests/test_io_durable.py tests/test_io_durable_crash.py -q` ⇒ 41 passed.
  `io.py` sin cambios.
- W1: `pytest tests/test_unidad_schemas_fronteras.py tests/test_turno_pendiente_schema.py
  tests/test_estado_partida_v2.py -q` ⇒ 56 passed. `esquemas/` sin cambios.

## 26. GATES

| gate | resultado |
|---|---|
| focal W2b (5 ficheros) | **101 passed** |
| `ruff check .` | All checks passed |
| `mypy src/dm_agent` | Success: no issues found in 69 source files |
| `python scripts/check_linea_base.py` | ✓ válido |
| `python scripts/check_perfil.py` | ✓ válido |
| `pytest -q` | **2316 passed** |

---

## 27. FINDINGS

### M-1 (Moderate) — `EntradaInventario.autoritativa` hardcodeado a `True`; `forma` nunca se puebla

- **Cláusula**: NK8.5 (`autoritativa: bool, # clasificada por la tabla de artefactos
  de NK12.3`; `forma: str | None, # forma exacta cuando la entrada es NO autoritativa`)
  + NK12.3 ("dir de agregado → autoritativa **salvo** fichero regular que deserializa
  a `[]`"; "dir de stream → autoritativa **salvo** fichero regular de 0 bytes").
- **file:line**: `src/dm_agent/estado/testigo.py:206` (`autoritativa=True`),
  `_entrada_inventario` completo (líneas 189-211); `forma` ausente.
- **layout exacto**: `campañas/<c>/entidades/pnj.json` = `b"[]"` (2 bytes);
  `campañas/<c>/eventos.jsonl` = `b""` (0 bytes).
- **llamada**: `inventario_productivo(d, scope=C)`.
- **resultado observado**: `entradas[".../pnj.json"].autoritativa == True`,
  `.forma is None`; `entradas[".../eventos.jsonl"].autoritativa == True`, `.forma is None`.
- **esperado**: `autoritativa == False` y `forma ∈ {"lista_vacia","stream_0_bytes"}`
  para esas dos entradas.
- **consecuencia W3/W4**: el campo `autoritativa` de `TestigoStorage` es un observable
  normativo; un consumidor (W3/W4) que distinga entrada autoritativa de forma vacía
  benigna lee datos incorrectos. La transición "no-autoritativa → autoritativa"
  (kernel línea 4555) **no** la detecta este campo, pero `verificar_testigo` la
  detecta igualmente por `sha256`/`bytes` (no hay falso-OK). No es Critical.
- **corrección mínima**: en `_entrada_inventario`, computar
  `autoritativa = _entrada_autoritativa_por_tipo(tipo_directorio, ruta_abs)` y
  `forma` (`"lista_vacia"` para agregado `[]`, `"stream_0_bytes"` para stream 0 bytes,
  `None` en el resto), reutilizando el helper ya existente en `clasificacion_storage.py`.

### M-2 (Moderate) — `_es_stream_objetivo` usa `endswith` (identidad de ruta débil)

- **Cláusula**: NK8.5 paso 2 ("el crecimiento del PREFIJO del stream OBJETIVO por
  `_append` de ESTA unidad … y sólo ese").
- **file:line**: `src/dm_agent/estado/testigo.py:445-447`
  (`if ruta_rel.endswith(ruta_layout) or ruta_rel == ruta_layout`).
- **layout exacto**: `testigo.layout = {"N_path": "entradas.jsonl"}` (o
  `"narrativa/entradas.jsonl"`); inventario contiene
  `campañas/<c>/fichas/entradas.jsonl`.
- **llamada**: `_es_stream_objetivo("campañas/<c>/fichas/entradas.jsonl", u, testigo)`.
- **resultado observado**: `True` (exime el artefacto ajeno del control de crecimiento).
- **esperado**: `False` (sólo el stream objetivo exacto se exime).
- **consecuencia W3/W4**: con un `layout` **no canónico** (representable: el schema
  `TestigoStorage.layout: dict[str,str]` no impone forma), el crecimiento de un
  artefacto ajeno podría pasar como excepción ⇒ un `ROTO` se leería `OK`. Con
  `layout` canónico (el kernel lo exige: "rutas canónicas relativas") no hay falso
  positivo dentro del scope. Severidad Moderada por ser un eximente por coincidencia
  débil sobre un campo representable.
- **corrección mínima**: comparar por **igualdad exacta** de `ruta_rel` contra las
  rutas de `layout` normalizadas a la forma canónica (`campañas/<scope>/...`), en
  lugar de `endswith`; y/o validar en el esquema que `layout` es canónico relativo.

### M-3 (Moderate) — propiedad normativa `autoritativa`/`forma` sin test negativo

- **Cláusula**: NK12.3 (autoritatividad por clase) + PLAN W2b (`tests/test_inventario_testigo.py`).
- **file:line**: `tests/test_inventario_testigo.py` (sin aserción sobre
  `autoritativa`/`forma`).
- **layout exacto**: `entidades/pnj.json == []` y `eventos.jsonl` 0 bytes.
- **llamada**: `inventario_productivo(...)`.
- **resultado observado**: ningún test asevera el valor de `autoritativa`/`forma`.
- **esperado**: caso positivo/negativo de autoritatividad por clase.
- **consecuencia**: la propiedad normativa M-1 queda sin cobertura; el defecto no se
  detecta en la suite.
- **corrección mínima**: añadir casos que aserten `autoritativa is False` y `forma`
  para agregado vacío y stream 0 bytes (tras corregir M-1).

---

## 28. FALSE POSITIVES (descartados)

- **CRLF aceptado en `E`/`S`/`N`**: el kernel sólo exige terminador `\n` y no prohíbe
  `\r`; `json.loads` tolera el `\r` residual. No es defecto (no se inventa regla).
- **`bitacora.md` incluido en inventario**: es **normativo** (NK8.4bis regla 2). No es
  interpretación no normativa.
- **`_sha256_cabecera` incluye `\n`**: coincide con la convención del producto
  (`cabecera + "\n"`) y NK7.4. No es defecto.
- **`ESPERADO_AUSENTE`/`BYTES_EXTRA` declarados pero no emitidos por `E`**: la firma
  asignada (`validar_eventos_estricto(ruta, *, E_campaña)`) no tiene `frontera` ni
  `commit_event_id`, así que los detectores 3/6 no son aplicables en W2b. Enum muerto
  ⇒ Minor, no defecto de integridad.
- **`inventario_productivo` devuelve `{}` para scope inexistente**: campaña sin
  directorios = inventario vacío (correcto), no un "artefacto esperado ausente".
- **`_es_ruta_sesion_objetivo`/M-appearance `endswith`**: `M` no entra en el inventario
  y el match de sesión objetivo es exacto. No defecto.

## 29. CRITICAL

Ninguno.

## 30. MODERATE

M-1, M-2, M-3 (arriba).

## 31. MINOR

- **m-1**: `_entrada_actual` / `_dir_rel_de` son código muerto (`testigo.py:295-303`).
- **m-2**: `ESPERADO_AUSENTE` y `BYTES_EXTRA` en `Veredicto` nunca emitidos por
  `validar_eventos_estricto`; enum muerto.
- **m-3**: `clase_sesion` devuelve `SIN_HISTORIA` para una primera línea en blanco
  (`b"\n"`), mientras el literal de S3 ("primera línea no-`sesion` ∧ `s` NO vacía ⇒
  HISTORIA") admitiría `HISTORIA`. Coincide con el precedente del producto
  (`campaña_de_apertura` ⇒ `None` para línea completa en blanco) y no es alcanzable
  desde un escritor canónico. Ambigüedad de borde, no defecto de integridad.
- **m-4**: `aventuras/<aid>/<subdir>/…` (anidamiento más profundo que
  `aventuras/<aid>/meta.json`) no se inventaría. El contrato no lo cubre y el
  producto no lo escribe.
- **m-5**: `sha256_cabecera` se computa para toda entrada con `\n` (incluidas fichas
  JSON), no sólo streams de sesión. Observable extra, auto-consistente.

## 32. ADJUDICATED VERDICT

Los 3 Moderate son de **corrección de observable** y **robustez de identidad de ruta**,
no de integridad física ni de frontera W3:

- M-1 no produce falso-OK en `verificar_testigo` (bytes/sha256 cubren la transición);
  degrada el observable `autoritativa`/`forma` para consumidores futuros.
- M-2 sólo exime por coincidencia débil bajo un `layout` **no canónico**; con el
  `layout` canónico que el kernel exige, no hay falso positivo.
- M-3 es la falta de cobertura de M-1.

Ninguno viola un criterio de APPROVE (strict-to-EOF, offsets en bytes, hashes físicos,
headers exactos, inventario único y determinista, TestigoStorage exacto, excepción
target, bitacora/exclusions normativas, fail-closed, 0 mutación, 0 classifiers W3, 0
validar_U, 0 atribuir_tail, 0 writer/coordinator, baseline intacta). **0 Critical**.

Según la política de APPROVAL ("APPROVE … 0 Critical; 0 Moderate"), hay **3 Moderate
abiertos** ⇒ el veredicto literal es **NO APROBADO limpiamente**: se requiere la
corrección mínima de M-1/M-2/M-3 (o su adjudicación explícita como aceptables) antes
de declarar APPROVE.

---

## HARD STOP

**ROJO PARCIAL — 3 Moderate adjudicados, 0 Critical.**

**NO se editó código. NO commit. NO W3.**

Findings a corregir (mínimo):
1. `testigo.py:206` — `autoritativa` por tabla NK12.3 y `forma` (`lista_vacia`/
   `stream_0_bytes`).
2. `testigo.py:445-447` — identidad de ruta **exacta** en `_es_stream_objetivo`.
3. `tests/test_inventario_testigo.py` — casos de `autoritativa`/`forma`.
