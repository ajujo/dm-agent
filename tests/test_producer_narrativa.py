"""Productor `N` (narrativa) de W6 — bytes exactos, unicode y `transicion_escena`.

Cubre la matriz del PLAN §W6: `N` compacto byte-idéntico (incluido multibyte),
`transicion_escena` con `tags[1]`, y `narrativa.registrar` **rechaza**
`transicion_escena` (NK9.5/K1.10). Añade equivalencia normal/replay y bytes erróneos.

Autoridad: kernel R1-05 NK1.5-ter/NK1.6/NK1.9/K1.10/NK6.1/NK7.3; PLAN §W6.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dm_agent.esquemas.narrativa import EntradaNarrativa
from dm_agent.estado.commit import ErrorPrepareIlegal
from dm_agent.estado.coordinador import ErrorPublicacionUnidad
from dm_agent.herramientas.narrativa import crear_tools_narrativa
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA
TS = w6.TIMESTAMP


def _entrada(**kwargs: object) -> EntradaNarrativa:
    base: dict[str, object] = {
        "id": "n1",
        "timestamp": TS,
        "campaña_id": CAMPAÑA,
        "tipo": "nota",
        "contenido": "contenido",
    }
    base.update(kwargs)
    return EntradaNarrativa(**base)  # type: ignore[arg-type]


def _setup(tmp_path: Path):
    w6.montar_campaña(tmp_path)
    return w6.abrir(tmp_path)


def _bytes_n(tmp_path: Path) -> bytes:
    return w6.ruta_n(tmp_path).read_bytes()


def test_n_bytes_sellados_identicos_al_renderer(tmp_path: Path) -> None:
    """Los bytes sellados coinciden con `bytes_de_entrada` del dueño real."""
    co = _setup(tmp_path)
    entrada = _entrada()
    preparado = co.preparar_n(entrada)
    efecto = w6.efecto(co, preparado)
    assert efecto.replay_envelope.payload_destino == efecto.prueba.bytes_canonicos_hex
    assert bytes.fromhex(efecto.prueba.bytes_canonicos_hex) == (
        GestorMemoriaNarrativa(tmp_path).bytes_de_entrada(entrada)
    )
    assert efecto.replay_envelope.dueño_escritor.writer_family == (
        "GestorMemoriaNarrativa.registrar_entrada"
    )


def test_n_normal_escribe_bytes_exactos(tmp_path: Path) -> None:
    """El efecto narrativo escribe EXACTAMENTE los bytes sellados."""
    co = _setup(tmp_path)
    entrada = _entrada()
    preparado = co.preparar_n(entrada)
    bytes_a = bytes.fromhex(w6.efecto(co, preparado).prueba.bytes_canonicos_hex)
    publicada = co.producir_efecto(preparado)
    assert _bytes_n(tmp_path) == bytes_a
    assert publicada.operaciones[0].efecto.estado == "APPLIED"


def test_n_unicode_multibyte_no_se_normaliza(tmp_path: Path) -> None:
    """Un contenido multibyte se conserva byte a byte (sin normalizar ni re-encodear)."""
    co = _setup(tmp_path)
    entrada = _entrada(contenido="cañón — ñandú 漢字 🎲")
    preparado = co.preparar_n(entrada)
    bytes_a = bytes.fromhex(w6.efecto(co, preparado).prueba.bytes_canonicos_hex)
    co.producir_efecto(preparado)
    assert _bytes_n(tmp_path) == bytes_a
    assert "cañón — ñandú 漢字 🎲" in _bytes_n(tmp_path).decode("utf-8")


def test_n_transicion_escena_conserva_tags_1(tmp_path: Path) -> None:
    """`transicion_escena` conserva `tags[1]` (destino normalizado) en los bytes."""
    co = _setup(tmp_path)
    entrada = _entrada(
        tipo="transicion_escena",
        tags=["transicion", "plaza-mayor", "enfoque", "pj:heroe"],
        titulo="a la plaza",
    )
    preparado = co.preparar_n(entrada)
    co.producir_efecto(preparado)
    registro = json.loads(_bytes_n(tmp_path).decode("utf-8").rstrip("\n"))
    assert registro["tipo"] == "transicion_escena"
    assert registro["tags"][1] == "plaza-mayor"


def test_narrativa_registrar_rechaza_transicion_escena(tmp_path: Path) -> None:
    """`narrativa.registrar` NO admite `transicion_escena` (NK9.5/K1.10)."""
    tools = crear_tools_narrativa(GestorMemoriaNarrativa(tmp_path))
    registrar = next(t for t in tools if t.nombre == "narrativa.registrar")
    resultado = registrar.ejecutar(
        None,
        campaña_id=CAMPAÑA,
        tipo="transicion_escena",
        contenido="x",
        tags=["transicion", "destino"],
    )
    assert resultado.ok is False
    assert any("transicion_escena" in e for e in resultado.errores)
    assert not w6.ruta_n(tmp_path).exists() or w6.ruta_n(tmp_path).read_bytes() == b""


def test_n_normal_y_replay_producen_los_mismos_bytes(tmp_path: Path) -> None:
    """Mismo efecto preparado: normal y replay dan el mismo `N` físico."""
    normal = tmp_path / "normal"
    w6.montar_campaña(normal)
    co_n = w6.abrir(normal)
    entrada_n = _entrada(id="n-normal")
    co_n.producir_efecto(co_n.preparar_n(entrada_n))

    replay = tmp_path / "replay"
    w6.montar_campaña(replay)
    co_r = w6.abrir(replay)
    entrada_r = _entrada(id="n-normal")
    h_r = co_r.preparar_n(entrada_r)
    co_r.recover_effect(co_r.leer_unidad(), h_r.effect_seq)

    assert _bytes_n(normal) == _bytes_n(replay)


def test_n_bytes_erroneos_misma_longitud_no_publica(tmp_path: Path) -> None:
    """Bytes físicos erróneos de igual longitud ⇒ NO `APPLIED`."""
    co = _setup(tmp_path)
    preparado = co.preparar_n(_entrada())
    bytes_a = bytes.fromhex(w6.efecto(co, preparado).prueba.bytes_canonicos_hex)
    falso = b"z" * (len(bytes_a) - 1) + b"\n"
    w6.ruta_n(tmp_path).write_bytes(falso)
    with pytest.raises(ErrorPublicacionUnidad):
        co.publicar_efecto(preparado)
    assert w6.leer_pending(tmp_path).operaciones[0].efecto.estado == "INTENT"


def test_n_no_escribe_bitacora_md(tmp_path: Path) -> None:
    """El productor N no materializa `bitacora.md` (proyección derivada, W10)."""
    co = _setup(tmp_path)
    co.producir_efecto(co.preparar_n(_entrada()))
    assert not (w6.ruta_n(tmp_path).parent / "bitacora.md").exists()


def test_n_segundo_append_pendiente_mismo_stream_rechazado(tmp_path: Path) -> None:
    """Preparar `N2` con `N1` aún INTENT ⇒ `ErrorPrepareIlegal`, cero writes; secuencial OK."""
    co = _setup(tmp_path)
    h1 = co.preparar_n(_entrada(id="n1"))
    pending_antes = w6.ruta_pending(tmp_path).read_bytes()
    with pytest.raises(ErrorPrepareIlegal):
        co.preparar_n(_entrada(id="n2"))
    assert w6.ruta_pending(tmp_path).read_bytes() == pending_antes
    assert w6.leer_pending(tmp_path).effects_enrolled == 1
    assert _bytes_n(tmp_path) == b""
    co.producir_efecto(h1)
    h2 = co.preparar_n(_entrada(id="n2"))
    publicada = co.producir_efecto(h2)
    assert publicada.operaciones[0].efecto.estado == "APPLIED"
    assert publicada.operaciones[1].efecto.estado == "APPLIED"
