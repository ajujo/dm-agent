"""FASE 0 read-only (W8a): ZERO WRITES en válidos e inválidos, sin BEGIN ni ejecución.

Autoridad: kernel R1-05 NK11.1/NK11.5 (`INVALID REQUEST ⇒ ZERO WRITES`); PLAN §W8a
(`tests/test_fase0_readonly.py`, §A14). El testigo es **fuerte**: inventario
byte-a-byte (ruta, tamaño, `sha256`, `mtime_ns`; incluye directorios) del árbol
productivo antes y después de la FASE 0, para casos válidos e inválidos, y sobre
tools **reales** (consecuencia/exploracion/escena) leídas sin instanciarlas.
"""

from __future__ import annotations

import builtins
import hashlib
import inspect
import os
from pathlib import Path
from typing import Any

import pytest

from dm_agent.herramientas import consecuencia, escena, exploracion
from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.registro import (
    HerramientaNoRegistrada,
    RegistroHerramientas,
)
from dm_agent.herramientas.validacion_schema import validar_argumentos_herramienta
from tests._r1_05_harness import storage


class _Portadora:
    """Portadora read-only de un `schema`; nunca se ejecuta desde la FASE 0."""

    requiere: list[str] = []
    modifica: list[str] = []

    def __init__(self, nombre: str, schema: dict[str, Any]) -> None:
        self.nombre = nombre
        self.descripcion = ""
        self.schema = schema
        self.ejecuciones = 0

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        self.ejecuciones += 1
        return ResultadoHerramienta(ok=True)


_SCHEMA_FALSA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "campana_id": {"type": "string"},
        "modo": {"type": "string", "enum": ["a", "b"]},
    },
    "required": ["campana_id"],
    "additionalProperties": False,
}

#: Casos inválidos para `_SCHEMA_FALSA` (bloque A): todos deben ser fail-closed.
_CASOS_INVALIDOS: list[tuple[str, dict[str, Any]]] = [
    ("required_ausente", {}),
    ("propiedad_adicional", {"campana_id": "A", "extra": 1}),
    ("tipo_erroneo", {"campana_id": 7}),
    ("enum_invalido", {"campana_id": "A", "modo": "c"}),
]


# --------------------------------------------------------------------------- #
# Inventario byte-a-byte
# --------------------------------------------------------------------------- #

FICHEROS_FIXTURE = (
    storage.ARCHIVO_ESTADO,
    storage.ARCHIVO_EVENTOS,
    storage.ARCHIVO_SESION,
    storage.ARCHIVO_NARRATIVA,
)


def _crear_campana_con_fixtures(raiz: Path, campana_id: str = "campana_w8a") -> Path:
    campana = storage.crear_campana_minima(raiz, campana_id)
    storage.escribir_bytes(campana, storage.ARCHIVO_ESTADO, b'{"campana_id":"campana_w8a"}\n')
    storage.escribir_bytes(campana, storage.ARCHIVO_EVENTOS, b'{"tipo":"x"}\n')
    storage.escribir_bytes(campana, storage.ARCHIVO_SESION, b'{"tipo":"sesion"}\n')
    storage.escribir_bytes(campana, storage.ARCHIVO_NARRATIVA, b'{"tipo":"n"}\n')
    return campana


def _snapshot(raiz: Path) -> dict[str, tuple[Any, ...]]:
    """Inventario fuerte: rutas (ficheros y directorios) con tamaño/sha256/mtime_ns."""
    inventario: dict[str, tuple[Any, ...]] = {}
    if not raiz.exists():
        return inventario
    for actual, dirs, ficheros in os.walk(raiz):
        for nombre in dirs:
            ruta = Path(actual) / nombre
            inventario[str(ruta.relative_to(raiz)) + "/"] = ("dir", ruta.stat().st_mtime_ns)
        for nombre in ficheros:
            ruta = Path(actual) / nombre
            datos = ruta.read_bytes()
            inventario[str(ruta.relative_to(raiz))] = (
                len(datos),
                hashlib.sha256(datos).hexdigest(),
                ruta.stat().st_mtime_ns,
            )
    return inventario


def _clases_con_schema(modulo: Any) -> list[type]:
    clases: list[type] = []
    for _nombre, objeto in inspect.getmembers(modulo, inspect.isclass):
        if objeto.__module__ != modulo.__name__:
            continue
        if isinstance(getattr(objeto, "schema", None), dict) and getattr(objeto, "nombre", None):
            clases.append(objeto)
    return clases


def _portadoras_reales() -> list[_Portadora]:
    portadoras: list[_Portadora] = []
    for modulo in (consecuencia, exploracion, escena):
        for clase in _clases_con_schema(modulo):
            portadoras.append(_Portadora(clase.nombre, clase.schema))
    return portadoras


def _portadora_por_nombre(nombre: str) -> _Portadora:
    for portadora in _portadoras_reales():
        if portadora.nombre == nombre:
            return portadora
    raise AssertionError(f"no se encontró la tool real {nombre!r}")


# --------------------------------------------------------------------------- #
# ZERO WRITES (válido e inválido)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("caso", "args"),
    [
        ("valido", {"campana_id": "A"}),
        *_CASOS_INVALIDOS,
    ],
)
def test_fase0_validos_e_invalidos_cero_escrituras(
    tmp_path: Path, caso: str, args: dict[str, Any]
) -> None:
    """Ni el caso válido ni el inválido escriben un byte (NK11.1)."""
    del caso
    campana = _crear_campana_con_fixtures(tmp_path)
    antes = _snapshot(tmp_path)
    portadora = _Portadora("falsa.x", _SCHEMA_FALSA)
    resultado = validar_argumentos_herramienta(portadora, args)
    despues = _snapshot(tmp_path)
    assert antes == despues, "la FASE 0 escribió en el árbol productivo"
    assert storage.residuos_tmp(campana) == []
    assert not (campana / "turno_pendiente.json").exists()
    # Determinismo del veredicto (sin reloj, sin aleatoriedad, sin disco).
    assert resultado == validar_argumentos_herramienta(portadora, args)


def test_fase0_no_crea_directorio_inexistente(tmp_path: Path) -> None:
    """Ni un fallo de validación crea el directorio/campaña ausente."""
    campana_inexistente = tmp_path / "campana_ausente"
    portadora = _Portadora("falsa.x", _SCHEMA_FALSA)
    assert campana_inexistente.exists() is False
    invalidacion = validar_argumentos_herramienta(portadora, {})
    assert invalidacion.ok is False
    assert campana_inexistente.exists() is False
    assert _snapshot(tmp_path) == {}


def test_herramienta_desconocida_cero_escrituras(tmp_path: Path) -> None:
    campana = _crear_campana_con_fixtures(tmp_path)
    registro = RegistroHerramientas()
    antes = _snapshot(tmp_path)
    with pytest.raises(HerramientaNoRegistrada):
        registro.validar_argumentos("no.existe", {})
    assert _snapshot(tmp_path) == antes
    assert not (campana / "turno_pendiente.json").exists()


def test_seam_fase0_no_ejecuta_la_tool(tmp_path: Path) -> None:
    """El seam FASE 0 valida pero no ejecuta: el contador de APPLY queda a 0."""
    _crear_campana_con_fixtures(tmp_path)
    portadora = _Portadora("falsa.x", _SCHEMA_FALSA)
    registro = RegistroHerramientas()
    registro.registrar(portadora)
    antes = _snapshot(tmp_path)
    assert registro.validar_argumentos("falsa.x", {"campana_id": "A"}).ok is True
    assert registro.validar_argumentos("falsa.x", {}).ok is False
    assert portadora.ejecuciones == 0, "la FASE 0 nunca ejecuta la tool"
    assert _snapshot(tmp_path) == antes


def test_fase0_no_usa_ninguna_primitiva_de_escritura(tmp_path: Path, monkeypatch: Any) -> None:
    """Oráculo de cero-escrituras **independiente de la ruta** (NK11.1).

    Cualquier intento de escribir (a la campaña o a cualquier otro sitio) falla.
    """
    _crear_campana_con_fixtures(tmp_path)
    llamadas: list[str] = []

    def _prohibido(nombre: str) -> Any:
        def _fallar(*_args: Any, **_kwargs: Any) -> Any:
            llamadas.append(nombre)
            raise AssertionError(f"la FASE 0 usó una primitiva de escritura: {nombre}")

        return _fallar

    monkeypatch.setattr(builtins, "open", _prohibido("open"))
    monkeypatch.setattr(Path, "write_text", _prohibido("Path.write_text"))
    monkeypatch.setattr(Path, "write_bytes", _prohibido("Path.write_bytes"))
    monkeypatch.setattr(Path, "touch", _prohibido("Path.touch"))
    monkeypatch.setattr(Path, "mkdir", _prohibido("Path.mkdir"))
    monkeypatch.setattr(Path, "unlink", _prohibido("Path.unlink"))
    monkeypatch.setattr(os, "replace", _prohibido("os.replace"))
    monkeypatch.setattr(os, "remove", _prohibido("os.remove"))
    monkeypatch.setattr(os, "mkdir", _prohibido("os.mkdir"))
    monkeypatch.setattr(os, "makedirs", _prohibido("os.makedirs"))

    portadora = _Portadora("falsa.x", _SCHEMA_FALSA)
    assert validar_argumentos_herramienta(portadora, {"campana_id": "A"}).ok is True
    assert validar_argumentos_herramienta(portadora, {}).ok is False
    registro = RegistroHerramientas()
    registro.registrar(portadora)
    assert registro.validar_argumentos("falsa.x", {"campana_id": "A"}).ok is True
    with pytest.raises(HerramientaNoRegistrada):
        registro.validar_argumentos("no.existe", {})
    assert llamadas == []


# --------------------------------------------------------------------------- #
# Tools reales (sección 30): válido / schema inválido / enum / anidado
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("nombre", "args", "ok"),
    [
        ("consecuencia.resolver_caida", {"campaña_id": "A", "personaje_id": "p"}, True),
        ("consecuencia.resolver_caida", {"personaje_id": "p"}, False),
        (
            "exploracion.resolver_accion",
            {"campaña_id": "A", "personaje_id": "p", "accion": "escuchar"},
            True,
        ),
        (
            "exploracion.resolver_accion",
            {"campaña_id": "A", "personaje_id": "p", "accion": "inventada"},
            False,
        ),
        (
            "exploracion.tirada_habilidad",
            {
                "campaña_id": "A",
                "personaje_id": "p",
                "habilidad": "percepcion",
                "accion": "buscar",
            },
            True,
        ),
        (
            "exploracion.tirada_habilidad",
            {
                "campaña_id": "A",
                "personaje_id": "p",
                "habilidad": "telepatia",
                "accion": "buscar",
            },
            False,
        ),
        (
            "escena.transicionar",
            {"campaña_id": "A", "personaje_id": "p", "destino": "puerta"},
            True,
        ),
        ("escena.transicionar", {"campaña_id": "A", "personaje_id": "p"}, False),
    ],
)
def test_fase0_sobre_tools_reales(nombre: str, args: dict[str, Any], ok: bool) -> None:
    portadora = _portadora_por_nombre(nombre)
    assert validar_argumentos_herramienta(portadora, args).ok is ok


def test_fase0_sobre_tool_real_anidada() -> None:
    """`combate.añadir_enemigo` con `enemigo.hp_max: 0` falla por `minimum` (recursión)."""
    from dm_agent.herramientas import combate

    clase = next(c for c in _clases_con_schema(combate) if c.nombre == "combate.añadir_enemigo")
    portadora = _Portadora(clase.nombre, clase.schema)
    valido = {
        "campaña_id": "A",
        "combate_id": "c",
        "enemigo": {"id": "g", "nombre": "G", "hp_max": 1, "hp_actual": 1, "ca": 10},
    }
    assert validar_argumentos_herramienta(portadora, valido).ok is True
    invalido = {**valido, "enemigo": {**valido["enemigo"], "hp_max": 0}}
    res = validar_argumentos_herramienta(portadora, invalido)
    assert res.ok is False
    assert res.ruta.endswith("hp_max")
