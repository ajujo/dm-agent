# ADR-0007 — Contrato de regresión del baseline (R0-04)

**Estado:** Aceptada · **Fase:** R0.4 · **Spec:** `doc/specs/2026-09-10-r0-04-contrato-regresion-baseline.md` (v5 + errata R0-04-E1)

## Contexto

R0-03 dejó el ticket siguiente: hacer falsificable la suite de regresión sin
congelar el número de tests. El riesgo central (lección de R0-03): una guarda
basada en listas manuales ("ficheros conocidos", "flags que recuerdo") se pudre
en silencio — añadir un fichero nuevo no rompe nada, borrar uno tampoco, porque
la lista no lo nombraba.

## Decisión

**O no empeora o se para.** La suite y sus guardas son *mono-tonos*: cualquier
cambio debe ser neutro (verde) o abortar (rojo). No existe el estado "degradado
en silencio". Concretamente:

1. **Universos derivados, nunca enumerados.** El conjunto de tests sale del AST
   (`scripts/_regreso/descubrimiento.py`); los helpers protegidos por su cierre
   transitivo; las directivas `# noqa` por extracción tokenizada; los ficheros
   de guarda por glob. Ningún test ni guarda contiene una lista manual de "sitios
   conocidos": añadir u omitir un miembro hace rojo automáticamente.

2. **La línea base (`tests/_regreso/linea_base.jsonl`) es append-only.** Cada
   `def test_*` tiene una entrada con métricas AST (comprobaciones, aserciones,
   raises, llamadas a helpers, parámetros). El motor diferencial
   (`diferencial.py`) clasifica cada id en: `nuevo` (verde), `sin_cambio`
   (verde), `cambiado_no_debil` (verde), `debilitado` (rojo), `ausente` (rojo),
   `retirada_reintroducida` (rojo). Borrar una def exige registrarla en
   `retiradas.jsonl` vía `scripts/retirar_prueba.py`; reintroducirla es rojo.

3. **Legalidad de `# noqa` por evidencia independiente (DEF-1).** Zona A
   (`tests/**`, `scripts/_regreso/**`) tolera cero directivas. Zona B tiene un
   inventario congelado (`NOQA_ZONA_B`, multiconjunto) y cada directiva debe ser
   justificada *independientemente*: Ruff re-diagnostica el código en la línea
   exacta con `--ignore-noqa` (o AST para re-exports F401). Mover una directiva
   a una línea sin diagnóstico — o eliminar su causa de forma que Ruff deje de
   diagnosticarla — hace falso el contrato.

4. **Verificador no-pytest (`scripts/check_linea_base.py`).** Espejo de
   `check_perfil.py`: `validar_linea_base(raiz) -> list[str]` in-process, sin
   subprocess en la lógica; CLI con salidas 0/1/2. Cinco condiciones: (1) base
   ausente/vacía; (2) no parsea estrictamente; (3) id duplicado; (4) dirección
   I-6 violada; (5) ausente alguno de los ficheros de guarda — cuyo universo se
   **deriva** por glob (`scripts/_regreso/*.py`, entrypoints, `tests/test_regresion_*.py`),
   no por lista. Cableado en `check:` del Makefile como target `check-regresion`.

5. **Configuración pytest mono-tona (I-4).** Claves de `[tool.pytest.ini_options]`
   contra tabla permitida; `addopts` con whitelist por token (un flag no listado
   cae, no hace falta recordarlo); sin config rival; hooks de conftest contra
   inventario vacío; ignorados ruff que alcancen a `tests/**` prohibidos.

6. **Auditoría de supresión por AST (I-3, Wave D).** Cuatro familias de
   construcción de supresión en `tests/**` son rojas por estructura: marcadores
   (`skip`/`skipif`/`xfail`), llamadas (`pytest.skip`/`importorskip`/`exit`/
   `abort`/`xfail`), API de
   warnings desde el código (`simplefilter`/`filterwarnings`/`resetwarnings`/
   `catch_warnings`/`mark.filterwarnings`) y ejecución de subprocesos
   (`subprocess.*`/`os.system`/`os.popen`/`os.spawn*`/`os.exec*`/`pty.spawn`/
   `asyncio.create_subprocess*`). El auditor (`scripts/_regreso/supresion.py`)
   recorre el AST de `tests/**`; no hay lista de tests silenciados. Cableado en
   `validar_linea_base` como condición I-3. `pytest.fail` NO es supresión (es una
   comprobación de fallo esperado). `unittest.skip` está fuera de alcance (el
   contrato audita idomas de pytest en `tests/**`).

7. **Registro estructural de reglas (I-8, Wave D).** Cada regla del regresor es
   un `dataclass` congelado con `negro` y `blanco` obligatorios por construcción
   (`TypeError` en import si faltan). El conjunto se deriva por
   `dataclasses.fields(ReglasR004)`; el test K3 exige igualdad exacta de
   conjuntos y ejecuta cada negro (debe disparar) y cada blanco (no debe).
   Corrige el F3 de la primera pasada (comparación ≥ contra constante a mano).

8. **Candado de paridad en `materializar` (I-1, Wave D).**
   `materializar(raiz)` ejecuta `verificar_paridad` (AST vs
   `pytest --collect-only`) antes de escribir la línea base: una discrepancia
   aborta. Materializar sobre un descubrimiento ciego congelaría el bug de v1.
   Los tests de refutación usan `chequear_paridad=False` porque mutan el árbol
   sintético (la paridad se verifica sobre el árbol real en
   `test_regresion_paridad.py`).

9. **I-7a/I-7b para los cuatro universos (Wave D).** El motor diferencial
   (`evaluar_miembros`) cubre helpers, fixtures y hooks además de tests:
   desaparición sin retirada es `ausente` (rojo) y debilitamiento (métricas AST
   caen) es `debilitado` (rojo). Las métricas se calculan sobre los nodos AST
   directamente, no solo sobre las entradas del descubrimiento: un helper
   vaciado a `pass` se detecta como debilitado aunque ya no cumpla los criterios
   de "helper" del descubrimiento.

10. **Condiciones de silencio y sombra + cond5 por cierre de imports (Wave E).**
    La segunda pasada de revisión refutó, con inyección reproducible, tres
    afirmaciones del auto-reporte de la ola D (heredadas por el orquestador sin
    verificar). Cerradas:
    - `_condicion_silencio` (verificador): Zona A (`tests/**`,
      `scripts/_regreso/**`) sin ningún `# noqa`, y toda directiva de Zona B
      dentro de `NOQA_ZONA_B` **y** re-diagnosticada por Ruff en su línea (DEF-1),
      siempre contra el **árbol real** (una copia que excluyera `tests/` haría la
      guarda decorativa). Es el invariante fundacional de §8: el código del
      contrato no puede silenciarse.
    - `_condicion_sombra`: ningún `tests/**` con stem en `MODULOS_PROHIBIDOS_EN_TESTS`
      (tabla) — `tests/dm_agent.py` ya no tapa el paquete (§7).
    - Condición 5 por **cierre de imports por AST**: las raíces son cualquier test
      que importe `scripts._regreso` + los entrypoints; borrar **cualquiera** de los
      11 módulos de guarda deja de resolver el import y pone cond5 rojo bajo el
      gate aislado (antes solo saltaba al reintenta `pytest` el import).
    - addopts: `--co`/`--collect-only` fuera de la whitelist (desactivaban la
      ejecución con una línea); `--strict-markers` y el `"error"` de
      `filterwarnings` pasan a ser obligatorios (perderlos es reducción, I-4/§14.3).
    - `pytest.exit`/`abort`/`xfail` entran en la familia 2 de I-3.

## Errata R0-04-E1 — el cardinal no es normativo

La spec v5 fijaba "1264 entradas" (§2/§5/§12) y "1381 passed" (cabecera). Ambas
son observaciones del árbol al redactar la spec, **no invariantes**: tratarlas
como tales contradice el propio §6/§14 (prohibido fijar un total de tests). La
línea base se materializa desde el descubrimiento estructural real cuando el
conjunto de tests propio de R0-04 queda estable; crecer el árbol es libre,
degradar un elemento protegido es rojo, y **no existe ninguna aserción de número
total** de tests en el código. Los cardinales 1264/1381 se preservan en la spec
como historia, marcados no normativos.

## Nota: `make check` vs los cuatro gates (deuda R0-02)

Los cuatro gates normativos del repo son `pip install -e .[dev] && pytest`,
`ruff check .`, `ruff format --check .` y `mypy src/dm_agent`. El target
`make check` solo cubre `lint test check-config check-regresion`: **no** corre
`ruff format --check .` ni `mypy`. Esas dos ordenes ya son gates del repo (se
ejecutan completas en cada cierre de fase); su ausencia en `make check` es
**deuda heredada achacable a R0-02** (`docs/PLAN_FASES.md:23-26` las exige),
fuera de scope de R0-04 por decisión explícita de la spec (§I-5/§16).
Recomendación: un `chore:` refs R0-02 que añada ambas dependencias a `check:`.

## Límites honestos (H.1–H.9)

- **H.1** — un `try/except` que traga en una tool no está guardado por este
  contrato (lo cubre la auditoría de mutación R0-03).
- **H.3 / R-7** — el verificador se auto-exime: `git rm scripts/check_linea_base.py`
  deja el gate sin gate y no es detectable sin CI externo. Desde la Wave E la
  condición 5 **sí** cubre la desaparición de **cualquier** módulo de guarda
  (cierre de imports AST) o de un test de contrato; lo que **no** cubre es la
  eliminación total del ejecutor (borrar el propio verificador).
- **R-1** — el contrato es falsificable por regeneración: quien controla
  `actualizar_linea_base.py` puede reescribir la base. Mitigado por append-only
  + refutación documentada, no eliminado.
- Los demás límites (H.2, H.4–H.9) se enumeran en la spec §7; ninguno se cierra
  con este ADR.

## Notas de revisión Standards (olfatos aceptados y rechazados)

La pasada de Standards (eje AGENTS.md + baseline de Fowler) aplicó correcciones
reales y rechazó un par de juicio. Registradas para auditoría:

- **Aceptadas**: anotación de tipo (`dict[str, callable]` → `Callable[...]`,
  latente por `from __future__ import annotations`); `Mysterious Name`
  (`_condicion_1_y_2` evaluaba 1-2-3 → `_condiciones_1_a_3`); `Duplicated Code`
  (cuatro auditores I-3 idénticos → un cuerpo común); `Feature Envy` (diferencial
  accedía a `_privados` de descubrimiento → API pública); `Data Clump` (cinco
  métricas re-declaradas → fuente única `descubrimiento.METRICAS`).
- **Rechazada (`Speculative Generality` en `paridad.verificar_paridad`)**: los
  parámetros `n_ast_inyectado`/`fuerza_salida_vacia`/`fuerza_rc` parecian
  generalidad especulativa, pero **los tres** los ejercitan negros reales que
  prueban que la paridad aborta ante salida vacía / rc!=0 / discrepancia. No son
  característisticas para una necesidad que la spec no tenga: son el seam
  inyectable de esa guarda concreta. Reescribirlos a monkeypatch de
  `subprocess.run` no gana comportamiento y toca tests que sostienen I-1. Se
  aceptan como seam documentado (análogo a la inyección de dependencias), no como
  deuda.

## Revisión de conformidad (bloqueo 1/2 y notas N1–N5)

Un tercer revisor (conformidad end-to-end §14/§7/§13) encontró, con inyección,
dos no-conformidades **que la suite verde ocultaba** — exactamente el anti-patrón
§0:

- **Bloqueo 1 — la base no cubría los cuatro universos (I-7 inerte en
  producción).** `linea_base.jsonl` tenía solo entradas de tests (0 helpers, 0
  fixtures); borrar una fixture de `conftest.py` NO ponía rojo, porque
  `evaluar_miembros` recorre `set(base) − set(nodos)` y la base no listaba la
  fixture. El `test_refutacion_borrar_fixture_conftest` no lo veía porque regen-
  era en tmp antes de mutar. Causa raíz: `actualizar_linea_base.py` solo derivaba
  `descubrir_tests`. Arreglado: deriva los cuatro universos (igual que
  `materializar`); la base pasa a incluir los 9 helpers y 58 fixtures.
- **Bloqueo 2 — el suelo `n_comprobaciones ≥ 1` no aplicaba a defs registradas**
  (solo a `nuevo`): el bug de v3 que §6/§13 K11 decían corregir. Dos tests del
  propio R0-04 lo violaban con `sin_cambio` verde. Añadido el suelo a la rama
  registrada de `evaluar_diferencial` y `evaluar_miembros`, y arreglados los dos
  tests. **Segunda vuelta**: el negro del suelo era decorativo para la rama nueva
  (el único test usaba base=1→actual=0, que dispara por degradación antes que por
  el suelo). Añadido `test_registrada_base_cero_actual_cero_suelo` (base=0,
  actual=0) que sí refuta la rama: neutralizar el suelo en `evaluar_diferencial`
  lo hace fallar.
- **N1/N2 — auto-exención de config.** Las guardas de `addopts`/hooks vivían en
  pytest; un `--co` en addopts o un hook con filtro selectivo desactivaban la
  ejecución *de los propios tests que los comprueban*. Añadido
  `_condicion_config` al verificador (corre `violaciones`, 0 subprocess, **fuera**
  de pytest): ahí sí se detecta. Clave obligatoria `CLAVES_OBLIGATORIAS`.
- **N3 — `pytestmark` ciego**: `descubrir_marcadores` solo veía decorators de
  función; ahora lee también la asignación `pytestmark` (módulo y lista).
- **N4 — cardinal de `NOQA_ZONA_B`**: §14.5 «exactamente los 5» era observación
  histórica como 1264/1381; errata E1.b fija el invariante real (0 en Zona A,
  congelación por `==`), no el recuento.
- **N5 — K15 blancos**: añadido un test contra el fichero real
  `test_auditoria_rutas_mutacion.py` (0 directivas contadas), además de las
  reproducciones sintéticas.
- **H.10 — autoexención por `testpaths`** (segunda vuelta): el verificador solo
  exigía que la clave `testpaths` existiera, no que su valor cubriera `tests`.
  `testpaths = ["tests/unit"]` dejaba fuera todas las guardas pytest-side con el
  verificador verde (misma clase que `--co`). `testpaths_reducido` lo cierra.
- **Huecos fixture↔helper #3/#4** (segunda vuelta): la clausura de helpers no
  sembraba desde fixtures (un helper llamado solo por una fixture era invisible)
  y `descubrir_fixtures` no contaba llamadas a helper en la métrica de la fixture
  (quitarle la llamada pasaba verde). Ambos cerrados; latentes hoy (0 fixtures del
  árbol llaman a un helper) pero con negro propio en tmp.
- **H.11 — exclusión por variable de conftest** (tercera vuelta):
  `collect_ignore`/`collect_ignore_glob`/`pytest_plugins` a nivel de módulo en un
  conftest excluyen (o inyectan) archivos de la pasada con el verificador verde —
  misma clase que `--co`/`testpaths`. `descubrir_exclusiones_conftest` +
  `exclusion_conftest` lo convierten en rojo; hoy ningún conftest real las usa.

**Corrección al mergear (scoping del walk).** El auditor de Zona B y el scan de
conftest rival usaban `raiz.rglob("*.py")` sin excluir worktrees/entornos
anidados. Al mergear, un `.worktrees/<rama>/` coexistente hacia que el auditor
viera las copias de sus propios scripts y las reportara como violaciones (16
falsos positivos). `DIRS_EXCLUIDOS_WALK` + `ruta_excluida` (por componente de
ruta) los excluyen; el verificador vuelve a verde con el worktree presente.

**Corrección al mergear (`pythonpath`).** Los tests de R0-04 importan
`scripts._regreso.*`, que solo es importable si el cwd está en `sys.path`. Bajo
`python -m pytest` funciona (el cwd entra), pero `make check` ejecuta `pytest`
pelado y rompia la importación de las guardas. Añadida `pythonpath = ["."]` al ini
y incluida en CLAVES_PERMITIDAS **y** CLAVES_OBLIGATORIAS (perderla deja las
guardas sin importar: es reducción real). `make check` queda verde end-to-end.

### Límite aceptado (doble diagnóstico, no falso verde)

Al **borrar** una fixture del árbol, `evaluar_diferencial` (I-6) y
`evaluar_miembros` (I-7) pueden marcarla `ausente` ambas, porque
`_ids_miembros_no_test` se calcula sobre el árbol actual. No es un falso verde
(disparan las dos); es redundancia de señal, no un hueco. Se prefiere redundancia
a el riesgo de que una sola guarda la vea.

## Consecuencias

- `src/dm_agent` no crece: todo vive en `scripts/` + `tests/`.
- La suite pasa a ser mono-tona por construcción, no por revisión humana.
- El costo de añadir un test nuevo es cero (estado `nuevo`, verde).
- El costo de borrar/debilitar uno es rojo inmediato con la métrica exacta.
