"""Tools deterministas de progresión H4 (DM-09).

`progresion.estado` (solo lectura) y `progresion.subir_nivel` (mutante, PLAN ≠ APPLY).

La subida de nivel está bloqueada si existe una aventura en estado `"activa"`,
avanza como máximo +1 nivel por invocación (preservando XP sobrante), y separa
`_calcular_subir_nivel` de APPLY vía `MutadorFicha` / `planificar_subir_nivel`.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from dm_agent.compendio import (
    ContextoVisibilidad,
    MontajeCapa,
    ResolutorCompendio,
    cargar_compendio,
)
from dm_agent.esquemas.aventura import AventuraEstado
from dm_agent.esquemas.catalogo import EntradaConjuro, EntradaRasgo
from dm_agent.esquemas.evento import Evento, crear_evento
from dm_agent.esquemas.ficha import Ficha
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import ErrorEstado, ErrorEstadoNoEncontrado, GestorEstado
from dm_agent.estado.planificacion import ContextoPlanificacion, PlanificadorTool, PlanInvocacion
from dm_agent.estado.transicion import GestorTransiciones, TransicionInterrumpida
from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.planificadores_dominio import plan_dominio, transicion_ficha
from dm_agent.nucleo.mutaciones import MutadorFicha
from dm_agent.personaje.catalogo import cargar_catalogo
from dm_agent.reglas.progresion import (
    ErrorReglasProgresion,
    aplicar_subida_nivel,
    calcular_plan_subida,
    puede_subir_nivel,
    xp_para_nivel,
)

_ACTOR_DM = "dm"
_DADO_GOLPE_DEFECTO = 8
RUTA_COMPENDIO_SRD: Path = Path(__file__).resolve().parents[3] / "compendio" / "srd"


class ToolAbortadaProgresion(RuntimeError):
    """La transición de progresión abortó; el ejecutor la convierte en tool-error."""


@lru_cache(maxsize=4)
def _cargar_resolutor_srd(ruta_compendio: Path) -> ResolutorCompendio:
    return cargar_compendio([MontajeCapa("srd", ruta_compendio)])


@lru_cache(maxsize=1)
def _dados_golpe_por_clase() -> dict[str, int]:
    catalogo = cargar_catalogo()
    mapa: dict[str, int] = {}
    for clase in catalogo.clases:
        mapa[clase.id.strip().lower()] = clase.dado_golpe
        mapa[clase.nombre.strip().lower()] = clase.dado_golpe
    return mapa


def _dado_golpe_de_ficha(ficha: Ficha) -> int:
    mapa = _dados_golpe_por_clase()
    if ficha.clase_id:
        clave = ficha.clase_id.strip().lower()
        if clave in mapa:
            return mapa[clave]
    return mapa.get(ficha.clase.strip().lower(), _DADO_GOLPE_DEFECTO)


def _catalogos_progresion(
    ruta_compendio: Path | None = None,
) -> tuple[tuple[EntradaRasgo, ...], tuple[EntradaConjuro, ...]]:
    ruta = (ruta_compendio or RUTA_COMPENDIO_SRD).resolve()
    resolutor = _cargar_resolutor_srd(ruta)
    ctx = ContextoVisibilidad()
    rasgos = tuple(
        e.contenido
        for e in resolutor.enumerar(namespace="srd", kind="rasgo", ctx=ctx)
        if isinstance(e.contenido, EntradaRasgo)
    )
    conjuros = tuple(
        e.contenido
        for e in resolutor.enumerar(namespace="srd", kind="conjuro", ctx=ctx)
        if isinstance(e.contenido, EntradaConjuro)
    )
    return rasgos, conjuros


def _id_local(valor: str | None) -> str | None:
    if valor is None:
        return None
    limpio = valor.rsplit(":", 1)[-1].strip().lower()
    return limpio or None


def _cargar_ficha(
    gestor: GestorEstado, campaña_id: str | None, personaje_id: str | None
) -> tuple[Ficha | None, ResultadoHerramienta | None]:
    if not campaña_id or not personaje_id:
        return None, ResultadoHerramienta(
            ok=False, errores=["faltan 'campaña_id' y/o 'personaje_id'"]
        )
    if not gestor.existe_campaña(campaña_id):
        return None, ResultadoHerramienta(ok=False, errores=[f"campaña no existe: {campaña_id!r}"])
    try:
        return gestor.cargar_ficha(campaña_id, personaje_id), None
    except ErrorEstadoNoEncontrado:
        return None, ResultadoHerramienta(ok=False, errores=[f"ficha no existe: {personaje_id!r}"])
    except ErrorEstado as e:
        return None, ResultadoHerramienta(ok=False, errores=[f"ficha inválida: {e}"])


def _hay_aventura_activa(gestor: GestorEstado, campaña_id: str) -> bool:
    return any(a.estado is AventuraEstado.ACTIVA for a in gestor.listar_aventuras(campaña_id))


def _calcular_subir_nivel(
    gestor: GestorEstado,
    args: dict[str, Any],
    *,
    nombre: str,
    ruta_compendio: Path | None = None,
) -> tuple[ResultadoHerramienta, Ficha | None, list[Evento]]:
    """Cálculo PURO de `progresion.subir_nivel` (sin escrituras a disco)."""
    ficha, err = _cargar_ficha(gestor, args.get("campaña_id"), args.get("personaje_id"))
    if err:
        return err, None, []
    assert ficha is not None

    campaña_id = str(args["campaña_id"])
    aventura_activa = _hay_aventura_activa(gestor, campaña_id)
    puede, motivo_bloqueo = puede_subir_nivel(ficha, aventura_activa=aventura_activa)
    if not puede:
        return ResultadoHerramienta(ok=False, errores=[motivo_bloqueo]), None, []

    rasgos_cat, conjuros_cat = _catalogos_progresion(ruta_compendio)
    dado_golpe = _dado_golpe_de_ficha(ficha)
    plan = calcular_plan_subida(
        ficha,
        dado_golpe=dado_golpe,
        catalogo_rasgos=rasgos_cat,
        catalogo_conjuros=conjuros_cat,
    )

    rasgo_elegido = _id_local(args.get("rasgo_id"))
    conjuro_elegido = _id_local(args.get("conjuro_id"))
    try:
        actualizada = aplicar_subida_nivel(
            ficha,
            plan,
            rasgo_elegido=rasgo_elegido,
            conjuro_elegido=conjuro_elegido,
        )
    except ErrorReglasProgresion as exc:
        return ResultadoHerramienta(ok=False, errores=[str(exc)]), None, []

    datos: dict[str, Any] = {
        "personaje_id": ficha.id,
        "nivel_anterior": plan.nivel_actual,
        "nivel_nuevo": actualizada.nivel,
        "hp_ganados": plan.hp_ganados,
        "hp_max_nuevo": actualizada.hp_max,
        "bonificador_competencia": actualizada.bonificador_competencia,
        "huecos_conjuro_max": actualizada.huecos_conjuro_max,
        "xp_actual": actualizada.xp,
        "rasgo_elegido": rasgo_elegido,
        "conjuro_elegido": conjuro_elegido,
    }
    evento = crear_evento(
        "nivel_subido",
        actor=_ACTOR_DM,
        objetivo=ficha.id,
        tool=nombre,
        motivo=args.get("motivo"),
        datos=datos,
    )
    return ResultadoHerramienta(ok=True, datos=datos), actualizada, [evento]


class _ToolProgresionBase:
    requiere: list[str] = []
    modifica: list[str] = []
    nombre: str

    def __init__(
        self,
        gestor: GestorEstado,
        registro_eventos: RegistroEventosEstado,
        *,
        transiciones: GestorTransiciones | None = None,
        ruta_compendio: Path | None = None,
    ) -> None:
        self.gestor = gestor
        self.eventos = registro_eventos
        self.ruta_compendio = ruta_compendio
        self._mutar = MutadorFicha(gestor, registro_eventos, transiciones=transiciones)

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""


class _ToolProgresionEstado(_ToolProgresionBase):
    nombre = "progresion.estado"
    descripcion = (
        "Consulta el estado de progresión XP/nivel del personaje, si puede subir "
        "y los candidatos de rasgo/conjuro para el siguiente nivel."
    )
    modifica: list[str] = []
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
        },
        "required": ["campaña_id", "personaje_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        ficha, err = _cargar_ficha(self.gestor, args.get("campaña_id"), args.get("personaje_id"))
        if err:
            return err
        assert ficha is not None

        campaña_id = str(args["campaña_id"])
        aventura_activa = _hay_aventura_activa(self.gestor, campaña_id)
        puede, motivo = puede_subir_nivel(ficha, aventura_activa=aventura_activa)
        xp_sig = xp_para_nivel(ficha.nivel + 1) if ficha.nivel < 10 else None

        plan_dict: dict[str, Any] | None = None
        if ficha.nivel < 10:
            rasgos_cat, conjuros_cat = _catalogos_progresion(self.ruta_compendio)
            plan = calcular_plan_subida(
                ficha,
                dado_golpe=_dado_golpe_de_ficha(ficha),
                catalogo_rasgos=rasgos_cat,
                catalogo_conjuros=conjuros_cat,
            )
            plan_dict = {
                "nivel_objetivo": plan.nivel_objetivo,
                "hp_ganados": plan.hp_ganados,
                "nuevo_hp_max": plan.nuevo_hp_max,
                "nueva_competencia": plan.nueva_competencia,
                "nuevos_huecos_max": plan.nuevos_huecos_max,
                "requiere_elegir_rasgo": plan.requiere_elegir_rasgo,
                "rasgos_candidatos": list(plan.rasgos_candidatos),
                "requiere_elegir_conjuro": plan.requiere_elegir_conjuro,
                "conjuros_candidatos": list(plan.conjuros_candidatos),
            }

        return ResultadoHerramienta(
            ok=True,
            datos={
                "personaje_id": ficha.id,
                "nivel_actual": ficha.nivel,
                "xp_actual": ficha.xp,
                "xp_siguiente_nivel": xp_sig,
                "puede_subir": puede,
                "motivo": motivo,
                "aventura_activa": aventura_activa,
                "subida_nivel_pendiente": ficha.subida_nivel_pendiente,
                "plan_siguiente": plan_dict,
            },
        )


class _ToolProgresionSubirNivel(_ToolProgresionBase):
    nombre = "progresion.subir_nivel"
    descripcion = (
        "Sube exactamente +1 nivel al personaje entre aventuras (bloqueada si hay "
        "aventura activa), actualizando HP, competencia, huecos, rasgo y/o conjuro."
    )
    modifica = ["ficha", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "rasgo_id": {"type": "string"},
            "conjuro_id": {"type": "string"},
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "personaje_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, actualizada, eventos = _calcular_subir_nivel(
            self.gestor,
            args,
            nombre=self.nombre,
            ruta_compendio=self.ruta_compendio,
        )
        if not resultado.ok or actualizada is None:
            return resultado
        try:
            self._mutar.ficha(str(args["campaña_id"]), actualizada, eventos, tool=self.nombre)
        except TransicionInterrumpida as e:
            raise ToolAbortadaProgresion(str(e)) from e
        return resultado


def planificar_subir_nivel(
    gestor: GestorEstado,
    ctx: ContextoPlanificacion,
    inv: Invocacion,
    *,
    ruta_compendio: Path | None = None,
) -> PlanInvocacion:
    """Planificador PURO de `progresion.subir_nivel` (R1-05)."""
    resultado, actualizada, eventos = _calcular_subir_nivel(
        gestor,
        inv.args_canonicos,
        nombre="progresion.subir_nivel",
        ruta_compendio=ruta_compendio,
    )
    if not resultado.ok or actualizada is None:
        return plan_dominio(
            tool=inv.tool_name,
            args_canonicos=inv.args_canonicos,
            ctx=ctx,
            ok=False,
            datos={},
            errores=resultado.errores,
        )
    dominio = transicion_ficha(
        str(inv.args_canonicos["campaña_id"]),
        actualizada,
        tuple(eventos),
        nombre="progresion.subir_nivel",
        argumentos_normalizados=inv.args_canonicos,
    )
    return plan_dominio(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ctx=ctx,
        ok=True,
        datos=resultado.datos,
        errores=[],
        dominios=(dominio,),
    )


def crear_planificador_subir_nivel(gestor: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: planificar_subir_nivel(gestor, ctx, inv)


def crear_tools_progresion(
    gestor: GestorEstado,
    registro_eventos: RegistroEventosEstado,
    *,
    transiciones: GestorTransiciones | None = None,
    ruta_compendio: Path | None = None,
) -> list[Any]:
    """Crea las tools de progresión (`progresion.estado`, `progresion.subir_nivel`)."""
    return [
        _ToolProgresionEstado(
            gestor, registro_eventos, transiciones=transiciones, ruta_compendio=ruta_compendio
        ),
        _ToolProgresionSubirNivel(
            gestor, registro_eventos, transiciones=transiciones, ruta_compendio=ruta_compendio
        ),
    ]
