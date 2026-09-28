# Raw verdict

RED — RECHAZADO. La corrección cierra materialmente C-W8B-01, C-W8B-02 y M-W8B-01, pero C-W8B-03 queda incompleto: el binding acepta `aventura_id=""` y, en POSIX, `aventura_id="a\\b"`. Hay 0 Critical nuevos, 1 Moderate abierto y 3 Minor abiertos (dos son Minors previos no cerrados). No está listo para commit W8b.

# HEAD/status

- HEAD verificado: `a9588b1c8ead3925a1a421d47ba4a628fc302aef` (exacto).
- W8b sigue sin commit; staging vacío (`git diff --cached --quiet` = 0).
- `git diff --check`: limpio.
- Diff tracked: 21 rutas, 312 inserciones/73 borrados. Producto: `base.py`, `registro.py`, `turno.py`, `bucle.py`; tests: 17 rutas tracked. Nuevos W8b: `src/dm_agent/nucleo/binding_campana.py`, `tests/test_binding_campana.py`, `tests/test_capacidad_internal.py`.
- `bucle.py`: exactamente +10/-0 líneas: import y registro de `TurnoConfirmar` (+6), autoridad runtime (+4).
- Rutas untracked ajenas/preexistentes, agrupadas: `.claude/**` (1), `.qwen/**` (1), `.scratch/r0-04/**` (1), `.scratch/r0-baseline/**` (1), `.scratch/r1-02/**` (29), `.scratch/r1-03/**` (1), `.scratch/r1-04-recon/**` (1), `.scratch/r1-05-impl/**` (evidencia previa y este informe), `.scratch/r1-05-recon/**` (82), `.scratch/r1-recon/**` (1), `.scratch/recon-*.md` (2), `context.md`, `doc/plans/*.md` históricos (3), `gauntlet-overrides.md`, `review-spec.md`, `review-standards.md`, `scripts/_regreso/diferencial.py.bak-unicode`. No se modificaron como parte de la revisión.
- La revisión no modificó producto/tests ni evidencia previa. Único fichero creado: este informe. `VERIFICACION-SOL-CAPABILITY-BINDING-REVIEW-W8b.md` permanece intacto.

# Findings closure table

| Finding previo | Estado | Prueba |
|---|---|---|
| C-W8B-01 | **CLOSED** | `dispatch_api(self, nombre_api, ctx, **args)` no expone selector de capacidad (`registro.py:171-190`); `dispatch_interno` hardcodea INTERNAL (`:192-201`). Payloads `capacidad`, `caller` y `modo` contra una INTERNAL dieron `HerramientaNoAccesible`, 0 ejecuciones. Una PUBLIC cuyo schema declara `capacidad: string` recibió esa clave como argumento normal. |
| C-W8B-02 | **CLOSED** | Claim con autoridad ausente rechaza (`binding_campana.py:213-220`); precedencia `ctx.tx > ctx > registro` (`:89-110`); mismatch rechaza antes de `dispatch` (`registro.py:220-228`). Probe: None+A rechaza; A+A acepta; A+B y B+A rechazan; tx=B no fue vencido por ctx/registro=A. Registro A permaneció A tras secuencia A → sin claim → B. |
| C-W8B-03 | **OPEN (residuo MODERATE)** | Traversal `../../B/...`, absoluto, `/`, `.`/`..` y symlink sí rechazan; pero `aventura_ligada_a("A", "", root)` devuelve `ok=True` por `binding_campana.py:174-175`, y `a\\b` se acepta en POSIX cuando existe esa aventura porque `_nombre_simple_segmento` sólo reconoce separadores nativos (`binding_campana.py:71-77`; `gestor.py:185-190`). La matriz exigida no cierra. |
| M-W8B-01 | **CLOSED** | Registro productivo real = 62 tools: 61 PUBLIC + 1 INTERNAL. `turno.confirmar` se registra en `bucle.py:173-177`, es INTERNAL, no está en schemas externos, EXTERNAL rechaza y la seam INTERNAL resuelve. |
| Minor-01 | **CLOSED** | Dobles de `test_cli.py` y `test_agent_tool_robustness.py` enumeran propiedades reales y conservan `additionalProperties: false`; no se abrió el schema ni se debilitó el validador. |
| Minor-02 | **OPEN** | Los oráculos añadieron `os.replace`, `os.rename`, `open`, `write_text`, `write_bytes`, `mkdir`, `unlink`, pero no interceptan ninguna primitiva de link (`os.link`/equivalente), pese al cierre exigido (`tests/test_capacidad_internal.py:401-428`; `tests/test_binding_campana.py:252-276`). |
| Minor-03 | **OPEN** | Hay autoridad ausente, traversal, absoluto, `/`, canónico y symlink, pero falta sensibilidad a `""` y `a\\b`; de hecho el test afirma que vacío es válido (`tests/test_binding_campana.py:109-115`). Quitar sólo la defensa de nombre simple no hace fallar el traversal existente porque containment aún lo rechaza; no hay fixture anidada que pruebe independientemente esa capa. |

# Exploit privilege retest

- Firma real: `dispatch_api(self, nombre_api, ctx, **args)`; no contiene `capacidad`, `caller`, `mode`, `modo`, `trusted` ni `internal`.
- Exploit original `dispatch_api("falsa_internal", None, **{"capacidad":"INTERNAL"})`: `HerramientaNoAccesible`, contador 0.
- Variantes `caller="INTERNAL"` y `modo="INTERNAL"`: mismo rechazo, contador acumulado 0.
- Tool PUBLIC con schema cerrado: `capacidad` se rechaza como propiedad extra. Tool PUBLIC con schema que declara `capacidad: string`: ejecución válida una vez y argumentos observados `{"capacidad":"hello"}`. La clave no autoriza.
- El gate ocurre antes de schema/`disponible`/`ejecutar` (`registro.py:211-228`).

# Trusted seam audit

- `dispatch_interno(self, nombre, ctx, **args)` fija `CAPACIDAD_INTERNAL` por control flow (`registro.py:192-201`) y pasa `args` como dict separado a `_despachar`; no hay capacidad enlazable desde kwargs.
- `rg` sólo encuentra `dispatch_interno` en su definición y tests; no existe caller productivo, LLM, CLI ni API que seleccione esa seam. Los bordes externos vivos usan `dispatch_api` (`bucle.py:564,678,821`; `agente.py:270`).
- `_despachar` es implementación privada compartida; ningún borde externo la llama.
- La seam INTERNAL ejecutó una INTERNAL con autoridad ctx=A; la misma tool por EXTERNAL rechazó. Mismatch de identidad continúa pasando por binding.
- Bypass legado W9-pending: `estado/coordinador.py:2460-2478` aún instancia `TurnoConfirmar` y llama `ejecutar` directamente; es código interno previo, no borde externo ni delta W8b. `RegistroHerramientas.dispatch` también sigue siendo seam legacy sin gate/schema, pero ningún borde externo nuevo la usa.

# Authority provenance

- Fuentes y precedencia verificadas en `binding_campana.py:89-110`: `ctx.tx.campaña_id` > `ctx.campaña_id`/`ctx.campana_id` > `RegistroHerramientas.campaña_autoridad`.
- `ctx.tx` procede del contexto transaccional del coordinador; W8b no lo conecta productivamente (W9).
- La autoridad runtime del registro se fija una vez desde el resultado confiable de `resolver_campaña`, no desde payload (`bucle.py:348-353`). En el producto, cada `SesionInteractiva` crea su propio registro y campaña; no hay singleton compartido.
- El atributo es mutable desde código Python con referencia al registro, pero no hay parser, schema, LLM, CLI ni API que lo escriba. En este diseño es configuración runtime per-registry, no payload. No se halló stale/bleed entre peticiones del mismo runtime.
- Contradicción probada: ctx.tx=B, ctx=A, registro=A produce autoridad B; claim A rechaza y claim B acepta. La fuente inferior no vence a tx.
- Preflight no muta `args`, ctx ni registro: comparación before/after en probe y auditoría de `registro.py:211-228`/binding puro. En rechazo tampoco hay asignación.

# Authority bleed probe

Secuencia sobre el mismo registro: fijar autoridad A → dispatch claim A = acepta → dispatch sin ctx/sin claim = acepta tool sin identidad y autoridad sigue A → dispatch claim B = `RECHAZO_IDENTIDAD`; autoridad final sigue A. El claim nunca se convirtió en autoridad. Matriz: None+claim A rechaza; A+A acepta; A+B rechaza; autoridad B+claim A rechaza.

# Cross-campaign

- PUBLIC mutante simulada + claim B + ctx=None + registro sin autoridad: `RECHAZO_IDENTIDAD`, 0 ejecuciones.
- Registro/ctx autoridad A + claim B: rechazo, 0 ejecuciones.
- Sesión durable B contra autoridad A: rechazo.
- `../../B/aventuras/av-b` contra A: rechazo.
- No se observó escritura ni mutación en esos rechazos.

# Traversal

Matriz empírica para `aventura_ligada_a("A", id, root)` con aventuras físicas A/av-b, B/av-b y A/`a\\b`:

| id | observado | requerido |
|---|---:|---:|
| `av-b` | True | True |
| `""` | **True** | False |
| `.` | False | False |
| `..` | False | False |
| `../av-b` | False | False |
| `../../B/aventuras/av-b` | False | False |
| `/tmp/av-b` | False | False |
| `a/b` | False | False |
| `a\\b` | **True (POSIX)** | False |
| `./av-b` | False | False |
| `av-b/..` | False | False |

La defensa de containment funciona, pero la defensa de nombre simple no es canónica para vacío/backslash. Además, los tests no son sensibles a retirar sólo esa primera capa: traversal y absoluto siguen cayendo por containment, y no construyen un nested-id existente. Por ello C-W8B-03 no está materialmente cerrado.

# Symlink

Symlink real `campañas/A/aventuras/link -> campañas/B/aventuras/av-b`: `aventura_ligada_a("A", "link", root)` devolvió False. `resolve()` + `relative_to(base)` (`binding_campana.py:181-188`) bloquea el escape. La aventura canónica A/av-b sigue aceptada.

# Product registry

- `_crear_registro` real con `GestorTransiciones`: 62 tools, 61 PUBLIC, 1 INTERNAL.
- Única INTERNAL: `turno.confirmar`; no hay duplicado PUBLIC.
- Schemas externos: 61; `turno_confirmar` ausente.
- Resolución interna/API exacta: `turno.confirmar`/`turno_confirmar` llegan al mismo objeto.
- Registro ocurre sólo cuando existe conmutador (`bucle.py:173-177`), condición que cumple el constructor productivo (`bucle.py:249-270`).

# turno.confirmar

- `capacidad_de(turno.confirmar) == INTERNAL` (`turno.py:65-68`).
- EXTERNAL rechaza por ambos vocabularios incluso con payload `capacidad="INTERNAL"`; no valida schema ni ejecuta.
- INTERNAL resuelve por ambos vocabularios; sin args retorna error de schema, demostrando que pasó capability sin ejecutar writer.
- No está en vocabulario LLM/API.
- `rg` adjudicado: referencias productivas son definición, registro W8b y bypass interno directo del coordinador pendiente de W9; el resto son schemas/anclas/tests, no una segunda instancia PUBLIC.

# Unsafe-window proof

Construcción desde cero: `_crear_registro` no publica el objeto durante altas; al retornar, (A) `turno.confirmar` está registrada, (B) schemas externos la omiten, (C) EXTERNAL rechaza, (D) INTERNAL resuelve. Las cuatro propiedades existen en el mismo estado W8b, sin paso W9 posterior. No hay ventana `registered ∧ ungated` observable.

# Zero-write

- Producción: lookup/capability/schema/binding son read-only; rechazos INTERNAL, unknown, schema, missing-authority, cross-campaign, traversal, absoluto y symlink no alcanzan `dispatch`.
- Snapshots byte-a-byte permanecieron iguales en tests/probes; oráculos cubren `open`, `Path.write_text`, `Path.write_bytes`, `mkdir`, `unlink`, `os.replace`, `os.rename`.
- Defecto de evidencia: no se intercepta `os.link`/otra primitiva link; Minor-02 permanece OPEN.
- Los malformed IDs `""` y `a\\b` no entran en la matriz de rechazo porque el binding los acepta; por ello no puede afirmarse zero-write/zero-execute de rechazo para la matriz contractual completa.

# Zero-execute

- Unknown, INTERNAL externa, schema inválido, missing authority, campaign mismatch, traversal/absolute/symlink y precondición falsa: contador de tool = 0 en los casos reconocidos.
- El camino de rechazo no importa ni llama `begin_unidad`, INTENT, `effect_seq`, producers, `publicar_tool_batch` ni `ToolInvocationPlan`; inspección de imports/call-sites confirma 0.
- Valid PUBLIC ejecuta exactamente una vez.
- Excepción contractual: vacío/backslash son aceptados por binding; pueden llegar a `ejecutar`, así que la matriz pedida no queda cerrada.

# Minors

1. **Minor-01 CLOSED:** dobles con propiedades reales, schemas cerrados, sin weakening.
2. **Minor-02 OPEN:** falta interceptar primitivas link en el oráculo zero-write.
3. **Minor-03 OPEN:** matriz/sensibilidad de binding omite vacío/backslash y no detecta aisladamente la retirada de canonical-name.
4. **Nuevo Minor N-W8B-01:** documentación stale en `src/dm_agent/herramientas/turno.py:12-13,44` dice que el registro productivo llega en W9, contradiciendo el código (`bucle.py:173-177`) y el ownership adjudicado de PLAN W8b. Corrección mínima: decir que el registro llega en W8b y sólo el uso/routing llega en W9.

Fixtures legacy adaptados (los 13 ficheros pedidos): 12 son clase A, autoridad runtime confiable añadida sin cambiar datos/resultado (`test_ataques_combate`, `test_cierre_sesion_integration`, `test_f441_robustez`, `test_reacciones_combate`, `test_tools_combate`, `test_tools_entidades`, `test_tools_ficha`, `test_tools_hp_xp`, `test_tools_inventario`, `test_tools_narrativa`, `test_tools_resumen`, `test_transicion_tools`); `test_tools_sesion` es A+B: fija autoridad y crea una sesión durable ligada/coherente con `dir_sesiones`. No se halló ocultación artificial de un mismatch ni cambio de comportamiento salvo la nueva precondición normativa. `test_cli`/`test_agent_tool_robustness` son dobles, tratados en Minor-01.

# W9 boundary

- Los +10 de `bucle.py` son conformes W8b: alta INTERNAL y autoridad runtime necesaria por el gate. No parsean raw tool data ni integran unidad/coordinador.
- Sin diff en `agente.py`; no hay `ctx.tx`/JOIN productivo, `LLMToolBatch` durable, `ToolInvocationPlan`, PLAN/APPLY routing, auto `turno.confirmar`, tool-result loop, migración de writers ni auditoría final de writers.
- `parsear_comando_tool` y loop legacy ya existían; no hay raw parse **nuevo** ni main-loop integration W8b.
- No hay startup R1-05 nuevo; la reparación R0-03 preexistente permanece. La asignación de autoridad es configuración del borde, no recuperación/startup nuevo.
- `campaña_autoridad` en `bucle.py` es scope W8b: únicamente alimenta el binding del dispatch legacy desde la campaña R1-04 ya resuelta. No es W9 creep.

# Previous-wave freeze

- `validacion_schema.py` byte-idéntico a commit W8a `a4f6f1ab376b8e37023f7eed529bbb37ae9669ed`: SHA-256 ambos `059c012f61ff232db62baa89b7bfad30de54068c6286806f65c592c2d3a48994`.
- Diff vacío: `estado/planificacion.py`, `herramientas/planificadores.py`, `estado/commit.py`, `estado/reconciliacion.py`, `estado/transicion.py`, `estado/atribucion.py`, `estado/coordinador.py`, producers W6 (`estado/eventos.py`, `persistencia/sesion.py`, `memoria/narrativa.py`) y `nucleo/agente.py`.
- Bypass audit: bordes externos vivos pasan por `dispatch_api`; no hay nueva arista externa a `dispatch_interno`/`_despachar`/`dispatch`. Legacy W9-pending documentado: coordinator invoca `TurnoConfirmar.ejecutar` directo y el main loop aún no usa ctx.tx/JOIN/producer routing.
- 0 raw parse nuevo, 0 main-loop integration, 0 ctx.tx/JOIN productivo nuevo, 0 startup R1-05 nuevo, 0 durable routing nuevo, 0 final writer audit.

# Sensitivity S1-S8

Por la orden READ-ONLY no se mutaron fuentes/tests; se auditaron las guardas y se ejecutaron probes/tests existentes. Hash/diff de producto tras probes coincide con el preflight.

- S1 payload privilege: sensible; exploit real rechaza antes de ejecutar.
- S2 ctx=None fail-open: sensible; `test_autoridad_ausente_fail_closed` y probe fallan si se devuelve ok sin autoridad.
- S3 containment/canonical removed: **incompleta**. Symlink hace sensible containment; los tests actuales no hacen sensible retirar sólo canonical-name, y producción acepta vacío/backslash.
- S4 turno no registrada: sensible por test productivo.
- S5 turno PUBLIC: sensible por cardinalidad/capacidad/visibilidad.
- S6 INTERNAL en schemas: sensible por comparación del vocabulario externo.
- S7 reject ejecuta: sensible por contadores/sentinela.
- S8 reject escribe: snapshot y primitivas principales son sensibles, pero no link; cierre incompleto.

# Gates

Todos los comandos ejecutados en conda `rpg`, sin alterar tests:

- W8b focal: **58 passed**.
- W8a: **51 passed**.
- W7: **47 passed**.
- W6: **76 passed**.
- W5: **73 passed**.
- W4: **77 passed**.
- W3: **170 passed**.
- W2b: **112 passed**.
- W2a durable: **41 passed**; regresión `test_transicion_estado.py`: **48 passed**.
- W1b: **66 passed**.
- W1a: **78 passed**.
- W0b: **17 passed**.
- W0a/baseline: **2 passed**.
- Auditorías `test_auditoria_*.py` reales: **106 passed**.
- `ruff check src tests scripts`: PASS.
- `ruff format --check src tests scripts`: PASS, 263 files formatted.
- `mypy src/dm_agent`: PASS, 85 source files.
- `python scripts/check_linea_base.py`: PASS.
- `python scripts/check_perfil.py`: PASS.
- Suite completa: **2929 passed in 179.81s**.

La suite verde no detecta los IDs contractualmente inválidos porque `tests/test_binding_campana.py:115` codifica vacío como válido y no prueba backslash con una aventura física de ese nombre.

# New findings

## C-W8B-03 (residuo) -> MODERATE -> binding canónico incompleto

- Cláusula: NK11.6/I-CAMP; matriz explícita de micro-closure para nombre simple canónico.
- Ruta/línea: `src/dm_agent/nucleo/binding_campana.py:71-77,174-176,224-243`; regla reutilizada `src/dm_agent/estado/gestor.py:185-190`; expectativa inversa `tests/test_binding_campana.py:109-115`.
- Reproducción: con A/av-b y A/`a\\b` existentes, `aventura_ligada_a("A", "", root).ok is True` y `aventura_ligada_a("A", "a\\b", root).ok is True`; ambos debían rechazar. La misma lógica omite la comprobación en dispatch para string vacío por el guard truthy.
- Consecuencia: el binding está incompleto y una petición contractualmente inválida puede llegar a la tool; no se obtiene zero-execute para toda la matriz. No se reprodujo escape cross-campaña con estos dos valores, por eso la severidad residual es Moderate, no Critical.
- Corrección mínima: rechazar presencia de `sesion_id`/`aventura_id` no-string o vacío, y definir nombre simple portable rechazando explícitamente ambos separadores `/` y `\\` antes de resolver; añadir la matriz exacta y una fixture nested/backslash existente que vuelva sensible la primera defensa por sí sola.

## Minor-02 -> MINOR -> oráculo zero-write incompleto

- Cláusula: cierre dirigido Minor-02 y matriz de primitivas exigida.
- Ruta/línea: `tests/test_capacidad_internal.py:401-428`, `tests/test_binding_campana.py:252-276`.
- Reproducción: inspección muestra patches para open/write/mkdir/unlink/replace/rename y ninguno para link.
- Consecuencia: un link accidental en rechazo no haría fallar el oráculo.
- Corrección mínima: interceptar `os.link` (y la API `Path` usada si aplica) en el mismo guard.

## Minor-03 -> MINOR -> sensibilidad de binding incompleta

- Cláusula: cierre dirigido Minor-03/S3.
- Ruta/línea: `tests/test_binding_campana.py:174-205`.
- Reproducción: no se prueban `""`, `a\\b`, `./av-b`, `av-b/..` como matriz completa; vacío se afirma válido en `:115`. Quitar sólo nombre-simple deja los casos existentes rechazados por containment/ausencia.
- Consecuencia: la regresión canónica real sobrevivió con suite verde.
- Corrección mínima: parametrizar la matriz exacta requerida y crear targets que existirían si la primera defensa faltara.

## N-W8B-01 -> MINOR -> documentación de ownership contradictoria

- Cláusula: PLAN W8b `:1056-1062,1109-1115`, HEAD gobierna.
- Ruta/línea: `src/dm_agent/herramientas/turno.py:12-13,44`.
- Reproducción: el texto dice “registro ... W9”; HEAD registra en `bucle.py:173-177` y PLAN adjudica W8b.
- Consecuencia: guía futura equivocada sobre la frontera de waves; sin path de ejecución.
- Corrección mínima: W8b registra; W9 sólo usa/rutea programáticamente.

# Critical

0 Critical abiertos. Se cerraron elevación EXTERNAL→INTERNAL, missing-authority/cross-campaign y traversal/symlink de escape material.

# Moderate

1 Moderate abierto: C-W8B-03 residual (vacío/backslash aceptados; binding canónico incompleto).

# Minor

3 Minor abiertos: Minor-02, Minor-03 y N-W8B-01. Minor-01 está cerrado.

# Final verdict

RECHAZADO — NO LISTO PARA COMMIT W8b.

C-W8B-01 CLOSED
C-W8B-02 CLOSED
C-W8B-03 OPEN (MODERATE RESIDUAL)
M-W8B-01 CLOSED
MINOR-01 CLOSED
MINOR-02 OPEN
MINOR-03 OPEN
0 Critical
1 Moderate
3 Minor
