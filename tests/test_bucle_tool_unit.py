"""W9 — unidad `TOOL` directa (`/tool`) sobre el coordinador.

Autoridad: kernel R1-05 NK3/NK8.4/NK11.1/NK11.8/NK9; PLAN §W9.
Cubre: `/tool` abre **siempre** un `TOOL` (mute o no), `turno := turno_base`,
apéndices `tool_call`/`tool_result`, COMMIT; FASE 0 antes del BEGIN con cero escrituras
para tool INTERNAL / schema inválido / nombre desconocido.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dm_agent.estado.gestor import GestorEstado
from dm_agent.llm.cliente import RespuestaLLM
from dm_agent.nucleo.agente import AgenteDM
from dm_agent.nucleo.bucle import SesionInteractiva
from dm_agent.nucleo.turno_durable import TurnoDurable
from dm_agent.persistencia.sesion import Sesion
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA


def _ficha(*, hp_actual: int = 0) -> Any:
    from dm_agent.esquemas.ficha import Atributos, Ficha

    return Ficha(
        id="pj:tyr",
        nombre="Tyr",
        clase="Guerrero",
        nivel=3,
        raza="Humano",
        trasfondo="Soldado",
        atributos=Atributos(
            fuerza=16, destreza=12, constitucion=14, inteligencia=10, sabiduria=12, carisma=10
        ),
        hp_max=20,
        hp_actual=hp_actual,
        ca=16,
        bonificador_competencia=2,
        xp=0,
        condiciones=[],
        inventario=[],
        notas="",
    )


class _HerramientaStub:
    def __init__(self, nombre: str, *, capacidad: str = "PUBLIC", schema: Any = None) -> None:
        self.nombre = nombre
        self.descripcion = nombre
        self.schema = schema or {"type": "object"}
        self.requiere: list[str] = []
        self.modifica: list[str] = []
        if capacidad != "PUBLIC":
            self.capacidad = capacidad

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""

    def ejecutar(self, ctx: Any, **args: Any) -> Any:
        raise AssertionError("el APPLY durable no ejecuta la tool real")


def _registro(*extras: _HerramientaStub) -> Any:
    from dm_agent.herramientas.registro import RegistroHerramientas

    reg = RegistroHerramientas()
    reg.campaña_autoridad = CAMPAÑA
    reg.registrar(_HerramientaStub("consecuencia.resolver_caida"))
    for e in extras:
        reg.registrar(e)
    return reg


def _turno(tmp_path: Path, registro: Any) -> TurnoDurable:
    w6.montar_campaña(tmp_path)
    gestor = GestorEstado(tmp_path)
    gestor.guardar_ficha(CAMPAÑA, _ficha(hp_actual=0))
    sesion = Sesion(w6.ruta_s(tmp_path))
    agente = AgenteDM(
        _ClienteNoLlamado(),  # type: ignore[arg-type]
        registro,
        sesion,
        system_prompt="sys",
        campaña_id=CAMPAÑA,
    )
    return TurnoDurable(raiz_storage=tmp_path, campaña_id=CAMPAÑA, gestor=gestor, agente=agente)


class _ClienteNoLlamado:
    def chat(self, messages: Any, **kwargs: Any) -> RespuestaLLM:
        raise AssertionError("/tool no llama al LLM")


def test_tool_abre_unidad_y_commitea_sin_avanzar_turno(tmp_path: Path) -> None:
    turno = _turno(tmp_path, _registro())
    resultado = turno.ejecutar_tool(
        "consecuencia_resolver_caida",
        {"campaña_id": CAMPAÑA, "personaje_id": "pj:tyr", "tipo_preferido": "captura"},
    )
    assert resultado  # hay datos de la consecuencia
    m = GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA)
    assert m.turno == 0  # TOOL no es turno conversacional (turno_base)
    assert not w6.ruta_pending(tmp_path).exists()
    s = w6.ruta_s(tmp_path).read_bytes()
    assert b'"tool_call"' in s and b'"tool_result"' in s
    # narrativa: la consecuencia escribe su entrada N (APPLY por el coordinador)
    assert b"consecuencia" in w6.ruta_n(tmp_path).read_bytes()


def test_tool_internal_rechazada_pre_begin_cero_escrituras(tmp_path: Path) -> None:
    registro = _registro(_HerramientaStub("turno.confirmar", capacidad="INTERNAL"))
    w6.montar_campaña(tmp_path)
    ctx = _FakeCtx(registro)
    motivo = SesionInteractiva._fase0_tool(
        ctx,
        "turno_confirmar",
        {"campaña_id": CAMPAÑA},  # type: ignore[arg-type]
    )
    assert motivo is not None and "no accesible" in motivo
    # Cero escrituras: sin pending, M intacto.
    assert not w6.ruta_pending(tmp_path).exists()


def test_tool_schema_invalido_rechazado_pre_begin(tmp_path: Path) -> None:
    registro = _registro(
        _HerramientaStub(
            "falsa.estricta",
            schema={
                "type": "object",
                "properties": {"x": {"type": "integer"}},
                "required": ["x"],
                "additionalProperties": False,
            },
        )
    )
    w6.montar_campaña(tmp_path)
    ctx = _FakeCtx(registro)
    # `x` es string ⇒ schema inválido ⇒ rechazo pre-BEGIN.
    motivo = SesionInteractiva._fase0_tool(
        ctx,
        "falsa_estricta",
        {"x": "no-entero"},  # type: ignore[arg-type]
    )
    assert motivo is not None
    assert not w6.ruta_pending(tmp_path).exists()


def test_tool_desconocida_rechazada_pre_begin(tmp_path: Path) -> None:
    registro = _registro()
    w6.montar_campaña(tmp_path)
    ctx = _FakeCtx(registro)
    motivo = SesionInteractiva._fase0_tool(
        ctx,
        "no_existe",
        {},  # type: ignore[arg-type]
    )
    assert motivo is not None and "desconocida" in motivo


class _FakeCtx:
    """Mínimo con `registro` para ejercitar la FASE 0 de `/tool` aislada."""

    _fase0_tool = SesionInteractiva._fase0_tool

    def __init__(self, registro: Any) -> None:
        self.registro = registro
