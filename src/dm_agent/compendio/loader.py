"""Loader determinista de filesystem y publicación atómica (R4-W0-D).

Implementa las etapas A–F del diseño aprobado: descubrimiento determinista, validación de
raíces/namespace, manifest tipado, validación de entidades por familia, identidad canónica,
procedencia efectiva, detección de duplicados, validación de referencias y publicación
inmutable **solo** si todo es válido.

Autoridad: el contenido canónico es el JSON estructurado por entidad (HC-1). No se lee
Markdown como fuente, no hay agregado alternativo y no hay precedence de capas. El loader
orquesta los componentes congelados (identidad, referencias, familias, manifesto, índice);
no los reimplementa.

Atomicidad: todo se construye en estructuras locales; `construir_resolutor` es la frontera
de publicación y solo se invoca tras validar todo. Un fallo en cualquier etapa descarta el
candidato completo: no hay índice parcial ni mutación de estado publicado.

HC-11: el loader construye el resolutor visibility-safe de W0-C. No expone el almacén
interno ni añade atajos sin contexto.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from dm_agent.compendio.errores import (
    ErrorCompendio,
    ErrorEntidad,
    ErrorEntidadDuplicada,
    ErrorIdentidad,
    ErrorKindDirectorio,
    ErrorManifiesto,
    ErrorNamespaceColision,
    ErrorProcedencia,
    ErrorReferencia,
    ErrorSchemaVersion,
)
from dm_agent.compendio.familias import REGISTRO_FAMILIAS, FamiliaRegistrada
from dm_agent.compendio.identidad import IdentidadCanonica
from dm_agent.compendio.indice import EntidadCanonica, ResolutorCompendio, construir_resolutor
from dm_agent.compendio.manifiesto import (
    Manifiesto,
    Procedencia,
    ProcedenciaEntidad,
    procedencia_efectiva,
)
from dm_agent.compendio.visibilidad import PoliticaVisibilidad, politica_publica

#: Versión de esquema soportada por familia (todas v1 en W0).
VERSION_ESQUEMA_SOPORTADA = 1

#: Namespaces built-in referenciables desde cualquier capa (HC-3).
NAMESPACES_BUILTIN = frozenset({"srd", "user"})

_NOMBRE_MANIFIESTO = "manifest.json"
_EXTENSION_ENTIDAD = ".json"
_SLUG = re.compile(r"^[a-z][a-z0-9_]*$")
_CAMPO_PROVENANCE = "provenance"
_CAMPO_REFERENCIAS = "referencias"


@dataclass(frozen=True)
class MontajeCapa:
    """Montaje de una capa de compendio: su namespace y su raíz física.

    Attributes:
        namespace: namespace canónico de la capa (slug ASCII).
        raiz: raíz del filesystem (se canonicaliza al cargar).
    """

    namespace: str
    raiz: Path


def _canonicalizar_raiz(raiz: Path) -> Path:
    """Absoluta, normalizada y resuelta (symlinks) sin exigir que exista (§6.1)."""
    return Path(raiz).expanduser().resolve(strict=False)


def _validar_namespace(namespace: str) -> None:
    if not isinstance(namespace, str) or not _SLUG.match(namespace):
        raise ErrorManifiesto(
            "NAMESPACE_INVALIDO", namespace, "se esperaba un slug ASCII en minúsculas"
        )


def _validar_montajes(montajes: Iterable[MontajeCapa]) -> tuple[tuple[MontajeCapa, Path], ...]:
    """Valida la biyección namespace↔raíz antes de descubrir entidades (C6)."""
    raices_por_ns: dict[str, Path] = {}
    ns_por_raiz: dict[Path, str] = {}
    resultado: list[tuple[MontajeCapa, Path]] = []
    for montaje in montajes:
        _validar_namespace(montaje.namespace)
        raiz = _canonicalizar_raiz(montaje.raiz)
        if montaje.namespace in raices_por_ns:
            raise ErrorNamespaceColision("NAMESPACE_REPETIDO", montaje.namespace)
        if raiz in ns_por_raiz:
            raise ErrorNamespaceColision(
                "RAIZ_COMPARTIDA", str(raiz), f"{ns_por_raiz[raiz]!r} y {montaje.namespace!r}"
            )
        raices_por_ns[montaje.namespace] = raiz
        ns_por_raiz[raiz] = montaje.namespace
        resultado.append((montaje, raiz))
    return tuple(sorted(resultado, key=lambda par: par[0].namespace))


def _leer_json(ruta: Path, error_cls: type[ErrorCompendio], codigo: str) -> Any:
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except FileNotFoundError as e:
        raise error_cls(codigo, str(ruta), "no existe") from e
    except (json.JSONDecodeError, UnicodeDecodeError, OSError) as e:
        raise error_cls(codigo, str(ruta), str(e)) from e


def _validar_schema_version(manifiesto: Manifiesto, raiz: Path) -> None:
    for kind, version in manifiesto.schema_version.items():
        if kind not in REGISTRO_FAMILIAS:
            raise ErrorSchemaVersion("KIND_DESCONOCIDO", kind, f"schema_version[{kind!r}]")
        if version != VERSION_ESQUEMA_SOPORTADA:
            raise ErrorSchemaVersion(
                "NO_SOPORTADA",
                str(raiz),
                f"{kind}={version}; soportada={VERSION_ESQUEMA_SOPORTADA}",
            )


def _cargar_manifest(raiz: Path, namespace: str) -> Manifiesto:
    ruta = raiz / _NOMBRE_MANIFIESTO
    datos = _leer_json(ruta, ErrorManifiesto, "AUSENTE")
    try:
        manifiesto = Manifiesto.model_validate(datos)
    except ValidationError as e:
        raise ErrorManifiesto("INVALIDO", str(ruta), str(e)) from e
    if manifiesto.namespace != namespace:
        raise ErrorManifiesto(
            "NAMESPACE_INCOHERENTE",
            str(ruta),
            f"manifest={manifiesto.namespace!r} montaje={namespace!r}",
        )
    _validar_schema_version(manifiesto, raiz)
    return manifiesto


def _procedencia_manifest(manifiesto: Manifiesto) -> Procedencia:
    return Procedencia(
        source=manifiesto.source,
        source_version=manifiesto.source_version,
        license=manifiesto.license,
        attribution=manifiesto.attribution,
        content_class=manifiesto.content_class,
        redistribuible=bool(manifiesto.redistribuible),
    )


def _verificar_contencion(ruta: Path, raiz: Path) -> None:
    try:
        resuelta = ruta.resolve(strict=False)
    except OSError as e:  # pragma: no cover - depende del filesystem
        raise ErrorEntidad("RUTA_ILEGIBLE", str(ruta), str(e)) from e
    if not resuelta.is_relative_to(raiz):
        raise ErrorEntidad("FUERA_DE_RAIZ", str(ruta), f"raíz autorizada {str(raiz)!r}")


def _parsear_entidad(
    ruta: Path,
    namespace: str,
    familia: FamiliaRegistrada,
    defaults: Procedencia,
) -> tuple[EntidadCanonica, tuple[str, ...]]:
    datos = _leer_json(ruta, ErrorEntidad, "INVALIDA")
    if not isinstance(datos, dict):
        raise ErrorEntidad("INVALIDA", str(ruta), "se esperaba un objeto JSON")

    kind = datos.pop("kind", None)
    if not isinstance(kind, str) or kind not in REGISTRO_FAMILIAS:
        raise ErrorKindDirectorio("KIND_NO_REGISTRADO", str(ruta), f"kind={kind!r}")
    if kind != familia.kind:
        raise ErrorKindDirectorio(
            "KIND_INCOHERENTE", str(ruta), f"directorio={familia.kind!r} declarado={kind!r}"
        )

    prov_datos = datos.pop(_CAMPO_PROVENANCE, None)
    referencias = datos.pop(_CAMPO_REFERENCIAS, None)

    try:
        payload = familia.modelo.model_validate(datos)
    except ValidationError as e:
        raise ErrorEntidad("INVALIDA", str(ruta), str(e)) from e

    local_id = getattr(payload, "id", None)
    if local_id != ruta.stem:
        raise ErrorEntidad(
            "ID_NO_COINCIDE", str(ruta), f"id={local_id!r} frente al nombre del fichero"
        )
    try:
        identidad = IdentidadCanonica(namespace, familia.kind, local_id)
    except ErrorIdentidad as e:
        raise ErrorEntidad("IDENTIDAD_INVALIDA", str(ruta), e.detalle) from e

    excepcion: ProcedenciaEntidad | None = None
    if prov_datos is not None:
        try:
            excepcion = ProcedenciaEntidad.model_validate(prov_datos)
        except ValidationError as e:
            raise ErrorProcedencia("INVALIDA", str(ruta), str(e)) from e

    entidad = EntidadCanonica(
        identidad=identidad,
        contenido=payload,
        procedencia=procedencia_efectiva(defaults, excepcion),
    )

    refs: tuple[str, ...] = ()
    if referencias is not None:
        if not isinstance(referencias, list) or not all(isinstance(r, str) for r in referencias):
            raise ErrorEntidad(
                "REFERENCIAS_INVALIDAS", str(ruta), "se esperaba una lista de cadenas"
            )
        refs = tuple(referencias)
    return entidad, refs


def _validar_referencias(
    indice: dict[IdentidadCanonica, EntidadCanonica],
    referencias: dict[IdentidadCanonica, tuple[str, ...]],
) -> None:
    """Valida referencias tipadas contra el candidato y el scope de campaña (HC-6/C1)."""
    for origen, refs in referencias.items():
        for texto in refs:
            try:
                destino = IdentidadCanonica.parse(texto)
            except ErrorIdentidad as e:
                raise ErrorReferencia("MALFORMADA", texto, e.detalle) from e
            if destino not in indice:
                raise ErrorReferencia("AUSENTE", texto)
            if (
                destino.namespace != origen.namespace
                and destino.namespace not in NAMESPACES_BUILTIN
            ):
                raise ErrorReferencia("SCOPE", texto)


def _familias_ordenadas() -> tuple[FamiliaRegistrada, ...]:
    return tuple(REGISTRO_FAMILIAS[kind] for kind in sorted(REGISTRO_FAMILIAS))


def _familias_declaradas(manifiesto: Manifiesto) -> tuple[FamiliaRegistrada, ...]:
    return tuple(REGISTRO_FAMILIAS[kind] for kind in sorted(manifiesto.schema_version))


def _validar_directorios_declarados(manifiesto: Manifiesto, raiz: Path) -> None:
    """Exige que toda carpeta de familia registrada en disco esté declarada en `schema_version`."""
    for familia in _familias_ordenadas():
        if (raiz / familia.directorio).is_dir() and familia.kind not in manifiesto.schema_version:
            raise ErrorSchemaVersion(
                "FAMILIA_AUSENTE",
                familia.kind,
                f"directorio {familia.directorio!r} presente en {str(raiz)!r} sin declarar en schema_version",
            )


def cargar_compendio(
    montajes: Sequence[MontajeCapa],
    *,
    politica: PoliticaVisibilidad | None = None,
) -> ResolutorCompendio:
    """Carga determinista de capas de compendio desde filesystem (etapas A–F).

    Construye un candidato local; si cualquier validación falla, lanza y no publica nada.

    Args:
        montajes: capas a cargar (namespace + raíz).
        politica: política de visibilidad del resolutor publicado; por defecto la pública.

    Returns:
        El resolutor visibility-safe con el índice canónico completo.

    Raises:
        ErrorNamespaceColision: biyección namespace↔raíz violada.
        ErrorManifiesto: manifest ausente/inválido.
        ErrorSchemaVersion: versión de esquema no soportada.
        ErrorKindDirectorio: `kind` no registrado o incoherente con la carpeta.
        ErrorEntidad: entidad ausente, ilegible o inválida.
        ErrorProcedencia: procedencia de entidad inválida.
        ErrorEntidadDuplicada: identidad canónica duplicada.
        ErrorReferencia: referencia interna malformada, ausente o fuera de scope.
    """
    montajes_canonicos = _validar_montajes(montajes)

    entidades: list[EntidadCanonica] = []
    indice: dict[IdentidadCanonica, EntidadCanonica] = {}
    referencias: dict[IdentidadCanonica, tuple[str, ...]] = {}

    for montaje, raiz in montajes_canonicos:
        manifiesto = _cargar_manifest(raiz, montaje.namespace)
        defaults = _procedencia_manifest(manifiesto)
        _validar_directorios_declarados(manifiesto, raiz)
        for familia in _familias_declaradas(manifiesto):
            directorio = raiz / familia.directorio
            if not directorio.is_dir():
                continue
            for ruta in sorted(directorio.iterdir(), key=lambda p: p.name):
                if not ruta.is_file() or ruta.suffix != _EXTENSION_ENTIDAD:
                    continue  # Markdown y otros formatos NO son autoridad (HC-8)
                _verificar_contencion(ruta, raiz)
                entidad, refs = _parsear_entidad(ruta, montaje.namespace, familia, defaults)
                if entidad.identidad in indice:
                    raise ErrorEntidadDuplicada("DUPLICADA", str(entidad.identidad))
                indice[entidad.identidad] = entidad
                entidades.append(entidad)
                if refs:
                    referencias[entidad.identidad] = refs

    _validar_referencias(indice, referencias)

    politica_efectiva = politica if politica is not None else politica_publica()
    return construir_resolutor(entidades, politica=politica_efectiva)
