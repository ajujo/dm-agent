# Dossier Técnico del Proyecto — `dm-agent`

> Auditoría en modo solo lectura sobre `main` (`d65cf85`, 2026-12-02).  
> Suite verificada: `/Users/ajujo/miniconda3/envs/rpg/bin/pytest -q` → **4104 passed in 306.57s (0:05:06)**.

---

## 1. Rescate de la visión original

### Qué es y cómo se juega
Según [`docs/VISION.md`](docs/VISION.md) y `D-VISION-01..09`, `dm-agent` es un **Dungeon Master local-first, autónomo y persistente** para jugar campañas de **D&D 5e simplificado ("tipo Basic") en solitario** y en teatro de la mente (sin grid). Su promesa central es *"tú juegas, el agente dirige"*:

1. **Sesión 0 corta (5–10 min):** creación asistida (o completa) de personaje SRD-lite persistido en campaña.
2. **Aventura como guión:** el jugador elige una aventura o el DM genera un script detallado (capítulos, localizaciones, encuentros, timeline, finales), consumido por secciones (*progressive disclosure*, anti-spoiler).
3. **Juego en lenguaje natural:** el DM describe la escena completa como **verdad de validación** ("si no hay ventana, no puedes salir por ella"). Las imposibilidades mecánicas se rechazan y repreguntan sin consumir turno; los desvíos de rol se adaptan y generan frentes futuros.
4. **Combate autónomo:** el motor gestiona iniciativa, turnos y enemigos; el jugador solo declara su acción sin administrar `/tool`, IDs ni reacciones.
5. **Continuidad:** autosave continuo, memoria reciente compacta inyectada + biblia de campaña bajo demanda, progresión entre aventuras (tope ~nivel 10) y muerte rara, advertida y narrativamente significativa.

### Estado de la documentación

| Categoría | Documentos | Situación |
|---|---|---|
| **Vigentes / Autoritativos** | `docs/VISION.md`, `docs/decisiones/D-VISION-01..09`, `docs/decisiones/0006..0009, 0019, 0020`, `docs/PLAN_FASES.md`, `docs/BACKLOG.md`, `docs/ARQUITECTURA.md`, `AGENTS.md`, `compendio/LICENSE`, `compendio/ATTRIBUTION.md` | Definen el producto actual, invariantes, roadmap `R0–R10` y arquitectura `H-COMPENDIO`. |
| **Históricos / Supersedidos** | `docs/decisiones/0017`, `0018`, `D-COMBATE-06/07/09` (`docs/DECISIONES_ABIERTAS.md`), `docs/PRUEBA_MANUAL_F2.md`, `F4.md`, `F5_COMBATE.md`, `docs/seguimiento/2026-06-20-handoff-f0-f6.1.md` | Reflejan el baseline `F0–F6.5`; la confirmación manual por turno fue supersedida por autonomía (`D-VISION-01/04`). |
| **Obsoletos / Ruido temporal** | `.scratch/` (732 archivos untracked), `context.md`, `review-spec.md`, `review-standards.md`, `gauntlet-overrides.md`, `scripts/_regreso/diferencial.py.bak-unicode`, `.claude/`, `.qwen/` | Artefactos efímeros de recon, simulaciones y revisiones pasadas; no forman parte de la documentación de producto. |

---

## 2. Estado real de la arquitectura y del código

### Mapa de módulos bajo `src/dm_agent/` (~41 595 líneas, 123+ archivos)

| Paquete | Responsabilidad real verificada |
|---|---|
| `cli.py`, `__main__.py` | Entrypoint `dm-agent` (`--perfil`, `--nueva`/`--continuar`, `--campaña`, `--debug`) y subcomando `migrar-storage`. |
| `nucleo/` | `agente.py` (loop LLM↔tools, detección de pseudo-tool-calls, dedupe, `system` único), `bucle.py` (`SesionInteractiva`, `repl`, `/tool`, atajos), `turno_durable.py` (unidad `U`), `mutaciones.py`, `eventos.py`, `seleccion_tools.py`, `contexto_operativo.py`, `disclosure.py`, `binding_campana.py`, `arranque.py`. |
| `estado/` | Persistencia atómica JSON (`gestor.py`, `io.py`), máquina transaccional `GestorTransiciones` (`transicion.py`, `commit.py`, `aborto.py`, `reconciliacion.py`, `testigo.py`), `combate.py`, `entidades.py`, `eventos.py`, `seleccion.py`, `resolucion_campana.py`, `migracion*.py`, `adopcion_legacy.py`, `coherencia_capitulo.py`, `validador_u.py`. |
| `esquemas/` | Modelos Pydantic v2 versionados: `campana.py`, `aventura.py`, `ficha.py`, `personaje.py`, `catalogo.py`, `combate.py`, `estado.py`, `evento.py`, `guion.py`, `guion_validacion.py`, `narrativa.py`, `entidades.py`, `seleccion_campana.py`, `unidad.py`, `migracion.py`. |
| `herramientas/` | `registro.py` (mapeo interno↔API ASCII) y ~56+ tools: `dados`, `ficha`, `hp_xp`, `inventario`, `condiciones`, `narrativa`, `resumen`, `sesion`, `entidades`, `combate`, `exploracion`, `escena`, `aventura`, `personaje`, `consecuencia`, `turno`, `planificadores*`. |
| `memoria/` | Bitácora (`narrativa.py`), resúmenes LLM (`resumen.py`), cierre (`cierre_sesion.py`), entidades (`entidades.py`), `bitacora_proyeccion.py`, `contexto.py`, `contexto_guion.py`. |
| `personaje/` | Catálogo SRD-lite, servicio de creación rápida/completa, identidad canónica y proyección Markdown (`catalogo.py`, `creacion.py`, `identidad.py`, `markdown.py`). |
| `llm/` | `cliente.py` (`httpx` síncrono OpenAI-compatible; `stream=True` lanza `NotImplementedError`). |
| `persistencia/`, `render/`, `skills/`, `config/`, `prompts/` | `Sesion` JSONL, `guion_md.py`, `CargadorSkills` mínimo (1 skill de ejemplo), validación de `config/*.json` y prompts MD. |
| `reglas/`, `rag/`, `narrativa/` | **Stubs vacíos** (1 línea docstring en `__init__.py`). |

### Hitos cerrados en `main` y cómo encajan
- **Baseline F0–F6.5 + R0:** REPL + 56 tools + `GestorTransiciones` (R0-03) + auditoría AST `R1–R8`/`G-*` + línea base regresiva (`scripts/check_linea_base.py`, R0-04).
- **R1 (R1-01…R1-06):** contenedor `Campaña` (`meta.json`), ciclo `Aventura` (6 estados, 11 aristas), biblioteca `aventura.*`, selector persistente (`storage/seleccion_campana.json`), turno durable `U` + manifiesto `M` (C2-LITE) y migrador `dm-agent migrar-storage`.
- **R2 (W0–W7):** esquema estructurado de guion/escena, loader/validador, render `.md` derivado, *progressive disclosure* por capítulo/escena y migración de las 8 escenas fixture.
- **R3 (W0–W9):** catálogo H2 congelado en `compendio/srd_5.2.1/` (4 clases, 4 especies, 4 trasfondos CC-BY-4.0), creación de personaje integrada con `M.personaje_activo_id` y proyección Markdown.
- **H-COMPENDIO (`d65cf85`):** solo diseño arquitectónico (`ADR-0020`, HC-1…HC-12) para compendio extensible por capas/namespaces; sin código en `main`.

### Inspección de `r4-w0-compendium-foundation`
`git log --stat main..r4-w0-compendium-foundation` muestra **6 commits** (`76f661d`..`b0e7033`):
- Implementa el paquete `src/dm_agent/compendio/` (`identidad.py`, `referencias.py`, `familias.py`, `manifiesto.py`, `indice.py`, `visibilidad.py`, `loader.py`, `legacy.py`, `errores.py`, `__init__.py`), tests `tests/test_compendio_*.py` y 34 fixtures bajo `tests/fixtures/compendio/`.
- **Qué le falta para cerrar R4-W0:** el último commit (`b0e7033`) es un `wip: guarda estado actual de R4-W0-E antes de consolidar worktrees`. En `.scratch/r4-w0/VERIFICACION-SOL-R4-W0-E.md` la wave recibió veredicto **ROJO** (fixtures estáticos ausentes y defecto de aliasing); `W0-E-CORRECTION-HC5-FIXTURES-RUFF.md` documenta correcciones posteriores y deja la rama como **candidata a re-revisión adversarial SOL 6** antes de poder limpiarse y fusionarse a `main`.

---

## 3. Prueba de realidad

- **¿Se puede arrancar una partida real hoy?** Existe un CLI/REPL ejecutable (`dm-agent`) que conecta con un endpoint OpenAI-compatible configurado en `config/modelos.json` (`local_rtx5090` en `:8000/v1`, `local_mac_studio` en `:8080/v1`, etc.). Sin embargo, **todavía no ofrece la experiencia de producto**: no hay runtime autónomo de exploración/combate (el usuario depende de `/tool`, `/estado`, `/ficha`, `/combate`), no hay reglas R4 ni hechizos ni aventuras R5, `stream=True` falla con `NotImplementedError` y las 4 campañas de `storage/campañas/` (`campana_demo`, `campana_tyr`, `campana_bench_a`, `campana_qa_turno`) siguen en formato legacy sin `meta.json`.
- **Resultado exacto de tests en `main`:**
  - Comando: `/Users/ajujo/miniconda3/envs/rpg/bin/pytest -q`
  - Resultado: **`4104 passed in 306.57s (0:05:06)`** (0 failed, 0 skipped).

---

## 4. Diagnóstico honesto

### Problemas principales
1. **Sobreingeniería de proceso y blindaje frente a avance funcional:** ~41 600 líneas en `src/`, 201 archivos de test (5 min de suite), 732 archivos en `.scratch/` y decenas de gates/guardas AST, mientras las mecánicas centrales de juego (`R4–R8`) siguen sin implementarse.
2. **Paquetes núcleo en estado stub:** `reglas/`, `rag/` y `narrativa/` son archivos `__init__.py` de 1 línea.
3. **Sin streaming ni contrato cache-friendly (`R4.6` / `R9-01`):** `ClienteLLM.chat(stream=True)` lanza `NotImplementedError`; la latencia percibida en modelos locales queda penalizada.
4. **Motor de reglas `R4` ausente en `main`:** faltan 18 habilidades, salvaciones genéricas, armas/armaduras como fuente de daño y CA (`D-COMBATE-08`), comercio simple, hechizos y progresión/XP automática.
5. **Sin autonomía de escena ni combate (`R6` / `R7`):** no hay IA enemiga, ni máquina de estados autónoma de combate, ni bucle de validación física de `EscenaActual` conectado al juego real.
6. **Sin autoría ni vertical slice jugable (`R4.5` / `R5`):** existe el esquema de guion (`R2`), pero no hay ninguna aventura jugable completa ni generador multietapa.
7. **Deuda de higiene en repo y ramas:** 732 archivos temporales en `.scratch/`, archivos de revisión en raíz (`context.md`, `review-*.md`), 4 campañas legacy sin migrar y `r4-w0-compendium-foundation` en `wip:`.

### Qué falta para una `v1.0` funcional y disfrutable
1. **Cerrar `R4-W0`:** pasar la re-revisión pendiente en `r4-w0-compendium-foundation`, limpiar el `wip:` y fusionar a `main`.
2. **Completar `R4` (mínimo viable):** 18 habilidades, salvaciones, equipo con daño/CA, 12–20 hechizos simples con cantrip y XP/subida entre aventuras.
3. **Ejecutar `R4.5` (Vertical Slice):** crear 1 aventura fixture de 20–30 min con thin runtime autónomo y hacer playtest humano real antes de seguir complicando infraestructura.
4. **Habilitar `R4.6 + R9-01`:** streaming SSE seguro con barrera de tool calls y prefix-cache estable.
5. **Implementar `R6 + R7`:** orquestador autónomo de exploración/social + combate autónomo con IA enemiga balanceada para héroe solitario.
6. **Cerrar `R5 + R8 + R10`:** pipeline de autoría de aventuras, cierre multiaventura (biblia de campaña + frentes + muerte significativa `H6`) y validación end-to-end en modelos locales (~2.5 h).
