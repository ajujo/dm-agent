# GestorEstado (F3.2, ampliado en R1.1)

> La campaña dejó de ser solo un prefijo de ruta en R1-01: `meta.json` es ahora un
> estado autoritativo con esquema propio (`esquemas/campaña.py`). Este documento
> describe el gestor; el esquema y su política de versiones viven en
> [`../esquemas/campaña.md`](../esquemas/campaña.md).

> Módulo: `dm_agent.estado.gestor` · Fase: F3.2

Persistencia JSON de los esquemas de F3.1 (`Ficha`, `EstadoPartida`) con
escritura atómica y snapshots opcionales. **No** hay todavía tools de
ficha/HP/XP, combate, inventario rico, mundo, misiones, RAG ni memoria
narrativa: esto es solo la capa de guardado/carga.

## Estructura de carpetas

La raíz se toma de `config/proyecto.json → rutas.storage` (por defecto
`./storage`). Por campaña:

```text
<storage>/
└── campañas/
    └── <campaña_id>/
        ├── estado_partida.json
        ├── fichas/
        │   └── <personaje_id>.json
        └── snapshots/            (solo si snapshots=True)
            ├── estado_partida_<ts>.json
            └── ficha_<personaje_id>_<ts>.json
```

## Formato JSON

Cada fichero es el `model_dump_json(indent=2)` del esquema correspondiente, con
`version_schema`. Ver `docs/esquemas/ficha.md` y `docs/esquemas/estado_partida.md`.

## Escritura segura (atómica)

Para no dejar JSON corrupto si el proceso se interrumpe:

1. se serializa el modelo y se verifica que es JSON válido;
2. se escribe en un fichero temporal `*.tmp` en el **mismo** directorio (con
   `flush` + `fsync`);
3. se hace `os.replace(tmp, destino)` (renombrado atómico en el mismo sistema de
   ficheros).

Si algo falla antes del `replace`, el temporal se borra y el destino anterior
queda intacto.

## Snapshots

El gestor se construye con `GestorEstado(raiz, snapshots=False)`. Si
`snapshots=True`:

- antes de **sobrescribir** `estado_partida.json` o una ficha existente, se copia
  el fichero **anterior** a `snapshots/` con un timestamp UTC seguro para nombre
  de fichero (`%Y%m%dT%H%M%S_%fZ`);
- si no existía fichero previo, **no** se crea snapshot.

## Errores

```text
ErrorEstado              (base)
├── ErrorEstadoNoEncontrado   el fichero/campaña/ficha no existe
└── ErrorEstadoInvalido       JSON inválido o que no cumple el esquema
```

## API

```python
GestorEstado(raiz_storage, snapshots=False)
  .ruta_campaña(campaña_id) -> Path
  .existe_campaña(campaña_id) -> bool
  .crear_campaña_si_no_existe(campaña_id) -> Path
  .guardar_ficha(campaña_id, ficha) -> Path
  .cargar_ficha(campaña_id, personaje_id) -> Ficha
  .listar_fichas(campaña_id) -> list[str]
  .guardar_estado_partida(estado) -> Path        # usa estado.campaña_id
  .cargar_estado_partida(campaña_id) -> EstadoPartida
  # R1-01: el contenedor de campaña
  .ruta_meta(campaña_id) -> Path                 # campañas/<id>/meta.json
  .escribir_meta_por_texto(campaña_id, texto) -> Path   # escalón SIN evento
  .cargar_campaña(campaña_id) -> Campaña         # estricta, 5 estados de error
```

Y dos símbolos de módulo, aparte de los métodos:

```python
estado.gestor.texto_meta_persistido(campaña) -> str   # serializador ÚNICO de meta.json
```

Vive junto al dueño del fichero, no en el conmutador, para que la huella del
pendiente, lo que valida `_validar` y lo que queda en disco sean los mismos bytes.

### Quién puede escribir cada fichero

| fichero | dueño | escalón sin evento | vía productiva |
|---|---|---|---|
| `fichas/<pid>.json` | este gestor | `escribir_ficha_por_texto` | `GestorTransiciones.guardar_estado` |
| `estado_partida.json` | este gestor | `escribir_estado_partida_por_texto` | `GestorTransiciones.guardar_estado` |
| `meta.json` | este gestor | `escribir_meta_por_texto` | `GestorTransiciones.guardar_campaña` |
| `entidades/*.json` | `GestorEntidadesNarrativas` | `escribir_lista_en` | `GestorTransiciones.guardar_entidad` |
| `combates/<cid>.json` | `GestorCombateNarrativo` | `guardar_por_texto` | `GestorTransiciones.guardar_combate` |

El patrón es el mismo en las cinco filas: el **dueño** del fichero es quien lo
escribe en disco, y el conmutador es quien le pide que lo escriba **junto con sus
hechos**. Ningún otro módulo puede llamar a un escritor ajeno; la guarda G-L de
`tests/test_auditoria_rutas_mutacion.py` lo verifica sobre todo `src/dm_agent`, con
`AUTORIZADOS_A_ESCRIBIR = {estado/gestor.py, estado/transicion.py}` como únicos
permitidos y G-L2 impidiendo que un permitidor se mude a `herramientas/`.

`escribir_meta_por_texto` **no** registra una campaña: monta escenario. Registrar
exige ≥ 1 evento (`campaña_creada`) y lo hace
`GestorTransiciones.guardar_campaña`, el único escalón que atiende el token
`ESCRITOR_CAMPAÑA`.

El escalón que escribe un estado **sin** abrir pendiente ni admitir eventos
(`GestorTransiciones.guardar_estado`) no puede escribir el contenedor, y no por un
rechazo explícito: en `estado/transicion.py` hay una sola tupla de escritores del par,
`ESCRITORES_ESTADO = ("fichas", "estado_partida")`, y el token del contenedor no está
en ella, así que `_ruta_del_escritor` no sabe resolver `meta.json`. R1-01 tuvo antes
dos tuplas (`ESCRITORES_ESTADO` con `meta`, `ESCRITORES_DE_ESCALON` sin él) y un
guardián que llamaba a la corta; el review ejecutó el árbol resultante y registró una
campaña con **cero** eventos. El detalle está en ADR-0008 D-5, con su negro.

## Campañas heredadas

Un directorio de campaña sin `meta.json` **existe** (`existe_campaña() is True`,
que sigue siendo la puerta de validación de escritura) pero **no se puede cargar**:
`cargar_campaña` lanza `ErrorEstadoNoEncontrado` nombrando la **migración**
pendiente, nunca "corrupta". No está corrupto: está sin registrar. Las cuatro
campañas reales de `storage/` están hoy en ese estado a propósito; registrarlas es
R1-06 con backup previo (`AGENTS.md §16`).

## Limitaciones

- Solo persiste `Ficha`, `EstadoPartida`, `Campaña` y `Aventura`. No hay inventario
  complejo, mundo, misiones, RAG ni memoria narrativa. La **biblioteca** de aventuras
  (tools) existe desde R1-03 (`aventura.*`, vía única por conmutador sin camino directo,
  ADR-0009 D-9); lo que sigue sin existir es el selector persistente de campaña (R1-04).
- No hay todavía tools que el LLM pueda invocar para leer/escribir estado (F3.3+).
- No hay bloqueo de concurrencia (un único proceso de juego por campaña).
- El `Evento` auditable y su log JSONL llegan en F3.5.
- Nada del contenedor es alcanzable desde una tool: no hay tools `campaña.*` en
  R1-01. Lo que el ticket afirma es que el contenedor **existe, está versionado, se
  escribe por la vía única y ninguna vía lateral puede escribirlo**. Lo que llega en
  R1-04 es el acceso.
