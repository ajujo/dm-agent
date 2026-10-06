# RECON-R2 — Contrato del script y modelo autoritativo de escena

> **RECON ONLY. No normativo. No implementa, no modifica producto/tests/PLAN, no decide H1,
> no stagea, no commitea.** Base `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798` (`main`),
> R1 CLOSED. Artefactos de recon bajo `.scratch/r2-recon/`.
>
> Evidencia citable: fichero:línea verificada contra el árbol en esta base.

---

## 1. HEAD / baseline

| item | valor |
|---|---|
| HEAD | `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798` |
| branch | `main` |
| tracked | clean (0 staged) |
| untracked | preservados (`.scratch/**`, `.claude/`, `.qwen/`, `context.md`, `gauntlet-overrides.md`, `review-*.md`, …) |
| suite | `pytest -q` → **3632 passed** (~283 s, entorno `rpg`, sin `PYTHONPATH`) |
| baseline heredada | FULL 3632, QUALITY GREEN |

Smokes R2: no existe un smoke específico de escena/guion previo a R2. Los tests relevantes son
`test_escena_transicionar_f5101.py` (68), `f5102` (38), `test_scene_durable_ownership.py` (6).

---

## 2. Autoridad leída

- `AGENTS.md` (299), `docs/PLAN_FASES.md` R2 (507), `docs/BACKLOG.md` R2 (448),
  `docs/ARQUITECTURA.md` §3/§5/§7/§9/§11/§14 (566), `docs/DECISIONES_ABIERTAS.md` H1,
  `docs/GLOSARIO.md`, `docs/RIESGOS.md`.
- Decisiones: `D-VISION-01` (autonomía), `D-VISION-03` (aventura–guión), `D-VISION-04`
  (escena como verdad), `D-VISION-05` (memoria/continuidad), `D-VISION-09` (prioridades),
  ADR-0006 (mutación validada), ADR-0008 (campaña), ADR-0009 (aventura).
- Specs/kernels: R1-01, R1-02 (ciclo de aventura), R1-03 (biblioteca), R1-04 (selector),
  R1-05 spec + kernel normativo, R1-06 recon/cierre (no hay spec en `doc/specs/`; vive en
  `.scratch/r1-06-recon/` y `.scratch/r1-06-impl/w7/`).
- Cierres leídos: R1-02 (`doc/specs/2026-09-14-…`, ADR-0009), R1-03 (ADR-0009 D-9),
  R1-05 (`doc/specs/2026-09-21/22-…`, tabla mapa SPEC→código), R1-06
  (`VERIFICACION-SOL-R1-06-FINAL.md`).

---

## 3. Mapa productivo relevante

```
src/dm_agent/
├── esquemas/
│   ├── aventura.py      # Aventura (6 campos) + ciclo cerrado 11 aristas  ← R2 extiende
│   ├── estado.py        # EstadoPartida = M v2; escena_actual: str          ← R2 toca
│   ├── unidad.py        # TurnoPendiente/Target/Suboperacion (durable)      ← R2 no rompe
│   ├── entidades.py     # PNJ/Lugar/Pista/Objetivo/FrenteAbierto (sin visibilidad)
│   ├── combate.py       # EnemigoCombate, CombateNarrativo (encuentro)
│   ├── ficha.py         # Ficha, ObjetoInventario
│   ├── narrativa.py     # EntradaNarrativa (transicion_escena, tags)
│   └── migracion.py     # JournalMigracion (R1-06)
├── herramientas/
│   ├── escena.py        # ESCENAS (8, hardcode) + escena.transicionar     ← R2-06
│   ├── aventura.py      # 5 tools aventura.* (R1-03)                       ← R2 amplía
│   ├── exploracion.py   # plantillas hardcodeadas (no son ESCENAS)
│   ├── combate.py       # escenarios de combate
│   └── consecuencia.py  # nueva_escena (texto libre)
├── estado/              # gestor, transicion, commit, coordinador, recovery (R1-05)
├── nucleo/              # agente, bucle, contexto_operativo, turno_durable
├── memoria/             # contexto (memoria narrativa), entidades, narrativa
├── prompts/system_dm_minimo.md  # ejemplos de transición atados a las 8 escenas
└── rag/__init__.py      # stub (anti-spoiler sin implementar)
```

**Hecho central:** no existe ninguna entidad `Guion`, `Capítulo`, `Timeline`, `Escena`
(tipo), `Encuentro` de guion, `Tesoro` ni `Final`. El contenido de escena es un `dict` en
código (`herramientas/escena.py:34-205`).

---

## 4. Las ocho escenas reales

Localización única: `src/dm_agent/herramientas/escena.py:34-205` (dict `ESCENAS`).
Formato: `dict[str, dict[str, Any]]`. Identificación: clave = `id` de escena
(`sotano`, `pasillo_humedo`, …). Campos por escena: `id`, `nombre`, `descripcion`, `opciones`
(list), `riesgos` (list), `condiciones_de_acceso` (list), `efectos_de_entrada` (dict).

| # | id | nombre | opciones | riesgos | condiciones_de_acceso | efectos_de_entrada |
|---|---|---|---|---|---|---|
| 1 | `sotano` | Sótano | 4 | 1 | — | `{}` |
| 2 | `pasillo_humedo` | Pasillo húmedo | 4 | 2 | — | `{}` |
| 3 | `tunel_estrecho` | Túnel estrecho | 4 | 2 | — | `{}` |
| 4 | `escalera_mohosa` | Escalera mohosa | 4 | 2 | — | `{}` |
| 5 | `cruce_iluminado` | Cruce iluminado | 4 | 2 | — | `{}` |
| 6 | `camara_sellada` | Cámara sellada | 4 | 1 | `objeto: llave` | `{cambia_hp: false, requiere_llave: true}` |
| 7 | `pozo_seco` | Pozo seco | 4 | 1 | — | `{cambia_hp: false, pierde_tiempo: true}` |
| 8 | `biblioteca_derruida` | Biblioteca derruida | 4 | 1 | `condicion: atado` | `{cambia_hp: false, revela_peligro: true}` |

**No hay:** puertas, ventanas, salidas, cerraduras, iluminación, visibilidad (`visible`/
`oculto`), objetos presentes, conexiones declaradas, capítulo, aventura asociada, NPC ni
tesoro. La única «conexión» es `ALIAS_DESTINO` (texto→id, `escena.py:210-262`), que **no es un
grafo**: cualquier destino es alcanzable desde cualquier escena. Si el destino no existe,
`_seleccionar_escena` **fabrica una escena genérica** en vez de fallar (`escena.py:281-302`).

**Consumer de `ESCENAS`:** solo `herramientas/escena.py`
(`normalizar_destino`, `_seleccionar_escena`, `_calcular_transicionar`). Ningún otro módulo de
`src/` lo importa (verificado por grep). Se registra como `escena.transicionar` en
`nucleo/bucle.py:186`.

**Tests que fijan las 8 escenas:** `tests/test_escena_transicionar_f5101.py` (68 tests,
`TestEscenasDefinidas` fija `len(ESCENAS) == 8` y las 5 primeras) y
`tests/test_escena_transicionar_f5102.py` (38 tests, fija las 3 nuevas y la estructura).
Total **106** tests atados al hardcode.

**¿Son ocho de verdad en HEAD?** Sí: `len(ESCENAS) == 8` y los tests lo asertan.

---

## 5. `ESCENAS` hardcodeadas — sitio exacto

- **Definición única:** `src/dm_agent/herramientas/escena.py:34` —
  `ESCENAS: dict[str, dict[str, Any]] = {`.
- **Tipo/forma:** `dict` mutable sin validación de esquema; valores `dict[str, Any]`.
- **Callers/consumidores:** `normalizar_destino` (`:275`), `_seleccionar_escena` (`:286-287`).
- **Writers:** ninguno. `ESCENAS` es de solo lectura en runtime.
- **Runtime consumer:** tool `escena.transicionar` (registrada en `nucleo/bucle.py:186`).
- **Prompt consumers:** `prompts/system_dm_minimo.md:285-317` documenta la tool y da ejemplos
  con destinos concretos de las 8 escenas.
- **Tests:** `test_escena_transicionar_f5101.py`, `test_escena_transicionar_f5102.py`.
- **¿Hay más de una fuente hardcodeada?** El `dict` es la única fuente de **escenas**.
  Pero hay **contenido hardcodeado vecino** que R2 debe conocer y NO confundir con `ESCENAS`:
  - `herramientas/exploracion.py` — `PLANTILLAS_*` (búsqueda, trampas, pistas, etc.),
    `cambia_escena: False`.
  - `herramientas/consecuencia.py` — plantillas `nueva_escena` (texto).
  - `herramientas/combate.py` — descripciones de escena de combate (input del LLM).
  R2-06 se limita a retirar la dependencia de `ESCENAS`; las demás plantillas no son «escenas
  autoritativas» y no entran en R2 salvo que un ticket lo diga.

---

## 6. Modelo `Aventura` actual

- **Esquema:** `esquemas/aventura.py::Aventura` (pydantic, `extra="forbid"`).
- **Campos (6):** `id`, `campaña_id`, `nombre`, `estado`, `creado_en`, `version_schema`.
- **`version_schema` = 1**, gate en el modelo (`_validar_version`, rechaza ≠ 1).
- **IDs:** `id` y `campaña_id` validados como nombre simple de directorio (`_nombre_simple`).
- **Ciclo:** `AventuraEstado` (6 estados) + `TRANSICIONES_DE_AVENTURA` (11 aristas de 36; `archivada` terminal) + `es_transicion_legal` (consulta pura).
- **Storage:** `storage/campañas/<cid>/aventuras/<aid>/meta.json`.
- **Aventura activa:** **no** hay puntero; se deriva de `estado == activa` al listar.
- **Binding campaña:** `campaña_id` en la meta; `cargar_aventura` denuncia meta fuera de su campaña.
- **Tools R1-03:** `aventura.crear/listar/seleccionar/pausar/archivar`
  (`herramientas/aventura.py`), con conmutador obligatorio (`MutadorAventura`), sin camino directo.
- **Writers:** `GestorTransiciones.guardar_aventura` / `cambiar_estado_aventura` (único).
- **Readers:** `GestorEstado.cargar_aventura` / `listar_aventuras` / `aventuras_ilegibles`.
- **Guión:** **rechazado explícitamente** hasta cerrar H1 (`aventura.py:4-6`,
  `docs/esquemas/aventura.md`). No hay `guion`, `capitulos`, `timeline` ni `finales`.
- **Aventura real en storage:** **ninguna** (verificado: no existe `aventuras/` bajo
  `storage/campañas/*`).

---

## 7. Estado de escena actual

Separación estricta:

| capa | artefacto/campo | tipo | quién escribe |
|---|---|---|---|
| contenido de escena (hoy) | `ESCENAS` | `dict[str, dict[str, Any]]` | nadie (código) |
| puntero runtime | `EstadoPartida.escena_actual` | `str` | COMMIT R1-05 |
| subop durable | `Suboperacion.efecto.escena_destino_normalizada` | `str \| None` | coordinador |
| cadena de coherencia | `EntradaNarrativa.tags[1]` (`transicion_escena`) | `str` | `escena.transicionar` |
| proyección al prompt | **no existe** | — | — |

`M.escena_actual` es `str` (no un tipo `Escena`), por defecto `""`. Se materializa como
`escena_target(u, escena_predecesora)` = destino normalizado de la subop `escena.transicionar`
`APPLIED` de mayor `subop_seq` (`estado/commit.py:420-438,530`). No hay capítulo, posición
narrativa, objetos, NPC presentes, iluminación ni flags visible/oculto persistidos.

**No leído por el contexto:** `escena_actual` no entra en `memoria/contexto.py` ni en
`nucleo/contexto_operativo.py` ni en `nucleo/agente.py`. El LLM desconoce la escena salvo por
el resultado de la tool y el historial de sesión.

---

## 8. Authoritative vs runtime mutable state (lo que hoy hace el producto)

| hecho | hoy | clasificación conceptual futura |
|---|---|---|
| una puerta existe | no representado | SCRIPT AUTHORITATIVE |
| una puerta está abierta | no representado | RUNTIME MUTABLE |
| una llave existe | `condiciones_de_acceso` texto `objeto: llave` (escena 6) | SCRIPT AUTHORITATIVE |
| el jugador tiene la llave | `Ficha.inventario` (substring) | RUNTIME MUTABLE |
| NPC definido | no (solo `PNJ` de entidades, runtime) | SCRIPT AUTHORITATIVE |
| NPC presente/muerto | `EntidadBase.estado` (runtime) | RUNTIME MUTABLE |
| tesoro definido | no | SCRIPT AUTHORITATIVE |
| tesoro recogido | `Ficha.inventario` | RUNTIME MUTABLE |
| escena conectada | no (ALIAS textual) | SCRIPT AUTHORITATIVE |
| escena visitada | no | RUNTIME MUTABLE (candidato) |

**No se decide el modelo final.** Se constata que hoy **solo** existen llave-en-inventario y
entidades runtime; el resto no está representado.

---

## 9. Context assembly

Ruta exacta:

```
AgenteDM o bucle
  └─ _messages_base()                            (nucleo/agente.py:221)
       ├─ self.system_prompt                     (prompts/system_dm_minimo.md, 344 líneas)
       ├─ _bloque_memoria()                      (memoria/contexto.py)
       │    = resumen + entradas recientes + entidades (PNJ/Lugar/Pista/Objetivo/Frente)
       └─ _bloque_contexto_operativo()           (nucleo/contexto_operativo.py)
            = campaña_id, personaje_id, combate activo/turno
  └─ construir_mensajes_llm(...)                 (nucleo/agente.py:138)
       → UN solo mensaje `system` + historial user/assistant
```

**Qué contenido de aventura/escena entra hoy: NADA.** No hay guión, capítulo, `escena_actual`,
escena definida, puertas, objetos, NPC de guion, tesoro ni final en el contexto. El contexto
operativo solo aporta IDs y estado de combate. El system prompt contiene las reglas y ejemplos.

### Puntos reales donde R2.4 podría filtrar (progressive disclosure)

1. `_bloque_memoria()` — podría añadir un bloque «escena actual permitida» (capítulo actual).
2. `_bloque_contexto_operativo()` — lugar natural para `escena_actual` + affordances.
3. `construir_mensajes_llm()` — punto único donde ya se fusiona todo en un `system`.
4. Resultado de `escena.transicionar` (`ResultadoHerramienta.datos["escena"]`) — hoy vuelca
   la escena completa; frontera de fuga (G10).
5. Bitácora `N` — `escena.transicionar` registra la escena completa con tags (frontera).

No hay capítulo/escena persistidos, así que el filtro de R2.4 depende de R2.1/R2.2.

---

## 10. Anti-spoiler surface (threat model específico)

Estado actual: **no existe filtro**. `rag/__init__.py` es un stub. No hay campo de visibilidad
en ningún esquema. `config/proyecto.json` tiene `auditoria.log_redacciones_rag: true` pero no
hay consumidor (`logs/redacciones.jsonl` no se escribe; no hay `logs/`).

Modelo de amenazas para R2:

1. **Fuga de capítulo futuro** — no hay capítulos; G5.
2. **Fuga de escena futura** — no hay capítulos/escenas en contexto; G6.
3. **Fuga de campo oculto** — no hay visibilidad; G7.
4. **Fuga de secreto de NPC** — `PNJ` sin visibilidad; G8.
5. **Fuga de tesoro/final** — no existen tipos; G8.
6. **Fuga por log/debug** — `escena.transicionar` escribe la escena completa en `N`;
   `_ToolTransicionarEscena` devuelve `datos["escena"]` completo; G10.
7. **Fuga por render Markdown** — no hay render; G9.
8. **Fuga por resultado de tool** — G10.
9. **Fuga por coherencia `tags[1]`** — la entrada `transicion_escena` no puede llevar marca de
   visibilidad sin romper la regla K1.10/NK9.5 que R1-05 validó (ver §7 de
   `DEPENDENCY-MAP-R2.md`).

**R5 privacy no pertenece a R2**, pero la **estructura** de visibilidad sí la necesita R2.4 para
no diseñarse incompatible. El DoD exige «filtro anti-spoiler cubierto al 100 %» en R2.

---

## 11. Loader / render surface

| categoría | existe | patrón |
|---|---|---|
| JSON load | sí | `_cargar_modelo` (`estado/gestor.py:160`) → `model_validate` |
| JSON dump | sí | `texto_*_persistido` (`gestor.py:83,112`) |
| YAML | dep `pyyaml>=6.0` presente, sin uso de dominio | — |
| Markdown load | **no** (solo prompts .md como texto) | — |
| Markdown render | **no** (bitácora es append, no render de modelo) | — |
| Pydantic dump | sí | `model_dump(mode="json")` |
| templates | `prompts/*.md` (texto) | `cargar_prompt` |

**R2.3 debe construir loader+render desde cero.** No hay parser Markdown ni renderer de
dominio que reutilizar. El patrón reutilizable es **cargar JSON + `model_validate` + gate de
versión** y **escribir texto canónico atómico + huella**.

---

## 12. Schemas / versioning patterns a reutilizar

- Pydantic v2, `ConfigDict(extra="forbid")` en todos los esquemas de dominio.
- `version_schema: int` con gate **en el modelo** (no en el lector), mensaje con «migración»:
  `Campaña`, `Aventura`, `EstadoPartida`, `JournalMigracion`.
- `StrEnum` persistido como valor de cadena.
- IDs con `CadenaNoVacia` / validadores de nombre simple.
- Serializadores únicos por dueño (`texto_*_persistido`).
- Escritura atómica (`_escribir_json_atomico`) + `fsync_dir`.
- Migraciones numeradas correlativas, idempotentes, con backup (`scripts/migraciones/`,
  `esquemas/migracion.py`).
- `JournalMigracion` (R1-06) = journal administrativo de migración legacy, separado del
  protocolo de gameplay `U`.

**R2.1 debe seguir este patrón para guión/capítulo/escena/timeline/encuentro/NPC/tesoro/final.**

---

## 13. Writer ownership

| artefacto | dueño único | auditoría |
|---|---|---|
| `fichas/<id>.json` | `escribir_ficha_por_texto` | G-L/G-E1 |
| `meta.json` campaña | `escribir_meta_por_texto` + `guardar_campaña` | ADR-0008 |
| `aventuras/<aid>/meta.json` | `escribir_meta_aventura_por_texto` + `guardar_aventura` | ADR-0009 |
| `estado_partida.json` (M) | `escribir_estado_partida_por_texto` + COMMIT | R1-05 |
| `transicion_pendiente.json` | `GestorTransiciones` | ADR-0006 |
| `turno_pendiente.json` (U) | `CoordinadorUnidad` | R1-05 |
| eventos | constructores puros + bus | R0-03/R1-03 |

R2 debe registrar sus escritores en `test_auditoria_rutas_mutacion.py` (G20).

---

## 14. Test map (resumen)

Detalle completo en `TEST-GAPS-R2.md` §1. Cifras:

- `test_escena_transicionar_f5101.py` — 68 tests.
- `test_escena_transicionar_f5102.py` — 38 tests.
- `test_scene_durable_ownership.py` — 6 tests.
- `test_aventura_esquema/transicion/gestor/tools/mutador/eventos` — 25+43+25+15+… tests.
- Contexto: `test_contexto_memoria.py`, `test_contexto_entidades.py`,
  `test_contexto_operativo.py`.
- Durable: `test_conformance_r1_05.py`, `test_unidad_schemas_fronteras.py`,
  `test_commit_target.py`, `test_estado_partida_v2.py`, `test_migracion_*`.
- Sin cobertura: anti-spoiler, visibilidad, progressive disclosure, capítulo, timeline,
  render.

---

## 15. Gaps G1…G20

Enumerados y verificables en `TEST-GAPS-R2.md` §2. Resumen: G5/G6/G7 (progressive disclosure
y visibilidad), G11/G12 (fixture y loader/render), G18 (anti-spoiler P0) son los críticos del
DoD. G1/G2/G3/G4 (referencias, requisitos, ventana/llave inexistente) son la validación
determinista. G13/G14 (binding aventura, capítulo en `M`) tocan R1-05.

---

## 16. R2 ↔ R3 boundary

Detalle en `DEPENDENCY-MAP-R2.md` §2. Sin cruce: R2 no lee ni genera personaje; R2 declara
requisitos abstractos y R4/R6 los evalúan. Deuda existente: `escena.transicionar` ya lee
`Ficha`; R2 no la amplía.

---

## 17. R2 → R4 contract

Detalle en `DEPENDENCY-MAP-R2.md` §3. R4 necesita datos del mundo tipados (escena,
salidas/puertas/ventanas, objetos, requisitos, encuentro, NPC, tesoro, final), no reglas.

---

## 18. R2 → R4.5 contract

Detalle en `DEPENDENCY-MAP-R2.md` §4. R4.5 necesita 2–3 escenas conectadas, un encuentro, un
tesoro, un requisito verificable, visibilidad mínima y loader/validador reutilizables.

---

## 19. H1 implications

Detalle en `DECISION-H1.md`. Resumen: la decisión A/B **no elimina** el coste de diseñar la
escena-verdad (puertas/ventanas/salidas/cerraduras/requisitos/iluminación/visible-oculto/
conexiones), que hoy no existe. B reutiliza el patrón pydantic+versión del repo y hace el
anti-spoiler determinista; A exige un parser y un round-trip byte-a-byte en el camino crítico.
**H1 queda PENDING USER DECISION.**

---

## 20. Riesgos

Clasificación cualitativa **C/M/LOW** (riesgo, no finding). Ningún bug reproducido.
Registro:

| id | riesgo | clase |
|---|---|---|
| R-01 | **Schema churn**: esquemas de guión cambian tras R4/R5 y migran varias veces | M |
| R-02 | **Doble verdad** script↔render MD (si H1=A o si B admite edición) | C |
| R-03 | **Confusión script/runtime**: mezclar «puerta existe» con «puerta abierta» | C |
| R-04 | **Fuga anti-spoiler**: sin visibilidad tipada, el filtro es parcial | C |
| R-05 | **Romper recovery R1-05**: `M.escena_actual`/subop/tags[1] si R2 cambia el destino | C |
| R-06 | **Canonizar hardcodes legacy** al migrar las 8 escenas a fixture | M |
| R-07 | **Migración de IDs**: `escena_actual` es texto libre; cambiar a IDs tipados sin migración rompe `M` | C |
| R-08 | **Context bloat**: inyectar el guión entero en vez de progressive disclosure | M |
| R-09 | **Acoplamiento R2/R3**: meter personaje/equipo en el guión | M |
| R-10 | **Conflicto con R5**: H1 y H5 (privacidad/edición del script) deben ser compatibles | M |
| R-11 | **Round-trip frágil** si H1=A y se promete byte-a-byte | M |
| R-12 | **Dependencies**: parser Markdown nuevo (si A) viola minimalismo | M |

---

## 21. Candidate implementation boundaries — ⚠️ NON-AUTHORITATIVE RECON HYPOTHESIS

> **No es el PLAN.** No produce waves definitivas. El PLAN viene tras RECON + H1 + review.

Partición posible (etiqueta explícita: hipótesis sujeta a H1):

```
R2-01  esquemas versionados guión/capítulo/escena/timeline/encuentro/NPC/tesoro/final  [H1]
R2-02  EscenaActual: puertas/ventanas/salidas/cerraduras/requisitos/objetos/luz/visib.  [sin H1]
R2-03  loader + render Markdown                                                        [H1]
R2-04  carga por capítulo + progressive disclosure                                     [H1, R2-01/03]
R2-05  validadores: refs/alcance/timeline/conexiones/requisitos imposibles              [R2-01/02]
R2-06  migrar 8 escenas a fixture + retirar dependencia de ESCENAS                     [R2-02]
```

Fronteras que la hipótesis respeta: R2-02/R2-05/R2-06 no dependen de H1; R2-01/R2-03/R2-04 sí.
Esta partición **no** vincula y debe revisarse contra el PLAN aprobado.

---

## 22. Things NOT to change (invariantes heredadas)

1. **`M` v2 y recovery R1-05**: no tocar `EstadoPartida` (salvo bump 2→3 con migrador),
   `TurnoPendiente`, `Target`, `Suboperacion`, `commit.py`, `coordinador.py`.
2. **`escena.transicionar` durable**: subop `APPEND_BACKED`, `escena_origen`,
   `escena_destino_normalizada`, `tags[1] == destino` (K1.10/NK9.5), `M.escena_actual`.
3. **Aventura R1-02/R1-03**: no añadir campos que rompan el ciclo, la unicidad FS ni el gate
   de conmutador; ampliar solo con versión + migración.
4. **Contrato de regresión R0-04**: no debilitar tests; retirar exige `retirar_prueba.py`.
5. **Auditoría de rutas de mutación**: toda ruta nueva de escritura debe entrar en el
   vocabulario (G-L/G-X).
6. **Un solo `system`** en `construir_mensajes_llm` (R4.6 lo fija, R2 no lo rompe).
7. **`storage/` real**: no tocar campañas legacy sin backup (AGENTS §16).
8. **Contenido SRD/privado**: sin material con copyright; `compendio_privado/` gitignored.

---

## 23. Fuera de alcance R2

No pertenecen a R2: creación de personaje (R3), motor de reglas (R4), runtime autónomo
completo (R6/R7), generación de aventuras (R5), vector DB/RAG, importación PDF, generador de
mundo, TUI pesada, web/voz/imágenes, muerte (R8). R2 entrega **contrato y modelo**, no el
runtime.

---

## 24. Inventario de decisiones

| decisión | estado | ¿requiere HUM? |
|---|---|---|
| H1 fuente canónica | abierta | **SÍ** |
| Edición del `.md` (solo lectura vs re-import) | abierta (deriva de H1) | **SÍ** |
| Formato del modelo estructurado (JSON/YAML) | no decidida | recomendable HUM |
| Capítulo en `M` (`version_schema=3`) | reservada por R1-05 para R2 | confirmar en PLAN |
| Visibilidad campo-por-dato vs por-capítulo/escena | abierta | **SÍ** (afecta DoD) |
| H5 (privacidad/edición del script) | abierta | SÍ, en R5; no contradecir con H1 |
| Ciclo de vida de aventura / biblioteca | **cerrada** R1-02/R1-03 | no elevar |
| Mutación validada / ownership | **cerrada** ADR-0006/0008/0009 | no elevar |
| Selector de campaña | **cerrada** R1-04 | no elevar |

Nada más se eleva a HUM: lo demás se deriva del repo.

---

## 25. Product bugs

**0 bugs de producto reproducidos** durante RECON. Los comportamientos observados
(destino desconocido → escena genérica; match de llave por substring) son **comportamiento
vigente de F5** y se registran como **gaps R2** (G1/G4), no como bugs. No se corrigió nada.

---

## 26. Baselines / gates

- `pytest -q` → **3632 passed**. FULL baseline heredada = 3632.
- `ruff`/`mypy`: no re-ejecutados en esta recon completa (gate pertenece al cierre R2). El
  repo está clean y R1 cerró con QUALITY GREEN.
- Sin productos/edits/staged/commit.

---

## 27. Artefactos

| artefacto | contenido |
|---|---|
| `.scratch/r2-recon/RECON-R2.md` | este documento |
| `.scratch/r2-recon/DECISION-H1.md` | packet H1 A/B |
| `.scratch/r2-recon/TEST-GAPS-R2.md` | matriz de tests y G1–G20 |
| `.scratch/r2-recon/DEPENDENCY-MAP-R2.md` | productores/consumidores y fronteras R2↔R3/R4/R4.5 |
