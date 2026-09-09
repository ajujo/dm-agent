"""Tests para F5.9.2b — evitar daño narrativo implícito en fallos de exploración.

Cubre: plantillas sin daño, regla de prompt, selección contextual para "me acerco en silencio",
no regresión de categorías existentes.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.herramientas.exploracion import (
    _seleccionar_plantilla_tirada,
    crear_tool_tirada_habilidad,
)

# -- Palabras prohibidas en fallos (implican daño) ---------------------------
# "daño" aparece en "sin sufrir daño mecánico" → se permite en contexto negativo.
# Las palabras compuestas se verifican primero (más específicas).

PALABRAS_DANO_SIMPLES = {
    "dolor",
    "herido",
    "herida",
    "golpea",
    "golpe",
    "sangra",
    "sangre",
    "lesión",
    "lesiona",
    "se contraen",
}

PALABRAS_DANO_COMPLEJAS = {
    "se hace daño",
    "sufre daño",
    "daño real",
    "daño mecánico",  # solo prohibido si NO está negado ("sin sufrir daño mecánico" está bien)
}

# -- Fixtures -----------------------------------------------------------------


@pytest.fixture
def ficha_base(tmp_path: Path) -> Ficha:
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


# -- Tests de plantillas sin daño --------------------------------------------


class TestPlantillasSinDano:
    """Verifica que las plantillas de fallo y fallo crítico no contienen
    lenguaje que implique daño mecánico o heridas narrativas."""

    def _texto_completo(self, habilidad: str, resultado: str) -> str:
        p = _seleccionar_plantilla_tirada(habilidad, resultado)
        return (p["resumen"] + " " + " ".join(p.get("detalles", []))).lower()

    def _verificar_sin_dano(self, habilidad: str, resultado: str) -> None:
        texto = self._texto_completo(habilidad, resultado)
        for palabra in PALABRAS_DANO_SIMPLES:
            assert palabra not in texto, f"{habilidad}/{resultado} contiene '{palabra}': '{texto}'"
        # "daño" se permite en contexto negativo ("sin sufrir daño mecánico")
        # pero no en afirmativo ("sufre daño", "se hace daño", "daño real")
        for frase in PALABRAS_DANO_COMPLEJAS:
            if frase == "daño mecánico" and "sin sufrir daño mecánico" in texto:
                continue  # negación explícita está bien
            assert frase not in texto, f"{habilidad}/{resultado} contiene '{frase}': '{texto}'"

    # -- Fallo crítico por habilidad --

    def test_atletismo_fallo_critico_sin_dano(self) -> None:
        self._verificar_sin_dano("atletismo", "fallo_critico")

    def test_sigilo_fallo_critico_sin_dano(self) -> None:
        self._verificar_sin_dano("sigilo", "fallo_critico")

    def test_acrobacias_fallo_critico_sin_dano(self) -> None:
        self._verificar_sin_dano("acrobacias", "fallo_critico")

    def test_percepcion_fallo_critico_sin_dano(self) -> None:
        self._verificar_sin_dano("percepcion", "fallo_critico")

    def test_investigacion_fallo_critico_sin_dano(self) -> None:
        self._verificar_sin_dano("investigacion", "fallo_critico")

    def test_supervivencia_fallo_critico_sin_dano(self) -> None:
        self._verificar_sin_dano("supervivencia", "fallo_critico")

    # -- Fallo (no crítico) tampoco debe implicar daño --

    def test_atletismo_fallo_sin_dano(self) -> None:
        self._verificar_sin_dano("atletismo", "fallo")

    def test_sigilo_fallo_sin_dano(self) -> None:
        self._verificar_sin_dano("sigilo", "fallo")

    def test_acrobacias_fallo_sin_dano(self) -> None:
        self._verificar_sin_dano("acrobacias", "fallo")

    def test_percepcion_fallo_sin_dano(self) -> None:
        self._verificar_sin_dano("percepcion", "fallo")

    def test_investigacion_fallo_sin_dano(self) -> None:
        self._verificar_sin_dano("investigacion", "fallo")

    def test_supervivencia_fallo_sin_dano(self) -> None:
        self._verificar_sin_dano("supervivencia", "fallo")

    # -- Contenido positivo: fallos críticos contienen complicaciones no lesivas --

    def test_atletismo_fallo_critico_contiene_complicacion(self) -> None:
        texto = self._texto_completo("atletismo", "fallo_critico")
        assert any(
            p in texto
            for p in ["ruido", "estruendo", "posición", "caer", "caída", "atención", "delata"]
        )

    def test_sigilo_fallo_critico_contiene_complicacion(self) -> None:
        texto = self._texto_completo("sigilo", "fallo_critico")
        assert any(
            p in texto for p in ["ruido", "crujido", "posición", "delata", "atención", "eco"]
        )

    def test_acrobacias_fallo_critico_contiene_complicacion(self) -> None:
        texto = self._texto_completo("acrobacias", "fallo_critico")
        assert any(
            p in texto
            for p in ["retroceder", "ruido", "atención", "posición", "avance", "oportunidad"]
        )

    def test_percepcion_fallo_critico_contiene_complicacion(self) -> None:
        texto = self._texto_completo("percepcion", "fallo_critico")
        assert any(
            p in texto
            for p in ["distrae", "equivocada", "irrelevante", "rastro", "señal", "dirección"]
        )

    def test_investigacion_fallo_critico_contiene_complicacion(self) -> None:
        texto = self._texto_completo("investigacion", "fallo_critico")
        assert any(
            p in texto
            for p in ["errónea", "equivocada", "mal camino", "conclusión", "tiempo", "irrelevante"]
        )

    def test_supervivencia_fallo_critico_contiene_complicacion(self) -> None:
        texto = self._texto_completo("supervivencia", "fallo_critico")
        assert any(
            p in texto
            for p in ["equivocada", "mal camino", "rastro", "dirección", "pista", "objetivo"]
        )


# -- Tests de prompt sin daño automático -------------------------------------


class TestPromptSinDano:
    """Verifica que el prompt system contiene la regla de F5.9.2b."""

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

    def test_contiene_seccion_fallos_sin_dano(self) -> None:
        assert "Fallos de exploración sin daño automático" in self.prompt_text

    def test_contiene_regla_sin_dano_mecanico(self) -> None:
        assert "no causa daño mecánico" in self.prompt_text

    def test_contiene_regla_hp_xp_aplicar_dano(self) -> None:
        """El prompt indica que daño real requiere hp_xp_aplicar_dano."""
        assert "hp_xp_aplicar_dano" in self.prompt_text

    def test_contiene_ejemplo_incorrecto(self) -> None:
        """El prompt incluye ejemplo incorrecto de daño narrativo."""
        assert "Te haces daño al caer" in self.prompt_text

    def test_contiene_ejemplo_correcto(self) -> None:
        """El prompt incluye ejemplo correcto sin daño mecánico."""
        assert "no sufres daño mecánico" in self.prompt_text

    def test_contiene_complicaciones_no_lesivas(self) -> None:
        """El prompt menciona ruido, pérdida de posición, bloqueo, etc."""
        assert "ruido" in self.prompt_text
        assert "pérdida de posición" in self.prompt_text


# -- Tests de ejecución sin daño ---------------------------------------------


class TestToolEjecucionSinDano:
    """Verifica que la tool no produce texto con daño en fallos críticos."""

    def _ejecutar(self, tool: Any, **kwargs) -> Any:
        defaults = {
            "campaña_id": "campaña:prueba",
            "personaje_id": "pj:thalindra",
            "habilidad": "atletismo",
            "accion": "forzar la puerta",
            "semilla": 1,  # nat 1 → fallo crítico
        }
        defaults.update(kwargs)
        return tool.ejecutar(None, **defaults)

    def test_atletismo_fallo_critico_no_dano(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="atletismo", semilla=1)
        assert r.ok is True
        texto = r.datos["resumen"].lower()
        for palabra in PALABRAS_DANO_SIMPLES:
            assert palabra not in texto, f"Atletismo fallo crítico contiene '{palabra}'"
        for frase in PALABRAS_DANO_COMPLEJAS:
            if frase == "daño mecánico" and "sin sufrir daño mecánico" in texto:
                continue
            assert frase not in texto, f"Atletismo fallo crítico contiene '{frase}'"

    def test_sigilo_fallo_critico_no_dano(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="sigilo", semilla=1)
        assert r.ok is True
        texto = r.datos["resumen"].lower()
        for palabra in PALABRAS_DANO_SIMPLES:
            assert palabra not in texto, f"Sigilo fallo crítico contiene '{palabra}'"
        for frase in PALABRAS_DANO_COMPLEJAS:
            if frase == "daño mecánico" and "sin sufrir daño mecánico" in texto:
                continue
            assert frase not in texto, f"Sigilo fallo crítico contiene '{frase}'"

    def test_acrobacias_fallo_critico_no_dano(self, tool: Any) -> None:
        r = self._ejecutar(tool, habilidad="acrobacias", semilla=1)
        assert r.ok is True
        texto = r.datos["resumen"].lower()
        for palabra in PALABRAS_DANO_SIMPLES:
            assert palabra not in texto, f"Acrobacias fallo crítico contiene '{palabra}'"
        for frase in PALABRAS_DANO_COMPLEJAS:
            if frase == "daño mecánico" and "sin sufrir daño mecánico" in texto:
                continue
            assert frase not in texto, f"Acrobacias fallo crítico contiene '{frase}'"

    def test_no_cambia_hp(self, tool: Any) -> None:
        """El fallo crítico no cambia HP."""
        r = self._ejecutar(tool, habilidad="atletismo", semilla=1)
        assert r.ok is True
        assert "hp" not in r.datos or r.datos.get("hp_actual") == 20

    def test_no_consumo_inventario(self, tool: Any) -> None:
        """El fallo crítico no consume inventario."""
        r = self._ejecutar(tool, habilidad="atletismo", semilla=1)
        assert r.ok is True
        assert "inventario" not in r.datos or r.datos.get("inventario_consumido") is None


# -- Tests de selección contextual (F5.9.2b) ---------------------------------


class TestSeleccionContextualF592b:
    """Tests de selección contextual para 'me acerco en silencio' y no-regresión."""

    @pytest.fixture(autouse=True)
    def _importar_seleccion(self) -> None:
        from dm_agent.nucleo import seleccion_tools

        self.st = seleccion_tools

    def test_me_acerco_en_silencio_al_tunel(self) -> None:
        """'Me acerco en silencio al túnel estrecho' expone exploracion_tirada_habilidad."""
        s = self.st.seleccionar_tools_para_turno("Me acerco en silencio al túnel estrecho.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_me_acerco_sigilosamente(self) -> None:
        """'Me acerco sigilosamente al túnel' expone exploracion_tirada_habilidad."""
        s = self.st.seleccionar_tools_para_turno("Me acerco sigilosamente al túnel.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_me_aproximo_en_silencio(self) -> None:
        """'Me aproximo en silencio' expone exploracion_tirada_habilidad."""
        s = self.st.seleccionar_tools_para_turno("Me aproximo en silencio hacia la puerta.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_me_aproximo_sigilosamente(self) -> None:
        """'Me aproximo sigilosamente' expone exploracion_tirada_habilidad."""
        s = self.st.seleccionar_tools_para_turno("Me aproximo sigilosamente a la entrada.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    def test_voy_en_silencio_hacia(self) -> None:
        """'Voy en silencio hacia' expone exploracion_tirada_habilidad."""
        s = self.st.seleccionar_tools_para_turno("Voy en silencio hacia la esquina.")
        assert s is not None
        assert "exploracion_tirada_habilidad" in s

    # -- No-regresión: categorías existentes no afectadas ---------------------

    def test_no_rompe_busco_una_salida(self) -> None:
        """'Busco una salida del sótano' sigue exponiendo exploracion_resolver_accion."""
        s = self.st.seleccionar_tools_para_turno("Busco una salida del sótano.")
        assert s is not None
        assert "exploracion_resolver_accion" in s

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
