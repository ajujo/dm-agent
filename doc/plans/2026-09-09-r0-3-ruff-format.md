# Plan — R0.3: Normalizar el baseline de `ruff format`

> **REQUIRED SUB-SKILL:** Use the subagent-driven-development skill to implement this plan task-by-task.

**Goal:** dejar `ruff format --check .` verde aplicando el formatter solo sobre los archivos versionados que Ruff marque, sin ningún cambio funcional.

**Architecture:** un único cambio mecánico producido por el propio formatter. La lista de alcance se deriva en tiempo de ejecución de `ruff format --check .` y se filtra a paths versionados en `HEAD`; nunca se formatea con `.` a secas en modo mutación. La verificación no interpreta el diff: se apoya en que el árbol tracked estaba limpio antes de formatear, en que el formatter es determinista e idempotente, y en que la suite completa sigue verde.

**Tech Stack:** Python 3.11 (conda env `rpg`), ruff (formatter + linter), pytest, mypy, git.

**Spec:** `/home/ajujo/Lab/Workspace/dm-agent/.worktrees/r0-3-ruff-format/doc/specs/2026-09-09-r0-3-ruff-format.md`

**Verification:** `pip install -e .[dev] && pytest && ruff check . && ruff format --check . && mypy src/dm_agent` (los gates de lint y tipos se corren sobre el `HEAD` versionado; el filtro de alcance usa `git ls-tree -r HEAD --name-only -z`)

**Ticket:** `.scratch/r0-baseline/issues/03-r0-3-ruff-format.md`

**Colisión de nombres:** el ticket R0-03 de `.scratch/r0-baseline` (formato) no es el `R0-03` de `docs/BACKLOG.md` (mutación validada). Ninguna tarea de este plan toca `docs/BACKLOG.md`.

**Baseline medido** (evidencia, no requisito): ruff 0.15.18; `49 files would be reformatted, 60 files already formatted`; `ruff check .` verde; `mypy src/dm_agent` verde (56 source files); `pytest` 1239 passed. El alcance es lo que la Tarea 1 liste en tiempo de ejecucion, no el numero 49.

---

## Files

**Create:**
- nada

**Modify:**
- `src/dm_agent/cli.py` (marcado por el formatter; el conjunto definitivo lo fija el Step 2 en `/tmp/r03_scope.txt`)
- `src/dm_agent/config/validacion.py`, `src/dm_agent/estado/combate.py`, `src/dm_agent/herramientas/base.py`, `src/dm_agent/herramientas/combate.py`, `src/dm_agent/herramientas/consecuencia.py`, `src/dm_agent/herramientas/exploracion.py`, `src/dm_agent/herramientas/ficha.py`, `src/dm_agent/herramientas/hp_xp.py`, `src/dm_agent/herramientas/inventario.py`, `src/dm_agent/herramientas/narrativa.py`, `src/dm_agent/herramientas/sesion.py`, `src/dm_agent/llm/cliente.py`, `src/dm_agent/memoria/cierre_sesion.py`, `src/dm_agent/memoria/contexto.py`, `src/dm_agent/memoria/resumen.py`, `src/dm_agent/persistencia/sesion.py` — los 16 restantes de `src/` (baseline: 17 de `src/` + 32 de `tests/`)

**Delete:**
- nada

Prohibido modificar: `docs/BACKLOG.md`, `Makefile`, `pyproject.toml`, `QWEN.md`, `CLAUDE.md`, `README.md`, cualquier `.md`, y cualquier archivo no versionado.

---

## Wave 1 — Baseline de formato

Solo: única tarea del plan; no hay tareas hermanas con las que paralelizar (lone remaining task).

Dependencias: ninguna. Los dos commits `docs:` previos del worktree son solo `.md` y no afectan al formatter.

### Task 1: Aplicar `ruff format` a la lista de alcance y verificar containment

**TDD scenario:** Trivial change — formatter run mecánico. No se escribe test nuevo: el spec fija que un formatter run no añade comportamiento que testear y que añadir tests sería alcance no pedido. La verificación usa la suite existente (paso 6 del spec).

**Spec:** `/home/ajujo/Lab/Workspace/dm-agent/.worktrees/r0-3-ruff-format/doc/specs/2026-09-09-r0-3-ruff-format.md` § "Alcance" L33-L50, § "Diseño" L51-L75, § "Prueba de ausencia de cambio funcional" L76-L94, § "Acceptance" L95-L106

**Files:**
- Modify: `src/dm_agent/cli.py`
- Test: `tests/conftest.py` (no se toca) — los archivos de test marcados solo se reformatean; ningún test se añade, se borra ni se edita a mano

**Lista completa de alcance (baseline medido en `main`):** los 17 de `src/` — `src/dm_agent/cli.py`, `src/dm_agent/config/validacion.py`, `src/dm_agent/estado/combate.py`, `src/dm_agent/herramientas/base.py`, `src/dm_agent/herramientas/combate.py`, `src/dm_agent/herramientas/consecuencia.py`, `src/dm_agent/herramientas/exploracion.py`, `src/dm_agent/herramientas/ficha.py`, `src/dm_agent/herramientas/hp_xp.py`, `src/dm_agent/herramientas/inventario.py`, `src/dm_agent/herramientas/narrativa.py`, `src/dm_agent/herramientas/sesion.py`, `src/dm_agent/llm/cliente.py`, `src/dm_agent/memoria/cierre_sesion.py`, `src/dm_agent/memoria/contexto.py`, `src/dm_agent/memoria/resumen.py`, `src/dm_agent/persistencia/sesion.py` — mas los 32 de `tests/`. El conjunto definitivo lo fija el Step 2 en `/tmp/r03_scope.txt`; esa lista, no este parrafo, es la que se formatea.

**Anclaje:** la seccion Files de esta tarea lista los 17 archivos de `src/dm_agent/`; el conjunto definitivo (esos 17 mas 32 de `tests/`) lo escribe el Step 2 en `/tmp/r03_scope.txt`. El diff final se comprueba con `git status --porcelain -uno` en el Step 5.

**Trampa obligatoria de quoting:** `git ls-tree -r HEAD --name-only` escapa el path `tests/test_campaña_integrada_f4.py` como `"tests/test_campa\303\261a..."`, que no matchea la salida de ruff y descartaría ese archivo de la lista por error. Usar siempre la variante `-z` volcada con `tr '\0' '\n'`.

- [ ] **Step 1: Registrar la medición y la versión como evidencia**

  Run: `ruff --version && git rev-parse HEAD && git status --porcelain -uno | wc -l && ruff format --check . 2>&1 | tail -1`
  Expected: versión de ruff; SHA de HEAD; un `0` (árbol tracked limpio); línea final `N files would be reformatted, M files already formatted`.
  El conteo de containment del spec se apoya en `git diff --name-only` y `git status --porcelain -uno`, y el filtro de la lista usa `git ls-tree -r HEAD --name-only -z`.
  Guardar los cuatro valores para el mensaje del Step 7. No crear ningún archivo de registro: la evidencia va al cuerpo del commit, porque el spec declara Documentation impact none.
  Si el tercer valor no es `0`, DETENER y reportar `BLOCKED`: el paso 3 de § "Diseño" exige árbol tracked limpio antes de formatear.

- [ ] **Step 2: Derivar la lista de alcance filtrando por paths versionados**

  Run:
  ```bash
  ruff format --check . 2>/dev/null | grep '^Would reformat: ' | sed 's/^Would reformat: //' | sort > /tmp/r03_pending.txt
  git ls-tree -r HEAD --name-only -z | tr '\0' '\n' | sort > /tmp/r03_head.txt
  comm -12 /tmp/r03_pending.txt /tmp/r03_head.txt > /tmp/r03_scope.txt
  wc -l < /tmp/r03_scope.txt
  ```
  Expected: un entero mayor que 0 (baseline medido en `main`: 49). Ese entero es el tamano de la lista de alcance y el valor que comparan los Step 4 y 5.
  Si el entero es `0`, no hay nada que hacer: reportar `DONE` sin commit y terminar, porque la acceptance ya se cumple sola.

- [ ] **Step 3: Confirmar containment antes de mutar**

  Run: `xargs -a /tmp/r03_scope.txt -d '\n' git ls-files --error-unmatch -- >/dev/null && echo OK`
  Expected: `OK`, exit 0.
  Si falla, DETENER y reportar `BLOCKED` con la salida: significaría que el formatter marcó un archivo no versionado y el filtro falló, en contradicción con § "Alcance".

- [ ] **Step 4: Aplicar el formatter solo a la lista de alcance**

  Run: `xargs -a /tmp/r03_scope.txt -d '\n' ruff format --`
  Expected: `P file reformatted` o `P files reformatted` en stdout, con `P` menor o igual que el tamaño de la lista del Step 2 (la diferencia, si la hay, son `files left unchanged`).
  Prohibido: `ruff format .`, `ruff format src tests scripts`, `make format`, editar archivos a mano, reordenar imports, cambiar tipos, renombrar, reorganizar, o aplicar `ruff check --fix`.

- [ ] **Step 5: Verificar containment tras mutar**

  Run:
  ```bash
  git status --porcelain -uno -z | tr '\0' '\n' | awk 'NR%2==3' | sort > /tmp/r03_dirty.txt
  wc -l < /tmp/r03_dirty.txt
  comm -3 /tmp/r03_scope.txt /tmp/r03_dirty.txt | wc -l
  git status --porcelain -uno
  ```
  Nota de quoting: `git status --porcelain` sin `-z` escapa la ruta con enye y `comm -3` daria 2 falsos positivos por ese unico archivo; con `-z` el conteo real es 0.
  Run (complementario, equivalente al invariante del spec): `git diff --name-only | sort > /tmp/r03_names.txt; comm -3 /tmp/r03_scope.txt /tmp/r03_names.txt | wc -l`
  Expected:
  - el primer conteo es exactamente el tamaño de la lista del Step 2;
  - `comm -3` entre la lista de alcance y la de modificados devuelve `0` (conjuntos idénticos: ningún archivo de más, ninguno de menos);
  - `git status --porcelain -uno` lista únicamente entradas `M` de rutas bajo `src/` o `tests/`: ninguna entrada `??`, ningún `.md`, ningún archivo de `docs/`, `doc/`, `config/`, `scripts/` ni de la raíz.
  Cualquier desviación: NO commitear. Run: `git checkout -- .` y reportar `BLOCKED` con la salida exacta.

- [ ] **Step 6: Verificar acceptance y gates**

  Run: `ruff format --check . 2>&1 | tail -1 && ruff check . && ruff format --check . && mypy src/dm_agent && pytest 2>&1 | tail -3`
  Expected: `ruff format --check .` sin ninguna línea `Would reformat:` (solo la línea de resumen `M files already formatted`); `ruff check .` → `All checks passed!`; `mypy src/dm_agent` → `Success: no issues found in 56 source files`; `pytest` → `1239 passed` (o más), nunca menos y con cero `failed` o `error`.  Si algo falla: NO commitear. Run: `git checkout -- .` y reportar `BLOCKED` con la salida del gate fallido. No se "arregla" nada a mano para hacer pasar un gate: un gate rojo aquí significa que el diff dejó de ser solo formato.

- [ ] **Step 7: Commit único**

  Run:
  ```bash
  git add -u
  git commit -F - <<'MSG'
  chore: normalizar el baseline de ruff format

  Ejecucion de `ruff format` sobre los archivos versionados que el formatter
  marcaba como pendientes. El diff es exclusivamente reenvoltura de lineas,
  espacios, saltos, comas finales y estilo de comillas: sin cambios de
  comportamiento, sin reordenar imports, sin cambios de tipos.

  Evidencia: version del formatter y HEAD registrados antes de formatear; la
  lista de alcance se derivo de `ruff format --check .` filtrada a los paths
  versionados (n archivos) y se verifico que el arbol modificado coincide con
  esa lista. Tras formatear: formato verde, lint verde, tipos verdes y la
  suite completa verde. La evidencia fuerte de ausencia de cambio funcional es
  la suite mas el caracter exclusivamente formatter del diff; lint y tipos son
  gates adicionales.

  Refs: R0-03
  MSG
  git show --stat --oneline HEAD | head -5
  ```
  Sustituir `n` del cuerpo por el tamaño real de la lista del Step 2 antes de commitear.
  Expected: un único commit; `git show --stat` muestra `n files changed` y ninguna ruta fuera de `src/` o `tests/`.
  Prohibido: `git add .` (usar `git add -u`, solo tracked), `--amend`, `--no-verify`, añadir archivos nuevos al commit, o un segundo commit.

---

## Spec coverage

| anchor | requirement (short) | owner |
|---|---|---|
| § "Alcance" L33-L50 | quedan excluidos los archivos no versionados que el formatter marque | Task 1 |
| § "Alcance" L33-L50 | se formatea con lista explícita de rutas versionadas, nunca con `.` a secas | Task 1 |
| § "Alcance" L33-L50 | no arreglar lint ni tipos, solo demostrar que siguen verdes | Verification |
| § "Diseño" L51-L75 | registrar medición y versión como evidencia, sin convertirlas en requisito | Task 1 |
| § "Diseño" L51-L75 | lista de alcance derivada del formatter, no escrita a mano | Task 1 |
| § "Diseño" L51-L75 | lista filtrada a paths versionados | Task 1 |
| § "Diseño" L51-L75 | árbol tracked limpio antes de formatear, si no detener | Task 1 |
| § "Diseño" L51-L75 | invariantes: sin pendientes, nada fuera de la lista, recuento exacto | Task 1 |
| § "Diseño" L51-L75 | único commit con prefijo `chore:` | Task 1 |
| § "Prueba de ausencia de cambio funcional" L76-L94 | la suite completa sigue verde como evidencia fuerte | Task 1 |
| § "Prueba de ausencia de cambio funcional" L76-L94 | el diff es exclusivamente formatter: reenvoltura de líneas, espacios, saltos, comas finales y estilo de comillas | Task 1 |
| § "Prueba de ausencia de cambio funcional" L76-L94 | `git diff --name-only` sin archivos fuera de la lista de alcance | Task 1 |
| § "Prueba de ausencia de cambio funcional" L76-L94 | lint y tipos son gates adicionales, no la garantía principal | Task 1 |
| § "Acceptance" L95-L106 | `ruff format --check .` no reporta archivos por reformatear | Task 1 |
| § "Acceptance" L95-L106 | el cambio es solo de formato, sin alterar comportamiento | Task 1 |
| § "Acceptance" L95-L106 | el diff no toca archivos fuera de la lista marcada por el formatter | Task 1 |
| § "Acceptance" L95-L106 | `ruff check .` y `pytest` siguen verdes | Verification |
| § "Acceptance" L95-L106 | `mypy src/dm_agent` sigue verde | Verification |
| § "Documentation impact" L108-L120 | docs introduced: none | waived: out of scope per spec; ningún documento describe la deuda de formato |
| § "Documentation impact" L108-L120 | docs materially amended: none | waived: out of scope per spec; ningún documento describe la deuda de formato |
| § "Documentation impact" L108-L120 | derived/memory docs invalidated: none | waived: out of scope per spec; ningún documento describe la deuda de formato |
| § "Out of scope explícito" L132-L137 | cambiar la configuración del formatter | waived: out of scope per spec |
| § "Out of scope explícito" L132-L137 | reformatear archivos no versionados o de herramientas locales | waived: out of scope per spec |
| § "Out of scope explícito" L132-L137 | refactor, cambio de tipos, reordenación o ajuste de comportamiento | waived: out of scope per spec |
| § "Out of scope explícito" L132-L137 | avanzar R0.4 ni ningún ticket posterior | waived: out of scope per spec |
