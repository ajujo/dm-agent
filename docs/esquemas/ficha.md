# Esquema: `Ficha`

> Módulo: `dm_agent.esquemas.ficha` · Fase: F3.1 · R3 (W3) · `version_schema = 1`

## Propósito

Representar el estado mecánico mínimo de un personaje jugador: identidad,
nivel/clase/raza, atributos, puntos de golpe, CA, competencia, XP, condiciones e
inventario simple. Es el modelo de datos sobre el que operarán las tools de
ficha y HP/XP en fases posteriores (F3.3+).

## Modelos

### `Atributos`
Las seis características. Cada una **entre 1 y 30**.

| Campo | Tipo | Validación |
|---|---|---|
| `fuerza` | int | 1–30 |
| `destreza` | int | 1–30 |
| `constitucion` | int | 1–30 |
| `inteligencia` | int | 1–30 |
| `sabiduria` | int | 1–30 |
| `carisma` | int | 1–30 |

### `ObjetoInventario`
Entrada de inventario simple.

| Campo | Tipo | Validación |
|---|---|---|
| `id` | str | no vacío |
| `nombre` | str | no vacío |
| `cantidad` | int | ≥ 1 |
| `descripcion` | str \| None | opcional |
| `equipado` | bool | por defecto `false` |

### `ProcedenciaValor`

| Campo | Tipo | Validación |
|---|---|---|
| `fuente` | str | no vacío |
| `metodo` | str | no vacío |

### `ProcedenciaMecanica`
Trazabilidad de los valores iniciales de creación (R3-A6, F-10). Sin `componentes`
(no hay DSL de fórmulas): solo el origen y el método.

| Campo | Tipo | Validación |
|---|---|---|
| `fuente` | str | no vacío |
| `hp_max` | `ProcedenciaValor` | — |
| `ca` | `ProcedenciaValor` | — |
| `bonificador_competencia` | `ProcedenciaValor` | — |

### `Ficha`

| Campo | Tipo | Validación |
|---|---|---|
| `id` | str | no vacío |
| `nombre` | str | no vacío |
| `clase` | str | no vacío |
| `nivel` | int | 1–20 |
| `raza` | str | no vacío |
| `trasfondo` | str | por defecto `""` |
| `atributos` | `Atributos` | — |
| `hp_max` | int | > 0 |
| `hp_actual` | int | 0 ≤ hp_actual ≤ hp_max |
| `ca` | int | > 0 |
| `bonificador_competencia` | int | ≥ 1 (explícito, **no** se calcula) |
| `xp` | int | ≥ 0 (por defecto 0) |
| `condiciones` | list[str] | por defecto `[]` |
| `inventario` | list[`ObjetoInventario`] | por defecto `[]` |
| `notas` | str | por defecto `""` |
| `salvaciones_muerte_exitos` | int | ≥ 0 (por defecto 0) |
| `salvaciones_muerte_fallos` | int | ≥ 0 (por defecto 0) |
| `estabilizado` | bool | por defecto `false` |
| `version_schema` | int | `1` (R3 **no** hace bump) |
| `clase_id` | str \| None | opcional (R3-A1); canónico junto a `clase` |
| `especie_id` | str \| None | opcional (R3-A1); canónico junto a `raza` |
| `trasfondo_id` | str \| None | opcional (R3-A1); canónico junto a `trasfondo` |
| `historia` | str | por defecto `""` (R3; el `.md` de W8 lo renderiza) |
| `procedencia` | `ProcedenciaMecanica` \| None | opcional (R3-A6) |

Se prohíben campos extra (`extra="forbid"`). En particular, `Ficha` **no** declara
`competencias` (R3-A3 = A; el dato y su mecánica son de R4-01). Un `competencias`
inerte es rechazado por el modelo (guarda G14/B-1).

**Identidad canónica (R3-A1 = A).** Para fichas R3, `clase_id`/`especie_id`/
`trasfondo_id` son la autoridad y `clase`/`raza`/`trasfondo` son proyección derivada
del catálogo; los writers (`ficha.guardar`, `ficha.actualizar`, `personaje.crear`)
comparten una única validación ID↔display. Un mismatch falla. Una ficha **legacy**
sin IDs sigue siendo válida con display libre; R3 no infiere IDs por *string
matching* ni migra automáticamente (Tyr no se migra).

## Ejemplo JSON

```json
{
  "id": "pj-1",
  "nombre": "Aelar",
  "clase": "Pícaro",
  "nivel": 3,
  "raza": "Elfo",
  "trasfondo": "Criminal",
  "atributos": {"fuerza": 10, "destreza": 16, "constitucion": 12,
                "inteligencia": 8, "sabiduria": 13, "carisma": 11},
  "hp_max": 24,
  "hp_actual": 24,
  "ca": 15,
  "bonificador_competencia": 2,
  "xp": 900,
  "condiciones": [],
  "inventario": [{"id": "obj-1", "nombre": "Daga", "cantidad": 2,
                  "descripcion": null, "equipado": true}],
  "notas": "",
  "salvaciones_muerte_exitos": 0,
  "salvaciones_muerte_fallos": 0,
  "estabilizado": false,
  "version_schema": 1,
  "clase_id": "rogue",
  "especie_id": "elf",
  "trasfondo_id": "criminal",
  "historia": "",
  "procedencia": null
}
```

## Qué NO cubre todavía

- No calcula nada automáticamente en runtime genérico (ni el bonificador de
  competencia ni modificadores de atributo); R3 solo aplica la aritmética SRD
  mínima de creación y registra `procedencia`.
- No hay conjuros, espacios de conjuro, rasgos, dotes, multiclase ni progresión.
- No hay `competencias` (R4-01) ni motor de 18 habilidades.
- El inventario es plano: sin peso, valor, slots ni mecánica de equipo (R4-04).
- R4 recalcula la mecánica; R3 solo documenta los valores iniciales respaldados
  por fuente.
