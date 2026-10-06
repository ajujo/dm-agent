# W0-CONTRACT — R2 W0: schemas + writer guards

> **Implementation artifact (not committed yet).** Base/COMMON IMPLEMENTATION BASE
> `f9fe0fc7be6321d3776109b08a1e8595e1f420a2`. Worktree
> `~/Lab/Workspace/dm-agent-r2-w0`, branch `r2-w0`.
>
> Autoridad: `doc/plans/2026-10-06-r2-script-escena-verdad.md` W0 + §4.2, con
> `.scratch/r2-plan/{H1-FROZEN,PLAN-VERIFICATION-R2,TEST-MAP-R2,RISK-MAP-R2,`
> `TEST-RETIREMENT-MAP-R2,PROPERTY-EQUIVALENCE-MAP-R2,PLAN-CORRECTION-R2,`
> `PLAN-CORRECTION2-R2,VERIFICACION-SOL-PLAN-R2,VERIFICACION-SOL-PLAN-R2-CLOSURE,`
> `VERIFICACION-SOL-PLAN-R2-FINAL-CLOSURE}.md`.

---

## 1 — Scope

W0 entrega **solo**: los esquemas estructurados versionados (`GuionAventura` y su
vocabulario) y la guarda de writer productivo. NO entrega loader, validadores de
referencias, render, fixture de 8 escenas, disclosure, switch de runtime, retirada de
`ESCENAS`, `M` v3/002 ni conformance.

## 2 — Product files

| fichero | acción | contenido |
|---|---|---|
| `src/dm_agent/esquemas/guion.py` | crear | `VERSION_ESQUEMA_GUION=1`; enums `Visibilidad`/`TipoAcceso`/`TipoRequisito`; modelos `Requisito`, `Cerradura`, `Acceso`, `ObjetoEscena`, `EfectosEntrada`, `Iluminacion`, `Escena`, `Capitulo`, `NpcGuion`, `Encuentro`, `Tesoro`, `Hito`, `Final`, `GuionAventura`; validadores intrínsecos (slug/prefijo, `CONDICION.ref` no vacío, gate de versión) y `EfectosEntrada.a_dict()`. |
| `src/dm_agent/esquemas/__init__.py` | modificar | reexports de la superficie W0 (patrón E-9). |
| `tests/test_guion_esquema.py` | crear | 34 tests W0. |

`tests/test_auditoria_rutas_mutacion.py` **no** se toca en W0: su modificación exige que
`escribir_guion_por_texto` exista (W1). Ver §5.

## 3 — Invariantes implementados

- **H1 canónico**: el modelo estructurado es la verdad; no hay parser Markdown.
- **`extra="forbid"`** en todos los modelos.
- **Gate de versión** en el modelo: `version_schema != 1` aborta con mensaje que contiene
  «migración», espejo de `Aventura`.
- **Identidad**: escenas = slug; el resto con prefijo (`cap:`/`acc:`/`obj:`/`npj:`/`enc:`/
  `tes:`/`hit:`/`fin:`). El validador de slug/prefijo es de forma; la unicidad/existencia es
  `validar_guion` (W1).
- **Script vs runtime (R-03/G17)**: `Escena` no tiene ningún campo mutable de runtime; no
  existe tipo híbrido `EscenaActual`.
- **R-09**: `esquemas/guion.py` no importa `ficha`, `combate` ni `herramientas`.
- **Legacy-equivalence (M2/M3-01)**: `Escena.riesgos: list[str]`,
  `Escena.opciones_sugeridas: list[str]` (separado de `Acceso`),
  `Escena.efectos_de_entrada: EfectosEntrada` con universo exacto
  `cambia_hp`/`requiere_llave`/`pierde_tiempo`/`revela_peligro`, `None` = clave ausente,
  `False` explícito no colapsa; `a_dict()` omite `None`. `Escena.iluminacion: Iluminacion | None = None`
  (`None` = NOT SPECIFIED, sin inferir).
- **Alias**: `GuionAventura.aliases_destino: dict[str, str]` global context-free;
  `Acceso.alias: list[str]` local. Solo esquema: la resolución es W5.
- **Visibilidad (G7, mitad esquema)**: `Visibilidad` ∈ {jugador, oculto, dm}; `OCULTO`
  documentado como no proyectable en R2; sin `revelar_requisito`.
- **Sin mecánica R4**: NPC/encuentro/tesoro son contenido sin stats/economía.

## 4 — `EfectosEntrada.a_dict()`

W0-owned (el PLAN lo asigna al esquema). Contrato exacto:

- `EfectosEntrada().a_dict() == {}`.
- `EfectosEntrada(cambia_hp=False).a_dict() == {"cambia_hp": False}` (no `null`).
- `EfectosEntrada(cambia_hp=False, requiere_llave=True).a_dict() ==
  {"cambia_hp": False, "requiere_llave": True}`.

## 5 — Writer guard (R2-A4 / G20) — decisión W0

El PLAN W0 pide registrar `escribir_guion_por_texto` como **permiso de owner** en el
vocabulario de `test_auditoria_rutas_mutacion.py`, pero ese writer es **W1** (vive en
`estado/gestor.py`) y el auditor rechaza escritores- permiso huérfanos (GB2). El propio PLAN
W0 paso 5 lo prevé: *«si no puede volver verde en W0, se difiere a W1»*.

Decisión W0 (no es reinterpretación; es el fallback escrito del PLAN):

- `tests/test_guion_esquema.py::test_writer_guard_sin_writer_productivo` asevera por AST que
  **no existe ningún escritor productivo de guion** en `src/` (R2-A4). Es la guarda W0
  ejecutable: si alguien introduce `escribir_guion_por_texto` sin la autoridad de W1, va roja.
- `tests/test_guion_esquema.py::test_guion_py_no_usa_primitivos_de_escritura` asevera que el
  módulo de esquema no llama a los primitivos atómicos.
- **G20 completo (vocabulario de permiso) queda W1**: W1 añade el writer crudo y actualiza
  `test_writer_guard_sin_writer_productivo` + `test_auditoria_rutas_mutacion.py` según el
  PLAN. El permiso significa «R2 no autoriza writer productivo con evento», no «nunca
  escribible» (LOW-8); R5 añadirá su writer legítimo por la misma vía auditada.

## 6 — Non-goals (no implementados aquí)

Loader/`cargar_guion` (W1) · `validar_guion`/referencias cruzadas (W1) · `escribir_guion_por_texto`
(W1) · render Markdown (W2) · fixture 8 escenas + `test_equivalencia_8_escenas` (W3) ·
`proyectar`/`ContextoDM`/`ContextoJugador`/anti-spoiler (W4) · `resolver_destino`/rotación
md5/compatibilidad `datos["escena"]`/retirada de `ESCENAS` (W5) · `M` v3/`capitulo_id`/002
(W6) · conformance/docs/ADR (W7).

## 7 — Final planning LOWs

L-01 (redacción superficie anti-spoiler 2), L-02 (ruta de evaluación de condiciones de
entrada) y L-03 (granularidad del property map) **no se tocan**: son de waves posteriores y
el freeze R2 las dejó tracked. No hay requisito de W0 que fuerce comportamiento sobre ellas.

## 8 — Ownership de waves futuras

| artefacto | wave dueña |
|---|---|
| `cargar_guion`, `validar_guion`, `escribir_guion_por_texto`, permiso de owner G20 | W1 |
| `render_guion_md`, `render_escena_jugador_md`, `src/dm_agent/render/` | W2 |
| `guion_8_escenas.json`, `test_equivalencia_8_escenas`, `guion_8_escenas_oracle.json` | W3 |
| `proyectar`, `ContextoGuion`, anti-spoiler, boundary guard | W4 |
| `resolver_destino`, rotación md5, `proyectar_escena_compatibilidad`, retirada `ESCENAS` | W5 |
| `M` v3, `capitulo_id`, `002` | W6 |
| docs/ADR/conformance | W7 |
