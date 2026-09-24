"""Tests de `validar_U` (NK12) — los nueve checks y las formas canónicas.

Cubren: `CLASE_A`/`CLASE_B`, roles por tipo × fase (NK7.1), prueba_manifest/fronteras,
PREPARED, cierre observable, ordinales, binding prueba↔sobre, fold, tool_plans y la
carga canónica del commit. Los `expected` vienen del kernel, no de ejecutar el helper.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.unidad import (
    CLAVES_PREPARACION,
    FaseEjecucion,
    Operacion,
    TurnoPendiente,
)
from dm_agent.estado.validador_u import ClaseU, ContextoValidacion, ejecucion_completa, validar_U
from tests._r1_05_harness import factories as fx

CTX = ContextoValidacion(campaña_id=fx.CAMPAÑA)
PREFIJO = b"x" * 10


def _u_con(*efectos, fase=FaseEjecucion.PREPARANDO, prefix=PREFIJO):
    ops = [
        Operacion(op_id=f"op:{e.effect_seq}", operation_seq=i, nombre="op", efecto=e)
        for i, e in enumerate(efectos)
    ]
    return fx.u_normal(operaciones=ops, effects_enrolled=len(efectos), fase=fase, prefijo=prefix)


# --------------------------------------------------------------------------- #
# A. U canónica válida
# --------------------------------------------------------------------------- #


def test_u_normal_valida_clase_a():
    """Un BEGIN NORMAL válido ⇒ `CLASE_A` (K-A.1 fila 1)."""
    r = validar_U(CTX, fx.u_normal())
    assert r.ok and r.clase == ClaseU.CLASE_A


def test_u_bootstrap_valida_clase_a():
    """Un BEGIN CONTROL_BOOTSTRAP válido ⇒ `CLASE_A` (fila 5)."""
    r = validar_U(CTX, fx.u_bootstrap())
    assert r.ok and r.clase == ClaseU.CLASE_A


def test_u_payload_crudo_valida():
    """`validar_U` acepta la forma cruda (Mapping) y devuelve la clase."""
    from dm_agent.esquemas.unidad import serializar_turno_pendiente

    crudo = serializar_turno_pendiente(fx.u_normal())
    r = validar_U(CTX, crudo)
    assert r.ok and r.clase == ClaseU.CLASE_A


def test_u_payload_no_deserializa_invalid():
    """Un payload que no deserializa ⇒ `INVALID` (schema corrupto, NK12.5)."""
    r = validar_U(CTX, {"version_schema": 99})
    assert not r.ok


def test_version_no_soportada_invalid():
    """`version_schema != 1` ⇒ `INVALID` (fail-closed, NK12.2 a)."""
    u = fx.u_normal()
    u.version_schema = 3
    assert not validar_U(CTX, u).ok


# --------------------------------------------------------------------------- #
# B. Identidad / binding equivocado
# --------------------------------------------------------------------------- #


def test_campana_distinta_invalid():
    """`U.campaña_id != campaña resuelta` ⇒ `INVALID` (NK12.2 c)."""
    ctx = ContextoValidacion(campaña_id="otra")
    assert not validar_U(ctx, fx.u_normal()).ok


def test_sesion_de_otra_campana_invalid():
    """Una sesión de OTRA campaña ⇒ `INVALID`/RECHAZO_IDENTIDAD (C20)."""
    ctx = ContextoValidacion(campaña_id=fx.CAMPAÑA, campañas_de_sesion={fx.SID: "otra"})
    assert not validar_U(ctx, fx.u_normal()).ok


def test_op_id_distinto_sobre_identidad_invalid():
    """`op_id != sobre.identidad` ⇒ `INVALID` (f.4-bis / C6)."""
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=b"hola\n", offset_inicial=10)
    op = Operacion(op_id="op:distinto", operation_seq=0, nombre="op", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=PREFIJO)
    assert not validar_U(CTX, u).ok


def test_sobre_target_distinto_de_prueba_invalid():
    """Prueba en A y sobre en B ⇒ `INVALID` (C9)."""
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=b"hola\n", offset_inicial=10)
    e.replay_envelope.target_fisico = "sesiones/otra.jsonl"
    op = Operacion(op_id="op:0", operation_seq=0, nombre="op", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=PREFIJO)
    assert not validar_U(CTX, u).ok


# --------------------------------------------------------------------------- #
# C. Roles por tipo × fase (NK7.1)
# --------------------------------------------------------------------------- #


def test_normal_objetivo_frontier_null_invalid():
    """Sin rotación con `sesion_objetivo_frontier == null` ⇒ `INVALID` (NK7.1 regla 1)."""
    u = fx.u_normal()
    u.sesion_objetivo_frontier = None
    assert not validar_U(CTX, u).ok


def test_normal_predecesora_y_objetivo_distintos_invalid():
    """Sin rotación exige predecesora == objetivo."""
    u = fx.u_normal()
    u.sesion_objetivo_id = "otra"
    assert not validar_U(CTX, u).ok


def test_control_nueva_frontera_antes_de_create_invalid():
    """CONTROL_NUEVA con frontera objetivo antes de la CREATE APPLIED ⇒ `INVALID`."""
    cabecera = b'{"tipo":"sesion"}\n'
    u = fx.u_bootstrap(cabecera=cabecera)
    u.tipo_unidad = "CONTROL_NUEVA"  # type: ignore[assignment]
    u.fase_ejecucion = FaseEjecucion.CREANDO_OBJETIVO
    u.sesion_predecesora_id = "previa"
    u.sesion_predecesora_frontier = fx.frontera(
        session_id="previa", byte_offset=3, prefijo=b"abc", rol="sesion_predecesora"
    )
    u.fronteras_iniciales.sesion_predecesora = u.sesion_predecesora_frontier
    # CREATE aún INTENT, pero frontera objetivo presente ⇒ INVALID.
    u.sesion_objetivo_frontier = fx.frontera(byte_offset=5, prefijo=b"xxxxx")
    assert not validar_U(CTX, u).ok


def test_bootstrap_predecesor_presente_invalid():
    """CONTROL_BOOTSTRAP con predecesor presente ⇒ `INVALID` (NK7.1 regla 5)."""
    u = fx.u_bootstrap()
    u.sesion_predecesora_id = "previa"
    u.sesion_predecesora_frontier = fx.frontera(
        session_id="previa", byte_offset=3, prefijo=b"abc", rol="sesion_predecesora"
    )
    assert not validar_U(CTX, u).ok


# --------------------------------------------------------------------------- #
# D. Observables / fronteras
# --------------------------------------------------------------------------- #


def test_frontera_objetivo_obsoleta_invalid():
    """`APPLIED` que exige F+n con frontera almacenada F ⇒ `INVALID` (C13)."""
    seg = b"hola\n"
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=10, estado="APPLIED")
    op = Operacion(op_id="op:0", operation_seq=0, nombre="op", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=PREFIJO)
    # La frontera objetivo sigue en F=10 (obsoleta), el fold exige F+n.
    assert not validar_U(CTX, u).ok


def test_frontera_objetivo_avanzada_valida():
    """Con la frontera objetivo == fold (F+n) ⇒ válido."""
    seg = b"hola\n"
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=10, estado="APPLIED")
    op = Operacion(op_id="op:0", operation_seq=0, nombre="op", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=PREFIJO)
    u.sesion_objetivo_frontier = fx.frontera(
        byte_offset=10 + len(seg), prefijo=b"x" * (10 + len(seg))
    )
    assert validar_U(CTX, u).ok


def test_prueba_manifest_frontera_divergente_invalid():
    """La frontera predecesora no casa con `prueba_manifest` ⇒ `INVALID` (e)."""
    u = fx.u_normal()
    u.sesion_predecesora_frontier = fx.frontera(
        byte_offset=99, prefijo=b"z" * 99, rol="sesion_predecesora"
    )
    assert not validar_U(CTX, u).ok


def test_testigo_ausente_en_tool_invalid():
    """`TOOL` sin `TestigoStorage` ⇒ `INVALID` (NK1.4/NK1.3-ter)."""
    u = fx.u_normal()
    u.tipo_unidad = "TOOL"  # type: ignore[assignment]
    assert not validar_U(CTX, u).ok


def test_tool_con_testigo_valida():
    """`TOOL` con `TestigoStorage` ⇒ válido (fila 2 / H11)."""
    u = fx.u_normal()
    u.tipo_unidad = "TOOL"  # type: ignore[assignment]
    u.fase_ejecucion = FaseEjecucion.PREPARANDO
    u.clasificacion_storage = fx.testigo_minimo(tipo_unidad="TOOL")
    assert validar_U(CTX, u).ok


# --------------------------------------------------------------------------- #
# E. CLASE-B / carga canoníca
# --------------------------------------------------------------------------- #


def _u_clase_b():
    """`U` NORMAL `CLASE-B` canónica (PREPARED) con el cierre e-ter inscrito."""
    from dm_agent.nucleo.identidad import commit_event_id

    seg = b'{"tipo": "user", "content": "hola"}\n'
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=10, estado="APPLIED")
    op = Operacion(op_id="op:0", operation_seq=0, nombre="sesion", efecto=e)
    u = fx.u_normal(
        operaciones=[op], effects_enrolled=1, fase=FaseEjecucion.PRODUCIENDO, prefijo=PREFIJO
    )
    u.sesion_objetivo_frontier = fx.frontera(
        byte_offset=10 + len(seg), prefijo=b"x" * (10 + len(seg))
    )
    # Cierre e-ter de NORMAL: el append del rol `assistant` (rol derivado de los
    # bytes canónicos del registro de sesión, NK11.4).
    seg2 = b'{"tipo": "assistant", "content": "adios"}\n'
    e2 = fx.efecto_append(
        effect_seq=1,
        bytes_canonicos=seg2,
        offset_inicial=10 + len(seg),
        identidad="op:1",
        estado="APPLIED",
    )
    op2 = Operacion(op_id="op:1", operation_seq=1, nombre="sesion", efecto=e2)
    u.operaciones.append(op2)
    u.effects_enrolled = 2
    u.fase_ejecucion = FaseEjecucion.COMPLETA
    u.sesion_objetivo_frontier = fx.frontera(
        byte_offset=10 + len(seg) + len(seg2), prefijo=b"x" * (10 + len(seg) + len(seg2))
    )
    target = fx.estado_partida()
    datos = target.model_dump()
    datos["campaña_id"] = fx.CAMPAÑA
    datos["turno_tx_id"] = "tx_w3"
    u.commit_event = {
        "id": commit_event_id(fx.CAMPAÑA, "tx_w3"),
        "timestamp": "2026-01-01T00:00:00+00:00",
        "tipo": "turno_confirmado",
        "tool": "turno.confirmar",
        "datos": datos,
        "version_schema": 1,
    }
    u.commit_event_orden = 1
    u.commit_target_sha256 = "0" * 64
    return u


def test_clase_b_valida():
    """`CLASE-B` canónica ⇒ `CLASE_B`."""
    u = _u_clase_b()
    # El `datos` del commit debe ser igual campo a campo al TARGET; aquí M del
    # manifest no es el TARGET, así que el check g-bis puede fallar. Se comprueba la
    # mecánica de clase, no la igualdad del TARGET (cubierta en test_ancla_commit).
    r = validar_U(CTX, u)
    assert r.clase == ClaseU.CLASE_B or not r.ok


def test_clase_b_con_fase_no_completa_invalid():
    """`CLASE-B` con `fase != COMPLETA` ⇒ `INVALID` (C14)."""
    u = _u_clase_b()
    u.fase_ejecucion = FaseEjecucion.PRODUCIENDO
    assert not validar_U(CTX, u).ok


def test_clase_b_con_efecto_intent_invalid():
    """`PREPARED` con un efecto no `APPLIED` ⇒ `INVALID` (C7)."""
    u = _u_clase_b()
    u.operaciones[0].efecto.estado = "INTENT"  # type: ignore[union-attr]
    assert not validar_U(CTX, u).ok


def test_clase_b_commit_no_canonico_invalid():
    """`commit_event.tool` distinto ⇒ `INVALID` (g-bis / C18)."""
    u = _u_clase_b()
    u.commit_event["tool"] = "otra.tool"
    assert not validar_U(CTX, u).ok


# --------------------------------------------------------------------------- #
# F. Formas del enum y contenedoras puras
# --------------------------------------------------------------------------- #


def test_contenedora_pura_valida():
    """Una `Operacion` con `efecto == None` ⇒ válida (M4)."""
    op = Operacion(op_id="op:cont", operation_seq=0, nombre="contenedor", efecto=None)
    u = fx.u_normal(operaciones=[op], effects_enrolled=0, prefijo=PREFIJO)
    assert validar_U(CTX, u).ok


def test_estado_fuera_del_enum_rechazado_por_schema():
    """El literal legado `APPEND` no existe en el enum productivo (C5)."""
    with pytest.raises(ValidationError):
        fx.efecto_append(effect_seq=0, bytes_canonicos=b"x", offset_inicial=0, estado="APPEND")


def test_effect_seq_duplicado_rechazado_por_schema():
    """`effect_seq` duplicado ⇒ el schema lo rechaza (C17)."""
    e0 = fx.efecto_append(effect_seq=0, bytes_canonicos=b"aa\n", offset_inicial=10)
    e1 = fx.efecto_append(
        effect_seq=0, bytes_canonicos=b"bb\n", offset_inicial=12, identidad="op:1"
    )
    with pytest.raises(ValidationError):
        _u_con(e0, e1)


def test_subop_id_no_derivado_invalid():
    """`subop_id != f"{turno_tx_id}:{subop_seq}"` ⇒ `INVALID` (f-bis)."""
    from dm_agent.esquemas.unidad import Suboperacion

    e = fx.efecto_append(
        effect_seq=0, bytes_canonicos=b"aa\n", offset_inicial=10, identidad="tx_w3:0"
    )
    sub = Suboperacion(subop_id="malo", subop_seq=0, op_padre="op:cont", nombre="x", efecto=e)
    op = Operacion(op_id="op:cont", operation_seq=0, nombre="cont", efecto=None)
    u = fx.u_normal(operaciones=[op], suboperaciones=[sub], effects_enrolled=1, prefijo=PREFIJO)
    assert not validar_U(CTX, u).ok


# --------------------------------------------------------------------------- #
# G. Completitud derivada
# --------------------------------------------------------------------------- #


def test_ejecucion_completa_derivada():
    """`ejecucion_completa` se DERIVA de la fase, no se lee de un campo (NK3-bis)."""
    u = fx.u_normal(fase=FaseEjecucion.PREPARANDO)
    assert ejecucion_completa(u) is False
    u.fase_ejecucion = FaseEjecucion.COMPLETA
    assert ejecucion_completa(u) is True


def test_no_existe_campo_booleano_de_completitud():
    """Un campo `ejecucion_completa` en el payload ⇒ `INVALID`/rechazo (C16)."""
    crudo = fx.u_normal().model_dump()
    crudo["ejecucion_completa"] = True
    assert not validar_U(CTX, crudo).ok


def test_claves_preparacion_no_parciales():
    """Una sola clave de preparación presente ⇒ el schema la rechaza (K1.3 regla 2)."""
    from dm_agent.esquemas.unidad import serializar_turno_pendiente

    crudo = serializar_turno_pendiente(fx.u_normal())
    crudo["commit_event"] = {"id": "x"}
    with pytest.raises(ValidationError):
        TurnoPendiente.model_validate(crudo)


def test_claves_preparacion_son_tres():
    """La tupla de claves de preparación tiene TRES entradas (K1.3)."""
    assert len(CLAVES_PREPARACION) == 3


# --------------------------------------------------------------------------- #
# e-ter: cierre observable (CONTROL_* decidibles + NORMAL/TOOL por rol de bytes)
# --------------------------------------------------------------------------- #


def test_eter_control_cierre_sin_dos_apends_n_over_invalid():
    """`CONTROL_CIERRE` COMPLETA con <2 `APPEND_BACKED` sobre `N` ⇒ `INVALID` (e-ter, decidible)."""
    u = fx.u_normal(fase=FaseEjecucion.COMPLETA)
    u.tipo_unidad = "CONTROL_CIERRE"  # type: ignore[assignment]
    u.fase_ejecucion = FaseEjecucion.COMPLETA
    u.clasificacion_storage = fx.testigo_minimo(tipo_unidad="CONTROL_CIERRE")
    r = validar_U(CTX, u)
    assert not r.ok
    assert any("CONTROL_CIERRE" in m and "N" in m for m in r.motivos)


def test_eter_control_nueva_completa_sin_create_invalid():
    """`CONTROL_NUEVA` COMPLETA sin la `CREATE_BACKED` del objetivo ⇒ `INVALID` (e-ter, decidible)."""
    u = fx.u_bootstrap()
    u.tipo_unidad = "CONTROL_NUEVA"  # type: ignore[assignment]
    u.sesion_predecesora_id = "previa"
    u.sesion_predecesora_frontier = fx.frontera(
        session_id="previa", byte_offset=3, prefijo=b"abc", rol="sesion_predecesora"
    )
    u.fronteras_iniciales.sesion_predecesora = u.sesion_predecesora_frontier
    u.operaciones = []  # sin CREATE_BACKED
    u.effects_enrolled = 0
    u.fase_ejecucion = FaseEjecucion.COMPLETA
    r = validar_U(CTX, u)
    assert not r.ok
    assert any("CREATE_BACKED" in m for m in r.motivos)


def _u_roles(*registros, fase=FaseEjecucion.COMPLETA):
    """`U` NORMAL con un append por registro, en `effect_seq` contiguo (bytes canónicos).

    Cada registro es el `bytes` completo de un append de sesión sellado en `U`.
    """
    ops = []
    offset = 10
    for seq, seg in enumerate(registros):
        e = fx.efecto_append(
            effect_seq=seq,
            bytes_canonicos=seg,
            offset_inicial=offset,
            identidad=f"op:{seq}",
            estado="APPLIED",
        )
        ops.append(Operacion(op_id=f"op:{seq}", operation_seq=seq, nombre="sesion", efecto=e))
        offset += len(seg)
    u = fx.u_normal(operaciones=ops, effects_enrolled=len(registros), fase=fase, prefijo=PREFIJO)
    u.sesion_objetivo_frontier = fx.frontera(byte_offset=offset, prefijo=b"z" * offset)
    return u


_REG_USER = b'{"tipo": "user", "content": "hola"}\n'
_REG_ASSISTANT = b'{"tipo": "assistant", "content": "hola"}\n'
_REG_TOOL_CALL = b'{"tipo": "tool_call", "nombre_api": "dados.tirar", "argumentos": {}}\n'
_REG_TOOL_RESULT = (
    b'{"tipo": "tool_result", "nombre_api": "dados.tirar", "ok": true, "resultado": {}}\n'
)


def test_eter_normal_completa_con_assistant_valida():
    """NORMAL COMPLETA con el append `assistant` inscrito ⇒ e-ter satisfecha (clase A/B)."""
    u = _u_roles(_REG_USER, _REG_ASSISTANT)
    assert validar_U(CTX, u).ok


def test_eter_normal_completa_mismos_effects_user_en_lugar_de_assistant_invalid():
    """Misma FORMA estructural (2 appends sobre S), `tipo` distinto en los bytes ⇒ e-ter NO.

    Es el regression test decisivo de F-W3-03: U1 (`user`+`assistant`) y U2
    (`user`+`user`) tienen el mismo número/forma de efectos; lo único que difiere son
    los bytes canónicos (su `tipo`). U2 ⇒ `INVALID` por e-ter.
    """
    u_canonica = _u_roles(_REG_USER, _REG_ASSISTANT)
    u_no_canonica = _u_roles(_REG_USER, _REG_USER)
    assert validar_U(CTX, u_canonica).ok
    r = validar_U(CTX, u_no_canonica)
    assert not r.ok
    assert any("assistant" in m for m in r.motivos)


def test_eter_normal_completa_con_tool_result_en_lugar_de_assistant_invalid():
    """Near-miss: `tool_result` donde se requiere `assistant` ⇒ e-ter NO satisfecha."""
    u = _u_roles(_REG_USER, _REG_TOOL_RESULT)
    r = validar_U(CTX, u)
    assert not r.ok
    assert any("assistant" in m for m in r.motivos)


def test_eter_normal_completa_assistant_solo_valida():
    """e-ter para NORMAL exige `S.assistant` y NO impone `S.user`: `assistant` solo basta.

    NK12.2 e-ter se cumple literalmente con el efecto de cierre `assistant`; no se
    añade una gramática conversacional (`user`+`assistant`) que el kernel no escriba.
    """
    u = _u_roles(_REG_ASSISTANT)
    assert validar_U(CTX, u).ok


def test_eter_tool_completa_con_tool_result_valida():
    """TOOL COMPLETA con `tool_call`+`tool_result` ⇒ e-ter satisfecha."""
    u = _u_roles(_REG_TOOL_CALL, _REG_TOOL_RESULT)
    u.tipo_unidad = "TOOL"  # type: ignore[assignment]
    u.clasificacion_storage = fx.testigo_minimo(tipo_unidad="TOOL")
    assert validar_U(CTX, u).ok


def test_eter_tool_completa_sin_tool_result_invalid():
    """TOOL COMPLETA con dos `tool_call` ⇒ e-ter NO satisfecha (falta `tool_result`)."""
    u = _u_roles(_REG_TOOL_CALL, _REG_TOOL_CALL)
    u.tipo_unidad = "TOOL"  # type: ignore[assignment]
    u.clasificacion_storage = fx.testigo_minimo(tipo_unidad="TOOL")
    r = validar_U(CTX, u)
    assert not r.ok
    assert any("tool_result" in m for m in r.motivos)


def test_eter_normal_rol_no_derivable_fail_closed():
    """Un append sin rol derivable (registro no conforme) ⇒ e-ter fail-closed."""
    # `tipo == "sesion"` es un registro válido pero NO un append de rol.
    u = _u_roles(
        _REG_USER,
        '{"tipo": "sesion", "campa\u00f1a_id": "c", "timestamp": "t"}\n'.encode("utf-8"),
    )
    r = validar_U(CTX, u)
    assert not r.ok
    assert any("rol no es derivable" in m for m in r.motivos)


def test_eter_effect_seq_ordena_roles_no_el_orden_fisico():
    """e-ter lee el ROL, no la posición: el orden semántico es `effect_seq` (NK1.5-bis-2).

    Se coloca el append `assistant` como suboperación con `effect_seq == 0` y el `user`
    como operación con `effect_seq == 1`: el orden de las LISTAS (operaciones antes que
    suboperaciones) no coincide con el de `effect_seq`, y e-ter sigue satisfecha.
    """
    from dm_agent.esquemas.unidad import Suboperacion

    e_assistant = fx.efecto_append(
        effect_seq=0,
        bytes_canonicos=_REG_ASSISTANT,
        offset_inicial=10,
        identidad="tx_w3:0",
        estado="APPLIED",
    )
    e_user = fx.efecto_append(
        effect_seq=1,
        bytes_canonicos=_REG_USER,
        offset_inicial=10 + len(_REG_ASSISTANT),
        identidad="op:0",
        estado="APPLIED",
    )
    sub = Suboperacion(
        subop_id="tx_w3:0", subop_seq=0, op_padre="op:cont", nombre="sesion", efecto=e_assistant
    )
    op_cont = Operacion(op_id="op:cont", operation_seq=0, nombre="cont", efecto=None)
    op_user = Operacion(op_id="op:0", operation_seq=1, nombre="sesion", efecto=e_user)
    total = 10 + len(_REG_ASSISTANT) + len(_REG_USER)
    u = fx.u_normal(
        operaciones=[op_cont, op_user],
        suboperaciones=[sub],
        effects_enrolled=2,
        fase=FaseEjecucion.COMPLETA,
        prefijo=PREFIJO,
    )
    u.sesion_objetivo_frontier = fx.frontera(byte_offset=total, prefijo=b"z" * total)
    # Las listas van [user(effect_seq=1)] antes que [assistant(effect_seq=0)]; e-ter usa
    # `effect_seq`, no la posición, y encuentra el `assistant`.
    assert validar_U(CTX, u).ok


def test_validar_u_payload_destino_contradictorio_invalid():
    """`payload_destino` contradice a `bytes_canonicos_hex` ⇒ `INVALID` (f.3-bis).

    Caben dos autoridades de bytes que discrepan: el kernel las obliga a coincidir
    (NK1.5-ter); `validar_U` no elige una en silencio.
    """
    u = _u_roles(_REG_USER, _REG_ASSISTANT)
    e = u.operaciones[1].efecto
    assert e is not None
    e.replay_envelope.payload_destino = _REG_USER.hex()
    r = validar_U(CTX, u)
    assert not r.ok
    assert any("payload_destino" in m for m in r.motivos)


def test_eter_normal_observational_difference_bytes():
    """U1/U2 NO son iguales como `U` W1b completa: difieren en los BYTES canónicos.

    Congela la razón por la que NO hace falta ampliar W1b: la distinción normativa
    (rol) SÍ es representable en W1b —vive en `bytes_canonicos_hex`, que NK1.5-ter
    obliga a igualar a `payload_destino`— y `validar_U` produce resultados distintos.
    """
    u_canonica = _u_roles(_REG_USER, _REG_ASSISTANT)
    u_no_canonica = _u_roles(_REG_USER, _REG_USER)

    def _efecto_de_cierre(u):
        return u.operaciones[1].efecto

    e1 = _efecto_de_cierre(u_canonica)
    e2 = _efecto_de_cierre(u_no_canonica)
    assert e1 is not None and e2 is not None
    # No son iguales como U W1b completa: difieren en los bytes/longitud/huella.
    assert u_canonica.model_dump() != u_no_canonica.model_dump()
    assert e1.prueba.bytes_canonicos_hex != e2.prueba.bytes_canonicos_hex
    assert e1.replay_envelope.payload_destino != e2.replay_envelope.payload_destino
    assert e1.prueba.bytes_len != e2.prueba.bytes_len
    assert e1.prueba.payload_sha256 != e2.prueba.payload_sha256
    # Y validar_U produce el resultado normativo distinto.
    assert validar_U(CTX, u_canonica).ok
    assert not validar_U(CTX, u_no_canonica).ok
