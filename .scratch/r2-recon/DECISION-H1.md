# DECISION-H1 — Fuente canónica del script

> **RECON ONLY. No normativo. No decide.** Prepara evidencia para que un humano cierre H1
> antes de R2-01. Base `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798` (`main`, R1 cerrado).
>
> Autoridad: `docs/DECISIONES_ABIERTAS.md` H1; `docs/PLAN_FASES.md` R2.0/R2; `docs/BACKLOG.md`
> H1; `docs/ARQUITECTURA.md` §5; `docs/decisiones/D-VISION-03`, `D-VISION-04`. Hechos del árbol
> verificados en esta base.

---

## 0. Qué se decide exactamente

**¿Cuál es la fuente canónica (la verdad de la que derivan runtime y validación) del guión de
aventura, y cómo se edita?**

- **A) Markdown canónico editable.** El `.md` es la verdad; existe un parser Markdown→modelo.
- **B) Modelo estructurado versionado canónico + Markdown renderizado y legible.** El JSON (o
  equivalente) es la verdad; el `.md` es una proyección derivada, de lectura humana.

Recomendación vigente del roadmap/backlog: **B**. Esta recon **no** la cierra.

---

## 1. Lo que el repo ya dice (hechos, no opiniones)

| # | Hecho | Fuente verificada |
|---|---|---|
| F1 | El roadmap recomienda **B**: «modelo estructurado versionado + `.md` renderizado y legible» | `docs/PLAN_FASES.md` R2.0/R2; `docs/ARQUITECTURA.md` §5 «Decisión pendiente H1»; `docs/BACKLOG.md` H1 |
| F2 | El layout objetivo ya nombra **dos** ficheros: `guion.md` **y** `guion_estructurado.json` (`# sujeto a H1`) | `docs/ARQUITECTURA.md` §11 |
| F3 | El pipeline de autoría R5 termina en «**render `.md` + versión estructurada** + entrada en biblioteca» | `docs/ARQUITECTURA.md` §7.1 |
| F4 | El glosario define el guión como «documento **.md** extenso… gancho, sinopsis, capítulos por escena…» — hoy **documento**, no modelo | `docs/GLOSARIO.md` |
| F5 | El consumo del guión es **por secciones** (capítulo actual + contexto, nunca el futuro): el anti-spoiler es estructural, no de formato | `D-VISION-03`, `D-VISION-04`, `GLOSARIO` |
| F6 | La escena es **verdad de validación**: descripción como **parte del estado**, no texto libre; modelo de entradas/salidas/objetos | `D-VISION-04`, `ARQUITECTURA.md` §2.5 |
| F7 | `Aventura` existe con 6 campos; **rechaza explícitamente** `guion`/`capítulos`/`timeline` hasta que H1 cierre | `src/dm_agent/esquemas/aventura.py:4-6`; `docs/esquemas/aventura.md` |
| F8 | R1-05 reserva **`M.version_schema = 3`** para el «modelo estructurado de capítulo» y lo asigna a **R2** | `doc/specs/2026-09-22-r1-05-kernel-normativo.md:54`; spec R1-05 §23.3 |
| F9 | Todo esquema persistido hoy es **pydantic v2** con `extra="forbid"` y `version_schema` con gate en el modelo; **cero** YAML/Markdown persistido como dominio | `esquemas/campaña.py`, `esquemas/aventura.py`, `esquemas/estado.py`, `esquemas/unidad.py`, `esquemas/migracion.py` |
| F10 | `pyyaml>=6.0` **ya** está en dependencias; no hay parser Markdown en dependencias | `pyproject.toml` |
| F11 | Cargadores actuales = `json` + `model_validate`; escritores = texto canónico + hash/round-trip | `estado/gestor.py` (`_cargar_modelo`, `texto_*_persistido`), `estado/transicion.py` |
| F12 | La migración es versionada, idempotente, con backup y numeración correlativa | `AGENTS.md` §10/§16; `scripts/migraciones/001_*`; `esquemas/migracion.py` |
| F13 | El runtime **no** lee `M.escena_actual` para construir el prompt; la escena llega al LLM solo por resultados de tool | verificado: no hay lector de `escena_actual` en `memoria/contexto.py` ni `nucleo/contexto_operativo.py` ni `nucleo/agente.py` |
| F14 | No hay hoy ni capítulo, ni timeline, ni visibilidad (`visible/oculto`), ni filtro anti-spoiler; `rag/` es stub | grep de `capítulo`/`timeline`/`visibilidad` en `src/`; `rag/__init__.py` |
| F15 | Las únicas escenas reales son un `dict` hardcodeado de 8 entradas en código | `herramientas/escena.py:34-205` |

---

## 2. Opción A — Markdown canónico editable

### Qué exige del repo
- Un **parser** Markdown→modelo que separe secciones (capítulo/escena), campos (puertas,
  salidas, requisitos, visibilidad) y referencias.
- **Round-trip real**: `parse(render(modelo)) == modelo` o, si el `.md` es la verdad,
  `render(parse(md)) == md` byte a byte (o con canonicalización explícita).
- El runtime debe extraer de ese parser `EscenaActual`, requisitos, etc., antes de validar.

### Contra el árbol real
- No existe parser ni gramática; construirlo es el entregable **central** de R2-03, no un
  detalle. La gramática debe cubrir capítulos, escenas, puertas/ventanas, requisitos, NPC,
  tesoro, finales, timeline y marcas de visibilidad — con reglas que hoy no existen (F14).
- El anti-spoiler (F5) es **semántico**, no textual: con MD canónico el filtro debe operar
  sobre texto parseado; con modelo opera sobre campos tipados. A introduce una capa extra
  donde una sección futura mal marcada puede colarse.
- La validación tipada (F9) se debilita: el dato llega como texto; los `ValidationError`
  tempranos y los gates de `version_schema` del repo se sustituyen por errores de parser.
- **Ventaja real:** edición humana directa del `.md` y diffs Git legibles sin herramienta.
- **Riesgo real:** doble verdad latente — el humano edita el `.md`, y cualquier caché/modelo
  derivado puede divergir; el round-trip byte a byte es difícil de sostener y de testear.

### Impacto en R4.5
- R4.5 necesita **2–3 escenas** fixture. Con A se escriben en MD y se confía en el parser; un
  bug de parser bloquea el slice. No hay camino de escape.

### Coste de migración de las 8 escenas
- Se redacta un `.md` por escena y se prueba `parse`. Pero como el contenido actual **no**
  tiene capítulos, puertas/ventanas ni visibilidad (F14/F15), el MD real habría que
  **ampliarlo**, no solo serializarlo.

---

## 3. Opción B — Modelo estructurado canónico + Markdown render

### Qué exige del repo
- Esquemas pydantic versionados por guión/capítulo/escena/timeline/encuentro/NPC/tesoro/final
  (R2.1) — **reutiliza el patrón dominante** (F9).
- Loader = `cargar_*` + `model_validate` con gate de versión (R2.3), **idéntico** a
  `cargar_aventura`/`cargar_campaña`.
- Render determinista modelo→`.md` (R2.3): función pura, sin parser inverso.
- Validadores estructurales (R2.5) sobre campos tipados: IDs colgantes, alcance, timeline,
  requisitos imposibles, conexiones.
- Progressive disclosure (R2.4): filtro sobre campos (`visible`/`oculto`, capítulo actual)
  **antes** de renderizar/injectar.

### A favor del árbol real
- Coincide con F1/F2/F3, con el gate de versión (F8) y con el patrón pydantic (F9).
- El anti-spoiler (F5) se implementa sobre campos tipados y es testeable de forma
  determinista; el render nunca recibe el futuro porque se le pasa un modelo ya filtrado.
- La validación (F11/F12) reutiliza `texto_*_persistido` + `GestorTransiciones` + backup.
- El **round-trip** se convierte en `render` de una sola dirección: no hay parser que
  mantener ni round-trip byte a byte que prometer. (Ver `RECON-R2.md` §21.)
- R5 genera el modelo y renderiza el `.md` (F3): el pipeline ya apunta a B.

### En contra
- El humano **no** edita el `.md` canónicamente: si edita, hay que decidir si se
  re-importa (parser, que B evita) o si el `.md` es de solo lectura (H5/R5 debe fijarlo).
- Sin parser, corregir a mano una aventura exige una tool o un editor del JSON.
- El `.md` renderizado puede quedar obsoleto si nadie lo regenera; hay que fijar quién lo
  produce y cuándo.

### Impacto en R4.5
- R4.5 escribe el modelo estructurado (JSON/YAML) y renderiza el `.md`; el loader es el mismo
  del runtime. Camino corto y sin parser propietario.

### Coste de migración de las 8 escenas
- Convertir el `dict` a modelos: es mecánico para descripción/opciones/riesgos, pero los
  campos de «escena verdad» (puertas/ventanas/salidas/visibilidad) **hay que inventarlos**
  porque hoy no existen (F14). El coste no lo fija el formato, lo fija la semántica nueva.

---

## 4. Comparación sobre el árbol real

| eje | A) MD canónico | B) Modelo + render MD |
|---|---|---|
| Versionado | hay que versionar el MD o su AST (sin patrón) | `version_schema` en el modelo (patrón F9/F8) |
| Validación | parser + reglas ad hoc | pydantic + validadores (patrón del repo) |
| Referencias tipadas | texto; validar exige reparsear | IDs tipados (str validado), validador R2.5 directo |
| Round-trip | parser inverso obligatorio; byte-a-byte frágil | no aplica: render de una dirección |
| Diffs Git | excelentes | buenos en el MD renderizado; el JSON es menos legible |
| Edición humana | directa en el `.md` | indirecta (tool/editor) salvo que H5 decida re-import |
| Loader | nuevo parser | `cargar_*` + `model_validate` (existente) |
| Anti-spoiler | filtro sobre parseo | filtro sobre campos tipados, antes de render |
| Progressive disclosure | secciones del MD | campos/objetos del modelo |
| Runtime | parser en el camino crítico | lectura tipada |
| Tests | parser + round-trip + spoiler | schema + validadores + render + spoiler |
| Migración 8 escenas | reescritura a MD + ampliación semántica | modelo desde `dict` + ampliación semántica |
| Dependencias | parser (propio o dep nueva) | ninguna nueva (`pydantic`, `json`, `pyyaml` ya presentes) |

**Coste idéntico en ambos:** la semántica de escena-verdad (puertas/ventanas/salidas/
cerraduras/requisitos/iluminación/visible-oculto/conexiones) **no existe hoy** y hay que
diseñarla igual con A o con B. La decisión H1 **no** ahorra ese coste; ahorra el parser.

---

## 5. Impacto en R4.5 (dependiente)

R4.5 exige un slice con 2–3 escenas y un runtime fino. B entrega ese fixture como modelo
validado y renderizado; A lo entrega como MD parseado. B elimina del camino crítico del
primer slice el riesgo de parser propietario. **Ninguna opción elimina** la necesidad de
definir el modelo de escena-verdad que R4.5 va a consumir.

---

## 6. Preguntas que realmente requieren decisión humana

1. **H1 principal:** ¿A o B? (recomendación técnica de esta recon: **B**, ver §7).
2. **Edición del `.md`** (si B): ¿el `.md` es **solo lectura** (se regenera) o **editable con
   re-import**? Esto decide si B acaba necesitando el parser de A de todos modos, y toca H5.
3. **Formato del modelo estructurado:** ¿JSON (patrón del repo) o YAML (ya disponible, más
   humano) para `guion_estructurado`? El repo persiste dominio en JSON; `pyyaml` existe.
4. **Granularidad de capítulo en `M`:** R1-05 reserva `M.version_schema = 3` para el capítulo
   (F8). Confirmar que R2 **materializa** `capitulo_id` en `M` y que eso es un bump a 3 con
   migración, o que solo se referencia.
5. **Anti-spoiler:** ¿la visibilidad es **campo por dato** (p. ej. `visible_desde`) o
   **proyección por capítulo/escena**? Afecta a R2.2/R2.4 y al 100 % del DoD.
6. **Relación con H5 (R5):** formatos privados del script DM-only. H1 y H5 se tocan; conviene
   no cerrar una contradiciendo la otra.

---

## 7. Recomendación técnica argumentada (no vinculante)

**B — modelo estructurado versionado canónico + `.md` renderizado**, por:

1. Es el único camino que reutiliza el patrón dominante del repo (pydantic + `version_schema`
   con gate + `cargar_*` + round-trip de texto del conmutador), en vez de introducir un parser
   propio en el camino crítico.
2. Hace el anti-spoiler **determinista y testeable al 100 %** sobre campos tipados, no sobre
   texto, que es exactamente lo que exige el DoD R2.
3. Evita prometer un round-trip byte-a-byte que el repo no necesita y que R2-03/BACKLOG deja
   ambiguo (el BACKLOG dice «round-trip/compilación válida **según H1**»).
4. Coincide con F1/F2/F3 y con el `version_schema=3` ya reservado (F8).

**Condición para que B no derive en A encubierta:** cerrar la pregunta 2 (`.md` solo lectura
vs editable). Si el humano exige editar el `.md`, B hereda el parser de A y la comparación se
acerca; por eso H1 debe resolverse **junto** con la política de edición.

**Alternativa legítima:** **A** si la prioridad es autoría/edición humana directa y se acepta
pagar y mantener un parser + round-trip. Es defendible, pero desplaza el riesgo al camino
crítico del runtime.

---

## 8. Estado

- **H1: PENDING USER DECISION.**
- Esta recon no modifica `docs/DECISIONES_ABIERTAS.md` ni ningún doc oficial.
- El PLAN de R2 no debe emitirse como definitivo hasta que H1 cierre.
