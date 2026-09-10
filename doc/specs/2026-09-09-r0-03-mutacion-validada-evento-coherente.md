# SPEC FINAL v3 — R0-03: Mutación validada y evento coherente

> Estado: APROBADA PARA IMPLEMENTACIÓN por el spec-reviewer (pasada final).
> Origen: planner → spec-reviewer (v2: BLOCKED por F1/F2) → planner (v3) →
> spec-reviewer: **APPROVED FOR IMPLEMENTATION**.
> Cambios respecto a v2 marcados como `[v3:F1]`, `[v3:F2/F4]`, `[v3:F3]`, `[v3:F5]`.
> HEAD de especificación: `f3e3906` (main). Baseline: 1239 tests passed.

## 1. Estado actual probado

- **Rutas de mutación**: 31 sitios en `herramientas/**` (6 `hp_xp`, 5 tools
  `inventario` —`usar_consumible_curacion` emite 2 eventos/1 escritura—,
  2 + helper `condiciones`, 11 en `herramientas/combate.py` [10×
  `GestorCombateNarrativo.guardar` + 1× `guardar_ficha` :1382], 2 agujeros
  `ficha.guardar`/`ficha.actualizar`, 5 `entidad.guardar_*` vía
  `getattr(self.gestor, self._metodo_guardar)` en `herramientas/entidades.py:107`).
- **[v3:F1] Supervivencia de sesión verificada**:
  `herramientas/registro.py::dispatch` (~115–121) **propaga** excepciones de
  `ejecutar`. `nucleo/agente.py::_ejecutar_tool_call` (262–278) captura **solo**
  `HerramientaNoRegistrada` y `TypeError`. El REPL (`bucle.py:693`) captura solo
  `ErrorLLM` (y `EOFError/KeyboardInterrupt` en input); `_dispatch_y_formatear`
  (`bucle.py:423–440`) solo `HerramientaNoRegistrada`/`TypeError`. Los
  `except Exception` de `bucle.py:484/494/502` pertenecen a
  `_inferir_personaje_id` (cierre de sesión), **no** al despacho.
  **Consecuencia: hoy cualquier excepción del conmutador aborta el REPL.**
- **Doble estado autoritativo en una operación: no existe** (reconfirmado
  `[v3:F3]`): `combate.atacar_personaje` (`herramientas/combate.py:1378–1384`)
  escribe **o** ficha (si `impacta`) **o** nada; nunca ficha+combate en la misma
  invocación. Los únicos pares multi-archivo son `estado + activo.json`
  (`iniciar_combate` :450–451; `terminar_combate` :674–678), y `activo.json` es
  **referencia**, no estado autoritativo → el pendiente con `target` único +
  `referencia` opcional es correcto (B3).
- `GestorEstado` **no cachea** estado autoritativo (`cargar_ficha` re-parsea
  cada llamada); los únicos caches en `src` no son autoritativos
  (`registro.py::_esquemas_cache`, `sesion.py::_historial_cache`,
  `skills/cargador.py::_cache`). (B2)
- `RegistroEventosEstado.registrar` (`estado/eventos.py:35`): append sin
  fsync; `listar` sin tolerancia a línea corrupta.
- `BusEventos`: 0 publicadores/suscriptores en producción. `EstadoPartida` sin
  escritor en producción. Orden real: mutate en memoria → valida → escribe
  estado → append evento sin fsync. Deuda F3-05/F3-06 en `docs/PLAN_FASES.md:54`.

## 2. Problema exacto

1. Agujeros de evento: `ficha.guardar`, `ficha.actualizar`, `entidad.guardar_*`
   mutan estado crítico sin rastro auditable.
2. Ventana de crash entre escribir estado y appendar el evento, sin recuperación.
3. Append de evento sin fsync ni durabilidad definida.
4. Sin vía única ni validación central.
5. `ResultadoHerramienta.eventos` muerto (deuda documentada, no se toca).
6. **[v3:F1]** Una excepción del commit aborta la sesión, lo que haría
   inhacedero el escenario B1 (reparación en T2 dentro de la misma sesión).

## 3. Invariantes

- **I-1** vía única de mutación (AST).
- **I-2** mutación persistida ⇒ ≥1 evento exacto (1 o 2 por commit).
- **I-3** validar antes de persistir (round-trip sobre texto serializado).
- **I-4** `reparar` determinista e idempotente (pendiente ilegible ⇒ error
  claro, fuera de reparación automática).
- **I-5** no duplicación por `evento.id`.
- **I-6** `eventos.jsonl` append-only inmutable.
- **I-7** ninguna ruta no-tool muta estado crítico.
- **I-8** [v2:B1] cardinalidad máxima: **1 transición abierta por campaña**;
  un pendiente vivo **nunca** se sobrescribe.
- **I-9** [v2:B2] un fallo no deja RAM divergente del estado autoritativo.
- **[v3:F5] Terminología**: "candidato" = objeto independiente de un solo uso
  (no compartido, no reutilizado entre llamadas), construido con
  `model_copy`/`model_validate`. **Sin frozen models**; disciplina fijada con
  tests de identidad + regla AST R7.

## 4. Diseño mínimo

Nuevo `src/dm_agent/estado/transicion.py` con `GestorTransiciones`:
`guardar_ficha`, `guardar_combate`, `guardar_entidad`, `registrar_evento`,
`reparar`. Firmas (I-4, del pase v2, conservadas):

```python
def guardar_ficha(self, campaña_id, ficha: Ficha, eventos: Sequence[Evento]) -> Ficha
def guardar_combate(self, campaña_id, combate: CombateNarrativo, eventos: Sequence[Evento],
                    *, referencia: Literal["marcar", "limpiar"] | None = None) -> CombateNarrativo
def guardar_entidad(self, campaña_id, guardar_fn: Callable, ruta_rel: str,
                    eventos: Sequence[Evento]) -> None
def registrar_evento(self, campaña_id, evento: Evento) -> None
def reparar(self, campaña_id) -> ReparacionResultado
```

`eventos` obligatorio; `ValueError` si la secuencia está vacía (test de
contrato). `registrar_evento` cubre evento-sin-mutación.

Pendiente `storage/campañas/<cid>/transicion_pendiente.json`:

```json
{ "version": 1, "campaña_id": "...", "tool": "...",
  "target": { "ruta_rel": "fichas/x.json", "huella": "sha256:<hex>",
              "eventos": [ ...1 o 2 Evento... ] },
  "referencia": { "accion": "marcar|limpiar", "combate_id": "..." } }
```

`target` singular porque la tabla B3 demuestra que ninguna operación escribe
≥2 estados autoritativo; `eventos` admite 1–2 (caso `usar_consumible_curacion`).

**Protocolo (pasos 0–6)**:

0. `_asegurar_libre(campaña_id)` [v2:B1]: pendiente → `reparar()`; ilegible ⇒
   `TransicionPendienteNoResolvible` (cero escrituras). Aplica a las CUATRO
   entradas públicas. Paso 2 añade defensa: `os.open(..., O_EXCL)` sobre el
   pendiente; si existe ⇒ lanza (nunca sobrescribe).
1. Validar candidato(s) (round-trip pydantic sobre texto serializado).
2. Escribir pendiente (O_EXCL + fsync, vía primitivo atómico).
3. Escribir estado objetivo (primitivo atómico existente, fsync).
4. Referencia: `marcar_activo`/`limpiar_activo` (cond. ver §reparar).
5. Append de cada evento con flush+fsync + dedupe por `contiene_id`.
6. `unlink` del pendiente. Cualquier excepción entre 3 y 5 deja el pendiente
   vivo; la ruta de error NUNCA lo borra.

**`reparar(campaña_id)`**: ausente → no-op; ilegible → error explícito con
instrucción manual (I-4); huella no coincide → unlink (estado viejo es la
verdad; ni eventos ni referencia); huella coincide + `id` ausente → append de
la lista + referencia + unlink; `id` presente → referencia + unlink.
**[v3:F3] Replay de referencia condicionado**: `marcar` incondicional
(reescritura idéntica inocua; único otro escritor sería otra transición que
exige paso 0); `limpiar` **solo si `activo.json` existe y su `combate_id` es
igual a `referencia.combate_id`**, replicando la condición viva de
`herramientas/combate.py:676–678`. Trigger: `SesionInteractiva.__init__`
(campaña activa, resultado visible por stderr) + paso 0 de cada transición +
`reparar()` explícito para otras campañas.

**[v3:F1] Supervivencia de sesión (opción i)**: `nucleo/agente.py::
_ejecutar_tool_call` amplía `except TypeError` con `except Exception` sobre
`registro.dispatch_api(...)` → tool-error `ok=False` al LLM; mismo patrón en
`nucleo/bucle.py::_dispatch_y_formatear` (entrada `/tool`). `dispatch` genérico
y `RegistroHerramientas` intactos; `repl` no se toca. Semántica honesta: si el
commit ya escribió estado y falló el append, `ok=False` informa mutación
aplicada + evento pendiente (reparará T2 o arranque).

**[v3:F2/F4] Reglas AST exactas** (`tests/test_auditoria_rutas_mutacion.py`,
sobre todo `src/dm_agent/**`; allowlist: `estado/io.py`, `estado/gestor.py`,
`estado/combate.py`, `estado/eventos.py`, `estado/transicion.py`,
`estado/__init__.py` [re-export], `memoria/entidades.py`):

- **R1**: `Call(attr ∈ {guardar_ficha, guardar_estado_partida, marcar_activo,
  limpiar_activo})` con hoja del receptor `gestor*` → violación.
- **R2**: `Call(attr='guardar')` con hoja de receptor `gestor|gestor_combate`
  → violación (`self.guardar()`/`ctx.guardar()` → hoja `self`/`ctx` → blancas).
- **R3**: `Call(attr='registrar')` con hoja de receptor `eventos|
  registro_eventos` → violación (`registro.registrar` → blanca). Tras la
  migración las tools eliminan su atributo `eventos`.
- **R4** [v3:F4]: `Call(func=Name('_escribir_json_atomico'|
  '_escribir_lista_atomico'))` → violación; y `ImportFrom` de esos nombres
  desde `dm_agent.estado.io` fuera de allowlist → violación.
- **R5**: `getattr(obj, "<literal en set R1∪R2∪R3∪R4>")` → violación.
- **R6**: `getattr(args[0]=Attribute(attr ∈ {gestor, gestor_estado,
  gestor_combate}), ANY)` → violación (mata `herramientas/entidades.py:107,143`
  → migración a if/elif explícito por tipo). Roja hoy; verde al cerrar.
- **R7** [v3:F5]: en `herramientas/**`, `setattr` con nombre en
  `CAMPOS_CRITICOS` (`hp_actual`, `hp_max`, `xp`, `nivel`, `condiciones`,
  `inventario`, `oro`, `estabilizado`, `salvaciones_muerte_*`) → violación.

Amenaza modelada: bypass **accidental**, no código adversario (documentado en
el docstring del test).

**Tabla B3 (operación → targets autoritativos)**: ninguna operación escribe
≥2 ficheros de estado autoritativo. Únicos multi-archivo: `iniciar`
(combate + ref marcar), `terminar` (combate + ref limpiar).
`atacar_personaje` escribe ficha condicional; `atacar_enemigo` escribe combate
condicional; `usar_consumible_curacion` 1 target / 2 eventos; descanso corto
0 targets / 1 evento.

## 5. Flujo normal

`hp_xp.aplicar_daño` → candidata + evento → `transiciones.guardar_ficha` →
paso 0 libre → valida → pendiente → ficha → evento (fsync, dedupe) → unlink →
`ResultadoHerramienta` idéntico al actual. [v3:F1] Si el append lanza
`OSError`: sube a `_ejecutar_tool_call` → `({"error": ...}, False)` → sesión
viva; pendiente vivo para T2.

## 6. Flujos de fallo

| Punto | Disco tras fallo | Reparación | Resultado |
|---|---|---|---|
| Pre-pendiente / paso 1 inválido | intacto | no-op | cero efectos (I-3) |
| Tras pendiente, pre-estado | viejo + pendiente | huella no coincide ⇒ unlink | sin evento fantasma |
| Entre estado y append | nuevo + pendiente | huella sí, id ausente ⇒ append lista | evento exacto recuperado |
| Post-append, pre-unlink | nuevo + evento en log | id presente ⇒ unlink | sin duplicado (I-5) |
| Crash en `marcar` (ref) | sin activo | replay marcar incondicional | correcto |
| `limpiar` pendiente + otro combate activo | activo=nuevo | [v3:F3] ids distintos ⇒ no limpia | activo ajeno intacto |
| Pendiente ilegible | — | error explícito + instrucción manual (I-4) | sin adivinanzas |
| **T1 falla append, T2 misma sesión** [v3:F1] | ficha nueva + evento T1 ausente + pendiente vivo | T2 paso 0 repara T1 y luego comita | sesión nunca abortó (tool-error ok=False en T1); ambos eventos, cada id exactamente una vez |
| Ataque que no impacta | sin escritura | n/a (`registrar_evento`) | evento descriptivo; carve-out I-4 documentado |

## 7. Qué cambia

- `estado/transicion.py` nuevo; `estado/eventos.py` (fsync + `contiene_id`, sin
  cambio de formato); `estado/gestor.py` solo docstrings.
- `herramientas/{hp_xp,inventario,condiciones,combate,ficha,entidades}.py`:
  migración de los 31 sitios; `entidades.py` elimina ambos `getattr` → if/elif.
- `nucleo/bucle.py`: construye y pasa `transiciones`; `reparar(campaña_activa)`
  en `__init__`. **[v3:F1]** `_dispatch_y_formatear` con `except Exception`.
- **[v3:F1]** `nucleo/agente.py`: `except Exception` en `_ejecutar_tool_call`.
- Cierre de agujeros con eventos nuevos `ficha_guardada`, `ficha_actualizada`
  (con antes/después), `entidad_guardada`.
- Docs: ADR `docs/decisiones/0006-mutacion-validada-evento-coherente.md`,
  `docs/ARQUITECTURA.md`, borrar notas de deuda
  (`docs/tools/condiciones.md:126,160,162`), cerrar R0-03 en
  `docs/BACKLOG.md`. Corregida la cita v2 que atribuía `bucle.py:484` a la
  protección del tool-call.

## 8. Qué no cambia

Formatos persistidos (`fichas/*.json`, `estado_partida.json`,
`combates/*.json`, `activo.json`, líneas de `eventos.jsonl`); `version_schema`;
nombres/schemas y comportamiento externo de tools y
`ResultadoHerramienta.datos` (el `ok=False` por excepción es nuevo solo donde
antes había crash); REPL como UX; `persistencia/sesion.py`; `BusEventos`;
`ResultadoHerramienta.eventos`; cliente LLM; RAG. **Sin frozen models**
[v3:F5]; sin SQLite/broker/event-sourcing; sin deps nuevas;
`estado_partida.json` sigue sin escritor en producción (R1). Sin multi-target
general (sin evidencia); sin fsync de directorio ni tolerancia de tail (§11).

## 9. Plan TDD

1. **ROJO A** `tests/test_transicion_estado.py`: conmutador, paso 0
   `_asegurar_libre` (T2 aborta con pendiente ilegible; repara con pendiente
   recuperable; O_EXCL no sobrescribe), `reparar` idempotente ×3, replay
   `limpiar` condicionado, `registrar_evento`.
2. **VERDE A**: `estado/transicion.py` + fsync/`contiene_id`.
3. **ROJO B** `tests/test_coherencia_estado_evento.py`: fallo inyectado por
   toolset (append y pre-append) + comprobación en memoria (B2) + contrato
   [v3:F1] de tool-error `ok=False` en `_ejecutar_tool_call` y `/tool`.
4. **VERDE B**: migrar 31 sitios + if/elif en `entidades.py`; cerrar agujeros
   `ficha.*`/`entidad.*`; `except Exception` en agente/bucle; `reparar` en
   `__init__`.
5. **ROJO C** `tests/test_auditoria_rutas_mutacion.py`: R1–R7 + subtests de
   falsos positivos (deben quedar verdes); R6 roja hasta migrar.
6. **VERDE C**: call sites residuales.
7. **Docs**: ADR-0006, `ARQUITECTURA.md`, borrar deudas, cerrar R0-03 en
   backlog.
8. Gates §13.

## 10. Casos de prueba

- Unidad (v2): orden pendiente→estado→evento→unlink; candidato inválido cero
  efectos; crash pre-estado descarta sin evento; **crash entre estado y append
  ⇒ exactamente 1 evento tras reparar**; post-append no duplica; commit
  2-eventos con crash intermedio ⇒ ambos y solo ambos; `reparar`×3; ilegible ⇒
  error; spy `os.fsync`.
- [v3:B1] T2 con pendiente recuperable repara y progresa; T2 con pendiente
  ilegible ⇒ `TransicionPendienteNoResolvible` y cero escrituras; O_EXCL:
  pre-crear pendiente ilegible ⇒ paso 2 no lo pisa.
- [v3:F3] replay `limpiar` no borra activo de otro `combate_id`; `marcar`
  reescribe idempotente.
- [v3:F1] Contrato de supervivencia: tool que lanza `OSError` → (a)
  `_ejecutar_tool_call` devuelve `(error, False)`, (b) `procesar` no lanza,
  (c) `/tool` muestra el error y el repl sigue.
- B2: tras fallo inyectado, `cargar_ficha` devuelve el valor persistido (no el
  candidato); identidad `is not` respecto del objeto recargado.
- [v3:F2/F4] AST subtests fijados: NO marcados `registro.registrar`,
  `ctx.guardar`, `self.guardar`, `memoria_narrativa.registrar_entrada`,
  `getattr(ficha, "estabilizado", False)`; marcados `self.gestor.guardar_ficha`,
  `self.gestor.guardar`, `self.eventos.registrar`, `getattr(self.gestor, x)`,
  import/llamada de `_escribir_*_atomico`, `setattr(ficha, "hp_actual", 1)`.
- **[review R1] Los ejemplos marcados de arriba son la forma **literal** de una
  tool (`self.`), y la auditoría tiene que llevarlos como negro tal cual.** Un
  negro escrito como `def f(gestor, ...)` —variable local— pasa con la hoja del
  receptor mal resuelta y pasa con la bien resuelta: no discrimina nada. El bug
  real de esta ticket fue ese (`_hoja` devolvía la **raíz**, `self`, y R1/R2/R3
  no marcaban **ninguna** de las tres formas fijadas aquí, mientras dos
  herramientas escribían estado por su cuenta). Reglas añadidas tras el review:
  **R8** — una factory `crear_tools_*` con default en `registro_eventos` no es
  una llamada, es una firma, y hace del modo "sin log" un modo soportado; y
  guarda explícita de que las formas `self.*` de arriba no pasarían con la hoja
  vieja. Ninguna exención de R8. El montaje de escenario de un test se hace con
  `GestorEstado.guardar_ficha` (el escritor sin auditoria), nunca con una tool
  mutante.
- Integración: `atacar_personaje` miss ⇒ evento sin escritura; arranque con
  pendiente vivo repara antes de servir; escenario §12-4 end-to-end.
- [v3:R-3] Si un test actual aserta el defecto, es un defecto del test: se
  corrige con justificación explícita en el commit y nota en el ADR. **No se
  invoca R0-04 como permiso.**

## 11. Riesgos, decisiones, límites

- **S1 (modelo de fallo)**: garantizado **excepciones entre pasos y SIGKILL**;
  **power-loss NO** (sin fsync de directorio en `estado/io.py`; garantía de
  power-loss sería ticket futuro con evidencia). El fsync por evento es
  refuerzo best-effort etiquetado.
- **B1**: 1 pendiente/campaña, paso 0 + O_EXCL; coste: un `reparar()` por
  transición (despreciable). El `except Exception` amplio puede ocultar bugs →
  mensaje con detalle, `logs/errores.log`, test de contrato.
- **R-2**: `activo.json` es referencia; replay condicionado (F3).
- **R-4**: reparación de arranque visible por stderr.
- **AST no es sandbox** (defensa contra bypass accidental).
- Decisiones cerradas: D-1 estado→evento con intention-log; D-2 auto-reparación
  campaña activa en `__init__`; D-3 `entidad.guardar_*` vía central;
  **D-4 [v3:F1]** `except Exception` en los dos entrypoints de despacho.
- Un solo escritor por campaña (monoproceso); concurrencia multi-proceso fuera
  de alcance (R9).

## 12. Criterios de aceptación verificables

1. `pytest` verde (≥1239 + nuevos), sin `xfail` ni aserciones debilitadas sin
   justificación escrita.
2. Fallo inyectado entre persistencia y evento: tras `reparar`, coherencia o
   descarte determinista; jamás estado nuevo sin evento, ni evento
   duplicado/fantasma.
3. [v3:B1] Con pendiente ilegible: cualquier tool mutante de esa campaña
   devuelve `ok=False` (nunca crash, nunca pendiente sobrescrito — O_EXCL en
   test); el pendiente original queda byte-idéntico.
4. [v3:F1] End-to-end: T1 (`aplicar_daño` con append fallando) → sesión viva,
   `ok=False`; T2 (`ficha.actualizar`) → repara y comita; ambos eventos en el
   log, cada `id` exactamente una vez.
5. Auditoría AST R1–R7 verde sobre todo `src/dm_agent` con allowlist; subtests
   de falsos positivos verdes.
6. `ficha.guardar`/`ficha.actualizar`/`entidad.guardar_*` emiten evento;
   `grep -rn "\.eventos\.registrar(" src/dm_agent/herramientas/` = 0;
   `grep -rn "getattr(self\.gestor" src/dm_agent/herramientas/` = 0.
7. B2: tests de fallo asertan también el estado releído desde disco.
8. Sin cambios de `version_schema`; fixture vieja carga sin migración;
   arranque sin pendiente = no-op.
9. [v3:F3] Replay `limpiar` con activo de otro `combate_id` ⇒ activo intacto.

## 13. Gates finales

```
conda activate rpg && pip install -e .[dev] && pytest
ruff check .
ruff format --check .
mypy src/dm_agent
```

## Apéndice del review R2 — la guarda de una guarda también se refuta

Dos fallos de la segunda pasada, ambos con la suite en verde y los dos del mismo
tipo: una comprobación escrita sobre una **lista de nombres** en lugar de sobre el
concepto.

1. El primitivo del camino directo llamaba a `guardar_ficha` **y** a
   `escribir_ficha_por_texto` —el mismo fichero dos veces—, y la regla que decía
   contar escritores no lo veía porque su tabla (`ESCRITORES_ESTADO`) no conocía a
   `escribir_ficha_por_texto`. Con `snapshots=True` el segundo snapshot se tomaba del
   fichero ya sobrescrito: el "backup" de `AGENTS.md` §16 contenía el estado
   **post**-mutación. Fix: la tabla de la auditoría conoce también los escritores
   crudos, y el test fija la **consecuencia** (el respaldo contiene el valor anterior)
   y no el número de llamadas.
2. El test que exigía `registro_eventos` a las factories enumeraba tres familias y
   dejaba fuera `ficha`, `entidad` y `crear_tools_combate` (doce herramientas
   mutantes), con un racional apoyado en un método que se borró en la misma ronda.
   Ahora las familias mutantes se **descubren** por convención de nombre
   (`crear_tools_*` con `transiciones`) y se comparan contra un inventario fijo: una
   sexta familia que no pase el filtro es un fallo, no un hueco.

Lección: una lista de nombres en el sitio de la comprobación es el mismo error que la
lista de nombres en el código. Un `grep` de aceptación, una tabla de escritores y una
lista de módulos en un test son la misma clase de guarda, y fallan por el lado que
nadie incluyó.
