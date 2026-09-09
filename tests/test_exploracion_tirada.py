"""Tests para F5.9.2 — tiradas simples de habilidad en exploración.

Cubre: registro de tool, 6 habilidades, mapeo de atributos, DC,
ventaja/desventaja, natural 20/1, modificadores, competencia,
alias, sin cambio de HP, sin consumo de inventario, sin auto-combate,
registro narrativo, selección contextual, reglas de prompt.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.herramientas.exploracion import (
    DC_MAP,
    HABILIDAD_A_ATRIBUTO,
    HABILIDADES,
    _calcular_modificador,
    _calcular_resultado,
    _es_competente,
    _normalizar_habilidad,
    _seleccionar_plantilla_tirada,
    _tirar_d20_con_modificador,
    crear_tool_tirada_habilidad,
)

# -- Fixtures -----------------------------------------------------------------


@pytest.fixture
def ficha_base(tmp_path: Path) -> Ficha:
    """Ficha de prueba con atributos estándar."""
    return Ficha(
        id="pj:thalindra",
        nombre="Thalindra",
        clase="Pícaro",
        nivel=3,
        raza="Humana",
        trasfondo="Criminal",
        atributos=Atributos(
            fuerza=10,
            destreza=16,
            constitucion=14,
            inteligencia=12,
            sabiduria=14,
            carisma=13,
        ),
        hp_max=20,
        hp_actual=20,
        ca=14,
        bonificador_competencia=2,
        xp=0,
        condiciones=[],
        inventario=[],
        notas="",
    )


@pytest.fixture
def gestor_estado_mock(ficha_base: Ficha, tmp_path: Path) -> MagicMock:
    mock = MagicMock()
    mock.cargar_ficha.return_value = ficha_base
    return mock


@pytest.fixture
def gestor_memoria_mock() -> MagicMock:
    mock = MagicMock()
    mock.registrar_entrada.return_value = None
    return mock


@pytest.fixture
def tool(gestor_memoria_mock: MagicMock, gestor_estado_mock: MagicMock):
    return crear_tool_tirada_habilidad(gestor_memoria_mock, gestor_estado_mock)


# -- Tests de constantes y helpers -------------------------------------------


class TestConstantes:
    def test_seis_habilidades(self) -> None:
        assert len(HABILIDADES) == 6
        for h in (
            "percepcion",
            "investigacion",
            "supervivencia",
            "sigilo",
            "atletismo",
            "acrobacias",
        ):
            assert h in HABILIDADES

    def test_mapeo_completo(self) -> None:
        assert len(HABILIDAD_A_ATRIBUTO) == 6
        for h in HABILIDADES:
            assert h in HABILIDAD_A_ATRIBUTO

    def test_mapeo_atributos_correctos(self) -> None:
        assert HABILIDAD_A_ATRIBUTO["percepcion"] == "sabiduria"
        assert HABILIDAD_A_ATRIBUTO["investigacion"] == "inteligencia"
        assert HABILIDAD_A_ATRIBUTO["supervivencia"] == "sabiduria"
        assert HABILIDAD_A_ATRIBUTO["sigilo"] == "destreza"
        assert HABILIDAD_A_ATRIBUTO["acrobacias"] == "destreza"
        assert HABILIDAD_A_ATRIBUTO["atletismo"] == "fuerza"

    def test_dc_map_completo(self) -> None:
        assert DC_MAP == {"facil": 10, "normal": 15, "dificil": 20, "muy_dificil": 25}


class TestNormalizarHabilidad:
    def test_percepcion_con_acento(self) -> None:
        assert _normalizar_habilidad("percepción") == "percepcion"

    def test_investigacion_con_acento(self) -> None:
        assert _normalizar_habilidad("investigación") == "investigacion"

    def test_alias_investigar(self) -> None:
        assert _normalizar_habilidad("investigar") == "investigacion"

    def test_alias_acrobacia(self) -> None:
        assert _normalizar_habilidad("acrobacia") == "acrobacias"

    def test_ya_normalizado(self) -> None:
        assert _normalizar_habilidad("sigilo") == "sigilo"

    def test_mayusculas(self) -> None:
        assert _normalizar_habilidad("SIGILO") == "sigilo"

    def test_espacios_extra(self) -> None:
        assert _normalizar_habilidad("  sigilo  ") == "sigilo"


class TestCalcularModificador:
    def test_valor_10_mod_0(self) -> None:
        assert _calcular_modificador(10) == 0

    def test_valor_16_mod_3(self) -> None:
        assert _calcular_modificador(16) == 3

    def test_valor_8_mod_menos1(self) -> None:
        assert _calcular_modificador(8) == -1

    def test_valor_15_mod_2(self) -> None:
        assert _calcular_modificador(15) == 2

    def test_valor_1_mod_menos5(self) -> None:
        assert _calcular_modificador(1) == -5

    def test_valor_20_mod_5(self) -> None:
        assert _calcular_modificador(20) == 5

    def test_valor_30_mod_10(self) -> None:
        assert _calcular_modificador(30) == 10


class TestTirarD20:
    def test_tirada_normal(self) -> None:
        r = _tirar_d20_con_modificador(modificador=3, semilla=42)
        assert r["total"] == r["dado_base"] + 3
        assert not r["ventaja"]
        assert not r["desventaja"]

    def test_tirada_con_ventaja(self) -> None:
        r = _tirar_d20_con_modificador(modificador=0, ventaja=True, semilla=42)
        assert r["ventaja"] is True
        assert r["desventaja"] is False

    def test_tirada_con_desventaja(self) -> None:
        r = _tirar_d20_con_modificador(modificador=0, desventaja=True, semilla=42)
        assert r["desventaja"] is True
        assert r["ventaja"] is False

    def test_ventaja_y_desventaja_se_cancelan(self) -> None:
        r = _tirar_d20_con_modificador(modificador=0, ventaja=True, desventaja=True, semilla=42)
        assert not r["ventaja"]
        assert not r["desventaja"]

    def test_reproducibilidad_con_semilla(self) -> None:
        r1 = _tirar_d20_con_modificador(modificador=0, semilla=123)
        r2 = _tirar_d20_con_modificador(modificador=0, semilla=123)
        assert r1["dado_base"] == r2["dado_base"]

    def test_modificador_negativo(self) -> None:
        r = _tirar_d20_con_modificador(modificador=-2, semilla=42)
        assert r["total"] == r["dado_base"] - 2


class TestCalcularResultado:
    def test_natural_20_exito_critico(self) -> None:
        assert _calcular_resultado({"dado_base": 20, "total": 23}, dc=20) == "exito_critico"

    def test_natural_1_fallo_critico(self) -> None:
        assert _calcular_resultado({"dado_base": 1, "total": 4}, dc=10) == "fallo_critico"

    def test_total_igual_dc_exito(self) -> None:
        assert _calcular_resultado({"dado_base": 10, "total": 15}, dc=15) == "exito"

    def test_total_mayor_dc_exito(self) -> None:
        assert _calcular_resultado({"dado_base": 15, "total": 20}, dc=15) == "exito"

    def test_total_menor_dc_fallo(self) -> None:
        assert _calcular_resultado({"dado_base": 5, "total": 8}, dc=15) == "fallo"

    def test_natural_20_supera_dc_alto(self) -> None:
        """Natural 20 es exito_critico incluso si total no alcanza DC."""
        assert _calcular_resultado({"dado_base": 20, "total": 15}, dc=20) == "exito_critico"

    def test_natural_1_supera_exito_por_total(self) -> None:
        """Natural 1 es fallo_critico incluso si total alcanzaría DC."""
        assert _calcular_resultado({"dado_base": 1, "total": 20}, dc=15) == "fallo_critico"


class TestEsCompetente:
    def test_sin_campo_competencias(self, ficha_base: Ficha) -> None:
        assert not _es_competente(ficha_base, "sigilo")

    def test_con_competencias_lista(self) -> None:
        ficha_mock = MagicMock(spec=Ficha)
        ficha_mock.competencias = ["sigilo", "atletismo"]
        assert _es_competente(ficha_mock, "sigilo")
        assert not _es_competente(ficha_mock, "percepcion")

    def test_con_competencias_dict(self) -> None:
        ficha_mock = MagicMock(spec=Ficha)
        ficha_mock.competencias = {"sigilo": True, "atletismo": True}
        assert _es_competente(ficha_mock, "sigilo")
        assert not _es_competente(ficha_mock, "percepcion")


class TestPlantillaTirada:
    def test_exito_critico(self) -> None:
        p = _seleccionar_plantilla_tirada("sigilo", "exito_critico")
        assert "resumen" in p
        assert "detalles" in p

    def test_exito(self) -> None:
        p = _seleccionar_plantilla_tirada("atletismo", "exito")
        assert "resumen" in p

    def test_fallo(self) -> None:
        p = _seleccionar_plantilla_tirada("percepcion", "fallo")
        assert "resumen" in p

    def test_fallo_critico(self) -> None:
        p = _seleccionar_plantilla_tirada("investigacion", "fallo_critico")
        assert "resumen" in p

    def test_deterministico(self) -> None:
        p1 = _seleccionar_plantilla_tirada("sigilo", "exito")
        p2 = _seleccionar_plantilla_tirada("sigilo", "exito")
        assert p1["resumen"] == p2["resumen"]


# -- Tests de integración de la tool ------------------------------------------


class TestToolRegistro:
    def test_nombre(self, tool: Any) -> None:
        assert tool.nombre == "exploracion.tirada_habilidad"

    def test_descripcion(self, tool: Any) -> None:
        assert "habilidad" in tool.descripcion.lower()

    def test_schema_requeridos(self, tool: Any) -> None:
        requeridos = tool.schema["required"]
        assert "campaña_id" in requeridos
        assert "personaje_id" in requeridos
        assert "habilidad" in requeridos
        assert "accion" in requeridos

    def test_disponible(self, tool: Any) -> None:
        ok, motivo = tool.disponible(None)
        assert ok is True
        assert motivo == ""


class TestToolEjecucion:
    """Tests de ejecución de la tool."""

    def _ejecutar(self, tool: Any, **kwargs) -> Any:
        defaults = {
            "campaña_id": "campaña:prueba",
            "personaje_id": "pj:thalindra",
            "habilidad": "sigilo",
            "accion": "moverse en silencio",
            "semilla": 42,
        }
        defaults.update(kwargs)
        return tool.ejecutar(None, **defaults)

    def test_ejecucion_exitosa_sigilo(self, tool: Any) -> None:
        r = self._ejecutar(tool)
        assert r.ok is True
        assert r.datos["habilidad"] == "sigilo"
        assert r.datos["atributo"] == "destreza"
        assert r.datos["resultado"] in ("exito_critico", "exito", "fallo", "fallo_critico")

    def test_ejecucion_atletismo(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="atletismo", accion="forzar la puerta")
        assert r.ok is True
        assert r.datos["atributo"] == "fuerza"
        assert r.datos["mod_atributo"] == 0  # fuerza 10

    def test_ejecucion_percepcion(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="percepcion", accion="buscar trampas")
        assert r.ok is True
        assert r.datos["atributo"] == "sabiduria"
        assert r.datos["mod_atributo"] == 2  # sabiduria 14

    def test_ejecucion_investigacion(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="investigacion", accion="investigar la pared")
        assert r.ok is True
        assert r.datos["atributo"] == "inteligencia"
        assert r.datos["mod_atributo"] == 1  # inteligencia 12

    def test_ejecucion_supervivencia(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="supervivencia", accion="rastrear huellas")
        assert r.ok is True
        assert r.datos["atributo"] == "sabiduria"

    def test_ejecucion_acrobacias(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="acrobacias", accion="escalar la pared")
        assert r.ok is True
        assert r.datos["atributo"] == "destreza"
        assert r.datos["mod_atributo"] == 3  # destreza 16

    def test_dc_facil(self, tool: Any) -> None:
        r = self._ejecutar(tool, dificultad="facil")
        assert r.datos["dc"] == 10

    def test_dc_dificil(self, tool: Any) -> None:
        r = self._ejecutar(tool, dificultad="dificil")
        assert r.datos["dc"] == 20

    def test_dc_muy_dificil(self, tool: Any) -> None:
        r = self._ejecutar(tool, dificultad="muy_dificil")
        assert r.datos["dc"] == 25

    def test_dc_por_defecto_normal(self, tool: Any) -> None:
        r = tool.ejecutar(
            None, campaña_id="c", personaje_id="p", habilidad="sigilo", accion="a", semilla=42
        )
        assert r.datos["dc"] == 15

    def test_con_ventaja(self, tool: Any) -> None:
        r = self._ejecutar(tool, ventaja=True)
        assert r.datos["ventaja"] is True

    def test_con_desventaja(self, tool: Any) -> None:
        r = self._ejecutar(tool, desventaja=True)
        assert r.datos["desventaja"] is True

    def test_alias_percepcion(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="percepción", accion="buscar trampas")
        assert r.ok is True
        assert r.datos["habilidad"] == "percepcion"

    def test_alias_investigar(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="investigar", accion="investigar la pared")
        assert r.ok is True
        assert r.datos["habilidad"] == "investigacion"

    def test_alias_acrobacia(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="acrobacia", accion="escalar la pared")
        assert r.ok is True
        assert r.datos["habilidad"] == "acrobacias"

    def test_habilidad_desconocida(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="medicina", accion="curar")
        assert r.ok is False
        assert any("habilidad desconocida" in e for e in r.errores)

    def test_falta_campaña_id(self, tool: Any) -> None:
        r = tool.ejecutar(None, personaje_id="p", habilidad="sigilo", accion="a")
        assert r.ok is False
        assert any("falta campaña_id" in e for e in r.errores)

    def test_falta_personaje_id(self, tool: Any) -> None:
        r = tool.ejecutar(None, campaña_id="c", habilidad="sigilo", accion="a")
        assert r.ok is False
        assert any("falta personaje_id" in e for e in r.errores)

    def test_falta_habilidad(self, tool: Any) -> None:
        r = tool.ejecutar(None, campaña_id="c", personaje_id="p", accion="a")
        assert r.ok is False
        assert any("falta habilidad" in e for e in r.errores)

    def test_no_cambia_hp(self, tool: Any, ficha_base: Ficha) -> None:
        hp_anterior = ficha_base.hp_actual
        self._ejecutar(tool)
        assert ficha_base.hp_actual == hp_anterior

    def test_no_consumo_inventario(self, tool: Any, ficha_base: Ficha) -> None:
        inv_anterior = list(ficha_base.inventario)
        self._ejecutar(tool)
        assert ficha_base.inventario == inv_anterior

    def test_registra_en_bitacora(self, tool: Any, gestor_memoria_mock: MagicMock) -> None:
        self._ejecutar(tool)
        assert gestor_memoria_mock.registrar_entrada.called

    def test_contenido_bitacora_incluye_habilidad(
        self, tool: Any, gestor_memoria_mock: MagicMock
    ) -> None:
        self._ejecutar(tool)
        entrada = gestor_memoria_mock.registrar_entrada.call_args[0][0]
        assert "sigilo" in entrada.contenido.lower()

    def test_tipo_entrada_tirada_habilidad(self, tool: Any, gestor_memoria_mock: MagicMock) -> None:
        self._ejecutar(tool)
        entrada = gestor_memoria_mock.registrar_entrada.call_args[0][0]
        assert entrada.tipo == "tirada_habilidad"

    def test_incluye_resumen_narrativo(self, tool: Any) -> None:
        r = self._ejecutar(tool)
        assert "resumen" in r.datos
        assert isinstance(r.datos["resumen"], str)
        assert len(r.datos["resumen"]) > 0

    def test_incluye_detalles_narrativos(self, tool: Any) -> None:
        r = self._ejecutar(tool)
        assert "detalles" in r.datos
        assert isinstance(r.datos["detalles"], list)
        assert len(r.datos["detalles"]) > 0

    def test_datos_incluyen_todos_los_campos(self, tool: Any) -> None:
        r = self._ejecutar(tool)
        d = r.datos
        for campo in (
            "habilidad",
            "atributo",
            "valor_atributo",
            "mod_atributo",
            "competente",
            "mod_competencia",
            "modificador_total",
            "dificultad",
            "dc",
            "dado_base",
            "total",
            "ventaja",
            "desventaja",
            "resultado",
            "accion",
            "personaje_id",
        ):
            assert campo in d, f"falta campo {campo!r}"

    def test_error_estado_propaga(self, tool: Any, gestor_estado_mock: MagicMock) -> None:
        from dm_agent.estado.gestor import ErrorEstado

        gestor_estado_mock.cargar_ficha.side_effect = ErrorEstado("ficha no encontrada")
        r = self._ejecutar(tool, personaje_id="pj:inexistente")
        assert r.ok is False
        assert any("ficha no encontrada" in e for e in r.errores)


class TestToolCompetencia:
    def test_no_competente_sin_bonus(self, tool: Any) -> None:
        r = tool.ejecutar(
            None,
            campaña_id="c",
            personaje_id="pj:thalindra",
            habilidad="sigilo",
            accion="a",
            semilla=42,
        )
        assert r.datos["competente"] is False
        assert r.datos["mod_competencia"] == 0

    def test_competente_con_bonus(self, tool: Any, gestor_estado_mock: MagicMock) -> None:
        ficha_mock = MagicMock(spec=Ficha)
        ficha_mock.nombre = "Thalindra"
        ficha_mock.atributos = Atributos(
            fuerza=10, destreza=16, constitucion=14, inteligencia=12, sabiduria=14, carisma=13
        )
        ficha_mock.bonificador_competencia = 2
        ficha_mock.competencias = ["sigilo", "atletismo"]
        gestor_estado_mock.cargar_ficha.return_value = ficha_mock
        r = tool.ejecutar(
            None,
            campaña_id="c",
            personaje_id="pj:thalindra",
            habilidad="sigilo",
            accion="a",
            semilla=42,
        )
        assert r.datos["competente"] is True
        assert r.datos["mod_competencia"] == 2
        assert r.datos["modificador_total"] == 5  # mod 3 + comp 2


# -- Tests de selección contextual --------------------------------------------


class TestSeleccionContextual:
    """Tests de selección contextual de tools."""

    @pytest.fixture(autouse=True)
    def _importar_seleccion(self) -> None:
        from dm_agent.nucleo import seleccion_tools

        self.st = seleccion_tools

    def test_fuerzo_la_puerta(self) -> None:
        s = self.st.seleccionar_tools_para_turno("Fuerzo la puerta.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_me_muevo_en_silencio(self) -> None:
        s = self.st.seleccionar_tools_para_turno("Me muevo en silencio.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_investigo_la_pared(self) -> None:
        s = self.st.seleccionar_tools_para_turno("Investigo la pared.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_busco_trampas(self) -> None:
        s = self.st.seleccionar_tools_para_turno("Busco trampas.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_subo_la_escalera(self) -> None:
        s = self.st.seleccionar_tools_para_turno("Subo la escalera mohosa.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_rastreo_las_huellas(self) -> None:
        s = self.st.seleccionar_tools_para_turno("Rastreo las huellas.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_gateo_por_el_tunel(self) -> None:
        s = self.st.seleccionar_tools_para_turno("Gateo por el túnel.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_escalo_la_pared(self) -> None:
        s = self.st.seleccionar_tools_para_turno("Escalo la pared.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_no_rompe_ataque(self) -> None:
        s = self.st.seleccionar_tools_para_turno("Ataco al orco con mi espada.")
        assert s is not None
        assert "combate_atacar_enemigo" in s

    def test_no_rompe_curacion(self) -> None:
        s = self.st.seleccionar_tools_para_turno("Uso una poción de curación sobre Tyr.")
        assert s is not None
        assert "hp_xp_aplicar_curacion" in s

    def test_no_rompe_descanso(self) -> None:
        s = self.st.seleccionar_tools_para_turno("Hago un descanso largo.")
        assert s is not None
        assert "hp_xp_aplicar_descanso" in s

    def test_no_rompe_ficha(self) -> None:
        s = self.st.seleccionar_tools_para_turno("Lee la ficha de Tyr.")
        assert s is not None
        assert "ficha_leer" in s

    def test_no_rompe_inventario(self) -> None:
        s = self.st.seleccionar_tools_para_turno("Mira mi inventario.")
        assert s is not None
        assert "inventario_listar" in s

    def test_exploracion_y_tirada_juntas(self) -> None:
        """Cuando hay palabras de ambas categorías, se exponen ambas."""
        s = self.st.seleccionar_tools_para_turno("Exploro la zona y fuerzo la puerta.")
        assert s is not None
        assert "exploracion_resolver_accion" in s
        assert "exploracion_tirada_habilidad" in s
