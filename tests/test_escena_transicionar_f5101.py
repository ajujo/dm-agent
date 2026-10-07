"""Tests para F5.10.1 — transición básica de escena y elección de ruta.

Cubre: existencia de tool, transiciones a destinos conocidos, destinos desconocidos,
aliases, registro narrativo, no cambia HP/inventario/combate/daño,
regla de prompt, selección contextual, no-regresión de categorías existentes.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.herramientas.escena import (
    _ToolTransicionarEscena,
    crear_tool_transicionar,
    resolver_destino,
)
from tests._escena_runtime_w5 import (
    ORACLE as ORACLE_GUION,
)
from tests._escena_runtime_w5 import (
    configurar_gestor_estructurado,
    guion_fixture_a,
)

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


# -- Tests de existencia y registro ------------------------------------------


class TestToolExiste:
    """Verifica que la tool escena_transicionar existe y está registrada."""

    def test_clase_tool_existe(self) -> None:
        """La clase _ToolTransicionarEscena existe."""
        assert _ToolTransicionarEscena is not None

    def test_fabrica_crea_tool(
        self, gestor_memoria_mock: MagicMock, gestor_estado_mock: MagicMock
    ) -> None:
        """crear_tool_transicionar devuelve una instancia."""
        t = crear_tool_transicionar(gestor_memoria_mock, gestor_estado_mock)
        assert t is not None
        assert isinstance(t, _ToolTransicionarEscena)

    def test_nombre_tool(self, tool: Any) -> None:
        """El nombre de la tool es escena.transicionar."""
        assert tool.nombre == "escena.transicionar"

    def test_descripcion_tool(self, tool: Any) -> None:
        """La descripción menciona transición de escena."""
        assert "transición" in tool.descripcion.lower() or "transicion" in tool.descripcion.lower()

    def test_schema_requeridos(self, tool: Any) -> None:
        """Los campos requeridos son campaña_id, personaje_id, destino."""
        assert set(tool.schema["required"]) == {"campaña_id", "personaje_id", "destino"}

    def test_disponible(self, tool: Any) -> None:
        """La tool siempre está disponible."""
        ok, motivo = tool.disponible(None)
        assert ok is True
        assert motivo == ""


# -- Tests de transición a destinos conocidos ---------------------------------


class TestTransicionDestinosConocidos:
    """Verifica que las transiciones a destinos conocidos devuelven escenas correctas."""

    def _ejecutar(self, tool: Any, destino: str, **kwargs: Any) -> Any:
        defaults = {
            "campaña_id": "campana_demo",
            "personaje_id": "pj:tyr",
            "destino": destino,
        }
        defaults.update(kwargs)
        return tool.ejecutar(None, **defaults)

    def test_pasillo_humedo(self, tool: Any) -> None:
        """Transición a pasillo_humedo devuelve escena con nombre, descripción, opciones y riesgos."""
        r = self._ejecutar(tool, "pasillo_humedo")
        assert r.ok is True
        assert r.datos["destino"] == "pasillo_humedo"
        escena = r.datos["escena"]
        assert escena["id"] == "pasillo_humedo"
        assert escena["nombre"] == "Pasillo húmedo"
        assert len(escena["descripcion"]) > 0
        assert len(escena["opciones"]) >= 2
        assert len(escena["riesgos"]) >= 1
        assert escena["estado"] == "activa"

    def test_tunel_estrecho(self, tool: Any) -> None:
        """Transición a tunel_estrecho devuelve escena específica."""
        r = self._ejecutar(tool, "tunel_estrecho")
        assert r.ok is True
        escena = r.datos["escena"]
        assert escena["id"] == "tunel_estrecho"
        assert escena["nombre"] == "Túnel estrecho"

    def test_escalera_mohosa(self, tool: Any) -> None:
        """Transición a escalera_mohosa devuelve escena específica."""
        r = self._ejecutar(tool, "escalera_mohosa")
        assert r.ok is True
        escena = r.datos["escena"]
        assert escena["id"] == "escalera_mohosa"
        assert escena["nombre"] == "Escalera mohosa"

    def test_cruce_iluminado(self, tool: Any) -> None:
        """Transición a cruce_iluminado devuelve escena específica."""
        r = self._ejecutar(tool, "cruce_iluminado")
        assert r.ok is True
        escena = r.datos["escena"]
        assert escena["id"] == "cruce_iluminado"
        assert escena["nombre"] == "Cruce iluminado"

    def test_sotano(self, tool: Any) -> None:
        """Transición a sotano permite volver."""
        r = self._ejecutar(tool, "sotano")
        assert r.ok is True
        escena = r.datos["escena"]
        assert escena["id"] == "sotano"
        assert escena["nombre"] == "Sótano"

    def test_con_ruta(self, tool: Any) -> None:
        """La ruta se incluye en el resultado."""
        r = self._ejecutar(tool, "pasillo_humedo", ruta="puerta_pesada")
        assert r.ok is True
        assert r.datos["ruta"] == "puerta_pesada"

    def test_con_origen(self, tool: Any) -> None:
        """El origen se incluye en el resultado."""
        r = self._ejecutar(tool, "pasillo_humedo", origen="sotano")
        assert r.ok is True
        assert r.datos["origen"] == "sotano"

    def test_con_enfoque(self, tool: Any) -> None:
        """El enfoque se respeta."""
        r = self._ejecutar(tool, "pasillo_humedo", enfoque="sigiloso")
        assert r.ok is True
        assert r.datos["enfoque"] == "sigiloso"

    def test_cambia_escena_por_defecto(self, tool: Any) -> None:
        """cambia_escena es True por defecto."""
        r = self._ejecutar(tool, "pasillo_humedo")
        assert r.datos["cambia_escena"] is True

    def test_ganchos_incluidos(self, tool: Any) -> None:
        """El resultado incluye ganchos."""
        r = self._ejecutar(tool, "pasillo_humedo")
        assert r.ok is True
        assert "ganchos" in r.datos
        assert len(r.datos["ganchos"]) >= 1


# -- Tests de destino desconocido ---------------------------------------------


class TestDestinoDesconocido:
    """P-18 (REPLACE por autoridad): destino desconocido **falla cerrado**."""

    def _ejecutar(self, tool: Any, destino: str) -> Any:
        return tool.ejecutar(
            None,
            **{
                "campaña_id": "campana_demo",
                "personaje_id": "pj:tyr",
                "destino": destino,
            },
        )

    def test_destino_desconocido_falla(self, tool: Any) -> None:
        """Destino desconocido devuelve ok=False (no escena genérica)."""
        r = self._ejecutar(tool, "habitacion_desconocida")
        assert r.ok is False
        assert r.datos == {}

    def test_destino_desconocido_sin_datos_escena(self, tool: Any) -> None:
        """No hay `datos["escena"]` ni escena genérica."""
        r = self._ejecutar(tool, "habitacion_desconocida")
        assert "escena" not in r.datos
        assert r.errores


# -- Tests de aliases ---------------------------------------------------------


class TestAliasDestino:
    """Verifica que los aliases de destino funcionan correctamente."""

    def test_alias_puerta(self, tool: Any) -> None:
        r = tool.ejecutar(
            None,
            **{
                "campaña_id": "campana_demo",
                "personaje_id": "pj:tyr",
                "destino": "puerta",
            },
        )
        assert r.ok is True
        assert r.datos["destino"] == "pasillo_humedo"

    def test_alias_luz(self, tool: Any) -> None:
        r = tool.ejecutar(
            None,
            **{
                "campaña_id": "campana_demo",
                "personaje_id": "pj:tyr",
                "destino": "luz",
            },
        )
        assert r.ok is True
        assert r.datos["destino"] == "pasillo_humedo"

    def test_alias_tunel(self, tool: Any) -> None:
        r = tool.ejecutar(
            None,
            **{
                "campaña_id": "campana_demo",
                "personaje_id": "pj:tyr",
                "destino": "túnel",
            },
        )
        assert r.ok is True
        assert r.datos["destino"] == "tunel_estrecho"

    def test_alias_escalera(self, tool: Any) -> None:
        r = tool.ejecutar(
            None,
            **{
                "campaña_id": "campana_demo",
                "personaje_id": "pj:tyr",
                "destino": "escalera",
            },
        )
        assert r.ok is True
        assert r.datos["destino"] == "escalera_mohosa"

    def test_alias_sotano(self, tool: Any) -> None:
        r = tool.ejecutar(
            None,
            **{
                "campaña_id": "campana_demo",
                "personaje_id": "pj:tyr",
                "destino": "sótano",
            },
        )
        assert r.ok is True
        assert r.datos["destino"] == "sotano"

    def test_resolver_destino_exacto(self) -> None:
        """`resolver_destino` con ID exacto devuelve el ID."""
        assert resolver_destino(guion_fixture_a(), "pasillo_humedo") == "pasillo_humedo"

    def test_resolver_destino_alias(self) -> None:
        """`resolver_destino` con alias devuelve ID canónico."""
        assert resolver_destino(guion_fixture_a(), "puerta") == "pasillo_humedo"

    def test_resolver_destino_desconocido(self) -> None:
        """`resolver_destino` con destino desconocido devuelve `None` (P-18)."""
        assert resolver_destino(guion_fixture_a(), "lugar_inexistente") is None


# -- Tests de registro narrativo ----------------------------------------------


class TestRegistroNarrativo:
    """Verifica que la transición se registra en la bitácora narrativa."""

    def test_registra_entrada(self, tool: Any, gestor_memoria_mock: MagicMock) -> None:
        """La transición registra una entrada en la memoria narrativa."""
        tool.ejecutar(
            None,
            **{
                "campaña_id": "campana_demo",
                "personaje_id": "pj:tyr",
                "destino": "pasillo_humedo",
            },
        )
        assert gestor_memoria_mock.registrar_entrada.called

    def test_tipo_transicion_escena(self, tool: Any, gestor_memoria_mock: MagicMock) -> None:
        """La entrada registrada tiene tipo 'transicion_escena'."""
        tool.ejecutar(
            None,
            **{
                "campaña_id": "campana_demo",
                "personaje_id": "pj:tyr",
                "destino": "pasillo_humedo",
            },
        )
        entrada = gestor_memoria_mock.registrar_entrada.call_args[0][0]
        assert entrada.tipo == "transicion_escena"

    def test_contiene_origen_y_destino(self, tool: Any, gestor_memoria_mock: MagicMock) -> None:
        """La entrada contiene origen y destino en el contenido."""
        tool.ejecutar(
            None,
            **{
                "campaña_id": "campana_demo",
                "personaje_id": "pj:tyr",
                "destino": "pasillo_humedo",
                "origen": "sotano",
            },
        )
        entrada = gestor_memoria_mock.registrar_entrada.call_args[0][0]
        assert "Pasillo húmedo" in entrada.contenido or "pasillo" in entrada.contenido.lower()


# -- Tests de no-modificación de estado ---------------------------------------


class TestNoModificaEstado:
    """Verifica que la transición no cambia HP, no consume inventario,
    no inicia combate ni aplica daño."""

    def _ejecutar(self, tool: Any, **kwargs: Any) -> Any:
        defaults = {
            "campaña_id": "campana_demo",
            "personaje_id": "pj:tyr",
            "destino": "pasillo_humedo",
        }
        defaults.update(kwargs)
        return tool.ejecutar(None, **defaults)

    def test_no_cambia_hp(self, tool: Any) -> None:
        """La transición no cambia HP."""
        r = self._ejecutar(tool)
        assert r.ok is True
        assert "hp" not in r.datos or r.datos.get("hp_actual") is None

    def test_no_consumo_inventario(self, tool: Any) -> None:
        """La transición no consume inventario."""
        r = self._ejecutar(tool)
        assert r.ok is True
        assert "inventario" not in r.datos or r.datos.get("inventario_consumido") is None

    def test_no_inicia_combate(self, tool: Any) -> None:
        """La transición no inicia combate."""
        r = self._ejecutar(tool)
        assert r.ok is True
        assert "combate" not in r.datos or r.datos.get("combate_iniciado") is None

    def test_no_aplica_dano(self, tool: Any) -> None:
        """La transición no aplica daño."""
        r = self._ejecutar(tool)
        assert r.ok is True
        texto = r.datos.get("resumen", "").lower()
        assert "daño" not in texto and "dano" not in texto

    def test_no_texto_dano_en_escena(self, tool: Any) -> None:
        """La descripción de la escena no contiene daño."""
        r = self._ejecutar(tool)
        assert r.ok is True
        escena = r.datos["escena"]
        texto = (escena["descripcion"] + " " + " ".join(escena.get("opciones", []))).lower()
        for palabra in ["daño", "dano", "herido", "sangra", "golpea"]:
            assert palabra not in texto, f"Escena contiene '{palabra}'"


# -- Tests de validación ------------------------------------------------------


class TestValidacion:
    """Verifica que la tool valida correctamente los argumentos."""

    def _ejecutar(self, tool: Any, **kwargs: Any) -> Any:
        defaults = {
            "campaña_id": "campana_demo",
            "personaje_id": "pj:tyr",
            "destino": "pasillo_humedo",
        }
        defaults.update(kwargs)
        return tool.ejecutar(None, **defaults)

    def test_sin_campaña_id(self, tool: Any) -> None:
        r = self._ejecutar(tool, campaña_id=None)
        assert r.ok is False

    def test_sin_personaje_id(self, tool: Any) -> None:
        r = self._ejecutar(tool, personaje_id=None)
        assert r.ok is False

    def test_sin_destino(self, tool: Any) -> None:
        r = self._ejecutar(tool, destino=None)
        assert r.ok is False

    def test_hp_cero(self, ficha_base: Ficha, gestor_memoria_mock: MagicMock) -> None:
        """Un personaje a 0 HP no puede transicionar."""
        ficha_base.hp_actual = 0
        mock = MagicMock()
        mock.cargar_ficha.return_value = ficha_base
        t = crear_tool_transicionar(gestor_memoria_mock, mock)
        r = t.ejecutar(
            None,
            **{
                "campaña_id": "campana_demo",
                "personaje_id": "pj:tyr",
                "destino": "pasillo_humedo",
            },
        )
        assert r.ok is False


# -- Tests de prompt ----------------------------------------------------------


class TestPromptTransicion:
    """Verifica que el prompt system contiene la regla de F5.10.1."""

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

    def test_contiene_seccion_transiciones(self) -> None:
        assert "Transiciones de escena" in self.prompt_text

    def test_contiene_escena_transicionar(self) -> None:
        assert "escena_transicionar" in self.prompt_text

    def test_distingue_fuerzo_cruzo(self) -> None:
        """El prompt distingue 'fuerzo la puerta' de 'cruzo la puerta'."""
        assert (
            "Fuerzo la puerta" in self.prompt_text or "fuerzo la puerta" in self.prompt_text.lower()
        )
        assert "cruzo la puerta" in self.prompt_text.lower()

    def test_distingue_me_acerco_entro(self) -> None:
        """El prompt distingue 'me acerco al túnel' de 'entro en el túnel'."""
        assert (
            "me acerco al túnel" in self.prompt_text
            or "me acerco al tunel" in self.prompt_text.lower()
        )
        assert (
            "entro en el túnel" in self.prompt_text
            or "entro en el tunel" in self.prompt_text.lower()
        )

    def test_no_inicia_combate(self) -> None:
        """El prompt indica no iniciar combate tras transición."""
        assert (
            "No inicies combate" in self.prompt_text
            or "no inicies combate" in self.prompt_text.lower()
        )

    def test_ofrece_opciones(self) -> None:
        """El prompt indica ofrecer opciones tras transición."""
        assert "opciones" in self.prompt_text.lower()


# -- Tests de selección contextual --------------------------------------------


class TestSeleccionContextualF5101:
    """Tests de selección contextual para transiciones y no-regresión."""

    @pytest.fixture(autouse=True)
    def _importar_seleccion(self) -> None:
        from dm_agent.nucleo import seleccion_tools

        self.st = seleccion_tools

    def test_cruzo_la_puerta(self) -> None:
        """'Cruzo la puerta' expone escena_transicionar."""
        s = self.st.seleccionar_tools_para_turno("Cruzo la puerta.")
        assert s is not None
        assert "escena_transicionar" in s

    def test_entro_en_el_tunel(self) -> None:
        """'Entro en el túnel' expone escena_transicionar."""
        s = self.st.seleccionar_tools_para_turno("Entro en el túnel estrecho.")
        assert s is not None
        assert "escena_transicionar" in s

    def test_subo_la_escalera(self) -> None:
        """'Subo la escalera' expone escena_transicionar."""
        s = self.st.seleccionar_tools_para_turno("Subo la escalera mohosa.")
        assert s is not None
        assert "escena_transicionar" in s

    def test_avanzo_hacia_la_luz(self) -> None:
        """'Avanzo hacia la luz' expone escena_transicionar."""
        s = self.st.seleccionar_tools_para_turno("Avanzo hacia la luz.")
        assert s is not None
        assert "escena_transicionar" in s

    def test_tomo_el_pasillo_izquierda(self) -> None:
        """'Tomo el pasillo de la izquierda' expone escena_transicionar."""
        s = self.st.seleccionar_tools_para_turno("Tomo el pasillo de la izquierda.")
        assert s is not None
        assert "escena_transicionar" in s

    def test_vuelvo_al_sotano(self) -> None:
        """'Vuelvo al sótano' expone escena_transicionar."""
        s = self.st.seleccionar_tools_para_turno("Vuelvo al sótano.")
        assert s is not None
        assert "escena_transicionar" in s

    # -- No-regresión: categorías existentes no afectadas ---------------------

    def test_no_rompe_fuerzo_la_puerta(self) -> None:
        """'Fuerzo la puerta' sigue exponiendo exploracion_tirada_habilidad."""
        s = self.st.seleccionar_tools_para_turno("Fuerzo la puerta.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_no_rompe_me_acerco_en_silencio(self) -> None:
        """'Me acerco en silencio al túnel' sigue exponiendo exploracion_tirada_habilidad."""
        s = self.st.seleccionar_tools_para_turno("Me acerco en silencio al túnel.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_no_rompe_busco_una_salida(self) -> None:
        """'Busco una salida del sótano' sigue exponiendo exploracion_resolver_accion."""
        s = self.st.seleccionar_tools_para_turno("Busco una salida del sótano.")
        assert s is not None
        assert "exploracion_resolver_accion" in s

    def test_no_rompe_escucho_atentamente(self) -> None:
        """'Escucho atentamente' sigue exponiendo exploracion_resolver_accion."""
        s = self.st.seleccionar_tools_para_turno("Escucho atentamente.")
        assert s is not None
        assert "exploracion_resolver_accion" in s

    def test_no_rompe_consumible_inventario(self) -> None:
        """'Uso una poción de mi inventario' no se rompe."""
        s = self.st.seleccionar_tools_para_turno("Uso una poción de mi inventario.")
        assert s is not None
        assert "inventario_usar_consumible_curacion" in s

    def test_no_rompe_ataque(self) -> None:
        """'Ataco a la rata' no se rompe."""
        s = self.st.seleccionar_tools_para_turno("Ataco a la rata.")
        assert s is not None
        assert "combate_atacar_enemigo" in s

    def test_no_rompe_descanso(self) -> None:
        """'Hago un descanso largo' no se rompe."""
        s = self.st.seleccionar_tools_para_turno("Hago un descanso largo.")
        assert s is not None
        assert "hp_xp_aplicar_descanso" in s


# -- Tests de escenas definidas -----------------------------------------------


class TestEscenasDefinidas:
    """Verifica que las escenas definidas tienen la estructura correcta."""

    def test_todas_escenas_tienen_id(self) -> None:
        for id_escena, escena in ESCENAS.items():
            assert escena["id"] == id_escena

    def test_todas_escenas_tienen_nombre(self) -> None:
        for escena in ESCENAS.values():
            assert len(escena["nombre"]) > 0

    def test_todas_escenas_tienen_descripcion(self) -> None:
        for escena in ESCENAS.values():
            assert len(escena["descripcion"]) > 20

    def test_todas_escenas_tienen_opciones(self) -> None:
        for escena in ESCENAS.values():
            assert len(escena["opciones"]) >= 2

    def test_todas_escenas_tienen_riesgos(self) -> None:
        for escena in ESCENAS.values():
            assert "riesgos" in escena

    def test_cinco_escenas(self) -> None:
        """Hay exactamente 8 escenas definidas (F5.10.2 amplía 5 → 8)."""
        assert len(ESCENAS) == 8

    def test_escenas_incluyen_sotano(self) -> None:
        assert "sotano" in ESCENAS

    def test_escenas_incluyen_pasillo_humedo(self) -> None:
        assert "pasillo_humedo" in ESCENAS

    def test_escenas_incluyen_tunel_estrecho(self) -> None:
        assert "tunel_estrecho" in ESCENAS

    def test_escenas_incluyen_escalera_mohosa(self) -> None:
        assert "escalera_mohosa" in ESCENAS

    def test_escenas_incluyen_cruce_iluminado(self) -> None:
        assert "cruce_iluminado" in ESCENAS
