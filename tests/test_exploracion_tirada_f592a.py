"""Tests para F5.9.2a — disciplina narrativa tras tiradas de exploración.

Cubre: reglas de transición en prompt, plantillas específicas por habilidad,
selección contextual para búsqueda de salidas, no regresión de categorías existentes.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.herramientas.exploracion import (
    PLANTILLAS_TIRADA_HABILIDAD,
    _seleccionar_plantilla_tirada,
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


# -- Tests de disciplina de transición en prompt -----------------------------


class TestPromptTransicion:
    """Verifica que el prompt system contiene las reglas de F5.9.2a."""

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

    def test_contiene_seccion_disciplina_transicion(self) -> None:
        assert "Disciplina de transición en exploración" in self.prompt_text

    def test_contiene_no_avanzar_automáticamente(self) -> None:
        assert "No avances automáticamente al personaje a una nueva zona" in self.prompt_text

    def test_contiene_ejemplo_fuerzo_la_puerta(self) -> None:
        """El prompt menciona que 'fuerzo la puerta' no implica cruzar."""
        assert "fuerzo la puerta" in self.prompt_text
        assert "no que el personaje cruza" in self.prompt_text

    def test_contiene_ejemplo_subo_escalera(self) -> None:
        """El prompt menciona que subir escalera no implica saltar a nueva sala."""
        assert "subo la escalera" in self.prompt_text
        assert "no saltar a una nueva sala" in self.prompt_text

    def test_contiene_ejemplo_tunel_silencio(self) -> None:
        """El prompt menciona que acercarse al túnel no implica atravesarlo."""
        assert "no que atraviesa todo el túnel" in self.prompt_text

    def test_contiene_ejemplo_escucha_detrás_puerta(self) -> None:
        """El prompt menciona que escuchar no implica abrir puerta."""
        assert "no abras la puerta" in self.prompt_text

    def test_contiene_regla_exito_no_decision(self) -> None:
        """El prompt contiene la regla de que éxito no implica decisión adicional."""
        assert (
            "No conviertas un éxito de tirada en una decisión adicional del jugador"
            in self.prompt_text
        )

    def test_contiene_ofrecer_opciones(self) -> None:
        """El prompt indica ofrecer opciones de continuación."""
        assert "ofrece 2-4 opciones claras de continuación" in self.prompt_text


# -- Tests de plantillas específicas por habilidad ----------------------------


class TestPlantillasPorHabilidad:
    """Verifica que las plantillas narrativas son específicas por habilidad
    y no usan textos genéricos como 'trabajo duro'."""

    def test_estructura_por_habilidad(self) -> None:
        """La estructura es {habilidad: {resultado: [plantillas]}}."""
        for h in (
            "atletismo",
            "sigilo",
            "acrobacias",
            "percepcion",
            "investigacion",
            "supervivencia",
        ):
            assert h in PLANTILLAS_TIRADA_HABILIDAD
            for r in ("exito_critico", "exito", "fallo", "fallo_critico"):
                assert r in PLANTILLAS_TIRADA_HABILIDAD[h]

    def test_sigilo_no_texto_generico_trabajo_duro(self) -> None:
        """Sigilo no devuelve texto genérico tipo 'trabajo duro' como resumen principal."""
        p = _seleccionar_plantilla_tirada("sigilo", "exito")
        resumen_bajo = p["resumen"].lower()
        assert "trabajo duro" not in resumen_bajo
        # Debe contener palabras relacionadas con sigilo
        assert any(
            palabra in resumen_bajo
            for palabra in ["silencio", "respiración", "peso", "piedra", "avanza", "suelo"]
        )

    def test_sigilo_contiene_palabras_de_sigilo(self) -> None:
        """Sigilo contiene palabras relacionadas con silencio y movimiento sigiloso."""
        p = _seleccionar_plantilla_tirada("sigilo", "exito")
        texto = p["resumen"].lower() + " ".join(p.get("detalles", [])).lower()
        assert any(
            palabra in texto
            for palabra in ["silencio", "respiración", "peso", "piedra", "suelo", "cruje"]
        )

    def test_atletismo_contiene_esfuerzo_fisico(self) -> None:
        """Atletismo devuelve texto relacionado con esfuerzo físico."""
        p = _seleccionar_plantilla_tirada("atletismo", "exito")
        texto = p["resumen"].lower() + " ".join(p.get("detalles", [])).lower()
        assert any(
            palabra in texto
            for palabra in [
                "empuja",
                "fuerza",
                "músculo",
                "espalda",
                "pierna",
                "hombro",
                "resistencia",
            ]
        )

    def test_percepcion_contiene_sentidos(self) -> None:
        """Percepción devuelve texto relacionado con sentidos/escucha/observación."""
        p = _seleccionar_plantilla_tirada("percepcion", "exito")
        texto = p["resumen"].lower() + " ".join(p.get("detalles", [])).lower()
        assert any(
            palabra in texto
            for palabra in ["escucha", "observa", "sentido", "detecta", "ruido", "señal", "inmóvil"]
        )

    def test_investigacion_contiene_examinar(self) -> None:
        """Investigación devuelve texto relacionado con examinar/deducir."""
        p = _seleccionar_plantilla_tirada("investigacion", "exito")
        texto = p["resumen"].lower() + " ".join(p.get("detalles", [])).lower()
        assert any(
            palabra in texto
            for palabra in [
                "examina",
                "deducir",
                "detalle",
                "patrón",
                "marca",
                "superficie",
                "inspección",
            ]
        )

    def test_supervivencia_contiene_rastros(self) -> None:
        """Supervivencia devuelve texto relacionado con rastros/terreno/señales."""
        p = _seleccionar_plantilla_tirada("supervivencia", "exito")
        texto = p["resumen"].lower() + " ".join(p.get("detalles", [])).lower()
        assert any(
            palabra in texto
            for palabra in [
                "rastro",
                "terreno",
                "señal",
                "humedad",
                "olor",
                "huella",
                "viento",
                "vegetación",
            ]
        )

    def test_acrobacias_contiene_equilibrio(self) -> None:
        """Acrobacias devuelve texto relacionado con equilibrio/coordinación."""
        p = _seleccionar_plantilla_tirada("acrobacias", "exito")
        texto = p["resumen"].lower() + " ".join(p.get("detalles", [])).lower()
        assert any(
            palabra in texto
            for palabra in ["equilibrio", "coordinación", "apoyo", "peso", "brazo", "movimiento"]
        )

    def test_cada_habilidad_tiene_textos_unicos(self) -> None:
        """Las plantillas de cada habilidad son distintas entre sí."""
        resúmenes_por_habilidad = {}
        for h in PLANTILLAS_TIRADA_HABILIDAD:
            p = _seleccionar_plantilla_tirada(h, "exito")
            resúmenes_por_habilidad[h] = p["resumen"]
        # Todos los resúmenes deben ser únicos
        assert len(set(resúmenes_por_habilidad.values())) == len(resúmenes_por_habilidad)

    def test_fallback_habilidad_desconocida(self) -> None:
        """Una habilidad desconocida cae en el fallback (atletismo)."""
        p = _seleccionar_plantilla_tirada("habilidad_inexistente", "exito")
        assert "resumen" in p
        assert "detalles" in p

    def test_fallback_resultado_desconocido(self) -> None:
        """Un resultado desconocido cae en 'fallo' de la habilidad."""
        p = _seleccionar_plantilla_tirada("sigilo", "resultado_inexistente")
        assert "resumen" in p


# -- Tests de ejecución con plantillas específicas ---------------------------


class TestToolPlantillasEspecificas:
    """Verifica que la tool produce textos específicos por habilidad."""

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

    def test_sigilo_resumen_especifico(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="sigilo", accion="moverse en silencio")
        assert r.ok is True
        resumen = r.datos["resumen"].lower()
        assert "trabajo duro" not in resumen

    def test_atletismo_resumen_especifico(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="atletismo", accion="forzar la puerta")
        assert r.ok is True
        texto = r.datos["resumen"].lower()
        assert any(
            palabra in texto
            for palabra in [
                "empuja",
                "fuerza",
                "músculo",
                "espalda",
                "pierna",
                "hombro",
                "resistencia",
            ]
        )

    def test_percepcion_resumen_especifico(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="percepcion", accion="buscar trampas")
        assert r.ok is True
        texto = r.datos["resumen"].lower()
        assert any(
            palabra in texto
            for palabra in ["escucha", "observa", "sentido", "detecta", "ruido", "señal", "inmóvil"]
        )

    def test_investigacion_resumen_especifico(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="investigacion", accion="investigar la pared")
        assert r.ok is True
        texto = r.datos["resumen"].lower()
        assert any(
            palabra in texto
            for palabra in [
                "examina",
                "deducir",
                "detalle",
                "patrón",
                "marca",
                "superficie",
                "inspección",
            ]
        )

    def test_supervivencia_resumen_especifico(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="supervivencia", accion="rastrear huellas")
        assert r.ok is True
        texto = r.datos["resumen"].lower()
        assert any(
            palabra in texto
            for palabra in [
                "rastro",
                "terreno",
                "señal",
                "humedad",
                "olor",
                "huella",
                "viento",
                "vegetación",
            ]
        )

    def test_acrobacias_resumen_especifico(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="acrobacias", accion="escalar la pared")
        assert r.ok is True
        texto = r.datos["resumen"].lower()
        assert any(
            palabra in texto
            for palabra in ["equilibrio", "coordinación", "apoyo", "peso", "brazo", "movimiento"]
        )


# -- Tests de selección contextual (F5.9.2a) ---------------------------------


class TestSeleccionContextualF592a:
    """Tests de selección contextual para búsqueda de salidas y no-regresión."""

    @pytest.fixture(autouse=True)
    def _importar_seleccion(self) -> None:
        from dm_agent.nucleo import seleccion_tools

        self.st = seleccion_tools

    def test_busco_una_salida_del_sotano(self) -> None:
        """'Busco una salida del sótano' expone exploracion_resolver_accion."""
        s = self.st.seleccionar_tools_para_turno("Busco una salida del sótano.")
        assert s is not None
        assert "exploracion_resolver_accion" in s

    def test_por_donde_puedo_salir(self) -> None:
        """'Por dónde puedo salir' expone exploracion_resolver_accion."""
        s = self.st.seleccionar_tools_para_turno("Por dónde puedo salir de aquí?")
        assert s is not None
        assert "exploracion_resolver_accion" in s

    def test_encuentro_alguna_salida(self) -> None:
        """'Encuentro alguna salida' expone exploracion_resolver_accion."""
        s = self.st.seleccionar_tools_para_turno("¿Encuentro alguna salida?")
        assert s is not None
        assert "exploracion_resolver_accion" in s

    def test_busco_salidas(self) -> None:
        """'Busco salidas' expone exploracion_resolver_accion."""
        s = self.st.seleccionar_tools_para_turno("Busco salidas alternativas.")
        assert s is not None
        assert "exploracion_resolver_accion" in s

    def test_buscar_una_salida(self) -> None:
        """'Buscar una salida' expone exploracion_resolver_accion."""
        s = self.st.seleccionar_tools_para_turno("Intento buscar una salida.")
        assert s is not None
        assert "exploracion_resolver_accion" in s

    # -- No-regresión: tiradas de habilidad siguen funcionando ----------------

    def test_no_rompe_fuerzo_la_puerta(self) -> None:
        """'Fuerzo la puerta' sigue exponiendo exploracion_tirada_habilidad."""
        s = self.st.seleccionar_tools_para_turno("Fuerzo la puerta.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_no_rompe_me_muevo_en_silencio(self) -> None:
        """'Me muevo en silencio' sigue exponiendo exploracion_tirada_habilidad."""
        s = self.st.seleccionar_tools_para_turno("Me muevo en silencio.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_no_rompe_subo_la_escalera(self) -> None:
        """'Subo la escalera mohosa' sigue exponiendo exploracion_tirada_habilidad."""
        s = self.st.seleccionar_tools_para_turno("Subo la escalera mohosa.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_no_rompe_investigo_la_pared(self) -> None:
        """'Investigo la pared' sigue exponiendo exploracion_tirada_habilidad."""
        s = self.st.seleccionar_tools_para_turno("Investigo la pared.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_no_rompe_busco_trampas(self) -> None:
        """'Busco trampas' sigue exponiendo exploracion_tirada_habilidad."""
        s = self.st.seleccionar_tools_para_turno("Busco trampas.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_no_rompe_rastreo_las_huellas(self) -> None:
        """'Rastreo las huellas' sigue exponiendo exploracion_tirada_habilidad."""
        s = self.st.seleccionar_tools_para_turno("Rastreo las huellas.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_no_rompe_gateo_por_el_tunel(self) -> None:
        """'Gateo por el túnel' sigue exponiendo exploracion_tirada_habilidad."""
        s = self.st.seleccionar_tools_para_turno("Gateo por el túnel.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_no_rompe_escalo_la_pared(self) -> None:
        """'Escalo la pared' sigue exponiendo exploracion_tirada_habilidad."""
        s = self.st.seleccionar_tools_para_turno("Escalo la pared.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    # -- No-regresión: otras categorías no afectadas -------------------------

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
