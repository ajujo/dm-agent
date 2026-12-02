"""Índice canónico en memoria y resolución visibility-safe (R4-W0-C).

Materializa HC-5/HC-11 en su frontera de datos:

- ``_AlmacenCanonico``: almacén interno **no enumerable** desde fuera. Contiene el
  conjunto completo (público y privado) para validación interna (duplicados, scope).
- ``EntidadCanonica``: value object en memoria ``(identidad, contenido, procedencia)``.
- ``construir_resolutor``: construcción pura y determinista; un duplicado de identidad
  canónica ``(namespace, kind, local_id)`` falla cerrado (HC-4) y **no** se publica un
  índice parcial.
- ``ResolutorCompendio``: única superficie externa. Toda operación exige un
  ``ContextoVisibilidad`` explícito y pasa por la política central.

No enumera el almacén externamente: no hay ``obtener``/``todos``/``almacen`` públicos.
La **no observabilidad** (HC-11) colapsa objetivo privado/fora de scope y objetivo
ausente al mismo error externo ``TARGET_NOT_FOUND``.

Publicación inmutable (HC-5). El contenedor del almacén no basta: el payload
``contenido`` puede ser un modelo Pydantic mutable. Por eso el almacén toma una **copia
defensiva** del payload al construir (copy-in) y devuelve **copias defensivas** en
toda superficie externa (copy-out). Así el estado canónico publicado no comparte
objetos mutables con el llamante ni con la autoridad de origen.

Este módulo no realiza E/S de filesystem ni carga entidades: opera sobre entidades ya
construidas y validadas (el loader es W0-D).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType

from pydantic import BaseModel

from dm_agent.compendio.errores import ErrorEntidad, ErrorEntidadDuplicada, ErrorReferencia
from dm_agent.compendio.identidad import IdentidadCanonica
from dm_agent.compendio.manifiesto import Procedencia
from dm_agent.compendio.referencias import ReferenciaTipada
from dm_agent.compendio.visibilidad import (
    ContextoVisibilidad,
    PoliticaVisibilidad,
    politica_publica,
)

#: Código externo único para objetivo ausente/oculto/fuera de scope (HC-11).
CODIGO_NO_ENCONTRADO = "TARGET_NOT_FOUND"

#: Código del error interno de identidad canónica duplicada (HC-4).
CODIGO_DUPLICADA = "DUPLICADA"


@dataclass(frozen=True)
class EntidadCanonica:
    """Entidad de compendio en memoria (W0-C).

    Value object mínimo: la visibilidad y el índice usan ``identidad``; ``procedencia``
    transporta la clasificación efectiva (HC-9); ``contenido`` es el payload tipado que
    el loader (W0-D) valida. W0-C no interpreta ``contenido``.

    Attributes:
        identidad: identidad canónica ``(namespace, kind, local_id)``.
        contenido: payload tipado de la familia (opaco para W0-C).
        procedencia: procedencia efectiva de la entidad (HC-9).
    """

    identidad: IdentidadCanonica
    contenido: object
    procedencia: Procedencia


def _instantanea_contenido(contenido: object) -> object:
    """Copia defensiva del payload canónico (HC-5).

    El compendio solo admite contenido JSON-compatible o modelos Pydantic (HC-1). Se
    copia en profundidad para que el almacén publicado no comparta objetos mutables con
    el llamante ni con la autoridad de origen (incluidas estructuras anidadas). Un
    payload no copiable **falla cerrado**: no se publica un alias mutable.

    Se implementa sin dependencias nuevas: los modelos Pydantic se copian con
    ``model_copy(deep=True)`` y las estructuras JSON se reconstruyen recursivamente.

    Args:
        contenido: payload tipado de la entidad (o ``None``).

    Returns:
        Una copia independiente del payload.

    Raises:
        ErrorEntidad: el payload no admite copia defensiva.
    """
    if contenido is None or isinstance(contenido, (str, bool, int, float)):
        return contenido
    if isinstance(contenido, BaseModel):
        return contenido.model_copy(deep=True)
    if isinstance(contenido, dict):
        return {clave: _instantanea_contenido(valor) for clave, valor in contenido.items()}
    if isinstance(contenido, list):
        return [_instantanea_contenido(elemento) for elemento in contenido]
    if isinstance(contenido, tuple):
        return tuple(_instantanea_contenido(elemento) for elemento in contenido)
    raise ErrorEntidad(
        "CONTENIDO_NO_AISLABLE",
        type(contenido).__name__,
        "el payload no admite copia defensiva; no se publica un alias mutable",
    )


def _aislar_entidad(entidad: EntidadCanonica) -> EntidadCanonica:
    """Copia defensiva de una entidad con su payload aislado (HC-5)."""
    return EntidadCanonica(
        identidad=entidad.identidad,
        contenido=_instantanea_contenido(entidad.contenido),
        procedencia=entidad.procedencia,
    )


@dataclass(frozen=True)
class _AlmacenCanonico:
    """Almacén canónico interno, no enumerable desde fuera (HC-5/HC-11).

    Es de uso interno del resolutor y de la validación. No expone ``get``/``keys``/
    ``values``/``items``/iteración públicos: la única superficie externa es
    ``ResolutorCompendio``.
    """

    _por_identidad: Mapping[IdentidadCanonica, EntidadCanonica]
    _por_kind: Mapping[tuple[str, str], tuple[EntidadCanonica, ...]]
    _politica: PoliticaVisibilidad

    def visibles(self, ctx: ContextoVisibilidad) -> tuple[EntidadCanonica, ...]:
        """Entidades visibles bajo ``ctx`` (uso interno de filtros/diagnósticos)."""
        return tuple(e for e in self._por_identidad.values() if self._politica.visible(e, ctx))


class ResolutorCompendio:
    """Única superficie externa de resolución (HC-5/HC-11).

    Toda operación exige un ``ContextoVisibilidad`` explícito. No existe un método
    público que omita el contexto ni que devuelva el almacén interno.
    """

    def __init__(self, almacen: _AlmacenCanonico) -> None:
        self._almacen = almacen

    def resolver(self, ref: ReferenciaTipada, ctx: ContextoVisibilidad) -> EntidadCanonica:
        """Resuelve una referencia tipada bajo ``ctx``.

        Raises:
            ErrorReferencia: con código ``TARGET_NOT_FOUND`` si el objetivo no existe o
                no es visible. Ambos casos producen el **mismo** error observable.
        """
        entidad = self._almacen._por_identidad.get(ref.destino)
        if entidad is None or not self._almacen._politica.visible(entidad, ctx):
            raise ErrorReferencia(CODIGO_NO_ENCONTRADO, str(ref.destino))
        return _aislar_entidad(entidad)

    def enumerar(
        self, *, namespace: str, kind: str, ctx: ContextoVisibilidad
    ) -> tuple[EntidadCanonica, ...]:
        """Entidades visibles de ``(namespace, kind)`` bajo ``ctx``, en orden canónico."""
        entidades = self._almacen._por_kind.get((namespace, kind), ())
        return tuple(
            _aislar_entidad(e) for e in entidades if self._almacen._politica.visible(e, ctx)
        )

    def conocidos(self, *, kind: str, ctx: ContextoVisibilidad) -> tuple[str, ...]:
        """IDs cualificados visibles de ``kind`` bajo ``ctx``, para diagnósticos."""
        visibles = [
            str(e.identidad) for e in self._almacen.visibles(ctx) if e.identidad.kind == kind
        ]
        return tuple(sorted(visibles))


def construir_resolutor(
    entidades: Iterable[EntidadCanonica],
    *,
    politica: PoliticaVisibilidad | None = None,
) -> ResolutorCompendio:
    """Construye un resolutor a partir de entidades en memoria (HC-4/HC-5).

    Construcción pura y determinista: los duplicados de identidad canónica fallan
    cerrado y **no** se devuelve un índice parcial. La política por defecto es la
    pública; el llamante puede inyectar otra sin cambiar la partición interna.

    Aislamiento HC-5: el almacén publicado toma una **copia defensiva** del payload de
    cada entidad (copy-in), de modo que mutar las entidades o sus payloads de entrada
    tras la construcción no altera el estado canónico.

    Args:
        entidades: entidades ya construidas/validadas (el loader es W0-D).
        politica: política de visibilidad; por defecto ``politica_publica()``.

    Returns:
        El resolutor publicado.

    Raises:
        ErrorEntidadDuplicada: si dos entidades comparten identidad canónica.
        ErrorEntidad: si un payload no admite copia defensiva.
    """
    politica_efectiva = politica if politica is not None else politica_publica()

    por_identidad: dict[IdentidadCanonica, EntidadCanonica] = {}
    for entidad in sorted(entidades, key=lambda e: e.identidad):
        if entidad.identidad in por_identidad:
            raise ErrorEntidadDuplicada(CODIGO_DUPLICADA, str(entidad.identidad))
        por_identidad[entidad.identidad] = _aislar_entidad(entidad)

    agrupado: dict[tuple[str, str], list[EntidadCanonica]] = {}
    for entidad in por_identidad.values():
        clave = (entidad.identidad.namespace, entidad.identidad.kind)
        agrupado.setdefault(clave, []).append(entidad)

    por_kind: dict[tuple[str, str], tuple[EntidadCanonica, ...]] = {
        clave: tuple(valor) for clave, valor in agrupado.items()
    }

    almacen = _AlmacenCanonico(
        _por_identidad=MappingProxyType(por_identidad),
        _por_kind=MappingProxyType(por_kind),
        _politica=politica_efectiva,
    )
    return ResolutorCompendio(almacen)
