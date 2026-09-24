"""Tests de `tipo_registro_esperado` — rol derivado de los bytes canónicos (F-W3-03).

Aísla el helper de rol (`estado.rol_apendice`) del `validar_U` completo. Los
`expected` vienen del kernel (NK11.4: `tipo` ∈ {user, assistant, tool_call,
tool_result} con su forma por tipo), **no** de ejecutar el helper productivo.

Cubre: A) `user`, B) `assistant`, C) `tool_call`, D) `tool_result`, E) `tipo`
inválido, F) JSON/registro inválido, G) hex inválido, H) `payload_destino`
contradictorio. Todos fail-closed salvo los cuatro roles canónicos.
"""

from __future__ import annotations

import pytest

from dm_agent.esquemas.unidad import EfectoPersistido
from dm_agent.estado.rol_apendice import (
    ErrorRolApendice,
    RolApendice,
    tipo_registro_esperado,
)
from tests._r1_05_harness import factories as fx


def _efecto(seg: bytes) -> EfectoPersistido:
    """Append `APPEND_BACKED` REPLAYABLE con los bytes dados (fixture canónico)."""
    return fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=10)


# --------------------------------------------------------------------------- #
# A-D. Los cuatro roles canónicos
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("seg", "rol_esperado"),
    [
        (b'{"tipo": "user", "content": "hola"}\n', "user"),
        (b'{"tipo": "assistant", "content": "hola"}\n', "assistant"),
        (
            b'{"tipo": "tool_call", "nombre_api": "dados.tirar", "argumentos": {}}\n',
            "tool_call",
        ),
        (
            b'{"tipo": "tool_result", "nombre_api": "dados.tirar", "ok": true, "resultado": {}}\n',
            "tool_result",
        ),
    ],
)
def test_rol_canonico(seg: bytes, rol_esperado: RolApendice):
    """Los cuatro registros canónicos ⇒ su `tipo` como rol (NK11.4)."""
    assert tipo_registro_esperado(_efecto(seg)) == rol_esperado


def test_rol_independiente_del_orden_de_claves():
    """El rol es el campo `tipo`, no la posición/orden de las claves del JSON."""
    seg = b'{"content": "hola", "timestamp": "t", "tipo": "assistant"}\n'
    assert tipo_registro_esperado(_efecto(seg)) == "assistant"


# --------------------------------------------------------------------------- #
# E. `tipo` inválido / fuera del vocabulario de rol
# --------------------------------------------------------------------------- #


def test_rol_tipo_desconocido_fail_closed():
    """Un `tipo` fuera de NK11.4 ⇒ fail-closed."""
    with pytest.raises(ErrorRolApendice, match="vocabulario"):
        tipo_registro_esperado(_efecto(b'{"tipo": "system", "content": "x"}\n'))


def test_rol_cabecera_sesion_no_es_rol_fail_closed():
    """`tipo == "sesion"` es un registro válido pero NO un append de rol ⇒ fail-closed."""
    seg = '{"tipo": "sesion", "campa\u00f1a_id": "c", "timestamp": "t"}\n'.encode("utf-8")
    with pytest.raises(ErrorRolApendice, match="no es un rol de append"):
        tipo_registro_esperado(_efecto(seg))


def test_rol_tipo_ausente_fail_closed():
    """Un registro sin `tipo` ⇒ fail-closed (NK11.4 REGISTRO_SIN_TIPO)."""
    with pytest.raises(ErrorRolApendice, match="`tipo`"):
        tipo_registro_esperado(_efecto(b'{"content": "x"}\n'))


def test_rol_forma_por_tipo_no_casa_fail_closed():
    """`tipo == "tool_result"` sin `ok`/`resultado` ⇒ forma inválida ⇒ fail-closed."""
    with pytest.raises(ErrorRolApendice, match="forma"):
        tipo_registro_esperado(_efecto(b'{"tipo": "tool_result", "nombre_api": "t"}\n'))


# --------------------------------------------------------------------------- #
# F. JSON / registro inválido
# --------------------------------------------------------------------------- #


def test_rol_json_invalido_fail_closed():
    """Bytes que no parsean como JSON ⇒ fail-closed."""
    with pytest.raises(ErrorRolApendice, match="JSON"):
        tipo_registro_esperado(_efecto(b"no soy json\n"))


def test_rol_no_objeto_json_fail_closed():
    """Un JSON que no es objeto ⇒ fail-closed (no es un registro de sesión)."""
    with pytest.raises(ErrorRolApendice, match="objeto JSON"):
        tipo_registro_esperado(_efecto(b"[1, 2, 3]\n"))


def test_rol_sin_salto_de_linea_fail_closed():
    """Un append que no termina en `\\n` (registro truncado) ⇒ fail-closed."""
    with pytest.raises(ErrorRolApendice, match="salto de l\u00ednea"):
        tipo_registro_esperado(_efecto(b'{"tipo": "assistant", "content": "x"}'))


def test_rol_multiples_lineas_fail_closed():
    """Más de una línea ⇒ no es UN registro de sesión ⇒ fail-closed."""
    seg = b'{"tipo": "user", "content": "a"}\n{"tipo": "assistant", "content": "b"}\n'
    with pytest.raises(ErrorRolApendice, match="UN registro"):
        tipo_registro_esperado(_efecto(seg))


def test_rol_no_utf8_fail_closed():
    """Bytes no UTF-8 ⇒ fail-closed."""
    with pytest.raises(ErrorRolApendice, match="UTF-8"):
        tipo_registro_esperado(_efecto(b"\xff\xfe\n"))


# --------------------------------------------------------------------------- #
# G-H. Hex inválido / payload contradictorio / clase no append
# --------------------------------------------------------------------------- #


def test_rol_hex_invalido_fail_closed():
    """`bytes_canonicos_hex` no hex ⇒ fail-closed."""
    e = _efecto(b'{"tipo": "user", "content": "x"}\n')
    e.prueba.bytes_canonicos_hex = "zz"  # type: ignore[union-attr]
    with pytest.raises(ErrorRolApendice, match="hex"):
        tipo_registro_esperado(e)


def test_rol_payload_destino_contradictorio_fail_closed():
    """`payload_destino` contradice a `bytes_canonicos_hex` ⇒ fail-closed (NK1.5-ter)."""
    e = _efecto(b'{"tipo": "assistant", "content": "x"}\n')
    e.replay_envelope.payload_destino = b'{"tipo": "user", "content": "x"}\n'.hex()
    with pytest.raises(ErrorRolApendice, match="contradice"):
        tipo_registro_esperado(e)


def test_rol_payload_destino_ausente_fail_closed():
    """Un append REPLAYABLE sin `payload_destino` ⇒ fail-closed."""
    e = _efecto(b'{"tipo": "assistant", "content": "x"}\n')
    e.replay_envelope.payload_destino = None
    with pytest.raises(ErrorRolApendice, match="payload_destino"):
        tipo_registro_esperado(e)


def test_rol_residuo_forma_b_no_deriva_rol():
    """Un residuo FORMA B (sin bytes) no demuestra rol ⇒ fail-closed (NK1.6/NK1.11-bis)."""
    with pytest.raises(ErrorRolApendice, match="FORMA B"):
        tipo_registro_esperado(fx.efecto_residuo(effect_seq=0, offset_inicial=10))


def test_rol_clase_no_append_fail_closed():
    """Un efecto no `APPEND_BACKED` ⇒ fail-closed."""
    with pytest.raises(ErrorRolApendice, match="append"):
        tipo_registro_esperado(
            fx.efecto_create(
                effect_seq=0, ruta="sesiones/s.jsonl", id_esperado="s", cabecera=b"{}\n"
            )
        )
