# Decisiones abiertas

> A discutir antes de empezar la fase correspondiente.
>
> **Cerradas en F1.1:** D1, D2, D3, D4, D5, D13 — ver [§ Decisiones cerradas](#decisiones-cerradas)
> y los ADR ligeros en [`docs/decisiones/`](./decisiones/).
> **Cerrada en F3.2 y supersedida parcialmente por la visión:** D17 — ver
> [ADR-0017](./decisiones/0017-dnd55-narrativo-solitario.md) y D-VISION-01/02.
> **Nueva autoridad de producto (2026-09-07/08), en orden:**
> [`VISION.md`](./VISION.md), ADRs D-VISION y [`GLOSARIO.md`](./GLOSARIO.md).
> `PLAN_FASES.md` y `BACKLOG.md` son derivados operativos.

| # | Decisión | Estado/recomendación vigente | Gate |
|---|---|---|---|
| D1–D5, D13 | Decisiones fundacionales | ✅ Cerradas; ver ADRs | Histórico |
| D6 | Memoria vectorial | ⏸ Fuera de v1; reabrir solo con evidencia de que resumen+entidades+biblia no bastan | FUTURO |
| D7 | Conversión PDF | ⏸ Importación PDF/MD opcional/futura; no forma parte del anti-spoiler v1 | FUTURO |
| D8 | TUI | ✅ Alcance cerrado por D-VISION-08: Rich/TUI ligera; Textual solo con evidencia | R9 |
| D9 | Sistema de plugins | Discovery directo existente; entry points fuera de v1 | FUTURO |
| D10 | Internacionalización | Hard-coded ES en v1 | FUTURO |
| D11 | Modelos locales por defecto | Abierta; medir modelos/perfiles reales sin hacer cloud requisito | R9 |
| D12 | Subagentes | Fuera de v1; agente único primero | FUTURO |
| D14 | Multi-sistema | Fuera de v1 | FUTURO |
| D15 | Estado de combate compartido | Histórico; revisar solo si R7 necesita migración de participantes | R7 |
| D16 | Flujo de contribución | ✅ Issue → plan/spec → tests → review | Continuo |
| D17 | D&D narrativo solitario | ✅ Núcleo preservado; aprobación A/B/C por turno supersedida por autonomía del DM | R4–R8 |
| H1 | Fuente canónica del script | Modelo estructurado+MD (recomendado) vs MD canónico editable | R2 |
| H2 | Razas/clases/trasfondos SRD-lite iniciales | Curación humana obligatoria | R3 |
| H3 | Lista de hechizos y rasgos | 12–20 hechizos y ~10 rasgos; contenido exacto abierto | R4 |
| H4 | Curva XP, huecos y dificultad solitaria | Valores exactos abiertos | R4/R7 |
| H5 | Formatos privados y visibilidad del script | Nunca repo/logs/fixtures; formatos/edición abiertos | R5 |
| H6 | Muerte irreversible | Posible/rara/advertida/significativa; trigger/probabilidad abiertos | R8 |
| H7 | Codex/cloud | Opcional, no gate v1; integración exacta abierta | R9 |
| H8 | Métricas cache por backend | Depende de capabilities reales | R9 |

---

## Decisiones cerradas

> Cerradas en la mini-fase **F1.1** (2026-06-19). Detalle ampliado en `docs/decisiones/`.

### D1 — Lengua de identificadores → **Español de dominio, inglés solo técnico**

- Español para el dominio RPG: `ficha`, `combate`, `campaña`, `herramientas`, `memoria`, `reglas`.
- Inglés solo cuando es estándar técnico o ayuda a interoperabilidad: `schema`, `httpx`, `OpenAI-compatible`, `JSONL`.
- **Motivo:** proyecto de uso personal en español que hereda estructura de `dnd5e-framework`.

### D2 — Validación de schemas → **`pydantic` v2**

- Ya está en `pyproject.toml`; aporta validación fuerte, serialización y versionado de esquemas.

### D3 — Backend de configuración → **JSON + YAML/Markdown + JSONL**

- **JSON** para configs leídas por código: `modelos.json`, `perfiles.json`, `proyecto.json`.
- **YAML/Markdown** para datos curados por humanos: skills, tonos, lore, PNJ, facciones.
- **JSONL** para logs/eventos.

### D4 — Cliente LLM → **`httpx` directo**

- Sin SDK `openai` y sin `litellm` por ahora.
- **Motivo:** control total, dependencias mínimas y mejor compatibilidad con vLLM, vMLX, LM Studio, llama.cpp y Open WebUI.

### D5 — Persistencia inicial → **JSON + JSONL + Markdown + YAML**

- **JSON** para estado mutable.
- **JSONL** append-only para eventos/logs.
- **Markdown** para bitácora narrativa y resúmenes.
- **YAML** para datos curados.
- **SQLite** se difirió históricamente a F11; el roadmap vigente lo deja fuera
  de v1 y solo lo reabre con evidencia de volumen.

### D13 — Licencia → **Apache-2.0 (código) + licencia separada para compendio**

- **Código:** Apache-2.0.
- **Contenido SRD/compendio:** licencia separada en `compendio/LICENSE` antes de migrar nada.
- **Material de aventuras/PDFs del usuario:** nunca redistribuir dentro del repo.

> ⚠️ No se migrará contenido SRD, compendio, monstruos, conjuros ni material externo hasta que exista `compendio/LICENSE` y se confirme la licencia aplicable.

### D-COMBATE-06 — Avisos no bloqueantes → **SUPERSEDIDA parcialmente por D-VISION-04**

> **Historial preservado:** la implementación actual mantiene avisos no
> bloqueantes. Para el runtime futuro, una acción del jugador mecánicamente
> imposible se rechaza y repregunta sin consumir turno. Los avisos siguen
> siendo válidos para anomalías no imposibles y para diagnóstico.

- `combate_atacar_enemigo` y `combate_atacar_personaje` emiten `"avisos": []` cuando el ataque ocurre fuera del flujo normal (sin iniciativa, fuera de turno, contra enemigo derrotado, todos derrotados).
- **Motivo:** el LLM narra; las herramientas señalizan; el jugador decide. Bloquear el ataque rompería la flexibilidad narrativa (teatro de la mente, D17) y obligaría a un estricto seguimiento de turnos que no siempre es deseable en solitario.
- **Consecuencia:** el ataque se resuelve mecánicamente igual (tirada, daño, HP), pero el resultado incluye avisos que el LLM puede usar para narrar la anomalía ("atacas aunque no es tu turno", "el enemigo ya ha caído", etc.).

### D-COMBATE-07 — Cierre por tool → **VIGENTE; avisos supersedidos parcialmente**

> La obligación de cerrar con `combate_terminar` permanece. La obligación
> histórica de narrar todo aviso no se traslada al runtime autónomo: este
> bloquea/repregunta imposibilidades y muestra solo información útil al jugador.

- El system prompt prohíbe decir "el combate ha terminado" si `combate.estado` sigue siendo `"activo"`.
- **Motivo:** el modelo declaraba la victoria narrativa antes de que se cerrara el combate formalmente, dejando estado inconsistente (enemigos derrotados pero combate sin cerrar, sin resumen narrativo de cierre).
- **Consecuencia:** el LLM puede narrar "todos los enemigos están derrotados" pero debe llamar a `combate_terminar` para cerrar el combate. El prompt también obliga a mencionar los `avisos` de las herramientas en la narración.

### D-COMBATE-08 — Resolución canónica de `tipo_dano` → **Fuente mecánica, no narración libre**

- Durante pruebas A/B se observó que distintos backends/modelos generan variantes de `tipo_dano` inconsistentes: `corte`, `punzante`, `puñalante`, `perforante`, `cortante`…
- **Decisión diferida:** la resolución canónica de `tipo_dano` se abordará cuando se implemente o amplíe el sistema de inventario, equipo, armas y ataques de criaturas.
- **Regla futura:** el tipo de daño debe derivarse prioritariamente del arma equipada, ataque definido o ficha de criatura. El valor `tipo_dano` propuesto por el LLM solo se usará como *fallback*, nunca como fuente principal.
- **Ejemplos de mapeo esperado:** espada larga → cortante, daga → perforante, maza → contundente, mordisco de rata → perforante, garra → cortante.
- **Fase prevista:** R4.2 / backlog R4-06, junto al sistema de equipo/armas.

### D-COMBATE-09 — Tres fallos = moribundo → **SUPERSEDIDA parcialmente por D-VISION-06**

> **Historial preservado:** la mecánica actual sigue sin matar automáticamente.
> La visión futura permite muerte rara, advertida y significativa, pero su
> trigger/probabilidad exactos permanecen abiertos (H6); no se implementará
> muerte irreversible hasta cerrarlos.

- **Decisión histórica:** 3 fallos en salvaciones de muerte = estado "moribundo" (crítico, no muerte automática). El sistema no mata al personaje; marca el estado y deja la decisión final al jugador/DM.
- **Motivo:** En juego solitario, la muerte automática rompe la experiencia narrativa. El estado "moribundo" permite narrar consecuencias dramáticas sin eliminar al personaje por mecánica pura. La curación (cualquier HP > 0) recupera al personaje desde moribundo.
- **Consecuencia:** 3 exitos = estabilizado (inconsciente, sin más salvaciones). 3 fallos = moribundo (crítico, necesita curación para sobrevivir). Natural 20 = 1 éxito + nota de recuperación. Natural 1 = 2 fallos. El daño que baja a 0 HP resetea contadores previos.

---

## Nota histórica de Fase 2, pendiente en R9

- **Open WebUI (`local_openwebui`):** la `base_url` puede variar según el
  despliegue. R9 debe validar el endpoint real con un check de red antes de
  asumir `/api/v1` o `/v1`. Ver también `docs/MODELOS_LOCALES.md`.
