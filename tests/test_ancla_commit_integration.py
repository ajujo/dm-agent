"""Ancla de commit verificada sobre bytes REALES tras `unlink U` (W5).

Cubre NK1.3 r.1-bis (§A55), la anti-autorreferencia (H excluye C), el offset multibyte
y la igualdad campo a campo de `C.datos`. Autoridad: kernel R1-05 NK1.3 r.1-bis/N37;
PLAN W5 (`tests/test_ancla_commit_integration.py`).
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.estado.ancla_commit import (
    CAMPOS_ESTADO_PARTIDA,
    verificar_commit_event_confirmado,
)
from dm_agent.estado.commit import medir_prefijo_precommit
from tests._r1_05_harness import w5


def _commit_y_leer(tmp_path: Path) -> tuple[EstadoPartida, bytes]:
    m = w5.unidad_lista_para_commit(tmp_path)
    m.coordinador.commit_unidad(m.coordinador.leer_unidad(), timestamp="2026-01-01T00:00:00+00:00")
    assert not w5.ruta_pending(tmp_path).exists()  # U retirada
    return w5.leer_m(tmp_path), w5.ruta_e(tmp_path).read_bytes()


def test_ancla_verifica_con_m_y_e_tras_unlink(tmp_path: Path) -> None:
    """Tras `unlink U`, el ancla se verifica con `M` + `E` solos (§A55)."""
    m, e_bytes = _commit_y_leer(tmp_path)
    resultado = verificar_commit_event_confirmado(m, e_bytes)
    assert resultado.ok, resultado.motivo


def test_ancla_validada_independientemente(tmp_path: Path) -> None:
    """`O`/`H`/`id`/`C.datos` se validan de forma independiente del verificador."""
    m, e_bytes = _commit_y_leer(tmp_path)
    o = m.eventos_byte_offset
    assert o is not None
    # O es el offset de INICIO de C, no el EOF.
    assert o < len(e_bytes)
    # H = sha256(E[0:O]) EXCLUYE C.
    assert m.eventos_prefix_sha256 == hashlib.sha256(e_bytes[:o]).hexdigest()
    # El registro en O empieza exactamente ahí y su id == evento_confirmado_id.
    assert e_bytes[o - 1 : o] == b"\n" or o == 0
    fin = e_bytes.find(b"\n", o)
    import json

    c = json.loads(e_bytes[o:fin].decode("utf-8"))
    assert c["id"] == m.evento_confirmado_id
    # C.datos == M campo a campo.
    m_dump = m.model_dump()
    for campo in CAMPOS_ESTADO_PARTIDA:
        assert c["datos"][campo] == m_dump[campo], campo


def test_anti_autorreferencia_prefix_no_incluye_c(tmp_path: Path) -> None:
    """`H = sha256(prefix)`; `H_wrong = sha256(prefix + C)` es rechazado (anti-self-reference)."""
    m, e_bytes = _commit_y_leer(tmp_path)
    o = m.eventos_byte_offset
    assert o is not None
    fin = e_bytes.find(b"\n", o)
    c_bytes = e_bytes[o : fin + 1]
    h_expected = hashlib.sha256(e_bytes[:o]).hexdigest()
    h_wrong = hashlib.sha256(e_bytes[:o] + c_bytes).hexdigest()
    assert m.eventos_prefix_sha256 == h_expected
    assert m.eventos_prefix_sha256 != h_wrong
    # El verificador acepta el prefix correcto y rechaza la huella que incluiría C.
    assert verificar_commit_event_confirmado(m, e_bytes).ok
    m_malo = m.model_copy(update={"eventos_prefix_sha256": h_wrong})
    assert not verificar_commit_event_confirmado(m_malo, e_bytes).ok


def test_no_existe_commit_event_sha256_en_m(tmp_path: Path) -> None:
    """`M` NO tiene huella de `C` (prohibido por anti-autorreferencia)."""
    m, _ = _commit_y_leer(tmp_path)
    assert "commit_event_sha256" not in m.model_dump()


def test_offset_multibyte_es_byte_no_char(tmp_path: Path) -> None:
    """`O` es `len(bytes)`: con un prefijo UTF-8 multibyte, O cuenta BYTES (NK9.2 paso 4)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    texto = "ñáéíóú"  # multibyte
    prefijo = (
        '{"id":"prev","tipo":"daño_aplicado","tool":"x","datos":{"t":"' + texto + '"}}\n'
    ).encode()
    w5.ruta_e(tmp_path).write_bytes(prefijo)
    medida = medir_prefijo_precommit(w5.ruta_e(tmp_path))
    assert medida.offset == len(prefijo)
    assert medida.offset != len(prefijo.decode("utf-8"))  # no es len(str)
    del m


def test_c_datos_difiere_de_m_rechazado_campo_a_campo(tmp_path: Path) -> None:
    """Mutar un campo load-bearing de `C.datos` respecto a `M` ⇒ ancla ROTA."""
    m, e_bytes = _commit_y_leer(tmp_path)
    # Sustituir el registro de commit por uno con `turno` distinto en `datos`.
    o = m.eventos_byte_offset
    assert o is not None
    fin = e_bytes.find(b"\n", o)
    c_bytes = e_bytes[o : fin + 1]
    import json

    c = json.loads(c_bytes.decode("utf-8"))
    c["datos"]["turno"] = 999
    malo = (json.dumps(c, ensure_ascii=False) + "\n").encode("utf-8")
    e_malo = e_bytes[:o] + malo
    assert not verificar_commit_event_confirmado(m, e_malo).ok


def test_commit_event_datos_contiene_fronteras_portantes(tmp_path: Path) -> None:
    """`C.datos` lleva las fronteras portantes (`sesion`/`eventos`/`narrativa`)."""
    m, e_bytes = _commit_y_leer(tmp_path)
    o = m.eventos_byte_offset
    assert o is not None
    fin = e_bytes.find(b"\n", o)
    import json

    c = json.loads(e_bytes[o:fin].decode("utf-8"))
    assert set(c["datos"]["fronteras"].keys()) == {"sesion", "eventos", "narrativa"}
    assert c["datos"]["fronteras"]["eventos"]["byte_offset"] == o


def test_tail_posterior_valido_no_invalida_el_ancla(tmp_path: Path) -> None:
    """`C` exacto + cola de una `U` POSTERIOR ⇒ el ancla anterior sigue VÁLIDA (NK1.3 r.1-bis)."""
    from dm_agent.esquemas.evento import Evento

    m, e_bytes = _commit_y_leer(tmp_path)
    posterior = Evento(id="post1", tipo="daño_aplicado", tool="x", datos={})
    e_con_tail = e_bytes + posterior.model_dump_json().encode("utf-8") + b"\n"
    assert verificar_commit_event_confirmado(m, e_con_tail).ok


def test_tail_corrupto_no_afecta_al_ancla_del_commit(tmp_path: Path) -> None:
    """Una cola corrupta tras `C` no invalida el ancla (es materia de W2b/atribuir_tail)."""
    m, e_bytes = _commit_y_leer(tmp_path)
    e_corrupto = e_bytes + b"garbage-sin-newline"
    assert verificar_commit_event_confirmado(m, e_corrupto).ok


def test_prefijo_sustituido_misma_longitud_falla_cerrado(tmp_path: Path) -> None:
    """Una sustitución de IGUAL longitud dentro del prefijo pre-commit ⇒ ancla ROTA (NK1.3).

    Construye un `M` predecesor que **reclama** su evento confirmado (`prev`): el prefijo
    pre-commit del commit siguiente tiene `O > 0` y queda cubierto (NK7.2).
    """
    import hashlib
    import json

    tmp2 = tmp_path / "caso2"
    tmp2.mkdir()
    w5.montar_campaña(tmp2)
    # Evento confirmado del predecesor (bytes físicos en `E`) + `M` que lo ancla.
    previo = (
        json.dumps(
            {"id": "prev", "tipo": "daño_aplicado", "tool": "x", "datos": {}}, ensure_ascii=False
        ).encode("utf-8")
        + b"\n"
    )
    w5.ruta_e(tmp2).write_bytes(previo)
    crudo = json.loads(w5.ruta_m(tmp2).read_text(encoding="utf-8"))
    crudo["evento_confirmado_id"] = "prev"
    crudo["eventos_byte_offset"] = len(previo)
    crudo["eventos_prefix_sha256"] = hashlib.sha256(previo).hexdigest()
    w5.ruta_m(tmp2).write_text(json.dumps(crudo), encoding="utf-8")

    # Unidad canónica sobre ese predecesor (el BEGIN captura `prev` en `prueba_manifest`).
    from dm_agent.esquemas.unidad import FaseEjecucion
    from dm_agent.estado.clasificadores import Clasificacion
    from dm_agent.estado.coordinador import CoordinadorUnidad, Llamador

    co = CoordinadorUnidad(tmp2, w5.CAMPAÑA)
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=w5.SID,
        sesion_objetivo_id=w5.SID,
        llamador=Llamador.EXTERNO,
    )
    ctx = co.contexto
    op = ctx.preparar_operacion_contenedora("lote", artefactos=[])
    sub = ctx.preparar_suboperacion_append(
        op,
        nombre="S.assistant",
        artefacto=f"sesiones/{w5.SID}.jsonl",
        bytes_canonicos=w5.SEGMENTO_ASSISTANT,
        offset_inicial=len(w5.CABECERA),
        prefijo_sellado=w5.CABECERA + w5.SEGMENTO_ASSISTANT,
        session_id=w5.SID,
    )
    u = co.leer_unidad()
    seq = next(s.efecto.effect_seq for s in u.suboperaciones if s.subop_id == sub)
    (tmp2 / "sesiones" / f"{w5.SID}.jsonl").write_bytes(w5.CABECERA + w5.SEGMENTO_ASSISTANT)
    co.publicar_efecto_aplicado(u, seq, Clasificacion.APPLIED)
    b = co.leer_unidad()
    n = b.model_copy(deep=True)
    n.fase_ejecucion = FaseEjecucion.COMPLETA
    co._publicar_unidad(n, base_esperada=b)

    co.commit_unidad(co.leer_unidad(), timestamp="t")
    M2 = w5.leer_m(tmp2)
    assert M2.eventos_byte_offset == len(previo)  # ``O > 0``
    E2 = bytearray(w5.ruta_e(tmp2).read_bytes())
    E2[0] ^= 0xFF  # sustituir un byte del prefijo, misma longitud
    assert not verificar_commit_event_confirmado(M2, bytes(E2)).ok
