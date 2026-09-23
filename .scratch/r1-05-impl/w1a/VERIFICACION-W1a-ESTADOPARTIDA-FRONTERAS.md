# VERIFICACIÓN W1a — `EstadoPartida` v2 + fronteras (schemas puros)

> Evidencia de la wave **W1a** del PLAN R1-05
> (`doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`). Autoridad
> semántica ÚNICA: `doc/specs/2026-09-22-r1-05-kernel-normativo.md`.
> **Sin commit**: HARD STOP pendiente de schema review.
> La SPEC v9 (`2026-09-21-…`) es histórica y **no** se usó.

---

## 1. HEAD y preflight

- HEAD inicial: `faa2abffa507a758a510b523d8a9c78feeaacec6` (confirmado).
- Tracked modifications al abrir: **0**. Untracked preexistentes preservados.
- Baseline: `pytest -q` → 2066 passed.

## 2. Tabla kernel → símbolo → fichero → test

| cláusula del kernel | símbolo W1a | fichero | test |
|---|---|---|---|
| NK1.1 + NK1.9 | `EstadoPartida` v2 (7 campos nullable + gate de versión + coherencia) | `src/dm_agent/esquemas/estado.py` | `test_estado_partida_v2.py` |
| NK1.2 | `PruebaManifest`, `RepresentacionManifest` | `src/dm_agent/esquemas/unidad.py` | `test_unidad_schemas_fronteras.py` |
| NK1.3 | `SessionFrontier`, alias `ConfirmedPrefix` | `src/dm_agent/esquemas/unidad.py` | `test_unidad_schemas_fronteras.py` |
| R1-05-K1.3-bis | `FronterasIniciales` | `src/dm_agent/esquemas/unidad.py` | `test_unidad_schemas_fronteras.py` |
| NK1.5-ter | `ArtifactRef` | `src/dm_agent/esquemas/unidad.py` | `test_unidad_schemas_fronteras.py` |
| NK1.7 / 1.7-bis | `DueñoEscritor`, `ExpectedAfterState` (unión discriminada) | `src/dm_agent/esquemas/unidad.py` | `test_unidad_schemas_fronteras.py` |
| R1-05-K1.8 | `longitud_fisica`, `ErrorLongitudFisica` | `src/dm_agent/estado/io.py` | `test_longitud_fisica.py` |
| NK14.1 | migrador **de forma** v1→v2 | `scripts/migraciones/001_estado_partida_v1_a_v2.py` | `test_migracion_001_v1_a_v2.py` |

## 3. Archivos

Modificados (tracked):

| fichero | cambio |
|---|---|
| `src/dm_agent/esquemas/estado.py` | `EstadoPartida` v2: 7 campos de frontera + `VERSION_ESQUEMA_ESTADO=2` + `CAMPOS_FRONTERA_V2` + gate de versión + validadores de coherencia |
| `src/dm_agent/esquemas/__init__.py` | reexporta `VERSION_ESQUEMA_ESTADO` |
| `src/dm_agent/estado/io.py` | `longitud_fisica` + `ErrorLongitudFisica` (K1.8) |
| `tests/test_esquemas_f3.py` | F6: dos aserciones `EstadoPartida.version_schema` `1 → 2` (líneas 139 y 216) |
| `tests/test_r1_05_baseline.py` | retira `ConfirmedPrefix` del inventario W0a (su wave lo introduce) |

Nuevos:

| fichero | contenido |
|---|---|
| `src/dm_agent/esquemas/unidad.py` | schemas puros de frontera/prueba/binding |
| `scripts/migraciones/__init__.py` | paquete de migradores |
| `scripts/migraciones/001_estado_partida_v1_a_v2.py` | migrador de forma v1→v2 |
| `tests/test_estado_partida_v2.py` | 15 tests |
| `tests/test_unidad_schemas_fronteras.py` | 22 tests |
| `tests/test_longitud_fisica.py` | 9 tests |
| `tests/test_migracion_001_v1_a_v2.py` | 7 tests |

## 4. `EstadoPartida` v1 → v2

**v1 (antes).** `id`, `campaña_id`, `personaje_activo_id`, `fase_actual`,
`escena_actual`, `turno`, `sesion_id`, `version_schema=1`. `extra="forbid"`.

**v2 (después).** Los mismos campos + **7 campos de frontera nullable** (NK1.1):

| campo | tipo | regla |
|---|---|---|
| `sesion_bytes_confirmados` | `int ≥ 0 \| None` | `null` = UNKNOWN (sólo migrador) |
| `sesion_prefix_sha256` | `str \| None` | `null` ⇔ offset `null` |
| `evento_confirmado_id` | `str \| None` | `null` = sin eventos confirmados |
| `eventos_byte_offset` | `int ≥ 0 \| None` | **offset de INICIO** del commit event, no EOF |
| `eventos_prefix_sha256` | `str \| None` | `sha256(bytes[0:eventos_byte_offset])`, **no** incluye el commit event |
| `narrativa_bytes_confirmados` | `int ≥ 0 \| None` | `null` = UNKNOWN |
| `narrativa_prefix_sha256` | `str \| None` | `null` ⇔ offset `null` |

`version_schema` default **2**.

## 5. Fronteras (representación pura)

- `SessionFrontier` (NK1.3): `session_id`, `ruta_relativa`, `byte_offset ≥ 0`,
  `prefix_sha256` (obligatorio), `sha256_cabecera`, `identidad`, `rol` (cerrado).
  `ConfirmedPrefix` es **alias** del mismo modelo (representación conceptual única).
- `FronterasIniciales` (K1.3-bis): objeto de **exactamente tres claves**
  (`evento_tail`, `sesion_predecesora`, `narrativa_bytes`); `extra="forbid"` rechaza
  cuarta clave; lista o `sesion_predecesora` desnuda ⇒ `INVALID`.
- `ArtifactRef` (NK1.5-ter): `kind` cerrado, `id_logico`, `ruta_relativa`,
  `campaña_id` (nullable), `identidad_efecto`; valida kind↔ruta (sesión global,
  intra-campaña con `campañas/`).
- `PruebaManifest` (NK1.2): `existia`⇔`representacion` presente.
- `DueñoEscritor` (NK1.7): `writer_family` cerrado + `schema_version`.
- `ExpectedAfterState` (NK1.7-bis): **unión discriminada** por `discriminator` con
  las seis variantes reales; coherencia `discriminator`↔`writer_family`.

## 6. Validadores (puros)

`EstadoPartida`:
- `_validar_version` (NK1.9): rechaza `version_schema != 2` con mensaje que contiene
  «migración».
- `_validar_coherencia_fronteras` (NK1.1 r.1-3): offset entero ⇔ huella presente, en
  las tres fronteras.
- `sesion_id is None` + frontera de sesión entera ⇒ rechazo (NK1.1 r.2).

`unidad.py`: `PruebaManifest` (NK1.2), `ArtifactRef` (NK1.5-ter r.1/3/4),
`AfterState*` (`discriminator`↔`writer_family`, NK1.7-bis r.3).

## 7. Migrador / gate de forma

- `migrar_payload_v1_a_v2(payload)`: transformación **pura en memoria**;
  conserva `sesion_id` y el resto de v1, añade a `null` los 7 campos nuevos, sube
  `version_schema` `1→2`; idempotente (v2 → copia idéntica).
- `migrar_archivo(ruta, raiz_backups)`: backup **verificado por bytes** antes de
  mutar (AGENTS §16), escritura atómica; idempotente a nivel de archivo.
- **NO** recorre storage, **NO** migra campañas productivas, **NO** se invoca desde
  el arranque. El producto no lo llama: es la **forma** exigida por NK14.1.

## 8. Tests

- `tests/test_estado_partida_v2.py` (15): A/B round-trip; C gate de versión (0,1,3,−1
  ⇒ «migración»); F offset negativo; coherencia offset↔huella; `null ≠ 0`;
  NK1.1 r.2; G campos requeridos; J par offset/huella pre-commit; K extra-forbid.
- `tests/test_unidad_schemas_fronteras.py` (22): H/I frontera; `PruebaManifest`;
  `FronterasIniciales` forma única; `ArtifactRef` kind↔ruta; `DueñoEscritor`/
  `ExpectedAfterState`.
- `tests/test_longitud_fisica.py` (9): E/N ausente ⇒ 0; S ausente ⇒ ERROR; no
  regular ⇒ ERROR; `stat` fallido ⇒ ERROR; no generaliza «ausente == 0».
- `tests/test_migracion_001_v1_a_v2.py` (7): 2× ⇒ bytes idénticos; backup
  verificado; `sesion_id` conservado; 7 campos a `null`; `1→2`.

## 9. `tests/test_esquemas_f3.py`

Actualizado **sólo** donde W1a lo exige (F6): líneas 139 y 216, `EstadoPartida`
`version_schema == 1 → == 2`. Las filas de `Ficha`/`Evento` **no** cambian.
Resultado: 25 passed.

## 10. Gates focales

- `pytest tests/test_estado_partida_v2.py tests/test_unidad_schemas_fronteras.py
  tests/test_longitud_fisica.py tests/test_migracion_001_v1_a_v2.py
  tests/test_esquemas_f3.py -q` → **78 passed**.

## 11. pytest full

`pytest -q` → **2118 passed** (80.66 s). Desglose: baseline 2066 + 53 tests W1a
(15+22+9+7) − 1 (`ConfirmedPrefix` retirado del inventario parametrizado de W0a) =
**2118**.

## 12. ruff

`ruff check .` → **All checks passed**. Sin `# noqa` nuevo.

## 13. mypy

`mypy src/dm_agent` → **Success: 66 source files** (+1: `esquemas/unidad.py`).
`mypy scripts/migraciones/` (extra, no gate) → **Success: 2 source files**.

## 14. check_linea_base

`python scripts/check_linea_base.py` → **verde** (I-3 intacta; sin re-anclar, sin
allowlist, sin tocar `supresion.py`).

## 15. check_perfil

`python scripts/check_perfil.py` → **verde**.

## 16. ruff-format

`ruff format --check .` → **32 ficheros** preexistentes (NO gate; el conteo **no**
creció). Se formatearon **sólo** los ficheros W1a.

## 17. Writer activation = 0

`rg -n 'EstadoPartida\(' src/` → sólo la **definición de la clase**
(`esquemas/estado.py:55`). Ningún constructor productivo. `src/` sólo cambia
`esquemas/{estado,unidad,__init__}.py` y `estado/io.py`; **ningún** cambio en
`nucleo/`, `gestor.py` ni `transicion.py`. **0 writers R1-05 activados.**

## 18. Product behavior change = 0

Ningún producer escribe `M` v2. El producto sigue leyendo/escribiendo como antes;
los campos nuevos de v2 sólo existen cuando los escriba el COMMIT (W5). `M` v1 en
disco ahora **falla-cerrado** con mensaje de migración (comportamiento exigido por
NK1.9, espejo de `Campaña`); no hay storage productivo en el repo que dependa de v1
(verificado: 0 fixtures de `estado_partida`).

## 19. R1-06 boundary

`git diff -- doc/specs/ doc/plans/` → **vacío**. El migrador **no** migra storage
real; la migración productiva legacy sigue siendo R1-06. Sin cambios en SPEC v9 ni
en el kernel (`doc/specs/2026-09-22-r1-05-kernel-normativo.md` intacto).

## 20. Evidencia

Este documento: `.scratch/r1-05-impl/w1a/VERIFICACION-W1a-ESTADOPARTIDA-FRONTERAS.md`.

## 21. git status

- Modificados tracked: `esquemas/estado.py`, `esquemas/__init__.py`, `estado/io.py`,
  `tests/test_esquemas_f3.py`, `tests/test_r1_05_baseline.py`.
- Nuevos: `esquemas/unidad.py`, `scripts/migraciones/` (2 ficheros),
  4 ficheros de test W1a.
- 0 cambios en `doc/specs/`, `doc/plans/`, `config/`.

## 22. Critical / Moderate conocidos

- **Critical: 0.** **Moderate: 0.**
- W0b Minor I-1 (stdout/stderr no drenados antes de READY): **no tocado** (no
  provocado por W1a).
- Nota de factoring: `ExpectedAfterState` modela la unión discriminada con las seis
  variantes reales de NK1.7-bis; los payloads tipo `EVENT_SET`/`CREATED_ARTIFACT` se
  representan por sus datos canónicos (strings), sin depender de los tipos de W1b
  (`PruebaEvento`/`PruebaCreate`). Es representación **pura**; la relación con los
  tipos de prueba se cierra en la wave que los introduce.
