# CORRECCION-W8-F2 — Proyección Markdown tras recuperación R0-03

- **Ticket:** R3-W8 · **Finding:** F2 (MODERATE) · **Base:** `443ecf8b27ddd65bb1800194526d4375c86b12ba` · **rama** `r3-w8`.
- **Reviews preservados:** `.scratch/r3-impl/w8/VERIFICACION-SOL-W8.md` (REJECT 0C/1M F1) y `.scratch/r3-impl/w8/VERIFICACION-SOL-W8-CLOSURE.md` (REJECT 0C/1M F2). No modificados.
- **Modo:** corrección, sin commit ni staging.

## 1. Finding F2 (recap)

El owner normal (`AdaptadorTransicion.guardar_ficha`) refresca el `.md` tras el commit
autoritativo. Pero una caída **entre la escritura del estado y el commit del evento** de
`GestorTransiciones.guardar_ficha` deja la `Ficha` nueva con `transicion_pendiente.json` vivo.
En el arranque, R0-03 (`reparar`) completa la transición **sin** pasar por el adaptador, así que
el hook W8 no corre y la proyección queda ausente/obsoleta de forma permanente. R3-04 exige la
ficha persistida/disponible tras el estado productivo completado.

## 2. Call graph real (empírico, no por nombres)

```
GestorTransiciones.guardar_ficha (estado → eventos)   [R0-03]
  └─ AdaptadorTransicion.guardar_ficha                 [normal]
       └─ _proyectar_ficha_md → regenerar_ficha_md     [W8 normal]

CRASH (SIGKILL entre estado y evento) ⇒ estado nuevo + pendiente vivo

Bucle.__init__ → _arranque_normativo()                 [borde productivo REAL]
  ├─ _reparar_arranque(campaña_id) → GestorTransiciones.reparar(campaña_id)   [escalón 1]
  │     └─ apenda el evento del pendiente y lo limpia  (NO re-entra por el adaptador)
  ├─ admitir_unidad / reconciliar / recovery            [escalones 2-7]
  └─ arranque.reparar_proyeccion(raiz, campaña_id)      [escalón 8]  ← seam elegido
        ├─ regenerar_bitacora(...)                       (W10, sin cambios)
        └─ reparar_proyecciones_ficha(...)               (NUEVO, R3 W8 F2)

SesionInteractiva.__init__ → _arranque_normativo()       (misma ruta)
turno_durable._proyectar_tras_recovery → reparar_proyeccion(...)  [tras recovery de `U`]
```

`arranque.reparar_proyeccion` **sí es alcanzable en producto**: `nucleo/bucle.py:526` y `:541`
(bootstrap-recovery y ruta normal), y `nucleo/turno_durable.py:772`. La función homónima
`arrancar()` **no** tiene llamantes productivos (seam muerto histórico); por eso la corrección
NO se apoya en ella.

## 3. Corrección

### `src/dm_agent/personaje/markdown.py` (nuevo, aditivo)
`reparar_proyecciones_ficha(campaña_id, *, raiz_storage) -> int`: enumera las `Ficha`
autoritativas (`GestorEstado.listar_fichas`), y por cada una regenera solo si
`detectar_ficha_md_divergente` es `True`. No proyecta desde candidatos, ni `Markdown`, ni fichas
que no carguen (`ErrorEstadoInvalido`/`ErrorEstadoNoEncontrado`/`ErrorProyeccionFicha` ⇒ se omite,
sin fabricar `.md`). Un fallo del *writer* propaga `OSError`. Los 4 símbolos W8 aprobados y el
renderer quedan intactos; esto es aditivo.

### `src/dm_agent/nucleo/arranque.py`
`reparar_proyeccion` (escalón 8) repara ahora **dos** proyecciones independientes de la campaña:
`bitacora.md` (sin cambios) y `fichas_md/` (nuevo). Falla cerrado: un fallo del writer
(`OSError`) se traduce a `ErrorArranque`, igual que `ErrorProyeccionBitacora`. Debe llamarse
después de que la recuperación (escalones 1-7) converja; el orden real `R0-03 → admisión →
proyección` lo garantiza `_arranque_normativo`. `arrancar()` conserva su contrato (dead seam,
sin cambios de semántica).

## 4. Qué NO cambió

| Elemento | Estado |
|---|---|
| `AdaptadorTransicion.guardar_ficha` → `_proyectar_ficha_md` (owner normal) | IGUAL |
| `GestorTransiciones.reparar` / identidad de pendiente / orden / dedupe / clases | IGUAL (0 líneas) |
| Journal nuevo / `ficha_md_pendiente.json` / evento de proyección | NINGUNO |
| Markdown en `EfectoPersistido` / huella de transacción | NO |
| Escrituras crudas en `arranque`/startup (`open`, `write_text`, `os.replace`) | NO (usa la API W8) |
| `FAMILIAS_MUTANTES` / tablas de escritores / R1 W11 guard | IGUAL |
| `M.personaje_activo_id` como única autoridad activa | IGUAL |
| H2 4+4+4 / R4 / R2 / W9 | IGUAL / 0 leak / intacto / no implementado |

## 5. Comportamiento verificado

| Caso | Resultado |
|---|---|
| Crash entre estado y evento (F2) → recovery productivo | `.md` == `render_ficha_markdown(Ficha fresca)`; divergencia `False` |
| MD ausente + Ficha autoritativa | recovery lo genera |
| MD ya current | idempotente, 0 write (`reparar_proyeccion` = `False`) |
| MD manipulado con Ficha válida | el seam restaura desde la `Ficha` |
| Segundo arranque | mismo `Ficha`/MD, 0 eventos, 0 transición |
| Eventos emitidos por la proyección | **0** (`eventos.jsonl` byte-idéntico) |
| Pendiente R0-03 | no lo limpia/alterá la proyección (es de R0-03) |
| Ficha inválida | no se proyecta, no rompe el arranque (autoridad dudosa → omite) |
| Transición pendiente ilegible | R0-03 falla **antes** del paso 8 ⇒ 0 `.md` (K) |
| Aislamiento por campaña | reparar A no toca el `.md` de B |
| Fallo de proyección | `Ficha` íntegra; `ErrorArranque` fail-closed (convención bitácora) |

## 6. Tests

- `tests/test_personaje_markdown.py` (30 → **37**): F2 recovery (crash→refresh, ausente,
  current, tamper, 0 eventos, ficha inválida, aislamiento).
- `tests/test_arranque_producto_e2e.py` (12 → **14**): F2 end-to-end por `SesionInteractiva`
  real (crash → `_arranque_normativo` → proyección) y K (pendiente ilegible ⇒ 0 premature `.md`).
  El test productivo **no** llama `regenerar_ficha_md`.

## 7. Sensibilidad (todas RED, sin residuo)

| Mutante | Resultado |
|---|---|
| J desactiva la reparación post-recovery (owner normal intacto) | **6 failed** |
| K proyecta antes de completar R0-03 | **10 failed** |
| L repara desde el estado previo/obsoleto | **4 failed** |
| M escribe la proyección en la campaña equivocada | **6 failed** |
| F/G/H/I (F1) retain | 9F / 8F / 10F / 1F |

Evidencia: `.scratch/r3-plan/evidencia/wave-8/sensibilidad-f2.txt`.

## 8. Regresiones y calidad

W8 focal 37 · W7 24 · selector 111 · W6 48 · W4 50 · R1 recovery 101 · R2 138 · audits 73 ·
**full 4093 passed** (4084 + 9). `ruff check` ✅ · `ruff format --check` ✅ 360 · `mypy` ✅ 113 ·
`check_perfil` ✅ · `check_linea_base` ✅. STAGED 0 · COMMIT NONE.
