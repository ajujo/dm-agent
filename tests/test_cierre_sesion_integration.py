"""Tests de integración del cierre de sesión (F4.4).

Cubre los escenarios completos de SesionInteractiva.cerrar_sesion():
- Con y sin combate activo
- Con y sin ficha de personaje
- Fallback cuando el LLM falla
- Persistencia del cierre en la bitácora
- Formato de salida estructurado
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dm_agent.esquemas.combate import (
    CombateNarrativo,
    EnemigoCombate,
)
from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.llm.cliente import ErrorLLM, RespuestaLLM
from dm_agent.memoria.cierre_sesion import CierreSesionNarrativa
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa
from dm_agent.nucleo.bucle import SesionInteractiva
from dm_agent.persistencia.sesion import Sesion

CAMP = "campana_demo"

_CIERRE_OK = """# Resumen

Tyr exploró el sótano húmedo y se enfrentó a dos ratas gigantes.
Derrotó a ambas con su espada larga. Queda con 6 de 12 HP.

# Estado final

Tyr: 6/12 HP, sin condiciones. Sin combate activo.

# Cabos sueltos

- Revisar el sótano en busca de más amenazas.
- Decidir si Tyr descansa.

# Preparación de próxima sesión

La siguiente escena puede comenzar con Tyr recuperando el aliento
en la entrada del sótano."""


class FakeClienteOk:
    """Simula un LLM que responde correctamente."""

    def __init__(self, contenido: str = _CIERRE_OK) -> None:
        self.contenido = contenido
        self.llamadas: list[dict] = []

    def chat(self, messages, **kwargs):
        self.llamadas.append({"messages": list(messages), "kwargs": kwargs})
        return RespuestaLLM(content=self.contenido)


class FakeClienteFalla:
    """Simula un LLM que falla."""

    def chat(self, messages, **kwargs):
        raise ErrorLLM("endpoint no disponible")


def _crear_config(tmp_path: Path) -> Path:
    """Crea la estructura de config mínima para SesionInteractiva."""
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / "perfiles.json").write_text(
        json.dumps(
            {
                "rapido": {
                    "base_url": "http://localhost:11434/v1",
                    "modelo": "qwen2.5:14b",
                    "temperatura": 0.7,
                }
            }
        ),
        encoding="utf-8",
    )
    (config_dir / "modelos.json").write_text(
        json.dumps({}),
        encoding="utf-8",
    )
    (config_dir / "proyecto.json").write_text(
        json.dumps(
            {
                "perfil_por_defecto": "rapido",
                "campaña_activa": CAMP,
                "max_iter_turno": 2,
                "memoria": {
                    "inyectar_narrativa": False,
                },
                "rutas": {"storage": str(tmp_path / "storage")},
            }
        ),
        encoding="utf-8",
    )
    return config_dir


def _guardar_ficha(storage: Path, personaje_id: str = "pj:tyr") -> Ficha:
    """Guarda una ficha de personaje en el storage."""
    from dm_agent.estado.gestor import GestorEstado

    gestor = GestorEstado(storage)
    ficha = Ficha(
        id=personaje_id,
        nombre="Tyr",
        clase="Guerrero",
        nivel=1,
        raza="Humano",
        trasfondo="Soldado",
        atributos=Atributos(
            fuerza=16,
            destreza=12,
            constitucion=14,
            inteligencia=10,
            sabiduria=12,
            carisma=8,
        ),
        hp_max=12,
        hp_actual=6,
        ca=16,
        bonificador_competencia=2,
        condiciones=[],
    )
    gestor.guardar_ficha(CAMP, ficha)
    return ficha


def _guardar_combate(storage: Path, personaje_id: str = "pj:tyr") -> CombateNarrativo:
    """Guarda un combate activo en el storage."""
    from dm_agent.estado.combate import GestorCombateNarrativo

    gestor = GestorCombateNarrativo(storage)
    combate = CombateNarrativo(
        id="combate-001",
        campaña_id=CAMP,
        personaje_id=personaje_id,
        estado="activo",
        ronda=2,
        enemigos=[
            EnemigoCombate(
                id="enemigo:rata_1",
                nombre="Rata gigante 1",
                hp_max=11,
                hp_actual=4,
                ca=12,
                estado="activo",
            ),
            EnemigoCombate(
                id="enemigo:rata_2",
                nombre="Rata gigante 2",
                hp_max=11,
                hp_actual=0,
                ca=12,
                estado="derrotado",
            ),
        ],
    )
    gestor.guardar(combate)
    gestor.marcar_activo(combate)
    return combate


def _crear_si_mock(entorno, cliente_class=FakeClienteOk):
    """Crea una SesionInteractiva con cliente mock para tests."""
    from dm_agent.estado.combate import GestorCombateNarrativo
    from dm_agent.estado.eventos import RegistroEventosEstado
    from dm_agent.estado.gestor import GestorEstado
    from dm_agent.herramientas.combate import crear_tools_combate
    from dm_agent.herramientas.dados import crear_tool_dados
    from dm_agent.herramientas.entidades import crear_tools_entidades
    from dm_agent.herramientas.ficha import crear_tools_ficha
    from dm_agent.herramientas.hp_xp import crear_tools_hp_xp
    from dm_agent.herramientas.inventario import crear_tools_inventario
    from dm_agent.herramientas.narrativa import crear_tools_narrativa
    from dm_agent.herramientas.registro import RegistroHerramientas
    from dm_agent.herramientas.resumen import crear_tools_resumen
    from dm_agent.herramientas.sesion import crear_tools_sesion
    from dm_agent.memoria.entidades import GestorEntidadesNarrativas
    from dm_agent.memoria.resumen import ResumidorNarrativo
    from dm_agent.prompts import SYSTEM_DM_MINIMO, cargar_prompt

    tmp_path = entorno["tmp_path"]
    config_dir = entorno["config_dir"]
    storage = entorno["storage"]

    cliente = cliente_class()
    gestor = GestorEstado(storage)
    registro_eventos = RegistroEventosEstado(storage)
    memoria_narrativa = GestorMemoriaNarrativa(storage)
    entidades_narrativas = GestorEntidadesNarrativas(storage)
    combate_gestor = GestorCombateNarrativo(storage)
    resumidor = ResumidorNarrativo(cliente, memoria_narrativa)
    cierre = CierreSesionNarrativa(cliente, memoria_narrativa)
    dir_sesiones = tmp_path / "sesiones"

    registro = RegistroHerramientas()

    # Autoridad de campaña del runtime (W8b) para el binding de despacho.

    registro.campaña_autoridad = CAMP
    registro.registrar(crear_tool_dados())
    for tool in crear_tools_ficha(gestor, registro_eventos):
        registro.registrar(tool)
    for tool in crear_tools_hp_xp(gestor, registro_eventos):
        registro.registrar(tool)
    for tool in crear_tools_inventario(gestor, registro_eventos):
        registro.registrar(tool)
    for tool in crear_tools_narrativa(memoria_narrativa):
        registro.registrar(tool)
    for tool in crear_tools_resumen(resumidor):
        registro.registrar(tool)
    for tool in crear_tools_sesion(cierre, dir_sesiones):
        registro.registrar(tool)
    for tool in crear_tools_entidades(entidades_narrativas, registro_eventos):
        registro.registrar(tool)
    for tool in crear_tools_combate(combate_gestor, registro_eventos, gestor):
        registro.registrar(tool)

    si = object.__new__(SesionInteractiva)
    si.config_dir = config_dir
    si.proyecto = json.loads((config_dir / "proyecto.json").read_text())
    si.perfil = "rapido"
    si.max_iter = 2
    si.debug = False
    si.dir_sesiones = dir_sesiones
    si.cliente = cliente
    si.gestor = gestor
    si.registro_eventos = registro_eventos
    si.memoria_narrativa = memoria_narrativa
    si.entidades_narrativas = entidades_narrativas
    si.combate = combate_gestor
    si.resumidor = resumidor
    si.cierre = cierre
    si.registro = registro
    si.system_prompt = cargar_prompt(SYSTEM_DM_MINIMO)
    si.campaña_id = CAMP
    si.constructor_memoria = None
    si.sesion = entorno["sesion"]
    si.agente = None

    return si, cliente


@pytest.fixture
def entorno_completo(tmp_path: Path):
    """Monta un entorno completo con config, storage, fichas y sesión."""
    config_dir = _crear_config(tmp_path)
    storage = tmp_path / "storage"
    storage.mkdir()

    # Crear estructura de campaña
    (storage / "campañas" / CAMP / "fichas").mkdir(parents=True, exist_ok=True)
    (storage / "campañas" / CAMP / "combates").mkdir(parents=True, exist_ok=True)
    (tmp_path / "sesiones").mkdir(parents=True, exist_ok=True)

    # Guardar ficha
    _guardar_ficha(storage)

    # Crear sesión con contenido
    dir_sesiones = tmp_path / "sesiones"
    sesion = Sesion.crear(dir_sesiones, id="sesion-test-001")
    sesion.registrar_usuario("Exploro el sótano húmedo.")
    sesion.registrar_asistente("El sótano está oscuro y húmedo. Dos ratas gigantes te observan.")
    sesion.registrar_tool_call("dados_tirar", {"dados": "1d20"})
    sesion.registrar_tool_result("dados_tirar", {"resultado": [15]}, ok=True)

    return {
        "tmp_path": tmp_path,
        "config_dir": config_dir,
        "storage": storage,
        "sesion": sesion,
    }


# --- Tests de SesionInteractiva.cerrar_sesion() ---


def test_cerrar_incluye_campana_y_sesion(entorno_completo):
    """/cerrar incluye campaña_id y sesion_id en la salida."""
    si, cliente = _crear_si_mock(entorno_completo)
    resultado = si.cerrar_sesion()
    assert CAMP in resultado
    assert "sesion-test-001" in resultado


def test_cierre_formato_estructurado(entorno_completo):
    """El cierre muestra formato estructurado con [cierre de sesión]."""
    si, _ = _crear_si_mock(entorno_completo)
    resultado = si.cerrar_sesion()
    assert "[cierre de sesión]" in resultado
    assert "Resumen:" in resultado
    assert "Preparación próxima sesión:" in resultado


def test_cierre_incluye_estado_mecanico(entorno_completo):
    """El cierre incluye el estado mecánico del personaje."""
    si, _ = _crear_si_mock(entorno_completo)
    resultado = si.cerrar_sesion()
    assert "Estado mecánico actual" in resultado
    assert "pj:tyr" in resultado


def test_cerrar_sin_combate_activo(entorno_completo):
    """/cerrar funciona sin combate activo."""
    si, _ = _crear_si_mock(entorno_completo)
    resultado = si.cerrar_sesion()
    assert "Combate activo: no" in resultado
    assert "[cierre de sesión]" in resultado


def test_cerrar_con_combate_activo(entorno_completo):
    """/cerrar funciona con combate activo e incluye estado de enemigos."""
    _guardar_combate(entorno_completo["storage"])
    si, _ = _crear_si_mock(entorno_completo)
    resultado = si.cerrar_sesion()
    assert "Combate activo: sí" in resultado
    assert "Rata gigante" in resultado


def test_cerrar_llm_falla_fallback(entorno_completo):
    """/cerrar no rompe si el LLM falla; muestra estado estructurado."""
    si, _ = _crear_si_mock(entorno_completo, FakeClienteFalla)
    resultado = si.cerrar_sesion()
    assert "fallback" in resultado.lower()
    assert "No se pudo generar resumen LLM" in resultado
    assert "Estado mecánico actual" in resultado
    assert CAMP in resultado


def test_cerrar_sin_sesion_activa(entorno_completo):
    """/cerrar devuelve mensaje claro si no hay sesión activa."""
    si, _ = _crear_si_mock(entorno_completo)
    si.sesion = None
    resultado = si.cerrar_sesion()
    assert "No hay sesión activa" in resultado


def test_cerrar_sesion_vacia(entorno_completo):
    """/cerrar devuelve mensaje claro si la sesión no tiene contenido."""
    si, _ = _crear_si_mock(entorno_completo)
    dir_sesiones = entorno_completo["tmp_path"] / "sesiones"
    si.sesion = Sesion.crear(dir_sesiones, id="sesion-vacia")
    resultado = si.cerrar_sesion()
    assert "no tiene contenido" in resultado


def test_cierre_persiste_en_bitacora(entorno_completo):
    """El cierre queda registrado en la bitácora narrativa."""
    si, _ = _crear_si_mock(entorno_completo)
    si.cerrar_sesion()
    entradas = si.memoria_narrativa.listar_entradas(CAMP)
    assert len(entradas) >= 2  # resumen + preparación
    tipos = {e.tipo for e in entradas}
    assert "resumen" in tipos


def test_cierre_fallback_persiste_minimo(entorno_completo):
    """El fallback registra un cierre mínimo en la bitácora."""
    si, _ = _crear_si_mock(entorno_completo, FakeClienteFalla)
    si.cerrar_sesion()
    entradas = si.memoria_narrativa.listar_entradas(CAMP)
    assert len(entradas) >= 1
    assert any(e.origen == "sistema" for e in entradas)


def test_cierre_inyecta_contexto_al_llm(entorno_completo):
    """El contexto mecánico se inyecta en el material enviado al LLM."""
    si, cliente = _crear_si_mock(entorno_completo)
    si.cerrar_sesion()
    assert len(cliente.llamadas) == 1
    ultimo_user = cliente.llamadas[0]["messages"][1]["content"]
    assert "Estado mecánico actual" in ultimo_user


def test_cierre_sin_ficha_no_rompe(tmp_path: Path):
    """/cerrar no rompe si no hay ficha de personaje."""
    config_dir = _crear_config(tmp_path)
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "campañas" / CAMP / "fichas").mkdir(parents=True, exist_ok=True)
    (tmp_path / "sesiones").mkdir(parents=True, exist_ok=True)

    dir_sesiones = tmp_path / "sesiones"
    sesion = Sesion.crear(dir_sesiones, id="sesion-sin-ficha")
    sesion.registrar_usuario("Exploro el bosque.")
    sesion.registrar_asistente("El bosque es denso y silencioso.")

    entorno = {"tmp_path": tmp_path, "config_dir": config_dir, "storage": storage, "sesion": sesion}
    si, _ = _crear_si_mock(entorno)
    resultado = si.cerrar_sesion()
    assert "[cierre de sesión]" in resultado


def test_cierre_con_condiciones(entorno_completo):
    """El cierre incluye condiciones del personaje si existen."""
    from dm_agent.estado.gestor import GestorEstado

    gestor = GestorEstado(entorno_completo["storage"])
    ficha = gestor.cargar_ficha(CAMP, "pj:tyr")
    ficha.condiciones = ["agotado", "herido"]
    gestor.guardar_ficha(CAMP, ficha)

    si, _ = _crear_si_mock(entorno_completo)
    resultado = si.cerrar_sesion()
    assert "agotado" in resultado or "herido" in resultado


# --- F5.7a.2: estado_vital en /cerrar fallback -----------------------------


def test_cierre_muestra_estado_vital_caido_a_0_hp(entorno_completo):
    """F5.7a.2: /cerrar muestra 'Estado vital: caido' cuando HP=0."""
    from dm_agent.estado.gestor import GestorEstado

    gestor = GestorEstado(entorno_completo["storage"])
    ficha = gestor.cargar_ficha(CAMP, "pj:tyr")
    ficha.hp_actual = 0
    ficha.salvaciones_muerte_exitos = 0
    ficha.salvaciones_muerte_fallos = 0
    gestor.guardar_ficha(CAMP, ficha)

    si, _ = _crear_si_mock(entorno_completo)
    resultado = si.cerrar_sesion()
    assert "Estado vital: caido" in resultado
    assert "Salv. muerte: 0✓ / 0✗" in resultado


def test_cierre_muestra_estado_vital_estable_a_0_hp(entorno_completo):
    """F5.7a.2: /cerrar muestra 'Estado vital: estable' cuando HP=0 y 3 exitos."""
    from dm_agent.estado.gestor import GestorEstado

    gestor = GestorEstado(entorno_completo["storage"])
    ficha = gestor.cargar_ficha(CAMP, "pj:tyr")
    ficha.hp_actual = 0
    ficha.salvaciones_muerte_exitos = 3
    ficha.salvaciones_muerte_fallos = 0
    gestor.guardar_ficha(CAMP, ficha)

    si, _ = _crear_si_mock(entorno_completo)
    resultado = si.cerrar_sesion()
    assert "Estado vital: estable" in resultado
    assert "Salv. muerte: 3✓ / 0✗" in resultado


def test_cierre_muestra_estado_vital_moribundo_a_0_hp(entorno_completo):
    """F5.7a.2: /cerrar muestra 'Estado vital: moribundo' cuando HP=0 y 3 fallos."""
    from dm_agent.estado.gestor import GestorEstado

    gestor = GestorEstado(entorno_completo["storage"])
    ficha = gestor.cargar_ficha(CAMP, "pj:tyr")
    ficha.hp_actual = 0
    ficha.salvaciones_muerte_exitos = 0
    ficha.salvaciones_muerte_fallos = 3
    gestor.guardar_ficha(CAMP, ficha)

    si, _ = _crear_si_mock(entorno_completo)
    resultado = si.cerrar_sesion()
    assert "Estado vital: moribundo" in resultado
    assert "Salv. muerte: 0✓ / 3✗" in resultado


def test_cierre_no_muestra_estado_vital_con_hp_positivo(entorno_completo):
    """F5.7a.2: /cerrar no muestra estado vital cuando HP > 0."""
    from dm_agent.estado.gestor import GestorEstado

    gestor = GestorEstado(entorno_completo["storage"])
    ficha = gestor.cargar_ficha(CAMP, "pj:tyr")
    ficha.hp_actual = 6  # HP > 0
    gestor.guardar_ficha(CAMP, ficha)

    si, _ = _crear_si_mock(entorno_completo)
    resultado = si.cerrar_sesion()
    assert "Estado vital:" not in resultado
    assert "Salv. muerte:" not in resultado


# --- F5.7a.3: estado estable persistente ------------------------------------


def test_cierre_muestra_estado_vital_estable_despues_estabilizar(entorno_completo):
    """F5.7a.3: /cerrar muestra 'Estado vital: estable' cuando HP=0 y estabilizado=True."""
    from dm_agent.estado.gestor import GestorEstado

    gestor = GestorEstado(entorno_completo["storage"])
    ficha = gestor.cargar_ficha(CAMP, "pj:tyr")
    ficha.hp_actual = 0
    ficha.salvaciones_muerte_exitos = 0
    ficha.salvaciones_muerte_fallos = 0
    ficha.estabilizado = True
    gestor.guardar_ficha(CAMP, ficha)

    si, _ = _crear_si_mock(entorno_completo)
    resultado = si.cerrar_sesion()
    assert "Estado vital: estable" in resultado
    assert "Salv. muerte: 0✓ / 0✗" in resultado
