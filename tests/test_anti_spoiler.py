"""R2 W4 — matriz anti-spoiler: 4 superficies, ausencia byte a byte (G5/G6/G7/G8/G9/G18).

Denominador (LOW-2, PLAN §4.5):
1. contexto LLM (`bloque_guion` → `ContextoDM`);
2. salida de tool orientada a jugador (`ContextoJugador`);
3. render de narración orientado a jugador (`render_escena_jugador_md`);
4. render de runtime (ninguno: `guion.md` no es fuente).

Cada test usa el guion señuelo de `_guion_decoy_w4.py` con marcadores únicos y asertan
ausencia **byte a byte** sobre el payload serializado/bloque, con controles positivos.
"""

from __future__ import annotations

from dm_agent.memoria.contexto_guion import ConstructorContextoGuion
from dm_agent.nucleo.disclosure import ContextoGuion, proyectar
from dm_agent.render import render_escena_jugador_md
from tests._guion_decoy_w4 import (
    ACC_JUGADOR,
    ACC_OCULTO,
    ACTUAL,
    ACTUAL_JUGADOR,
    ACTUAL_OPCION,
    ACTUAL_RIESGO,
    ALIAS_LOCAL,
    DM_VISIBLES,
    ESCENA_FUTURA,
    ESCENA_FUTURA_ID,
    FINAL,
    FUTURO_MISMO_CAP,
    FUTURO_MISMO_CAP_ID,
    HITO,
    JUGADOR_VISIBLES,
    NESTED_DM_OBJ,
    NESTED_DM_OBJ_ID,
    NESTED_HIDDEN_OBJ_ID,
    NESTED_HIDDEN_REFS,
    NPC_DM,
    NPC_DM_SECRETO,
    NPC_FUTURO,
    NPC_JUGADOR,
    NPC_JUGADOR_SECRETO,
    NPC_OCULTO,
    OBJ_DM,
    OBJ_JUGADOR,
    OBJ_OCULTO,
    PROHIBIDOS,
    TESORO,
    TESORO_FUTURO,
    escena,
    guion_senuelo,
)

_CTX = ConstructorContextoGuion(None)  # type: ignore[arg-type]


def assert_ausente(payload: str, tokens: tuple[str, ...]) -> None:
    """Aserta ausencia byte a byte de cada token en el payload (helper local)."""
    for token in tokens:
        assert token not in payload, f"FUGA: {token!r} presente en la superficie"


def assert_presente(payload: str, tokens: tuple[str, ...]) -> None:
    """Aserta presencia (control positivo) de cada token en el payload (helper local)."""
    for token in tokens:
        assert token in payload, f"control positivo ausente: {token!r}"


def _dm() -> ContextoGuion:
    return proyectar(guion_senuelo(), escena_actual_id=ACTUAL, audiencia="dm")


def _jugador() -> ContextoGuion:
    return proyectar(guion_senuelo(), escena_actual_id=ACTUAL, audiencia="jugador")


def _bloque_dm() -> str:
    return _CTX.construir_bloque_dm(_dm())


def _bloque_jugador() -> str:
    return _CTX.construir_bloque_jugador(_jugador())


# -- AS-1/AS-2: futuro ---------------------------------------------------------- #


def test_capitulo_futuro_no_entra() -> None:
    payload = _dm().model_dump_json()
    assert_ausente(payload, (ESCENA_FUTURA, NPC_FUTURO, TESORO_FUTURO))
    assert_presente(payload, (ACTUAL_JUGADOR,))


def test_escena_futura_no_entra() -> None:
    for payload in (_dm().model_dump_json(), _jugador().model_dump_json()):
        assert_ausente(payload, (ESCENA_FUTURA, NPC_FUTURO, TESORO_FUTURO))


def test_escena_futura_mismo_capitulo_no_entra() -> None:
    """Una escena posterior dentro del mismo capítulo sigue siendo futura."""
    for payload in (_dm().model_dump_json(), _jugador().model_dump_json()):
        assert_ausente(payload, (FUTURO_MISMO_CAP,))


def test_futuro_destino_no_nombrado() -> None:
    """Ningún destino fuera del alcance permitido se nombra (ni DM ni jugador)."""
    for payload in (_dm().model_dump_json(), _jugador().model_dump_json()):
        assert_ausente(payload, (ESCENA_FUTURA_ID, FUTURO_MISMO_CAP_ID))


def test_sin_escena_capitulo_inicial_sin_futuro() -> None:
    """Sin escena actual rige el capítulo inicial: nunca aparece el capítulo futuro."""
    contexto = proyectar(guion_senuelo(), escena_actual_id="", audiencia="dm")
    payload = contexto.model_dump_json()
    assert_ausente(payload, (ESCENA_FUTURA, NPC_FUTURO, TESORO_FUTURO))
    assert_presente(payload, (ACTUAL_JUGADOR,))


# -- AS-3/AS-4: OCULTO ---------------------------------------------------------- #


def test_oculto_excluido() -> None:
    """OCULTO no entra ni en DM ni en jugador (no se colapsa DM con OCULTO)."""
    for payload in (_dm().model_dump_json(), _jugador().model_dump_json()):
        assert_ausente(payload, (OBJ_OCULTO, NPC_OCULTO))


def test_salida_oculta_excluida() -> None:
    for payload in (_dm().model_dump_json(), _jugador().model_dump_json()):
        assert_ausente(payload, (ACC_OCULTO,))


def test_oculto_ni_dm_ni_jugador_control() -> None:
    dm_payload = _dm().model_dump_json()
    jug_payload = _jugador().model_dump_json()
    # Control: el secreto DM sí entra en DM y NO en jugador.
    assert_presente(dm_payload, (NPC_DM_SECRETO,))
    assert_ausente(jug_payload, (NPC_DM_SECRETO,))
    assert_ausente(dm_payload, (OBJ_OCULTO,))
    assert_ausente(jug_payload, (OBJ_OCULTO,))


# -- AS-5: NPC secreto ---------------------------------------------------------- #


def test_npc_secreto_excluido() -> None:
    """El `secreto` de un NPC JUGADOR no llega al jugador; sí al DM."""
    jug_payload = _jugador().model_dump_json()
    assert_ausente(jug_payload, (NPC_JUGADOR_SECRETO, NPC_DM, NPC_DM_SECRETO, NPC_OCULTO))
    assert_presente(jug_payload, (NPC_JUGADOR,))
    assert_presente(_dm().model_dump_json(), (NPC_JUGADOR_SECRETO, NPC_DM_SECRETO))


# -- AS-6: tesoro/final fuera de alcance --------------------------------------- #


def test_tesoro_final_excluidos() -> None:
    dm_payload = _dm().model_dump_json()
    jug_payload = _jugador().model_dump_json()
    # Final e hito no tienen anclaje de capítulo: fuera de alcance en ambos.
    for payload in (dm_payload, jug_payload):
        assert_ausente(payload, (FINAL, HITO, TESORO_FUTURO))
    # El tesoro de la escena actual sí llega al DM, no al jugador.
    assert_presente(dm_payload, (TESORO,))
    assert_ausente(jug_payload, (TESORO,))


# -- AS-7: campos DM-only ------------------------------------------------------- #


def test_campos_dm_no_jugador() -> None:
    jug_payload = _jugador().model_dump_json()
    assert_ausente(
        jug_payload,
        (
            OBJ_DM,
            NPC_DM,
            NPC_DM_SECRETO,
            "enc:actual",
            "npj:dm",
            "obj:dm",
            "tes:actual",
            "acc:jugador",
        ),
    )
    assert_presente(jug_payload, JUGADOR_VISIBLES)


# -- AS-8: renderer ------------------------------------------------------------- #


def test_renderer_sin_futuro() -> None:
    guion = guion_senuelo()
    salida = render_escena_jugador_md(escena(guion, ACTUAL))
    assert_ausente(salida, PROHIBIDOS)
    assert_ausente(salida, (OBJ_DM, NPC_DM, NPC_DM_SECRETO, NPC_JUGADOR_SECRETO))
    assert_presente(
        salida, (ACTUAL_JUGADOR, ACTUAL_RIESGO, ACTUAL_OPCION, OBJ_JUGADOR, ACC_JUGADOR)
    )


def test_renderer_no_dm() -> None:
    salida = render_escena_jugador_md(escena(guion_senuelo(), ACTUAL))
    assert_ausente(salida, (OBJ_OCULTO, ACC_OCULTO, NPC_OCULTO))


# -- AS-9: tool-result (ContextoJugador serializado) --------------------------- #


def test_datos_sin_futuro() -> None:
    payload = _jugador().model_dump_json()
    assert_ausente(payload, PROHIBIDOS)
    assert_ausente(payload, (OBJ_DM, NPC_DM, NPC_DM_SECRETO, NPC_JUGADOR_SECRETO))
    assert_presente(payload, JUGADOR_VISIBLES)


# -- AS-10/AS-11: pipeline y narración ----------------------------------------- #


def test_bloque_guion_sin_futuro() -> None:
    bloque = _bloque_dm()
    assert_ausente(bloque, PROHIBIDOS)
    assert_ausente(bloque, (OBJ_OCULTO, ACC_OCULTO, NPC_OCULTO))
    assert_presente(bloque, (ACTUAL_JUGADOR,) + DM_VISIBLES)


def test_narrativa_sin_futuro() -> None:
    bloque = _bloque_jugador()
    assert_ausente(bloque, PROHIBIDOS)
    assert_ausente(bloque, (OBJ_DM, NPC_DM, NPC_DM_SECRETO, NPC_JUGADOR_SECRETO))
    assert_presente(bloque, (ACTUAL_JUGADOR, OBJ_JUGADOR, ACC_JUGADOR))


# -- Controles positivos -------------------------------------------------------- #


def test_dm_ve_secreto_actual_control_positivo() -> None:
    assert_presente(_bloque_dm(), DM_VISIBLES)


def test_jugador_ve_canario_actual_control_positivo() -> None:
    assert_presente(_bloque_jugador(), (ACTUAL_JUGADOR, OBJ_JUGADOR, ACC_JUGADOR))


def test_alias_local_no_entra_jugador() -> None:
    assert_ausente(_jugador().model_dump_json(), (ALIAS_LOCAL,))
    assert_ausente(_bloque_jugador(), (ALIAS_LOCAL,))


def test_no_guion_completo_minimizacion() -> None:
    """El contexto no incluye todo el guion: solo las escenas permitidas."""
    contexto = _dm()
    assert [e.id for e in contexto.escenas] == [ACTUAL]
    assert contexto.escena_actual_id == ACTUAL


def test_canarios_no_ambiguos() -> None:
    """Ningún marcador puede ser substring de otro: la ausencia byte a byte sería ambigua."""
    todos = list(PROHIBIDOS) + list(DM_VISIBLES) + list(JUGADOR_VISIBLES)
    for i, a in enumerate(todos):
        for j, b in enumerate(todos):
            if i != j:
                assert a not in b, f"token ambiguo: {a!r} es substring de {b!r}"


def test_contextodm_nested_refs_filtradas() -> None:
    """W4-M01: ninguna ref anidada a una entidad OCULTO/futura entra en `ContextoDM`."""
    payload = _dm().model_dump_json()
    assert_ausente(payload, NESTED_HIDDEN_REFS)
    assert_ausente(payload, PROHIBIDOS)


def test_contextodm_requisito_oculto_omitido() -> None:
    """Los requisitos/cerraduras que apuntan a un objeto OCULTO se omiten enteros."""
    contexto = _dm()
    for ctx_escena in contexto.escenas:
        for acceso in ctx_escena.accesos:
            if acceso.requisito is not None:
                assert acceso.requisito.ref != NESTED_HIDDEN_OBJ_ID
            if acceso.cerradura is not None:
                assert acceso.cerradura.ref != NESTED_HIDDEN_OBJ_ID
    assert_ausente(contexto.model_dump_json(), (NESTED_HIDDEN_OBJ_ID,))


def test_contextojugador_nested_refs_absent() -> None:
    payload = _jugador().model_dump_json()
    assert_ausente(payload, NESTED_HIDDEN_REFS)
    assert_ausente(payload, PROHIBIDOS)


def test_catalogo_nested_selectivo_positivo() -> None:
    """Control positivo: el destino visible equivalente sí permanece (filtro selectivo)."""
    contexto = _dm()
    enemigos = [e for ctx in contexto.escenas for enc in ctx.encuentros for e in enc.enemigos]
    objetos = [o for ctx in contexto.escenas for t in ctx.tesoros for o in t.objetos]
    assert "npj:dm" in enemigos
    assert NESTED_DM_OBJ_ID in objetos
    payload = contexto.model_dump_json()
    assert_presente(payload, (NESTED_DM_OBJ, NESTED_DM_OBJ_ID, "npj:dm"))
