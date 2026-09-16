> **Contexto de orquestación (no es parte del task):** Eres el `implementer` de UNA wave
> del ticket R1-03 del repo `/home/ajujo/Lab/Workspace/dm-agent`. Trabajas sobre la rama
> `feat/r1-03-biblioteca-aventura-tools` (HEAD actual = `07fa214`, suite base `1840 passed`).
> Lee `/home/ajujo/Lab/Workspace/dm-agent/AGENTS.md` antes de empezar (entorno conda `rpg`,
> convenciones de nombres en español, imports absolutos, `ruff format` + `ruff check` + `mypy`).
>
> Autoridad congelada (NO la reabras ni la edites):
> - SPEC: `doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md` (APPROVED FOR IMPLEMENTATION)
> - PLAN: `doc/plans/2026-09-15-r1-03-biblioteca-aventura-tools.md` (plan_check PASS, 0 findings)
>
> Reglas de ejecución del PLAN (§"Reglas de ejecución de este plan", no negociables) que te
> aplican directamente:
> - Regla 2: los ficheros de evidencia van en `.scratch/r1-03/wave-1/` con la salida LITERAL pegada.
> - Regla 3: NINGUNA sonda dentro del repo. Toda copia va bajo `/tmp`.
> - Regla 4: prohibido en código de tests `parametrize` para fingir variantes, `xfail`, `skip`,
>   `importorskip`, `# noqa`, `subprocess.*`, `warnings.*`. Imports a nivel de módulo.
> - Regla 5: cada negro abre con un **aserto de montaje** (un negro que colapsa a `assert True`
>   no cuenta como refutación).
> - Regla 10: los valores de `datos` de un evento van como `str`, nunca como enum.
>
> Prohibido: tocar SPEC/PLAN, ampliar alcance, crear archivos decorativos, tocar `storage/`,
> tocar `skills/`, tocar `tests/test_auditoria_rutas_mutacion.py` ni
> `tests/test_auditoria_supresion.py`, crear ficheros bajo `scripts/migraciones/`, añadir
> dependencias, ni tocar ningún campo de `Campaña`.
>
> Nota de contexto: esta wave es la primera de siete. Empieza con el árbol EXACTAMENTE como
> está (`git status --untracked-files=no --porcelain` vacío). Los untracked que veas en
> `.scratch/`, `doc/plans/`, `review-*.md`, etc. son históricos ajenos al ticket: no los
> toques ni los commitees.

# Task Description (PLAN — Wave 1, Task 1)

### Task 1: Banco `tests/test_aventura_eventos.py` (RED, archivado)

**TDD scenario:** New feature — el rojo se escribe y se archiva antes del código.

**Files:**
- Create: `tests/test_aventura_eventos.py`
- Test: `tests/test_aventura_eventos.py`

**Tests:**
- `pytest -q tests/test_aventura_eventos.py`
- via: tests/test_aventura_eventos.py

**Step 1: Escribir T-A-11 y T-A-20**

Dos casos, sin `parametrize`, con imports a nivel de módulo:

- **T-A-11** — vocabulario de tipos **por derivación**: el conjunto de tipos `aventura_*`
  que producen los dos constructores es **exactamente** `{TIPO_EVENTO_AVENTURA_CREADA,
  TIPO_EVENTO_AVENTURA_ESTADO_CAMBIADO}`; y
  `evento_aventura_estado_cambiado("activa","pausada").datos == {"desde":"activa","hacia":"pausada"}`
  **exactamente** (comparación por `==` de diccionario, no por «contiene»).
- **T-A-20** — el `id` del evento es **pasable y por tanto memorable**: con `id="ev-1"` los
  dos constructores devuelven un `Evento` con `id == "ev-1"` (es el parámetro que necesita la
  reparación por dedupe, `registro_eventos.contiene_id`, `estado/eventos.py:62-69`); **dos
  llamadas sin `id=` dan ids distintos**; y blanco espejo obligatorio: sin pasar `id` el `id`
  sigue viniendo de `crear_evento` (`esquemas/evento.py:43-45`, `uuid4().hex`).
  El **único negro con dientes** es «`id=` ignorado» (que el constructor descarte el `id`
  recibido o se lo trague un `**kwargs`). No se escribe ningún experimento sobre `reparar`:
  T-A-20 no invoca `reparar`, y el dedupe de `reparar` ya está asertado por R1-02 (SPEC §14
  C-4 lo registra como guarda heredada).

**Step 2: Ejecutar y archivar el rojo**

Run: `python -m pytest tests/test_aventura_eventos.py -q`
Expected: FAIL — `ImportError`: los dos constructores/constantes no existen en un módulo
(`esquemas/aventura.py`) que **sí** existe. Es un rojo de **nombre ausente**, no de colección
entera: exactamente lo que SPEC §11.0 pide.
Archivo obligatorio: `.scratch/r1-03/wave-1/red-t-a-11.txt` y `red-t-a-20.txt` con el comando
y la salida literal.

**Step 3: No commitear todavía**

La SPEC §17 prohíbe el commit rojo y la regla 1 de este plan también. El commit es el de la
Tarea 2.

## Contexto de diseño que necesitas (SPEC §6 — eventos)

Los dos constructores que el banco va a invocar (y que aún NO existen) quedan definidos así
por la SPEC §6 y el Task 2 de este plan:

```python
TIPO_EVENTO_AVENTURA_CREADA = "aventura_creada"
TIPO_EVENTO_AVENTURA_ESTADO_CAMBIADO = "aventura_estado_cambiado"

def evento_aventura_creada(nombre, estado, *, id=None, tool=None) -> Evento: ...
def evento_aventura_estado_cambiado(desde, hacia, *, id=None, tool=None) -> Evento: ...
```

Restricciones que el banco debe poder asertar (SPEC §6, todas con test):
- `datos` de `aventura_creada` == exactamente `{"nombre","estado"}`
- `datos` de `evento_aventura_estado_cambiado` == exactamente `{"desde","hacia"}`
- `actor="dm"` fijo y no parametrizable
- `objetivo=<aventura_id>` — único sitio del evento donde aparece el id de la aventura
- `tool=` propagado desde el principio
- valores de `datos` como `str`
- construcción vía `crear_evento` de `esquemas/evento.py`

Nota sobre T-A-11: el vocabulario se aserta **por derivación**, no copiando literales. La
derivación esperada es el conjunto de tipos `aventura_*` que los constructores devuelven,
comparado por `==` contra `{TIPO_EVENTO_AVENTURA_CREADA, TIPO_EVENTO_AVENTURA_ESTADO_CAMBIADO}`.
Lee `src/dm_agent/esquemas/aventura.py` (existe hoy: `Aventura`, `AventuraEstado`,
`TRANSICIONES_DE_AVENTURA`, `es_transicion_legal`, `VERSION_ESQUEMA_AVENTURA`),
`src/dm_agent/esquemas/evento.py` (existe hoy: `Evento`, `crear_evento`) y
`src/dm_agent/esquemas/__init__.py` para imitar la convención de nombres/estilo de los
bancos ya existentes (`tests/test_aventura_esquema.py`, `tests/test_aventura_transicion.py`).

**Importante para el rojo:** el banco importa los cuatro nombres a nivel de módulo, así que
el rojo esperado es `ImportError: cannot import name ...` (rojo de nombre ausente). Para que
el rojo sea **asignable por separado a cada caso** (que es el requisito de SPEC §11.0 y de la
regla 1 del plan), escribe el banco de forma que cada caso Ejecute y falle por su propia
ausencia: si un único import de módulo mata la colección de los dos casos, documenta en tu
reporte que el rojo se archiva como un único artefacto por caso con el comando scoped
seleccionando el id del caso (`python -m pytest tests/test_aventura_eventos.py -q -k <id>` o
`::test_<...>`), pegando la salida literal tal como salga. No silencies nada para "arreglar"
eso.

## Before You Begin

Si tienes dudas sobre requisitos, enfoque, o sobre cómo montar el banco, pregúntalas AHORA
(status `NEEDS_CONTEXT`) antes de escribir código.

## Your Job

1. Escribe exactamente lo que especifica el task (los dos casos, nada más).
2. Ejecuta el comando y archiva el rojo literal en los dos ficheros indicados.
3. NO escribas la implementación (eso es el Task 2, otro dispatch).
4. NO commitees (el commit es del Task 2).
5. Auto-revisa.
6. Reporta.

Work from: /home/ajujo/Lab/Workspace/dm-agent

SCOPED_TEST_COMMANDS: python -m pytest tests/test_aventura_eventos.py -q

Run ONLY this command for verification. Never run a repo-wide suite, linter, or type-checker.

TEST_CONTRACT:
- Test: tests/test_aventura_eventos.py
- comando: `python -m pytest tests/test_aventura_eventos.py -q`
- via: tests/test_aventura_eventos.py
Los tests llaman al seam `via:` directamente, no a un wrapper ni a los internals de detrás.
Crea `tests/test_aventura_eventos.py` exactamente en esa ruta.

**While you work:** si encuentras algo inesperado o ambiguo, pregunta; no adivines.

## Code Organization

- Sigue la estructura del plan: UN fichero nuevo, `tests/test_aventura_eventos.py`.
- No creees módulos auxiliares, fixtures en ficheros separados, ni helpers genéricos.
- Sigue el patrón de los bancos de R1-02 (`tests/test_aventura_*.py`).

## When You're in Over Your Head

Es correcto parar y decir que es demasiado difícil. Reporta `BLOCKED` o `NEEDS_CONTEXT` con
qué te falta y qué intentaste.

## Before Reporting Back: Self-Review

- Completitud: ¿los dos casos están, con todos los asertos que pide el task?
- Calidad: ¿nombres claros, estilo del repo (español), sin decorado?
- Disciplina: ¿cero alcance extra? ¿cero supresiones?
- Tests: ¿el banco falda por la razón correcta (nombre ausente, no typo ni colección rota)?
  ¿Cada negro abre con aserto de montaje?

## Report Format

- **Status:** `DONE` | `DONE_WITH_CONCERNS` | `BLOCKED` | `NEEDS_CONTEXT`
- Qué escribiste
- Comando ejecutado y salida observada (literal)
- Test contract: una línea por comando de SCOPED_TEST_COMMANDS — `met` (exit 0; última línea
  pegada) o `unmet <razón>`; una línea por `via:` — `met <test file:line>` o `unmet <razón>`.
  Cualquier `unmet` ⇒ `DONE_WITH_CONCERNS`. (Aquí el rojo es el resultado ESPERADO: reporta
  `unmet <rojo esperado>` y aclara explícitamente que es el rojo de TDD archivaldo, no un
  fallo de ejecución.)
- Ficheros cambiados
- Hallazgos de auto-revisión
- Problemas o preocupaciones, incl. cualquier evidencia archivada y su ruta
