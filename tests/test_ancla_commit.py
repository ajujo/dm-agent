"""Tests del ancla de commit confirmada — `verificar_commit_event_confirmado` (NK1.3 r.1-bis).

FOCO CRÍTICO: la semántica de dos piezas (`H = sha256(bytes BEFORE C)`) y la
anti-autorreferencia. Se construye manualmente `prefix P + canonical commit C (+ tail T)`
y se alteran de forma independiente `O`, `H`, `C.id`, `C.datos` campo a campo, el
framing, la duplicación y el tail posterior.
"""

from __future__ import annotations

import hashlib
import json

from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.estado.ancla_commit import verificar_commit_event_confirmado
from dm_agent.nucleo.identidad import commit_event_id
from tests._r1_05_harness import factories as fx

CAMPAÑA = fx.CAMPAÑA
TURNO_TX = "tx_ancla"


def _envelope_commit(m: EstadoPartida) -> dict:
    """Envolvente del commit event canónico cuyo `datos` contiene el TARGET == `m`."""
    datos = m.model_dump()
    datos["campaña_id"] = CAMPAÑA
    datos["turno_tx_id"] = TURNO_TX
    datos["fronteras_portantes"] = {}
    return {
        "id": commit_event_id(CAMPAÑA, TURNO_TX),
        "timestamp": "2026-01-01T00:00:00+00:00",
        "tipo": "turno_confirmado",
        "actor": "coordinador",
        "objetivo": None,
        "tool": "turno.confirmar",
        "datos": datos,
        "motivo": None,
        "version_schema": 1,
    }


def _bytes_evento(env: dict) -> bytes:
    return (json.dumps(env, ensure_ascii=False) + "\n").encode()


def _build(*, prefijo: bytes = b'{"id":"prev"}\n', tail: bytes = b"", mutar=None):
    """Construye `P + C [+ T]` y el `M` con su ancla. Devuelve `(M, bytes_E, env_C)`.

    El `M` se construye PRIMERO con su ancla (el `id` del commit y el offset/huella
    del prefijo), y el `datos` del commit se deriva de ese `M`: así `C.datos` y `M`
    son consistentes por construcción (como en el commit real, NK9.5).
    """
    cid = commit_event_id(CAMPAÑA, TURNO_TX)
    m = fx.estado_partida(
        evento_confirmado_id=cid,
        eventos_byte_offset=len(prefijo),
        eventos_prefix_sha256=hashlib.sha256(prefijo).hexdigest(),
    )
    env = _envelope_commit(m)
    if mutar is not None:
        mutar(env)
    C = _bytes_evento(env)
    E = prefijo + C + tail
    return m, E, env


def test_ancla_valida_ok():
    """P + C sin tail: los 7 pasos se cumplen ⇒ OK."""
    m, E, _ = _build()
    r = verificar_commit_event_confirmado(m, E)
    assert r.ok, r.motivo


def test_ancla_con_tail_posterior_valido_ok():
    """Un tail posterior válido NO rompe el ancla (es de una U posterior)."""
    m, E, _ = _build(tail=b'{"id":"posterior"}\n')
    r = verificar_commit_event_confirmado(m, E)
    assert r.ok, r.motivo


def test_ancla_offset_mas_uno_roto():
    """`O + 1` ⇒ el framing no cae en un boundary ⇒ ROTO."""
    m, E, _ = _build()
    m = fx.estado_partida(
        evento_confirmado_id=m.evento_confirmado_id,
        eventos_byte_offset=m.eventos_byte_offset + 1,
        eventos_prefix_sha256=m.eventos_prefix_sha256,
    )
    assert not verificar_commit_event_confirmado(m, E).ok


# Nota: `test_ancla_offset_mas_uno` también prueba que `M` con offset distinto del
# real falla por framing o por hash (paso 1/2), nunca acepta un ancla desplazada.


def test_ancla_huella_incorrecta_roto():
    """`H` alterada ⇒ paso 1 falla ⇒ ROTO."""
    m, E, _ = _build()
    m = fx.estado_partida(
        evento_confirmado_id=m.evento_confirmado_id,
        eventos_byte_offset=m.eventos_byte_offset,
        eventos_prefix_sha256="0" * 64,
    )
    assert not verificar_commit_event_confirmado(m, E).ok


def test_ancla_cid_incorrecto_roto():
    """`CID` alterado ⇒ paso 3 falla ⇒ ROTO."""
    m, E, _ = _build()
    m = fx.estado_partida(
        evento_confirmado_id="otro_id",
        eventos_byte_offset=m.eventos_byte_offset,
        eventos_prefix_sha256=m.eventos_prefix_sha256,
    )
    assert not verificar_commit_event_confirmado(m, E).ok


def test_ancla_datos_mutados_campo_a_campo_roto():
    """`C.datos` con un campo cambiado respecto a `M` ⇒ paso 7 falla ⇒ ROTO (H14)."""

    def mutar(env: dict) -> None:
        env["datos"]["turno"] = 99

    m, E, _ = _build(mutar=mutar)
    assert not verificar_commit_event_confirmado(m, E).ok


def test_ancla_datos_campo_omitido_roto():
    """`C.datos` sin un campo de `M` ⇒ paso 7 falla ⇒ ROTO."""

    def mutar(env: dict) -> None:
        del env["datos"]["escena_actual"]

    m, E, _ = _build(mutar=mutar)
    assert not verificar_commit_event_confirmado(m, E).ok


def test_ancla_campo_extra_informativo_no_rompe():
    """Un cambio en un campo INFORMATIVO no load-bearing no rompe el ancla (NK1.3 r.1-bis)."""

    def mutar(env: dict) -> None:
        env["motivo"] = "otro motivo"
        env["actor"] = "otro actor"

    m, E, _ = _build(mutar=mutar)
    assert verificar_commit_event_confirmado(m, E).ok


def test_ancla_tool_distinto_roto():
    """`C.tool != "turno.confirmar"` ⇒ ROTO (paso 4)."""

    def mutar(env: dict) -> None:
        env["tool"] = "otra.tool"

    m, E, _ = _build(mutar=mutar)
    assert not verificar_commit_event_confirmado(m, E).ok


def test_ancla_tipo_fuera_de_tabla_roto():
    """`C.tipo` fuera de la tabla NK1.10 ⇒ ROTO (paso 5)."""

    def mutar(env: dict) -> None:
        env["tipo"] = "generico"

    m, E, _ = _build(mutar=mutar)
    assert not verificar_commit_event_confirmado(m, E).ok


def test_ancla_id_no_derivado_roto():
    """`C.id` no es el UUID5 derivado ⇒ ROTO (paso 6)."""

    def mutar(env: dict) -> None:
        env["id"] = "deadbeef"

    m, E, _ = _build(mutar=mutar)
    assert not verificar_commit_event_confirmado(m, E).ok


def test_ancla_campana_distinta_roto():
    """`C.datos.campaña_id != M.campaña_id` ⇒ ROTO (paso 6)."""

    def mutar(env: dict) -> None:
        env["datos"]["campaña_id"] = "otra"

    m, E, _ = _build(mutar=mutar)
    assert not verificar_commit_event_confirmado(m, E).ok


def test_ancla_commit_truncado_roto():
    """`C` sin el separador JSONL ⇒ framing falla ⇒ ROTO (paso 2)."""
    m = fx.estado_partida()
    env = _envelope_commit(m)
    C = json.dumps(env, ensure_ascii=False).encode()  # sin "\n"
    prefijo = b'{"id":"prev"}\n'
    E = prefijo + C
    m = fx.estado_partida(
        evento_confirmado_id=env["id"],
        eventos_byte_offset=len(prefijo),
        eventos_prefix_sha256=hashlib.sha256(prefijo).hexdigest(),
    )
    assert not verificar_commit_event_confirmado(m, E).ok


def test_ancla_evento_en_o_no_es_c_roto():
    """En `O` hay un Evento, pero no el `C` esperado (otro id) ⇒ ROTO."""
    prefijo = b'{"id":"prev"}\n'
    otro = {"id": "otro", "tipo": "x", "tool": "y", "datos": {}, "version_schema": 1}
    C = _bytes_evento(otro)
    E = prefijo + C
    m = fx.estado_partida(
        evento_confirmado_id="deadbeef",
        eventos_byte_offset=len(prefijo),
        eventos_prefix_sha256=hashlib.sha256(prefijo).hexdigest(),
    )
    assert not verificar_commit_event_confirmado(m, E).ok


def test_ancla_sin_ancla_roto():
    """`M` sin ancla (campos nulos) ⇒ ROTO."""
    m = fx.estado_partida()
    assert not verificar_commit_event_confirmado(m, b"").ok


def test_anti_autorreferencia_hash_excluye_c():
    """CONGELA la semántica: `H == sha256(bytes BEFORE C)`, no `sha256(P + C)`.

    Si alguien reintroduce la interpretación inclusiva (hash del prefijo + commit),
    este test falla.
    """
    m, E, _ = _build()
    prefijo = E[: m.eventos_byte_offset]
    assert m.eventos_prefix_sha256 == hashlib.sha256(prefijo).hexdigest()
    assert m.eventos_prefix_sha256 != hashlib.sha256(E).hexdigest()


def test_ancla_o_es_inicio_no_fin():
    """`eventos_byte_offset` es el INICIO de `C`, no el EOF posterior a él."""
    m, E, env = _build(tail=b'{"id":"posterior"}\n')
    C = _bytes_evento(env)
    assert m.eventos_byte_offset == len(E) - len(C) - len(b'{"id":"posterior"}\n')
    assert m.eventos_byte_offset + len(C) < len(E)  # hay tail posterior
