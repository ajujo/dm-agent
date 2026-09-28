"""Tests de robustez F4.4.1 — /estado y /cerrar tras combate terminado.

Cubre:
- /estado infiere personaje sin combate activo (única ficha, último combate)
- /estado muestra desconocido con varias fichas
- /cerrar fallback sigue funcionando con LLM vacío
- Prompt de cierre contiene estructura obligatoria
- Regresión: /estado con combate activo, /cerrar con combate, /ficha
"""

from __future__ import annotations

import json
from pathlib import Path

from dm_agent.esquemas.combate import CombateNarrativo, EnemigoCombate
from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.llm.cliente import ErrorLLM, RespuestaLLM
from dm_agent.memoria.cierre_sesion import CierreSesionNarrativa
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa
from dm_agent.nucleo.bucle import SesionInteractiva
from dm_agent.persistencia.sesion import Sesion
from dm_agent.prompts import CIERRE_SESION, cargar_prompt

CAMP = "campana_demo"

_CIERRE_OK = """# Resumen

Tyr exploró el sótano y se enfrentó a enemigos.

# Estado final

Tyr: 6/12 HP, sin condiciones.

# Cabos sueltos

- Ninguno.

# Preparación de próxima sesión

Retomar en la entrada del sótano."""


class FakeClienteOk:
    def __init__(self, contenido: str = _CIERRE_OK) -> None:
        self.contenido = contenido

    def chat(self, messages, **kwargs):
        return RespuestaLLM(content=self.contenido)


class FakeClienteFalla:
    def chat(self, messages, **kwargs):
        raise ErrorLLM("endpoint no disponible")


def _crear_config(tmp_path: Path) -> Path:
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
    (config_dir / "modelos.json").write_text(json.dumps({}), encoding="utf-8")
    (config_dir / "proyecto.json").write_text(
        json.dumps(
            {
                "perfil_por_defecto": "rapido",
                "campaña_activa": CAMP,
                "max_iter_turno": 2,
                "memoria": {"inyectar_narrativa": False},
                "rutas": {"storage": str(tmp_path / "storage")},
            }
        ),
        encoding="utf-8",
    )
    return config_dir


def _guardar_ficha(storage: Path, personaje_id: str = "pj:tyr") -> Ficha:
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
        hp_actual=0,
        ca=16,
        bonificador_competencia=2,
        condiciones=[],
    )
    gestor.guardar_ficha(CAMP, ficha)
    return ficha


def _guardar_combate_terminado(storage: Path, personaje_id: str = "pj:tyr") -> CombateNarrativo:
    from dm_agent.estado.combate import GestorCombateNarrativo

    gestor = GestorCombateNarrativo(storage)
    combate = CombateNarrativo(
        id="combate-terminado",
        campaña_id=CAMP,
        personaje_id=personaje_id,
        estado="terminado",
        ronda=3,
        enemigos=[
            EnemigoCombate(
                id="enemigo:rata_1",
                nombre="Rata gigante 1",
                hp_max=11,
                hp_actual=0,
                ca=12,
                estado="derrotado",
            ),
        ],
    )
    gestor.guardar(combate)
    return combate


def _guardar_combate_activo(storage: Path, personaje_id: str = "pj:tyr") -> CombateNarrativo:
    from dm_agent.estado.combate import GestorCombateNarrativo

    gestor = GestorCombateNarrativo(storage)
    combate = CombateNarrativo(
        id="combate-activo",
        campaña_id=CAMP,
        personaje_id=personaje_id,
        estado="activo",
        ronda=2,
        enemigos=[
            EnemigoCombate(
                id="enemigo:goblin_1",
                nombre="Goblin 1",
                hp_max=7,
                hp_actual=3,
                ca=12,
                estado="activo",
            ),
        ],
    )
    gestor.guardar(combate)
    gestor.marcar_activo(combate)
    return combate


def _crear_si_mock(
    tmp_path: Path,
    config_dir: Path,
    storage: Path,
    sesion: Sesion,
    cliente_class=FakeClienteOk,
):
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
    si.sesion = sesion
    si.agente = None

    return si


def _crear_sesion(dir_sesiones: Path, id: str = "sesion-test-001") -> Sesion:
    sesion = Sesion.crear(dir_sesiones, id=id)
    sesion.registrar_usuario("Exploro el sótano húmedo.")
    sesion.registrar_asistente("El sótano está oscuro y húmedo.")
    return sesion


# --- /estado sin combate activo ---


def test_estado_infere_unica_ficha(tmp_path: Path):
    """/estado muestra personaje si la campaña tiene una sola ficha y no hay combate."""
    config_dir = _crear_config(tmp_path)
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "campañas" / CAMP / "fichas").mkdir(parents=True, exist_ok=True)
    (storage / "campañas" / CAMP / "combates").mkdir(parents=True, exist_ok=True)
    (tmp_path / "sesiones").mkdir(parents=True, exist_ok=True)

    _guardar_ficha(storage)
    sesion = _crear_sesion(tmp_path / "sesiones")
    si = _crear_si_mock(tmp_path, config_dir, storage, sesion)

    resultado = si.comando_estado()
    assert "Tyr" in resultado
    assert "pj:tyr" in resultado
    assert "desconocido" not in resultado


def test_estado_infere_ultimo_combate(tmp_path: Path):
    """/estado muestra personaje del último combate aunque esté terminado."""
    config_dir = _crear_config(tmp_path)
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "campañas" / CAMP / "fichas").mkdir(parents=True, exist_ok=True)
    (storage / "campañas" / CAMP / "combates").mkdir(parents=True, exist_ok=True)
    (tmp_path / "sesiones").mkdir(parents=True, exist_ok=True)

    _guardar_ficha(storage)
    _guardar_combate_terminado(storage)
    sesion = _crear_sesion(tmp_path / "sesiones")
    si = _crear_si_mock(tmp_path, config_dir, storage, sesion)

    resultado = si.comando_estado()
    assert "Tyr" in resultado
    assert "pj:tyr" in resultado
    assert "desconocido" not in resultado


def test_estado_desconocido_varias_fichas(tmp_path: Path):
    """/estado muestra desconocido si hay varias fichas y no se puede inferir."""
    config_dir = _crear_config(tmp_path)
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "campañas" / CAMP / "fichas").mkdir(parents=True, exist_ok=True)
    (storage / "campañas" / CAMP / "combates").mkdir(parents=True, exist_ok=True)
    (tmp_path / "sesiones").mkdir(parents=True, exist_ok=True)

    _guardar_ficha(storage, "pj:tyr")
    _guardar_ficha(storage, "pj:thalindra")
    sesion = _crear_sesion(tmp_path / "sesiones")
    si = _crear_si_mock(tmp_path, config_dir, storage, sesion)

    resultado = si.comando_estado()
    assert "desconocido" in resultado


def test_estado_sugerencia_varias_fichas(tmp_path: Path):
    """/estado sugiere /ficha o ficha_listar cuando hay varias fichas."""
    config_dir = _crear_config(tmp_path)
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "campañas" / CAMP / "fichas").mkdir(parents=True, exist_ok=True)
    (storage / "campañas" / CAMP / "combates").mkdir(parents=True, exist_ok=True)
    (tmp_path / "sesiones").mkdir(parents=True, exist_ok=True)

    _guardar_ficha(storage, "pj:tyr")
    _guardar_ficha(storage, "pj:thalindra")
    sesion = _crear_sesion(tmp_path / "sesiones")
    si = _crear_si_mock(tmp_path, config_dir, storage, sesion)

    resultado = si.comando_estado()
    assert "/ficha" in resultado or "ficha_listar" in resultado


# --- Regresión: /estado con combate activo ---


def test_estado_con_combate_activo(tmp_path: Path):
    """/estado muestra personaje y combate cuando hay combate activo."""
    config_dir = _crear_config(tmp_path)
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "campañas" / CAMP / "fichas").mkdir(parents=True, exist_ok=True)
    (storage / "campañas" / CAMP / "combates").mkdir(parents=True, exist_ok=True)
    (tmp_path / "sesiones").mkdir(parents=True, exist_ok=True)

    _guardar_ficha(storage)
    _guardar_combate_activo(storage)
    sesion = _crear_sesion(tmp_path / "sesiones")
    si = _crear_si_mock(tmp_path, config_dir, storage, sesion)

    resultado = si.comando_estado()
    assert "Tyr" in resultado
    assert "pj:tyr" in resultado
    assert "combate-activo" in resultado
    assert "goblin" in resultado


# --- /cerrar fallback ---


def test_cerrar_fallback_llm_falla(tmp_path: Path):
    """/cerrar fallback funciona si el LLM falla."""
    config_dir = _crear_config(tmp_path)
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "campañas" / CAMP / "fichas").mkdir(parents=True, exist_ok=True)
    (storage / "campañas" / CAMP / "combates").mkdir(parents=True, exist_ok=True)
    (tmp_path / "sesiones").mkdir(parents=True, exist_ok=True)

    _guardar_ficha(storage)
    sesion = _crear_sesion(tmp_path / "sesiones")
    si = _crear_si_mock(tmp_path, config_dir, storage, sesion, FakeClienteFalla)

    resultado = si.cerrar_sesion()
    assert "fallback" in resultado.lower()
    assert "No se pudo generar resumen LLM" in resultado
    assert "Puedes continuar con" in resultado


def test_cerrar_fallback_sugerencia_util(tmp_path: Path):
    """El fallback incluye sugerencia de comandos útiles."""
    config_dir = _crear_config(tmp_path)
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "campañas" / CAMP / "fichas").mkdir(parents=True, exist_ok=True)
    (storage / "campañas" / CAMP / "combates").mkdir(parents=True, exist_ok=True)
    (tmp_path / "sesiones").mkdir(parents=True, exist_ok=True)

    _guardar_ficha(storage)
    sesion = _crear_sesion(tmp_path / "sesiones")
    si = _crear_si_mock(tmp_path, config_dir, storage, sesion, FakeClienteFalla)

    resultado = si.cerrar_sesion()
    assert "/estado" in resultado
    assert "/ficha" in resultado


# --- Prompt de cierre ---


def test_prompt_cierre_contiene_estructura_obligatoria():
    """El prompt de cierre contiene instrucciones de estructura obligatoria."""
    prompt = cargar_prompt(CIERRE_SESION)
    assert "# Resumen" in prompt
    assert "# Estado final" in prompt
    assert "# Cabos sueltos" in prompt
    assert "# Preparación de próxima sesión" in prompt
    assert "obligatoria" in prompt.lower() or "siempre" in prompt.lower()


def test_prompt_cierre_prohibe_combate_inventado():
    """El prompt prohíbe inventar combate si no hay combate activo."""
    prompt = cargar_prompt(CIERRE_SESION)
    assert "no inventes" in prompt.lower() or "no invente" in prompt.lower()


# --- Regresión: /cerrar con combate activo ---


def test_cerrar_con_combate_activo(tmp_path: Path):
    """/cerrar funciona con combate activo e incluye estado de enemigos."""
    config_dir = _crear_config(tmp_path)
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "campañas" / CAMP / "fichas").mkdir(parents=True, exist_ok=True)
    (storage / "campañas" / CAMP / "combates").mkdir(parents=True, exist_ok=True)
    (tmp_path / "sesiones").mkdir(parents=True, exist_ok=True)

    _guardar_ficha(storage)
    _guardar_combate_activo(storage)
    sesion = _crear_sesion(tmp_path / "sesiones")
    si = _crear_si_mock(tmp_path, config_dir, storage, sesion)

    resultado = si.cerrar_sesion()
    assert "[cierre de sesión]" in resultado
    assert "Combate activo: sí" in resultado
    assert "Goblin" in resultado


# --- Regresión: /ficha ---


def test_ficha_con_combate_activo(tmp_path: Path):
    """/ficha funciona con combate activo."""
    config_dir = _crear_config(tmp_path)
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "campañas" / CAMP / "fichas").mkdir(parents=True, exist_ok=True)
    (storage / "campañas" / CAMP / "combates").mkdir(parents=True, exist_ok=True)
    (tmp_path / "sesiones").mkdir(parents=True, exist_ok=True)

    _guardar_ficha(storage)
    _guardar_combate_activo(storage)
    sesion = _crear_sesion(tmp_path / "sesiones")
    si = _crear_si_mock(tmp_path, config_dir, storage, sesion)

    resultado = si.comando_ficha()
    assert "ok=True" in resultado
    assert "Tyr" in resultado


def test_ficha_sin_combate_unica_ficha(tmp_path: Path):
    """/ficha funciona sin combate activo cuando hay una sola ficha."""
    config_dir = _crear_config(tmp_path)
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "campañas" / CAMP / "fichas").mkdir(parents=True, exist_ok=True)
    (storage / "campañas" / CAMP / "combates").mkdir(parents=True, exist_ok=True)
    (tmp_path / "sesiones").mkdir(parents=True, exist_ok=True)

    _guardar_ficha(storage)
    sesion = _crear_sesion(tmp_path / "sesiones")
    si = _crear_si_mock(tmp_path, config_dir, storage, sesion)

    resultado = si.comando_ficha()
    assert "ok=True" in resultado
    assert "Tyr" in resultado
