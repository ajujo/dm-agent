# W2-CONTRACT — R3 Wave 2: contenido H2 materializado

- **Wave:** W2 del plan R3 (Task 4). **Ticket:** R3-01.
- **Base/worktree:** `3faa9b587a350daff346e5248fb2fd83b28d9e60` · `~/Lab/Workspace/dm-agent-r3-w2` · rama `r3-w2`.
- **Autoridad:** plan R3 §Wave 2 (Task 4); `H2-FROZEN.md`; `PLAN-VERIFICATION-R3.md`
  (Frontera A); `TEST-MAP-R3.md` G1; `PLAN-CORRECTION-R3.md` (F-6); W1 schema/loader y su
  Sol review (`R3-W1-A1 = C`, formato de tres ficheros).
- **Fuente:** SRD 5.2.1 oficial (ES), CC-BY-4.0. Trazabilidad en `SOURCE-MAP.md`.
- **Modo:** implementación W2. Sin commit, sin staging.

## 1. Propósito

Materializar el subconjunto integrado **H2** (4 clases, 4 especies, 4 trasfondos) en el
formato físico aprobado por W1, y demostrar con tests que el loader real lo carga como un
único `Catalogo`. No introduce mecánica de R4, no toca `Ficha`, no modela economía.

## 2. Ficheros

**Producto (creados):**
- `compendio/srd_5.2.1/clases.json` — `{version_schema, fuente, clases[4]}` (portador único
  de la metadata de fuente, R3-W1-A1=C).
- `compendio/srd_5.2.1/especies.json` — `{especies[4]}`.
- `compendio/srd_5.2.1/trasfondos.json` — `{trasfondos[4]}`.

**Tests (creados):**
- `tests/test_catalogo_contenido.py` — 15 tests.

Sin cambios en `src/`. W0 (`compendio/LICENSE`, `ATTRIBUTION.md`, `srd_5.2.1/README.md`)
byte-idéntico.

## 3. Contenido congelado

| Categoría | IDs (orden de materialización) |
|---|---|
| Clases | `fighter`, `rogue`, `cleric`, `wizard` |
| Especies | `human`, `dwarf`, `elf`, `halfling` |
| Trasfondos | `acolyte`, `criminal`, `sage`, `soldier` |

**Exact set**: igualdad de conjuntos, no mera inclusión. Negativo: `paladin` no está.
Cualquier ID H2 extra o ausente tumba el test.

## 4. Datos por clase (source-backed)

| Clase | `nombre` | `dado_golpe` | `es_lanzador` | CA (base, tope, escudo) | Paquete A (resumen) |
|---|---|---|---|---|---|
| `fighter` | Guerrero | 10 | false | (16, 0, 0) | cota de malla, espadón, mangual, 8 jabalinas, paquete de explorador de mazmorras |
| `rogue` | Pícaro | 8 | false | (11, 10, 0) | armadura de cuero, 2 dagas, espada corta, arco corto, 20 flechas, aljaba, herramientas de ladrón, paquete de ladrón |
| `cleric` | Clérigo | 8 | true | (13, 2, 2) | camisa de malla, escudo, maza, paquete de sacerdote, símbolo sagrado |
| `wizard` | Mago | 6 | true | (10, 10, 0) | 2 dagas, canalizador arcano (bastón), libro de conjuros, paquete de erudito, túnica |

`sugerencia_atributos` = tabla «Conjunto estándar por clase» (Fue, Des, Con, Int, Sab, Car):
`fighter` (15,14,13,8,10,12); `rogue` (12,15,13,14,10,8); `cleric` (14,8,13,10,15,12);
`wizard` (8,12,13,15,14,10). Es una **sugerencia**, no una restricción.

## 5. Decisiones de implementación (documentadas)

- **Opción de equipo A** para las cuatro clases: la opción B es moneda (no representable en
  R3, sin economía). Sin adjudicación de diseño pendiente.
- **Moneda omitida**; `equipado` true para armadura/escudo, false para el resto.
- **`tope_destreza` sin tope** codificado como `10` (Des ≤ 30 ⇒ mod ≤ +10). Codificación de
  representación, no hecho SRD.
- **`sage` → display «Erudito»** (nombre oficial ES; el ID congelado es `sage`).
- **`descripcion`**: texto de presentación del proyecto, conciso, sin mecánica.
- **Orden de entradas**: H2-FROZEN/prompt (fighter, rogue, cleric, wizard; human, dwarf,
  elf, halfling; acolyte, criminal, sage, soldier). Estable y documentado.

## 6. Non-goals

No `Ficha` (W3), no servicio de creación/HP/CA (W4), no tools (W5/W6), no selección (W7),
no Markdown (W8), no conformance (W9). Sin competencias (R4-01), sin hechizos (R4/H3), sin
economía (R4-05), sin motor de equipo (R4-04). Sin import R2.

## 7. G1

W2 cierra el tramo **contenido/materialización H2** de G1. W0 = licencia/fuente; W1 =
forma (esquema+loader); W2 = contenido real. No se reclaman gaps de W3+.
