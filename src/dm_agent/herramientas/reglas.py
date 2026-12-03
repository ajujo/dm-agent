"""Tools deterministas de solo lectura para pruebas y salvaciones (DM-07).

- ``reglas.prueba_habilidad``: resuelve cualquiera de las 18 habilidades SRD.
- ``reglas.salvacion_atributo``: resuelve tiradas de salvación por atributo.
- ``reglas.prueba_generica``: infiere la habilidad por intención o resuelve una
  prueba genérica/de atributo sin mutar estado ni emitir eventos.

Separa el cálculo puro (``_calcular_*``) de las fábricas de planificadores R1-05
(``crear_planificador_*``).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from typing import Any, Literal

from dm_agent.esquemas.ficha import Ficha
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.gestor import ErrorEstado, GestorEstado
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    PlanificadorTool,
    PlanInvocacion,
    plan_desde_calculo,
)
from dm_agent.herramientas.base import Herramienta, ResultadoHerramienta
from dm_agent.herramientas.dados import (
    ResultadoTirada,
    tirar,
    tirar_desventaja,
    tirar_ventaja,
)
from dm_agent.reglas.habilidades import (
    ATRIBUTOS,
    HABILIDADES_SRD,
    Modo,
    ResultadoPrueba,
    inferir_habilidad,
    modificador_atributo,
    resolver_prueba_habilidad,
    resolver_salvacion,
)

__all__ = [
    "crear_planificador_prueba_generica",
    "crear_planificador_prueba_habilidad",
    "crear_planificador_salvacion_atributo",
    "crear_tool_prueba_generica",
    "crear_tool_prueba_habilidad",
    "crear_tool_salvacion_atributo",
    "crear_tools_reglas",
    "planificar_prueba_generica",
    "planificar_prueba_habilidad",
    "planificar_salvacion_atributo",
]

_MODOS_VALIDOS = frozenset({"normal", "ventaja", "desventaja"})
_CD_POR_DEFECTO = 15


def _normalizar_clave(texto: str) -> str:
    descompuesto = unicodedata.normalize("NFKD", texto)
    sin_tildes = "".join(c for c in descompuesto if not unicodedata.combining(c))
    limpio = re.sub(r"[\s-]+", "_", sin_tildes.strip().lower())
    return re.sub(r"_+", "_", limpio).strip("_")


def _validar_ids(args: Mapping[str, Any]) -> tuple[str, str, list[str]]:
    errores: list[str] = []
    campaña_raw = args.get("campaña_id")
    personaje_raw = args.get("personaje_id")
    campaña_id = campaña_raw.strip() if isinstance(campaña_raw, str) else ""
    personaje_id = personaje_raw.strip() if isinstance(personaje_raw, str) else ""
    if not campaña_id:
        errores.append("falta campaña_id")
    if not personaje_id:
        errores.append("falta personaje_id")
    if errores:
        return "", "", errores
    return campaña_id, personaje_id, []


def _validar_parametros_tirada(
    args: Mapping[str, Any],
) -> tuple[int, Modo, int, int | None, list[str]]:
    errores: list[str] = []

    cd = args.get("cd", _CD_POR_DEFECTO)
    if isinstance(cd, bool) or not isinstance(cd, int) or cd < 1:
        errores.append("cd debe ser un entero >= 1")
        cd_val = _CD_POR_DEFECTO
    else:
        cd_val = cd

    modo_raw = args.get("modo", "normal")
    if not isinstance(modo_raw, str) or modo_raw not in _MODOS_VALIDOS:
        errores.append(f"modo desconocido: {modo_raw!r} (esperado: normal, ventaja, desventaja)")
        modo_val: Modo = "normal"
    else:
        modo_val = modo_raw  # type: ignore[assignment]

    mod_sit = args.get("mod_situacional", 0)
    if isinstance(mod_sit, bool) or not isinstance(mod_sit, int):
        errores.append("mod_situacional debe ser un entero")
        mod_sit_val = 0
    else:
        mod_sit_val = mod_sit

    semilla = args.get("semilla")
    if semilla is not None and (isinstance(semilla, bool) or not isinstance(semilla, int)):
        errores.append("semilla debe ser un entero o None")
        semilla_val: int | None = None
    else:
        semilla_val = semilla

    return cd_val, modo_val, mod_sit_val, semilla_val, errores


def _cargar_ficha_segura(
    gestor_estado: GestorEstado, campaña_id: str, personaje_id: str
) -> tuple[Ficha | None, str | None]:
    try:
        return gestor_estado.cargar_ficha(campaña_id, personaje_id), None
    except ErrorEstado as exc:
        return None, str(exc)


def _datos_desde_resultado(
    res: ResultadoPrueba,
    *,
    personaje_id: str,
    modo: Modo,
) -> dict[str, Any]:
    mod_total = res.modificador_atributo + res.bonificador_competencia + res.modificador_situacional
    return {
        "tipo": res.tipo,
        "clave": res.clave,
        "atributo": res.atributo,
        "modo": modo,
        "tiradas_d20": list(res.tiradas_d20),
        "tirada_elegida": res.tirada_elegida,
        "modificador_atributo": res.modificador_atributo,
        "bonificador_competencia": res.bonificador_competencia,
        "competente": res.bonificador_competencia > 0,
        "modificador_situacional": res.modificador_situacional,
        "modificador_total": mod_total,
        "total": res.total,
        "cd": res.cd,
        "exito": res.exito,
        "critico": res.critico,
        "pifia": res.pifia,
        "personaje_id": personaje_id,
    }


def _tirar_d20_simple(modo: Modo, semilla: int | None) -> ResultadoTirada:
    if modo == "ventaja":
        return tirar_ventaja("1d20", semilla=semilla)
    if modo == "desventaja":
        return tirar_desventaja("1d20", semilla=semilla)
    return tirar("1d20", semilla=semilla)


# -- Cálculo puro --------------------------------------------------------------


def _calcular_prueba_habilidad(
    gestor_estado: GestorEstado, args: Mapping[str, Any]
) -> ResultadoHerramienta:
    """Cálculo puro (read-only) para ``reglas.prueba_habilidad``."""
    campaña_id, personaje_id, errores = _validar_ids(args)
    habilidad = args.get("habilidad")
    if not isinstance(habilidad, str) or not habilidad.strip():
        errores.append("falta habilidad")

    cd, modo, mod_sit, semilla, err_tirada = _validar_parametros_tirada(args)
    errores.extend(err_tirada)
    if errores:
        return ResultadoHerramienta(ok=False, errores=errores)

    ficha, err_ficha = _cargar_ficha_segura(gestor_estado, campaña_id, personaje_id)
    if ficha is None:
        return ResultadoHerramienta(ok=False, errores=[err_ficha or "ficha no encontrada"])

    try:
        res = resolver_prueba_habilidad(
            ficha,
            str(habilidad),
            cd,
            modo=modo,
            mod_situacional=mod_sit,
            semilla=semilla,
        )
    except ValueError as exc:
        return ResultadoHerramienta(ok=False, errores=[str(exc)])

    datos = _datos_desde_resultado(res, personaje_id=personaje_id, modo=modo)
    datos["habilidad"] = res.clave
    return ResultadoHerramienta(ok=True, datos=datos)


def _calcular_salvacion_atributo(
    gestor_estado: GestorEstado, args: Mapping[str, Any]
) -> ResultadoHerramienta:
    """Cálculo puro (read-only) para ``reglas.salvacion_atributo``."""
    campaña_id, personaje_id, errores = _validar_ids(args)
    atributo = args.get("atributo")
    if not isinstance(atributo, str) or not atributo.strip():
        errores.append("falta atributo")

    cd, modo, mod_sit, semilla, err_tirada = _validar_parametros_tirada(args)
    errores.extend(err_tirada)
    if errores:
        return ResultadoHerramienta(ok=False, errores=errores)

    ficha, err_ficha = _cargar_ficha_segura(gestor_estado, campaña_id, personaje_id)
    if ficha is None:
        return ResultadoHerramienta(ok=False, errores=[err_ficha or "ficha no encontrada"])

    try:
        res = resolver_salvacion(
            ficha,
            str(atributo),
            cd,
            modo=modo,
            mod_situacional=mod_sit,
            semilla=semilla,
        )
    except ValueError as exc:
        return ResultadoHerramienta(ok=False, errores=[str(exc)])

    datos = _datos_desde_resultado(res, personaje_id=personaje_id, modo=modo)
    return ResultadoHerramienta(ok=True, datos=datos)


def _calcular_prueba_generica(
    gestor_estado: GestorEstado, args: Mapping[str, Any]
) -> ResultadoHerramienta:
    """Cálculo puro (read-only) para ``reglas.prueba_generica``.

    Intenta inferir una habilidad SRD a partir de ``descripcion``. Si la infiere,
    delega en ``resolver_prueba_habilidad``; si no, usa ``atributo`` (si se indicó)
    o realiza una tirada genérica 1d20 + ``mod_situacional`` vs ``cd``.
    """
    campaña_id, personaje_id, errores = _validar_ids(args)
    descripcion = args.get("descripcion")
    if not isinstance(descripcion, str) or not descripcion.strip():
        errores.append("falta descripcion")

    atributo_raw = args.get("atributo")
    atributo_norm: str | None = None
    if atributo_raw is not None:
        if not isinstance(atributo_raw, str) or not atributo_raw.strip():
            errores.append("atributo debe ser string no vacío")
        else:
            cand = _normalizar_clave(atributo_raw)
            if cand not in ATRIBUTOS:
                errores.append(f"atributo desconocido: {atributo_raw!r}")
            else:
                atributo_norm = cand

    cd, modo, mod_sit, semilla, err_tirada = _validar_parametros_tirada(args)
    errores.extend(err_tirada)
    if errores:
        return ResultadoHerramienta(ok=False, errores=errores)

    ficha, err_ficha = _cargar_ficha_segura(gestor_estado, campaña_id, personaje_id)
    if ficha is None:
        return ResultadoHerramienta(ok=False, errores=[err_ficha or "ficha no encontrada"])

    desc_limpia = str(descripcion).strip()
    habilidad_inferida = inferir_habilidad(desc_limpia)
    if habilidad_inferida is not None:
        res = resolver_prueba_habilidad(
            ficha,
            habilidad_inferida,
            cd,
            modo=modo,
            mod_situacional=mod_sit,
            semilla=semilla,
        )
        datos = _datos_desde_resultado(res, personaje_id=personaje_id, modo=modo)
        datos["habilidad"] = res.clave
        datos["habilidad_inferida"] = habilidad_inferida
        datos["descripcion"] = desc_limpia
        return ResultadoHerramienta(ok=True, datos=datos)

    tirada = _tirar_d20_simple(modo, semilla)
    elegida = tirada.dados[0]
    tiradas_d20 = [elegida, *tirada.dados_descartados]
    mod_atr = (
        modificador_atributo(int(getattr(ficha.atributos, atributo_norm)))
        if atributo_norm is not None
        else 0
    )
    mod_total = mod_atr + mod_sit
    total = elegida + mod_total
    tipo: Literal["atributo", "generica"] = "atributo" if atributo_norm is not None else "generica"
    clave = atributo_norm if atributo_norm is not None else "generica"
    return ResultadoHerramienta(
        ok=True,
        datos={
            "tipo": tipo,
            "clave": clave,
            "habilidad": None,
            "habilidad_inferida": None,
            "atributo": atributo_norm,
            "modo": modo,
            "tiradas_d20": tiradas_d20,
            "tirada_elegida": elegida,
            "modificador_atributo": mod_atr,
            "bonificador_competencia": 0,
            "competente": False,
            "modificador_situacional": mod_sit,
            "modificador_total": mod_total,
            "total": total,
            "cd": cd,
            "exito": total >= cd,
            "critico": tirada.critico,
            "pifia": tirada.pifia,
            "personaje_id": personaje_id,
            "descripcion": desc_limpia,
        },
    )


# -- Clases Tool ---------------------------------------------------------------


class _ToolReglasBase:
    requiere: list[str] = []
    modifica: list[str] = []

    def __init__(self, gestor_estado: GestorEstado) -> None:
        self.gestor_estado = gestor_estado

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""


class _ToolPruebaHabilidad(_ToolReglasBase):
    nombre = "reglas.prueba_habilidad"
    descripcion = (
        "Resuelve una prueba determinista para cualquiera de las 18 habilidades SRD "
        "(read-only, sin mutar estado). Usa atributos y competencias de la ficha."
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string", "description": "ID de la campaña activa."},
            "personaje_id": {"type": "string", "description": "ID del personaje."},
            "habilidad": {
                "type": "string",
                "description": (
                    "Habilidad SRD (ej. percepcion, sigilo, c_arcano, persuasion) o alias ES/EN. "
                    f"Canónicas: {', '.join(HABILIDADES_SRD)}."
                ),
            },
            "cd": {
                "type": "integer",
                "minimum": 1,
                "default": _CD_POR_DEFECTO,
                "description": "Clase de dificultad (CD).",
            },
            "modo": {
                "type": "string",
                "enum": ["normal", "ventaja", "desventaja"],
                "default": "normal",
            },
            "mod_situacional": {
                "type": "integer",
                "default": 0,
                "description": "Modificador situacional adicional.",
            },
            "semilla": {
                "type": "integer",
                "description": "Semilla opcional para reproducibilidad.",
            },
        },
        "required": ["campaña_id", "personaje_id", "habilidad"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        return _calcular_prueba_habilidad(self.gestor_estado, args)


class _ToolSalvacionAtributo(_ToolReglasBase):
    nombre = "reglas.salvacion_atributo"
    descripcion = (
        "Resuelve una tirada de salvación por atributo (fuerza, destreza, constitucion, "
        "inteligencia, sabiduria, carisma) en modo solo lectura."
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string", "description": "ID de la campaña activa."},
            "personaje_id": {"type": "string", "description": "ID del personaje."},
            "atributo": {
                "type": "string",
                "description": f"Atributo de la salvación: {', '.join(ATRIBUTOS)}.",
            },
            "cd": {
                "type": "integer",
                "minimum": 1,
                "default": _CD_POR_DEFECTO,
                "description": "Clase de dificultad (CD).",
            },
            "modo": {
                "type": "string",
                "enum": ["normal", "ventaja", "desventaja"],
                "default": "normal",
            },
            "mod_situacional": {
                "type": "integer",
                "default": 0,
                "description": "Modificador situacional adicional.",
            },
            "semilla": {
                "type": "integer",
                "description": "Semilla opcional para reproducibilidad.",
            },
        },
        "required": ["campaña_id", "personaje_id", "atributo"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        return _calcular_salvacion_atributo(self.gestor_estado, args)


class _ToolPruebaGenerica(_ToolReglasBase):
    nombre = "reglas.prueba_generica"
    descripcion = (
        "Infiere automáticamente la habilidad SRD desde la descripción de la acción "
        "o resuelve una prueba genérica/de atributo en modo solo lectura."
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string", "description": "ID de la campaña activa."},
            "personaje_id": {"type": "string", "description": "ID del personaje."},
            "descripcion": {
                "type": "string",
                "description": "Descripción de la acción o intento del personaje.",
            },
            "atributo": {
                "type": "string",
                "description": (
                    "Atributo opcional de respaldo si no se infiere una habilidad específica."
                ),
            },
            "cd": {
                "type": "integer",
                "minimum": 1,
                "default": _CD_POR_DEFECTO,
                "description": "Clase de dificultad (CD).",
            },
            "modo": {
                "type": "string",
                "enum": ["normal", "ventaja", "desventaja"],
                "default": "normal",
            },
            "mod_situacional": {
                "type": "integer",
                "default": 0,
                "description": "Modificador situacional adicional.",
            },
            "semilla": {
                "type": "integer",
                "description": "Semilla opcional para reproducibilidad.",
            },
        },
        "required": ["campaña_id", "personaje_id", "descripcion"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        return _calcular_prueba_generica(self.gestor_estado, args)


# -- Planificadores R1-05 (puros, mutante=False) -------------------------------


def _plan_lectura_desde_resultado(
    ctx: ContextoPlanificacion, inv: Invocacion, resultado: ResultadoHerramienta
) -> PlanInvocacion:
    return plan_desde_calculo(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ctx=ctx,
        ok=resultado.ok,
        datos=resultado.datos,
        errores=resultado.errores,
        entrada=None,
        invocation_id=inv.invocation_id,
    )


def planificar_prueba_habilidad(
    gestor_estado: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador puro de ``reglas.prueba_habilidad``."""
    return _plan_lectura_desde_resultado(
        ctx, inv, _calcular_prueba_habilidad(gestor_estado, inv.args_canonicos)
    )


def planificar_salvacion_atributo(
    gestor_estado: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador puro de ``reglas.salvacion_atributo``."""
    return _plan_lectura_desde_resultado(
        ctx, inv, _calcular_salvacion_atributo(gestor_estado, inv.args_canonicos)
    )


def planificar_prueba_generica(
    gestor_estado: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador puro de ``reglas.prueba_generica``."""
    return _plan_lectura_desde_resultado(
        ctx, inv, _calcular_prueba_generica(gestor_estado, inv.args_canonicos)
    )


def crear_planificador_prueba_habilidad(gestor_estado: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: planificar_prueba_habilidad(gestor_estado, ctx, inv)


def crear_planificador_salvacion_atributo(gestor_estado: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: planificar_salvacion_atributo(gestor_estado, ctx, inv)


def crear_planificador_prueba_generica(gestor_estado: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: planificar_prueba_generica(gestor_estado, ctx, inv)


# -- Fábricas de tools ---------------------------------------------------------


def crear_tool_prueba_habilidad(gestor_estado: GestorEstado) -> Herramienta:
    """Crea la tool ``reglas.prueba_habilidad``."""
    return _ToolPruebaHabilidad(gestor_estado)


def crear_tool_salvacion_atributo(gestor_estado: GestorEstado) -> Herramienta:
    """Crea la tool ``reglas.salvacion_atributo``."""
    return _ToolSalvacionAtributo(gestor_estado)


def crear_tool_prueba_generica(gestor_estado: GestorEstado) -> Herramienta:
    """Crea la tool ``reglas.prueba_generica``."""
    return _ToolPruebaGenerica(gestor_estado)


def crear_tools_reglas(gestor_estado: GestorEstado) -> list[Herramienta]:
    """Crea todas las tools de solo lectura del toolset ``reglas``."""
    return [
        crear_tool_prueba_habilidad(gestor_estado),
        crear_tool_salvacion_atributo(gestor_estado),
        crear_tool_prueba_generica(gestor_estado),
    ]
