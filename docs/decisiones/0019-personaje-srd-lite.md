# ADR-0019 — Catálogo de personaje SRD-lite y frontera R3/R4

- **Estado:** Aceptada (R3, 2026-10-06)
- **Decisión congelada:** H2-FROZEN, R3-A1…R3-A6 (plan R3)

## Contexto

R3 introduce la creación asistida de personajes de nivel 1. Hay que decidir (a) qué
contenido se distribuye, (b) cómo se representa la identidad de clase/especie/
trasfondo, (c) qué mecánica calcula R3 y qué queda para R4, y (d) dónde vive la
autoridad del personaje activo. El material de reglas debe limitarse al SRD 5.2.1
(CC-BY-4.0) para no incluir contenido no licenciado.

## Decisión

1. **Contenido H2 congelado:** 4 clases (`fighter`, `rogue`, `cleric`, `wizard`),
   4 especies (`human`, `dwarf`, `elf`, `halfling`), 4 trasfondos (`acolyte`,
   `criminal`, `sage`, `soldier`). Solo SRD 5.2.1; sin material no-SRD.
2. **Fuente única a nivel de catálogo** (F-6): `Catalogo.fuente` (`sistema`,
   `version`, `licencia`, `atribucion`, `idioma`); las entradas no la duplican.
3. **IDs canónicos** (R3-A1 = A): `clase_id`/`especie_id`/`trasfondo_id` son la
   autoridad; `clase`/`raza`/`trasfondo` son display derivado validado por los
   writers. Mismatch falla; una ficha legacy sin IDs sigue siendo válida con display
   libre, sin inferencia ni migración automática.
4. **Sin bump de `Ficha`** (R3-A2 = A): `version_schema = 1`; los campos nuevos
   (`clase_id`, `especie_id`, `trasfondo_id`, `historia`, `procedencia`) son
   opcionales, sin gate nuevo.
5. **Sin `competencias`** (R3-A3 = A): el dato y su mecánica son de R4-01; `Ficha`
   las rechaza (`extra="forbid"`).
6. **Selección activa real** (R3-A4 = A): `personaje.seleccionar` fija
   `M.personaje_activo_id` por COMMIT/coordinador R1-05; nunca hay escritura directa
   de `M`. `M` es la única autoridad durable del personaje activo.
7. **Caster = identidad** (R3-A5 = A): `es_lanzador` es identidad de clase; R3 no
   modela conjuros, espacios ni cantrips.
8. **Valores iniciales source-backed** (R3-A6): `hp_max = dado_golpe + mod(CON)`,
   `bonificador_competencia = 2`, CA por la aritmética SRD mínima del paquete; cada
   valor registra `fuente` + `metodo` (`procedencia`), sin DSL de componentes.
9. **Markdown derivado, no canónico** (R3-A5): `historia` vive en la `Ficha`;
   `campañas/<c>/fichas_md/<personaje_id>.md` se regenera y nunca se lee para
   construir una `Ficha`.

## Consecuencias

- R3 y R4 quedan separados: R4 posee competencias (18 habilidades), salvaciones,
  equipo rico, economía, hechizos y progresión.
- R3 y R2 permanecen independientes: sin acoplamiento al dominio de escena/guion.
- El catálogo es la única fuente de IDs estables; `paladin` y cualquier entrada fuera
  de H2 no se distribuyen.
- Verificación: `tests/test_conformance_r3.py`, `tests/test_catalogo_licencia.py`,
  `tests/test_catalogo_contenido.py`, `tests/test_seleccion_personaje.py`,
  `tests/test_personaje_markdown.py`.
