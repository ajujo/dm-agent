"""Clasificadores semánticos por clase de efecto (W3, NK5/NK5.1).

W2b responde **qué existe físicamente**; este módulo responde **qué significa ese
observable para un efecto**. Es la primera capa que emite la clasificación
semántica del protocolo:

```
APPLIED | NOT_APPLIED | UNDECIDABLE   (+ INTEGRITY_ERROR donde el kernel lo define)
```

Reglas de seguridad (kernel):

- `APPLIED` sólo si se demuestran **TODAS** las condiciones normativas;
- `NOT_APPLIED` sólo si se demuestran **TODAS** las condiciones de no aplicación;
- cualquier estado compatible con más de una interpretación, o evidencia corrupta o
  incompleta ⇒ `UNDECIDABLE` (fail-closed). **Nunca** se prefiere `APPLIED` por
  heurística ni `NOT_APPLIED` por ausencia parcial que el kernel no permita.

Todo aquí es **puro**: consume observables ya obtenidos (bytes, longitudes,
resultados de validación estricta de W2b) y devuelve un veredicto. Ninguna función
abre, escribe o repara un artefacto.

**Un observable físico inválido NO es automáticamente `NOT_APPLIED`**: la tabla del
kernel manda (p. ej. el residuo 104 con crecimiento es `UNDECIDABLE`, nunca
`NOT_APPLIED`).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from dm_agent.esquemas.evento import Evento
from dm_agent.esquemas.unidad import (
    EfectoPersistido,
    PruebaAppendReplayable,
    PruebaAppendResiduo104,
    PruebaCreate,
    PruebaEvento,
)

#: Campos load-bearing de un `Evento` para la igualdad semántica (NK5.1 regla 6).
#: `timestamp` se compara **sólo** contra la representación persistida (la prueba en
#: `U`), y **sólo** después de que el `id` coincida.
CAMPOS_EVENTO_SEMANTICOS: tuple[str, ...] = (
    "id",
    "timestamp",
    "tipo",
    "actor",
    "objetivo",
    "tool",
    "datos",
    "motivo",
    "version_schema",
)


class Clasificacion(StrEnum):
    """Resultado agregado de un clasificador (NK5/NK5.1).

    `INTEGRITY_ERROR` es el veredicto fail-stop del `EVENT_BACKED` cuando un `id`
    está presente con payload **distinto** (NK1.5-bis regla 4). `CORRUPTION` es el
    veredicto del `APPEND_BACKED` FORMA A cuando la ventana física contradice la
    prueba (NK5.1). No se inventan valores (`UNKNOWN`, `MAYBE`, `PARTIAL`, …).
    """

    APPLIED = "APPLIED"
    NOT_APPLIED = "NOT_APPLIED"
    UNDECIDABLE = "UNDECIDABLE"
    INTEGRITY_ERROR = "INTEGRITY_ERROR"
    CORRUPTION = "CORRUPTION"


def _evento_igual(observado: Evento, esperado: Evento) -> bool:
    """Igualdad semántica de dos `Evento` campo a campo (NK5.1 regla 6).

    Compara los nueve campos load-bearing explícitamente; **no** usa `str(dict)`
    ni el hash de una representación accidental. `timestamp` se compara contra la
    representación persistida (el `esperado`, que vive en la prueba de `U`).
    """
    for campo in CAMPOS_EVENTO_SEMANTICOS:
        if getattr(observado, campo) != getattr(esperado, campo):
            return False
    return True


def clasificar_prueba_evento(
    prueba: PruebaEvento, observados_por_id: Mapping[str, Evento]
) -> Clasificacion:
    """Clasifica un efecto `EVENT_BACKED` de forma **agregada** (NK1.5-bis regla 4).

    Recorre `prueba.eventos` en el orden de la lista y, para cada `ev`:

    - ausente en el log ⇒ `AUSENTE`;
    - presente y semánticamente igual ⇒ `PRESENTE`;
    - presente y semánticamente distinto ⇒ `INTEGRITY_ERROR` (fail-stop, no se agrega).

    Agregación total y determinista:

    - todos `PRESENTE` ⇒ `APPLIED`;
    - todos `AUSENTE` ⇒ `NOT_APPLIED` (el log `E` **ya** validado en estricto);
    - presencia parcial (1..n-1) ⇒ `UNDECIDABLE` (no hay replay parcial en R1-05).

    Args:
        prueba: la `PruebaEvento` del efecto (lista no vacía, ids únicos).
        observados_por_id: mapa `id -> Evento` construido por el lector **estricto**
            de W2b sobre un `E` ya validado hasta EOF. Un log no validado en estricto
            no es oráculo (NK11.4-bis regla 8).

    Returns:
        La clasificación agregada del efecto (una sola, sin estado por evento).
    """
    presentes = 0
    for esperado in prueba.eventos:
        observado = observados_por_id.get(esperado.id)
        if observado is None:
            continue
        if not _evento_igual(observado, esperado):
            # Fail-stop: un mismo `id` con payload distinto es corrupción, no se agrega.
            return Clasificacion.INTEGRITY_ERROR
        presentes += 1

    total = len(prueba.eventos)
    if presentes == total:
        return Clasificacion.APPLIED
    if presentes == 0:
        return Clasificacion.NOT_APPLIED
    # Subconjunto propio: fail-closed, nunca se completa ni se replaya parcialmente.
    return Clasificacion.UNDECIDABLE


@dataclass(frozen=True)
class AtribucionDeCola:
    """Resultado de la adjudicación de cola para un efecto (NK11.4-bis B).

    Es el **puente** entre `atribuir_tail` (autoridad única) y el clasificador del
    `APPEND_BACKED` FORMA A. El clasificador **no** recalcula la ventana: consume la
    adjudicación. `clasificacion is None` significa «el efecto no participó de la
    cola» (p. ej. el cursor no llegó a él porque otro efecto anterior falló), y el
    clasificador lo trata como `UNDECIDABLE`.
    """

    clasificacion: Clasificacion | None
    motivo: str = ""


def clasificar_append(
    efecto: EfectoPersistido, size: int, atribucion: AtribucionDeCola
) -> Clasificacion:
    """Clasifica un `APPEND_BACKED` FORMA A (replayable) (NK5.1).

    La adjudicación de la cola es la **función única** `atribuir_tail` (NK11.4-bis B):
    esta función **no** decide `APPLIED` mirando sólo la ventana del efecto y el
    `size` total. Consume el resultado de `atribuir_tail` para ese efecto:

    - `APPLIED` ⇒ `APPLIED`;
    - `NOT_APPLIED` ⇒ `NOT_APPLIED` (la cola lo demostró ausente);
    - `UNDECIDABLE` ⇒ `UNDECIDABLE`;
    - `size < offset_inicial` (truncación) ⇒ `CORRUPTION`;
    - ventana física distinta de `payload_sha256` ⇒ `CORRUPTION` (contradice la
      prueba, no una mera ausencia);
    - `clasificacion is None` (el efecto no fue alcanzado por el cursor) ⇒
      `UNDECIDABLE`.

    Args:
        efecto: el efecto `APPEND_BACKED` FORMA A.
        size: longitud física observada del artefacto (bytes), ya medida.
        atribucion: adjudicación de `atribuir_tail` para **este** efecto.

    Returns:
        La clasificación del efecto.
    """
    prueba = efecto.prueba
    if not isinstance(prueba, PruebaAppendReplayable):  # pragma: no cover - invariante de esquema
        raise TypeError("clasificar_append exige PruebaAppendReplayable (FORMA A, NK1.6)")

    # Truncación por debajo de la frontera inicial: fallo de integridad (NK5.1).
    if size < prueba.offset_inicial:
        return Clasificacion.CORRUPTION
    # La adjudicación de la cola la decide SIEMPRE `atribuir_tail` (NK11.4-bis B).
    return atribucion.clasificacion or Clasificacion.UNDECIDABLE


def clasificar_residuo104(efecto: EfectoPersistido, size: int | None) -> Clasificacion:
    """Clasifica un `APPEND_BACKED` FORMA B (residuo R1-05-104) (NK5.1 FORMA B).

    Clasificador **propio**: la FORMA B no tiene bytes, `bytes_len`,
    `payload_sha256` ni `offset_final_esperado`. Reglas duras del kernel:

    - `size == offset_inicial` ⇒ `NOT_APPLIED` (no hay crecimiento **ni** mutación);
    - `size < offset_inicial` ⇒ `UNDECIDABLE` (truncación: el artefacto no puede ser
      el que se midió);
    - `size > offset_inicial` ⇒ `UNDECIDABLE` (crecimiento: puede ser nuestro efecto,
      de un tercero o parcial);
    - `size is None` (medida no resoluble: permisos, E/S, no regular) ⇒ `UNDECIDABLE`
      (fail-closed).

    El residuo **nunca** clasifica `APPLIED`: no tiene los bytes ni el hash exactos.

    Args:
        efecto: el efecto residuo (`clase == APPEND_BACKED`, modo residuo).
        size: longitud física observada, o `None` si la medida falló.

    Returns:
        `NOT_APPLIED` o `UNDECIDABLE`; **jamás** `APPLIED`.
    """
    prueba = efecto.prueba
    if not isinstance(prueba, PruebaAppendResiduo104):  # pragma: no cover - invariante de esquema
        raise TypeError("clasificar_residuo104 exige PruebaAppendResiduo104 (FORMA B, NK1.6)")
    if size is None:
        return Clasificacion.UNDECIDABLE
    if size == prueba.offset_inicial:
        return Clasificacion.NOT_APPLIED
    # size < offset (truncación) o size > offset (crecimiento): ambos UNDECIDABLE.
    return Clasificacion.UNDECIDABLE


@dataclass(frozen=True)
class ObservacionCreate:
    """Observables físicos de un `CREATE_BACKED` (NK5.1 / NK11.4-ter).

    Todos los campos son **medidas ya obtenidas**; el clasificador no toca disco.

    - `existe`: si la ruta del target existe;
    - `contenido_sha256`: `sha256` del contenido observado, o `None` si no legible;
    - `bytes_observados_hex`: hex de los bytes observados (para comparar con
      `cabecera_bytes_hex`); `None` si no legible;
    - `campaña_cabecera`: `campaña_id` decodificado de la cabecera observada, si el
      artefacto existe y parsea; `None` si no aplica;
    - `id_por_stem`: `stem` de la ruta (identidad de sesión por ruta, no por cabecera),
      o `None` si no resoluble;
    - `medida_resoluble`: `False` si la medida física falló (permisos, E/S, no
      regular, corrupción al leer) ⇒ fail-closed.
    """

    existe: bool
    contenido_sha256: str | None = None
    bytes_observados_hex: str | None = None
    campaña_cabecera: str | None = None
    id_por_stem: str | None = None
    medida_resoluble: bool = True


def clasificar_create(
    efecto: EfectoPersistido, observacion: ObservacionCreate, *, campaña_id: str
) -> Clasificacion:
    """Clasifica un `CREATE_BACKED` (NK5.1 / NK11.4-ter).

    Tabla ÚNICA del kernel:

    - ruta no existe ⇒ `NOT_APPLIED` (ausencia esperada si hay `CREATE_BACKED INTENT`);
    - ruta existe ∧ bytes == `cabecera_bytes_hex` ∧ sha256 == `contenido_sha256` ⇒
      `APPLIED`;
    - ruta existe ∧ parcial/truncada ⇒ `UNDECIDABLE`;
    - ruta existe ∧ divergente (contenido distinto, otra campaña, otro id) ⇒
      `INTEGRITY_ERROR`;
    - ruta existe ∧ colisión (artefacto ajeno en esa ruta: id por stem distinto) ⇒
      `UNDECIDABLE`.

    El **binding** (campaña de la cabecera y `id_esperado == stem(ruta)`) es previo a
    la adjudicación (NK11.4-ter): un desajuste se marca `INTEGRITY_ERROR` aquí, nunca
    `APPLIED`. La ausencia del target de una `CREATE_BACKED INTENT` es un estado
    **esperado**, no corrupción.

    Args:
        efecto: el efecto `CREATE_BACKED`.
        observacion: los observables físicos del target.
        campaña_id: `U.campaña_id` (binding de campaña).

    Returns:
        La clasificación del `CREATE`.
    """
    prueba = efecto.prueba
    if not isinstance(prueba, PruebaCreate):  # pragma: no cover - invariante de esquema
        raise TypeError("clasificar_create exige PruebaCreate (NK1.5)")

    if not observacion.medida_resoluble:
        return Clasificacion.UNDECIDABLE
    if not observacion.existe:
        return Clasificacion.NOT_APPLIED

    # Binding de identidad/compañía: la cabecera real no porta `sesion_id`; la
    # identidad de sesión se liga por `stem(ruta)` (NK11.4-ter). Un artefacto ajeno
    # en la misma ruta es colisión.
    if observacion.campaña_cabecera is not None and observacion.campaña_cabecera != campaña_id:
        return Clasificacion.INTEGRITY_ERROR
    if observacion.id_por_stem is not None and observacion.id_por_stem != prueba.id_esperado:
        return Clasificacion.UNDECIDABLE  # colisión: hay algo ajeno en esa ruta

    if observacion.contenido_sha256 is None or observacion.bytes_observados_hex is None:
        return Clasificacion.UNDECIDABLE
    if (
        observacion.contenido_sha256 == prueba.contenido_sha256
        and observacion.bytes_observados_hex == prueba.cabecera_bytes_hex
    ):
        return Clasificacion.APPLIED

    # Existe pero el contenido no casa exactamente. Si los bytes observados son un
    # prefijo estricto de los esperados, es parcial/truncada (UNDECIDABLE); si es
    # contenido distinto completo, es divergente (INTEGRITY_ERROR).
    esperado = prueba.cabecera_bytes_hex
    observado = observacion.bytes_observados_hex
    if len(observado) < len(esperado) and esperado.startswith(observado):
        return Clasificacion.UNDECIDABLE
    return Clasificacion.INTEGRITY_ERROR


def eventos_por_id(eventos: list[Evento]) -> dict[str, Evento]:
    """Construye el mapa `id -> Evento` de un log ya validado en estricto (NK11.4).

    Es un helper de conveniencia para el llamador; **no** valida integridad física
    (eso es W2b). El kernel exige que el oráculo de existencia para `EVENT_BACKED`
    sea un log **ya probado válido en estricto** (NK11.4-bis regla 8).

    Un `id` duplicado dentro del mapa se resuelve al último; el llamador debe haber
    validado el log en estricto (que rechaza duplicados) antes de construir el mapa.
    """
    return {evento.id: evento for evento in eventos}
