"""Tests adversariales del validador ESTRICTO de narrativa `N` (NK11.4).

Cubren frontera, UTF-8, `EntradaNarrativa` (`extra="forbid"`), binding de campaña
y la estructura de `transicion_escena` (`tags[0]`/`tags[1]`). `N` ausente ⇒
`VACIO` (stream vacío legal).
"""

from __future__ import annotations

from pathlib import Path

from dm_agent.esquemas.narrativa import crear_entrada
from dm_agent.estado.validacion_estricta import validar_narrativa_estricta

CAMPAÑA = "campana_test"


def _linea(entrada) -> bytes:  # type: ignore[no-untyped-def]
    return (entrada.model_dump_json() + "\n").encode("utf-8")


def _escribir(ruta: Path, datos: bytes) -> Path:
    ruta.write_bytes(datos)
    return ruta


def test_n_ausente_vacio_legal(tmp_path: Path) -> None:
    """`N` ausente ⇒ `VACIO` (stream vacío legal)."""
    resultado = validar_narrativa_estricta(
        tmp_path / "entradas.jsonl", N_campaña=CAMPAÑA, frontera=0
    )
    assert resultado.veredicto == "VACIO"


def test_entrada_valida(tmp_path: Path) -> None:
    """Una entrada válida ⇒ `OK` con longitud física exacta."""
    entrada = crear_entrada(CAMPAÑA, "escena", "Algo ocurrió")
    datos = _linea(entrada)
    ruta = _escribir(tmp_path / "entradas.jsonl", datos)
    resultado = validar_narrativa_estricta(ruta, N_campaña=CAMPAÑA, frontera=len(datos))
    assert resultado.veredicto == "OK"
    assert resultado.longitud_fisica == len(datos)


def test_no_entrada_campo_extra(tmp_path: Path) -> None:
    """Un campo extra (no permitido por `extra="forbid"`) ⇒ `NO_ENTRADA`."""
    entrada = crear_entrada(CAMPAÑA, "escena", "x")
    payload = entrada.model_dump()
    payload["campo_extra"] = 1
    import json

    datos = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
    ruta = _escribir(tmp_path / "entradas.jsonl", datos)
    resultado = validar_narrativa_estricta(ruta, N_campaña=CAMPAÑA, frontera=len(datos))
    assert resultado.veredicto == "NO_ENTRADA"
    assert resultado.linea == 1


def test_entrada_ajena(tmp_path: Path) -> None:
    """Entrada de otra campaña ⇒ `ENTRADA_AJENA`."""
    entrada = crear_entrada("otra", "escena", "x")
    datos = _linea(entrada)
    ruta = _escribir(tmp_path / "entradas.jsonl", datos)
    resultado = validar_narrativa_estricta(ruta, N_campaña=CAMPAÑA, frontera=len(datos))
    assert resultado.veredicto == "ENTRADA_AJENA"


def test_version_no_soportada(tmp_path: Path) -> None:
    """`version_schema != 1` ⇒ `VERSION_NO_SOPORTADA`."""
    entrada = crear_entrada(CAMPAÑA, "escena", "x")
    payload = entrada.model_dump()
    payload["version_schema"] = 2
    import json

    datos = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
    ruta = _escribir(tmp_path / "entradas.jsonl", datos)
    resultado = validar_narrativa_estricta(ruta, N_campaña=CAMPAÑA, frontera=len(datos))
    assert resultado.veredicto == "VERSION_NO_SOPORTADA"


def test_transicion_escena_estructurada_ok(tmp_path: Path) -> None:
    """`transicion_escena` con `tags[0]=="transicion"` y destino no vacío ⇒ `OK`."""
    entrada = crear_entrada(
        CAMPAÑA, "transicion_escena", "x", tags=["transicion", "bosque", "exploracion"]
    )
    datos = _linea(entrada)
    ruta = _escribir(tmp_path / "entradas.jsonl", datos)
    resultado = validar_narrativa_estricta(ruta, N_campaña=CAMPAÑA, frontera=len(datos))
    assert resultado.veredicto == "OK"


def test_transicion_escena_no_estructurada(tmp_path: Path) -> None:
    """`transicion_escena` sin `tags[1]` ⇒ `DESTINO_NO_ESTRUCTURADO`."""
    entrada = crear_entrada(CAMPAÑA, "transicion_escena", "x", tags=["transicion"])
    datos = _linea(entrada)
    ruta = _escribir(tmp_path / "entradas.jsonl", datos)
    resultado = validar_narrativa_estricta(ruta, N_campaña=CAMPAÑA, frontera=len(datos))
    assert resultado.veredicto == "DESTINO_NO_ESTRUCTURADO"


def test_transicion_escena_tag0_incorrecto(tmp_path: Path) -> None:
    """`transicion_escena` con `tags[0] != "transicion"` ⇒ `DESTINO_NO_ESTRUCTURADO`."""
    entrada = crear_entrada(CAMPAÑA, "transicion_escena", "x", tags=["movimiento", "bosque"])
    datos = _linea(entrada)
    ruta = _escribir(tmp_path / "entradas.jsonl", datos)
    resultado = validar_narrativa_estricta(ruta, N_campaña=CAMPAÑA, frontera=len(datos))
    assert resultado.veredicto == "DESTINO_NO_ESTRUCTURADO"


def test_frontera_menor_truncado(tmp_path: Path) -> None:
    """`len(N) < frontera` ⇒ `TRUNCADO`."""
    datos = _linea(crear_entrada(CAMPAÑA, "escena", "x"))
    ruta = _escribir(tmp_path / "entradas.jsonl", datos)
    resultado = validar_narrativa_estricta(ruta, N_campaña=CAMPAÑA, frontera=len(datos) + 1)
    assert resultado.veredicto == "TRUNCADO"


def test_frontera_mayor_bytes_extra(tmp_path: Path) -> None:
    """`len(N) > frontera` ⇒ `BYTES_EXTRA` (medida)."""
    datos = _linea(crear_entrada(CAMPAÑA, "escena", "x"))
    ruta = _escribir(tmp_path / "entradas.jsonl", datos)
    resultado = validar_narrativa_estricta(ruta, N_campaña=CAMPAÑA, frontera=0)
    assert resultado.veredicto == "BYTES_EXTRA"


def test_utf8_multibyte_ok(tmp_path: Path) -> None:
    """Contenido multibyte ⇒ `OK` con longitud en bytes."""
    datos = _linea(crear_entrada(CAMPAÑA, "escena", "acción: ñandú 🎲"))
    ruta = _escribir(tmp_path / "entradas.jsonl", datos)
    resultado = validar_narrativa_estricta(ruta, N_campaña=CAMPAÑA, frontera=len(datos))
    assert resultado.veredicto == "OK"
    assert resultado.longitud_fisica == len(datos)
