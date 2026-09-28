# ADJUDICACIÓN — Corrección dirigida post-review Sol (R1-05 W8b)

> Revisión que motiva esta corrección: `VERIFICACION-SOL-CAPABILITY-BINDING-REVIEW-W8b.md`
> (GPT-5.6 Sol, RED: 3 Critical / 1 Moderate / 3 Minor). HEAD `a9588b1…` sin commit.
> Esta corrección **no commitea**. Sigue pendiente micro-closure Sol fresca.

## 0. Resultado

`pytest -q` → **2929 passed** (pre-fix 2919; +10 tests de regresión).
`ruff check src tests scripts` → All checks passed · `ruff format --check` → 263 ok ·
`mypy src/dm_agent` → no issues (85) · `check_linea_base`/`check_perfil` → OK.

## 1. C-W8B-01 — elevación externa a INTERNAL (CRITICAL)

**Root cause.** `dispatch_api(nombre, ctx, *, capacidad=EXTERNAL, **args)` exponía un
parámetro de autorización `capacidad`; con `dispatch_api(name, ctx, **payload)` una clave
`payload["capacidad"]` se enlazaba al parámetro keyword-only, autorizando INTERNAL desde el
payload. Reproducido: `dispatch_api("falsa_internal", None, **{"capacidad":"INTERNAL"})`
ejecutaba la tool INTERNAL.

**Fix.** `dispatch_api(self, nombre, ctx, **args)` — **sin** parámetro de capacidad: la
capacidad es estructuralmente `EXTERNAL`. Seam separada
`dispatch_interno(self, nombre, ctx, **args)` con `INTERNAL` hardcodeado. Ambas delegan en
`_despachar(nombre, ctx, capacidad, args: dict)`, que recibe `args` como diccionario (ninguna
clave del payload puede enlazarse a un parámetro). La capacidad la decide el *call-site*, no
el payload.

**Regresión.** `tests/test_capacidad_internal.py::test_payload_capacidad_no_eleva_a_internal`,
`::test_dispatch_interno_hardcodea_internal`. Prueba: payload `capacidad=INTERNAL` sobre tool
INTERNAL → `HerramientaNoAccesible` y 0 ejecuciones; sobre tool PUBLIC con schema cerrado →
propiedad extra rechazada por schema, 0 ejecuciones.

**Sensibilidad S1.** Reintroducir `args.pop("capacidad", …)` en `dispatch_api` ⇒ el test falla
(1 failed).

## 2. C-W8B-02 — binding fail-open sin autoridad (CRITICAL)

**Root cause.** `validar_binding_de_despacho` trataba `autoridad is None` como «no afirmar
nada»; los bordes externos pasan `ctx=None`, de modo que un claim `campaña_id` se entregaba a
la tool y ejecutaba cross-campaign.

**Fix.** Fail-closed (NK11.6/I-CAMP):
- `tiene_claim` = el payload aporta `campaña_id`/`sesion_id`/`aventura_id`; si no hay
  autoridad ⇒ `RECHAZO_IDENTIDAD`, 0 ejecuciones.
- `requiere_autoridad` (tool INTERNAL) ⇒ rechazo sin autoridad.
- Autoridad de confianza: `ctx.tx.campaña_id` > `ctx.campaña_id` > `registro.campaña_autoridad`
  (runtime R1-04 fijado por el borde desde código de confianza, **nunca** del payload).
- `sesion_id`/`aventura_id` exigen su `dir_sesiones`/`raiz_storage`; su ausencia es
  fail-closed, no un skip.
- `bucle.SesionInteractiva` fija `self.registro.campaña_autoridad = self.campaña_id` tras la
  resolución R1-04 (integración W8b del binding; `agente.py` **no** se toca).

**Regresión.** `test_capacidad_internal.py::test_autoridad_ausente_fail_closed`,
`::test_autoridad_de_registro_permite_el_borde_legacy`;
`test_binding_campana.py::test_authority_missing_fail_closed`,
`::test_authority_registro_fallback`. Prueba: PUBLIC + `campaña_id='B'` + `ctx=None` → 0
ejecuciones; con `registro.campaña_autoridad="A"` y claim A → ejecuta; claim B → rechaza.

**Sensibilidad S2.** Revertir el bloque a `if autoridad is None: return _ok()` ⇒ el test falla.

## 3. C-W8B-03 — path traversal en `aventura_id` (CRITICAL)

**Root cause.** `aventura_ligada_a` construía la ruta con `aventura_id` sin validarlo;
`GestorEstado.ruta_meta_aventura` (por diseño) aplica el nombre simple en el escritor, no en
el getter, así que `../../B/aventuras/av-b` resolvía la meta de B y demostraba pertenencia a A.

**Fix (dos capas).**
1. **ID canónico**: `aventura_id`/`sesion_id` deben ser **nombre simple**, reutilizando
   `_nombre_simple_segmento` del dueño de la ruta (`estado/gestor.py`), sin duplicar la regla.
2. **Containment físico**: la ruta resuelta (`Path.resolve()`) debe permanecer bajo su base
   resuelta (`relative_to`). Cubre symlinks que escapan.

**Regresión.** `test_binding_campana.py::test_aventura_traversal_absoluta_y_separadores`
(`../../B/...`, `../av-a`, `/etc`, `a/b`, `.`, `..` → rechazo; `av-a` canónico → ok),
`::test_sesion_traversal_rechazado`, `::test_aventura_symlink_escape_rechazado`.

**Sensibilidad S3.** Neutralizar `_es_nombre_simple` (y con ello el id canónico) ⇒ el test de
traversal falla.

## 4. M-W8B-01 — registro productivo de `turno.confirmar` (MODERATE)

**Ownership (adjudicado por Sol, no se reabre).** El primer registro productivo pertenece a
**W8b**: NK11.8 `:3937-3951` exige una tool **registrada** por la vía normal del registro;
PLAN W8b `:1056-1062`/`:1109-1115` «Aquí, y sólo aquí, se registra/expone `turno.confirmar`»
con rollback propio. La frase de W9 `:1121-1124` es residual.

**Fix.** `_crear_registro` (bucle.py) registra `TurnoConfirmar(transiciones)` cuando hay
conmutador, **ya con el gate en vigor** (W8b). El USO programático desde el bucle sigue siendo
W9. `TurnoConfirmar.ejecutar` se adapta al contrato `Herramienta.ejecutar(ctx, **args)`
(necesario para registrarla sin workaround mypy).

**Propiedad cardinal.** Mismo commit: registrada + `esquemas_disponibles` la omite +
`dispatch_api` externo la rechaza + `dispatch_interno` la resuelve. Sin ventana
`registered ∧ ungated`.

**Regresión.** `test_turno_confirmar_no_expuesta.py::test_turno_confirmar_esta_en_el_registro_productivo`,
`::test_registro_productivo_no_expone_turno_confirmar`,
`::test_registro_productivo_rechaza_turno_confirmar_externo`,
`::test_turno_confirmar_resoluble_por_seam_interna`.

**Sensibilidad S4/S5/S6.** Quitar el registro / marcar PUBLIC / no filtrar schemas ⇒ tests
fallan (1 failed cada uno).

## 5. Minors

- **Minor 1 (dobles con schema abierto).** `_ToolFake` (test_cli) y `_ToolContador`
  (test_agent_tool_robustness) declaran ahora sus propiedades reales
  (`campaña_id`/`personaje_id`; `campaña_id`/`combate_id`/`enemigo_id`/`reaccion_id`/
  `decision`) con `additionalProperties: false`. No se debilita producción.
- **Minor 2 (oráculo zero-write).** `test_rechazo_no_usa_primitivas_de_escritura` y
  `test_binding_no_usa_primitivas_de_escritura` incluyen `os.replace`/`os.rename` además de
  `open`/`write_*`/`mkdir`/`unlink`; la matriz read-only cubre autoridad ausente y traversal.
- **Minor 3 (sensibilidad binding).** Nuevos tests de autoridad ausente, traversal, absoluto,
  id canónico válido, separadores y symlink escape.

## 6. Probes P1–P14 (salida real)

```
P1  externo+INTERNAL rechaza ...................... PASS
P2  payload capacidad=INTERNAL no eleva ........... PASS
P3  autoridad ausente fail-closed ................. PASS
P4  claim!=authority rechaza ...................... PASS
P5  claim==authority acepta ....................... PASS
P6  traversal rechaza ............................. PASS
P7  absoluto rechaza .............................. PASS
P8  canonico local acepta ......................... PASS
P9  turno.confirmar en registro productivo INTERNAL PASS
P10 external schemas sin turno_confirmar .......... PASS
P11 external dispatch rechaza ..................... PASS
P12 trusted seam resuelve INTERNAL ................ PASS
P13 rejects 0 execute ............................. PASS
P14 zero-write .................................... PASS (test de primitivas)
```

## 7. Sensibilidad S1–S8 (mutación temporal, hashes restaurados)

| # | mutación | test | resultado |
|---|---|---|---|
| S1 | `dispatch_api` acepta `capacidad` del payload | `test_payload_capacidad_no_eleva_a_internal` | 1 failed |
| S2 | `ctx=None` hace skip del binding | `test_autoridad_ausente_fail_closed` | 1 failed |
| S3 | sin id canónico/containment | `test_aventura_traversal_...` | 1 failed |
| S4 | `turno.confirmar` no registrada | `test_turno_confirmar_esta_...` | 1 failed |
| S5 | `turno.confirmar` PUBLIC | `test_turno_confirmar_esta_...` | 1 failed |
| S6 | schemas externos incluyen INTERNAL | `test_registro_productivo_no_expone_...` | 1 failed |
| S7 | reject ejecuta INTERNAL | `test_dispatch_api_externo_rechaza_internal` | 1 failed |
| S8 | reject escribe | `test_binding_no_usa_primitivas_de_escritura` | 1 failed |

`HASHES_RESTAURADOS: True`.

## 8. Freeze

- `validacion_schema.py`: **byte-idéntico** a W8a (sha256
  `059c012f61ff232db62baa89b7bfad30de54068c6286806f65c592c2d3a48994`).
- `agente.py`: sin cambios. `bucle.py`: +10 líneas (registro + autoridad de runtime).
- W7/W6/W5/W4 (`planificacion.py`, `planificadores.py`, coordinador, commit,
  reconciliación, transición): diff vacío.
- Tests legacy adaptados: sus fixtures fijan `registro.campaña_autoridad` (autoridad de
  runtime) o aportan `dir_sesiones`/sesión ligada; ningún contrato de producto se debilita.

## 9. Gates

| selección | resultado |
|---|---|
| W8b focal | **58 passed** |
| W8a focal | 51 passed |
| W7 | 51 passed |
| W6 | 85 passed |
| W5 | 85 passed |
| W4 | 82 passed |
| W3 | 47 passed |
| W2 | 66 passed |
| W1 | 102 passed |
| W0b | 15 passed |
| audit | 144 passed |
| baseline | 2 passed |
| **suite completa** | **2929 passed** |

`ruff check` PASS · `ruff format --check` 263 ok · `mypy src/dm_agent` PASS ·
`check_linea_base` PASS · `check_perfil` PASS.

## 10. Declaración

NO commit. NO W9. Pendiente micro-closure de GPT-5.6 Sol con contexto fresco.
