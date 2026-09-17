"""Dueño único del artefacto de selección de campaña (`storage/seleccion_campana.json`).

R1-04 introduce el **selector persistente de campaña**: la campaña elegida sobrevive
entre arranques sin depender de `--campaña` ni del fallback legacy `campaña_activa`. El
estado elegido vive en un artefacto de **proyecto** (no de campaña), y este módulo es su
dueño único: define el lector, el escritor y los dos errores de la capa.

Decisiones que este módulo materializa (SPEC §4.3, §4.6):

- **Escritura sin evento (D-2).** La selección no es un hecho de la partida: es estado
  **local de proyecto**. No hay sumidero de evento de proyecto, y emitir un evento de
  campaña sería declarar un hecho que no ocurrió en la ficción. Por eso el escritor
  **no** emite `Evento`; su reconocimiento en las auditorías no lo da el log, sino la
  guarda **G-S** (`tests/test_auditoria_rutas_mutacion.py`), que protege el contrato
  completo del artefacto.
- **El escritor NO se llama `*_por_texto` (D-3).** El vocabulario `*_por_texto` nombra
  escritores de **estado autoritativo de una campaña** (`fichas/*.json`,
  `estado_partida.json`, `meta.json`…). La selección no es estado de campaña, así que
  `guardar_seleccion_de_campaña` no pertenece a ese vocabulario ni a
  `ESCRITORES_ESTADO_DE_CAMPAÑA`. No es una forma elegida para esquivar una guarda: es la
  forma que dice lo que el escritor es, y por eso A-8 exige que G-S lo proteja por su
  cuenta en vez de dejar que la forma lo cubra.
- **Escritura atómica.** El escritor pasa por `estado/io._escribir_json_atomico` (tmp +
  fsync + replace): un artefacto truncado por una muerte entre el truncado y el contenido
  sería un fallo silencioso de arranque. Es la razón por la que este módulo entra en
  `ALLOWLIST_PRIMITIVOS` (exención de fichero entero, SPEC §4.3/F5), y por la que G-S
  cubre el hueco que esa exención abre.

Dos familias de error (D-10), y **no** se mezclan:

- `ErrorSeleccionInvalida` — el artefacto está ilegible o no cumple el esquema
  (familia (a)). Es el error de **este** módulo.
- `ErrorResolucionCampaña` — el arranque no puede usar la campaña que la precedencia
  seleccionó (familia (b)). Se **define** aquí porque es error de esta capa; lo usan el
  resolver (W3) y la CLI (W4).
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError
from pydantic_core import ErrorDetails

from dm_agent.esquemas.seleccion_campana import CampañaSeleccionada, texto_seleccion_persistido
from dm_agent.estado.gestor import ErrorEstado
from dm_agent.estado.io import _escribir_json_atomico

#: Nombre exacto del artefacto dentro de `storage/`. ASCII a propósito (decisión A-1):
#: `8b8a060` renombró `esquemas/campaña.py → campana.py` porque en macOS el FS expone la ñ
#: en NFD y el módulo dejaba de importarse. El artefacto no se importa, pero se unifica a
#: ASCII por coherencia y para no reintroducir el nombre prohibido. **El literal vive una
#: sola vez aquí**: G-S deriva la ruta de este valor, y un literal disperso crearía una
#: segunda fuente de verdad de dónde vive la selección.
RUTA_SELECCION = "seleccion_campana.json"


class ErrorSeleccionInvalida(ErrorEstado):
    """El artefacto de selección en disco no es legible o no cumple el esquema (familia (a)).

    Una sola clase para los cuatro estados no-`None` de la lectura (JSON ilegible, esquema
    incorrecto, versión no entendida, `campaña_id` inválido): las tres acciones que piden
    son la misma («el artefacto está roto: bórralo o reescríbelo»), así que tres clases
    serían tres nombres para una decisión. Se distinguen por **mensaje**, que es lo que un
    humano lee.

    Deriva de `ErrorEstado` (SPEC §4.6/D-10): es error de estado en disco y vive en la capa
    `estado/`. **No** deriva de `ErrorLLM`, así que el `except ErrorLLM` histórico de la CLI
    no lo atraparía: la CLI lo captura explícitamente.
    """


class ErrorResolucionCampaña(ErrorEstado):
    """El arranque no puede usar la campaña que la precedencia seleccionó (familia (b)).

    Cubre los tres fallos de resolución (campaña explícita/persistida/legacy no registrada
    o corrupta), el caso «ninguna fuente» (D-6), el fallo de escritura del artefacto (D-11)
    y el desajuste sesión↔campaña (§5.6.1/A-4).

    Se define **en esta capa** —no en la del resolver— porque es un error de resolución de
    estado y sus dos consumidores (resolver, CLI) lo importan de aquí. Deriva de
    `ErrorEstado` por coherencia de capa: sin ello la CLI tendría que capturar `Exception`
    para no mostrar una traza, que es exactamente lo que F2 prohíbe.
    """


def ruta_seleccion(raiz_storage: Path) -> Path:
    """Ruta física del artefacto de selección bajo `raiz_storage`.

    Único punto donde se construye la ruta a partir de `RUTA_SELECCION`: quien lee y quien
    escribe la derivan de aquí, de modo que no hay dos expresiones de la misma ruta que
    puedan divergir. G-S la usa como la ruta del artefacto al derivar el camino de
    escritura.

    Args:
        raiz_storage: Directorio de `storage/` del proyecto.

    Returns:
        `raiz_storage / "seleccion_campana.json"`.
    """
    return raiz_storage / RUTA_SELECCION


#: Tipos de fallo de pydantic que SPEC §4.6 agrupa bajo «schema/version incorrecta»
#: (`version_schema ≠ 1`, **campo de más o de menos**). Su mensaje tiene que nombrar
#: «migración». El de `campaña_id` inválido va aparte (fila propia, «nombre simple») y el
#: de `CadenaNoVacia` también («no puede estar vacío»): agruparlos bajo «migración»
#: borraría la acción que su mensaje tiene que comunicar.
_TIPOS_FALLO_DE_ESQUEMA = {
    "missing",
    "extra_forbidden",
}


def _es_fallo_de_esquema(error: ErrorDetails) -> bool:
    """¿Este error de validación pertenece a la fila «schema/version incorrecta» de §4.6?

    Un campo ausente (`missing`) o de más (`extra_forbidden`) sí, y un `value_error` sobre el
    campo `version_schema` también (su validador lo emite con `loc == ("version_schema",)`).
    Los fallos de **forma del dato** —`campaña_id` no simple, o vacío— llegan como
    `value_error` con `loc == ("campaña_id",)` y **no** entran: tienen su fila propia y su
    propio mensaje. Discriminar por el **campo** (no por el tipo ni por el texto) es lo que
    hace que un `campaña_id` inválido no reciba «migración» y que un fallo de versión sí,
    sin que ninguno borre al otro cuando convivan en la misma carga.

    Corrección de la revisión adversarial de W1: el gate de versión pasó de
    `model_validator(mode="after")` a `field_validator("version_schema")` (ver el docstring
    del validador en `esquemas/seleccion_campana.py`), precisamente para que su error se
    emita aunque otro campo falle. Ese cambio movió su `loc` de `()` a
    `("version_schema",)`, y este predicado es el que se ajusta a la nueva forma.
    """
    return error["type"] in _TIPOS_FALLO_DE_ESQUEMA or (
        error["type"] == "value_error" and error.get("loc") == ("version_schema",)
    )


def _texto_seleccion_validado(crudo: object, ruta: Path) -> CampañaSeleccionada:
    """Convierte lo que hay en disco en `CampañaSeleccionada` traduciendo el fallo al error del dueño.

    Reutiliza el gate del esquema (`CampañaSeleccionada.model_validate`) y **no** añade una
    comprobación de versión propia: si este módulo comparara `version_schema` por su cuenta
    habría dos políticas de versión para el mismo fichero, y la del modelo seguiría siendo
    la que nadie consulta. El `try` no revalida nada: solo **renombra** el `ValidationError`
    al error de estado que espera quien llama, conservando el motivo («migración»,
    «nombre simple»), que es la acción que el mensaje tiene que comunicar. Misma doctrina
    que `_texto_meta_validado` en `estado/gestor.py`.

    SPEC §4.6 exige que la fila «schema/version incorrecta» —definida como
    `version_schema ≠ 1`, **campo de más o de menos**— nombre «migración». El validador de
    versión del modelo ya lo hace por su cuenta, pero un **campo de más o de menos** no lo
    hace: pydantic responde `missing`/`extra_forbidden` y el mensaje no nombra la acción.
    Aquí se completa ese caso con una coletilla fija que nombra «migración», y se detecta
    **por tipo de error**, no por el texto global: una carga con un campo de más **y** un
    `campaña_id` inválido tiene a la vez un fallo de esquema y uno de forma del dato, y el
    primero merece su acción igual. No se añade «migración» a los fallos de **forma del
    dato** puros («nombre simple», vacío), que tienen su propia fila y su propio mensaje.

    Args:
        crudo: Contenido ya parseado como JSON.
        ruta: Ruta del artefacto, para nombrarla en el mensaje.

    Returns:
        El modelo validado.

    Raises:
        ErrorSeleccionInvalida: El contenido no cumple el esquema del artefacto.
    """
    try:
        return CampañaSeleccionada.model_validate(crudo)
    except ValidationError as e:
        detalle = str(e)
        # El fallo de esquema se detecta **por error y no por el texto global**: una carga
        # puede traer a la vez un campo de más y un `campaña_id` inválido, y la coletilla de
        # «migración» corresponde al primero aunque el segundo aporte su propio motivo. Mirar
        # el texto global (como hacía la primera versión) suprimía «migración» en ese caso
        # mixto, que es un fallo de esquema igual. Se conserva SIEMPRE el motivo original.
        hay_fallo_de_esquema = any(_es_fallo_de_esquema(error) for error in e.errors())
        if hay_fallo_de_esquema and "migración" not in detalle:
            detalle = (
                f"{detalle}; el artefacto es de un esquema o versión que este programa no "
                "entiende: se requiere una migración antes de poder usarlo"
            )
        raise ErrorSeleccionInvalida(f"selección inválida en {ruta}: {detalle}") from e


def cargar_seleccion_de_campaña(raiz_storage: Path) -> CampañaSeleccionada | None:
    """Lee el artefacto de selección de `raiz_storage`.

    Los estados de lectura son cuatro y solo uno no es error:

    * **ausente** — no existe el fichero ⇒ `None`. Es el primer arranque, un estado
      **legítimo**, no una anomalía: el resolver decide después por precedencia. Confundir
      «no hay selección» con «la selección está rota» obligaría a inventar un artefacto
      vacío en el primer arranque.
    * **JSON ilegible** — existe y no parsea ⇒ `ErrorSeleccionInvalida` nombrando la ruta.
    * **esquema/versión incorrecta** — no cumple el esquema o `version_schema ≠ 1` ⇒
      `ErrorSeleccionInvalida` (el mensaje del esquema nombra «migración»).
    * **`campaña_id` inválido** — no es un nombre simple ⇒ `ErrorSeleccionInvalida` (el
      mensaje del esquema nombra «nombre simple»).

    Args:
        raiz_storage: Directorio de `storage/` del proyecto.

    Returns:
        El modelo leído, o `None` si el artefacto no existe.

    Raises:
        ErrorSeleccionInvalida: El artefacto existe pero no se puede usar.
    """
    ruta = ruta_seleccion(raiz_storage)
    if not ruta.exists():
        return None
    try:
        crudo = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ErrorSeleccionInvalida(
            f"la selección de campaña en {ruta} no es JSON legible: {e}"
        ) from e
    return _texto_seleccion_validado(crudo, ruta)


def guardar_seleccion_de_campaña(raiz_storage: Path, seleccion: CampañaSeleccionada) -> Path:
    """Persiste `seleccion` en el artefacto y devuelve la ruta escrita.

    El escritor es el **único** punto que escribe el artefacto (G-S lo protege): la
    validación y la persistencia tienen que usar los **mismos bytes**, así que se serializa
    una vez con `texto_seleccion_persistido` (el serializador del dueño del formato) y se
    hace un round-trip de validación **antes** de tocar el disco. Validar por una vía y
    escribir por otra dejaría en disco algo que nadie validó.

    La escritura es **atómica** (`estado/io._escribir_json_atomico`: tmp + fsync + replace),
    y **sobrescribe** si el artefacto ya existía: la selección es mutable a propósito
    (`--campaña` la reescribe con cada elección, §5.4.1). Un artefacto a medias por una
    muerte entre el truncado y el contenido sería un fallo silencioso de arranque.

    No emite `Evento` (D-2): la selección es estado de proyecto, no un hecho de la partida.

    Args:
        raiz_storage: Directorio de `storage/` del proyecto.
        seleccion: Modelo ya construido que se va a persistir.

    Returns:
        La ruta del artefacto escrito.

    Raises:
        ErrorSeleccionInvalida: Si el modelo no sobrevive al round-trip de validación.
    """
    texto = texto_seleccion_persistido(seleccion)
    # Round-trip **antes** de escribir: lo que se valida y lo que se persiste son los mismos
    # bytes. Reutiliza el gate del esquema para no tener una segunda política de validación.
    _texto_seleccion_validado(json.loads(texto), ruta_seleccion(raiz_storage))
    ruta = ruta_seleccion(raiz_storage)
    _escribir_json_atomico(ruta, texto)
    return ruta
