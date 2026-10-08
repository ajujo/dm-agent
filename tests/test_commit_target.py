"""`TARGET` (NK9.5): 15 campos, coherencia offset↔huella, escena y ejes vivos (W5).

Autoridad: kernel R1-05 NK9.5/NK9.6/NK7.4/NK1.1; PLAN W5 (`tests/test_commit_target.py`).
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from dm_agent.esquemas.estado import EstadoPartida, FaseActual
from dm_agent.estado.commit import (
    construir_commit_event,
    derivar_ejes_vivos,
    recomponer_target,
)
from dm_agent.estado.fronteras import frontier_objetivo_esperado
from dm_agent.nucleo.identidad import commit_event_id
from tests._r1_05_harness import w5

#: Los 15 campos del `EstadoPartida` v2 (NK9.5). La lista es la del esquema real.
CAMPOS_V2 = (
    "id",
    "campaña_id",
    "personaje_activo_id",
    "fase_actual",
    "escena_actual",
    "capitulo_id",
    "turno",
    "sesion_id",
    "sesion_bytes_confirmados",
    "sesion_prefix_sha256",
    "evento_confirmado_id",
    "eventos_byte_offset",
    "eventos_prefix_sha256",
    "narrativa_bytes_confirmados",
    "narrativa_prefix_sha256",
    "version_schema",
)


def test_target_es_estado_partida_completo(tmp_path: Path) -> None:
    """El `TARGET` es un `EstadoPartida` v3 con los 16 campos del esquema."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    cid = commit_event_id(w5.CAMPAÑA, u.turno_tx_id)
    rec = recomponer_target(u, tmp_path, commit_id=cid)
    assert isinstance(rec.estado, EstadoPartida)
    assert set(rec.estado.model_dump().keys()) == set(CAMPOS_V2)


def test_target_turno_avanza_para_normal(tmp_path: Path) -> None:
    """`NORMAL` incrementa el contador conversacional `turno` (NK1.10/NK9.5)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    rec = recomponer_target(u, tmp_path, commit_id="x")
    assert rec.estado.turno == u.turno_base + 1


def test_target_offset_eventos_es_precommit_y_huella_excluye_c(tmp_path: Path) -> None:
    """`O = len(E)` ANTES de `C`; `H = sha256(E[0:O])` excluye el commit event (C-1)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    # `E` tiene un evento previo (predecesor): lo escribimos para probar que O lo incluye.
    previo = '{"id":"prev","tipo":"daño_aplicado","tool":"x","datos":{}}\n'.encode()
    w5.ruta_e(tmp_path).write_bytes(previo)
    rec = recomponer_target(u, tmp_path, commit_id="x")
    assert rec.estado.eventos_byte_offset == len(previo)
    assert rec.estado.eventos_prefix_sha256 == hashlib.sha256(previo).hexdigest()


def test_target_sesion_frontera_es_el_fold(tmp_path: Path) -> None:
    """`sesion_bytes_confirmados`/`sesion_prefix_sha256` son la frontera OBJETIVO del fold."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    fold = frontier_objetivo_esperado(u)
    assert fold is not None
    rec = recomponer_target(u, tmp_path, commit_id="x")
    assert rec.estado.sesion_bytes_confirmados == fold.byte_offset
    assert rec.estado.sesion_id == fold.session_id
    # La huella del TARGET se recomputa del prefijo físico real (C-2).
    datos = (tmp_path / "sesiones" / f"{w5.SID}.jsonl").read_bytes()
    assert rec.estado.sesion_prefix_sha256 == hashlib.sha256(datos[: fold.byte_offset]).hexdigest()


def test_target_narrativa_frontera_final(tmp_path: Path) -> None:
    """`narrativa_bytes_confirmados`/`prefix_sha256` son la frontera física final de `N` (C-2)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    entrada_n = b'{"tipo":"narrativa"}\n'
    (tmp_path / w5.RUTA_N).write_bytes(entrada_n)
    rec = recomponer_target(u, tmp_path, commit_id="x")
    assert rec.estado.narrativa_bytes_confirmados == len(entrada_n)
    assert rec.estado.narrativa_prefix_sha256 == hashlib.sha256(entrada_n).hexdigest()


def test_target_id_es_el_de_m_si_existe(tmp_path: Path) -> None:
    """El `id` del manifest NO cambia de unidad en unidad (NK9.5)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    rec = recomponer_target(u, tmp_path, commit_id="x")
    assert rec.estado.id == "m1"


def test_ejes_vivos_escena_predecesora_sin_subops(tmp_path: Path) -> None:
    """Sin subops de escena APPPLIED, la escena es la del predecesor (NK9.5)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    rec = recomponer_target(u, tmp_path, commit_id="x")
    assert rec.estado.escena_actual == ""  # escena del predecesor (vacía en el M montado)


def test_precedencia_personaje_activo_combate_primero(tmp_path: Path) -> None:
    """(1) combate activo manda sobre la copia probada del predecesor (NK9.6)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    fase, personaje = derivar_ejes_vivos(
        u, tmp_path, combate_activo_personaje="pj:heroe", fichas=["pj:heroe", "pj:otro"]
    )
    assert fase is FaseActual.COMBATE
    assert personaje == "pj:heroe"


def test_precedencia_personaje_unica_ficha(tmp_path: Path) -> None:
    """(4) sin combate ni predecesor válido, la única ficha de la campaña (NK9.6)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    fase, personaje = derivar_ejes_vivos(u, tmp_path, fichas=["pj:solo"])
    assert fase is FaseActual.EXPLORACION
    assert personaje == "pj:solo"


def test_commit_event_datos_igual_a_target_campo_a_campo(tmp_path: Path) -> None:
    """`C.datos` contiene el `TARGET` canónico completo (NK9.3/NK1.3 r.1-bis paso 7)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    cid = commit_event_id(w5.CAMPAÑA, u.turno_tx_id)
    rec = recomponer_target(u, tmp_path, commit_id=cid)
    ev = construir_commit_event(u, rec.estado, timestamp="2026-01-01T00:00:00+00:00")
    m_dump = rec.estado.model_dump()
    for campo in CAMPOS_V2:
        assert ev.datos[campo] == m_dump[campo], campo
    assert ev.datos["campaña_id"] == w5.CAMPAÑA
    assert ev.datos["turno_tx_id"] == u.turno_tx_id
