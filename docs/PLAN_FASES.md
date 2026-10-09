# Plan de implementación por fases

> **Autoridad de producto, en orden:** [`VISION.md`](./VISION.md),
> [`decisiones/D-VISION-*`](./decisiones/README.md) y
> [`GLOSARIO.md`](./GLOSARIO.md).
>
> Política: ninguna fase se cierra sin tests verdes y documentación
> actualizada. El LLM narra y orquesta; las reglas y resultados mecánicos se
> resuelven mediante tools/lógica determinista siempre que exista soporte.

## Convenciones

- **[AUTO]**: apta principalmente para automatización y tests deterministas.
- **[HUM]**: requiere decisión o validación humana.
- **[RIESGO]**: riesgo técnico, narrativo, legal o de persistencia elevado.
- Las fases históricas conservan su numeración original. Las fases futuras usan
  `R*` para evitar colisiones con las antiguas F5/F6.

### Gate común de cierre

Toda fase futura debe cumplir:

1. `pytest` completo verde en el entorno conda `rpg`.
2. `ruff check .` verde. Antes de cerrar R0, no aumentar la deuda conocida de
   formato; desde R0, `ruff format --check .` también verde.
3. `mypy src/dm_agent` verde desde R0; antes de R0, no aumentar deuda.
4. Tests aislados con `tmp_path`; nunca tocar una campaña real.
5. Migración versionada y backup si cambia persistencia.
6. Documentación de API/patrón actualizada.
7. Ningún secreto ni contenido protegido en repo, logs o fixtures.
8. Para comportamiento LLM: mocks automatizados + prueba manual contra endpoint real.

---

# Baseline histórico implementado

## F0–F2 — Análisis, esqueleto y CLI mínimo (HECHO)

Se conserva: análisis de proyectos de referencia; paquete instalable; configs;
registro de tools; motor de dados; cliente OpenAI-compatible síncrono; agent loop;
REPL y persistencia JSONL de sesión.

**Pendiente heredado absorbido por el roadmap:** streaming pasa a R4.6/R9.

## F3 — Estado y tools deterministas (HECHO, con deuda)

Se conserva:

- `Ficha`, `EstadoPartida`, `Evento` versionados.
- `GestorEstado` JSON con escritura atómica y snapshots opcionales.
- Tools de ficha, HP/XP, inventario simple y condiciones.
- Eventos JSONL y bus runtime canónico.

**Deuda heredada:** F3-05/F3-06 (vía única de mutación y validador central)
suben a R0 antes de ampliar estado. **Cerrada en R0.3** con el intention-log de
`estado/transicion.py` y la tabla estática de `estado/entidades.py`; ver
[ADR-0006](decisiones/0006-mutacion-validada-evento-coherente.md).

## F4 — Memoria narrativa y entidades (HECHO)

Se conserva:

- Bitácora JSONL/Markdown, resúmenes y contexto compacto.
- Cierre/preparación de sesión y fallbacks.
- Entidades `PNJ`, `Lugar`, `Pista`, `Objetivo`, `FrenteAbierto`.
- Prueba integrada de continuidad.

**Ampliaciones futuras:** campaña-contenedor, biblia de campaña, facciones,
relaciones y continuidad multiaventura (R1/R8).

## F5 — Combate, caída, descanso, exploración y escenas (HECHO como baseline)

Se conserva:

- Combate narrativo, iniciativa, turnos, ataques contra CA,
  ventaja/desventaja y modificadores.
- Acciones y propuestas de reacción existentes como compatibilidad histórica.
- Salvaciones de muerte, estabilización y consecuencias de caída.
- Curación, descanso y consumibles.
- Exploración y tiradas de seis habilidades.
- `escena.transicionar` y sus ocho escenas como fixture/regresión.

**Cambio de rumbo aprobado:** el flujo futuro será autónomo; las escenas
hardcodeadas no crecerán como contenido de producto, las reacciones no exigirán
administración del jugador y una acción mecánicamente imposible se rechazará sin
consumir su turno. Ver D-VISION-01/03/04.

## F6.1–F6.5 — Robustez observada en modelos reales (HECHO como baseline)

Se conserva:

- Detección de pseudo-tool-calls, reintentos limitados y respuestas seguras.
- Filtrado contextual de tools.
- Deduplicación de llamadas.
- Contexto operativo y mensaje `system` único.
- `/tool`, `/estado`, `/ficha`, `/combate`, `/turno`, `/reacciones` como
  diagnóstico/emergencia.

Estas subfases dejan de confundirse con la antigua "Fase 6 — creación de
mundo". Sus capacidades forman parte del baseline, no del futuro roadmap.

---

# Roadmap revisado

## D0 — Reconciliación documental (HECHO, 2026-09-08)

**Objetivo.** Alinear documentos autoritativos con la visión validada sin borrar
el historial.

### Subfases

- **D0.1 [AUTO]** Reescribir este plan distinguiendo histórico, baseline y futuro.
- **D0.2 [AUTO]** Reestructurar `BACKLOG.md` en issues pequeños y dependientes.
- **D0.3 [AUTO]** Actualizar `ARQUITECTURA.md` con autonomía, script y escena verdad.
- **D0.4 [RIESGO]** Marcar decisiones anteriores como supersedidas/parciales sin
  reescribir el hecho histórico.

**Definition of Done.** Ningún documento autoritativo contradice `VISION.md`;
los estados `implementado`, `vigente`, `supersedido` y `futuro` se distinguen;
se mantiene el gate común.

## R0 — Baseline fiable e invariantes de estado

**Dependencias:** D0.
**Valor:** no ampliar persistencia sobre una base incoherente.

### Subfases

- **R0.1 [AUTO]** Corregir instalación editable para que apunte al repo actual.
- **R0.2 [AUTO]** Resolver la deuda actual de mypy y normalizar el baseline de
  `ruff format` sin cambios funcionales.
- **R0.3 [AUTO][RIESGO]** Completar F3-05/F3-06: mutación validada única,
  coherencia estado+evento y recuperación ante fallo intermedio. **HECHO**
  (2026-09-10): `GestorTransiciones` con `transicion_pendiente.json`
  (`O_EXCL`, huella `sha256`, dedupe por `id`), reparación en el arranque de la
  sesión y auditoría AST R1–R7 de las rutas de mutación.
- **R0.4 [AUTO]** Congelar la **suite de regresión del baseline como contrato**:
  debe permanecer verde y no debilitarse sin justificación explícita; no se
  congela un número literal de tests.
- **R0.5 [AUTO]** Mantener comandos manuales como diagnóstico, no como UX normal.

**Definition of Done.** `pip install -e .[dev]` y `pytest` funcionan sin
`PYTHONPATH`; Ruff y mypy verdes; ninguna mutación crítica fuera de tools; fallos
inyectados no dejan estado/eventos incoherentes; la regresión baseline permanece
cubierta.

## R1 — Campaña, aventura, biblioteca y checkpoints

**Dependencias:** R0.
**Valor:** crear el contenedor persistente de toda la experiencia.

### Subfases

- **R1.1 [AUTO]** Esquema versionado `Campaña` (personaje, mundo, aventura activa,
  entidades, frentes y progreso).
  - **Desviación declarada (R1-01, entregado 2026-09-12):** se entregan
    **identidad + versionado** (`id`, `nombre`, `creado_en`, `version_schema`) y no
    el resto de la lista. Cada dato omitido tiene ya dueño (`fichas/`,
    `entidades/`, `combates/`, `estado_partida.json`, `narrativa/`) o no existe
    todavía (`Aventura` es R1.2/R1.3, checkpoint es R1.5, selector es R1.4); un
    campo sin escritor y sin lector sería la creación parcial que la fase combate
    (`AGENTS.md §15`). El mutador es solo `GestorTransiciones.guardar_campaña`.
    Justificación campo por campo en
    [`esquemas/campaña.md`](esquemas/campaña.md); decisión en
    [`decisiones/0008-campana-contenedor.md`](decisiones/0008-campana-contenedor.md).
- **R1.2 [AUTO] ✅** Metadatos/ciclo de vida de `Aventura` (R1-02): esquema
  versionado de 6 campos con el gate en el modelo, ciclo cerrado de 11 aristas
  legales de 36 pares (`archivada` terminal), persistencia en
  `aventuras/<aid>/meta.json` con un solo escritor y lectura con dos salidas
  (ADR-0009). **No** entra: la biblioteca/tools `aventura.*` (R1.3), el selector
  (R1.4), checkpoint (R1.5) ni migración de storage (R1.6).
- **R1.3 [AUTO] ✅** Biblioteca: crear, listar, seleccionar, pausar y archivar
  (R1-03, entregado 2026-09-15): cinco tools `aventura.*` en
  `herramientas/aventura.py`, cableadas por turno vía `TOOLS_AVENTURA`, conmutador
  sin camino directo (T-A-3/T-A-4), guarda G-M y convención del evento cerrada en
  dos tipos con `datos` exacto (ADR-0009 D-9).
  - **Desviación declarada (R1-03, entregado 2026-09-15):** la operación de
    reparación/retiro de una meta ilegible (R-9) **no** entra: R1-03 añade
    consumidores, no productores (I-A-8), y salir del bloqueo por meta ilegible
    sigue siendo `rm` manual con backup previo (`AGENTS.md §16`) hasta el
    checkpoint de R1.5. Cerrado en ADR-0009 D-5; lectura verificada en
    `.scratch/r1-03/wave-7/c5-c13-diff.txt`.
- **R1.4 [AUTO]** Selector persistente de campaña; retirar `campaña_activa`
  hardcodeada como mecanismo principal.
- **R1.5 [AUTO][RIESGO]** Checkpoint coherente de turno, escena, mecánica,
  capítulo y sesión; autosave continuo.
- **R1.6 [AUTO][RIESGO]** Recuperación tras cierre abrupto y migración del
  storage existente con backup.

**Definition of Done.** Se puede crear/elegir campaña y aventura, interrumpir
tras cualquier turno y continuar en el mismo estado; las campañas previas migran
sin pérdida.

## R2 — Contrato del script y modelo autoritativo de escena

**Dependencias:** R1. Puede avanzar en paralelo con R3.
**Valor:** sustituir contenido hardcodeado por el fundamento del mundo jugable.

### Gate humano previo

- **R2.0 / H1 [HUM]** Antes de diseñar esquemas, cerrar la fuente canónica:
  recomendación, modelo estructurado versionado + `.md` renderizado y legible.

### Subfases

- **R2.1 [AUTO]** Esquemas versionados para guión, capítulos, escenas, timeline,
  encuentros, NPC, tesoro y finales, conforme a H1.
- **R2.2 [AUTO]** `EscenaActual`: puertas, ventanas, salidas, cerraduras,
  requisitos, objetos, iluminación, visible/oculto y conexiones.
- **R2.3 [AUTO]** Loader y render Markdown conforme a H1.
- **R2.4 [AUTO][RIESGO]** Carga por capítulo y progressive disclosure.
- **R2.5 [AUTO]** Validadores de referencias, alcance, timeline, conexiones y
  requisitos imposibles.
- **R2.6 [AUTO]** Migrar las ocho escenas actuales a fixture/regresión.

**Definition of Done.** Una aventura fixture se carga, valida y renderiza;
solo el capítulo/escena permitidos llegan al contexto; llave/ventana inexistente
falla determinísticamente; filtro anti-spoiler cubierto al 100 %.

## R3 — Generador de personajes asistido

**Dependencias:** R1. Puede avanzar en paralelo con R2.
**Valor:** completar la sesión 0 del walkthrough.

### Subfases

- **R3.1 [HUM][RIESGO] ✅** Catálogos SRD-lite de razas, clases y trasfondos.
- **R3.2 [AUTO] ✅** Flujo rápido asistido: propuestas, explicación, confirmación y
  equipo inicial; objetivo medido de **5–10 minutos**.
- **R3.3 [AUTO] ✅** Flujo completo opcional; la guía sugiere, no limita.
- **R3.4 [AUTO] ✅** Ficha + trasfondo Markdown.
- **R3.5 [AUTO] ✅** Asociación del personaje a campaña.
- **R3.6 [AUTO] ✅** Casos integrados marcial, lanzador y creación completa.

**Estado:** CERRADA (R3 W0–W9, 2026-10-06). El catálogo distribuido es el H2 congelado
(4 clases + 4 especies + 4 trasfondos; solo SRD 5.2.1/CC-BY-4.0). Conformance final en
`tests/test_conformance_r3.py`; invariantes R3-A1…A6, gaps G1–G14 y frontera R3/R4
verificados. `Ficha` no introduce `competencias` (R4-01) ni conjuros (R4-07).

**Definition of Done.** El flujo rápido produce una ficha válida y documentada
en pocos pasos; el completo permanece disponible; no se incluye material no-SRD.

## R4 — Motor de reglas simplificadas

**Dependencias:** R2 y R3.
**Valor:** resolver mecánica mediante tools sin convertir el producto en D&D
Advanced.

### R4.1 — Habilidades y salvaciones

- **[AUTO]** Generalizar a 18 habilidades SRD y salvaciones por atributo.
- **[AUTO]** Tool genérica de prueba para exploración, social y situaciones no
  cubiertas; el LLM infiere intención, la tool valida y tira.

### R4.2 — Equipo, objetos y economía

- **[AUTO]** Armas con daño/tipo/alcance narrativo; armadura como fuente de CA.
- **[AUTO]** Capacidad abstracta, oro, compra/venta y tesoro automático.
- **[AUTO]** Resolver D-COMBATE-08: daño desde fuente mecánica.

### R4.3 — Hechizos

- **[HUM][RIESGO]** Catálogo inicial de 12–20 hechizos SRD simplificados.
- **[AUTO]** Al menos un cantrip ofensivo, huecos diarios simples y tools de
  ataque, salvación, curación y efecto narrativo.

### R4.4 — Progresión

- **[HUM]** Curva XP, generosidad de recursos y árbol inicial de ~10 rasgos.
- **[AUTO]** Tope ~10, máximo un nivel por aventura y subida semi-automática
  solo entre aventuras.

**Definition of Done.** Personajes marcial y lanzador resuelven habilidades,
salvaciones, equipo, hechizos y descanso mediante tools; el daño no depende del
texto libre del LLM; una subida puede calcularse pero no aplicarse durante una
aventura.

## R4.5 — Vertical slice jugable temprano con fixture manual

**Dependencias:** R1–R4.
**Valor:** validar pronto la promesa "yo solo juego, el DM dirige" antes de
invertir en generación de aventuras.

### Alcance obligatorio

- **[HUM]** Aventura fixture escrita a mano, con contenido propio/SRD.
- Duración objetivo de prueba: **20–30 minutos**.
- **2–3 escenas** descritas desde el modelo autoritativo.
- Al menos una interacción de **exploración/social**.
- **Un combate** completo usando el baseline mecánico.
- **Un objeto o tesoro** adquirido y persistido.
- **Un descanso**.
- **Checkpoint, cierre abrupto simulado y reanudación**.
- Flujo natural sin `/tool` ni edición manual de estado.
- **Thin runtime autónomo mínimo** para encadenar intención, validación, tools,
  turno enemigo y narración; R6/R7 lo generalizan y endurecen.

**Perfil:** [AUTO] implementación/tests integrados; [HUM][RIESGO] playtest real.

**Definition of Done.** Una persona completa el flujo usando únicamente lenguaje
natural y decisiones de rol; el DM describe, valida, ejecuta tools y narra; no se
pierde una acción inválida ni progreso; un playtest documenta fricciones antes de
R5.

## R4.6 — Contratos de contexto estable y streaming tool-safe

**Dependencias:** R4.5. Debe cerrar antes de R6.
**Valor:** evitar que el runtime se diseñe de forma incompatible con prefix-cache
o streaming de tool calls.

### Subfases

- **R4.6.1 [AUTO]** Contrato de contexto cache-friendly: prefijo estable,
  bloques dinámicos ordenados y versionados, un solo `system`.
- **R4.6.2 [AUTO][RIESGO]** Contrato de eventos de streaming que soporte texto,
  fragmentos de argumentos, `tool_call` completo, resultado y narración final.
- **R4.6.3 [AUTO][RIESGO]** Regla: no emitir al jugador una afirmación mecánica
  antes de completar y ejecutar la tool correspondiente.
- **R4.6.4 [AUTO]** Tests con chunks SSE fragmentados y tool calls parciales,
  independientes del backend.
- **R4.6.5 [AUTO]** Interfaces para que R9 implemente UX, métricas y optimización
  sin rediseñar el agent loop.

**Definition of Done.** Los contratos están tipados y testeados; el ensamblado de
contexto conserva un prefijo estable; un tool call fragmentado puede reconstruirse
sin ejecutar argumentos parciales ni filtrar una narración mecánica prematura.
No exige todavía optimización ni certificación real por backend.

## R5 — Autoría autónoma de aventuras

**Dependencias:** R2–R4.6.
**Valor:** generar el artefacto central de producto.

### Subfases

- **R5.1 [HUM][RIESGO]** Acceso controlado a `compendio_privado/`: solo material
  aportado por el usuario; nunca git/logs/fixtures; aviso "solo con libros".
- **R5.2 [AUTO]** Selección de género o modo automático.
- **R5.3 [AUTO][RIESGO]** Pipeline reanudable: premisa → outline → timeline →
  capítulos/escenas → NPC/encuentros/tesoro → finales → auditoría → `.md`.
- **R5.4 [AUTO]** Validación de referencias, alcance, timeline y balance básico.
- **R5.5 [HUM][RIESGO]** Revisión/reparación con perfil grande y rúbrica humana.
- **R5.6 [AUTO]** Versionado, biblioteca y progreso visible; sin límite duro de
  tiempo de generación.

**Definition of Done.** Se genera y archiva una aventura completa, detallada y
válida para personaje/campaña; contiene timeline/evolución; no tiene referencias
colgantes ni escenas inaccesibles; una generación fallida se reanuda desde su
última etapa válida.

## R6 — Runtime autónomo de exploración y social

**Dependencias:** R2, R4, R4.6; puede usar fixtures mientras avanza R5, pero la
integración final requiere R5.
**Valor:** el usuario realmente solo juega.

### Subfases

- **R6.1 [AUTO]** Consumir solo capítulo/escena actuales.
- **R6.2 [AUTO][RIESGO]** Describir fielmente `EscenaActual`.
- **R6.3 [AUTO][RIESGO]** Pipeline intención → viabilidad → tool → estado → narración.
- **R6.4 [AUTO]** Acción imposible: `ok=False`, explicación y nueva petición sin
  perder turno/oportunidad.
- **R6.5 [AUTO]** PNJ, diálogo, pistas, objetivos y facciones persistentes.
- **R6.6 [RIESGO]** Improvisación persistente y descarrilamiento: guiar sin
  bloquear, registrar frente o programar regeneración entre sesiones.
- **R6.7 [AUTO]** Skills internas de exploración, social, improvisación y continuidad.

**Definition of Done.** Secuencia de 30–45 minutos con fixture y aventura
generada, sin comandos administrativos; cero incoherencias físicas en escenarios
de prueba; acciones imposibles se repreguntan; rol libre no se bloquea; no se
filtra futuro.

## R7 — Combate autónomo para héroe solitario

**Dependencias:** R4 y R6.
**Valor:** completar el núcleo jugable de D&D simplificado.

### Subfases

- **R7.1 [AUTO][RIESGO]** Política de acción enemiga (objetivo, ataque,
  capacidad simple, retirada).
- **R7.2 [AUTO][RIESGO]** Orquestador: iniciativa visible, enemigos automáticos,
  pausa solo en turno del jugador y cierre coherente.
- **R7.3 [AUTO]** Acción inválida del jugador no consume turno.
- **R7.4 [AUTO]** Reacciones internas/automáticas; no confirmación administrativa.
- **R7.5 [AUTO]** Integración de armas, armadura, hechizos, condiciones,
  curación y consumibles.
- **R7.6 [HUM][RIESGO]** Balance para héroe solitario y playtests.
- **R7.7 [RIESGO]** Refuerzos/retiradas dentro de límites del script.
- **R7.8 [AUTO]** Skill interna `dirigir-combate`.

**Definition of Done.** Combate completo sin `/tool` ni confirmaciones mecánicas;
el jugador solo declara su acción; todo resultado mecánico procede de tools;
tests con semillas + prueba manual contra modelos reales.

## R8 — Cierre de aventura, memoria, progresión y muerte

**Dependencias:** R5–R7.
**Valor:** convertir sesiones en una campaña persistente.

### Subfases

- **R8.1 [AUTO]** XP, tesoro y consecuencias automáticas al terminar.
- **R8.2 [AUTO][HUM]** Subida semi-automática entre aventuras.
- **R8.3 [AUTO]** Archivar script consumido.
- **R8.4 [AUTO]** Memoria reciente y biblia de campaña separadas.
- **R8.5 [AUTO]** Relaciones, facciones, localizaciones y frentes.
- **R8.6 [AUTO]** Frentes como entrada a propuestas futuras.
- **R8.7 [HUM][RIESGO]** Muerte posible, rara, advertida y significativa. La
  probabilidad/trigger exactos deben decidirse antes de implementar muerte irreversible.
- **R8.8 [AUTO][RIESGO]** Simulación de continuidad durante tres aventuras.

**Definition of Done.** Cerrar una aventura actualiza campaña, memorias,
entidades, XP y biblioteca; la siguiente parte de esos hechos; tres aventuras
preservan información importante sin inyectar toda la biblia; la muerte no se
implementa sin decisión humana cerrada.

## R9 — UX, optimización, endpoints y rendimiento

**Dependencias:** R4.6 y flujo R5–R8.
**Valor:** experiencia cómoda sobre varios runtimes locales.

### Subfases

- **R9.1 [AUTO][RIESGO]** Implementar streaming SSE sobre el contrato R4.6.
- **R9.2 [AUTO]** Efecto "typing" y presentación segura de tools/resultados.
- **R9.3 [AUTO][RIESGO]** Optimización de contexto y métricas de
  prefill/prefix-cache cuando el backend las exponga.
- **R9.4 [AUTO][HUM]** Health checks y matriz: vLLM, llama.cpp, LM Studio, MLX;
  Open WebUI opcional.
- **R9.5 [AUTO]** Selector de perfil en runtime.
- **R9.6 [AUTO]** Panel Rich/TUI ligera; Textual solo si hay evidencia.
- **R9.7 [AUTO][RIESGO]** Recuperación de timeout, respuesta vacía y tool call inválida.
- **R9.8 [HUM]** Codex/cloud es endpoint opcional: se define e integra después,
  pero **nunca es gate de v1**.

**Definition of Done.** Tool-calling correcto con streaming; configuración local
completa jugable; endpoints locales prioritarios con smoke test real o
incompatibilidad documentada; informe de latencia/cache. `<10 s`, ideal `<5 s`,
excelente `<3 s` son objetivos UX medidos, no requisitos universales. Codex no
bloquea el cierre.

## R10 — Hardening y release v1

**Dependencias:** R0–R8 y gates P0 locales de R9. R9.6 (TUI ligera) y R9.8
(Codex/cloud) no bloquean R10.
**Objetivo:** demostrar el producto completo íntegramente con modelos locales.

### Subfases

- **R10.1 [HUM][RIESGO]** Aventura real de ~2,5 h.
- **R10.2 [AUTO]** Parada/reanudación a media aventura.
- **R10.3 [AUTO][RIESGO]** Corrupción y recuperación.
- **R10.4 [AUTO][RIESGO]** Suite anti-spoiler P0.
- **R10.5 [AUTO][HUM]** Tool-calling en runtimes locales prioritarios.
- **R10.6 [AUTO][RIESGO]** Auditoría de logs, secretos y contenido privado.
- **R10.7 [AUTO]** Cobertura, migraciones y documentación final.
- **R10.8 [HUM]** Primera instalación y primera sesión desde cero.

**Definition of Done.** Desde instalación limpia, usando solo modelos locales,
se crea personaje, se genera/elige aventura, se juega, combate, pausa/reanuda,
cierra, progresa si corresponde e inicia otra aventura sin administrar tools ni
corregir estado a mano.

---

# Trabajo degradado o fuera de v1

- Conversión/importación PDF/MD: opcional/futuro.
- Índice vectorial (FAISS/Chroma/`sqlite-vec`): fuera de v1; solo con evidencia.
- Crear mundo completo: opcional tras campaña/aventura; homebrew primero.
- FTS: solo si la biblia demuestra necesitarlo.
- TUI Textual rica: solo si Rich no basta.
- Críticos avanzados, economía de acciones completa, grid, peso granular.
- Web, voz, imágenes, multijugador, otros sistemas y subagentes de DM.
- Codex/cloud: opcional; nunca gate de v1 local.

# Orden y checkpoints de valor

```text
D0 → R0 → R1 → (R2 || R3) → R4 → R4.5 → R4.6 → R5 → R6 → R7 → R8 → R9 → R10
```

R6 puede construirse con fixtures mientras R5 genera contenido; no se cierra
hasta probar una aventura generada.

| Checkpoint | Valor validado |
|---|---|
| R1 | Campañas y aventuras seleccionables/reanudables |
| R3 | Creación de personaje rápida y completa |
| R4 | Núcleo mecánico simplificado mediante tools |
| R4.5 | Primer "yo solo juego, el DM dirige" de 20–30 min |
| R5 | Aventura extensa generada y validada |
| R6 | Exploración/social autónomos |
| R7 | Sesión jugable con combate autónomo |
| R8 | Campaña multiaventura persistente |
| R10 | Producto v1 local completo |

# Decisiones humanas abiertas

| ID provisional | Decisión | Gate |
|---|---|---|
| H1 | Fuente canónica del script y edición del `.md` | R2 |
| H2 | Razas, clases y trasfondos SRD-lite iniciales | R3 |
| H3 | Lista exacta de hechizos y rasgos | R4 |
| H4 | Curva XP, huecos y dificultad de héroe solitario | R4/R7 |
| H5 | Formatos privados y visibilidad/edición del script DM-only | R5 |
| H6 | Trigger/probabilidad de muerte irreversible | R8 |
| H7 | Semántica de Codex/cloud | R9 opcional |
| H8 | Métricas de cache realmente disponibles por backend | R9 |
