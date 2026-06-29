# Herramientas de exploración

## F5.9.1 — `exploracion_resolver_accion`

Resuelve acciones de exploración fuera de combate de forma determinista.

**Acciones soportadas:** `escuchar`, `buscar_rastros`, `inspeccionar_zona`, `buscar_salida`, `investigar_objeto`, `moverse`, `explorar_direccion`.

**Parámetros:**
- `campaña_id` (obligatorio)
- `personaje_id` (obligatorio)
- `accion` (obligatorio)
- `enfoque` (opcional)
- `dificultad` (opcional)

**No cambia HP, no consume inventario, no inicia combate automáticamente.**

---

## F5.9.2 — `exploracion_tirada_habilidad`

Resuelve tiradas simples de habilidad para exploración: d20 + modificador de característica + bonificador de competencia (si aplica) vs DC.

**Habilidades soportadas:**

| Habilidad | Atributo |
|---|---|
| percepcion | sabiduria |
| investigacion | inteligencia |
| supervivencia | sabiduria |
| sigilo | destreza |
| acrobacias | destreza |
| atletismo | fuerza |

**Aliases:** percepción→percepcion, investigación→investigacion, investigar→investigacion, acrobacia→acrobacias.

**Dificultad:**

| Nivel | DC |
|---|---|
| facil | 10 |
| normal | 15 |
| dificil | 20 |
| muy_dificil | 25 |

**Parámetros:**
- `campaña_id` (obligatorio)
- `personaje_id` (obligatorio)
- `habilidad` (obligatorio)
- `accion` (obligatorio)
- `dificultad` (opcional, default: "normal")
- `ventaja` (opcional, default: false)
- `desventaja` (opcional, default: false)
- `semilla` (opcional, para reproducibilidad)

**Resultado:** `exito_critico` (nat 20), `exito` (total >= DC), `fallo` (total < DC), `fallo_critico` (nat 1).

**No cambia HP, no consume inventario, no inicia combate automáticamente.**

**Ventaja y desventaja se cancelan mutuamente.**
