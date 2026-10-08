# W8-MARKDOWN-CONTRACT — R3 Wave 8: proyección Markdown ficha/trasfondo

- **Wave:** W8 del plan R3 (Task 11). **Ticket:** R3-04.
- **Base/worktree:** `443ecf8b27ddd65bb1800194526d4375c86b12ba` · `~/Lab/Workspace/dm-agent-r3-w8` · rama `r3-w8`.
- **Autoridad:** plan R3 §Wave 8 (Task 11); RECON §16; `memoria/bitacora_proyeccion.py` (patrón); decisión 7 (Markdown derivado, no canónico); R3-A5.
- **Modo:** implementación W8. **Sin commit, sin staging.**

## 1. Contrato congelado (extracción literal)

Plan Task 11 (líneas 503-527):

- Ficheros: **crear** `src/dm_agent/personaje/markdown.py`; **crear** `tests/test_personaje_markdown.py`.
- Step 1 (banco): `render_ficha_markdown()` determinista (sin reloj/uuid); secciones ficha
  (IDs, atributos, HP/CA, equipo) y trasfondo (`historia`); **`ruta_ficha_md` =
  `campañas/<id>/fichas_md/<pid>.md`**; **`regenerar_ficha_md` idempotente/atómico**;
  **`detectar_ficha_md_divergente`**; aislamiento por campaña; **los `.md` no son autoridad
  (0 lecturas de `.md` para construir `Ficha`)**.
- Decisión 7: «Markdown derivado, no canónico». Plan (líneas 24-25): «La proyección Markdown
  vive en `campañas/<id>/fichas_md/<pid>.md` y es derivada/regenerable».

No se inventa contrato: los nombres y la ruta son los del plan.

## 2. Modo

**Derivado + persistido (proyección regenerable).** La `Ficha` v1 estructurada es la autoridad;
el `.md` es una proyección derivada y regenerable (`regenerar_ficha_md` publica con la primitiva
atómica). No es fuente editable ni canónica. No hay round-trip MD→`Ficha`.

## 3. API (`personaje/markdown.py`)

| Símbolo | Firma | Semántica |
|---|---|---|
| `render_ficha_markdown` | `(ficha: Ficha) -> str` | Renderer puro, determinista, sin disco |
| `ruta_ficha_md` | `(campaña_id, personaje_id, *, raiz_storage) -> Path` | `campañas/<c>/fichas_md/<pid>.md` |
| `detectar_ficha_md_divergente` | `(campaña_id, personaje_id, *, raiz_storage) -> bool` | comparación por **bytes**; `True` = ausente/divergente/ilegible |
| `regenerar_ficha_md` | `(campaña_id, personaje_id, *, raiz_storage) -> Path` | idempotente/atómico; no escribe si ya es canónico |
| `ErrorProyeccionFicha` | excepción | fuente autoritativa inválida/ausente (fail-closed, 0 escrituras) |

## 4. Contenido renderizado

`# Ficha de personaje` + secciones `Identidad` (ID, nombre, nivel, clase/especie/trasfondo, con
`*_id` si existe), `Atributos` (tabla, orden fijo), `Estado` (HP `actual / max`, CA,
bonificador de competencia), `Equipo` (inventario persistido; `(equipado)`), `Trasfondo`
(`historia`). Ver `MARKDOWN-FIELD-MATRIX.md`.

- Los números se **leen** de la `Ficha`; el renderer **no** recalcula mecánica (sin fórmulas).
- Sin competencias, hechizos, daño, peso ni progresión (no presentes en `Ficha` v1).
- Legacy sin IDs: display libre tal cual, sin inferencia.
- `procedencia` no se renderiza (no requerido por W8; evita sección de depuración).
- Markdown-significativo: texto inline escapado; IDs en *code span*; historia como bloque.

## 5. Persistencia y coherencia

- `regenerar_ficha_md` es **idempotente** (0 `replace` si ya es canónico) y **atómico**
  (`actualizar_pending_atomico_durable`: `tmp + fsync + replace + fsync dir`).
- No toca la `Ficha`, `M` ni `U`. No crea ninguna autoridad activa.
- **Corrección F1:** la proyección la produce el flujo productivo. El dueño único es
  `AdaptadorTransicion.guardar_ficha` (`nucleo/mutaciones.py`): tras el commit autoritativo de
  la `Ficha` (conmutador o camino directo) regenera `campañas/<c>/fichas_md/<pid>.md`. Cubre
  `personaje.crear`, `ficha.guardar`, `ficha.actualizar`, `hp_xp.*`, `inventario.*`,
  `condiciones.*` y combate (todos pasan por `MutadorFicha.ficha`). Ver `CORRECCION-W8-F1.md`.

## 6. Fronteras

Sin tool nueva (`personaje.render`/`export` no existen), sin nueva familia mutante, sin cambio de
`Ficha` esquema, sin competencias/hechizos, sin tocar R2, sin W9, sin H-COMPENDIO. H2 4+4+4.
