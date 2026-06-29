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

---

## F5.9.2a — Disciplina narrativa tras tiradas de exploración

Mejora narrativa de F5.9.2 sin cambiar la mecánica de tiradas.

### Regla de transición

Cuando una tirada de exploración tiene éxito, el DM narra solo el resultado inmediato de la acción declarada. No avanza automáticamente al personaje a una nueva zona.

- "Fuerzo la puerta" → la puerta cede, pero el personaje no cruza automáticamente.
- "Subo la escalera" → se narra el progreso, pero no se salta a una nueva sala.
- "Me acerco al túnel en silencio" → se narra la aproximación, no el cruce del túnel.

**Éxito no implica decisión adicional del jugador.** Después del resultado, se ofrecen 2-4 opciones de continuación.

### Plantillas específicas por habilidad

Cada habilidad tiene textos narrativos que reflejan su naturaleza:

| Habilidad | Temática |
|---|---|
| atletismo | Esfuerzo físico, empuje, trepar, levantar, forzar, resistir |
| sigilo | Silencio, respiración contenida, evitar piedras sueltas, controlar el peso |
| acrobacias | Equilibrio, apoyo, coordinación, movimiento preciso |
| percepcion | Escuchar, mirar, captar detalles sensoriales |
| investigacion | Examinar, deducir, comparar marcas, revisar mecanismos |
| supervivencia | Rastros, terreno, humedad, olores, señales naturales |

### Selección contextual refinada

Frases como "busco una salida del sótano", "por dónde puedo salir" o "encuentro alguna salida" exponen preferentemente `exploracion_resolver_accion` y no todo el catálogo de tools.

---

## F5.9.2b — Evitar daño narrativo implícito en fallos de exploración

Los fallos y fallos críticos de `exploracion_tirada_habilidad` no causan daño mecánico ni heridas narrativas por sí solos.

### Regla de no daño automático

Una tirada fallida puede narrar ruido, pérdida de posición, tropiezos aparatosos, bloqueo, exposición, pérdida de tiempo o complicaciones futuras, pero nunca dice que el personaje sufre daño, queda herido o siente dolor.

Si una consecuencia debe causar daño real, primero debe usarse `hp_xp_aplicar_dano`.

### Plantillas de fallo seguras

Las plantillas de fallo y fallo crítico han sido revisadas para eliminar lenguaje que implique daño:

- **Atletismo:** "pierde el apoyo y cae de rodillas con estruendo, delatando su posición"
- **Sigilo:** "pisa algo que cruja con fuerza, delatando su posición por completo"
- **Acrobacias:** "calcula mal el apoyo y debe retroceder, perdiendo la oportunidad de avanzar"
- **Percepción:** "se distrae con un sonido falso y pierde por completo la noción del entorno"
- **Investigación:** "interpreta mal las señales y llega a una conclusión completamente errónea"
- **Supervivencia:** "interpreta mal las señales del terreno y se dirige en la dirección equivocada"

### Selección contextual adicional

Frases como "me acerco en silencio al túnel", "me acerco sigilosamente", "me aproximo en silencio" y "voy en silencio hacia" exponen preferentemente `exploracion_tirada_habilidad`.
