# SPEC FINAL v5 — R1-01: Esquema y gestor `Campaña` (contenedor versionado)

> Estado: **APROBADA PARA IMPLEMENTACIÓN** por el spec-reviewer (pasada 5, `VERDICT:
> APPROVED FOR IMPLEMENTATION`; guardas G-B1/G-B2/G-C1/G-C2/G-E1/G-L/G-L2/G-X ejecutadas:
> verdes en el árbol real y rojas en su negro).
> Trayectoria: planner → reviewer **BLOCKED** (v1: F-1…F-8) → v2 → **NEEDS_REWORK**
> (F1…F13) → v3 → **BLOCKED** (F-1…F-7) → v4 → **NEEDS_REWORK** (F-1…F-3 bloqueantes,
> F-4…F-10 no bloqueantes) → **v5** (este documento).
> HEAD de especificación: `c717333` (main). Baseline de referencia: **1626 tests**
> (ninguna aserción lo aserta; `grep "1626" tests/` → 0).
> Correcciones respecto a v4 marcadas como `[v5:Fn]`.

## Errata de la v4 — qué cambió

La pasada 4 devolvió `NEEDS_REWORK: F-1, F-2, F-3` y ejecutó además los pasos 1-4 de §14
en una copia (`46 passed` en la suite de auditoría, `1641 passed` completos, contrato de
regresión válido sin re-anclar). Verificación ejecutada por el orquestador:

| id | hallazgo | verificación ejecutada | v5 |
|---|---|---|---|
| **F-1** (bloqueante) | **B′ es decorativa.** R2 compuerta por `hoja in HOJAS_GESTOR_ESTADO`; la hoja de `self.transiciones.guardar_campaña` es `transiciones`, que no está en el conjunto, y §6 A prohibía añadir la hoja. El negro da igual con y sin B′ | reproducido: con `HOJAS_GESTOR_ESTADO ∪ {"transiciones"}` el negro **sí** marca R2 (`R2 …:3 transiciones.guardar`); sin la hoja, `[]` con y sin B′. Y `transiciones.guardar` **no** aparece en ningún módulo de `src/` ni en `tests/**` (0 ocurrencias) → la hoja es blanca hoy | **Se retira B′** y la hoja `transiciones` queda fuera; el hueco se nombra en §18 R-8 con su negro ejecutado. La cobertura que sí queda: **G-L** ve la escritura (`meta.json` escrito por un no-dueño) y C-5 ve la semántica |
| **F-2** (bloqueante) | `G_B1 = … & …` contradice su propia prosa ("está ausente") y da rojo sobre el árbol entregado | reproducido: `mutadores & vocabulario = {guardar_estado_partida, guardar_ficha}` (rojo hoy); `mutadores - vocabulario = ∅` (verde), y el negro da `{guardar_campaña}` **solo** con `-` | **Operador corregido a `-`** (§6 B), con el vocabulario nombrado explícitamente (`ESCRITORES_ESTADO` del auditor, **no** `ESCRITORES_GENERICOS`: si no, B′-style la guarda se volvería vacía para su propio nombre) |
| **F-3** (bloqueante) | Los negros de G-L no son ejecutables por el protocolo de §17: `_llamadores_de_escalones` necesita relativos **contra la raíz** y §17 solo lo concedía a G-B/G-C | reproducido: `ValueError: '…/__init__.py' is not in the subpath of '…/src/dm_agent'`; tras resolver contra `raiz`, los dos negros dan 1 marca cada uno | §17 pasa a **cuatro** derivaciones con raíz y la regla se enuncia en abstracto: **toda** derivación que tome `raiz` resuelve el relativo contra esa raíz, nunca con `_relativo` |
| **F-4** | La evidencia con la que la v4 tumbó su extensión A ("`31 passed` con y sin") **no es reproducible** | reproducido en la **forma del diseño** (función de módulo que llama `gestor.guardar_campaña`): `31 passed` sin A, **`1 failed, 30 passed`** con A → A **sí** era portante para esa forma; la v4 la midió con `_auditar_fragmento` (audita el fragmento aislado y el recorrido del árbol nunca lo ve) | La **decisión** de retirar A se mantiene (D-6: R1-01 no entrega mutador en `GestorEstado`, así que esa forma no existirá en el ticket), pero la **evidencia** se corrige y el hueco queda nombrado en **§18 R-14** con su negro |
| **F-5** | `ESCRITORES_CRUDOS_AUSENTES()` (B2) no estaba definido; un vocabulario natural lo pone rojo en el paso 3 | reproducido: con `ESCRITORES_ESTADO ∪ ESCRITORES_CRUDOS` → `∅` hoy y un fantasma dispara; con `ESCRITORES_ESTADO_DE_CAMPAÑA` incluido → rojo en el paso 3 porque `escribir_meta_por_texto` no existe hasta el paso 6 | **B2 enunciado y definido** con vocabulario explícito y **exclusiones nombradas** (§6 B) |
| **F-6** | `⊆ tokens de ESCRITORES_ESTADO` es ambiguo entre dos homónimos; la lectura del auditor está roja hoy y la del producto necesita un import local | reproducido: el `ESCRITORES_ESTADO` del auditor (`:50`, nombres de método) no contiene `{fichas, estado_partida}` → rojo; el del producto (`transicion.py:107`) da `{'estado_partida','fichas'}` → verde; un import a nivel de módulo en el test dispara `E402` y `# noqa` está prohibido bajo `tests/**` | **G-C se enuncia como G-C1/G-C2** con el homónimo desambiguado, el import **dentro del test**, y la ceguera a literales en **§18 R-13** |
| **F-7** | §15 R-C registra un `FAILED` que no ocurre; G-E2 no tiene fila en §15 y es en parte redundante | reproducido: con el escritor añadido y sin la fila fallan **G-E1 y G-E2**; `test_los_escalones_sin_log_no_decan_a_un_escritor_por_duplicado` queda **verde** (filtra por `func.name in _ESCRITORES_SIN_EVENTO`, exactamente la ceguera que G-E repara) y solo se pone rojo más tarde, al actualizar sus literales | Registro de R-C **corregido** con el orden real; **G-E2 plegado en G-E1** (§6 E) para no escribir dos veces la misma lista a mano |
| **F-8** | La razón de excluir `escribir_lista_en`/`guardar_por_texto` de G-L era falsa ("sería un permiso nuevo") | reproducido: con los cinco nombres en el vocabulario y **la misma lista de 2** → `∅`; los dueños no se marcan a sí mismos y el único llamador ajeno es `estado/transicion.py`, ya autorizado | **Los dos nombres entran** en `ESCRITORES_ESTADO_DE_CAMPAÑA` (coste cero) y R-11 se reescribe con la razón verdadera (§6 L, §18 R-11) |
| **F-9** | Nada guarda `AUTORIZADOS_A_ESCRIBIR`; el único "guardián" es un `assert` dentro del mismo test | verificado; el fichero ya contiene el precedente (`:470-480`: asserts sobre el propio allowlist + auditoría aparte de `herramientas/`) | Añadido **G-L2** (§6 L): los dos permitidores **no** pueden ser tools. Decisión explícita y su negro (§15 R-D3) |
| **F-10** | §21.1 exageraba dos protecciones de R0-04 | reproducido: una def nueva cuyo único assert es `assert True` pasa (`check_linea_base.py` exit 0) porque la trivialidad solo se consulta para defs **ya en la base**; y `cambiado_no_debil` está documentado pero **nunca se produce** | §21.1 corregido: el suelo es `n_comprobaciones ≥ 1` **sin** control de trivialidad para defs nuevas, y se retira la afirmación sobre `cambiado_no_debil` |
| miscelánea | 23 inconsistencias internas del documento | verificadas una a una | Corregidas todas: `docs/seguimiento/` **es *tracked*** ⇒ sale de C-12 (8→7); anclas de `escribir_lista_en` (`:447`, no `:449`) y de `ESCRITORES_AUTORIZADOS` (declaración, no assert); tercer llamador de `marcar_activo` (`estado/combate.py:132`); fragmento de §1.11; referencias colgantes "§16 de la v3" y "§16.2"; guardas de existencia y G-L2 añadidas a §6/§15/§19 |

`[v5:lección]` Las tres primeras pasadas fallaron por **afirmaciones sobre el mecanismo de
auditoría** (`ESCRITORES_ESTADO` es un homónimo con tres significados distintos en el repo:
vocabulario del auditor, token de ruta del producto, nombre de constante) y por negros
medidos con el protocolo equivocado. Por eso v5 **renombró sus propios símbolos** para que
no queden homónimos (`ESCRITORES_ESTADO_DE_CAMPAÑA`, `_mutaciones_de_gestor_estado`,
`_escritores_crudos_de_gestor_estado`) y cada guarda se enuncia como una **fórmula con el
operador escrito** (`-`, `==`, `∅`) y con la **raíz** por la que se resuelve.

---

## 0. Alcance canónico demostrado

Fuente: `docs/BACKLOG.md:159-171`, `docs/PLAN_FASES.md:148-170`. R1 = **"Campaña,
aventura, biblioteca y checkpoints"**:

| Ticket | Aceptación (BACKLOG) | Dep. | Ejecutable hoy |
|---|---|---|---|
| **R1-01** | versionado, persistencia atómica, migración y backup | R0 | **sí** |
| R1-02 | estados `borrador→archivada` validados | R1-01 | no |
| R1-03 | biblioteca: crear/listar/seleccionar/pausar/archivar | R1-02 | no |
| R1-04 | `campaña_activa` deja de ser mecanismo principal | R1-01 | no |
| R1-05 | checkpoint/autosave coherente | R1-02 | no |
| R1-06 | reanuda último checkpoint; migra storage con backup | R1-05 | no |

`PLAN_FASES.md:151`: la fase existe para *"crear el contenedor persistente de toda la
experiencia"*; `ARQUITECTURA.md:115-125` define `Campaña` como contenedor;
`GLOSARIO.md:17` la nombra **"Campaña-contenedor"**. La hipótesis del encargo se
confirma: R1 es el contenedor campaña/aventura/checkpoints, y su primera pieza es el
contenedor de campaña. `docs/DECISIONES_ABIERTAS.md` solo abre H1 (R2) y H2 (R3): nada
humano bloquea R1-01. **Este spec especifica R1-01 y solo R1-01** (§11).

## 1. Estado actual probado

1. **Gates verdes en `c717333`:** `pip install -e .[dev] && pytest` → `1626 passed`;
   `ruff check .` → *All checks passed*; `ruff format --check .` → *142 files already
   formatted*; `mypy src/dm_agent` → *no issues in 59 source files*;
   `python scripts/check_perfil.py` → ✓; `python scripts/check_linea_base.py` → ✓;
   `make check` → verde. Árbol *tracked* limpio.
2. **No existe ningún modelo `Campaña`/`Aventura`/`Checkpoint`.** `grep "^class "
   src/dm_agent/esquemas/*.py`: `estado.py` (`FaseActual`, `EstadoPartida`), `ficha.py`
   (`Atributos`, `Ficha`, `ObjetoInventario`), `combate.py` (4), `entidades.py`
   (`EntidadBase`, `PNJ`, `Lugar`, `Pista`, `Objetivo`, `Frente`), `evento.py`
   (`Evento`), `narrativa.py`. `esquemas/__init__.py::__all__` tiene **7** entradas.
   "Campaña" hoy es un prefijo de ruta.
3. **Una campaña nace por efecto colateral.** `estado/gestor.py:131-136`
   `crear_campaña_si_no_existe()` hace `mkdir -p campañas/<id>/fichas` sin validación,
   sin metadatos y sin evento; lo llaman `guardar_ficha` (`:201`) y
   `guardar_estado_partida` (`:231`). `nucleo/bucle.py` no tiene paso "crear campaña".
4. **Storage real** (`storage/` en `.gitignore:35` ⇒ **no puede ser fixture**):
   `campana_demo` (ficha, 5 combates, `eventos.jsonl`, `narrativa/`), `campana_tyr`
   (ficha, 1 combate, eventos), `campana_qa_turno` (ficha, 1 combate + `activo.json`,
   eventos), `campana_bench_a` (**solo** `combates/` + eventos, sin `fichas/`).
   `meta.json`: **0 ocurrencias**. `estado_partida.json`: **0 ocurrencias**
   (`EstadoPartida` no ha tenido nunca escritor productivo; solo lo lee `bucle.py:568`).
   `storage/personajes/` vacío. **`meta.json` no migra desde nada: R1-01 introduce el
   formato.**
5. **Autoridad de cada dato.** ficha → `fichas/<pid>.json` (escritor único
   `escribir_ficha_por_texto`, `gestor.py:149`); estado de partida →
   `estado_partida.json` (escritor único `escribir_estado_partida_por_texto`,
   `gestor.py:166`); combate → `combates/<cid>.json` (escritor único `guardar_por_texto`,
   `combate.py:74`); **referencia** de combate activo → `combates/activo.json`
   (`marcar_activo_por_id`/`limpiar_activo`, `combate.py:134,140`; **no** es estado,
   `combate.py:9-13`); entidades → `entidades/*.json` (`escribir_lista_en`,
   `estado/entidades.py:447`); hechos → `eventos.jsonl` (`registrar`,
   `estado/eventos.py:52`); mutación en curso → `transicion_pendiente.json`
   (1/campaña); caches `_esquemas_cache`, `_historial_cache`, `skills._cache` **no**
   autoritativos (`GestorEstado` no cachea); "qué campaña se juega" →
   `config/proyecto.json:9` `campaña_activa`, leído en `bucle.py:255` (lo retira
   **R1-04**). **R1-01 añade exactamente una fila: `campañas/<id>/meta.json`, autoridad
   del contenedor.**
6. **Primitivas.** `estado/io.py` define a nivel de módulo `_escribir_json_atomico`,
   `_crear_exclusivo`, `_append_linea_duradera`, `_reescribir_contenido`;
   `memoria/entidades.py` define `_escribir_lista_atomico`. **5** módulos importan de
   `dm_agent.estado.io`: `estado/__init__.py:14`, `estado/combate.py:23`,
   `estado/eventos.py:26`, `estado/gestor.py:31`, `estado/transicion.py:74`;
   `estado/entidades.py:60` importa `_escribir_lista_atomico` desde
   `dm_agent.memoria.entidades`. `PRIMITIVOS_ATOMICOS` (auditor `:64`) solo conoce
   `_escribir_json_atomico` y `_escribir_lista_atomico` (§18 R-10). `GestorEstado` ya
   tiene `_snapshot_si_procede` (`:138`), `_cargar_modelo` (`:79`) con
   `ErrorEstadoNoEncontrado`/`ErrorEstadoInvalido`, y `_texto_de` (`:49`).
7. **Tres copias del serializador** conviven hoy: `estado/gestor.py:49 _texto_de`,
   `estado/transicion.py:212 _texto_de`, `estado/transicion.py:208 _texto_ficha`; más
   `estado/combate.py:39 texto_combate_persistido` y `estado/transicion.py:229
   _texto_combate`. R1-01 **no** añade una cuarta ni reescribe esas (§5.3).
8. **`GestorTransiciones`** (1140 líneas, ADR-0006): protocolo 0 `_asegurar_libre` → 1
   `_validar` (round-trip del **texto**, `:760`) → 2 `_abrir` pendiente `O_EXCL` (`:895`)
   → 3 escribe estado → 4 referencia → 5 append con dedupe por `id` → 6 `unlink`.
   `guardar_estado` (`:296`) escribe **sin** pendiente, **no** admite parámetro
   `eventos` y solo acepta los escritores de `ESCRITORES_ESTADO` (`transicion.py:107`)
   vía `_ruta_del_escritor` (`:324`) / `_escribir_por_texto` (`:345`), que comparan contra
   las constantes de módulo `_ESCRITORES_FICHA` (`:85`) y `_ESCRITORES_ESTADO` (`:88`) —
   **cero literales**. `ESCRITORES_ESTADO` del producto se **declara** en `:107` (a partir
   de `:99`/`:102`). `reparar` (`:489`) → `_reparar` (`:551`), determinista e
   idempotente. `_ruta_del_pendiente` (`:841`) resuelve la `ruta_rel` contra el dueño del
   fichero y su **rama de cierre** (`:880`) devuelve `ruta_campaña(id)/ruta_rel`.
   `_preparar` (`:776`) lanza **`ValueError`** (`:787`) con lote vacío; `_nombre_tool` es
   `:829`; `_texto_pendiente` es `:927`; `_validar_referencia` es `:882`;
   `_estado_del_pendiente` es `:654`; `_huella_coincide` es `:682`. Modelo de fallo S1:
   excepciones entre pasos y `SIGKILL`; **no** pérdida de alimentación.
9. **Ningún esquema valida su `version_schema`** (`Ficha:63`, `EstadoPartida:36`,
   `Evento:40`, `CombateNarrativo:53,94,126,146`, `EntidadBase:30`, `narrativa:42`): un
   valor 99 en disco se carga como v1. R1-01 lo cierra **para su propio fichero**.
10. **No existe `scripts/migraciones/`** (`AGENTS.md §10` lo exige para cambios
    rompedores). R1-01 no lo crea (§12).
11. **El scanner de auditoría no audita una copia en `tmp_path` con `_auditar`:** `_relativo`
    (`:116`) resuelve `relative_to(SRC)` con `SRC` de módulo; reproducido:
    `ValueError: '…/__init__.py' is not in the subpath of '…/src/dm_agent'`. **Sí** aceptan
    raíz: `_auditar(raiz, …)`, `_archivos(raiz)` (`:108`), `_escalones_sin_log(raiz)`
    (`:408`), `_escritores_sin_evento_por_escritor(raiz)` (`:426`);
    `_politicas_de_auditoria_directa` recibe **un fichero** (`:178`). La suite recoge
    **31** comprobaciones (23 defs, una parametrizada sobre 9 ⇒ 22 + 9). El mecanismo que
    funciona para reglas de AST sobre un módulo suelto es `_auditar_fragmento` (`:657`):
    escribe el fragmento dentro de `SRC`, lo audita **sin** allowlist y lo borra en
    `finally`. **Limitación que la pasada 4 pilló:** un fragmento inyectado así **nunca lo
    ve el recorrido del árbol** de las guardas de conjunto — medir un negro con
    `_auditar_fragmento` cuando la guarda recorre el árbol produce un falso verde (§17).
12. **Inobservancia metodológica (lección de esta revisión).** Tres pasadas sacaron
    conclusiones opuestas de un mismo árbol por el **método de inyección** y por el
    vocabulario: (a) un `finally` de limpieza puede anular la inyección y dar un falso
    verde; (b) un negro inyectado con `_auditar_fragmento` es invisible para las guardas
    que recorren el árbol; (c) `ESCRITORES_ESTADO` designa tres cosas distintas según el
    fichero. Toda afirmación de esta v5 va con el comando que la produce, la **forma exacta
    del diseño** en que se ejecutó (§17) y el **operador** de la fórmula (§6).

## 2. Problema exacto

1. **El contenedor no existe como entidad.** Una campaña es un `mkdir` lateral: no hay
   dónde escribir su nombre, su fecha ni la versión de esquema que entiende, así que
   R1-02/03/04/05 no tienen sobre qué anclar.
2. **Sin identidad ni versionado del contenedor.** Con `version_schema` sin validar en
   todo el repo, una campaña escrita por una versión futura se reinterpreta como v1 y se
   corrompe **en silencio**: el modo de fallo que `ARQUITECTURA.md:373` ("los invariantes
   son … versionado") existe para impedir.
3. **Sin escritor propio** para el contenedor: no hay fichero, luego no hay escritura
   atómica ni snapshot para él.
4. **La auditoría no ve el hueco que este ticket abre.** Ninguna regla R1–R8 marca hoy
   una llamada a `escribir_*_por_texto` desde fuera del dueño (verificado: el mismo
   `escribir_ficha_por_texto` da `[]`). Reproducido con la forma real de una tool y con la
   de una función de módulo: **ambas pasan en verde**. Es la forma del fallo que el propio
   fichero documenta (`:204-210`: "`escribir_ficha_por_texto`… con esa ceguera el
   primitivo pudo llamar a los dos escritores del mismo fichero durante dos commits con
   esta regla en verde").

## 3. Invariantes

- **I-1 — Un `meta.json` por campaña y `id` == nombre del directorio.** Por
  construcción al escribir (la API no recibe `campaña_id`: el destino sale de
  `campaña.id`, como `guardar_estado_partida(estado)` lo saca de `estado.campaña_id`) y
  por validación al leer (`cargar_campaña` contrasta y falla).
- **I-2 — `meta.json` tiene exactamente un escritor, y **solo dos módulos** pueden llamar
  a un escritor de estado de campaña fuera de su dueño.** `GestorEstado.escribir_meta_por_texto`
  es el único punto que escribe el fichero, y los únicos módulos autorizados a llamar al
  escritor de otro son `estado/gestor.py` y `estado/transicion.py`, **y ninguno de los dos
  puede ser una tool** (G-L + G-L2, §6 L).
- **I-3 — La creación de una campaña *registrada* solo ocurre por transición.**
  Enunciado honesto `[v2:F-8]`: `GestorTransiciones.guardar_campaña` es la única vía que
  escribe `meta.json`, y lo hace con ≥1 evento antes de la primera escritura. **No se
  afirma que la creación parcial sea imposible**: `crear_campaña_si_no_existe` sigue
  creando directorios por la vía productiva (reproducido: `guardar_ficha` sobre una
  campaña inexistente deja `existe_campaña() is True`, `meta.json` ausente, 0 eventos).
  Ese residuo es el que produce `campana_bench_a`; queda **fijado por el test C-13**, y
  su retirada se **propone** al cerrar el ticket porque hoy ningún ticket del backlog la
  tiene aceptada `[v3:F11]` (§21 D-3).
- **I-4 — Nadie escribe `meta.json` sin validación.** Prohibido el primitivo en crudo
  fuera del dueño; prohibido construir `Campaña` desde un `dict` de config (nada de
  `Campaña(**proyecto[...])`). El único constructor productivo es
  `GestorTransiciones.guardar_campaña`.
- **I-5 — `existe_campaña` no cambia de semántica en R1-01.** Sigue significando "el
  directorio existe" (`gestor.py:128`), puerta de las **7** llamadas productivas
  (`herramientas/ficha.py:116,249,299`, `hp_xp.py:122`, `inventario.py:92`,
  `condiciones.py:134`, `combate.py:1402`). Un directorio sin `meta.json` es una campaña
  **no registrada**, no una "campaña corrupta". Requisito que este ticket le deja a
  R1-04 (§11): **el selector itera solo directorios con `meta.json`**; `existe_campaña`
  es una puerta de validación de escritura, no un listado.
- **I-6 — Una sola autoridad por dato** (§5.2).
- **I-7 — `version_schema` de `Campaña` se valida al leer y al escribir:** un valor ≠ 1
  aborta nombrando la migración; `_validar` hace round-trip del mismo texto, así que el
  conmutador no puede escribir una versión que no sabe leer.
- **I-8 — Todo vocabulario de la auditoría que este ticket pulse tiene que derivarse del
  árbol, y la fórmula tiene que estar escrita con su operador.** El problema 2.4 es un
  inventario humano; la reparación no puede ser otro inventario humano. Las guardas nuevas
  (**G-L**, **G-L2**, **G-B**, **G-C**, **G-E**, **G-X**) derivan su universo del AST/FS y lo
  pulsan contra el vocabulario con `==`, `-` o `∅`, de modo que no puedan satisfacerse
  añadiendo una entrada a la lista. Cada una tiene negro y blanco **ejecutados sobre la
  forma real del diseño** (§15, §17).
- **I-9 — El contrato R0-04 no se debilita** (§21.1): ninguna aserción existente baja
  métricas; cero `# noqa`/`skip`/`xfail`/warning/subproceso en `tests/**`;
  `[tool.pytest.ini_options]` intacto; ningún total de tests asertado (errata R0-04-E1).
- **I-10 — Garantías honestas.** Se promete coherencia ante excepciones entre pasos y
  `SIGKILL`. **No** se promete: tolerancia a pérdida de alimentación, backup de campaña
  con retención (`snapshots/` no lo es), registro de las campañas heredadas (R1-06), ni
  que `meta.json` contenga la aventura activa (R1-02/03).

## 4. Diseño mínimo

```
src/dm_agent/esquemas/campaña.py        ← Campaña + VERSION_ESQUEMA_CAMPAÑA      (nuevo)
src/dm_agent/estado/gestor.py           ← texto_meta_persistido / ruta_meta /
                                          escribir_meta_por_texto / cargar_campaña
src/dm_agent/estado/transicion.py       ← token de ruta "meta" + guardar_campaña (transición)
tests/test_auditoria_rutas_mutacion.py  ← G-E/G-X, G-L+G-L2, G-B, G-C
```

**Rechazado explícitamente:**

- **`GestorCampaña` nuevo con raíz propia** — segundo dueño de ficheros dentro de lo que
  `GestorEstado` ya posee (`ruta_campaña`); ADR-0006 exige un escritor por fichero.
- **`meta.json` fuera del conmutador** (`_crear_exclusivo` + `registrar_evento`): dejaría
  el registro de una campaña como mutador **fuera de la vía única** (lo que ADR-0006 y
  R1–R7 existen para impedir) y abriría la ventana que R0-03 cerró — caída entre escribir
  y apendar deja campaña creada sin hecho y sin pendiente (inobservable para `reparar`,
  que solo sabe lo que un pendiente le cuenta); en el orden inverso, un `campaña_creada`
  sin campaña (hecho fantasma).
- **`GestorEstado.guardar_campaña` `[v4:F7]`.** Sin llamador en R1-01 (§11 prohíbe tools
  `campaña.*`, el bucle no se toca) sería producto-muerto y test-muerto — la misma
  creación parcial que §5.2 rechaza para los campos. La superficie del mutador es **solo**
  `GestorTransiciones.guardar_campaña`; el montaje de escenario usa
  `escribir_meta_por_texto`, igual que el repo ya hace con `escribir_ficha_por_texto`. El
  hueco que esta decisión deja abierto está nombrado en §18 R-14 con su negro.
- **La extensión `ESCRITORES_GENERICOS += guardar_campaña` (B′) `[v4:F-1]`** y, con ella, la
  hoja `"transiciones"` en `HOJAS_GESTOR_ESTADO`: ejecutado, el par es lo único que haría
  marca, y la hoja **no** la necesita nadie en `src/` (0 ocurrencias de
  `transiciones.guardar`). Pagar una superficie de R2 que ningún código necesita, para
  cerrar un hueco que **G-L** ya cubre por el lado de la escritura, es la misma asimetría
  que la pasada 3 castigó en la extensión A.
- **La rama *delegable* en el mutador.** Requeriría poner `"meta"` en
  `ESCRITORES_ESTADO` de `transicion.py:107` — la lista que admite `guardar_estado`,
  documentada como escritor que **no** abre pendiente y **no** admite `eventos`
  (`:296-322`) — es decir, una vía productiva capaz de registrar una campaña con **cero**
  eventos, contra I-4.
- **Un esquema `EstadoCampaña`, `CampañaMeta` o `MetaCampaña`.** La misma cosa con otro
  nombre: el repo llama `Campaña` al contenedor (`ARQUITECTURA.md:115`, `GLOSARIO.md:17`,
  `BACKLOG.md:163`, `PLAN_FASES.md:155`). El tipo es **`Campaña`**.
- **Un flag/default "productivo" que permita escribir sin log** (es lo que castiga R8) y
  **un índice productivo de campañas** (el universo se deriva del sistema de ficheros
  cuando haga falta: R1-04).
- **Redefinir `ALLOWLIST_PRIMITIVOS`, `PRIMITIVOS_ATOMICOS` o `ESCRITORES_CRUDOS` como
  conjuntos derivados `[v2:F-1, F-2]`**: las premisas de la v2 eran falsas (§16 de la v3,
  conservado en §18 R-9). Lo que entra de ese impulso son G-B/G-C/G-E/G-L/G-X, que sí son
  refutables.

## 5. Modelo propuesto y propiedad de cada dato

### 5.1 Esquema — `src/dm_agent/esquemas/campaña.py`

```python
VERSION_ESQUEMA_CAMPAÑA = 1


class Campaña(BaseModel):
    """Contenedor persistente de la experiencia (ARQUITECTURA.md §5, GLOSARIO)."""

    model_config = ConfigDict(extra="forbid")

    id: CadenaNoVacia
    nombre: CadenaNoVacia
    creado_en: CadenaNoVacia = Field(default_factory=_ahora_utc)   # patrón esquemas/evento.py:30-33
    version_schema: int = VERSION_ESQUEMA_CAMPAÑA

    @model_validator(mode="after")
    def _validar_version(self) -> "Campaña": ...   # != VERSION_ESQUEMA_CAMPAÑA ⇒ ValueError "migración"
```

`creado_en` es string ISO-8601 UTC (no `datetime`): el repo persiste timestamps así
(`esquemas/evento.py:33,43`; el pendiente usa `_ahora_utc()` en `_texto_pendiente`).
`esquemas/__init__.py` exporta `Campaña` y `VERSION_ESQUEMA_CAMPAÑA` (`__all__`, hoy 7
entradas → 9).

### 5.2 Por qué **solo cuatro campos** `[v2:F-14]`

**Desviación declarada de `PLAN_FASES.md:155-156`** (que es la línea de **R1.1**, la de
este ticket): R1-01 entrega identidad + versionado porque cada dato listado tiene ya
dueño, o no existe todavía.

| dato | dueño real | por qué no va en `Campaña` |
|---|---|---|
| personaje activo | `EstadoPartida.personaje_activo_id` (`estado.py:32`), lector real `bucle.py:553-601` | duplicaría el dato; `ARQUITECTURA.md:117` lo lista en el contenedor pero **no** es su escritor |
| ficha, HP, XP, nivel, inventario | `fichas/<pid>.json` | el contenedor no embebe contenido |
| PNJ, lugares, pistas, objetivos, frentes | `entidades/*.json` | ídem |
| escena, fase, turno, sesión | `estado_partida.json` | esquema y escritor ya existen |
| combate y combate activo | `combates/*.json` + `combates/activo.json` (referencia) | ídem |
| memoria reciente, bitácora, biblia | `narrativa/*` (F4) y R8 | fases posteriores |
| **aventura activa** | **sin dueño todavía** | R1-02 introduce `Aventura`, R1-03 la biblioteca; un `aventura_activa_id` hoy sería un puntero sin validador |
| qué campaña se juega | `config/proyecto.json` hoy → selector R1-04 | R1-01 no toca el selector |
| tono / mundo / nivel de juego | `config/proyecto.json` global (`tono_por_defecto`) | moverlo a la campaña es R1-04/R9; hoy sería un campo muerto |
| checkpoint | **no existe todavía** | R1-05 |

Un campo sin escritor y sin lector **es** la creación parcial que este ticket combate
(`AGENTS.md §15`); por el mismo criterio se retira el mutador de `GestorEstado` (§4). La
desviación queda en `docs/PLAN_FASES.md` (§14 paso 9) y en el ADR (§15).

### 5.3 Serializador `[v2:F-13]`

El texto de `meta.json` se define **una vez y junto al dueño del fichero**:
`texto_meta_persistido(campaña) -> str` en `estado/gestor.py`, junto a `_texto_de`.
`GestorTransiciones.guardar_campaña` lo **importa** (ya importa `GestorEstado` de ese
módulo: sin ciclo nuevo; `escribir_*_por_texto` ya es la frontera entre ambos). Así la
huella del pendiente, lo que valida `_validar` y lo que queda en disco son los mismos
bytes. R1-01 **no** colapsa `_texto_de`/`_texto_ficha`/`_texto_combate` de
`transicion.py`: refactor sobre formatos persistidos por otros tickets.

### 5.4 Superficie del contenedor `[v4:F7]`

| símbolo | módulo | rol |
|---|---|---|
| `texto_meta_persistido(campaña)` | `estado/gestor.py` | serializador único de `meta.json` |
| `GestorEstado.ruta_meta(campaña_id)` | `estado/gestor.py` | ruta (la usan el conmutador y los tests) |
| `GestorEstado.escribir_meta_por_texto(campaña_id, texto)` | `estado/gestor.py` | **único escritor** (atómico + snapshot pre-sobrescritura); el "escalón sin eventos" para montar escenario, espejo de `escribir_ficha_por_texto` |
| `GestorEstado.cargar_campaña(campaña_id)` | `estado/gestor.py` | lectura estricta (5 estados de error, §8) |
| `GestorTransiciones.guardar_campaña(campaña, eventos, *, tool=None)` | `estado/transicion.py` | **única vía productiva**: transición completa con ≥1 evento |

Nada de esto es alcanzable desde una tool en R1-01 (no hay tools `campaña.*`), y por eso
el ticket no afirma que el contenedor sea utilizable desde el juego: afirma que **existe,
está versionado, se escribe por la vía única y ninguna vía lateral puede escribirlo**
(§6). Lo que llega en R1-04 es el acceso.

## 6. Cambios en la auditoría (seis guardas; todo ejecutado en §17)

**Regla de forma para esta sección:** cada guarda se escribe como una **fórmula con
operador** (`==`, `-`, `⊆`, `∅`), con su **blanco** (árbol real, resultado numérico) y su
**negro** (la violación exacta y lo que marca). Los nombres nuevos se han elegido para que
**ninguno** sea homónimo de un nombre existente del repo o del propio fichero de auditoría
(`[v5:F-6]`): `ESCRITORES_ESTADO` significa tres cosas distintas según el fichero, así que
este spec no añade una cuarta.

### A — Qué **no** se toca `[v4:F1, v5:F1]`

`ESCRITORES_ESTADO` (auditor `:50-55`), `HOJAS_GESTOR_ESTADO` (`:59`),
`ESCRITORES_GENERICOS` (`:58`) y `ESCRITORES_CRUDOS` (`:128`) **no cambian**. Motivo
ejecutado: `visit_Call` (`:303-312`) compuerta R1 por `attr in ESCRITORES_ESTADO and
hoja.startswith("gestor")` y R2 por `hoja in HOJAS_GESTOR_ESTADO and attr in
ESCRITORES_GENERICOS`. De ahí que (i) `self.transiciones.<cualquiercosa>` sea invisible a
R2 porque su hoja es `transiciones`, y (ii) `gestor.<mutador>` sea invisible a R1 mientras
el nombre no esté en `ESCRITORES_ESTADO`. Las dos extensiones que la v3 y la v4 proponían
(A y B′) quedaron refutadas por **la misma prueba**: el negro da igual con y sin la
extensión. El hueco resultante no se oculta: se enuncia en §18 R-8 y R-14, y la cobertura
real la aportan **G-L** (por el lado de la escritura) y **G-B1** (por el lado del
vocabulario).

Tampoco entran `marcar_activo`/`limpiar_activo`/`marcar_activo_por_id` `[v2:F-7]`: son
escritores de **referencia** en `GestorCombateNarrativo`, cero llamadas en
`herramientas/**`, y sus call sites son `nucleo/mutaciones.py:453,459`,
`estado/transicion.py:744,754` (ambos en `ALLOWLIST_ESCRITORES`) y el self-call
`estado/combate.py:132`.

### B — Guarda **G-B** del vocabulario de mutadores, por diferencia `[v4:F2, v5:F2]`

```python
#: Públicos de `GestorEstado` cuyo cuerpo llama una primitiva de escritura cruda.
def _escritores_crudos_de_gestor_estado(raiz: Path = SRC) -> set[str]: ...
#: Públicos de `GestorEstado` que escriben directo (`self.<escritor>`) **o** delegan en el
#: conmutador (`self.transiciones.<x>`): las dos formas que el diseño de este ticket usa.
def _mutaciones_de_gestor_estado(raiz: Path = SRC) -> set[str]: ...

G_B1 = _mutaciones_de_gestor_estado() - ESCRITORES_ESTADO     == set()
G_B2 = {n for n in ESCRITORES_ESTADO | ESCRITORES_CRUDOS
          if n not in _definiciones_del_arbol(raiz)}          == set()
```

- **G-B1 (diferencia, no intersección).** Ningún mutador **derivado** del árbol está
  ausente del vocabulario que R1/R2 pulsan. Con `&` la fórmula era roja sobre el árbol
  entregado (`{guardar_estado_partida, guardar_ficha}`) y ningún negro podía dar lo que §15
  afirmaba; con `-` todo reproduce. El vocabulario es **`ESCRITORES_ESTADO` del auditor**:
  no `ESCRITORES_GENERICOS` — incluirlo volvería la guarda vacía para su propio nombre en
  cuanto alguien lo amplíe, que es exactamente el defecto de la extensión B′.
- **G-B2 (anti-fantasma, vocabulario definido).** Ningún nombre de los vocabularios de
  escritores existe sin una definición en el árbol. Vocabulario **explícito** y con
  exclusiones nombradas: `ESCRITORES_ESTADO ∪ ESCRITORES_CRUDOS` **sin**
  `ESCRITORES_ESTADO_DE_CAMPAÑA`, porque `escribir_meta_por_texto` no está definido hasta el
  paso 6 de §14 y con él incluido G-B2 sería rojo en el paso 3 (verificado).
- *Blanco ejecutado:* árbol real → `G_B1 = ∅`, `G_B2 = ∅`.
- *Negros ejecutados:* mutador **delegando** (`self.transiciones.guardar_campaña(...)`) →
  `{guardar_campaña}`; mutador **escribiendo directo** → `{guardar_campaña}`; función suelta
  de módulo que solo llama a `gestor.guardar_campaña` → `∅` (no es un mutador según el
  predicado: por eso la v3 no pudo refutar con él su extensión A); nombre fantasma en el
  vocabulario → `G_B2 ≠ ∅`.
- *Predicado sano (verificado):* los lectores de `GestorEstado` (`cargar_*`, `ruta_*`,
  `existe_campaña`, `listar_fichas`, `cavar`…) **no** derivan como mutadores, y
  `crear_campaña_si_no_existe` deriva como nada — que es el residuo declarado de I-3/C-13.

### C — Guarda **G-C** de la tabla de rutas del conmutador `[v2:F-3, v3:F3, v5:F6]`

`_ruta_del_escritor` (`:324`) y `_escribir_por_texto` (`:345`) comparan `escritor` contra
las **constantes de módulo** `_ESCRITORES_FICHA` (`:85`) y `_ESCRITORES_ESTADO` (`:88`) y
contra **0 literales** — la versión "literales" de la v2 era `{()} == {()}`: vacía.

```text
G_C1  {constantes comparadas contra `escritor` en _ruta_del_escritor}
        == {constantes comparadas contra `escritor` en _escribir_por_texto}
G_C2  ese conjunto == {valores de la tupla ESCRITORES_ESTADO del PRODUCTO (transicion.py:107)}
```

**Homónimo desambiguado:** `ESCRITORES_ESTADO` existe dos veces — el del **auditor** (`:50`,
nombres de método: `guardar_ficha`, …) y el del **producto** (`transicion.py:107`, tokens de
ruta: `fichas`, `estado_partida`). G-C pulsa el **del producto**. Con el del auditor la
guarda es **roja hoy** (verificado: `{fichas, estado_partida} ⊄ ESCRITORES_ESTADO` del
auditor). El import del producto va **dentro del test**: a nivel de módulo dispara `E402`
(`select = ["E", …]`) y `# noqa` está prohibido bajo `tests/**` (Zona A).
- *Blanco ejecutado:* ambos conjuntos = `{'estado_partida', 'fichas'}` → verde.
- *Negros ejecutados:* constante nueva (`_ESCRITORES_META → "meta"`) en **una sola** de las
  dos funciones → `{'estado_partida','fichas'}` vs `{'estado_partida','fichas','meta'}` →
  rojo (este es exactamente el olvido realista: añadir el escritor y olvidar la ruta, o al
  revés). El **cambio legítimo completo** (token + las dos ramas) da verde.
- *Límite:* el pliegue ve constantes, no literales; una rama futura `if escritor == "meta"`
  escaparía (§18 R-13). Su contrapartida sí está cubierta: C-5.

### E — Guarda **G-E** del universo de escritores de `GestorEstado` `[v3:F6, v5:F7]`

`_escritores_sin_evento_por_escritor` (`:426`) itera sobre la tabla humana
`_ESCRITORES_SIN_EVENTO` (`:402`) y su clave de salida es una **etiqueta humana**; el
`setdefault` además **dedupea por nombre**, así que un segundo escritor homónimo pasa. Y el
test preexistente filtra por `func.name in _ESCRITORES_SIN_EVENTO` — la misma ceguera.

```text
G_E1  {escritores de GestorEstado derivados del AST} == set(_ESCRITORES_SIN_EVENTO)
```

**G-E2 se pliega en G-E1** `[v5:F7]`: la v4 pedía además "el assert sigue siendo igualdad
exacta y sus nombres se derivan de E1", lo cual duplica el test `:980` y, escrito con un
`dict` literal, **crea la segunda lista a mano que su propia prosa prohíbe** (verificado:
al añadir la fila hubo que mover dos literales a la vez). G-E1 es la única formulación que
no introduce una segunda lista.
- *Blanco ejecutado:* árbol real → verde (`46 passed` con los pasos 1-4 aplicados).
- *Negro ejecutado:* solo `escribir_meta_por_texto` en `GestorEstado`, **sin** fila en la
  tabla → `FAILED test_G_E1_…` **y** `test_los_escalones…` queda **verde**: el nombre que §15
  de la v4 registraba era falso (verificado), y esa es la ceguera que G-E repara. La fila
  gana además dos literales a actualizar (el assert `:980`), que es el **diff visible que
  nombra el permiso**.
- *Consecuencia para el paso 6 de §14:* la tabla gana `escribir_meta_por_texto →
  "meta.json"`. A `_ESCALONES_SIN_LOG` **no** va nada `[v3:F8]`: esa tabla nombra "métodos de
  `GestorEstado` que pueden terminar en escritura sin evento" y el mutador vive en el
  conmutador y exige evento (con la entrada añadida daría `guardar_campaña →
  estado/transicion.py`, un módulo que no es el del escalón).

### L — Guarda **G-L** de llamada a escritor fuera del dueño + **G-L2** del permiso `[v5:F8, F9]`

Hoy **ninguna** regla R1–R8 ve `gestor.escribir_*_por_texto(...)` llamado desde fuera del
dueño (verificado: `escribir_ficha_por_texto` también da `[]`).

```python
#: Escritores de estado autoritativo de campaña (nombre no homónimo: el producto llama
#: `escritores` a los TOKENS DE RUTA, y el auditor a los NOMBRES DE MÉTODO).
ESCRITORES_ESTADO_DE_CAMPAÑA = {
    "escribir_ficha_por_texto", "escribir_estado_partida_por_texto", "escribir_meta_por_texto",
    "guardar_por_texto", "escribir_lista_en",
}
#: Unicos modulos autorizados a llamar al escritor de otro dueño.
AUTORIZADOS_A_ESCRIBIR = {"estado/gestor.py", "estado/transicion.py"}

def _llamadores_de_escalones(raiz: Path = SRC) -> set[tuple[str, str]]:
    """(módulo relativo a `raiz`, nombre) de cada llamada a escritor fuera de su dueño.
    El relativo se resuelve contra `raiz`, NUNCA con `_relativo` (:116, fijo a SRC)."""

G_L   _llamadores_de_escalones()                       == set()
G_L2  {f for f in AUTORIZADOS_A_ESCRIBIR if f.startswith("herramientas/")} == set()
```

- **Vocabulario de cinco nombres `[v5:F8]`.** La v4 excluía `escribir_lista_en` y
  `guardar_por_texto` alegando que "el permiso sería un permiso nuevo": **falso**,
  ejecutado — con los cinco nombres y **la misma lista de 2**, `_llamadores_de_escalones()`
  sigue siendo `∅` (los dueños `estado/combate.py`/`estado/entidades.py` no se marcan a sí
  mismos y el único llamador ajeno es `estado/transicion.py`, ya autorizado). Cuesta cero y
  amplía la cobertura a los cinco escritores de la campaña, así que entran.
- **G-L2 `[v5:F9]`.** El permiso es la única lista cuya ampliación hace a G-L vacua, y hoy
  no la guarda nada más que un `assert` dentro del mismo test. El fichero ya contiene el
  precedente (`:470-480`, `test_r1_las_tools_no_escriben_siquiera_con_allowlist`, que aserta
  sobre el propio `ALLOWLIST_ESCRITORES` y además audita el árbol de tools aparte). G-L2 lo
  replica en chiquito: los dos permitidores **no** pueden ser tools. Es un `set() == set()`
  que solo se vuelve rojo moviendo un escritor a `herramientas/`, y mover un escritor a
  `herramientas/` es precisamente la violación que este ticket combate.
- *Blanco ejecutado:* árbol real → `G_L = ∅`, `G_L2 = ∅`.
- *Negros ejecutados:* **R-D1** tool en `herramientas/` que escribe `meta.json` por
  `escribir_meta_por_texto` → `{("herramientas/_negro_meta.py","escribir_meta_por_texto")}`
  (1 marca); **R-D2** función de módulo fuera de los permitidos que escribe `fichas/*.json`
  → `{("nucleo/_negro_fichas.py","escribir_ficha_por_texto")}` (1 marca); **R-D3** mover un
  permitidor a `herramientas/` → `G_L2 ≠ ∅`. Con la lista de 7 de la v3, R-D2 daba `∅`:
  prueba de que el ancho del permiso era el defecto.

### X — Guarda **G-X** de existencia del allowlist `[v5:misc-20]`

```text
G_X  {f en ALLOWLIST_PRIMITIVOS y en los permisos de R2/R3 si fueran rutas de disco}
       que no existen bajo SRC  ==  set()
```

`ALLOWLIST_PRIMITIVOS` (`:68`) contiene hoy **dos rutas que no existen**:
`memoria/combate.py` y `memoria/estado.py`. La v4 pedía retirarlas en el paso 1 de §14 y la
mencionaba en §16.4, pero **no la definía** en §6, no la tenía en §15 y ningún criterio de
§19 la cubría. G-X la define, le da negro (hoy mismo `≠ ∅`: las dos entradas fantasma) y
blanco (tras borrarlas → `∅`, verificado dentro de los `46 passed`). Es la guarda que
impide que el allowlist vuelva a llenarse de entradas inertes, que es el mecanismo por el
que la ceguera de R2 sobrevivió dos commits.

### Orden: guardas antes que código

Pasos 1-4 de §14 (**G-E + G-X**, **G-L + G-L2**, **G-B**, **G-C**) se aplican **antes** de
escribir `escribir_meta_por_texto`/`guardar_campaña`, y son **verdes sobre el árbol tal
como está** — verificado en una copia con las cuatro: `46 passed` en la suite de auditoría y
`1641 passed` completos. Eso es lo que las justifica por separado: su negro es una
inyección, no una relax.

## 7. Flujo de creación

```
GestorTransiciones.guardar_campaña(campaña, [evento], *, tool=None)
 1. _preparar(campaña.id, eventos)     → ≥1 evento (ValueError :787 si no), ids únicos en
                                        el lote, sin divergencia con el log → cero escrituras
 2. destino = gestor.ruta_meta(campaña.id)
    si destino.exists() → TransicionInterrumpida("la campaña ya está registrada")
                                        (cero escrituras, cero evento, cero pendiente)
 3. texto = _validar(campaña, texto_meta_persistido(campaña))   → round-trip del TEXTO (I-3)
 4. paso = _abrir(tool=tool or _nombre_tool(eventos, "campaña.guardar"),
                  ruta_rel="meta.json", huella=_huella(texto), eventos)
 5. gestor.escribir_meta_por_texto(campaña.id, texto)  → tmp+fsync+replace (+ snapshot)
 6. _commit(paso, eventos)              → append con dedupe por id, unlink del pendiente
```

Sin parámetro `campaña_id` (I-1 por construcción). Evento de creación:
`tipo="campaña_creada"`, `tool="campaña.guardar"`. `referencia=None` — el pendiente ya
admite `referencia: null` (`_texto_pendiente:927`, `_validar_referencia:882`); no se
amplía nada. El montaje de escenario que no quiere auditoría usa
`escribir_meta_por_texto`, exactamente como hoy monta ficha con `escribir_ficha_por_texto`.

## 8. Flujo de carga y reanudación

```
GestorEstado.cargar_campaña(campaña_id)   # lectura: ni pendiente ni append (como cargar_ficha)
  · sin meta.json     → ErrorEstadoNoEncontrado + camino + "campaña no registrada (migración R1-06)"
  · JSON ilegible     → ErrorEstadoInvalido        (patrón _cargar_modelo:79)
  · esquema inválido  → ErrorEstadoInvalido
  · versión != 1      → ErrorEstadoInvalido nombrando "migración"
  · id != campaña_id  → ErrorEstadoInvalido "campaña en el directorio equivocado"
```

R1-01 **no** conecta `cargar_campaña` al `SesionInteractiva`: el bucle sigue resolviendo
`self.campaña_id` como hoy (`bucle.py:255`), porque cambiar el mecanismo de selección es
R1-04.

## 9. Flujo de persistencia

`escribir_meta_por_texto(campaña_id, texto)` es espejo de
`escribir_estado_partida_por_texto` (`gestor.py:166`): `mkdir -p` del directorio,
`_snapshot_si_procede(campaña_id, destino, "meta")` (el snapshot se toma del fichero
**anterior**, no del nuevo) y `_escribir_json_atomico(destino, texto)`. El texto escrito
es byte a byte el que `_validar` huelló (§5.3): si cada ruta serializara por su cuenta, la
huella nunca coincidiría y `reparar` descartaría transiciones sanas (contrato ya escrito
en `_texto_de:49-58`).

## 10. Flujo de fallo y recuperación

Caída entre paso 5 y 6 deja `transicion_pendiente.json` con `target.ruta_rel =
"meta.json"` y su huella. `reparar(campaña_id)`:

- `_ruta_del_pendiente("meta.json", …)` cae en la **rama de cierre** (`:880`) →
  `ruta_campaña(id)/"meta.json"`, **el mismo fichero que escribió el paso 5**: reparar
  `meta.json` no requiere tocar esa función.
- huella coincide → apenda lo que falte (una vez por `id`) y quita el pendiente; huella no
  coincide (ausente o escrito por otra cosa) → `descartada`, cero eventos fantasma.
- tres `reparar` seguidos → `ausente` desde el segundo (idempotencia, I-4 de R0-03).
- **Verificado por ejecucion de la pasada 4** (no por deducción) con un pendiente sintético
  `{ruta_rel: "meta.json", huella: sha256(texto)}` y el fichero escrito: `_reparar` →
  `recuperada` con el evento, `referencia=nada`, pendiente eliminado, 1 evento en disco;
  segunda y tercera pasada → `ausente`; huella alterada → `descartada` **sin** añadir
  eventos; `_ruta_del_pendiente("meta.json") == ruta_campaña(id)/"meta.json"` → `True`.
  Ningún paso de `reparar` impone esquema ni serializador al objetivo:
  `_estado_del_pendiente` (`:654`) solo lee texto y `_huella_coincide` (`:682`) solo
  compara sha256.
- límite (S1, intacto): pérdida de alimentación no cubierta.

## 11. Qué **no** cambia y fronteras con las subfases siguientes

- **Ningún comportamiento observable cambia.** `SesionInteractiva` no crea, elige ni lista
  campañas; `cli.py` no gana flags; no hay tools `campaña.*`; `config/proyecto.json` no
  se toca (ni `campaña_activa` — R1-04 —, ni `tono_por_defecto`, ni la clave
  `auditoria.snapshots_por_turno`, que ningún código lee). La suite productiva pasa
  exactamente como pasaba.
- `existe_campaña` conserva semántica (I-5); sus 7 llamadas en `herramientas/**` no se
  tocan.
- `crear_campaña_si_no_existe` **no** escribe `meta.json`: serían metadatos implícitos no
  validados (nombre inventado, fecha del `mkdir`, versión arbitraria), es decir, la
  creación parcial que este ticket combate escrita desde dentro.
- **Requisito que este ticket le deja a R1-04:** el selector itera **solo directorios con
  `meta.json`**, y `existe_campaña` queda como puerta de validación de escritura. La
  obligación de *registrar* las campañas heredadas se **propone** en la línea de R1 de
  `docs/BACKLOG.md` al cerrar este ticket; **no** se da por aceptada `[v3:F11]`.
- **Sin cambios:** `config/proyecto.json`, `nucleo/bucle.py`, `cli.py`,
  `herramientas/**`, `persistencia/**`, `memoria/**`, `esquemas/{estado,ficha,combate,
  entidades,evento,narrativa}.py`, `pyproject.toml`, `Makefile`, `scripts/**`,
  `tests/_regreso/**`, `tests/conftest.py`. Los que **sí** cambian: `esquemas/__init__.py`,
  `esquemas/campaña.py`, `estado/gestor.py`, `estado/transicion.py` y los tests/docs de §14.
- **No entra:** `Aventura` (R1-02), biblioteca (R1-03), selector persistente ni
  `--campaña` (R1-04), `checkpoint.json`/autosave/`escena_actual.json` (R1-05),
  `scripts/migraciones/` ni `storage/_backups/` (R1-06), `GestorEstado.guardar_campaña`
  (`[v4:F7]`), la extensión B′ y la hoja `"transiciones"` (`[v4:F-1]`), la rama delegable
  (`§4`), el colapso de las tres copias del serializador (§5.3).
- **Ninguna aserción existente se relaja** para acomodar el cambio (I-9).

## 12. Versionado y compatibilidad

- `version_schema = 1`; el validator **rechaza cualquier valor ≠ 1** (no solo >1): no
  sabemos interpretar un 2, así que un 2 en disco es una anomalía que debe abortar, no
  reinterpretarse. Como el gate vive en el esquema, lo aplican a la vez la lectura
  (`cargar_campaña`) y la escritura (`_validar` hace round-trip del texto).
- R1-02/R1-03 introducirán `aventura_activa_id` ⇒ bump a 2 con su migración en
  `scripts/migraciones/00X_*.py` (`AGENTS.md §10`). **R1-01 no migra desde nada** (§1.4):
  no hay formato previo de campaña. Su entrega de "migración" es el *gate* que se niega a
  leer lo que no entiende + la política de versiones documentada en
  `docs/esquemas/campaña.md`; registrar las campañas heredadas es R1-06 (§21 D-3). El
  gatillo de `AGENTS.md §16` ("antes de modificar `storage/` de una campaña real") **no
  dispara** en R1-01 porque nunca escribe las 4 campañas reales (§18 R-3).
- Compatibilidad con las 4 campañas reales: **cero cambio observable**. No se les escribe
  `meta.json`; `existe_campaña` sigue dando `True`; `cargar_campaña` falla nombrando la
  migración pendiente. Como `storage/` está gitignorado y no puede ser fixture, el análogo
  reproducible de "campaña heredada" es el test **C-13** (§16.4), que monta una campaña
  **por la vía productiva**.

## 13. API pública / interna afectada

| superficie | cambio |
|---|---|
| `dm_agent.esquemas.campaña` | nuevo: `Campaña`, `VERSION_ESQUEMA_CAMPAÑA` |
| `dm_agent.esquemas.__all__` | + `Campaña`, `VERSION_ESQUEMA_CAMPAÑA` (7 → 9) |
| `dm_agent.estado.gestor` | + `texto_meta_persistido`, `GestorEstado.ruta_meta`, `.escribir_meta_por_texto`, `.cargar_campaña` |
| `dm_agent.estado.transicion.GestorTransiciones` | + `guardar_campaña`; token `"meta"` en `ESCRITORES_ESTADO` (`:107`) y en las dos ramas (`:324`, `:345`) |
| `dm_agent.estado.__init__` | **sin cambios**: nada del camino de `meta` se reexporta ahí (su única entrada al allowlist existe por el reexport histórico de `_escribir_json_atomico`) |

## 14. Archivos y símbolos modificados + plan TDD

**Nuevo:** `src/dm_agent/esquemas/campaña.py` · `tests/test_campaña_esquema.py` ·
`tests/test_campaña_gestor.py` · `tests/test_campaña_transicion.py` ·
`docs/esquemas/campaña.md` · `docs/decisiones/0008-campana-contenedor.md`.
**Modificado:** `src/dm_agent/esquemas/__init__.py` · `src/dm_agent/estado/gestor.py` ·
`src/dm_agent/estado/transicion.py` · `tests/test_auditoria_rutas_mutacion.py` ·
`docs/estado/gestor_estado.md` · `docs/ARQUITECTURA.md` (§3 "Parcial o ausente" `:62` y
§11 `:347-375`) · `docs/PLAN_FASES.md` (línea R1.1, `[v2:F-14]`) · `docs/BACKLOG.md`
(cierre de R1-01 + propuesta de obligación para R1-04/R1-06, `[v3:F11]`).
**Sin cambios:** `nucleo/**`, `herramientas/**`, `cli.py`, `config/**`, `memoria/**`,
`persistencia/**`, `pyproject.toml`, `Makefile`, `scripts/**`, `tests/_regreso/**`,
`tests/conftest.py`.

**Orden TDD:**

1. **G-E** (universo de escritores de `GestorEstado` derivado del AST, `==` tabla) +
   **G-X** (retirar las dos entradas fantasma del allowlist — `memoria/combate.py`,
   `memoria/estado.py` — con su guarda de existencia) → verde sobre el árbol actual.
2. **G-L** (`∅`, cinco escritores, `AUTORIZADOS_A_ESCRIBIR = {estado/gestor.py,
   estado/transicion.py}`) + **G-L2** (`∅`) → verde.
3. **G-B** (B1 = `∅` por **diferencia**, B2 = `∅` con el vocabulario de B del §6) → verde.
4. **G-C** (tabla de rutas del conmutador; import del producto **dentro del test**) → verde.
5. Esquema `Campaña` + sus tests de unidad (§16.1).
6. Gestor: `texto_meta_persistido`, `ruta_meta`, `escribir_meta_por_texto` (con su fila en
   `_ESCRITORES_SIN_EVENTO`, diff visible que **G-E** exige) y `cargar_campaña` con sus 5
   estados de error (§16.2).
7. Conmutador: token `"meta"` en `ESCRITORES_ESTADO`/`_ruta_del_escritor`/
   `_escribir_por_texto`, `GestorTransiciones.guardar_campaña`, orden de pasos observado,
   no-sobrescritura (§16.3).
8. Recuperación: `OSError` en el `append`, reparación con conmutador nuevo, idempotencia,
   huella alterada (§16.3).
9. Docs: `docs/esquemas/campaña.md`, `docs/estado/gestor_estado.md`, `docs/ARQUITECTURA.md`,
   ADR-0008, desviación en `docs/PLAN_FASES.md`, cierre en `docs/BACKLOG.md`. Gates (§20).

## 15. Refutaciones obligatorias

Regla de R0: **toda guarda nueva se refuta introduciendo la violación y viendo el rojo**.
El estado de verificación es el de una ejecución real (§17), no una predicción.

| id | violación inyectada | guarda | resultado **ejecutado** |
|---|---|---|---|
| **R-A** | mutador de campaña en `GestorEstado`, en **ambas formas** (escribe directo / delega en `self.transiciones`) | **G-B1** | `G_B1 = {guardar_campaña}` → rojo; **función suelta de módulo** → `∅` (no es mutador según el predicado); árbol real → `∅`. Con `&` (la fórmula de la v4) la guarda era roja **hoy** y ningún negro podía dar esto |
| **R-B** | retirar la extensión A: función de módulo que llama `gestor.guardar_campaña` | **R1 + `ESCRITORES_ESTADO`** | **registrado corregido `[v5:F-4]`**: `31 passed` **sin** la extensión y **`1 failed, 30 passed` con** ella (`R1 estado/_negro_gestor_campana.py:5 gestor.guardar_campaña`). La v4 anotó `31/31`: lo midió con `_auditar_fragmento`, que audita el fragmento aislado y **nunca** lo ve el recorrido del árbol. A era portante para esa forma; lo que R1-01 no entrega es la forma (D-6) → §18 R-14 |
| **R-C** | escritor `escribir_meta_por_texto` en `GestorEstado` **sin** fila en la tabla | **G-E1** | `FAILED test_G_E1_el_universo_de_escritores_se_deriva_del_arbol…`; y **`test_los_escalones_sin_log_no_decan_a_un_escritor_por_duplicado` queda verde** — el nombre que la v4 registraba era falso. Con la fila añadida, los **dos** literales esperados deben moverse y entonces todo queda verde (el "diff visible") |
| **R-D1** | tool en `herramientas/` que escribe `meta.json` por `escribir_meta_por_texto` | **G-L** | 1 marca: `{("herramientas/_negro_meta.py","escribir_meta_por_texto")}`; árbol real `∅` |
| **R-D2** | función de módulo fuera de los 2 permitidos que escribe `fichas/*.json` | **G-L** | 1 marca: `{("nucleo/_negro_fichas.py","escribir_ficha_por_texto")}`. Con la lista de 7 de la v3 daba `∅` |
| **R-D3** | mover un permitidor de `AUTORIZADOS_A_ESCRIBIR` a `herramientas/` | **G-L2** | `G_L2 ≠ ∅` → rojo; árbol real `∅` |
| **R-E** | constante de escritor nueva en **una** de las dos funciones del conmutador | **G-C1** | `{'estado_partida','fichas'}` vs `{'estado_partida','fichas','meta'}` → rojo; el cambio legítimo completo (token + dos ramas) → verde |
| **R-F** | nombre fantasma en un vocabulario de escritores | **G-B2** | `G_B2 = {guardar_campaña}` → rojo; árbol real `∅` |
| **R-G** | `ALLOWLIST_PRIMITIVOS` con una ruta inexistente | **G-X** | hoy `≠ ∅` (dos entradas fantasma: `memoria/combate.py`, `memoria/estado.py`) → rojo; tras retirarlas `∅` → verde |
| **R-H** | `meta.json` con `version_schema: 2` leído por `cargar_campaña` | gate de versión del esquema (§12) | **no es refutación de scanner**: test de comportamiento `[v2:F-15]` |
| **R-I** | crear campaña apendando el evento aparte (sin pendiente) | **G-L** + test "sin eventos ⇒ cero escrituras" | G-L cubre la escritura aparte (R-D1); el test cubre el evento ausente |

Cada refutación **ejecuta** el scanner/derivación y aserta **"difiere del blanco"** con el
**mismo tipo** (set vs set, dict vs dict, lista vs lista), nunca `!= []` sobre un
`dict`/`set` (un `dict` nunca es `== []`, lo que haría la refutación infalsable
`[v3:F9]`). Y en el mismo test, `== blanco` sobre el árbol real.

## 16. Plan de tests

### 16.1 `tests/test_campaña_esquema.py` (unidad)

Defaults y `version_schema == 1` · `extra="forbid"` rechaza campo desconocido · `id` y
`nombre` vacíos o en blanco rechazados (`CadenaNoVacia`) · `version_schema = 2` y `= 0`
rechazados con "migración" en el mensaje · round-trip: `texto_meta_persistido(c)` valida
contra el esquema y devuelve el mismo texto (contrato del serializador único) · `creado_en`
es ISO-8601 parseable y UTC.

### 16.2 `tests/test_campaña_gestor.py` (integración)

`ruta_meta`/`cargar_campaña` con campaña inexistente → `ErrorEstadoNoEncontrado` que nombra
"migración" **y** `existe_campaña() is True` (I-5) · `meta.json` ilegible →
`ErrorEstadoInvalido` · esquema inválido (campo de más) → `ErrorEstadoInvalido` ·
`version_schema: 2` en disco → `ErrorEstadoInvalido` con "migración" · `id` ≠ directorio →
`ErrorEstadoInvalido` "directorio equivocado" · `escribir_meta_por_texto` escribe
exactamente `texto_meta_persistido(c)` y con `snapshots=True` el snapshot más reciente
contiene los bytes **anteriores** (criterio de
`tests/test_transicion_tools.py:1076-1090`) · un `meta.json` sin fichas ni combates es una
campaña válida (el contenedor no exige contenido).

### 16.3 `tests/test_campaña_transicion.py` (transición y recuperación)

Creación → `meta.json` byte a byte esperado + exactamente **1** línea `campaña_creada` y
`transicion_pendiente.json` ausente al final · **sin eventos → `ValueError` con cero
escrituras** (`ruta_meta().exists() is False`, `eventos.jsonl` no existe) · **dos
creaciones** → la segunda roja y `meta.json` y `eventos.jsonl` **byte a byte idénticos** ·
**orden de pasos** observado con monkeypatch (pendiente → estado → append → unlink),
espejo de `tests/test_transicion_estado.py:275-333` · `OSError` inyectado en el `append` →
pendiente vivo con huella; `reparar` con un **conmutador nuevo** recupera **exactamente 1**
evento; `reparar` ×3 idempotente; huella alterada a mano → `descartada` y cero eventos
fantasma; el pendiente de `meta.json` resuelve a `gestor.ruta_meta(...)` (aserción explícita
de la ruta); `referencia` del pendiente es `None` (`_validar_referencia` lo acepta).

### 16.4 Arquitectura y contrato (en `tests/test_auditoria_rutas_mutacion.py`)

G-B (B1 por diferencia / B2), G-C (C1/C2), G-E, G-L + G-L2 y G-X, cada una con su blanco
sobre el árbol real y su negro sobre un árbol inyectado (§15, §17). Más el test **C-13** de
campaña heredada (análogo reproducible de las 4 reales, §19).

### 16.5 Regla de montaje

La lectura del contenedor **solo** se ejercita por los métodos productivos
(`cargar_campaña`); los tests escriben `meta.json` a mano **únicamente** para los
escenarios de fallo (huella alterada, directorio equivocado, versión futura). El scanner de
auditoría solo recorre `SRC = src/dm_agent`, así que montar ficheros en `tmp_path` no
dispara ninguna guarda y no abre ningún bypass productivo (la lección de R0 prohíbe abrir un
bypass **en `src/`** para facilitar fixtures; aquí no se añade ninguno).

**Dos condiciones para las copias de refutación `[v5:D]`:** (a) `shutil.copytree(...,
ignore=shutil.ignore_patterns("__pycache__"))` — una copia que arrastre `.pyc` audita
basura; (b) **nunca** montar la copia dentro del repo: `descubrimiento` recorre el árbol y
un árbol duplicado dentro de `tests/` o de la raíz envenenaría los universos de la línea
base. Coste medido de una copia: 748 KB, 0.24–0.82 s por refutación.

## 17. Mecanismo de inyección real `[v2:F-5, v4:F3]`

**No funciona** auditar una copia de `src/dm_agent` en `tmp_path` con `_auditar`:
`_relativo` (`:116`) resuelve `relative_to(SRC)` con `SRC` de módulo y lanza
`ValueError: '…/__init__.py' is not in the subpath of '…/src/dm_agent'` (reproducido).
Tampoco sirve `_auditar_fragmento` (`:657`) para guardas de conjunto/tabla: audita un único
`FunctionDef` **con un módulo suelto escrito en `SRC`**, y —crítico— **el recorrido del
árbol de las guardas de conjunto nunca lo ve**. Medir con `_auditar_fragmento` un negro que
una guarda de árbol debe ver produce el falso verde con el que la v4 creó refutar su
extensión A `[v5:F-4]`.

**Regla de raíz `[v5:F-3]`:** toda derivación que reciba `raiz` resuelve el relativo
**contra esa `raiz`**; ninguna puede apoyarse en `_relativo` (fijo a `SRC`). Cuatro
derivaciones aceptan raíz y son las únicas usables sobre una copia:
`_archivos(raiz)`, `_escalones_sin_log(raiz)`, `_escritores_sin_evento_por_escritor(raiz)`,
`_llamadores_de_escalones(raiz)`. Ejecutado: un negro de G-L que usaba `_relativo` no se
ponía rojo, **fallaba con `ValueError`** — el propio error de §1.11.

**Protocolo obligatorio para las refutaciones:**

1. **Copiar** `src/dm_agent` a un directorio de `tmp_path` (con `ignore=__pycache__`) e
   inyectar allí la violación con el **diseño exacto** de §5 (mutador dentro del
   `ClassDef`, con la forma `self.escribir_meta_por_texto(...)` o
   `self.transiciones.guardar_campaña(...)`; tool con `self.<gestor>`).
2. Ejecutar sobre esa copia las **cuatro** derivaciones con raíz, y las derivaciones AST
   propias de G-B/G-C (que también toman la raíz por parámetro).
3. Para las reglas de AST del escáner sobre un **módulo suelto** (R1/R2/R3/R5–R8) usar
   `_auditar_fragmento`, **y además** verificar que el árbol real queda intacto
   (`git status --porcelain` idéntico y la suite de auditoría otra vez verde). El assert se
   ejecuta **con la inyección presente**: un `finally` que la borre antes del assert
   produce un falso verde.

**Evidencia ejecutada (condición de admisibilidad de las guardas de §6):**

- **Blanco global con G-E + G-X + G-L + G-L2 + G-B + G-C aplicadas, árbol intacto:**
  `46 passed` en `tests/test_auditoria_rutas_mutacion.py` y **`1641 passed`** completos;
  `python scripts/check_linea_base.py` → *✓ contrato de regresión válido* (sin re-anclar).
- **G-E** negro R-C (solo el escritor, sin fila en la tabla) → `2 failed, 40 passed`
  (`G_E1` y su par de derivación); **el test preexistente `test_los_escalones_sin_log…`
  queda verde**: eso es exactamente la ceguera que G-E repara. Con la fila y los dos
  literales actualizados → `42 passed`.
- **G-L** → árbol real `∅`; R-D1 → 1 marca; R-D2 → 1 marca. Con la lista de 7 de la v3,
  R-D2 daba `∅`: prueba de que el ancho del permiso era el defecto.
- **G-B** → árbol real `∅`; mutador **delegando** → `{guardar_campaña}`; mutador
  **escribiendo directo** → `{guardar_campaña}`; **función suelta** → `∅`; nombre fantasma en
  el vocabulario → `G_B2 ≠ ∅`.
- **G-C** → hoy `{'estado_partida','fichas'}` en ambas funciones; constante en una sola →
  rojo; el paso 7 completo (token + dos ramas) → verde (`45 passed`).
- **G-X** → hoy `≠ ∅` con las dos rutas fantasmas; `∅` tras retirarlas.
- **R-B / extensión A** → `31 passed` sin ella, `1 failed, 30 passed` con ella (forma de
  función de módulo). Queda como §18 R-14, **no** como guarda del ticket.
- **Extensión B′ (hoja `transiciones`)** → con la hoja, el negro marca R2
  (`R2 …:3 transiciones.guardar`); sin ella, `[]` **con y sin** `ESCRITORES_GENERICOS`. La
  hoja no la necesita ningún módulo de `src/` (0 ocurrencias de `transiciones.guardar`) y
  por eso no se compra: §18 R-8.

## 18. Riesgos residuales (honestos)

- **R-1** La auditoría es estática: no demuestra que la vía correcta sea la *única*, solo
  que no hay otra escrita hoy (límite de R0-03 §11).
- **R-2** Sin CI, borrar el verificador de línea base sigue sin ser detectable (límite H.3
  de ADR-0007).
- **R-3** `snapshots/` son copias con nombre, no un backup de campaña con retención
  (`storage/_backups/` es R1-06); el gatillo de `AGENTS.md §16` no dispara aquí porque
  R1-01 nunca escribe `storage/` real.
- **R-4** La coherencia `meta.json` ↔ `estado_partida.json` ↔ `fichas/*.json` no la
  verifica este ticket: sin concepto de "sesión" no tiene semántica (R1-05).
- **R-5** Las 4 campañas reales quedan **sin registrar** hasta R1-06 y
  `crear_campaña_si_no_existe` seguirá creando campañas no registradas por la vía
  productiva (I-3, fijado por C-13). Decisión, no olvido.
- **R-6** `reparar` resuelve `meta.json` por la rama de cierre de `_ruta_del_pendiente`; si
  un segundo `GestorEstado` con otra raíz escribiera `meta.json`, esa rama apuntaría a la
  raíz equivocada (riesgo preexistente, `transicion.py:841-879`, no ampliado).
- **R-7** Durabilidad: `fsync` de fichero, no de directorio (S1 de ADR-0006).
- **R-8** R1 **no** audita el **receptor** `transiciones`: una tool que mutase por
  `self.transiciones.guardar_campaña(...)` no la ve R2, porque su hoja es `transiciones` y
  `HOJAS_GESTOR_ESTADO` no la contiene. Decisión `[v5:F-1]`: **no** se añade la hoja ni
  `ESCRITORES_GENERICOS` — ejecutado, el negro da `[]` con y sin la extensión, y la hoja no
  la necesita ningún módulo de `src/`. Cobertura real del hueco: **G-L** ve la *escritura*
  que esa llamada provocaría (por el nombre del escritor) y **C-5** ve la semántica. Límite
  confesado: una tool que mutase por `self.transiciones.guardar(...)` con un escritor que
  G-L no pulsara seguiría invisible — es el mismo límite de estilo que los ya documentados
  en el fichero.
- **R-9** `tests/test_auditoria_rutas_mutacion.py` acumula vocabularios humanos
  (`ESCRITORES_ESTADO`, `HOJAS_GESTOR_ESTADO`, `ESCRITORES_GENERICOS`,
  `_ESCALONES_SIN_LOG`, `_ESCRITORES_SIN_EVENTO`, `ALLOWLIST_PRIMITIVOS`,
  `AUTORIZADOS_A_ESCRIBIR`, `GREPS_DE_ACEPTACION`). Este ticket deriva **tres** universos
  (mutadores de `GestorEstado`, escritores de `GestorEstado`, rutas del conmutador), añade
  la guarda de existencia **G-X** y guarda el permiso con **G-L2**; los demás siguen humanos
  y así queda nombrado. Preexistente y **no** tocada:
  `_permitidores_escribir_sin_log` / `_MARCAS_ESCRITURA_SIN_LOG` (`:367-397`) no la llama
  ningún test — derivación decorativa del tipo que §6 E denuncia.
- **R-10** `[v4:F6]` Preexistente y no ampliado: `PRIMITIVOS_ATOMICOS` (`:64`) solo conoce
  `_escribir_json_atomico` y `_escribir_lista_atomico`; los imports de `_crear_exclusivo`
  (`transicion.py:74`), `_append_linea_duradera` y `_reescribir_contenido` (`eventos.py:26`)
  no los marca R4. Un bypass de `meta.json` con `_crear_exclusivo` escaparía a R4 **y** a
  G-L. Relevancia baja bajo el modelo de amenaza del fichero ("un patrón copiado, no un
  agente adversario": el patrón que se copia es `escribir_*_por_texto`, que G-L sí ve), pero
  se nombra para que R1-06 o un `chore:` lo cierren con su negro.
- **R-11** `[v5:F-8]` G-L ahora pulsa los **cinco** escritores de la campaña, así que el
  hueco que la v4 declaraba queda cerrado. Lo que sí queda: **un escritor cuyo nombre no
  esté en `ESCRITORES_ESTADO_DE_CAMPAÑA`** es invisible a G-L, y nada obliga a que un
  escritor nuevo entre en ese vocabulario (a diferencia de G-E, que sí deriva el universo de
  `GestorEstado`). Cubrirlo sería un quinto universo derivado; se nombra como límite.
- **R-13** `[v5:F-6]` El pliegue de **G-C** solo ve **constantes** comparadas contra
  `escritor`. Hoy no hay **ningún** literal comparado (verificado: `if escritor ==
  _ESCRITORES_*`), así que la fórmula está bien definida; pero una rama futura
  `if escritor == "meta"` escaparía. Su contrapartida sí está cubierta: **C-5** (escribir por
  la vía delegada y ver que el resultado es rojo).
- **R-14** `[v5:F-4]` Si una fase posterior añade un **mutador de `GestorEstado`** (p. ej.
  `GestorEstado.guardar_campaña`, que D-6 rechaza en R1-01), una llamada escrita como
  `gestor.<mutador>` **no** la ve R1 mientras su nombre no esté en `ESCRITORES_ESTADO` del
  auditor. Ejecutado: `31 passed` sin la extensión del vocabulario y `1 failed, 30 passed`
  con ella — la extensión **sí** es portante para esa forma; lo que R1-01 no entrega es la
  forma. La única guarda que cubre hoy ese hueco es **G-B1**, que deriva el mutador del AST y
  lo pulsa contra el vocabulario: por eso G-B1 no puede retirarse aunque R1-01 no produzca
  mutadores. G-B1 es, declaradamente, una **guarda de regresión del vocabulario**, no una
  guarda de este ticket.
- **R-12** `[v3:F11]` El handoff a R1-04 es honesto pero **incompleto por diseño**: si
  R1-04 filtra el selector por `meta.json` y nadie acepta la obligación de registrar, las 4
  campañas reales no aparecerán. Por eso §11 pide explícitamente que la obligación quede
  escrita en el backlog al cerrar este ticket.

## 19. Criterios de aceptación verificables

`HEAD` = el commit de `main` vigente al **empezar** la implementación (`c717333` o el que
haya entonces).

1. `conda activate rpg && pip install -e .[dev] && pytest` verde. Ningún criterio, test ni
   mensaje menciona un número total de tests (errata R0-04-E1).
2. `ruff check .`, `ruff format --check .`, `mypy src/dm_agent`,
   `python scripts/check_perfil.py`, `python scripts/check_linea_base.py`, `make check` →
   salida 0.
3. `Campaña` existe con `extra="forbid"` y exactamente 4 campos;
   `VERSION_ESQUEMA_CAMPAÑA == 1`; un `version_schema` ≠ 1 aborta con "migración" en el
   mensaje.
4. `GestorTransiciones.guardar_campaña(campaña, [])` lanza **`ValueError`** (el tipo que
   `_preparar` lanza en `:787`) con **cero** escrituras: `ruta_meta().exists() is False` y
   `eventos.jsonl` no existe.
5. `guardar_campaña` dos veces ⇒ segunda llamada roja y `meta.json` y `eventos.jsonl`
   **byte a byte idénticos** a los de la primera.
6. `OSError` inyectado en el `append` de una creación deja pendiente con
   `target.ruta_rel == "meta.json"`; `reparar` con un **conmutador nuevo** da
   `estado == "recuperada"` con **exactamente 1** evento; dos `reparar` más dan `ausente`;
   con la huella alterada da `descartada` y `eventos.jsonl` no crece.
7. Un directorio de campaña sin `meta.json` da `existe_campaña() is True` y
   `cargar_campaña()` falla nombrando "migración" (nunca "corrupta").
8. `meta.json` escrito a mano con `id` distinto del directorio ⇒ `cargar_campaña` rojo.
9. R-A…R-I (salvo R-H, que es de comportamiento) están en la suite y **ejecutan** el
   scanner/derivación sobre el árbol inyectado asertando **"difiere del blanco"** con el
   mismo tipo (no `!= []` sobre `dict`/`set` `[v3:F9]`), y `== blanco` sobre el árbol real.
   Cada guarda está definida en §6 con su **operador** escrito.
10. G-B, G-C, G-E, G-L, G-L2 y G-X están en verde sobre el árbol **antes** de que exista
    `escribir_meta_por_texto`; la fila `meta.json` de `_ESCRITORES_SIN_EVENTO` aparece en el
    paso 6 de §14, no antes.
11. Cero `skip`/`xfail`/`# noqa`/subproceso en los tests nuevos; cero cambios en
    `[tool.pytest.ini_options]` y en `tests/conftest.py`.
12. **Untracked preexistentes intactos `[v5:misc-11]`** (infalsable como diff de `git diff`:
    `git diff HEAD -- <rutas untracked>` está vacío **por construcción** y un untracked no
    puede aparecer como `D`/`R`). Asercional falsable: `test -e` de cada uno de los **7**
    caminos (`.claude/`, `.qwen/`, `.scratch/`, `doc/plans/`, `gauntlet-overrides.md`,
    `review-spec.md`, `review-standards.md`) sigue teniendo éxito, y **ninguno** aparece en
    `git diff --cached --name-only` ni en `git log -1 --name-only` del commit de
    implementación. **`docs/seguimiento/` sale de la lista: está *tracked* (`git ls-files` →
    2 ficheros), así que su `test -e` era infalsable por este ticket** y queda cubierto por
    C-14. Falsable a la baja: borrar o commitear cualquiera de los 7 lo pone rojo.
13. **Campaña heredada (análogo reproducible de las 4 reales):** tras `guardar_ficha` sobre
    una campaña inexistente, `existe_campaña() is True`, `ruta_meta()` no existe,
    `cargar_campaña()` nombra "migración" y el log no tiene eventos. Fija el residuo de
    I-3 y sustituye a no poder leer `storage/` (`.gitignore:35`).
14. **Zonas intocables:** `git diff --name-only HEAD -- config src/dm_agent/persistencia
    src/dm_agent/herramientas src/dm_agent/nucleo pyproject.toml Makefile scripts
    tests/_regreso tests/conftest.py docs/seguimiento` vacío. (Pathspecs **reales**,
    verificados: los diez dan 0 líneas hoy; la v1 usaba `persistencia/`, que no existe como
    ruta de primer nivel y hacía el criterio infalsable `[v2:F-15]`.)

## 20. Gates finales exactos del repo

```
conda activate rpg
pip install -e .[dev] && pytest
ruff check .
ruff format --check .
mypy src/dm_agent
python scripts/check_perfil.py
python scripts/check_linea_base.py
make check
```

## 21. Impacto sobre R0-04 y decisiones aplicadas

### 21.1 Impacto sobre el contrato de regresión `[v5:F-10]`

- **No hay que regenerar `tests/_regreso/linea_base.jsonl`:** def nueva ⇒ estado `nuevo` ⇒
  verde (`scripts/_regreso/diferencial.py:192-201`), y un miembro nuevo de cualquier
  universo es libre (`:286-305`). **Ejecutado:** tras aplicar los pasos 1-4 y 15 defs
  nuevas, `check_linea_base.py` → *✓ contrato de regresión válido*, sin re-anclar.
  Re-anclar la base con `materializar_linea_base.py` queda **prohibido** en este ticket: no
  lo pide ningún criterio.
- **Suelo universal, con su límite:** toda def nueva necesita `n_comprobaciones ≥ 1`
  (`descubrimiento.py:192` suma aserciones llamadas), **pero el control de trivialidad
  (`_es_trivial`, `diferencial.py:68-89`) solo se consulta para defs que ya están en la
  base.** Ejecutado: una def nueva cuyo único assert es `assert True` pasa el gate con
  salida 0. Consecuencia operativa: **las refutaciones de este ticket no pueden ser
  `assert True`** — no porque el gate lo impida, sino porque un assert trivial no refuta
  nada (es el criterio que la pasada 3 aplicó a las guardas, aplicado ahora a los tests). Y
  `cambiado_no_debil` está documentado (`diferencial.py:16,39,58`) pero **nunca se produce**:
  la protección real es que **quitar** una aserción da `debilitado` (exit 1) y cambiar solo
  un literal esperado da verde.
- **Prohibido en `tests/**` (Zona A, verificado en `reglas.py:146-190` y
  `check_linea_base.py:294-333`):** subprocesos, `skip/skipif/xfail/pytest.skip/exit/fail`,
  API de warnings, `# noqa`. De ahí que **todas** las refutaciones sean in-process y que el
  import del producto de G-C tenga que ir **dentro del test** (`E402` sin `# noqa`
  posible). Con `filterwarnings = ["error"]` (`pyproject.toml:56-59`) los tests nuevos no
  pueden emitir warnings.
- **Sin cambios** en `[tool.pytest.ini_options]`, sin fichero de config rival, sin hooks
  nuevos en `tests/conftest.py` (el inventario de hooks es una tabla autoritativa vacía:
  cualquier hook nuevo es rojo).
- **Puntos reales de ampliación:** `_ESCRITORES_SIN_EVENTO` (`:402`) y su assert (`:980`)
  ganan la fila `escribir_meta_por_texto → "meta.json"` (**dos** literales a mover, por eso
  G-E2 se pliega en G-E1); `_escalones_sin_log` (`:400`) y su assert (`:965`) **no** cambian
  (`[v3:F8]`); `ALLOWLIST_PRIMITIVOS` (`:68`) **pierde dos entradas fantasma** con la guarda
  **G-X** (paso 1 de §14); `ESCRITORES_ESTADO` (`:50`), `ESCRITORES_GENERICOS` (`:58`) y
  `HOJAS_GESTOR_ESTADO` (`:59`) **no** cambian (`[v4:F1]`, `[v5:F1]`, §6 A).
  `ESCRITORES_CRUDOS` (`:128`) **no** cambia: pulsa atributos llamados dentro de
  `nucleo/mutaciones.py`, y ahí no aparece ningún nombre nuevo. `ALLOWLIST_ESCRITORES`
  (`:91`) **no** cambia: `estado/transicion.py` ya está permitido y `meta.json` se escribe
  desde `estado/gestor.py`. Ninguna aserción existente puede **bajar** de métricas: quitar
  una aserción es `debilitado` (rojo), y cambiar solo el literal esperado es `sin_cambio`.
- El descubrimiento es AST-derivado: ningún módulo ni test nuevo hay que registrarlo en
  lista alguna (condición 5 de `scripts/check_linea_base.py:184-196` deriva los módulos de
  guarda por cierre de imports). Y las copias de refutación van **fuera** del repo, donde
  `descubrimiento` no las ve (§16.5).

### 21.2 Decisiones aplicadas

- **D-1 — `Campaña` con 4 campos** = desviación declarada de `PLAN_FASES.md:155-156`
  (línea R1.1), justificada por la tabla §5.2; se anota en el plan y en el ADR
  `[v2:F-14]`.
- **D-2 — `Campaña` dentro del perímetro del conmutador** (no registro de metadatos al
  margen): §4.
- **D-3 — "migración" en R1-01 = gate de versión + política documentada**, no script: no
  hay formato previo del que migrar (§1.4). R1-06 hereda el registro de las campañas
  heredadas — obligación que hoy el backlog **no** tiene escrita y que este ticket le
  **propone** `[v3:F11]`.
- **D-4 — Los cambios de auditoría se limitan a §6** (seis guardas: G-B, G-C, G-E, G-L,
  G-L2, G-X) y **cero** extensiones de vocabulario R1/R2. Lo demás queda fuera con la
  verificación que lo tumbó. Son aditivos, no debilitan nada y no abren R0-03 por bug
  crítico, así que `AGENTS.md §14` no exige issue previo.
- **D-5 — `existe_campaña` no cambia de semántica** (I-5); la reconciliación con el
  selector es R1-04, con el requisito de §11.
- **D-6 — La superficie del mutador es solo `GestorTransiciones.guardar_campaña`;**
  `GestorEstado.guardar_campaña` no entra (sin llamador = producto-muerto y test-muerto). Su
  asimetría queda declarada: el mutador del conmutador **sí** tiene cuerpo ejecutado por
  C-4…C-8, y el de `GestorEstado` no lo tendría por nadie; el hueco de auditoría que la
  ausencia abre está en §18 R-14, no escondido.
- **D-7 — El módulo se llama `esquemas/campaña.py`** (ñ), consistente con `AGENTS.md §19`,
  ADR-0001 y `tests/test_campaña_integrada_f4.py`. Verificado por el orquestador: importa,
  pasa `pytest`/`ruff check`/`ruff format --check`/`mypy`, y no hay script en la raíz que
  colisione por `sys.path` (solo `scripts/`).

## 22. Fuera de scope

Todo lo de §11, §18 y §16 (retiradas documentadas de la v3); SQLite/broker/event-sourcing
(ADR-0005 difiere SQLite); RAG, memoria narrativa nueva, biblia (R8); UI/TUI (R9);
multi-campaña simultánea; `--campaña`; `checkpoint.json`; `aventuras/`;
`escena_actual.json`; `scripts/migraciones/`; `storage/_backups/`; CI o pre-commit;
dependencias nuevas; abrir R0-03 por bug; conectar `auditoria.snapshots_por_turno` (clave
que ningún código lee); regenerar la línea base; cambiar `ESCRITORES_ESTADO`,
`ESCRITORES_GENERICOS` u `HOJAS_GESTOR_ESTADO`; redefinir `ALLOWLIST_PRIMITIVOS`,
`PRIMITIVOS_ATOMICOS` o `ESCRITORES_CRUDOS`; alinear `marcar_activo`/`limpiar_activo` con el
vocabulario R1.
