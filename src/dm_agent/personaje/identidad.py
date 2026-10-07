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

from dm_agent.esquemas.catalogo import Catalogo
from dm_agent.esquemas.ficha import Ficha

#: Pares (campo ID canónico, campo display derivado) que fija R3-A1.
PARES_IDENTIDAD: tuple[tuple[str, str], ...] = (
    ("clase_id", "clase"),
    ("especie_id", "raza"),
    ("trasfondo_id", "trasfondo"),
)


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
