# FEATURE_MAP — dm-agent

Mapa operativo de features, límites de módulos y verificación para trabajo con agentes autónomos.
Basado estrictamente en el código actual de `src/dm_agent/`, `compendio/`, `config/`, `scripts/` y `tests/`.

- **Reglas globales y flujo operativo:** [AGENTS.md](AGENTS.md)
- **Tablero vivo de tickets:** [BACKLOG.md](BACKLOG.md)
- **Arquitectura del Sprint Jugable (`R4` + `R4.6` + `R4.5`):** [docs/SPRINT_JUGABLE_R4_R45.md](docs/SPRINT_JUGABLE_R4_R45.md)
- **Zonas prohibidas (no leer, escribir, abrir en tests ni versionar):** `storage/`, `compendio_privado/`, `.env`, `.env.*` (salvo `.env.example`), `credentials*`, `secrets*`, `auth*`, `~/.hermes/`, `logs/`.

---

## 1. Entorno local y arranque

- **Tipo de aplicación:** CLI/REPL local-first (teatro de la mente, sin servidor HTTP ni UI web propia).
- **Entorno Python real:** Conda `rpg` (`conda activate rpg`, Python `3.11+`, paquete `dm-agent` instalado en modo editable con `pip install -e ".[dev]"`).
- **Servicio externo opcional (LLM):** Requerido solo en ejecución interactiva contra endpoint OpenAI-compatible (`/v1/chat/completions`, vía `httpx`).
  - Locales por defecto en `config/modelos.json` (`permitir_cloud: false`, `perfil_por_defecto: "rapido"`): `local_rtx5090` (`vllm`), `local_mac_studio` (`mlx-lm`), `local_lmstudio`, `local_llamacpp`, `local_openwebui`.
  - Opcional de pruebas/desarrollo *(implementado en `DM-12B`, nunca gate v1)*: `opencode_go` (`https://opencode.ai/zen/go/v1`, `OPENCODE_API_KEY`, perfil `opencode_deepseek_flash` con `deepseek-v4.1-flash`).

### Comandos exactos de arranque / invocación

```bash
# Activar entorno obligatorio
conda activate rpg
which python
python --version

# CLI principal (entrypoint pyproject.toml: dm-agent -> dm_agent.cli:main)
dm-agent --help
dm-agent --version
dm-agent --perfil rapido --campaña <campaña_id> [--nueva | --continuar] [--debug] [--stream | --no-stream]

# Vertical slice R4.5 / Playtest DM-18 (La Cripta del Vigía) en lenguaje natural + streaming
dm-agent --aventura la_cripta_del_vigia --stream
dm-agent --aventura la_cripta_del_vigia --perfil opencode_deepseek_flash --stream

# Migración administrativa de campañas legacy (R1-06)
dm-agent migrar-storage --dry-run [--storage storage] [--campaña <id> | --todas]

# Validadores standalone
python scripts/check_perfil.py
python scripts/check_linea_base.py
```

---

## 2. Comando global de verificación

```bash
# Iteración rápida durante desarrollo por ticket (segundos)
make check-fast TESTS="tests/test_<modulo>.py"

# Suite completa en paralelo (pytest-xdist)
make test-parallel

# Gate completo obligatorio en cierre de oleada / antes de mergear a main (R0-04 intacto)
make check PYTEST_ARGS="-n auto -q" && make typecheck

# Formato de código fuente
ruff format --check src tests scripts
```

> **Aislamiento de producción:** Ningún test puede leer ni escribir en `storage/` ni en `compendio_privado/`. Todos los tests operan sobre `tmp_path` o `tests/fixtures/`.
>
> **Regla binaria de cierre por ticket / feature:** Un ticket solo pasa a `READY_FOR_MERGE` / `DONE` si sus comandos de verificación (`make check-fast` en tickets atómicos; `make check PYTEST_ARGS="-n auto -q" && make typecheck` en cierres de oleada) más `ruff format --check src tests scripts` terminan con código de salida `0`, y los archivos modificados quedan estrictamente dentro de `ALLOWED_DIR` + `tests/`.

---

## 3. Módulos compartidos (Core transversal)

- **Archivos:** `src/dm_agent/esquemas/`, `src/dm_agent/config/validacion.py`, `src/dm_agent/estado/io.py`, `src/dm_agent/estado/gestor.py`, `src/dm_agent/estado/transicion.py`, `src/dm_agent/nucleo/mutaciones.py`, `src/dm_agent/nucleo/eventos.py`, `src/dm_agent/herramientas/base.py`, `src/dm_agent/herramientas/registro.py`
- **Responsabilidad:** Esquemas Pydantic versionados (`extra="forbid"`), validación offline de `config/{modelos,perfiles,proyecto}.json`, primitivas durables de E/S, `GestorTransiciones` (intention-log R0-03), bus canónico de eventos y contrato `Herramienta` / `RegistroHerramientas`.
- **Verificación:**
  ```bash
  make check-fast TESTS="tests/test_auditoria_rutas_mutacion.py tests/test_check_linea_base.py"
  python scripts/check_perfil.py
  ```

---

## 4. Mapa de Features

### Estado `DONE` (R0–R3 + R4-W0 en `main`)

#### F1. Mutación validada, eventos coherentes y contrato de regresión (`R0`) — `DONE`
- **Carpeta(s) permitida(s):** `src/dm_agent/estado/transicion.py`, `src/dm_agent/estado/entidades.py`, `src/dm_agent/nucleo/mutaciones.py`, `scripts/_regreso/`, `scripts/check_linea_base.py`, `tests/_regreso/`
- **Punto de entrada:** `GestorTransiciones`, `MutadorFicha`, `MutadorCombate`, `scripts/check_linea_base.py` (`make check-regresion`)
- **Dependencias internas permitidas:** `dm_agent.esquemas`, `dm_agent.estado`
- **Pasos exactos de verificación:**
  ```bash
  make check-fast TESTS="tests/test_auditoria_rutas_mutacion.py tests/test_check_linea_base.py tests/test_auditoria_supresion.py"
  python scripts/check_linea_base.py
  ```

#### F2. Campaña, ciclo de Aventura, selector persistente, TurnoDurable y migración (`R1`) — `DONE`
- **Carpeta(s) permitida(s):** `src/dm_agent/estado/{coordinador,commit,reconciliacion,validador_u,fronteras,atribucion,clasificadores,ancla_commit,aborto,planificacion,seleccion,resolucion_campana,migracion*,adopcion_legacy,backup}.py`, `src/dm_agent/nucleo/{turno_durable,arranque,binding_campana}.py`, `src/dm_agent/herramientas/{aventura,turno,planificadores,planificadores_dominio,planificadores_lectura}.py`
- **Punto de entrada:** `TurnoDurable`, `CoordinadorUnidad`, `dm-agent --campaña <id>`, `dm-agent migrar-storage`, tools `aventura.*`, `turno.confirmar` (`INTERNAL`)
- **Dependencias internas permitidas:** `dm_agent.esquemas`, `dm_agent.estado`, `dm_agent.herramientas`, `dm_agent.memoria`, `dm_agent.persistencia`
- **Pasos exactos de verificación:**
  ```bash
  make check-fast TESTS="tests/test_conformance_r1_05.py tests/test_campaña_transicion.py tests/test_aventura*.py"
  ```

#### F3. Guion estructurado, EscenaActual, validador, render Markdown y anti-spoiler (`R2`) — `DONE`
- **Carpeta(s) permitida(s):** `src/dm_agent/esquemas/{guion,guion_validacion}.py`, `src/dm_agent/nucleo/disclosure.py`, `src/dm_agent/memoria/contexto_guion.py`, `src/dm_agent/render/guion_md.py`, `src/dm_agent/herramientas/escena.py`
- **Punto de entrada:** `GuionAventura`, `Escena`, `ConstructorContextoGuion`, `disclosure.proyectar`, `render.guion_md`, `escena.transicionar`
- **Dependencias internas permitidas:** `dm_agent.esquemas`, `dm_agent.estado`, `dm_agent.memoria`
- **Pasos exactos de verificación:**
  ```bash
  make check-fast TESTS="tests/test_guion*.py tests/test_disclosure*.py tests/test_escena*.py"
  ```

#### F4. Creación de personaje SRD-lite y proyección Markdown (`R3`) — `DONE`
- **Carpeta(s) permitida(s):** `compendio/srd_5.2.1/`, `src/dm_agent/personaje/`, `src/dm_agent/herramientas/personaje.py`, `src/dm_agent/esquemas/{catalogo,personaje,ficha}.py`
- **Punto de entrada:** tools `personaje.{catalogo,proponer,validar,crear,obtener_activo,seleccionar}`, proyección derivada `fichas_md/<personaje_id>.md`
- **Dependencias internas permitidas:** `dm_agent.esquemas`, `dm_agent.estado`, `dm_agent.nucleo.mutaciones`
- **Pasos exactos de verificación:**
  ```bash
  make check-fast TESTS="tests/test_conformance_r3.py tests/test_catalogo_licencia.py tests/test_personaje*.py"
  ```

#### F5. Fundación de compendio extensible por entidad (`R4-W0`) — `DONE`
- **Carpeta(s) permitida(s):** `src/dm_agent/compendio/`
- **Punto de entrada:** `cargar_compendio`, `MontajeCapa`, `ResolutorCompendio`, `IdentidadCanonica`, `REGISTRO_FAMILIAS`, `Manifiesto`
- **Dependencias internas permitidas:** `dm_agent.esquemas`
- **Pasos exactos de verificación:**
  ```bash
  make check-fast TESTS="tests/test_compendio_*.py"
  ```

#### F6. Cliente LLM síncrono, Agent Loop, REPL y tools baseline (`F0–F6.5`) — `DONE`
- **Carpeta(s) permitida(s):** `src/dm_agent/llm/cliente.py`, `src/dm_agent/nucleo/{agente,bucle,contexto_operativo,seleccion_tools}.py`, `src/dm_agent/cli.py`, `src/dm_agent/persistencia/sesion.py`, `src/dm_agent/memoria/`, `src/dm_agent/herramientas/{dados,ficha,hp_xp,inventario,condiciones,combate,consecuencia,exploracion,entidades,narrativa,resumen,sesion}.py`
- **Punto de entrada:** `ClienteLLM.chat(stream=False)`, `AgenteDM.responder`, `SesionInteractiva`, `dm-agent`
- **Dependencias internas permitidas:** núcleo transversal, `dm_agent.estado`, `dm_agent.memoria`, `dm_agent.herramientas`
- **Pasos exactos de verificación:**
  ```bash
  make check-fast TESTS="tests/test_cliente_llm*.py tests/test_agente*.py tests/test_combate*.py"
  ```

---

### Estado `DONE` / `READY_FOR_MERGE` — Sprint Jugable (Oleadas 1–3 listas para playtest `DM-18`)

#### F7. Motor de reglas R4, catálogos SRD `H3`/`H4` y tools (`Oleada 1`: `DM-01`–`DM-10`) — `DONE`
- **Carpeta(s) permitida(s):** `src/dm_agent/reglas/{habilidades,equipo,conjuros,progresion}.py`, `compendio/srd/`, `src/dm_agent/esquemas/{ficha,catalogo}.py`, `src/dm_agent/compendio/{familias,loader}.py`, `src/dm_agent/herramientas/{reglas,equipo,conjuros,progresion,combate,exploracion,hp_xp,planificadores,planificadores_lectura}.py`, `src/dm_agent/personaje/markdown.py`, `src/dm_agent/nucleo/{bucle,seleccion_tools}.py`
- **Punto de entrada:** 18 habilidades + salvaciones (`reglas.*`), armas/armaduras/oro/comercio + cierre `D-COMBATE-08` (`equipo.*`, `combate.atacar_enemigo`), 16 conjuros + cantrips + huecos diarios (`conjuros.*`), curva XP nv. 1–10 + 10 rasgos + subida entre aventuras (`progresion.*`).
- **Dependencias internas permitidas:** `dm_agent.esquemas`, `dm_agent.compendio`, `dm_agent.herramientas.dados`, `dm_agent.estado`, `dm_agent.nucleo.mutaciones`
- **Pasos exactos de verificación:**
  ```bash
  make check-fast TESTS="tests/test_reglas_*.py tests/test_tools_reglas.py tests/test_tools_equipo.py tests/test_tools_conjuros.py tests/test_tools_progresion.py"
  make check PYTEST_ARGS="-n auto -q" && make typecheck
  ```

#### F8. Streaming SSE tool-safe, contexto cache-friendly y perfil pruebas OpenCode Go (`Oleada 2`: `DM-11`–`DM-14`, `DM-12B`) — `DONE`
- **Carpeta(s) permitida(s):** `src/dm_agent/llm/{streaming,cliente}.py`, `src/dm_agent/nucleo/{contexto_prompt,agente,bucle}.py`, `src/dm_agent/config/`, `config/{modelos,perfiles}.json`, `src/dm_agent/cli.py`, `tests/fixtures/sse/`
- **Punto de entrada:** `PlanContextoSystem` (`prefix_hash`), `AcumuladorStreamLLM`, `ClienteLLM.chat_stream()`, `AgenteDM.responder_stream()` con barrera mecánica, perfil opcional `opencode_deepseek_flash` (`OPENCODE_API_KEY`, `https://opencode.ai/zen/go/v1`, `deepseek-v4.1-flash`), `dm-agent --stream`
- **Dependencias internas permitidas:** `dm_agent.config`, `dm_agent.llm`, `dm_agent.memoria`, `dm_agent.herramientas`, `dm_agent.persistencia`
- **Pasos exactos de verificación:**
  ```bash
  make check-fast TESTS="tests/test_llm_streaming.py tests/test_contexto_prompt.py tests/test_config*.py tests/test_cliente_llm*.py tests/test_agente*.py"
  make check PYTEST_ARGS="-n auto -q" && make typecheck
  ```

#### F9. Vertical Slice jugable `R4.5`: aventura fixture + thin runtime autónomo (`Oleada 3`: `DM-15`–`DM-17` listos; pendiente playtest humano `DM-18`) — `READY_FOR_MERGE`
- **Carpeta(s) permitida(s):** `compendio/aventuras/`, `tests/fixtures/aventura_r45/`, `src/dm_agent/reglas/ia_enemiga.py`, `src/dm_agent/estado/coordinador.py`, `src/dm_agent/nucleo/{turno_durable,runtime_escena,runtime_combate,bucle}.py`, `src/dm_agent/cli.py`, `docs/seguimiento/`
- **Punto de entrada:** aventura `la_cripta_del_vigia.json` (3 escenas, 20–30 min), `elegir_accion_enemigo`, `RuntimeEscena`, `RuntimeCombate`, `dm-agent --aventura la_cripta_del_vigia --stream`
- **Dependencias internas permitidas:** `dm_agent.esquemas`, `dm_agent.reglas`, `dm_agent.herramientas`, `dm_agent.nucleo`, `dm_agent.estado`
- **Pasos exactos de verificación:**
  ```bash
  make check-fast TESTS="tests/test_fixture_aventura_r45.py tests/test_ia_enemiga.py tests/test_runtime_r45*.py tests/test_turno_durable_aventura.py"
  make check PYTEST_ARGS="-n auto -q" && make typecheck && ruff format --check src tests scripts
  ```
- **Invariantes DM-18d (post-playtest):**
  - Con guion activo, `AgenteDM._tools_para_turno` elige tools por **fase real** (`FaseRouter`: combate en curso ⇒ `COMBATE`, si no `EXPLORACION`; misma regla que `NK9.6`). El núcleo `TOOLS_FASE_EXPLORACION` / `TOOLS_FASE_COMBATE` se expone siempre; las palabras clave solo añaden extras (`seleccionar_tools_por_fase`).
  - Cada turno inyecta `[ESTADO ACTUAL - VERDAD ÚNICA]` (`construir_bloque_estado_actual`): escena, combate (ronda/turno), `En mano / Equipado`, `Mochila` y `En escena` (objetos de la escena actual que no están en la ficha). La regla `[VERDAD ÚNICA DEL ESTADO]` de `construir_reglas_dm` lo declara única fuente de verdad.
  - `clasificar_efecto` (W3/W4) admite varias transiciones de dominio sobre la misma ruta en una unidad: el `after_state` de un efecto vale también si el disco casa con el de un sucesor de `U` sobre esa ruta cuya prueba de evento ya es `APPLIED`; cualquier otro desajuste sigue siendo `INTEGRITY_ERROR` (fail-closed).
  - `formatear_mecanica` no emite `[mecánica]` para resultados con `errores` (camino durable).
  - (DM-18f) Los turnos enemigos son del motor (`RuntimeCombate`): con guion activo, `TOOLS_RESERVADAS_AL_MOTOR` (`combate_atacar_personaje`) no se expone al LLM y `[TURNOS DE COMBATE]` lo declara en el prompt. La fase `COMBATE` permite `inventario_anadir`/`inventario_equipar`. El pre-turno deja pasar el consumo de una poción visible y recogible en la escena. La telemetría distingue `Ataque enemigo (<enemigo> -> <personaje>)` de `Ataque a <enemigo>`.
  - (DM-18g) La distancia es estado del combate: al acercarse un enemigo queda en `corta` (`combate.registrar_accion_turno` con `distancia`) y un ataque cuerpo a cuerpo del jugador contra un enemigo en `media` también. `[mecánica]` muestra dado + mod y `atacante -> objetivo`. Verificación: `tests/test_ia_enemiga_distancia.py`, `tests/test_bucle_mecanica_formato.py`.
  - (DM-18h) Guarda de ataque (`nucleo/guarda_ataque.py`, aplicada por `TurnoDurable`): en turno del jugador, una orden corta de atacar no cierra el turno sin `tool_result` ok de `TOOLS_CON_MECANICA_DE_JUGADOR` (`registrar_accion_turno` no cuenta). Reintento forzado (`tool_choice="required"`), después APPLY desde el runtime en la misma unidad y narración sin tools. Objetivo ambiguo ⇒ pregunta antes del LLM. En streaming el texto previo a la mecánica se retiene. La recovery solo la rearma si la unidad no tiene batches. Verificación: `tests/test_guarda_ataque.py`.
  - (DM-18i) Un arma equipada se reconoce también por el catálogo SRD; el APPLY del runtime lleva `modificador_ataque` entero y arma (o golpe desarmado). `runtime_escena` no bloquea preguntas ni inspecciones y no nombra objetos ocultos. `combate_atacar_*` devuelve `expresion_dano`/`dados_dano`/`modificador_dano` cuando impacta. El prompt exige opciones numeradas. Verificación: `tests/test_guarda_ataque.py`, `tests/test_runtime_r45_escena.py`, `tests/test_bucle_mecanica_formato.py`.
  ```bash
  make check-fast TESTS="tests/test_seleccion_tools*.py tests/test_runtime_r45*.py tests/test_bucle*.py tests/test_turno_durable*.py"
  ```

---

### Estado `TODO` — Roadmap posterior al playtest humano `DM-18` (Oleadas 4–6)

#### F10. Autoría multietapa de aventuras y acceso privado controlado (`Oleada 4` / `R5`, `H5`) — `TODO`
- **Carpeta(s) permitida(s):** `src/dm_agent/autoria/` *(por definir tras `DM-18`)*, `src/dm_agent/compendio/`
- **Alcance:** pipeline reanudable premisa→outline→timeline→escenas→finales, validación determinista, revisión con perfil grande, aviso "solo con libros" sobre `compendio_privado/` (gitignored).

#### F11. Runtime autónomo completo, combate generalizado y continuidad multiaventura (`Oleada 5` / `R6`–`R8`, `H6`) — `TODO`
- **Carpeta(s) permitida(s):** `src/dm_agent/nucleo/`, `src/dm_agent/memoria/`, `src/dm_agent/herramientas/`
- **Alcance:** exploración/social/descarrilamiento y skills internas (`R6`), refuerzos/retiradas y balance solitario completo (`R7`), cierre idempotente, memoria reciente + biblia bajo demanda, frentes→próxima aventura y muerte significativa (`R8`/`H6`).

#### F12. Matriz local, métricas de cache, TUI Rich ligera y release v1 (`Oleada 6` / `R9`–`R10`, `H7`/`H8`) — `TODO`
- **Carpeta(s) permitida(s):** `src/dm_agent/cli.py`, `src/dm_agent/llm/`, `scripts/`, `docs/`
- **Alcance:** matriz local (`vLLM`, `llama.cpp`, `LM Studio`, `MLX`), informe de prefix-cache (`H8`), TUI Rich compacta, recuperación runtime y playtest v1 (~2,5 h local).
