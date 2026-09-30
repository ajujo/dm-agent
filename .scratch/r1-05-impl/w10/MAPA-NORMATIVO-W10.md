# MAPA NORMATIVO — R1-05 W10: `bitacora.md` como PROYECCIÓN DERIVADA

> Trazabilidad cláusula kernel / PLAN → requisito → fuente de verdad → módulo owner → test.
> Este documento se escribe **antes** de tocar código (prompt §1).
> Ninguna decisión de formato se inventa: todo deriva de NK8.4bis, N29, §A35, M30 y el PLAN §W10.

## 0. Boundary

| Hecho | Autoridad | W10 |
|---|---|---|
| `bitacora.md` precede al startup | PLAN W11 "Precondiciones. W10" | W10 entrega el módulo; **no** lo cablea |
| W10 no toca W9 | prompt §29 | sólo consume salidas ya existentes |
| No migración legacy | prompt §48 / PLAN R1-06 | W10 asume fuentes válidas R1-05 |
| No nuevo estado autoritativo | prompt HARD STOP | la proyección no añade journal/manifest/hash persistido |

## 1. Cláusula → requisito → owner → test

| Cláusula (kernel / PLAN) | Requisito | Fuente de verdad | Módulo owner | Test |
|---|---|---|---|---|
| **NK8.4bis.1** `bitacora.md` es DERIVADO, reconstruible, NO autoritativo | no se lee como input de sí misma ni como autoridad de estado | `N` confirmado | `memoria/bitacora_proyeccion.py` | `test_usa_N_y_no_bitacora`, §40 mutación |
| **NK8.4bis.2** existe sii hay entradas; contenido PRODUCTIVO del testigo | no se toca la clasificación de storage | — | `estado/clasificacion_storage.py` (ya excluye `bitacora.md`) | regresión W5 `test_inventario_testigo` |
| **NK8.4bis.3** renderer puro y PROPIETARIO ÚNICO `_seccion_markdown` | mismo renderer que el writer real | `EntradaNarrativa` confirmada | `memoria/narrativa.py::_seccion_markdown` (reutilizado) | `test_render_*`, `test_renderer_no_reinventado` |
| **NK8.4bis.4** receta `regenerar_bitacora` | leer `N[:F]` por líneas físicas, validar `EntradaNarrativa` estricto, concatenar `_seccion_markdown(e)+"\n"`, publicar `tmp+fsync+replace+fsync(dir)` | `M.narrativa_bytes_confirmados` + `N` físico | `memoria/bitacora_proyeccion.py` | `test_bitacora_proyeccion.py`, `test_bitacora_crash.py` |
| **NK8.4bis.4** `N` manda, nunca al revés | el `.md` se reconstruye desde `N`; el `.md` corrupto no se "mergea" | `N` | idem | `test_corruption_rebuild`, `test_source_of_truth` |
| **NK8.4bis.4** idempotente, byte a byte | mismo `N` ⇒ mismos bytes; 2ª llamada no reescribe | `N` | idem | `test_idempotencia_*` |
| **NK8.4bis.4** nunca durante adjudicación | `regenerar_bitacora` no cambia clasificaciones ni toca `U`/`E` | — | idem | `test_no_toca_fuentes` |
| **NK8.4bis.4-bis** punto de detección único | W10 expone detección; **no** la cablea | — | `detectar_bitacora`/`bitacora_divergente` | §47 grep startup |
| **NK8.4bis.5** .md como cola del mismo writer de `N` | `registrar_entrada` sigue escribiendo el `.md` incremental | `N` | `memoria/narrativa.py` (sin cambio) | regresión `test_memoria_narrativa` |
| **NK8.4bis.6** no cuarto stream, sin prueba/replay | sin evento/journal/PruebaAppend para el `.md` | — | — | `test_sin_artefactos_nuevos` |
| **NK8.4bis.7 / N29** no entrada de recuperación ni contexto | 0 lectores productivos del `.md` | `N` confirmado | — | `test_sin_lectores_productivos` |
| **N29** contexto nunca depende de bitácora obsoleta | — | `N` | sin cambio | regresión W5/W6 |
| **PLAN W10** `regenerar_bitacora`, `bitacora_divergente` en `memoria/bitacora_proyeccion.py` | API mínima | — | `memoria/bitacora_proyeccion.py` | §45 |
| **PLAN W10** "No contiene aún el hook de startup" | 0 wiring W11 | — | — | §47 |
| **§A35** proyectada/regenerada determinista: 2× ⇒ bytes idénticos y no altera clasificaciones | determinismo | `N` | — | `test_idempotencia` |
| **M30** ausente o divergente ⇒ regenerar (tmp+fsync+replace+fsync dir) antes de petición nueva | detección ausente/divergente | render canónico | — | `test_deteccion_*` |
| **NK1.3** prefijo confirmado por huella, no por longitud (N30) | `sha256(N[:F]) == M.narrativa_prefix_sha256` | `M` + `N` | `estado/fronteras.verificar_prefijo_confirmado` (reutilizado) | `test_frontera_huella_mismatch` |
| **NK11.2-bis esc.7** `M.narrativa_bytes_confirmados` no `None` y validador estricto OK | fail-closed si `None`/inválido | `M` + `N` | idem | `test_m_frontera_none`, `test_fuente_invalida_fail_closed` |
| **NK11.2-bis esc.8** la proyección se repara DESPUÉS de recuperación | W10 no decide el orden; W11 lo hará | — | — | boundary doc |
| **NK1.8 / K1.8** `longitud_fisica` con `ausencia_es_vacio` sólo para E/N | N ausente = stream vacío | — | `estado/io.longitud_fisica` | (reutilizado) |
| **NK14** atomicidad durable (tmp+fsync+replace+fsync dir) | reutilizar primitiva W2a | — | `estado/io.actualizar_pending_atomico_durable` | `test_bitacora_crash.py`, §41 |
| **prompt §17** sólo historia CONFIRMADA | proyectar `N[:F]`; la cola no confirmada se excluye | `M.narrativa_bytes_confirmados` | idem | `test_turno_pendiente_no_promovido` (P0) |
| **prompt §18/§19** orden canónico: orden físico de `N` | no reordenar por timestamp/tipo | `N` | idem | `test_orden_fisico` |
| **prompt §20** evento estructuralmente válido pero tipo desconocido | representación genérica: `tipo` es libre y se pinta tal cual | `N` | `_seccion_markdown` | `test_tipo_desconocido_se_representa` |
| **prompt §23/§38** aislamiento de campaña | sólo lee/escribe `campañas/<c>`; sin traversal | `raiz_storage` + `campaña_id` | `_nombre_simple` + `GestorMemoriaNarrativa` | `test_cross_campaign_isolation`, `test_campaña_id_invalida` |
| **prompt §24** no estado global mutable | funciones puras, sin cache | — | — | (diseño) |
| **prompt §31** owner único del `.md` | renderer único; ninguna tool abre `bitacora.md` | — | `narrativa.py` + `bitacora_proyeccion.py` | `test_sin_escritores_directos_ajenos` |
| **prompt §45** API mínima, no al LLM | sin tool nueva | — | — | §47 |

## 2. Decisión de API

El kernel escribe la receta como `regenerar_bitacora(campaña_id)`. El PLAN nombra
`regenerar_bitacora(campaña_id)` y `bitacora_divergente(campaña_id)`. La raíz de storage es el
entorno de la operación (no un estado de campaña), y W11 la tiene explícita
(`raiz_storage`), igual que `GestorMemoriaNarrativa(raiz_storage)`. Se firma:

```python
regenerar_bitacora(campaña_id: str, *, raiz_storage: Path | str) -> Path
bitacora_divergente(campaña_id: str, *, raiz_storage: Path | str) -> bool
detectar_bitacora(campaña_id: str, *, raiz_storage: Path | str) -> EstadoProyeccion
render_bitacora(entradas: Iterable[EntradaNarrativa]) -> bytes          # PURO
leer_entradas_confirmadas(campaña_id, *, raiz_storage) -> list[EntradaNarrativa]
```

El primer posicional es la campaña (la operación del kernel); la raíz es keyword-only.

## 3. Formato canónico

No se diseña formato nuevo. El texto es exactamente el del writer real
(`narrativa.py::registrar_entrada`):

```
texto := "".join(_seccion_markdown(e) + "\n" for e in entradas_confirmadas)
```

- UTF-8, newlines `\n`, sin timestamps regenerados (el `timestamp` viene de la entrada
  confirmada, no del reloj), sin `uuid` aleatorio, sin LLM, sin red.
- Orden = orden físico de `N[:F]`.
- El `tipo` desconocido no rompe: `_seccion_markdown` pinta `e.tipo.capitalize()` tal cual
  (representación genérica, no fail-closed: el esquema ya lo admite como cadena libre).

## 4. Fuente de verdad

- `M` = `campañas/<c>/estado_partida.json` (frontera `narrativa_bytes_confirmados` + huella).
- `N` = `campañas/<c>/narrativa/entradas.jsonl` (bytes físicos).
- `bitacora.md` **nunca** es input.
- Fail-closed: `M` ausente/inválido, campaña ajena, frontera `None`, huella que no casa,
  línea no-`EntradaNarrativa`/campaña ajena/versión no soportada ⇒ `ErrorProyeccionBitacora`,
  **cero escrituras**.

## 5. No-objetivos (HARD STOP)

`regenerar_bitacora` no llama a startup, no escanea campañas, no crea estado autoritativo,
no modifica W9, no migra legacy, no se registra como tool, no repara O/H/C.
