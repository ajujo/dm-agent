"""Productor `S` (sesión) de W6 — INTENT durable, bytes sellados, replay.

Cubre la matriz del PLAN §W6: `S.user/assistant/tool_call/tool_result` sellados
byte-idénticos, rol exacto en los bytes físicos, replay exacto, `NOT_APPLIED` +
replay, renderer equivocado / bytes erróneos de igual longitud ⇒ no `APPLIED`, y
equivalencia normal/replay.

Autoridad: kernel R1-05 NK4/NK1.5-ter/NK1.6/NK6.1/NK7.3/NK11.4; PLAN §W6.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dm_agent.esquemas.narrativa import EntradaNarrativa
from dm_agent.estado.clasificacion_storage import FICHERO_TURNO_PENDIENTE
from dm_agent.estado.clasificadores import Clasificacion
from dm_agent.estado.commit import ErrorPrepareIlegal
from dm_agent.estado.coordinador import (
    ErrorProductorUnidad,
    ErrorPublicacionUnidad,
    ErrorUnidadDesincronizada,
    clasificar_efecto,
)
from dm_agent.persistencia.sesion import Sesion
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA
SID = w6.SID
CAB = w6.CABECERA
TS = w6.TIMESTAMP


def _setup(tmp_path: Path):
    w6.montar_campaña(tmp_path)
    co = w6.abrir(tmp_path)
    return co


def _bytes_s(tmp_path: Path) -> bytes:
    return w6.ruta_s(tmp_path).read_bytes()


# --------------------------------------------------------------------------- #
# Sellado byte-idéntico y rol exacto
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("metodo", "args"),
    [
        ("preparar_s_user", {"content": "hola"}),
        ("preparar_s_assistant", {"content": "respuesta"}),
        ("preparar_s_tool_call", {"nombre_api": "dados.tirar", "argumentos": {"caras": 20}}),
        (
            "preparar_s_tool_result",
            {"nombre_api": "dados.tirar", "resultado": {"total": 12}, "ok": True},
        ),
    ],
)
def test_s_bytes_sellados_identicos_al_renderer_del_dueno(
    tmp_path: Path, metodo: str, args: dict
) -> None:
    """Los bytes sellados (prueba y payload) son EXACTAMENTE los del renderer de `S`."""
    co = _setup(tmp_path)
    preparado = getattr(co, metodo)(**args, timestamp=TS)
    efecto = w6.efecto(co, preparado)
    assert efecto.replay_envelope.payload_destino == efecto.prueba.bytes_canonicos_hex
    # El renderer del dueño, reconstruido de los mismos datos, coincide byte a byte.
    registro = json.loads(bytes.fromhex(efecto.prueba.bytes_canonicos_hex).decode("utf-8"))
    esperado = Sesion(w6.ruta_s(tmp_path)).bytes_de_registro(registro)
    assert bytes.fromhex(efecto.prueba.bytes_canonicos_hex) == esperado


@pytest.mark.parametrize(
    ("metodo", "args", "rol"),
    [
        ("preparar_s_user", {"content": "hola"}, "user"),
        ("preparar_s_assistant", {"content": "respuesta"}, "assistant"),
        ("preparar_s_tool_call", {"nombre_api": "x", "argumentos": {}}, "tool_call"),
        (
            "preparar_s_tool_result",
            {"nombre_api": "x", "resultado": {}, "ok": True},
            "tool_result",
        ),
    ],
)
def test_s_rol_exacto_en_los_bytes_fisicos(
    tmp_path: Path, metodo: str, args: dict, rol: str
) -> None:
    """El `tipo` del registro FÍSICO es el rol del productor (no muta entre prep y ejecución)."""
    co = _setup(tmp_path)
    preparado = getattr(co, metodo)(**args, timestamp=TS)
    co.producir_efecto(preparado)
    linea = _bytes_s(tmp_path)[len(CAB) :].decode("utf-8").rstrip("\n")
    assert json.loads(linea)["tipo"] == rol
    assert json.loads(linea)["timestamp"] == TS


def test_s_after_state_sellado_antes_del_efecto(tmp_path: Path) -> None:
    """El `after_state` (frontera resultante) queda sellado en el INTENT antes de escribir."""
    co = _setup(tmp_path)
    preparado = co.preparar_s_user("hola", timestamp=TS)
    efecto = w6.efecto(co, preparado)
    bytes_a = bytes.fromhex(efecto.prueba.bytes_canonicos_hex)
    after = efecto.replay_envelope.after_state_esperado
    assert after is not None
    assert after.discriminator == "SESSION_PREFIX"
    assert after.frontera_esperada.byte_offset == len(CAB) + len(bytes_a)
    assert after.frontera_esperada.prefix_sha256 == w6.sha256(CAB + bytes_a)
    assert _bytes_s(tmp_path) == CAB  # aún sin efecto físico


# --------------------------------------------------------------------------- #
# Normal: ejecutar + publicar
# --------------------------------------------------------------------------- #


def test_s_normal_escribe_bytes_exactos_y_publica_aplicado(tmp_path: Path) -> None:
    """El camino normal escribe `prefijo + A` exacto y publica `APPLIED`+frontera."""
    co = _setup(tmp_path)
    preparado = co.preparar_s_user("hola", timestamp=TS)
    efecto = w6.efecto(co, preparado)
    bytes_a = bytes.fromhex(efecto.replay_envelope.payload_destino or "")
    publicada = co.producir_efecto(preparado)
    assert _bytes_s(tmp_path) == CAB + bytes_a
    assert publicada.operaciones[0].efecto is not None
    assert publicada.operaciones[0].efecto.estado == "APPLIED"
    assert publicada.sesion_objetivo_frontier is not None
    assert publicada.sesion_objetivo_frontier.byte_offset == len(CAB) + len(bytes_a)


def test_s_publicar_sin_efecto_fisico_fail_closed(tmp_path: Path) -> None:
    """Publicar sin haber ejecutado el efecto no publica `APPLIED` (la prueba manda)."""
    co = _setup(tmp_path)
    preparado = co.preparar_s_user("hola", timestamp=TS)
    with pytest.raises(ErrorPublicacionUnidad):
        co.publicar_efecto(preparado)
    # Cero cambios de estado y cero bytes.
    assert w6.leer_pending(tmp_path).operaciones[0].efecto.estado == "INTENT"
    assert _bytes_s(tmp_path) == CAB


# --------------------------------------------------------------------------- #
# Replay / recovery
# --------------------------------------------------------------------------- #


def test_s_recover_intent_sin_efecto_replaya_exacto(tmp_path: Path) -> None:
    """`INTENT` + disco sin efecto ⇒ `NOT_APPLIED` + replay exacto (NK6.1 2a-2b)."""
    co = _setup(tmp_path)
    preparado = co.preparar_s_user("hola", timestamp=TS)
    bytes_a = bytes.fromhex(w6.efecto(co, preparado).prueba.bytes_canonicos_hex)
    resultado = co.recover_effect(co.leer_unidad(), preparado.effect_seq)
    assert resultado.estado.value == "APPLIED"
    assert _bytes_s(tmp_path) == CAB + bytes_a
    assert w6.leer_pending(tmp_path).operaciones[0].efecto.estado == "APPLIED"


def test_s_recovery_repetible_sin_duplicar(tmp_path: Path) -> None:
    """Dos recuperaciones sobre el mismo estado no duplican bytes (idempotente)."""
    co = _setup(tmp_path)
    preparado = co.preparar_s_user("hola", timestamp=TS)
    co.recover_effect(co.leer_unidad(), preparado.effect_seq)
    antes = _bytes_s(tmp_path)
    co.recover_effect(co.leer_unidad(), preparado.effect_seq)
    assert _bytes_s(tmp_path) == antes


def test_s_normal_y_replay_producen_los_mismos_bytes(tmp_path: Path) -> None:
    """Mismo efecto preparado: camino normal y replay producen el MISMO offset físico."""
    # Camino normal.
    normal = tmp_path / "normal"
    w6.montar_campaña(normal)
    co_n = w6.abrir(normal)
    h_n = co_n.preparar_s_assistant("eco", timestamp=TS)
    co_n.producir_efecto(h_n)

    # Camino replay (mismo pre-state).
    replay = tmp_path / "replay"
    w6.montar_campaña(replay)
    co_r = w6.abrir(replay)
    h_r = co_r.preparar_s_assistant("eco", timestamp=TS)
    co_r.recover_effect(co_r.leer_unidad(), h_r.effect_seq)

    assert _bytes_s(normal) == _bytes_s(replay)


# --------------------------------------------------------------------------- #
# Bytes erróneos / binding roto
# --------------------------------------------------------------------------- #


def test_s_bytes_erroneos_misma_longitud_no_publica(tmp_path: Path) -> None:
    """Bytes físicos erróneos de la MISMA longitud ⇒ la clasificación NO es `APPLIED`."""
    co = _setup(tmp_path)
    preparado = co.preparar_s_user("hola", timestamp=TS)
    efecto = w6.efecto(co, preparado)
    bytes_a = bytes.fromhex(efecto.prueba.bytes_canonicos_hex)
    falso = b"z" * (len(bytes_a) - 1) + b"\n"
    assert len(falso) == len(bytes_a) and falso != bytes_a
    w6.ruta_s(tmp_path).write_bytes(CAB + falso)
    with pytest.raises(ErrorPublicacionUnidad):
        co.publicar_efecto(preparado)
    real = clasificar_efecto(efecto, co.leer_unidad(), raiz=co.raiz, campaña_id=co.campaña_id)
    assert real is not Clasificacion.APPLIED


def test_s_renderer_equivocado_binding_roto_fail_closed(tmp_path: Path) -> None:
    """`payload_destino != bytes_canonicos_hex` ⇒ el productor físico falla cerrado."""
    co = _setup(tmp_path)
    preparado = co.preparar_s_user("hola", timestamp=TS)
    # Fixture: corrompe el binding del sobre en el `U` durable (dos autoridades de bytes).
    u = w6.leer_pending(tmp_path)
    u.operaciones[0].efecto.replay_envelope.payload_destino = "00" * 4
    from dm_agent.esquemas.unidad import serializar_turno_pendiente

    w6.ruta_pending(tmp_path).write_text(
        json.dumps(serializar_turno_pendiente(u), ensure_ascii=False), encoding="utf-8"
    )
    with pytest.raises(ErrorProductorUnidad):
        co.ejecutar_efecto(preparado)


def test_s_doble_ejecucion_no_es_un_aplicado_valido(tmp_path: Path) -> None:
    """Ejecutar dos veces el mismo efecto deja dos apéndices ⇒ no se publica un único APPLIED."""
    co = _setup(tmp_path)
    preparado = co.preparar_s_user("hola", timestamp=TS)
    co.ejecutar_efecto(preparado)
    co.ejecutar_efecto(preparado)  # segunda ejecución artificial
    with pytest.raises(ErrorPublicacionUnidad):
        co.publicar_efecto(preparado)
    # Los bytes extra existen: la evidencia queda para recovery, no se borra.
    assert _bytes_s(tmp_path).count(b'"tipo": "user"') == 2
    assert (tmp_path / "campañas" / CAMPAÑA / FICHERO_TURNO_PENDIENTE).exists()


def test_s_append_parcial_es_undecidable(tmp_path: Path) -> None:
    """Un append parcial (`A[:k]`) no demuestra `APPLIED` (fail-closed)."""
    co = _setup(tmp_path)
    preparado = co.preparar_s_user("hola", timestamp=TS)
    bytes_a = bytes.fromhex(w6.efecto(co, preparado).prueba.bytes_canonicos_hex)
    w6.ruta_s(tmp_path).write_bytes(CAB + bytes_a[: len(bytes_a) // 2])
    with pytest.raises(ErrorPublicacionUnidad):
        co.publicar_efecto(preparado)
    resultado = co.recover_effect(co.leer_unidad(), preparado.effect_seq)
    assert resultado.estado.value == "RECOVERY_REQUIRED"
    # No se completa por heurística ni se borra la evidencia.
    assert w6.ruta_s(tmp_path).read_bytes().endswith(bytes_a[: len(bytes_a) // 2])


def test_s_estado_cache_no_autoriza_sin_adjudicacion(tmp_path: Path) -> None:
    """`estado == NOT_APPLIED` cacheado no autoriza por sí solo: la prueba manda (NK6.1)."""
    co = _setup(tmp_path)
    preparado = co.preparar_s_user("hola", timestamp=TS)
    # Fixture: el durable dice NOT_APPLIED, pero el disco NO lo demuestra.
    u = w6.leer_pending(tmp_path)
    from dm_agent.esquemas.unidad import EstadoEfecto, serializar_turno_pendiente

    u.operaciones[0].efecto.estado = EstadoEfecto.NOT_APPLIED
    w6.ruta_pending(tmp_path).write_text(
        json.dumps(serializar_turno_pendiente(u), ensure_ascii=False), encoding="utf-8"
    )
    resultado = co.recover_effect(co.leer_unidad(), preparado.effect_seq)
    assert resultado.estado.value == "APPLIED"
    assert _bytes_s(tmp_path) != CAB  # el replay ejecutó el efecto


def test_s_reentrancia_no_pierde_actualizacion(tmp_path: Path) -> None:
    """Publicar con un snapshot stale tras una reentrancia ⇒ fail-closed, sin lost update."""
    co = _setup(tmp_path)
    preparado = co.preparar_s_user("primero", timestamp=TS)
    u0 = co.leer_unidad()  # snapshot antes del efecto físico
    co.ejecutar_efecto(preparado)
    # Reentrancia: otra mutación durable avanza el CURRENT a U1.
    co.preparar_s_assistant("segundo", timestamp=TS)
    u1 = co.leer_unidad()
    assert len(u1.operaciones) == 2
    with pytest.raises(ErrorUnidadDesincronizada):
        co.publicar_efecto_aplicado(u0, preparado.effect_seq, Clasificacion.APPLIED)
    # U1 intacta: la segunda operación sigue en INTENT (no se perdió).
    assert co.leer_unidad().operaciones[1].efecto.estado == "INTENT"


# --------------------------------------------------------------------------- #
# W6-M-01 — cadena canónica de DOS appends en la misma U
# --------------------------------------------------------------------------- #


def test_s_cadena_normal_user_assistant_ambos_aplicados(tmp_path: Path) -> None:
    """NORMAL: `S.user` APPLIED y después `S.assistant` APPLIED (W6-C-01 corregido).

    El segundo append parte de la frontera F1 que dejó el primero; W3 debe
    adjudicarlo desde F1 sin que el primero (APPLIED) reclame el tail.
    """
    co = _setup(tmp_path)
    h1 = co.preparar_s_user("hola", timestamp=TS)
    co.producir_efecto(h1)
    h2 = co.preparar_s_assistant("respuesta", timestamp=TS)
    publicada = co.producir_efecto(h2)
    assert publicada.operaciones[0].efecto.estado == "APPLIED"
    assert publicada.operaciones[1].efecto.estado == "APPLIED"
    disk = _bytes_s(tmp_path)
    fr = publicada.sesion_objetivo_frontier
    assert fr is not None
    assert fr.byte_offset == len(disk)
    assert fr.prefix_sha256 == w6.sha256(disk)


def test_s_cadena_tool_call_result_ambos_aplicados(tmp_path: Path) -> None:
    """TOOL: `S.tool_call` APPLIED y después `S.tool_result` APPLIED."""
    w6.montar_campaña(tmp_path)
    co = w6.abrir(tmp_path, "TOOL")
    h1 = co.preparar_s_tool_call("dados.tirar", {"caras": 20}, timestamp=TS)
    co.producir_efecto(h1)
    h2 = co.preparar_s_tool_result("dados.tirar", {"total": 12}, ok=True, timestamp=TS)
    publicada = co.producir_efecto(h2)
    assert publicada.operaciones[0].efecto.estado == "APPLIED"
    assert publicada.operaciones[1].efecto.estado == "APPLIED"
    disk = _bytes_s(tmp_path)
    fr = publicada.sesion_objetivo_frontier
    assert fr is not None and fr.byte_offset == len(disk)
    assert fr.prefix_sha256 == w6.sha256(disk)


def test_s_cadena_recovery_segundo_pendiente_desde_f1(tmp_path: Path) -> None:
    """Si el segundo append queda `INTENT`, recovery lo adjudica desde F1 (no lo duplica)."""
    co = _setup(tmp_path)
    h1 = co.preparar_s_user("hola", timestamp=TS)
    co.producir_efecto(h1)
    h2 = co.preparar_s_assistant("respuesta", timestamp=TS)
    co.ejecutar_efecto(h2)  # efecto físico, sin publicar
    res = co.recover_effect(co.leer_unidad(), h2.effect_seq)
    assert res.estado.value == "APPLIED"
    disk = _bytes_s(tmp_path)
    assert co.leer_unidad().operaciones[1].efecto.estado == "APPLIED"
    assert disk.count(b'"tipo": "assistant"') == 1


# --------------------------------------------------------------------------- #
# W6-m-02 — un segundo APPEND NO puede prepararse sobre un prefijo futuro
# --------------------------------------------------------------------------- #


def test_s_segundo_append_pendiente_mismo_stream_rechazado(tmp_path: Path) -> None:
    """Preparar `S.assistant` con `S.user` aún INTENT ⇒ `ErrorPrepareIlegal`, cero writes."""
    co = _setup(tmp_path)
    h1 = co.preparar_s_user("uno", timestamp=TS)
    pending_antes = w6.ruta_pending(tmp_path).read_bytes()
    u_antes = w6.leer_pending(tmp_path)
    with pytest.raises(ErrorPrepareIlegal):
        co.preparar_s_assistant("dos", timestamp=TS)
    # Zero-write: el pending durable no cambió byte a byte.
    assert w6.ruta_pending(tmp_path).read_bytes() == pending_antes
    u_despues = w6.leer_pending(tmp_path)
    assert u_despues.effects_enrolled == u_antes.effects_enrolled == 1
    assert len(u_despues.operaciones) == 1
    assert _bytes_s(tmp_path) == CAB  # A1 no ejecutado; stream físico intacto
    # Secuencia canónica: ejecutar/publicar A1, luego A2 sí se permite.
    co.producir_efecto(h1)
    h2 = co.preparar_s_assistant("dos", timestamp=TS)
    publicada = co.producir_efecto(h2)
    assert publicada.operaciones[0].efecto.estado == "APPLIED"
    assert publicada.operaciones[1].efecto.estado == "APPLIED"


def test_s_tool_result_antes_de_ejecutar_tool_call_rechazado(tmp_path: Path) -> None:
    """TOOL: `tool_result` con `tool_call` aún INTENT ⇒ rechazo; tras APPLIED, permitido."""
    w6.montar_campaña(tmp_path)
    co = w6.abrir(tmp_path, "TOOL")
    h1 = co.preparar_s_tool_call("dados.tirar", {"caras": 20}, timestamp=TS)
    with pytest.raises(ErrorPrepareIlegal):
        co.preparar_s_tool_result("dados.tirar", {"total": 12}, ok=True, timestamp=TS)
    assert w6.leer_pending(tmp_path).effects_enrolled == 1
    co.producir_efecto(h1)
    h2 = co.preparar_s_tool_result("dados.tirar", {"total": 12}, ok=True, timestamp=TS)
    publicada = co.producir_efecto(h2)
    assert publicada.operaciones[0].efecto.estado == "APPLIED"
    assert publicada.operaciones[1].efecto.estado == "APPLIED"


def test_append_pendiente_en_otro_artefacto_no_se_bloquea(tmp_path: Path) -> None:
    """Un APPEND pendiente en `S` no bloquea preparar otro artefacto (`N`)."""
    co = _setup(tmp_path)
    co.preparar_s_user("uno", timestamp=TS)
    entrada = EntradaNarrativa(
        id="n1", timestamp=TS, campaña_id=CAMPAÑA, tipo="nota", contenido="x"
    )
    co.preparar_n(entrada)  # artefacto distinto ⇒ permitido
    assert w6.leer_pending(tmp_path).effects_enrolled == 2
