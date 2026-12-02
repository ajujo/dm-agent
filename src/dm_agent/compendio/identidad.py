"""Identidad canónica del compendio (R4-W0-A).

Materializa el contrato congelado HC-2/C7: la identidad es la tupla
``(namespace, kind, local_id)``, con serialización textual determinista
``namespace:kind:local_id``. La identidad **no** contiene ruta, capa, orden de carga ni
nombre Markdown.

Frontera de normalización (una sola): construir/parsear la identidad valida cada
componente y deja el objeto canónico. Igualdad, hash y serialización no renormalizan.
La validación **rechaza**, no transforma: no hay *case folding* ni plegado Unicode de
componentes (los componentes son slugs ASCII en minúsculas).

Este slice vive únicamente de la stdlib; no consulta el catálogo ni el filesystem.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from dm_agent.compendio.errores import ErrorIdentidad

#: Forma de un componente canónico: slug ASCII en minúsculas que empieza por letra.
_SLUG = re.compile(r"^[a-z][a-z0-9_]*$")

#: Namespace de la capa built-in/SRD. Un ID desnudo R3 resuelve aquí (HC-2).
NAMESPACE_SRD = "srd"


def _validar_componente(campo: str, valor: str) -> str:
    """Valida un componente de identidad y lo devuelve sin transformar.

    Args:
        campo: nombre del componente (``namespace``/``kind``/``local_id``) para el error.
        valor: el valor a validar.

    Returns:
        El mismo ``valor`` si es canónico.

    Raises:
        ErrorIdentidad: con código ``COMPONENTE_INVALIDO`` si no es una cadena, está
            vacío, contiene ``:`` o no es un slug ASCII en minúsculas.
    """
    if not isinstance(valor, str):
        raise ErrorIdentidad("COMPONENTE_INVALIDO", valor, f"`{campo}` debe ser una cadena")
    if valor == "":
        raise ErrorIdentidad("COMPONENTE_INVALIDO", valor, f"`{campo}` no puede estar vacío")
    if ":" in valor:
        raise ErrorIdentidad(
            "COMPONENTE_INVALIDO", valor, f"`{campo}` no puede contener el separador ':'"
        )
    if not _SLUG.match(valor):
        raise ErrorIdentidad(
            "COMPONENTE_INVALIDO",
            valor,
            f"`{campo}` debe ser un slug ASCII en minúsculas (^[a-z][a-z0-9_]*$)",
        )
    return valor


@dataclass(frozen=True, order=True)
class IdentidadCanonica:
    """Identidad lógica canónica ``(namespace, kind, local_id)``.

    Es un value object inmutable: la igualdad y el hash derivan solo de la tupla
    canónica, y el orden (``order=True``) es determinista para clasificaciones
    estables. La construcción valida y rechaza componentes no canónicos.

    Attributes:
        namespace: capa/fuente (p. ej. ``srd``; campaña ``campaign_<componente>``).
        kind: token de contenido canónico (p. ej. ``clase``).
        local_id: identificador local del slug dentro de ``(namespace, kind)``.
    """

    namespace: str
    kind: str
    local_id: str

    def __post_init__(self) -> None:
        _validar_componente("namespace", self.namespace)
        _validar_componente("kind", self.kind)
        _validar_componente("local_id", self.local_id)

    def __str__(self) -> str:
        """Serializa la identidad de forma canónica: ``namespace:kind:local_id``."""
        return f"{self.namespace}:{self.kind}:{self.local_id}"

    @classmethod
    def parse(cls, texto: str) -> IdentidadCanonica:
        """Parsea una identidad canónica desde su serialización textual.

        Args:
            texto: cadena con exactamente dos separadores ``:``.

        Returns:
            La identidad canónica correspondiente.

        Raises:
            ErrorIdentidad: con código ``MALFORMADA`` si no hay tres segmentos, o
                ``COMPONENTE_INVALIDO`` si algún componente no es canónico.
        """
        if not isinstance(texto, str):
            raise ErrorIdentidad("MALFORMADA", texto, "se esperaba una cadena")
        partes = texto.split(":")
        if len(partes) != 3:
            raise ErrorIdentidad(
                "MALFORMADA", texto, "se esperaba namespace:kind:local_id (dos separadores ':')"
            )
        return cls(*partes)


def _sin_diacriticos(texto: str) -> str:
    """Elimina marcas diacríticas tras normalizar NFKD (determinista, sin locale)."""
    descompuesto = unicodedata.normalize("NFKD", texto)
    return "".join(caracter for caracter in descompuesto if not unicodedata.combining(caracter))


def slug_componente(texto: str) -> str:
    """Deriva el componente canónico de namespace de campaña (HC-3/C2).

    Regla determinista: NFKD, sin diacríticos, minúsculas ASCII, todo carácter fuera
    de ``[a-z0-9]`` se colapsa a ``_`` y se recortan los ``_`` de los extremos. No es
    una utilidad genérica: existe solo porque el contrato congelado exige un namespace
    de campaña canónico ``campaign_<componente>``. No se importa
    ``personaje.generar_personaje_id`` (propiedad de R3 y con otra semántica).

    La normalización puede ser *lossy*; las colisiones de namespace se resuelven
    fail-closed en la frontera namespace↔raíz (§6.1), no aquí.

    Args:
        texto: valor de entrada (típicamente ``Campaña.id``).

    Returns:
        El componente normalizado; puede ser la cadena vacía si no queda ningún
        carácter ``[a-z0-9]``.
    """
    base = _sin_diacriticos(texto).lower()
    return re.sub(r"[^a-z0-9]+", "_", base).strip("_")


def namespace_campana(campana_id: str) -> str:
    """Namespace canónico de una campaña: ``campaign_<slug_componente(id)>``.

    Args:
        campana_id: identidad canónica de campaña (``Campaña.id``).

    Returns:
        El namespace de la capa de campaña.
    """
    return f"campaign_{slug_componente(campana_id)}"
