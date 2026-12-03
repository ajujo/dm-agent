"""Motor puro de habilidades SRD y salvaciones por atributo (DM-01).

No hay E/S, red, LLM ni mutación de la ficha: solo catálogo, normalización,
inferencia determinista y resolución de pruebas usando ``dados.tirar``.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

from dm_agent.esquemas.ficha import Ficha
from dm_agent.herramientas.dados import (
    ResultadoTirada,
    tirar,
    tirar_desventaja,
    tirar_ventaja,
)

HABILIDADES_SRD: tuple[str, ...] = (
    "acrobacias",
    "atletismo",
    "c_arcano",
    "engano",
    "historia",
    "interpretacion",
    "intimidacion",
    "investigacion",
    "juego_de_manos",
    "medicina",
    "naturaleza",
    "percepcion",
    "perspicacia",
    "persuasion",
    "religion",
    "sigilo",
    "supervivencia",
    "trato_con_animales",
)

HABILIDADES_FRECUENTES: tuple[str, ...] = (
    "percepcion",
    "perspicacia",
    "investigacion",
    "atletismo",
    "acrobacias",
    "sigilo",
    "persuasion",
    "engano",
    "intimidacion",
    "supervivencia",
)

ATRIBUTOS: tuple[str, ...] = (
    "fuerza",
    "destreza",
    "constitucion",
    "inteligencia",
    "sabiduria",
    "carisma",
)

HABILIDAD_A_ATRIBUTO: Mapping[str, str] = MappingProxyType(
    {
        "acrobacias": "destreza",
        "atletismo": "fuerza",
        "c_arcano": "inteligencia",
        "engano": "carisma",
        "historia": "inteligencia",
        "interpretacion": "carisma",
        "intimidacion": "carisma",
        "investigacion": "inteligencia",
        "juego_de_manos": "destreza",
        "medicina": "sabiduria",
        "naturaleza": "inteligencia",
        "percepcion": "sabiduria",
        "perspicacia": "sabiduria",
        "persuasion": "carisma",
        "religion": "inteligencia",
        "sigilo": "destreza",
        "supervivencia": "sabiduria",
        "trato_con_animales": "carisma",
    }
)

Modo = Literal["normal", "ventaja", "desventaja"]

_HABILIDADES = frozenset(HABILIDADES_SRD)

#: Alias ES/EN ya normalizados (minúsculas, sin tildes, con ``_``).
_ALIAS: Mapping[str, str] = MappingProxyType(
    {
        "acrobacia": "acrobacias",
        "acrobatics": "acrobacias",
        "athletics": "atletismo",
        "arcana": "c_arcano",
        "arcano": "c_arcano",
        "conocimiento_arcano": "c_arcano",
        "deception": "engano",
        "history": "historia",
        "performance": "interpretacion",
        "actuacion": "interpretacion",
        "intimidation": "intimidacion",
        "investigation": "investigacion",
        "sleight_of_hand": "juego_de_manos",
        "medicine": "medicina",
        "nature": "naturaleza",
        "perception": "percepcion",
        "insight": "perspicacia",
        "persuasion": "persuasion",
        "religion": "religion",
        "stealth": "sigilo",
        "survival": "supervivencia",
        "animal_handling": "trato_con_animales",
        "trato_animal": "trato_con_animales",
    }
)

#: Reglas de intención, de la más específica a la más general. El texto se
#: compara en minúsculas y sin tildes; las claves son fragmentos literales.
_REGLAS_INFERENCIA: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "juego_de_manos",
        (
            "cerradura",
            "cerraduras",
            "lockpick",
            "lock pick",
            "pick a lock",
            "carterista",
            "bolsillo",
            "sleight",
        ),
    ),
    (
        "atletismo",
        (
            "trepar",
            "escalar",
            "saltar",
            "salto",
            "nadar",
            "empujar",
            "forcejear",
            "forzar",
            "a la fuerza",
            "climb",
            "swim",
            "jump",
            "push",
            "shove",
        ),
    ),
    (
        "sigilo",
        (
            "escond",
            "colarse",
            "sigilo",
            "sigilosamente",
            "sin ser visto",
            "stealth",
            "hide",
            "sneak",
        ),
    ),
    (
        "investigacion",
        (
            "buscar",
            "registrar",
            "examinar",
            "inspeccionar",
            "investigar",
            "search",
            "examine",
            "inspect",
            "investigate",
        ),
    ),
    (
        "percepcion",
        (
            "escuchar",
            "observar",
            "vigilar",
            "detectar",
            "oir",
            "notar",
            "listen",
            "watch",
            "observe",
            "perceive",
            "spot",
        ),
    ),
    (
        "medicina",
        (
            "curar",
            "estabilizar",
            "vendar",
            "reanimar",
            "primeros auxilios",
            "heal",
            "stabilize",
            "first aid",
            "medicine",
        ),
    ),
    (
        "trato_con_animales",
        (
            "animal",
            "calmar",
            "montar",
            "cabalgar",
            "handle animal",
            "animal handling",
        ),
    ),
    (
        "persuasion",
        (
            "convencer",
            "negociar",
            "persuadir",
            "sobornar",
            "persuade",
            "convince",
            "negotiate",
        ),
    ),
    (
        "engano",
        ("mentir", "embaucar", "enganar", "engano", "disfraz", "lie", "deceive", "bluff"),
    ),
    (
        "intimidacion",
        ("amenazar", "intimidar", "coaccionar", "intimidate", "threaten"),
    ),
    (
        "supervivencia",
        (
            "rastrear",
            "rastro",
            "orientarse",
            "orientacion",
            "seguir huellas",
            "track",
            "survival",
            "navigate",
            "forage",
        ),
    ),
    ("historia", ("recordar", "historia", "historico", "history", "lore")),
    (
        "c_arcano",
        ("magia", "magico", "runa", "runas", "arcano", "arcana", "magical", "rune"),
    ),
    (
        "interpretacion",
        (
            "actuar",
            "cantar",
            "bailar",
            "tocar un instrumento",
            "interpretar",
            "performance",
            "sing",
            "dance",
        ),
    ),
    (
        "perspicacia",
        (
            "intuir",
            "intuicion",
            "motivos",
            "intenciones",
            "leer a",
            "insight",
            "motive",
            "intention",
        ),
    ),
    ("naturaleza", ("planta", "plantas", "hierba", "hierbas", "naturaleza", "nature")),
    (
        "religion",
        ("deidad", "deidades", "dios", "diosa", "rito", "religion", "deity", "prayer"),
    ),
    (
        "acrobacias",
        (
            "equilibrio",
            "acrobacia",
            "voltereta",
            "caer de pie",
            "balance",
            "tumble",
            "acrobatics",
        ),
    ),
)


def _sin_tildes(texto: str) -> str:
    descompuesto = unicodedata.normalize("NFKD", texto)
    return "".join(caracter for caracter in descompuesto if not unicodedata.combining(caracter))


def _normalizar_texto(texto: str) -> str:
    limpio = _sin_tildes(texto.strip().lower())
    limpio = re.sub(r"[\s-]+", "_", limpio)
    return re.sub(r"_+", "_", limpio).strip("_")


def normalizar_habilidad(texto: str) -> str:
    """Devuelve la habilidad canónica (ES/EN, sin tildes) o ``ValueError``."""
    if not isinstance(texto, str):
        raise ValueError(f"habilidad desconocida: {texto!r}")
    normalizado = _normalizar_texto(texto)
    canonico = _ALIAS.get(normalizado, normalizado)
    if canonico not in _HABILIDADES:
        raise ValueError(f"habilidad desconocida: {texto!r}")
    return canonico


def inferir_habilidad(descripcion: str) -> str | None:
    """Infiere la habilidad por intención (ES/EN) o devuelve ``None``."""
    if not isinstance(descripcion, str):
        return None
    texto = _sin_tildes(descripcion.strip().lower())
    for habilidad, pistas in _REGLAS_INFERENCIA:
        if any(pista in texto for pista in pistas):
            return habilidad
    return None


def modificador_atributo(valor: int) -> int:
    """Modificador SRD ``(valor - 10) // 2`` con floor para impares y < 10."""
    return (valor - 10) // 2


def _normalizar_atributo(texto: str) -> str:
    if not isinstance(texto, str):
        raise ValueError(f"atributo desconocido: {texto!r}")
    normalizado = _normalizar_texto(texto)
    if normalizado not in ATRIBUTOS:
        raise ValueError(f"atributo desconocido: {texto!r}")
    return normalizado


def _lista_competencias(ficha: Ficha, campo: str) -> list[str]:
    valor = getattr(ficha, campo, None) or []
    if not isinstance(valor, list):
        return []
    return [elemento for elemento in valor if isinstance(elemento, str)]


def _tiene_competencia_habilidad(ficha: Ficha, habilidad: str) -> bool:
    for entrada in _lista_competencias(ficha, "competencias_habilidades"):
        try:
            if normalizar_habilidad(entrada) == habilidad:
                return True
        except ValueError:
            continue
    return False


def _tiene_competencia_salvacion(ficha: Ficha, atributo: str) -> bool:
    for entrada in _lista_competencias(ficha, "competencias_salvaciones"):
        try:
            if _normalizar_atributo(entrada) == atributo:
                return True
        except ValueError:
            continue
    return False


def _tirar_d20(modo: Modo, semilla: int | None) -> ResultadoTirada:
    if modo == "normal":
        return tirar("1d20", semilla=semilla)
    if modo == "ventaja":
        return tirar_ventaja("1d20", semilla=semilla)
    if modo == "desventaja":
        return tirar_desventaja("1d20", semilla=semilla)
    raise ValueError(f"modo desconocido: {modo!r}")


@dataclass(frozen=True, slots=True)
class ResultadoPrueba:
    """Resultado inmutable de una prueba de habilidad o salvación."""

    tipo: Literal["habilidad", "salvacion"]
    clave: str
    atributo: str
    tiradas_d20: list[int]
    tirada_elegida: int
    modificador_atributo: int
    bonificador_competencia: int
    modificador_situacional: int
    total: int
    cd: int
    exito: bool
    critico: bool
    pifia: bool


def _resolver(
    ficha: Ficha,
    *,
    tipo: Literal["habilidad", "salvacion"],
    clave: str,
    atributo: str,
    competente: bool,
    cd: int,
    modo: Modo,
    mod_situacional: int,
    semilla: int | None,
) -> ResultadoPrueba:
    tirada = _tirar_d20(modo, semilla)
    elegida = tirada.dados[0]
    # El primer dado de ``tiradas_d20`` es el elegido; el resto, los descartados.
    tiradas = [elegida, *tirada.dados_descartados]
    mod_atributo = modificador_atributo(int(getattr(ficha.atributos, atributo)))
    bono = int(getattr(ficha, "bonificador_competencia", 0)) if competente else 0
    total = elegida + mod_atributo + bono + mod_situacional
    return ResultadoPrueba(
        tipo=tipo,
        clave=clave,
        atributo=atributo,
        tiradas_d20=tiradas,
        tirada_elegida=elegida,
        modificador_atributo=mod_atributo,
        bonificador_competencia=bono,
        modificador_situacional=mod_situacional,
        total=total,
        cd=cd,
        exito=total >= cd,
        critico=tirada.critico,
        pifia=tirada.pifia,
    )


def resolver_prueba_habilidad(
    ficha: Ficha,
    habilidad: str,
    cd: int,
    *,
    modo: Modo = "normal",
    mod_situacional: int = 0,
    semilla: int | None = None,
) -> ResultadoPrueba:
    """Resuelve una prueba de habilidad con tirada real de ``dados``."""
    clave = normalizar_habilidad(habilidad)
    return _resolver(
        ficha,
        tipo="habilidad",
        clave=clave,
        atributo=HABILIDAD_A_ATRIBUTO[clave],
        competente=_tiene_competencia_habilidad(ficha, clave),
        cd=cd,
        modo=modo,
        mod_situacional=mod_situacional,
        semilla=semilla,
    )


def resolver_salvacion(
    ficha: Ficha,
    atributo: str,
    cd: int,
    *,
    modo: Modo = "normal",
    mod_situacional: int = 0,
    semilla: int | None = None,
) -> ResultadoPrueba:
    """Resuelve una salvación por atributo con tirada real de ``dados``."""
    clave = _normalizar_atributo(atributo)
    return _resolver(
        ficha,
        tipo="salvacion",
        clave=clave,
        atributo=clave,
        competente=_tiene_competencia_salvacion(ficha, clave),
        cd=cd,
        modo=modo,
        mod_situacional=mod_situacional,
        semilla=semilla,
    )
