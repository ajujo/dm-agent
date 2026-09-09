# R0.3 — Normalizar el baseline de `ruff format`

**Fecha:** 2026-09-09
**Ticket:** `.scratch/r0-baseline/issues/03-r0-3-ruff-format.md`
**Base:** `main` @ `06a6652`
**Tipo:** solo formato — **no cambia comportamiento**

## Contexto y baseline medido

Deuda preexistente del baseline, heredada de R0-02 (que cerró mypy y `ruff check`
pero explícitamente excluyó el formateo global).

Medido en el worktree sobre `06a6652` con `ruff 0.15.18` (config de
`pyproject.toml`: `line-length = 100`, `target-version = "py311"`). La versión
se registra como evidencia de la medición, no como requisito del ticket:

```
$ ruff format --check .
49 files would be reformatted, 60 files already formatted
$ ruff check .
All checks passed!
```

El **49 es una medición, no un requisito**: el alcance lo define la lista de
archivos que Ruff marque en el momento de ejecutar, no un número fijo.

## Objetivo

Que `ruff format --check .` quede verde en el repositorio, mediante cambios
exclusivamente de formato producidos por el propio formatter, sin ninguna
modificación funcional.

## Alcance

**Incluido:** los archivos versionados en `HEAD` que `ruff format --check .`
liste como "would reformat" en el momento de la ejecución (baseline: 49).

**Excluido, y por qué:**

- **Cualquier archivo no versionado en `HEAD`** que el formatter marque.
  En el checkout principal hay directorios de herramientas y notas locales
  (agentes, plan ephemeral, seguimiento, overrides); no existen en `HEAD` y
  reformatearlos es alcance no pedido. Por eso se formatea con la
  lista explícita de rutas versionadas, nunca con `.` a secas.
- **`ruff check` y `mypy`:** ya están verdes; este ticket no los arregla, solo
  demuestra que siguen verdes después de formatear.
- **Refactors, cambios de tipos, reordenar código, cambiar comportamiento:** fuera
  de alcance (eso es R0.4/R0.5).
- **R0.4 (contrato de regresión del baseline) y siguientes:** fuera de alcance.

## Diseño

1. Registrar la medición y la versión como evidencia (`ruff --version`; no es un
   requisito del ticket, solo trazabilidad) y obtener la lista de alcance
   ejecutando el formatter en modo comprobación y tomando su salida, no una lista
   escrita a mano.
2. Filtrar esa lista a los paths versionados en `HEAD`
   (`git ls-tree -r HEAD --name-only`).
3. Verificar que el árbol tracked está limpio antes de formatear
   (`git status --porcelain -uno` vacío); si no lo está, detener y resolverlo
   antes de continuar, porque la comprobación del paso 5 se apoya en ese estado.
4. Aplicar el formatter solo a esa lista (`ruff format -- <rutas>`).
5. Verificar invariantes:
   - `ruff format --check .` sin archivos pendientes;
   - `git status --porcelain -uno` (tracked) no lista ningún archivo fuera de la
     lista de alcance;
   - el número de archivos modificados en `git diff --name-only` es exactamente
     el tamaño de la lista de alcance.
6. Verificar los gates de la sección Verification y commitear el cambio como un
   único commit con prefijo `chore:` (convención del repo, AGENTS.md §21).

El formatter es determinista e idempotente: aplicarlo sobre un árbol ya formateado
no produce cambios. La verificación se apoya en esa propiedad, no en la
interpretación del diff.

## Prueba de ausencia de cambio funcional

No hay tests nuevos: un formatter run no añade comportamiento que testear, y
añadir tests sería alcance no pedido. La evidencia de "sin cambio funcional" es:

- la **suite completa existente** sigue verde (baseline: `pytest` en `main`);
  esta es la **evidencia fuerte** de ausencia de cambio funcional;
- el diff es **exclusivamente formatter**: lo produce `ruff format` sobre una
  lista de rutas, con reenvoltura de líneas, espacios, saltos de línea, comas
  finales y estilo de comillas; `ruff format` no reordena imports ni altera la
  semántica;
- `git diff --name-only` no contiene ningún archivo fuera de la lista de alcance.

`ruff check .` y `mypy src/dm_agent` son **gates adicionales** que demuestran que
el formateo no introdujo avisos de lint ni de tipos; no se presentan como la
garantía principal de que no haya rotura sintáctica o funcional (el formatter
ya falla antes de escribir ante un archivo no parseable, así que esa
comprobación no aporta evidencia por sí sola).

## Acceptance

Copiada del ticket, literal:

- [ ] `ruff format --check .` no reporta archivos por reformatear
- [ ] El cambio es solo de formato (sin alterar comportamiento)
- [ ] `ruff check .` y `pytest` siguen verdes

Añadido del requerimiento del orquestador (no está en el ticket):

- [ ] `mypy src/dm_agent` sigue verde
- [ ] El diff no toca archivos fuera de la lista marcada por Ruff

## Documentation impact

- Feature / user-facing docs introduced: none
- Materially amended existing docs: none
- Derived / memory docs invalidated: none

Justificación: ningún documento del repo describe el estado de deuda de formato,
así que no hay nada que quede obsoleto. `docs/BACKLOG.md` ya marca R0-03 como
pendiente con su aceptación; cambiar "pendiente" a "resuelto" es un registro de
progreso, no un cambio documental material, y corresponde al cierre del ticket,
no a este spec. `Makefile` ya expone `make format` (`ruff format src tests
scripts`) y no cambia su contrato.

## Verification

```bash
conda activate rpg
pip install -e .[dev]
pytest
ruff check .
ruff format --check .
mypy src/dm_agent
```

## Out of scope explícito

- Cambiar la configuración de Ruff (`line-length`, `select`, `ignore`).
- Reformatear archivos no versionados o de herramientas locales.
- Cualquier refactor, cambio de tipos, reordenación o ajuste de comportamiento.
- Avanzar R0.4 ni ningún ticket posterior.
