# BACKLOG — dm-agent

Tablero vivo único de tareas pendientes para el desarrollo asistido por agentes autónomos hacia el **Sprint Jugable (`R4` + `R4.6/R9-01` + `R4.5`)** y la v1 local.

- **Entorno Python:** `conda activate rpg` (Python `3.11+`, editable `pip install -e ".[dev]"`)
- **Guía de coordinación y reglas operativas:** [AGENTS.md](AGENTS.md)
- **Mapa de módulos y puntos de entrada:** [FEATURE_MAP.md](FEATURE_MAP.md)
- **Diseño técnico cerrado (`H3`, `H4`, interfaces Oleadas 1–3):** [docs/SPRINT_JUGABLE_R4_R45.md](docs/SPRINT_JUGABLE_R4_R45.md)
- **Histórico completo R0–R3 y roadmap original:** [docs/BACKLOG.md](docs/BACKLOG.md) *(referencia histórica congelada; el estado operativo activo vive en este archivo)*
- **Estados válidos:** `TODO` | `IN_PROGRESS` | `READY_FOR_MERGE` | `BLOCKED` | `DONE`
- **Guardrail de verificación por tarea:**
  ```bash
  # Verificar que git diff --name-only solo toca ALLOWED_DIR (+ tests/)
  make check-fast TESTS="<tests_dirigidos>"
  ruff format --check src tests scripts

  # Cierres de oleada / antes de merge a main (contrato R0-04 intacto)
  make check PYTEST_ARGS="-n auto -q" && make typecheck
  ```
  *(Los cambios dentro de `tests/` están permitidos siempre por defecto junto con `ALLOWED_DIR`. Prohibido tocar `estado/transicion.py`, `turno_durable.py`, `bucle.py` o auditorías `R0-04` fuera de tickets explicitamente asignados a Neon High.)*

### Reglas de enrutamiento de agentes

- **`OpenBot (DeepSeek v4.1 Flash)`** *(ramas `bot/dm-XX-*`)* → tickets mecánicos, deterministas y aislados en un único `ALLOWED_DIR`: catálogos JSON SRD (`H3`/`H4`), calculadores puros en `src/dm_agent/reglas/`, parser/fixtures SSE, fixture de aventura `R4.5` y tests unitarios puros. **Nunca** asignado a `estado/transicion.py`, `turno_durable.py`, `bucle.py`, `agente.py` ni auditorías `R0-04`.
- **`Antigravity (Gemini 4 Hydrogen)`** *(ramas `feat/dm-XX-*`)* → complejidad media: tools en `src/dm_agent/herramientas/` conectando `reglas/` con `MutadorFicha`/`MutadorCombate`, proyección Markdown, constructor de contexto `PlanContextoSystem`, configuración de endpoint opcional de pruebas (`DM-12B`) y tests de integración acotados.
- **`Antigravity (Gemini 4 Neon High / poteto-mode)`** *(ramas `feat/dm-XX-*`)* → crítico/transversal: contratos de esquemas y compendio (`DM-03`), `ClienteLLM.chat_stream()` + barrera mecánica en `agente.py`, cableado de `TurnoDurable`/`RegistroPlanificadores`/`bucle.py`, thin runtime autónomo (`R4.5`) y gates completos de cierre de oleada.

---

## Listo para bots (Ready)

Tareas pequeñas y atómicas (aisladas a rutas disjuntas por ronda), ordenadas por oleada y dependencia.

### Oleada 1 — Motor de reglas R4 (`DM-01`–`DM-10`)

> **Estrategia de paralelización (Oleada 1, cero solapamiento de archivos por ronda):**
> - **Ronda 1 (paralelo):** `DM-01` (OpenBot) + `DM-03` (Antigravity Neon High) *(además pueden correr en paralelo `DM-11`, `DM-12` y `DM-12B` de Oleada 2)*
> - **Ronda 2 (paralelo tras merge de `DM-03`):** `DM-02` (OpenBot) + `DM-04` (OpenBot) + `DM-05` (OpenBot) + `DM-06` (OpenBot)
> - **Ronda 3 (paralelo tras merge de Ronda 2):** `DM-07` (Hydrogen) + `DM-08` (Hydrogen) + `DM-09` (Hydrogen)
> - **Ronda 4 (cierre tras merge de Ronda 3 — gate completo R0-04):** `DM-10` (Antigravity Neon High)

- [ ] **DM-01 — Motor puro de 18 habilidades SRD y salvaciones por atributo**
  - **Oleada:** Oleada 1 (Ronda 1 ∥)
  - **Estado:** `TODO`
  - **Agente/Modelo:** `OpenBot (DeepSeek v4.1 Flash)`
  - **Rama sugerida:** `bot/dm-01-reglas-habilidades`
  - **ALLOWED_DIR:** `src/dm_agent/reglas/habilidades.py`
  - **Dependencias:** —
  - **Alcance exacto:** Implementar en `src/dm_agent/reglas/habilidades.py` el catálogo canónico de las 18 habilidades SRD (y las 10 frecuentes), mapeo `HABILIDAD_A_ATRIBUTO`, normalización ES/EN sin tildes, inferencia determinista por intención, `modificador_atributo`, `ResultadoPrueba`, `resolver_prueba_habilidad` y `resolver_salvacion` usando `dm_agent.herramientas.dados.tirar` (con `semilla` determinista, ventaja/desventaja y crítico/pifia) + tests unitarios en `tests/test_reglas_habilidades.py`.
  - **Verificación:** `make check-fast TESTS="tests/test_reglas_habilidades.py" && ruff format --check src tests scripts`

- [ ] **DM-03 — Esquemas aditivos de `Ficha`/`Catalogo` y registro de familias R4 en `compendio/`**
  - **Oleada:** Oleada 1 (Ronda 1 ∥)
  - **Estado:** `READY_FOR_MERGE`
  - **Agente/Modelo:** `Antigravity (Gemini 4 Neon High / poteto-mode)`
  - **Rama sugerida:** `feat/dm-03-esquemas-compendio-r4`
  - **ALLOWED_DIR:** `src/dm_agent/esquemas/ficha.py,src/dm_agent/esquemas/catalogo.py,src/dm_agent/compendio`
  - **Dependencias:** —
  - **Alcance exacto:** Añadir campos aditivos con defaults seguros a `ObjetoInventario` y `Ficha` (`version_schema = 1`, cero cambios rompedores en R0–R3) según `docs/SPRINT_JUGABLE_R4_R45.md §3.1`; crear `EntradaObjeto`, `EntradaConjuro` y `EntradaRasgo` en `esquemas/catalogo.py`; registrar familias `objeto`, `conjuro`, `rasgo` en `compendio/familias.py` y ajustar `compendio/loader.py` para validar fail-closed las familias declaradas en `manifest.schema_version` y directorios presentes en disco sin romper los manifiestos R4-W0 existentes.
  - **Verificación:** `make check-fast TESTS="tests/test_compendio_*.py tests/test_conformance_r3.py tests/test_ficha*.py" && ruff format --check src tests scripts`
  - **Evidencia:** Rama `feat/dm-03-esquemas-compendio-r4` (entorno conda `rpg`): `make check-fast TESTS="tests/test_compendio_*.py tests/test_conformance_r3.py tests/test_ficha*.py"` → `ruff check` ok, `mypy src/dm_agent` ok (123 archivos), `218 passed` (exit `0`); `pytest tests/test_esquemas_f3.py tests/test_catalogo_esquema.py tests/test_personaje_creacion.py tests/test_tools_ficha.py -q --tb=short` → `117 passed` (exit `0`); `python scripts/check_linea_base.py && ruff format --check src tests scripts` → contrato de regresión válido y `385 files already formatted` (exit `0`).

- [ ] **DM-02 — Catálogos SRD 5.2.1 CC-BY-4.0 por entidad (`objetos`, `conjuros` H3, `rasgos` H3)**
  - **Oleada:** Oleada 1 (Ronda 2 ∥)
  - **Estado:** `TODO`
  - **Agente/Modelo:** `OpenBot (DeepSeek v4.1 Flash)`
  - **Rama sugerida:** `bot/dm-02-compendio-srd-r4`
  - **ALLOWED_DIR:** `compendio/srd`
  - **Dependencias:** `DM-03`
  - **Alcance exacto:** Materializar `compendio/srd/manifest.json` (`namespace: "srd"`, `license: "CC-BY-4.0"`, `redistribuible: true`, `schema_version: {"objeto": 1, "conjuro": 1, "rasgo": 1}`) y las entidades JSON por fichero validadas contra los modelos Pydantic de `DM-03`: `objetos/*.json` (equipo inicial de las 4 clases de R3 + pociones/armas/armaduras SRD básicas), `conjuros/*.json` (los 16 hechizos cerrados en `H3`) y `rasgos/*.json` (los 10 rasgos cerrados en `H3`); añadir tests de carga con `cargar_compendio` y cumplimiento de licencia en `tests/test_catalogo_r4_datos.py`.
  - **Verificación:** `make check-fast TESTS="tests/test_catalogo_r4_datos.py tests/test_catalogo_licencia.py tests/test_compendio_*.py" && ruff format --check src tests scripts`

- [ ] **DM-04 — Calculador puro de equipo, daño canónico (`D-COMBATE-08`), CA y comercio simple**
  - **Oleada:** Oleada 1 (Ronda 2 ∥)
  - **Estado:** `TODO`
  - **Agente/Modelo:** `OpenBot (DeepSeek v4.1 Flash)`
  - **Rama sugerida:** `bot/dm-04-reglas-equipo`
  - **ALLOWED_DIR:** `src/dm_agent/reglas/equipo.py`
  - **Dependencias:** `DM-03`
  - **Alcance exacto:** Implementar en `src/dm_agent/reglas/equipo.py` funciones puras: `FuenteAtaque`, `resolver_fuente_ataque` (deriva ataque, `dano` y `tipo_dano` desde el arma equipada o indicada + atributos/competencia), `calcular_ca_efectiva` (armadura + escudo + `estilo_defensa`), `calcular_compra`, `calcular_venta` y límite de capacidad abstracta (`CAPACIDAD_MAX_OBJETOS = 20`) + tests unitarios en `tests/test_reglas_equipo.py`.
  - **Verificación:** `make check-fast TESTS="tests/test_reglas_equipo.py" && ruff format --check src tests scripts`

- [ ] **DM-05 — Calculador puro de conjuros `H3`, huecos diarios `H4` y descanso**
  - **Oleada:** Oleada 1 (Ronda 2 ∥)
  - **Estado:** `TODO`
  - **Agente/Modelo:** `OpenBot (DeepSeek v4.1 Flash)`
  - **Rama sugerida:** `bot/dm-05-reglas-conjuros`
  - **ALLOWED_DIR:** `src/dm_agent/reglas/conjuros.py`
  - **Dependencias:** `DM-03`
  - **Alcance exacto:** Implementar en `src/dm_agent/reglas/conjuros.py` la tabla de huecos diarios `H4` (`nv. 1–10`), `atributo_lanzamiento`, `calcular_cd_conjuro`, `calcular_bono_ataque_conjuro`, `validar_lanzamiento` (cantrips coste 0, nivel requerido, huecos suficientes), `expresion_dano_conjuro` (escalado de cantrips en nv. 5+) y `restaurar_huecos_descanso` (`corto` con `recuperacion_arcana` vs `largo` total) + tests unitarios en `tests/test_reglas_conjuros.py`.
  - **Verificación:** `make check-fast TESTS="tests/test_reglas_conjuros.py" && ruff format --check src tests scripts`

- [ ] **DM-06 — Motor puro de progresión XP `H4`, subida entre aventuras y balance solitario**
  - **Oleada:** Oleada 1 (Ronda 2 ∥)
  - **Estado:** `TODO`
  - **Agente/Modelo:** `OpenBot (DeepSeek v4.1 Flash)`
  - **Rama sugerida:** `bot/dm-06-reglas-progresion`
  - **ALLOWED_DIR:** `src/dm_agent/reglas/progresion.py`
  - **Dependencias:** `DM-03`
  - **Alcance exacto:** Implementar en `src/dm_agent/reglas/progresion.py` la tabla XP `H4` (nv. 1–10, tope 10), `puede_subir_nivel(ficha, aventura_activa=...)` (nunca durante aventura activa, máx. +1 nivel por aventura), `PlanSubidaNivel`, `calcular_plan_subida`, `aplicar_subida_nivel` (HP determinista, competencia, huecos nuevos, elección de rasgo en nv. 3/6/9 y conjuros) y `evaluar_balance_encuentro` (tiers `facil`/`moderado`/`dificil`/`jefe` para héroe solitario) + tests unitarios en `tests/test_reglas_progresion.py`.
  - **Verificación:** `make check-fast TESTS="tests/test_reglas_progresion.py" && ruff format --check src tests scripts`

- [x] **DM-07 — Tools deterministas de habilidades, salvaciones y prueba genérica**
  - **Oleada:** Oleada 1 (Ronda 3 ∥)
  - **Estado:** `DONE` (`9cc9260`, fusionado en `main`)
  - **Agente/Modelo:** `Antigravity (Gemini 4 Hydrogen)`
  - **Rama sugerida:** `feat/dm-07-tools-reglas`
  - **ALLOWED_DIR:** `src/dm_agent/herramientas/reglas.py,src/dm_agent/herramientas/exploracion.py`
  - **Dependencias:** `DM-01`
  - **Alcance exacto:** Crear `src/dm_agent/herramientas/reglas.py` con `reglas.prueba_habilidad` (18 habilidades), `reglas.salvacion_atributo` y `reglas.prueba_generica`, separando `_calcular_*` puro + fábricas de planificadores R1-05; delegar `exploracion.tirada_habilidad` internamente en `reglas/habilidades.py` preservando compatibilidad exacta con los tests existentes + tests de integración en `tests/test_tools_reglas.py`.
  - **Verificación:** `make check-fast TESTS="tests/test_tools_reglas.py tests/test_exploracion*.py" && ruff format --check src tests scripts`

- [x] **DM-08 — Tools de equipo/oro/comercio y cierre `D-COMBATE-08` en `combate.py`**
  - **Oleada:** Oleada 1 (Ronda 3 ∥)
  - **Estado:** `DONE` (`feat/dm-08-tools-equipo-dano`, `3c0734b`)
  - **Agente/Modelo:** `Antigravity (Gemini 4 Hydrogen)`
  - **Rama sugerida:** `feat/dm-08-tools-equipo-dano`
  - **ALLOWED_DIR:** `src/dm_agent/herramientas/equipo.py,src/dm_agent/herramientas/combate.py`
  - **Dependencias:** `DM-02`, `DM-04`
  - **Alcance exacto:** Crear `src/dm_agent/herramientas/equipo.py` (`equipo.comprar`, `equipo.vender`, `equipo.otorgar_oro`, `equipo.usar_consumible`) con cálculo puro + `MutadorFicha` + planificadores R1-05; ampliar `combate.atacar_enemigo` en `herramientas/combate.py` para derivar `modificador_ataque`, `dano` y `tipo_dano` desde el arma equipada/`arma_id` vía `reglas/equipo.py` (cierra `D-COMBATE-08`) manteniendo compatibilidad con llamadas legacy que pasen `dano` explícito + tests en `tests/test_tools_equipo.py`.
  - **Verificación:** `make check-fast TESTS="tests/test_tools_equipo.py tests/test_combate*.py" && ruff format --check src tests scripts`

- [x] **DM-09 — Tools de conjuros, progresión, descanso ampliado y proyección Markdown**
  - **Oleada:** Oleada 1 (Ronda 3 ∥)
  - **Estado:** `DONE` (`feat/dm-09-tools-conjuros-progresion`, `8a69f16`)
  - **Agente/Modelo:** `Antigravity (Gemini 4 Hydrogen)`
  - **Rama sugerida:** `feat/dm-09-tools-conjuros-progresion`
  - **ALLOWED_DIR:** `src/dm_agent/herramientas/conjuros.py,src/dm_agent/herramientas/progresion.py,src/dm_agent/herramientas/hp_xp.py,src/dm_agent/personaje/markdown.py`
  - **Dependencias:** `DM-02`, `DM-05`, `DM-06`
  - **Alcance exacto:** Crear `herramientas/conjuros.py` (`conjuros.listar`, `conjuros.lanzar` soportando cantrips, ataques, salvaciones, curación y buffs sobre `CombateNarrativo`/`Ficha`) y `herramientas/progresion.py` (`progresion.estado`, `progresion.subir_nivel` bloqueado si hay aventura activa), ambos con cálculo puro + planificadores R1-05; extender `hp_xp.aplicar_descanso` para restaurar huecos diarios en descanso largo (y parámetro opcional `usar_dado_golpe: bool = False` en descanso corto sin alterar el default); actualizar `personaje/markdown.py` para proyectar oro, huecos y rasgos.
  - **Verificación:** `make check-fast TESTS="tests/test_tools_conjuros.py tests/test_tools_progresion.py tests/test_hp_xp*.py tests/test_personaje*.py" && ruff format --check src tests scripts`

- [x] **DM-10 — Cableado central de tools R4 (`planificadores`, `bucle`, `seleccion_tools`) y gate Oleada 1**
  - **Oleada:** Oleada 1 (Ronda 4 — Cierre)
  - **Estado:** `DONE` (`618b5da`, fusionado en `main`)
  - **Agente/Modelo:** `Antigravity (Gemini 4 Neon High / poteto-mode)`
  - **Rama sugerida:** `feat/dm-10-cableado-r4-gate`
  - **ALLOWED_DIR:** `src/dm_agent/herramientas/planificadores.py,src/dm_agent/herramientas/planificadores_lectura.py,src/dm_agent/herramientas/equipo.py,src/dm_agent/nucleo/bucle.py,src/dm_agent/nucleo/seleccion_tools.py`
  - **Dependencias:** `DM-07`, `DM-08`, `DM-09`
  - **Alcance exacto:** Registrar todas las nuevas tools R4 en `_crear_registro` (`bucle.py`), en `crear_registro_planificadores` / `TOOLS_LECTURA` (cumpliendo R1-05 y auditoría AST R1–R8) y en el router `seleccion_tools.py`; corregir dialecto de schema `minimum: 0` en `equipo.vender`; actualizar los 2 tests AST de `DM-13`; añadir tests de integración R4 en `tests/test_cableado_r4_dm10.py` y cerrar Oleada 1 con gate completo.
  - **Verificación:** `make check PYTEST_ARGS="-n auto -q" && make typecheck && ruff format --check src tests scripts`
  - **Evidencia:** Rama `feat/dm-10-cableado-r4-gate` (entorno conda `rpg`, Python `3.11.14`): `make check PYTEST_ARGS="-n auto -q" && make typecheck && ruff format --check src tests scripts` → `ruff check .` ok, `4684 passed` (`pytest -n auto -q`, 0 fallos, 0 skips), `check_perfil.py` válido, `check_linea_base.py` válido, `mypy src/dm_agent` ok (135 archivos), `415 files already formatted` (exit `0`).

---

### Oleada 2 — Streaming SSE tool-safe, contexto cache-friendly y endpoint OpenCode Go (`DM-11`–`DM-14`, `DM-12B`)

> **Estrategia de paralelización (Oleada 2, cero solapamiento de archivos por ronda):**
> - **Ronda 1 (paralelo — puede correr a la vez que Ronda 1 de Oleada 1):** `DM-11` (OpenBot) + `DM-12` (Hydrogen) + `DM-12B` (Hydrogen)
> - **Ronda 2 (tras merge de Ronda 1):** `DM-13` (Antigravity Neon High)
> - **Ronda 3 (cierre tras merge de `DM-10`, `DM-12B` y `DM-13` — gate completo R0-04):** `DM-14` (Antigravity Neon High)

- [ ] **DM-11 — Parser SSE puro, eventos tipados `EventoStreamLLM` y fixtures fragmentados**
  - **Oleada:** Oleada 2 (Ronda 1 ∥)
  - **Estado:** `TODO`
  - **Agente/Modelo:** `OpenBot (DeepSeek v4.1 Flash)`
  - **Rama sugerida:** `bot/dm-11-parser-sse-fixtures`
  - **ALLOWED_DIR:** `src/dm_agent/llm/streaming.py,tests/fixtures/sse`
  - **Dependencias:** —
  - **Alcance exacto:** Implementar en `src/dm_agent/llm/streaming.py` los eventos tipados (`ChunkTexto`, `FragmentoToolCall`, `ToolCallCompleta`, `FinRespuesta`), `parsear_linea_sse` y `AcumuladorStreamLLM` (sin dependencias de `httpx`, reconstruyendo `tool_calls` fragmentados por `index` sin ejecutar jamás argumentos parciales, soportando `[DONE]`, keep-alives y `usage` final); crear fixtures SSE en `tests/fixtures/sse/` y tests unitarios puros en `tests/test_llm_streaming.py`.
  - **Verificación:** `make check-fast TESTS="tests/test_llm_streaming.py" && ruff format --check src tests scripts`

- [ ] **DM-12 — Contrato `PlanContextoSystem` cache-friendly con prefijo estable**
  - **Oleada:** Oleada 2 (Ronda 1 ∥)
  - **Estado:** `TODO`
  - **Agente/Modelo:** `Antigravity (Gemini 4 Hydrogen)`
  - **Rama sugerida:** `feat/dm-12-contexto-cache-friendly`
  - **ALLOWED_DIR:** `src/dm_agent/nucleo/contexto_prompt.py`
  - **Dependencias:** —
  - **Alcance exacto:** Implementar `PlanContextoSystem` en `src/dm_agent/nucleo/contexto_prompt.py` separando prefijo estable (`system_prompt` + skills internas activas en orden determinista) de bloques dinámicos ordenados (`memoria` → `guion` → `operativo`), exponiendo `prefix_hash` (SHA-256 corto) y `render_system()` (único mensaje `system`, invariante F6.5.1) + tests de estabilidad de prefijo en `tests/test_contexto_prompt.py`.
  - **Verificación:** `make check-fast TESTS="tests/test_contexto_prompt.py" && ruff format --check src tests scripts`

- [x] **DM-12B — Soporte API OpenAI-compatible para OpenCode Go (`DeepSeek v4.1 Flash`) para pruebas**
  - **Oleada:** Oleada 2 (Ronda 1 ∥)
  - **Estado:** `DONE` (`feat/dm-12b-endpoint-opencode-openai`)
  - **Agente/Modelo:** `Antigravity (Gemini 4 Hydrogen)`
  - **Rama sugerida:** `feat/dm-12b-endpoint-opencode-openai`
  - **ALLOWED_DIR:** `config/modelos.json,config/perfiles.json,src/dm_agent/config,src/dm_agent/llm/cliente.py`
  - **Dependencias:** —
  - **Alcance exacto:**
    1. Añadir soporte limpio de `api_key_env` en `src/dm_agent/config/entorno.py` y `ClienteLLM.desde_config` leyendo primero de `os.environ` y como fallback de `.env` local (verificado en `.gitignore`), sin sobrescribir `os.environ` ni exponer nunca claves en logs o errores; error claro `ErrorConfiguracionLLM` si falta la variable requerida al usar el perfil.
    2. Añadir en `config/modelos.json` el endpoint opcional `opencode_go` (`base_url: "https://opencode.ai/zen/go/v1"`, `tipo: "openai-compatible"`, `backend: "opencode-go"`, `api_key_env: "OPENCODE_API_KEY"`, `desactivado: true` para mantener `permitir_cloud: false` y `make check-config` 100 % local-first) y en `config/perfiles.json` el perfil opcional `opencode_deepseek_flash` (`modelo: "deepseek-v4.1-flash"`, compatible con `chat()` y futuro `chat_stream()`), documentando explícitamente que es un perfil **opcional de pruebas/desarrollo** (v1 sigue siendo 100 % local-first).
    3. Añadir tests offline con mocks (`httpx.MockTransport`) en `tests/test_config_opencode.py` (cabecera `Authorization: Bearer`, ausencia de fuga en errores, resolución `.env`/env, `check_perfil.py` verde) y comando opcional de smoke manual documentado en el test/docstring.
  - **Verificación:** `make check-fast TESTS="tests/test_config*.py tests/test_cliente_llm*.py" && python scripts/check_perfil.py && ruff format --check src tests scripts`

- [ ] **DM-13 — `ClienteLLM.chat_stream()` y barrera mecánica en `AgenteDM.responder_stream()`**
  - **Oleada:** Oleada 2 (Ronda 2)
  - **Estado:** `READY_FOR_MERGE`
  - **Agente/Modelo:** `Antigravity (Gemini 4 Neon High / poteto-mode)`
  - **Rama sugerida:** `feat/dm-13-cliente-stream-barrera`
  - **ALLOWED_DIR:** `src/dm_agent/llm/cliente.py,src/dm_agent/nucleo/agente.py`
  - **Dependencias:** `DM-11`, `DM-12`, `DM-12B`
  - **Alcance exacto:** Implementar `ClienteLLM.chat_stream(...) -> Iterator[EventoStreamLLM]` sobre `httpx.Client.stream` consumiendo `llm/streaming.py` (compatible con endpoints locales y `opencode_deepseek_flash`); integrar `PlanContextoSystem` en `AgenteDM` preservando F6.5.1; implementar `AgenteDM.responder_stream(entrada, *, on_chunk)` con barrera mecánica que nunca emite afirmaciones mecánicas ni pseudo-calls antes de ejecutar las tools del turno + tests en `tests/test_cliente_llm*.py` y `tests/test_agente*.py`.
  - **Verificación:** `make check-fast TESTS="tests/test_cliente_llm*.py tests/test_agente*.py" && ruff format --check src tests scripts`
  - **Evidencia:** Rama `feat/dm-13-cliente-stream-barrera` (entorno conda `rpg`, Python `3.11.14`): `make check-fast TESTS="tests/test_cliente_llm*.py tests/test_llm_streaming.py tests/test_agente*.py tests/test_contexto_prompt.py tests/test_orden_mensajes_llm.py tests/test_config_opencode.py"` → `ruff check` ok, `mypy src/dm_agent` ok (127 archivos), `89 passed` (exit `0`); `pytest tests/test_agent_tool_robustness.py tests/test_tool_discipline.py -q --tb=short` → `91 passed` (exit `0`); `python scripts/check_linea_base.py && ruff format --check src tests scripts` → contrato de regresión válido y `395 files already formatted` (exit `0`).

- [x] **DM-14 — Integración de streaming en `SesionInteractiva`/`cli.py` y gate Oleada 2**
  - **Oleada:** Oleada 2 (Ronda 3 — Cierre)
  - **Estado:** `DONE` (`feat/dm-14-streaming-cli-gate`, `2a955c4`)
  - **Agente/Modelo:** `Antigravity (Gemini 4 Neon High / poteto-mode)`
  - **Rama sugerida:** `feat/dm-14-streaming-cli-gate`
  - **ALLOWED_DIR:** `src/dm_agent/nucleo/bucle.py,src/dm_agent/cli.py`
  - **Dependencias:** `DM-10`, `DM-12B`, `DM-13`
  - **Alcance exacto:** Cablear streaming progresivo en `SesionInteractiva` y `cli.py` (`--stream` activo por defecto en sesión interactiva, `--no-stream` para desactivar), compatible con `TurnoDurable` y validado con mocks contra perfil local y `opencode_deepseek_flash`; cerrar Oleada 2 con gate completo.
  - **Verificación:** `make check PYTEST_ARGS="-n auto -q" && make typecheck && ruff format --check src tests scripts`
  - **Evidencia:** Merge en `main` (`2a955c4`, entorno conda `rpg`, Python `3.11.14`): `make check PYTEST_ARGS="-n auto -q" && make typecheck && ruff format --check src tests scripts` → `ruff check .` ok, `4694 passed` (`pytest -n auto -q`, 0 fallos, 0 skips), `check_perfil.py` válido, `check_linea_base.py` válido, `mypy src/dm_agent` ok (135 archivos), `416 files already formatted` (exit `0`).

---

### Oleada 3 — Vertical Slice jugable `R4.5` (`DM-15`–`DM-18`)

> **Estrategia de paralelización (Oleada 3, cero solapamiento de archivos por ronda):**
> - **Ronda 1 (paralelo):** `DM-15` (OpenBot) + `DM-16` (OpenBot)
> - **Ronda 2 (tras merge de `DM-14`, `DM-15` y `DM-16` — gate completo R0-04):** `DM-17` (Antigravity Neon High)
> - **Ronda 3 (validación humana final del Sprint Jugable):** `DM-18` (Humano + Antigravity Neon High)

- [x] **DM-15 — Aventura fixture propia/SRD de 20–30 min (`la_cripta_del_vigia.json`)**
  - **Oleada:** Oleada 3 (Ronda 1 ∥)
  - **Estado:** `DONE` (`bot/dm-15-fixture-aventura-r45`, `4c22c4a`)
  - **Agente/Modelo:** `OpenBot (DeepSeek v4.1 Flash)`
  - **Rama sugerida:** `bot/dm-15-fixture-aventura-r45`
  - **ALLOWED_DIR:** `compendio/aventuras,tests/fixtures/aventura_r45`
  - **Dependencias:** `DM-02`, `DM-06`
  - **Alcance exacto:** Crear `compendio/aventuras/la_cripta_del_vigia.json` (100 % propia + SRD 5.2.1 CC-BY-4.0) válida contra `GuionAventura` y `validar_guion` (R2): 3 escenas (`atrio_en_ruinas` con PNJ, cerradura y sin ventanas; `sala_del_osario` con combate balanceado `H4` + tesoro/poción; `camara_del_relicario` con descanso seguro + cierre + `300 XP`), recorrido objetivo en `tests/fixtures/aventura_r45/recorrido.md` y tests estructurales + balance `H4` en `tests/test_fixture_aventura_r45.py`.
  - **Verificación:** `make check-fast TESTS="tests/test_fixture_aventura_r45.py" && ruff format --check src tests scripts`

- [x] **DM-16 — Política determinista pura de IA enemiga para combate solitario**
  - **Oleada:** Oleada 3 (Ronda 1 ∥)
  - **Estado:** `DONE` (`bot/dm-16-ia-enemiga-pura`, `013ae22`)
  - **Agente/Modelo:** `OpenBot (DeepSeek v4.1 Flash)`
  - **Rama sugerida:** `bot/dm-16-ia-enemiga-pura`
  - **ALLOWED_DIR:** `src/dm_agent/reglas/ia_enemiga.py`
  - **Dependencias:** `DM-04`
  - **Alcance exacto:** Implementar en `src/dm_agent/reglas/ia_enemiga.py` el contrato `DecisionEnemigo` y `elegir_accion_enemigo(combate, ficha, enemigo)` (selección válida de ataque/acercamiento/retirada según HP, estado y distancia narrativa, sin mutar estado ni llamar al LLM) + tests unitarios puros en `tests/test_ia_enemiga.py`.
  - **Verificación:** `make check-fast TESTS="tests/test_ia_enemiga.py" && ruff format --check src tests scripts`

- [ ] **DM-17 — Thin runtime autónomo mínimo `R4.5`, CLI jugable y test E2E + gate Oleada 3**
  - **Oleada:** Oleada 3 (Ronda 2 — Cierre)
  - **Estado:** `READY_FOR_MERGE` (`feat/dm-17-thin-runtime-r45`)
  - **Agente/Modelo:** `Antigravity (Gemini 4 Neon High / poteto-mode)`
  - **Rama sugerida:** `feat/dm-17-thin-runtime-r45`
  - **ALLOWED_DIR:** `src/dm_agent/nucleo/runtime_escena.py,src/dm_agent/nucleo/runtime_combate.py,src/dm_agent/nucleo/bucle.py,src/dm_agent/cli.py` *(ampliado con autorización explícita a `src/dm_agent/estado/coordinador.py,src/dm_agent/nucleo/turno_durable.py` para exponer `raiz_storage`/`dir_sesiones` en `ContextoUnidad`, validar `aventura_crear` en `_join_fase_0` y transicionar durablemente `BORRADOR -> GENERADA` vía `marcar_aventura_generada`)*
  - **Dependencias:** `DM-14`, `DM-15`, `DM-16`
  - **Alcance exacto:** Implementar `RuntimeEscena` (validación pre-turno contra `EscenaActual` y `Ficha`: acción mecánicamente imposible devuelve `ok=False` y **no consume turno**) y `RuntimeCombate` (iniciativa automática, encadenamiento de turnos enemigos vía `ia_enemiga`, pausa en turno del jugador, cierre automático con XP y tesoro); exponer carga directa de aventura en `cli.py` (`--aventura la_cripta_del_vigia --stream`); cubrir el slice completo E2E con mocks (exploración, acción imposible rechazada sin perder turno, combate autónomo, tesoro, descanso, cierre y reanudación desde checkpoint `M`, sin `/tool` ni confirmaciones administrativas) y cerrar Oleada 3 con gate completo.
  - **Verificación:** `make check PYTEST_ARGS="-n auto -q" && make typecheck && ruff format --check src tests scripts`
  - **Evidencia:** Rama `feat/dm-17-thin-runtime-r45` (entorno conda `rpg`, Python `3.11.14`): `make check-fast TESTS="tests/test_conformance_r1_05.py tests/test_bucle_tool_unit.py tests/test_binding_campana.py tests/test_auditoria_rutas_mutacion.py tests/test_auditoria_guards_r1_05.py tests/test_auditoria_writers_directos.py tests/test_auditoria_supresion.py"` → `281 passed` (exit `0`); `make check-fast TESTS="tests/test_runtime_r45_escena.py tests/test_runtime_r45_combate.py tests/test_runtime_r45_e2e.py tests/test_turno_durable_aventura.py"` → `14 passed` (exit `0`); cierre de Oleada 3 `make check PYTEST_ARGS="-n auto -q" && make typecheck && ruff format --check src tests scripts` → `ruff check .` ok, `4708 passed` (`pytest -n auto -q`, 0 fallos, 0 skips), `check_perfil.py` válido, `check_linea_base.py` válido, `mypy src/dm_agent` ok (`137 source files`), `422 files already formatted` (exit `0`).

- [ ] **DM-17b — Hotfix de arranque CLI `--aventura` en frío (`P6'`, rollback y `dir_sesiones`)**
  - **Oleada:** Oleada 3 (Hotfix post-`DM-17`)
  - **Estado:** `READY_FOR_MERGE` (`fix/dm-17b-arranque-cli-aventura`)
  - **Agente/Modelo:** `Antigravity`
  - **Rama sugerida:** `fix/dm-17b-arranque-cli-aventura`
  - **ALLOWED_DIR:** `src/dm_agent/cli.py,src/dm_agent/nucleo/bucle.py`
  - **Dependencias:** `DM-17`
  - **Alcance exacto:** Validar `R1-05 P6'` antes de crear `meta.json` en `asegurar_campana_registrada`, revertir `meta.json` si el arranque aborta antes del bootstrap, unificar `cli.main` e `iniciar_sesion_aventura` sobre `_arrancar_aventura` (con arranque en frío vs reanudación / `--nueva` durable vía `CONTROL_NUEVA`) y respetar `storage_dir` en `SesionInteractiva.dir_sesiones`.
  - **Verificación:** `make check-fast TESTS="tests/test_cli*.py tests/test_runtime_r45*.py tests/test_turno_durable_aventura.py tests/test_conformance_r1_05.py tests/test_auditoria_*.py" && python scripts/check_linea_base.py && ruff format --check src tests scripts`
  - **Evidencia:** Rama `fix/dm-17b-arranque-cli-aventura` (entorno conda `rpg`, Python `3.11.14`): `make check-fast TESTS="tests/test_cli*.py tests/test_runtime_r45*.py tests/test_turno_durable_aventura.py tests/test_conformance_r1_05.py tests/test_auditoria_*.py"` → `ruff check` ok, `mypy src/dm_agent` ok (`137 source files`), `389 passed in 37.52s` (exit `0`); `python scripts/check_linea_base.py && ruff format --check src tests scripts` → `✓ contrato de regresión válido` y `422 files already formatted` (exit `0`).

- [ ] **DM-18 — Playtest humano real de 20–30 min con streaming y cierre de fricciones `R4.5-03`**
  - **Oleada:** Oleada 3 (Ronda 3 — Validación Humana)
  - **Estado:** `TODO`
  - **Agente/Modelo:** `Humano + Antigravity (Gemini 4 Neon High)`
  - **Rama sugerida:** `docs/dm-18-playtest-r45`
  - **ALLOWED_DIR:** `docs/seguimiento`
  - **Dependencias:** `DM-17`
  - **Alcance exacto:** Ejecutar una partida real completa de `la_cripta_del_vigia` (20–30 min, solo decisiones de rol, sin `/tool`) con modelo local y/o perfil opcional de pruebas `--perfil opencode_deepseek_flash`; documentar transcripción resumida, latencia percibida del streaming y lista de fricciones/ajustes en `docs/seguimiento/playtest-r45.md` antes de trocear las Oleadas 4–6.
  - **Verificación:** Acta de playtest revisada y `make check-fast TESTS="tests/test_check_linea_base.py"`

- [ ] **DM-18d — Router de tools por fase, HUD `[ESTADO ACTUAL]`, commit durable combate+iniciativa y `[mecánica]` única**
  - **Oleada:** Oleada 3 (Hotfix post-playtest `DM-18`)
  - **Estado:** `READY_FOR_MERGE` (`fix/dm-18d-router-estado-y-combate`)
  - **Agente/Modelo:** `Claude Code (Opus 5.5)`
  - **Rama:** `fix/dm-18d-router-estado-y-combate`
  - **ALLOWED_DIR:** `src/dm_agent/nucleo/{seleccion_tools,agente,contexto_operativo,contexto_prompt,telemetria}.py,src/dm_agent/estado/coordinador.py`
  - **Alcance exacto:** (1) con guion activo, seleccionar tools por fase real (`EXPLORACION`/`COMBATE`) en lugar de recortar por palabras clave, que ocultaba `inventario_anadir`/`inventario_equipar`/`combate_iniciar`/`combate_atacar_enemigo` ante "Cojo la llave" o "le ataco con la espada"; (2) HUD `[ESTADO ACTUAL - VERDAD ÚNICA]` con escena, combate, `En mano / Equipado`, `Mochila` y `En escena` + regla de sistema de verdad única; (3) `INTEGRITY_ERROR` en `NK9.2 paso 2`: causa raíz = dos transiciones de dominio de la misma unidad escriben la misma ruta (`combates/<id>.json` con `combate_iniciar` + `combate_tirar_iniciativa`; también la ficha con `inventario_anadir` + `inventario_equipar`) y el cross-check comparaba el disco con el `after_state` del primer efecto, ya sobrescrito legítimamente por el segundo (`effect_seq=2` = `combate_iniciar`). Fix en `coordinador._clasificar_evento`: se acepta también el `after_state` de sucesores de `U` sobre la misma ruta con prueba de evento `APPLIED`; cualquier otro contenido sigue siendo `INTEGRITY_ERROR`; (4) doble `[mecánica] +1 llave de bronce`: causa raíz = el camino durable notifica también la invocación fallida (`{"errores": [...]}`, sin clave `error`) y `formatear_mecanica` la daba por buena; ahora la descarta (fix en `telemetria.py`, no en `bucle.py`).
  - **Verificación:** `make check-fast TESTS="tests/test_seleccion_tools*.py tests/test_runtime_r45*.py tests/test_bucle*.py tests/test_turno_durable*.py" && python scripts/check_linea_base.py && ruff format --check src tests scripts`
  - **Evidencia:** Rama `fix/dm-18d-router-estado-y-combate` (conda `rpg`). Regresiones nuevas: `tests/test_turno_durable_combate_encadenado.py` (fallaba en `main` con `efecto effect_seq=2 clasifica 'INTEGRITY_ERROR' != APPLIED (NK9.2 paso 2)` tanto en combate+iniciativa como en añadir+equipar; pasa tras el fix; incluye caso negativo fail-closed), `tests/test_bucle_mecanica_unica.py` (fallaba con 2 líneas `[mecánica] +1 llave de bronce`; pasa), `tests/test_seleccion_tools_fase.py`, `tests/test_runtime_r45_estado_actual.py`. `make check-fast TESTS="tests/test_seleccion_tools*.py tests/test_runtime_r45*.py tests/test_bucle*.py tests/test_turno_durable*.py"` → `ruff check` ok, `mypy` ok (`139 source files`), `101 passed` (exit `0`); `python scripts/check_linea_base.py && ruff format --check src tests scripts` → `✓ contrato de regresión válido`, `430 files already formatted` (exit `0`); `make typecheck` → ok (exit `0`). Gate completo `make check PYTEST_ARGS="-n auto -q"` → `4754 passed, 2 failed` (exit `2`); los 2 fallos son previos e independientes del diff: `test_auditoria_guards_r1_05.py::test_w12_blanco_ningun_efecto_fuera_del_coordinador` falla igual en un worktree limpio de `main` (`agente.py:_registrar_usuario_idempotente` de DM-18b/c no está en `_LEGACY_WRITER_EXEMPT`) y `test_smoke.py::test_cli_main_arranca_y_sale_limpio` falla igual con el `src/` de `main` porque lee el `storage/` local real (campañas de playtest ya migradas).

- [ ] **DM-18e — Tests preexistentes en rojo: guard W12 y smoke no hermético**
  - **Oleada:** Oleada 3 (Hotfix post-playtest `DM-18`)
  - **Estado:** `READY_FOR_MERGE` (`fix/dm-18e-tests-preexistentes`)
  - **Agente/Modelo:** `Claude Code (Opus 5.5)`
  - **Rama:** `fix/dm-18e-tests-preexistentes`
  - **ALLOWED_DIR:** `tests/`
  - **Alcance exacto:** (1) `test_w12_blanco_ningun_efecto_fuera_del_coordinador` fallaba en `main` porque `agente.py:_registrar_usuario_idempotente` (DM-18b) escribe `S.user`; sus únicos llamadores son `responder`/`responder_stream` (legacy no-durable ya eximidos), así que se exime símbolo a símbolo y un guard nuevo (`test_w12_helper_legacy_de_s_user_solo_se_llama_desde_caminos_legacy`) falla si se llama desde otra función; (2) `test_cli_main_arranca_y_sale_limpio` leía el `storage/` real del repo (campañas de playtest ya migradas ⇒ `main([])` devolvía `0`); ahora monta config + campaña legacy en `tmp_path` y parchea `bucle._CONFIG_POR_DEFECTO`, conservando el camino real de `main([])`.
  - **Verificación:** `make check PYTEST_ARGS="-n auto -q" && make typecheck && ruff format --check src tests scripts`
  - **Evidencia:** conda `rpg`: `make check PYTEST_ARGS="-n auto -q" && make typecheck` → `ruff check` ok, `4737 passed` (0 fallos), `check_linea_base.py` válido, `mypy` ok (`139 source files`) (exit `0`); `ruff format --check src tests scripts` → `426 files already formatted` (exit `0`).

- [ ] **DM-18f — Turnos enemigos reservados al motor, recoger objetos en combate, poción visible y telemetría de ataque**
  - **Oleada:** Oleada 3 (Hotfix post-playtest `playtest_r45_v4`)
  - **Estado:** `READY_FOR_MERGE` (`fix/dm-18f-combate-pocion-y-telemetria`)
  - **Agente/Modelo:** `Claude Code (Sonnet 5.5)`
  - **Rama:** `fix/dm-18f-combate-pocion-y-telemetria`
  - **ALLOWED_DIR:** `src/dm_agent/nucleo/{seleccion_tools,contexto_prompt,runtime_escena,telemetria}.py,tests/`
  - **Alcance exacto:** (1) con guion activo, `combate_atacar_personaje` no se expone al LLM en ninguna fase (tampoco como extra por palabras clave) y la regla `[TURNOS DE COMBATE]` reserva los turnos enemigos al motor; (2) `inventario_anadir` en la fase `COMBATE` (`inventario_equipar` ya estaba); (3) beber una poción que está en la escena, visible y recogible, ya no se rechaza en pre-turno; (4) `[mecánica] Ataque enemigo (<enemigo_id> -> <personaje_id>)`.
  - **Limitaciones conocidas:** sin guion activo el router por palabras sigue exponiendo `combate_atacar_personaje`; la escena del guion es estática, así que una poción ya bebida sigue contando como visible (y `En escena` del HUD la vuelve a listar).
  - **Verificación:** `make check PYTEST_ARGS="-n auto -q" && make typecheck && ruff format --check src tests scripts`
  - **Evidencia:** conda `rpg`: `make check-fast TESTS="tests/test_seleccion_tools*.py tests/test_runtime_r45*.py tests/test_bucle_mecanica_unica.py"` → `ruff check` ok, `mypy` ok, `50 passed` (exit `0`); `make check PYTEST_ARGS="-n auto -q"` → `4770 passed`, configuración y contrato de regresión válidos (exit `0`); `make typecheck` → ok (exit `0`). Los tests nuevos fallaban antes del fix.

- [ ] **DM-18g — Distancia persistida en combate (fin del bucle «se acerca») y telemetría legible**
  - **Oleada:** Oleada 3 (Hotfix post-playtest `playtest_r45_v5`)
  - **Estado:** `READY_FOR_MERGE` (`fix/dm-18g-ia-distancia-y-telemetria`)
  - **Agente/Modelo:** `Claude Code (Sonnet 5.5)`
  - **Rama:** `fix/dm-18g-ia-distancia-y-telemetria`
  - **ALLOWED_DIR:** `src/dm_agent/{herramientas/combate,nucleo/{runtime_combate,telemetria},reglas/equipo}.py,tests/`
  - **Alcance exacto:** (1) `combate.registrar_accion_turno` admite `distancia` para el enemigo que actúa y `RuntimeCombate` persiste `corta` al acercarse; (2) un ataque del jugador no `a_distancia` contra un enemigo en `media` lo deja en `corta`, acierte o falle (en fallo, evento `distancia_enemigo_actualizada`); (3) `[mecánica]` muestra `dado N + mod ±M = total` en pruebas, salvaciones y ataques, y `(atacante -> objetivo)` con nombre del personaje.
  - **Limitaciones conocidas:** el ataque del jugador a un enemigo en `larga`/`fuera_de_alcance` sigue sin restringirse ni mover la distancia; sin arma equipada el ataque se considera cuerpo a cuerpo.
  - **Verificación:** `make check PYTEST_ARGS="-n auto -q" && make typecheck && ruff format --check src tests scripts`
  - **Evidencia:** conda `rpg`: los tests nuevos fallaban antes del fix (`11 failed, 1 passed`); `make check-fast TESTS="tests/test_ia_enemiga*.py tests/test_bucle_mecanica_unica.py tests/test_runtime_r45*.py"` → `62 passed` (exit `0`); `python scripts/check_linea_base.py && ruff format --check src tests scripts` → contrato válido, `432 files already formatted` (exit `0`); `make check PYTEST_ARGS="-n auto -q"` → `4782 passed` (exit `0`); `make typecheck` → ok (exit `0`). No verificado con un playtest real con modelo.

- [ ] **DM-18h — Guarda determinista de ataque: «sigo atacando» no se narra sin mecánica**
  - **Oleada:** Oleada 3 (Hotfix post-playtest)
  - **Estado:** `READY_FOR_MERGE` (`feat/dm-18h-guarda-ataque`, DM-18g ya fusionado en `main`, merge `25f2a36`)
  - **Agente/Modelo:** `Claude Code (Sonnet 5.5)`
  - **Rama:** `feat/dm-18h-guarda-ataque`
  - **ALLOWED_DIR:** `src/dm_agent/nucleo/{guarda_ataque,turno_durable,bucle}.py,tests/`
  - **Alcance exacto:** (1) detección conservadora de la orden de atacar o continuar, solo con iniciativa y en turno del jugador; (2) objetivo = el nombrado, el único en pie o el último atacado; si es ambiguo se pregunta antes del LLM sin gastar turno; (3) sin `tool_result` ok de `TOOLS_CON_MECANICA_DE_JUGADOR` (las acciones de combate salvo `combate_registrar_accion_turno`, que solo anota texto), un reintento con `tool_choice="required"` y solo `combate_atacar_enemigo`; si falla, la tool la ejecuta el runtime dentro de la misma unidad durable y el LLM solo narra; (4) en streaming no se emite texto hasta que existe la mecánica.
  - **Limitaciones conocidas:** `combate_dano_enemigo` ok satisface la guarda aunque aplica daño sin tirada de ataque; solo el camino durable (`M` v2), no `AgenteDM.responder` legacy; frases largas, compuestas, con conjuros o con un arma no equipada quedan al criterio del modelo; la narración tras el fallback no sale en streaming; no se valida que la prosa final concuerde con el resultado.
  - **Verificación:** `make check PYTEST_ARGS="-n auto -q" && make typecheck && ruff format --check src tests scripts`
  - **Evidencia:** conda `rpg` con `PYTHONPATH=$PWD/src` (la instalación editable apunta al checkout principal): los tests de integración fallaban antes de cablear la guarda (`10 failed, 36 passed`); `make check PYTEST_ARGS="-n auto -q"` → `4831 passed`, configuración y contrato de regresión válidos (exit `0`; incluye la regresión de `registrar_accion_turno`, que fallaba antes de excluirla); `make typecheck` → ok (exit `0`); `ruff format --check src tests scripts` → `434 files already formatted` (exit `0`). No verificado con un modelo real: LLM mockeado.

- [ ] **DM-18i — Fallback de la guarda con mecánica completa, puertas sin spoiler, desglose de daño y opciones numeradas**
  - **Oleada:** Oleada 3 (Hotfix post-playtest `playtest_r45_v6`)
  - **Estado:** `READY_FOR_MERGE` (`fix/dm-18i-puerta-guarda-dano-opciones`)
  - **Agente/Modelo:** `Claude Code (Sonnet 5.5)`
  - **Rama:** `fix/dm-18i-puerta-guarda-dano-opciones`
  - **ALLOWED_DIR:** `src/dm_agent/{reglas/equipo,herramientas/combate,nucleo/{guarda_ataque,turno_durable,runtime_escena,telemetria,contexto_prompt}}.py,tests/`
  - **Alcance exacto:** (1) un arma equipada sin `categoria`/`dano` en la ficha se reconoce por el catálogo SRD (causa de `'modificador_ataque' debe ser un entero`); el fallback pasa modificador entero y arma (nombrada, la del último golpe o la primera equipada; sin arma, golpe desarmado 1 + FUE); matices tácticos («aprovecho su debilidad y ataco», «…no dejo que se retire»); (2) preguntas e inspecciones sobre accesos llegan al DM, y un bloqueo por objeto no visible no lo nombra; (3) `[mecánica]` con `daño: NdM(dados) + mod = total`; (4) opciones numeradas `1.`–`4.` en el prompt.
  - **Limitaciones conocidas:** responder `1`–`4` lo interpreta el modelo (la guarda de ataque no se activa con un número); con varias armas equipadas y sin golpe previo se usa la primera de la ficha; los matices tácticos son una lista cerrada.
  - **Verificación:** `make check PYTEST_ARGS="-n auto -q" && make typecheck && ruff format --check src tests scripts`
  - **Evidencia:** conda `rpg`: `make check-fast TESTS="tests/test_guarda_ataque*.py tests/test_runtime_r45*.py tests/test_bucle_mecanica*.py"` → `109 passed` (exit `0`); `make check PYTEST_ARGS="-n auto -q"` → `4857 passed` (exit `0`); `make typecheck` → ok (exit `0`); `python scripts/check_linea_base.py && ruff format --check src tests scripts` → contrato válido, `434 files already formatted` (exit `0`). No verificado con un modelo real: LLM mockeado.

---

## Ideas / Refactors grandes (Requieren grill-me)

Épicas `R5–R10` del roadmap aprobadas a alto nivel en `docs/VISION.md` y `docs/BACKLOG.md`. Se trocearán en tickets atómicos tras incorporar los aprendizajes del playtest humano `DM-18`.

1. **Oleada 4 — `R5`: Autoría multietapa de aventuras y acceso privado controlado (`H5`)** *(Estado: `TODO`)*
   - Decisión humana `H5` sobre formatos permitidos en `compendio_privado/` (aviso "solo con libros", cero fugas a repo/logs/fixtures).
   - Pipeline reanudable sin límite duro (premisa → outline → timeline → escenas → encuentros/tesoros → finales), validación determinista contra R2/H4, revisión con perfil grande e integración en biblioteca de aventuras (`R5-01`–`R5-07`).

2. **Oleada 5A — `R6`: Runtime autónomo generalizado fuera de combate** *(Estado: `TODO`)*
   - Generalizar `RuntimeEscena` a cualquier aventura generada: descripción fiel de affordances, social/PNJ/facciones persistentes, improvisación ante descarrilamiento registrando frentes abiertos y activación de skills internas sin intervención del jugador (`R6-01`–`R6-08`).

3. **Oleada 5B — `R7`: Combate autónomo completo** *(Estado: `TODO`)*
   - Generalizar `RuntimeCombate`: reacciones internas sin confirmación administrativa, refuerzos/retiradas acotados al script y balance `H4`, integración completa de condiciones/hechizos/rasgos y skill interna de combate (`R7-01`–`R7-08`).

4. **Oleada 5C — `R8`: Cierre, continuidad multiaventura, biblia y muerte (`H6`)** *(Estado: `TODO`)*
   - Cierre mecánico idempotente, subida entre aventuras integrada, archivado de script, separación memoria reciente (inyectada) vs biblia de campaña (bajo demanda), frentes → ganchos de la siguiente aventura y decisión humana `H6` para muerte significativa (`R8-01`–`R8-08`).

5. **Oleada 6A — `R9`: UX, TUI Rich ligera, métricas de cache (`H8`) y matriz local** *(Estado: `TODO`)*
   - Certificación de matriz local (`vLLM`, `llama.cpp`, `LM Studio`, `MLX`), selector runtime de perfil, medición real de prefix-cache (`H8`, sin gate universal en segundos), TUI Rich compacta, recuperación runtime silenciosa y evaluación opcional `H7` (`R9-02`–`R9-08`; `R9-01` adelantado en Oleada 2).

6. **Oleada 6B — `R10`: Hardening y release v1 100 % local** *(Estado: `TODO`)*
   - Playtest real ~2,5 h en local, pruebas de pausa/reanudación y recuperación ante corrupción, auditoría anti-spoiler P0 y privacidad/licencia, instalación desde cero y cierre v1 (`R10-01`–`R10-08`).

---

## Completadas (Done)

Detalle histórico completo y evidencias de cada wave en [docs/BACKLOG.md](docs/BACKLOG.md).

- [x] **Saneamiento post-R3 + `R4-W0` + utilidades rápidas en `main`** (`Estado: DONE`, `6b6338a`, `43a6a85`, `c47db4c`, `5a2301d`, `35d9b8d`, `d65cf85`) — actualizada guía operativa `AGENTS.md`/`CLAUDE.md` al flujo pragmático, añadido `pytest-xdist` y targets rápidos en `Makefile` (`check-fast`, `test-parallel`), promovido mapa de equivalencia R2 fuera de `.scratch/`, incorporada fundación de compendio extensible `R4-W0` (`ADR-0020`, `src/dm_agent/compendio/`) y retirados artefactos efímeros.
- [x] **`R3` — Creación de personaje SRD-lite (`R3-01`–`R3-06`, W0–W9)** (`Estado: DONE`, `d4f73c8`) — catálogos SRD 5.2.1 (`4` clases + `4` especies + `4` trasfondos), flujos rápido/completo, selección activa `M.personaje_activo_id`, proyección Markdown derivada (`fichas_md/`) y conformance (`tests/test_conformance_r3.py`).
- [x] **`R2` — Contrato de guion y escena como verdad (`R2-01`–`R2-06`, W0–W7)** (`Estado: DONE`, `135ec90`) — `GuionAventura` v1 (`H1`), `Escena`, validador estructural, render `guion.md`, progressive disclosure anti-spoiler (`disclosure.py`, `contexto_guion.py`) y migración de las 8 escenas a fixture.
- [x] **`R1` — Campaña, aventura, selector persistente, TurnoDurable y migración (`R1-01`–`R1-06`)** (`Estado: DONE`) — `Campaña` versionada (`ADR-0008`), ciclo de `Aventura` + biblioteca tools (`ADR-0009`), selector persistente `--campaña`, unidad durable `U` + manifiesto `M` (`TurnoDurable`, `CoordinadorUnidad`, conformidad A1–A63) y `dm-agent migrar-storage`.
- [x] **`R0` — Baseline fiable e invariantes (`R0-01`–`R0-04`)** (`Estado: DONE`) — editable en env `rpg`, `mypy`/`ruff` en 0 errores, `GestorTransiciones` + auditoría AST R1–R8 (`ADR-0006`) y contrato de regresión monótono `check_linea_base.py` (`ADR-0007`).
- [x] **`D0` + Baseline histórico `F0–F6.5`** (`Estado: DONE`) — reconciliación documental (`D-VISION-01..09`), CLI/REPL, cliente LLM síncrono, 56+ tools baseline, memoria narrativa/entidades, combate narrativo y disciplina anti-pseudo-calls.
