"""Tests unitarios e integración de `RuntimeCombate` (`DM-17`)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from dm_agent.cli import iniciar_sesion_aventura
from dm_agent.esquemas import Campaña
from dm_agent.esquemas.ficha import Atributos, Ficha, ObjetoInventario
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.nucleo.bucle import SesionInteractiva
from dm_agent.nucleo.runtime_combate import RecompensaCombate, RuntimeCombate
from dm_agent.persistencia.sesion import _bytes_apertura
from dm_agent.reglas.equipo import FuenteAtaque
from tests._r1_05_harness import w6

CAMPAÑA = "campana_runtime_combate"
SID = "sesion-runtime-combate"
PJ = "pj_heroe"


def _escribir_config(tmp_path: Path, *, storage_dir: Path | None = None) -> Path:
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
                "nombre": "prueba-combate",
                "perfil_por_defecto": "rapido",
                "rutas": {"storage": str(storage_dir or tmp_path)},
            }
        ),
        encoding="utf-8",
    )
    return cfg


def _montar_sesion(tmp_path: Path, *, handler: Any | None = None) -> SesionInteractiva:
    w6.montar_campaña(
        tmp_path,
        campaña_id=CAMPAÑA,
        sesion_id=SID,
        cabecera=_bytes_apertura(CAMPAÑA, w6.TIMESTAMP),
    )
    gestor = GestorEstado(tmp_path)
    ficha = Ficha(
        id=PJ,
        nombre="Tyr",
        clase="Guerrero",
        clase_id="fighter",
        nivel=1,
        raza="Humano",
        trasfondo="Soldado",
        atributos=Atributos(
            fuerza=16, destreza=12, constitucion=14, inteligencia=10, sabiduria=10, carisma=10
        ),
        hp_max=20,
        hp_actual=20,
        ca=16,
        bonificador_competencia=2,
        inventario=[
            ObjetoInventario(
                id="espadon",
                nombre="Espadón",
                cantidad=1,
                equipado=True,
                categoria="arma",
                dano="2d6",
                tipo_dano="cortante",
                propiedades=["a_dos_manos"],
            )
        ],
    )
    gestor.guardar_ficha(CAMPAÑA, ficha)
    gestor.escribir_meta_por_texto(
        CAMPAÑA, texto_meta_persistido(Campaña(id=CAMPAÑA, nombre=CAMPAÑA))
    )
    cfg = _escribir_config(tmp_path)
    transport = httpx.MockTransport(handler or (lambda _req: httpx.Response(200, json={})))
    si = SesionInteractiva(
        config_dir=cfg,
        http_client=httpx.Client(transport=transport),
        storage_dir=tmp_path,
        campaña=CAMPAÑA,
        stream=False,
    )
    si.continuar_ultima()
    return si


def test_iniciar_encuentro_tira_iniciativa_visible_y_encadena_apertura_enemiga(
    tmp_path: Path,
) -> None:
    si = _montar_sesion(tmp_path)
    runtime = RuntimeCombate(
        campaña_id=CAMPAÑA,
        gestor_estado=si.gestor,
        gestor_combate=si.combate,
        despachar_tool=si.ejecutar_tool_runtime,
    )

    inicio = runtime.iniciar_encuentro(
        PJ,
        [
            {
                "id": "enemigo:esqueleto",
                "nombre": "Esqueleto",
                "hp_max": 13,
                "hp_actual": 13,
                "ca": 13,
            }
        ],
        descripcion_escena="Osario",
        semilla=1,
    )

    assert len(inicio.orden_iniciativa) == 2
    assert "Iniciativa (Ronda 1):" in inicio.resumen_visible
    assert inicio.turno_jugador is True
    combate = si.combate.cargar(CAMPAÑA, inicio.combate_id)
    assert combate.orden_iniciativa[combate.indice_turno_actual].es_personaje is True


def test_encadena_multiples_enemigos_cubriendo_todas_las_politicas_ia(
    tmp_path: Path,
) -> None:
    si = _montar_sesion(tmp_path)
    runtime = RuntimeCombate(
        campaña_id=CAMPAÑA,
        gestor_estado=si.gestor,
        gestor_combate=si.combate,
        despachar_tool=si.ejecutar_tool_runtime,
        fuentes_ataque_enemigos={
            "e_atacante": FuenteAtaque(
                objeto_id="garra",
                nombre="Espada oxidada",
                modificador_ataque=4,
                dano="1d6+1",
                tipo_dano="cortante",
                atributo_usado="fuerza",
                competente=True,
            )
        },
    )

    datos_ini = si.ejecutar_tool_runtime(
        "combate_iniciar",
        {
            "campaña_id": CAMPAÑA,
            "personaje_id": PJ,
            "enemigos": [
                {
                    "id": "e_atacante",
                    "nombre": "Guardián",
                    "hp_max": 12,
                    "hp_actual": 12,
                    "ca": 12,
                    "estado": "activo",
                    "distancia": "cuerpo_a_cuerpo",
                },
                {
                    "id": "e_lejano",
                    "nombre": "Acechador",
                    "hp_max": 10,
                    "hp_actual": 10,
                    "ca": 12,
                    "estado": "activo",
                    "distancia": "larga",
                },
                {
                    "id": "e_herido",
                    "nombre": "Cobarde",
                    "hp_max": 10,
                    "hp_actual": 2,
                    "ca": 11,
                    "estado": "activo",
                },
                {
                    "id": "e_aturdido",
                    "nombre": "Aturdido",
                    "hp_max": 10,
                    "hp_actual": 10,
                    "ca": 11,
                    "estado": "aturdido",
                },
            ],
        },
    )
    combate_id = datos_ini["combate"]["id"]
    # Forzar iniciativa donde el jugador va primero y luego los 4 enemigos en cadena.
    si.ejecutar_tool_runtime(
        "combate_tirar_iniciativa",
        {
            "campaña_id": CAMPAÑA,
            "combate_id": combate_id,
            "personaje": {"id": PJ, "nombre": "Tyr", "mod_destreza": 10},
            "enemigos": [
                {"id": "e_atacante", "mod_destreza": -10},
                {"id": "e_lejano", "mod_destreza": -10},
                {"id": "e_herido", "mod_destreza": -10},
                {"id": "e_aturdido", "mod_destreza": -10},
            ],
            "semilla": 10,
        },
    )

    combate = si.combate.cargar(CAMPAÑA, combate_id)
    assert combate.orden_iniciativa[combate.indice_turno_actual].es_personaje is True

    avance = runtime.encadenar_turnos_enemigos(combate_id, avanzar_desde_jugador=True, semilla=25)

    acciones = {p.enemigo_id: p.decision.accion for p in avance.pasos_enemigos}
    assert acciones["e_atacante"] == "atacar"
    assert acciones["e_lejano"] == "acercarse"
    assert acciones["e_herido"] == "retirarse"
    assert acciones["e_aturdido"] == "defender"
    assert avance.turno_jugador is True
    assert avance.combate_terminado is False

    combate_post = si.combate.cargar(CAMPAÑA, combate_id)
    assert combate_post.orden_iniciativa[combate_post.indice_turno_actual].es_personaje is True


def test_cierre_automatico_otorga_xp_oro_y_tesoro_de_escena(tmp_path: Path) -> None:
    storage = tmp_path / "storage"
    cfg = _escribir_config(tmp_path, storage_dir=storage)
    client = httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(200, json={})))
    si, _banner = iniciar_sesion_aventura(
        "la_cripta_del_vigia",
        config_dir=cfg,
        storage_dir=storage,
        http_client=client,
        stream=False,
    )
    si.ejecutar_tool_runtime(
        "inventario_anadir",
        {
            "campaña_id": si.campaña_id,
            "personaje_id": "pj_heroe",
            "objeto": {"id": "obj:llave_bronce", "nombre": "Llave de bronce", "cantidad": 1},
        },
    )
    si.ejecutar_tool_runtime(
        "escena_transicionar",
        {
            "campaña_id": si.campaña_id,
            "personaje_id": "pj_heroe",
            "destino": "sala_del_osario",
        },
    )

    inicio = si.runtime_combate.iniciar_encuentro(
        "pj_heroe",
        [
            {
                "id": "enemigo:esqueleto_guardian",
                "nombre": "Esqueleto guardián",
                "hp_max": 13,
                "hp_actual": 13,
                "ca": 13,
            }
        ],
        semilla=1,
    )
    si.ejecutar_tool_runtime(
        "combate_dano_enemigo",
        {
            "campaña_id": si.campaña_id,
            "combate_id": inicio.combate_id,
            "enemigo_id": "enemigo:esqueleto_guardian",
            "cantidad": 13,
        },
    )

    cierre = si.runtime_combate.encadenar_turnos_enemigos(
        inicio.combate_id,
        avanzar_desde_jugador=True,
    )

    assert cierre.combate_terminado is True
    assert cierre.resultado_combate == "victoria"
    assert cierre.xp_otorgada == 150
    assert si.combate.cargar_activo(si.campaña_id) is None

    ficha = si.gestor.cargar_ficha(si.campaña_id, "pj_heroe")
    assert ficha.xp == 150
    ids_inv = {item.id for item in ficha.inventario}
    assert {"obj:pocion_de_curacion", "obj:espada_corta", "obj:monedas_osario"} <= ids_inv


def test_cierre_con_recompensa_explicita_otorga_oro_y_no_consume_turno_en_accion_invalida(
    tmp_path: Path,
) -> None:
    storage = tmp_path / "storage"
    cfg = _escribir_config(tmp_path, storage_dir=storage)
    client = httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(200, json={})))
    si, _banner = iniciar_sesion_aventura(
        "la_cripta_del_vigia",
        config_dir=cfg,
        storage_dir=storage,
        http_client=client,
        stream=False,
    )
    inicio = si.runtime_combate.iniciar_encuentro(
        "pj_heroe",
        [
            {
                "id": "enemigo:esqueleto_guardian",
                "nombre": "Esqueleto guardián",
                "hp_max": 13,
                "hp_actual": 13,
                "ca": 13,
            }
        ],
        semilla=2,
    )
    antes = si.combate.cargar(si.campaña_id, inicio.combate_id)
    turno_antes = si.gestor.cargar_estado_partida(si.campaña_id).turno

    rechazo = si.procesar("Salgo por la ventana")
    assert "no pierdes el turno" in rechazo.lower()
    despues = si.combate.cargar(si.campaña_id, inicio.combate_id)
    assert despues.indice_turno_actual == antes.indice_turno_actual
    assert despues.ronda == antes.ronda
    assert si.gestor.cargar_estado_partida(si.campaña_id).turno == turno_antes

    si.ejecutar_tool_runtime(
        "combate_dano_enemigo",
        {
            "campaña_id": si.campaña_id,
            "combate_id": inicio.combate_id,
            "enemigo_id": "enemigo:esqueleto_guardian",
            "cantidad": 13,
        },
    )
    cierre = si.runtime_combate.encadenar_turnos_enemigos(
        inicio.combate_id,
        recompensa=RecompensaCombate(xp=50, oro=15, motivo="botín"),
    )
    assert cierre.combate_terminado is True
    assert cierre.oro_otorgado == 15
    ficha = si.gestor.cargar_ficha(si.campaña_id, "pj_heroe")
    assert ficha.xp == 50
    assert ficha.oro == 15
