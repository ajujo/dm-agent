# BUG-BOUNDARY-R3-R4 — Adjudicación de bugs y frontera (corregido tras Sol)

- **Base:** `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`
- Fuente: `RECON-R3.md §26` (B-1…B-4). Resuelve F-2 (B-1).
- **Modo:** PLAN. No se arregla nada silenciosamente. Cada bug tiene owner y wave.

## B-1 — `competencias` inerte (media, latente) · **Owner: R4-01**

**Hecho:** `exploracion.py:835-845` (`_es_competente`) lee
`getattr(ficha, "competencias", None)`; `Ficha` no declara `competencias` y `extra="forbid"`.
La competencia nunca se aplica. `_calcular_tirada_habilidad`
(`exploracion.py:1237-1241`) sumaría `bonificador_competencia` si `_es_competente` fuera `True`.

**Adjudicación (R3-A3 = A / F-2):** R3 **no** introduce `competencias` ni selecciones de
competencia ni tests de aplicación mecánica.

| Mitad | Owner | Alcance |
|---|---|---|
| Existencia del dato (`Ficha.competencias`) | **R4-01** | campo + IDs estables de 18 skills |
| Mecánica (18 habilidades, competencia en tiradas) | **R4-01** | generaliza de 6 a 18 y resuelve |
| B-1 (bug latente completo) | **R4-01** | cierre, no R3 |

**Consecuencia:** R3 no cambia el comportamiento de `exploracion.tirada_habilidad`. G14 deja
de ser «competencias activas» y pasa a ser la guarda de que `Ficha` **rechaza**
`competencias` (`extra="forbid"`).

## B-2 — `docs/esquemas/ficha.md` dice `bonificador_competencia ≥ 2`

**Hecho:** el código permite `>= 1` (`ficha.py:59`) y existe
`tests/test_esquemas_f3.py::test_acepta_bonificador_competencia_uno`.
**Owner:** R3, **W9** (wave documental). Corregir el doc a `≥ 1`. No cambiar el esquema.

## B-3 — `docs/esquemas/ficha.md` omite campos de muerte

**Hecho:** omite `salvaciones_muerte_exitos`, `salvaciones_muerte_fallos`, `estabilizado`.
**Owner:** R3, **W9**. Añadirlos al doc.

## B-4 — `ARQUITECTURA §11` y `storage/personajes/` (path muerto)

**Hecho:** §11 lista `personajes/<personaje_id>.json`; el código usa `fichas/<id>.json`
(`gestor.py:255`). `storage/personajes/` vacío y sin referencias.
**Owner:** R3, **W9**. Corregir §11 a `fichas/` + documentar `fichas_md/`. **No** resucitar
`storage/personajes/`; **no** borrar el directorio muerto (fuera de alcance).

## Frontera de datos añadidos por R3

- `Ficha.clase_id` / `especie_id` / `trasfondo_id`: identidad canónica (R3); display derivado
  del catálogo y validado por todos los writers (F-1).
- `Ficha.historia`: texto narrativo canónico (R3); el `.md` lo renderiza.
- `Ficha.procedencia: ProcedenciaMecanica`: `fuente`+`metodo` por valor, sin `componentes`
  (F-10); R4 recalcula la fuente mecánica.
- **No** se añaden: `competencias` (R4-01), hechizos (R4-07), oro (R4-05), rasgos/progresión
  (R4-08/09).

## Frontera R3/R4 (reforzada)

- **R3:** identidad, elecciones, atributos base, identidad del equipo inicial, números
  requeridos por `Ficha` respaldados por fuente, binding, selección activa, historia.
- **R4:** competencias, 18 habilidades, salvaciones, mecánica de equipo, hechizos, daño,
  progresión.
