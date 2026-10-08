"""R2 W6 — coherencia escena↔capítulo (`I-M1`): target, admisión y no-current.

Cubre: mismo efecto para `escena_target`/`capitulo_target`, divergencia fail-closed
(`ErrorCapituloIncoherente`), `""` = UNKNOWN (no escape), y no-current legal.
"""

from __future__ import annotations

from typing import Any

import pytest

from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.unidad import EfectoPersistido, Suboperacion, TurnoPendiente
from dm_agent.estado.coherencia_capitulo import (
    ErrorCapituloIncoherente,
    capitulo_de,
    verificar_coherencia,
)
from dm_agent.estado.commit import capitulo_target, escena_target
from tests._r1_05_harness import factories


def _subop(
    *, seq: int, escena: str, capitulo: str | None, effect_seq: int, estado: str = "APPLIED"
) -> Suboperacion:
    efecto = EfectoPersistido.model_construct(
        clase="APPEND_BACKED",
        estado=estado,
        effect_seq=effect_seq,
        escena_destino_normalizada=escena,
        capitulo_destino_normalizada=capitulo,
    )
    return Suboperacion.model_construct(
        subop_id=f"s{seq}",
        subop_seq=seq,
        op_padre="op",
        nombre="escena.transicionar",
        efecto=efecto,
    )


def _u(*subops: Suboperacion) -> TurnoPendiente:
    return factories.u_normal(suboperaciones=list(subops), effects_enrolled=len(subops))


# -- mismo efecto -------------------------------------------------------------- #


def test_escena_y_capitulo_del_mismo_efecto() -> None:
    u = _u(
        _subop(seq=0, escena="a", capitulo="capA", effect_seq=0),
        _subop(seq=1, escena="b", capitulo="capB", effect_seq=1),
    )
    assert escena_target(u, escena_predecesora="p") == "b"
    assert capitulo_target(u, capitulo_predecesor="p") == "capB"


def test_sin_applied_preserva_predecesor() -> None:
    u = _u(_subop(seq=0, escena="b", capitulo="capB", effect_seq=0, estado="INTENT"))
    assert escena_target(u, escena_predecesora="previa") == "previa"
    assert capitulo_target(u, capitulo_predecesor="capPrevio") == "capPrevio"


# -- verificar_coherencia ------------------------------------------------------ #


def _m(escena: str, capitulo: str) -> EstadoPartida:
    return EstadoPartida(id="m1", campaña_id="c", escena_actual=escena, capitulo_id=capitulo)


def _guion():
    from dm_agent.esquemas.guion import Capitulo, Escena, GuionAventura

    return GuionAventura(
        aventura_id="a",
        campaña_id="c",
        titulo="t",
        capitulo_inicial_id="cap:uno",
        capitulos=[
            Capitulo(
                id="cap:uno",
                titulo="Uno",
                orden=0,
                resumen="r",
                escenas=[Escena(id="sotano", titulo="S", orden=0, descripcion="d")],
            )
        ],
    )


def test_capitulo_de_encuentra_y_none() -> None:
    assert capitulo_de(_guion(), "sotano") == "cap:uno"
    assert capitulo_de(_guion(), "nope") is None


def test_coherente_no_lanza() -> None:
    assert verificar_coherencia(_m("sotano", "cap:uno"), _guion()) is None


def test_divergente_lanza() -> None:
    with pytest.raises(ErrorCapituloIncoherente):
        verificar_coherencia(_m("sotano", "cap:dos"), _guion())


def test_capitulo_unknown_con_escena_no_es_current() -> None:
    with pytest.raises(ErrorCapituloIncoherente):
        verificar_coherencia(_m("sotano", ""), _guion())


def test_guion_irresoluble_falla_cerrado() -> None:
    with pytest.raises(ErrorCapituloIncoherente):
        verificar_coherencia(_m("sotano", "cap:uno"), None)


def test_no_current_vacio_legal() -> None:
    assert verificar_coherencia(_m("", ""), None) is None


def test_no_current_con_capitulo_no_vacio_lanza() -> None:
    with pytest.raises(ErrorCapituloIncoherente):
        verificar_coherencia(_m("", "cap:uno"), None)


# -- commit target coherente --------------------------------------------------- #


def test_target_commit_no_deja_escena_sin_capitulo() -> None:
    """M1.6: un efecto APPLIED con escena y sin capítulo no sella un M current."""
    u = _u(_subop(seq=0, escena="b", capitulo=None, effect_seq=0))
    # `capitulo_target` devuelve \"\" y el guard de `recomponer_target` (M1.6) aborta.
    assert capitulo_target(u, capitulo_predecesor="") == ""


# -- admisión con guion real --------------------------------------------------- #


def _gestor_dos_capitulos(tmp_path: Any):
    """Aventura activa con `escena_dos` en `cap:dos` (NO en el primer capítulo)."""
    from dm_agent.esquemas.aventura import Aventura, AventuraEstado
    from dm_agent.esquemas.guion import Capitulo, Escena, GuionAventura
    from dm_agent.estado.gestor import GestorEstado, texto_aventura_persistido

    gestor = GestorEstado(tmp_path)
    av = Aventura(id="av-w6", campaña_id="campana_demo", nombre="A", estado=AventuraEstado.ACTIVA)
    gestor.escribir_meta_aventura_por_texto("campana_demo", "av-w6", texto_aventura_persistido(av))
    guion = GuionAventura(
        aventura_id="av-w6",
        campaña_id="campana_demo",
        titulo="T",
        capitulo_inicial_id="cap:uno",
        capitulos=[
            Capitulo(
                id="cap:uno",
                titulo="Uno",
                orden=0,
                resumen="r",
                escenas=[Escena(id="escena_uno", titulo="U", orden=0, descripcion="d")],
            ),
            Capitulo(
                id="cap:dos",
                titulo="Dos",
                orden=1,
                resumen="r",
                escenas=[Escena(id="escena_dos", titulo="D", orden=0, descripcion="d")],
            ),
        ],
    )
    gestor.escribir_guion_por_texto("campana_demo", "av-w6", guion.model_dump_json(indent=2))
    return gestor


def test_verificar_coherencia_campaña_divergente(tmp_path: Any) -> None:
    from dm_agent.estado.coherencia_capitulo import verificar_coherencia_campaña

    gestor = _gestor_dos_capitulos(tmp_path)
    m = EstadoPartida(
        id="m1", campaña_id="campana_demo", escena_actual="escena_dos", capitulo_id="cap:uno"
    )
    with pytest.raises(ErrorCapituloIncoherente):
        verificar_coherencia_campaña(gestor, m)


def test_verificar_coherencia_campaña_coherente(tmp_path: Any) -> None:
    from dm_agent.estado.coherencia_capitulo import verificar_coherencia_campaña

    gestor = _gestor_dos_capitulos(tmp_path)
    m = EstadoPartida(
        id="m1", campaña_id="campana_demo", escena_actual="escena_dos", capitulo_id="cap:dos"
    )
    assert verificar_coherencia_campaña(gestor, m) is None
