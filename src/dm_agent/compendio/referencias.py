"""Referencias tipadas y compatibilidad legacy R3 (R4-W0-A).

Materializa HC-6/C1 en su nivel **estructural interno** (approved REFERENCE-DESIGN §2):
parseo puro y tipado, sin índice, sin visibilidad y sin consulta de estado. La
resolución externa con ``ContextoVisibilidad`` es de un slice posterior.

Regla dura: la vía genérica acepta **solo** identidades canónicas cualificadas. Un ID
desnudo R3 (``fighter``) no adquiere significado por esta vía; la compat legacy tiene
una función dedicada y explícita (``resolver_bare_r3``) que mapea incondicionalmente a
``srd:<kind_esperado>:<id>`` sin mirar capas ni contexto.
"""

from __future__ import annotations

from dataclasses import dataclass

from dm_agent.compendio.errores import ErrorIdentidad, ErrorReferencia
from dm_agent.compendio.identidad import NAMESPACE_SRD, IdentidadCanonica


@dataclass(frozen=True)
class ReferenciaTipada:
    """Referencia a una entidad de compendio, con el ``kind`` que declara el sitio.

    El ``kind`` esperado no se infiere del texto: lo aporta el punto de referencia. Si
    el destino no tiene ese ``kind``, la referencia es inválida (fail-closed).

    Attributes:
        destino: identidad canónica referenciada.
        kind_esperado: token de ``kind`` que el sitio exige.
    """

    destino: IdentidadCanonica
    kind_esperado: str

    def __post_init__(self) -> None:
        if not isinstance(self.destino, IdentidadCanonica):
            raise ErrorReferencia(
                "MALFORMADA", self.destino, "`destino` debe ser una IdentidadCanonica"
            )
        if self.destino.kind != self.kind_esperado:
            raise ErrorReferencia(
                "KIND_INCORRECTO",
                str(self.destino),
                f"se esperaba kind `{self.kind_esperado}`",
            )


def parse_referencia(texto: str, *, kind_esperado: str) -> ReferenciaTipada:
    """Parsea una referencia cualificada ``namespace:kind:local_id``.

    Args:
        texto: cadena cualificada.
        kind_esperado: ``kind`` que exige el sitio de referencia.

    Returns:
        La referencia tipada validada.

    Raises:
        ErrorReferencia: con código ``SIN_CUALIFICAR`` si ``texto`` no lleva
            cualificador (ID desnudo), ``MALFORMADA`` si el texto cualificado no
            respeta la forma canónica, o ``KIND_INCORRECTO`` si el ``kind`` del
            destino no coincide con ``kind_esperado``.
    """
    if not isinstance(texto, str):
        raise ErrorReferencia("MALFORMADA", texto, "se esperaba una cadena")
    if ":" not in texto:
        raise ErrorReferencia(
            "SIN_CUALIFICAR",
            texto,
            "referencia sin cualificar; se espera namespace:kind:local_id",
        )
    try:
        destino = IdentidadCanonica.parse(texto)
    except ErrorIdentidad as e:
        raise ErrorReferencia("MALFORMADA", texto, e.detalle) from e
    return ReferenciaTipada(destino, kind_esperado)


def resolver_bare_r3(bare_id: str, *, kind_esperado: str) -> IdentidadCanonica:
    """Traduce un ID desnudo R3 a su identidad SRD, incondicionalmente (C1).

    Invariante legacy: en un sitio R3 con ``kind`` esperado ``k``, ``fighter``
    resuelve siempre a ``srd:k:fighter``, con independencia de capas homebrew
    cargadas. Es una traducción pura: no consulta índice, no busca por capas, no
    inspecciona contexto de campaña/usuario y no detecta ambigüedad.

    Args:
        bare_id: ID desnudo congelado de R3 (p. ej. ``fighter``).
        kind_esperado: ``kind`` canónico del sitio (p. ej. ``clase``).

    Returns:
        ``IdentidadCanonica("srd", kind_esperado, bare_id)``.

    Raises:
        ErrorIdentidad: si ``bare_id`` o ``kind_esperado`` no son slugs canónicos.
    """
    return IdentidadCanonica(NAMESPACE_SRD, kind_esperado, bare_id)
