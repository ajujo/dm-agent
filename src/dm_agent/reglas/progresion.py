"""Reglas puras de progresión XP H4, subida y balance solitario (DM-06).

Sin E/S, red, LLM ni mutación in-place: las funciones leen la ficha y devuelven
valores nuevos. Las tablas H4 viven aquí de forma local hasta que DM-05/DM-10
las unifiquen.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from dm_agent.esquemas.catalogo import EntradaConjuro, EntradaRasgo
from dm_agent.esquemas.ficha import Ficha
from dm_agent.reglas.habilidades import modificador_atributo

TABLA_XP: Mapping[int, int] = MappingProxyType(
    {1: 0, 2: 300, 3: 750, 4: 1350, 5: 2100, 6: 3000, 7: 4100, 8: 5400, 9: 7000, 10: 9000}
)

BONO_COMPETENCIA_POR_NIVEL: Mapping[int, int] = MappingProxyType(
    {1: 2, 2: 2, 3: 2, 4: 2, 5: 3, 6: 3, 7: 3, 8: 3, 9: 4, 10: 4}
)

HUECOS_DIARIOS_POR_NIVEL: Mapping[int, int] = MappingProxyType(
    {1: 3, 2: 4, 3: 6, 4: 7, 5: 9, 6: 10, 7: 12, 8: 13, 9: 15, 10: 16}
)

NIVEL_MAX_CONJURO_POR_NIVEL: Mapping[int, int] = MappingProxyType(
    {1: 1, 2: 1, 3: 2, 4: 2, 5: 3, 6: 3, 7: 3, 8: 3, 9: 3, 10: 3}
)

_NIVELES_DE_SUBIDA_CON_RASGO = frozenset({3, 6, 9})
_CLASES_LANZADORAS = frozenset({"cleric", "wizard"})

#: tier -> (hp_min, hp_max, dano_max, enemigos_max nv.1-3, enemigos_max nv.4-10)
_TIERS: Mapping[str, tuple[float, float, float, int, int]] = MappingProxyType(
    {
        "facil": (0.6, 0.8, 0.25, 1, 2),
        "moderado": (1.0, 1.3, 0.35, 2, 2),
        "dificil": (1.4, 1.7, 0.45, 2, 3),
        "jefe": (1.8, 2.2, 0.50, 2, 2),
    }
)
_ORDEN_TIERS = ("jefe", "dificil", "moderado", "facil")


class ErrorReglasProgresion(Exception):
    """Error propio de las reglas de progresión, con código estable."""

    def __init__(self, codigo: str, detalle: str = "") -> None:
        self.codigo = codigo
        super().__init__(f"{codigo}: {detalle}" if detalle else codigo)


def _validar_nivel(nivel: int) -> None:
    if nivel not in TABLA_XP:
        raise ErrorReglasProgresion("NIVEL_FUERA_DE_RANGO", f"nivel={nivel}")


def xp_para_nivel(nivel: int) -> int:
    """XP acumulada necesaria para estar en ``nivel`` (1–10)."""
    _validar_nivel(nivel)
    return TABLA_XP[nivel]


def bono_competencia(nivel: int) -> int:
    """Bono de competencia H4 para ``nivel`` (1–10)."""
    _validar_nivel(nivel)
    return BONO_COMPETENCIA_POR_NIVEL[nivel]


def huecos_diarios(nivel: int) -> int:
    """Huecos diarios H4 para ``nivel`` (1–10)."""
    _validar_nivel(nivel)
    return HUECOS_DIARIOS_POR_NIVEL[nivel]


def _clase_normalizada(ficha: Ficha) -> str:
    return (ficha.clase_id or ficha.clase).strip().lower()


def _id_local(valor: str) -> str:
    return valor.rsplit(":", 1)[-1].strip().lower()


def _conoce(conocidos: Sequence[str], catalogo_id: str) -> bool:
    return any(_id_local(entrada) == catalogo_id for entrada in conocidos)


def puede_subir_nivel(ficha: Ficha, *, aventura_activa: bool) -> tuple[bool, str]:
    """Indica si procede subir exactamente un nivel (nunca en aventura activa)."""
    if aventura_activa:
        return False, "no se puede subir de nivel durante una aventura activa"
    if ficha.nivel >= 10:
        return False, "nivel máximo 10 alcanzado"
    siguiente = xp_para_nivel(int(ficha.nivel) + 1)
    if int(ficha.xp) < siguiente:
        return False, f"XP insuficiente: {ficha.xp} < {siguiente}"
    return True, ""


@dataclass(frozen=True, slots=True)
class PlanSubidaNivel:
    """Plan determinista de una subida de nivel (+1)."""

    nivel_actual: int
    nivel_objetivo: int
    hp_ganados: int
    nuevo_hp_max: int
    nueva_competencia: int
    nuevos_huecos_max: int
    requiere_elegir_rasgo: bool
    rasgos_candidatos: tuple[str, ...]
    requiere_elegir_conjuro: bool
    conjuros_candidatos: tuple[str, ...]


def calcular_plan_subida(
    ficha: Ficha,
    *,
    dado_golpe: int,
    catalogo_rasgos: Sequence[EntradaRasgo],
    catalogo_conjuros: Sequence[EntradaConjuro],
) -> PlanSubidaNivel:
    """Calcula HP, competencia, huecos y elecciones para la siguiente subida."""
    objetivo = int(ficha.nivel) + 1
    if objetivo > 10:
        raise ErrorReglasProgresion("NIVEL_FUERA_DE_RANGO", f"objetivo={objetivo}")

    modificador_constitucion = modificador_atributo(int(ficha.atributos.constitucion))
    hp_ganados = max(1, (dado_golpe // 2 + 1) + modificador_constitucion)
    if "duro_de_pelar" in ficha.rasgos:
        hp_ganados += 2

    clase = _clase_normalizada(ficha)
    if objetivo in _NIVELES_DE_SUBIDA_CON_RASGO:
        requiere_rasgo = True
        rasgos_candidatos = tuple(
            rasgo.id
            for rasgo in catalogo_rasgos
            if (not rasgo.clases_permitidas or clase in rasgo.clases_permitidas)
            and rasgo.id not in ficha.rasgos
        )
    else:
        requiere_rasgo = False
        rasgos_candidatos = ()

    if clase in _CLASES_LANZADORAS and catalogo_conjuros:
        requiere_conjuro = True
        maximo = NIVEL_MAX_CONJURO_POR_NIVEL[objetivo]
        conjuros_candidatos = tuple(
            conjuro.id
            for conjuro in catalogo_conjuros
            if conjuro.nivel <= maximo
            and clase in conjuro.clases
            and not _conoce(ficha.conjuros_conocidos, conjuro.id)
        )
    else:
        requiere_conjuro = False
        conjuros_candidatos = ()

    return PlanSubidaNivel(
        nivel_actual=int(ficha.nivel),
        nivel_objetivo=objetivo,
        hp_ganados=hp_ganados,
        nuevo_hp_max=int(ficha.hp_max) + hp_ganados,
        nueva_competencia=bono_competencia(objetivo),
        nuevos_huecos_max=huecos_diarios(objetivo),
        requiere_elegir_rasgo=requiere_rasgo,
        rasgos_candidatos=rasgos_candidatos,
        requiere_elegir_conjuro=requiere_conjuro,
        conjuros_candidatos=conjuros_candidatos,
    )


def aplicar_subida_nivel(
    ficha: Ficha,
    plan: PlanSubidaNivel,
    *,
    rasgo_elegido: str | None = None,
    conjuro_elegido: str | None = None,
) -> Ficha:
    """Aplica el plan y devuelve una ficha nueva; nunca toca ``xp``."""
    if int(ficha.nivel) != plan.nivel_actual:
        raise ErrorReglasProgresion(
            "NIVEL_INCOHERENTE", f"ficha={ficha.nivel} plan={plan.nivel_actual}"
        )
    if plan.requiere_elegir_rasgo:
        if rasgo_elegido is None:
            raise ErrorReglasProgresion("RASGO_REQUERIDO", "el nivel exige elegir rasgo")
        if rasgo_elegido not in plan.rasgos_candidatos:
            raise ErrorReglasProgresion("RASGO_INVALIDO", rasgo_elegido)
    if plan.requiere_elegir_conjuro:
        if conjuro_elegido is None:
            raise ErrorReglasProgresion("CONJURO_REQUERIDO", "el nivel exige elegir conjuro")
        if conjuro_elegido not in plan.conjuros_candidatos:
            raise ErrorReglasProgresion("CONJURO_INVALIDO", conjuro_elegido)

    rasgos = list(ficha.rasgos)
    if rasgo_elegido is not None and rasgo_elegido not in rasgos:
        rasgos.append(rasgo_elegido)
    conjuros = list(ficha.conjuros_conocidos)
    if conjuro_elegido is not None and not _conoce(conjuros, conjuro_elegido):
        conjuros.append(conjuro_elegido)

    return ficha.model_copy(
        update={
            "nivel": plan.nivel_objetivo,
            "hp_max": plan.nuevo_hp_max,
            "hp_actual": min(plan.nuevo_hp_max, int(ficha.hp_actual) + plan.hp_ganados),
            "bonificador_competencia": plan.nueva_competencia,
            "huecos_conjuro_max": plan.nuevos_huecos_max,
            "rasgos": rasgos,
            "conjuros_conocidos": conjuros,
            "subida_nivel_pendiente": False,
        }
    )


def _leer_enemigo(enemigo: Mapping[str, Any]) -> tuple[int, int, bool]:
    if not isinstance(enemigo, Mapping) or "hp_max" not in enemigo:
        raise ErrorReglasProgresion("ENEMIGO_INVALIDO", "cada enemigo requiere hp_max")
    hp = int(enemigo["hp_max"])
    if hp < 0:
        raise ErrorReglasProgresion("ENEMIGO_INVALIDO", f"hp_max negativo: {hp}")
    dano = int(enemigo.get("dano_turno", 0) or 0)
    if dano < 0:
        raise ErrorReglasProgresion("ENEMIGO_INVALIDO", f"dano_turno negativo: {dano}")
    return hp, dano, bool(enemigo.get("es_jefe", False))


def _max_enemigos(tier: str, nivel: int) -> int:
    _, _, _, bajo, alto = _TIERS[tier]
    return bajo if nivel <= 3 else alto


def _limites(nivel: int) -> dict[str, dict[str, float | int]]:
    return {
        tier: {
            "hp_min": valores[0],
            "hp_max": valores[1],
            "dano_max": valores[2],
            "enemigos_max": _max_enemigos(tier, nivel),
        }
        for tier, valores in _TIERS.items()
    }


def _cumple_tier(
    tier: str,
    *,
    nivel: int,
    ratio: float,
    dano_ratio: float,
    hp_enemigos: Sequence[int],
) -> bool:
    hp_min, hp_max, dano_max, _, _ = _TIERS[tier]
    if not hp_min <= ratio <= hp_max:
        return False
    if dano_ratio > dano_max:
        return False
    if len(hp_enemigos) > _max_enemigos(tier, nivel):
        return False
    if tier == "jefe" and len(hp_enemigos) == 2:
        return min(hp_enemigos) <= 0.5 * max(hp_enemigos)
    return True


def evaluar_balance_encuentro(
    nivel_pj: int,
    hp_max_pj: int,
    enemigos: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Evalúa el encuentro contra los cuatro tiers H4 para héroe solitario."""
    _validar_nivel(nivel_pj)
    if hp_max_pj <= 0:
        raise ErrorReglasProgresion("HP_INVALIDO", f"hp_max_pj={hp_max_pj}")

    hp_enemigos = [_leer_enemigo(enemigo)[0] for enemigo in enemigos]
    dano_total = sum(_leer_enemigo(enemigo)[1] for enemigo in enemigos)
    activos = len(hp_enemigos)
    hp_total = sum(hp_enemigos)
    hp_ratio = hp_total / hp_max_pj
    dano_ratio = dano_total / hp_max_pj

    violaciones: list[str] = []
    tier_sugerido: str | None = None
    if activos == 0:
        violaciones.append("no hay enemigos en el encuentro")
    else:
        for tier in _ORDEN_TIERS:
            if _cumple_tier(
                tier,
                nivel=nivel_pj,
                ratio=hp_ratio,
                dano_ratio=dano_ratio,
                hp_enemigos=hp_enemigos,
            ):
                tier_sugerido = tier
                break

        bandas = [tier for tier, valores in _TIERS.items() if valores[0] <= hp_ratio <= valores[1]]
        if not bandas:
            violaciones.append(
                f"hp_total_enemigos={hp_total} (ratio {hp_ratio:.2f}) fuera de los rangos H4"
            )
        for tier in bandas:
            _, _, dano_max, _, _ = _TIERS[tier]
            if dano_ratio > dano_max:
                violaciones.append(
                    f"daño esperado/turno {dano_total} (ratio {dano_ratio:.2f}) "
                    f"supera el máximo de {tier} (<= {dano_max:.2f})"
                )
            maximo = _max_enemigos(tier, nivel_pj)
            if activos > maximo:
                violaciones.append(
                    f"enemigos activos {activos} superan el máximo de {tier} ({maximo})"
                )
            if tier == "jefe":
                violaciones.extend(_violaciones_jefe(hp_enemigos))
                if sum(1 for enemigo in enemigos if enemigo.get("es_jefe")) > 1:
                    violaciones.append("jefe: solo puede haber un es_jefe")

    equilibrado = tier_sugerido is not None and not violaciones
    return {
        "enemigos_activos": activos,
        "hp_total_enemigos": hp_total,
        "hp_ratio": hp_ratio,
        "dano_ratio": dano_ratio,
        "tier_sugerido": tier_sugerido,
        "limites": _limites(nivel_pj),
        "violaciones": violaciones,
        "equilibrado": equilibrado,
    }


def _violaciones_jefe(hp_enemigos: Sequence[int]) -> list[str]:
    if len(hp_enemigos) <= 1:
        return []
    if len(hp_enemigos) > 2:
        return ["jefe admite como máximo 1 esbirro"]
    if min(hp_enemigos) > 0.5 * max(hp_enemigos):
        return ["el esbirro supera el 50% del HP del enemigo mayor"]
    return []
