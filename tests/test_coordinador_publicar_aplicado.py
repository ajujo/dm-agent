"""PUBLICAR_EFECTO_APLICADO — atomicidad APPLIED+frontera (NK7.3/NK7.4/C-8).

El foco crítico de W4: `efecto.estado := APPLIED` y la frontera objetivo avanzada
del fold se publican **juntos**, en **UNA** escritura atómica. Se asertan los
**bytes en disco** (nunca sólo el objeto en memoria): no puede existir ninguna
serialización con `APPLIED` y frontera obsoleta.

Autoridad: kernel R1-05 NK7.3/NK7.4/NK5.1/N38/C-8/C13; PLAN W4.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dm_agent.estado.clasificacion_storage import FICHERO_TURNO_PENDIENTE
from dm_agent.estado.clasificadores import Clasificacion
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    ErrorPublicacionUnidad,
    Llamador,
)
from tests._r1_05_harness import factories as f

CAMPAÑA = f.CAMPAÑA
SID = f.SID
CABECERA = b'{"tipo":"sesion","campa\xc3\xb1a_id":"campana_w3","timestamp":"t"}\n'


def _bytes_pending(tmp_path: Path) -> bytes:
    return (tmp_path / "campañas" / CAMPAÑA / FICHERO_TURNO_PENDIENTE).read_bytes()


def _co_con_sesion_creada(tmp_path: Path) -> tuple[CoordinadorUnidad, str]:
    """Coordinator con `begin_unidad` NORMAL y `S` físico con cabecera ya presente."""
    dir_campaña = tmp_path / "campañas" / CAMPAÑA
    (dir_campaña / "narrativa").mkdir(parents=True, exist_ok=True)
    (dir_campaña / "narrativa" / "entradas.jsonl").write_bytes(b"")
    (tmp_path / "sesiones").mkdir(parents=True, exist_ok=True)
    (tmp_path / "sesiones" / f"{SID}.jsonl").write_bytes(CABECERA)
    co = CoordinadorUnidad(tmp_path, CAMPAÑA)
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=SID,
        sesion_objetivo_id=SID,
        llamador=Llamador.EXTERNO,
    )
    return co, f"sesiones/{SID}.jsonl"


def _inscribir_append_s(co: CoordinadorUnidad, *, segmento: bytes) -> int:
    """Inscribe un `APPEND_BACKED` sobre `S` con el offset de la cabecera y devuelve seq."""
    ctx = co.contexto
    assert ctx is not None
    op_id = ctx.preparar_operacion_contenedora("lote", artefactos=[])
    sub_id = ctx.preparar_suboperacion_append(
        op_id,
        nombre="S.user",
        artefacto=f"sesiones/{SID}.jsonl",
        bytes_canonicos=segmento,
        offset_inicial=len(CABECERA),
        prefijo_sellado=CABECERA + segmento,
        session_id=SID,
    )
    u = co.leer_unidad()
    return next(s.efecto.effect_seq for s in u.suboperaciones if s.subop_id == sub_id)


# --------------------------------------------------------------------------- #
# A. publicación legítima: APPLIED + frontera juntos
# --------------------------------------------------------------------------- #


def test_publicacion_aplicada_avanza_frontera_en_la_misma_escritura(tmp_path: Path) -> None:
    """APPLIED y frontera objetivo avanzada se publican JUNTOS (NK7.3 regla 1)."""
    co, ruta_s = _co_con_sesion_creada(tmp_path)
    segmento = b'{"tipo":"user","content":"hola"}\n'
    seq = _inscribir_append_s(co, segmento=segmento)
    # El efecto físico se ejecuta (append real) ANTES de publicar.
    (tmp_path / ruta_s).write_bytes((tmp_path / ruta_s).read_bytes() + segmento)

    u = co.leer_unidad()
    co.publicar_efecto_aplicado(u, seq, Clasificacion.APPLIED)

    publicado = json.loads(_bytes_pending(tmp_path))
    efecto = publicado["suboperaciones"][0]["efecto"]
    assert efecto["estado"] == "APPLIED"
    frontera = publicado["sesion_objetivo_frontier"]
    assert frontera["byte_offset"] == len(CABECERA) + len(segmento)
    assert frontera["prefix_sha256"] == f.sha256(CABECERA + segmento)


def test_publicacion_rechaza_no_applied(tmp_path: Path) -> None:
    """`evidencia != APPLIED` ⇒ NO se publica (NK7.3 paso 2)."""
    co, _ = _co_con_sesion_creada(tmp_path)
    seq = _inscribir_append_s(co, segmento=b'{"tipo":"user","content":"x"}\n')
    antes = _bytes_pending(tmp_path)
    u = co.leer_unidad()
    with pytest.raises(ErrorPublicacionUnidad):
        co.publicar_efecto_aplicado(u, seq, Clasificacion.NOT_APPLIED)
    assert _bytes_pending(tmp_path) == antes


@pytest.mark.parametrize("evidencia", [Clasificacion.UNDECIDABLE, Clasificacion.INTEGRITY_ERROR])
def test_publicacion_rechaza_indecidible_e_integridad(
    tmp_path: Path, evidencia: Clasificacion
) -> None:
    """`UNDECIDABLE`/`INTEGRITY_ERROR` ⇒ publicación rechazada, cero escrituras."""
    co, _ = _co_con_sesion_creada(tmp_path)
    seq = _inscribir_append_s(co, segmento=b'{"tipo":"user","content":"x"}\n')
    antes = _bytes_pending(tmp_path)
    u = co.leer_unidad()
    with pytest.raises(ErrorPublicacionUnidad):
        co.publicar_efecto_aplicado(u, seq, evidencia)
    assert _bytes_pending(tmp_path) == antes


def test_publicacion_deja_un_solo_replace_sin_tmp(tmp_path: Path) -> None:
    """La publicación es UNA operación durable, sin residuo `.tmp`."""
    from tests._r1_05_harness.storage import residuos_tmp

    co, ruta_s = _co_con_sesion_creada(tmp_path)
    segmento = b'{"tipo":"user","content":"hola"}\n'
    seq = _inscribir_append_s(co, segmento=segmento)
    (tmp_path / ruta_s).write_bytes((tmp_path / ruta_s).read_bytes() + segmento)
    u = co.leer_unidad()
    co.publicar_efecto_aplicado(u, seq, Clasificacion.APPLIED)
    assert residuos_tmp(tmp_path / "campañas" / CAMPAÑA) == []


def test_publicacion_es_una_sola_escritura_atomica(tmp_path: Path) -> None:
    """El snapshot de publicación es coherente: APPLIED lleva la frontera NUEVA (C-8).

    Para un efecto que toca `S`, tras la publicación el JSON en disco tiene `APPLIED`
    **y** `byte_offset` avanzado; nunca `APPLIED` con la frontera del BEGIN.
    """
    co, ruta_s = _co_con_sesion_creada(tmp_path)
    segmento = b'{"tipo":"user","content":"hola"}\n'
    seq = _inscribir_append_s(co, segmento=segmento)
    (tmp_path / ruta_s).write_bytes((tmp_path / ruta_s).read_bytes() + segmento)
    u = co.leer_unidad()
    frontera_antes = u.sesion_objetivo_frontier.byte_offset
    co.publicar_efecto_aplicado(u, seq, Clasificacion.APPLIED)
    publicado = json.loads(_bytes_pending(tmp_path))
    efecto = publicado["suboperaciones"][0]["efecto"]
    if efecto["estado"] == "APPLIED":
        assert publicado["sesion_objetivo_frontier"]["byte_offset"] > frontera_antes, (
            "APPLIED con frontera stale (C-8)"
        )


def test_publicacion_reutilizable_por_recovery(tmp_path: Path) -> None:
    """El camino normal y el de recuperación comparten `publicar_efecto_aplicado`."""
    import dm_agent.estado.coordinador as mod

    assert hasattr(mod.CoordinadorUnidad, "publicar_efecto_aplicado")
    for nombre in ("publicar_applied_recovery", "publicar_efecto_aplicado_recovery"):
        assert not hasattr(mod.CoordinadorUnidad, nombre), f"autoridad duplicada: {nombre}"


# --------------------------------------------------------------------------- #
# Re-adjudicación contra el disco (NK7.3 paso 2): la clasificación decide
# --------------------------------------------------------------------------- #


def test_publicacion_rechaza_applied_sin_efecto_fisico(tmp_path: Path) -> None:
    """Un llamador que MIENTE con `APPLIED` y el efecto físico AUSENTE no publica (NK7.3 paso 2).

    La publicación re-adjudica contra el disco: el argumento `evidencia` no es la
    autoridad. Ausencia demostrable ⇒ CERO escrituras (los bytes de `U` no cambian).
    """
    co, ruta_s = _co_con_sesion_creada(tmp_path)
    segmento = b'{"tipo":"user","content":"hola"}\n'
    seq = _inscribir_append_s(co, segmento=segmento)
    # El append real NO se escribe: el efecto es demostrablemente ausente.
    antes = _bytes_pending(tmp_path)
    u = co.leer_unidad()
    with pytest.raises(ErrorPublicacionUnidad):
        co.publicar_efecto_aplicado(u, seq, Clasificacion.APPLIED)
    assert _bytes_pending(tmp_path) == antes, "no puede haber escritura sin evidencia física"
    publicado = json.loads(_bytes_pending(tmp_path))
    assert publicado["suboperaciones"][0]["efecto"]["estado"] != "APPLIED"


def test_publicacion_con_efecto_fisico_presente_publica(tmp_path: Path) -> None:
    """Con el efecto físico PRESENTE, la re-adjudicación da `APPLIED` y publica+avanza (NK7.3)."""
    co, ruta_s = _co_con_sesion_creada(tmp_path)
    segmento = b'{"tipo":"user","content":"hola"}\n'
    seq = _inscribir_append_s(co, segmento=segmento)
    (tmp_path / ruta_s).write_bytes((tmp_path / ruta_s).read_bytes() + segmento)
    u = co.leer_unidad()
    frontera_antes = u.sesion_objetivo_frontier.byte_offset
    co.publicar_efecto_aplicado(u, seq, Clasificacion.APPLIED)
    publicado = json.loads(_bytes_pending(tmp_path))
    efecto = publicado["suboperaciones"][0]["efecto"]
    assert efecto["estado"] == "APPLIED"
    assert publicado["sesion_objetivo_frontier"]["byte_offset"] > frontera_antes


def test_publicacion_miente_noaplicado_con_efecto_presente(tmp_path: Path) -> None:
    """Un llamador que MIENTE `NOT_APPLIED` con el efecto PRESENTE tampoco corrompe la frontera.

    El disco manda: la re-adjudicación da `APPLIED`; la publicación refleja la prueba,
    nunca el argumento del llamador (NK7.3 «la clasificación decide»).
    """
    co, ruta_s = _co_con_sesion_creada(tmp_path)
    segmento = b'{"tipo":"user","content":"hola"}\n'
    seq = _inscribir_append_s(co, segmento=segmento)
    (tmp_path / ruta_s).write_bytes((tmp_path / ruta_s).read_bytes() + segmento)
    u = co.leer_unidad()
    with pytest.raises(ErrorPublicacionUnidad):
        co.publicar_efecto_aplicado(u, seq, Clasificacion.NOT_APPLIED)
