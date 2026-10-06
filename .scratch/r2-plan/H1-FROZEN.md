# H1 — FROZEN: fuente canónica del script

> **Decisión humana.** No es una recomendación: es el contrato que gobierna R2.
> Base `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`. Autoridad de entrada:
> `.scratch/r2-recon/DECISION-H1.md`.

---

## Decisión

**La fuente canónica del script es el modelo estructurado versionado.**
`guion_estructurado.json` (nombre de trabajo) es la **única** verdad mecánica.

**Markdown es una proyección derivada, legible y regenerable.** `guion.md` se produce
desde el modelo y **nunca** se lee para modificar la verdad.

**No existe round-trip MD→modelo en R2.** Si una fase futura quiere importar/editar
desde Markdown, deberá abrir otro contrato explícito (parser, gramática, canonicalización,
tests) — fuera de R2.

**El `.md` no es editable para cambiar el script.** Editar el `.md` no cambia el modelo ni
el runtime.

---

## Rationale

El modelo estructurado debe ser la única verdad mecánica para: IDs, referencias,
capítulos, escenas, timeline, puertas, ventanas, salidas, objetos, NPC, encuentros,
tesoro, finales, requisitos y visible/oculto.

Esto evita, en el árbol real del repo:

1. **Doble verdad** (`R-02`): un `.md` editable y un modelo derivado divergen en silencio.
2. **Parser ambiguo**: Markdown no tiene gramática de dominio; R2 no introduce un parser
   propietario en el camino crítico del runtime/anti-spoiler.
3. **Drift**: el `.md` desactualizado se lee por error como fuente.
4. **Referencias rotas**: en el modelo las referencias son IDs tipados; en MD son prosa.
5. **Anti-spoiler no determinista**: filtrar texto es menos determinista que filtrar campos.
6. **Round-trip frágil** (`R-11`): no se promete `parse(render(x)) == x` byte a byte.

Alineado con los hechos del RECON: patrón pydantic + `version_schema` con gate en el
modelo, layout objetivo ya nombra `guion_estructurado.json`, pipeline R5 termina en
«render `.md` + versión estructurada», y `M.version_schema=3` reservado por R1-05.

---

## Implications

| área | implicación |
|---|---|
| Schemas | pydantic v2, `extra="forbid"`, `version_schema` con gate en el modelo. |
| Loader | `cargar_guion` = JSON + `model_validate` + gate de versión. Sin parser MD. |
| Render | `render_guion_md(modelo) -> str` determinista, unidireccional, regenerable. |
| Validación | `validar_guion(modelo)` puro: IDs, refs, alcance, timeline, conexiones, requisitos. |
| Anti-spoiler | filtrado estructural de campos **antes** del prompt; MD jamás alimenta el prompt. |
| Runtime | consume la proyección permitida del modelo, no el `.md`. |
| Edición humana | lectura del `.md`; cualquier corrección canónica pasa por el modelo/tool. |
| `M` v3 | capítulo materializado (autoridad R1-05-K0.3); el `.md` no participa. |

---

## Non-goals (R2)

- Parser Markdown→modelo.
- Round-trip byte a byte.
- Edición del `.md` como fuente de verdad.
- Autoría generativa del script (R5).
- Importación de PDF/MD (fuera de v1).
- Runtime mutable de escena (puerta abierta, objeto recogido, descubrimiento): R6 (el
  plan define el boundary y no crea el owner).
- Reglas de combate/economía (R4).

---

## Adjudicación documental

`docs/DECISIONES_ABIERTAS.md` (H1) y `docs/ARQUITECTURA.md` §5 usan «editable»/«legible».
Con H1 FROZEN quedan adjudicados así:

> `.md` es **proyección legible**, no fuente canónica, y **no** se edita para modificar el
> script. La palabra «editable» que aparezca en documentación histórica se refiere a
> legibilidad/autoría humana del texto, no a edición canónica.

El PLAN actualiza esta adjudicación en la documentación de cierre (Wave de conformance) sin
reescribir el historial. El RECON ya lo registró como riesgo `R-10`/`R-11`.
