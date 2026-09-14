# Esquema: `Campaña`

> Módulo: `dm_agent.esquemas.campaña` · Fase: R1.1 · `version_schema = 1`

## Propósito

La Campaña es el **contenedor** de toda la experiencia (`ARQUITECTURA.md` §5,
`GLOSARIO.md`). Hasta R1-01 el nombre era solo un prefijo de ruta: una campaña
nacía por efecto colateral de un `mkdir` lateral
(`GestorEstado.crear_campaña_si_no_existe`) y no había ningún dato que dijera qué
era esa carpeta.

`Campaña` cierra ese hueco y solo ese: **identidad + versionado**. No es un
registro de metadatos al margen del conmutador, sino el primer estado autoritativo
que se escribe por la vía única (`GestorTransiciones.guardar_campaña`) y que
declara su versión de formato.

## Campos

| Campo | Tipo | Validación |
|---|---|---|
| `id` | str | no vacío (`CadenaNoVacia`) |
| `nombre` | str | no vacío (`CadenaNoVacia`) |
| `creado_en` | str ISO-8601 UTC | por defecto `_ahora_utc()` |
| `version_schema` | int | **`== 1`**; cualquier otro valor aborta |

Se prohíben campos extra (`extra="forbid"`).

### Por qué **solo cuatro campos**

Desviación declarada de `PLAN_FASES.md` (línea R1.1, que lista personaje, mundo,
aventura activa, entidades, frentes y progreso). Cada dato omitido tiene ya dueño,
o no existe todavía:

| dato | dueño real | por qué no va en `Campaña` |
|---|---|---|
| personaje activo | `EstadoPartida.personaje_activo_id` | duplicaría el dato |
| ficha, HP, XP, nivel, inventario | `fichas/<pid>.json` | el contenedor no embebe contenido |
| PNJ, lugares, pistas, objetivos, frentes | `entidades/*.json` | ídem |
| escena, fase, turno, sesión | `estado_partida.json` | esquema y escritor ya existen |
| combate y combate activo | `combates/*.json` + `combates/activo.json` | ídem |
| memoria reciente, bitácora, biblia | `narrativa/*` (F4) y R8 | fases posteriores |
| **aventura activa** | **sin dueño todavía** | R1-02 introduce `Aventura`; hoy sería un puntero sin validador |
| qué campaña se juega | `config/proyecto.json` → selector R1-04 | R1-01 no toca el selector |
| tono / mundo / nivel de juego | `config/proyecto.json` (`tono_por_defecto`) | hoy sería un campo muerto |
| checkpoint | **no existe todavía** | R1-05 |

Un campo sin escritor y sin lector **es** la creación parcial que este ticket
combate (`AGENTS.md §15`), escrita desde dentro del contenedor.

## Versionado: el gate vive en el modelo

`Campaña` es el **primer esquema del repo que valida su `version_schema`**. Los
demás aceptan cualquier entero, así que un fichero escrito por una versión futura
se reinterpretaba como v1 y se corrompía en silencio.

El validator rechaza **cualquier** valor ≠ 1, no solo `> 1`: no sabemos interpretar
un 2, así que un 2 en disco es una anomalía que debe abortar, no material para
reinterpretar. Un `0` o un negativo denuncian un escritor roto, no una versión
antigua soportada. El mensaje lleva siempre la palabra **"migración"**:

```text
`meta.json` declara version_schema=2 y este programa solo entiende la 1; se
requiere una migración antes de leer la campaña 'campaña-x'
```

Por vivir en el modelo, el gate lo aplican a la vez quien lee
(`GestorEstado.cargar_campaña`) y quien escribe (el round-trip de
`GestorTransiciones._validar` sobre el texto). Una comprobación puesta solo en la
lectura dejaría escribir ficheros que nadie puede leer.

## Qué significa "migración" en R1-01

R1-01 **no migra desde nada**: no hay formato previo de campaña, R1-01 lo
introduce. Su entrega de "migración" es el *gate* que se niega a leer lo que no
entiende, más esta política de versiones documentada.

Las cuatro campañas reales de `storage/` no tienen `meta.json`. Son **campañas
heredadas**, y su estado es deliberado y fijado por un test (C-13):

- `existe_campaña() → True` (la puerta de escritura sigue abierta: I-5),
- `cargar_campaña() → ErrorEstadoNoEncontrado` nombrando "migración" (nunca
  "corrupta": no está corrupta, está sin registrar),
- `ruta_meta().exists() is False`.

Registrarlas es **R1-06**, con su backup previo (`AGENTS.md §16`). R1-01 nunca
escribe las cuatro campañas reales, y por eso el gatillo de backup no dispara.

## Ejemplo JSON

```json
{
  "id": "campaña-auros",
  "nombre": "Los Aurós del Sur",
  "creado_en": "2026-09-12T14:03:11.482731+00:00",
  "version_schema": 1
}
```

## Quién lo escribe y quién lo lee

| operación | símbolo | nota |
|---|---|---|
| serializar | `estado.gestor.texto_meta_persistido(campaña)` | **único** serializador; vive junto al dueño del fichero |
| ruta | `GestorEstado.ruta_meta(campaña_id)` | |
| escribir (escenario) | `GestorEstado.escribir_meta_por_texto(campaña_id, texto)` | atómico + snapshot pre-sobrescritura; **sin** evento |
| leer | `GestorEstado.cargar_campaña(campaña_id)` | estricta; 5 estados de error |
| **mutar (producción)** | `GestorTransiciones.guardar_campaña(campaña, eventos)` | **única vía productiva**: exige ≥ 1 evento |

`escribir_meta_por_texto` no escribe la campaña en el sentido de juego: es el
escalón sin auditoría que monta escenario, espejo de `escribir_ficha_por_texto`.
Quien registra una campaña es `guardar_campaña`, y lo hace con su hecho
(`campaña_creada`) en el mismo lote.

El otro escalón que podría parecer una vía —`GestorTransiciones.guardar_estado`, el que
escribe un estado **sin** abrir pendiente ni admitir eventos— está cerrado para el
contenedor, y no por un `if`: el token `ESCRITOR_CAMPAÑA` no forma parte de
`ESCRITORES_ESTADO`, la tabla de rutas que resuelve el par
`_ruta_del_escritor`/`_escribir_por_texto`, así que ese escalón sencillamente no sabe
qué fichero es `meta.json`. Que las cosas se hayan ordenado así es un hallazgo del
review: las dos versiones anteriores sí sabían resolverlo y lo rechazaban aparte, y una
de las dos registraba campañas con cero eventos con `pytest` verde. ADR-0008 D-5.

## Qué NO cubre todavía

- No modela el mundo, la aventura activa ni el progreso: R1-02/R1-03.
- No decide qué campaña se juega: R1-04.
- No hay checkpoint: R1-05.
- No migra las campañas heredadas: R1-06.
- Ninguna tool lo alcanza en R1-01 (no hay tools `campaña.*`). El contenedor
  existe, está versionado y ninguna vía lateral puede escribirlo; el acceso llega
  con el selector.
