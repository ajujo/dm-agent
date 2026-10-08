"""W9 — E2E de producto con el registro REAL (D-W9-04, D-W9-03, F-06, F-07).

A diferencia de `test_bucle_*_unit.py` (que usan `_HerramientaStub`), aquí se construye
el **stack productivo**: `SesionInteractiva` real, `AgenteDM` real, `TurnoDurable` real,
`RegistroHerramientas` real, `CoordinadorUnidad` real y filesystem `tmp_path`. Sólo el
endpoint/modelo LLM se simula con respuestas controladas (prompt §27/§28).

Cubre: read-only real con routing normativo (D-W9-03), mutante real migrada
(consecuencia), rechazo de tool sin planificador que **no** rompe el turno (D-W9-03), y
`/ficha` (comando cómodo) por el camino durable (F-06).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from dm_agent.esquemas import Campaña
from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.llm.cliente import RespuestaLLM, ToolCall
from dm_agent.nucleo.bucle import SesionInteractiva
from dm_agent.persistencia.sesion import _bytes_apertura
from tests._r1_05_harness import w6

CAMPAÑA = "campana_e2e"
SID = "sesion-e2e"
PJ = "pj:tyr"


class _SinRed(httpx.Client):
    def request(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover - inalcanzable
        raise AssertionError("el arranque no puede hacer red")


class _ClienteSecuencia:
    def __init__(self, respuestas: list[RespuestaLLM]) -> None:
        self.respuestas = list(respuestas)
        self.llamadas = 0

    def chat(self, messages: list[dict[str, Any]], **kwargs: Any) -> RespuestaLLM:
        self.llamadas += 1
        return self.respuestas.pop(0)


def _escribir_config(tmp_path: Path) -> Path:
    config = tmp_path / "config"
    config.mkdir(parents=True, exist_ok=True)
    (config / "modelos.json").write_text(
        json.dumps(
            {
                "version": 1,
                "endpoints": {
                    "l": {
                        "base_url": "http://127.0.0.1:1/v1",
                        "tipo": "openai-compatible",
                        "backend": "vllm",
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    (config / "perfiles.json").write_text(
        json.dumps(
            {
                "version": 1,
                "perfiles": {
                    "rapido": {
                        "endpoint": "l",
                        "modelo": "m",
                        "max_tokens": 64,
                        "temperatura": 0.7,
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    (config / "proyecto.json").write_text(
        json.dumps(
            {
                "nombre": "p",
                "perfil_por_defecto": "rapido",
                "rutas": {"storage": str(tmp_path)},
                "campaña_activa": CAMPAÑA,
            }
        ),
        encoding="utf-8",
    )
    return config


def _ficha() -> Ficha:
    return Ficha(
        id=PJ,
        nombre="Tyr",
        clase="Guerrero",
        nivel=3,
        raza="Humano",
        trasfondo="Soldado",
        atributos=Atributos(
            fuerza=16, destreza=12, constitucion=14, inteligencia=10, sabiduria=12, carisma=10
        ),
        hp_max=20,
        hp_actual=12,
        ca=16,
        bonificador_competencia=2,
        xp=0,
        condiciones=[],
        inventario=[],
        notas="",
    )


def _montar(tmp_path: Path, respuestas: list[RespuestaLLM]) -> tuple[SesionInteractiva, Any]:
    w6.montar_campaña(
        tmp_path,
        campaña_id=CAMPAÑA,
        sesion_id=SID,
        cabecera=_bytes_apertura(CAMPAÑA, w6.TIMESTAMP),
    )
    gestor = GestorEstado(tmp_path)
    gestor.guardar_ficha(CAMPAÑA, _ficha())
    gestor.escribir_meta_por_texto(
        CAMPAÑA, texto_meta_persistido(Campaña(id=CAMPAÑA, nombre=CAMPAÑA))
    )
    si = SesionInteractiva(
        config_dir=_escribir_config(tmp_path),
        http_client=_SinRed(),
        storage_dir=tmp_path,
        campaña=CAMPAÑA,
    )
    fake = _ClienteSecuencia(respuestas)
    si.cliente = fake
    si.resumidor.cliente = fake
    si.cierre.cliente = fake
    si.continuar_ultima()
    assert si.agente is not None
    si.agente.cliente = fake
    assert si._turno_durable() is not None and si._turno_durable().disponible()
    return si, fake


def _tool_call(nombre_api: str, **args: Any) -> ToolCall:
    return ToolCall(
        id=f"call_{nombre_api}", nombre_api=nombre_api, argumentos=args, argumentos_json="{}"
    )


def test_e2e_readonly_real_no_deja_pending(tmp_path: Path) -> None:
    """D-W9-03/§29: una tool read-only REAL pasa FASE 0, tiene routing normativo,
    produce result, continúa la conversación, assistant final y COMMIT."""
    tc = _tool_call("ficha_leer", campaña_id=CAMPAÑA, personaje_id=PJ)
    si, cliente = _montar(
        tmp_path,
        [RespuestaLLM(content=None, tool_calls=[tc]), RespuestaLLM(content="Tyr está herido.")],
    )
    salida = si.procesar("¿cómo está Tyr?")
    assert salida == "Tyr está herido."
    assert cliente.llamadas == 2
    assert not w6.ruta_pending(tmp_path, CAMPAÑA).exists()
    s = w6.ruta_s(tmp_path, SID).read_bytes()
    assert s.count(b'"tool_call"') == 1
    assert s.count(b'"tool_result"') == 1
    # Un turno conversacional confirmado y fronteras medidas: `S` y `N` confirmadas
    # coinciden exactamente con el disco (F-14/§48). Una tool read-only no toca `N`.
    m = GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA)
    assert m.turno == 1
    assert m.sesion_bytes_confirmados == len(s)
    assert m.narrativa_bytes_confirmados == len(w6.ruta_n(tmp_path, CAMPAÑA).read_bytes())


def test_e2e_mutante_sin_planificador_rechazo_no_rompe_turno(tmp_path: Path) -> None:
    """D-W9-03/§33/§61: una `tool_call` no admitida (nombre desconocido) se rechaza en la
    admisión (rechazo de la respuesta completa) **sin** publicar batch ni mutar, y el
    turno continúa hasta el assistant final. Ni `S.tool_call` ni pending quedan colgados.

    Con D-W9-03 cerrado toda `PUBLIC` mutante tiene planner; el caso «sin planner» sólo
    es alcanzable por una tool no registrada, que `FASE 0` rechaza igual (admisión).
    """
    tc = _tool_call("herramienta_fantasma", campaña_id=CAMPAÑA, personaje_id=PJ, cantidad=3)
    si, cliente = _montar(
        tmp_path,
        [RespuestaLLM(content=None, tool_calls=[tc]), RespuestaLLM(content="No puedo hacer eso.")],
    )
    salida = si.procesar("haz daño")
    assert salida == "No puedo hacer eso."
    assert cliente.llamadas == 2
    assert not w6.ruta_pending(tmp_path, CAMPAÑA).exists()
    s = w6.ruta_s(tmp_path, SID).read_bytes()
    assert b'"tool_call"' not in s
    # Ninguna mutación: HP intacto.
    ficha = GestorEstado(tmp_path).cargar_ficha(CAMPAÑA, PJ)
    assert ficha.hp_actual == 12


def test_e2e_mutante_migrada_aplica_una_vez(tmp_path: Path) -> None:
    """D-W9-03/§30: una mutante REAL migrada (consecuencia) sella el plan durable ANTES
    del writer, aplica una vez, un result, un commit."""
    # Personaje caído ⇒ consecuencia_resolver_caida muta N (entrada narrativa).
    GestorEstado(tmp_path) if False else None
    w6.montar_campaña(
        tmp_path,
        campaña_id=CAMPAÑA,
        sesion_id=SID,
        cabecera=_bytes_apertura(CAMPAÑA, w6.TIMESTAMP),
    )
    gestor = GestorEstado(tmp_path)
    ficha = _ficha()
    ficha.hp_actual = 0
    gestor.guardar_ficha(CAMPAÑA, ficha)
    gestor.escribir_meta_por_texto(
        CAMPAÑA, texto_meta_persistido(Campaña(id=CAMPAÑA, nombre=CAMPAÑA))
    )
    si = SesionInteractiva(
        config_dir=_escribir_config(tmp_path),
        http_client=_SinRed(),
        storage_dir=tmp_path,
        campaña=CAMPAÑA,
    )
    fake = _ClienteSecuencia(
        [
            RespuestaLLM(
                content=None,
                tool_calls=[
                    _tool_call(
                        "consecuencia_resolver_caida",
                        campaña_id=CAMPAÑA,
                        personaje_id=PJ,
                        tipo_preferido="captura",
                    )
                ],
            ),
            RespuestaLLM(content="La caída tiene consecuencias."),
        ]
    )
    si.cliente = fake
    si.continuar_ultima()
    assert si.agente is not None
    si.agente.cliente = fake
    salida = si.procesar("caigo")
    assert salida == "La caída tiene consecuencias."
    s = w6.ruta_s(tmp_path, SID).read_bytes()
    assert s.count(b'"tool_call"') == 1
    assert s.count(b'"tool_result"') == 1
    n = w6.ruta_n(tmp_path, CAMPAÑA).read_bytes()
    assert n.count(b"consecuencia") == 1
    assert GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA).turno == 1
    assert not w6.ruta_pending(tmp_path, CAMPAÑA).exists()


def test_e2e_comando_ficha_durable_sin_writer_legacy(tmp_path: Path) -> None:
    """F-06: `/ficha` con `M` v2 abre una unidad `TOOL` durable (no el writer legacy de
    `Sesion.registrar_tool_call`)."""
    si, cliente = _montar(tmp_path, [])
    salida = si.comando_ficha()
    assert "ficha_leer" in salida
    assert cliente.llamadas == 0
    # El comando abre/commitea una unidad TOOL; no queda pending y S tiene su tool_call.
    assert not w6.ruta_pending(tmp_path, CAMPAÑA).exists()
    s = w6.ruta_s(tmp_path, SID).read_bytes()
    assert s.count(b'"tool_call"') == 1
    assert s.count(b'"tool_result"') == 1


def test_e2e_commit_usa_seam_internal(tmp_path: Path) -> None:
    """F-07/§36: el COMMIT productivo usa `dispatch_interno('turno.confirmar')`
    exactamente una vez y **no** `dispatch_api` para esa tool."""
    si, _ = _montar(tmp_path, [RespuestaLLM(content="fin")])
    assert si.agente is not None
    registro = si.agente.registro
    llamadas_interno: list[str] = []
    llamadas_api: list[str] = []
    original_interno = registro.dispatch_interno

    def _interno(nombre: str, ctx: Any, **args: Any) -> Any:
        llamadas_interno.append(nombre)
        return original_interno(nombre, ctx, **args)

    original_api = registro.dispatch_api

    def _api(nombre: str, ctx: Any, **args: Any) -> Any:
        llamadas_api.append(nombre)
        return original_api(nombre, ctx, **args)

    registro.dispatch_interno = _interno  # type: ignore[method-assign]
    registro.dispatch_api = _api  # type: ignore[method-assign]
    si.procesar("hola")
    assert llamadas_interno.count("turno.confirmar") == 1
    assert "turno_confirmar" not in llamadas_api
    # `turno.confirmar` sigue fuera de los schemas externos.
    nombres = [e["function"]["name"] for e in registro.esquemas_disponibles(None)]
    assert "turno_confirmar" not in nombres


def test_e2e_control_nueva_durable(tmp_path: Path) -> None:
    """D-W9-02/§24: `/nueva` real abre `CONTROL_NUEVA` durable (CREATE + COMMIT)."""
    si, _ = _montar(tmp_path, [])
    antiguo = GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA).sesion_id
    salida = si.nueva_sesion()
    assert salida.startswith("Sesión nueva:")
    nuevo = GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA).sesion_id
    assert nuevo and nuevo != antiguo
    assert not w6.ruta_pending(tmp_path, CAMPAÑA).exists()
    # La sesión objetivo existe físicamente.
    assert (tmp_path / "sesiones" / f"{nuevo}.jsonl").is_file()


def test_e2e_control_cierre_durable(tmp_path: Path) -> None:
    """D-W9-02/§25: `/cerrar` real abre `CONTROL_CIERRE` durable (2 entradas N)."""
    si, _ = _montar(
        tmp_path,
        [
            RespuestaLLM(content="El DM responde."),
            RespuestaLLM(
                content="# Resumen\n\nHubo una escena.\n\n# Preparación de próxima sesión\n\nSeguir."
            ),
        ],
    )
    si.procesar("hola")
    n_antes = w6.ruta_n(tmp_path, CAMPAÑA).read_bytes().count(b"\n")
    salida = si.cerrar_sesion()
    assert "[cierre de sesión]" in salida
    assert not w6.ruta_pending(tmp_path, CAMPAÑA).exists()
    n_despues = w6.ruta_n(tmp_path, CAMPAÑA).read_bytes().count(b"\n")
    assert n_despues - n_antes == 2


def test_e2e_recovery_normal_sin_assistant_continua(tmp_path: Path) -> None:
    """F-10/§45/§50: un `NORMAL` interrumpido con `S.user` APPLIED y sin `S.assistant`
    se **continúa** (nueva inferencia, no replay del batch) y se commitea; el turno
    nuevo se abre después."""
    from dm_agent.estado.coordinador import CoordinadorUnidad, EjecutorReplayReal, Llamador

    si, cliente = _montar(
        tmp_path,
        [RespuestaLLM(content="DM recuperado"), RespuestaLLM(content="DM nuevo")],
    )
    co = CoordinadorUnidad(tmp_path, CAMPAÑA, ejecutor_replay=EjecutorReplayReal(tmp_path, CAMPAÑA))
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=SID,
        sesion_objetivo_id=SID,
        llamador=Llamador.EXTERNO,
    )
    co.producir_efecto(
        co.preparar_s_user("hola interrumpido", timestamp=w6.TIMESTAMP, session_id=SID)
    )
    assert w6.ruta_pending(tmp_path, CAMPAÑA).exists()

    salida = si.procesar("nuevo")
    assert salida == "DM nuevo"
    assert cliente.llamadas == 2
    assert not w6.ruta_pending(tmp_path, CAMPAÑA).exists()
    s = w6.ruta_s(tmp_path, SID).read_bytes()
    assert b"DM recuperado" in s
    assert b"DM nuevo" in s
    assert GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA).turno == 2


def test_s1_agente_legacy_no_es_camino_con_m_v2(tmp_path: Path) -> None:
    """S1/D-W9-01: con `M` v2, `procesar` **no** alcanza `AgenteDM.responder`."""
    si, _ = _montar(tmp_path, [RespuestaLLM(content="ok")])
    assert si.agente is not None

    def _prohibido(entrada: str) -> str:
        raise AssertionError("AgenteDM.responder no es el camino productivo con M v2")

    si.agente.responder = _prohibido  # type: ignore[method-assign]
    assert si.procesar("hola") == "ok"


def test_s7_bucle_no_usa_writers_legacy_con_m_v2(tmp_path: Path) -> None:
    """S7/F-06: `/ficha` y `/tool` con `M` v2 no llaman a los writers legacy de `Sesion`."""
    from dm_agent.persistencia.sesion import Sesion

    si, _ = _montar(tmp_path, [])

    def _prohibido(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("writer legacy de Sesion alcanzado con M v2 (bypass W9)")

    original_call = Sesion.registrar_tool_call
    original_result = Sesion.registrar_tool_result
    Sesion.registrar_tool_call = _prohibido  # type: ignore[method-assign]
    Sesion.registrar_tool_result = _prohibido  # type: ignore[method-assign]
    try:
        assert "ficha_leer" in si.comando_ficha()
        assert "ficha_leer" in si.ejecutar_tool_manual(
            f'ficha_leer {{"campaña_id": "{CAMPAÑA}", "personaje_id": "{PJ}"}}'
        )
    finally:
        Sesion.registrar_tool_call = original_call  # type: ignore[method-assign]
        Sesion.registrar_tool_result = original_result  # type: ignore[method-assign]


def test_s13_recovery_de_batch_conocido_no_llama_llm(tmp_path: Path) -> None:
    """S13/§50: un batch durable completo se recupera sin volver a llamar al LLM."""
    from dm_agent.estado.planificacion import (
        ContextoPlanificacion,
        LlamadaLLM,
        construir_llm_tool_batch,
    )
    from dm_agent.herramientas.planificadores import crear_registro_planificadores
    from tests._r1_05_harness import w6

    si, cliente = _montar(tmp_path, [])
    assert si.agente is not None
    co = si._turno_durable()._coordinador()
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=SID,
        sesion_objetivo_id=SID,
        llamador=__import__("dm_agent.estado.coordinador", fromlist=["Llamador"]).Llamador.EXTERNO,
    )
    co.producir_efecto(co.preparar_s_user("hola", timestamp=w6.TIMESTAMP, session_id=SID))
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity="iter-0",
        llamadas=[
            LlamadaLLM(
                "consecuencia.resolver_caida",
                {"campaña_id": CAMPAÑA, "personaje_id": PJ, "tipo_preferido": "captura"},
                "c0",
            )
        ],
    )
    co.publicar_tool_batch(batch)
    reg = crear_registro_planificadores(GestorEstado(tmp_path))
    inv = batch.invocaciones[0]
    ctx_plan = ContextoPlanificacion(CAMPAÑA, co.leer_unidad().turno_tx_id, SID, timestamp="t")
    co.contexto.publicar_invocacion_planificada(inv, reg.planificar(ctx_plan, inv))
    co.ejecutar_invocacion(inv)
    # Batch ya materializado; el recovery no debe llamar al modelo.
    co.reanudar_invocaciones(reg)
    co.reanudar_invocaciones(reg)
    assert cliente.llamadas == 0
    s = w6.ruta_s(tmp_path, SID).read_bytes()
    assert s.count(b'"tool_call"') == 1
    assert s.count(b'"tool_result"') == 1


# --------------------------------------------------------------------------- #
# W9-FINAL-C1 — COMMIT EVENT COVERAGE ENTRE UNIDADES ENCADENADAS
# --------------------------------------------------------------------------- #


def _dano(cantidad: int) -> ToolCall:
    return _tool_call("hp_xp_aplicar_dano", campaña_id=CAMPAÑA, personaje_id=PJ, cantidad=cantidad)


def _mutante_resp(cantidad: int) -> RespuestaLLM:
    return RespuestaLLM(content=None, tool_calls=[_dano(cantidad)])


def test_e2e_domain_then_simple_two_commits(tmp_path: Path) -> None:
    """W9-FINAL-C1: una transición de dominio (evento en `E`) seguida de un turno simple
    commitea DOS veces; el evento histórico NO se vuelve a reclamar por la segunda U."""
    si, cliente = _montar(
        tmp_path,
        [
            _mutante_resp(5),
            RespuestaLLM(content="u1"),
            RespuestaLLM(content="u2"),
        ],
    )
    assert si.procesar("daño") == "u1"
    assert si.procesar("sigo") == "u2"
    assert cliente.llamadas == 3
    m = GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA)
    assert m.turno == 2
    assert not w6.ruta_pending(tmp_path, CAMPAÑA).exists()
    e = w6.ruta_e(tmp_path, CAMPAÑA).read_bytes()
    assert e.count(b'"turno_confirmado"') == 2
    assert e.count("daño_aplicado".encode()) == 1
    assert GestorEstado(tmp_path).cargar_ficha(CAMPAÑA, PJ).hp_actual == 7


def test_e2e_domain_then_domain_two_commits(tmp_path: Path) -> None:
    """W9-FINAL-C1: dominio → dominio; cada U reclama SÓLO su cola nueva entre el ancla
    del predecesor y su `C`; ambas commitean."""
    si, _cliente = _montar(
        tmp_path,
        [
            _mutante_resp(5),
            RespuestaLLM(content="u1"),
            _mutante_resp(3),
            RespuestaLLM(content="u2"),
        ],
    )
    assert si.procesar("daño 5") == "u1"
    assert si.procesar("daño 3") == "u2"
    m = GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA)
    assert m.turno == 2
    assert not w6.ruta_pending(tmp_path, CAMPAÑA).exists()
    e = w6.ruta_e(tmp_path, CAMPAÑA).read_bytes()
    assert e.count(b'"turno_confirmado"') == 2
    assert e.count("daño_aplicado".encode()) == 2
    assert GestorEstado(tmp_path).cargar_ficha(CAMPAÑA, PJ).hp_actual == 4


def test_e2e_three_unit_chain(tmp_path: Path) -> None:
    """Cadena de 3 unidades (dominio → simple → dominio): cada commit usa sólo su cola."""
    si, _cliente = _montar(
        tmp_path,
        [
            _mutante_resp(2),
            RespuestaLLM(content="u1"),
            RespuestaLLM(content="u2"),
            _mutante_resp(1),
            RespuestaLLM(content="u3"),
        ],
    )
    assert si.procesar("a") == "u1"
    assert si.procesar("b") == "u2"
    assert si.procesar("c") == "u3"
    m = GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA)
    assert m.turno == 3
    assert not w6.ruta_pending(tmp_path, CAMPAÑA).exists()
    e = w6.ruta_e(tmp_path, CAMPAÑA).read_bytes()
    assert e.count(b'"turno_confirmado"') == 3
    assert e.count("daño_aplicado".encode()) == 2


def test_e2e_rogue_event_no_mata_repl_y_bloquea(tmp_path: Path) -> None:
    """W9-FINAL-C1 + M1: un evento rogue tras el commit real bloquea el COMMIT de la
    siguiente U, pero el REPL NO muere (mensaje recuperable), el pending queda vivo y
    no se escribe nada nuevo."""
    from dm_agent.esquemas.evento import Evento

    si, _cliente = _montar(
        tmp_path,
        [_mutante_resp(5), RespuestaLLM(content="u1"), RespuestaLLM(content="u2")],
    )
    assert si.procesar("daño") == "u1"
    e_ruta = w6.ruta_e(tmp_path, CAMPAÑA)
    antes = e_ruta.read_bytes()
    with e_ruta.open("ab") as f:
        f.write(
            Evento(id="rogue-e2e", tipo="daño_aplicado", tool="x", datos={})
            .model_dump_json()
            .encode()
            + b"\n"
        )
    con_rogue = e_ruta.read_bytes()
    salida = si.procesar("sigo")  # NO debe lanzar
    assert "error de unidad recuperable" in salida
    assert e_ruta.read_bytes() == con_rogue  # cero escrituras de commit
    assert w6.ruta_pending(tmp_path, CAMPAÑA).exists()
    assert GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA).turno == 1
    assert antes.count(b'"turno_confirmado"') == 1


def test_e2e_recovery_domain_pending_then_next_unit(tmp_path: Path) -> None:
    """W9-FINAL-C1/§31: crash ENTRE la transición de dominio y el COMMIT; la unidad
    pendiente se recupera (commit) y la SIGUIENTE commitea sobre el ancla real."""
    from dm_agent.estado.coordinador import Llamador
    from dm_agent.estado.planificacion import (
        ContextoPlanificacion,
        LlamadaLLM,
        construir_llm_tool_batch,
    )
    from dm_agent.herramientas.planificadores import crear_registro_planificadores

    si, _cliente = _montar(
        tmp_path, [RespuestaLLM(content="recuperado"), RespuestaLLM(content="u2")]
    )
    assert si.agente is not None
    turno = si._turno_durable()
    assert turno is not None
    co = turno._coordinador()
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=SID,
        sesion_objetivo_id=SID,
        llamador=Llamador.EXTERNO,
    )
    co.producir_efecto(co.preparar_s_user("caigo", timestamp=w6.TIMESTAMP, session_id=SID))
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity="iter-0",
        llamadas=[
            LlamadaLLM(
                "hp_xp.aplicar_daño",
                {"campaña_id": CAMPAÑA, "personaje_id": PJ, "cantidad": 5},
                "c0",
            )
        ],
    )
    co.publicar_tool_batch(batch)
    reg = crear_registro_planificadores(GestorEstado(tmp_path))
    inv = batch.invocaciones[0]
    ctx_plan = ContextoPlanificacion(CAMPAÑA, co.leer_unidad().turno_tx_id, SID, timestamp="t")
    assert co.contexto is not None
    co.contexto.publicar_invocacion_planificada(inv, reg.planificar(ctx_plan, inv))
    co.ejecutar_invocacion(inv)
    # Crash antes del COMMIT (fase PRODUCENDO, sin `S.assistant`): la U queda viva y la
    # siguiente entrada continúa el bucle lógico (nueva inferencia) antes de commitear.
    assert w6.ruta_pending(tmp_path, CAMPAÑA).exists()
    e_antes = w6.ruta_e(tmp_path, CAMPAÑA).read_bytes()
    assert e_antes.count("daño_aplicado".encode()) == 1

    # El siguiente `procesar` recupera y commitea U1, y luego ejecuta U2.
    assert si.procesar("sigo") == "u2"
    assert not w6.ruta_pending(tmp_path, CAMPAÑA).exists()
    m = GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA)
    assert m.turno == 2
    e = w6.ruta_e(tmp_path, CAMPAÑA).read_bytes()
    assert e.count("daño_aplicado".encode()) == 1
    assert e.count(b'"turno_confirmado"') == 2
    assert GestorEstado(tmp_path).cargar_ficha(CAMPAÑA, PJ).hp_actual == 7


# -- R3 W8 F3: recovery R0-03 EN VIVO en el COMMIT repara la proyección Markdown -- #


def test_f3_live_commit_recovery_repara_proyeccion_md(tmp_path: Path) -> None:
    """F3: una recuperación R0-03 **en vivo** (sin reinicio) deja el `.md` current.

    `hp_xp.aplicar_daño` escribe el estado autoritativo y falla el append del evento;
    `AgenteDM` lo captura (sesión viva) y el COMMIT siguiente —por `_commit` →
    `reparar_r0_03`— recupera la transición y regenera la proyección derivada desde la
    `Ficha` fresca antes de continuar. No se llama a ningún owner de proyección.
    """
    from dm_agent.personaje.markdown import (
        detectar_ficha_md_divergente,
        regenerar_ficha_md,
        render_ficha_markdown,
        ruta_ficha_md,
    )

    tc = _tool_call("hp_xp_aplicar_dano", campaña_id=CAMPAÑA, personaje_id=PJ, cantidad=5)
    si, _cliente = _montar(
        tmp_path,
        [
            RespuestaLLM(content=None, tool_calls=[tc]),
            RespuestaLLM(content="Tyr recibe el golpe."),
        ],
    )
    ruta = ruta_ficha_md(CAMPAÑA, PJ, raiz_storage=tmp_path)
    regenerar_ficha_md(CAMPAÑA, PJ, raiz_storage=tmp_path)
    assert "**HP**: 12 / 20" in ruta.read_text(encoding="utf-8")

    # Fallo de append EN VIVO en la transición R0-03 de la tool (`daño_aplicado`).
    transiciones = si.transiciones
    original = transiciones._append_evento
    fallo = {"si": True}

    def revienta(campaña_id: str, evento: Any) -> None:
        if fallo["si"] and getattr(evento, "tipo", None) == "daño_aplicado":
            fallo["si"] = False
            raise OSError("disco lleno")
        return original(campaña_id, evento)

    transiciones._append_evento = revienta  # type: ignore[method-assign]
    try:
        salida = si.procesar("golpea a Tyr")
    finally:
        transiciones._append_evento = original  # type: ignore[method-assign]

    assert salida == "Tyr recibe el golpe."
    # El COMMIT en vivo recuperó la transición y regeneró el `.md` desde la `Ficha`.
    assert not w6.ruta_pending(tmp_path, CAMPAÑA).exists()
    ficha = GestorEstado(tmp_path).cargar_ficha(CAMPAÑA, PJ)
    assert ficha.hp_actual == 7
    assert ruta.read_text(encoding="utf-8") == render_ficha_markdown(ficha)
    assert detectar_ficha_md_divergente(CAMPAÑA, PJ, raiz_storage=tmp_path) is False
    assert "**HP**: 7 / 20" in ruta.read_text(encoding="utf-8")


def test_f3_live_commit_segunda_operacion_y_eventos(tmp_path: Path) -> None:
    """Tras F3, una segunda operación normal sigue sin eventos duplicados ni pending."""
    from dm_agent.personaje.markdown import (
        detectar_ficha_md_divergente,
        regenerar_ficha_md,
        render_ficha_markdown,
        ruta_ficha_md,
    )

    si, _cliente = _montar(
        tmp_path, [_mutante_resp(5), RespuestaLLM(content="uno"), RespuestaLLM(content="dos")]
    )
    ruta = ruta_ficha_md(CAMPAÑA, PJ, raiz_storage=tmp_path)
    regenerar_ficha_md(CAMPAÑA, PJ, raiz_storage=tmp_path)
    transiciones = si.transiciones
    original = transiciones._append_evento
    fallo = {"si": True}

    def revienta(campaña_id: str, evento: Any) -> None:
        if fallo["si"] and getattr(evento, "tipo", None) == "daño_aplicado":
            fallo["si"] = False
            raise OSError("disco lleno")
        return original(campaña_id, evento)

    transiciones._append_evento = revienta  # type: ignore[method-assign]
    try:
        assert si.procesar("golpea") == "uno"
    finally:
        transiciones._append_evento = original  # type: ignore[method-assign]

    assert w6.ruta_e(tmp_path, CAMPAÑA).read_bytes().count("daño_aplicado".encode()) == 1
    assert si.procesar("sigo") == "dos"
    e = w6.ruta_e(tmp_path, CAMPAÑA).read_bytes()
    assert e.count("daño_aplicado".encode()) == 1  # 0 eventos extra por la proyección
    assert e.count(b'"turno_confirmado"') == 2
    assert not w6.ruta_pending(tmp_path, CAMPAÑA).exists()
    ficha = GestorEstado(tmp_path).cargar_ficha(CAMPAÑA, PJ)
    assert ficha.hp_actual == 7
    assert ruta.read_text(encoding="utf-8") == render_ficha_markdown(ficha)
    assert detectar_ficha_md_divergente(CAMPAÑA, PJ, raiz_storage=tmp_path) is False


def test_f3_pending_ilegible_no_proyecta(tmp_path: Path) -> None:
    """Sensibilidad O: con una transición pendiente ilegible, R0-03 falla ANTES del paso 8.

    No se proyecta desde un estado sin reconciliar: el `.md` manipulado no se regenera
    si `reparar_r0_03` no puede completar la autoridad.
    """
    from dm_agent.estado.eventos import RegistroEventosEstado
    from dm_agent.estado.transicion import (
        GestorTransiciones,
        TransicionPendienteNoResolvible,
    )
    from dm_agent.personaje.markdown import regenerar_ficha_md, ruta_ficha_md

    si, _cliente = _montar(tmp_path, [RespuestaLLM(content="ok")])
    ruta = ruta_ficha_md(CAMPAÑA, PJ, raiz_storage=tmp_path)
    regenerar_ficha_md(CAMPAÑA, PJ, raiz_storage=tmp_path)
    ruta.write_text("manipulado\n", encoding="utf-8")
    ruta_p = GestorTransiciones(
        GestorEstado(tmp_path), RegistroEventosEstado(tmp_path)
    ).ruta_pendiente(CAMPAÑA)
    ruta_p.write_text("{no es un pendiente}", encoding="utf-8")

    with pytest.raises(TransicionPendienteNoResolvible):
        si.procesar("algo")
    assert ruta.read_text(encoding="utf-8") == "manipulado\n"
