"""R1-01 §16.1 — esquema `Campaña` (unidad).

El contenedor de campaña es el primer fichero del repo whose `version_schema` se
valida de verdad: los cinco esquemas previos (`Ficha:63`, `EstadoPartida:36`,
`Evento:40`, `CombateNarrativo:53`, `EntidadBase:30`) aceptan cualquier entero, así
que una campaña escrita por una versión futura se reinterpreta como v1 y se corrompe
en silencio. Aquí el gate vive en el propio esquema, de modo que lo aplican a la vez
la lectura (`GestorEstado.cargar_campaña`) y la escritura
(`GestorTransiciones._validar`, que hace round-trip del texto).

Los seis casos de §16.1: defaults y versión · `extra="forbid"` · cadenas en blanco ·
versión 2 y 0 rechazadas nombrando la migración · round-trip del serializador único ·
`creado_en` ISO-8601 en UTC.
"""

from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from dm_agent.esquemas import VERSION_ESQUEMA_CAMPAÑA, Campaña
from dm_agent.estado.gestor import texto_meta_persistido

DATOS = {"id": "campana_demo", "nombre": "La cueva del crystal"}


def test_campana_existe_con_cuatro_campos_y_version_uno() -> None:
    """C-3: exactamente 4 campos y `VERSION_ESQUEMA_CAMPAÑA == 1`.

    Cuatro y no más: §5.2 justifica cada dato omitido porque ya tiene dueño. Un campo
    sin escritor y sin lector sería la creación parcial que el ticket combate.
    """
    assert VERSION_ESQUEMA_CAMPAÑA == 1
    assert set(Campaña.model_fields) == {"id", "nombre", "creado_en", "version_schema"}
    campaña = Campaña(**DATOS)
    assert campaña.id == "campana_demo"
    assert campaña.nombre == "La cueva del crystal"
    assert campaña.version_schema == VERSION_ESQUEMA_CAMPAÑA


def test_extra_forbid_rechaza_un_campo_desconocido() -> None:
    """Un `aventura_activa_id` escrito a mano no puede colarse como metadato.

    R1-02 introducirá ese dato con su propio validador y su bump de versión; con
    `extra="allow"` alguien lo escribiría hoy contra v1 y `cargar_campaña` lo leería
    sin validarlo.
    """
    with pytest.raises(ValidationError):
        Campaña(**DATOS, aventura_activa_id="av_1")


@pytest.mark.parametrize("campo", ["id", "nombre"])
def test_id_y_nombre_no_pueden_ir_en_blanco(campo: str) -> None:
    """`CadenaNoVacia` rechaza vacío y también solo espacios."""
    with pytest.raises(ValidationError):
        Campaña(**{**DATOS, campo: ""})
    with pytest.raises(ValidationError):
        Campaña(**{**DATOS, campo: "   "})


@pytest.mark.parametrize("version", [2, 0])
def test_una_version_que_no_se_entiende_aborta_nombrando_la_migracion(version: int) -> None:
    """§12: se rechaza cualquier valor ≠ 1, no solo > 1.

    Un 2 en disco no es "una campaña un poco más nueva": es un formato que no sabemos
    interpretar, y releerlo como v1 corrompe en silencio. El mensaje nombra la
    migración porque es la única acción posible.
    """
    with pytest.raises(ValidationError, match="migración"):
        Campaña(**DATOS, version_schema=version)


def test_el_round_trip_del_serializador_devuelve_el_mismo_texto() -> None:
    """§5.3: `texto_meta_persistido` es el contrato, no un helper de formato.

    El pendiente huella un texto y `reparar` lo compara byte a byte contra el disco.
    Si la ruta que valida y la que escriben serializaran por separado, la huella nunca
    coincidiría y `reparar` descartaría transiciones sanas perdiendo su evento.
    """
    campaña = Campaña(**DATOS)
    texto = texto_meta_persistido(campaña)
    assert Campaña.model_validate_json(texto) == campaña
    assert texto_meta_persistido(Campaña.model_validate_json(texto)) == texto


def test_creado_en_es_iso_8601_en_utc() -> None:
    """El sello se persiste como string ISO-8601 con zona, como `Evento.timestamp`."""
    campaña = Campaña(**DATOS)
    sello = datetime.fromisoformat(campaña.creado_en)
    assert sello.tzinfo is not None
    assert sello.utcoffset().total_seconds() == 0


@pytest.mark.parametrize("id_rechazable", ["../evil", "/abs/x", "campana/sub", ".", "..", " /x"])
def test_un_id_que_no_es_nombre_de_directorio_se_rechaza(id_rechazable: str) -> None:
    """Un `id` que no puede ser un nombre de directorio no es un `id`.

    El `id` es un componente de ruta: todas las rutas de la campaña salen de él. Antes de este
    validador `Campaña(id="../evil")` construía bien —solo pedía texto no vacío— y el destino
    calculado por el dueño salía del contenedor: ejecutado, `ruta_meta("../evil")` devolvía
    `<raiz>/campañas/../evil/meta.json` y `ruta_meta("/abs/x")`, `<raiz>/abs…`, o sea `<raiz>`
    absoluto. Un identificador con separadores no identifica una campaña, describe un camino.

    El criterio es el mismo que ya aplica el conmutador al otro segmento que se convierte en
    ruta, el `nombre_archivo` de `_ruta_del_escritor`. Aquí se comprueba en el **esquema**, que es
    donde se declara la forma del dato; el contraste `id` contra el directorio donde vive lo hace
    `cargar_campaña` (`test_cargar_campaña_rechaza_un_id...`), y es otro control: ese mira un
    fichero que ya está en disco, este mira una construcción.
    """
    with pytest.raises(ValidationError, match="nombre simple"):
        Campaña(**{**DATOS, "id": id_rechazable})


@pytest.mark.parametrize("creado_en", ["ayer", "2026-09-12", "2026/09/12 14:03:11", "14:03"])
def test_un_creado_en_sin_zona_o_sin_formato_se_rechaza(creado_en: str) -> None:
    """El `default_factory` no es una validación: lo que trae el disco también se valida.

    `"2026-09-12"` es ISO-8601 **sin zona**, y `datetime.fromisoformat` lo parsea: sin el control
    de zona, un `meta.json` escrito a mano con esa fecha se cargaba como campaña válida y el
    `creado_en` dejaba de ser ordenable. Un valor ilegible no es un metadato desfasado, es un
    fichero que no se entiende, y el error lo dice con el valor delante.
    """
    with pytest.raises(ValidationError, match="creado_en"):
        Campaña(**{**DATOS, "creado_en": creado_en})


def test_un_creado_en_con_desplazamiento_no_utc_se_acepta() -> None:
    """El control es de **zona**, no de UTC: no nos inventamos una política que nadie escribió.

    Lo que se persiste es UTC, pero una campaña cuyo `creado_en` traiga `+02:00` es interpretable y
    ordenable, y rechazarla sería convertir una preferencia de serialización en una condición de
    validez del dato. Este test existe para que nadie "endurezca" el validador sin pensarlo.
    """
    assert Campaña(**{**DATOS, "creado_en": "2026-09-12T16:03:11+02:00"}).creado_en.endswith(
        "+02:00"
    )


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
