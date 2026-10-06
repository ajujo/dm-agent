# R3 RECON — Generador de personajes asistido

- **Fecha:** 2026-10-06
- **Base (HEAD):** `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798` — `main`, R1-06 CLOSED
- **Modo:** RECON ONLY. 0 edits de producto, 0 edits de tests, 0 staged, 0 commits.
- **Método:** lectura de autoridad + mapa de código + inventario de tests/fixtures +
  verificación empírica (`pytest`). Toda afirmación lleva ruta; las opiniones se marcan
  como **RECON HYPOTHESIS** (no autoridad).

> Este documento no es un PLAN. No fija waves, no decide H2, no introduce contenido SRD.
> Los `# NON-AUTHORITATIVE` son hipótesis de partición para el PLAN futuro.

---

## 1. Base

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798` ✅ |
| `git branch --show-current` | `main` ✅ |
| `git status --short` tracked | limpio (0 modificados, 0 staged) ✅ |
| untracked | 131 entradas preservadas (`.scratch/`, `context.md`, `doc/plans/`, `review-*.md`, etc.) |
| `pytest` full | **3632 passed** en 287 s (`-p no:cacheprovider`) ✅ |
| `pytest` subconjunto de personaje | **245 passed** (`test_tools_ficha`, `test_esquemas_f3`, `test_gestor_estado`, `test_tools_inventario`, `test_tools_hp_xp`, `test_binding_campana`, `test_bitacora_proyeccion`) ✅ |

---

## 2. Autoridad leída

- `AGENTS.md` (completo, incl. §4.1 verde por commit, §15 prohibiciones, §16 backups).
- `docs/PLAN_FASES.md` (completo; §R3 y §R4/R4.5 + tabla de decisiones humanas H1–H8).
- `docs/BACKLOG.md` §R3 (líneas 248–265).
- `docs/ARQUITECTURA.md` (completo; §3 estado real, §5 dominio objetivo, §9 tools, §11 persistencia, §11.1 R0-03, §11.3 R1-05).
- `docs/esquemas/ficha.md`, `docs/esquemas/campaña.md`, `docs/esquemas/estado_partida.md`.
- ADRs: `docs/decisiones/0005-persistencia-inicial.md`, `0006-mutacion-validada-evento-coherente.md`, `0008-campana-contenedor.md`, `0009-aventura-ciclo-vida.md`, `0013-licencia.md`, `D-VISION-01`, `D-VISION-02`, `D-VISION-07`.
- `docs/VISION.md` walkthrough sesión 0 (líneas 43–50).
- `docs/DECISIONES_ABIERTAS.md` (H2 en línea 28; D13 licencia).
- `docs/REGLAS_ADAPTADAS.md`, `docs/GLOSARIO.md`.
- Specs de cierre R1 leídas vía `ARQUITECTURA.md §11.3` y §3: R1-01 `meta.json`, R1-02 `Aventura`, R1-03 biblioteca, R1-04 selector persistente, R1-05 unidad durable `U`/manifiesto `M`, R1-06 recuperación/migración legacy.
- Código core: `esquemas/ficha.py`, `esquemas/campana.py`, `esquemas/seleccion_campana.py`, `esquemas/estado.py`, `herramientas/ficha.py`, `inventario.py`, `hp_xp.py`, `exploracion.py`, `estado/gestor.py`, `nucleo/mutaciones.py`, `nucleo/binding_campana.py`, `estado/transicion.py`, `nucleo/bucle.py`, `herramientas/registro.py`, `comandos` de `cli.py`.

---

## 3. Current character model

Existe **un** modelo de personaje unificado: `src/dm_agent/esquemas/ficha.py` (`Ficha`).

### 3.1 `Ficha` (versión de esquema 1)

`ConfigDict(extra="forbid")`; sin `model_validator` de versión (a diferencia de
`Campaña`/`EstadoPartida`/`Selección`, este esquema **no tiene gate de `version_schema`**).

| Campo | Tipo / validación | Naturaleza |
|---|---|---|
| `id` | `CadenaNoVacia` | identidad |
| `nombre` | `CadenaNoVacia` | elegido |
| `clase` | `CadenaNoVacia` (**string libre**) | elegido, sin catálogo |
| `nivel` | int 1–20 | elegido/derivado futuro |
| `raza` | `CadenaNoVacia` (**string libre**) | elegido, sin catálogo |
| `trasfondo` | str, default `""` | elegido, sin catálogo |
| `atributos` | `Atributos` (6 stats, cada uno 1–30) | elegido |
| `hp_max` | int `> 0` | derivado (hoy elegido a mano) |
| `hp_actual` | int `0 ≤ hp_actual ≤ hp_max` (`_validar_hp`) | runtime mutable |
| `ca` | int `> 0` | derivado (hoy elegido a mano) |
| `bonificador_competencia` | int `>= 1` (x) | derivado (hoy explícito) |
| `xp` | int `>= 0`, default 0 | runtime/progresión |
| `condiciones` | `list[str]`, default `[]` | runtime mutable |
| `inventario` | `list[ObjetoInventario]`, default `[]` | runtime mutable + equipo |
| `notas` | str, default `""` | narrativo |
| `salvaciones_muerte_exitos` | int `>= 0`, default 0 | runtime mutable |
| `salvaciones_muerte_fallos` | int `>= 0`, default 0 | runtime mutable |
| `estabilizado` | bool, default False | runtime mutable |
| `version_schema` | int = 1 | versionado **sin gate** |

- `Atributos`: `fuerza, destreza, constitucion, inteligencia, sabiduria, carisma`, 1–30.
- `ObjetoInventario`: `id`, `nombre`, `cantidad >= 1`, `descripcion: str|None`, `equipado: bool`.

### 3.2 Lo que NO existe en el modelo

No hay campos de: **competencias/habilidades**, **salvaciones con competencia**,
**hechizos**, **equipo estructurado** (daño de arma, CA de armadura), **oro**, **rasgos/dotes**,
**dados de golpe**, **velocidad**, **idiomas**, **alineamiento**, **trasfondo Markdown**,
**elecciones pendientes de creación**, **campaña_id dentro de la ficha**, **visibilidad/privacidad**.
`reglas/` es un stub (`src/dm_agent/reglas/__init__.py`, solo docstring).

### 3.3 Validadores reutilizables

- Pydantic `Field` bounds + `model_validator` de HP (`ficha.py:74-80`).
- Validación de argumentos de tool: `src/dm_agent/herramientas/validacion_schema.py`.
- Binding de campaña fail-closed: `src/dm_agent/nucleo/binding_campana.py`.
- Auditoría estática de rutas de mutación: `tests/test_auditoria_rutas_mutacion.py`.

---

## 4. Fragmentos de datos de personaje (fuentes de verdad)

| Categoría | Dónde vive hoy | Autoridad |
|---|---|---|
| Identidad narrativa | `Ficha.nombre`, `Ficha.notas` | ficha JSON |
| Estadísticas mecánicas | `Ficha.atributos`, `hp_max`, `ca`, `bonificador_competencia` | ficha JSON |
| Elecciones de creación | `clase`, `raza`, `trasfondo`, `atributos` (strings/números sueltos, sin procedencia) | ficha JSON |
| Estado runtime mutable | `hp_actual`, `condiciones`, `salvaciones_muerte_*`, `estabilizado`, `xp`, `inventario.equipado` | ficha JSON |
| Progresión futura | solo `xp` otorgable; sin curva/subida | ficha JSON + `hp_xp.otorgar_xp` |
| Inventario/equipo | `Ficha.inventario` (plano, `equipado` bool) | ficha JSON |
| Spell resources | **no existe** | — |
| Asociación a campaña | ubicación del archivo + `EstadoPartida.personaje_activo_id` | storage + `M` |
| Auditoría de cambios | `eventos.jsonl` (`ficha_guardada`, `ficha_actualizada`, `objeto_añadido`, …) | append-only |

No hay doble fuente: la ficha JSON es canónica y no tiene proyección Markdown.

---

## 5. Creation paths today

No existe **ningún** flujo de creación de personaje dedicado. Los caminos reales son:

1. **`ficha.guardar`** (`src/dm_agent/herramientas/ficha.py:167-183`) — la **única** vía de
   creación real. Exige una `Ficha` completa y válida (`_calcular_ficha_guardar`, `ficha.py:130-163`);
   crea o sobrescribe; escribe vía `MutadorFicha`/`guardar_ficha_sin_conmutador` →
   `GestorEstado` → `escribir_ficha_por_texto`. Emite `ficha_guardada`.
2. **`ficha.actualizar`** (`ficha.py:280-347`) — para "configurar" después; whitelist
   `_CAMPOS_ACTUALIZABLES` excluye `id`/`version_schema`. Emite `ficha_actualizada`.
3. **`ficha.validar`** (`ficha.py:186-201`) — sin persistencia.
4. **JSON manual en disco** — `storage/campañas/*/fichas/tyr.json` (3 fichas reales legacy).
5. **Auto-mkdir de campaña** — `GestorEstado.crear_campaña_si_no_existe` (`gestor.py:261`)
   llamado desde `guardar_ficha`; crea `fichas/`. No es creación de personaje.
6. **Fixtures de test** — dicts inline (`_ficha_dict`, `_ficha`, `ficha_base`); no hay
   factory de "personaje guiado".

No hay CLI (`--crear-personaje`), ni bootstrapping de personaje, ni sesión 0.
El bootstrap normativo (`turno_durable.bootstrap_campaña`) crea contenedor/`M`, **no**
un personaje (`nucleo/bucle.py:462`, `estado/coordinador.py:3131`).

---

## 6. Fixtures / personajes reales

No existe `tests/fixtures/`. Los personajes de prueba son dicts en Python:

| Fuente | Forma | Marcial/Lanzador |
|---|---|---|
| `tests/test_tools_ficha.py:14` `_ficha_dict` | Tyr: `Guerrero`, `Humano`, `Soldado`, nivel 2, F16/D12/C14/I10/S11/Ch8, hp20/ca16 | **marcial** |
| `tests/test_esquemas_f3.py:18-37` `_ficha`/`_atributos` | mínimos | genérico |
| `tests/test_exploracion_tirada.py:35` `ficha_base` | atributos para mapeo de 6 skills | genérico |
| `storage/campañas/campana_demo/fichas/tyr.json` | `Guerrero`/`Humano` nivel 2, hp12/ca16 | marcial |
| `storage/campañas/campana_qa_turno/fichas/tyr.json` | igual | marcial |
| `storage/campañas/campana_tyr/fichas/tyr.json` | `Guerrero` nivel 1 hp1, lleva `espada_larga` | marcial |

**No existe ninguna fixture de lanzador** en todo el repo (grep `Mago`/`hechizo` en
personajes: 0). `storage/personajes/` existe pero está vacío y **sin referencias en `src/`**.

---

## 7. Storage / writers

### 7.1 Layout real

```text
storage/
├── seleccion_campana.json                 # proyecto (R1-04)
├── sesiones/<sesion_id>.jsonl             # global
├── personajes/                            # VACÍO y NO referenciado (dead path)
└── campañas/<campaña_id>/
    ├── meta.json                          # Campaña (R1-01)
    ├── estado_partida.json                # manifiesto M v2 (R1-05)
    ├── fichas/<personaje_id>.json         # <-- FICHA (real)
    ├── combates/, entidades/, aventuras/<aid>/meta.json
    ├── narrativa/entradas.jsonl + bitacora.md
    ├── eventos.jsonl
    ├── transicion_pendiente.json          # R0-03
    └── turno_pendiente.json               # U (R1-05)
```

La ruta canónica es `GestorEstado._ruta_ficha` = `ruta_campaña(cid)/"fichas"/f"{pid}.json"`
(`gestor.py:255-256`). **Discrepancia documental:** `ARQUITECTURA.md §11` lista
`personajes/<personaje_id>.json`; el código usa `fichas/`. El path `personajes/` está muerto.

### 7.2 Escritores autorizados (no crear writers paralelos)

Único byte-writer de ficha: **`GestorEstado.escribir_ficha_por_texto`**
(`gestor.py:279-294`, atómico `io.py:82`). Toda la cadena:

- `GestorEstado.guardar_ficha` (`gestor.py:624-657`) → `GestorTransiciones.guardar_estado`
  ("fichas") o `escribir_ficha_por_texto`.
- `GestorTransiciones.guardar_ficha` (`transicion.py:342-375`) — transición R0-03 con
  eventos, pendiente y huella.
- `nucleo/mutaciones.py`: `guardar_ficha_sin_conmutador` (`:135-205`), `MutadorFicha` (`:544-552`),
  `AdaptadorTransicion` (`:297-317`).
- Coordinador R1-05: `_ejecutar_transicion_dominio` operación `"ficha"`
  (`coordinador.py:402-439`) delega en `guardar_ficha` (nunca reimplementa).

`tests/test_auditoria_rutas_mutacion.py` impone allowlist de escritores y prohíbe
bypass fuera del adaptador. **Un futuro generador DEBE reutilizar esta cadena**, no
escribir el JSON.

### 7.3 Interacción con R1-05/R1-06 (frozen)

- `M` (`estado_partida.json`) **no embebe la ficha**: solo `personaje_activo_id`
  (`esquemas/estado.py:5-10,64`). Un personaje nuevo no toca `M` salvo la
  selección de personaje activo (que, si se persiste, debe pasar por COMMIT).
- La escritura de ficha ya pasa por el coordinador de unidad `U` y por R0-03; crear un
  personaje es "un archivo más", compatible con recovery.
- La asociación a campaña **no** es un campo de `Ficha`; es la carpeta + `M`. R3-05
  deberá decidir si basta con la carpeta o si requiere fijar `personaje_activo_id`.

---

## 8. Campaign binding (contratos heredados R1)

Contratos reutilizables, todos **read-only y fail-closed** (`nucleo/binding_campana.py`):

- **Identidad:** `CAMPOS_IDENTIDAD = (campaña_id, sesion_id, aventura_id)` (`:47`);
  `campaña_autoridad` con precedencia `ctx.tx > ctx > autoridad_registro` (`:104-127`).
- **Selección:** `estado/seleccion.py` posee `storage/seleccion_campana.json`;
  precedencia `--campaña > persistida > ninguna` (`resolucion_campana.py:161-210`);
  fallback `campaña_activa` legacy retirado en R1-06.
- **Session binding:** `sesion_ligada_a` (`:149-183`) compara `Sesion.campaña_de_apertura`.
- **Adventure binding:** `aventura_ligada_a` (`:186-215`) contiene bajo `aventuras/`.
- **Invariancia `id == nombre de directorio`** validada en esquema y en lectura
  (`esquemas/campana.py:57-90`, `gestor.cargar_campaña`).

**No existe binding personaje↔campaña** más allá de la carpeta. R3-05 debe construir
"asociado y seleccionable" sobre estos contratos, sin inventar un segundo mecanismo de
identidad de campaña.

---

## 9. Cardinality

Arquitectura actual: **N fichas por campaña, 1 personaje activo nullable**.

- `listar_fichas` devuelve stems (`gestor.py:665-669`); un archivo por id; sin unicidad cruzada.
- `EstadoPartida.personaje_activo_id: CadenaNoVacia | None` (`esquemas/estado.py:64`).
- Inferencia activa heurística: combate activo > `personaje_activo_id` > último combate >
  **si `len(fichas)==1`** > `None` (`nucleo/bucle.py:977-1023`).
- COMMIT deriva ejes vivos con la misma lógica (`estado/commit.py:474-505`).
- Aventura activa: 1 por campaña (enforced). Transición pendiente: 1. Unidad `U`: 1.

**No decidido:** si R3/R4.5 exigen un único personaje activo obligatorio, party, o
selección por campaña. `ARQUITECTURA §5` habla de "personaje(s) y personaje activo".
Mínimo observado que R3/R4.5 necesitan: **una ficha seleccionable de forma determinista**
para poder jugar; con 1 ficha basta la heurística, con >1 hace falta fijar
`personaje_activo_id` por una ruta de commit.

---

## 10. Baseline mecánica existente

| Mecánica | Estado | Evidencia |
|---|---|---|
| 6 atributos | Existe | `ficha.py:17-27` |
| Modificador de atributo | Fórmula `(valor-10)//2` en exploración | `herramientas/exploracion.py:779-781` |
| 6 habilidades (no 18) | Existe | `exploracion.py:509-524` (`HABILIDADES`), `HABILIDAD_A_ATRIBUTO` |
| Competencia en habilidad | **Inerte**: `_es_competente` lee `getattr(ficha,"competencias")`, campo que NO existe | `exploracion.py:835-845` |
| Salvaciones de muerte | Existe | `herramientas/hp_xp.py` (`tirar_salvacion_muerte`, `estabilizar_personaje`) |
| PV | Existe (`hp_max`/`hp_actual`, clamp) | `hp_xp.py` |
| CA | Existe como campo explícito, sin cálculo de armadura | `ficha.py`, `inventario` no calcula CA |
| Ataques | Tools de combate leen `Ficha` | `herramientas/combate.py`, `tests/test_ataques_combate.py` |
| Tiradas | `dados.tirar` determinista con semilla | `herramientas/dados.py` |
| Armas | Solo `ObjetoInventario` plano; sin daño/tipo | `ficha.py:30-38` |
| Armadura | Igual; `equipado` bool sin efecto mecánico | idem |
| Hechizos | **No existen** | `reglas/` stub; ningún campo |
| Descanso | Existe `hp_xp.aplicar_descanso` | `herramientas/hp_xp.py` |
| Condiciones | `list[str]` + tool | `herramientas/condiciones.py` |
| XP | Otorgable, sin curva/subida | `hp_xp.otorgar_xp` |
| Economía/oro | **No existe** | — |

**Clasificación:** prototype/legacy con contrato estable: `hp_xp`, `inventario`,
`condiciones`, `dados`. Contrato estable ya auditado: `ficha.*` (mutación-evento). Lo demás
(armas/armadura/hechizos/economía) es objetivo R4.

---

## 11. R3 / R4 boundary (crítico)

R3 produce **una ficha válida y persistida** para alimentar R4. R3 **no** diseña:

- motor de 18 habilidades ni mapeos competencia/salvación;
- cálculo de daño, ataques, economía de acciones;
- economía (oro/comercio/capacidad);
- spells runtime, huecos, cantrips;
- curva XP, subida de nivel, rasgos;
- combate autónomo.

**Punto de fricción identificado:** `Ficha` exige hoy `hp_max`, `ca` y
`bonificador_competencia`. R3 debe rellenarlos para que la ficha sea válida. Estos son
valores que R4 pretende derivar. R3 no debe inventar fórmulas no autorizadas; la
autoridad solo da la fórmula de modificador de característica (`exploracion.py`) y las
directrices de `D-VISION-02`. **Decisión de frontera requerida en el PLAN:** los catálogos
R3 pueden aportar valores base (p. ej. dado de golpe/CA de armadura) como datos, sin
convertir R3 en motor; o R3 acepta valores explícitos confirmados por el usuario. No se
decide aquí.

---

## 12. Fast flow support

Infraestructura existente que puede soportar propuesta→explicación→ajuste→confirmación→persistencia:

- **Bucle de diálogo LLM↔tools** (`nucleo/agente.py`, `nucleo/bucle.py`): el LLM propone,
  llama tools; el jugador responde en lenguaje natural. No hay UX de formulario.
- **Contrato `Herramienta`** (`herramientas/base.py:52-61`) + registro
  (`registro.py`) + factories `crear_tools_<familia>` (`herramientas/__init__.py`).
- **Planificador puro obligatorio para PUBLIC writers** (D-W9-03): toda tool pública que
  escriba necesita `crear_planificador_*` registrado (`herramientas/planificadores.py`,
  `planificadores_lectura.py`) o el turno durable la rechaza.
- **Grupo de selección del router** (`nucleo/seleccion_tools.py`, `TOOLS_FICHA:36`,
  `TOOLS_INVENTARIO:47`): una tool nueva debe pertenecer a un grupo.
- **Persistencia** ya resuelta por `ficha.guardar`.

**RECON HYPOTHESIS (no autoridad):** el flujo rápido probablemente sea una tool/servicio
que calcula un "borrador de personaje" (schema nuevo de propuesta) y solo en confirmación
llama a la cadena existente de `ficha.guardar`; el LLM narra opciones, no inventa reglas.

---

## 13. Full flow support

Elecciones que los datos actuales permiten exponer: `nombre`, `raza`, `clase`,
`trasfondo`, los 6 `atributos`, `nivel` (default 1), `hp_max`, `hp_actual`, `ca`,
`bonificador_competencia`, `xp`, `condiciones`, `inventario`/equipo inicial, `notas`.

Separación por horizonte:

- **Requerido por R3:** identidad (nombre), `raza`, `clase`, `trasfondo`, atributos,
  equipo inicial, persistencia, asociación a campaña.
- **Futuro R4+:** 18 habilidades, competencias, salvaciones, hechizos, rasgos, oro,
  derivación real de HP/CA/ataque, progresión.
- **Fuera de v1:** multiclase, subclases, todas las dotes, builder completo, party manager.

**No inventar un builder de D&D completo.** El flujo completo debe exponer solo lo que el
esquema `Ficha` (o su versión R3) soporte, marcando claramente lo diferido a R4.

---

## 14. Equipment boundary

- R3.2 exige **equipo inicial**. Hoy el equipo es `Ficha.inventario: list[ObjetoInventario]`
  (plano, `equipado` bool). No hay daño/CA/propiedades.
- **R3 necesita:** persistir la **selección** de objetos iniciales (ids/nombres/cantidad/equipado).
- **R4 interpreta:** daño, tipo, alcance, CA de armadura, consumibles, oro, capacidad.
- No hay armas hardcodeadas en `src/`; solo el item `espada_larga` en una fixture legacy.
- Riesgo: si el catálogo R3 inventa propiedades mecánicas de armas, invade R4-04.

---

## 15. Martial / caster requirements

**Marcial (R3.6):** el esquema actual ya lo representa (Tyr es marcial). Requiere clase
marcial en catálogo + equipo de arma/armadura. Sin combate nuevo.

**Lanzador (R3.6):** **no hay ningún soporte**. `Ficha` no tiene campo de hechizos ni
`spellcasting`. El mínimo contrato **antes de R4** es:

- identidad de clase (string/ID de catálogo) que R4 sepa mapear a "es lanzador";
- opcionalmente, si la autoridad lo define, elecciones iniciales de conjuros.

**Marcar como decisión R4/H3:** lista de conjuros, cantrips, huecos, estadística de
lanzamiento. R3 no debe adelantar el catálogo de 12–20 hechizos ni inventar slots.

---

## 16. Markdown path

- Precedente canónico del repo: `entradas.jsonl` (estructurado, autoridad) + `bitacora.md`
  (proyección derivada, regenerable, byte-comparada). Renderer único
  `memoria/narrativa.py::_seccion_markdown`; proyección
  `memoria/bitacora_proyeccion.py::render_bitacora`.
- **No existe** renderer de ficha ni de trasfondo de personaje.
- R3.4 pide "ficha + trasfondo Markdown". **RECON HYPOTHESIS:** seguir el precedente
  structured-canonical + `.md` derivado, evitando doble verdad; el `.md` no sería editable
  ni autoridad. La decisión (canónico vs proyección) queda para el PLAN; el repo ya fija la
  política para narrativa y `ARQUITECTURA §5` recomienda lo mismo para el guión.
- No confundir con H1 (R2, fuente canónica del guión): son artefactos distintos.

---

## 17. DM context path

Hoy la ficha llega al DM **solo por resultado de tool** (`ficha.leer` →
`{"ficha": ...model_dump}`), no inyectada:

- `prompts/system_dm_minimo.md`: sin valores de personaje.
- Bloque de memoria (`memoria/contexto.py`) = narrativa/entidades, no stats.
- Bloque operativo (`nucleo/contexto_operativo.py`) = solo IDs.
- Excepción: cierre de sesión recopila `ficha_leer` y formatea una línea Markdown
  (`nucleo/bucle.py:779-838`).

R3.4 ("persistidos y disponibles al DM") exigirá una vía de contexto o confiar en
`ficha.leer`. **Decisión de PLAN**, no de RECON.

---

## 18. Test map

Ver `TEST-GAPS-R3.md` para la matriz completa. Resumen: 185 archivos en `tests/`;
banco central `tests/test_tools_ficha.py`; esquema `test_esquemas_f3.py`; persistencia
`test_gestor_estado.py`; HP/XP `test_tools_hp_xp.py`; inventario `test_tools_inventario.py`;
binding `test_binding_campana.py`; proyección Markdown narrativa `test_bitacora_proyeccion.py`;
auditoría de escritores `test_auditoria_rutas_mutacion.py`. **Cero tests de generación de
personaje, catálogo, lanzador o Markdown de ficha.**

---

## 19. Gaps G1…Gn

Ver `TEST-GAPS-R3.md`. Los gaps de producto (no solo de test) se listan aquí:

- **G1 (bloqueante H2):** no existe catálogo ni `compendio/LICENSE`; migrar SRD está prohibido hoy.
- **G2:** `clase`/`raza`/`trasfondo` son strings libres, sin IDs de catálogo ni validación.
- **G3:** no hay noción de "personaje incompleto vs completo" ni elecciones pendientes.
- **G4:** no hay flujo rápido ni completo.
- **G5:** no hay Markdown de ficha/trasfondo.
- **G6:** no hay binding explícito personaje↔campaña (solo carpeta + `personaje_activo_id`).
- **G7:** no hay caso lanzador.
- **G8:** competencia de habilidad inerte (`competencias` ausente del esquema).
- **G9:** derivación de `hp_max`/`ca`/`bonificador_competencia` sin autoridad; R3 debe decidir frontera.
- **G10:** ficha sin gate de `version_schema` (a diferencia del resto de esquemas R1).

---

## 20. H2 implications

H2 = "Razas, clases y trasfondos SRD-lite iniciales". Implicaciones observadas:

- **Prerrequisito duro:** `compendio/LICENSE` no existe; `compendio/` vacío;
  `docs/decisiones/0013-licencia.md` y `compendio/README.md` prohíben migrar contenido
  hasta que exista. Sin fuente local de contenido permitido, H2 no puede ejecutarse como
  ticket `R3-01`.
- Terminología real del proyecto: **`raza`** (campo `Ficha.raza`), no `especie`. El PLAN
  usa "razas, clases y trasfondos".
- Impacto en testing: validación de IDs de catálogo, combinaciones, casos marcial/lanzador.
- Impacto R4: H2 debe dejar `clase`/`raza` como IDs estables que R4 mapee a reglas; H3 (hechizos)
  y H4 (XP) consumen esas clases.
- Impacto R4.5: el slice necesita al menos un personaje marcial **o** lanzador válido.
- Ver `DECISION-H2.md`.

---

## 21. R3 / R2 boundary

- R2 (script/escena) y R3 son paralelos por PLAN_FASES. **No se detecta acoplamiento de código.**
- R3 **no** necesita los esquemas finales R2 (EscenaActual/guion) para crear un personaje.
- R2 **no** debe hardcodear clases/razas; no lo hace hoy.
- Contrato mínimo observado entre ambos: **ninguno** más allá de compartir
  `campaña_id`/storage y el patrón structured+render. Cualquier contrato nuevo sería
  invención.

---

## 22. R3 → R4 contract

Datos que R3 debe entregar para que R4 resuelva habilidades, salvaciones, equipo, hechizos
y progresión, **sin implementar esas reglas**:

- `id`, `nombre`, `clase` (ID estable mapeable), `raza` (ID estable), `trasfondo`,
  `nivel`, `atributos` (6), `hp_max`/`hp_actual`, `ca`, `bonificador_competencia`, `xp`,
  `inventario` inicial, `notas`.
- Estabilidad de IDs de catálogo (clave para que R4-01/R4-04/R4-07 resuelvan).
- R4 añadirá: competencias/habilidades, equipo rico, hechizos, oro, rasgos, progresión.
- **No** corresponde a R3 fijar fórmulas de daño/CA/slots.

---

## 23. R3 → R4.5 contract

Mínimo para el vertical slice 20–30 min:

- un personaje válido persistido (marcial o lanzador según fixture);
- equipo inicial persistido;
- asociación a campaña y selección determinista del personaje;
- compatibilidad con checkpoint/recovery R1 (nada que rompa `U`/`M`);
- sin depender de edición manual de estado.

---

## 24. Licensing gap

- `compendio/` contiene **solo** `README.md`; **no existe `compendio/LICENSE`**.
- Política citada: `docs/decisiones/0013-licencia.md:21` —
  "⚠️ No se migrará contenido SRD, compendio, monstruos, conjuros ni material externo hasta
  que exista `compendio/LICENSE` y se confirme la licencia aplicable."
- `compendio/README.md:17,19` reafirma y prohíbe PHB/MM extendido/módulos comerciales.
- `AGENTS.md §15`: "Solo SRD 5.1 y casero."
- **No hay fuente local de contenido permitido.** El `ANALISIS_DND5E.md` referencia
  `dnd5e-framework/compendio/` (lectura permitida §2 AGENTS), pero migrarlo exige licencia.
- **Registrar como prerrequisito H2**: decidir licencia (CC-BY-4.0 SRD 5.1 / OGL 1.0a) y
  crear `compendio/LICENSE` antes de R3-01. Sin esto, H2 no es ejecutable.

---

## 25. Riesgos

1. **Doble fuente de verdad** (ficha JSON vs trasfondo `.md` editable).
2. **Leakage de R4** (R3 calculando HP/CA/hechizos en vez de solo persistir).
3. **Licencia de catálogo** (`compendio/LICENSE` ausente).
4. **Fórmulas de reglas hardcodeadas** en R3.
5. **Ambigüedad de cardinalidad** (¿1 activo? ¿party?).
6. **Markdown drift** (proyección sin renderer/regeneración).
7. **Creación no idempotente** (re-ejecutar el flujo duplica/sobrescribe sin control).
8. **Persistencia parcial de personaje** (escribir a medias antes de confirmar).
9. **Crash durante creación** (reintentos, sobrescritura de ficha existente).
10. **Ambigüedad de binding personaje/sesión** (qué personaje usa la sesión activa).
11. **IDs de catálogo inestables** rompen R4.
12. **`competencias` inerte** puede dar falsa sensación de soporte de skills.

---

## 26. Bugs encontrados

| ID | Severidad | Descripción | Reproducción | Owner probable |
|---|---|---|---|---|
| B-1 | media (producto, latente) | `_es_competente` lee `ficha.competencias`, campo inexistente en `Ficha` (`extra="forbid"`). La competencia nunca se aplica; las tiradas ignoran proficiency. | `src/dm_agent/herramientas/exploracion.py:835-845` vs `esquemas/ficha.py` | R4-01 |
| B-2 | baja (docs) | `docs/esquemas/ficha.md` dice `bonificador_competencia ≥ 2`; el código permite `>= 1` y hay test `test_acepta_bonificador_competencia_uno`. | doc vs `ficha.py:59` | docs/R3 |
| B-3 | baja (docs) | `docs/esquemas/ficha.md` omite `salvaciones_muerte_exitos/fallos` y `estabilizado`, presentes en el código. | doc vs `ficha.py:64-66` | docs/R3 |
| B-4 | baja (docs/dead) | `ARQUITECTURA.md §11` y `storage/personajes/` describen `personajes/<id>.json`; el código usa `fichas/<id>.json`. Directorio muerto. | §11 vs `gestor.py:255` | docs |

Ninguno se arregla en RECON. B-1 es relevante para R4-01 y conviene que R3 no lo oculte.

---

## 27. Things NOT to change

- **No** tocar `Ficha` en RECON; su `version_schema`/gate se decide en el PLAN.
- **No** crear un segundo writer de ficha ni bypass de `nucleo/mutaciones.py`.
- **No** tocar los contratos R1 (`Campana`, `Seleccion`, `binding_campana`, `U`/`M`).
- **No** tocar `competencias`/skills (R4-01).
- **No** tocar `compendio/` ni crear catálogos.
- **No** añadir fórmulas de HP/CA/daño (R4).
- **No** tocar los 190 archivos de test ni el baseline de 3632.
- **No** alterar `storage/campañas/*/fichas/tyr.json` (datos reales legacy).

---

## NON-AUTHORITATIVE RECON HYPOTHESIS — posible partición futura (NO es PLAN)

Se registra como insumo, **sin** fijar waves definitivas. El PLAN requiere RECON + H2 + review.

1. R3-01a: fuente/licencia (`compendio/LICENSE`) + esquema de catálogo (solo forma, sin contenido).
2. R3-01b: catálogo SRD-lite inicial (contenido, tras H2).
3. R3-02/03: esquema de borrador/elecciones + flujo rápido/completo (tool + planner) reutilizando
   la cadena `ficha.guardar`.
4. R3-04: renderer Markdown de ficha/trasfondo (proyección).
5. R3-05: asociación a campaña (carpeta + selección determinista de personaje activo).
6. R3-06: casos marcial/lanzador + integración.

Esto es una hipótesis, no un compromiso.
