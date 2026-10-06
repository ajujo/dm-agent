"""Loader determinista y read-only del catálogo SRD-lite (R3 W1).

`cargar_catalogo(raiz)` lee los **tres JSON** del directorio de catálogo y devuelve un
`Catalogo` validado. No escribe (0 bytes), no repara, no cachea, no contacta la red y
**no** cae a un catálogo vacío ante un fallo: cualquier problema es un `ErrorCatalogo`.

Formato en disco (contrato W1/W2):

- `clases.json` = ``{"version_schema": 1, "fuente": {...}, "clases": [...]}``.
- `especies.json` = ``{"especies": [...]}``.
- `trasfondos.json` = ``{"trasfondos": [...]}``.

La metadata de fuente vive **una sola vez**, en `clases.json` (a nivel de catálogo, F-6):
las entradas de las tres listas no llevan `fuente` y `extra="forbid"` lo garantiza. El
directorio por defecto es `compendio/srd_5.2.1`, que W2 materializará con el subconjunto
H2; en W1 solo existen los artefactos de fuente de W0.
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from dm_agent.esquemas.catalogo import (
    Catalogo,
    EntradaClase,
    EntradaEspecie,
    EntradaTrasfondo,
)

#: Nombres de fichero del catálogo. Contrato con W2.
FICHERO_CLASES = "clases.json"
FICHERO_ESPECIES = "especies.json"
FICHERO_TRASFONDOS = "trasfondos.json"

#: `parents[3]`: `personaje/` → `dm_agent/` → `src/` → raíz del repositorio.
RUTA_CATALOGO_DEFECTO: Path = Path(__file__).resolve().parents[3] / "compendio" / "srd_5.2.1"


class ErrorCatalogo(Exception):
    """El catálogo no existe, no se puede leer o no cumple su contrato de forma."""


def _leer_json(ruta: Path) -> object:
    """Lee `ruta` como JSON traduciendo cualquier fallo a `ErrorCatalogo`.

    `UnicodeDecodeError` entra en el mismo error que `JSONDecodeError`: el error de
    dominio es "no puedo leer esto", y el tipo de excepción de Python es un detalle.
    """
    if not ruta.is_file():
        raise ErrorCatalogo(f"falta el fichero de catálogo: {ruta}")
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ErrorCatalogo(f"JSON inválido en {ruta}: {e}") from e
    except UnicodeDecodeError as e:
        raise ErrorCatalogo(f"contenido no decodificable como UTF-8 en {ruta}: {e}") from e
    except OSError as e:
        raise ErrorCatalogo(f"no se pudo leer {ruta}: {e}") from e


def _campo(crudo: object, clave: str, ruta: Path) -> object:
    """Extrae `clave` de un documento JSON objeto, o falla con contexto."""
    if not isinstance(crudo, dict) or clave not in crudo:
        raise ErrorCatalogo(f"{ruta}: se esperaba un objeto JSON con la clave {clave!r} y no está")
    return crudo[clave]


def validar_referencias_equipo(catalogo: Catalogo) -> list[str]:
    """Problemas de referencia intrínsecos del equipo inicial (vacío si no hay).

    Hoy R3 no tiene catálogo de objetos: el paquete de cada clase **es** el conjunto de
    referencia, así que la única ambigüedad posible es un `objeto_id` repetido dentro del
    mismo paquete. No es mecánica de equipo (eso es R4-04): solo unicidad de identidad.
    """
    problemas: list[str] = []
    for clase in catalogo.clases:
        vistos: set[str] = set()
        for item in clase.paquete_creacion.equipo_inicial:
            if item.objeto_id in vistos:
                problemas.append(
                    f"clase {clase.id!r}: objeto_id {item.objeto_id!r} repetido en equipo_inicial"
                )
            vistos.add(item.objeto_id)
    return problemas


def cargar_catalogo(raiz: Path = RUTA_CATALOGO_DEFECTO) -> Catalogo:
    """Carga y valida el catálogo de `raiz`. Determinista y read-only.

    Raises:
        ErrorCatalogo: falta un fichero, el JSON es ilegible, falta la metadata de fuente
            o el documento no cumple el esquema (incluida versión no entendida, IDs
            duplicados o referencias de equipo repetidas).
    """
    ruta_clases = raiz / FICHERO_CLASES
    ruta_especies = raiz / FICHERO_ESPECIES
    ruta_trasfondos = raiz / FICHERO_TRASFONDOS

    crudo_clases = _leer_json(ruta_clases)
    crudo_especies = _leer_json(ruta_especies)
    crudo_trasfondos = _leer_json(ruta_trasfondos)

    combinado = {
        "version_schema": _campo(crudo_clases, "version_schema", ruta_clases),
        "fuente": _campo(crudo_clases, "fuente", ruta_clases),
        "clases": _campo(crudo_clases, "clases", ruta_clases),
        "especies": _campo(crudo_especies, "especies", ruta_especies),
        "trasfondos": _campo(crudo_trasfondos, "trasfondos", ruta_trasfondos),
    }
    try:
        catalogo = Catalogo.model_validate(combinado)
    except ValidationError as e:
        raise ErrorCatalogo(f"catálogo inválido en {raiz}: {e}") from e

    problemas = validar_referencias_equipo(catalogo)
    if problemas:
        raise ErrorCatalogo(f"referencias de equipo inválidas en {raiz}: " + "; ".join(problemas))
    return catalogo


def _conocidos(ids: list[str]) -> str:
    return str(sorted(ids))


def obtener_clase(catalogo: Catalogo, clase_id: str) -> EntradaClase:
    """Devuelve la clase con ese id o `ErrorCatalogo` si no existe."""
    for clase in catalogo.clases:
        if clase.id == clase_id:
            return clase
    raise ErrorCatalogo(
        f"clase desconocida: {clase_id!r}; conocidas: {_conocidos([c.id for c in catalogo.clases])}"
    )


def obtener_especie(catalogo: Catalogo, especie_id: str) -> EntradaEspecie:
    """Devuelve la especie con ese id o `ErrorCatalogo` si no existe."""
    for especie in catalogo.especies:
        if especie.id == especie_id:
            return especie
    raise ErrorCatalogo(
        f"especie desconocida: {especie_id!r}; conocidas: "
        f"{_conocidos([e.id for e in catalogo.especies])}"
    )


def obtener_trasfondo(catalogo: Catalogo, trasfondo_id: str) -> EntradaTrasfondo:
    """Devuelve el trasfondo con ese id o `ErrorCatalogo` si no existe."""
    for trasfondo in catalogo.trasfondos:
        if trasfondo.id == trasfondo_id:
            return trasfondo
    raise ErrorCatalogo(
        f"trasfondo desconocido: {trasfondo_id!r}; conocidos: "
        f"{_conocidos([t.id for t in catalogo.trasfondos])}"
    )
