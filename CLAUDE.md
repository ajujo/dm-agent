# CLAUDE.md

Guía de entrada para asistentes de código trabajando en `dm-agent`. La referencia operativa completa y autoritativa es [`AGENTS.md`](AGENTS.md).

## Producto y documentación clave

- **Visión de producto:** [`docs/VISION.md`](docs/VISION.md) — Dungeon Master local-first, autónomo y persistente para campañas de D&D 5e simplificado en solitario (*"tú juegas, el agente dirige"*).
- **Roadmap y backlog:** [`docs/PLAN_FASES.md`](docs/PLAN_FASES.md) y [`docs/BACKLOG.md`](docs/BACKLOG.md).
- **Arquitectura y ADRs:** [`docs/ARQUITECTURA.md`](docs/ARQUITECTURA.md) y `docs/decisiones/`.

## Invariantes esenciales

1. **El LLM narra y orquesta; las tools deciden la mecánica.** Ninguna mutación de estado crítico ocurre fuera de tools / `GestorTransiciones` + bus de eventos, y toda tirada pasa por `dados.tirar`.
2. **Entorno y stack:** conda `rpg` (Python 3.11+), `httpx` (cliente OpenAI-compatible local en `config/modelos.json`), `pydantic` v2 y `rich`.
3. **Licencia y privacidad:** solo SRD 5.1/5.2.1 (CC-BY-4.0) o contenido propio; nunca incluir secretos ni material de `compendio_privado/` o `storage/`.
4. **Flujo pragmático:** rama aislada por ticket (`feat/`, `fix/`, `chore/`), sin artefactos efímeros en `.scratch/` ni raíz.

## Verificación

- **Iteración rápida:** `make check-fast TESTS="tests/test_<modulo>.py"`
- **Cierre de ticket (obligatorio):** `make check PYTEST_ARGS="-n auto -q" && make typecheck`
