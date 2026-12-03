"""Test E2E completo del vertical slice R4.5 (`la_cripta_del_vigia.json`, `DM-17`)."""

from __future__ import annotations

import functools
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx

from dm_agent import cli
from dm_agent.cli import _crear_parser, iniciar_sesion_aventura
from dm_agent.esquemas.aventura import AventuraEstado
from dm_agent.nucleo.bucle import SesionInteractiva
from dm_agent.reglas.progresion import puede_subir_nivel


class _StreamBytes(httpx.SyncByteStream):
    def __init__(self, paquetes: list[bytes]) -> None:
        self._paquetes = paquetes

    def __iter__(self) -> Iterator[bytes]:
        yield from self._paquetes


def _sse_texto(chunks: list[str], *, modelo: str = "modelo-prueba") -> httpx.Response:
    lineas = [
        f'data: {{"model":"{modelo}","choices":[{{"delta":{{"role":"assistant"}},"finish_reason":null}}]}}\n'
    ]
    for trozo in chunks:
        payload = json.dumps({"model": modelo, "choices": [{"delta": {"content": trozo}}]})
        lineas.append(f"data: {payload}\n")
    lineas.append(
        f'data: {{"model":"{modelo}","choices":[{{"delta":{{}},"finish_reason":"stop"}}]}}\n\n'
    )
    lineas.append("data: [DONE]\n")
    return httpx.Response(
        200,
        headers={"content-type": "text/event-stream"},
        stream=_StreamBytes([linea.encode("utf-8") for linea in lineas]),
    )


def _sse_tool_calls(
    llamadas: list[tuple[str, dict[str, Any]]], *, modelo: str = "modelo-prueba"
) -> httpx.Response:
    lineas = [
        f'data: {{"model":"{modelo}","choices":[{{"delta":{{"role":"assistant"}},"finish_reason":null}}]}}\n'
    ]
    for idx, (nombre_api, args) in enumerate(llamadas):
        args_json = json.dumps(args, ensure_ascii=False)
        mitad = max(1, len(args_json) // 2)
        p1 = {
            "model": modelo,
            "choices": [
                {
                    "delta": {
                        "tool_calls": [
                            {
                                "index": idx,
                                "id": f"call_{idx}_{nombre_api}",
                                "type": "function",
                                "function": {"name": nombre_api, "arguments": args_json[:mitad]},
                            }
                        ]
                    }
                }
            ],
        }
        p2 = {
            "model": modelo,
            "choices": [
                {
                    "delta": {
                        "tool_calls": [
                            {
                                "index": idx,
                                "function": {"arguments": args_json[mitad:]},
                            }
                        ]
                    }
                }
            ],
        }
        lineas.append(f"data: {json.dumps(p1)}\n")
        lineas.append(f"data: {json.dumps(p2)}\n")
    lineas.append(
        f'data: {{"model":"{modelo}","choices":[{{"delta":{{}},"finish_reason":"tool_calls"}}]}}\n\n'
    )
    lineas.append("data: [DONE]\n")
    return httpx.Response(
        200,
        headers={"content-type": "text/event-stream"},
        stream=_StreamBytes([linea.encode("utf-8") for linea in lineas]),
    )


def _escribir_config(tmp_path: Path) -> Path:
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
                        "max_tokens": 256,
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
                "nombre": "e2e-r45",
                "perfil_por_defecto": "rapido",
                "rutas": {"storage": str(tmp_path / "storage")},
            }
        ),
        encoding="utf-8",
    )
    return cfg


def test_cli_parser_aventura_y_error_limpio(capsys: Any) -> None:
    parser = _crear_parser()
    args = parser.parse_args(["--aventura", "la_cripta_del_vigia", "--stream"])
    assert args.aventura == "la_cripta_del_vigia"
    assert args.stream is True

    code = cli.main(["--aventura", "aventura_inexistente_r45"])
    assert code == 2
    out = capsys.readouterr().out
    assert "No se pudo iniciar dm-agent" in out
    assert "Traceback" not in out


def test_vertical_slice_e2e_cripta_del_vigia_con_checkpoint_y_streaming(tmp_path: Path) -> None:
    cfg = _escribir_config(tmp_path)
    storage = tmp_path / "storage"
    campana = "campana_r45"
    pj = "pj_heroe"
    combate_id_ref: dict[str, str] = {}
    llm_calls: list[str] = []

    def _ultimo_user(messages: list[dict[str, Any]]) -> str:
        for msg in reversed(messages):
            if msg.get("role") == "user":
                return str(msg.get("content", ""))
        return ""

    def _ya_ejecuto_tool(messages: list[dict[str, Any]]) -> bool:
        for msg in reversed(messages):
            role = msg.get("role")
            if role == "user":
                return False
            if role == "tool":
                return True
        return False

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["stream"] is True
        messages = body["messages"]
        prompt_user = _ultimo_user(messages).lower()
        llm_calls.append(prompt_user)
        tiene_tool_result = _ya_ejecuto_tool(messages)

        if "losa suelta" in prompt_user:
            if not tiene_tool_result:
                return _sse_tool_calls(
                    [
                        (
                            "inventario_anadir",
                            {
                                "campaña_id": campana,
                                "personaje_id": pj,
                                "objeto": {
                                    "id": "obj:llave_bronce",
                                    "nombre": "Llave de bronce",
                                    "cantidad": 1,
                                    "categoria": "utilidad",
                                },
                                "motivo": "hallada bajo la losa del atrio",
                            },
                        )
                    ]
                )
            return _sse_texto(["Encuentras ", "la llave de bronce."])

        if "cruzo la puerta" in prompt_user:
            if not tiene_tool_result:
                return _sse_tool_calls(
                    [
                        (
                            "escena_transicionar",
                            {
                                "campaña_id": campana,
                                "personaje_id": pj,
                                "destino": "sala_del_osario",
                                "ruta": "puerta_cripta",
                            },
                        )
                    ]
                )
            return _sse_texto(["Abres la puerta ", "y entras en el osario."])

        if "enfrento al guardián" in prompt_user:
            if not tiene_tool_result:
                return _sse_tool_calls(
                    [
                        (
                            "combate_iniciar",
                            {
                                "campaña_id": campana,
                                "personaje_id": pj,
                                "descripcion_escena": "Sala del osario",
                                "enemigos": [
                                    {
                                        "id": "enemigo:esqueleto_guardian",
                                        "nombre": "Esqueleto guardián",
                                        "hp_max": 13,
                                        "hp_actual": 13,
                                        "ca": 13,
                                        "distancia": "cuerpo_a_cuerpo",
                                    }
                                ],
                            },
                        )
                    ]
                )
            return _sse_texto(["El esqueleto guardián ", "alza su hoja oxidada."])

        if "golpeo al guardián" in prompt_user:
            if not tiene_tool_result:
                return _sse_tool_calls(
                    [
                        (
                            "combate_atacar_enemigo",
                            {
                                "campaña_id": campana,
                                "combate_id": combate_id_ref["id"],
                                "atacante_id": pj,
                                "enemigo_id": "enemigo:esqueleto_guardian",
                                "arma_id": "espadon",
                                "semilla": 100,
                                "motivo": "primer tajo con espadón",
                            },
                        )
                    ]
                )
            return _sse_texto(["Tu espadón ", "golpea al guardián."])

        if "remato al guardián" in prompt_user:
            if not tiene_tool_result:
                return _sse_tool_calls(
                    [
                        (
                            "combate_dano_enemigo",
                            {
                                "campaña_id": campana,
                                "combate_id": combate_id_ref["id"],
                                "enemigo_id": "enemigo:esqueleto_guardian",
                                "cantidad": 13,
                                "motivo": "golpe final",
                            },
                        )
                    ]
                )
            return _sse_texto(["El guardián ", "se desmorona en polvo."])

        if "cámara del relicario" in prompt_user:
            if not tiene_tool_result:
                return _sse_tool_calls(
                    [
                        (
                            "escena_transicionar",
                            {
                                "campaña_id": campana,
                                "personaje_id": pj,
                                "destino": "camara_del_relicario",
                                "ruta": "paso_relicario",
                            },
                        )
                    ]
                )
            return _sse_texto(["Accedes a la ", "cámara del relicario."])

        if "descanso largo" in prompt_user:
            if not tiene_tool_result:
                return _sse_tool_calls(
                    [
                        (
                            "hp_xp_aplicar_descanso",
                            {
                                "campaña_id": campana,
                                "personaje_id": pj,
                                "tipo": "largo",
                                "motivo": "descanso junto al brasero",
                            },
                        )
                    ]
                )
            return _sse_texto(["Recuperas fuerzas ", "junto al brasero."])

        if "cierro la cripta" in prompt_user:
            if not tiene_tool_result:
                return _sse_tool_calls(
                    [
                        (
                            "hp_xp_otorgar_xp",
                            {
                                "campaña_id": campana,
                                "personaje_id": pj,
                                "cantidad": 150,
                                "motivo": "fin:cripta_cerrada",
                            },
                        )
                    ]
                )
            return _sse_texto(["La cripta queda sellada ", "con éxito."])

        return _sse_texto(["Continúa."])

    # 1. Arranque directo con --aventura (sin /tool ni confirmaciones)
    client_1 = httpx.Client(transport=httpx.MockTransport(handler))
    ctx, banner = iniciar_sesion_aventura(
        "la_cripta_del_vigia",
        config_dir=cfg,
        storage_dir=storage,
        http_client=client_1,
        stream=True,
    )
    assert "La cripta del vigía" in banner
    assert "Bren" in banner
    assert "selló la cripta" not in banner

    # 2. Escena 1: rechazos sin consumir turno + llave + transición al osario
    turno_0 = ctx.gestor.cargar_estado_partida(campana).turno
    chunks_rej: list[str] = []
    out_win = ctx.procesar("Salgo por la ventana", on_chunk=chunks_rej.append)
    assert "no pierdes el turno" in out_win.lower()
    assert llm_calls == []
    assert ctx.gestor.cargar_estado_partida(campana).turno == turno_0

    out_door = ctx.procesar("Abro la puerta de bronce")
    assert "no pierdes el turno" in out_door.lower()
    assert llm_calls == []
    assert ctx.gestor.cargar_estado_partida(campana).turno == turno_0

    chunks_key: list[str] = []
    out_key = ctx.procesar("Registro el atrio bajo la losa suelta", on_chunk=chunks_key.append)
    assert "llave de bronce" in out_key.lower()
    assert chunks_key == ["Encuentras ", "la llave de bronce."]

    out_enter = ctx.procesar("Uso la llave de bronce y cruzo la puerta hacia el osario")
    assert "osario" in out_enter.lower()
    assert ctx.gestor.cargar_estado_partida(campana).escena_actual == "sala_del_osario"

    # 3. Escena 2: combate autónomo (iniciativa + rechazo en combate + ataque + IA enemiga + tesoro)
    out_start_combat = ctx.procesar("Me enfrento al guardián del osario")
    assert "Iniciativa (Ronda 1):" in out_start_combat
    combate_activo = ctx.combate.cargar_activo(campana)
    assert combate_activo is not None
    combate_id_ref["id"] = combate_activo.id
    assert combate_activo.orden_iniciativa[combate_activo.indice_turno_actual].es_personaje is True

    # Acción imposible en combate no consume turno ni dispara ataque enemigo
    llamadas_previas = len(llm_calls)
    indice_previo = combate_activo.indice_turno_actual
    turno_pre_invalido = ctx.gestor.cargar_estado_partida(campana).turno
    out_comb_invalido = ctx.procesar("Salgo por la ventana")
    assert "no pierdes el turno" in out_comb_invalido.lower()
    assert len(llm_calls) == llamadas_previas
    assert ctx.gestor.cargar_estado_partida(campana).turno == turno_pre_invalido
    assert ctx.combate.cargar(campana, combate_activo.id).indice_turno_actual == indice_previo

    # Ataque del jugador -> encadena turno automático enemigo y vuelve al jugador
    chunks_atq: list[str] = []
    out_atq = ctx.procesar("Golpeo al guardián con mi espadón", on_chunk=chunks_atq.append)
    assert "Esqueleto guardián ataca" in out_atq
    assert "Turno de Héroe" in out_atq
    assert any("Esqueleto guardián ataca" in c for c in chunks_atq)
    combate_mid = ctx.combate.cargar(campana, combate_activo.id)
    assert combate_mid.orden_iniciativa[combate_mid.indice_turno_actual].es_personaje is True

    # Golpe final -> cierre automático, 150 XP y tesoro (incluyendo poción)
    out_fin_comb = ctx.procesar("Remato al guardián del osario")
    assert "Combate finalizado (victoria)." in out_fin_comb
    assert "XP obtenida: +150 XP." in out_fin_comb
    assert "Poción de curación" in out_fin_comb
    assert ctx.combate.cargar_activo(campana) is None
    ficha_post_comb = ctx.gestor.cargar_ficha(campana, pj)
    assert ficha_post_comb.xp == 150
    assert "obj:pocion_de_curacion" in {i.id for i in ficha_post_comb.inventario}

    # 4. Escena 3: transición + descanso largo + cierre abrupto simulado + reanudación checkpoint M
    out_camara = ctx.procesar("Avanzo por el paso hacia la cámara del relicario")
    assert "relicario" in out_camara.lower()
    assert ctx.gestor.cargar_estado_partida(campana).escena_actual == "camara_del_relicario"

    out_descanso = ctx.procesar("Hago un descanso largo junto al brasero")
    assert "bras" in out_descanso.lower()
    assert ctx.gestor.cargar_ficha(campana, pj).hp_actual == 12

    sesion_id_original = ctx.sesion.id if ctx.sesion is not None else None
    assert sesion_id_original is not None
    del ctx  # Simula cierre abrupto sin /cerrar ni /salir

    # Reanudación en checkpoint M
    client_2 = httpx.Client(transport=httpx.MockTransport(handler))
    ctx_reanudado, banner_reanudado = iniciar_sesion_aventura(
        "la_cripta_del_vigia",
        config_dir=cfg,
        storage_dir=storage,
        http_client=client_2,
        stream=True,
    )
    assert ctx_reanudado.sesion is not None
    assert ctx_reanudado.sesion.id == sesion_id_original
    assert "Checkpoint reanudado: escena 'camara_del_relicario'" in banner_reanudado
    assert "Cámara del relicario" in banner_reanudado

    # 5. Cierre de aventura con 300 XP acumulados (habilita subida nv. 1 -> 2)
    out_cierre = ctx_reanudado.procesar("Sello el relicario y cierro la cripta")
    assert "sellada" in out_cierre.lower()

    ficha_final = ctx_reanudado.gestor.cargar_ficha(campana, pj)
    assert ficha_final.xp == 300
    assert "obj:pocion_de_curacion" in {i.id for i in ficha_final.inventario}
    av = ctx_reanudado.gestor.cargar_aventura(campana, "av_la_cripta_del_vigia")
    assert av is not None
    assert av.estado is AventuraEstado.ARCHIVADA
    assert puede_subir_nivel(ficha_final, aventura_activa=False) == (True, "")


def _invocar_cli_main_con_storage(
    tmp_path: Path,
    monkeypatch: Any,
    argv: list[str],
) -> tuple[int, list[SesionInteractiva]]:
    cfg = _escribir_config(tmp_path)
    storage = tmp_path / "storage"

    def _sin_red(request: httpx.Request) -> httpx.Response:
        raise AssertionError(f"el arranque CLI no debería llamar al LLM: {request.url}")

    client = httpx.Client(transport=httpx.MockTransport(_sin_red))
    parcial = functools.partial(
        SesionInteractiva,
        config_dir=cfg,
        storage_dir=storage,
        http_client=client,
    )
    capturados: list[SesionInteractiva] = []

    def _repl_falso(ctx: SesionInteractiva) -> int:
        capturados.append(ctx)
        return 0

    monkeypatch.setattr(cli, "_CONFIG_DEFECTO", cfg)
    monkeypatch.setattr(cli, "SesionInteractiva", parcial)
    monkeypatch.setattr(cli, "repl", _repl_falso)
    code = cli.main(argv)
    return code, capturados


def test_cli_main_aventura_campana_arranque_en_frio_y_reanudacion(
    tmp_path: Path, monkeypatch: Any, capsys: Any
) -> None:
    storage = tmp_path / "storage"
    code1, ctxs1 = _invocar_cli_main_con_storage(
        tmp_path,
        monkeypatch,
        [
            "--perfil",
            "rapido",
            "--campaña",
            "playtest_r45",
            "--aventura",
            "la_cripta_del_vigia",
            "--stream",
        ],
    )
    out1 = capsys.readouterr().out
    assert code1 == 0
    assert "MIGRATION_REQUIRED" not in out1
    assert "La cripta del vigía" in out1
    assert (storage / "campañas" / "playtest_r45" / "meta.json").is_file()
    assert (storage / "campañas" / "playtest_r45" / "estado_partida.json").is_file()
    assert len(ctxs1) == 1
    ctx1 = ctxs1[0]
    assert ctx1.campaña_id == "playtest_r45"
    assert ctx1.sesion is not None

    code2, ctxs2 = _invocar_cli_main_con_storage(
        tmp_path,
        monkeypatch,
        [
            "--perfil",
            "rapido",
            "--campaña",
            "playtest_r45",
            "--aventura",
            "la_cripta_del_vigia",
            "--continuar",
            "--stream",
        ],
    )
    out2 = capsys.readouterr().out
    assert code2 == 0
    assert "MIGRATION_REQUIRED" not in out2
    assert "Continuando sesión:" in out2
    assert "La cripta del vigía" in out2
    assert len(ctxs2) == 1 and ctxs2[0].sesion is not None
    assert ctxs2[0].sesion.id == ctx1.sesion.id

    code3, ctxs3 = _invocar_cli_main_con_storage(
        tmp_path,
        monkeypatch,
        [
            "--perfil",
            "rapido",
            "--campaña",
            "playtest_r45",
            "--aventura",
            "la_cripta_del_vigia",
            "--stream",
        ],
    )
    out3 = capsys.readouterr().out
    assert code3 == 0
    assert "MIGRATION_REQUIRED" not in out3
    assert "Continuando sesión:" in out3
    assert "La cripta del vigía" in out3
    assert len(ctxs3) == 1 and ctxs3[0].sesion is not None
    assert ctxs3[0].sesion.id == ctx1.sesion.id


def test_cli_main_aventura_sin_campana_arranque_y_reanudacion(
    tmp_path: Path, monkeypatch: Any, capsys: Any
) -> None:
    storage = tmp_path / "storage"
    code1, ctxs1 = _invocar_cli_main_con_storage(
        tmp_path,
        monkeypatch,
        ["--perfil", "rapido", "--aventura", "la_cripta_del_vigia", "--stream"],
    )
    out1 = capsys.readouterr().out
    assert code1 == 0
    assert "La cripta del vigía" in out1
    assert (storage / "campañas" / "campana_r45" / "estado_partida.json").is_file()
    assert len(ctxs1) == 1 and ctxs1[0].sesion is not None
    assert ctxs1[0].campaña_id == "campana_r45"

    code2, ctxs2 = _invocar_cli_main_con_storage(
        tmp_path,
        monkeypatch,
        ["--perfil", "rapido", "--aventura", "la_cripta_del_vigia", "--stream"],
    )
    out2 = capsys.readouterr().out
    assert code2 == 0
    assert "Continuando sesión:" in out2
    assert "La cripta del vigía" in out2
    assert len(ctxs2) == 1 and ctxs2[0].sesion is not None
    assert ctxs2[0].sesion.id == ctxs1[0].sesion.id


def test_cli_main_aventura_sesiones_legacy_falla_cerrado_sin_ensuciar_disco(
    tmp_path: Path, monkeypatch: Any, capsys: Any
) -> None:
    storage = tmp_path / "storage"
    dir_sesiones = storage / "sesiones"
    dir_sesiones.mkdir(parents=True, exist_ok=True)
    (dir_sesiones / "sesion-legacy.jsonl").write_text(
        '{"tipo":"user","content":"hola"}\n',
        encoding="utf-8",
    )

    code, ctxs = _invocar_cli_main_con_storage(
        tmp_path,
        monkeypatch,
        [
            "--perfil",
            "rapido",
            "--campaña",
            "playtest_r45",
            "--aventura",
            "la_cripta_del_vigia",
            "--stream",
        ],
    )
    out = capsys.readouterr().out
    assert code == 2
    assert ctxs == []
    assert "No se pudo iniciar dm-agent" in out
    assert "P6'" in out
    assert "estado intermedio W2/W3" not in out
    assert "Traceback" not in out
    assert not (storage / "campañas" / "playtest_r45").exists()
    assert not (storage / "seleccion_campana.json").exists()


def test_cli_main_aventura_revierte_meta_si_falla_perfil(
    tmp_path: Path, monkeypatch: Any, capsys: Any
) -> None:
    storage = tmp_path / "storage"
    code, ctxs = _invocar_cli_main_con_storage(
        tmp_path,
        monkeypatch,
        [
            "--perfil",
            "perfil_inexistente",
            "--campaña",
            "playtest_r45",
            "--aventura",
            "la_cripta_del_vigia",
            "--stream",
        ],
    )
    out = capsys.readouterr().out
    assert code == 2
    assert ctxs == []
    assert "No se pudo iniciar dm-agent" in out
    assert "Traceback" not in out
    assert not (storage / "campañas" / "playtest_r45").exists()
