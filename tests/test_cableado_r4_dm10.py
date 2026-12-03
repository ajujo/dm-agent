"""Tests de integración del cableado R4 (DM-10): registro, planificadores, TurnoDurable y router."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from dm_agent.esquemas import Campaña
from dm_agent.esquemas.aventura import Aventura, AventuraEstado
from dm_agent.esquemas.ficha import Atributos, Ficha, ObjetoInventario
from dm_agent.estado.gestor import GestorEstado, texto_aventura_persistido, texto_meta_persistido
from dm_agent.herramientas.base import CAPACIDAD_PUBLIC, capacidad_de
from dm_agent.herramientas.planificadores import crear_registro_planificadores
from dm_agent.herramientas.planificadores_lectura import (
    TOOLS_LECTURA,
    crear_registro_planificadores_lectura,
)
from dm_agent.llm.cliente import RespuestaLLM
from dm_agent.nucleo.agente import AgenteDM
from dm_agent.nucleo.bucle import SesionInteractiva
from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno
from tests._auditoria_w12_ast import universo_conmutador, violaciones_conmutador
from tests.test_auditoria_rutas_mutacion import FAMILIAS_MUTANTES

CAMP = "camp_dm10"
PJ = "pj:elara"

TOOLS_R4_LECTURA: tuple[str, ...] = (
    "reglas.prueba_habilidad",
    "reglas.salvacion_atributo",
    "reglas.prueba_generica",
    "conjuros.listar",
    "progresion.estado",
)

TOOLS_R4_MUTANTES: tuple[str, ...] = (
    "equipo.comprar",
    "equipo.vender",
    "equipo.otorgar_oro",
    "equipo.usar_consumible",
    "conjuros.lanzar",
    "progresion.subir_nivel",
)

TODAS_R4: tuple[str, ...] = TOOLS_R4_LECTURA + TOOLS_R4_MUTANTES


class _SinRed(httpx.Client):
    def request(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover
        raise AssertionError("el montaje de DM-10 no puede hacer red")


class _ClienteCapturaTools:
    def __init__(self, respuesta: RespuestaLLM) -> None:
        self.respuesta = respuesta
        self.tools_recibidas: list[list[dict[str, Any]] | None] = []

    def chat(
        self, messages: list[dict[str, Any]], tools: Any = None, **kwargs: Any
    ) -> RespuestaLLM:
        self.tools_recibidas.append(tools)
        return self.respuesta


def _montar_sesion(tmp_path: Path) -> SesionInteractiva:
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
            {"version": 1, "perfiles": {"r": {"endpoint": "l", "modelo": "m", "max_tokens": 8}}}
        ),
        encoding="utf-8",
    )
    (config / "proyecto.json").write_text(
        json.dumps(
            {
                "nombre": "dm10",
                "perfil_por_defecto": "r",
                "rutas": {"storage": str(tmp_path)},
                "campaña_activa": CAMP,
            }
        ),
        encoding="utf-8",
    )
    gestor = GestorEstado(tmp_path)
    gestor.escribir_meta_por_texto(CAMP, texto_meta_persistido(Campaña(id=CAMP, nombre=CAMP)))
    si = SesionInteractiva(
        config_dir=config, http_client=_SinRed(), storage_dir=tmp_path, campaña=CAMP
    )
    si.continuar_ultima()
    return si


def _sembrar_mago(gestor: GestorEstado) -> Ficha:
    ficha = Ficha(
        id=PJ,
        nombre="Elara",
        clase="Mago",
        clase_id="wizard",
        nivel=1,
        raza="Elfa",
        trasfondo="Sabia",
        atributos=Atributos(
            fuerza=8,
            destreza=14,
            constitucion=14,
            inteligencia=16,
            sabiduria=12,
            carisma=10,
        ),
        hp_max=10,
        hp_actual=4,
        ca=12,
        bonificador_competencia=2,
        xp=300,
        oro=100,
        competencias_habilidades=["c_arcano", "percepcion"],
        competencias_salvaciones=["inteligencia", "sabiduria"],
        conjuros_conocidos=["descarga_de_fuego", "proyectil_magico"],
        huecos_conjuro_max=3,
        huecos_conjuro_actual=3,
        inventario=[
            ObjetoInventario(
                id="pocion_de_curacion",
                nombre="Poción de curación",
                cantidad=1,
                categoria="consumible",
                valor_oro=50,
                catalogo_id="pocion_de_curacion",
            )
        ],
    )
    gestor.escribir_ficha_por_texto(CAMP, ficha.id, ficha.model_dump_json(indent=2))
    return ficha


def test_dm10_todas_las_tools_r4_registradas_y_conmutador_compartido(tmp_path: Path) -> None:
    si = _montar_sesion(tmp_path)
    expuestas = {e["function"]["name"] for e in si.registro.esquemas_disponibles(None)}

    for interno in TODAS_R4:
        assert interno in si.registro
        tool = si.registro.obtener(interno)
        assert capacidad_de(tool) == CAPACIDAD_PUBLIC
        api = interno.replace(".", "_")
        assert api in expuestas

    assert si.registro.obtener("equipo.comprar")._adaptador._transiciones is si.transiciones  # type: ignore[attr-defined]
    assert si.registro.obtener("conjuros.lanzar")._mutar_ficha._transiciones is si.transiciones  # type: ignore[attr-defined]
    assert si.registro.obtener("progresion.subir_nivel")._mutar._transiciones is si.transiciones  # type: ignore[attr-defined]


def test_dm10_planificadores_r4_disjuntos_y_presentes_en_turno_durable(tmp_path: Path) -> None:
    si = _montar_sesion(tmp_path)
    mutantes = {nombre for nombre, _ in crear_registro_planificadores(si.gestor).items()}
    lectura = {nombre for nombre, _ in crear_registro_planificadores_lectura(si.registro).items()}

    assert set(TOOLS_R4_MUTANTES) <= mutantes
    assert set(TOOLS_R4_LECTURA) <= set(TOOLS_LECTURA)
    assert set(TOOLS_R4_LECTURA) <= lectura
    assert mutantes.isdisjoint(lectura)

    turno = si._turno_durable()
    assert turno is not None
    assert turno.disponible()
    for interno in TODAS_R4:
        assert turno.planificadores.contiene(interno)


def test_dm10_ejecucion_durable_de_todas_las_tools_r4(tmp_path: Path) -> None:
    si = _montar_sesion(tmp_path)
    _sembrar_mago(si.gestor)
    turno = si._turno_durable()
    assert turno is not None

    casos: list[tuple[str, dict[str, Any]]] = [
        (
            "reglas_prueba_habilidad",
            {
                "campaña_id": CAMP,
                "personaje_id": PJ,
                "habilidad": "percepcion",
                "cd": 12,
                "semilla": 7,
            },
        ),
        (
            "reglas_salvacion_atributo",
            {
                "campaña_id": CAMP,
                "personaje_id": PJ,
                "atributo": "inteligencia",
                "cd": 12,
                "semilla": 7,
            },
        ),
        (
            "reglas_prueba_generica",
            {
                "campaña_id": CAMP,
                "personaje_id": PJ,
                "descripcion": "intento recordar el glifo arcano",
                "cd": 10,
                "semilla": 7,
            },
        ),
        (
            "equipo_otorgar_oro",
            {"campaña_id": CAMP, "personaje_id": PJ, "cantidad": 50, "motivo": "tesoro"},
        ),
        (
            "equipo_comprar",
            {
                "campaña_id": CAMP,
                "personaje_id": PJ,
                "objeto_id": "daga",
                "cantidad": 1,
                "motivo": "mercado",
            },
        ),
        (
            "equipo_vender",
            {
                "campaña_id": CAMP,
                "personaje_id": PJ,
                "objeto_id": "daga",
                "cantidad": 1,
                "ratio": 0.5,
                "motivo": "reventa",
            },
        ),
        (
            "equipo_usar_consumible",
            {
                "campaña_id": CAMP,
                "personaje_id": PJ,
                "objeto_id": "pocion_de_curacion",
                "semilla": 7,
                "motivo": "curación",
            },
        ),
        (
            "conjuros_listar",
            {"campaña_id": CAMP, "personaje_id": PJ},
        ),
        (
            "conjuros_lanzar",
            {
                "campaña_id": CAMP,
                "personaje_id": PJ,
                "conjuro_id": "proyectil_magico",
                "semilla": 7,
                "motivo": "prueba de conjuro",
            },
        ),
        (
            "progresion_estado",
            {"campaña_id": CAMP, "personaje_id": PJ},
        ),
        (
            "progresion_subir_nivel",
            {
                "campaña_id": CAMP,
                "personaje_id": PJ,
                "conjuro_id": "armadura_de_mago",
                "motivo": "cierre de aventura",
            },
        ),
    ]

    resultados: dict[str, dict[str, Any]] = {}
    for nombre_api, args in casos:
        assert si._fase0_tool(nombre_api, args) is None, f"FASE 0 rechazó {nombre_api}"
        resultados[nombre_api] = turno.ejecutar_tool(nombre_api, args)

    assert resultados["reglas_prueba_habilidad"]["habilidad"] == "percepcion"
    assert resultados["reglas_salvacion_atributo"]["atributo"] == "inteligencia"
    assert resultados["reglas_prueba_generica"]["habilidad_inferida"] == "historia"
    assert resultados["equipo_otorgar_oro"]["oro_despues"] == 150
    assert resultados["equipo_comprar"]["oro_despues"] == 148
    assert resultados["equipo_vender"]["oro_despues"] == 149
    assert resultados["equipo_usar_consumible"]["hp_despues"] > 4
    assert len(resultados["conjuros_listar"]["conjuros"]) == 2
    assert resultados["conjuros_lanzar"]["huecos_despues"] == 2
    assert resultados["progresion_estado"]["puede_subir"] is True
    assert resultados["progresion_subir_nivel"]["nivel_nuevo"] == 2

    ficha_final = si.gestor.cargar_ficha(CAMP, PJ)
    assert ficha_final.nivel == 2
    assert ficha_final.oro == 149
    assert "armadura_de_mago" in ficha_final.conjuros_conocidos
    assert ficha_final.huecos_conjuro_max == 4

    tipos_evento = {ev.tipo for ev in si.registro_eventos.listar(CAMP)}
    assert {
        "oro_otorgado",
        "objeto_comprado",
        "objeto_vendido",
        "consumible_usado",
        "conjuro_lanzado",
        "nivel_subido",
    } <= tipos_evento


def test_dm10_subir_nivel_bloqueado_con_aventura_activa_en_turno_durable(tmp_path: Path) -> None:
    si = _montar_sesion(tmp_path)
    _sembrar_mago(si.gestor)
    si.gestor.escribir_meta_aventura_por_texto(
        CAMP,
        "av_activa",
        texto_aventura_persistido(
            Aventura(id="av_activa", campaña_id=CAMP, nombre="Activa", estado=AventuraEstado.ACTIVA)
        ),
    )
    turno = si._turno_durable()
    assert turno is not None

    res = turno.ejecutar_tool(
        "progresion_subir_nivel",
        {"campaña_id": CAMP, "personaje_id": PJ, "conjuro_id": "armadura_de_mago"},
    )
    assert "errores" in res
    assert si.gestor.cargar_ficha(CAMP, PJ).nivel == 1


@pytest.mark.parametrize(
    ("frase", "tool_api_esperada"),
    [
        ("Haz una prueba de habilidad de sigilo para ocultarte.", "reglas_prueba_habilidad"),
        ("Tira una salvación de destreza para esquivar.", "reglas_salvacion_atributo"),
        ("Usa reglas_prueba_generica para ver si recuerda el escudo.", "reglas_prueba_generica"),
        ("Quiero comprar una daga en la tienda.", "equipo_comprar"),
        ("Quiero vender mi daga por monedas de oro.", "equipo_vender"),
        ("Otorga oro como recompensa por la misión.", "equipo_otorgar_oro"),
        ("Bebo una poción de mi inventario.", "equipo_usar_consumible"),
        ("Lista mis conjuros preparados y huecos diarios.", "conjuros_listar"),
        ("Lanzo el conjuro descarga de fuego contra el enemigo.", "conjuros_lanzar"),
        ("Consulta mi progresión y cuánta XP me falta.", "progresion_estado"),
        ("Quiero subir de nivel entre aventuras.", "progresion_subir_nivel"),
    ],
)
def test_dm10_router_y_agente_exponen_cada_tool_r4(
    tmp_path: Path, frase: str, tool_api_esperada: str
) -> None:
    sel = seleccionar_tools_para_turno(frase)
    assert sel is not None
    assert tool_api_esperada in sel

    si = _montar_sesion(tmp_path)
    assert si.sesion is not None
    cliente = _ClienteCapturaTools(RespuestaLLM(content="Resuelto."))
    agente = AgenteDM(
        cliente,  # type: ignore[arg-type]
        si.registro,
        si.sesion,
        system_prompt="SYS",
        campaña_id=CAMP,
    )
    agente.responder(frase)
    expuestas = {t["function"]["name"] for t in (cliente.tools_recibidas[0] or [])}
    assert tool_api_esperada in expuestas


def test_dm10_router_conserva_regresiones_previas() -> None:
    assert seleccionar_tools_para_turno("Hola, ¿qué tal el día?") is None
    assert seleccionar_tools_para_turno("El alquimista vende shampoo para el pelo.") is None
    ataque = seleccionar_tools_para_turno(
        "Tyr ataca a rata_1 con su espada larga. No avances turno."
    )
    assert ataque is not None
    assert len(ataque) < 12


def test_dm10_auditoria_ast_r9_y_familias_mutantes() -> None:
    ruta_bucle = Path(__file__).resolve().parents[1] / "src" / "dm_agent" / "nucleo" / "bucle.py"
    arbol = ast.parse(ruta_bucle.read_text(encoding="utf-8"), filename=str(ruta_bucle))
    assert violaciones_conmutador(arbol, universo_conmutador()) == []
    assert {"crear_tools_equipo", "crear_tools_conjuros", "crear_tools_progresion"} <= (
        FAMILIAS_MUTANTES
    )
