"""Tests adversariales del validador ESTRICTO de sesión `S` (NK11.4).

Cubren los 8 pasos del kernel y la forma por tipo, con la **campaña esperada**
obligatoria. `S` ausente ⇒ fail-closed (`AUSENTE`). El header REAL de sesión
**no** contiene `sesion_id` (verificado en `persistencia/sesion.py`), y el
validador **no** lo exige.
"""

from __future__ import annotations

import json
from pathlib import Path

from dm_agent.estado.validacion_estricta import validar_sesion_estricto

CAMPAÑA = "campana_test"


def _linea(obj: dict[str, object]) -> bytes:
    return (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")


def _cabecera(campaña: str = CAMPAÑA) -> dict[str, object]:
    """Header REAL de sesión: `tipo`/`campaña_id`/`timestamp`, **sin** `sesion_id`."""
    return {"tipo": "sesion", "campaña_id": campaña, "timestamp": "2026-01-01T00:00:00Z"}


def _escribir(ruta: Path, datos: bytes) -> Path:
    ruta.write_bytes(datos)
    return ruta


# --------------------------------------------------------------------------- #
# S ausente ⇒ fail-closed
# --------------------------------------------------------------------------- #


def test_s_ausente_fail_closed(tmp_path: Path) -> None:
    """`S` ausente ⇒ `AUSENTE` (fail-closed); no se declara como stream vacío."""
    resultado = validar_sesion_estricto(tmp_path / "ses.jsonl", S_campaña=CAMPAÑA, frontera=0)
    assert resultado.veredicto == "AUSENTE"


# --------------------------------------------------------------------------- #
# Header válido (sin sesion_id)
# --------------------------------------------------------------------------- #


def test_cabecera_real_sin_sesion_id_valida(tmp_path: Path) -> None:
    """Un header REAL (sin `sesion_id`) con la campaña correcta ⇒ `OK`."""
    datos = _linea(_cabecera())
    ruta = _escribir(tmp_path / "ses.jsonl", datos)
    resultado = validar_sesion_estricto(ruta, S_campaña=CAMPAÑA, frontera=len(datos))
    assert resultado.veredicto == "OK"
    assert resultado.longitud_fisica == len(datos)


def test_sesion_completa_con_varios_tipos(tmp_path: Path) -> None:
    """Cabecera + user + assistant + tool_call + tool_result ⇒ `OK`."""
    datos = b"".join(
        _linea(r)
        for r in (
            _cabecera(),
            {"tipo": "user", "content": "hola"},
            {"tipo": "assistant", "content": "buenas"},
            {"tipo": "tool_call", "nombre_api": "dados.tirar", "argumentos": {"caras": 20}},
            {"tipo": "tool_result", "nombre_api": "dados.tirar", "ok": True, "resultado": 17},
        )
    )
    ruta = _escribir(tmp_path / "ses.jsonl", datos)
    assert validar_sesion_estricto(ruta, S_campaña=CAMPAÑA, frontera=len(datos)).veredicto == "OK"


# --------------------------------------------------------------------------- #
# Frontera
# --------------------------------------------------------------------------- #


def test_frontera_menor_truncado(tmp_path: Path) -> None:
    """`len(S) < frontera` ⇒ `TRUNCADO`."""
    datos = _linea(_cabecera())
    ruta = _escribir(tmp_path / "ses.jsonl", datos)
    resultado = validar_sesion_estricto(ruta, S_campaña=CAMPAÑA, frontera=len(datos) + 5)
    assert resultado.veredicto == "TRUNCADO"


def test_frontera_mayor_bytes_extra_medida(tmp_path: Path) -> None:
    """`len(S) > frontera` ⇒ `BYTES_EXTRA` (MEDIDA, no veredicto de corrupción)."""
    datos = _linea(_cabecera()) + _linea({"tipo": "user", "content": "cola"})
    ruta = _escribir(tmp_path / "ses.jsonl", datos)
    frontera = len(_linea(_cabecera()))
    resultado = validar_sesion_estricto(ruta, S_campaña=CAMPAÑA, frontera=frontera)
    assert resultado.veredicto == "BYTES_EXTRA"
    assert resultado.offset == frontera


def test_frontera_cero_en_fichero_no_vacio_bytes_extra(tmp_path: Path) -> None:
    """Frontera 0 con fichero no vacío ⇒ `BYTES_EXTRA` (cola pendiente)."""
    ruta = _escribir(tmp_path / "ses.jsonl", _linea(_cabecera()))
    resultado = validar_sesion_estricto(ruta, S_campaña=CAMPAÑA, frontera=0)
    assert resultado.veredicto == "BYTES_EXTRA"
    assert resultado.offset == 0


def test_frontera_no_tras_nl(tmp_path: Path) -> None:
    """Una frontera (== len) que no cae tras un `\\n` ⇒ `TRUNCADO_SIN_NL`.

    El orden del kernel comprueba la longitud antes del terminador (paso 2 antes
    del 4), así que para llegar a `TRUNCADO_SIN_NL` la frontera debe **igualar**
    la longitud física.
    """
    datos = _linea(_cabecera())
    ruta = _escribir(tmp_path / "ses.jsonl", datos)
    resultado = validar_sesion_estricto(ruta, S_campaña=CAMPAÑA, frontera=len(datos) - 1)
    # Con frontera < len el kernel da BYTES_EXTRA (paso 2). Para TRUNCADO_SIN_NL se
    # prepara un fichero cuya frontera == len y cuyo último byte no es `\n`.
    assert resultado.veredicto == "BYTES_EXTRA"
    datos2 = datos + b"x"
    ruta2 = _escribir(tmp_path / "ses2.jsonl", datos2)
    resultado2 = validar_sesion_estricto(ruta2, S_campaña=CAMPAÑA, frontera=len(datos2))
    assert resultado2.veredicto == "TRUNCADO_SIN_NL"


# --------------------------------------------------------------------------- #
# UTF-8
# --------------------------------------------------------------------------- #


def test_no_utf8(tmp_path: Path) -> None:
    """Bytes no-UTF-8 en el prefijo ⇒ `NO_UTF8`."""
    datos = b'{"tipo":"user","content":"\xff"}\n'
    ruta = _escribir(tmp_path / "ses.jsonl", datos)
    resultado = validar_sesion_estricto(ruta, S_campaña=CAMPAÑA, frontera=len(datos))
    assert resultado.veredicto == "NO_UTF8"


def test_utf8_multibyte_ok(tmp_path: Path) -> None:
    """Contenido multibyte ⇒ `OK` con longitud física en bytes."""
    datos = _linea({"tipo": "user", "content": "acción: ñandú 🎲"})
    ruta = _escribir(tmp_path / "ses.jsonl", datos)
    resultado = validar_sesion_estricto(ruta, S_campaña=CAMPAÑA, frontera=len(datos))
    assert resultado.veredicto == "OK"
    assert resultado.longitud_fisica == len(datos)


# --------------------------------------------------------------------------- #
# Forma por tipo
# --------------------------------------------------------------------------- #


def test_linea_vacia(tmp_path: Path) -> None:
    """Línea física vacía ⇒ `LINEA_VACIA`."""
    ruta = _escribir(tmp_path / "ses.jsonl", _linea(_cabecera()) + b"\n")
    resultado = validar_sesion_estricto(ruta, S_campaña=CAMPAÑA, frontera=len(ruta.read_bytes()))
    assert resultado.veredicto == "LINEA_VACIA"
    assert resultado.linea == 2


def test_no_objeto(tmp_path: Path) -> None:
    """Línea que no es un objeto JSON ⇒ `NO_OBJETO`."""
    ruta = _escribir(tmp_path / "ses.jsonl", b"[1,2,3]\n")
    resultado = validar_sesion_estricto(ruta, S_campaña=CAMPAÑA, frontera=len(ruta.read_bytes()))
    assert resultado.veredicto == "NO_OBJETO"


def test_registro_sin_tipo(tmp_path: Path) -> None:
    """Objeto sin `tipo` ⇒ `REGISTRO_SIN_TIPO`."""
    ruta = _escribir(tmp_path / "ses.jsonl", _linea({"content": "x"}))
    resultado = validar_sesion_estricto(ruta, S_campaña=CAMPAÑA, frontera=len(ruta.read_bytes()))
    assert resultado.veredicto == "REGISTRO_SIN_TIPO"


def test_tipo_desconocido(tmp_path: Path) -> None:
    """`tipo` fuera del vocabulario cerrado ⇒ `TIPO_DESCONOCIDO`."""
    ruta = _escribir(tmp_path / "ses.jsonl", _linea({"tipo": "system", "content": "x"}))
    resultado = validar_sesion_estricto(ruta, S_campaña=CAMPAÑA, frontera=len(ruta.read_bytes()))
    assert resultado.veredicto == "TIPO_DESCONOCIDO"


def test_forma_registro_invalida(tmp_path: Path) -> None:
    """`tool_result` sin `ok` bool ⇒ `FORMA_REGISTRO`."""
    ruta = _escribir(
        tmp_path / "ses.jsonl",
        _linea({"tipo": "tool_result", "nombre_api": "x", "resultado": 1}),
    )
    resultado = validar_sesion_estricto(ruta, S_campaña=CAMPAÑA, frontera=len(ruta.read_bytes()))
    assert resultado.veredicto == "FORMA_REGISTRO"


# --------------------------------------------------------------------------- #
# Binding de campaña
# --------------------------------------------------------------------------- #


def test_sesion_ajena_cabecera(tmp_path: Path) -> None:
    """Cabecera de otra campaña ⇒ `SESION_AJENA`."""
    datos = _linea(_cabecera(campaña="otra"))
    ruta = _escribir(tmp_path / "ses.jsonl", datos)
    resultado = validar_sesion_estricto(ruta, S_campaña=CAMPAÑA, frontera=len(datos))
    assert resultado.veredicto == "SESION_AJENA"


# --------------------------------------------------------------------------- #
# Apertura duplicada / no-primera
# --------------------------------------------------------------------------- #


def test_apertura_duplicada(tmp_path: Path) -> None:
    """Dos registros de apertura ⇒ `APERTURA_DUPLICADA`."""
    datos = _linea(_cabecera()) + _linea(_cabecera())
    ruta = _escribir(tmp_path / "ses.jsonl", datos)
    resultado = validar_sesion_estricto(ruta, S_campaña=CAMPAÑA, frontera=len(datos))
    assert resultado.veredicto == "APERTURA_DUPLICADA"


def test_apertura_no_primera(tmp_path: Path) -> None:
    """Apertura no en la primera línea ⇒ `APERTURA_NO_PRIMERA`."""
    datos = _linea({"tipo": "user", "content": "x"}) + _linea(_cabecera())
    ruta = _escribir(tmp_path / "ses.jsonl", datos)
    resultado = validar_sesion_estricto(ruta, S_campaña=CAMPAÑA, frontera=len(datos))
    assert resultado.veredicto == "APERTURA_NO_PRIMERA"


def test_historica_sin_cabecera_ok(tmp_path: Path) -> None:
    """Sesión histórica sin cabecera (sólo `user`) ⇒ `OK` (apertura ausente)."""
    datos = _linea({"tipo": "user", "content": "hola"})
    ruta = _escribir(tmp_path / "ses.jsonl", datos)
    resultado = validar_sesion_estricto(ruta, S_campaña=CAMPAÑA, frontera=len(datos))
    assert resultado.veredicto == "OK"
