"""Regresión W9/NK11.6: tools `aventura_*` ejecutadas por `TurnoDurable` (`DM-17`)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from dm_agent.esquemas import Campaña
from dm_agent.esquemas.aventura import AventuraEstado
from dm_agent.esquemas.guion import GuionAventura
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.nucleo.bucle import SesionInteractiva
from dm_agent.persistencia.sesion import _bytes_apertura
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA
SID = "sesion-aventura-durable"
GUION_CRIPTA = (
    Path(__file__).resolve().parents[1] / "compendio" / "aventuras" / "la_cripta_del_vigia.json"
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
                "nombre": "prueba-durable-aventura",
                "perfil_por_defecto": "rapido",
                "rutas": {"storage": str(tmp_path)},
            }
        ),
        encoding="utf-8",
    )
    return cfg


def _montar_sesion(tmp_path: Path, handler: Any | None = None) -> SesionInteractiva:
    w6.montar_campaña(
        tmp_path,
        campaña_id=CAMPAÑA,
        sesion_id=SID,
        cabecera=_bytes_apertura(CAMPAÑA, w6.TIMESTAMP),
    )
    gestor = GestorEstado(tmp_path)
    gestor.escribir_meta_por_texto(
        CAMPAÑA, texto_meta_persistido(Campaña(id=CAMPAÑA, nombre=CAMPAÑA))
    )
    cfg = _escribir_config(tmp_path)
    transport = httpx.MockTransport(
        handler
        or (
            lambda _req: httpx.Response(
                200,
                json={"choices": [{"message": {"role": "assistant", "content": "Turno ok."}}]},
            )
        )
    )
    si = SesionInteractiva(
        config_dir=cfg,
        http_client=httpx.Client(transport=transport),
        storage_dir=tmp_path,
        campaña=CAMPAÑA,
        stream=False,
    )
    assert si.continuar_ultima().startswith("Continuando sesión:")
    return si


def test_turno_durable_aventura_crear_seleccionar_y_archivar(tmp_path: Path) -> None:
    si = _montar_sesion(tmp_path)
    turno = si._turno_durable()
    assert turno is not None and turno.disponible() is True

    # Seleccionar antes de crear debe rechazarse sin efecto (FASE 0 y _join_fase_0)
    motivo_inex = si._fase0_tool(
        "aventura_seleccionar", {"campaña_id": CAMPAÑA, "aventura_id": "av_inexistente"}
    )
    assert motivo_inex is not None and "RECHAZO_IDENTIDAD" in motivo_inex
    res_sel_err = si.ejecutar_tool_runtime(
        "aventura_seleccionar",
        {"campaña_id": CAMPAÑA, "aventura_id": "av_inexistente"},
    )
    assert "RECHAZO_IDENTIDAD" in str(res_sel_err.get("error", ""))
    assert not w6.ruta_pending(tmp_path).exists()

    # Crear aventura válida vía TurnoDurable (ejecutar_tool)
    res_crear = turno.ejecutar_tool(
        "aventura_crear",
        {
            "campaña_id": CAMPAÑA,
            "aventura_id": "av_la_cripta",
            "nombre": "La cripta",
        },
    )
    assert res_crear["aventura_id"] == "av_la_cripta"
    assert res_crear["estado"] == "borrador"
    assert not w6.ruta_pending(tmp_path).exists()

    av_creada = si.gestor.cargar_aventura(CAMPAÑA, "av_la_cripta")
    assert av_creada is not None
    assert av_creada.estado is AventuraEstado.BORRADOR

    # Desde BORRADOR, seleccionar falla limpio respetando el grafo de ciclo ADR-0009
    res_sel_borr = turno.ejecutar_tool(
        "aventura_seleccionar",
        {"campaña_id": CAMPAÑA, "aventura_id": "av_la_cripta"},
    )
    assert res_sel_borr.get("errores")
    av_sigue_borr = si.gestor.cargar_aventura(CAMPAÑA, "av_la_cripta")
    assert av_sigue_borr is not None and av_sigue_borr.estado is AventuraEstado.BORRADOR

    # Tras escribir guion válido, BORRADOR -> GENERADA vía TurnoDurable
    guion = GuionAventura.model_validate_json(GUION_CRIPTA.read_text(encoding="utf-8")).model_copy(
        update={"campaña_id": CAMPAÑA, "aventura_id": "av_la_cripta"}
    )
    ruta_guion = si.gestor.ruta_guion_estructurado(CAMPAÑA, "av_la_cripta")
    ruta_guion.parent.mkdir(parents=True, exist_ok=True)
    ruta_guion.write_text(guion.model_dump_json(indent=2), encoding="utf-8")

    res_gen = turno.marcar_aventura_generada("av_la_cripta")
    assert res_gen == {"aventura_id": "av_la_cripta", "estado": "generada"}
    av_gen = si.gestor.cargar_aventura(CAMPAÑA, "av_la_cripta")
    assert av_gen is not None and av_gen.estado is AventuraEstado.GENERADA

    # Seleccionar la aventura en estado GENERADA vía TurnoDurable -> ACTIVA
    res_sel = turno.ejecutar_tool(
        "aventura_seleccionar",
        {"campaña_id": CAMPAÑA, "aventura_id": "av_la_cripta"},
    )
    assert res_sel["estado"] == "activa"
    av_activa = si.gestor.cargar_aventura(CAMPAÑA, "av_la_cripta")
    assert av_activa is not None
    assert av_activa.estado is AventuraEstado.ACTIVA

    # Un turno NORMAL posterior debe commitear sin ruptura NK7.2 (cobertura de eventos)
    respuesta = turno.ejecutar_normal("Exploro la entrada.")
    assert respuesta == "Turno ok."
    assert not w6.ruta_pending(tmp_path).exists()

    # Archivar vía TurnoDurable
    res_arch = turno.ejecutar_tool(
        "aventura_archivar",
        {"campaña_id": CAMPAÑA, "aventura_id": "av_la_cripta"},
    )
    assert res_arch["estado"] == "archivada"
    av_arch = si.gestor.cargar_aventura(CAMPAÑA, "av_la_cripta")
    assert av_arch is not None
    assert av_arch.estado is AventuraEstado.ARCHIVADA


def test_turno_durable_aventura_crear_rechaza_ids_invalidos_y_campana_ajena(
    tmp_path: Path,
) -> None:
    respuestas = [
        {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_bad_1",
                                "type": "function",
                                "function": {
                                    "name": "aventura_crear",
                                    "arguments": json.dumps(
                                        {
                                            "campaña_id": CAMPAÑA,
                                            "aventura_id": "../escape",
                                            "nombre": "Escape",
                                        }
                                    ),
                                },
                            }
                        ],
                    }
                }
            ]
        },
        {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_bad_2",
                                "type": "function",
                                "function": {
                                    "name": "aventura_crear",
                                    "arguments": json.dumps(
                                        {
                                            "campaña_id": "otra_campana",
                                            "aventura_id": "av_valida",
                                            "nombre": "Ajena",
                                        }
                                    ),
                                },
                            }
                        ],
                    }
                }
            ]
        },
        {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_bad_3",
                                "type": "function",
                                "function": {
                                    "name": "aventura_seleccionar",
                                    "arguments": json.dumps(
                                        {
                                            "campaña_id": CAMPAÑA,
                                            "aventura_id": "av_no_existe",
                                        }
                                    ),
                                },
                            }
                        ],
                    }
                }
            ]
        },
        {"choices": [{"message": {"role": "assistant", "content": "Rechazo manejado."}}]},
    ]
    seen_tool_errors: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        for msg in body.get("messages", []):
            if msg.get("role") == "tool":
                seen_tool_errors.append(str(msg.get("content", "")))
        return httpx.Response(200, json=respuestas.pop(0))

    si = _montar_sesion(tmp_path, handler=handler)
    turno = si._turno_durable()
    assert turno is not None

    # Validación pre-BEGIN directa (_fase0_tool) sobre traversal/barras/vacío/campaña ajena
    for malo in ("", ".", "..", "../escape", "sub/av", "sub\\av"):
        motivo = si._fase0_tool(
            "aventura_crear",
            {"campaña_id": CAMPAÑA, "aventura_id": malo, "nombre": "Mala"},
        )
        assert motivo is not None
        assert "RECHAZO_IDENTIDAD" in motivo or "aventura_id" in motivo

    motivo_camp = si._fase0_tool(
        "aventura_crear",
        {"campaña_id": "otra_campana", "aventura_id": "av_ok", "nombre": "Ajena"},
    )
    assert motivo_camp is not None and "RECHAZO_IDENTIDAD" in motivo_camp

    # En turno NORMAL: _admitir_respuesta / _join_fase_0 rechaza las 3 sin escribir
    out = turno.ejecutar_normal("Crea aventuras inválidas.")
    assert out == "Rechazo manejado."
    assert len(seen_tool_errors) >= 3
    assert any("RECHAZO_IDENTIDAD" in err for err in seen_tool_errors)
    assert si.gestor.listar_aventuras(CAMPAÑA) == []
    assert not w6.ruta_pending(tmp_path).exists()
