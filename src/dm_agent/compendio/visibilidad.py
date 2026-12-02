"""Visibilidad del compendio (R4-W0-C).

Materializa HC-11/C4 en su frontera de datos: un `ContextoVisibilidad` explícito, una
`PoliticaVisibilidad` central y el filtro de diagnósticos `filtrar_conocidos`.

Invariante de resolución externa: toda superficie externa (resolución, enumeración,
diagnósticos) opera bajo un contexto explícito y pasa por esta política. El almacén
canónico interno no es enumerable desde fuera (ver `indice.py`).

La **visibilidad** es independiente de la **redistribución** (HC-9/HC-11): que un
llamante autorizado pueda observar una entidad no dice si esa entidad puede
redistribuirse en una salida pública. `redistribuible` no participa aquí.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from dm_agent.compendio.manifiesto import CONTENT_CLASS_PRIVADA

if TYPE_CHECKING:  # pragma: no cover - solo tipado, evita ciclo de importación
    from dm_agent.compendio.indice import EntidadCanonica, _AlmacenCanonico

#: Namespace de la capa privada (HC-11).
NAMESPACE_PRIVADO = "private"


@dataclass(frozen=True)
class ContextoVisibilidad:
    """Contexto de visibilidad aportado por la aplicación llamante (HC-11).

    No se implementa autenticación: el contexto es una entrada de política confiable.

    Attributes:
        incluir_privado: si ``False`` (por defecto), la capa/contenido privado no es
            observable.
        namespaces_autorizados: namespaces observables; ``None`` = solo namespaces
            públicos (no privados y no de campaña).
    """

    incluir_privado: bool = False
    namespaces_autorizados: frozenset[str] | None = None


class PoliticaVisibilidad(Protocol):
    """Decisión central de visibilidad (HC-11)."""

    def visible(self, entidad: EntidadCanonica, ctx: ContextoVisibilidad) -> bool:
        """Devuelve si ``entidad`` es observable bajo ``ctx``."""
        ...


class _PoliticaPublica:
    """Política por defecto: excluye privado y namespaces no autorizados."""

    def visible(self, entidad: EntidadCanonica, ctx: ContextoVisibilidad) -> bool:
        namespace = entidad.identidad.namespace
        if (
            namespace == NAMESPACE_PRIVADO
            or entidad.procedencia.content_class == CONTENT_CLASS_PRIVADA
        ):
            return ctx.incluir_privado
        if ctx.namespaces_autorizados is not None:
            return namespace in ctx.namespaces_autorizados
        # None = solo namespaces públicos: la capa de campaña se autoriza explícitamente.
        return not namespace.startswith("campaign_")


def politica_publica() -> PoliticaVisibilidad:
    """Devuelve la política de visibilidad por defecto."""
    return _PoliticaPublica()


def filtrar_conocidos(almacen: _AlmacenCanonico, ctx: ContextoVisibilidad) -> tuple[str, ...]:
    """IDs cualificados visibles para ``ctx``, para diagnósticos (HC-11).

    Enumera **solo** las entidades visibles bajo la política del almacén. Nunca
    enumera el almacén completo.
    """
    return tuple(sorted(str(e.identidad) for e in almacen.visibles(ctx)))
