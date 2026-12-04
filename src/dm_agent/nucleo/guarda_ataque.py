"""Guarda determinista de ataque (DM-18h): un "sigo atacando" no se narra sin mecánica.

Un modelo local pequeño puede responder a una orden corta de ataque con pura prosa. Esta
capa, solo lectura, decide **antes** del turno si el mensaje es un ataque del jugador en su
turno de combate y contra quién; `TurnoDurable` exige después el `tool_result` y, si falta,
fuerza la tool o la ejecuta desde el runtime.

La detección es deliberadamente conservadora: el mensaje debe **empezar** por una forma de
atacar y el resto solo puede contener relleno, nombres de enemigos o el arma equipada.
Preguntas, negaciones, condicionales, conjuros, otros objetivos y acciones compuestas quedan
fuera y las resuelve el modelo como siempre.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from dm_agent.esquemas.combate import CombateNarrativo, EnemigoCombate
from dm_agent.estado.combate import GestorCombateNarrativo
from dm_agent.estado.gestor import ErrorEstado
from dm_agent.herramientas.equipo import catalogo_objetos_srd
from dm_agent.nucleo.contexto_operativo import combate_en_curso
from dm_agent.reglas.equipo import ErrorReglasEquipo, FuenteAtaque, resolver_fuente_ataque
from dm_agent.reglas.habilidades import modificador_atributo

TOOL_ATAQUE = "combate_atacar_enemigo"

TOOLS_ACCION_COMBATE_JUGADOR = frozenset(
    {
        TOOL_ATAQUE,
        "combate_dano_enemigo",
        "combate_registrar_accion_turno",
        "conjuros_lanzar",
        "equipo_usar_consumible",
        "inventario_usar_consumible_curacion",
    }
)

# `registrar_accion_turno` solo anota texto (y el motor la usa para mover enemigos): ni
# cumple la guarda ni dice qué hizo el jugador la última vez.
TOOLS_CON_MECANICA_DE_JUGADOR = TOOLS_ACCION_COMBATE_JUGADOR - {"combate_registrar_accion_turno"}

_ESTADOS_FUERA = frozenset({"derrotado", "huido", "inactivo"})
_MAX_PALABRAS = 12

_PREFIJO = r"(?:(?:yo|vale|ok|okay|pues|entonces|bueno|venga|ahora|y) )*"
_ATAQUE = re.compile(
    rf"^{_PREFIJO}(?:"
    r"(?:(?:le|lo|la|les|los|las) )?"
    r"(?:ataco|atacamos|golpeo|apunalo|disparo|remato|arremeto|embisto|acometo)"
    r"|(?:le|les) (?:pego|asesto|doy(?=$| otr| de nuevo| con | un golpe| un tajo))"
    r"|(?:sigo|seguimos|continuo|continuamos) "
    r"(?:atacando|golpeando|pegando|disparando|dando)(?:le|lo|la)?"
    r"|(?:(?:vuelvo a|voy a|quiero|intento) )?"
    r"(?:atacar|golpear|pegar|disparar|rematar)(?:le|lo|la)?"
    r"|(?:otro|nuevo) (?:ataque|golpe|tajo)"
    r")(?= |$)"
)
_CONTINUACION = re.compile(
    rf"^{_PREFIJO}(?:"
    r"(?:sigo|continuo)(?: igual| asi| dandole| con lo mismo)?"
    r"|otra vez|de nuevo|una vez mas|lo mismo|repito(?: el ataque)?"
    r")$"
)
# Matices tácticos que acompañan al ataque sin cambiarlo; se recortan antes de reconocerlo.
_MATIZ_PREVIO = re.compile(
    rf"^({_PREFIJO})aprovecho (?:que (?:esta )?(?:herido|distraido|aturdido|caido) "
    r"|(?:(?:su|la|el|esta|este) )?"
    r"(?:debilidad|apertura|hueco|descuido|distraccion|ventaja|momento|ocasion|oportunidad) )"
    r"(?:(?:y|para) )?"
)
_MATIZ_FINAL = re.compile(
    r" (?:(?:y )?no (?:le |lo |la )?(?:dejo|permito) que (?:se )?"
    r"(?:retire|escape|huya|recupere|levante|reaccione|aleje)"
    r"|sin (?:dejarle|permitirle) (?:retirarse|escapar|huir|reaccionar|respirar)"
    r"|antes de que (?:se )?(?:retire|escape|huya|recupere|levante|reaccione|aleje)"
    r"|aprovechando (?:su|la|el) (?:debilidad|apertura|hueco|descuido|distraccion|ventaja))$"
)
_RELLENO = frozenset(
    re.findall(
        r"[a-z]+",
        "a al con contra de del el en la las le lo los mi mis su un una uno y que hasta "
        "otra otro vez nuevo mas ahora mismo tambien igual "
        "el ella ese esa este esta "
        "enemigo enemiga bicho criatura monstruo adversario rival "
        "arma golpe tajo ataque fuerza fuerzas furia rabia todo toda todas ganas "
        "matarlo matarla rematarlo rematarla caiga",
    )
)


@dataclass(frozen=True, slots=True)
class GuardaAtaque:
    """Ataque que el turno debe resolver mecánicamente."""

    campaña_id: str
    combate_id: str
    atacante_id: str
    enemigo_id: str
    enemigo_nombre: str
    arma_id: str | None = None
    modificador_ataque: int = 0
    dano: str = "1d1"
    tipo_dano: str = "contundente"

    def argumentos_runtime(self) -> dict[str, Any]:
        """Argumentos del ataque ejecutado por el runtime, con la mecánica ya calculada."""
        extra: dict[str, Any] = {"modificador_ataque": self.modificador_ataque}
        if self.arma_id is not None:
            extra["arma_id"] = self.arma_id
        else:
            extra.update(dano=self.dano, tipo_dano=self.tipo_dano)
        return {**self.argumentos(), **extra}

    def argumentos(self) -> dict[str, Any]:
        return {
            "campaña_id": self.campaña_id,
            "combate_id": self.combate_id,
            "atacante_id": self.atacante_id,
            "enemigo_id": self.enemigo_id,
        }

    def coincide(self, argumentos: Mapping[str, Any]) -> bool:
        return all(argumentos.get(k) == v for k, v in self.argumentos().items())


@dataclass(frozen=True, slots=True)
class ObjetivoAmbiguo:
    """Hay intención de atacar pero no un objetivo único: se pregunta al jugador."""

    pregunta: str


def _palabras(texto: str) -> list[str]:
    nfkd = unicodedata.normalize("NFKD", texto.lower())
    plano = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+", plano)


def _palabras_enemigo(enemigo: EnemigoCombate) -> set[str]:
    ident = enemigo.id.split(":", 1)[-1]
    return set(_palabras(f"{enemigo.nombre} {ident}")) - {"de", "del", "el", "la", "los", "las"}


def _en_pie(enemigo: EnemigoCombate) -> bool:
    return enemigo.hp_actual > 0 and enemigo.estado.strip().lower() not in _ESTADOS_FUERA


def _es_arma_equipada(palabra: str, armas: set[str]) -> bool:
    return palabra in armas or (len(palabra) >= 4 and any(a[:5] == palabra[:5] for a in armas))


def _ultimo_objetivo(
    historial: Sequence[Mapping[str, Any]], combate: CombateNarrativo
) -> tuple[str | None, bool]:
    """(último enemigo atacado en este combate, ¿fue un ataque la última acción?)."""
    ultima_es_ataque: bool | None = None
    for ev in reversed(historial):
        if ev.get("tipo") != "tool_result" or ev.get("ok") is not True:
            continue
        nombre = ev.get("nombre_api")
        if nombre not in TOOLS_CON_MECANICA_DE_JUGADOR:
            continue
        resultado = ev.get("resultado")
        es_ataque = (
            nombre == TOOL_ATAQUE
            and isinstance(resultado, Mapping)
            and resultado.get("combate_id") == combate.id
            and resultado.get("atacante_id") == combate.personaje_id
        )
        if ultima_es_ataque is None:
            ultima_es_ataque = es_ataque
        if es_ataque:
            assert isinstance(resultado, Mapping)
            return str(resultado.get("enemigo_id")), ultima_es_ataque
    return None, False


def _armas_equipadas(ficha: Any) -> list[tuple[FuenteAtaque, set[str]]]:
    """Armas equipadas que el motor sabe resolver, con las palabras que las nombran."""
    armas: list[tuple[FuenteAtaque, set[str]]] = []
    catalogo = catalogo_objetos_srd()
    for objeto in ficha.inventario if ficha is not None else []:
        if not objeto.equipado:
            continue
        try:
            fuente = resolver_fuente_ataque(ficha, arma_id=objeto.id, catalogo_objetos=catalogo)
        except ErrorReglasEquipo:
            continue
        armas.append((fuente, set(_palabras(objeto.nombre))))
    return armas


def _ultima_arma(historial: Sequence[Mapping[str, Any]], combate: CombateNarrativo) -> str | None:
    for ev in reversed(historial):
        if ev.get("tipo") != "tool_result" or ev.get("ok") is not True:
            continue
        resultado = ev.get("resultado")
        if (
            ev.get("nombre_api") == TOOL_ATAQUE
            and isinstance(resultado, Mapping)
            and resultado.get("combate_id") == combate.id
            and resultado.get("atacante_id") == combate.personaje_id
        ):
            arma = resultado.get("arma_id")
            return str(arma) if arma else None
    return None


def _mecanica_ataque(
    ficha: Any,
    armas: Sequence[tuple[FuenteAtaque, set[str]]],
    nombradas: set[str],
    ultima_arma: str | None,
) -> dict[str, Any]:
    """Arma nombrada, si no la del último golpe, si no la primera equipada; sin arma, puños."""
    if armas:
        fuente, _ = max(
            armas,
            key=lambda a: (len(nombradas & a[1]), a[0].objeto_id == ultima_arma),
        )
        return {
            "arma_id": fuente.objeto_id,
            "modificador_ataque": fuente.modificador_ataque,
            "dano": fuente.dano,
            "tipo_dano": fuente.tipo_dano,
        }
    if ficha is None:
        return {}
    fuerza = modificador_atributo(int(ficha.atributos.fuerza))
    return {
        "modificador_ataque": fuerza + int(ficha.bonificador_competencia),
        "dano": f"1d1{fuerza:+d}" if fuerza else "1d1",
        "tipo_dano": "contundente",
    }


def _pregunta(candidatos: Sequence[EnemigoCombate]) -> str:
    nombres = [e.nombre for e in candidatos]
    etiquetas = [
        f"{e.nombre} ({e.id.split(':', 1)[-1]})" if nombres.count(e.nombre) > 1 else e.nombre
        for e in candidatos
    ]
    return (
        f"¿A quién atacas? Siguen en pie: {', '.join(etiquetas)}. "
        f"Dilo con su nombre, por ejemplo «ataco a {etiquetas[0]}». No pierdes el turno."
    )


def evaluar_guarda_ataque(
    texto: str,
    *,
    campaña_id: str | None,
    gestor_combate: GestorCombateNarrativo | None,
    gestor_estado: Any | None,
    historial: Sequence[Mapping[str, Any]],
) -> GuardaAtaque | ObjetivoAmbiguo | None:
    """Decide si `texto` obliga a un ataque mecánico. No escribe nada.

    `None` salvo que haya combate con iniciativa, sea el turno del jugador (con HP) y el
    mensaje sea una orden corta de atacar o de continuar el ataque anterior.
    """
    if "?" in texto or "¿" in texto or not campaña_id or gestor_combate is None:
        return None
    palabras = _palabras(texto)
    if not palabras or len(palabras) > _MAX_PALABRAS:
        return None
    frase = _MATIZ_FINAL.sub("", _MATIZ_PREVIO.sub(r"\1", " ".join(palabras)))
    ataque = _ATAQUE.match(frase)
    continuacion = _CONTINUACION.match(frase)
    if ataque is None and continuacion is None:
        return None

    try:
        combate = combate_en_curso(gestor_combate, campaña_id)
        if combate is None or not combate.orden_iniciativa:
            return None
        turno = combate.orden_iniciativa[
            combate.indice_turno_actual % len(combate.orden_iniciativa)
        ]
        if not turno.es_personaje:
            return None
        ficha = (
            gestor_estado.cargar_ficha(campaña_id, combate.personaje_id)
            if gestor_estado is not None
            else None
        )
    except (ErrorEstado, OSError, ValueError):
        return None
    if ficha is not None and ficha.hp_actual <= 0:
        return None

    vivos = [e for e in combate.enemigos if _en_pie(e)]
    if not vivos:
        return None
    ultimo, ultima_accion_fue_ataque = _ultimo_objetivo(historial, combate)

    nombrados: set[str] = set()
    armas_equipadas = _armas_equipadas(ficha)
    armas = set().union(*(nombres for _, nombres in armas_equipadas))
    if ataque is not None:
        de_enemigos = set().union(*(_palabras_enemigo(e) for e in combate.enemigos))
        anterior = ""
        for palabra in frase[ataque.end() :].split():
            # La «a» de «Goblin A» solo cuenta detrás del nombre; si no, es preposición.
            if palabra in de_enemigos and (palabra != "a" or anterior in de_enemigos):
                nombrados.add(palabra)
            elif palabra not in _RELLENO and not _es_arma_equipada(palabra, armas):
                return None
            anterior = palabra
    elif not ultima_accion_fue_ataque:
        return None

    candidatos = vivos
    distintivas = nombrados - _RELLENO
    if distintivas:
        puntos = {e.id: len(nombrados & _palabras_enemigo(e)) for e in vivos}
        mejor = max(len(distintivas & _palabras_enemigo(e)) for e in vivos)
        if mejor == 0:
            return None
        candidatos = [e for e in vivos if len(distintivas & _palabras_enemigo(e)) == mejor]
        tope = max(puntos[e.id] for e in candidatos)
        candidatos = [e for e in candidatos if puntos[e.id] == tope]

    if len(candidatos) > 1:
        candidatos_previos = [e for e in candidatos if e.id == ultimo]
        if not candidatos_previos:
            return ObjetivoAmbiguo(_pregunta(candidatos))
        candidatos = candidatos_previos

    objetivo = candidatos[0]
    return GuardaAtaque(
        campaña_id=campaña_id,
        combate_id=combate.id,
        atacante_id=combate.personaje_id,
        enemigo_id=objetivo.id,
        enemigo_nombre=objetivo.nombre,
        **_mecanica_ataque(
            ficha,
            armas_equipadas,
            set(frase.split()) - _RELLENO - set().union(*map(_palabras_enemigo, combate.enemigos)),
            _ultima_arma(historial, combate),
        ),
    )


def guarda_vigente(guarda: GuardaAtaque, gestor_combate: GestorCombateNarrativo | None) -> bool:
    """El combate sigue abierto y el objetivo en pie (una tool del turno pudo cambiarlo)."""
    if gestor_combate is None:
        return False
    combate = combate_en_curso(gestor_combate, guarda.campaña_id)
    return (
        combate is not None
        and combate.id == guarda.combate_id
        and any(e.id == guarda.enemigo_id and _en_pie(e) for e in combate.enemigos)
    )


def narracion_de_respaldo(guarda: GuardaAtaque, resultado: Mapping[str, Any]) -> str:
    """Texto fiel al `tool_result` cuando el modelo no sabe narrarlo."""
    error = resultado.get("error") or "; ".join(str(e) for e in resultado.get("errores") or [])
    if error:
        return (
            f"No se ha podido resolver tu ataque contra {guarda.enemigo_nombre}: {error}. "
            "No ha ocurrido nada."
        )
    if resultado.get("impacta"):
        return (
            f"Tu ataque alcanza a {guarda.enemigo_nombre} y le causa "
            f"{resultado.get('dano', 0)} de daño."
        )
    return f"Tu ataque contra {guarda.enemigo_nombre} falla."
