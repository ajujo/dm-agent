"""Tests unitarios e integración de `RuntimeEscena` (`DM-17`, `D-VISION-04`)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from dm_agent.cli import iniciar_sesion_aventura
from dm_agent.esquemas.ficha import Atributos, Ficha, ObjetoInventario
from dm_agent.esquemas.guion import Escena, GuionAventura, Visibilidad
from dm_agent.llm.cliente import ErrorLLM
from dm_agent.nucleo.runtime_escena import validar_accion_en_escena

REPO = Path(__file__).resolve().parents[1]
GUION_CRIPTA = REPO / "compendio" / "aventuras" / "la_cripta_del_vigia.json"


def _cargar_cripta() -> GuionAventura:
    return GuionAventura.model_validate_json(GUION_CRIPTA.read_text(encoding="utf-8"))


def _escena(guion: GuionAventura, escena_id: str) -> Escena:
    for cap in guion.capitulos:
        for esc in cap.escenas:
            if esc.id == escena_id:
                return esc
    raise AssertionError(f"escena no encontrada: {escena_id}")


def _ficha_guerrero(*, inventario: list[ObjetoInventario] | None = None) -> Ficha:
    return Ficha(
        id="pj_heroe",
        nombre="Héroe",
        clase="Guerrero",
        clase_id="fighter",
        nivel=1,
        raza="Humano",
        trasfondo="Soldado",
        atributos=Atributos(
            fuerza=15,
            destreza=14,
            constitucion=14,
            inteligencia=8,
            sabiduria=10,
            carisma=12,
        ),
        hp_max=12,
        hp_actual=12,
        ca=16,
        bonificador_competencia=2,
        inventario=inventario or [],
    )


def _ficha_mago(*, huecos_actual: int = 0) -> Ficha:
    return Ficha(
        id="pj_mago",
        nombre="Lyra",
        clase="Mago",
        clase_id="wizard",
        nivel=1,
        raza="Elfo",
        trasfondo="Erudito",
        atributos=Atributos(
            fuerza=8,
            destreza=12,
            constitucion=13,
            inteligencia=15,
            sabiduria=14,
            carisma=10,
        ),
        hp_max=7,
        hp_actual=7,
        ca=11,
        bonificador_competencia=2,
        conjuros_conocidos=["descarga_de_fuego", "proyectil_magico"],
        huecos_conjuro_max=3,
        huecos_conjuro_actual=huecos_actual,
    )


def _config_minima(tmp_path: Path) -> Path:
    cfg = tmp_path / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "modelos.json").write_text(
        json.dumps(
            {
                "version": 1,
                "endpoints": {
                    "local": {
                        "base_url": "http://127.0.0.1:1/v1",
                        "tipo": "openai-compatible",
                        "backend": "vllm",
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    (cfg / "perfiles.json").write_text(
        json.dumps(
            {
                "version": 1,
                "perfiles": {
                    "rapido": {
                        "endpoint": "local",
                        "modelo": "modelo-prueba",
                        "max_tokens": 128,
                        "temperatura": 0.7,
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    (cfg / "proyecto.json").write_text(
        json.dumps(
            {
                "nombre": "prueba-r45",
                "perfil_por_defecto": "rapido",
                "rutas": {"storage": str(tmp_path / "storage")},
            }
        ),
        encoding="utf-8",
    )
    return cfg


def test_atrio_rechaza_salir_por_ventana_inexistente_sin_consumir_turno() -> None:
    guion = _cargar_cripta()
    atrio = _escena(guion, "atrio_en_ruinas")
    ficha = _ficha_guerrero()

    res = validar_accion_en_escena(atrio, ficha, "Salgo por la ventana")

    assert res.ok is False
    assert res.codigo == "ACCESO_INEXISTENTE"
    assert res.consumir_turno is False
    assert "ventana" in res.motivo.lower()


def test_atrio_rechaza_puerta_cerrada_sin_llave_y_permite_con_llave() -> None:
    guion = _cargar_cripta()
    atrio = _escena(guion, "atrio_en_ruinas")

    sin_llave = validar_accion_en_escena(atrio, _ficha_guerrero(), "Abro la puerta de bronce")
    assert sin_llave.ok is False
    assert sin_llave.codigo == "ACCESO_BLOQUEADO"
    assert sin_llave.consumir_turno is False
    assert sin_llave.motivo.startswith("La puerta está cerrada y no cede.")
    assert "llave" not in f"{sin_llave.motivo} {sin_llave.sugerencia}".lower()

    llave = ObjetoInventario(id="obj:llave_bronce", nombre="Llave de bronce", cantidad=1)
    con_llave = validar_accion_en_escena(
        atrio,
        _ficha_guerrero(inventario=[llave]),
        "Abro la puerta de bronce",
    )
    assert con_llave.ok is True
    assert con_llave.consumir_turno is True


@pytest.mark.parametrize(
    "intencion",
    [
        "Examino la puerta. Se puede abrir?",
        "¿Está cerrada la puerta?",
        "¿Puedo abrir la puerta de bronce?",
        "Compruebo si puedo abrir la puerta",
        "Me acerco a examinar la puerta por si puedo pasar",
    ],
)
def test_preguntar_o_inspeccionar_la_puerta_llega_al_dm(intencion: str) -> None:
    atrio = _escena(_cargar_cripta(), "atrio_en_ruinas")

    assert validar_accion_en_escena(atrio, _ficha_guerrero(), intencion).ok


@pytest.mark.parametrize(
    "intencion",
    [
        "Intento abrir la puerta",
        "Examino la puerta y la abro",
        "Abro la puerta. ¿Qué veo?",
        "Cruzo la puerta, ¿vale?",
    ],
)
def test_actuar_sobre_la_puerta_cerrada_sigue_bloqueado(intencion: str) -> None:
    atrio = _escena(_cargar_cripta(), "atrio_en_ruinas")

    res = validar_accion_en_escena(atrio, _ficha_guerrero(), intencion)

    assert res.codigo == "ACCESO_BLOQUEADO"
    assert "llave" not in res.motivo.lower()


def test_no_rechaza_rol_observacion_ni_desvios() -> None:
    guion = _cargar_cripta()
    atrio = _escena(guion, "atrio_en_ruinas")
    ficha = _ficha_guerrero()

    for frase in (
        "Hablo con Bren sobre la puerta",
        "Examino los relieves de la puerta",
        "Me siento a cantar una balada junto al pozo",
        "¿Hay alguna ventana en este atrio?",
    ):
        res = validar_accion_en_escena(atrio, ficha, frase)
        assert res.ok is True, frase
        assert res.consumir_turno is True, frase


def test_preguntar_a_pnj_por_la_puerta_pasa_al_dm_y_fisico_sigue_bloqueado() -> None:
    guion = _cargar_cripta()
    atrio = _escena(guion, "atrio_en_ruinas")
    ficha = _ficha_guerrero()

    for frase in (
        "Le pregunto a Bren si la puerta esta abierta y si podemos entrar?",
        "Consulto a Bren si puedo abrir la puerta",
        "¿Podemos entrar por la puerta?",
    ):
        res = validar_accion_en_escena(atrio, ficha, frase)
        assert res.ok is True, frase
        assert res.consumir_turno is True, frase

    for frase in (
        "Abro la puerta de bronce sin llave",
        "Entro por la puerta",
        "Salto por la ventana",
        "Le pregunto a Bren y luego abro la puerta de bronce",
    ):
        res = validar_accion_en_escena(atrio, ficha, frase)
        assert res.ok is False, frase
        assert res.consumir_turno is False, frase


def test_validacion_conjuros_sin_huecos_cantrips_y_clase_no_lanzadora() -> None:
    guion = _cargar_cripta()
    atrio = _escena(guion, "atrio_en_ruinas")

    mago_seco = _ficha_mago(huecos_actual=0)
    sin_huecos = validar_accion_en_escena(atrio, mago_seco, "Lanzo proyectil mágico")
    assert sin_huecos.ok is False
    assert sin_huecos.codigo == "SIN_HUECOS_CONJURO"
    assert sin_huecos.consumir_turno is False

    truco = validar_accion_en_escena(atrio, mago_seco, "Lanzo descarga de fuego")
    assert truco.ok is True

    guerrero = _ficha_guerrero()
    no_lanzador = validar_accion_en_escena(atrio, guerrero, "Lanzo bola de fuego")
    assert no_lanzador.ok is False
    assert no_lanzador.codigo == "CONJURO_INVALIDO"
    assert no_lanzador.consumir_turno is False


def test_validacion_pocion_inexistente() -> None:
    guion = _cargar_cripta()
    atrio = _escena(guion, "atrio_en_ruinas")

    sin_pocion = validar_accion_en_escena(atrio, _ficha_guerrero(), "Bebo una poción de curación")
    assert sin_pocion.ok is False
    assert sin_pocion.codigo == "OBJETO_INEXISTENTE"
    assert sin_pocion.consumir_turno is False

    pocion = ObjetoInventario(
        id="obj:pocion_de_curacion",
        nombre="Poción de curación",
        cantidad=1,
        categoria="consumible",
    )
    con_pocion = validar_accion_en_escena(
        atrio,
        _ficha_guerrero(inventario=[pocion]),
        "Bebo una poción de curación",
    )
    assert con_pocion.ok is True


def test_runtime_escena_proyecta_anti_spoiler_y_bucle_no_consume_turno_en_imposible(
    tmp_path: Path,
) -> None:
    llamadas_llm: list[Any] = []

    def handler(request: httpx.Request) -> httpx.Response:
        llamadas_llm.append(request)
        return httpx.Response(500, json={"error": "no debe llamar al LLM"})

    cfg = _config_minima(tmp_path)
    storage = tmp_path / "storage"
    client = httpx.Client(transport=httpx.MockTransport(handler))
    ctx, banner = iniciar_sesion_aventura(
        "la_cripta_del_vigia",
        config_dir=cfg,
        storage_dir=storage,
        http_client=client,
        stream=True,
    )

    assert "Atrio en ruinas" in banner
    assert "Bren" in banner
    assert "selló la cripta" not in banner
    assert "esqueleto_guardian" not in banner
    assert "Cámara del relicario" not in banner

    turno_antes = ctx.gestor.cargar_estado_partida(ctx.campaña_id).turno
    chunks: list[str] = []
    salida = ctx.procesar("Salgo por la ventana", on_chunk=chunks.append)

    assert "no pierdes el turno" in salida.lower()
    assert "ventana" in salida.lower()
    assert chunks == [salida]
    assert llamadas_llm == []
    assert ctx.gestor.cargar_estado_partida(ctx.campaña_id).turno == turno_antes


def test_segundo_arranque_tras_turno_fallido_degrada_sin_bloquear_campana(
    tmp_path: Path,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, text="MissingSessionID")

    cfg = _config_minima(tmp_path)
    storage = tmp_path / "storage"
    client = httpx.Client(transport=httpx.MockTransport(handler))
    ctx, _ = iniciar_sesion_aventura(
        "la_cripta_del_vigia",
        config_dir=cfg,
        storage_dir=storage,
        http_client=client,
        stream=False,
    )
    with pytest.raises(ErrorLLM):
        ctx.procesar("Le pregunto a Bren si la puerta esta abierta y si podemos entrar?")

    ctx2, banner = iniciar_sesion_aventura(
        "la_cripta_del_vigia",
        config_dir=cfg,
        storage_dir=storage,
        http_client=client,
        stream=False,
    )
    assert "Atrio en ruinas" in banner
    assert ctx2.campaña_id == ctx.campaña_id


def test_bootstrap_aventura_selecciona_pj_heroe_oculta_llave_e_inyecta_ficha(
    tmp_path: Path,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "no debe llamar al LLM"})

    cfg = _config_minima(tmp_path)
    storage = tmp_path / "storage"
    client = httpx.Client(transport=httpx.MockTransport(handler))
    ctx, banner = iniciar_sesion_aventura(
        "la_cripta_del_vigia",
        config_dir=cfg,
        storage_dir=storage,
        http_client=client,
        stream=True,
    )

    estado = ctx.gestor.cargar_estado_partida(ctx.campaña_id)
    assert estado.personaje_activo_id == "pj_heroe"
    activo = ctx.ejecutar_tool_runtime(
        "personaje_obtener_activo",
        {"campaña_id": ctx.campaña_id},
    )
    assert activo["activo"]["id"] == "pj_heroe"

    # La tarjeta inicial de atrio_en_ruinas aclara el bajorrelieve, oculta la llave
    # y nunca usa el encabezado ambiguo "Objetos:".
    assert "bajorrelieve" in banner.lower()
    assert "llave de bronce" not in banner.lower()
    assert "llave_bronce" not in banner.lower()
    assert "\nObjetos:\n" not in banner

    assert ctx.agente is not None
    bloque_op = ctx.agente.plan_contexto().bloque_operativo
    assert "PERSONAJE ACTIVO" in bloque_op
    assert "pj_heroe" in bloque_op
    assert "espadon" in bloque_op


@pytest.mark.parametrize("frase", ("Bebo la poción", "Tomo la poción de curación"))
def test_pocion_visible_en_la_escena_no_bloquea_el_turno(frase: str) -> None:
    osario = _escena(_cargar_cripta(), "sala_del_osario")

    resultado = validar_accion_en_escena(osario, _ficha_guerrero(), frase)

    assert resultado.ok is True


def test_pocion_oculta_al_jugador_sigue_bloqueada() -> None:
    osario = _escena(_cargar_cripta(), "sala_del_osario")
    oculta = osario.model_copy(
        update={
            "objetos": [
                o.model_copy(update={"visibilidad": Visibilidad.DM}) for o in osario.objetos
            ]
        }
    )

    resultado = validar_accion_en_escena(oculta, _ficha_guerrero(), "Bebo la poción")

    assert resultado.codigo == "OBJETO_INEXISTENTE"
