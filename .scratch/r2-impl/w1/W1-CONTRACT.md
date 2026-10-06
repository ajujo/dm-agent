# W1-CONTRACT — R2 W1: loader + validadores estructurales

> **Implementation artifact (not committed).** COMMON IMPLEMENTATION BASE
> `3e742d7cd02761723cc4ffe312fbce7d17a4e6e2`. Worktree
> `~/Lab/Workspace/dm-agent-r2-w1`, branch `r2-w1`.
>
> Autoridad: `doc/plans/2026-10-06-r2-script-escena-verdad.md` W1 + §4.3/§4.4, con
> `.scratch/r2-plan/{H1-FROZEN,TEST-MAP-R2,RISK-MAP-R2,PROPERTY-EQUIVALENCE-MAP-R2,`
> `VERIFICACION-SOL-PLAN-R2-FINAL-CLOSURE}.md` y `.scratch/r2-impl/w0/*`.

---

## 1 — Scope

W1 entrega el **loader** del guion canónico, los **validadores estructurales** y la
**mitad W1 del vocabulario/permiso de writer** que W0 difirió. NO entrega render Markdown
(W2), fixture de las 8 escenas (W3), compatibility projection (W3/W5), disclosure (W4),
runtime cutover ni retirada de `ESCENAS` (W5), `M` v3/`002` (W6) ni conformance (W7).

## 2 — Product files

| fichero | acción | contenido |
|---|---|---|
| `src/dm_agent/esquemas/guion_validacion.py` | crear | `ErrorGuion`, `ErrorGuionNoEncontrado`, `ErrorGuionInvalido`; `validar_guion(guion) -> list[ErrorGuion]` (puro). |
| `src/dm_agent/estado/gestor.py` | modificar | `ruta_guion_estructurado`; escritor crudo `escribir_guion_por_texto`; lector `cargar_guion`; helpers `_guion_desde_texto`, `_exigir_binding_guion`, `_exigir_aventura_registrada`; constante `_FICHERO_GUION`. |

## 3 — Loader (contrato exacto)

- **Input canónico:** `guion_estructurado.json` (H1). **No** hay parser Markdown ni fallback
  a `guion.md`.
- `GestorEstado.ruta_guion_estructurado(cid, aid)` → `campañas/<cid>/aventuras/<aid>/guion_estructurado.json`
  (proyección pura, único punto que compone la ruta).
- `escribir_guion_por_texto(cid, aid, texto) -> Path`: escritor crudo **atómico** (patrón
  `escribir_meta_aventura_por_texto`), sin snapshot y **sin evento**. Exige nombre simple de
  segmento, `Aventura` registrada y binding exacto. R2-A4: no es writer productivo (la
  autoría con evento es R5).
- `cargar_guion(cid, aid) -> GuionAventura`: **lectura pura** (no abre pendiente, no apenda,
  no repara). Exige `Aventura` registrada (LOW-11) y binding exacto.
- **Binding:** `guion.campaña_id == cid` y `guion.aventura_id == aid` **y** `Aventura`
  registrada. Sin `Aventura` o guion ausente ⇒ `ErrorGuionNoEncontrado`; JSON/esquema
  inválido, UTF-8 ilegible o binding cruzado ⇒ `ErrorGuionInvalido`.
- **Gate de versión:** lo aplica el modelo W0 (`version_schema != 1` ⇒ error con «migración»),
  que el loader traduce a `ErrorGuionInvalido`. No hay migración de guion en W1.
- **Adjudicación menor:** §4.3 escribía `ErrorEstadoInvalido` para el fallo de esquema y §4.4
  `ErrorGuionInvalido`. Se implementa **`ErrorGuionInvalido`** (el nombre que fija §4.4 y la
  lista de tests W1) y se documenta aquí; no cambia H1, R2-A1…A5 ni autory.

## 4 — Validadores (`validar_guion`, puro)

Comprueba, en orden determinista:

1. **IDs únicos por tipo** (duplicados): capítulo, escena (global), NPC, encuentro, tesoro,
   objeto (global), hito, final; accesos únicos dentro de cada escena.
2. **Orden**: capítulos únicos y contiguos desde 0; escenas únicas y contiguas desde 0
   dentro de cada capítulo; hitos únicos (sin exigir contigüidad).
3. **Referencias**: `capitulo_inicial_id`; `Acceso.destino_escena_id`; `Escena.npcs` /
   `encuentro_id` / `tesoros`; `Tesoro.objetos`; `Hito.referencia_id`; `Final.condicion`;
   `Acceso.requisito` y `Acceso.cerradura.requisito`.
4. **Requisitos estructuralmente imposibles**: `OBJETO` debe existir como `ObjetoEscena`;
   `FLAG` debe estar en `flags_declaradas`; `ESCENA_VISITADA` debe existir; `CONDICION` no se
   evalúa (solo forma, ya en W0).
5. **Alcance/conexiones**: toda escena alcanzable desde la escena inicial del capítulo
   inicial, contando `accesos` (con reverso si `Acceso.bidireccional`) ∪ destinos del índice
   global `aliases_destino` (testigo de la alcanzabilidad legacy de la fixture A).

No decide gameplay (R4/R6): no evalúa skills, puertas abiertas, objetos recogidos ni combate.
No toca disco ni muta el guion.

## 5 — Writer/audit W1 half (G20)

W0 asertaba «ningún writer de guion»; W1 registra el único escritor crudo autorizado:

- `tests/test_auditoria_rutas_mutacion.py`:
  - `ESCRITORES_ESTADO_DE_CAMPAÑA` += `escribir_guion_por_texto` (6 → **7**).
  - `_ESCRITORES_SIN_EVENTO` += `"escribir_guion_por_texto": "aventuras/<aventura_id>/guion_estructurado.json"`.
  - `test_los_escalones_sin_log_no_decan...`: añadida la fila del guion.
  - `test_gl_el_vocabulario...` y `test_gs_negro_3...`: `len == 6` → `7`.
- `tests/test_guion_esquema.py`: la guarda W0 pasa a fijar el conjunto exacto
  `{("estado/gestor.py", "escribir_guion_por_texto")}`; un segundo writer de guion o un
  `guardar_guion*`/`save_guion*`/`actualizar_guion*` sigue siendo rojo.

R2-A4 intacto: el permiso es de escritor **crudo**, sin evento; la autoría con evento es R5.

## 6 — Gaps cerrados (porciones W1)

| gap | porción cerrada | evidencia |
|---|---|---|
| G1 | IDs colgantes (referencias estructurales) | `test_accion_destino_desconocido_falla` |
| G2 | requisitos imposibles | `test_requisito_objeto_inexistente_falla` |
| G3 | ventana/destino inexistente (W1) | `test_acceso_destino_inexistente` (runtime W5) |
| G4 | llave inexistente (W1) | `test_llave_inexistente_falla` (runtime W5) |
| G12 | loader (mitad W1) | `test_guion_loader.py` (render W2) |
| G13 | binding campaña/aventura (W1) | `test_binding_y_aventura` (runtime W5) |
| G15 | timeline estructural | `test_timeline_orden_y_refs` |
| G16 | conexiones/alcance | `test_conexion_y_alcance`, `test_escena_inalcanzable_falla` |
| G20 | auditoría de writer (mitad W1) | registro en `test_auditoria_rutas_mutacion.py` |

No se adelanta ningún G de W2+.

## 7 — Non-goals / ownership de waves

render Markdown (W2) · fixture 8 escenas y equivalencia (W3) · `proyectar_escena_compatibilidad`
y `resolver_destino` (W5) · disclosure (W4) · retirada de `ESCENAS` (W5) · `M` v3/`002` (W6) ·
conformance (W7).

## 8 — R3 / R1 / W0

- R3: 0 coupling (no se importa ningún schema/tool R3).
- R1: `escenas.py` (`ESCENAS`) y R1-05/R1-06 intactos; `ESCENAS` sigue autoritativo hasta W5.
- W0: semántica intacta; solo se actualiza su guarda de writer para reflejar la autorización
  W1 (documentado en W0-CONTRACT §5).
