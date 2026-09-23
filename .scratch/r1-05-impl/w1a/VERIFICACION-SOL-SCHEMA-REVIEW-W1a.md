# VERIFICACIÓN — SOL SCHEMA REVIEW W1a

> Review adversarial de la wave **W1a** (contexto fresco). Alcance: los ficheros
> que W1a toca, la evidencia y las cláusulas del kernel que W1a dice implementar.
> **NO** se editó nada; sin commit; sin W1b.
>
> Autoridad: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK1.1, NK1.2, NK1.3,
> R1-05-K1.3 / K1.3-bis, NK1.5-ter, NK1.7 / 1.7-bis, R1-05-K1.8, NK1.9, NK14.1) +
> PLAN `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` §W1a.

---

## 1. Raw verdict

**VERDE.** W1a implementa **exactamente** los schemas puros asignados por el PLAN,
sin inventar semántica, sin activar `M` v2 productivamente, sin adelantar W1b ni las
primitivas durables de W2a, sin migración productiva de R1-06 y sin debilitar la
baseline W0a. **0 Critical / 0 Moderate.** Cuatro hallazgos **Minor** (ninguno
bloqueante), todos ellos sobre robustez/estrictez *opcional* que el kernel no
exige.

---

## 2. `EstadoPartida` v2 — exactitud campo a campo

Verificado contra NK1.1 (tabla) y NK1.9:

| campo | tipo W1a | kernel | default W1a | default kernel | validator | veredicto |
|---|---|---|---|---|---|---|
| `id` | `CadenaNoVacia` | `CadenaNoVacia` | — | — | no-vacío | ✅ |
| `campaña_id` | `CadenaNoVacia` | `CadenaNoVacia` | — | — | no-vacío | ✅ |
| `personaje_activo_id` | `CadenaNoVacia \| None` | idem | `None` | `None` | — | ✅ |
| `fase_actual` | `FaseActual` | `FaseActual` | `EXPLORACION` | `EXPLORACION` | — | ✅ |
| `escena_actual` | `str` | `str` | `""` | `""` | — | ✅ |
| `turno` | `int ≥ 0` | `int ≥ 0` | `0` | `0` | `ge=0` | ✅ |
| `sesion_id` | `str \| None` | `str \| None` | `None` | — | — | ✅ |
| `sesion_bytes_confirmados` | `int ≥ 0 \| None` | `int ≥ 0 \| None` | `None` | — | `ge=0` | ✅ |
| `sesion_prefix_sha256` | `str \| None` | `str \| None` | `None` | — | coherencia offset | ⚠️ Minor M-1 |
| `evento_confirmado_id` | `str \| None` | `str \| None` | `None` | — | — | ⚠️ Minor M-2 |
| `eventos_byte_offset` | `int ≥ 0 \| None` | `int ≥ 0 \| None` | `None` | — | `ge=0` + coherencia | ✅ |
| `eventos_prefix_sha256` | `str \| None` | `str \| None` | `None` | — | coherencia offset | ⚠️ Minor M-1 |
| `narrativa_bytes_confirmados` | `int ≥ 0 \| None` | `int ≥ 0 \| None` | `None` | — | `ge=0` | ✅ |
| `narrativa_prefix_sha256` | `str \| None` | `str \| None` | `None` | — | coherencia offset | ⚠️ Minor M-1 |
| `version_schema` | `int` | `int` | `2` | `2` | gate `== 2` | ✅ |

**Ningún campo omitido; ningún tipo/nullable/default incorrecto.** Comparado con la
tabla literal de NK1.1, los 15 campos casan. La lista de «7 campos nullable» del
PLAN W1a corresponde a los 7 campos **nuevos** de v2, presentes todos.

**Gate `version_schema` (NK1.9).** `_validar_version` rechaza `!= 2` (no sólo `> 2`)
con mensaje que **contiene** «migración»; verificado empíricamente para
`{0, 1, 3, −1}`. Espejo del gate de `Campaña`. ✅

---

## 3. Default `version_schema=2` — auditoría de activación

**Foco crítico (B/Q).** Pregunta: ¿cambiar el default `1 → 2` activa v2
indirectamente por algún constructor productivo?

- `rg -n 'EstadoPartida\(' src/` → **sólo la definición de la clase**
  (`esquemas/estado.py:55`). **Cero** constructores en `src/`.
- `rg -n 'EstadoPartida\(' .` (repo) → los constructores viven **sólo en `tests/`**.
- El mutador productivo `GestorEstado.guardar_estado_partida(estado)` **serializa lo
  que recibe**, pero **ningún código de `src/` construye el `EstadoPartida` que le
  pasa**; el único consumidor del bootstrap de estado (`nucleo/bucle.py:717`) **lee**
  (`cargar_estado_partida`), no construye.

Conclusión: **el producto nunca produjo `M` por esta ruta ni antes ni ahora**;
el default `2` no activa ningún writer productivo. Lo que sí ocurre es que los
**tests** que construyen `EstadoPartida(...)` sin versión explícita ahora serializan
v2 (con los 7 campos a `null`). Eso es lo **prescrito por el kernel** (NK1.1:
`version_schema` default `2`) y no es activación productiva.

**CLOSED.** `default=2` es normativo y no cambia el runtime del producto.

---

## 4. Legacy / fail-closed (C)

- `EstadoPartida` v1 en disco ⇒ `ValidationError` con «migración» (verificado con
  `model_validate({..., "version_schema": 1})`).
- **¿Rompe esto el arranque del producto sobre storage v1?** No hay ningún
  `estado_partida.json` en `storage/` (`find storage -name estado_partida.json` →
  vacío; los `version_schema: 1` que existen son de `fichas/` y `combates/`, otros
  esquemas). El producto **no tiene un `M` v1 vivo** al que romper.
- **¿Esta wave debía introducir el gate ahora?** Sí: el PLAN W1a lo asigna
  explícitamente — «añadir los 7 campos nullable de NK1.1 + **gate estricto de
  `version_schema == 2`** … — NK1.9». El gate y su default `2` son **el objeto de la
  wave**, no un efecto lateral. La wave sigue bisectable: nada la consume en
  producción.

**CLOSED.** El fail-closed es la activación **normativa** del gate en la wave que lo
posee, sin storage legacy afectado.

---

## 5. Fronteras (D)

- `SessionFrontier` (NK1.3): `session_id`, `ruta_relativa`, `byte_offset ≥ 0`,
  `prefix_sha256` (obligatorio), `sha256_cabecera` (nullable), `identidad`, `rol`
  (vocabulario cerrado `{sesion_predecesora, sesion_objetivo, narrativa, eventos}`).
  Casa con el bloque `SessionFrontier` del kernel. ✅
- `ConfirmedPrefix` es **alias** de `SessionFrontier` (NK1.3 R1-05-K1.3: «exactamente
  el `SessionFrontier` de arriba»). ✅
- `FronterasIniciales` (K1.3-bis): **exactamente tres claves**, `extra="forbid"`;
  lista/4.ª clave/`sesion_predecesora` desnuda ⇒ rechazo (verificado). ✅
- Sin validación física (sólo estructura): correcto, la verificación de prefijo
  (`validar_y_leer_prefijo_confirmado`) es de una wave con recovery. ✅

---

## 6. Eventos — semántica pre-commit (E)

- `eventos_byte_offset` lleva docstring explícito: «**Offset de INICIO** del evento
  de commit confirmado actual (nunca el EOF posterior)».
- `eventos_prefix_sha256`: «`sha256(bytes(E)[0:eventos_byte_offset])` — prefijo
  **pre-commit**; NO incluye el evento de commit».
- Ningún comentario/validator/test implica EOF inclusivo. La relación
  `(eventos_byte_offset, eventos_prefix_sha256)` es tratada como el par pre-commit;
  `evento_confirmado_id` es la pieza lógica contigua (NK1.1 regla 4/4-bis).

**CLOSED.** No reintroduce la semántica autorreferencial.

---

## 7. Coherencia offset/hash (F)

`_validar_coherencia_fronteras` exige, para las tres fronteras (`S`, `E`, `N`),
`(offset is None) == (hash is None)`; los offsets llevan `ge=0`. Verificado:

| caso | resultado | kernel |
|---|---|---|
| offset entero + hash `null` | rechazo | ✅ NK1.1 r.3 |
| offset `null` + hash presente | rechazo | ✅ NK1.1 r.3 |
| offset negativo | rechazo (`ge=0`) | ✅ |
| `null` ⇔ `null` | acepta | ✅ |

W1a **no** impone formato/longitud/hex al hash (el kernel declara `prefix_sha256:
str` sin exigir formato). No sobrevalida. Ver Minor M-1 (no infravalida nada
load-bearing; ver §18).

---

## 8. `sesion_id` null + frontera (G)

`sesion_id is None` + `sesion_bytes_confirmados` entero ⇒ rechazo (NK1.1 regla 2).

¿Bloquea algún estado canónico? No:

- migrado v1→v2 con `sesion_id="ses-1"` y `sesion_bytes_confirmados=null` ⇒ válido
  (offset null + id presente).
- migrado v1→v2 con `sesion_id=null` y `sesion_bytes_confirmados=null` ⇒ válido
  (ambos null).

Verificado empíricamente con la salida del migrador (`EstadoPartida.model_validate`
acepta ambas). El validator es **exactamente** la regla 2, sin inventar una relación
más estricta.

**CLOSED.**

---

## 9. `ArtifactRef` (H)

- `kind` (cerrado), `id_logico`, `ruta_relativa`, `campaña_id` (nullable),
  `identidad_efecto`. Casa con NK1.5-ter.
- Valida kind↔ruta **sin disco**: `sesion` ⇒ ruta global (no bajo `campañas/`) y
  `campaña_id=None`; `eventos`/`narrativa`/`fichero_por_id`/`agregado` ⇒
  `campaña_id` presente y ruta bajo `campañas/`. Coincide con los layouts REALES del
  kernel (`nucleo/bucle.py:181-182`, `persistencia/sesion.py:222`).
- `directorio` no recibe regla de ruta (el kernel no la fija). No sobrevalida.

**CLOSED.**

---

## 10. `DueñoEscritor` / `ExpectedAfterState` (I)

- `DueñoEscritor`: `writer_family` (vocabulario **cerrado** de las 6 familias reales
  de NK1.7-bis) + `schema_version`. ✅
- `ExpectedAfterState`: unión discriminada por `discriminator` con **las 6** variantes
  de NK1.7-bis (`SESSION_PREFIX`, `NARRATIVA_PREFIX`, `DOMAIN_TRANSITION_STATE`,
  `ESTADO_PARTIDA_V2`, `EVENT_SET`, `CREATED_ARTIFACT`); coherencia
  `discriminator`↔`writer_family` (regla 3). Discriminador desconocido ⇒ rechazo.
- **¿Representa todos los estados que las waves posteriores necesitan?** Sí: una
  variante por familia real; ninguna familia del kernel falta.
- **¿Acepta `writer_family` incoherente?** No (validadores por variante).

Minor M-3: `SESSION_PREFIX`/`NARRATIVA_PREFIX` envuelven un `SessionFrontier`
completo, mientras la tabla de NK1.7-bis describe el valor esperado como el par
`{byte_offset, prefix_sha256}`. Es un **superconjunto** coherente con NK1.3 («una
frontera nunca es un entero suelto»); no bloquea representación. No es finding.

---

## 11. W1b boundary (J)

`rg` de símbolos W1b (`TurnoPendiente`, `EfectoPersistido`, `Operacion`,
`Suboperacion`, `TestigoStorage`, `FaseEjecucion`, `effect_seq`, `RESIDUE104`,
`PruebaEvento/Append/Create`, `LLMToolBatch`, `replay_envelope`, `validar_U`,
`atribuir_tail`) en `unidad.py` → **0**. Sólo están las clases W1a asignadas
(`SessionFrontier`/`ConfirmedPrefix`, `PruebaManifest`, `RepresentacionManifest`,
`FronterasIniciales`, `ArtifactRef`, `DueñoEscritor`, `AfterState*`). La baseline W0a
lo confirma: los símbolos W1b siguen ausentes de `src/`.

**CLOSED.** W1b no adelantada; bisectabilidad preservada.

---

## 12. `estado/io.py` (K)

Diff completo de `io.py` = **sólo** `longitud_fisica` + `ErrorLongitudFisica` (lectura
`exists`/`is_file`/`stat`; cero escritura, cero `fsync`, cero `link`, cero `replace`,
cero `unlink`). No adelanta **ninguna** primitiva de W2a (`fsync_dir`,
`crear_pending_durable_exclusivo`, `actualizar_pending_atomico_durable`,
`eliminar_pending_durable`). El PLAN asigna `longitud_fisica` a W1a («es la única
primitiva de medida; se introduce aquí»).

**CLOSED.** Sin adelanto de W2a.

---

## 13. Migrador 001 (L)

El PLAN W1a **asigna literalmente** `scripts/migraciones/001_estado_partida_v1_a_v2.py`
(«migrador idempotente, backup previo (AGENTS §16), forma de campos NK14.1»), y su
test exige «aplicar 2× ⇒ bytes idénticos; backup verificado». Por tanto:

1. ¿W1a exige `migrar_archivo`? **Sí** (backup + idempotencia de archivo, literales).
2. ¿NK14.1 asigna la forma a R1-05? **Sí** (tabla NK14.1).
3. ¿Opera sólo sobre el archivo pasado por el llamador? **Sí** (`ruta` es parámetro;
   no hay `glob`/`rglob`/`walk`/`iterdir` ni recorrido de `storage/`).
4. ¿Invocable productivamente hoy? **No**: `rg` de `migrar_archivo|migrar_payload|
   migraciones` fuera de `scripts/migraciones/` → 0 referencias; sin startup
   migration, sin auto-detección.
5. ¿Usa primitivas durables de W2a? **No**: `shutil.copy2` + `write_text` +
   `Path.replace` (sin `fsync`). NK14.1 no exige fsync del backup.
6. ¿Convierte W1a en wave que muta filesystem? Sólo en el sentido **manual y
   explícito** que el PLAN exige; el producto no lo llama.

**CLOSED.** Scope correcto; sin integración productiva.

---

## 14. R1-06 boundary (M)

`git diff -- doc/specs/ doc/plans/` → **vacío**. El migrador no hace scan de storage,
no auto-detecta campañas, no arranca migración, no hace transformación masiva, no
consume backups productivamente. `sesion_id` se conserva; `null` = UNKNOWN ≠ `0`.
La reconciliación de `M` migrado (`RECOVERY_REQUIRED`) pertenece a waves con
admisión, no a W1a.

**CLOSED.**

---

## 15. Baseline W0a (N)

`tests/test_r1_05_baseline.py` documenta en su propio contrato: «cada símbolo sale de
este inventario **en la wave que lo introduce**, y sólo entonces». W1a retira
**únicamente** `ConfirmedPrefix`, y ese símbolo **sí** se introduce en W1a
(`unidad.py`). El diff no toca ninguna otra entrada; la propiedad congelada (los otros
14 símbolos siguen ausentes) permanece. **No** es un debilitamiento del detector: no
oculta ningún drift productivo.

**CLOSED.**

---

## 16. `test_esquemas_f3.py` (O)

Diff: solo dos aserciones `EstadoPartida(...).version_schema == 1 → == 2` (líneas 139
y 216). Son **actualizaciones de la versión esperada** del schema (que ahora es v2 por
el gate/default de NK1.9), no cambios de expectativas de comportamiento productivo
antes de activar writers. Las filas de `Ficha`/`Evento` no cambian. 25 passed.

**CLOSED.**

---

## 17. Tests (S) y smoke (T)

- 53 tests nuevos. Cubren: round-trip (dict/JSON), gate de versión (`0,1,3,−1`),
  coherencia offset/hash (entero↔null), offset negativo, `null ≠ 0`, regla 2 de
  `sesion_id`, campos requeridos, `extra=forbid`, `FronterasIniciales` forma única
  (lista/4.ª clave/valor desnudo), `ArtifactRef` kind↔ruta, `PruebaManifest`
  existia⇔representacion, `ExpectedAfterState` (discriminador/familia),
  `longitud_fisica` (E/N⇒0, S⇒ERROR, no-regular⇒ERROR, `stat` fallido⇒ERROR),
  migrador (7 campos a null, `sesion_id` conservado, `1→2`, idempotencia de payload y
  de archivo con bytes idénticos, backup verificado).
- **Smoke T (tmp_path)**: construir/leer `EstadoPartida` no rompe el camino legacy;
  el producto no tiene `estado_partida.json` real; sin tocar `storage/` personal.

Ninguna propiedad load-bearing queda sin cobertura. Minor M-4 (comentario de
`migrar_archivo` devuelve «la ruta del backup» también en el camino no-op, donde no
existe tal backup).

**CLOSED.**

---

## 18. Gates (U) — reproducidos

| gate | resultado |
|---|---|
| `pytest tests/test_esquemas_f3.py -q` | **25 passed** |
| `pytest test_estado_partida_v2 + unidad_schemas_fronteras + longitud_fisica + migracion_001 -q` | **53 passed** |
| `ruff check .` | **All checks passed** |
| `mypy src/dm_agent` | **Success: 66 source files** |
| `mypy scripts/migraciones` (extra) | **Success: 2 source files** |
| `python scripts/check_linea_base.py` | **verde** |
| `python scripts/check_perfil.py` | **verde** |
| `pytest -q` | **2118 passed** |

---

## 19. Findings

### M-1 — MINOR — `*_prefix_sha256` acepta cadena vacía (estrictez opcional)

- **Cláusula:** NK1.1 (offset entero ⇒ huella presente).
- **Archivo:** `src/dm_agent/esquemas/estado.py` (`sesion_prefix_sha256`,
  `eventos_prefix_sha256`, `narrativa_prefix_sha256: str | None`).
- **Secuencia:** `EstadoPartida(id="e", campaña_id="c", sesion_id="s",
  sesion_bytes_confirmados=1, sesion_prefix_sha256="")` → **aceptado**.
- **Observable:** una huella vacía junto a un offset entero pasa el schema.
- **Por qué no es Critical/Moderate:** el kernel declara `prefix_sha256: str` (no
  `CadenaNoVacia`) y **no** define un validador de formato; `""` no es producible por
  ningún producer canónico y la verificación física (`validar_y_leer_prefijo_confirmado`,
  W3+) lo rechazaría. No es una corrupción load-bearing que el kernel ordene rechazar
  en el schema.
- **Corrección mínima:** usar `CadenaNoVacia` (como ya hace `SessionFrontier.prefix_sha256`
  en el mismo PR) para coherencia interna. Opcional.

### M-2 — MINOR — `evento_confirmado_id` sin acoplamiento a `eventos_byte_offset`

- **Cláusula:** NK1.1 r.4 / N37 (dos piezas contiguas).
- **Archivo:** `esquemas/estado.py` (`_validar_coherencia_fronteras`).
- **Secuencia:** `evento_confirmado_id="evt"` con `eventos_byte_offset=None` y
  `eventos_prefix_sha256=None` → **aceptado**.
- **Observable:** un ancla lógica sin su offset físico pre-commit.
- **Por qué no Critical/Moderate:** las reglas duras de NK1.1 enumeran explícitamente
  la coherencia offset⇔hash (r.3) y `sesion_id` (r.2); el acoplamiento
  `evento_confirmado_id`↔offset lo verifica `verificar_commit_event_confirmado`
  (física, W3+), no una regla estructural de NK1.1. Ningún producer canónico emite el
  par incoherente (el COMMIT sella los tres juntos).
- **Corrección mínima:** opcional — exigir `evento_confirmado_id is not None ⇒
  eventos_byte_offset is not None`. Sólo si se decide endurecer; el kernel no lo
  manda como regla de schema.

### M-3 — MINOR — `SESSION_PREFIX`/`NARRATIVA_PREFIX` llevan `SessionFrontier` completo

Ver §10. Superconjunto coherente con NK1.3; no bloquea representación. Informativo.

### M-4 — MINOR — `migrar_archivo` no-op y `_ruta_backup` fantasma

En el camino «ya v2», `migrar_archivo` devuelve una ruta de backup que **no existe**
(no se crea copia). El docstring dice «Devuelve la ruta del backup (aunque no se haya
mutado)». Menor: la ruta sólo es real cuando hubo mutación. Informativo.

---

## 20. False positives (descartados con evidencia)

- **«Default v2 activa writers»** — descartado: 0 constructores en `src/`; el
  producto lee, no construye `M`.
- **«Fail-closed rompe el arranque legacy»** — descartado: no existe
  `estado_partida.json` en `storage/`; el gate es el objeto normativo de W1a.
- **«W1a adelanta W2a»** — descartado: `io.py` sólo añade `longitud_fisica` (lectura).
- **«Migrador es scope creep»** — descartado: el PLAN W1a lo lista literalmente con
  backup+idempotencia.
- **«Baseline W0a debilitada»** — descartado: retira sólo el símbolo que W1a
  introduce, según su propio contrato.
- **«`sesion_id` null + frontera bloquea estados canónicos»** — descartado: el
  migrado valida en ambos casos.
- **«Falta la semántica pre-commit de eventos»** — descartado: docstrings y ausencia
  de validadores autorreferenciales lo confirman.
- **«Over-validation de hash»** — descartado: no se exige formato (el kernel no lo
  define).

## 21. Critical

**0.**

## 22. Moderate

**0.**

## 23. Minor

**4** — M-1, M-2 (estrictez opcional que el kernel no exige), M-3, M-4 (informativos).
Ninguno bloqueante.

---

## 24. Adjudicated verdict

W1a casa **campo a campo** con el kernel; los estados canónicos son representables;
`M` v2 **no** se activa productivamente (0 constructores en `src/`); el default `2` es
normativo y no altera writers legacy; W1b no se adelanta; las primitivas durables de
W2a no se adelantan; el migrador queda en el scope que el PLAN le asigna, sin
integración; el boundary R1-06 está intacto; la baseline W0a no se debilita.
**0 Critical / 0 Moderate.** Minor permitido.

**APROBADO.**

---

**R1-05 W1a SCHEMA REVIEW APROBADO**

**ESTADOPARTIDA v2 Y FRONTERAS APROBADOS**

**0 WRITERS R1-05 ACTIVADOS**

**R1-06 BOUNDARY INTACTO**

**LISTO PARA COMMIT W1a**

(NO commit, NO W1b — HARD STOP.)
