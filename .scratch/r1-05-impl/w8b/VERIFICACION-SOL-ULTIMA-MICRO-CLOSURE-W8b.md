# Raw verdict

GREEN — APROBADO. La delta revalidada cierra C-W8B-01/02/03, M-W8B-01, Minor-01/02/03 y N-W8B-01. No se hallaron Critical, Moderate ni Minor abiertos. W8b está listo para commit.

# HEAD/status

- HEAD exacto: `a9588b1c8ead3925a1a421d47ba4a628fc302aef`.
- Staging vacío: `git diff --cached --name-only` no produjo salida.
- `git diff --check`: limpio antes y después de las sondas de sensibilidad.
- W8b permanece íntegramente sin commit en el working tree. Diff tracked: 21 rutas, 314 inserciones/73 borrados; los tres artefactos W8b nuevos (`binding_campana.py`, `test_binding_campana.py`, `test_capacidad_internal.py`) permanecen untracked.
- Producto W8b: `src/dm_agent/herramientas/base.py`, `registro.py`, `turno.py`, `src/dm_agent/nucleo/bucle.py` y el nuevo `src/dm_agent/nucleo/binding_campana.py`.
- Tests W8b/directos: nuevos `tests/test_binding_campana.py`, `tests/test_capacidad_internal.py`; modificados `tests/test_turno_confirmar_no_expuesta.py`, `tests/test_auditoria_dialecto_schema.py`, `tests/test_cli.py`, `tests/test_agent_tool_robustness.py`.
- Las 13 fixtures legacy adaptadas son: `test_ataques_combate.py`, `test_cierre_sesion_integration.py`, `test_f441_robustez.py`, `test_reacciones_combate.py`, `test_tools_combate.py`, `test_tools_entidades.py`, `test_tools_ficha.py`, `test_tools_hp_xp.py`, `test_tools_inventario.py`, `test_tools_narrativa.py`, `test_tools_resumen.py`, `test_tools_sesion.py`, `test_transicion_tools.py`. Doce sólo fijan la autoridad runtime coherente ya usada por sus payloads; `test_tools_sesion.py` además crea la sesión durable ligada y aporta `dir_sesiones`. Ninguna oculta un mismatch ni cambia datos para esquivar el contrato.
- `agente.py` no tiene diff. `bucle.py` tiene exactamente +10/-0: import/alta de `TurnoConfirmar` y autoridad runtime, ambas obligaciones W8b.
- Los demás untracked mostrados por `git status` son artefactos preexistentes/ajenos agrupados bajo `.claude/**`, `.qwen/**`, `.scratch/r0-*`, `.scratch/r1-02/**`, `.scratch/r1-03/**`, `.scratch/r1-04-recon/**`, `.scratch/r1-05-impl/w4/**`, `.scratch/r1-05-impl/w5/**`, `.scratch/r1-05-recon/**`, `.scratch/r1-recon/**`, más los documentos/backup históricos ya inventariados en las revisiones previas. No forman parte de la delta.
- No se modificó ninguna revisión RED ni adjudicación previa. Único fichero creado por esta revisión: este informe.

# Closure table

| Finding | Estado | Evidencia breve |
|---|---|---|
| C-W8B-01 | **CLOSED** | `dispatch_api` fija EXTERNAL por control flow y no acepta selector de capacidad (`registro.py:171-190`); payload `capacidad="INTERNAL"` contra INTERNAL rechazó con 0 ejecuciones, mientras una PUBLIC que declara ese campo lo recibió como dato. |
| C-W8B-02 | **CLOSED** | Autoridad ausente con claim y autoridad A/claim B rechazan antes de ejecutar (`binding_campana.py:226-255`, `registro.py:220-228`); probes dieron 0 ejecución/0 escritura. |
| C-W8B-03 | **CLOSED** | `_es_id_canonico` rechaza vacío y ambos separadores (`binding_campana.py:80-92`), seguido por `resolve`/`relative_to` (`:95-101,194-202`). Matriz, traversal y symlink pasaron. |
| M-W8B-01 | **CLOSED** | Registro productivo real: 62 total, 61 PUBLIC, 1 INTERNAL; única INTERNAL `turno.confirmar`, alta en `bucle.py:173-177`, oculta y rechazada externamente. |
| Minor-01 | **CLOSED** | Dobles de CLI/agente enumeran campos reales y mantienen schema cerrado; no hay apertura tautológica de `additionalProperties`. |
| Minor-02 | **CLOSED** | Oráculos incluyen `os.link` y `os.symlink` además de open/write/mkdir/unlink/replace/rename (`test_binding_campana.py:282-289`, `test_capacidad_internal.py:412-420`); ambas mutaciones fueron detectadas. |
| Minor-03 | **CLOSED** | Existe físicamente `campañas/A/aventuras/a\b/meta.json` y aun así se rechaza (`test_binding_campana.py:195-206`), separando canonicalidad de mera existencia. |
| N-W8B-01 | **CLOSED** | `turno.py:8-14,40-46` documenta W8b=registro productivo y W9=uso/routing, sin cambio funcional. |

# Empty

`aventura_ligada_a("A", "", root)` devolvió `False`. `validar_binding_de_despacho` con `aventura_id=""` y con `sesion_id=""` devolvió rechazo: la presencia no se confunde con ausencia. La causa está en `_es_id_canonico` (`binding_campana.py:88-92`) y los checks `is not None` del despacho (`:237-255`).

# Backslash

Se creó realmente `campañas/A/aventuras/a\b/meta.json` como nombre literal POSIX. `aventura_ligada_a("A", "a\\b", root)` devolvió `False`; la existencia física no vence la regla canónica (`binding_campana.py:90`).

# Canonical matrix

Resultado empírico para autoridad A:

| `aventura_id` | Resultado |
|---|---|
| `av-b` | **True** |
| `""` | False |
| `.` | False |
| `..` | False |
| `a/b` | False |
| `a\b` | False, aun existiendo físicamente |
| `../av-b` | False |
| `..\av-b` | False |
| `/tmp/av-b` | False |

`av-b`, id contractual válido con guion, conserva pertenencia; el endurecimiento sólo añade no-vacío y separadores portables al criterio de nombre simple, sin restringir el caso válido.

# Traversal

`../../B/aventuras/av-b` devolvió `False` aunque B/av-b existía. La defensa física no fue sustituida: `Path.resolve()` y `_contenida_en` mediante `relative_to()` siguen en `binding_campana.py:95-101,194-202`.

# Symlink

Con `campañas/A/aventuras/link -> campañas/B/aventuras/av-b`, `aventura_ligada_a("A", "link", root)` devolvió `False`. El id es simple, por lo que esta sonda prueba específicamente containment tras resolver el symlink.

# Valid local id

Con `campañas/A/aventuras/av-b/meta.json` real, `aventura_ligada_a("A", "av-b", root)` devolvió `True`.

# Zero-write

Matriz final instrumentada: id vacío, backslash literal existente, traversal, symlink escape, autoridad ausente, autoridad A/claim B y EXTERNAL→INTERNAL. Todos rechazaron; contador total de `ejecutar` = 0 y lista de primitivas de escritura observadas = `[]`. El oráculo interceptó `builtins.open`, `Path.write_text`, `Path.write_bytes`, `Path.mkdir`, `Path.unlink`, `os.replace`, `os.rename`, `os.link` y `os.symlink`.

Los tests permanentes aportan además snapshot byte-a-byte (`test_binding_campana.py:246-267`) y oráculos independientes (`:270-290`, `test_capacidad_internal.py:401-430`). En las rutas rechazadas no se alcanzan BEGIN, INTENT, `effect_seq`, producer, batch ni plan: el gate/binding retorna antes de `dispatch` (`registro.py:211-228`), la tool instrumentada tuvo 0 ejecuciones y no hay integración W9 nueva en `bucle.py`/`agente.py`.

# Link/symlink oracle

Cobertura explícita confirmada en ambos oráculos permanentes. Sensibilidad empírica:

- mutar `_rechazo` para llamar `os.link(...)` hizo fallar `test_binding_no_usa_primitivas_de_escritura` (1 failed);
- mutar `_rechazo` para llamar `os.symlink(...)` hizo fallar el mismo test (1 failed).

En ambos casos se restauró el fichero; SHA-256 antes/después de `binding_campana.py` fue idéntico: `6909ce16eb08e822c6f0ad151433358ec0399a1f9907576060aa597f84edcced`.

# Sensitivity

- Reintroducir temporalmente `if not aventura_id: return _ok()` hizo fallar `test_aventura_ligada` en `tests/test_binding_campana.py:116` (1 failed).
- Retirar temporalmente el rechazo de `\` hizo fallar `test_id_no_canonico_rechaza_aunque_el_path_literal_exista` en `:206` (1 failed).
- Las mutaciones `os.link` y `os.symlink` hicieron fallar el oráculo en `:278`.
- Todas las mutaciones se restauraron en `finally`; hash del producto idéntico, `git diff --check` limpio y diff productivo igual al pre-probe.

# Doc ownership

`src/dm_agent/herramientas/turno.py:8-14` dice expresamente que W8b asigna INTERNAL y registra productivamente, mientras W9 usa/rutea desde el main loop. La docstring de clase repite la misma frontera en `:43-46`. N-W8B-01 queda cerrado; es documentación, sin cambio de ejecución.

# C-W8B-01 smoke

- `dispatch_api(internal_tool, ctx, **{"capacidad":"INTERNAL"})`: `HerramientaNoAccesible`, 0 ejecuciones.
- PUBLIC con schema que declara `capacidad` recibió `{"capacidad":"dato-legitimo"}` y ejecutó una vez: el campo es dato, no autorización.
- La separación estructural está en `registro.py:171-201`; `_despachar` recibe `args` como dict separado del selector (`:203-228`).

# C-W8B-02 smoke

- Registro sin autoridad + claim `campaña_id="A"`: rechazo, 0 ejecuciones/escrituras.
- Autoridad A + claim B: rechazo, 0 ejecuciones/escrituras.
- Autoridad A + claim A: el camino válido permanece aceptable en los tests permanentes (`test_capacidad_internal.py:274-280`).

# M-W8B-01 smoke

Se construyó el registro productivo real mediante `_crear_registro` con `GestorTransiciones`. `turno.confirmar` quedó registrada como INTERNAL sin paso W9, ausente de `esquemas_disponibles`, rechazada por `dispatch_api` en ambos vocabularios y reconocida por `dispatch_interno` (la sonda sin payload llegó al rechazo de schema, no a capability). Una INTERNAL de prueba con autoridad válida ejecutó por la seam confiable.

# Registry counts

- Total: **62**.
- PUBLIC: **61**.
- INTERNAL: **1**.
- INTERNAL exacta: **`turno.confirmar`**.
- Schemas externos: **61**.
- `turno_confirmar` en schemas externos: **no**.

# Unsafe-window proof

Construcción desde cero de `_crear_registro`: el objeto no se publica durante las altas y, al retornar, satisface simultáneamente: (A) `turno.confirmar` registrada (`bucle.py:173-177`), (B) schemas externos la omiten (`registro.py:230-239`), (C) despacho externo la rechaza (`:171-190,211-216`), (D) seam interna la reconoce (`:192-201`). No se necesita ningún paso W9; no existe estado observable `registered ∧ ungated`.

# W8a freeze

`src/dm_agent/herramientas/validacion_schema.py` es byte-idéntico al commit W8a `a4f6f1ab376b8e37023f7eed529bbb37ae9669ed`: SHA-256 en ambos lados `059c012f61ff232db62baa89b7bfad30de54068c6286806f65c592c2d3a48994`.

Diff vacío en W7/W6/W5/W4: `estado/planificacion.py`, `herramientas/planificadores.py`, `estado/commit.py`, `estado/reconciliacion.py`, `estado/transicion.py`, `estado/atribucion.py`, `estado/coordinador.py`, `estado/eventos.py`, `persistencia/sesion.py`, `memoria/narrativa.py`. `agente.py` también está intacto.

# W9 boundary

El diff exacto de `bucle.py` contiene sólo el import/registro INTERNAL (`:53,173-177`) y la autoridad runtime confiable (`:350-353`), ambos de W8b. `agente.py` no cambió. No hay delta de raw tool parse, `ctx.tx`, JOIN, `LLMToolBatch`, `ToolInvocationPlan`, PLAN/APPLY, auto-confirm, tool-result loop ni startup. Búsqueda en `bucle.py`/`agente.py` no encontró `dispatch_interno`, `LLMToolBatch`, `ToolInvocationPlan`, `ctx.tx`, JOIN, `publicar_tool_batch` ni `begin_unidad`. W9 permanece intacta.

# Gates

Todos ejecutados en conda `rpg`, sin alterar tests:

| Gate | Resultado real |
|---|---:|
| W8b focal (`capacidad` + `binding` + `turno`) | **59 passed** |
| W8a | **51 passed** |
| W7 | **47 passed** |
| W6 | **76 passed** |
| W5 | **73 passed** |
| W4 | **77 passed** |
| W3 | **170 passed** |
| W2 (W2a+W2b) | **153 passed** |
| W1 (W1a+W1b) | **144 passed** |
| W0b harness | **15 passed** |
| audit (`tests/test_auditoria_*.py`) | **106 passed** |
| baseline | **2 passed** |
| `ruff check src tests scripts` | PASS |
| `ruff format --check src tests scripts` | PASS, 263 files |
| `mypy src/dm_agent` | PASS, 85 source files |
| `python scripts/check_linea_base.py` | PASS |
| `python scripts/check_perfil.py` | PASS |
| suite completa | **2930 passed in 179.73s** |

# New findings

Ninguno.

# Critical

0 Critical.

# Moderate

0 Moderate.

# Minor

0 Minor abiertos.

# Final verdict

GREEN — R1-05 W8b está listo para commit. Todos los findings adjudicados están cerrados, la matriz canónica y las defensas físicas fallan cerradas, el rechazo es zero-write/zero-execute, `turno.confirmar` está productivamente INTERNAL e invisible externamente, no existe ventana insegura, las waves previas están congeladas y W9 no fue tocada.

R1-05 W8b ÚLTIMA MICRO-CLOSURE APROBADA
C-W8B-01 CLOSED
C-W8B-02 CLOSED
C-W8B-03 CLOSED
M-W8B-01 CLOSED
Minor-01 CLOSED
Minor-02 CLOSED
Minor-03 CLOSED
N-W8B-01 CLOSED
EMPTY aventura_id FAIL-CLOSED
BACKSLASH aventura_id FAIL-CLOSED
CANONICAL BINDING APROBADO
TRAVERSAL FAIL-CLOSED
SYMLINK ESCAPE FAIL-CLOSED
ZERO-WRITE LINK/SYMLINK APROBADO
REJECTION ZERO-WRITE
REJECTION ZERO-EXECUTE
turno.confirmar INTERNAL PRODUCTIVA
turno.confirmar INVISIBLE EXTERNAMENTE
turno.confirmar EXTERNAL REJECT
TRUSTED INTERNAL SEAM APROBADA
0 VENTANA REGISTERED+UNGATED
W8a CONGELADA
W7/W6/W5/W4 CONGELADAS
0 RAW PARSE
0 MAIN-LOOP INTEGRATION
0 STARTUP
W9 BOUNDARY INTACTO
0 Critical
0 Moderate
LISTO PARA COMMIT W8b
