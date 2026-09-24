"""Tests adversariales del validador ESTRICTO del log de eventos `E` (NK11.4).

Cubren la pregunta **(A) de NK11.4-bis**: integridad física **hasta EOF**. Cada
detector del kernel tiene su fixture negativa (A8). Los tests son
**no tautológicos**: el `expected` se deriva de los bytes escritos en `tmp_path`,
nunca de los helpers de la propia implementación.
"""

from __future__ import annotations

import json
from pathlib import Path

from dm_agent.esquemas.evento import Evento, crear_evento
from dm_agent.estado.validacion_estricta import validar_eventos_estricto

CAMPAÑA = "campana_test"


def _linea(evento: Evento) -> bytes:
    """Bytes físicos de una línea de evento (JSON compacto + `\\n`)."""
    return (evento.model_dump_json() + "\n").encode("utf-8")


def _escribir(ruta: Path, datos: bytes) -> Path:
    ruta.write_bytes(datos)
    return ruta


# --------------------------------------------------------------------------- #
# A. Log vacío válido / ausente
# --------------------------------------------------------------------------- #


def test_e_ausente_es_vacio_legal(tmp_path: Path) -> None:
    """`E` ausente ⇒ `VACIO` (stream vacío legal); no se crea el fichero."""
    ruta = tmp_path / "eventos.jsonl"
    resultado = validar_eventos_estricto(ruta, E_campaña=CAMPAÑA)
    assert resultado.veredicto == "VACIO"
    assert resultado.longitud_fisica == 0
    assert not ruta.exists()


def test_e_fichero_vacio_es_ok(tmp_path: Path) -> None:
    """`E` existente con 0 bytes ⇒ `OK` (stream vacío legal)."""
    ruta = _escribir(tmp_path / "eventos.jsonl", b"")
    resultado = validar_eventos_estricto(ruta, E_campaña=CAMPAÑA)
    assert resultado.veredicto == "OK"
    assert resultado.longitud_fisica == 0
    assert resultado.eventos == []


# --------------------------------------------------------------------------- #
# B/C. Uno y varios eventos válidos
# --------------------------------------------------------------------------- #


def test_un_evento_valido(tmp_path: Path) -> None:
    """Un evento válido ⇒ `OK` con el evento parseado y longitud física exacta."""
    ev = crear_evento("turno_confirmado", id="ev-1")
    datos = _linea(ev)
    ruta = _escribir(tmp_path / "eventos.jsonl", datos)
    resultado = validar_eventos_estricto(ruta, E_campaña=CAMPAÑA)
    assert resultado.veredicto == "OK"
    assert resultado.longitud_fisica == len(datos)
    assert [e.id for e in resultado.eventos] == ["ev-1"]


def test_varios_eventos_validos(tmp_path: Path) -> None:
    """Varios eventos válidos ⇒ `OK` en orden físico."""
    eventos = [crear_evento("e", id=f"ev-{i}") for i in range(3)]
    datos = b"".join(_linea(e) for e in eventos)
    ruta = _escribir(tmp_path / "eventos.jsonl", datos)
    resultado = validar_eventos_estricto(ruta, E_campaña=CAMPAÑA)
    assert resultado.veredicto == "OK"
    assert [e.id for e in resultado.eventos] == ["ev-0", "ev-1", "ev-2"]
    assert resultado.longitud_fisica == len(datos)


# --------------------------------------------------------------------------- #
# D. UTF-8 multibyte
# --------------------------------------------------------------------------- #


def test_utf8_multibyte_longitud_fisica(tmp_path: Path) -> None:
    """UTF-8 multibyte: la longitud física es en BYTES, no en codepoints."""
    ev = crear_evento("e", id="ev-ñ", motivo="acción: ñandú 🎲")
    datos = _linea(ev)
    ruta = _escribir(tmp_path / "eventos.jsonl", datos)
    resultado = validar_eventos_estricto(ruta, E_campaña=CAMPAÑA)
    assert resultado.veredicto == "OK"
    assert resultado.longitud_fisica == len(datos)
    assert resultado.longitud_fisica > len(datos.decode("utf-8"))


# --------------------------------------------------------------------------- #
# E. Línea truncada al EOF (detector 2)
# --------------------------------------------------------------------------- #


def test_linea_truncada_al_eof(tmp_path: Path) -> None:
    """Última línea sin `\\n` terminal ⇒ `TRUNCADO`."""
    datos = _linea(crear_evento("e", id="ev-1"))[:-1]
    ruta = _escribir(tmp_path / "eventos.jsonl", datos)
    resultado = validar_eventos_estricto(ruta, E_campaña=CAMPAÑA)
    assert resultado.veredicto == "TRUNCADO"
    assert resultado.longitud_fisica == len(datos)


# --------------------------------------------------------------------------- #
# F/G. JSON inválido en medio y al final (detector 1)
# --------------------------------------------------------------------------- #


def test_json_invalido_en_medio(tmp_path: Path) -> None:
    """Línea intermedia que no parsea ⇒ `INVALIDO` con nº de línea."""
    bueno = _linea(crear_evento("e", id="ev-1"))
    ruta = _escribir(tmp_path / "eventos.jsonl", bueno + b"{no json\n" + bueno)
    resultado = validar_eventos_estricto(ruta, E_campaña=CAMPAÑA)
    assert resultado.veredicto == "INVALIDO"
    assert resultado.linea == 2
    assert resultado.eventos == []  # fail-closed: nunca un prefijo parcial como autoridad


def test_json_invalido_al_final(tmp_path: Path) -> None:
    """Línea final que no parsea (pero termina en `\\n`) ⇒ `INVALIDO`."""
    bueno = _linea(crear_evento("e", id="ev-1"))
    ruta = _escribir(tmp_path / "eventos.jsonl", bueno + b"basura\n")
    resultado = validar_eventos_estricto(ruta, E_campaña=CAMPAÑA)
    assert resultado.veredicto == "INVALIDO"
    assert resultado.linea == 2


def test_bytes_basura_tras_el_ultimo_evento_sin_nl(tmp_path: Path) -> None:
    """Bytes basura tras el último evento sin `\\n` ⇒ `TRUNCADO` (no se ignora)."""
    bueno = _linea(crear_evento("e", id="ev-1"))
    ruta = _escribir(tmp_path / "eventos.jsonl", bueno + b"\xff\xfe basura")
    resultado = validar_eventos_estricto(ruta, E_campaña=CAMPAÑA)
    assert resultado.veredicto == "TRUNCADO"
    assert resultado.longitud_fisica == len(bueno) + len(b"\xff\xfe basura")


# --------------------------------------------------------------------------- #
# I/J. Newline final presente / ausente
# --------------------------------------------------------------------------- #


def test_newline_final_presente_ok(tmp_path: Path) -> None:
    """Newline final presente ⇒ `OK`."""
    ruta = _escribir(tmp_path / "eventos.jsonl", _linea(crear_evento("e", id="ev-1")))
    assert validar_eventos_estricto(ruta, E_campaña=CAMPAÑA).veredicto == "OK"


def test_newline_final_ausente_truncado(tmp_path: Path) -> None:
    """Newline final ausente ⇒ `TRUNCADO` (el formato exige línea completa)."""
    ruta = _escribir(tmp_path / "eventos.jsonl", _linea(crear_evento("e", id="ev-1"))[:-1])
    assert validar_eventos_estricto(ruta, E_campaña=CAMPAÑA).veredicto == "TRUNCADO"


# --------------------------------------------------------------------------- #
# K. Schema / versión inválida (detectores 1 y 1-bis)
# --------------------------------------------------------------------------- #


def test_evento_schema_invalido(tmp_path: Path) -> None:
    """Payload que no valida como `Evento` (campo extra) ⇒ `INVALIDO`."""
    payload = {"id": "ev-1", "tipo": "e", "campo_extra": 1}
    ruta = _escribir(tmp_path / "eventos.jsonl", (json.dumps(payload) + "\n").encode("utf-8"))
    resultado = validar_eventos_estricto(ruta, E_campaña=CAMPAÑA)
    assert resultado.veredicto == "INVALIDO"
    assert resultado.linea == 1


def test_version_no_soportada(tmp_path: Path) -> None:
    """`version_schema != 1` ⇒ `VERSION_NO_SOPORTADA` (detector 1-bis)."""
    payload = {"id": "ev-1", "tipo": "e", "version_schema": 2}
    ruta = _escribir(tmp_path / "eventos.jsonl", (json.dumps(payload) + "\n").encode("utf-8"))
    resultado = validar_eventos_estricto(ruta, E_campaña=CAMPAÑA)
    assert resultado.veredicto == "VERSION_NO_SOPORTADA"


# --------------------------------------------------------------------------- #
# L. Línea en blanco
# --------------------------------------------------------------------------- #


def test_linea_en_blanco_intermedia_invalida(tmp_path: Path) -> None:
    """Línea en blanco intermedia ⇒ `INVALIDO` (detector 1)."""
    bueno = _linea(crear_evento("e", id="ev-1"))
    ruta = _escribir(tmp_path / "eventos.jsonl", bueno + b"\n" + bueno)
    resultado = validar_eventos_estricto(ruta, E_campaña=CAMPAÑA)
    assert resultado.veredicto == "INVALIDO"
    assert resultado.linea == 2


# --------------------------------------------------------------------------- #
# Duplicado / divergente (detectores 4 y 5)
# --------------------------------------------------------------------------- #


def test_id_duplicado_identico(tmp_path: Path) -> None:
    """Mismo `id` con payload idéntico ⇒ `DUPLICADO` (detector 4)."""
    ev = crear_evento("e", id="ev-1")
    ruta = _escribir(tmp_path / "eventos.jsonl", _linea(ev) + _linea(ev))
    resultado = validar_eventos_estricto(ruta, E_campaña=CAMPAÑA)
    assert resultado.veredicto == "DUPLICADO"
    assert resultado.linea == 2


def test_id_divergente(tmp_path: Path) -> None:
    """Mismo `id` con payload distinto ⇒ `DIVERGENTE` (detector 5)."""
    a = crear_evento("e", id="ev-1", motivo="uno")
    b = crear_evento("e", id="ev-1", motivo="dos")
    ruta = _escribir(tmp_path / "eventos.jsonl", _linea(a) + _linea(b))
    resultado = validar_eventos_estricto(ruta, E_campaña=CAMPAÑA)
    assert resultado.veredicto == "DIVERGENTE"
    assert resultado.linea == 2


# --------------------------------------------------------------------------- #
# M. Offset / longitud física exactos
# --------------------------------------------------------------------------- #


def test_longitud_fisica_exacta_con_unicode(tmp_path: Path) -> None:
    """La longitud física reportada == len(bytes reales), con multibyte."""
    ev = crear_evento("e", id="ev-1", motivo="áéíóú 漢字")
    datos = _linea(ev)
    ruta = _escribir(tmp_path / "eventos.jsonl", datos)
    resultado = validar_eventos_estricto(ruta, E_campaña=CAMPAÑA)
    assert resultado.veredicto == "OK"
    assert resultado.longitud_fisica == len(datos)
    # El prefijo de la línea (sin `\n`) mide exactamente `len(datos) - 1`.
    assert resultado.longitud_fisica - 1 == len(ev.model_dump_json().encode("utf-8"))


def test_utf8_invalido_en_linea(tmp_path: Path) -> None:
    """Bytes que no decodifican como UTF-8 ⇒ `INVALIDO`."""
    ruta = _escribir(tmp_path / "eventos.jsonl", b'{"id":"ev-1","tipo":"e","motivo":"\xff"}\n')
    resultado = validar_eventos_estricto(ruta, E_campaña=CAMPAÑA)
    assert resultado.veredicto == "INVALIDO"
    assert resultado.linea == 1
