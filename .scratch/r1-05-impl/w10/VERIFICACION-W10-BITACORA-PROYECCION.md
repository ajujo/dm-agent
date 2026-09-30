# VERIFICACIÓN — R1-05 W10: `bitacora.md` como PROYECCIÓN DERIVADA

> Sesión fresca de implementación. Modelo: DeepSeek V4.1 Flash (thinking high).
> **NO commit** hasta review Sol. Estado final: pendiente de closure review.

## 0. Preflight / status

| Comprobación | Resultado |
|---|---|
| HEAD inicial | `47967a1d501dfac95c2ecdbc93f36bc64ffd9c48` == esperado `47967a1` |
| HEAD final | `47967a1` (sin commit) |
| Staged | 0 |
| Tracked modificado | `src/dm_agent/memoria/__init__.py` (+16) |
| Nuevos | `src/dm_agent/memoria/bitacora_proyeccion.py`, `tests/test_bitacora_proyeccion.py`, `tests/test_bitacora_crash.py`, `scripts/r1_05/escenarios_w10.py` |
| Evidencia | `.scratch/r1-05-impl/w10/MAPA-NORMATIVO-W10.md`, este fichero |
| Untracked preexistentes | preservados (p. ej. `scripts/_regreso/diferencial.py.bak-unicode`, `.scratch/r1-05-*`) |
| `git reset --hard` / `clean` / `add -A` | no ejecutados |

## 1. Artefacto entregado

`src/dm_agent/memoria/bitacora_proyeccion.py` — PROYECCIÓN DERIVADA, no autoridad.

API (la campaña es el sujeto; `raiz_storage` es el entorno, keyword-only):

```python
render_bitacora(entradas) -> bytes                      # PURO, determinista
leer_entradas_confirmadas(campaña_id, *, raiz_storage)  # fuente: M + N[:F] estricto
detectar_bitacora(campaña_id, *, raiz_storage) -> EstadoProyeccion
bitacora_divergente(campaña_id, *, raiz_storage) -> bool
regenerar_bitacora(campaña_id, *, raiz_storage) -> Path
```

- Renderer = dueño real `narrativa.py::_seccion_markdown` (no reinventado).
- Publicación = primitiva durable W2a `estado/io.actualizar_pending_atomico_durable`
  (`tmp + fsync(file) + os.replace + fsync(dir)`, NK14).
- Fuente de verdad = `M.narrativa_bytes_confirmados` + `sha256(N[:F])` (huella, NK1.3).
- La cola de `N` más allá de `F` **no** se proyecta (historia no confirmada).
- Fail-closed ante `M` ausente/inválido/campaña ajena/frontera `None`/huella que no
  casa/línea no `EntradaNarrativa`: `ErrorProyeccionBitacora`, cero escrituras.
- Sin tool nueva, sin wiring de arranque, sin estado autoritativo nuevo, sin journal.

## 2. Gates de calidad (comandos reales)

| Comando | Resultado |
|---|---|
| `pytest -q` | **3111 passed** (baseline 3062 + 49 nuevos) |
| `ruff check src tests scripts` | All checks passed |
| `ruff format --check src tests scripts` | 287 files already formatted (baseline 283 + 4) |
| `mypy src/dm_agent` | Success: no issues found in **89** source files (baseline 88 + 1) |
| `python scripts/check_linea_base.py` | ✓ contrato de regresión válido (rc=0) |
| `python scripts/check_perfil.py` | ✓ configuración válida (rc=0) |

## 3. Gates focales W10 (counts reales)

| Grupo | Comando | Resultado |
|---|---|---|
| Proyección (puro/filesystem/idempotencia/corrupción/aislamiento/fail-closed) | `pytest tests/test_bitacora_proyeccion.py -q` | **39 passed** |
| Crash real (harness W0b, SIGKILL) | `pytest tests/test_bitacora_crash.py -q` | **10 passed** |
| **Total W10 focal** | `pytest tests/test_bitacora_proyeccion.py tests/test_bitacora_crash.py` | **49 passed** |

## 4. Regresión focal de waves previas (sin re-review)

| Wave | Selección | Resultado |
|---|---|---|
| W9 | `test_bucle_crash_stages`, `test_bucle_crash_w9_harness`, `test_bucle_campana`, `test_bucle_control_cierre`, `test_bucle_control_nueva`, `test_bucle_normal_unit`, `test_bucle_producto_e2e`, `test_bucle_reanudacion`, `test_bucle_tool_unit`, `test_bucle_turno_confirmar_interno` | **54 passed** |
| W8b | `test_auditoria_rutas_mutacion`, `test_auditoria_writers_directos`, `test_turno_confirmar_no_expuesta` | **80 passed** |
| W6/W5 | producers, tool_plan, commit_*, ancla_commit, unidad_schemas_fronteras | **192 passed** |
| W5 memoria/testigo | `test_inventario_testigo`, `test_memoria_narrativa`, `test_resumen_memoria`, `test_cierre_sesion`, `test_cierre_sesion_integration` | **79 passed** |

## 5. Propiedades demostradas contra el contrato

| Requisito | Cómo se demuestra |
|---|---|
| Renderer determinista, mismo input ⇒ mismos bytes | `test_render_determinista_*`, `test_regenerar_idempotente_*` |
| Compatibilidad con el writer real | `test_render_compatible_con_el_writer_legacy` |
| Unicode / newlines / orden físico | `test_render_unicode_y_newlines`, `test_render_multiples_en_orden_fisico` |
| Tipo desconocido representado genéricamente | `test_render_tipo_desconocido_*` |
| `M` manda; `N` manda; el `.md` no es input | `test_cola_no_confirmada_excluida`, `test_corruption_rebuild` |
| Detección ausente/current/divergente (bytes, no `mtime`) | `test_deteccion_*` |
| Idempotencia (2ª..10ª: 0 `os.replace`) | `test_regenerar_idempotente_bytes_y_cero_replace` |
| Delete→rebuild byte-exacto | `test_regenerar_delete_rebuild` |
| Corrupción→rebuild byte-exacto | `test_regenerar_corrupcion_rebuild`, `test_regenerar_linea_cambiada_y_orden_cambiado` |
| Fuentes autoritativas intactas | `test_regenerar_no_deja_tmp_ni_toca_fuentes` |
| Confirmado vs no confirmado (P0) | `test_cola_no_confirmada_excluida`, `test_stale_tras_nueva_confirmada` |
| Fail-closed, 0 escrituras si la autoridad no valida | `test_fuente_invalida_no_escribe_bitacora` + `test_*_fail_closed` |
| Aislamiento de campaña | `test_aislamiento_cross_campaign`, `test_bitacora_de_otra_campana_no_afecta` |
| Atomicidad old-or-new (in-process) | `test_fallo_antes_de_replace_*`, `test_fallo_tras_replace_*` |
| Atomicidad old-or-new (SIGKILL real) | `test_crash_antes_de_replace_*`, `test_crash_tras_replace_*`, `test_crash_sin_previo_*`, `test_recovery_siguiente_regenera` |
| Sin artefactos nuevos en la campaña | `test_sin_nuevos_artefactos_en_la_campaña` |
| N29: 0 lectores productivos | `test_sin_lectores_productivos` |
| 0 escritores directos en tools | `test_sin_escritores_directos_ajenos` |
| 0 wiring de startup (W11) | `test_sin_wiring_startup_w11` |
| API autónoma importable sin W11 | `test_api_autonoma_importable` |

## 6. Sensibilidad (mutación → rojo → restauración)

Cada mutación se aplicó sobre `bitacora_proyeccion.py`, se ejecutó el subconjunto
objetivo y se restauró el fichero (verificado `filecmp`). Todas **RED**:

| # | Mutación | Tests que caen |
|---|---|---|
| 39 | renderer añade timestamp del reloj | `test_render_determinista_*`, `test_regenerar_idempotente_*` |
| 40 | confiar en la `bitacora.md` existente | `test_regenerar_corrupcion_rebuild`, `test_regenerar_linea_cambiada_*` (4) |
| 41 | writer no atómico (`write_text`) | `test_fallo_antes_de_replace_*` |
| 42 | proyectar la cola no confirmada | `test_cola_no_confirmada_excluida` |
| 43 | render de campaña equivocada | `test_aislamiento_cross_campaign`, `test_bitacora_de_otra_campana_no_afecta` |
| 44 | detección «existe ⇒ current» | `test_deteccion_divergente_no_por_mtime`, `test_stale_tras_nueva_confirmada` |

## 7. Boundary W11 / R1-06 / W9

- `grep regenerar_bitacora(` en `src/`: sólo la **definición** en
  `memoria/bitacora_proyeccion.py`; **0** llamadas desde bucle/CLI/arranque.
- `src/dm_agent/nucleo/arranque.py` **no existe** (W11 no iniciada).
- Aislamiento de `bitacora.md`: escritores = `memoria/narrativa.py` (cola del mismo
  writer de `N`, NK8.4bis.5) y `memoria/bitacora_proyeccion.py` (regeneración atómica).
  Ninguna tool lo abre/escribe.
- W9 no tocado: no se modificó `turno_durable.py`, `coordinador.py`, `commit.py`, ni
  esquemas; W10 sólo consume `M` + `N`.
- R1-06 no iniciado: sin migración legacy, sin escaneo de campañas, sin `M` v1.
- Confirmadas las prohibiciones HARD STOP: sin nuevo estado autoritativo, sin journal
  durable, sin `version_schema`, sin reinterpretar O/H/C, sin usar `bitacora.md` como
  fuente de verdad, sin cambio de gameplay.

## 8. Veredicto

R1-05 W10 BITÁCORA DERIVADA IMPLEMENTADA — PENDIENTE SOL CLOSURE REVIEW.

`bitacora.md` = PROYECCIÓN DERIVADA · FUENTE AUTORITATIVA PRESERVADA · RENDERER
DETERMINISTA · DETECCIÓN CURRENT/STALE VERDE · REGENERACIÓN ATÓMICA · IDEMPOTENCIA
VERDE · DELETE→REBUILD VERDE · CORRUPTION→REBUILD VERDE · INVALID SOURCE FAIL-CLOSED ·
CONFIRMED BOUNDARY CORRECTA · PENDING/UNCONFIRMED NO PROMOVIDO · CAMPAIGN ISOLATION
VERDE · 0 DIRECT WRITERS AJENOS · `regenerar_bitacora` API AUTÓNOMA · 0 STARTUP W11 ·
0 BOOTSTRAP W11 · 0 R1-06 · W9 INTACTA · PLAN = 19 WAVES · NO commit.
