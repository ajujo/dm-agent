"""Política determinista pura de IA enemiga para combate solitario (DM-16).

Sin E/S, red, LLM, azar ni mutación: lee ``CombateNarrativo``, ``Ficha`` y
``EnemigoCombate`` y devuelve una ``DecisionEnemigo``.

Acciones: ``atacar``, ``acercarse`` y ``retirarse`` son el contrato del sprint;
``defender`` es una extensión explícita para representar la defensa de un
enemigo incapacitado o acorralado. El runtime de DM-17 deberá contemplarla al
aplicar la decisión.

Las estadísticas de ataque (modificador, daño y tipo) **solo** se copian de la
``FuenteAtaque`` que reciba la función; si no se pasa, quedan en ``None``. Nunca
se inventan modificadores ni dados: DM-17 resolverá el arma con
``reglas.equipo``/``FuenteAtaque``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from dm_agent.esquemas.combate import CombateNarrativo, EnemigoCombate
from dm_agent.esquemas.ficha import Ficha
from dm_agent.reglas.equipo import FuenteAtaque

AccionEnemigo = Literal["atacar", "acercarse", "retirarse", "defender"]

_ESTADOS_TERMINALES = frozenset({"derrotado", "huido", "inactivo"})
_ESTADOS_INCAPACITANTES = frozenset({"paralizado", "aturdido", "derribado", "noqueado"})
_DISTANCIAS_DE_ACERCAMIENTO = frozenset({"media", "larga", "fuera_de_alcance"})
_TAGS_SIN_MIEDO = frozenset({"sin_miedo", "no_retirada"})


@dataclass(frozen=True, slots=True)
class DecisionEnemigo:
    """Decisión inmutable de un enemigo para su turno."""

    enemigo_id: str
    accion: AccionEnemigo
    objetivo_id: str | None
    modificador_ataque: int | None
    dano: str | None
    tipo_dano: str | None
    motivo: str


def _normalizado(valor: str) -> str:
    return valor.strip().lower()


def _sin_objetivo(ficha: Ficha) -> bool:
    if int(ficha.hp_actual) <= 0:
        return True
    condiciones = {_normalizado(condicion) for condicion in ficha.condiciones}
    return bool(condiciones & {"inconsciente", "derrotado"})


def _decision(
    enemigo: EnemigoCombate,
    accion: AccionEnemigo,
    objetivo_id: str | None,
    motivo: str,
    *,
    fuente_ataque: FuenteAtaque | None = None,
) -> DecisionEnemigo:
    if accion == "atacar" and fuente_ataque is not None:
        return DecisionEnemigo(
            enemigo_id=enemigo.id,
            accion=accion,
            objetivo_id=objetivo_id,
            modificador_ataque=fuente_ataque.modificador_ataque,
            dano=fuente_ataque.dano,
            tipo_dano=fuente_ataque.tipo_dano,
            motivo=motivo,
        )
    return DecisionEnemigo(
        enemigo_id=enemigo.id,
        accion=accion,
        objetivo_id=objetivo_id,
        modificador_ataque=None,
        dano=None,
        tipo_dano=None,
        motivo=motivo,
    )


def elegir_accion_enemigo(
    combate: CombateNarrativo,
    ficha: Ficha,
    enemigo: EnemigoCombate,
    *,
    fuente_ataque: FuenteAtaque | None = None,
) -> DecisionEnemigo:
    """Elige la acción del enemigo con reglas deterministas y en este orden.

    ``combate`` forma parte del contrato de la tool/runtime y se lee solo para
    dejar claro el contexto; la decisión depende de ``ficha`` y ``enemigo``.
    """
    estado = _normalizado(enemigo.estado)
    if estado in _ESTADOS_TERMINALES:
        return _decision(
            enemigo,
            "retirarse",
            ficha.id,
            f"estado terminal del enemigo: {estado}",
        )
    if estado in _ESTADOS_INCAPACITANTES:
        return _decision(
            enemigo,
            "defender",
            ficha.id,
            f"enemigo incapacitado: {estado}",
        )
    if _sin_objetivo(ficha):
        return _decision(
            enemigo,
            "retirarse",
            None,
            "sin objetivo válido",
        )

    ratio_hp = int(enemigo.hp_actual) / int(enemigo.hp_max)
    tags = {_normalizado(tag) for tag in enemigo.tags}
    sin_miedo = bool(tags & _TAGS_SIN_MIEDO)
    if ratio_hp <= 0.25 and not sin_miedo:
        return _decision(
            enemigo,
            "retirarse",
            ficha.id,
            f"HP bajo ({ratio_hp:.2f} <= 0.25) y sin etiqueta de valentía",
        )
    if ratio_hp <= 0.10 and sin_miedo:
        return _decision(
            enemigo,
            "defender",
            ficha.id,
            f"HP crítico ({ratio_hp:.2f} <= 0.10) con etiqueta de valentía",
        )

    distancia = _normalizado(enemigo.distancia) if enemigo.distancia is not None else None
    if distancia in _DISTANCIAS_DE_ACERCAMIENTO:
        return _decision(
            enemigo,
            "acercarse",
            ficha.id,
            f"distancia {distancia}: debe acercarse al objetivo",
        )

    # ``None`` se trata como ``corta`` por defecto (documentado en el contrato).
    if fuente_ataque is not None:
        return _decision(
            enemigo,
            "atacar",
            ficha.id,
            "objetivo en alcance cuerpo a cuerpo/corta con fuente de ataque",
            fuente_ataque=fuente_ataque,
        )
    return _decision(
        enemigo,
        "atacar",
        ficha.id,
        "objetivo en alcance cuerpo a cuerpo/corta; estadísticas de ataque no disponibles",
    )
