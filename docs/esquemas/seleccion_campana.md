# Esquema: `CampañaSeleccionada`

> Módulo: `dm_agent.esquemas.seleccion_campana` · Fase: R1.4 · `version_schema = 1`
> Artefacto: `storage/seleccion_campana.json` · Dueño: `dm_agent.estado.seleccion`

## Propósito

`CampañaSeleccionada` es el **puntero versionado a la campaña elegida**. R1-04 introduce
el selector persistente de campaña: hasta este ticket, qué campaña se juega se leía de
`config/proyecto.json → campaña_activa` —un fichero **versionado**, con el valor
`"campana_demo"` cableado— sin comprobar que la campaña existiera como campaña
**registrada**. Este esquema fija el formato del artefacto donde vive esa elección, para
que sobreviva entre arranques sin depender de `--campaña` ni del fallback legacy.

No es una **campaña**: no lleva `meta.json`, no es directorio y **nunca** entra en la
enumeración de campañas (`GestorEstado.listar_campañas` globa directorios, y el artefacto
vive en la **raíz** de `storage/`, fuera de `campañas/`). Tampoco es estado de campaña:
es estado local de **proyecto**, y por eso su escritura **no** emite evento (el único
sumidero de eventos del repo es `campañas/<id>/eventos.jsonl`, un hecho de campaña; «qué
campaña está seleccionada» no lo es). La consecuencia declarada de escribir sin evento es
que el artefacto queda reconocido por una guarda **explícita** —G-S, en
`tests/test_auditoria_rutas_mutacion.py`— y no por el log.

No reusa `Campaña` (`dm_agent.esquemas.campana`): compartir esquema obligaría al contenedor
de la partida a cargar campos que no le pertenecen, y el puntero y el contenedor son dos
datos distintos. La decisión **D-1** cierra que el artefacto vive en la raíz de `storage/`
y no dentro de `campañas/`, para que ningún enumerador futuro tenga que acordarse de
excluirlo.

## Campos

| Campo | Tipo | Validación |
|---|---|---|
| `version_schema` | int | **`== 1`**; cualquier otro valor aborta nombrando «migración», hacia arriba y hacia abajo |
| `campaña_id` | `CadenaNoVacia` | no vacío + `_validar_campaña_id`: **nombre simple** de directorio (sin separadores, distinto de `.`/`..`); replica el criterio de `Campaña._validar_id` |

Se prohíben campos extra (`extra="forbid"`).

```json
{
  "version_schema": 1,
  "campaña_id": "campana_demo"
}
```

### Por qué **solo dos campos**

| dato | por qué no va aquí |
|---|---|
| `actualizado_en` | **decisión D-4 explícita.** No hay requisito real que lo necesite; un timestamp no sustituye un log y no se amplía el contrato «por si acaso» (`AGENTS.md §15`: nada de campos sin escritor y lector identificables hoy). La historia de la selección son los propios arranques, no un campo |
| la campaña como objeto embebido | el puntero apunta a `campañas/<id>/`; duplicar `Campaña` aquí crearía una segunda copia del contenedor que podría divergir de su `meta.json` |

El **campo** JSON sigue siendo `campaña_id` (con tilde) aunque el **nombre del fichero
Python y del artefacto** sean ASCII (`seleccion_campana.py` / `seleccion_campana.json`).
La razón del ASCII está en `8b8a060`, que renombró `esquemas/campaña.py → campana.py`
porque en macOS el FS expone la ñ en NFD y el módulo dejaba de importarse; el artefacto no
se importa, pero se unifica a ASCII por coherencia (decisión de autor A-1).

## Versionado: el gate vive en el modelo, no en el lector

`CampañaSeleccionada` valida su `version_schema` **en el modelo**
(`_validar_version`). El validator rechaza **cualquier** valor ≠ 1, no solo `> 1`: no
sabemos interpretar un 2, así que un 2 en disco es una anomalía que debe abortar, no
material para reinterpretar como v1. Un `0` o un negativo denuncian un escritor roto: no
hay formato previo del que migrar, R1-04 introduce el formato.

El gate es un `field_validator("version_schema")` y **no** un `model_validator(mode="after")`.
La diferencia es observable y está cubierta por test
(`tests/test_seleccion_esquema.py::test_la_version_aborta_aunque_otro_campo_tambien_sea_invalido`):
pydantic **no ejecuta** el `model_validator` si un validador de **campo** ya falló, así que
un payload con `version_schema=2` **y** un `campaña_id` inválido perdía el mensaje de
«migración» —justo la acción que la tabla de §4.6 de la SPEC exige para la fila
«schema/version incorrecta»—. Un `field_validator` corre con los demás validadores de campo
y su error **convive** con el del id. Es una corrección de la revisión adversarial de W1: no
cambia la decisión de producto ni la forma del schema (mismos dos campos, misma versión 1),
solo hace real la garantía que la SPEC ya exigía. `Campaña` (`esquemas/campana.py`) conserva
su `model_validator` y su comportamiento latente: queda fuera del alcance de R1-04.

```text
`seleccion_campana.json` declara version_schema=2 y este programa solo entiende la 1;
se requiere una migración antes de leer la selección
```

«Ausente» es una salida distinta y silenciosa: `cargar_seleccion_de_campaña` devuelve `None`
sin fichero, mientras que lo ilegible es `ErrorSeleccionInvalida`.

## Serializador

| operación | símbolo | nota |
|---|---|---|
| serializar | `texto_seleccion_persistido(seleccion)` | **único** serializador (`model_dump_json(indent=2)`); vive junto al dueño del formato, como `texto_meta_persistido`. Quien valida y quien escribe usan **estos mismos bytes** |
| ruta | `estado.seleccion.ruta_seleccion(raiz_storage)` | `<raiz_storage>/seleccion_campana.json`, derivada de `RUTA_SELECCION` (literal único) |
| escribir | `estado.seleccion.guardar_seleccion_de_campaña(raiz, seleccion)` | atómico (`estado/io._escribir_json_atomico`: tmp + fsync + replace); **sobrescribe** (la selección es mutable a propósito); valida con round-trip **antes** de tocar el disco; **sin** evento (D-2) |
| leer | `estado.seleccion.cargar_seleccion_de_campaña(raiz)` | dos salidas: modelo o `None` si ausente; `ErrorSeleccionInvalida` si existe y no se puede usar |

## Lectura con dos salidas

| estado en disco | resultado de `cargar_seleccion_de_campaña` |
|---|---|
| ausente | `None` (silencioso: es el primer arranque, un estado legítimo) |
| JSON ilegible | **`ErrorSeleccionInvalida`** nombrando la ruta |
| esquema/versión incorrecta | **`ErrorSeleccionInvalida`** (el mensaje nombra «migración») |
| `campaña_id` inválido | **`ErrorSeleccionInvalida`** (el mensaje nombra «nombre simple») |

Los tres casos no-`None` comparten **una sola clase** y se distinguen por **mensaje**:
pedirían tres acciones distintas que en realidad son la misma («el artefacto está roto:
bórralo o reescríbelo»). `ErrorSeleccionInvalida` deriva de `ErrorEstado`; la CLI la captura
explícitamente (§5.4.3) porque `ErrorEstado` **no** deriva de `ErrorLLM`.

Los cuatro estados de **lectura** del artefacto son una familia distinta de los cuatro
estados de **resolución** de campaña (registrada / ausente / legacy / corrupta), que produce
`validar_registrada` y comparten `ErrorResolucionCampaña` (decisión D-10, dos clases y no
cuatro).

## Quién lo escribe y quién lo lee

| operación | símbolo | nota |
|---|---|---|
| resolver la campaña activa | `estado.resolucion_campana.resolver_campaña(...)` | lee el artefacto por el lector del dueño (**una sola lectura**); devuelve un resultado **etiquetado** `(campaña_id, via)`. **No** escribe, **no** imprime |
| enumerar (interno) | `GestorEstado.listar_campañas` / `campañas_ilegibles` | solo directorios bajo `campañas/`; el artefacto de la raíz **nunca** aparece. Contratos **distintos**: `listar_campañas() -> list[str]` (ids registrados) y `campañas_ilegibles() -> list[Path]` (rutas de `meta.json` corruptos); orden estable y read-only. **Superficie productiva/API de R1-04**: ambos contratos están implementados y cubiertos por `tests/test_campanas_enumeracion.py` (T-RES-1/T-RES-2). **No** tienen todavía consumidor interactivo: el mensaje de error del resolver cumple la cláusula **normativa** (SPEC §5.5) sin listar el conjunto disponible, y **no** se añade un caller artificial. Su consumo/UX queda **diferido a R9** (selector runtime) |
| **persistir (producción)** | `nucleo/bucle.SesionInteractiva.__init__` | solo cuando la vía resuelta es **explícita** (`--campaña`), tras resolver con éxito. Si la escritura falla, el arranque **falla** (D-11): no se arranca una sesión que no pudo dejar constancia de la selección |

`guardar_seleccion_de_campaña` es el **único** escritor del artefacto y su módulo
(`estado/seleccion.py`) es el único que entra en `ALLOWLIST_PRIMITIVOS`; la guarda **G-S**
protege el contrato completo (único escritor, ruta exacta, escritura atómica, ausencia de
otros escritores, y que el nombre no esté en ninguna tabla de estado de campaña).

## Qué NO cubre

- **Registrar campañas heredadas.** Una campaña sin `meta.json` es **legacy**: R1-04 la
  informa, no la registra (R1-06). `--campaña` la **rechaza** hasta que R1-06 la registre.
- **Reparar una `meta.json` ilegible.** R1-04 la detecta como «corrupta» y nombra la
  reparación pendiente; repararla es R1-05.
- **Cambiar de campaña en caliente.** Una `SesionInteractiva` resuelve su campaña **una
  sola vez**, al construir, y permanece estable; la UX de selección runtime es R9.
- **Retirar el fallback `campaña_activa`.** R1-04 lo degrada a fallback **legacy de
  transición** acotado, con aviso por stderr; su retirada es R1-06 o un follow-up de R1.
