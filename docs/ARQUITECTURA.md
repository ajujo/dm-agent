# Arquitectura de `dm-agent`

> **Autoridad de producto, en orden:** [`VISION.md`](./VISION.md), ADRs
> [`D-VISION-*`](./decisiones/README.md) y [`GLOSARIO.md`](./GLOSARIO.md).
>
> Este documento distingue explícitamente **estado real** y **arquitectura
> objetivo**. Una pieza descrita como objetivo no se considera implementada.

## 1. Frase guía

> **El jugador juega; el DM dirige. El LLM narra y orquesta. Las tools y la
> lógica determinista resuelven las reglas siempre que exista soporte. La
> escena y el estado persistido son la verdad.**

## 2. Principios vigentes

1. **Local-first.** La experiencia v1 completa debe funcionar con modelos
   locales; cloud/Codex es opcional y nunca gate de release.
2. **Autonomía del DM.** El jugador decide qué hace/dice su personaje; no
   administra tools, IDs, turnos enemigos ni estado mecánico.
3. **Mecánica fuera del LLM.** Dados, HP, XP, inventario, reglas, combate,
   hechizos y progresión usan tools/lógica determinista cuando tienen soporte.
4. **Estado crítico por tools.** Ninguna ruta no-tool modifica HP, XP,
   inventario, oro, equipo, condiciones, campaña, aventura o combate.
5. **Escena como verdad.** Puertas, ventanas, salidas, cerraduras, objetos y
   visibilidad viven en estado estructurado; la narración debe reflejarlo.
6. **Acción inválida no penalizante.** Una imposibilidad mecánica se rechaza y
   repregunta sin consumir turno; una decisión de rol nunca se bloquea por
   salirse del guión.
7. **Guión vivo y progressive disclosure.** El DM consume solo la sección
   permitida; adapta desvíos y registra arcos futuros.
8. **Persistencia y auditoría.** Estado versionado, guardado atómico, eventos
   append-only y checkpoints recuperables.
9. **Memoria tipada y compacta.** Memoria reciente inyectada; biblia de campaña
   bajo demanda; entidades estructuradas.
10. **Skills internas.** Son procedimientos del agente, no comandos que el
    jugador deba administrar.
11. **Contenido privado aislado.** Settings oficiales solo desde material
    privado aportado por el usuario; nunca se distribuyen en el repo.
12. **YAGNI.** Sin grid, economía de acciones completa, RAG vectorial, PDF o
    TUI pesada en el camino crítico v1.

## 3. Estado real actual

### Implementado

```text
CLI / REPL
  └── AgenteDM (loop LLM ↔ tools)
        ├── Cliente OpenAI-compatible síncrono
        ├── Registro de 56 tools
        ├── Selector contextual determinista de tools
        ├── Contexto operativo + memoria (un único system)
        ├── Estado JSON + eventos JSONL
        ├── Ficha / HP-XP / inventario / condiciones / dados
        ├── Memoria narrativa / resúmenes / cierre / entidades
        ├── Combate narrativo / iniciativa / ataques / reacciones propuestas
        ├── Caída / salvaciones de muerte / consecuencias / descanso
        └── Exploración / seis habilidades / ocho escenas hardcodeadas
```

### Parcial o ausente

| Área | Estado actual |
|---|---|
| Campaña/aventura | `Campaña` existe desde R1-01 como contenedor versionado (`meta.json`, identidad + `version_schema`, mutación solo por `GestorTransiciones.guardar_campaña`); `Aventura` existe desde R1-02 con su ciclo cerrado de 6 estados (11 aristas, `archivada` terminal) persistido en `aventuras/<aid>/meta.json` (ADR-0009) y su biblioteca tools (R1-03); desde R1-04 hay **selector persistente de campaña**: `--campaña <id>` resuelve por precedencia explícita (`--campaña` > selección persistida en `storage/seleccion_campana.json` > `campaña_activa` legacy) y persiste la elección; `campaña_activa` queda como **fallback legacy de transición** con aviso por stderr (retirada: R1-06). Hasta R1-06 las campañas reales sin `meta.json` son legacy y `--campaña` las rechaza |
| Autosave | Desde R1-05, el turno productivo se cierra con una **unidad durable `U`** y un **manifiesto `M`** coherentes (C2-LITE): `BEGIN → … → COMMIT` con publicación atómica `APPLIED`+frontera, recovery y aborto limpio (ver §11.3) |
| Escena | `EstadoPartida.escena_actual` es texto; ocho escenas están en código |
| Personaje | Ficha mínima; sin generador |
| Reglas | `reglas/` es stub; seis habilidades; sin motor genérico |
| Objetos | Inventario simple; sin propiedades de arma/armadura/oro |
| Hechizos | No implementados |
| Progresión | XP se puede otorgar manualmente; sin curva/subida |
| Combate autónomo | Sin IA enemiga; turnos/reacciones/cierre semimanuales |
| Memoria | Narrativa + entidades básicas; sin biblia/facciones/relaciones ricas |
| Scripts | No hay contrato ni autoría de aventuras |
| Anti-spoiler | No hay filtro de script; `rag/` es stub |
| Skills | Cargador mínimo + una skill de ejemplo; sin router/runtime completo |
| Streaming | `stream=True` lanza `NotImplementedError` |
| Endpoints | Config genérica; sin certificación por backend ni Codex |
| Tipos | Deuda mypy pendiente al inicio de R0 |

## 4. Arquitectura objetivo v1

```text
┌────────────────────────────────────────────────────────────────────┐
│ Interfaz: CLI → Rich ligera                                        │
│ lenguaje natural · estado compacto · streaming final seguro        │
├────────────────────────────────────────────────────────────────────┤
│ Orquestación autónoma                                              │
│ AgentLoop · RuntimeEscena · RuntimeCombate · Skills internas        │
│ valida → llama tool → persiste → narra → repregunta si procede     │
├────────────────────────────────────────────────────────────────────┤
│ Contexto                                                           │
│ prefijo estable · memoria reciente · campaña · capítulo/escena      │
│ progressive disclosure · contexto operativo                        │
├───────────────────────┬────────────────────────────────────────────┤
│ Tools deterministas   │ Autoría de aventura                        │
│ reglas, personaje,    │ pipeline multietapa · validadores          │
│ escena, combate,      │ timeline · reparación · render Markdown    │
│ equipo, hechizos, XP  │                                            │
├───────────────────────┴────────────────────────────────────────────┤
│ Dominio persistente                                                │
│ Campaña → Aventuras → Capítulos → Escenas                          │
│ Ficha · combate · entidades · frentes · memoria · manifiesto M        │
├────────────────────────────────────────────────────────────────────┤
│ Cliente OpenAI-compatible                                          │
│ local: vLLM / llama.cpp / LM Studio / MLX                          │
│ opcional: Open WebUI / Codex-cloud                                 │
└────────────────────────────────────────────────────────────────────┘
```

## 5. Modelo de dominio objetivo

### Campaña

Contenedor persistente de:

- personaje(s) y personaje activo;
- mundo/configuración privada;
- aventura activa y biblioteca;
- PNJ, facciones, lugares, pistas, objetivos y frentes;
- progreso/XP;
- memoria reciente y biblia de campaña;
- manifiesto/checkpoint actual (`M` = `estado_partida.json`, R1-05).

### Aventura

Episodio versionado con ciclo:

```text
borrador → generada → activa ↔ pausada → completada → archivada
```

Contiene metadatos, guión, timeline y referencias. Al terminar deja cambios en
la campaña y su script se archiva.

### Guión de aventura

Artefacto grande y detallado, estilo aventura de papel:

- gancho y sinopsis;
- capítulos/escenas;
- localizaciones y affordances físicas;
- NPC, encuentros, enemigos y tesoro;
- timeline y evolución;
- finales posibles;
- ganchos/frentes futuros.

**Decisión pendiente H1:** fuente canónica. Recomendación: modelo estructurado
versionado como verdad mecánica y `.md` como representación legible/editable
según reglas explícitas.

### Escena actual

Estado autoritativo mínimo:

```text
id, capítulo, descripción_base, iluminación
entradas/salidas/ventanas/puertas/cerraduras
objetos presentes, requisitos, visibles, ocultos
PNJ presentes, encuentro, pistas, efectos de entrada
```

La descripción al jugador se deriva de este estado. Si no hay ventana, el DM no
puede inventarla ni permitir usarla. Lo oculto solo se revela mediante transición
o tool válida.

### Personaje simplificado

Conserva ficha/HP/CA/atributos y añade:

- 18 habilidades y competencias;
- salvaciones por atributo;
- equipo con fuente mecánica;
- oro/capacidad abstracta;
- hechizos/huecos simples/cantrip;
- rasgos simplificados;
- progreso hasta aproximadamente nivel 10.

## 6. Límites LLM / lógica determinista

| Responsabilidad | LLM | Tool/lógica |
|---|---:|---:|
| Narrar ambiente/resultado | Sí | Aporta hechos estructurados |
| Elegir tono/palabras | Sí | No |
| Inferir intención del jugador | Propone | Valida |
| Elegir habilidad/acción candidata | Propone | Valida |
| Tirar dados, calcular impacto/daño | No | Sí |
| Cambiar HP/XP/oro/inventario | No | Sí |
| Validar llave, ventana, alcance, recurso | No | Sí |
| Elegir acción enemiga | Orquesta según política | Política/estado valida y ejecuta |
| Generar guión | Sí, multietapa | Schema/validadores deciden validez |
| Revelar contenido futuro | No | Filtro lo impide |
| Aplicar muerte irreversible | No libremente | Solo regla cerrada + tool/evento |

Cuando no exista una mecánica específica, el runtime debe preferir una **prueba
genérica determinista** antes que inventar un resultado numérico en prosa.

## 7. Pipelines

### 7.1 Autoría de aventura

```text
campaña + personaje + género + frentes + material privado permitido
   ↓
premisa/ganchos
   ↓
outline
   ↓
timeline y evolución
   ↓
capítulos/escenas
   ↓
NPC/encuentros/tesoro/finales
   ↓
validadores deterministas
   ↓
revisión/reparación con perfil grande
   ↓
render .md + versión estructurada + entrada en biblioteca
```

El pipeline es reanudable por etapas y puede tardar lo necesario; debe mostrar
progreso y no reiniciar todo tras un fallo.

### 7.2 Turno fuera de combate

```text
entrada natural
   ↓
inferir intención (LLM/router interno)
   ↓
comprobar viabilidad contra escena/ficha/reglas
   ├── imposible → explicar + pedir otra acción (sin penalización)
   └── posible
          ↓
      ejecutar tool determinista
          ↓
      persistir estado + evento + checkpoint
          ↓
      narrar solo hechos resultantes
```

Desviarse del guión no es imposibilidad: el DM guía, adapta y registra un frente
o una regeneración pendiente.

### 7.3 Turno de combate

```text
inicio → iniciativa automática y visible
   ↓
participante actual
   ├── enemigo → política de acción → tools → narración → avanzar
   └── jugador → pedir acción
                    ├── inválida → explicar y repreguntar mismo turno
                    └── válida → tools → narración → avanzar
   ↓
todos derrotados/retirada → cerrar → XP/tesoro/consecuencia
```

La economía de acciones es simplificada; no se introduce grid ni movimiento
medido.

### 7.4 Cierre de aventura

```text
cierre mecánico idempotente
   ↓
XP + tesoro + consecuencias
   ↓
subida entre aventuras si corresponde
   ↓
memoria reciente + biblia + entidades/frentes
   ↓
archivar script
   ↓
proponer siguiente aventura usando frentes relevantes
```

## 8. Contexto, streaming y prefix-cache

Antes del runtime autónomo debe existir un contrato estable:

```text
SYSTEM (uno solo)
  1. reglas/invariantes estáticas          ← prefijo estable
  2. skills internas activas (compactas)
  3. memoria reciente/campaña relevante    ← dinámico
  4. capítulo/escena permitidos            ← dinámico y filtrado
  5. contexto operativo                    ← dinámico
HISTORIAL
ENTRADA ACTUAL
```

El orden y formato del prefijo deben cambiar lo mínimo para favorecer
prefix-cache. Las métricas/optimización se hacen en R9, pero el contrato se fija
en R4.6.

### Streaming tool-safe

El stream interno distingue eventos tipados:

- texto provisional seguro;
- fragmento de tool call;
- tool call completa;
- resultado de tool;
- narración final.

Nunca se ejecutan argumentos parciales ni se muestra una afirmación mecánica
antes del resultado determinista. El efecto "typing" se aplica a narración
segura/final, no a resultados especulados.

## 9. Tools

Se preserva el contrato `Herramienta`/`ResultadoHerramienta`. La ampliación v1 se
organiza por dominio:

| Toolset | Estado | Objetivo v1 |
|---|---|---|
| `dados`, `ficha`, `hp_xp`, `condiciones` | Implementado | Integrar reglas ampliadas |
| `inventario` | Básico | Equipo, oro, comercio, tesoro |
| `combate` | Semiautónomo | Runtime autónomo y fuentes mecánicas |
| `exploracion` | Seis habilidades | Prueba genérica + 18 habilidades |
| `escena` | Ocho fixtures | Estado/script autoritativo |
| `entidad` | Básico | Facciones/relaciones/frentes |
| `narrativa`, `resumen`, `sesion` | Implementado | Memoria dual y cierre aventura |
| `campaña`, `aventura` | Implementado (R1-01–R1-03: contenedor, ciclo, biblioteca tools) | Checkpoints |
| `personaje` | Implementado (R3 W4–W7) | Creación/subida |
| `reglas`, `equipo`, `conjuros` | Ausente | Núcleo simplificado determinista |

## 10. Skills internas

El `CargadorSkills` se conserva. Las skills se incorporan junto a la capacidad
que gobiernan:

- crear personaje (R3);
- dirigir exploración/social e improvisar (R6);
- dirigir combate (R7);
- mantener continuidad (R8);
- crear aventura (R5).

No se construye una fase separada para "todas las skills" ni se exige que el
jugador las invoque. El router/fallback LLM solo crece si los tests y playtests
demuestran necesidad.

## 11. Persistencia objetivo

```text
storage/
└── campañas/<campaña_id>/
    ├── meta.json                # Campaña (R1-01): identidad + version_schema
    ├── estado_partida.json      # M: manifiesto/checkpoint R1-05 (NK1.1)
    ├── turno_pendiente.json     # U: unidad de atomicidad abierta (NK1.4; máx. 1 por campaña)
    ├── fichas/<personaje_id>.json          # Ficha canónica (R3)
    ├── fichas_md/<personaje_id>.md         # proyección Markdown derivada (R3 W8)
    ├── aventuras/
    │   └── <aventura_id>/
    │       ├── meta.json
    │       ├── guion.md
    │       ├── guion_estructurado.json   # sujeto a H1
    │       └── versiones/
    ├── escena_actual.json
    ├── combates/
    ├── entidades/
    ├── transicion_pendiente.json      # solo mientras hay una mutación en curso
    ├── memoria_reciente.md
    ├── biblia_campaña.md
    ├── bitacora.md
    └── eventos.jsonl
```

Los nombres exactos pueden ajustarse en los specs de cada fase; los invariantes
son separación campaña/aventura, versionado, atomicidad, backup y eventos
append-only.

### 11.1 Mutación validada (R0-03, ADR-0006)

Ninguna herramienta escribe estado por su cuenta. Todas pasan por
`GestorTransiciones` (`estado/transicion.py`), que aplica un **intention-log**
con un único pendiente por campaña:

```text
0. asegurar libre (si hay pendiente → reparar; ilegible → parar)
1. validar el candidato (round-trip sobre el texto que se va a escribir)
2. escribir transicion_pendiente.json  (O_EXCL: nunca se sobrescribe uno vivo)
3. escribir el estado objetivo          (mismo primitivo atómico del dueño)
4. referencia activo.json               (marcar / limpiar condicionado)
5. append de los 1–2 eventos            (flush+fsync, dedupe por `id`)
6. unlink del pendiente
```

El pendiente guarda la **huella** (`sha256`) del texto esperado: si al reabrir el
fichero no coincide, la transición nunca llegó a escribirse y se descarta sin
producir un evento fantasma. El evento se recupera exactamente una vez
(`contiene_id`), y el replay de la referencia es condicionado.

Propiedades que sostienen el resto del sistema:

- **Un solo escritor por fichero.** `GestorEstado`, `GestorCombateNarrativo` y
  `GestorEntidadesNarrativas` publican un `escribir_*_por_texto`; quien valida,
  huella y escribe usan el mismo texto o la reparación descartaría transiciones
  sanas.
- **La selección de método es una tabla, no `getattr`.**
  `estado/entidades.py` declara lectores/escritores y comprueba en runtime la
  clave y el subtipo contra el fichero de destino.
- **El escritor puro no emite evento.** La obligación de evento es de la tool que
  muta, no del `guardar_ficha` que montan los fixtures de test.
- **Auditoría estática.** `tests/test_auditoria_rutas_mutacion.py` (reglas R1–R7)
  falla si una tool vuelve a escribir estado, apendar un evento o elegir un método
  por nombre dinámico.
- **Límite:** excepciones entre pasos y `SIGKILL`; la pérdida de alimentación no
  está cubierta (no hay `fsync` de directorio).

### 11.2 Contrato de regresión del baseline (R0-04, ADR-0007)

La suite es **mono-tona**: cualquier cambio a los tests es neutro (verde) o
aborta (rojo); no existe "degradado en silencio".

```text
descubrimiento.py  AST → universo de defs/helpers/fixtures/hooks (derivado, sin listas)
linea_base.jsonl   append-only; una entrada por def con métricas AST
diferencial.py     clasifica: nuevo/sin_cambio/cambiado_no_debil (verde) vs
                   debilitado/ausente/retirada_reintroducida (rojo)
supresion.py       I-3: auditoría de supresión por AST (4 familias, 0 en tests/**)
reglas.py          I-8: registro estructural de reglas (dataclass, K3 por fields())
paridad.py         I-1: candado AST vs pytest --collect-only (aborta discrepancia)
check_linea_base.py verificador no-pytest (condiciones 1–5 + I-3 + silencio +
                   sombra), cableado en `make check`
```

Reglas: universos siempre derivados (AST/glob/extracción); Zona A (`tests/**`,
`scripts/_regreso/**`) con cero `# noqa` auditado contra el **árbol real**
(`_condicion_silencio`); Zona B con inventario congelado y cada directiva
justificada por re-diagnóstico de Ruff (`--ignore-noqa`) o AST (F401).
Borrar una def exige `retirar_prueba.py` (registra en `retiradas.jsonl`); el
crecimiento del árbol es libre. No hay ninguna aserción de número total de tests
(errata R0-04-E1). I-3: ninguna construcción de supresión en `tests/**`
(skip/xfail/exit/abort/warnings/subproceso) — auditada por AST, cableada en el
verificador. I-8: ninguna regla decorativa — cada regla tiene negro y blanco
obligatorios, conjunto derivado por `dataclasses.fields`. La condición 5 deriva
los módulos de guarda por **cierre de imports AST** (borrar cualquiera → rojo);
`_condicion_sombra` rechaza `tests/**` que tapen un paquete (`tests/dm_agent.py`).
addopts no permite `--co`/`--collect-only` (desactivan la ejecución) y exige
`--strict-markers` y `filterwarnings=["error"]`. El valor de `testpaths` debe
cubrir `tests` (no basta que la clave exista: reducirlo a un subdirectorio
excluiría las guardas pytest-side). Ninguna variable de exclusión
(`collect_ignore`/`collect_ignore_glob`/`pytest_plugins`) puede aparecer en un
conftest de `tests/**`. El suelo `n_comprobaciones ≥ 1` aplica a defs nuevas y
registradas (incluso con base 0). Límite H.3: la eliminación total
del verificador no es detectable sin CI.

### 11.3 Manifiesto `M`, coordinador de unidad `U` y checkpoint coherente (R1-05)

R1-05 introduce el **checkpoint coherente global** que R0-03 no cubría. No hay un segundo
checkpoint en disco: **`M` (`estado_partida.json`) es el único manifiesto** (kernel K0.4). El
listado aspiracional anterior que mencionaba `checkpoint.json` queda **revocado**.

Tres capas de estado **disjuntas** (kernel K0.5):

| capa | artefacto | qué representa | quién lo escribe |
|---|---|---|---|
| manifiesto / checkpoint `M` | `estado_partida.json` | último punto jugable confirmado (punteros, fronteras, identidades). No modela el mundo | sólo el COMMIT, vía `turno.confirmar` (tool `INTERNAL`) → conmutador |
| coordinador de unidad `U` | `turno_pendiente.json` | la unidad de atomicidad/autosave abierta: identidad, prueba del predecesor, operaciones, suboperaciones, fronteras y (en `CLASE-B`) el bloque de preparación. Máx. 1 por campaña | el coordinador, por las primitivas durables de `estado/io.py` |
| pendiente de dominio `P` | `transicion_pendiente.json` | una transición de bajo nivel de R0-03 a medio cerrar | `GestorTransiciones` (R0-03, protocolo intacto) |

Ciclo normativo: `FASE 0` (read-only) → `BEGIN` → productores `S`/`N`/`E`/`CREATE` con `INTENT`
antes del efecto físico → `APPLIED` **junto con** la frontera avanzada en **una** escritura atómica
(R1-05-K0.6/N38) → `PREPARE` → `COMMIT` → `unlink U` último. La recuperación es el punto de entrada
único de arranque y trabaja **antes** de aceptar trabajo nuevo.

**Mapa SPEC → código (kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md`):**

| cláusula | módulo | wave |
|---|---|---|
| NK1.1 `M` v2 + gate de versión | `src/dm_agent/esquemas/estado.py` | W1a |
| NK1.2-1.11 `U`/efectos/pruebas/batches/testigo | `src/dm_agent/esquemas/unidad.py` | W1a/W1b |
| NK14 primitivas durables (`crear_pending_durable_exclusivo`, `actualizar_pending_atomico_durable`, `eliminar_pending_durable`, `fsync_dir`, `longitud_fisica`) | `src/dm_agent/estado/io.py` | W1a/W2a |
| NK11.4 validación estricta; NK8.5 testigo; NK12.3 clasificación de storage | `src/dm_agent/estado/validacion_estricta.py`, `testigo.py`, `clasificacion_storage.py` | W2b |
| NK12 `validar_U`; NK5.1 clasificadores; NK11.4-bis `atribuir_tail`; NK7.4 fronteras; NK1.3 r.1-bis ancla | `src/dm_agent/estado/validador_u.py`, `clasificadores.py`, `atribucion.py`, `fronteras.py`, `ancla_commit.py` | W3 |
| NK4 productores; NK6 recovery; NK7.3 `PUBLICAR_EFECTO_APLICADO`; NK8 ciclo; NK13 aborto limpio | `src/dm_agent/estado/coordinador.py`, `aborto.py` | W4 |
| NK9 PREPARE/COMMIT; NK10 reconciliación; NK11.8 `turno.confirmar` | `src/dm_agent/estado/coordinador.py`, `reconciliacion.py`, `src/dm_agent/herramientas/turno.py` | W5 |
| NK4.7 tool planning (`tool_batches`/`tool_plans`) | `src/dm_agent/estado/coordinador.py`, `planificacion.py` | W7 |
| NK11.1 FASE 0; NK11.5 validador de argumentos; NK11.6 binding | `src/dm_agent/herramientas/validacion_schema.py`, `registro.py`, `src/dm_agent/nucleo/binding_campana.py` | W8a/W8b |
| NK8.4 main loop (NORMAL/TOOL/CONTROL_*) | `src/dm_agent/nucleo/bucle.py`, `agente.py` | W9 |
| NK8.4bis proyección `bitacora.md` | `src/dm_agent/memoria/bitacora_proyeccion.py` | W10 |
| NK11.2-bis precedencia de arranque; NK11.3 bootstrap | `src/dm_agent/nucleo/arranque.py`, `bucle.py` | W11 |
| NK4.8 guard del camino directo | `tests/test_auditoria_rutas_mutacion.py` + `bucle.py` | W12 |
| NK14.1 migrador v1→v2 (**sólo forma**) | `scripts/migraciones/001_estado_partida_v1_a_v2.py` | W1a |
| NK15 conformidad A1-A63 | `tests/test_conformance_r1_05.py` | W14 |

La frontera con R1-06 (migración de `storage/` real, retirada de `Sesion.ultima`/`campaña_activa`
legacy, repair histórico) se mantiene: R1-05 **detecta, preserva y falla cerrado**, nunca migra
productivamente.

### 11.4 Ficha y proyección Markdown (R3 W3–W8)

La **autoridad** es `Ficha` v1 en `campañas/<c>/fichas/<personaje_id>.json` (IDs canónicos
`clase_id`/`especie_id`/`trasfondo_id`, `historia`, `procedencia`; sin `competencias`).
`campañas/<c>/fichas_md/<personaje_id>.md` es una **proyección derivada**, persistida,
determinista y regenerable; **no** es fuente de verdad y nunca se lee para construir una
`Ficha` ni para decidir el personaje activo.

Propietarios de la proyección (tres seams complementarios, una sola autoridad):

| Seam | Owner | Cuándo |
|---|---|---|
| A directo/no durable | `AdaptadorTransicion.guardar_ficha` → `_proyectar_ficha_md` | tools mutadoras directas |
| B arranque/reinicio | `arranque.reparar_proyeccion` → `reparar_proyecciones_ficha` | escalón 8 tras R0-03/recuperación |
| C turno durable | `TurnoDurable._commit` → `_proyectar_ficha_live` | APPLY de dominio durable + recovery R0-03 en vivo |

`AdaptadorTransicion.guardar_ficha` **no** es universal: el APPLY durable de una transición de
dominio (`coordinador._ejecutar_transicion_dominio` → `GestorTransiciones.guardar_ficha`) no pasa
por él, y por eso existe el seam C. La autoridad activa sigue siendo
`M.personaje_activo_id` (COMMIT/coordinador R1-05); la proyección no influye en la mecánica ni
en la selección.

## 12. Memoria y continuidad

- **Memoria reciente:** resumen/bitácora compactos; se inyecta.
- **Biblia de campaña:** mundo, NPC, facciones, lugares y hechos duraderos; se
  consulta bajo demanda, nunca se inyecta entera.
- **Entidades:** estado estructurado actual.
- **Eventos:** auditoría inmutable.
- **Frentes:** hilos que alimentan próximas aventuras.

No se introduce memoria vectorial en v1. FTS solo se añade si la biblia demuestra
necesitarlo.

## 13. Endpoints y local-first

El protocolo base sigue siendo OpenAI-compatible sobre `httpx`.

**Locales prioritarios:** vLLM, llama.cpp, LM Studio y MLX. Open WebUI es gateway
opcional. Las diferencias reales se gestionan mediante contrato común,
capabilities/quirks y smoke tests, no mediante adaptadores separados sin
necesidad.

**Codex/cloud:** opcional; requiere decisión H7 y nunca es gate de v1. La ruta
completa de instalación→aventura debe funcionar íntegramente con modelos
locales.

Los objetivos `<10 s`, ideal `<5 s`, excelente `<3 s` son objetivos UX medidos,
no requisitos universales.

## 14. Contenido privado, licencia y anti-spoiler

- `compendio/`: solo SRD/contenido permitido, con licencia.
- `compendio_privado/`: settings oficiales aportados por el usuario,
  gitignored, no redistribuidos.
- Tests y ejemplos usan contenido propio/SRD, nunca lore oficial privado.
- Logs no incluyen textos completos del material privado.
- Anti-spoiler v1 protege el **script propio**: el jugador solo recibe secciones
  descubiertas/permitidas.
- Importación PDF/MD y RAG vectorial quedan fuera del camino crítico v1.

## 15. Recuperación y observabilidad

- Validación previa de tool y errores tipados.
- Reintentos limitados, deduplicación y protección anti-loop.
- Checkpoint coherente por turno.
- Backup antes de migración/restauración.
- Eventos append-only.
- Fallback seguro ante LLM/endpoint.
- Debug y `/tool` como emergencia, nunca como flujo requerido.
- Métricas de latencia/prefill/cache solo cuando el backend las expone, sin
  convertir objetivos UX en gates universales.

## 16. Vertical slices y gates de producto

### R4.5 — Slice temprano

Fixture manual de 20–30 minutos: 2–3 escenas, exploración/social, combate,
objeto/tesoro, descanso y checkpoint/reanudación. Debe demostrar "yo solo juego,
el DM dirige" antes de autoría generativa.

### R10 — Slice de release

Aventura real de ~2,5 h, generación/selección, combate autónomo, pausa/reanudación,
cierre, progresión y siguiente aventura, usando solo modelos locales.

## 17. Fuera de alcance v1

PDF/RAG vectorial, grid, economía de acciones completa, peso granular, críticos
avanzados, TUI pesada, web, voz, imágenes, multijugador, otros sistemas,
subagentes de DM y Codex como requisito.

Roadmap y dependencias: [`PLAN_FASES.md`](./PLAN_FASES.md). Issues verificables:
[`BACKLOG.md`](./BACKLOG.md).
