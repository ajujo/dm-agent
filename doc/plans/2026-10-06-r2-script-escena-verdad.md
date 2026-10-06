# R2 — Script y escena como verdad: plan de implementación

> **REQUIRED SUB-SKILL:** Use the subagent-driven-development skill to implement this plan
> task-by-task.
>
> **Documento de PLAN.** Decide **dónde**, en **qué orden**, con qué **factoring**, **tests**
> y **commits**. **No** implementa. **No** reinterpreta R1-05/R1-06 salvo la extensión
> explícita y migrada de W6. **No** decide H1: H1 llega **FROZEN**.
>
> **Estado:** `CORRECTED #2 — PENDING FINAL SOL CLOSURE REVIEW`. Base de planificación
> `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798` (`main`, R1 CLOSED). Baseline `pytest` = 3632
> passed. `CURRENT HEAD` == `PRODUCT BASE` (sin commit posterior).
>
> **Corrección tras review adversarial:** `.scratch/r2-plan/VERIFICACION-SOL-PLAN-R2.md`
> (0 Critical / 3 Moderate / 13 LOW). Correcciones M1/M2/M3 y absorción de los 13 LOW en
> `.scratch/r2-plan/PLAN-CORRECTION-R2.md`. Adjudicaciones Sol FROZEN: H1 FROZEN; R2-A1=A;
> R2-A2=A; R2-A4=NO WRITER OK; R2-A5=A (equivalencia estricta); R2-A6=mapa test-por-test.
>
> **Corrección #2 (M2/M3-01):** `.scratch/r2-plan/PLAN-CORRECTION2-R2.md`. Separación
> WORLD/SCRIPT TRUTH vs LEGACY OUTPUT PROJECTION vs RESOLUTION COMPATIBILITY (§4.7);
> conservación exacta de `riesgos`/`efectos_de_entrada`/`opciones_sugeridas`/iluminación
> no especificada/`aliases_destino` global; contabilidad de **propiedades** en
> `.scratch/r2-plan/PROPERTY-EQUIVALENCE-MAP-R2.md` (además del mapa de 112 defs).
>
> **H1 FROZEN:** modelo estructurado versionado = fuente canónica; Markdown = proyección
> derivada, legible y regenerable; **sin** round-trip MD→modelo; el `.md` **no** se edita
> para cambiar la verdad. Adjudicación en
> [`H1-FROZEN.md`](../../.scratch/r2-plan/H1-FROZEN.md).
>
> **RECON:** `.scratch/r2-recon/RECON-R2.md`, `DECISION-H1.md`, `TEST-GAPS-R2.md`,
> `DEPENDENCY-MAP-R2.md`. Verificación del PLAN: `.scratch/r2-plan/PLAN-VERIFICATION-R2.md`.
> Mapa de retirada de tests: `.scratch/r2-plan/TEST-RETIREMENT-MAP-R2.md`.

**Goal:** Sustituir el contenido de escena hardcodeado (`ESCENAS`) por un **modelo
estructurado versionado** de guion/escena que se carga, valida y renderiza; hacer que el
runtime consuma solo el capítulo/escena permitidos; separar de forma estricta la verdad de
contenido del estado de juego mutable; y cerrar el DoD R2 sin romper R1-05/R1-06.

**Tech stack:** Python 3.11, pydantic v2, pytest, ruff, mypy. Sin dependencias nuevas
(`pyproject.toml` no cambia).

**Authority:** `docs/PLAN_FASES.md` R2; `docs/BACKLOG.md` R2-01…R2-06; `docs/ARQUITECTURA.md`
§5/§7/§9/§11/§14; `docs/DECISIONES_ABIERTAS.md` H1; `docs/decisiones/D-VISION-03/04/05`;
`AGENTS.md` §4/§8/§10/§12/§15/§16; R1-05 kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md`
(`R1-05-K0.3`), R1-05 spec §5.2 `R1-05-3` y §23.3, ADR-0006/0008/0009; R1-06
`.scratch/r1-06-recon/LEGACY-MATRIX-R1-06.md` y `CONFORMANCE-MATRIX-R1-06-FINAL.md`.

**Verification:**
`conda activate rpg && pip install -e .[dev] && pytest && ruff check . && ruff format --check . && mypy src/dm_agent && python scripts/check_perfil.py && python scripts/check_linea_base.py && make check`

---

## 0. H1 FROZEN (contrato de entrada)

1. La fuente canónica es `guion_estructurado.json` (modelo estructurado versionado).
2. `guion.md` es proyección derivada, legible y regenerable; **nunca** se lee para mutar.
3. No hay round-trip MD→modelo ni parser Markdown en R2.
4. El `.md` no entra al prompt ni es fuente de validación.
5. Cualquier import/edición desde Markdown es una fase futura con contrato propio.

---

## 1. Objetivo y DoD

**DoD R2** (`docs/PLAN_FASES.md:207-213`): una aventura fixture se carga, se valida y se
renderiza; solo el capítulo/escena permitidos llegan al contexto; una llave o ventana
inexistente falla determinísticamente; filtro anti-spoiler cubierto al 100 %; el runtime deja
de depender de `ESCENAS`.

| subfase | entrega | wave |
|---|---|---|
| R2.1 | esquemas versionados guión/capítulo/escena/timeline/encuentro/NPC/tesoro/final | W0 |
| R2.2 | `Escena` física: puertas/ventanas/salidas/cerraduras/requisitos/objetos/luz/visible-oculto/conexiones | W0 |
| R2.3 | loader + render Markdown | W1 (loader) + W2 (render) |
| R2.4 | carga por capítulo + progressive disclosure | W4 |
| R2.5 | validadores refs/alcance/timeline/conexiones/requisitos imposibles | W1 |
| R2.6 | migrar las 8 escenas a fixture + retirar `ESCENAS` | W3 (fixture) + W5 (retirada) |
| — | materialización de capítulo en `M` (`version_schema=3`) | W6 |
| — | conformance, docs, ADR | W7 |

---

## 2. Alcance y no-alcance

**Entra:** modelo estructurado de guion y escena; loader; validadores; renderer; proyección de
disclosure; migración de las 8 escenas; materialización de `capitulo_id` en `M` v3; retirada
de `ESCENAS`.

**No entra (R2):** autoría generativa (R5); reglas de combate/estadísticas/economía (R4);
runtime mutable de escena — puertas abiertas, objetos recogidos, descubrimiento (R6);
creación de personaje (R3); runtime autónomo (R6/R7); parser Markdown; RAG/PDF; TUI.

---

## 3. Baseline

| item | valor |
|---|---|
| HEAD | `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798` |
| suite | 3632 passed |
| `ESCENAS` | `src/dm_agent/herramientas/escena.py:34-205`, 8 entradas |
| suites de escena afectadas | `test_escena_transicionar_f5101.py` (68) + `f5102` (38) + `test_scene_durable_ownership.py` (6) = **112 defs** |
| defs que usan el símbolo `ESCENAS` directamente | **20** (11 en `TestEscenasDefinidas`, 4 en `TestEscenasNuevas`, 2 en `TestEstructuraCampos`, `test_cambia_hp_siempre_false`, `test_escenas_existentes_efectos_vacios`, `test_no_texto_dano_en_nuevas`); el resto son *behavior-only* |
| `M` | v2 (`escena_actual: str`), v3 reservado por R1-05 (`R1-05-3`, §23.3, kernel `:54`) |
| guion | no existe |
| anti-spoiler | no existe (`rag/` stub) |
| aventuras reales en storage | 0 (`find storage -name estado_partida.json` → 0; 4 campañas L3) |

> La cifra «106 atados a `ESCENAS`» del borrador anterior era **inexacta** y queda
> corregida. Inventario exacto y clasificación en
> `.scratch/r2-plan/TEST-RETIREMENT-MAP-R2.md`.

---

## 4. Diseño

### 4.1 Terminología inequívoca (mitiga R-03)

| término | significado | mutabilidad |
|---|---|---|
| `GuionAventura` | modelo estructurado completo de una aventura | contenido, versionado |
| `Capitulo` | unidad de disclosure con `orden` | contenido |
| `Escena` | definición física de una escena (script) | contenido |
| `EstadoPartida.escena_actual` | **puntero runtime** de la escena actual (`str`, slug) | runtime (R1-05) |
| `EstadoPartida.capitulo_id` | **capítulo runtime** materializado (v3) | runtime (COMMIT W6) |
| `ContextoDM` | proyección filtrada para el prompt (capítulo/escena permitidos) | derivada, no persistida |
| `ContextoJugador` | proyección segura para narración/render de jugador | derivada |
| `EscenaActual` | **no se usa** como tipo; el nombre del roadmap se satisface con `Escena` (script) + punteros `M` + `ContextoDM` | — |

`escena_actual` sigue siendo `str` en `M`; su valor es el `id` de `Escena` (slug). No se
introduce un tipo `EscenaActual` que fusione script y runtime.

### 4.2 Schemas (`src/dm_agent/esquemas/guion.py`)

```python
VERSION_ESQUEMA_GUION = 1

class Visibilidad(StrEnum):
    JUGADOR = "jugador"   # visible al jugador
    OCULTO  = "oculto"    # NO visible en R2; su revelación es R6 (sin `revelar_requisito` en R2)
    DM      = "dm"        # conocimiento DM; nunca en proyección jugador

class TipoAcceso(StrEnum):
    PUERTA = "puerta"; VENTANA = "ventana"; ARCO = "arco"
    ESCALERA = "escalera"; PASAJE = "pasaje"; SALIDA = "salida"

class TipoRequisito(StrEnum):
    OBJETO = "objeto"; CONDICION = "condicion"
    ESCENA_VISITADA = "escena_visitada"; FLAG = "flag"

class Requisito(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tipo: TipoRequisito
    ref: str                      # ID estable
    descripcion: str = ""
    mensaje_fallo: str = ""

class Cerradura(BaseModel):
    model_config = ConfigDict(extra="forbid")
    requisito: Requisito
    estado_inicial: Literal["cerrada", "abierta"] = "cerrada"

class Acceso(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    nombre: str
    tipo: TipoAcceso
    destino_escena_id: str | None = None   # None = salida sin destino (p.ej. ventana ciega)
    requisito: Requisito | None = None
    cerradura: Cerradura | None = None
    visibilidad: Visibilidad = Visibilidad.JUGADOR
    bidireccional: bool = True
    alias: list[str] = Field(default_factory=list)

class ObjetoEscena(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    nombre: str
    descripcion: str = ""
    tipo: Literal["objeto", "llave", "tesoro", "consumible"] = "objeto"
    visibilidad: Visibilidad = Visibilidad.JUGADOR
    recogible: bool = True

class EfectosEntrada(BaseModel):
    """Efectos de entrada **autorados** (formalización exacta de los dicts legacy).

    Semántica: `None` = la clave **no existía** en el contenido autorado; `False` =
    existía con valor `False`. `a_dict()` reconstruye el dict legacy exacto omitiendo
    las claves `None`. No es un motor de reglas ni muta estado (preserva cada
    key/value hoy asertado: `cambia_hp`, `requiere_llave`, `pierde_tiempo`,
    `revela_peligro`).
    """
    model_config = ConfigDict(extra="forbid")
    cambia_hp: bool | None = None
    requiere_llave: bool | None = None
    pierde_tiempo: bool | None = None
    revela_peligro: bool | None = None

    def a_dict(self) -> dict[str, bool]:
        return {k: v for k, v in self.model_dump().items() if v is not None}

class Iluminacion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nivel: Literal["brillante", "tenue", "oscuridad"]
    descripcion: str = ""
    fuente: str | None = None

class Escena(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str                       # slug: "sotano", ...  (compatibilidad con M)
    titulo: str
    orden: int = Field(ge=0)
    descripcion: str
    # None = NOT SPECIFIED BY SCRIPT (no se infiere brillo/oscuridad). Sólo las
    # fixtures de capacidad aportan `Iluminacion` cuando tienen evidencia.
    iluminacion: Iluminacion | None = None
    # Legacy/player content formalizado (no es topología física; NO se interpreta
    # automáticamente como `Acceso`). Preserva orden/texto/cardinalidad.
    opciones_sugeridas: list[str] = Field(default_factory=list)
    riesgos: list[str] = Field(default_factory=list)
    # Forma exacta de los `efectos_de_entrada` autorados (no rules engine).
    efectos_de_entrada: EfectosEntrada = Field(default_factory=EfectosEntrada)
    accesos: list[Acceso] = Field(default_factory=list)
    objetos: list[ObjetoEscena] = Field(default_factory=list)
    npcs: list[str] = Field(default_factory=list)        # refs a NpcGuion.id
    encuentro_id: str | None = None
    tesoros: list[str] = Field(default_factory=list)     # refs a Tesoro.id
    flags: list[str] = Field(default_factory=list)       # flags canónicas del guion (NO sustituto de efectos legados)
    visibilidad: Visibilidad = Visibilidad.JUGADOR

class Capitulo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    titulo: str
    orden: int = Field(ge=0)
    resumen: str
    escenas: list[Escena]
    visibilidad: Visibilidad = Visibilidad.JUGADOR

class NpcGuion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    nombre: str
    rol: str = ""
    descripcion: str = ""
    secreto: str = ""            # campo DM-only
    visibilidad: Visibilidad = Visibilidad.DM

class Encuentro(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    descripcion: str
    enemigos: list[str] = Field(default_factory=list)   # nombres/refs; stats R4
    visibilidad: Visibilidad = Visibilidad.DM

class Tesoro(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    nombre: str
    descripcion: str = ""
    objetos: list[str] = Field(default_factory=list)    # refs a ObjetoEscena.id
    visibilidad: Visibilidad = Visibilidad.DM

class Hito(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    orden: int = Field(ge=0)
    tipo: str
    descripcion: str = ""
    referencia_id: str | None = None

class Final(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    titulo: str
    descripcion: str
    condicion: Requisito | None = None
    visibilidad: Visibilidad = Visibilidad.DM

class GuionAventura(BaseModel):
    model_config = ConfigDict(extra="forbid")
    aventura_id: str
    campaña_id: str
    titulo: str
    version_schema: int = VERSION_ESQUEMA_GUION
    capitulo_inicial_id: str
    flags_declaradas: list[str] = Field(default_factory=list)
    # D) Índice global de alias de destino (frase → escena_id), context-free,
    # espejo de `ALIAS_DESTINO`. NO sustituye a los aliases locales de `Acceso`.
    aliases_destino: dict[str, str] = Field(default_factory=dict)
    capitulos: list[Capitulo]
    npcs: list[NpcGuion] = Field(default_factory=list)
    encuentros: list[Encuentro] = Field(default_factory=list)
    tesoros: list[Tesoro] = Field(default_factory=list)
    timeline: list[Hito] = Field(default_factory=list)
    finales: list[Final] = Field(default_factory=list)
```

**Reglas de identidad:** escenas = slug (`sotano`); el resto con prefijo (`cap:`, `acc:`,
`obj:`, `npj:`, `enc:`, `tes:`, `hit:`, `fin:`). Gate de `version_schema` en el modelo
(rechaza ≠ 1), espejo de `Aventura`.

**LOW-1 — semántica de `OCULTO`:** `OCULTO` significa **no proyectable en R2**. No se añade
`revelar_requisito` (campo especulativo sin consumer R2). La revelación por descubrimiento es
R6; hasta entonces `OCULTO` es indiferenciable de ausente para el runtime. Documentado en
`docs/esquemas/guion.md` (W7).

**LOW-12 — `Requisito(CONDICION)`:** semántica determinista: `ref` no vacío evaluado contra
`ContextoRuntime.condiciones` (derivado de `Ficha.condiciones`, F3). El validador exige
`ref` no vacío. No hay DSL genérico; si un condicionante dependiera de mecánica R4/R6, se
elimina o se difiere. `atado` es la única condición de las 8 escenas y se formaliza así.

**Clasificación script vs runtime (R-03):** todo lo anterior es **script** (inmutable). El
único runtime en R2 es `M.escena_actual` + `M.capitulo_id` (punteros) + `Ficha.inventario`
(posesión). Puerta abierta / objeto recogido / descubrimiento son runtime y **no** se crean
en R2 (trigger: R6).

### 4.3 Storage y writers

```
storage/campañas/<cid>/aventuras/<aid>/
    meta.json                 # Aventura (R1-02), sin cambios
    guion_estructurado.json   # NUEVO: canónico (H1)
    guion.md                  # NUEVO: render derivado
```

- `GestorEstado.escribir_guion_por_texto(campaña_id, aventura_id, texto) -> Path`: escritor
  crudo atómico (patrón `escribir_meta_aventura_por_texto`). Snapshot no (contenido inmutable
  en R2). Se registra en el vocabulario de auditoría de writers (G20).
- `GestorEstado.cargar_guion(campaña_id, aventura_id) -> GuionAventura`: lectura
  `A | ErrorEstadoInvalido`; ausencia ⇒ `ErrorGuionNoEncontrado`.
- **LOW-11 — binding a `Aventura`:** tanto el escritor como el lector exigen una `Aventura`
  registrada (`cargar_aventura` no `None`) y que `guion.campaña_id == cid` y
  `guion.aventura_id == aid`. Sin `Aventura` o con binding cruzado ⇒ error tipado;
  **no** se crea verdad canónica huérfana.
- **Sin escritor productivo con evento en R2** (R2-A4 FROZEN). La autoría con
  `GestorTransiciones` y evento `guion_creado` es R5. **LOW-8:** la guarda de writers expresa
  «R2 no tiene writer productivo autorizado», **no** «el guion nunca es escribible»; R5
  añadirá su writer legítimo vía la misma vía auditada.
- **Sin tool nueva de guion en R2.** El runtime consume `cargar_guion`; la autoría es R5.

### 4.4 Loader, validadores y render

- `cargar_guion` (W1): JSON + `model_validate` + gate de versión + binding (§4.3).
- `validar_guion(guion) -> list[ErrorGuion]` (W1): puro, determinista, sin mutación, errores
  tipados. Valida:
  - **IDs**: únicos por tipo; escenas únicas globalmente; prefijos.
  - **Referencias**: `Acceso.destino_escena_id`, `Requisito.ref` (objeto/escena/flag/condición),
    `Escena.npcs`, `Escena.encuentro_id`, `Escena.tesoros`, `Tesoro.objetos`, `Hito.referencia_id`,
    `Final.condicion`, `capitulo_inicial_id`.
  - **Alcance/scope**: cada escena en exactamente un capítulo; `orden` de capítulos/escenas/
    hitos únicos y, para capítulos y escenas, contiguos desde 0.
  - **Conexiones/alcance**: toda escena alcanzable desde la escena inicial del capítulo
    inicial (ignorando requisitos, contando aristas); si no ⇒ error. Para la **fixture A**
    (equivalencia legacy) la alcanzabilidad se computa sobre `accesos` ∪ los destinos
    referenciados por el índice global `aliases_destino` — testigo de que la resolución
    legacy era context-free (cualquier destino alcanzable). Las fixtures de capacidad usan
    sólo `accesos`. No se inventan aristas para A.
  - **Requisitos imposibles**: `Requisito(tipo=OBJETO).ref` debe existir como `ObjetoEscena`
    en algún lugar del guion; `tipo=FLAG` debe estar en `flags_declaradas`; `tipo=ESCENA_VISITADA`
    debe existir; `tipo=CONDICION` exige `ref` no vacío. El caso «llave inexistente» falla aquí.
- `render_guion_md(guion) -> str` (W2): render DM completo, determinista, unidireccional.
- `render_escena_jugador_md(proyeccion) -> str` (W2): render de la proyección jugador.
- **LOW-13:** `src/dm_agent/render/` es paquete nuevo: W2 incluye `__init__.py` con la
  superficie de exportación explícita; sin imports accidentales.

### 4.5 Progressive disclosure (W4)

Función pura única con audiencia:

```python
def proyectar(
    guion: GuionAventura,
    *,
    escena_actual_id: str,
    audiencia: Literal["dm", "jugador"],
) -> ContextoGuion: ...
```

- Resuelve `capitulo_actual` = capítulo que contiene `escena_actual_id`.
- `ContextoDM`: incluye capítulo actual + escena actual; campos `dm` de la escena actual;
  **excluye** capítulos/escenas futuras y todo `Visibilidad.OCULTO`. Resuelve
  `capitulo_inicial_id` como capítulo permitido cuando `escena_actual_id == ""`.
- `ContextoJugador`: solo `Visibilidad.JUGADOR`.
- **LOW-10 — entidades referenciadas:** `ContextoDM` materializa `NpcGuion`/`Encuentro`/
  `Tesoro` referenciados por la escena actual mediante **proyección por entidad**
  (`_proyectar_npc`, etc.), con los mismos filtros de audiencia/visibilidad. Nunca se carga
  la entidad completa cruda si contiene campos DM futuros/ocultos.
- `ContextoGuion` es un tipo **nuevo** (no `GuionAventura`); es lo único que el constructor de
  contexto acepta. El modelo completo nunca llega a `construir_mensajes_llm`.
- **LOW-3 — guarda de frontera:** test/guarda (tipo + AST/callgraph) que verifica que ningún
  camino entrega `GuionAventura` a `ConstructorContextoGuion`/`construir_mensajes_llm`; solo
  `ContextoGuion`.
- **LOW-4 — guarda de `guion.md`:** test que verifica que el render MD no es fuente del
  prompt (ningún `cargar_*`/lectura de `guion.md` en el camino de contexto).

**Denominador de «anti-spoiler 100 %» (LOW-2):** el 100 % es **el conjunto enumerado de
superficies R2 que pueden alcanzar al usuario o al modelo runtime**:
1. contexto LLM (`bloque_guion` → `ContextoDM`);
2. salida de tool orientada a jugador (`escena.transicionar.datos` → `ContextoJugador`);
3. proyección de narración orientada a jugador (`render_escena_jugador_md`);
4. render usado por runtime (ninguno: `guion.md` no es fuente).
**No** significa cobertura de código Python del 100 %. La matriz AS-1…AS-10 enumera las
amenazas; el denominador es esta lista de superficies.

**LOW-5 — log/narrativa:** `escena.transicionar` registra en `N` (bitácora) y `datos`. La
superficie R2 que puede filtrar al usuario/modelo es (2); la entrada narrativa solo describe
la escena **actual** permitida (nunca futuro/`OCULTO`), por lo que usa la misma proyección
`ContextoJugador`. R2 no audita logging global (no es su alcance); solo cierra la superficie
narrativa que produce.

### 4.6 `M` v3 — contrato completo (M1)

Autoridad: `doc/specs/2026-09-22-r1-05-kernel-normativo.md:54` (`R1-05-K0.3`); R1-05 spec
§5.2 `R1-05-3` y §23.3. **R2-A1 = A (PERSISTIR), AUTHORIZED.**

#### M1.1 — Invariante de coherencia escena↔capítulo (`I-M1`)

Para todo `M` **current** confirmado con `M.escena_actual != ""`:

```
M.capitulo_id == capitulo_de(guion_autoritativo(campaña_id, aventura_activa_id), M.escena_actual)
```

donde `guion_autoritativo` resuelve la aventura activa única (`estado == activa`) y su
`guion_estructurado.json`, y `capitulo_de` devuelve el capítulo que contiene la escena.

**No es estado admitido** `M.escena_actual ∈ C1` con `M.capitulo_id == C2` (`C2 != C1`).
Si no se puede resolver el guion o la aventura activa no es única ⇒ `capitulo` **no
verificable** (fail-closed, M1.5).

#### M1.2 — Mismo efecto lógico (`escena_target` y `capitulo_target`)

Ambos se derivan del **mismo** `EfectoPersistido` APPLIED de `escena.transicionar` con mayor
`effect_seq`:
- `escena_target` = `efecto.escena_destino_normalizada` (ya existente, NK9.5);
- `capitulo_target` = `efecto.capitulo_destino_normalizada` (nuevo, poblado por el tool desde
  el guion autoritativo).

Prohibido: dos resoluciones independientes, texto del LLM, heurística de mtime/historial.
Sin subop APPLIED ⇒ ambos preservan el predecesor (`M` previo), coherentes.

#### M1.3 — Atomicidad en el COMMIT

`M.capitulo_id` **solo** lo escribe el COMMIT existente (un único writer de `M`), junto con
`M.escena_actual` y el resto del checkpoint, en la misma publicación atómica. No se crea un
segundo writer ni una escritura separada de `capitulo_id`.

Contrato:
- **planner/effect input:** `escena.transicionar` calcula `escena_destino_normalizada` y
  `capitulo_destino_normalizada` (capítulo de la escena destino) y los inscribe en el efecto.
- **APPLIED evidence:** la subop APPLIED con ambos campos es la única evidencia.
- **M publication:** `_construir_target` escribe `escena_actual` y `capitulo_id` desde el
  mismo efecto.
- **recovery:** idéntico a R1-05; el efecto APPLIED es la fuente física.

#### M1.4 — Matriz de crash (W6)

| # | estado físico | esperado |
|---|---|---|
| A | crash antes de APPLIED | `M` predecesor con escena/capítulo **viejos coherentes** |
| B | APPLIED pero `M` antiguo | recovery publica escena/capítulo **nuevos coherentes** |
| C | `M` nuevo durable, journal/anchor stale (si aplica) | física R1-05: `M` nuevo manda; coherente |
| D | restart | un solo estado, **nunca mix** escena nueva + capítulo viejo o viceversa |

Reusa la semántica physical-truth de R1-05; no se reinventa recovery.

#### M1.5 — Divergencia

Si al admitir un `M` current `M.escena_actual` es válida y `M.capitulo_id` difiere del
derivado (`I-M1`): **FAIL-CLOSED**. No auto-heal sin evidencia. Diagnóstico tipado
(`ErrorCapituloIncoherente`) con escena, capítulo declarado y derivado. Comportamiento de
arranque/admisión: no se admite la unidad; se devuelve el diagnóstico accionable. Repair
ownership: **ninguno en R2** (documentado; un futuro ticket de reparación lo asumirá).

#### M1.6 — Semántica de vacío

`M.capitulo_id == ""` significa **UNKNOWN/no inicializado** (nunca un escape para hacer pasar
v3). Reglas:
- `escena_actual == ""` ⇒ `capitulo_id == ""` es legal (principio de aventura, sin escena).
- `escena_actual != ""` y `capitulo_id == ""` en un `M` **current**: no se admite como current
  (fail-closed, M1.5); es el estado de un `M` migrado sin evidencia (M1.7) y conserva el
  veredicto de recovery de R1-06.
- Un `M` current producido por el COMMIT de R2 nunca deja `capitulo_id == ""` con
  `escena_actual != ""`.

#### M1.7 — Migrador 002

- **Entrada exacta:** `M` `version_schema == 2` (legalmente migrable). L4 está en **v1** y sólo
  llega a v2 tras `001`; entonces `002` puede procesarlo según la elegibilidad M1 (nunca se
  describe un L4 crudo como entrada directa de `002`). L5 ya es v2 y puede ser entrada de `002`.
- **Salida:** `M` `version_schema == 3` con `capitulo_id`:
  - si `escena_actual != ""` **y** la aventura activa es única **y** el guion asociado existe
    **y** `capitulo_de` es **inequívoco** ⇒ `capitulo_id` = capítulo derivado;
  - si no ⇒ `capitulo_id == ""` (UNKNOWN) **sin fabricar capítulo**, y el M **no** pasa a
    current: conserva `RECOVERY_REQUIRED` (no se eleva).
- Idempotente: aplicar sobre v3 devuelve copia idéntica.
- Backup verificado antes de mutar (AGENTS §16).

#### M1.8 — Cadena 001 → 002

| migrador | input | output | idempotente | recovery |
|---|---|---|---|---|
| `001_estado_partida_v1_a_v2` (R1-05, forma) | v1 | v2 con fronteras `null` | sí | backup; sin productivo |
| `002_estado_partida_v2_a_v3` (R2) | v2 | v3 (capítulo derivado o `""`) | sí | backup; sin fabricar |

Orden **estricto y unívoco**: v1 → (001) → v2 → (002) → v3. Un M ya v2 va directo a 002.
Un M v3 no se re-migra. No hay ambigüedad de orden; `002` rechaza fail-closed cualquier
`version_schema` que no sea 2 o 3.

#### M1.9 — L3 (meta registrable, `M` ausente)

R1-06 final: L3 ⇒ registro `meta.json`, 0 `M`, 13 UNKNOWN, fail-closed. **R2 W6 no crea
`M` v3 ni infiere capítulo.** L3 conserva su disposición.

#### M1.10 — L4 (`M` v1)

R1-06: L4 → (W3) → `M` v2 `FORMA_V2_NULL` → L5 → `RECOVERY_REQUIRED`. `002` **no** puede
usar `capitulo_id` para convertir L4/L5 en current: si las fronteras siguen no demostrables,
**preserva `RECOVERY_REQUIRED`**.

#### M1.11 — L5 (`M` v2 con fronteras `null`)

L5: `YA_ACTUAL` para el transform de forma de W3, pero **no current**: `RECOVERY_REQUIRED`.
`002` no lo eleva a current solo porque escena→capítulo sea derivable.

#### M1.12 — CURRENT

Solo un `M` ya normativamente current (fronteras probadas, admisión conforme a R1-05) y
compatible con `002` puede recibir `capitulo_id` sin perder otras garantías. Un `M` no current
recibe (a lo sumo) `capitulo_id` derivado/**UNKNOWN** y **conserva** su veredicto de recovery.

#### M1.13 — Tests W6

Añadir al PLAN (W6): coherencia escena/capítulo; mismatch fail-closed; sensibilidad
same-effect; crash antes/después de publicación (matriz M1.4); idempotencia 002;
cadena 001→002; L3 sin cambios; L4 disposición preservada; L5 disposición preservada;
migración current exitosa; `escena_actual` desconocida no deriva capítulo; guion de otra
aventura/campaña falla.

#### M1.14 — Review

W6 continúa **HIGH-RISK** con review Sol dedicada obligatoria.

#### Ficheros W6

- `src/dm_agent/esquemas/estado.py` (`capitulo_id`, `VERSION_ESQUEMA_ESTADO=3`)
- `src/dm_agent/esquemas/unidad.py` (`EfectoPersistido.capitulo_origen`,
  `EfectoPersistido.capitulo_destino_normalizada`, `PruebaManifest.capitulo_id`)
- `src/dm_agent/estado/commit.py` (`capitulo_target`, `_construir_target`)
- `src/dm_agent/estado/migracion_transforms.py`, `src/dm_agent/estado/ancla_commit.py`
- `src/dm_agent/herramientas/escena.py` (poblar `capitulo_destino_normalizada`)
- `scripts/migraciones/002_estado_partida_v2_a_v3.py`
- tests R1-05 con campos literales (unidad/estado/commit/conformance/migración)

---

### 4.7 Compatibilidad de proyección y resolución de destino (M2/M3-01)

R2-A5=A («regresión preservada») exige que **`old behavior == new behavior`** sea
representable y testeable para las 8 escenas, **sin** convertir salidas sintéticas legacy en
física del mundo. Para ello se separan tres capas:

| capa | contenido | dueño |
|---|---|---|
| **WORLD/SCRIPT TRUTH** | `Escena.descripcion`, `riesgos`, `opciones_sugeridas`, `efectos_de_entrada`, `condiciones_de_acceso`/`Cerradura`, `Iluminacion` (si existe) | guion (inmutable) |
| **SYNTHETIC RUNTIME OUTPUT** | `estado="activa"`, rotación de opciones, `ganchos`, `resumen` | proyección derivada del puntero actual |
| **RESOLUTION COMPATIBILITY** | `GuionAventura.aliases_destino` (global, context-free) + `Acceso.alias` (local) | resolución |

#### 4.7.1 Contrato de proyección de compatibilidad

Función pura (naming a derivar del repo; nombre de trabajo
`proyectar_escena_compatibilidad`):

```python
def proyectar_escena_compatibilidad(escena: Escena, personaje_id: str) -> dict[str, Any]:
    """Reproduce exactamente la forma legacy de `datos["escena"]` (R2.6).

    Es una proyección de presentación, separada de `ContextoDM`/`ContextoJugador`
    (§4.5): no comparte el choke point anti-spoiler ni lo sobrecarga (§36).
    """
    opciones = _rotar_opciones_md5(escena.opciones_sugeridas, personaje_id, escena.id)
    return {
        "id": escena.id,
        "nombre": escena.titulo,
        "descripcion": escena.descripcion,
        "estado": "activa",                 # synthetic; derivado del puntero, no campo canónico
        "opciones": opciones,
        "riesgos": list(escena.riesgos),
        "condiciones_de_acceso": _proyectar_condiciones_legacy(escena),
        "efectos_de_entrada": escena.efectos_de_entrada.a_dict(),
    }


def _rotar_opciones_md5(base: list[str], personaje_id: str, escena_id: str) -> list[str]:
    """Rotación determinista **idéntica** a la legacy (no cambiar algoritmo en R2.6)."""
    if not base:
        return []
    semilla = f"{personaje_id}:{escena_id}"
    idx = int(hashlib.md5(semilla.encode()).hexdigest(), 16) % len(base)
    return base[idx:] + base[:idx]
```

- `_proyectar_condiciones_legacy` reconstruye `[{tipo, objeto|condicion, descripcion}]`
  desde `Acceso.cerradura.requisito` (prefijo `obj:` recortado para `objeto`). No hay test que
  asiente el dict exacto de condiciones; sóla su presencia/lista y su efecto sobre `ok`.
- `ganchos = opciones[:3]` (top-level `datos`), reproduciendo la legacy.
- La proyección se usa **sólo** en el borde de la tool `escena.transicionar`; no se persiste
  ni alimenta `ContextoDM`/`ContextoJugador`.

#### 4.7.2 Resolución de destino — precedencia exacta

`resolver_destino(guion, destino, *, escena_actual_id="") -> str | None`:

1. **ID exacto** de escena del guion → ese id (equivale a `normalizar_destino` legacy exacto).
2. **Alias global** `guion.aliases_destino[baja]` → escena id. **Context-free**: se evalúa
   aunque `escena_actual_id == ""` (preserva `ALIAS_DESTINO` global y los tests sin escena).
3. **Alias local** de `Acceso` de la escena actual (`escena_actual_id != ""`) →
   `acceso.destino_escena_id`.
4. Sin coincidencia → `None` ⇒ `ok=False` determinista (DoD; sustituye la escena genérica).

La precedencia no se inventa: (1) y (2) son el orden legacy (`normalizar_destino`), y (3) es
la extensión estructurada que **nunca** se evalúa antes que (2), de modo que ningún alias local
puede cambiar una resolución global existente.

#### 4.7.3 `escena_actual == ""`

La resolución de **destino de la tool** no depende de tener escena actual: los pasos (1)–(2)
funcionan sin ella. El único paso que exige escena actual es (3). Un destino que sólo case por
(3) con escena actual vacía devuelve `None` (fail-closed), nunca una escena genérica.

#### 4.7.4 Equivalencia de iluminación

`Escena.iluminacion = None` significa **NOT SPECIFIED BY SCRIPT**. Para las 8 escenas legacy
se deja `None` salvo que la prosa la establezca de forma inequívoca; **no** se infiere nivel.
Las fixtures de capacidad aportan `Iluminacion` explícita cuando la necesitan.

---

## 5. Script vs runtime (contrato)

| dato | owner | artefacto/campo | mutabilidad |
|---|---|---|---|
| puerta/ventana/salida existe | script | `Escena.accesos` | inmutable |
| puerta abierta | **R6** | (no en R2) | — |
| cerradura/requisito | script | `Acceso.cerradura/requisito` | inmutable |
| objeto definido | script | `ObjetoEscena` | inmutable |
| objeto recogido | runtime existente | `Ficha.inventario` | tool |
| NPC definido | script | `NpcGuion` | inmutable |
| NPC presente/muerto | runtime | `entidades` (`EntidadBase.estado`) | tool R6 |
| tesoro definido | script | `Tesoro` | inmutable |
| tesoro recogido | runtime | `Ficha.inventario` | tool |
| escena conectada | script | `Acceso.destino_escena_id` | inmutable |
| escena visitada | **R6** | (no en R2) | — |
| escena actual | runtime | `M.escena_actual` | COMMIT R1-05 |
| capítulo actual | runtime | `M.capitulo_id` (v3) | COMMIT W6, invariante `I-M1` |

Ningún dato tiene dos owners. `M.capitulo_id` es una **proyección materializada del guion
sobre la escena actual**, con invariante y owner único (COMMIT); no una segunda resolución.

---

## 6. Migración de las 8 escenas — R2-A5 = A (equivalencia estricta)

**FROZEN por la review: A.** R2.6 (`BACKLOG.md:244`, `PLAN_FASES.md:213`) significa
**«Regresión preservada»**: equivalencia estricta de comportamiento. Las 8 escenas **no
reciben hechos nuevos** para ejercitar los esquemas R2.

La equivalencia se prueba **propiedad por propiedad**, no con una matriz «parece similar».
El artefacto autoritativo es `.scratch/r2-plan/PROPERTY-EQUIVALENCE-MAP-R2.md`
(contabilidad de propiedades/asertos); `tests/test_fixture_8_escenas.py::test_equivalencia_8_escenas`
recorre esa tabla evaluando `old` (oráculo) y `new` (proyección) y aseverando equivalencia.

### 6.1 Clasificación de campos legacy (A/B/C/D)

| campo legacy | dónde se emite | clasificación | representación nueva | equivalencia |
|---|---|---|---|---|
| `id`, `nombre`, `descripcion` | `ESCENAS` + `datos["escena"]` | A) WORLD/SCRIPT FACT | `Escena.id`/`titulo`/`descripcion` | mismo valor |
| `opciones` (base) | `ESCENAS` | A) contenido/presentación autorado | `Escena.opciones_sugeridas` | mismo orden/texto/cardinalidad |
| `riesgos` | `ESCENAS` + `datos["escena"]` | A) WORLD/SCRIPT FACT | `Escena.riesgos: list[str]` | mismo orden/texto/cardinalidad |
| `efectos_de_entrada` | `ESCENAS` + `datos["escena"]` | A) WORLD/SCRIPT FACT | `Escena.efectos_de_entrada: EfectosEntrada` | dict exacto vía `a_dict()` |
| `condiciones_de_acceso` | `ESCENAS` | A) WORLD/SCRIPT FACT | `Cerradura.requisito` (`Requisito`) | mismo `ok`/error |
| `iluminacion` | — (no existía) | A) si la prosa la afirma; si no, **ausente** | `Escena.iluminacion: Iluminacion \| None` | `None` = NOT SPECIFIED |
| `opciones` (rotadas) | `datos["escena"]` | C) SYNTHETIC RUNTIME OUTPUT | `_rotar_opciones_md5` | misma rotación md5 |
| `estado == "activa"` | `datos["escena"]` | C) SYNTHETIC RUNTIME OUTPUT | `proyectar_escena_compatibilidad` | derivado del puntero, no campo canónico |
| `ganchos` | `datos` | C) SYNTHETIC RUNTIME OUTPUT | `opciones[:3]` | mismo valor |
| `ALIAS_DESTINO` | `normalizar_destino` | D) RESOLUTION COMPATIBILITY | `GuionAventura.aliases_destino` (global) | mismo mapeo context-free |
| `Acceso.alias` | — (nuevo) | D) RESOLUTION COMPATIBILITY | locales por escena | extensión, nunca precede al global |

### 6.2 Qué NO se inventa

No se añaden ventanas, puertas, cerraduras, NPC, tesoro, salidas ocultas ni timeline que la
prosa no afirme. **No** se modela `obj:llave` en una escena nueva de «botín»: se declara como
el objeto que la condición existente ya exige, sin inventar dónde se obtiene (eso es R4/R5).
La formalización de la llave documenta `old representation → new representation → behavioral
equivalence` (M2.2).

### 6.3 Fixtures separadas (M2.4)

| tipo | fichero | uso |
|---|---|---|
| A) legacy-equivalence | `tests/fixtures/guion_8_escenas.json` | regresión de las 8 escenas reales |
| A-oracle | `tests/fixtures/guion_8_escenas_oracle.json` | valores esperados congelados desde `ESCENAS` en W3; oráculo **test-only** para W5 |
| B) capability | `tests/fixtures/guion_capacidades/*.json` | ventanas, ocultos, DM-only, tesoros, topologías nuevas, anti-spoiler |
| C) R4.5 | `tests/fixtures/guion_r4_5/*.json` (futuro) | slice manual 2–3 escenas |

No se confunden: la fixture A no se enriquece; las capacidades nuevas viven en B. El oráculo
A-oracle es un artefacto de **test**, nunca fuente de producto ni verdad canónica.

---

## 7. Hardcodes vecinos (no limpiar por proximidad)

| hardcode | clasificación | acción |
|---|---|---|
| `ESCENAS` (`herramientas/escena.py`) | **R2-owned** | retirar en W5 |
| `ALIAS_DESTINO` | **R2-owned** | mover a `GuionAventura.aliases_destino` (global, context-free); `Acceso.alias` es local y nunca precede al global |
| `herramientas/exploracion.py` plantillas | **R4-owned / fixture-only** | no tocar en R2 |
| `herramientas/consecuencia.py` `nueva_escena` | **R4/R6-owned** | no tocar en R2 |
| `herramientas/combate.py` descripciones | **R4-owned** | no tocar en R2 |
| `nucleo/seleccion_tools.py` palabras de transición | **R2-owned (mínimo)** | revisar si los nombres de escena siguen existiendo (sí) |
| `prompts/system_dm_minimo.md` ejemplos | **R2-owned (mínimo)** | actualizar la sección de transiciones al contrato estructurado |

---

## 8. Waves

Reglas: cada wave es coherente, verde y bisectable; una wave puede agrupar subfases. Ninguna
wave commitea con la suite roja, salvo el patrón de guarda que viaja en el mismo commit que su
verde. Orden por dependencia real. Review Sol independiente por wave; W4/W5/W6 con review gate
dedicado.

### Mapa de waves

| wave | contenido | subfase | riesgo | punto de verde |
|---|---|---|---|---|
| **W0** | schemas + guard de writers | R2.1/R2.2 | medio | final de W0 |
| **W1** | loader + validadores | R2.3/R2.5 | medio | final de W1 |
| **W2** | render Markdown | R2.3 | bajo | final de W2 |
| **W3** | fixture estricta de las 8 escenas + equivalencia + fixtures de capacidad | R2.6a | medio | final de W3 |
| **W4** | progressive disclosure + contexto | R2.4 | **alto** | final de W4 |
| **W5** | runtime consume structured + retira `ESCENAS` | R2.6b | **alto** | final de W5 |
| **W6** | `M` v3 (`capitulo_id`) + contrato M1 + migrador 002 | R2.1/R2.2 | **alto** | final de W6 |
| **W7** | conformance, docs, ADR, DoD | cierre | bajo | final de W7 |

Dependencias: W0→W1→W2→W3→W4→W5→W6→W7. W2 paralelizable con W1 (mismo contrato de modelo);
W6 depende de W5 (el tool ya conoce el capítulo); W4 no depende de W5.

---

### Wave 0 — schemas estructurados y guard de writers

**Objective:** crear `esquemas/guion.py` con los tipos versionados y registrar la guarda del
escritor crudo. Sin consumidores.

**Preconditions:** H1 FROZEN; baseline verde.

**Product files:**
- Create: `src/dm_agent/esquemas/guion.py`
- Modify: `src/dm_agent/esquemas/__init__.py` (reexports)
- Modify: `tests/test_auditoria_rutas_mutacion.py` (registrar `escribir_guion_por_texto` como
  **permiso de owner** en el vocabulario derivado, patrón R1-02; LOW-8)

**Tests:**
- Create: `tests/test_guion_esquema.py`

**Invariants:**
- `extra="forbid"` en todos los modelos.
- Gate `version_schema != 1` aborta con «migración».
- Sin import de `ficha`/`combate`/`herramientas` en `esquemas/guion.py` (R-09).
- IDs con prefijo (excepto escenas = slug); duplicados detectados por `validar_guion` (W1).
- `OCULTO` documentado como no proyectable en R2 (LOW-1); sin `revelar_requisito`.
- `CONDICION` exige `ref` no vacío (LOW-12).
- **Compatibilidad legacy (M2/M3-01):** `Escena.riesgos: list[str]`,
  `Escena.opciones_sugeridas: list[str]`, `Escena.efectos_de_entrada: EfectosEntrada`
  (keys `cambia_hp`/`requiere_llave`/`pierde_tiempo`/`revela_peligro`, `None` = ausente) y
  `Escena.iluminacion: Iluminacion | None` (`None` = NOT SPECIFIED, sin inferir).
  `GuionAventura.aliases_destino: dict[str,str]` (índice global D). `flags` deja de ser
  stand-in de `efectos_de_entrada`.

**Negative tests:**
- `test_version_gate_rechaza_0_y_2`
- `test_extra_field_rechazado`
- `test_escena_id_slug`, `test_otros_ids_prefijo`
- `test_script_sin_runtime` (ningún campo mutable de runtime en el modelo)
- `test_requisito_condicion_ref_vacio_falla`
- `test_efectos_entrada_dict_vacio_y_exacto` (los 5 `{}` y los 3 dicts exactos vía `a_dict()`)
- `test_efectos_entrada_ninguna_clave_se_inventa` (sólo las 4 claves legacy)
- `test_iluminacion_none_no_es_oscuridad` (`None` = no especificado)
- `test_aliases_destino_global_persistido`

**Steps:**
1. Escribir `tests/test_guion_esquema.py` (rojo: `ModuleNotFoundError`).
2. Implementar `esquemas/guion.py`.
3. Reexports en `esquemas/__init__.py`.
4. `pytest tests/test_guion_esquema.py -q` → verde.
5. Registrar la guarda del escritor (permiso de owner, no prohibición) — viaja con W1; si no
   puede volver verde en W0, se difiere a W1 (patrón R1-02 W0: no commitea roja).
6. `ruff`/`mypy` sobre los ficheros de la wave.
7. Commit.

**Gate:** `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/dm_agent`.
**Expected output:** `test_guion_esquema.py` verde; guard de writers preparada.
**Owner:** implementer.

---

### Wave 1 — loader, gate de versión y validadores estructurales

**Objective:** cargar y validar el modelo: referencias, scope, timeline, conexiones,
requisitos imposibles; binding a `Aventura` (LOW-11).

**Product files:**
- Modify: `src/dm_agent/estado/gestor.py` (`escribir_guion_por_texto`, `cargar_guion`,
  `ruta_guion_estructurado`)
- Modify: `src/dm_agent/estado/transicion.py` (si la guarda de writers lo exige; sin writer
  productivo nuevo)
- Modify: `tests/test_auditoria_rutas_mutacion.py` (si la guarda viaja aquí)
- Create: `src/dm_agent/esquemas/guion_validacion.py` (`ErrorGuion`, `validar_guion`)

**Tests:**
- Create: `tests/test_guion_loader.py`, `tests/test_guion_validadores.py`

**Invariants:**
- `cargar_guion` es lectura: no abre pendiente ni apenda.
- `validar_guion` es puro (sin FS, sin mutación), determinista, errores tipados.
- Binding: `aventura_id`/`campaña_id` deben casar con la ruta **y** con una `Aventura`
  registrada; sin `Aventura` ⇒ error (LOW-11).
- Ausencia ⇒ `ErrorGuionNoEncontrado`; JSON/schema inválido ⇒ `ErrorGuionInvalido`.

**Negative tests (G1/G2/G4/G13/G15/G16):**
- destino de `Acceso` inexistente; `Requisito(OBJETO)` sin objeto; `Requisito(FLAG)` no
  declarada; `Requisito(CONDICION)` vacío; `npcs`/`encuentro`/`tesoro` colgantes; escena en
  dos capítulos; `orden` duplicado/hueco; timeline con ref inválida; escena inalcanzable;
  binding cruzado; guion sin `Aventura`.

**Steps:**
1. Tests rojos.
2. Implementar escritor crudo + loader en `GestorEstado`.
3. Implementar `validar_guion`.
4. Registro de guarda del escritor.
5. Verde + gates.
6. Commit.

**Gate:** suite completa + guard de writers.
**Expected output:** loader y validadores verdes; G1/G2/G4/G11/G13/G15/G16 con test.
**Owner:** implementer.

---

### Wave 2 — render Markdown derivado

**Objective:** proyección unidireccional modelo→MD, determinista y regenerable; render jugador
seguro.

**Product files:**
- Create: `src/dm_agent/render/__init__.py` (superficie explícita; LOW-13)
- Create: `src/dm_agent/render/guion_md.py` (`render_guion_md`, `render_escena_jugador_md`)
- Modify: `src/dm_agent/estado/gestor.py` (`escribir_guion_md_por_texto`, opcional)

**Tests:**
- Create: `tests/test_render_guion.py`

**Invariants:**
- Determinista: dos llamadas sobre el mismo modelo ⇒ bytes idénticos.
- Sin I/O en el renderer (función pura).
- El render DM no es fuente de verdad y no se carga.
- `render_escena_jugador_md` solo usa `Visibilidad.JUGADOR` (G9).
- `guion.md` no es fuente del runtime (guarda LOW-4 en W4).

**Negative tests:**
- `test_render_determinista`
- `test_render_jugador_excluye_dm_oculto` (AS-8)
- `test_render_dm_incluye_capitulo_actual` (no futuro)

**Steps:** tests rojos → implementar → verde → gates → commit.

**Gate:** suite completa.
**Expected output:** render determinista y sin fuga (G9/G12).
**Owner:** implementer.

---

### Wave 3 — fixture estricta de las 8 escenas + equivalencia + capacidades

**Objective:** convertir las 8 escenas hardcodeadas a una fixture de **equivalencia estricta**
(A) y crear fixtures de capacidad separadas (B). **No** cambia el runtime todavía.

**Product files:**
- Create: `tests/fixtures/guion_8_escenas.json` (A; prosa formalizada, sin hechos nuevos)
- Create: `tests/fixtures/guion_8_escenas_oracle.json` (A-oracle; valores esperados congelados desde `ESCENAS`)
- Create: `tests/fixtures/guion_capacidades/{ventanas,ocultos,dm_only,tesoros,topologias}.json` (B)
- Create: `tests/test_fixture_8_escenas.py`, `tests/test_propiedad_equivalencia_r2.py`

**Tests:**
- `test_fixture_carga_valida_renderiza` (DoD)
- `test_equivalencia_8_escenas`: recorre **`PROPERTY-EQUIVALENCE-MAP-R2.md`** propiedad a
  propiedad (no una matriz «parece similar»). Para cada property: evalúa `old` (oráculo
  `ESCENAS` + `normalizar_destino` + `_seleccionar_opciones_escena`, aún vivos) y `new`
  (fixture A + `proyectar_escena_compatibilidad` + `resolver_destino`) y asevera equivalencia.
  Los valores esperados se congelan en `guion_8_escenas_oracle.json` para reusar en W5.
- `test_no_hechos_nuevos`: la fixture A no declara hechos que la prosa no afirme (sin
  ventanas/NPC/tesoro/timeline inventados).
- `test_no_canoniza_escena_generica`: la fixture A no declara destinos fuera de conexiones.
- `test_capacidades_separadas`: ventanas/ocultos/DM-only/tesoros solo en fixtures B.
- `test_propiedad_sin_perdida`: `P_before - P_after == ∅` salvo cambio declarado por autoridad
  (único: `unknown destino` por DoD), sin pérdida inexplicada.

**Invariants:**
- 8 escenas exactas; slugs conservados.
- `validar_guion(fixture A)` sin errores.
- La equivalencia se asevera property-by-property contra el oráculo; el oráculo es
  **test-only**, no verdad de producto (§32).
- `riesgos`/`opciones_sugeridas`/`efectos_de_entrada`/`iluminacion=None`/`aliases_destino`
  representan la forma legacy sin inventar hechos.

**Negative tests:**
- fixture A con destino colgante ⇒ `validar_guion` falla.
- fixture A con ventana inventada ⇒ `test_no_hechos_nuevos` falla.
- `propiedad` sin fila en el mapa ⇒ test rojo (el mapa es exhaustivo).

**Steps:** crear fixture A + A-oracle + B → tests → verde → gates → commit.
**Gate:** suite completa.
**Expected output:** equivalencia estricta demostrada por propiedad; G11 con test.
**Owner:** implementer.

---

### Wave 4 — progressive disclosure y boundary de contexto ⚠️ HIGH-RISK

**Objective:** filtrar estructuralmente antes del prompt; un único boundary; guardas de
frontera (LOW-2/LOW-3/LOW-4/LOW-5/LOW-10).

**Product files:**
- Create: `src/dm_agent/nucleo/disclosure.py` (`proyectar`, `ContextoGuion`)
- Create: `src/dm_agent/memoria/contexto_guion.py` (`ConstructorContextoGuion`)
- Modify: `src/dm_agent/nucleo/agente.py` (`_messages_base` → `bloque_guion`)
- Modify: `src/dm_agent/nucleo/bucle.py` (inyección del constructor de guion)

**Tests:**
- Create: `tests/test_anti_spoiler.py`, `tests/test_disclosure_boundary.py`

**Invariants (load-bearing):**
- El constructor de contexto acepta **solo** `ContextoGuion`, nunca `GuionAventura` (LOW-3).
- El filtro corre **antes** de `construir_mensajes_llm`.
- `ContextoDM` excluye capítulos/escenas futuras y `OCULTO`; incluye secretos de la escena
  actual; `capitulo_inicial_id` cuando no hay escena.
- `ContextoJugador` solo `JUGADOR`.
- Entidades referenciadas proyectadas por entidad (LOW-10).
- No se inyecta el guion completo (minimización de contexto, §17).
- `guion.md` no es fuente (LOW-4).

**Negative tests (AS-1…AS-10, G5/G6/G7/G8/G18/G19):** matriz completa en
`.scratch/r2-plan/TEST-MAP-R2.md` §2, con señuelos únicos y aserción de ausencia byte a byte.
Incluye la superficie de narración/datos (LOW-5).

**LOW-2:** el PLAN declara el denominador (4 superficies; §4.5), no cobertura de código.

**Steps:**
1. Tests rojos con guion señuelo (capítulo 2 con marcadores).
2. Implementar `proyectar` + `ContextoGuion`.
3. `ConstructorContextoGuion` + integración en `_messages_base`.
4. Guardas de frontera (raw guion, MD) y verde + matriz anti-spoiler.
5. **Review Sol dedicada** antes de commit.
6. Commit.

**Gate:** suite completa + review Sol de disclosure.
**Expected output:** anti-spoiler 100 % sobre las superficies declaradas; G5/G6/G7/G8/G18/G19
con test.
**Owner:** implementer + reviewer.

---

### Wave 5 — runtime consume structured truth y retirada de `ESCENAS` ⚠️ HIGH-RISK

**Objective:** `escena.transicionar` consume la fixture estructurada; `ESCENAS` y `ALIAS_DESTINO`
se retiran; unknown ⇒ `ok=False`; retirada de tests según mapa.

**Product files:**
- Modify: `src/dm_agent/herramientas/escena.py` (retirar `ESCENAS`/`ALIAS_DESTINO`;
  `resolver_destino` (§4.7.2); `proyectar_escena_compatibilidad` (§4.7.1); evaluar `Requisito`)
- Modify: `src/dm_agent/nucleo/seleccion_tools.py` (palabras si aplica)
- Modify: `src/dm_agent/prompts/system_dm_minimo.md` (sección de transiciones)
- Modify: `tests/test_escena_transicionar_f5101.py` / `f5102.py` (según
  `TEST-RETIREMENT-MAP-R2.md`: KEEP/MIGRATE/REPLACE; cada retirada con `retirar_prueba.py`)
- Create: `tests/test_escena_estructurada.py`
- Modify: `tests/test_auditoria_rutas_mutacion.py` si algún guard depende del destino

**Resolución de `destino`:** exactamente la de §4.7.2 (ID exacto → alias global
`aliases_destino` context-free → alias local de `Acceso` de la escena actual → `None` ⇒
`ok=False`). El alias global funciona aunque `escena_actual == ""`; se preserva
`escena_destino_normalizada`, `tags[1]` y `M.escena_actual` (R1-05 intacto).

**Proyección de datos:** `datos["escena"]` se construye con
`proyectar_escena_compatibilidad` (§4.7.1), que reproduce la forma legacy exacta
(`id`/`nombre`/`descripcion`/`estado="activa"`/`opciones` rotadas/`riesgos`/
`condiciones_de_acceso`/`efectos_de_entrada`), separada de `ContextoDM`/`ContextoJugador`.

**Oráculo de regresión:** el oráculo `ESCENAS` **sólo** vive en tests como valor esperado
congelado (`guion_8_escenas_oracle.json`, W3); la dependencia productiva de `ESCENAS` se
retira en W5. No queda ninguna autoridad dual en producción.

**Dependencia de `Ficha` (R-09):** se conserva en el borde tool; el evaluador de requisitos
recibe un `ContextoRuntime` (objetos poseídos, condiciones, flags) construido desde la Ficha.
No se importa `ficha` en `esquemas/guion.py`.

**Invariants:**
- Cero referencias a `ESCENAS` en `src/`; en `tests/` sólo el oráculo A-oracle (test-only).
- Unknown/inexistente ⇒ falla determinista (G1/G3/G4).
- `escena.transicionar` no muta estado fuera de su subop durable.
- `datos["escena"]` reproduce la forma legacy exacta (§4.7.1) y el alias global sigue
  resolviendo sin escena actual (§4.7.2).
- **LOW-7 — guarda sensible:** AST/callgraph **y** test conductual que reintroduce un
  fallback a `ESCENAS`/escena genérica ⇒ RED.
- **LOW-9 — dual-path temporal:** entre W3 y W5 la fixture estructurada **existe pero es
  no-autoritativa**; el runtime sigue usando `ESCENAS` hasta W5. No hay dos authorities
  simultáneas: la autoridad es una, y el cambio ocurre en un único commit (W5).

**Negative tests:**
- ventana/puerta inexistente; llave ausente; destino desconocido; aventura activa
  inexistente/ambigua; `datos` sin futuro (G10).

**Steps:**
1. Tests nuevos rojos (resolución §4.7.2 + proyección §4.7.1 + no-fallback).
2. Implementar consumo estructurado **y** retirar `ESCENAS` de producción en el mismo commit
   de wave; re-pointar la equivalencia a `guion_8_escenas_oracle.json`.
3. Aplicar `TEST-RETIREMENT-MAP-R2.md`: MIGRATE/REPLACE/`retirar_prueba.py`; KEEP intactos.
4. Verde + guarda sensible.
5. **Review Sol dedicada**.
6. Commit.

**Gate:** suite completa + guard de no-fallback sensible + review Sol.
**Expected output:** runtime sin `ESCENAS`; G3/G4/G10/G13/G17 con test.
**Owner:** implementer + reviewer.

---

### Wave 6 — `M` v3: materialización de capítulo (contrato M1) ⚠️ HIGH-RISK

**Objective:** materializar `capitulo_id` en `M` v3 según R1-05-K0.3 con el contrato completo
M1.1–M1.14: invariante, mismo efecto, atomicidad, recovery, divergencia, vacío, migrador 002,
cadena, L3/L4/L5, current, tests y review.

**Preconditions:** W5 verde (el tool conoce el capítulo destino); base iv.

**Product files:** ver §4.6 «Ficheros W6».

**Invariants:**
- `I-M1` (M1.1) verificado en admisión de `M` current.
- `escena_target` y `capitulo_target` del **mismo** efecto APPLIED (M1.2).
- `capitulo_id` solo por COMMIT, en la misma publicación atómica que `escena_actual` (M1.3).
- `""` = UNKNOWN; nunca escape (M1.6).
- `002` deriva capítulo solo si es inequívoco; si no, `""` sin fabricar (M1.7).
- Cadena 001→002 unívoca (M1.8).
- L3/L4/L5 conservan su disposición R1-06 (M1.9–M1.11).
- Solo current recibe capítulo sin perder garantías (M1.12).

**Negative tests (M1.13):**
- coherencia escena/capítulo; mismatch fail-closed; sensibilidad same-effect; crash
  antes/después de publicación (A/B/C/D); idempotencia 002 ×3; cadena 001→002; L3 sin `M`;
  L4 conserva disposición; L5 conserva `RECOVERY_REQUIRED`; current exitoso; escena
  desconocida no deriva capítulo; guion de otra aventura/campaña falla.

**Steps:**
1. Tests rojos de esquema/migración/commit/coherencia.
2. Implementar v3 + `002` + `capitulo_target` + poblado del tool.
3. `pytest` completo (suite R1-05 incluida) verde.
4. `check_linea_base` sin re-anclar.
5. **Review Sol dedicada R1-05 boundary** (M1.14).
6. Commit.

**Gate:** suite R1-05 completa (conformance, crash, recovery) + gates generales + review Sol.
**Expected output:** `M` v3 con `capitulo_id` y contrato M1; G14 con test.
**Owner:** implementer + reviewer.

---

### Wave 7 — conformance, documentación y cierre del DoD

**Objective:** cerrar R2 con evidencia del DoD, documentación y ADR de H1. **Conformance
only** (LOW-6): si aparece un C/M, STOP; no se implementan fixes de producto en W7.

**Product files (docs):**
- Create: `docs/decisiones/0010-guion-estructurado-h1.md` (ADR ligero: H1 FROZEN)
- Create/Update: `docs/esquemas/guion.md`, `docs/esquemas/estado_partida.md` (v3)
- Update: `docs/ARQUITECTURA.md` §5/§9/§11
- Update: `docs/PLAN_FASES.md`/`docs/BACKLOG.md` R2 (sin reescribir historial)
- Update: `docs/DECISIONES_ABIERTAS.md` H1 → cerrada

**Tests:**
- Create: `tests/test_conformance_r2.py` (DoD end-to-end: cargar/validar/render; disclosure;
  unknown falla; no `ESCENAS`; anti-spoiler)

**Invariants:**
- DoD R2 demostrado por test nombrado.
- G1–G20 todos con test o ausencia justificada.
- `pytest`/`ruff`/`mypy`/`check_linea_base`/`check_perfil`/`make check` verdes.

**Steps:**
1. Escribir conformance. Si falta producto → **STOP**, no cerrar en W7.
2. Documentación + ADR.
3. Gates completos.
4. Review Sol final.
5. Commit.

**Gate:** todos los gates + review Sol final.
**Expected output:** R2 cerrado y documentado.
**Owner:** implementer + reviewer.

---

## 9. Mapeo G1–G20 → waves

Ver `.scratch/r2-plan/TEST-MAP-R2.md` §1. Todos los gaps tienen wave; ninguno queda «later».

---

## 10. R2-A3 — contexto (contrato exacto)

- **`ContextoDM`** → prompt runtime del DM; contiene **capítulo y escena permitidos**.
  Puede incluir secretos DM (`Visibilidad.DM`) de la **escena actual permitida** si la
  autoridad lo requiere. **NO** incluye escenas futuras ni capítulos futuros. No asumir que
  «DM» significa la aventura entera.
- **`ContextoJugador`** → solo proyección visible al jugador (tool output y narración).
- Ninguna otra superficie recibe el guion.

---

## 11. Estrategia de review

- Por wave: implementer → review Sol independiente → corrección si procede → commit.
- Review gate dedicado: **W4** (disclosure/anti-spoiler), **W5** (retirada de hardcode),
  **W6** (boundary R1-05, contrato M1).
- El histórico de review/corrección se conserva en `.scratch/r2-plan/` (sin reescribir).
- Bisectabilidad: cada commit de wave deja la suite verde. Si una guarda nace roja, viaja en
  el mismo commit que su verde y se conserva como artefacto.

---

## 12. Validación del PLAN (checklist)

Ver `.scratch/r2-plan/PLAN-VERIFICATION-R2.md` (actualizado con M1/M2/M3 y LOW).

---

## 13. Adjudicaciones resueltas

| # | adjudicación | resolución |
|---|---|---|
| 1 | `M` v3 materializado vs derivar | **AUTHORIZED (A)**; W6 rework con contrato M1 completo |
| 2 | `ContextoDM` vs `ContextoJugador` | **FROZEN**: contrato §10 |
| 3 | Sin writer productivo de guion en R2 | **NO WRITER OK** (R2-A4); R5 autoría |
| 4 | Sin runtime mutable de escena en R2 | **confirmado**; R6 |

---

## 14. Mapas de retirada y de propiedades

- **Defs (logística de retirada):** `.scratch/r2-plan/TEST-RETIREMENT-MAP-R2.md`
  (112 defs: KEEP 44 / MIGRATE 46 / REPLACE 22 / RETIRE 0; 20 refs directas a `ESCENAS`).
- **Propiedades/asertos (equivalencia estricta):** `.scratch/r2-plan/PROPERTY-EQUIVALENCE-MAP-R2.md`
  (`P_before == P_after`; 0 pérdida inexplicada; único cambio declarado por autoridad:
  `unknown destino` por DoD).

Ninguna de las dos tablas sustituye a la otra: la primera contabiliza `defs`; la segunda,
propiedades/asertos (`P_before - P_after == ∅`).

---

## 15. Spec coverage

| requerimiento | wave/task |
|---|---|
| R2.1 guión/capítulo/escena/timeline/encuentro/NPC/tesoro/finales | W0 |
| R2.2 escena física | W0 (+ W5 consumo) |
| R2.3 loader + render | W1 + W2 |
| R2.4 progressive disclosure | W4 |
| R2.5 validadores | W1 |
| R2.6 migrar 8 escenas + retirar `ESCENAS` | W3 (estricto) + W5 |
| capítulo en `M` v3 (contrato M1) | W6 |
| DoD (cargar/validar/render; disclosure; unknown falla; anti-spoiler 100 %) | W7 (`test_conformance_r2.py`) |
