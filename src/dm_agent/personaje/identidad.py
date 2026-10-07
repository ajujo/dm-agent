"""Identidad canónica de personaje: IDs ↔ display desde el catálogo (R3 W3).

R3-A1: para personajes R3, `clase_id`/`especie_id`/`trasfondo_id` son la **autoridad**
y `clase`/`raza`/`trasfondo` son proyección derivada del catálogo. Este módulo es la
**única** autoridad semántica de esa correspondencia: no se duplican mapas hardcodeados
(`wizard → Mago`) ni validadores con criterios ligeramente distintos en cada tool.

Legacy (R3-A2): un `*_id` ausente es compatibilidad. El display libre se conserva tal
cual y **no** se infiere ningún ID a partir del texto (sin fuzzy match, sin migración
automática). Un `*_id` presente pero ausente del catálogo falla; no cae a texto libre.

La creación (W4) y `personaje.crear` (W6) reutilizarán este mismo validador.
"""

from __future__ import annotations

import re
import unicodedata

from dm_agent.esquemas.catalogo import Catalogo
from dm_agent.esquemas.ficha import Ficha

#: Pares (campo ID canónico, campo display derivado) que fija R3-A1.
PARES_IDENTIDAD: tuple[tuple[str, str], ...] = (
    ("clase_id", "clase"),
    ("especie_id", "raza"),
    ("trasfondo_id", "trasfondo"),
)

#: Forma de un `personaje_id` explícito (F-7): slug ASCII de 1 a 64 caracteres.
_PATRON_PERSONAJE_ID = re.compile(r"^[a-z0-9_]{1,64}$")


class NombreNoDerivable(Exception):
    """El `nombre` no permite derivar un `personaje_id` (slug vacío).

    Obliga a aportar `personaje_id` explícito; nunca se inventa un sufijo aleatorio.
    """


class PersonajeIdInvalido(Exception):
    """Un `personaje_id` explícito no cumple `^[a-z0-9_]{1,64}$`."""


def _sin_diacriticos(texto: str) -> str:
    """Elimina las marcas diacríticas tras normalizar NFKD (F-7)."""
    descompuesto = unicodedata.normalize("NFKD", texto)
    return "".join(caracter for caracter in descompuesto if not unicodedata.combining(caracter))


def generar_personaje_id(nombre: str) -> str:
    """Deriva un `personaje_id` determinista de `nombre` (F-7).

    Normaliza NFKD, elimina diacríticos, pasa a minúsculas, sustituye todo carácter fuera
    de `[a-z0-9]` por `_`, colapsa `_` repetidos y recorta los extremos. Sin `mtime`,
    timestamp ni aleatoriedad.

    Raises:
        NombreNoDerivable: si el resultado es vacío; exige `personaje_id` explícito.
    """
    base = _sin_diacriticos(nombre).lower()
    slug = re.sub(r"[^a-z0-9]+", "_", base).strip("_")
    if not slug:
        raise NombreNoDerivable(
            f"no se pudo derivar un personaje_id de {nombre!r}; aporta 'personaje_id' explícito"
        )
    return slug


def validar_personaje_id(candidato: str) -> str:
    """Valida un `personaje_id` explícito contra `^[a-z0-9_]{1,64}$` (F-7).

    Raises:
        PersonajeIdInvalido: si no cumple el patrón.
    """
    if not _PATRON_PERSONAJE_ID.match(candidato):
        raise PersonajeIdInvalido(
            f"personaje_id inválido: {candidato!r}; se exige ^[a-z0-9_]{{1,64}}$"
        )
    return candidato


def _nombres_por_id(catalogo: Catalogo) -> dict[str, dict[str, str]]:
    """Mapa `campo_id -> {id: nombre}` derivado del catálogo. Único origen."""
    return {
        "clase_id": {clase.id: clase.nombre for clase in catalogo.clases},
        "especie_id": {especie.id: especie.nombre for especie in catalogo.especies},
        "trasfondo_id": {trasfondo.id: trasfondo.nombre for trasfondo in catalogo.trasfondos},
    }


def nombre_canonico(catalogo: Catalogo, id_field: str, id_valor: str) -> str | None:
    """Nombre de display canónico de `id_valor` para `id_field`, o `None` si no existe."""
    return _nombres_por_id(catalogo).get(id_field, {}).get(id_valor)


def validar_identidad_canonica(ficha: Ficha, catalogo: Catalogo) -> list[str]:
    """Errores de identidad canónica de `ficha` contra `catalogo` (vacío si todo casa).

    Para cada `*_id` presente: debe existir en el catálogo y el display debe igualar su
    `nombre`. Un `*_id` ausente no se valida (legacy). Devuelve mensajes legibles.
    """
    errores: list[str] = []
    nombres_por_id = _nombres_por_id(catalogo)
    for id_field, display_field in PARES_IDENTIDAD:
        id_valor = getattr(ficha, id_field)
        if id_valor is None:
            continue
        nombres = nombres_por_id[id_field]
        if id_valor not in nombres:
            errores.append(f"{id_field} desconocido: {id_valor!r} no está en el catálogo")
            continue
        esperado = nombres[id_valor]
        obtenido = getattr(ficha, display_field)
        if obtenido != esperado:
            errores.append(
                f"{id_field}={id_valor!r} exige {display_field}={esperado!r} y viene {obtenido!r}"
            )
    return errores
