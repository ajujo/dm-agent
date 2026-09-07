# Wave 0 — Reconciliación documental con el estado real

**Fecha:** 2026-09-07
**Fase:** Wave 0 (previa a la oleada A1–A4)
**Tipo:** solo documentación — **no cambia funcionalidad**

## Objetivo

Alinear `docs/PLAN_FASES.md`, `docs/BACKLOG.md`, `README.md` y cualquier resumen histórico con el **estado real verificado por git y tests** (autoridad: `main` en `05d0a99`, 1073 tests verdes). No se toca código, esquemas, tests ni comportamiento.

## Discrepancias documentales a reconciliar

Verificadas contra `git log` y los tests existentes:

1. **F5.8.2 (descanso básico) implementada pero no documentada.**
   - Git: commit `d7b3fb2 feat: add basic rest tool`.
   - Código: tool `hp_xp.aplicar_descanso` (`src/dm_agent/herramientas/hp_xp.py:559`).
   - Tests: `tests/test_tools_hp_xp.py` sección `# --- F5.8.2: descanso básico mínimo ---` (test_f582_*: existe_y_registrado, corto_no_cambia_hp, corto_devuelve_aviso_dados_golpe, largo_recupera_hp_maximo, largo_limpiado_estabilizado, largo_resetea_salvaciones, largo_sin_lugar_seguro_devuelve_aviso).
   - **PLAN_FASES.md y BACKLOG.md no tienen sección/issue propio para F5.8.2.**

2. **F5.9.1 (exploración básica) implementada pero no documentada.**
   - Git: commit `018a5a4 feat: add basic exploration tool (F5.9.1)`.
   - Código: tool `exploracion.resolver_accion` (`src/dm_agent/herramientas/exploracion.py:858`).
   - Docs: `docs/tools/exploracion.md` sección `## F5.9.1 — exploracion_resolver_accion`.
   - Tests: `tests/test_exploracion.py`, `tests/test_exploracion_tirada.py`.
   - **PLAN_FASES.md y BACKLOG.md no tienen sección/issue propio para F5.9.1.**

3. **La "Definición de hecho" de F5 en PLAN_FASES.md (línea 141) y el índice de subfases omiten F5.8.2 y F5.9.1.** Lista solo `F5.1 / F5.1.1 / F5.2 / F5.3 / F5.4 / F5.5 / F5.6 / F5.7a / F5.7b.1 / F5.7b.2 / F5.8.1 / F5.8.1b / F5.8.3 / F5.9.2 / F5.9.2a / F5.9.2b / F5.10.1`.

4. **README.md tabla de módulos omite Exploración y Descanso** (tiene Dados, Ficha, HP/XP, Consecuencia, Inventario, Memoria, Entidades, Combate, Sesión, Robustez).

5. **ARQUITECTURA.md §6 y §7 presentan como "v1" un inventario de tools y skills que no existen.** Es el **objetivo** (F3-04, F6, F8), no el inventario actual. Añadir una nota de aclaración para que no se lea como estado presente.

## Cambios propuestos (solo documentación)

### `docs/PLAN_FASES.md`
1. F5.8.2 (descanso básico): en la línea 139 (bullet `tests/test_tools_hp_xp.py` de la lista de Tests de F5), añadir `✅ F5.8.2 (descanso corto sin cambio de HP + aviso de dados de golpe, descanso largo a HP máximo + limpieza de estabilizado + reseteo de salvaciones + aviso si no hay lugar seguro)` en el clúster F5.8.*; y en la línea 141 (Definición de hecho), añadir `F5.8.2` a la lista. **No** crear una sección `## F5.8.2` separada: las subfases F5.1–F5.7b.2 se documentan como bullets, no como `##` (solo F5.9.2+ usan `##`).
2. F5.9.1 (exploración básica): añadir una sección `## F5.9.1 — Exploración básica` **antes** de `## F5.9.2 — Tiradas simples de habilidad en exploración` (línea 168), documentando la tool `exploracion.resolver_accion` (acciones soportadas, no cambia HP/inventario/combate; tests en `test_exploracion.py`, `test_exploracion_tirada.py`; docs en `docs/tools/exploracion.md`). Y añadir `F5.9.1` a la lista de la Definición de hecho (línea 141).
3. Actualizar la "Definición de hecho" de F5 (línea 141) para incluir `F5.8.2 / F5.9.1` en la lista.

### `docs/BACKLOG.md`
1. Añadir `### #F5-08.2 — Descanso básico — ✅ HECHO (F5.8.2)` y `### #F5-09.1 — Exploración básica — ✅ HECHO (F5.9.1)` con estado, archivos, tests y prioridad, en sus posiciones correspondientes de la sección F5.

### `README.md`
1. Añadir filas `**Exploración**` (`exploracion_resolver_accion`, tiradas de habilidad) y `**Descanso**` (`hp_xp_aplicar_descanso`) a la tabla de módulos.

### `docs/ARQUITECTURA.md`
1. Añadir una nota bajo el inventario de tools (§6) y bajo Skills v1 (§7) aclarando que es el **objetivo planificado** para fases futuras (F3-04, F6, F8), no el inventario actual del repo.

## Fuera de alcance

- Nada de código, esquemas, tests ni comportamiento (Wave 0 es docs-only).
- No se crean worktrees de implementación adicionales; se trabaja en `wave0-docs`.
- No se documentan subfases inexistentes ni se inventan contenidos.

## Documentación impactada

- **Docs introducidos:** ninguno nuevo.
- **Docs materialmente enmendados:** `docs/PLAN_FASES.md`, `docs/BACKLOG.md`, `README.md`, `docs/ARQUITECTURA.md`.
- **Docs derivados/invalidados:** ninguno (solo se alinea con el estado ya real).

## Definition of Done

- `pytest` verde (1073, sin cambios de código — debe quedar igual).
- `ruff check .` limpio.
- `python scripts/check_perfil.py` válido.
- Conformance: la doc reconciliada no contradice git ni tests.
