"""DM-18h: una orden corta de ataque siempre pasa por `combate_atacar_enemigo`."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest

from dm_agent.esquemas.ficha import ObjetoInventario
from dm_agent.llm.cliente import ErrorLLM
from dm_agent.nucleo.bucle import SesionInteractiva
from dm_agent.nucleo.guarda_ataque import GuardaAtaque, ObjetivoAmbiguo, evaluar_guarda_ataque
from tests.test_runtime_r45_combate import CAMPAÑA, PJ, _montar_sesion
from tests.test_runtime_r45_e2e import _sse_texto, _sse_tool_calls
from tests.test_turno_durable_combate_encadenado import _respuesta, _tool_call

ATAQUE = "combate_atacar_enemigo"
TEATRO = "Tu espadón describe un arco brillante y parte al esqueleto en dos mitades humeantes."
NARRACION = "El acero silba en el osario mientras recuperas la guardia."


def _enemigo(id_: str, nombre: str, hp: int = 60) -> dict[str, Any]:
    return {"id": id_, "nombre": nombre, "hp_max": 60, "hp_actual": hp, "ca": 13}


ESQUELETO = _enemigo("enemigo:esqueleto", "Esqueleto")
GUARDIAN = _enemigo("enemigo:guardian", "Guardián del osario")


def _preparar_combate(
    si: SesionInteractiva, enemigos: list[dict[str, Any]], *, turno_jugador: bool = True
) -> str:
    base = {"campaña_id": CAMPAÑA}
    creado = si.ejecutar_tool_runtime(
        "combate_iniciar", {**base, "personaje_id": PJ, "enemigos": enemigos}
    )
    combate_id = creado["combate"]["id"]
    si.ejecutar_tool_runtime(
        "combate_tirar_iniciativa",
        {
            **base,
            "combate_id": combate_id,
            "personaje": {"id": PJ, "nombre": "Tyr", "mod_destreza": 1},
            "semilla": 7,
        },
    )
    for _ in range(len(enemigos) + 2):
        combate = si.combate.cargar_activo(CAMPAÑA)
        assert combate is not None
        entrada = combate.orden_iniciativa[combate.indice_turno_actual]
        if entrada.es_personaje is turno_jugador:
            return combate_id
        si.ejecutar_tool_runtime("combate_avanzar_turno", {**base, "combate_id": combate_id})
    raise AssertionError("no se alcanzó el turno pedido")


def _sesion(
    tmp_path: Path,
    guion: Callable[[int, dict[str, Any]], httpx.Response],
    *,
    enemigos: list[dict[str, Any]] | None = None,
    turno_jugador: bool = True,
    stream: bool = False,
) -> tuple[SesionInteractiva, list[dict[str, Any]], str]:
    peticiones: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        peticiones.append(json.loads(request.content))
        return guion(len(peticiones), peticiones[-1])

    si = _montar_sesion(tmp_path, handler=handler)
    si.stream = stream
    combate_id = _preparar_combate(si, enemigos or [ESQUELETO], turno_jugador=turno_jugador)
    return si, peticiones, combate_id


def _ataques(si: SesionInteractiva) -> list[dict[str, Any]]:
    assert si.sesion is not None
    si.sesion.invalidar_cache()
    return [
        ev
        for ev in si.sesion.historial()
        if ev.get("tipo") == "tool_result" and ev.get("nombre_api") == ATAQUE and ev.get("ok")
    ]


def _args(combate_id: str, enemigo_id: str = "enemigo:esqueleto") -> dict[str, Any]:
    return {
        "campaña_id": CAMPAÑA,
        "combate_id": combate_id,
        "atacante_id": PJ,
        "enemigo_id": enemigo_id,
    }


def _ultimo_assistant(si: SesionInteractiva) -> str:
    assert si.sesion is not None
    si.sesion.invalidar_cache()
    return [e for e in si.sesion.historial() if e.get("tipo") == "assistant"][-1]["content"]


# -- síncrono ----------------------------------------------------------------- #


def test_teatro_se_reintenta_forzando_la_tool(tmp_path: Path) -> None:
    ids: list[str] = []

    def guion(n: int, peticion: dict[str, Any]) -> httpx.Response:
        if n == 1:
            return _respuesta(content=TEATRO)
        if n == 2:
            return _respuesta(tool_calls=[_tool_call("f1", ATAQUE, _args(ids[0]))])
        return _respuesta(content=NARRACION)

    si, peticiones, combate_id = _sesion(tmp_path, guion)
    ids.append(combate_id)
    lineas: list[str] = []
    si.salida_mecanica = lineas.append

    respuesta = si.procesar("sigo atacando")

    assert respuesta.startswith(NARRACION)
    assert TEATRO not in respuesta
    assert peticiones[1]["tool_choice"] == "required"
    assert [t["function"]["name"] for t in peticiones[1]["tools"]] == [ATAQUE]
    assert "tools" not in peticiones[2]
    assert len(_ataques(si)) == 1
    assert _ultimo_assistant(si) == NARRACION
    assert sum(linea.startswith("[mecánica] Ataque (") for linea in lineas) == 1


def test_si_el_modelo_insiste_en_narrar_ataca_el_runtime(tmp_path: Path) -> None:
    def guion(n: int, peticion: dict[str, Any]) -> httpx.Response:
        return _respuesta(content=TEATRO if n < 3 else NARRACION)

    si, peticiones, _ = _sesion(tmp_path, guion)

    respuesta = si.procesar("Sigo atacando.")

    assert respuesta.startswith(NARRACION)
    assert len(peticiones) == 3
    assert "tools" not in peticiones[2]
    resultado_tool = [m for m in peticiones[2]["messages"] if m["role"] == "tool"]
    assert json.loads(resultado_tool[-1]["content"])["enemigo_id"] == "enemigo:esqueleto"
    assert len(_ataques(si)) == 1


def test_backend_que_rechaza_tool_choice_cae_en_el_runtime(tmp_path: Path) -> None:
    def guion(n: int, peticion: dict[str, Any]) -> httpx.Response:
        if "tool_choice" in peticion:
            return httpx.Response(400, json={"error": "tool_choice no soportado"})
        return _respuesta(content=TEATRO if n == 1 else NARRACION)

    si, _, _ = _sesion(tmp_path, guion)

    assert si.procesar("ataco").startswith(NARRACION)
    assert len(_ataques(si)) == 1


@pytest.mark.parametrize("fallo", ["vacia", "pseudo_call", "http"])
def test_sin_narracion_util_se_resume_el_tool_result(tmp_path: Path, fallo: str) -> None:
    def guion(n: int, peticion: dict[str, Any]) -> httpx.Response:
        if n < 3:
            return _respuesta(content=TEATRO)
        if fallo == "http":
            return httpx.Response(500, json={})
        texto = "" if fallo == "vacia" else f'{ATAQUE}(enemigo_id="x")'
        return _respuesta(content=texto)

    si, _, _ = _sesion(tmp_path, guion)

    respuesta = si.procesar("ataco")

    assert respuesta.startswith(("Tu ataque alcanza a Esqueleto", "Tu ataque contra Esqueleto"))
    assert len(_ataques(si)) == 1


def test_reintento_contra_otro_objetivo_se_descarta(tmp_path: Path) -> None:
    ids: list[str] = []

    def guion(n: int, peticion: dict[str, Any]) -> httpx.Response:
        if n == 1:
            return _respuesta(content=TEATRO)
        if n == 2:
            return _respuesta(
                tool_calls=[_tool_call("f1", ATAQUE, _args(ids[0], "enemigo:guardian"))]
            )
        return _respuesta(content=NARRACION)

    si, _, combate_id = _sesion(tmp_path, guion, enemigos=[ESQUELETO, GUARDIAN])
    ids.append(combate_id)

    si.procesar("ataco al esqueleto")

    assert [e["resultado"]["enemigo_id"] for e in _ataques(si)] == ["enemigo:esqueleto"]


def test_si_el_modelo_ya_atacó_no_se_repite(tmp_path: Path) -> None:
    ids: list[str] = []

    def guion(n: int, peticion: dict[str, Any]) -> httpx.Response:
        if n == 1:
            return _respuesta(tool_calls=[_tool_call("a1", ATAQUE, _args(ids[0]))])
        return _respuesta(content=NARRACION)

    si, peticiones, combate_id = _sesion(tmp_path, guion)
    ids.append(combate_id)

    assert si.procesar("sigo atacando").startswith(NARRACION)
    assert len(peticiones) == 2
    assert len(_ataques(si)) == 1


def test_ambiguo_pregunta_sin_llamar_al_modelo_y_luego_recuerda_objetivo(tmp_path: Path) -> None:
    def guion(n: int, peticion: dict[str, Any]) -> httpx.Response:
        return _respuesta(content=NARRACION)

    si, peticiones, _ = _sesion(tmp_path, guion, enemigos=[ESQUELETO, GUARDIAN])

    pregunta = si.procesar("sigo atacando")

    assert pregunta.startswith("¿A quién atacas?")
    assert "Esqueleto" in pregunta and "Guardián del osario" in pregunta
    assert peticiones == []
    assert _ataques(si) == []

    si.procesar("ataco al guardián")
    _volver_al_jugador(si)
    si.procesar("sigo atacando")

    assert [e["resultado"]["enemigo_id"] for e in _ataques(si)] == [
        "enemigo:guardian",
        "enemigo:guardian",
    ]


def _volver_al_jugador(si: SesionInteractiva) -> None:
    combate = si.combate.cargar_activo(CAMPAÑA)
    assert combate is not None
    for _ in range(len(combate.orden_iniciativa)):
        if combate.orden_iniciativa[combate.indice_turno_actual].es_personaje:
            return
        si.ejecutar_tool_runtime(
            "combate_avanzar_turno", {"campaña_id": CAMPAÑA, "combate_id": combate.id}
        )
        combate = si.combate.cargar_activo(CAMPAÑA)
        assert combate is not None


@pytest.mark.parametrize("texto", ["¿Puedo atacar?", "puedo atacar?", "Miro a mi alrededor"])
def test_pregunta_u_otra_accion_no_dispara_nada(tmp_path: Path, texto: str) -> None:
    def guion(n: int, peticion: dict[str, Any]) -> httpx.Response:
        return _respuesta(content=NARRACION)

    si, peticiones, _ = _sesion(tmp_path, guion)

    assert si.procesar(texto).startswith(NARRACION)
    assert len(peticiones) == 1
    assert "tool_choice" not in peticiones[0]
    assert _ataques(si) == []


def test_fuera_del_turno_del_jugador_no_dispara(tmp_path: Path) -> None:
    def guion(n: int, peticion: dict[str, Any]) -> httpx.Response:
        return _respuesta(content=NARRACION)

    si, peticiones, _ = _sesion(tmp_path, guion, turno_jugador=False)

    si.procesar("sigo atacando")

    assert len(peticiones) == 1
    assert _ataques(si) == []


# -- streaming ---------------------------------------------------------------- #


def _stream(si: SesionInteractiva, texto: str) -> tuple[str, str]:
    chunks: list[str] = []
    respuesta = si.procesar_stream(texto, on_chunk=chunks.append)
    return respuesta, "".join(chunks)


def _trozos(texto: str) -> list[str]:
    return [texto[i : i + 20] for i in range(0, len(texto), 20)]


def test_stream_el_teatro_largo_no_llega_al_jugador(tmp_path: Path) -> None:
    ids: list[str] = []

    def guion(n: int, peticion: dict[str, Any]) -> httpx.Response:
        if n == 1:
            return _sse_texto(_trozos(TEATRO))
        if n == 2:
            return _sse_tool_calls([(ATAQUE, _args(ids[0]))])
        return _sse_texto(_trozos(NARRACION))

    si, peticiones, combate_id = _sesion(tmp_path, guion, stream=True)
    ids.append(combate_id)

    respuesta, emitido = _stream(si, "sigo atacando")

    assert respuesta.startswith(NARRACION)
    assert TEATRO[:20] not in emitido
    assert emitido in ("", respuesta)
    assert peticiones[1]["tool_choice"] == "required"
    assert len(_ataques(si)) == 1


def test_stream_fallback_del_runtime_no_filtra_nada_previo(tmp_path: Path) -> None:
    def guion(n: int, peticion: dict[str, Any]) -> httpx.Response:
        return _sse_texto(_trozos(TEATRO if n < 3 else NARRACION))

    si, _, _ = _sesion(tmp_path, guion, stream=True)

    respuesta, emitido = _stream(si, "sigo atacando")

    assert respuesta.startswith(NARRACION)
    assert TEATRO[:20] not in emitido
    assert emitido in ("", respuesta)
    assert len(_ataques(si)) == 1


def test_stream_tras_el_tool_result_la_narracion_sale_en_vivo(tmp_path: Path) -> None:
    ids: list[str] = []

    def guion(n: int, peticion: dict[str, Any]) -> httpx.Response:
        if n == 1:
            return _sse_tool_calls([(ATAQUE, _args(ids[0]))])
        return _sse_texto(_trozos(TEATRO))

    si, _, combate_id = _sesion(tmp_path, guion, stream=True)
    ids.append(combate_id)

    respuesta, emitido = _stream(si, "sigo atacando")

    assert emitido.startswith(TEATRO)
    assert emitido == respuesta
    assert len(_ataques(si)) == 1


# -- detección y objetivo (sin LLM) ------------------------------------------- #


@pytest.fixture
def combate_listo(tmp_path: Path) -> SesionInteractiva:
    si, _, _ = _sesion(tmp_path, lambda _n, _p: _respuesta(content="-"))
    return si


def _evaluar(si: SesionInteractiva, texto: str, historial: Any = ()) -> Any:
    return evaluar_guarda_ataque(
        texto,
        campaña_id=CAMPAÑA,
        gestor_combate=si.combate,
        gestor_estado=si.gestor,
        historial=historial,
    )


@pytest.mark.parametrize(
    "texto",
    [
        "sigo atacando",
        "Ataco",
        "¡Ataco de nuevo!",
        "ataco otra vez con el espadón",
        "Le ataco con mi arma",
        "le doy otra vez",
        "lo golpeo con la espada",
        "vuelvo a atacar",
        "continúo golpeándole",
        "otro golpe",
        "quiero atacar al esqueleto",
        "yo ataco con todas mis fuerzas",
        "le ataco, no dejo que se retire",
        "aprovecho su debilidad y ataco",
        "ataco sin dejarle reaccionar",
    ],
)
def test_ordenes_de_ataque(combate_listo: SesionInteractiva, texto: str) -> None:
    assert isinstance(_evaluar(combate_listo, texto), GuardaAtaque)


@pytest.mark.parametrize(
    "texto",
    [
        "¿Puedo atacar?",
        "puedo atacar",
        "no ataco",
        "dejo de atacar",
        "si se acerca ataco",
        "ataco si se acerca",
        "ataco la puerta",
        "ataco con la daga",
        "ataco con descarga de fuego",
        "bebo la poción y ataco",
        "ataco y luego huyo",
        "le doy la llave",
        "le digo que ataco",
        "sigo adelante",
        "otra vez",
        "",
        "aprovecho su debilidad y no ataco",
        "aprovecho su debilidad y huyo",
        "¿aprovecho su debilidad y ataco?",
        "aprovecho su debilidad y lanzo descarga de fuego",
        "no dejo que se retire",
    ],
)
def test_no_son_ordenes_de_ataque(combate_listo: SesionInteractiva, texto: str) -> None:
    assert _evaluar(combate_listo, texto) is None


def _golpe_previo(combate_id: str, enemigo_id: str) -> dict[str, Any]:
    return {
        "tipo": "tool_result",
        "nombre_api": ATAQUE,
        "ok": True,
        "resultado": {"combate_id": combate_id, "atacante_id": PJ, "enemigo_id": enemigo_id},
    }


def test_continuacion_sin_verbo_exige_ataque_previo(combate_listo: SesionInteractiva) -> None:
    combate = combate_listo.combate.cargar_activo(CAMPAÑA)
    assert combate is not None
    golpe = _golpe_previo(combate.id, "enemigo:esqueleto")
    pocion = {"tipo": "tool_result", "nombre_api": "equipo_usar_consumible", "ok": True}

    assert isinstance(_evaluar(combate_listo, "otra vez", [golpe]), GuardaAtaque)
    assert _evaluar(combate_listo, "otra vez", [golpe, pocion]) is None


def test_objetivo_derrotado_o_nombrado_entre_varios(tmp_path: Path) -> None:
    caido = _enemigo("enemigo:rata", "Rata", hp=0)
    si, _, combate_id = _sesion(
        tmp_path,
        lambda _n, _p: _respuesta(content="-"),
        enemigos=[
            _enemigo("enemigo:gob_a", "Goblin A"),
            _enemigo("enemigo:gob_b", "Goblin B"),
            caido,
        ],
    )

    assert isinstance(_evaluar(si, "ataco al goblin"), ObjetivoAmbiguo)
    assert _evaluar(si, "ataco a la rata") is None
    for texto, esperado in (("ataco al goblin b", "gob_b"), ("ataco al goblin a", "gob_a")):
        guarda = _evaluar(si, texto)
        assert isinstance(guarda, GuardaAtaque), texto
        assert guarda.enemigo_id == f"enemigo:{esperado}"
    previo = [_golpe_previo(combate_id, "enemigo:gob_b")]
    guarda = _evaluar(si, "ataco al goblin", previo)
    assert isinstance(guarda, GuardaAtaque) and guarda.enemigo_id == "enemigo:gob_b"


def test_preposicion_a_no_elige_al_goblin_a(tmp_path: Path) -> None:
    si, _, _ = _sesion(
        tmp_path,
        lambda _n, _p: _respuesta(content="-"),
        enemigos=[_enemigo("enemigo:gob_a", "Goblin A"), _enemigo("enemigo:gob_b", "Goblin B")],
    )

    assert isinstance(_evaluar(si, "ataco a un goblin"), ObjetivoAmbiguo)


def test_turno_interrumpido_se_recupera_con_la_guarda(tmp_path: Path) -> None:
    def guion(n: int, peticion: dict[str, Any]) -> httpx.Response:
        if n == 1:
            return httpx.Response(500, json={})
        return _respuesta(content=TEATRO if n < 4 else NARRACION)

    si, _, _ = _sesion(tmp_path, guion)
    with pytest.raises(ErrorLLM):
        si.procesar("sigo atacando")
    assert _ataques(si) == []

    si.procesar("Miro a mi alrededor")

    assert len(_ataques(si)) == 1
    assert si.sesion is not None
    textos = [e["content"] for e in si.sesion.historial() if e.get("tipo") == "assistant"]
    assert textos[0] == NARRACION


def test_registrar_la_accion_de_turno_no_cuenta_como_ataque(tmp_path: Path) -> None:
    ids: list[str] = []

    def guion(n: int, peticion: dict[str, Any]) -> httpx.Response:
        if n == 1:
            args = {
                "campaña_id": CAMPAÑA,
                "combate_id": ids[0],
                "turno_participante_id": PJ,
                "tipo": "accion",
                "descripcion": "ataca",
            }
            return _respuesta(tool_calls=[_tool_call("r1", "combate_registrar_accion_turno", args)])
        return _respuesta(content=TEATRO if n < 4 else NARRACION)

    si, peticiones, combate_id = _sesion(tmp_path, guion)
    ids.append(combate_id)

    assert si.procesar("sigo atacando").startswith(NARRACION)
    registro = [m for m in peticiones[1]["messages"] if m["role"] == "tool"][-1]
    assert "error" not in json.loads(registro["content"])
    assert peticiones[2]["tool_choice"] == "required"
    assert len(_ataques(si)) == 1


# -- DM-18i: mecánica del fallback -------------------------------------------- #


def _equipar(si: SesionInteractiva, *ids: str) -> None:
    """Ficha como la del playtest: armas con id y nombre, sin categoría ni daño."""
    ficha = si.gestor.cargar_ficha(CAMPAÑA, PJ)
    inventario = [ObjetoInventario(id=i, nombre=i, cantidad=1, equipado=True) for i in ids]
    si.gestor.guardar_ficha(CAMPAÑA, ficha.model_copy(update={"inventario": inventario}))


@pytest.mark.parametrize(
    ("equipo", "arma_id", "modificador"),
    [(("espadon",), "espadon", 5), (("cota_de_malla",), None, 5)],
)
def test_fallback_ataca_con_modificador_entero(
    tmp_path: Path, equipo: tuple[str, ...], arma_id: str | None, modificador: int
) -> None:
    si, _, _ = _sesion(tmp_path, lambda n, _p: _respuesta(content=TEATRO if n < 3 else NARRACION))
    _equipar(si, *equipo)

    assert si.procesar("ataco").startswith(NARRACION)

    (ataque,) = _ataques(si)
    assert type(ataque["resultado"]["modificador_ataque"]) is int
    assert ataque["resultado"]["modificador_ataque"] == modificador
    assert ataque["resultado"].get("arma_id") == arma_id


def test_arma_nombrada_y_despues_la_del_ultimo_golpe(combate_listo: SesionInteractiva) -> None:
    _equipar(combate_listo, "espadon", "obj:espada_corta")
    combate = combate_listo.combate.cargar_activo(CAMPAÑA)
    assert combate is not None
    golpe = _golpe_previo(combate.id, "enemigo:esqueleto")
    golpe["resultado"]["arma_id"] = "obj:espada_corta"

    assert _evaluar(combate_listo, "ataco").arma_id == "espadon"
    assert _evaluar(combate_listo, "ataco", [golpe]).arma_id == "obj:espada_corta"
    assert _evaluar(combate_listo, "ataco con el espadón", [golpe]).arma_id == "espadon"
