# R1-02 — Metadatos y ciclo de vida de `Aventura`: plan de implementación

> **REQUIRED SUB-SKILL:** Use the subagent-driven-development skill to implement this plan task-by-task.

**Goal:** Añadir el esquema `Aventura` con su ciclo cerrado de seis estados y su persistencia bajo `aventuras/<aid>/meta.json`, sin ninguna tool invocable y sin tocar el contenedor `Campaña`.

**Architecture:** `src/dm_agent/esquemas/aventura.py` aporta el modelo versionado, el `StrEnum` de estados y la tabla de aristas (`es_transicion_legal`, pura). `GestorEstado` es el único dueño del fichero: `escribir_meta_aventura_por_texto` es su escritor crudo; `cargar_aventura` (`Aventura | None` + `ErrorEstadoInvalido`), `listar_aventuras`, `aventuras_ilegibles` (`list[Path]`) y `estado_en_crudo_aventura` (peek pre-esquema) son lectura. `GestorTransiciones` añade los dos únicos mutadores con evento (`guardar_aventura`, `cambiar_estado_aventura`) reutilizando `_preparar`/`_validar`/`_abrir`/`_commit` sin modificarlos. Ninguna tool, ningún puntero en `Campaña`, ninguna migración.

**Tech Stack:** Python 3.11, pydantic v2 (`pydantic>=2.6`, sin pin: la versión instalada deriva entre mediciones), pytest, ruff, mypy. Sin dependencias nuevas (`AGENTS.md §12`).

**Spec:** `doc/specs/2026-09-14-r1-02-aventura-ciclo-vida.md`

**Verification:** `conda activate rpg && pip install -e .[dev] && pytest && ruff check . && ruff format --check . && mypy src/dm_agent && python scripts/check_perfil.py && python scripts/check_linea_base.py && make check`

**Ticket:** R1-02

---

## Reglas de ejecución de este plan (no negociables)

Estas reglas salen de las refutaciones N-7, N-8, N-9 y F3-10 de la SPEC §17 y §9.0. Un
implementador que las ignore reproduce los tres bloqueantes de la trayectoria.

1. **Ninguna sonda dentro del repo.** Toda copia de `src/`+`tests/` para refutar va bajo
   `/tmp`. Causa verificada: `SRC` (`tests/test_auditoria_rutas_mutacion.py:48`) y los
   walks `raiz.rglob("*.py")` ven **dos** definiciones de un escritor inyectado y
   producen rojos sin violación (N-8). `git status --porcelain` limpio **no** prueba que
   el árbol esté limpio: `storage/` y `.scratch/` están gitignorados.
2. **Prohibido el reemplazo global ciego de los dos dict literals.** Los sitios 4 y 5 de
   §9 son el mismo `assert` byte a byte en `:1141` (BLANCO de guarda) y `:2648` (NEGRO).
   `grep -n "_escritores_sin_evento_por_escritor() == {"` devuelve las dos líneas y
   `count(dict_literal) == 2`. Cada edición va anclada a su función contenedora (F3-10).
3. **Ningún commit del plan puede dejar la suite arquitectónica roja.** El rojo se
   demuestra por guarda con su artefacto (N-1, N-5, F3-10), no con un commit intermedio
   roto (N-9). Cada wave de abajo nombra su punto exacto de vuelta al verde.
4. **Cifras de referencia para no auto-engaños:** el árbol de auditoría entrega **54**
   defs. Con solo el escritor inyectado: `3 failed, 51 passed`. Con las seis ediciones de
   §9: `54 passed`. Con el negro nuevo de la Wave 0 además: `55 passed`. Cualquier otra
   cifra significa que la sonda está midiendo otro árbol.
5. **Límites duros de alcance:** `VERSION_ESQUEMA_CAMPAÑA` sigue en `1`;
   `Campaña.model_fields` sigue siendo `{id, nombre, creado_en, version_schema}`; no se
   crea `scripts/migraciones/`; no se crea ningún fichero en `src/dm_agent/herramientas/`;
   no se tocan `_preparar`, `_validar`, `_abrir`, `_texto_pendiente`, `_commit`,
   `reparar`/`_reparar`, `_ruta_del_pendiente`, `_escribir_referencia`,
   `_validar_referencia`, `existe_campaña`, `crear_campaña_si_no_existe`, `storage/**`.
6. **La garantía anti-doble-`activa` es por tests, no estructural** (SPEC §14 R-9/R-10 y
   §18.9). Ninguna tarea de este plan introduce bloqueo de concurrencia, índice,
   `activo.json` ni caché del peek. Convertirlo en guarda estructural sería reabrir
   R0-03 y está fuera de alcance.

## Mapa de waves

| wave | contenido | nace rojo | punto exacto de vuelta al verde |
|---|---|---|---|
| **W0** | negro G-L de la meta de aventura | el negro nuevo, por ausencia de la marca | final de Tarea 2 **no**: vuelve al verde en **Tarea 4, paso 3** (mismo commit de wave que añade el escritor). W0 commitea roja solo si se commitea aparte → **W0 no commitea solo**: se comitea con W2 |
| **W1** | esquema `Aventura` + ciclo | `tests/test_aventura_esquema.py` (error de recolección) | final de Tarea 3, paso 4 (mismo commit) |
| **W2** | escritor crudo + **5 sitios / 6 ediciones** | N-1 y N-5 como artefactos medidos; el negro de W0 | final de Tarea 4, paso 6 → `55 passed` en el árbol de auditoría (mismo commit) |
| **W3** | serializador + cuatro lectores + peek | `tests/test_aventura_gestor.py` | final de Tarea 5, paso 4 (mismo commit) |
| **W4** | `GestorTransiciones` + T-16/T-17 | `tests/test_aventura_transicion.py`, con T-16/T-17 escritos antes que el paso 2b | final de Tarea 6, paso 6 (mismo commit) |
| **W5** | documentación, ADR-0009, backlog | ninguno | final de Tarea 7, paso 4 (gates completos) |

**Ninguna wave commitea con la suite de auditoría roja.** W0 es la única con un test rojo
al terminar su tarea, y por eso **no commitea de forma independiente**: su negro entra en
el mismo commit que el escritor que lo satisface (Tarea 4). Su rojo se conserva como
**artefacto** (`N-3`/`N-4` en la SPEC §17), que es el criterio de separabilidad de C-17.

---

## Wave 0 — guarda arquitectónica para el escritor nuevo

Solo: el negro no puede commitearse solo; viaja con Task 4.

### Task 1: Negro de G-L para `escribir_meta_aventura_por_texto`

**TDD scenario:** New feature — full TDD cycle (guarda estática: el rojo es la ausencia de la marca).

**Spec:** doc/specs/2026-09-14-r1-02-aventura-ciclo-vida.md § "11.4 Pruebas de auditoría" L1231-L1231, § "13.2 Regla de sonda" L1369-L1369, § "17. Refutaciones ejecutadas durante el diseño" L1500-L1500

**Files:**
- Modify: `tests/test_auditoria_rutas_mutacion.py`

- [ ] **Step 1: Escribir el negro, con su aserto de montaje**

  Copiar la forma del hermano de R1-01 (`:2815-2835`): `_montar_copia(tmp_path)` + escribir
  el módulo `_negro_*.py` **dentro de la copia** + asertar el **conjunto** de marcas +
  asertar que el árbol real está limpio. No existe helper de inyección de tools: se usa
  `(copia / "herramientas/_negro_aventura.py").write_text(...)`. El helper del conjunto de
  marcas es el que fija la SPEC §9 (`{(_modulo(v), _marca(v)) ...}`), no
  `_pareja_de_marca`.

  ```python
  def test_gl_refuta_una_tool_que_escribe_meta_aventura(tmp_path: Path) -> None:
      """Negro: una tool escribe `aventuras/<aid>/meta.json` sin evento → 1 marca."""
      copia = _montar_copia(tmp_path)
      assert "escribir_meta_aventura_por_texto" in _definiciones_de_escritores(copia)
      (copia / "herramientas/_negro_aventura.py").write_text(
          "def escribir(gestor, campaña_id, aventura_id, texto):\n"
          "    return gestor.escribir_meta_aventura_por_texto(campaña_id, aventura_id, texto)\n",
          encoding="utf-8",
      )
      assert {(_modulo(v), _marca(v)) for v in _auditar_copia(copia, {"GL"})} == {
          ("herramientas/_negro_aventura.py", "escribir_meta_aventura_por_texto")
      }
      assert _auditar_arbol({"GL"}) == []
  ```

  El primer `assert` es obligatorio: sin él, un montaje roto colapsa con `ValueError:
  nadie define el escritor … permiso huérfano` (`:510`) en vez de fallar como negro
  (artefacto **N-3** de la SPEC).

- [ ] **Step 2: Ejecutar el negro y registrar su rojo**

  Run: `python -m pytest tests/test_auditoria_rutas_mutacion.py -q -k refuta_una_tool_que_escribe_meta_aventura`
  Expected: FAIL — `AssertionError` en el aserto de montaje (`escribir_meta_aventura_por_texto` aún no existe en el árbol). **Este es el rojo esperado de W0 y se archiva como artefacto.**

- [ ] **Step 3: No commitear todavía**

  Esta tarea **no** termina en commit: dejaría el árbol de auditoría rojo, que es el
  defecto N-9 que la SPEC §13.1 reordenó para eliminar. El commit es el de la Tarea 4.

---

## Wave 1 — esquema `Aventura` y su ciclo

Solo: Task 2 escribe los tests; Task 3 los satisface — Tasks 2 y 3 comparten wave.

### Task 2: Tests de esquema (unidad)

**TDD scenario:** New feature — full TDD cycle.

**Spec:** doc/specs/2026-09-14-r1-02-aventura-ciclo-vida.md § "11.1 Pruebas de esquema" L1179-L1179, § "15. Criterios de aceptación falsables" L1446-L1446

**Files:**
- Create: `tests/test_aventura_esquema.py`

- [ ] **Step 1: Escribir E-1 … E-9**

  Nueve tests, cada uno con su aserción literal de §11.1. Los tres que no pueden fallar
  por construcción y por lo que se escriben con doble mita: **E-7** (bucle sobre
  `AventuraEstado × AventuraEstado`, **36** pares, contra un literal de **11** aristas
  legales **y** `len(aristas_legales) == 11`), **E-8** (parte AST: el cuerpo de
  `es_transicion_legal` no contiene ninguna `ast.Call` a `PRIMITIVOS_ATOMICOS`, `glob`,
  `open` ni `Path`, y **sí** referencia `TRANSICIONES_DE_AVENTURA`; parte conductual:
  llamada con un `GestorEstado` de raíz **inexistente** da el mismo resultado **y** cero
  ficheros creados), **E-9** (smoke de reexport `from dm_agent.esquemas import Aventura,
  AventuraEstado, TRANSICIONES_DE_AVENTURA, es_transicion_legal,
  VERSION_ESQUEMA_AVENTURA`, que mitiga R-5 porque ninguna guarda aserta `__all__`).

- [ ] **Step 2: Ejecutar y confirmar el rojo**

  Run: `python -m pytest tests/test_aventura_esquema.py -q`
  Expected: FAIL — `ModuleNotFoundError: dm_agent.esquemas.aventura` (error de recolección). Es el rojo de W1 y vive dentro del mismo commit que su verde.

### Task 3: `src/dm_agent/esquemas/aventura.py`

**TDD scenario:** New feature — minimal implementation to turn W1 green.

**Spec:** doc/specs/2026-09-14-r1-02-aventura-ciclo-vida.md § "A-1 — `Aventura` versiona y el gate vive en el modelo" L1602-L1602, § "A-2 — `id` == nombre de directorio y nombre simple" L1615-L1615, § "A-3 — ciclo cerrado, `ARCHIVADA` terminal" L1623-L1623, § "4. Diseño mínimo" L449-L449, § "6.1 Esquema" L558-L558, § "6.2 Ciclo y tabla de aristas" L618-L618, § "12. APIs afectadas" L1265-L1265, § "13. Archivos candidatos y orden TDD" L1280-L1280

**Files:**
- Create: `src/dm_agent/esquemas/aventura.py`
- Modify: `src/dm_agent/esquemas/__init__.py`

- [ ] **Step 1: Escribir el módulo**

  `VERSION_ESQUEMA_AVENTURA = 1`; `AventuraEstado(StrEnum)` con los seis valores
  (`borrador`, `generada`, `activa`, `pausada`, `completada`, `archivada`); `Aventura` con
  `extra="forbid"` y los siete campos de §6.1; `TRANSICIONES_DE_AVENTURA` con la tabla
  exacta de §6.2 y `ARCHIVADA: frozenset()`; `es_transicion_legal` como **pura** (solo
  consulta la tabla). Validadores: réplicas de `esquemas/campaña.py:47-77` (`_validar_id`,
  nombre simple de directorio), `:79-107` (`_validar_fecha` ISO-8601 con zona, también en
  lectura) y `:109-124` (`_validar_version`: `!= 1` aborta nombrando «migración»). Sin
  `actualizado_en`, sin puntero, sin campos de guión, sin `tono`/`mundo`/`nivel de juego`.

- [ ] **Step 2: Aritmética del ciclo, verificada y no supuesta**

  Run: `python -c "import itertools;from dm_agent.esquemas.aventura import *;E=list(AventuraEstado);P=list(itertools.product(E,E));L=[p for p in P if es_transicion_legal(*p)];print(len(E),len(P),len(L),len(P)-len(L))"`
  Expected: `6 36 11 25`. Si el cuarto número no es 25, la tabla está mal: **no** se ajusta el aserto de E-7 para que pase.

- [ ] **Step 3: Reexports en `esquemas/__init__.py`**

  Añadir los cinco nombres a la importación y a `__all__`. Ninguna guarda aserta
  `__all__` (R-5); por eso existe E-9.

- [ ] **Step 4: Ejecutar W1 y confirmar el verde**

  Run: `python -m pytest tests/test_aventura_esquema.py -q`
  Expected: PASS (9 passed). **Punto de vuelta al verde de W1.**

- [ ] **Step 5: Formato y lint de los ficheros de la tarea**

  Run: `ruff format src/dm_agent/esquemas/aventura.py src/dm_agent/esquemas/__init__.py tests/test_aventura_esquema.py && ruff check src/dm_agent/esquemas/aventura.py src/dm_agent/esquemas/__init__.py tests/test_aventura_esquema.py`
  Expected: sin diff tras re-ejecutar, 0 ofensas.

- [ ] **Step 6: Commit**

  ```bash
  git add src/dm_agent/esquemas/aventura.py src/dm_agent/esquemas/__init__.py tests/test_aventura_esquema.py
  git commit -m "feat: esquema Aventura con ciclo cerrado de seis estados

  Modelo versionado con gate de version_schema en el modelo, ciclo cerrado con
  11 aristas legales de 36 pares, ARCHIVADA terminal y alcanzable desde cualquier
  estado no archivado. Sin tool, sin puntero en Campaña, sin migración.

  Refs: #R1-02"
  ```

---

## Wave 2 — escritor crudo + los 5 sitios / 6 ediciones

Solo: único diff atómico — escritor, seis ediciones y negro de W0 en el mismo commit.

### Task 4: `escribir_meta_aventura_por_texto` y las seis ediciones de §9, en un solo diff

**TDD scenario:** Modifying tested code — the audit guards are the contract; run them first, then add the writer and the six edits in the same commit.

**Spec:** doc/specs/2026-09-14-r1-02-aventura-ciclo-vida.md § "A-4 — un solo escritor, universo derivado" L1632-L1632, § "A-10 — contrato R0-04 no se debilita" L1689-L1689, § "4. Diseño mínimo" L449-L449, § "9. Guardas: qué se pone roja al tocar qué" L942-L942, § "9.0 Los sitios 4 y 5: mismo literal estructural, papeles distintos" L964-L964, § "9.1 El sitio 5 y la fórmula de derivación" L1032-L1032, § "11.4 Pruebas de auditoría" L1231-L1231, § "13. Archivos candidatos y orden TDD" L1280-L1280, § "15. Criterios de aceptación falsables" L1446-L1446, § "17. Refutaciones ejecutadas durante el diseño" L1500-L1500

**Files:**
- Modify: `src/dm_agent/estado/gestor.py`
- Modify: `tests/test_auditoria_rutas_mutacion.py`

- [ ] **Step 1: Refutación N-1 (fila de tabla sin escritor en el árbol) y su artefacto**

  Sobre una copia en `/tmp` del árbol entregado, añadir **solo** la fila a
  `_ESCRITORES_SIN_EVENTO`.
  Run: `cd /tmp/<copia> && python -m pytest tests/test_auditoria_rutas_mutacion.py -q`
  Expected: FAIL `2 failed, 52 passed` con `Extra items in the right set: 'escribir_meta_aventura_por_texto'`. Guardar la salida: es la evidencia de que la fila del sitio 1 no es decorativa.

- [ ] **Step 2: Refutación N-5 (escritor en el árbol sin fila) y su artefacto**

  Sobre otra copia en `/tmp`, añadir **solo** la función a `GestorEstado` y las ediciones de
  los sitios 2 y 3, sin tocar los sitios 1, 4 ni 5.
  Run: `cd /tmp/<copia> && python -m pytest tests/test_auditoria_rutas_mutacion.py -q`
  Expected: FAIL `1 failed, 53 passed` con `Left contains 1 more item: {'aventuras/<aventura_id>/meta.json': {…}}` en el **blanco** `test_los_escalones_sin_log_no_decan_a_un_escritor_por_duplicado`. Este es el rojo del **sitio 4**, que es un blanco de guarda, no un negro.

- [ ] **Step 3: Refutación F3-10 (las seis ediciones menos el sitio 5) y su artefacto**

  Sobre otra copia en `/tmp`, aplicar los sitios 1, 2, 3 y 4 y **no** el 5.
  Run: `cd /tmp/<copia> && python -m pytest tests/test_auditoria_rutas_mutacion.py -q`
  Expected: FAIL `1 failed, 53 passed` en `test_ge1_refuta_un_escritor_sin_fila_en_la_tabla`. Esta refutación es la que la v4 no midió y la que demuestra que son **seis** ediciones y no cinco.

- [ ] **Step 4: Escribir el escritor crudo en `GestorEstado`**

  `escribir_meta_aventura_por_texto(self, campaña_id: str, aventura_id: str, texto: str) -> None`: resuelve la ruta con el dueño del fichero (`ruta_meta_aventura`, Tarea 5), crea el directorio y termina en `_escribir_json_atomico`. Terminar en un primitivo de `PRIMITIVOS_ATOMICOS` es lo que lo mete en el universo que G-E1 deriva; un escritor que no lo hiciera sería invisible a la guarda.

- [ ] **Step 5: Aplicar los 5 sitios / 6 ediciones, cada una anclada a su función**

  Prohibido el reemplazo global: los sitios 4 y 5 son el mismo literal. Verificado antes de editar:

  ```
  $ grep -n "_escritores_sin_evento_por_escritor() == {" tests/test_auditoria_rutas_mutacion.py
  1141:    assert _escritores_sin_evento_por_escritor() == {
  2648:    assert _escritores_sin_evento_por_escritor() == {
  ```

  | sitio | anclaje | edición |
  |---|---|---|
  | 1 | `_ESCRITORES_SIN_EVENTO = {` | fila `"escribir_meta_aventura_por_texto": "aventuras/<aventura_id>/meta.json",` |
  | 2 | `ESCRITORES_ESTADO_DE_CAMPAÑA = {` | `"escribir_meta_aventura_por_texto",` |
  | 3 | `assert len(ESCRITORES_ESTADO_DE_CAMPAÑA) == 5` | `== 6` |
  | 4 (BLANCO) | `def test_los_escalones_sin_log_no_decan_a_un_escritor_por_duplicado` | fila `"aventuras/<aventura_id>/meta.json": {"escribir_meta_aventura_por_texto"},` **dentro de esa función** |
  | 5 (NEGRO) | `def test_ge1_refuta_un_escritor_sin_fila_en_la_tabla` | el dict fijo pasa a derivación **dentro de esa función** |

  Edición 5, fórmula exacta (la de la v2 deja el test permanentemente rojo, N-7):

  ```python
  esperado = {patrón: {nombre} for nombre, patrón in _ESCRITORES_SIN_EVENTO.items()}
  assert len(esperado) >= 3  # aserto de cordura: la derivación no es vacía
  assert _escritores_sin_evento_por_escritor() == esperado
  ```

  **No se tocan** `:2612` (assert del **blanco** de G-E1, def `:2593`) ni `:2636`/`:2644`
  (comparaciones del negro): derivan solos de `set(_ESCRITORES_SIN_EVENTO)`.

- [ ] **Step 6: Ejecutar el árbol de auditoría y confirmar el verde de W2**

  Run: `python -m pytest tests/test_auditoria_rutas_mutacion.py -q`
  Expected: PASS — `55 passed` (54 del árbol entregado + el negro de W0). **Punto de vuelta al verde de W0 y W2; es el único commit que contiene ambas mitades de cada `==`.**

- [ ] **Step 7: Formato y lint de los ficheros de la tarea**

  Run: `ruff format src/dm_agent/estado/gestor.py tests/test_auditoria_rutas_mutacion.py && ruff check src/dm_agent/estado/gestor.py tests/test_auditoria_rutas_mutacion.py`
  Expected: sin diff tras re-ejecutar, 0 ofensas.

- [ ] **Step 8: Commit (incluye el negro de W0)**

  ```bash
  git add src/dm_agent/estado/gestor.py tests/test_auditoria_rutas_mutacion.py
  git commit -m "feat: escritor crudo de la meta de aventura y sus guardas

  Un único escritor para aventuras/<aid>/meta.json, declarado en los 5 sitios /
  6 ediciones que las guardas de R1-01 exigen. El sitio 4 es el blanco de
  test_los_escalones_sin_log_no_decan_... (cada patrón tiene exactamente un
  escritor); el sitio 5 pasa a derivación. Incluyen el negro de G-L y las tres
  refutaciones medidas (N-1, N-5, F3-10).

  Refs: #R1-02"
  ```

---

## Wave 3 — serializador, lectores y peek

Solo: Task 5 es la única tarea de W3.

### Task 5: Lectura del fichero en `GestorEstado`

**TDD scenario:** New feature — full TDD cycle.

**Spec:** doc/specs/2026-09-14-r1-02-aventura-ciclo-vida.md § "A-2 — `id` == nombre de directorio y nombre simple" L1615-L1615, § "A-6 — una sola autoridad por dato" L1653-L1653, § "A-7 — el universo es el sistema de ficheros" L1662-L1662, § "A-11 — garantias honestas (peek y bloqueo proporcional)" L1701-L1701, § "4. Diseño mínimo" L449-L449, § "6.3 Propiedad de cada dato" L665-L665, § "6.4 Lectura con dos salidas" L677-L677, § "7.3 Lectura, carga y reanudación" L868-L868, § "7.4 Persistencia" L885-L885, § "11.2 Pruebas de gestor" L1193-L1193, § "12. APIs afectadas" L1265-L1265, § "13. Archivos candidatos y orden TDD" L1280-L1280, § "15. Criterios de aceptación falsables" L1446-L1446

**Files:**
- Modify: `src/dm_agent/estado/gestor.py`
- Create: `tests/test_aventura_gestor.py`

- [ ] **Step 1: Escribir G-1 … G-9**

  Los dos que no pueden fallar por construcción, con sus dos mitades: **G-3** (meta válida en `aventuras/av-1/` carga; la misma meta con `"id": "av-1"` escrita en `aventuras/otra/` lanza `ErrorEstadoInvalido` nombrando la disonancia; y `cargar_aventura(cid,"av-1")` sin fichero devuelve `None` **sin** excepción); **G-9** (los cuatro casos del peek + la prueba de que no es una segunda fuente: cero escrituras tras llamarlo, y su valor para una meta sana coincide con `cargar_aventura(...).estado`). **G-6** incluye el aserto de que `aventuras/indice.json` **no** existe.

- [ ] **Step 2: Ejecutar y confirmar el rojo**

  Run: `python -m pytest tests/test_aventura_gestor.py -q`
  Expected: FAIL — `AttributeError: 'GestorEstado' object has no attribute 'ruta_meta_aventura'`. Rojo de W3, dentro del mismo commit que su verde.

- [ ] **Step 3: Implementar el serializador y los cinco lectores**

  `texto_aventura_persistido(aventura) -> str` (único serializador, `indent=2`, junto al dueño del fichero); `ruta_meta_aventura`; el escritor de la Tarea 4 pasa a resolver la ruta con este; `_texto_aventura_validado` como réplica de `_texto_meta_validado` (`gestor.py:95-107`): **renombra** `ValidationError` → `ErrorEstadoInvalido`, no añade política de versión; `cargar_aventura` → `Aventura | None` (ausencia = `None`; ilegible = `ErrorEstadoInvalido`; disonancia de `id`/`campaña_id` = `ErrorEstadoInvalido`); `listar_aventuras` (glob ordenado, descarta ilegibles); `aventuras_ilegibles` → **`list[Path]`** (no `str`: el paso 2b compara contra `ruta_meta_aventura` y pasa la ruta al peek, que hace `read_text()`); `estado_en_crudo_aventura(ruta: Path) -> str | None` — `json.loads(read_text)`, `crudo["estado"]` **solo** si el documento es `dict` y el valor es `str`, `None` ante `JSONDecodeError`/`UnicodeDecodeError`/`OSError`/no-`dict`/ausente. Prohibido cachear el peek o la denuncia (violaría A-6).

- [ ] **Step 4: Ejecutar W3 y confirmar el verde**

  Run: `python -m pytest tests/test_aventura_gestor.py tests/test_auditoria_rutas_mutacion.py -q`
  Expected: PASS. **Punto de vuelta al verde de W3.** El árbol de auditoría debe seguir en `55 passed`: los cinco lectores y `texto_aventura_persistido` **no** entran en ningún universo derivado (no llaman a un primitivo y `estado_en_crudo_aventura` no casa con `_VERBO_ESCRITOR`); si alguno aparece en el universo de G-E1, se ha hecho terminar un lector en un primitivo de escritura.

- [ ] **Step 5: Formato y lint de los ficheros de la tarea**

  Run: `ruff format src/dm_agent/estado/gestor.py tests/test_aventura_gestor.py && ruff check src/dm_agent/estado/gestor.py tests/test_aventura_gestor.py`
  Expected: sin diff tras re-ejecutar, 0 ofensas.

- [ ] **Step 6: Commit**

  ```bash
  git add src/dm_agent/estado/gestor.py tests/test_aventura_gestor.py
  git commit -m "feat: lectura de la meta de aventura con ausencia e ilegibilidad distinguibles

  Dos salidas como el resto del repo (None == sin fichero, ErrorEstadoInvalido ==
  no lo entiendo), glob tolerante con canal de denuncia aparte y peek pre-esquema
  del mismo fichero. Aventuras_ilegibles devuelve Path, no str.

  Refs: #R1-02"
  ```

---

## Wave 4 — transiciones, ciclo y anti-doble-`activa`

Solo: Task 6 es la única tarea de W4.

### Task 6: `guardar_aventura`, `cambiar_estado_aventura` y el paso 2b

**TDD scenario:** New feature — full TDD cycle, with T-16/T-17 written before the blocking predicate they test.

**Spec:** doc/specs/2026-09-14-r1-02-aventura-ciclo-vida.md § "A-3 — ciclo cerrado, `ARCHIVADA` terminal" L1623-L1623, § "A-5 — `estado` es critico y solo se mueve con >=1 evento" L1644-L1644, § "A-6 — una sola autoridad por dato" L1653-L1653, § "A-9 — ningun token de ruta nuevo en la tabla del conmutador" L1678-L1678, § "A-11 — garantias honestas (peek y bloqueo proporcional)" L1701-L1701, § "4. Diseño mínimo" L449-L449, § "6.3 Propiedad de cada dato" L665-L665, § "7.1 Creación" L768-L768, § "7.2 Ciclo" L786-L786, § "7.5 Fallo y recuperación" L893-L893, § "8. Eventos" L919-L919, § "11.3 Pruebas de transición" L1207-L1207, § "12. APIs afectadas" L1265-L1265, § "13. Archivos candidatos y orden TDD" L1280-L1280, § "15. Criterios de aceptación falsables" L1446-L1446

**Files:**
- Modify: `src/dm_agent/estado/transicion.py`
- Create: `tests/test_aventura_transicion.py`

- [ ] **Step 1: Escribir T-1 … T-17, con T-16 y T-17 antes que la implementación del paso 2b**

  **T-16** dos casos, dos mecanismos: meta ilegible con peek `None` (JSON roto) y meta ilegible con peek `"activa"` (JSON **válido** + `version_schema: 99`) → `TransicionInterrumpida` nombrando la ruta, cero escrituras. **T-17**: meta **JSON válida** que declara `"estado":"archivada"` pero rechazada por el esquema por otra causa → aparece en `aventuras_ilegibles`, **no bloquea**, y la segunda se activa. **T-6** itera las **25** ilegales y aserta bytes idénticos, cero eventos y cero pendiente. **T-13** lee la `ruta_rel` del `transicion_pendiente.json` **de disco** (`target` abre en `transicion.py:1085`, `"ruta_rel"` en `:1086`) y comprueba que apunta al fichero escrito y que su sha es la `huella` del propio pendiente.

- [ ] **Step 2: Ejecutar y confirmar el rojo**

  Run: `python -m pytest tests/test_aventura_transicion.py -q`
  Expected: FAIL — `AttributeError: 'GestorTransiciones' object has no attribute 'guardar_aventura'`. Rojo de W4.

- [ ] **Step 3: Implementar `ESCRITOR_AVENTURA` y `guardar_aventura`**

  `ESCRITOR_AVENTURA = "aventuras"` **informativo**, **fuera** de `ESCRITORES_ESTADO` y de `ESCRITORES_AUTORIZADOS`. `guardar_aventura` en el orden de §7.1: `_preparar` → destino desde `aventura.id` → rechazar si existe → rechazar `estado != BORRADOR` → `_validar` con el **texto del candidato** → `_abrir` con `ruta_rel=f"aventuras/{id}/meta.json"` y `_huella(texto)` → escribir → `_commit` → recargar. Evento `aventura_creada` con `datos={"nombre":…, "estado":"borrador"}`.

- [ ] **Step 4: Implementar `cambiar_estado_aventura` con el paso 2b proporcional**

  Orden de §7.2. El paso 2b: `propia = ruta_meta_aventura(...)`; `ilegibles = [r for r in aventuras_ilegibles(cid) if r != propia]` (`Path` vs `Path`); `sospechosas = [r for r in ilegibles if estado_en_crudo_aventura(r) != "archivada"]` → `TransicionInterrumpida` nombrando rutas, cero escrituras; luego `activas` desde `listar_aventuras` (excluida la propia) → `TransicionInterrumpida` nombrando el conflicto. Después `_preparar`, guarda de ciclo con `es_transicion_legal`, `model_copy` (que **no** revalida: la validación vive solo en `_validar`), `_validar` del **candidato**, `_abrir`, escritura, `_commit`. Evento `aventura_estado_cambiado` con `datos={"desde":…,"hacia":…}`. Prohibido cualquier bloqueo, índice o caché: la garantía es por tests.

- [ ] **Step 5: Verificar el ciclo conmutable y la unicidad**

  Run: `python -m pytest tests/test_aventura_transicion.py -q -k "aristas or activa or ilegible"`
  Expected: PASS con las 11 aristas legales conmutadas (1 evento cada una), las 25 ilegales rechazadas con bytes idénticos, T-16 en sus dos casos y T-17 blanco.

- [ ] **Step 6: Ejecutar W4 y confirmar el verde**

  Run: `python -m pytest tests/test_aventura_transicion.py tests/test_auditoria_rutas_mutacion.py -q`
  Expected: PASS. **Punto de vuelta al verde de W4.** El árbol de auditoría sigue en `55 passed`: `guardar_aventura`/`cambiar_estado_aventura` no entran en `mutadores` (G-B1), no casan con `_VERBO_ESCRITOR` (G-L) ni son escalones sin log (R3).

- [ ] **Step 7: Formato y lint de los ficheros de la tarea**

  Run: `ruff format src/dm_agent/estado/transicion.py tests/test_aventura_transicion.py && ruff check src/dm_agent/estado/transicion.py tests/test_aventura_transicion.py`
  Expected: sin diff tras re-ejecutar, 0 ofensas.

- [ ] **Step 8: Commit**

  ```bash
  git add src/dm_agent/estado/transicion.py tests/test_aventura_transicion.py
  git commit -m "feat: transiciones de aventura con ciclo cerrado y unicidad de activa

  guardar_aventura y cambiar_estado_aventura, únicos mutadores con >=1 evento.
  El paso 2b bloquea por peek != archivada: una meta ilegible que no alcanza a
  decir su estado no puede responder 'no hay ninguna activa'. Sin concurrencia:
  la garantía anti-doble-activa es por tests (R-9/R-10).

  Refs: #R1-02"
  ```

---

## Wave 5 — documentación, ADR y gates

Solo: Task 7 es la única tarea de W5.

### Task 7: Documentación normativa y cierre

**TDD scenario:** Trivial change — documentación sin código de producto; el gate es la verificación completa.

**Spec:** doc/specs/2026-09-14-r1-02-aventura-ciclo-vida.md § "A-8 — `meta.json` de campana no se toca" L1671-L1671, § "A-10 — contrato R0-04 no se debilita" L1689-L1689, § "0. Alcance canónico demostrado" L151-L151, § "4. Diseño mínimo" L449-L449, § "5. Decisión: `Campaña` **no** gana `aventura_activa_id` en R1-02" L518-L518, § "9. Guardas: qué se pone roja al tocar qué" L942-L942, § "10. Qué **no** cambia" L1130-L1130, § "11.5 Coste del contrato de regresión" L1253-L1253, § "15. Criterios de aceptación falsables" L1446-L1446, § "16. Gates exactos del repo" L1474-L1474

**Files:**
- Create: `docs/esquemas/aventura.md`
- Create: `docs/decisiones/0009-aventura-ciclo-vida.md`
- Modify: `docs/ARQUITECTURA.md`
- Modify: `docs/estado/gestor_estado.md`
- Modify: `docs/decisiones/README.md`
- Modify: `docs/PLAN_FASES.md`
- Modify: `docs/BACKLOG.md`
- Modify: `src/dm_agent/esquemas/campaña.py`

- [ ] **Step 1: Escribir `docs/esquemas/aventura.md` y el ADR 0009**

  El ADR enuncia `aventura`, su ciclo con las cuatro decisiones de §6.2, el rechazo del puntero (`aventura_activa_id`), y el bloqueo §7.2 con su **exención única** (`archivada`) y el destino de R-9. `docs/decisiones/` llega a 0018; 0009 es el primer hueco libre.

- [ ] **Step 2: Actualizar el comentario de `esquemas/campaña.py:28-29`**

  Pasa a apuntar el bump a **R1-03**. Restricción de redacción obligatoria (C-8): el comentario nuevo **no menciona** el nombre del campo, para que el grep siga significando algo. `VERSION_ESQUEMA_CAMPAÑA` sigue en `1`.

- [ ] **Step 3: Verificar que `Campaña` no cambió, anclado al modelo**

  Run: `python -c "from dm_agent.esquemas.campaña import Campaña, VERSION_ESQUEMA_CAMPAÑA as V; print(V, sorted(Campaña.model_fields), 'aventura_activa_id' in Campaña.model_fields)"`
  Expected: `1 ['creado_en', 'id', 'nombre', 'version_schema'] False`; y `python -m pytest tests/test_campaña_esquema.py tests/test_campaña_gestor.py tests/test_campaña_transicion.py -q` → PASS sin editar ninguno de los tres tests de §1.18.

- [ ] **Step 4: Gates completos del repo**

  Run: la línea `Verification:` de este plan, completa.
  Expected: `1690 + los tests nuevos de R1-02` passed; `ruff check` limpio; `ruff format --check` sin diff; `mypy` sin issues en los ficheros fuente; `check_perfil` válido; `check_linea_base` **verde sin re-anclar**; `make check` verde. Si `check_linea_base` exige re-anclar, el diseño está mal y no la base.

- [ ] **Step 5: Verificar que `storage/` no cambió**

  Run: `find storage/campañas -type f -exec sha256sum {} \;` y comparar con la salida tomada antes de empezar la implementación (artefacto de C-13b).
  Expected: idéntica. `git status --porcelain` **no** cuenta como evidencia (`storage/` está gitignorado).

- [ ] **Step 6: Commit**

  ```bash
  git add docs/ src/dm_agent/esquemas/campaña.py
  git commit -m "docs: esquema Aventura, ADR-0009 y cierre de R1-02

  Documenta el ciclo, el rechazo del puntero en Campaña y el bloqueo proporcional
  con su exención única. El comentario de version_schema pasa a apuntar el bump
  a R1-03; el valor sigue en 1 y Campaña conserva sus cuatro campos.

  Refs: #R1-02"
  ```

---

## Spec coverage

| anchor | requirement (short) | owner |
|---|---|---|
| § "A-1 — `Aventura` versiona y el gate vive en el modelo" L1602-L1602 | A-1 `Aventura` versiona y el gate vive en el modelo | Task 3 |
| § "A-2 — `id` == nombre de directorio y nombre simple" L1615-L1615 | A-2 `id` == nombre de directorio y nombre simple | Task 3, Task 5 |
| § "A-3 — ciclo cerrado, `ARCHIVADA` terminal" L1623-L1623 | A-3 ciclo cerrado, `ARCHIVADA` terminal | Task 3, Task 6 |
| § "A-4 — un solo escritor, universo derivado" L1632-L1632 | A-4 un solo escritor, universo derivado | Task 4 |
| § "A-5 — `estado` es critico y solo se mueve con >=1 evento" L1644-L1644 | A-5 `estado` es crítico y solo se mueve con ≥1 evento | Task 6 |
| § "A-6 — una sola autoridad por dato" L1653-L1653 | A-6 una sola autoridad por dato | Task 5, Task 6 |
| § "A-7 — el universo es el sistema de ficheros" L1662-L1662 | A-7 el universo es el sistema de ficheros | Task 5 |
| § "A-8 — `meta.json` de campana no se toca" L1671-L1671 | A-8 `meta.json` de campaña no se toca | Task 7 |
| § "A-9 — ningun token de ruta nuevo en la tabla del conmutador" L1678-L1678 | A-9 ningún token de ruta nuevo en la tabla del conmutador | Task 6 |
| § "A-10 — contrato R0-04 no se debilita" L1689-L1689 | A-10 contrato R0-04 no se debilita | Task 4, Task 7 |
| § "A-11 — garantias honestas (peek y bloqueo proporcional)" L1701-L1701 | A-11 garantías honestas (peek y bloqueo proporcional) | Task 5, Task 6 |
| § "4. Diseño mínimo" L449-L449 | ficheros nuevos/modificados y los ocho rechazos explícitos | Task 3, Task 4, Task 5, Task 6, Task 7 |
| § "5. Decisión: `Campaña` **no** gana `aventura_activa_id` en R1-02" L518-L518 | `Campaña` no gana `aventura_activa_id`; `VERSION_ESQUEMA_CAMPAÑA == 1` | Task 7 |
| § "6.1 Esquema" L558-L558 | los siete campos, `extra="forbid"`, tres validadores | Task 3 |
| § "6.2 Ciclo y tabla de aristas" L618-L618 | 6 estados, 11 aristas legales de 36, cuatro decisiones de grafo | Task 3 |
| § "6.3 Propiedad de cada dato" L665-L665 | dueño único de cada dato, peek no almacenado | Task 5, Task 6 |
| § "6.4 Lectura con dos salidas" L677-L677 | `cargar_aventura`, `listar_aventuras`, `aventuras_ilegibles` (`list[Path]`), `estado_en_crudo_aventura` | Task 5 |
| § "6.5 Regla condicional para cualquier dataclass" L756-L756 | regla condicional: no se declara ningún dataclass nuevo tras el rediseño de §6.4 | waived: la SPEC la declara no ejercitada |
| § "7.1 Creación" L768-L768 | orden de `guardar_aventura` | Task 6 |
| § "7.2 Ciclo" L786-L786 | orden de `cambiar_estado_aventura` y paso 2b proporcional | Task 6 |
| § "7.3 Lectura, carga y reanudación" L868-L868 | lectura no es transición: ni pendiente ni eventos | Task 5 |
| § "7.4 Persistencia" L885-L885 | un único serializador con `indent=2` | Task 5 |
| § "7.5 Fallo y recuperación" L893-L893 | cero cambios en el camino de reparación; T-10/T-11/T-12/T-14 | Task 6 |
| § "8. Eventos" L919-L919 | dos tipos, aristas como datos y no como tipos nuevos | Task 6 |
| § "9. Guardas: qué se pone roja al tocar qué" L942-L942 | 5 sitios / 6 ediciones, ninguna guarda nueva | Task 4, Task 7 |
| § "9.0 Los sitios 4 y 5: mismo literal estructural, papeles distintos" L964-L964 | mismo literal, papeles distintos, prohibido el reemplazo global, invariante del blanco | Task 4 |
| § "9.1 El sitio 5 y la fórmula de derivación" L1032-L1032 | fórmula de derivación correcta y aserto de cordura | Task 4 |
| § "10. Qué **no** cambia" L1130-L1130 | `Campaña`, `existe_campaña`, `crear_campaña_si_no_existe`, conmutador, `herramientas/**`, `storage/**` | Task 7 |
| § "11.1 Pruebas de esquema" L1179-L1179 | E-1 … E-9 | Task 2 |
| § "11.2 Pruebas de gestor" L1193-L1193 | G-1 … G-9 | Task 5 |
| § "11.3 Pruebas de transición" L1207-L1207 | T-1 … T-17 | Task 6 |
| § "11.4 Pruebas de auditoría" L1231-L1231 | seis ediciones ancladas + negro G-L nuevo | Task 1, Task 4 |
| § "11.5 Coste del contrato de regresión" L1253-L1253 | defs nuevas salen `nuevo`; `check_linea_base` sin re-anclar | Task 7 |
| § "12. APIs afectadas" L1265-L1265 | superficie pública aditiva, cero tipos nuevos | Task 3, Task 5, Task 6 |
| § "13. Archivos candidatos y orden TDD" L1280-L1280 | ficheros nuevos y modificados; ADR 0009 | Task 3, Task 4, Task 5, Task 6 |
| § "13.1 Orden TDD" L1303-L1303 | orden de waves y corte de diffs | waived: mapa de waves de este plan, no una tarea de código |
| § "13.2 Regla de sonda" L1369-L1369 | toda sonda fuera del repo | waived: es una regla de ejecución de este plan (reglas 1 y 3), no una tarea |
| § "14. Riesgos residuales" L1383-L1383 | R-1 … R-10 declarados, sin llamador productivo incluido | waived: riesgos declarados, no requisitos; R-9/R-10 consignados en la regla 6 |
| § "15. Criterios de aceptación falsables" L1446-L1446 | C-1 … C-18 | Task 2, Task 4, Task 5, Task 6, Task 7 |
| § "16. Gates exactos del repo" L1474-L1474 | los siete comandos, sin subconjunto | Task 7 |
| § "17. Refutaciones ejecutadas durante el diseño" L1500-L1500 | N-1 … N-12 reproducibles en el árbol que se dice | Task 1, Task 4 |
| § "18. Límites honestos de este documento" L1548-L1548 | alcance acotado; ninguna cifra sin árbol | waived: límites del documento, no requisitos de implementación |
| § "0. Alcance canónico demostrado" L151-L151 | ninguna tool `aventura.*`; R1-03 no se abre | Task 7 |
| - | mechanical: `pip install -e .[dev]` tras crear el módulo | Task 7 |
