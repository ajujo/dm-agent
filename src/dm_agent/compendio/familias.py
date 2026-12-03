"""Familias tipadas del compendio (R4-W0-B).

Materializa HC-1/HC-5/C3 en su nivel de boundary de datos: `kind` es **contenido
canónico** (componente de identidad) y `directorio` es una **pista de almacenamiento**
validada por coherencia en el loader. La familia NO es una segunda autoridad de `kind`:
el `kind` de una entidad lo declara su contenido; este registro solo dice qué modelo
tipado valida ese `kind` y bajo qué agrupación física se espera encontrarlo.

El registro es estático e inmutable (sin registro dinámico ni last-wins). Reutiliza los
modelos R3 (`esquemas/catalogo.py`); no crea copias.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from pydantic import BaseModel

from dm_agent.esquemas.catalogo import (
    EntradaClase,
    EntradaConjuro,
    EntradaEspecie,
    EntradaObjeto,
    EntradaRasgo,
    EntradaTrasfondo,
)


@dataclass(frozen=True)
class FamiliaRegistrada:
    """Boundary tipado de una familia de compendio.

    Attributes:
        kind: token canónico de contenido (singular); es identidad, no ruta.
        directorio: agrupación física esperada; pista de almacenamiento, no identidad.
        modelo: modelo tipado que valida el payload de la entidad (``extra="forbid"``).
    """

    kind: str
    directorio: str
    modelo: type[BaseModel]


#: Registro estático de familias R3 y R4. Inmutable: no hay registro dinámico ni last-wins.
REGISTRO_FAMILIAS: Mapping[str, FamiliaRegistrada] = MappingProxyType(
    {
        "clase": FamiliaRegistrada("clase", "clases", EntradaClase),
        "especie": FamiliaRegistrada("especie", "especies", EntradaEspecie),
        "trasfondo": FamiliaRegistrada("trasfondo", "trasfondos", EntradaTrasfondo),
        "objeto": FamiliaRegistrada("objeto", "objetos", EntradaObjeto),
        "conjuro": FamiliaRegistrada("conjuro", "conjuros", EntradaConjuro),
        "rasgo": FamiliaRegistrada("rasgo", "rasgos", EntradaRasgo),
    }
)


def familia_por_kind(kind: str) -> FamiliaRegistrada | None:
    """Devuelve la familia registrada para ``kind``, o ``None`` si no está registrado.

    La ausencia se devuelve como ``None`` para que la validación fail-closed (y su
    error) pertenezca al loader, no a este boundary de datos.
    """
    return REGISTRO_FAMILIAS.get(kind)
