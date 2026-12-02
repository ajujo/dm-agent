# Arquitectura del Sprint Jugable (`R4` + `R4.6/R9-01` + `R4.5`)

> **Estado:** Aprobado (2026-12-02) · **Rama de diseño:** `docs/sprint-jugable-backlog`
> **Autoridad de producto:** [`VISION.md`](VISION.md), [`ARQUITECTURA.md`](ARQUITECTURA.md) y [`ADR-0020`](decisiones/0020-compendio-extensible.md).
> **Tablero de ejecución:** [`BACKLOG.md`](../BACKLOG.md) · **Mapa de módulos:** [`FEATURE_MAP.md`](../FEATURE_MAP.md).
>
> Este documento fija sin ambigüedad `H3`, `H4`, el perfil opcional de pruebas OpenCode Go (`DM-12B`) y los contratos de interfaces entre módulos para que `OpenBot` y `Antigravity` implementen las Oleadas 1–3 en paralelo sin desajustes ni colisiones.

---

## 1. Decisiones cerradas `H3` y `H4` (SRD 5.2.1 CC-BY-4.0 estricto)

### 1.1 `H3` — 16 hechizos simplificados

Alineados a las 4 clases congeladas de R3 (`fighter`, `rogue`, `cleric`, `wizard` en `compendio/srd_5.2.1/clases.json`). Solo contenido SRD 5.2.1 CC-BY-4.0; prohibido copiar textos protegidos de PHB/MM.

| Nivel | Coste huecos | ID canónico (`srd:conjuro:<id>`) | Nombre ES (ref. SRD 5.2.1) | Clases | Tipo de resolución | Efecto determinista simplificado |
|---:|---:|---|---|---|---|---|
| 0 | 0 | `descarga_de_fuego` | Descarga de fuego (*Fire Bolt*) | `wizard` | `ataque_conjuro` | `1d10` fuego (`2d10` en nv. 5+) |
| 0 | 0 | `rayo_de_escarcha` | Rayo de escarcha (*Ray of Frost*) | `wizard` | `ataque_conjuro` | `1d8` frío (`2d8` en nv. 5+) + condición `ralentizado` |
| 0 | 0 | `llama_sagrada` | Llama sagrada (*Sacred Flame*) | `cleric` | `salvacion` (`destreza`) | `1d8` radiante (`2d8` en nv. 5+), `0` si supera |
| 0 | 0 | `luz` | Luz (*Light*) | `wizard`, `cleric` | `utilidad` | Ilumina escena en `oscuridad`/`tenue` |
| 1 | 1 | `proyectil_magico` | Proyectil mágico (*Magic Missile*) | `wizard` | `impacto_auto` | `3d4+3` fuerza (sin tirada) |
| 1 | 1 | `manos_ardientes` | Manos ardientes (*Burning Hands*) | `wizard` | `salvacion` (`destreza`, mitad) | `3d6` fuego a enemigos en `cuerpo_a_cuerpo`/`corta` |
| 1 | 1 | `armadura_de_mago` | Armadura de mago (*Mage Armor*) | `wizard` | `buff` | Fija CA base a `13 + mod_DES` (sin armadura) hasta descanso largo |
| 1 | 1 | `escudo` | Escudo (*Shield*) | `wizard` | `buff` | `+5` CA hasta el siguiente turno del lanzador |
| 1 | 1 | `curar_heridas` | Curar heridas (*Cure Wounds*) | `cleric` | `curacion` | Cura `2d8 + mod_SAB` HP |
| 1 | 1 | `saeta_guiada` | Saeta guiada (*Guiding Bolt*) | `cleric` | `ataque_conjuro` | `4d6` radiante + ventaja al próximo ataque contra el objetivo |
| 1 | 1 | `bendicion` | Bendición (*Bless*) | `cleric` | `buff` | `+1d4` a ataques y salvaciones durante el encuentro |
| 2 | 2 (nv. 3+) | `paso_brumoso` | Paso brumoso (*Misty Step*) | `wizard` | `utilidad` | Reposicionamiento seguro fuera de `cuerpo_a_cuerpo` / sortea obstáculo |
| 2 | 2 (nv. 3+) | `inmovilizar_persona` | Inmovilizar persona (*Hold Person*) | `wizard`, `cleric` | `salvacion` (`sabiduria`) | Aplica condición `paralizado` (1 turno) si falla |
| 2 | 2 (nv. 3+) | `restablecimiento_menor` | Restablecimiento menor (*Lesser Restoration*) | `cleric` | `curacion_condicion` | Retira 1 condición (`envenenado`, `cegado`, `paralizado`, `sordo`) |
| 3 | 3 (nv. 5+) | `bola_de_fuego` | Bola de fuego (*Fireball*) | `wizard` | `salvacion` (`destreza`, mitad) | `6d6` fuego a todos los enemigos en alcance |
| 3 | 3 (nv. 5+) | `espiritus_guardianes` | Espíritus guardianes (*Spirit Guardians*) | `cleric` | `salvacion` (`sabiduria`, mitad) | `3d8` radiante a enemigos cercanos |

**Atributo de lanzamiento:** `wizard` → `inteligencia`; `cleric` → `sabiduria`.
- `cd_conjuro = 8 + bonificador_competencia + mod(atributo_lanzamiento)`
- `bono_ataque_conjuro = bonificador_competencia + mod(atributo_lanzamiento)`

### 1.2 `H3` — 10 rasgos simples de clase/nivel

Se elige **1 rasgo** en los niveles **3, 6 y 9** (durante la subida entre aventuras).

| ID canónico (`srd:rasgo:<id>`) | Nombre ES | Elegible por | Efecto determinista |
|---|---|---|---|
| `tomar_aliento` | Tomar aliento (*Second Wind*) | `fighter` | 1/descanso corto o largo: recupera `1d10 + nivel` HP |
| `oleada_de_accion` | Oleada de acción (*Action Surge*) | `fighter` | 1/descanso largo: ataque con ventaja y `+1d8` daño extra |
| `estilo_defensa` | Estilo: Defensa | `fighter`, `cleric` | `+1` permanente a CA llevando armadura |
| `ataque_furtivo` | Ataque furtivo (*Sneak Attack*) | `rogue` | `+1d6` daño (`+2d6` nv. 6, `+3d6` nv. 9) con ventaja o arma sutil/a distancia |
| `accion_astuta` | Acción astuta (*Cunning Action*) | `rogue` | Ventaja en `sigilo`/`acrobacias` y retirada segura de `cuerpo_a_cuerpo` |
| `esquiva_asombrosa` | Esquiva asombrosa (*Uncanny Dodge*) | `rogue` | 1/combate: reduce a la mitad el daño de un impacto recibido |
| `canalizar_sanacion` | Canalizar sanación | `cleric` | 1/descanso corto o largo: cura `2d8 + mod_SAB` HP sin gastar hueco |
| `recuperacion_arcana` | Recuperación arcana | `wizard` | 1/descanso corto: recupera `max(1, nivel // 2)` huecos diarios |
| `duro_de_pelar` | Duro de pelar (*Tough*) | Cualquiera | `+2 HP max` por nivel (retroactivo y en cada subida) |
| `alerta` | Alerta (*Alert*) | Cualquiera | `+3` a iniciativa; inmune a sorpresa |

### 1.3 `H4` — Curva XP (niveles 1–10), huecos diarios y balance héroe solitario

| Nivel | XP acumulada | Bonif. comp. | Huecos diarios (`cleric`/`wizard`) | Nivel máx. conjuro | Hito de subida |
|---:|---:|---:|---:|---:|---|
| 1 | 0 | +2 | 3 | 1 | Inicio |
| 2 | 300 | +2 | 4 | 1 | +HP, +1 conjuro (lanzadores) |
| 3 | 750 | +2 | 6 | 2 | **Elige rasgo #1**, +1 conjuro |
| 4 | 1350 | +2 | 7 | 2 | `+1` atributo principal |
| 5 | 2100 | +3 | 9 | 3 | Cantrips escalan (`2dX`), +1 conjuro |
| 6 | 3000 | +3 | 10 | 3 | **Elige rasgo #2** |
| 7 | 4100 | +3 | 12 | 3 | +1 conjuro |
| 8 | 5400 | +3 | 13 | 3 | `+1` atributo principal |
| 9 | 7000 | +4 | 15 | 3 | **Elige rasgo #3** |
| 10 | 9000 | +4 | 16 | 3 | Tope de campaña |

**Reglas cerradas de progresión:**
- **Tope:** nivel `10`.
- **Cuándo se sube:** **exclusivamente entre aventuras** (prohibido si existe aventura en estado `"activa"`).
- **Límite por aventura:** máximo **+1 nivel** por cierre de aventura (la XP sobrante permanece en `ficha.xp`).
- **Ganancia de HP determinista:** `max(1, (dado_golpe // 2 + 1) + mod_CON)` (+2 adicionales por nivel si posee `duro_de_pelar`).
- **Descansos:**
  - Descanso largo (`hp_xp.aplicar_descanso(tipo="largo")`): restaura `hp_actual = hp_max`, limpia salvaciones de muerte/estabilizado y restaura `huecos_conjuro_actual = huecos_conjuro_max`.
  - Descanso corto (`hp_xp.aplicar_descanso(tipo="corto", usar_dado_golpe=False)`): preserva el comportamiento baseline por defecto (`usar_dado_golpe=False` para no romper R0-04); con `usar_dado_golpe=True` cura `max(1, 1d<dado_golpe> + mod_CON)`, y si el PJ tiene `recuperacion_arcana` restaura `min(huecos_max, huecos_actual + max(1, nivel // 2))`.

**Tiers de balance para héroe solitario:**

| Tier | Enemigos activos máx. (nv. 1–3 / 4–10) | Presupuesto HP total enemigo | Daño esperado enemigo/turno | XP sugerida |
|---|---|---|---|---|
| `facil` | 1 / 1–2 | `0.6–0.8 × hp_max_pj` | `≤ 25% hp_max_pj` | `~100 × nivel` |
| `moderado` | 1–2 / 2 | `1.0–1.3 × hp_max_pj` | `≤ 35% hp_max_pj` | `~150 × nivel` |
| `dificil` | 2 / 2–3 | `1.4–1.7 × hp_max_pj` | `≤ 45% hp_max_pj` | `~200 × nivel` |
| `jefe` | 1 jefe (+ 1 esbirro `≤50% HP`) | `1.8–2.2 × hp_max_pj` | `≤ 50% hp_max_pj` | `~300 × nivel` |

Compensación solitaria obligatoria: al menos 1 `pocion_de_curacion` (`2d4+2`) accesible en el primer tercio de cada aventura.

---

## 2. Invariantes no negociables durante las Oleadas 1–3

1. **R0-03 / R1-05 (Mutación validada y turno durable):** toda tool nueva mutante separa cálculo puro (`_calcular_*`) de APPLY, persiste solo vía `MutadorFicha` / `MutadorCombate` / `GestorTransiciones` y registra su `PlanificadorTool` en `src/dm_agent/herramientas/planificadores.py` (o en `TOOLS_LECTURA` de `planificadores_lectura.py` si es read-only).
2. **R0-04 (Suite monótona):** prohibido introducir `pytest.skip`, `xfail` o nuevos `# noqa` en `tests/`, ni tocar `[tool.pytest.ini_options]` ni las dependencias de `check:` en `Makefile`.
3. **Compatibilidad de `Ficha` (`version_schema = 1`):** todos los campos añadidos a `Ficha` y `ObjetoInventario` en `DM-03` son **aditivos con defaults seguros** para mantener 100 % compatibles las fixtures y tests R0–R3.
4. **R4-W0 (`src/dm_agent/compendio/`):** los datos nuevos de R4 viven como entidades por fichero en `compendio/srd/` con `manifest.json` (`HC-1`/`HC-7`/`HC-9`), manteniendo intacto el puente legacy de `compendio/srd_5.2.1/` de R3.

---

## 3. Contratos de interfaces por oleada

### 3.1 Oleada 1 — Motor de reglas R4 (`DM-01`–`DM-10`)

#### Esquemas aditivos (`DM-03` — `esquemas/ficha.py`, `esquemas/catalogo.py`, `compendio/`)
- **`ObjetoInventario` (campos aditivos opcionales):**
  - `categoria: Literal["arma", "armadura", "escudo", "consumible", "tesoro", "utilidad"] | None = None`
  - `dano: str | None = None` (p. ej. `"1d8"`)
  - `tipo_dano: str | None = None` (p. ej. `"cortante"`, `"perforante"`, `"contundente"`)
  - `propiedades: list[str] = Field(default_factory=list)` (p. ej. `["sutil", "a_distancia", "a_dos_manos"]`)
  - `ca_base: int | None = None`, `tope_destreza: int | None = None`, `bono_ca: int = 0`
  - `valor_oro: int = Field(ge=0, default=0)`
  - `catalogo_id: str | None = None` (p. ej. `"srd:objeto:espada_corta"` o slug bare legacy)
- **`Ficha` (campos aditivos opcionales, `version_schema = 1`):**
  - `oro: int = Field(ge=0, default=0)`
  - `competencias_habilidades: list[str] = Field(default_factory=list)`
  - `competencias_salvaciones: list[str] = Field(default_factory=list)`
  - `conjuros_conocidos: list[str] = Field(default_factory=list)`
  - `huecos_conjuro_max: int = Field(ge=0, default=0)`
  - `huecos_conjuro_actual: int = Field(ge=0, default=0)`
  - `rasgos: list[str] = Field(default_factory=list)`
  - `subida_nivel_pendiente: bool = False`
- **Modelos de catálogo (`esquemas/catalogo.py`) + registro en `compendio/familias.py`:**
  - `EntradaObjeto` (`kind="objeto"`, dir `"objetos"`): `id`, `nombre`, `categoria`, `descripcion`, `dano`, `tipo_dano`, `propiedades`, `ca_base`, `tope_destreza`, `bono_ca`, `curacion`, `valor_oro`.
  - `EntradaConjuro` (`kind="conjuro"`, dir `"conjuros"`): `id`, `nombre`, `nivel` (`0..3`), `coste_huecos` (`0..3`), `clases`, `tipo_resolucion`, `atributo_salvacion`, `mitad_en_exito`, `dano`, `dano_nv5`, `tipo_dano`, `curacion`, `condicion_aplicada`, `descripcion`.
  - `EntradaRasgo` (`kind="rasgo"`, dir `"rasgos"`): `id`, `nombre`, `clases_permitidas` (vacía = general), `frecuencia` (`pasivo | descanso_corto | descanso_largo | combate`), `descripcion`.
- **Ajuste fail-closed en `compendio/loader.py` (`DM-03`):**
  - `cargar_compendio` valida las familias declaradas en `manifiesto.schema_version` y rechaza (fail-closed) cualquier subdirectorio de familia registrada presente en disco que no esté declarado en `manifest.schema_version`. Así los manifiestos de R4-W0 (`{clase, especie, trasfondo}`) y el nuevo manifiesto `compendio/srd/manifest.json` (`{objeto, conjuro, rasgo}`) conviven sin romper tests previos.

#### Módulos puros en `src/dm_agent/reglas/` (sin E/S, sin LLM, sin mutación in-place)
- **`reglas/habilidades.py` (`DM-01`):**
  - `HABILIDADES_SRD: tuple[str, ...]` (las 18 canónicas ASCII sin tildes: `acrobacias`, `atletismo`, `c_arcano` / `conocimiento_arcano`, `engano`, `historia`, `interpretacion`, `intimidacion`, `investigacion`, `juego_de_manos`, `medicina`, `naturaleza`, `percepcion`, `perspicacia`, `persuasion`, `religion`, `sigilo`, `supervivencia`, `trato_con_animales`) + `HABILIDADES_FRECUENTES` (las 10 expuestas al jugador).
  - `HABILIDAD_A_ATRIBUTO: Mapping[str, str]`, `normalizar_habilidad(texto) -> str`, `inferir_habilidad(descripcion) -> str | None`, `modificador_atributo(valor: int) -> int`.
  - `ResultadoPrueba(dataclass)`: `tipo`, `clave`, `atributo`, `tiradas_d20`, `tirada_elegida`, `modificador_atributo`, `bonificador_competencia`, `modificador_situacional`, `total`, `cd`, `exito`, `critico`, `pifia`.
  - `resolver_prueba_habilidad(ficha, habilidad, cd, *, modo="normal", mod_situacional=0, semilla=None) -> ResultadoPrueba`
  - `resolver_salvacion(ficha, atributo, cd, *, modo="normal", mod_situacional=0, semilla=None) -> ResultadoPrueba`
- **`reglas/equipo.py` (`DM-04`):**
  - `CAPACIDAD_MAX_OBJETOS = 20`.
  - `FuenteAtaque(dataclass)`: `objeto_id`, `nombre`, `modificador_ataque`, `dano`, `tipo_dano`, `atributo_usado`, `competente`.
  - `resolver_fuente_ataque(ficha, arma_id: str | None = None, catalogo_objetos=None) -> FuenteAtaque` — deriva ataque, expresión de daño (`NdM+mod`) y `tipo_dano` desde el arma equipada o indicada (cierra `D-COMBATE-08`).
  - `calcular_ca_efectiva(ficha, catalogo_objetos=None) -> int` (incluye armadura equipada, escudo equipado y `estilo_defensa`).
  - `calcular_compra(ficha, objeto, cantidad=1) -> tuple[Ficha, int]` y `calcular_venta(ficha, objeto_id, cantidad=1, ratio=0.5) -> tuple[Ficha, int]`.
- **`reglas/conjuros.py` (`DM-05`):**
  - `HUECOS_DIARIOS_POR_NIVEL: Mapping[int, int]` y `NIVEL_MAX_CONJURO_POR_NIVEL: Mapping[int, int]` (tabla `H4`).
  - `atributo_lanzamiento(clase_id: str | None) -> str | None`, `calcular_cd_conjuro(ficha) -> int`, `calcular_bono_ataque_conjuro(ficha) -> int`.
  - `validar_lanzamiento(ficha, conjuro: EntradaConjuro) -> tuple[bool, str]` (verifica clase/conocido, nivel requerido y huecos disponibles).
  - `expresion_dano_conjuro(conjuro, nivel_pj) -> str | None` (aplica escalado de cantrip en nv. 5+).
  - `restaurar_huecos_descanso(ficha, tipo: Literal["corto", "largo"]) -> Ficha`.
- **`reglas/progresion.py` (`DM-06`):**
  - `TABLA_XP: Mapping[int, int]`, `BONO_COMPETENCIA_POR_NIVEL: Mapping[int, int]`.
  - `PlanSubidaNivel(dataclass)`: `nivel_actual`, `nivel_objetivo`, `hp_ganados`, `nuevo_hp_max`, `nueva_competencia`, `nuevos_huecos_max`, `requiere_elegir_rasgo`, `rasgos_candidatos`, `requiere_elegir_conjuro`, `conjuros_candidatos`.
  - `puede_subir_nivel(ficha, *, aventura_activa: bool) -> tuple[bool, str]` (siempre `False` si `aventura_activa=True` o `nivel >= 10`).
  - `calcular_plan_subida(ficha, *, dado_golpe, catalogo_rasgos, catalogo_conjuros) -> PlanSubidaNivel`.
  - `aplicar_subida_nivel(ficha, plan, *, rasgo_elegido=None, conjuro_elegido=None) -> Ficha`.
  - `evaluar_balance_encuentro(nivel_pj, hp_max_pj, enemigos) -> dict[str, Any]` (verifica tiers `H4` y límite de enemigos activos).

#### Tools R4 (`DM-07`, `DM-08`, `DM-09`, cableadas en `DM-10`)
- `herramientas/reglas.py`: `reglas.prueba_habilidad`, `reglas.salvacion_atributo`, `reglas.prueba_generica` (`exploracion.tirada_habilidad` delega en `reglas/habilidades.py`).
- `herramientas/equipo.py` + `herramientas/combate.py`: `equipo.comprar`, `equipo.vender`, `equipo.otorgar_oro`, `equipo.usar_consumible`; `combate.atacar_enemigo` acepta `arma_id` opcional o deduce arma equipada vía `reglas/equipo.py` cuando `dano`/`modificador_ataque` no se pasan explícitamente (preserva 100 % compatibilidad legacy).
- `herramientas/conjuros.py` + `herramientas/progresion.py` + `herramientas/hp_xp.py`: `conjuros.listar`, `conjuros.lanzar`, `progresion.estado`, `progresion.subir_nivel`, descanso largo restaura huecos y `personaje/markdown.py` proyecta oro, huecos y rasgos.

---

### 3.2 Oleada 2 — Streaming SSE tool-safe, contexto cache-friendly y endpoint OpenCode Go (`DM-11`–`DM-14`)

#### Contexto cache-friendly (`DM-12` — `src/dm_agent/nucleo/contexto_prompt.py`)
```python
@dataclass(frozen=True)
class PlanContextoSystem:
    prefijo_estable: str        # 1) system_prompt estático + 2) skills internas activas ordenadas
    bloque_memoria: str         # 3) memoria reciente compacta
    bloque_guion: str           # 4) capítulo/escena filtrada (anti-spoiler R2)
    bloque_operativo: str       # 5) combate/ficha/escena operativa actual
    prefix_hash: str            # sha256(prefijo_estable)[:16] para telemetría R9

    def render_system(self) -> str: ...
```
Garantiza el invariante F6.5.1 (**un único mensaje `system` al inicio**) con orden determinista para maximizar prefix-cache KV en backends locales.

#### Perfil opcional OpenCode Go para pruebas (`DM-12B`)
Configuración exacta tomada de `RAG-Lab` (solo lectura, sin secretos en repo):
- **Endpoint en `config/modelos.json`:** `opencode_go`
  - `base_url`: `"https://opencode.ai/zen/go/v1"`
  - `tipo`: `"openai-compatible"`
  - `backend`: `"opencode-go"`
  - `api_key_env`: `"OPENCODE_API_KEY"`
  - `desactivado`: `true` *(mantiene `config/proyecto.json` con `permitir_cloud: false` y `perfil_por_defecto: "rapido"` 100 % local-first; `make check-config` sigue verde sin relajar la política local)*.
- **Perfil en `config/perfiles.json`:** `opencode_deepseek_flash`
  - `endpoint`: `"opencode_go"`
  - `modelo`: `"deepseek-v4.1-flash"`
  - `max_tokens`: `2048`, `temperatura`: `0.7`, `top_p`: `0.9`
  - `uso`: `"perfil opcional de pruebas/desarrollo vía OpenCode Go (no gate v1)"`
- **Resolución segura de `api_key_env`:** helper en `src/dm_agent/config/entorno.py` (o módulo dedicado) que lee primero `os.environ[api_key_env]` y como fallback parsea `.env` en la raíz del repo (ya ignorado por `.gitignore`), **sin** sobrescribir `os.environ`, **sin** loguear ni incluir el valor en excepciones. Si el perfil elegido explícitamente apunta a `opencode_go` sin `OPENCODE_API_KEY`, lanza `ErrorConfiguracionLLM` indicando el nombre de la variable ausente.

#### Streaming SSE y barrera mecánica (`DM-11`, `DM-13`, `DM-14`)
- **`src/dm_agent/llm/streaming.py` (`DM-11`):**
  - Unión de eventos tipados (`EventoStreamLLM`):
    - `ChunkTexto(delta: str)`
    - `FragmentoToolCall(index: int, id: str | None, nombre_api: str | None, argumentos_delta: str)`
    - `ToolCallCompleta(tool_call: ToolCall)`
    - `FinRespuesta(respuesta: RespuestaLLM)`
  - `AcumuladorStreamLLM.alimentar_linea(linea: str) -> list[EventoStreamLLM]` y `finalizar() -> FinRespuesta`: reconstruye `tool_calls` fragmentados por `index`, tolera líneas vacías / comentarios SSE `: ...` / `[DONE]`, y valida JSON **solo al cierre** (un fragmento parcial nunca produce `ToolCallCompleta`).
- **`ClienteLLM.chat_stream(...) -> Iterator[EventoStreamLLM]` (`DM-13`):** usa `self._http_client.stream("POST", ...)` con `"stream": True` sin cambiar la firma de `ClienteLLM.chat(..., stream=False) -> RespuestaLLM`.
- **Barrera mecánica en `AgenteDM.responder_stream(entrada_usuario, *, on_chunk)` (`DM-13`):**
  - En iteraciones con `tools` activas donde el modelo aún no ha cerrado la fase mecánica, los `ChunkTexto` se acumulan en buffer (no se imprimen) hasta confirmar `finish_reason != "tool_calls"` y ausencia de pseudo-calls (`_contiene_tool_call_simulada`).
  - Cuando el turno entra en narración final segura (tras ejecutar tools o sin intención mecánica), cada `ChunkTexto` se entrega en tiempo real a `on_chunk(delta)`.
  - `SesionInteractiva` (`DM-14`) expone `--stream` / `--no-stream` manteniendo compatibilidad total con `TurnoDurable`.

---

### 3.3 Oleada 3 — Vertical Slice jugable `R4.5` (`DM-15`–`DM-18`)

- **Aventura fixture (`DM-15` — `compendio/aventuras/la_cripta_del_vigia.json`):**
  - 100 % contenido propio + criaturas/equipo SRD 5.2.1 CC-BY-4.0, validada con `GuionAventura` + `validar_guion` (R2).
  - **3 escenas (20–30 min):**
    1. `atrio_en_ruinas`: exploración/social con PNJ `npj:bren`, iluminación `tenue`, puerta cerrada `acc:puerta_cripta` (`requisito: obj:llave_bronce`), **sin ventanas** (verifica rechazo mecánico sin pérdida de turno).
    2. `sala_del_osario`: encuentro balanceado `H4` (`moderado`, 1–2 enemigos SRD compatibles con `EnemigoCombate`), tesoro real (`obj:pocion_curacion`, arma/oro) añadible al inventario.
    3. `camara_del_relicario`: descanso seguro (`hp_xp.aplicar_descanso`), cierre de aventura y `300 XP` (habilita subida nv. 1→2 al cerrar).
- **IA enemiga pura (`DM-16` — `src/dm_agent/reglas/ia_enemiga.py`):**
  - `DecisionEnemigo(dataclass)`: `enemigo_id`, `accion` (`"atacar" | "acercarse" | "retirarse"`), `objetivo_id`, `modificador_ataque`, `dano`, `tipo_dano`, `motivo`.
  - `elegir_accion_enemigo(combate: CombateNarrativo, ficha: Ficha, enemigo: EnemigoCombate) -> DecisionEnemigo`.
- **Thin runtime autónomo (`DM-17` — `src/dm_agent/nucleo/runtime_escena.py`, `src/dm_agent/nucleo/runtime_combate.py`):**
  - `validar_accion_en_escena(escena, ficha, intencion) -> ResultadoValidacionAccion`: rechaza imposibilidades físicas/mecánicas (ventana inexistente, puerta cerrada sin llave, conjuro sin huecos) con `ok=False`, `motivo` y `consumir_turno=False`.
  - `RuntimeCombate`: tira iniciativa automática al iniciar el encuentro, ejecuta en cadena los turnos de todos los enemigos activos vía `elegir_accion_enemigo` → `combate.atacar_personaje` → `combate.avanzar_turno`, pausa en el turno del jugador, conserva el turno ante acción inválida y cierra el combate otorgando XP/tesoro al caer el último enemigo.
  - Entrada CLI jugable (`dm-agent --aventura la_cripta_del_vigia --stream`) con reanudación por checkpoint `M`, sin `/tool` ni confirmaciones administrativas.
- **Playtest humano (`DM-18`):** partida real de 20–30 min con streaming (local o validando también con `--perfil opencode_deepseek_flash`) y acta en `docs/seguimiento/` antes de trocear `R5–R10`.
