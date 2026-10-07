"""Tests para F5.10.2 — transiciones de escena ampliadas.

Cubre: nuevas zonas (camara_sellada, pozo_seco, biblioteca_derruida),
condiciones_de_acceso evaluadas read-only contra la Ficha, efectos_de_entrada
estructurados/narrativos, y no-regresión de F5.10.1.

No hay cambios de HP/inventario/combate; las condiciones son lectura y los
efectos son solo narrativos.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from dm_agent.esquemas.ficha import Atributos, Ficha, ObjetoInventario
from dm_agent.herramientas.escena import crear_tool_transicionar
from tests._escena_runtime_w5 import ORACLE as ORACLE_GUION
from tests._escena_runtime_w5 import configurar_gestor_estructurado

ESCENAS = ORACLE_GUION["escenas"]

# -- Fixtures -----------------------------------------------------------------


@pytest.fixture
def ficha_base(tmp_path: Path) -> Ficha:
    return Ficha(
        id="pj:tyr",
        nombre="Tyr",
        clase="Guerrero",
        nivel=3,
        raza="Humano",
        trasfondo="Soldado",
        atributos=Atributos(
            fuerza=16,
            destreza=12,
            constitucion=14,
            inteligencia=10,
            sabiduria=12,
            carisma=10,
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


@pytest.fixture
def gestor_estado_mock(ficha_base: Ficha, tmp_path: Path) -> MagicMock:
    mock = MagicMock()
    mock.cargar_ficha.return_value = ficha_base
    configurar_gestor_estructurado(mock)
    return mock


@pytest.fixture
def gestor_memoria_mock() -> MagicMock:
    mock = MagicMock()
    mock.registrar_entrada.return_value = None
    return mock


@pytest.fixture
def tool(gestor_memoria_mock: MagicMock, gestor_estado_mock: MagicMock):
    return crear_tool_transicionar(gestor_memoria_mock, gestor_estado_mock)


# -- Helpers ------------------------------------------------------------------


def _ejecutar(tool: Any, destino: str, **kwargs: Any) -> Any:
    defaults = {
        "campaña_id": "campana_demo",
        "personaje_id": "pj:tyr",
        "destino": destino,
    }
    defaults.update(kwargs)
    return tool.ejecutar(None, **defaults)


# -- Tests de escenas nuevas --------------------------------------------------


class TestEscenasNuevas:
    """Verifica que las 3 zonas nuevas existen con la estructura correcta."""

    NUEVAS = ("camara_sellada", "pozo_seco", "biblioteca_derruida")

    def test_camara_sellada_existe(self) -> None:
        assert "camara_sellada" in ESCENAS
        e = ESCENAS["camara_sellada"]
        assert e["id"] == "camara_sellada"
        assert len(e["nombre"]) > 0
        assert len(e["descripcion"]) > 20
        assert len(e["opciones"]) >= 2
        assert len(e["riesgos"]) >= 1

    def test_pozo_seco_existe(self) -> None:
        assert "pozo_seco" in ESCENAS
        e = ESCENAS["pozo_seco"]
        assert e["id"] == "pozo_seco"
        assert len(e["nombre"]) > 0
        assert len(e["descripcion"]) > 20
        assert len(e["opciones"]) >= 2
        assert len(e["riesgos"]) >= 1

    def test_biblioteca_derruida_existe(self) -> None:
        assert "biblioteca_derruida" in ESCENAS
        e = ESCENAS["biblioteca_derruida"]
        assert e["id"] == "biblioteca_derruida"
        assert len(e["nombre"]) > 0
        assert len(e["descripcion"]) > 20
        assert len(e["opciones"]) >= 2
        assert len(e["riesgos"]) >= 1

    def test_ocho_escenas(self) -> None:
        """F5.10.2 amplía el set a 8 escenas."""
        assert len(ESCENAS) == 8


# -- Tests de estructura de campos --------------------------------------------


class TestEstructuraCampos:
    """Todas las escenas tienen condiciones_de_acceso y efectos_de_entrada presentes."""

    def test_todas_tienen_condiciones_de_acceso(self) -> None:
        for escena in ESCENAS.values():
            assert "condiciones_de_acceso" in escena
            assert isinstance(escena["condiciones_de_acceso"], list)

    def test_todas_tienen_efectos_de_entrada(self) -> None:
        for escena in ESCENAS.values():
            assert "efectos_de_entrada" in escena
            assert isinstance(escena["efectos_de_entrada"], dict)


# -- Tests de condiciones de acceso -------------------------------------------


class TestCondicionesAcceso:
    """Verifica la evaluación read-only de condiciones_de_acceso contra la Ficha."""

    def test_camara_sellada_sin_llave(self, tool: Any, gestor_estado_mock: MagicMock) -> None:
        gestor_estado_mock.cargar_ficha.return_value.inventario = []  # ficha sin llave
        r = _ejecutar(tool, "camara_sellada")
        assert r.ok is False
        assert any("llave" in a for a in (r.errores or []) + (r.avisos or []))

    def test_camara_sellada_con_llave(self, tool: Any, gestor_estado_mock: MagicMock) -> None:
        ficha = gestor_estado_mock.cargar_ficha.return_value
        ficha.inventario = [
            ObjetoInventario(id="obj:llave", nombre="llave_de_la_camara", cantidad=1)
        ]
        r = _ejecutar(tool, "camara_sellada")
        assert r.ok is True
        assert r.datos["destino"] == "camara_sellada"

    def test_biblioteca_derruida_con_atado(self, tool: Any, gestor_estado_mock: MagicMock) -> None:
        ficha = gestor_estado_mock.cargar_ficha.return_value
        ficha.condiciones = ["atado"]
        r = _ejecutar(tool, "biblioteca_derruida")
        assert r.ok is False

    def test_biblioteca_derruida_sin_atado(self, tool: Any, gestor_estado_mock: MagicMock) -> None:
        ficha = gestor_estado_mock.cargar_ficha.return_value
        ficha.condiciones = []
        r = _ejecutar(tool, "biblioteca_derruida")
        assert r.ok is True

    def test_pozo_seco_sin_condiciones(self, tool: Any) -> None:
        """pozo_seco no tiene condiciones de acceso bloqueantes."""
        r = _ejecutar(tool, "pozo_seco")
        assert r.ok is True

    def test_destino_desconocido_falla(self, tool: Any) -> None:
        """P-18 (REPLACE): destino desconocido falla cerrado (no escena genérica)."""
        r = _ejecutar(tool, "habitacion_inexistente")
        assert r.ok is False
        assert r.datos == {}


# -- Tests de efectos de entrada ----------------------------------------------


class TestEfectosEntrada:
    """Verifica los efectos_de_entrada estructurados por zona."""

    def test_camara_sellada_efectos(self, tool: Any, gestor_estado_mock: MagicMock) -> None:
        ficha = gestor_estado_mock.cargar_ficha.return_value
        ficha.inventario = [
            ObjetoInventario(id="obj:llave", nombre="llave_de_la_camara", cantidad=1)
        ]
        r = _ejecutar(tool, "camara_sellada")
        assert r.ok is True
        assert r.datos["escena"]["efectos_de_entrada"] == {
            "cambia_hp": False,
            "requiere_llave": True,
        }

    def test_pozo_seco_efectos(self, tool: Any) -> None:
        r = _ejecutar(tool, "pozo_seco")
        assert r.ok is True
        assert r.datos["escena"]["efectos_de_entrada"] == {
            "cambia_hp": False,
            "pierde_tiempo": True,
        }

    def test_biblioteca_derruida_efectos(self, tool: Any, gestor_estado_mock: MagicMock) -> None:
        ficha = gestor_estado_mock.cargar_ficha.return_value
        ficha.condiciones = []
        r = _ejecutar(tool, "biblioteca_derruida")
        assert r.ok is True
        assert r.datos["escena"]["efectos_de_entrada"] == {
            "cambia_hp": False,
            "revela_peligro": True,
        }

    def test_cambia_hp_siempre_false(self) -> None:
        for escena in ESCENAS.values():
            efectos = escena.get("efectos_de_entrada", {})
            if "cambia_hp" in efectos:
                assert efectos["cambia_hp"] is False

    def test_escenas_existentes_efectos_vacios(self) -> None:
        existentes = (
            "sotano",
            "pasillo_humedo",
            "tunel_estrecho",
            "escalera_mohosa",
            "cruce_iluminado",
        )
        for id_escena in existentes:
            assert ESCENAS[id_escena]["efectos_de_entrada"] == {}


# -- Tests de registro narrativo de efectos -----------------------------------


class TestRegistroEfectos:
    """La entrada narrativa menciona los efectos cuando efectos_de_entrada no está vacío."""

    def test_menciona_efectos_camara(
        self, tool: Any, gestor_memoria_mock: MagicMock, gestor_estado_mock: MagicMock
    ) -> None:
        ficha = gestor_estado_mock.cargar_ficha.return_value
        ficha.inventario = [
            ObjetoInventario(id="obj:llave", nombre="llave_de_la_camara", cantidad=1)
        ]
        _ejecutar(tool, "camara_sellada")
        entrada = gestor_memoria_mock.registrar_entrada.call_args[0][0]
        assert "Efectos de entrada" in entrada.contenido

    def test_no_menciona_efectos_si_vacios(self, tool: Any, gestor_memoria_mock: MagicMock) -> None:
        _ejecutar(tool, "pasillo_humedo")
        entrada = gestor_memoria_mock.registrar_entrada.call_args[0][0]
        assert "Efectos de entrada" not in entrada.contenido


# -- Tests de no-regresión F5.10.1 --------------------------------------------


class TestNoRegresionF5101:
    """Sin cambios de HP/inventario/combate; sin texto de daño en las nuevas zonas."""

    def test_no_cambia_hp(self, tool: Any) -> None:
        r = _ejecutar(tool, "pozo_seco")
        assert r.ok is True
        assert "hp" not in r.datos or r.datos.get("hp_actual") is None

    def test_no_consumo_inventario(self, tool: Any) -> None:
        r = _ejecutar(tool, "pozo_seco")
        assert r.ok is True
        assert "inventario" not in r.datos or r.datos.get("inventario_consumido") is None

    def test_no_inicia_combate(self, tool: Any) -> None:
        r = _ejecutar(tool, "pozo_seco")
        assert r.ok is True
        assert "combate" not in r.datos or r.datos.get("combate_iniciado") is None

    def test_no_texto_dano_en_nuevas(self) -> None:
        nuevas = ("camara_sellada", "pozo_seco", "biblioteca_derruida")
        for id_escena in nuevas:
            escena = ESCENAS[id_escena]
            texto = (escena["descripcion"] + " " + " ".join(escena.get("opciones", []))).lower()
            for palabra in ["daño", "dano", "herido", "sangra", "golpea"]:
                assert palabra not in texto, f"Escena {id_escena} contiene '{palabra}'"


# -- Tests de selección contextual F5.10.2 ------------------------------------


class TestSeleccionContextualF5102:
    """Las frases de transición explícita de las zonas nuevas exponen
    escena_transicionar; las frases puramente exploratorias NO la exponen
    (precisión del patrón F5.10.1) y no pierden sus categorías de exploración."""

    @pytest.fixture(autouse=True)
    def _importar_seleccion(self) -> None:
        from dm_agent.nucleo import seleccion_tools

        self.st = seleccion_tools

    def test_entro_en_la_camara_sellada(self) -> None:
        """'Entro en la cámara sellada.' expone escena_transicionar."""
        s = self.st.seleccionar_tools_para_turno("Entro en la cámara sellada.")
        assert s is not None
        assert "escena_transicionar" in s

    def test_bajo_al_pozo_seco(self) -> None:
        """'Bajo al pozo seco.' expone escena_transicionar."""
        s = self.st.seleccionar_tools_para_turno("Bajo al pozo seco.")
        assert s is not None
        assert "escena_transicionar" in s

    def test_reviso_la_biblioteca_derruida(self) -> None:
        """'Reviso la biblioteca derruida.' expone escena_transicionar."""
        s = self.st.seleccionar_tools_para_turno("Reviso la biblioteca derruida.")
        assert s is not None
        assert "escena_transicionar" in s

    # -- Selección negativa: frases exploratorias no exponen transición --------

    def test_pregunta_por_el_pozo_no_expone_transicion(self) -> None:
        """'¿Qué hay en el pozo?' es una pregunta, no una transición."""
        s = self.st.seleccionar_tools_para_turno("¿Qué hay en el pozo?")
        assert "escena_transicionar" not in (s or set())

    def test_investigo_la_biblioteca_no_expone_transicion(self) -> None:
        """'Investigo la biblioteca' es exploración, no una transición."""
        s = self.st.seleccionar_tools_para_turno("Investigo la biblioteca")
        assert "escena_transicionar" not in (s or set())

    def test_busco_trampas_en_la_biblioteca(self) -> None:
        """'Busco trampas en la biblioteca.' expone exploración, no transición."""
        s = self.st.seleccionar_tools_para_turno("Busco trampas en la biblioteca.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s
        assert "escena_transicionar" not in s

    def test_busco_salida_del_pozo(self) -> None:
        """'Busco una salida del pozo.' expone exploración, no transición."""
        s = self.st.seleccionar_tools_para_turno("Busco una salida del pozo.")
        assert s is not None
        assert "exploracion_resolver_accion" in s
        assert "escena_transicionar" not in s


# -- Tests de prompt F5.10.2 --------------------------------------------------


class TestPromptF5102:
    """El prompt contiene las reglas nuevas de condiciones/efectos y no pierde
    los substrings que exigen los tests de F5.10.1."""

    @pytest.fixture(autouse=True)
    def _cargar_prompt(self) -> None:
        prompt_path = (
            Path(__file__).resolve().parent.parent
            / "src"
            / "dm_agent"
            / "prompts"
            / "system_dm_minimo.md"
        )
        self.prompt_text = prompt_path.read_text(encoding="utf-8")

    def test_contiene_condiciones_de_acceso(self) -> None:
        """El prompt menciona condiciones de acceso."""
        assert (
            "condiciones_de_acceso" in self.prompt_text
            or "condiciones de acceso" in self.prompt_text.lower()
        )

    def test_contiene_efectos_de_entrada(self) -> None:
        """El prompt menciona efectos de entrada."""
        assert (
            "efectos_de_entrada" in self.prompt_text
            or "efectos de entrada" in self.prompt_text.lower()
        )

    # -- No-regresión: substrings F5.10.1 intactos ----------------------------

    def test_mantiene_seccion_transiciones(self) -> None:
        assert "Transiciones de escena" in self.prompt_text

    def test_mantiene_escena_transicionar(self) -> None:
        assert "escena_transicionar" in self.prompt_text

    def test_mantiene_cruzo_la_puerta(self) -> None:
        assert "cruzo la puerta" in self.prompt_text.lower()

    def test_mantiene_me_acerco_al_tunel(self) -> None:
        assert (
            "me acerco al túnel" in self.prompt_text
            or "me acerco al tunel" in self.prompt_text.lower()
        )

    def test_mantiene_no_inicies_combate(self) -> None:
        assert (
            "No inicies combate" in self.prompt_text
            or "no inicies combate" in self.prompt_text.lower()
        )

    def test_mantiene_ofrece_opciones(self) -> None:
        assert "opciones" in self.prompt_text.lower()
