"""Tests de las tablas de clasificación semántica (NK1.5-bis / NK5.1).

Cubren las tres clases (`EVENT`, `APPEND` FORMA A/B, `CREATE`) con sus tres
resultados alcanzables (`APPLIED`/`NOT_APPLIED`/`UNDECIDABLE`) y los fail-stop
(`INTEGRITY_ERROR`/`CORRUPTION`). Los `expected` vienen de la tabla del kernel, no
de ejecutar el helper bajo prueba.
"""

from __future__ import annotations

import hashlib

from dm_agent.esquemas.unidad import PruebaCreate, PruebaEvento
from dm_agent.estado.clasificadores import (
    AtribucionDeCola,
    Clasificacion,
    ObservacionCreate,
    clasificar_append,
    clasificar_create,
    clasificar_prueba_evento,
    clasificar_residuo104,
    eventos_por_id,
)
from tests._r1_05_harness import factories as fx


def _sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


# --------------------------------------------------------------------------- #
# EVENT — NK1.5-bis regla 4 (M12/M13/M14)
# --------------------------------------------------------------------------- #


def test_event_todos_presentes_e_iguales_aplicado():
    """Todos presentes e iguales ⇒ APPLIED (M13)."""
    evs = [fx.evento(id="e1"), fx.evento(id="e2", tipo="xp_otorgada")]
    prueba = PruebaEvento(eventos=evs)
    # El log E contiene EXACTAMENTE las mismas envolventes persistidas (mismo
    # `timestamp` sellado, nunca regenerado).
    observados = eventos_por_id(list(evs))
    assert clasificar_prueba_evento(prueba, observados) is Clasificacion.APPLIED


def test_event_todos_ausentes_no_aplicado():
    """Ninguno presente sobre `E` estricto ⇒ NOT_APPLIED (M12)."""
    prueba = PruebaEvento(eventos=[fx.evento(id="e1"), fx.evento(id="e2")])
    assert clasificar_prueba_evento(prueba, {}) is Clasificacion.NOT_APPLIED


def test_event_subconjunto_propio_undecidable():
    """Subconjunto propio (1..n-1) ⇒ UNDECIDABLE, sin replay parcial (M14)."""
    e1 = fx.evento(id="e1")
    e2 = fx.evento(id="e2")
    prueba = PruebaEvento(eventos=[e1, e2])
    observados = eventos_por_id([e1])
    assert clasificar_prueba_evento(prueba, observados) is Clasificacion.UNDECIDABLE


def test_event_mismo_id_payload_distinto_integrity_error():
    """Mismo `id` con payload distinto ⇒ INTEGRITY_ERROR (fail-stop, no se agrega)."""
    prueba = PruebaEvento(eventos=[fx.evento(id="e1", tipo="daño_aplicado")])
    distinto = eventos_por_id([fx.evento(id="e1", tipo="otro_tipo")])
    assert clasificar_prueba_evento(prueba, distinto) is Clasificacion.INTEGRITY_ERROR


def test_event_igualdad_compara_todos_los_campos():
    """La igualdad es de campo, no de `str(dict)`: un `datos` distinto ⇒ INTEGRITY_ERROR."""
    prueba = PruebaEvento(eventos=[fx.evento(id="e1", datos={"n": 1})])
    observados = eventos_por_id([fx.evento(id="e1", datos={"n": 2})])
    assert clasificar_prueba_evento(prueba, observados) is Clasificacion.INTEGRITY_ERROR


def test_event_parcial_con_uno_divergente_gana_integrity_error():
    """Si un `id` presente diverge, el efecto es INTEGRITY_ERROR aunque otro falte."""
    e1 = fx.evento(id="e1")
    e2 = fx.evento(id="e2")
    prueba = PruebaEvento(eventos=[e1, e2])
    divergente = e1.model_copy(update={"tipo": "mutado"})
    observados = eventos_por_id([divergente])
    assert clasificar_prueba_evento(prueba, observados) is Clasificacion.INTEGRITY_ERROR


# --------------------------------------------------------------------------- #
# APPEND FORMA A — NK5.1 (delega en atribuir_tail)
# --------------------------------------------------------------------------- #


def _append(effect_seq: int = 0, offset: int = 10, datos: bytes = b"hola\n"):
    return fx.efecto_append(effect_seq=effect_seq, bytes_canonicos=datos, offset_inicial=offset)


def test_append_atribucion_aplicado():
    """`atribuir_tail` dijo APPLIED ⇒ APPLIED (sin regla local)."""
    e = _append()
    r = clasificar_append(e, size=15, atribucion=AtribucionDeCola(Clasificacion.APPLIED))
    assert r is Clasificacion.APPLIED


def test_append_atribucion_no_aplicado():
    """`atribuir_tail` dijo NOT_APPLIED ⇒ NOT_APPLIED."""
    e = _append()
    r = clasificar_append(e, size=10, atribucion=AtribucionDeCola(Clasificacion.NOT_APPLIED))
    assert r is Clasificacion.NOT_APPLIED


def test_append_atribucion_undecidable():
    """`atribuir_tail` dijo UNDECIDABLE ⇒ UNDECIDABLE (bytes extra inexplicados)."""
    e = _append()
    r = clasificar_append(e, size=40, atribucion=AtribucionDeCola(Clasificacion.UNDECIDABLE))
    assert r is Clasificacion.UNDECIDABLE


def test_append_truncado_es_corruption():
    """`size < offset_inicial` ⇒ CORRUPTION (nunca APPLIED)."""
    e = _append(offset=10)
    r = clasificar_append(e, size=5, atribucion=AtribucionDeCola(None))
    assert r is Clasificacion.CORRUPTION


def test_append_sin_atribucion_es_undecidable():
    """Sin adjudicación del cursor ⇒ UNDECIDABLE (nunca APPLIED por omisión)."""
    e = _append()
    r = clasificar_append(e, size=15, atribucion=AtribucionDeCola(None))
    assert r is Clasificacion.UNDECIDABLE


# --------------------------------------------------------------------------- #
# APPEND FORMA B (residuo 104) — NK5.1 FORMA B (M18/M19)
# --------------------------------------------------------------------------- #


def test_residuo_sin_crecimiento_no_aplicado():
    """`size == offset_inicial` ⇒ NOT_APPLIED (M18)."""
    e = fx.efecto_residuo(effect_seq=0, offset_inicial=30)
    assert clasificar_residuo104(e, size=30) is Clasificacion.NOT_APPLIED


def test_residuo_crecimiento_undecidable():
    """`size > offset_inicial` ⇒ UNDECIDABLE (M19), nunca APPLIED ni aborto limpio."""
    e = fx.efecto_residuo(effect_seq=0, offset_inicial=30)
    assert clasificar_residuo104(e, size=31) is Clasificacion.UNDECIDABLE


def test_residuo_truncacion_undecidable():
    """`size < offset_inicial` ⇒ UNDECIDABLE (el artefacto no puede ser el medido)."""
    e = fx.efecto_residuo(effect_seq=0, offset_inicial=30)
    assert clasificar_residuo104(e, size=29) is Clasificacion.UNDECIDABLE


def test_residuo_medida_irresoluble_undecidable():
    """`size is None` (stat no resoluble) ⇒ UNDECIDABLE (fail-closed)."""
    e = fx.efecto_residuo(effect_seq=0, offset_inicial=30)
    assert clasificar_residuo104(e, size=None) is Clasificacion.UNDECIDABLE


def test_residuo_nunca_aplicado():
    """El residuo nunca clasifica APPLIED, con ningún `size`."""
    e = fx.efecto_residuo(effect_seq=0, offset_inicial=30)
    for size in (0, 29, 30, 31, 10**9):
        assert clasificar_residuo104(e, size) is not Clasificacion.APPLIED


# --------------------------------------------------------------------------- #
# CREATE — NK5.1 / NK11.4-ter (M7, K7-K10)
# --------------------------------------------------------------------------- #


def _cabecera_ok() -> bytes:
    return '{"tipo":"sesion","campaña_id":"'.encode() + fx.CAMPAÑA.encode() + b'"}\n'


def _create(cabecera: bytes | None = None):
    cabecera = _cabecera_ok() if cabecera is None else cabecera
    return fx.efecto_create(effect_seq=0, ruta=fx.RUTA_S, id_esperado=fx.SID, cabecera=cabecera)


def test_create_ausente_no_aplicado():
    """Ruta ausente (estado esperado) ⇒ NOT_APPLIED (K7/M7)."""
    e = _create()
    obs = ObservacionCreate(existe=False)
    assert clasificar_create(e, obs, campaña_id=fx.CAMPAÑA) is Clasificacion.NOT_APPLIED


def test_create_exacto_aplicado():
    """Ruta presente con bytes y sha exactos ⇒ APPLIED (K8/M7)."""
    cabecera = _cabecera_ok()
    e = _create(cabecera)
    obs = ObservacionCreate(
        existe=True,
        contenido_sha256=_sha256(cabecera),
        bytes_observados_hex=cabecera.hex(),
        campaña_cabecera=fx.CAMPAÑA,
        id_por_stem=fx.SID,
    )
    assert clasificar_create(e, obs, campaña_id=fx.CAMPAÑA) is Clasificacion.APPLIED


def test_create_otra_campana_integrity_error():
    """Cabecera de OTRA campaña ⇒ INTEGRITY_ERROR antes del replay (K9/H10)."""
    e = _create()
    obs = ObservacionCreate(
        existe=True,
        contenido_sha256=_sha256(b"x"),
        bytes_observados_hex=b"x".hex(),
        campaña_cabecera="otra_campana",
        id_por_stem=fx.SID,
    )
    assert clasificar_create(e, obs, campaña_id=fx.CAMPAÑA) is Clasificacion.INTEGRITY_ERROR


def test_create_colision_mismo_basename_undecidable():
    """Artefacto ajeno en la ruta (stem distinto) ⇒ colisión ⇒ UNDECIDABLE (K10)."""
    e = _create()
    obs = ObservacionCreate(
        existe=True,
        contenido_sha256=_sha256(b"ajeno"),
        bytes_observados_hex=b"ajeno".hex(),
        campaña_cabecera=None,
        id_por_stem="otro_id",
    )
    assert clasificar_create(e, obs, campaña_id=fx.CAMPAÑA) is Clasificacion.UNDECIDABLE


def test_create_parcial_undecidable():
    """Contenido que es prefijo estricto del esperado ⇒ UNDECIDABLE (parcial)."""
    cabecera = _cabecera_ok()
    e = _create(cabecera)
    parcial = cabecera[: len(cabecera) // 2]
    obs = ObservacionCreate(
        existe=True,
        contenido_sha256=_sha256(parcial),
        bytes_observados_hex=parcial.hex(),
        campaña_cabecera=fx.CAMPAÑA,
        id_por_stem=fx.SID,
    )
    assert clasificar_create(e, obs, campaña_id=fx.CAMPAÑA) is Clasificacion.UNDECIDABLE


def test_create_divergente_integrity_error():
    """Contenido distinto completo ⇒ INTEGRITY_ERROR (K10)."""
    cabecera = _cabecera_ok()
    e = _create(cabecera)
    otro = _cabecera_ok()[:-1] + b',"x":1}\n'
    obs = ObservacionCreate(
        existe=True,
        contenido_sha256=_sha256(otro),
        bytes_observados_hex=otro.hex(),
        campaña_cabecera=fx.CAMPAÑA,
        id_por_stem=fx.SID,
    )
    assert clasificar_create(e, obs, campaña_id=fx.CAMPAÑA) is Clasificacion.INTEGRITY_ERROR


def test_create_medida_irresoluble_undecidable():
    """Medida no resoluble ⇒ UNDECIDABLE (fail-closed)."""
    e = _create()
    obs = ObservacionCreate(existe=True, medida_resoluble=False)
    assert clasificar_create(e, obs, campaña_id=fx.CAMPAÑA) is Clasificacion.UNDECIDABLE


# --------------------------------------------------------------------------- #
# Propiedades adversariales: no falso APPLIED
# --------------------------------------------------------------------------- #


def test_create_mismo_basename_otro_path_no_aplicado_por_existencia():
    """Un artefacto ajeno en la MISMA ruta no produce APPLIED aunque exista."""
    cabecera = _cabecera_ok()
    e = _create(cabecera)
    # mismo contenido pero id por stem distinto ⇒ colisión, no APPLIED.
    obs = ObservacionCreate(
        existe=True,
        contenido_sha256=_sha256(cabecera),
        bytes_observados_hex=cabecera.hex(),
        campaña_cabecera=fx.CAMPAÑA,
        id_por_stem="otro_id",
    )
    assert clasificar_create(e, obs, campaña_id=fx.CAMPAÑA) is not Clasificacion.APPLIED


def test_prueba_create_es_del_tipo_correcto():
    """`_create` produce `PruebaCreate` (guarda del fixture)."""
    assert isinstance(_create().prueba, PruebaCreate)
