"""Tests de integración para las tools de solo lectura ``reglas.*`` (DM-07)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.planificacion import ContextoPlanificacion
from dm_agent.herramientas.reglas import (
    crear_planificador_prueba_generica,
    crear_planificador_prueba_habilidad,
    crear_planificador_salvacion_atributo,
    crear_tool_prueba_generica,
    crear_tool_prueba_habilidad,
    crear_tool_salvacion_atributo,
    crear_tools_reglas,
)
from dm_agent.reglas.habilidades import (
    ATRIBUTOS,
    HABILIDAD_A_ATRIBUTO,
    HABILIDADES_SRD,
    resolver_prueba_habilidad,
    resolver_salvacion,
)


def _crear_ficha_base() -> Ficha:
    return Ficha(
        id="pj:lyra",
        nombre="Lyra",
        clase="Pícaro",
        nivel=3,
        raza="Elfa",
        trasfondo="Criminal",
        atributos=Atributos(
            fuerza=10,
            destreza=16,
            constitucion=14,
            inteligencia=12,
            sabiduria=14,
            carisma=8,
        ),
        hp_max=21,
        hp_actual=21,
        ca=14,
        bonificador_competencia=2,
        xp=0,
        competencias_habilidades=["sigilo", "percepcion", "juego_de_manos", "c_arcano"],
        competencias_salvaciones=["destreza", "inteligencia"],
        condiciones=[],
        inventario=[],
        notas="",
    )


@pytest.fixture
def gestor_con_ficha(tmp_path: Path) -> tuple[GestorEstado, Ficha, Path]:
    gestor = GestorEstado(tmp_path)
    ficha = _crear_ficha_base()
    ruta = gestor.guardar_ficha("camp:test", ficha)
    return gestor, ficha, ruta


class TestRegistroYContrato:
    def test_crear_tools_reglas_devuelve_tres_tools_read_only(
        self, gestor_con_ficha: tuple[GestorEstado, Ficha, Path]
    ) -> None:
        gestor, _, _ = gestor_con_ficha
        tools = crear_tools_reglas(gestor)
        nombres = {t.nombre for t in tools}
        assert nombres == {
            "reglas.prueba_habilidad",
            "reglas.salvacion_atributo",
            "reglas.prueba_generica",
        }
        for tool in tools:
            assert tool.requiere == []
            assert tool.modifica == []
            assert tool.disponible(None) == (True, "")


class TestPruebaHabilidad:
    @pytest.mark.parametrize("habilidad", HABILIDADES_SRD)
    def test_soporta_todas_las_18_habilidades_srd(
        self,
        gestor_con_ficha: tuple[GestorEstado, Ficha, Path],
        habilidad: str,
    ) -> None:
        gestor, ficha, _ = gestor_con_ficha
        tool = crear_tool_prueba_habilidad(gestor)
        res = tool.ejecutar(
            None,
            campaña_id="camp:test",
            personaje_id="pj:lyra",
            habilidad=habilidad,
            cd=12,
            semilla=77,
        )
        assert res.ok is True
        assert res.eventos == []
        esperado = resolver_prueba_habilidad(ficha, habilidad, 12, semilla=77)
        assert res.datos["habilidad"] == esperado.clave
        assert res.datos["atributo"] == HABILIDAD_A_ATRIBUTO[habilidad]
        assert res.datos["total"] == esperado.total
        assert res.datos["exito"] == esperado.exito
        assert res.datos["tirada_elegida"] == esperado.tirada_elegida

    def test_aliases_es_en_y_competencia(
        self, gestor_con_ficha: tuple[GestorEstado, Ficha, Path]
    ) -> None:
        gestor, _, _ = gestor_con_ficha
        tool = crear_tool_prueba_habilidad(gestor)

        r_es = tool.ejecutar(
            None,
            campaña_id="camp:test",
            personaje_id="pj:lyra",
            habilidad="conocimiento arcano",
            cd=10,
            semilla=11,
        )
        r_en = tool.ejecutar(
            None,
            campaña_id="camp:test",
            personaje_id="pj:lyra",
            habilidad="arcana",
            cd=10,
            semilla=11,
        )
        assert r_es.ok is True
        assert r_en.ok is True
        assert r_es.datos["habilidad"] == "c_arcano"
        assert r_es.datos["competente"] is True
        assert r_es.datos["bonificador_competencia"] == 2
        assert r_es.datos["total"] == r_en.datos["total"]

    def test_ventaja_desventaja_y_mod_situacional(
        self, gestor_con_ficha: tuple[GestorEstado, Ficha, Path]
    ) -> None:
        gestor, _, _ = gestor_con_ficha
        tool = crear_tool_prueba_habilidad(gestor)

        r_vent = tool.ejecutar(
            None,
            campaña_id="camp:test",
            personaje_id="pj:lyra",
            habilidad="sigilo",
            cd=15,
            modo="ventaja",
            mod_situacional=2,
            semilla=99,
        )
        assert r_vent.ok is True
        assert len(r_vent.datos["tiradas_d20"]) == 2
        assert r_vent.datos["tirada_elegida"] == max(r_vent.datos["tiradas_d20"])
        assert r_vent.datos["modificador_situacional"] == 2
        assert r_vent.datos["modificador_total"] == 3 + 2 + 2

        r_desv = tool.ejecutar(
            None,
            campaña_id="camp:test",
            personaje_id="pj:lyra",
            habilidad="sigilo",
            cd=15,
            modo="desventaja",
            semilla=99,
        )
        assert r_desv.ok is True
        assert r_desv.datos["tirada_elegida"] == min(r_desv.datos["tiradas_d20"])

    def test_no_muta_ficha_en_disco(
        self, gestor_con_ficha: tuple[GestorEstado, Ficha, Path]
    ) -> None:
        gestor, _, ruta = gestor_con_ficha
        antes = ruta.read_bytes()
        tool = crear_tool_prueba_habilidad(gestor)
        res = tool.ejecutar(
            None,
            campaña_id="camp:test",
            personaje_id="pj:lyra",
            habilidad="percepción",
            cd=12,
            semilla=5,
        )
        assert res.ok is True
        assert ruta.read_bytes() == antes

    def test_errores_validacion(self, gestor_con_ficha: tuple[GestorEstado, Ficha, Path]) -> None:
        gestor, _, _ = gestor_con_ficha
        tool = crear_tool_prueba_habilidad(gestor)

        assert tool.ejecutar(None, personaje_id="pj:lyra", habilidad="sigilo").ok is False
        assert tool.ejecutar(None, campaña_id="camp:test", habilidad="sigilo").ok is False
        assert tool.ejecutar(None, campaña_id="camp:test", personaje_id="pj:lyra").ok is False
        assert (
            tool.ejecutar(
                None,
                campaña_id="camp:test",
                personaje_id="pj:lyra",
                habilidad="inventada",
            ).ok
            is False
        )
        assert (
            tool.ejecutar(
                None,
                campaña_id="camp:test",
                personaje_id="pj:lyra",
                habilidad="sigilo",
                cd=0,
            ).ok
            is False
        )
        assert (
            tool.ejecutar(
                None,
                campaña_id="camp:test",
                personaje_id="pj:lyra",
                habilidad="sigilo",
                modo="suerte",
            ).ok
            is False
        )
        assert (
            tool.ejecutar(
                None,
                campaña_id="camp:test",
                personaje_id="pj:no_existe",
                habilidad="sigilo",
            ).ok
            is False
        )


class TestSalvacionAtributo:
    @pytest.mark.parametrize("atributo", ATRIBUTOS)
    def test_salvacion_todos_los_atributos(
        self,
        gestor_con_ficha: tuple[GestorEstado, Ficha, Path],
        atributo: str,
    ) -> None:
        gestor, ficha, _ = gestor_con_ficha
        tool = crear_tool_salvacion_atributo(gestor)
        res = tool.ejecutar(
            None,
            campaña_id="camp:test",
            personaje_id="pj:lyra",
            atributo=atributo,
            cd=13,
            semilla=31,
        )
        assert res.ok is True
        assert res.eventos == []
        esperado = resolver_salvacion(ficha, atributo, 13, semilla=31)
        assert res.datos["tipo"] == "salvacion"
        assert res.datos["atributo"] == esperado.atributo
        assert res.datos["bonificador_competencia"] == esperado.bonificador_competencia
        assert res.datos["total"] == esperado.total
        assert res.datos["exito"] == esperado.exito

    def test_salvacion_con_tildes_y_competencia(
        self, gestor_con_ficha: tuple[GestorEstado, Ficha, Path]
    ) -> None:
        gestor, _, _ = gestor_con_ficha
        tool = crear_tool_salvacion_atributo(gestor)
        res = tool.ejecutar(
            None,
            campaña_id="camp:test",
            personaje_id="pj:lyra",
            atributo="Sabiduría",
            cd=14,
            semilla=12,
        )
        assert res.ok is True
        assert res.datos["atributo"] == "sabiduria"
        assert res.datos["competente"] is False
        assert res.datos["modificador_atributo"] == 2

        res_des = tool.ejecutar(
            None,
            campaña_id="camp:test",
            personaje_id="pj:lyra",
            atributo="destreza",
            cd=14,
            semilla=12,
        )
        assert res_des.ok is True
        assert res_des.datos["competente"] is True
        assert res_des.datos["bonificador_competencia"] == 2

    def test_salvacion_errores(self, gestor_con_ficha: tuple[GestorEstado, Ficha, Path]) -> None:
        gestor, _, _ = gestor_con_ficha
        tool = crear_tool_salvacion_atributo(gestor)
        assert (
            tool.ejecutar(
                None,
                campaña_id="camp:test",
                personaje_id="pj:lyra",
                atributo="suerte",
            ).ok
            is False
        )
        assert tool.ejecutar(None, campaña_id="camp:test", personaje_id="pj:lyra").ok is False


class TestPruebaGenerica:
    def test_infiere_habilidad_desde_descripcion(
        self, gestor_con_ficha: tuple[GestorEstado, Ficha, Path]
    ) -> None:
        gestor, _, _ = gestor_con_ficha
        tool = crear_tool_prueba_generica(gestor)
        res = tool.ejecutar(
            None,
            campaña_id="camp:test",
            personaje_id="pj:lyra",
            descripcion="Intento forzar la cerradura oxidada",
            cd=14,
            semilla=23,
        )
        assert res.ok is True
        assert res.eventos == []
        assert res.datos["tipo"] == "habilidad"
        assert res.datos["habilidad"] == "juego_de_manos"
        assert res.datos["habilidad_inferida"] == "juego_de_manos"
        assert res.datos["competente"] is True
        assert res.datos["modificador_atributo"] == 3
        assert res.datos["bonificador_competencia"] == 2

    def test_respaldo_en_atributo_cuando_no_infiere_habilidad(
        self, gestor_con_ficha: tuple[GestorEstado, Ficha, Path]
    ) -> None:
        gestor, _, _ = gestor_con_ficha
        tool = crear_tool_prueba_generica(gestor)
        res = tool.ejecutar(
            None,
            campaña_id="camp:test",
            personaje_id="pj:lyra",
            descripcion="Aguantar la respiración bajo el agua turbia",
            atributo="constitución",
            cd=12,
            semilla=44,
        )
        assert res.ok is True
        assert res.datos["tipo"] == "atributo"
        assert res.datos["habilidad"] is None
        assert res.datos["habilidad_inferida"] is None
        assert res.datos["atributo"] == "constitucion"
        assert res.datos["modificador_atributo"] == 2
        assert res.datos["bonificador_competencia"] == 0

    def test_prueba_generica_pura_sin_habilidad_ni_atributo(
        self, gestor_con_ficha: tuple[GestorEstado, Ficha, Path]
    ) -> None:
        gestor, _, _ = gestor_con_ficha
        tool = crear_tool_prueba_generica(gestor)
        res = tool.ejecutar(
            None,
            campaña_id="camp:test",
            personaje_id="pj:lyra",
            descripcion="Probar suerte en la ruleta de la taberna",
            cd=15,
            mod_situacional=1,
            semilla=19,
        )
        assert res.ok is True
        assert res.datos["tipo"] == "generica"
        assert res.datos["clave"] == "generica"
        assert res.datos["atributo"] is None
        assert res.datos["modificador_atributo"] == 0
        assert res.datos["modificador_situacional"] == 1
        assert res.datos["total"] == res.datos["tirada_elegida"] + 1

    def test_errores_prueba_generica(
        self, gestor_con_ficha: tuple[GestorEstado, Ficha, Path]
    ) -> None:
        gestor, _, _ = gestor_con_ficha
        tool = crear_tool_prueba_generica(gestor)
        assert tool.ejecutar(None, campaña_id="camp:test", personaje_id="pj:lyra").ok is False
        assert (
            tool.ejecutar(
                None,
                campaña_id="camp:test",
                personaje_id="pj:lyra",
                descripcion="Algo",
                atributo="carisma_extra",
            ).ok
            is False
        )


class TestPlanificadoresR105:
    @pytest.mark.parametrize(
        ("tool_name", "factory", "args"),
        [
            (
                "reglas.prueba_habilidad",
                crear_planificador_prueba_habilidad,
                {
                    "campaña_id": "camp:test",
                    "personaje_id": "pj:lyra",
                    "habilidad": "sigilo",
                    "cd": 12,
                    "semilla": 7,
                },
            ),
            (
                "reglas.salvacion_atributo",
                crear_planificador_salvacion_atributo,
                {
                    "campaña_id": "camp:test",
                    "personaje_id": "pj:lyra",
                    "atributo": "destreza",
                    "cd": 12,
                    "semilla": 7,
                },
            ),
            (
                "reglas.prueba_generica",
                crear_planificador_prueba_generica,
                {
                    "campaña_id": "camp:test",
                    "personaje_id": "pj:lyra",
                    "descripcion": "Escuchar tras la puerta",
                    "cd": 12,
                    "semilla": 7,
                },
            ),
        ],
    )
    def test_planificadores_producen_plan_no_mutante(
        self,
        gestor_con_ficha: tuple[GestorEstado, Ficha, Path],
        tool_name: str,
        factory: Any,
        args: dict[str, Any],
    ) -> None:
        gestor, _, ruta = gestor_con_ficha
        antes = ruta.read_bytes()
        planificador = factory(gestor)
        ctx = ContextoPlanificacion(campaña_id="camp:test", turno_tx_id="tx:1")
        inv = Invocacion(invocation_id="inv:1", ordinal=0, tool_name=tool_name, args_canonicos=args)
        plan = planificador(ctx, inv)

        assert plan.ok is True
        assert plan.mutante is False
        assert plan.n_efectos_dominio == 0
        assert "total" in plan.tool_result_canonico
        assert ruta.read_bytes() == antes
