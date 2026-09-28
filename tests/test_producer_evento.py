"""Productor `E` (eventos) de W6 — envolvente completa, multi-evento y frontera W5.

Cubre la matriz del PLAN §W6: `EVENT_BACKED` con envolvente completa; multi-evento
todos/ninguno/subconjunto; payload erróneo mismo `id`; y la **reserva del commit
event** de W5 (el productor general no escribe `C`).

Autoridad: kernel R1-05 NK1.5-bis/NK1.7-bis/NK5.1/NK6.1/NK9.3; PLAN §W6.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dm_agent.esquemas.unidad import TIPO_COMMIT_POR_CLASE
from dm_agent.estado.clasificadores import (
    Clasificacion,
    clasificar_prueba_evento,
    eventos_por_id,
)
from dm_agent.estado.coordinador import (
    ErrorProductorUnidad,
    ErrorPublicacionUnidad,
    clasificar_efecto,
)
from dm_agent.estado.eventos import EventoDivergente, RegistroEventosEstado
from dm_agent.nucleo.identidad import commit_event_id
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA
TS = w6.TIMESTAMP


def _setup(tmp_path: Path):
    w6.montar_campaña(tmp_path)
    return w6.abrir(tmp_path)


def _escribir(tmp_path: Path, evento) -> None:
    """Escribe un evento físico (montaje de test, no efecto de producto)."""
    ruta = w6.ruta_e(tmp_path)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("a", encoding="utf-8") as f:
        f.write(evento.model_dump_json() + "\n")


def _bytes_e(tmp_path: Path) -> bytes:
    ruta = w6.ruta_e(tmp_path)
    return ruta.read_bytes() if ruta.exists() else b""


def test_evento_envolvente_completa(tmp_path: Path) -> None:
    """La envolvente sella evento_id, familia y `EVENT_SET` con los bytes esperados."""
    co = _setup(tmp_path)
    ev = w6.evento("ev1")
    preparado = co.preparar_evento([ev])
    efecto = w6.efecto(co, preparado)
    assert efecto.replay_envelope.dueño_escritor.writer_family == "RegistroEventosEstado"
    assert efecto.replay_envelope.evento_id == "ev1"
    after = efecto.replay_envelope.after_state_esperado
    assert after is not None and after.discriminator == "EVENT_SET"
    assert after.eventos_esperados == [ev.model_dump_json()]


def test_evento_todos_presentes_publica_aplicado(tmp_path: Path) -> None:
    """Todos los eventos presentes e iguales ⇒ `APPLIED` y publicación."""
    co = _setup(tmp_path)
    e1, e2 = w6.evento("e1"), w6.evento("e2")
    preparado = co.preparar_evento([e1, e2])
    _escribir(tmp_path, e1)
    _escribir(tmp_path, e2)
    publicada = co.publicar_efecto(preparado)
    sub = publicada.suboperaciones[0]
    assert sub.efecto.estado == "APPLIED"


def test_evento_ninguno_presente_replaya_todos(tmp_path: Path) -> None:
    """Ninguno presente ⇒ `NOT_APPLIED`; recovery replay escribe AMBOS."""
    co = _setup(tmp_path)
    e1, e2 = w6.evento("e1"), w6.evento("e2")
    preparado = co.preparar_evento([e1, e2])
    with pytest.raises(ErrorPublicacionUnidad):
        co.publicar_efecto(preparado)
    resultado = co.recover_effect(co.leer_unidad(), preparado.effect_seq)
    assert resultado.estado.value == "APPLIED"
    datos = _bytes_e(tmp_path).decode("utf-8").splitlines()
    assert [json.loads(x)["id"] for x in datos] == ["e1", "e2"]


def test_evento_subconjunto_es_undecidable(tmp_path: Path) -> None:
    """Subconjunto propio presente ⇒ `UNDECIDABLE` (fail-closed, sin replay parcial)."""
    co = _setup(tmp_path)
    e1, e2 = w6.evento("e1"), w6.evento("e2")
    preparado = co.preparar_evento([e1, e2])
    _escribir(tmp_path, e1)
    with pytest.raises(ErrorPublicacionUnidad):
        co.publicar_efecto(preparado)
    efecto = w6.efecto(co, preparado)
    observados = eventos_por_id([e1])
    assert clasificar_prueba_evento(efecto.prueba, observados) is Clasificacion.UNDECIDABLE
    resultado = co.recover_effect(co.leer_unidad(), preparado.effect_seq)
    assert resultado.estado.value == "RECOVERY_REQUIRED"


def test_evento_mismo_id_payload_distinto_integrity_error(tmp_path: Path) -> None:
    """Mismo `id` con payload distinto ⇒ `INTEGRITY_ERROR` (no APPLIED, no corrige)."""
    co = _setup(tmp_path)
    preparado = co.preparar_evento([w6.evento("ev1")])
    divergente = w6.evento("ev1", datos={"otra": True})
    _escribir(tmp_path, divergente)
    efecto = w6.efecto(co, preparado)
    real = clasificar_efecto(efecto, co.leer_unidad(), raiz=co.raiz, campaña_id=co.campaña_id)
    assert real is Clasificacion.INTEGRITY_ERROR
    with pytest.raises(ErrorPublicacionUnidad):
        co.publicar_efecto(preparado)


def test_evento_linea_parcial_fail_closed(tmp_path: Path) -> None:
    """Una línea física truncada no demuestra `APPLIED` (fail-closed)."""
    co = _setup(tmp_path)
    preparado = co.preparar_evento([w6.evento("ev1")])
    w6.ruta_e(tmp_path).write_bytes(b'{"id":"ev1", "tipo":')
    with pytest.raises(ErrorPublicacionUnidad):
        co.publicar_efecto(preparado)


def test_evento_no_puede_escribir_commit_event_por_id(tmp_path: Path) -> None:
    """El productor general E rechaza el `id` canónico del commit (reservado a W5)."""
    co = _setup(tmp_path)
    u = co.leer_unidad()
    prohibido = w6.evento(commit_event_id(CAMPAÑA, u.turno_tx_id))
    with pytest.raises(ErrorProductorUnidad):
        co.preparar_evento([prohibido])


def test_evento_no_puede_escribir_commit_event_por_tipo(tmp_path: Path) -> None:
    """El productor general E rechaza el `tipo` de commit del tipo de unidad."""
    co = _setup(tmp_path)
    tipo_commit = TIPO_COMMIT_POR_CLASE["NORMAL"]
    with pytest.raises(ErrorProductorUnidad):
        co.preparar_evento([w6.evento("ev-no-commit", tipo=tipo_commit)])


def test_evento_escritor_deduplica_y_no_corrige(tmp_path: Path) -> None:
    """`escribir_bytes_evento`: mismo id+payload no reescribe; distinto payload falla."""
    registro = RegistroEventosEstado(tmp_path)
    ev = w6.evento("ev1")
    datos = registro.bytes_de_evento(ev)
    _, escrito = registro.escribir_bytes_evento(CAMPAÑA, ev, datos)
    assert escrito is True
    _, repetido = registro.escribir_bytes_evento(CAMPAÑA, ev, datos)
    assert repetido is False
    with pytest.raises(EventoDivergente):
        registro.escribir_bytes_evento(CAMPAÑA, w6.evento("ev1", datos={"x": 1}), b"")


def test_evento_extra_valido_no_impide_aplicado(tmp_path: Path) -> None:
    """Un evento VALIDO extra (no reclamado por la prueba) no impide `APPLIED`."""
    co = _setup(tmp_path)
    esperado = w6.evento("esperado")
    preparado = co.preparar_evento([esperado])
    _escribir(tmp_path, esperado)
    _escribir(tmp_path, w6.evento("ajeno"))
    publicada = co.publicar_efecto(preparado)
    assert publicada.suboperaciones[0].efecto.estado == "APPLIED"
    ids = [json.loads(x)["id"] for x in _bytes_e(tmp_path).decode("utf-8").splitlines()]
    assert ids == ["esperado", "ajeno"]
