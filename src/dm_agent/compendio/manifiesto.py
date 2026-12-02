"""Manifiesto y procedencia del compendio (R4-W0-B).

Materializa HC-7/HC-9/C5 en su nivel de datos: un ``Manifiesto`` por capa con los
defaults de procedencia y las versiones por familia; una ``ProcedenciaEntidad``
opcional por entidad; y la operación pura ``procedencia_efectiva`` que combina ambos
por campo (``defaults ⊕ overrides``).

Tres ejes de versión **independientes** (F9/HC-7), que no se conflacionan:
- ``schema_version``: compatibilidad de interpretación/forma (por familia, manifest).
- ``content_revision``: revisión del contenido de una entidad (opcional, por entidad).
- ``source``/``source_version``: versión/edición de la fuente externa (manifest).

Redistribución (HC-9/C5, corrección R4-W0-DC-01). La **elegibilidad de redistribución**
es un campo gobernado explícito, no una inferencia de ``content_class``:
- ``Manifiesto.redistribuible`` es obligatorio (la capa declara su elegibilidad);
- ``ProcedenciaEntidad.redistribuible`` es un override opcional por entidad;
- ``procedencia_efectiva`` combina ``defaults ⊕ override`` y aplica el **veto privado**
  (``content_class == "private"`` ⇒ no redistribuible), de forma fail-closed.

No hay interpretación legal de la prosa de licencia: el campo explícito registra la
decisión. Este módulo es puro: no toca filesystem, catálogo, índice ni visibilidad.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, StrictBool, field_validator, model_validator

from dm_agent.esquemas.comun import CadenaNoVacia

#: Clase de contenido no redistribuible por contrato (HC-9). Veto efectivo.
CONTENT_CLASS_PRIVADA = "private"

#: Campos de procedencia gobernados por la herencia por campo y por la regla de centinelas.
CAMPOS_PROCEDENCIA: tuple[str, ...] = (
    "source",
    "source_version",
    "license",
    "attribution",
    "content_class",
    "redistribuible",
)


def _rechazar_mutacion(*_args: object, **_kwargs: object) -> None:
    """Rechaza cualquier mutación de un contenedor inmutable del manifest."""
    raise TypeError("contenedor inmutable del manifest")


class _MapaInmutable(dict[str, int]):
    """``dict`` de solo lectura para estado anidado del manifest."""

    def __setitem__(self, *args: Any, **kwargs: Any) -> Any:
        _rechazar_mutacion()

    def __delitem__(self, *args: Any, **kwargs: Any) -> Any:
        _rechazar_mutacion()

    def clear(self, *args: Any, **kwargs: Any) -> Any:
        _rechazar_mutacion()

    def pop(self, *args: Any, **kwargs: Any) -> Any:
        _rechazar_mutacion()

    def popitem(self, *args: Any, **kwargs: Any) -> Any:
        _rechazar_mutacion()

    def setdefault(self, *args: Any, **kwargs: Any) -> Any:
        _rechazar_mutacion()

    def update(self, *args: Any, **kwargs: Any) -> Any:
        _rechazar_mutacion()


class _ListaInmutable(list[str]):
    """``list`` de solo lectura para estado anidado del manifest."""

    def __setitem__(self, *args: Any, **kwargs: Any) -> Any:
        _rechazar_mutacion()

    def __delitem__(self, *args: Any, **kwargs: Any) -> Any:
        _rechazar_mutacion()

    def append(self, *args: Any, **kwargs: Any) -> Any:
        _rechazar_mutacion()

    def extend(self, *args: Any, **kwargs: Any) -> Any:
        _rechazar_mutacion()

    def insert(self, *args: Any, **kwargs: Any) -> Any:
        _rechazar_mutacion()

    def remove(self, *args: Any, **kwargs: Any) -> Any:
        _rechazar_mutacion()

    def pop(self, *args: Any, **kwargs: Any) -> Any:
        _rechazar_mutacion()

    def clear(self, *args: Any, **kwargs: Any) -> Any:
        _rechazar_mutacion()

    def reverse(self, *args: Any, **kwargs: Any) -> Any:
        _rechazar_mutacion()

    def sort(self, *args: Any, **kwargs: Any) -> Any:
        _rechazar_mutacion()


class Manifiesto(BaseModel):
    """Manifiesto de una capa de compendio (HC-7).

    No enumera entidades: el descubrimiento es por filesystem. Declara el namespace,
    las versiones de esquema por familia, los defaults de procedencia de la capa y su
    elegibilidad de redistribución.

    Attributes:
        namespace: namespace canónico de la capa (p. ej. ``srd``).
        schema_version: versión de forma por ``kind`` (``{kind: version}``).
        source: fuente externa (p. ej. ``srd_5.2.1``).
        source_version: versión/edición de la fuente externa.
        license: licencia declarada de la fuente.
        attribution: texto de atribución exigido por la licencia.
        content_class: clase de contenido (``srd`` | ``homebrew`` | ``private``).
        redistribuible: elegibilidad de redistribución declarada por la capa (obligatoria).
        namespaces_habilitados: namespaces que la capa puede referenciar.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    namespace: CadenaNoVacia
    schema_version: dict[str, int]
    source: CadenaNoVacia
    source_version: CadenaNoVacia
    license: CadenaNoVacia
    attribution: CadenaNoVacia
    content_class: CadenaNoVacia
    redistribuible: StrictBool
    namespaces_habilitados: list[CadenaNoVacia]

    @field_validator("schema_version", mode="after")
    @classmethod
    def _validar_y_congelar_schema_version(cls, valor: dict[str, int]) -> dict[str, int]:
        """Exige un mapa no vacío de ``kind`` no vacío a versión positiva y lo congela."""
        if not valor:
            raise ValueError("`schema_version` no puede estar vacío")
        for kind, version in valor.items():
            if not isinstance(kind, str) or not kind.strip():
                raise ValueError("`schema_version` exige claves de `kind` no vacías")
            if version < 1:
                raise ValueError(f"`schema_version[{kind!r}]` debe ser >= 1 y viene {version}")
        return _MapaInmutable(valor)

    @field_validator("namespaces_habilitados", mode="after")
    @classmethod
    def _congelar_namespaces(cls, valor: list[str]) -> list[str]:
        """Congela la lista para que el estado validado no sea mutable."""
        return _ListaInmutable(valor)


class ProcedenciaEntidad(BaseModel):
    """Metadatos opcionales de procedencia de una entidad (HC-9).

    Todos los campos son opcionales. Si un campo se **omite**, se hereda del manifest.
    Si está **presente**, debe ser un valor válido y **sustituye** al del manifest solo
    para esa entidad. ``null`` explícito y ``""`` son inválidos: no significan "heredar"
    ni "borrar".

    Attributes:
        source: fuente propia de la entidad, si difiere de la capa.
        source_version: versión de la fuente propia.
        license: licencia propia.
        attribution: atribución propia.
        content_class: clase de contenido propia.
        content_revision: revisión del contenido de la entidad (eje independiente).
        redistribuible: elegibilidad de redistribución propia (override explícito).
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    source: CadenaNoVacia | None = None
    source_version: CadenaNoVacia | None = None
    license: CadenaNoVacia | None = None
    attribution: CadenaNoVacia | None = None
    content_class: CadenaNoVacia | None = None
    content_revision: int | None = None
    redistribuible: StrictBool | None = None

    @field_validator("content_revision")
    @classmethod
    def _validar_content_revision(cls, valor: int | None) -> int | None:
        """Si existe, la revisión de contenido debe ser positiva."""
        if valor is not None and valor < 1:
            raise ValueError(f"`content_revision` debe ser >= 1 y viene {valor}")
        return valor

    @model_validator(mode="after")
    def _validar_sentinelas(self) -> ProcedenciaEntidad:
        """Rechaza ``null`` explícito en campos de procedencia.

        Un campo omitido no aparece en ``model_fields_set`` y por tanto hereda. Un campo
        presente con valor ``None`` (``null`` explícito) es un error determinista, no una
        herencia ni un "borrado".
        """
        for campo in CAMPOS_PROCEDENCIA:
            if campo in self.model_fields_set and getattr(self, campo) is None:
                raise ValueError(f"`{campo}` explícitamente null es inválido; omítelo para heredar")
        return self

    @model_validator(mode="after")
    def _validar_licencia_requiere_elegibilidad(self) -> ProcedenciaEntidad:
        """Si se sustituye la licencia, hay que redeclarar la elegibilidad.

        Regla fail-closed R4-W0-DC-01: una licencia nueva no puede heredar en silencio
        una autorización positiva previa. La prosa de licencia nunca se interpreta.
        """
        if (
            "license" in self.model_fields_set
            and self.license is not None
            and "redistribuible" not in self.model_fields_set
        ):
            raise ValueError(
                "si se sustituye `license` hay que redeclarar `redistribuible` explícitamente"
            )
        return self


@dataclass(frozen=True)
class Procedencia:
    """Procedencia efectiva y completa de una entidad (HC-9/C5).

    ``redistribuible`` es la elegibilidad **efectiva**: la declaración explícita
    (heredada o sustituida) con el veto privado ya aplicado.
    """

    source: str
    source_version: str
    license: str
    attribution: str
    content_class: str
    redistribuible: bool


def procedencia_efectiva(
    defaults: Procedencia, excepcion: ProcedenciaEntidad | None = None
) -> Procedencia:
    """Combina los defaults del manifest con una excepción opcional de entidad.

    Operación pura y determinista: un campo presente en ``excepcion`` sustituye al de
    ``defaults``; un campo omitido se hereda. No muta ``defaults`` ni ``excepcion``.

    La elegibilidad efectiva es la declaración explícita (heredada o sustituida) **y** el
    veto privado: ``content_class == "private"`` ⇒ no redistribuible. Un override negativo
    de entidad nunca se descarta; un privado nunca se vuelve redistribuible.

    Args:
        defaults: procedencia de la capa (manifest).
        excepcion: metadatos de entidad, o ``None`` para heredar todo.

    Returns:
        Una ``Procedencia`` completa y coherente.
    """

    def efectivo(nombre: str) -> Any:
        heredado = getattr(defaults, nombre)
        if excepcion is None:
            return heredado
        propio = getattr(excepcion, nombre)
        return heredado if propio is None else propio

    content_class = efectivo("content_class")
    declarado = efectivo("redistribuible")
    return Procedencia(
        source=efectivo("source"),
        source_version=efectivo("source_version"),
        license=efectivo("license"),
        attribution=efectivo("attribution"),
        content_class=content_class,
        redistribuible=bool(declarado) and content_class != CONTENT_CLASS_PRIVADA,
    )
