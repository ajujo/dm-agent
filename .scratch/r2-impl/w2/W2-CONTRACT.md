# W2-CONTRACT — R2 W2: render Markdown derivado

> **Implementation artifact (not committed).** COMMON IMPLEMENTATION BASE
> `3faa9b587a350daff346e5248fb2fd83b28d9e60`. Worktree
> `~/Lab/Workspace/dm-agent-r2-w2`, branch `r2-w2`.
>
> Autoridad: `doc/plans/2026-10-06-r2-script-escena-verdad.md` W2 + §4.4, con
> `.scratch/r2-plan/{H1-FROZEN,TEST-MAP-R2,RISK-MAP-R2,PROPERTY-EQUIVALENCE-MAP-R2,`
> `VERIFICACION-SOL-PLAN-R2-FINAL-CLOSURE}.md`.

---

## 1 — Scope

W2 entrega la **proyección determinista modelo→Markdown** del guion estructurado (H1). NO
entrega parser Markdown, import, round-trip, fixture de las 8 escenas (W3), compatibility
projection (W3/W5), disclosure (W4), runtime cutover ni retirada de `ESCENAS` (W5), `M`
v3/`002` (W6) ni conformance (W7).

## 2 — Product files

| fichero | acción | contenido |
|---|---|---|
| `src/dm_agent/render/__init__.py` | crear | superficie pública explícita (LOW-13): `render_guion_md`, `render_escena_jugador_md`. |
| `src/dm_agent/render/guion_md.py` | crear | `render_guion_md(guion) -> str` y `render_escena_jugador_md(escena) -> str`, puras, sin I/O. |

**`escribir_guion_md_por_texto` (plan: opcional): NO implementado.** El plan lo marca
«opcional» y el objetivo W2 (proyección unidireccional determinista y regenerable) se cumple
con la función pura; materializar el fichero lo puede hacer cualquier llamador con el string
devuelto. Añadirlo obligaría a ampliar el vocabulario de auditoría de writers (G-L/G-E1) con
un segundo escritor derivado, sin requisito de autoridad. Se documenta como decisión de
minimización. No cambia el adjudicado R2-W1-A1 ni introduce writer nuevo.

## 3 — Contrato de render

- **Entrada:** `GuionAventura` ya validado (W0) / `Escena`. El renderer no reabre JSON ni
  conoce el loader (W1). Sin I/O.
- **Salida:** `str` Markdown determinista terminado en `\n`.
- **Dirección:** `GuionAventura → Markdown`. **Nunca** `Markdown → GuionAventura`; no hay
  parser, ni frontmatter de reparseo, ni fallback.
- **`render_guion_md`**: proyección **completa** de autoría/DM. Incluye secretos DM y
  contenido `OCULTO`: es la proyección legible del script entero (H1). **No** es fuente del
  runtime, del loader ni de validación.
- **`render_escena_jugador_md(escena)`**: proyección **segura para jugador**. Si
  `escena.visibilidad != JUGADOR` ⇒ `""`. **Regla conservadora (corrección W2-01):** solo
  emite contenido **localmente** demostrable `JUGADOR` (título, descripción, iluminación
  especificada, opciones/riesgos, y la **etiqueta humana** de objetos/accesos `JUGADOR`).
  **Omite** toda referencia interna cuya seguridad no se pueda probar desde la `Escena` sola:
  `Acceso.id`/`destino_escena_id`/`requisito`/`cerradura`/`alias`, ids internos de
  objetos/accesos, y refs DM (`npcs`/`encuentro_id`/`tesoros`/`flags`)/`efectos_de_entrada`/
  secretos. No hay lookup en otras entidades ni escenas (eso es W4). No devuelve vacío por
  prudencia: conserva el contenido visible.

### 3.1 Interpretación de secuenciación (FROZEN-plan ambiguity)

El plan lista `render_escena_jugador_md(proyeccion)` en W2 y, a la vez, asigna la divulgación
progresiva (`proyectar`, `ContextoDM`/`ContextoJugador`, «no futuro») a W4. No existe
`ContextoGuion` en W2. Decisión: `render_escena_jugador_md` recibe una **`Escena`** (la
proyección de la escena actual) y filtra por `Visibilidad.JUGADOR`. Es una función pura y
local; **no implementa disclosure de capítulos** (eso es W4). Los tests G9/AS-8 comprueban
que no emite DM/`OCULTO`/futuro. No es una reinterpretación de H1 ni de R2-A1…A5.

## 4 — Determinismo y orden

- Mismo modelo ⇒ bytes idénticos; sin timestamps, aleatoriedad, `mtime`, orden dependiente de
  hash ni de locale. Saltos de línea normalizados (`\r\n`/`\r` → `\n`).
- Orden semántico del script preservado: capítulos, escenas, accesos, objetos, NPCs,
  encuentros, tesoros, timeline (hitos), finales, y las listas internas en su orden declarado.
  `aliases_destino` se recorre en orden de inserción (dict de Python).
- `iluminacion=None` se **omite** (no se fabrica oscuridad/brillo); `EfectosEntrada` se emite
  con `a_dict()` (solo claves presentes; `False` explícito visible).

## 5 — Non-goals / ownership

Parser Markdown/import/round-trip · fixture 8 escenas y equivalencia (W3) ·
`proyectar_escena_compatibilidad`/rotación md5/`resolver_destino` (W3/W5) · `proyectar`,
`ContextoDM`/`ContextoJugador`, anti-spoiler (W4) · runtime cutover y retirada `ESCENAS` (W5) ·
`M` v3/`002` (W6) · conformance (W7). El render **no** se conecta a ningún consumidor runtime.

## 6 — Gaps cerrados

- **G9** (fuga por render) — mitad W2: el render de jugador excluye DM/`OCULTO`/futuro; el
  render completo no es fuente del runtime. Mitad W4 (progressive disclosure) pendiente.
- **G12** (loader/render) — mitad render: `render_guion_md` probado. Mitad loader en W1.

## 7 — R3 / R1 / W0-W1

R3: 0 coupling · R1: `escenas.py`/`ESCENAS` intactos · W0/W1 semántica intacta · L-01/L-02/L-03
y LOWs de W0/W1 trackeados, no tocados.
