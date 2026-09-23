# RECON DE IMPLEMENTACIÓN R1-05 — Checkpoint / autosave coherente

> **Documento NO normativo.** Evidencia de reconocimiento del árbol para redactar el PLAN.
> Autoridad normativa ÚNICA: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (APPROVED / CANONICAL).
> El documento `doc/specs/2026-09-21-r1-05-checkpoint-autosave-coherente.md` es HISTORICAL /
> NON-NORMATIVE y **no** se ha usado para completar huecos: sólo se ha leído su cabecera de estado.
> Árbol + kernel son la autoridad. Este RECON no decide semántica: sólo describe el árbol real.
>
> Recon medido en HEAD `b19521e52edaa2a6a02fac58d01e460e676c895f` (`test: registra el cierre
> documental de la SPEC R1-05`).
> Baseline de árbol verificado en esa HEAD (ver §0).

---

## 0. Baseline medido (HEAD b19521e)

Comandos reales del repo (`Makefile`, `pyproject.toml`), ejecutados en el entorno `rpg`:

| comando | resultado | observación |
|---|---|---|
| `python --version` | `3.11.14` en `~/miniconda3/envs/rpg` | correcto (§1 AGENTS.md) |
| `pytest -q` | **2035 passed in 74.34s** | suite verde, sin fallos ni warnings |
| `ruff check .` | **All checks passed!** | limpio |
| `ruff format --check .` | **32 files would be reformatted, 386 already formatted** | **NO es gate** (`make check` = `lint test check-config check-regresion`, sin `format --check`); estado preexistente, no bloquea |
| `mypy src/dm_agent` | **Success: no issues found in 65 source files** | limpio |
| `python scripts/check_perfil.py` | `✓ configuración válida` | verde |
| `python scripts/check_linea_base.py` | `✓ contrato de regresión válido` | verde **sin re-anclar** (R0-04) |
| `make check` | `lint test check-config check-regresion` | sin target `format`; `pytest` va con `-v` |

**`filterwarnings=["error"]`** está activo (`pyproject.toml`): un warning nuevo es rojo.
**`testpaths=["tests"]`, `pythonpath=["."]`** (los tests importan `src` por `pip install -e`).

**Baseline failure:** ninguno. El único gate nominalmente rojo es `ruff format --check`, que **no**
forma parte de `make check` ni de la definición de hecho del repo (§20 AGENTS.md manda
`ruff format` como formatter, pero `make check` no lo usa como gate). Decisión de baseline: **no
bloquea R1-05**, y no se "arregla de paso".

---

## 1. Módulos reales afectados (por capa)

### 1.1 Esquemas (`src/dm_agent/esquemas/`)

| fichero | línea | estado real |
|---|---|---|
| `estado.py` | 36 | `EstadoPartida` v1 **real**: `id`, `campaña_id`, `personaje_activo_id`, `fase_actual` (`FaseActual` StrEnum con 6 variantes: `exploracion/social/combate/descanso/viaje/gestion`), `escena_actual: str = ""`, `turno: int = 0`, `sesion_id: str|None = None`, `version_schema: int = 1`. `extra="forbid"`. **NO** tiene validador de versión (a diferencia de `Campaña`). **NO** tiene `sesion_bytes_confirmados`, `evento_confirmado_id`, `narrativa_bytes_confirmados`, `eventos_byte_offset` ni ninguna huella de prefijo. |
| `evento.py` | 40 | `Evento` pydantic: `id`, `timestamp` (default_factory `_ahora_utc`), `tipo`, `actor?`, `objetivo?`, `tool?`, `datos: dict`, `motivo?`, `version_schema: int = 1`. `extra="forbid"`. `crear_evento` genera `id` uuid4. **NO** tiene `campaña_id` (kernel N37/A33 lo prohíbe). |
| `narrativa.py` | 52 | `EntradaNarrativa`: `id`, `timestamp` (default_factory), `campaña_id`, `sesion_id?`, `tipo: str` (libre), `titulo: str = ""`, `contenido`, `tags: list[str]`, `importancia: int 1..5`, `origen: Origen?`, `version_schema: int = 1`. `extra="forbid"`. `crear_entrada` acepta `id` explícito (clave para sellar bytes). |
| `campana.py` | ~130 | `Campaña` con `version_schema` y **model_validator** que rechaza ≠ 1 con mensaje que contiene «migración» (patrón espejo que pide NK1.9). |
| `comun.py` | — | `CadenaNoVacia`. |
| `ficha.py`, `combate.py`, `entidades.py`, `aventura.py`, `seleccion_campana.py` | — | estados de dominio, no se tocan salvo como target prueba. |

**Gap vs kernel:** `M` v2 (NK1.1) **no existe**. Hay que añadir 7 campos nullable
(`sesion_bytes_confirmados`, `sesion_prefix_sha256`, `evento_confirmado_id`, `eventos_byte_offset`,
`eventos_prefix_sha256`, `narrativa_bytes_confirmados`, `narrativa_prefix_sha256`) y bumpear
`version_schema` a `2` con **gate estricto** (mirror de `Campaña`) — NK1.1 regla 1, NK1.9.

### 1.2 Coordinador / protocolo de unidad

**No existe ningún símbolo de R1-05**: `TurnoPendiente`, `turno_pendiente.json`, `EfectoPersistido`,
`effect_seq`, `fase_ejecucion`, `FaseEjecucion`, `ConfirmedPrefix`, `atribuir_tail`, `validar_U`,
`TestigoStorage`, `inventario_productivo`, `replay_envelope`, `NAMESPACE_R1_05`, `turno.confirmar`,
`validar_argumentos_herramienta`, `clasificacion_storage` — **0 ocurrencias en `src/`**.
(grep verificado; exit 1 en todas.)

Todo el subsistema de unidad de R1-05 es **greenfield** sobre la infraestructura R0-03/R1-04.

### 1.3 R0-03 (`src/dm_agent/estado/transicion.py`, 1524 líneas) — conmutador real

| elemento real | línea | semántica |
|---|---|---|
| `GestorTransiciones` | 312 | conmutador. `__init__(gestor, registro_eventos, *, combate_gestor?, entidades_gestor?)`. |
| `ruta_pendiente(campaña_id)` | 330 | `raiz / campañas / <c> / transicion_pendiente.json` → `P`. |
| `guardar_ficha(c, ficha, eventos, *, tool?)` | 341 | `_preparar` → `_validar` → `_abrir` → `_escribir_estado_ficha` → `_commit`. |
| `guardar_estado(c, escritor, nombre_archivo, modelo)` | 371 | **escalón sin evento** (para el delegado de `GestorEstado`); no abre pendiente; **no** resuelve el token `meta`. |
| `guardar_combate(...)` | ~460 | con `referencia` (`activo.json`). |
| `guardar_entidad(...)` | ~510 | proyección por lista. |
| `guardar_campaña(campaña, eventos, *, tool?)` | 562 | escalón con ≥1 evento, `O_EXCL` del `meta.json` (cero sobrescritura). |
| `registrar_evento(c, evento)` | 843 | pendiente `solo_evento=True` (sin huella de estado). |
| `reparar(c)` | 873 | envuelve `_reparar`; `OSError` → `TransicionPendienteNoResolvible`. |
| `_asegurar_libre(c)` | 893 | = `reparar(c)` (paso 0). |
| `_reparar` | ~965 | lee `P`; `sanear_cola(E)`; compara huella de estado; `descarte` total si huella difiere; `_registrar_evento` (dedupe por `id` vía `afirmar_evento`); replay de referencia; **`unlink` del pendiente SIEMPRE**. |
| `_ruta_del_pendiente(ruta_rel, c)` | 1225 | resuelve prefijo (`combates/`, `entidades/`, `estado_partida` → `ruta_estado_partida`; resto → `ruta_campaña/<ruta_rel>`). |
| `_abrir(...)` | 1279 | `_escribir_pendiente` (`O_EXCL`); `FileExistsError` → `TransicionInterrumpida`. |
| `_texto_pendiente(...)` | ~1310 | JSON con `version:1`, `campaña_id`, `tool`, `abierto_en`, `target:{ruta_rel, huella, eventos}`, `referencia`, `solo_evento?`. |
| `_commit(paso, eventos, *, referencia?)` | 1389 | paso 4 referencia → `_apendar_pendientes` (dedupe por `id`) → `_cerrar`. |
| `_cerrar(c)` | 1413 | `unlink(missing_ok=True)` del pendiente. |

**Orden real (R0-03 §4):** `_abrir`(P) → estado → referencia → append evento(s) → `unlink(P)`.
El kernel lo reutiliza **byte a byte** (K0.6) para cada transición individual.

**Clases de error reales:** `TransicionInterrumpida`, `TransicionPendienteNoResolvible`,
`EscritorNoCableado`, `GestorEntidadesNoCentralizado`, `EventoDivergente`.

**Gap vs kernel:** no existe el concepto de unidad `U`, ni el commit canónico como *una única*
llamada `turno.confirmar`, ni la distinción `PREDECESSOR`/`COMMIT_PENDIENTE`/`TARGET` (NK9.4). R0-03 es
el nivel de la transición de dominio `P`; R1-05 añade el nivel `U` **encima**, sin modificar el
protocolo de `P`.

### 1.4 Persistencia de sesión (`src/dm_agent/persistencia/sesion.py`, 431 líneas)

| elemento real | línea | semántica |
|---|---|---|
| `Sesion.crear(dir_sesiones, id?, campaña_id?)` | ~215 | `O_CREAT\|O_EXCL`; cabecera `{"tipo":"sesion","campaña_id":…,"timestamp":…}` escrita **por el descriptor exclusivo + `os.fsync`**; perdedor espera cabecera completa. **Sin rama de reapertura.** (≈ `crear_sesion_estricta`, NK8.4). |
| `campaña_de_apertura()` | ~283 | lee **solo la primera línea física** en binario; 4 resultados: sin cabecera→`None`; válida→`campaña_id`; corrupta (`tipo=sesion` sin campaña válida)→`ErrorSesionInvalida`; línea no completa/no-UTF8/no-JSON→`ErrorSesionInvalida`. (Es la relación durable D-13 que el kernel usa para `sesion_ligada_a`, NK1.5-ter regla 2.) |
| `_append(registro)` | ~360 | `registro.setdefault("timestamp", _ahora())`; `open("a", encoding="utf-8")`; `json.dumps(registro, ensure_ascii=False) + "\n"`. **Renderer real de `S`: `json.dumps(..., ensure_ascii=False)` (espaciado por defecto).** Sin `fsync`. |
| `registrar_usuario / registrar_asistente / registrar_tool_call / registrar_tool_result` | ~370-390 | cuatro apéndices, cada uno un `_append`. |
| `historial()` | ~397 | caché en memoria invalidada tras `_append`. |
| `Sesion.ultima(dir)` | ~347 | por `st_mtime` (fallback histórico; retirada es R1-06, NK11.4 autoridad de sesión). |

**Gap vs kernel:** `_append` genera el `timestamp` internamente vía `setdefault`, pero **acepta uno
explícito** si el registro lo trae → la condición 5 de NK1.11 se satisface: **un adapter interno
R1-05 puede sellar los bytes exactos** ⇒ `Sesion` es `REPLAYABLE`, **no residuo** (NK1.11-bis).
El renderer de `S` (espaciado, `ensure_ascii=False`) está medido y coincide con NK1.6.

### 1.5 Narrativa (`src/dm_agent/memoria/narrativa.py`, 94 líneas)

| elemento real | línea | semántica |
|---|---|---|
| `GestorMemoriaNarrativa.registrar_entrada(entrada)` | 59 | **DOS** escrituras: `entradas.jsonl` (`entrada.model_dump_json() + "\n"`, **compacto**) y `bitacora.md` (`_seccion_markdown(entrada) + "\n"`). `open("a")` sin `fsync`. |
| `_seccion_markdown(e)` | 29 | renderer puro del `.md`: `## {ts} — {Tipo}` [+ `: {titulo}`], `""`, `contenido`, `""`, `Tags: …`, `Importancia: …`, `Origen: …`. |
| `listar_entradas(c, limite=20)` | 75 | devuelve las últimas `limite`. |
| `ruta_entradas` / `ruta_bitacora` | 45/51 | `campañas/<c>/narrativa/entradas.jsonl` y `.../bitacora.md`. |

**Gap vs kernel:** el renderer de `N` es `entrada.model_dump_json() + "\n"` (compacto), medido y
coincide con NK1.6. `EntradaNarrativa` acepta `id`/`timestamp` explícitos vía `crear_entrada` ⇒
`N` es `REPLAYABLE`. `bitacora.md` es un artefacto **proyectado** (NK8.4bis): hoy se escribe en la
misma llamada, no hay regeneración determinista ni detección de divergencia; R1-05 añade
`regenerar_bitacora` (función pura de `N` confirmado) y el punto de detección (NK11.2-bis escalón 8).

### 1.6 Eventos (`src/dm_agent/estado/eventos.py`, 203 líneas)

| elemento real | línea | semántica |
|---|---|---|
| `RegistroEventosEstado.registrar(c, evento)` | 50 | append de `evento.model_dump_json()` con `flush`+`fsync` (`_append_linea_duradera`). **Sin dedupe**. |
| `contiene_id(c, id)` | 57 | `any` sobre `_lineas_crudas`. |
| `_lineas_crudas(c)` | ~72 | **lector TOLERANTE**: omite líneas vacías y no-JSON. (NK11.4 lo prohíbe como oráculo de adjudicación.) |
| `buscar_por_id(c, id)` | ~95 | devuelve el `Evento` o `None`. |
| `afirmar_evento(c, evento)` | ~110 | dedupe por `id`: ausente→escribe; idéntico→no escribe; distinto→`EventoDivergente`. (primitiva de la reparación.) |
| `assert_no_divergentes(c, eventos)` | ~140 | fail antes de escribir. |
| `sanear_cola(c)` | ~165 | única excepción a "no se toca": resuelve la última línea sin `\n` (completa→añade salto; fragmento→retira). |
| `listar(c)` | ~198 | **ESTRICTO**: `Evento.model_validate(json.loads(linea))`; revienta con línea mala. |

**Gap vs kernel:** no hay `validar_eventos_estricto` con los 6 detectores de NK11.4 (línea no parsea,
versión no soportada, truncado, bytes extra, duplicado, divergente, commit esperado ausente). El
gate estructural (pregunta A de NK11.4-bis) es nuevo.

### 1.7 E/S atómica (`src/dm_agent/estado/io.py`, 69 líneas)

| primitiva real | semántica | gap vs kernel |
|---|---|---|
| `_escribir_json_atomico(ruta, texto)` | `mkstemp` + write + `flush` + `os.fsync(fd)` + `os.replace` | **NO** hace `fsync` del **directorio** (kernel NK14 lo exige para `U` y `M`). |
| `_crear_exclusivo(ruta, texto)` | `os.open(O_WRONLY\|O_CREAT\|O_EXCL)` + write + `flush` + `fsync` | escribe **en la ruta publicada**: un corte a mitad deja un fichero truncado en la ruta publicada. Kernel `crear_pending_durable_exclusivo` exige `tmp + fsync + os.link + unlink(tmp) + fsync(dir)`. **NO** usa `os.link`. |
| `_append_linea_duradera(ruta, linea)` | `open("a")` + write + `flush` + `os.fsync` | best-effort; sin `fsync` de directorio. |
| `_reescribir_contenido(ruta, texto)` | = `_escribir_json_atomico` | usada por `sanear_cola`. |

**Gap vs kernel:** faltan `fsync_dir`, `os.link` (publicación exclusiva), `unlink_durable`. Las tres
primitivas que el kernel nombra (`crear_pending_durable_exclusivo`, `actualizar_pending_atomico_durable`,
`eliminar_pending_durable`) **no existen**.

### 1.8 Bucle / agente

| elemento real | fichero:línea | semántica |
|---|---|---|
| `SesionInteractiva.__init__` | `bucle.py:188` | construye gestor, registro eventos, narrativa, entidades, combate, resumidor, cierre, **conmutador único** `transiciones_de_bucle(...)`, registro de tools, y resuelve la campaña (R1-04). `_reparar_arranque(campaña_id)` (paso `reparar` R0-03). |
| `_raiz_storage` / `_dir_sesiones` | `bucle.py:175/181` | `storage/` y `storage/sesiones` (global, hermano de `campañas/`). |
| `SesionInteractiva.procesar(texto)` | `bucle.py:511` | `nueva_sesion()` si no hay agente → `agente.responder(texto)`. |
| `nueva_sesion()` | `bucle.py:418` | `Sesion.crear(dir_sesiones, campaña_id=self.campaña_id)`; traduce `ErrorSesionInvalida`. |
| `continuar_ultima()` | `bucle.py:445` | valida `campaña_de_apertura` vs campaña resuelta. |
| `cerrar_sesion()` | `bucle.py:517` | resumen + preparación (`cierre_sesion.cerrar_sesion`) → 2 entradas narrativas. |
| `ejecutar_tool_manual(linea)` | `bucle.py:685` | comando `/tool`: `parsear_comando_tool` → `_dispatch_y_formatear` (registra `tool_call`/`tool_result` en `S`; **no** es turno). |
| `_dispatch_y_formatear` | `bucle.py:653` | `registro.dispatch_api(nombre_api, ctx=None, **argumentos)`; captura `TypeError`/`Exception`. |
| `AgenteDM.responder(entrada)` | `agente.py:358` | `sesion.registrar_usuario` → `_messages_base` → `cliente.chat(tools=tools)`; itera; por cada `tc` en `resp.tool_calls`: **`registrar_tool_call` → `_ejecutar_tool_call` → `registrar_tool_result`**; protege duplicados y pseudo-calls. `max_iter_turno`. |
| `AgenteDM._ejecutar_tool_call(tc)` | `agente.py:~300` | `registro.dispatch_api(tc.nombre_api, ctx=None, **tc.argumentos)`; nunca lanza (tool-error→`ok=False`). |
| `construir_mensajes_llm` | `agente.py:~150` | un único `system` (F6.5.1). |

**Puntos de entrada externos reales (hosts del `BEGIN`):** `bucle.py` / `cli.py`:
`--nueva`/`--continuar` (arranque), `procesar`→`responder` (NORMAL), `ejecutar_tool_manual` (`/tool`),
`cerrar_sesion` (`/cerrar`), y el bootstrap de arranque cuando no hay `M`.

**Gap vs kernel:** no hay FASE 0 (validación pura pre-BEGIN), ni `BEGIN`/`JOIN`, ni `U`, ni
`fase_ejecucion`, ni persistencia de `user`/`assistant`/`tool_call`/`tool_result` como efectos
inscritos con INTENT antes del efecto, ni `LLMToolBatch`/`ToolInvocationPlan`. `responder` apenda
`user` **antes** de llamar al modelo (kernel NK11.1 lo reconoce: la validación de args de un
`ToolCall` es `JOIN-FASE-0` antes del INTENT de esa tool).

### 1.9 Herramientas

| elemento real | fichero:línea | semántica |
|---|---|---|
| `Herramienta` protocol | `herramientas/base.py:29` | 7 miembros: `nombre`, `descripcion`, `schema`, `requiere`, `modifica`, `disponible`, `ejecutar`. **NO** hay `capacidad` (kernel NK11.1 lo añade con default `"PUBLIC"`). |
| `ResultadoHerramienta` | `base.py:22` | `ok`, `datos`, `eventos`, `errores`, `avisos`. |
| `RegistroHerramientas` | `herramientas/registro.py` | `registrar`, `obtener`, `nombre_api_a_interno`, `dispatch`, `dispatch_api`, `esquemas_disponibles`, `__len__`, `__contains__`. `dispatch_api` → `nombre_api_a_interno` → `dispatch` → `disponible` → `ejecutar`. **Sin gate `INTERNAL`, sin validación de schema**. |
| Factories mutantes | `crear_tools_{ficha,hp_xp,inventario,condiciones,entidades,combate,aventura}` | cableadas con `transiciones=` por `bucle.py`. |
| Writers directos a `N` (auditados C-6/C-61) | `consecuencia.py:398` (`resolver_caida`, `modifica=[]`), `exploracion.py:1023/1230` (`resolver_accion`/`tirada_habilidad`) | llaman `gestor_memoria.registrar_entrada(entrada)` **sin conmutador**. Kernel NK4.7-quater los clasifica **mutantes por efectos reales**. |
| `escena.transicionar` | `escena.py:567` | `crear_entrada(tipo="transicion_escena", tags=["transicion", destino_normalizado, enfoque, personaje_id], …)` + `registrar_entrada`. Productor único del tipo `transicion_escena` (NK9.5/K1.10). |
| `narrativa.registrar` | `narrativa.py:81` | `registrar_entrada`; el kernel K1.10 exige que **rechace** `tipo=transicion_escena`. |

**Gap vs kernel:** no hay `capacidad` (`INTERNAL`), ni `validar_argumentos_herramienta` (validador
JSON-Schema interno del dialecto real), ni el gate `EXTERNAL` que rechaza `INTERNAL` antes del BEGIN.
Las tres tools directas a `N` no pasan por el conmutador.

### 1.10 Campaña / R1-04

| elemento real | fichero | semántica |
|---|---|---|
| `resolver_campaña` | `estado/resolucion_campana.py` | vías: explícita / persistida / legacy; `"ninguna"`→error en el borde. |
| `guardar_seleccion_de_campaña` | `estado/seleccion.py` | `storage/seleccion_campana.json` (atómico). |
| `Campaña` | `esquemas/campana.py` | `meta.json` con gate de versión. |
| `ContratoDeDirectorios` | `estado/gestor.py` | directorios reales: `fichas/`, `combates/`, `snapshots/`, `entidades/`, `aventuras/`, `narrativa/`, y en la raíz `estado_partida.json`, `meta.json`, `eventos.jsonl`, `transicion_pendiente.json`. |

**Gap vs kernel:** no existe `CONTRATO_DE_DIRECTORIOS` (constante única del kernel NK12.3) ni
`inventario_productivo(scope)`, ni `es_artefacto_protocolario_no_autoritativo(path)`, ni
`es_storage_nuevo_bootstrapeable(campaña_id)` con las 8 cláusulas P1-P8 incluida P6′ por campaña
objetivo. Tampoco `clase_sesion(s)` (S0-S5).

---

## 2. Clases / funciones reales clave a reutilizar (no reescribir)

- `GestorTransiciones.{_abrir,_commit,_cerrar,reparar,_asegurar_libre}` — protocolo `P` (K0.6: byte a byte).
- `RegistroEventosEstado.{registrar,afirmar_evento,buscar_por_id,contiene_id,sanear_cola,listar}`.
- `Sesion.{crear,_append,registrar_*,campaña_de_apertura,historial}` — con adapter interno para sellar bytes.
- `GestorMemoriaNarrativa.{registrar_entrada,_seccion_markdown}` — renderer compacto de `N`.
- `GestorEstado.{guardar_estado_partida,escribir_estado_partida_por_texto,guardar_ficha,escribir_ficha_por_texto}`.
- `estado/io._escribir_json_atomico`, `_crear_exclusivo` (base para las nuevas primitivas durables).
- `resolver_campaña` / `campaña_de_apertura` — binding de campaña (espejo de `sesion_ligada_a`).
- `_crear_registro(gestor, registro_eventos, memoria, resumidor, cierre, dir_sesiones, entidades, combate, transiciones=…)` — punto de cableado.
- `transiciones_de_bucle(...)` — construcción del conmutador único.

## 3. Writers reales (inventario para producer discipline)

| escritor | artefacto | clase de efecto (kernel) | recovery disponible hoy |
|---|---|---|---|
| `GestorEstado.escribir_estado_partida_por_texto` | `M` | commit (`turno.confirmar`) | R0-03 `P` (a nivel transición) |
| `GestorEstado.escribir_ficha_por_texto` | `fichas/<id>.json` | `EVENT_BACKED` (dominio) | R0-03 |
| `GestorCombateNarrativo.guardar_por_texto` | `combates/<id>.json` | `EVENT_BACKED` (dominio) | R0-03 |
| `escribir_lista_en` / `memoria/entidades._guardar` | `entidades/*.json` | `EVENT_BACKED` (dominio) | R0-03 |
| `escribir_meta_por_texto` / `escribir_meta_aventura_por_texto` | `meta.json`, `aventuras/<aid>/meta.json` | `EVENT_BACKED` (dominio) | R0-03 |
| `RegistroEventosEstado.registrar` | `eventos.jsonl` | `EVENT_BACKED` (log) | R0-03 + `sanear_cola` |
| `GestorMemoriaNarrativa.registrar_entrada` | `entradas.jsonl` + `bitacora.md` | `APPEND_BACKED` (N) | **ninguno** (fuera del conmutador hoy) |
| `Sesion._append` | `sesiones/<sid>.jsonl` | `APPEND_BACKED` (S) | **ninguno** hoy |
| `Sesion.crear` | `sesiones/<sid>.jsonl` (creación) | `CREATE_BACKED` | **ninguno** hoy |
| `_escribir_referencia` | `combates/activo.json` | referencia (parte de `EVENT_BACKED` del pendiente) | R0-03 |
| `guardar_seleccion_de_campaña` | `seleccion_campana.json` | proyecto, **fuera** de `U` | atómico |

Todos los writers de dominio ya pasan por R0-03. Los tres que **no** (`N`, `S`, `CREATE`) son
exactamente los que NK4.7/NK6 convierten en efectos `APPEND_BACKED`/`CREATE_BACKED` con INTENT
durable antes del efecto.

## 4. Tests existentes reutilizables

| fichero | líneas | aporta |
|---|---|---|
| `tests/test_transicion_estado.py` | 1196 | modelo S1, inyección de fallo con `monkeypatch` (spies `_escribir_pendiente`/`_escribir_estado_ficha`/`_append_evento`/`_cerrar`), orden de pasos, reparación, dedupe por `id`, `fsync`, SIGKILL simulado (línea sin `\n`). |
| `tests/test_transicion_tools.py` | — | tools a través del conmutador. |
| `tests/test_eventos.py` | 26 | `contiene_id`, `afirmar_evento`, divergente. |
| `tests/test_sesion_jsonl.py` | 116 | forma de registros JSONL de sesión. |
| `tests/test_sesion_campana.py` | 1160 | D-13, `campaña_de_apertura`, creación exclusiva, carrera por id. |
| `tests/test_gestor_estado.py` | 194 | escritura de estado partida. |
| `tests/test_auditoria_rutas_mutacion.py` | 3543 | auditoría AST R1-R8 + GL; familias mutantes; `_hoja`; R8 `registro_eventos` obligatorio. |
| `tests/test_auditoria_supresion.py`, `test_auditoria_biblioteca_aventura.py` | — | guardas AST adicionales. |
| `tests/test_tools_*`, `test_escena_transicionar_f5101/2.py`, `test_memoria_narrativa.py` | — | comportamiento de tools y narrativa. |
| `tests/test_campana_resolver.py`, `test_cli_campana.py`, `test_bucle_campana.py` | — | R1-04 / borde. |

**Infra real de test:** fixtures en `tmp_path` (aislados), `monkeypatch` para inyección de fallo;
`filterwarnings=["error"]`. **NO existe** infra de subprocess/hard-kill: la suite no mata procesos
(el RECON previo lo señala como hueco R-5). R1-05 necesita añadir el harness de crash real.

## 5. Gaps implementación ↔ kernel (resumen)

| # | gap | cláusulas |
|---|---|---|
| G1 | `EstadoPartida` v2 + gate de versión | NK1.1, NK1.9 |
| G2 | `PruebaManifest`, `SessionFrontier`/`ConfirmedPrefix`, `FronterasIniciales` | NK1.2, NK1.3, K1.3-bis |
| G3 | `TurnoPendiente` (`U`) completo con discriminación A/B, `fase_ejecucion`, `effect_seq`, `effects_enrolled`, `tool_batch`, `tool_plans`, `clasificacion_storage` | NK1.4, NK1.5, NK1.5-bis-2, NK3-ter, K1.3-quater |
| G4 | `EfectoPersistido`, `Operacion`, `Suboperacion`, `PruebaEvento/Append/Create`, `replay_envelope`, `ExpectedAfterState`, `DueñoEscritor`, `ArtifactRef` | NK1.5–NK1.9 |
| G5 | primitivas durables (pub exclusiva con `os.link`, `fsync_dir`, `unlink` durable) | NK14 |
| G6 | `validar_U` (9 checks) | NK12 |
| G7 | clasificadores `EVENT_BACKED`/`APPEND_BACKED`/`CREATE_BACKED`/residuo, `atribuir_tail`, `frontier_objetivo_esperado`, `PUBLICAR_EFECTO_APLICADO` | NK5, NK6, NK7.3, NK7.4, NK11.4-bis |
| G8 | coordinador `U`: `begin_unidad`, productores NK4, `RECOVER_EFFECT`, `PREPARAR_COMMIT`, preflight, `TARGET` | NK4, NK6, NK8, NK9 |
| G9 | FASE 0 (validador schema interno, capacidad `INTERNAL`, binding de campaña), `turno.confirmar` | NK11 |
| G10 | `TestigoStorage`, `inventario_productivo`, `clase_sesion`, bootstrap por campaña, aborto limpio | NK8.5, NK12.3, NK11.3, NK13 |
| G11 | validadores estrictos `E`/`S`/`N` con detectores | NK11.4 |
| G12 | `LLMToolBatch`/`ToolInvocationPlan`; PLAN≠APPLY; mutabilidad por efectos reales | NK4.7-bis, NK4.7-ter, NK4.7-quater |
| G13 | `bitacora.md` como proyección + regeneración + punto de detección | NK8.4bis |
| G14 | migrador v1→v2 (forma de campos) | NK14.1 |
| G15 | guards productivos (`transiciones=None` prohibido en el borde, AST) | NK4.8, NK11.1 |
| G16 | precedencia única de arranque | NK11.2-bis |

## 6. Dependencias reales entre cambios

```
schemas (G1-G4, puros)  ─┬─> primitivas durables (G5)
                         │        └─> coordinator/U (G8) ─> session/narrative/event producers
                         │                                   └─> tool planning (G12)
                         │                                        └─> main loop NORMAL
                         │                                             └─> control units + bootstrap
                         └─> validadores estrictos (G11) ─> atribuir_tail (G7) ─> RECOVER_EFFECT (G8)
                                                          └─> validar_U (G6)
FASE 0 + turno.confirmar (G9) ─> integración de commit (G8/G16)
TestigoStorage/inventario (G10) ─> clean-abort + bootstrap
bitacora projection (G13) ─> startup reconciliation
```

**Regla del PLAN (kernel K0.6 + regla fundamental del encargo):** escritores/producers **después o
junto** de readers/validators/recovery. Nunca un writer-first cuyo crash intermedio quede sin
soporte.

## 7. Riesgos de compatibilidad

- **R-C1. Esquema `EstadoPartida` v1→v2.** Añadir campos y bump `version_schema` a 2 sin gate
  rompería consumidores v1. Mitigación: gate espejo de `Campaña` (mensaje «migración»); el `M` v1
  existente pasa a `RECOVERY_REQUIRED` (fail-closed, R1-06) — no se migra productivamente.
- **R-C2. `M` v2 `sesion_id` nullable ≠ v1.** NK1.1 regla 2: un COMMIT nunca escribe `sesion_id=null`;
  combinación `sesion_id=null` + frontera entera ⇒ `INVALID`.
- **R-C3. `U` discriminada A/B y `exclude_none` recursivo prohibido** (NK1.3 regla 5): la omisión debe
  ser selectiva y explícita; test de round-trip obligatorio (A13).
- **R-C4. Los tres writers sin conmutador (`N`, `S`, `CREATE`) hoy no tienen recovery.** Envolverlos
  exige que el coordinator/recovery esté **antes** de exponerlos al flujo productivo.
- **R-C5. Auditoría AST actual.** `test_auditoria_rutas_mutacion.py` prohíbe llamar primitivos atómicos
  fuera del allowlist. Las nuevas primitivas durables deben vivir en `estado/io.py` y su uso en el
  nuevo módulo coordinador debe respetar el allowlist (o ampliarlo con justificación).
- **R-C6. `filterwarnings=["error"]`.** Cualquier `DeprecationWarning` nuevo (p. ej. `os.link` en
  plataforma, o `datetime.utcnow`) es rojo.
- **R-C7. `ruff format --check` no pasa en HEAD** (32 ficheros). No es gate; no se "arregla de paso".
  Los ficheros nuevos deben salir `ruff format`-limpios por higiene, pero eso no cambia el baseline.
- **R-C8. `mypy src/dm_agent` strict_optional.** Los nuevos esquemas pydantic con nullable deben tipar
  bien; los `EffectoPersistido` discriminados exigen uniones correctas.

## 8. Qué puede implementarse sin migración R1-06

**Todo R1-05**: el kernel define R1-05 como implementable sobre storage **nuevo** (bootstrap) y sobre
`U` producidas por R1-05 mismo. Lo que **no** entra y es R1-06:

- migración de `storage/` real (4 campañas legacy sin `meta.json`);
- `M` v1 migrado con fronteras `null` (el migrador de NK14.1 sólo fija la **forma**; R1-05 devuelve
  `RECOVERY_REQUIRED`/`RECHAZADO(legado)`);
- startup repair general de campañas históricas ambiguas;
- consumo de backups/evidence de repair.

R1-05 **detecta** legacy/ambigüedad y **fail-closed**, sin migrar.

---

## 9. Veredicto del recon

- Baseline: suite **2035 passed**, ruff/mypy/scripts verdes. Único rojo nominal:
  `ruff format --check` (no gate).
- R1-05 es **greenfield** sobre R0-03/R1-04: **0** de los símbolos del kernel existen en el árbol.
- Todos los writers de dominio pasan por R0-03; los writers de `S`/`N`/`CREATE` no tienen recovery hoy.
- Las primitivas de E/S atómicas existen pero **les falta `fsync` de directorio y `os.link`**.
- Los renderers reales de `S` (espaciado) y `N` (compacto) están medidos y coinciden con NK1.6.
- No hay infra de subprocess/hard-kill en la suite: hay que añadirla en W0.
- La frontera R1-05↔R1-06 es nítida y ya está fijada por el kernel.
