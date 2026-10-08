# MARKDOWN-PERSISTENCE-MATRIX-W8 — regeneración, idempotencia y divergencia

| Caso | Setup | Resultado |
|---|---|---|
| Regenerar (ausente) | `Ficha` persistida; `.md` no existe | crea `fichas_md/<pid>.md` con el render canónico |
| Regenerar (current) | `.md` == render canónico | **no escribe** (idempotente, 0 `replace`) |
| Regenerar (divergente) | `.md` editado | republica el render canónico |
| `detectar_ficha_md_divergente` ausente | `.md` no existe | `True` |
| `detectar...` current | `.md` == render | `False` |
| `detectar...` divergente | `.md` != render | `True` |
| Refresco tras update | `Ficha.hp_actual` cambia por `guardar_ficha`; regenerar | el `.md` refleja el nuevo valor |
| `.md` no es autoridad | editar el `.md` | la `Ficha` (JSON) no cambia; `detectar` = `True`; regenerar restaura |
| Aislamiento por campaña | misma `pid` en dos campañas | rutas y contenidos distintos |
| Ficha inexistente | regenerar `pj_z` | `ErrorProyeccionFicha`, **0 escrituras** |
| Nombres de ruta | `pid`/campaña con `../`, `/`, `..` | `ErrorProyeccionFicha` |
| Independencia activa | regenerar | no crea/modifica `M` (`estado_partida.json` ausente) |
| **Productivo `personaje.crear`** | crear por la tool | `.md` producido == render(Ficha persistida); divergencia `False` |
| **Productivo `ficha.guardar`** | guardar por la tool | `.md` producido; divergencia `False` |
| **Productivo `ficha.actualizar`** | cambiar `historia`/`nombre` | `.md` refrescado; divergencia `False` |
| **Productivo `hp_xp.aplicar_daño`** | daño real | `.md` refleja el HP nuevo |
| **Productivo `inventario.añadir`** | item nuevo | `.md` refleja el inventario nuevo |
| Ficha inválida | `guardar` inválido | 0 `.md` |
| Campaña ajena | `personaje.crear` con campaña incoherente | 0 `.md` en la campaña ajena |
| Colisión mismo id | segunda creación | `.md` previo byte-idéntico |
| `personaje.seleccionar` | selección | `.md` sin cambios |
| **Recovery R0-03 (crash entre estado y evento)** | crash; `reparar` + `reparar_proyeccion` | `.md` == render(Ficha recuperada); divergencia `False` |
| **Recovery MD ausente** | Ficha autoritativa sin `.md` | el escalón 8 lo genera |
| **Recovery MD current** | `.md` == render | 0 write (`reparar_proyeccion` = `False`) |
| **Recovery MD tampered** | `.md` editado + Ficha válida | restaura desde la Ficha |
| **Recovery ficha inválida** | JSON roto | se omite; 0 `.md`; no rompe arranque |
| **Recovery 0 eventos** | `reparar_proyeccion` | `eventos.jsonl` byte-idéntico |
| **Recovery por campaña** | reparar A | B byte-idéntica |
| **Turno durable limpio (`hp_xp`/`ficha`)** | tool del LLM en `SesionInteractiva` | `.md` == render(`Ficha`); divergencia `False` |
| **Live COMMIT recovery (F3)** | `OSError` capturado; COMMIT siguiente | `reparar_r0_03` → `_proyectar_ficha_live`; `.md` current |
| **Segunda operación tras F3** | turno normal posterior | sano; 0 pending; 0 eventos extra |
| **Pendiente ilegible en vivo** | R0-03 no resoluble | 0 `.md` nuevo (O) |

**Atomicidad:** `actualizar_pending_atomico_durable(ruta, texto)` → `tmp + fsync + replace +
fsync dir`; un fallo antes del `replace` deja el `.md` anterior intacto y elimina el `tmp`. Sin
ventana de media escritura. La `Ficha` nunca se escribe desde este módulo.

**Coherencia:** el flujo normal directo refresca el `.md` en el commit (F1:
`AdaptadorTransicion.guardar_ficha`). El APPLY **durable** del borde productivo escribe la `Ficha`
por `coordinador._ejecutar_transicion_dominio` → `GestorTransiciones.guardar_ficha` (no pasa por el
adaptador), y una recuperación R0-03 en vivo tampoco: por eso `TurnoDurable._commit` repara la
proyección tras `reparar_r0_03` con `reparar_proyecciones_ficha` (F3). Un crash entre estado y
evento se repara en el arranque (R0-03) y el escalón 8 (`arranque.reparar_proyeccion`) regenera la
proyección (F2). Ambos bordes pertenecen a W8; W9 sigue siendo conformance/docs.

Tests: `tests/test_personaje_markdown.py` (37) + `tests/test_arranque_producto_e2e.py` (F2) +
`tests/test_bucle_producto_e2e.py` (F3). Evidencia: `wave-8/markdown-roundtrip.txt`,
`wave-8/sensibilidad-f2.txt`, `wave-8/sensibilidad-f3.txt`.
