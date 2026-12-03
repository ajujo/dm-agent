"""Reglas puras de conjuros H3, huecos H4 y descanso (DM-05).

Sin E/S, red, LLM ni mutación in-place. Las tiradas de daño se materializan
exclusivamente con ``dm_agent.herramientas.dados.tirar`` para que la tool real
use la misma vía determinista.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Literal

from dm_agent.esquemas.catalogo import EntradaConjuro
from dm_agent.esquemas.ficha import Ficha
from dm_agent.herramientas.dados import ResultadoTirada, tirar
from dm_agent.reglas.habilidades import modificador_atributo

TipoDescanso = Literal["corto", "largo"]

HUECOS_DIARIOS_POR_NIVEL: Mapping[int, int] = MappingProxyType(
    {1: 3, 2: 4, 3: 6, 4: 7, 5: 9, 6: 10, 7: 12, 8: 13, 9: 15, 10: 16}
)

NIVEL_MAX_CONJURO_POR_NIVEL: Mapping[int, int] = MappingProxyType(
    {1: 1, 2: 1, 3: 2, 4: 2, 5: 3, 6: 3, 7: 3, 8: 3, 9: 3, 10: 3}
)

_ATRIBUTO_POR_CLASE: Mapping[str, str] = MappingProxyType(
    {"wizard": "inteligencia", "cleric": "sabiduria"}
)


class ErrorReglasConjuros(Exception):
    """Error propio de las reglas de conjuros, con código estable."""

    def __init__(self, codigo: str, detalle: str = "") -> None:
        self.codigo = codigo
        super().__init__(f"{codigo}: {detalle}" if detalle else codigo)


def _clase_normalizada(clase_id: str | None) -> str:
    return (clase_id or "").strip().lower()


def _id_local(valor: str) -> str:
    return valor.rsplit(":", 1)[-1].strip().lower()


def _clase_de_ficha(ficha: Ficha) -> str:
    return _clase_normalizada(ficha.clase_id or ficha.clase)


def _validar_nivel(nivel: int) -> None:
    if nivel not in HUECOS_DIARIOS_POR_NIVEL:
        raise ErrorReglasConjuros("NIVEL_FUERA_DE_RANGO", f"nivel={nivel}")


def huecos_diarios(nivel: int) -> int:
    """Huecos diarios H4 para un nivel 1–10."""
    _validar_nivel(nivel)
    return HUECOS_DIARIOS_POR_NIVEL[nivel]


def nivel_max_conjuro(nivel: int) -> int:
    """Nivel máximo de conjuro lanzable para un personaje 1–10."""
    _validar_nivel(nivel)
    return NIVEL_MAX_CONJURO_POR_NIVEL[nivel]


def atributo_lanzamiento(clase_id: str | None) -> str | None:
    """Atributo de lanzamiento SRD para ``wizard``/``cleric`` o ``None``."""
    return _ATRIBUTO_POR_CLASE.get(_clase_normalizada(clase_id))


def _atributo_de_ficha(ficha: Ficha) -> str:
    atributo = atributo_lanzamiento(ficha.clase_id or ficha.clase)
    if atributo is None:
        raise ErrorReglasConjuros("CLASE_NO_LANZADORA", _clase_de_ficha(ficha))
    return atributo


def _modificador_lanzamiento(ficha: Ficha) -> int:
    atributo = _atributo_de_ficha(ficha)
    return modificador_atributo(int(getattr(ficha.atributos, atributo)))


def calcular_cd_conjuro(ficha: Ficha) -> int:
    """CD de conjuro: 8 + competencia + modificador del atributo de lanzamiento."""
    return 8 + int(ficha.bonificador_competencia) + _modificador_lanzamiento(ficha)


def calcular_bono_ataque_conjuro(ficha: Ficha) -> int:
    """Bono de ataque de conjuro: competencia + modificador de lanzamiento."""
    return int(ficha.bonificador_competencia) + _modificador_lanzamiento(ficha)


def _conoce_conjuro(ficha: Ficha, conjuro: EntradaConjuro) -> bool:
    return any(_id_local(entrada) == conjuro.id for entrada in ficha.conjuros_conocidos)


def validar_lanzamiento(ficha: Ficha, conjuro: EntradaConjuro) -> tuple[bool, str]:
    """Valida clase, conocimiento, nivel y huecos; devuelve (ok, motivo)."""
    clase = _clase_de_ficha(ficha)
    if clase not in conjuro.clases:
        return False, f"la clase {clase!r} no puede lanzar {conjuro.id!r}"
    if not _conoce_conjuro(ficha, conjuro):
        return False, f"el conjuro {conjuro.id!r} no está entre los conocidos"
    maximo = nivel_max_conjuro(int(ficha.nivel))
    if conjuro.nivel > maximo:
        return (
            False,
            f"nivel {conjuro.nivel} superior al máximo {maximo} "
            f"para un personaje de nivel {ficha.nivel}",
        )
    if conjuro.coste_huecos == 0:
        return True, ""
    if int(ficha.huecos_conjuro_actual) < conjuro.coste_huecos:
        return (
            False,
            f"huecos insuficientes: {ficha.huecos_conjuro_actual} < {conjuro.coste_huecos}",
        )
    return True, ""


def consumir_hueco_conjuro(ficha: Ficha, conjuro: EntradaConjuro) -> Ficha:
    """Devuelve una ficha nueva con el hueco consumido; los trucos no gastan."""
    valido, motivo = validar_lanzamiento(ficha, conjuro)
    if not valido:
        raise ErrorReglasConjuros("LANZAMIENTO_INVALIDO", motivo)
    if conjuro.coste_huecos == 0:
        return ficha.model_copy()
    return ficha.model_copy(
        update={"huecos_conjuro_actual": int(ficha.huecos_conjuro_actual) - conjuro.coste_huecos}
    )


def expresion_dano_conjuro(conjuro: EntradaConjuro, nivel_pj: int) -> str | None:
    """Expresión de daño del conjuro, con escalado de trucos desde nivel 5."""
    if conjuro.nivel == 0 and nivel_pj >= 5 and conjuro.dano_nv5:
        return conjuro.dano_nv5
    return conjuro.dano


def calcular_dano_conjuro(
    conjuro: EntradaConjuro,
    nivel_pj: int,
    *,
    semilla: int | None = None,
) -> ResultadoTirada | None:
    """Materializa el daño con ``dados.tirar``; ``None`` si el conjuro no daña."""
    expresion = expresion_dano_conjuro(conjuro, nivel_pj)
    if expresion is None:
        return None
    return tirar(expresion, semilla=semilla)


def restaurar_huecos_descanso(ficha: Ficha, tipo: TipoDescanso) -> Ficha:
    """Restaura huecos en descanso largo, o corto con ``recuperacion_arcana``."""
    if tipo == "largo":
        return ficha.model_copy(update={"huecos_conjuro_actual": int(ficha.huecos_conjuro_max)})
    if tipo == "corto":
        if "recuperacion_arcana" not in ficha.rasgos:
            return ficha.model_copy()
        maximo = int(ficha.huecos_conjuro_max)
        recuperados = max(1, int(ficha.nivel) // 2)
        return ficha.model_copy(
            update={
                "huecos_conjuro_actual": min(maximo, int(ficha.huecos_conjuro_actual) + recuperados)
            }
        )
    raise ErrorReglasConjuros("TIPO_DESCANSO_INVALIDO", f"tipo={tipo!r}")
