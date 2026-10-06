# W0-CONTRACT — R3 Wave 0: licencia + gate de fuente

- **Wave:** W0 del plan R3.
- **Ticket gate:** R3-01.
- **Base/worktree:** `f9fe0fc7be6321d3776109b08a1e8595e1f420a2` · `~/Lab/Workspace/dm-agent-r3-w0` · rama `r3-w0`.
- **Autoridad:** `doc/plans/2026-10-06-r3-generador-personajes-asistido.md` §Wave 0
  (Task 1); `.scratch/r3-plan/H2-FROZEN.md`; `PLAN-VERIFICATION-R3.md` Frontera A;
  `TEST-MAP-R3.md` G1; `BUG-BOUNDARY-R3-R4.md`; `docs/decisiones/0013-licencia.md`;
  `compendio/README.md`.
- **Modo:** implementación W0. Sin commit, sin staging.

## 1. Propósito

Hacer imposible que R3-01 avance sin documentar, de forma verificable:

1. **source** (Wizards of the Coast / D&D Beyond, SRD 5.2.1),
2. **version** (`5.2.1`),
3. **license** (`CC-BY-4.0`),
4. **attribution** (texto de atribución CC-BY-4.0).

Es el gate de licencia/fuente. No materializa catálogo.

## 2. Fuente congelada (H2)

- **Ruleset:** D&D 5.5e.
- **Documento normativo:** System Reference Document **v5.2.1**.
- **Fuente oficial:** Wizards of the Coast / D&D Beyond.
- **Licencia:** Creative Commons Attribution 4.0 (**CC-BY-4.0**).
- **Idioma:** preferir la versión oficial en español al materializar el catálogo (W2).
- **Prohibido:** contenido fuera del SRD 5.2.1 (PHB no incluido en SRD, MM extendido,
  módulos comerciales).

### Conjunto integrado R3 (documentado, no materializado)

- **Clases (4):** `fighter`, `rogue`, `cleric`, `wizard`.
- **Especies (4):** `human`, `dwarf`, `elf`, `halfling`.
- **Trasfondos (4):** `acolyte`, `criminal`, `sage`, `soldier`.

Este listado es documental en W0. Las entradas estructuradas son de W1/W2.

## 3. Artefactos creados

| Ruta | Contenido | sha256 |
|---|---|---|
| `compendio/LICENSE` | Código legal canónico de CC-BY-4.0 verbatim (fuente `https://creativecommons.org/licenses/by/4.0/legalcode.txt`) precedido de un encabezado factual con nombre e identificador SPDX `CC-BY-4.0`. | `2faa660816d17003d58c9999c652565dc1771b9c1231cfc68a121773a7d9df73` |
| `compendio/ATTRIBUTION.md` | Identidad de fuente, versión, licencia, aviso de atribución, alcance, política de idioma y separación código Apache-2.0 / contenido CC-BY-4.0. | `e17f50752bc2c07a5903bf992ff8a72c4dfb666e5bf01d268be40ed97f93f9fb` |
| `compendio/srd_5.2.1/README.md` | Fuente/versión/licencia del subset R3, frontera de contenido y anclaje a 5.2.1. | `999008b72c7667cd571a0878f9e0486e6beec70e1c87c3bdb5840710a364bae2` |
| `tests/test_catalogo_licencia.py` | Gate automático W0/G1 (existencia, no-vacío, fuente, versión, licencia, atribución). | `926f5c4140b4d6afaa83626e284a4ea0ca4da084c9c9a5378a3f55f0dd7cbc4e` |

### Decisión sobre el texto legal

`compendio/LICENSE` incluye el **código legal canónico verbatim** de CC-BY-4.0
(396 líneas), obtenido de la URL oficial `legalcode.txt`. No se parafrasea ni se
inventa texto legal. El encabezado solo aporta identidad/SPDX para satisfacer el
aserto del plan (`CC-BY-4.0` no aparece en el cuerpo canónico). `ATTRIBUTION.md`
no es texto legal: es el aviso de atribución y la ficha de fuente.

## 4. Tests W0

`tests/test_catalogo_licencia.py` (3 tests, sin `parametrize`/`xfail`/`skip`/`# noqa`/`subprocess`):

1. `test_license_file_exists_nonempty_and_declares_cc_by_4_0` — `compendio/LICENSE`
   existe, no vacío, menciona `Creative Commons Attribution 4.0` y `CC-BY-4.0`.
2. `test_attribution_records_source_version_and_license` — `ATTRIBUTION.md`
   menciona `SRD 5.2.1`, `Wizards of the Coast`, `CC-BY-4.0`.
3. `test_srd_readme_declares_version_and_license` — `srd_5.2.1/README.md`
   menciona `5.2.1` y `CC-BY-4.0`.

Corresponde exactamente a los asertos del plan W0 Step 1. No se testea catálogo
(W1/W2): no hay asertos sobre `fighter`/`wizard`/IDs ni metadata por entrada.

## 5. Non-goals (explícito)

- **No** catálogo estructurado ni entradas de clase/especie/trasfondo (W1/W2).
- **No** metadata `fuente` por entrada; el owner es `Catalogo.fuente` a nivel de
  catálogo (W1/W2), según F-6 de la corrección del plan.
- **No** `Ficha` (`clase_id`/`especie_id`/`trasfondo_id`/`historia`/`procedencia`) (W3).
- **No** servicio de creación, `personaje_id` ni valores iniciales (W4).
- **No** tools read-only ni planners (W5); **no** `personaje.crear` (W6);
  **no** selección activa (W7); **no** Markdown (W8); **no** conformance (W9).
- **No** competencias (B-1 sigue en R4-01).
- **No** HP/CA/proficiency ni motor mecánico.
- **No** importar el SRD completo (solo metadata de fuente + hechos mínimos en W2).
- **No** tocar R2 (R3/R2 independiente).
- **No** "arreglar" LOWs de recon ajenos a W0 (p. ej. `storage/personajes/`).

## 6. Propiedad de W1/W2

- **W1:** `esquemas/catalogo.py` (forma; `Catalogo.fuente` única; gate de versión)
  y `personaje/catalogo.py` (loader).
- **W2:** `compendio/srd_5.2.1/{clases,especies,trasfondos}.json` con IDs exactos
  H2, `dado_golpe`, `es_lanzador`, `paquete_creacion` y `Catalogo.fuente`
  (`sistema=srd_5.2.1`, `version=5.2.1`, `licencia=CC-BY-4.0`, `atribucion`,
  `idioma=es`). W0 deja el contrato de fuente del que W1/W2 toman su valor.
