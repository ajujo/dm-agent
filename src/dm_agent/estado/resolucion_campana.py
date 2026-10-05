"""R1-04 §5.2, §5.3, §6.1, §6.2 — resolución de la campaña activa por precedencia (W3).

La campaña activa se decide con una precedencia **estricta**:

    --campaña (explícita)  >  selección persistida  >  ERROR

**Regla de oro (D-5, §5.3): nunca fallback silencioso.** Una fuente de mayor precedencia que
**existe** pero es **inválida** produce un error temprano y accionable; **jamás** cae a una
fuente inferior. Solo la **ausencia** de la fuente superior habilita la inferior — no su
invalidez. Las combinaciones que esto prohíbe son: explícita inválida → persistida y
persistida inválida → ninguna otra fuente.

**R1-06 W6 (retirada de FB-2).** El paso legacy `campaña_activa` (`config/proyecto.json`) se
**retira** de esta resolución: sin `--campaña` ni selección persistida el resultado es
`(None, "ninguna")`, que el borde de arranque convierte en error accionable. `campaña_activa`
queda sólo como **evidencia de migración** (dato observado por W1 en `DiagnosticoStorage`),
nunca como autoridad de runtime. La vía `legacy` desaparece del vocabulario de `via`.

**El resolver es puro.** No imprime (§5.2.1), no escribe ningún fichero, no emite eventos, no
crea `seleccion_campana.json` (§6.1), no repara `meta.json` (R1-05) y no toca
`config/proyecto.json`. La persistencia de una `--campaña` válida es **W4** (§5.4.1), no este
módulo: adelantarla aquí rompería la frontera de waves (D-12).

**El resultado es etiquetado (§6.1, F1/F2 de la ronda 10).** `ResultadoResolucion` lleva
`(campaña_id, via)` y no un `str | None`: el borde de arranque (W4) necesita saber **por qué
vía** se resolvió. El `None` del paso 3 (ausencia total) **lo convierte en error el llamador**
(§5.2.1 / D-6), no el resolver: aquí se devuelve el valor, allí se decide el mensaje.

**Ubicación (A-2, §8.3).** Módulo de la capa `estado/`, junto al artefacto. **No** se exporta
en `esquemas/__init__.py` ni en `estado/__init__.py`, **no** es una tool y **no** entra en
`ALLOWLIST_PRIMITIVOS`: el contrato es fijo pero la superficie no debe ser pública por
accidente.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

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
#: lo consume tal cual. R1-06 W6 retiró la vía `"legacy"` (`campaña_activa`); un valor nuevo
#: aquí sería una tercera fuente sin contrato. Se declara como alias para fijar el tipo.
ViaResolucion = Literal["explicita", "persistida", "ninguna"]


@dataclass(frozen=True)
class ResultadoResolucion:
    """Resultado **etiquetado** de la resolución (§6.1).

    Attributes:
        campaña_id: Id resuelto, o `None` cuando no había ninguna fuente (vía `"ninguna"`).
        via: Por qué vía se resolvió (`explicita`/`persistida`/`ninguna`).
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


def resolver_campaña(
    gestor: GestorEstado,
    raiz_storage: Path,
    *,
    campaña_explicita: str | None,
) -> ResultadoResolucion:
    """Resuelve la campaña activa por precedencia (§5.2), sin fallback silencioso.

    Algoritmo (los pasos son excluyentes y el primero que **existe** decide):

    1. **Explícita** (`--campaña`): si se pidió, `validar_registrada` decide. Inválida ⇒
       `ErrorResolucionCampaña`. No se consulta ninguna otra fuente (se retorna antes).
    2. **Persistida**: `cargar_seleccion_de_campaña` (**una sola lectura**). Ausente ⇒ paso 3.
       Ilegible/inválida ⇒ `ErrorSeleccionInvalida`, **sin** fallback. Válida ⇒
       `validar_registrada` sobre su `campaña_id`; inválida ⇒ error, **sin** fallback.
    3. **Sin fuente**: `(None, "ninguna")` — que el llamador convierte en error accionable
       (D-6, §5.2.1 / R1-06 W6). **No** existe paso legacy: `campaña_activa` ya no es autoridad.

    Args:
        gestor: Dueño del directorio de campañas (para `validar_registrada`).
        raiz_storage: Directorio `storage/` donde vive `seleccion_campana.json`.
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

    # Paso 3 — sin fuente. R1-06 W6: NO hay fallback a `campaña_activa`. El llamador convierte
    # este `None` en un error accionable (D-6).
    return ResultadoResolucion(None, "ninguna")
