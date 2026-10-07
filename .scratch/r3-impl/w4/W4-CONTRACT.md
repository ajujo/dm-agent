# W4-CONTRACT — R3 Wave 4: servicio puro de creación y valores iniciales

- **Wave:** W4 del plan R3 (Task 6 + Task 7). **Ticket:** R3-02.
- **Base/worktree:** `17fe15b339d3ed1b345cebb57740dedff7cb55f0` · `~/Lab/Workspace/dm-agent-r3-w4` · rama `r3-w4`.
- **Autoridad:** plan R3 §Wave 4 (Task 6/7), §«Tabla de valores iniciales (R3-A6)», §«Algoritmo de `personaje_id` (F-7)»; `H2-FROZEN.md`; `W2 SOURCE-MAP`/W2 Sol LOW L-1; W3 canonical identity contract; `BUG-BOUNDARY-R3-R4.md` (B-1); `VERIFICACION-SOL-PLAN-R3-CLOSURE.md` (F-7/F-8, R3-A6).
- **Modo:** implementación W4. **Sin commit, sin staging.**

## 1. Propósito

Servicio de dominio **puro** que, a partir de `EleccionesPersonaje` y el catálogo H2
congelado, produce un borrador, valida selecciones, calcula los valores iniciales
respaldados por fuente y construye una `Ficha` candidata **en memoria**. No es una tool,
no persiste, no emite eventos, no toca `M` y no introduce mecánica de R4.

## 2. Ficheros

**Producto (creados):**

- `src/dm_agent/esquemas/personaje.py` — `EleccionesPersonaje` (forma de entrada) y
  `BorradorPersonaje` (`elecciones`, `faltantes`, `valido`).
- `src/dm_agent/personaje/creacion.py` — servicio: `construir_borrador`,
  `validar_elecciones`, `calcular_valores_iniciales`, `construir_ficha`,
  `resolver_personaje_id`, `ValoresIniciales`, `ErrorCreacion`.

**Producto (modificados):**

- `src/dm_agent/personaje/identidad.py` — `generar_personaje_id`, `validar_personaje_id`,
  `NombreNoDerivable`, `PersonajeIdInvalido` (F-7). Reutiliza el validador compartido W3.
- `src/dm_agent/esquemas/__init__.py` — reexporta `EleccionesPersonaje`/`BorradorPersonaje`.

**Tests:** `tests/test_personaje_creacion.py` (nuevo; 38 tests).

`compendio/` (H2) sin cambios. Sin dependencia de R2. Sin tools ni writers.

## 3. API de creación

### `EleccionesPersonaje`

`campaña_id`, `personaje_id: str | None = None`, `nombre`, `clase_id`, `especie_id`,
`trasfondo_id`, `nivel=1`, `atributos: Atributos | None`, `equipo_inicial:
list[ItemEquipoInicial] | None`, `historia=""`. `extra="forbid"`. Los IDs y
`atributos`/`equipo_inicial` son opcionales para representar un borrador parcial; el flujo
rápido los completa desde el catálogo.

### `construir_borrador(elecciones, catalogo) -> BorradorPersonaje`

- `faltantes = validar_elecciones(...)`; `valido = not faltantes`.
- Si es válido, rellena `atributos` con `paquete_creacion.sugerencia_atributos` y
  `equipo_inicial` con el paquete determinista de la clase **si no venían dados** (flujo
  rápido). Si vienen, se respetan (flujo completo editable). No muta la entrada.

### `validar_elecciones(elecciones, catalogo) -> list[str]`

Errores deterministas y ordenados: selección ausente/desconocida de
`clase_id`/`especie_id`/`trasfondo_id`, `nivel != 1` (R3 solo crea nivel 1) y `objeto_id`
de equipo que no pertenece al paquete de la clase.

### `calcular_valores_iniciales(clase, atributos, *, fuente) -> ValoresIniciales`

`hp_max = dado_golpe + mod(constitucion)`; `ca = ca_base_equipo + contribución de Destreza
+ escudo`; `bonificador_competencia = 2`. `fuente` = `Catalogo.fuente.sistema`
(`"srd_5.2.1"`). Devuelve `ProcedenciaMecanica` con una `ProcedenciaValor` por valor.

### `construir_ficha(elecciones, catalogo) -> Ficha`

Valida, resuelve clase/especie/trasfondo del catálogo, proyecta el display, calcula los
valores con procedencia, arma el inventario y verifica la identidad con
`validar_identidad_canonica` (W3). Si algo falla, lanza `ErrorCreacion(errores)`. No
persiste.

### `resolver_personaje_id(elecciones) -> str`

Candidato **no persistente** (F-7): `personaje_id` explícito validado, o slug derivado del
nombre. **No** comprueba colisión ni reserva: pertenece al ciclo efectivo W6.

## 4. Fórmulas y procedencia (R3-A6)

| Valor | Fórmula R3 | `metodo` registrado |
|---|---|---|
| `hp_max` | `dado_golpe(clase) + mod(constitucion)` | `dado_golpe + mod(constitucion)` |
| `hp_actual` | `= hp_max` | (cubierto por `hp_max`) |
| `ca` | `ca_base_equipo + contribución_Destreza + escudo` | `ca_base_equipo + min(mod(destreza), tope_destreza) + escudo` (o variante pesada) |
| `bonificador_competencia` | `2` (nivel 1) | `nivel 1 = 2` |

- `mod(x) = (x - 10) // 2`, semántica SRD. Se implementa local en `creacion.py` porque el
  único helper existente (`exploracion._calcular_modificador`) es privado de una tool y no
  es autoridad compartida; acoplar el dominio de personaje a `herramientas/` iría contra
  la arquitectura. Es aritmética mínima de creación, no un motor de reglas.
- `fuente` (top-level y por valor) = `"srd_5.2.1"`. Sin `componentes`/AST/DSL (F-10).

### Cierre de la LOW R3-W2 (armadura pesada)

En la codificación de W2, `tope_destreza == 0` = «armadura pesada, sin Destreza».
`_contribucion_destreza(mod, 0)` devuelve **0** para mod positivo, cero y **negativo**.

- Cota de malla (fighter, base 16, tope 0): Des 8 (mod −1) → **CA 16** (no 15); Des 20
  (mod +5) → **16**.
- Resto de topes: `min(mod, tope)` recorta solo el lado positivo y conserva el negativo.
  - Medio (cleric, base 13, tope 2, escudo 2): Des 8 (mod −1) → **14**; Des 20 (mod +5) →
    `13 + 2 + 2 = 17`.
  - Sin tope (tope 10; rogue/wizard): Des 8 (mod −1) → rogue **10**, wizard **9**.
- No se introduce ningún motor de tipos de armadura: es la interpretación de creación de
  los valores congelados de `PaqueteCreacion` (R4-04 generaliza).

## 5. Equipo inicial

- **Política F1 (paquete exacto):** el inventario y la CA salen **siempre** del paquete
  determinista de la clase W2 (`ItemEquipoInicial` → `ObjetoInventario` con
  `id`/`nombre`/`cantidad`/`equipado`). Si el llamador aporta `equipo_inicial` explícito,
  debe coincidir **exactamente** con ese paquete (ids, nombre, cantidad y `equipado`, sin
  orden significativo); un subconjunto, un item ajeno, un duplicado o cualquier alteración
  de cantidad/equipado falla determinísticamente. No se acepta ni se ignora una diferencia
  en silencio. No hay override de subconjunto. Ver `CORRECCION-W4-F1.md`.
- No hay moneda ni mecánica de daño/economía. No hay motor de equipo/armadura (R4-04
  generaliza).

## 6. Identidad canónica

`construir_ficha` fija `clase_id`/`especie_id`/`trasfondo_id` y deriva
`clase`/`raza`/`trasfondo` del catálogo, y valida con `validar_identidad_canonica` (W3).
Sin mapas hardcodeados. No migra legacy: Tyr queda intacto.

## 7. Ciclo de `personaje_id`

W4 solo produce el **candidato** (`generar_personaje_id`/`validar_personaje_id`). La
colisión (`personaje_id_ocupado`), la reserva y la publicación pertenecen a W6; W4 no las
implementa.

## 8. Non-goals / frontera

No tools read-only (W5), no `personaje.crear` (W6), no selección activa (W7), no Markdown
(W8). Ausentes: `competencias` (R4-01), hechizos (R4/H3), daño, economía, progresión,
motor de equipo/reglas. H2 intacto 4+4+4. H-COMPENDIO diferido.
