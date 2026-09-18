"""R1-04 §5.2, §5.3, §6.1, §6.2 — resolución de la campaña activa por precedencia (W3).

La campaña activa se decide con una precedencia **estricta**:

    --campaña (explícita)  >  selección persistida  >  campaña_activa legacy

**Regla de oro (D-5, §5.3): nunca fallback silencioso.** Una fuente de mayor precedencia que
**existe** pero es **inválida** produce un error temprano y accionable; **jamás** cae a una
fuente inferior. Solo la **ausencia** de la fuente superior habilita la inferior — no su
invalidez. Las tres combinaciones que esto prohíbe son: explícita inválida → persistida,
explícita inválida → legacy y persistida inválida → legacy.

**El resolver es puro.** No imprime (§5.2.1), no escribe ningún fichero, no emite eventos, no
crea `seleccion_campana.json` (§6.1), no repara `meta.json` (R1-05) y no toca
`config/proyecto.json`. La persistencia de una `--campaña` válida es **W4** (§5.4.1), no este
módulo: adelantarla aquí rompería la frontera de waves (D-12).

**El resultado es etiquetado (§6.1, F1/F2 de la ronda 10).** `ResultadoResolucion` lleva
`(campaña_id, via)` y no un `str | None`: el borde de arranque (W4) necesita saber **por qué
vía** se resolvió para emitir el aviso legacy **sin releer** la selección ni adivinar. El
`None` del paso 3 (ausencia total) **lo convierte en error el llamador** (§5.2.1 / D-6), no el
resolver: aquí se devuelve el valor, allí se decide el mensaje.

**Ubicación (A-2, §8.3).** Módulo de la capa `estado/`, junto al artefacto. **No** se exporta
en `esquemas/__init__.py` ni en `estado/__init__.py`, **no** es una tool y **no** entra en
`ALLOWLIST_PRIMITIVOS`: el contrato es fijo pero la superficie no debe ser pública por
accidente.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from dm_agent.estado.gestor import (
    ErrorEstadoInvalido,
    ErrorEstadoNoEncontrado,
    GestorEstado,
)
from dm_agent.estado.seleccion import (
    ErrorResolucionCampaña,
    cargar_seleccion_de_campaña,
)

#: Vía por la que se resolvió la campaña (§6.1). Vocabulario **cerrado**: el borde de arranque
#: lo consume tal cual para decidir el aviso legacy, así que un valor nuevo aquí sería una
#: tercera vía sin contrato. Se declara como alias para que el tipo del campo lo fije.
ViaResolucion = Literal["explicita", "persistida", "legacy", "ninguna"]


@dataclass(frozen=True)
class ResultadoResolucion:
    """Resultado **etiquetado** de la resolución (§6.1).

    Attributes:
        campaña_id: Id resuelto, o `None` cuando no había ninguna fuente (vía `"ninguna"`).
        via: Por qué vía se resolvió. El borde de arranque lo usa para saber si se tomó el
            paso 3 (aviso legacy) **sin releer** la selección.
    """

    campaña_id: str | None
    via: ViaResolucion


def validar_registrada(gestor: GestorEstado, campaña_id: str) -> str:
    """Comprueba que la campaña elegida está **registrada** y devuelve su id (§5.3).

    Es el **único** punto que decide el estado de la campaña elegida, y **reutiliza**
    `cargar_campaña` para no duplicar su política (dos criterios de «qué es una campaña» serían
    dos autoridades). Traduce cada estado a la acción que le corresponde:

    * **ausente** (no existe el directorio) → «campaña no encontrada».
    * **legacy** (existe sin `meta.json`) → «no registrada; se requiere migración (R1-06)».
    * **corrupta** (`meta.json` ilegible) → «`meta.json` ilegible; reparación pendiente (R1-05)».
    * **registrada** → el propio id.

    La distinción ausente/legacy es **obligatoria** y por eso se consulta `existe_campaña`
    **antes** de `cargar_campaña`: este último levanta `ErrorEstadoNoEncontrado` para los dos
    casos y su mensaje afirma «existe como directorio» incluso cuando el directorio no existe.
    Sin la consulta previa, «no encontrada» mentiría sobre una campaña legacy real.

    Args:
        gestor: Dueño del directorio de campañas.
        campaña_id: Id de la campaña a validar.

    Returns:
        El mismo `campaña_id` si la campaña está registrada.

    Raises:
        ErrorResolucionCampaña: Si la campaña está ausente, es legacy o está corrupta.
    """
    if not gestor.existe_campaña(campaña_id):
        raise ErrorResolucionCampaña(
            f"campaña no encontrada: no existe el directorio de la campaña {campaña_id!r}"
        )
    try:
        gestor.cargar_campaña(campaña_id)
    except ErrorEstadoNoEncontrado as e:
        # El directorio existe (lo comprobó `existe_campaña`) y `cargar_campaña` no encontró
        # `meta.json`: es una campaña legacy, no una corrupción. Se reusa el texto del árbol
        # (migración R1-06) para que el mensaje sea el mismo en toda la base.
        raise ErrorResolucionCampaña(
            f"la campaña {campaña_id!r} no está registrada: se requiere migración (R1-06) "
            f"antes de poder usarla ({e})"
        ) from e
    except (ErrorEstadoInvalido, OSError) as e:
        # `meta.json` presente pero ilegible: JSON/esquema/versión/id (`ErrorEstadoInvalido`) o
        # un fallo de E/S que impide leerlo (`OSError`, p. ej. `PermissionError`). SPEC §5.1
        # clasifica los dos como **corrupta** («meta.json que no se puede leer»), y §5.3 exige
        # que el error nombre `meta.json` y la reparación pendiente (R1-05). El `OSError` no se
        # traduce en `cargar_campaña` (su `_leer_json` solo cubre JSON/Unicode), así que se
        # traduce aquí, en la capa que decide la acción; dejarlo escapar daría una traza cruda
        # en vez de un mensaje accionable.
        raise ErrorResolucionCampaña(
            f"la campaña {campaña_id!r} tiene un meta.json ilegible: reparación pendiente "
            f"(R1-05) antes de poder usarla ({e})"
        ) from e
    return campaña_id


def campaña_activa_legacy(gestor: GestorEstado, campaña_id: object) -> str:
    """Vía **legacy/deprecada** del paso 3: devuelve el id sin exigir registro (§6.1).

    No es una validación laxa por descuido: es la **excepción transitoria** de §6.1. Hoy
    `bucle.py:258` no comprueba `meta.json` y `storage/` está todo legacy, así que exigir
    registro aquí rompería el arranque real. Esta función **solo** devuelve el id —no registra
    la campaña, no escribe `meta.json`, no crea `seleccion_campana.json`, no la promueve a
    persistida— y es deliberadamente **el único sitio** que tolera una campaña no registrada.

    La tolerancia es a la **falta de registro**, no a un valor que no es un id: `campaña_activa`
    viene de un `proyecto.json` que `validar_proyecto` **no** valida (`config/validacion.py`),
    así que un `null` o un número llegarían aquí. Un valor así no es «una campaña heredada»; es
    una configuración rota, y el `str | None` que declara `ResultadoResolucion` lo prohíbe. Se
    levanta `ErrorResolucionCampaña` para no devolver un `campaña_id` que no es un id.

    El nombre y este comentario la marcan como **legacy** a propósito: su retirada (§6.4) debe
    ser un `grep campaña_activa_legacy`, no una arqueología. `gestor` se recibe para mantener la
    firma simétrica con `validar_registrada` y para que el día que la tolerancia se retire haya
    donde comprobarla, aunque hoy no se use.

    La tolerancia es a la **falta de registro**, no a la forma del id. Un id que no es un
    **nombre simple** (`"../evil"`, `"/abs"`, `"a/b"`, `"."`, `".."`) se rechaza con el mismo
    criterio que `Campaña._validar_id` y `CampañaSeleccionada.campaña_id`: el id se resuelve a
    `campañas/<id>/` en los consumidores (W4+), así que un valor con separadores escapa del
    contenedor. R1-04 replica la **regla** (no importa el validador, para no acoplar capas),
    igual que hace el resto de la base.

    Límite declarado (revisión adversarial de W3): la regla replica **exactamente** la de los
    otros dos validadores, y por eso hereda su mismo hueco — un nombre con un byte NUL embebido
    (`"a\\x00b"`) pasa el predicado de `Path(...).parts` en los tres. No se cierra aquí a
    propósito: cerrarlo solo en este sitio dejaría tres criterios distintos para «qué es un id»,
    y cerrarlo en los tres excede W3 (tocaría `Campaña` v1, congelado por C-2, y el esquema de
    W0/W1). Es un hueco **preexistente y compartido**, no introducido por R1-04; queda registrado
    para que su arreglo sea una decisión consciente y no un efecto colateral.

    Args:
        gestor: Dueño del directorio de campañas (no se consulta en la vía tolerante).
        campaña_id: Valor de `campaña_activa`; debe ser un id (nombre simple de directorio).

    Returns:
        El mismo `campaña_id`, exista o no `meta.json`.

    Raises:
        ErrorResolucionCampaña: Si el valor no es una cadena o no es un nombre simple.
    """
    del gestor  # vía tolerante: no toca el disco, solo conserva el id de la configuración
    if not isinstance(campaña_id, str) or not campaña_id.strip():
        raise ErrorResolucionCampaña(
            f"`campaña_activa` de proyecto.json debe ser un id de campaña (cadena no vacía) y "
            f"viene {campaña_id!r}: corrige la configuración heredada o usa `--campaña <id>`"
        )
    partes = Path(campaña_id).parts
    if len(partes) != 1 or partes[0] != campaña_id or partes[0] in {".", ".."}:
        raise ErrorResolucionCampaña(
            f"`campaña_activa` de proyecto.json debe ser un nombre simple de campaña (sin "
            f"separadores de ruta y distinto de '.' y '..') y viene {campaña_id!r}; el id es el "
            "nombre del directorio de la campaña"
        )
    return campaña_id


def resolver_campaña(
    gestor: GestorEstado,
    raiz_storage: Path,
    proyecto: dict[str, Any],
    *,
    campaña_explicita: str | None,
) -> ResultadoResolucion:
    """Resuelve la campaña activa por precedencia (§5.2), sin fallback silencioso.

    Algoritmo (los tres pasos son excluyentes y el primero que **existe** decide):

    1. **Explícita** (`--campaña`): si se pidió, `validar_registrada` decide. Inválida ⇒
       `ErrorResolucionCampaña`. No se consulta ninguna otra fuente (se retorna antes).
    2. **Persistida**: `cargar_seleccion_de_campaña` (**una sola lectura**). Ausente ⇒ paso 3.
       Ilegible/inválida ⇒ `ErrorSeleccionInvalida`, **sin** fallback. Válida ⇒
       `validar_registrada` sobre su `campaña_id`; inválida ⇒ error, **sin** fallback.
    3. **Legacy**: `campaña_activa` del `proyecto`. Si existe la clave ⇒ vía `legacy` tolerante
       (`campaña_activa_legacy`). Si no ⇒ `(None, "ninguna")` — que el llamador convierte en
       error accionable (D-6, §5.2.1).

    Args:
        gestor: Dueño del directorio de campañas (para `validar_registrada`).
        raiz_storage: Directorio `storage/` donde vive `seleccion_campana.json`.
        proyecto: El `dict` de `config/proyecto.json`; de él se lee `campaña_activa`.
        campaña_explicita: Id pedido por `--campaña`, o `None`.

    Returns:
        El resultado etiquetado. Nunca `None`: la ausencia total es `(None, "ninguna")`.

    Raises:
        ErrorResolucionCampaña: Campaña explícita o persistida no registrada/corrupta.
        ErrorSeleccionInvalida: El artefacto de selección existe pero no se puede usar.
    """
    # Paso 1 — explícita. Se retorna antes de leer la selección: una persistida rota no
    # puede estorbar a una explícita válida (y una explícita inválida no cae a la persistida).
    if campaña_explicita is not None:
        return ResultadoResolucion(validar_registrada(gestor, campaña_explicita), "explicita")

    # Paso 2 — persistida. UNA sola lectura (§4.6): el artefacto es la única fuente.
    seleccion = cargar_seleccion_de_campaña(raiz_storage)
    if seleccion is not None:
        return ResultadoResolucion(validar_registrada(gestor, seleccion.campaña_id), "persistida")

    # Paso 3 — legacy. Tolerante a no registrada (excepción transitoria de §6.1). La
    # presencia se decide por **pertenencia de clave**, no por `.get(...) is not None`: una
    # clave presente con `null` (o con un valor que no es un id) no es «sin legacy» — es un
    # `proyecto.json` malformado, y tratarlo como ausencia reintroduciría por la puerta de
    # atrás el «no hay nada» silencioso que D-6 prohíbe. Además `campaña_id` está declarado
    # `str | None`, así que devolver un `int` rompería el contrato del resultado.
    if "campaña_activa" in proyecto:
        return ResultadoResolucion(
            campaña_activa_legacy(gestor, proyecto["campaña_activa"]), "legacy"
        )

    # Sin explícita, sin persistida, sin legacy: None ⇒ el llamador lo convierte en error (D-6).
    return ResultadoResolucion(None, "ninguna")
