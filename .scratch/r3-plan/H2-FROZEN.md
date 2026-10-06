# H2 FROZEN — Contenido inicial SRD-lite (R3)

- **Estado:** APPROVED / FROZEN para planificación (decisión humana).
- **Fecha:** 2026-10-06
- **Base:** `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`

## Reglas / fuente

- **Ruleset:** D&D 5.5e.
- **Documento normativo:** System Reference Document **v5.2.1**.
- **Fuente oficial:** Wizards of the Coast / D&D Beyond (SRD 5.2.1 oficial).
- **Licencia:** Creative Commons Attribution 4.0 (**CC-BY-4.0**).
- **Idioma:** preferir la versión oficial en español cuando se materialice el catálogo.
- **Prohibido** contenido fuera del SRD 5.2.1 (PHB no incluido en SRD, MM extendido,
  módulos comerciales). Un nombre citado en otra fuente no se asume licenciado.

## Catálogo R3 inicial (exacto)

### Clases (4)
| ID estable | Rol R3 |
|---|---|
| `fighter` | marcial primario; compatibilidad con fixture Tyr (`Guerrero`) |
| `rogue` | segundo patrón marcial / DEX-skills |
| `wizard` | lanzador arcano (`caster`) |
| `cleric` | segundo lanzador + boundary armor/support |

### Especies (4)
| ID estable |
|---|
| `human` |
| `dwarf` |
| `elf` |
| `halfling` |

### Trasfondos (4)
| ID estable |
|---|
| `acolyte` |
| `criminal` |
| `sage` |
| `soldier` |

## Frontera R4 (lo que H2 NO incluye)

- 18 habilidades / motor de competencias (R4-01); R3 solo representa selecciones como datos.
- Salvaciones por atributo con resolución (R4-02).
- Equipo rico: daño, tipo, alcance, CA derivada de armadura (R4-04).
- Oro/comercio/capacidad (R4-05).
- Hechizos / 12–20 conjuros / huecos / cantrips (H3, R4-07). R3 solo representa
  **identidad de clase lanzadora**; ningún runtime de hechizos.
- Curva XP / rasgos / subida (H4, R4-08/09).
- Multiclase, subclases.

## Licencia — condiciones de cierre R3-01

R3-01 no se cierra hasta que el repo documente:

1. **source** (Wizards/D&D Beyond, SRD 5.2.1),
2. **version** (`5.2.1`),
3. **license** (CC-BY-4.0),
4. **attribution** (texto de atribución CC-BY-4.0).

Artefactos de prueba:
- `compendio/LICENSE` (texto CC-BY-4.0),
- `compendio/ATTRIBUTION.md`,
- `compendio/srd_5.2.1/README.md`,
- metadata `fuente` embebida en el catálogo (`sistema`, `licencia`, `atribucion`, `idioma`).

## Deuda de `compendio/`

RECON: `compendio/` vacío, sin `compendio/LICENSE`. Este plan lo resuelve **antes/junto**
a R3-01 (Wave 0 + Wave 2). No se introduce el PDF completo: solo metadata de fuente +
hechos estructurados dentro del alcance H2.
