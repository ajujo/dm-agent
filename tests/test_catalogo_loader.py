"""R3 W1 — loader del catálogo SRD-lite (`cargar_catalogo`).

El loader es **determinista y read-only**: lee los tres JSON del directorio de catálogo,
valida la forma y devuelve un `Catalogo`. No escribe, no repara, no contacta la red y no
cae a un catálogo vacío. Los fixtures son sintéticos (viven en `tmp_path`), no el
conjunto H2, que materializa W2.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from dm_agent.personaje.catalogo import (
    RUTA_CATALOGO_DEFECTO,
    ErrorCatalogo,
    cargar_catalogo,
    obtener_clase,
    obtener_especie,
    obtener_trasfondo,
    validar_referencias_equipo,
)

# -- fixtures sintéticos ------------------------------------------------------- #


def _fuente() -> dict[str, str]:
    return {
        "sistema": "srd_test",
        "version": "5.2.1",
        "licencia": "CC-BY-4.0",
        "atribucion": "Fuente sintética de test",
        "idioma": "es",
    }


def _atributos() -> dict[str, int]:
    return {
        "fuerza": 10,
        "destreza": 10,
        "constitucion": 10,
        "inteligencia": 10,
        "sabiduria": 10,
        "carisma": 10,
    }


def _item(objeto_id: str = "objeto_a", **kw: object) -> dict[str, object]:
    base: dict[str, object] = {
        "objeto_id": objeto_id,
        "nombre": "Objeto A",
        "cantidad": 1,
        "equipado": False,
    }
    base.update(kw)
    return base


def _paquete(**kw: object) -> dict[str, object]:
    base: dict[str, object] = {
        "equipo_inicial": [_item()],
        "ca_base_equipo": 10,
        "tope_destreza": 10,
        "escudo": 0,
        "sugerencia_atributos": _atributos(),
    }
    base.update(kw)
    return base


def _clase(id_: str = "clase_x", **kw: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": id_,
        "nombre": "Clase X",
        "descripcion": "Una clase de prueba.",
        "dado_golpe": 8,
        "es_lanzador": False,
        "paquete_creacion": _paquete(),
    }
    base.update(kw)
    return base


def _especie(id_: str = "especie_y") -> dict[str, object]:
    return {"id": id_, "nombre": "Especie Y", "descripcion": "Una especie de prueba."}


def _trasfondo(id_: str = "trasfondo_z") -> dict[str, object]:
    return {"id": id_, "nombre": "Trasfondo Z", "descripcion": "Un trasfondo de prueba."}


def _datos(**overrides: object) -> dict[str, dict[str, object]]:
    """Los tres documentos JSON tal como van a disco."""
    base: dict[str, dict[str, object]] = {
        "clases": {
            "version_schema": 1,
            "fuente": _fuente(),
            "clases": [_clase()],
        },
        "especies": {"especies": [_especie()]},
        "trasfondos": {"trasfondos": [_trasfondo()]},
    }
    base.update(overrides)
    return base


def _escribir(raiz: Path, datos: dict[str, dict[str, object]]) -> None:
    for clave, fichero in (
        ("clases", "clases.json"),
        ("especies", "especies.json"),
        ("trasfondos", "trasfondos.json"),
    ):
        (raiz / fichero).write_text(json.dumps(datos[clave]), encoding="utf-8")


def _huella(raiz: Path) -> str:
    digest = hashlib.sha256()
    for ruta in sorted(raiz.rglob("*")):
        digest.update(str(ruta.relative_to(raiz)).encode())
        if ruta.is_file():
            digest.update(ruta.read_bytes())
    return digest.hexdigest()


# -- lectura feliz ------------------------------------------------------------- #


def test_cargar_catalogo_feliz(tmp_path: Path) -> None:
    _escribir(tmp_path, _datos())
    catalogo = cargar_catalogo(tmp_path)
    assert catalogo.version_schema == 1
    assert catalogo.fuente.sistema == "srd_test"
    assert catalogo.fuente.licencia == "CC-BY-4.0"
    assert [e.id for e in catalogo.clases] == ["clase_x"]
    assert [e.id for e in catalogo.especies] == ["especie_y"]
    assert [e.id for e in catalogo.trasfondos] == ["trasfondo_z"]


def test_ruta_catalogo_defecto_es_compendio_srd(tmp_path: Path) -> None:
    assert RUTA_CATALOGO_DEFECTO.name == "srd_5.2.1"
    assert RUTA_CATALOGO_DEFECTO.parent.name == "compendio"


# -- errores del loader -------------------------------------------------------- #


def test_falta_archivo(tmp_path: Path) -> None:
    _escribir(tmp_path, _datos())
    (tmp_path / "especies.json").unlink()
    with pytest.raises(ErrorCatalogo):
        cargar_catalogo(tmp_path)


def test_json_malformado(tmp_path: Path) -> None:
    _escribir(tmp_path, _datos())
    (tmp_path / "clases.json").write_text("{ no es json", encoding="utf-8")
    with pytest.raises(ErrorCatalogo):
        cargar_catalogo(tmp_path)


def test_sin_metadata_de_fuente(tmp_path: Path) -> None:
    datos = _datos()
    del datos["clases"]["fuente"]
    _escribir(tmp_path, datos)
    with pytest.raises(ErrorCatalogo):
        cargar_catalogo(tmp_path)


def test_version_schema_incorrecta(tmp_path: Path) -> None:
    datos = _datos()
    datos["clases"]["version_schema"] = 2
    _escribir(tmp_path, datos)
    with pytest.raises(ErrorCatalogo):
        cargar_catalogo(tmp_path)


def test_id_duplicado(tmp_path: Path) -> None:
    datos = _datos()
    datos["clases"]["clases"] = [_clase(id_="dup"), _clase(id_="dup")]
    _escribir(tmp_path, datos)
    with pytest.raises(ErrorCatalogo):
        cargar_catalogo(tmp_path)


def test_objeto_id_duplicado(tmp_path: Path) -> None:
    datos = _datos()
    datos["clases"]["clases"] = [
        _clase(paquete_creacion=_paquete(equipo_inicial=[_item("repetido"), _item("repetido")]))
    ]
    _escribir(tmp_path, datos)
    with pytest.raises(ErrorCatalogo):
        cargar_catalogo(tmp_path)


# -- acceso por id ------------------------------------------------------------- #


def test_obtener_clase_encontrada(tmp_path: Path) -> None:
    _escribir(tmp_path, _datos())
    catalogo = cargar_catalogo(tmp_path)
    assert obtener_clase(catalogo, "clase_x").nombre == "Clase X"


def test_obtener_clase_desconocida(tmp_path: Path) -> None:
    _escribir(tmp_path, _datos())
    catalogo = cargar_catalogo(tmp_path)
    with pytest.raises(ErrorCatalogo):
        obtener_clase(catalogo, "no_existe")


def test_obtener_especie_encontrada(tmp_path: Path) -> None:
    _escribir(tmp_path, _datos())
    catalogo = cargar_catalogo(tmp_path)
    assert obtener_especie(catalogo, "especie_y").nombre == "Especie Y"


def test_obtener_especie_desconocida(tmp_path: Path) -> None:
    _escribir(tmp_path, _datos())
    catalogo = cargar_catalogo(tmp_path)
    with pytest.raises(ErrorCatalogo):
        obtener_especie(catalogo, "no_existe")


def test_obtener_trasfondo_encontrada(tmp_path: Path) -> None:
    _escribir(tmp_path, _datos())
    catalogo = cargar_catalogo(tmp_path)
    assert obtener_trasfondo(catalogo, "trasfondo_z").nombre == "Trasfondo Z"


def test_obtener_trasfondo_desconocido(tmp_path: Path) -> None:
    _escribir(tmp_path, _datos())
    catalogo = cargar_catalogo(tmp_path)
    with pytest.raises(ErrorCatalogo):
        obtener_trasfondo(catalogo, "no_existe")


# -- validación de referencias de equipo --------------------------------------- #


def test_validar_referencias_equipo_sin_problemas(tmp_path: Path) -> None:
    _escribir(tmp_path, _datos())
    catalogo = cargar_catalogo(tmp_path)
    assert validar_referencias_equipo(catalogo) == []


def test_validar_referencias_equipo_detecta_repetido(tmp_path: Path) -> None:
    _escribir(tmp_path, _datos())
    catalogo = cargar_catalogo(tmp_path)
    clase = catalogo.clases[0].model_copy(
        update={
            "paquete_creacion": catalogo.clases[0].paquete_creacion.model_copy(
                update={
                    "equipo_inicial": [
                        catalogo.clases[0].paquete_creacion.equipo_inicial[0],
                        catalogo.clases[0].paquete_creacion.equipo_inicial[0],
                    ]
                }
            )
        }
    )
    catalogo_con_duplicado = catalogo.model_copy(update={"clases": [clase]})
    problemas = validar_referencias_equipo(catalogo_con_duplicado)
    assert problemas


# -- pureza: el loader no escribe ---------------------------------------------- #


def test_cargar_catalogo_no_escribe(tmp_path: Path) -> None:
    _escribir(tmp_path, _datos())
    antes = _huella(tmp_path)
    cargar_catalogo(tmp_path)
    cargar_catalogo(tmp_path)
    assert _huella(tmp_path) == antes
