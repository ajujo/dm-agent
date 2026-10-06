# TEST-GAPS-R2 — Huecos verificables y mapa de tests

> **RECON ONLY.** No crea ni modifica tests. Base `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`.
> Baseline verificada: `pytest -q` → **3632 passed** (2026-…, entorno `rpg`, sin `PYTHONPATH`).

---

## 1. Mapa de tests actual (matriz property → test → gap → owner candidato)

| # | property | test(s) actuales | gap | owner candidato |
|---|---|---|---|---|
| P1 | Las 8 escenas existen y tienen id/nombre/descripción/opciones/riesgos | `test_escena_transicionar_f5101.py::TestEscenasDefinidas`, `f5102::TestEscenasNuevas` | fijan el `dict` hardcodeado; no hay fixture cargada de storage | R2-06 |
| P2 | `len(ESCENAS) == 8` | `f5101:test_cinco_escenas`, `f5102:test_ocho_escenas` | fija el hardcode como contrato | R2-06 (regresión) |
| P3 | destino conocido → `ok=True` con datos de escena | `f5101::TestTransicionDestinosConocidos` | destino desconocido **no** falla (crea genérica) | R2-02/R2-05 |
| P4 | alias de destino (`puerta`, `luz`, `túnel`, …) | `f5101::TestAliasDestino` | alias textuales conviven con IDs; no hay conexiones declaradas | R2-02 |
| P5 | destino desconocido devuelve escena genérica | `f5101::TestDestinoDesconocido` | **canoniza** el comportamiento contrario a escena-verdad | R2-05 |
| P6 | condición de acceso `objeto: llave` bloquea sin llave | `f5102::TestCondicionesAcceso` | match por **substring** de nombre, no por ID | R2-05 |
| P7 | condición de acceso `condicion: atado` bloquea | `f5102::TestCondicionesAcceso` | — | R2-05 |
| P8 | efectos de entrada son narrativos, no mutan estado | `f5101::TestNoModificaEstado` | no se valida contra el modelo de escena futuro | R2-02 |
| P9 | HP 0 impide transicionar | `f5101::test_hp_cero` | — | — |
| P10 | `escena.transicionar` inscribe subop durable y `M.escena_actual` se materializa | `test_scene_durable_ownership.py` (6), `test_conformance_r1_05.py`, `test_commit_target.py`, `test_unidad_schemas_fronteras.py` | propiedad de R1-05; R2 no debe romperla | R2 (frontera) |
| P11 | `M` v2 con `escena_actual: str` valida y migra v1→v2 | `test_estado_partida_v2.py`, `test_migracion_001_v1_a_v2.py`, `test_migracion_r1_06.py` | un `capitulo_id` futuro ⇒ `version_schema=3`; no existe test | R2-01/R2-05 |
| P12 | `Aventura` 6 campos, ciclo de 11 aristas, gate de versión | `test_aventura_esquema.py`, `test_aventura_transicion.py` | sin campo de guión (por diseño) | R2-01 (extiende) |
| P13 | tools `aventura.*` con conmutador, sin camino directo | `test_aventura_tools.py`, `test_aventura_mutador.py`, `test_auditoria_biblioteca_aventura.py` | R2 añadirá tools de guión; auditoría R1-05/R1-03 no las cubre | R2-01+ |
| P14 | contexto = system prompt + memoria + contexto operativo (un solo system) | `test_contexto_memoria.py`, `test_contexto_entidades.py`, `test_contexto_operativo.py` | **la escena no entra** en el contexto | R2-04 |
| P15 | anti-spoiler del script | **no existe** | 0 % cubierto (rag es stub) | R2-04 (P0) |
| P16 | auditoría AST de rutas de mutación | `test_auditoria_rutas_mutacion.py`, `test_auditoria_writers_directos.py` | nuevas rutas de escritura de guión deben entrar en el vocabulario | R2-05/R2 |
| P17 | contrato de regresión mono-tono | `linea_base.jsonl` + `check_linea_base.py` | R2-06 moverá/retirará tests del hardcode → exige `retirar_prueba.py` si se debilita | R2-06 |
| P18 | selección contextual expone `escena_transicionar` | `f5101::TestSeleccionContextualF5101`, `test_tool_selection.py` | palabras clave atadas a los nombres actuales | R2-06 |
| P19 | system prompt documenta transiciones | `f5101::TestPromptTransicion` | ejemplos atados a las 8 escenas hardcodeadas | R2-06 |

---

## 2. Gaps numerados (derivados del repo)

- **G1 — IDs colgantes.** No existe validador de referencias entre escenas/objetos/NPC/tesoro/
  capítulos. `escena.transicionar` acepta cualquier destino y **crea una escena genérica**
  (`escena.py:281-302`); una referencia a una escena o llave inexistente no falla hoy.
  Owner: R2-05.
- **G2 — Requisitos imposibles.** `condiciones_de_acceso` se evalúa solo contra la `Ficha`
  (inventario/condiciones/HP), no contra el modelo de escena. No hay detección de un requisito
  que ninguna escena puede satisfacer (p. ej. llave que no existe en el script). Owner: R2-05.
- **G3 — Ventana inexistente.** El modelo no tiene ventanas. La acción «salgo por la ventana»
  no tiene contra qué validarse; el DoD la exige. Owner: R2-02/R2-05.
- **G4 — Llave inexistente.** Solo `camara_sellada` tiene una condición `objeto: llave`,
  verificada por substring contra el inventario. No se valida que la llave exista como objeto
  del script. Owner: R2-01/R2-05.
- **G5 — Fuga de capítulo futuro.** R2.4 exige que solo el capítulo/escena permitidos lleguen
  al contexto. Hoy no hay capítulos ni filtro; el contexto no incluye escena alguna
  (`memoria/contexto.py`, `nucleo/contexto_operativo.py`). Owner: R2-04 (P0).
- **G6 — Fuga de escena futura.** Igual que G5 a nivel de escena. Owner: R2-04.
- **G7 — Fuga de campo oculto.** No existe campo de visibilidad (`visible`/`oculto`) en
  ningún esquema (`esquemas/entidades.py` no lo tiene). Owner: R2-02/R2-04/R2-05.
- **G8 — Fuga de secreto de NPC / tesoro / final.** No hay tipos NPC-de-guion, tesoro ni
  finales; `PNJ` de entidades no tiene visibilidad. Owner: R2-01/R2-04.
- **G9 — Fuga por render Markdown.** No hay render; cuando exista, deberá excluir el futuro.
  Owner: R2-03/R2-04.
- **G10 — Fuga por resultado de tool / log.** `escena.transicionar` devuelve la escena completa
  en `datos` y la escribe en la bitácora (`registro_entrada`). Sin visibilidad, no hay control
  de qué se escribe. Owner: R2-04/R2-05.
- **G11 — Migración de fixture de las 8 escenas.** No existe fixture cargable; el contenido vive
  en código y los tests lo fijan (`f5101`/`f5102`, 106 tests entre ambos). Owner: R2-06.
- **G12 — Round-trip / render.** No hay loader ni render de guión. El BACKLOG deja «round-trip/
  compilación válida **según H1**». Owner: R2-03 (bloqueado por H1).
- **G13 — Binding campaña/aventura.** `escena.transicionar` exige `campaña_id`/`personaje_id`
  pero **no** `aventura_id`: la escena no está atada a una aventura. Un `M.escena_actual`
  puede sobrevivir a un cambio de aventura. Owner: R2-01/R2-05.
- **G14 — Capítulo en `M`.** R1-05 reserva `M.version_schema = 3` para el capítulo; no hay
  campo, ni migración, ni test. Owner: R2-01.
- **G15 — Timeline.** No existe orden de escenas, capítulos, milestones ni transiciones
  declaradas; `ALIAS_DESTINO` es el único «mapa» y es textual. Owner: R2-01/R2-05.
- **G16 — Conexiones.** No hay grafo de conexiones entre escenas; cualquier destino es
  alcanzable y cualquier escena es genérica si no existe. Owner: R2-02/R2-05.
- **G17 — Autoridad vs runtime state.** No hay test que separe «la puerta existe» (script) de
  «la puerta está abierta» (runtime). Hoy no hay ninguno de los dos. Owner: R2-01/R2-02.
- **G18 — Anti-spoiler P0 (suite).** El DoD exige cobertura 100 %; no hay un solo test.
  Owner: R2-04/R2-05.
- **G19 — Progressive disclosure (límites).** No hay test de frontera capítulo/escena que
  verifique que el futuro no entra. Owner: R2-04.
- **G20 — Auditoría de writers del guión.** Cuando R2 introduzca escritores de guión, el
  vocabulario de `test_auditoria_rutas_mutacion.py` debe cubrirlos (R1-01 dejó el precedente
  G-L/G-X). Owner: R2-05.

---

## 3. Tests que R2-06 tocará (inventario, no migración)

| fichero | tests | relación con el hardcode |
|---|---|---|
| `tests/test_escena_transicionar_f5101.py` | 68 | `import ESCENAS`; `TestEscenasDefinidas` fija `len==8` y las 5 primeras |
| `tests/test_escena_transicionar_f5102.py` | 38 | `import ESCENAS`; fija las 3 nuevas y la estructura |
| `tests/test_scene_durable_ownership.py` | 6 | propiedad durable de `escena.transicionar` (R1-05); **no** fija el contenido |
| `tests/test_tool_selection.py`, `f5101::TestSeleccionContextualF5101` | — | palabras clave atadas a nombres de escena |
| `tests/test_prompt_*` / `f5101::TestPromptTransicion` | — | ejemplos del prompt atados a destinos |

> **Nota R0-04:** retirar o debilitar cualquier def existente exige `scripts/retirar_prueba.py`
> (registra en `retiradas.jsonl`). R2-06 no puede «borrar tests» sin ese trámite.

---

## 4. Huecos de cobertura que el baseline NO tiene hoy (resumen ejecutivo)

Contando los verificables: **G1–G20 = 20 huecos**. Los P0 para el DoD R2 son **G5, G6, G7,
G11, G12, G18** (progressive disclosure, anti-spoiler, migración de fixture, loader/render).
