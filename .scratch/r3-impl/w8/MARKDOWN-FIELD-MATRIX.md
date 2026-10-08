# MARKDOWN-FIELD-MATRIX-W8 — campo `Ficha` → proyección

Renderer puro `render_ficha_markdown(ficha)`. Todos los valores se **leen** de la `Ficha`;
ninguno se recalcula.

| Campo `Ficha` | Sección Markdown | Forma |
|---|---|---|
| `id` | Identidad | `- **ID**: `code span`` |
| `nombre` | Identidad | `- **Nombre**: <escapado>` |
| `nivel` | Identidad | `- **Nivel**: <int>` |
| `clase` (+ `clase_id`) | Identidad | `Guerrero` (legacy) / `Guerrero (`fighter`)` |
| `raza` (+ `especie_id`) | Identidad | `Humano` / `Humano (`human`)` |
| `trasfondo` (+ `trasfondo_id`) | Identidad | `Soldado` / `Soldado (`soldier`)`; vacío ⇒ `—` |
| `atributos.fuerza…carisma` | Atributos | tabla `| Atributo | Valor |` (orden fijo Fue/Des/Con/Int/Sab/Car) |
| `hp_actual`, `hp_max` | Estado | `- **HP**: <actual> / <max>` |
| `ca` | Estado | `- **CA**: <int>` |
| `bonificador_competencia` | Estado | `- **Bonificador de competencia**: +<int>` |
| `inventario[].nombre/cantidad/equipado` | Equipo | `- <nombre> ×<n>[ (equipado)]`; vacío ⇒ `- Sin equipo.` |
| `historia` | Trasfondo | bloque literal; vacío ⇒ `Sin historia registrada.` |

## Campos deliberadamente NO renderizados (no requeridos por W8 / sin autoridad R3)

| Campo | Motivo |
|---|---|
| `procedencia` | No requerido; no se inventa sección de depuración |
| `xp`, `condiciones`, `salvaciones_muerte_*`, `estabilizado`, `notas` | Fuera de la superficie W8 (IDs/atributos/HP/CA/equipo/historia) |
| `version_schema` | Metadato de esquema |
| `clase_id`/`especie_id`/`trasfondo_id` en legacy | Ausentes ⇒ no se infiere |
| competencias / hechizos / daño / peso / oro / progresión | **No existen** en `Ficha` v1 (R4) |

## Escapado / determinismo

- Texto inline: backslash y `*`, `_`, `` ` ``, `[`, `]`, `#`, `|` escapados; saltos de línea ⇒
  `<br>`. IDs/`*_id` en *code span* (backticks neutralizados).
- Historia: bloque literal (se conserva el texto; el render no lo reescribe).
- Sin reloj, `uuid`, locale ni orden de filesystem: mismo `Ficha` ⇒ mismos bytes.
