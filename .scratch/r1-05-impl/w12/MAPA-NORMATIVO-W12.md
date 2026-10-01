# MAPA NORMATIVO R1-05 · W12 — PRODUCT GUARDS / ESCAPE HATCHES

> Extracción **literal** del contrato de W12 desde
> `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK) y
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (PLAN §W12).
> Producido **ANTES** del código (regla principal del dispatch W12).
> HEAD de partida: `13a82da` (W11 cerrada y congelada). Baseline: `pytest -q` → 3160 passed.
>
> Si una fila no puede derivarse literalmente de kernel/PLAN, se marca **HARD STOP**.
> W12 **no** crea semántica nueva: hace imposible saltarse una semántica ya existente.

---

## 0. Fuente literal del contrato W12

### 0.1 PLAN §W12 (líneas 1332-1385, cita literal)

> **### W12 — PRODUCT GUARDS / ESCAPE HATCHES**
>
> **Objetivo.** Cerrar las vías no permitidas, **sólo después** de que el nuevo camino
> productivo (W9 main loop + W8b gate) esté funcional: `transiciones=None` en el borde
> productivo (prohibido), `INTERNAL` no invocable externamente (reafirmación), ningún
> efecto fuera del coordinator, AST guard del camino directo.
>
> **Precondiciones.** W11. (El nuevo path funcional ya existe; los guards no rompen producto.)
>
> **Ficheros previstos.**
> - `src/dm_agent/nucleo/bucle.py` (modificar): el borde construye **siempre** el conmutador
>   y lo reparte **una vez**; aserción de que las factories de `nucleo/` reciben conmutador
>   y `ctx.tx`.
> - `tests/test_auditoria_rutas_mutacion.py` (ampliar): regla nueva que prohíbe que los
>   módulos de `nucleo/` construyan adaptadores con `transiciones=None`.
> - `tests/test_auditoria_guards_r1_05.py` (nuevo): AST sobre efectos fuera del coordinator;
>   capability.
>
> **Cambios productivos.** Guards y cableado forzado.
>
> **Cambios de tests.** Los anteriores + casos negativos/positivos de las reglas nuevas.
>
> **Invariantes del kernel implementadas.** NK4.8, NK11.1 (prohibición), N2, N3.
>
> **Crash windows introducidas.** Ninguna.
>
> **Recovery disponible en ESA MISMA WAVE.** No aplica.
>
> **Tests exactos.**
> - `pytest tests/test_auditoria_rutas_mutacion.py tests/test_auditoria_guards_r1_05.py -v`
> - `pytest -q`
>
> **Gate.** `pytest -q`, `ruff check .`, `mypy src/dm_agent`.

### 0.2 Kernel — cláusulas citadas por W12

| cláusula | cita literal (extracto) |
|---|---|
| **NK4.8** (línea 1749) | «La vía directa de `nucleo/mutaciones.py` con `transiciones=None` (escribir estado sin `P`) **se declara fuera del protocolo de R1-05** y se **prohíbe en el borde productivo**. Sigue existiendo para fixtures y montaje de escenario (no se borra). El borde construye **siempre** el conmutador y lo reparte **una vez**. La prohibición se aserta por AST: los módulos de `nucleo/` que construyen adaptadores deben cablear el conmutador.» |
| **NK11.1** (línea 3282) | «**Todo** punto de entrada externo ejecuta una **FASE 0 read-only** antes de `BEGIN`.» … «El gate cubre los **dos** vocabularios. **Ninguna excepción, para ninguna tool INTERNAL:** una herramienta `INTERNAL` **jamás** es invocable por `/tool`, por los comandos cómodos ni por el LLM, **tampoco** `turno.confirmar`. **Prohibido** una constante con forma de lista de nombres de tools a ocultar fuera del registro. **Tools `INTERNAL` en R1-05: sólo `turno.confirmar`.**» |
| **NK11.8** (línea 3976) | «El coordinador **construye el `TARGET` en memoria** y llama **programáticamente** a una tool **registrada** del conmutador, `turno.confirmar` … **El coordinador NO escribe `M` directamente.**» |
| **N2** (línea 1207) | «**Toda salida de un productor durable parsea y pasa `validar_U`.** Ningún productor canónico publica una forma que el validador rechace.» |
| **N3** (línea 1208) | «**El INTENT durable precede a todo efecto físico.** Ningún camino productivo escribe un efecto sin `U` durable con `fsync` que lo inscriba completo.» |
| **NK4.7-quater** (línea 1720) | «Toda escritura real (a `S`, `N`, `E` o estado de dominio) **debe** aparecer como `EfectoPersistido` preinscrito en el `ToolInvocationPlan` de su invocación. Un **writer directo oculto** fuera del plan … **no está permitido** bajo R1-05.» |

### 0.3 Invariantes de trabajo del PLAN (I-W8, I-W13)

| id | cita |
|---|---|
| **I-W8** | «**§8 AGENTS**: ninguna ruta no-tool modifica `EstadoPartida`; el único escritor de `M` es `turno.confirmar` (tool `INTERNAL`).» |
| **I-W13** | «**NK11.1/NK11.8**: ninguna tool `INTERNAL` —en particular `turno.confirmar`— es alcanzable desde una petición externa (`/tool`, LLM); el gate precede al `BEGIN` y a `ejecutar`. **Ningún commit intermedio la expone.**» |

---

## 1. MAPA guard/criterio → cláusula → escape → path → blanco → negro → consecuencia

Formato exigido por el dispatch §1. «Blanco» = el árbol productivo actual pasa; «negro» = la
violación mínima inyectada produce RED en el guard correspondiente.

| ID | guard / criterio | cláusula | escape que impide | path afectado | blanco (árbol actual) | negro (mutación mínima) | consecuencia si falta |
|---|---|---|---|---|---|---|---|
| **G-W12-1** | Ningún módulo de `nucleo/` construye un adaptador/registro de tools sin el conmutador (`transiciones=None` u omitido) | NK4.8 | Un módulo nuevo (o edición de `bucle.py`) construye `_crear_registro`/`crear_tools_*`/`Mutador*` sin conmutador ⇒ escribe estado sin `P` y sin recovery | `src/dm_agent/nucleo/**/*.py` | `bucle.py` pasa `transiciones=self.transiciones` en las 6 factories mutantes y en `_crear_registro`; ningún otro módulo de `nucleo/` construye adaptadores | `_crear_registro(..., transiciones=None)` o quitar el kwarg en `bucle.py` ⇒ RED | Vuelve el camino directo productivo: un commit sin `P`, sin `U`, sin adjudicación (viola N3/I-W8) |
| **G-W12-2** | El borde productivo construye **siempre** el conmutador y lo reparte **una vez**; el registro cableado lo lleva `is` | NK4.8 | `SesionInteractiva` arranca con un registro sin conmutador (o con otro objeto distinto del cableado en `GestorEstado`) ⇒ las tools escriben sin pendiente | `src/dm_agent/nucleo/bucle.py` (`SesionInteractiva.__init__`, `_crear_registro`) | `self.transiciones` se construye siempre con `transiciones_de_bucle` y se pasa a `_crear_registro`; `TurnoConfirmar` del registro guarda ese mismo objeto | sustituir `transiciones=self.transiciones` por `None` o construir un segundo `GestorTransiciones` ⇒ RED | Dos conmutadores o ninguno: `reparar` no vería el pendiente que abrió la tool (dos lectores del mismo `transicion_pendiente.json`) |
| **G-W12-3** | Ningún efecto (escritura durable/física) ocurre fuera del coordinador en el camino productivo durable | NK4.7-quater, N3, N2 | El turno durable llama un writer directo (`Sesion.*`, `GestorEstado.guardar_*`, `GestorMemoriaNarrativa.registrar_entrada`, `write_text`/`write_bytes`/`open`) saltando `ctx.tx` | `src/dm_agent/nucleo/turno_durable.py`, `nucleo/bucle.py` (path durable) | `turno_durable.py` sólo usa `co.producir_efecto`/`preparar_*`/`ejecutar_invocacion`; `bucle.py`/`turno_durable.py` no llaman writers de fichero | inyectar `self.gestor.guardar_estado_partida(...)` en `turno_durable.py` ⇒ RED | Efecto físico sin INTENT durable (`U`): violación directa de N3; el efecto no es recuperable |
| **G-W12-4** | `INTERNAL` no invocable externamente (reafirmación); única INTERNAL `turno.confirmar`; `esquemas_disponibles` la omite; el gate precede a `ejecutar` | NK11.1, NK11.8, I-W13 | Reexponer `turno.confirmar` al LLM/`/tool`, degradar su capacidad a `PUBLIC`, o registrar una segunda tool INTERNAL fuera del gate | `src/dm_agent/herramientas/registro.py`, `herramientas/turno.py`, `nucleo/bucle.py` | `TurnoConfirmar.capacidad == "INTERNAL"`; `esquemas_disponibles` omite INTERNAL; `dispatch_api(EXTERNAL)` la rechaza; única INTERNAL registrada | `capacidad = CAPACIDAD_PUBLIC` en `TurnoConfirmar`, o permitir INTERNAL en `esquemas_disponibles` ⇒ RED | Una petición externa (LLM) escribe `M` sin FASE 0/bloque B: viola §8 AGENTS e I-W13 |
| **G-W12-5** | El writer único de `M` sigue siendo `turno.confirmar` vía despacho INTERNAL del coordinador (no instanciación directa ni escritura de `M` en `nucleo/`) | NK11.8, I-W8 | `nucleo/`/coordinador escribe `EstadoPartida` directamente o instancia `TurnoConfirmar` saltando el registro | `src/dm_agent/nucleo/turno_durable.py`, `estado/coordinador.py` | `TurnoDurable._coordinador` inyecta `despachador_interno=registro.dispatch_interno`; el coordinador no escribe `M` | hacer que `_coordinador` no pase el despachador interno, o escribir `M` con `GestorEstado` en el turno ⇒ RED | Se rompe NK11.8: el commit deja de pasar por la tool registrada/gate |

**Nota N2.** N2 se protege por composición: G-W12-1/2 impiden que exista un productor que
escriba sin pasar por el pipeline (un camino directo escribe una forma que ningún
`validar_U` valida como `U`); G-W12-3 exige que todo efecto salga por los productores del
coordinador, que son quienes construyen payloads que `validar_U` acepta. No se crea un
validador nuevo (§14 del dispatch: W12 no crea un segundo validador).

---

## 2. Precondición de alcance — ¿está determinado W12?

Sí. El PLAN fija objetivo, 3 ficheros, invariantes (NK4.8, NK11.1, N2, N3) y tests.
**No hay HARD STOP por indeterminación.**

Fuera de alcance (por PLAN y por dispatch §33-§35):
- W13 (matriz E2E acumulativa de crash), W14 (conformance global A1-A63).
- R1-06 (migración legacy, `M` v1, backups, retirada global de `Sesion.ultima`).
- Feature flags / env que desactiven durability, validation, binding o recovery.
- Nuevo estado durable, nuevo journal, nuevo campo `U`/`M`.

---

## 3. Recon del árbol real — escapes existentes (¿existen? ¿reachable? ¿ya cubiertos?)

| escape candidato | ¿existe? | ¿productivo? | ¿reachable? | ¿ya bloqueado? | ¿W12? |
|---|---|---|---|---|---|
| `_crear_registro(transiciones=None)` omitiendo el conmutador | Sí (default `None`) | No (bucle siempre pasa `self.transiciones`) | Sí, cualquier módulo de `nucleo/` podría llamarlo sin conmutador | Parcial: `test_bucle_pasa_el_conmutador_a_todas_las_factories` exige el kwarg en `bucle.py` pero **no** comprueba que no sea `None` ni cubre `_crear_registro`/`nucleo/` entero | **W12 (G-W12-1/2)** |
| `AdaptadorTransicion`/`Mutador*` con `transiciones=None` | Sí (default normativo para fixtures) | No en `nucleo/` (se definen, no se construyen ahí) | Sí desde `herramientas/` y tests | El default es deliberado (fixtures); sólo se prohíbe en el borde productivo | **W12 (G-W12-1)**, sólo `nucleo/` |
| Writer directo en `turno_durable.py` | No existe hoy | n/a | Sí (podría introducirse) | Sí: `test_auditoria_writers_directos.py::test_turno_durable_no_llama_writers_directos` (W9) | **W12 (G-W12-3)** refuerza y amplía al path durable del bucle |
| `INTERNAL` externa | No (gate W8b) | No | Sí si se degrada capacidad/filtro | Sí: `test_capacidad_internal.py` (W8b) | **W12 (G-W12-4)** reafirmación estructural |
| `TurnoConfirmar` instanciada sin registro | `desde_raiz` existe (usada en tests) | No en producto | Sí | Parcial | **W12 (G-W12-5)** |
| `getenv`/feature flags nuevos de R1-05 | No | n/a | n/a | n/a | **W12**: prohibir/introducir ninguno (§8) |
| `Sesion.ultima` fallback legacy | Sí | Sí (vía legacy R1-04) | Sí | Permitido temporalmente | **NO W12** (seam R1-06; PRESERVED) |
| `campaña_activa` fallback legacy | Sí | Sí (vía legacy R1-04) | Sí | Permitido temporalmente | **NO W12** (seam R1-06; PRESERVED) |
| `agente.responder` writers legacy | Sí | Camino previo sin `M` v2 | Sí (sin `M` v2) | Documentado como legacy/test-only | **NO W12** (documentado; W9) |

**Conclusión de recon.** No se crean guards contra paths inexistentes: G-W12-1/2 actúan
sobre el default real de `_crear_registro`/factories; G-W12-3/4/5 reafirman propiedades
ya implementadas en W8b/W9 y vigilan su reintroducción futura. Los seams legacy
(`Sesion.ultima`, `campaña_activa`, `agente.responder`) quedan PRESERVED BY DESIGN.

---

## 4. Allowlists / vocabularios afectados

| allowlist | uso W12 | acción |
|---|---|---|
| `ALLOWLIST_PRIMITIVOS` (`test_auditoria_rutas_mutacion.py`) | R4: primitivos atómicos | **No se amplía** |
| `ALLOWLIST_ESCRITORES` | R1/R2/R3 | **No se amplía** |
| `AUTORIZADOS_A_ESCRIBIR` / `PERMITIDOS_GL` | GL | **No se toca** |
| Conjunto derivado de factories mutantes (`_crear_registro`, 6 `crear_tools_*`, `Mutador*`) | G-W12-1 | Se deriva del árbol, sin entrada fantasma; un nombre nuevo ⇒ RED |

Ninguna allowlist se amplía sin cláusula normativa (dispatch §12/§HARD STOP).

---

## 5. Matriz de tests W12 (blanco/negro por guard)

| guard | test blanco (árbol real) | test negro (fragmento aislado / copia en `tmp_path`) |
|---|---|---|
| G-W12-1 | `test_w12_nucleo_no_construye_adaptadores_sin_conmutador` | fragmento en `nucleo/_w12_negro.py` con `_crear_registro(..., transiciones=None)` ⇒ marca |
| G-W12-2 | aserción de borde + `test_w12_borde_cablea_un_solo_conmutador` | copia de `bucle.py` sin pasar el conmutador ⇒ RED (o aserción directa del objeto) |
| G-W12-3 | `test_w12_turno_durable_efectos_solo_por_coordinador` | copia de `turno_durable.py` con writer directo inyectado ⇒ RED |
| G-W12-4 | `test_w12_internal_no_invocable_externamente` | copia con `capacidad=PUBLIC` en `TurnoConfirmar` ⇒ RED |
| G-W12-5 | `test_w12_escritor_unico_de_m_es_turno_confirmar` | copia de `turno_durable.py` sin `despachador_interno` ⇒ RED |

Todos los negros se inyectan sobre **copia aislada** (`tmp_path` / fragmento en `src` con
`try/finally`), nunca sobre `./storage`, y se restauran byte a byte (ver
`SENSITIVITY-W12.md`).

---

## 6. Determinación / HARD STOP

- Objetivo, invariantes, ficheros y tests de W12 **están** determinados por el PLAN §W12.
- **No hay HARD STOP.**
- Si al implementar apareciera la necesidad de: cambiar C2-LITE, crear schema durable,
  journal, cambiar commit/recovery/planner/proyección/startup, migrar R1-06, ampliar
  allowlist o debilitar un guard histórico ⇒ **HARD STOP** y reporte (dispatch §HARD STOP).

---

## 7. Corrección post-closure review (F-01 / F-02)

> Review Sol: `.scratch/r1-05-impl/w12/VERIFICACION-SOL-W12-GUARDS-CLOSURE.md`
> (0 Critical, 2 Moderate: F-01 y F-02). Corrección mínima: **sólo tests/helpers**;
> `src/` no cambia más allá de los +35 ya W12 de `nucleo/bucle.py`.

### 7.1 G-W12-3 — sumideros crudos y helpers (cierre F-01)

El guard ya **no** exige co-ocurrencia `producer`+`writer` en la misma `FunctionDef`
(era el escape). Evalúa el módulo/función como unidad estructural:

- **Sumideros físicos crudos** en TODO `nucleo/*.py`: `open`/`Path.open` (sólo con modo
  de escritura: `w`/`a`/`x`/`+`), `os.open` (flags `O_WRONLY`/`O_RDWR`/`O_TRUNC`/
  `O_APPEND`/`O_CREAT`), `os.replace`/`rename`/`unlink`/`remove`/`rmdir`, `json.dump`,
  `shutil.*`, `Path.write_text`/`write_bytes`.
- **Writers productivos conocidos** en cualquier función de `nucleo/`, con la única
  exención de las funciones legacy pre-W12 `agente.responder`,
  `bucle._cerrar_fallback`, `bucle._dispatch_y_formatear` (exención símbolo a símbolo;
  R1-06 las retira). No se exime ningún módulo entero.
- **No** marcan: `open("r")`, `Path.open("r")`, `json.dumps`, lecturas.

### 7.2 G-W12-1/R9 — descubrimiento por firma (cierre F-02)

El universo de constructores con parámetro `transiciones` se **deriva por firma**
(`tests/_auditoria_w12_ast.py`) de TODO `nucleo/` y `herramientas/`: no hay
`_ADAPTADORES_CON_CONMUTADOR` ni 7 módulos hardcodeados. El detector:

- resuelve aliases de import (`from X import f as g`, `import X as x`, `foo.f`);
- hace el dataflow mínimo `Name -> None` (`t = None; f(..., transiciones=t)`);
- cubre paso posicional (`f(..., None)`) y omisión del argumento;
- descubre en la propia unidad de traducción adaptadores/factories declarados
  (**fail-closed**: un adaptador nuevo sin clasificar entra solo).

### 7.3 G-W12-5 — scan de todo `nucleo/` (cierre F-02)

Escanea `nucleo/**/*.py` (no sólo `turno_durable.py`), resuelve aliases del
coordinador y exige `despachador_interno` en los owners autorizados
(`_coordinador`, `bootstrap_campaña`, `recuperar_bootstrap_campaña`). Cualquier otra
construcción en `nucleo/` es RED. Los coordinadores legítimos siguen verdes.

### 7.4 Frontera de evidencia

`SENSITIVITY-W12.md` §7 (S7–S13) reproduce las siete mutaciones. La suite W12 pasa de
**79** a **87** (`+8` tests: 6 negros nuevos, 2 blancos de no-falso-positivo), y la
suite completa de **3176** a **3184**.

### 7.5 Corrección F-03 — package-import / relative-import / fail-closed

> Micro-closure Sol: `.scratch/r1-05-impl/w12/VERIFICACION-SOL-W12-F01-F02-MICRO-CLOSURE.md`
> (0 Critical, 1 Moderate — F-03). `Aliases.resolver` no expandía un submódulo importado
> con `from pkg import sub` (ni relativos), y `_espec_de` saltaba en silencio (fail-open).

Corrección (sólo `tests/_auditoria_w12_ast.py` y tests):

- **Modelo normalizado de símbolo**: `Aliases._construir` normaliza imports relativos
  contra el paquete de la unidad (`from . import x` → `dm_agent.nucleo.x`;
  `from ..estado import x` → `dm_agent.estado.x`), y `resolver` expande un prefijo que
  vive en `self.simbolos` (`from pkg import sub` → `pkg.sub.Symbol`). Sin `substring`
  textual: todo es AST.
- **Fail-closed** (§21): si un call cuyo **nombre** pertenece al universo derivado por
  firma (R9) o es `CoordinadorUnidad` (G-W12-5) tiene un prefijo de módulo no resoluble,
  el detector emite violación `no resoluble/clasificado (fail-closed)` en vez de
  devolver “sin violación”. Un call desconocido **irrelevante** sigue GREEN (sin
  overreach).

Cierre abierto→cerrado: S14 (package-import adapter), S15 (package-import coordinator),
S16/S17 (relativos), S18/S19 (fail-closed). La suite W12 pasa de **87** a **95**
(`+8`) y la completa de **3184** a **3192**. Detalle en `SENSITIVITY-W12.md` §8 y
`VERIFICACION-W12-GUARDS.md` §12.
