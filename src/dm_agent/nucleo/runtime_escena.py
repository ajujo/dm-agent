"""Thin runtime autónomo de validación y proyección de escena (DM-17, D-VISION-04).

Capa 100 % read-only sobre ``GuionAventura``, ``EstadoPartida`` (``M``) y ``Ficha``:
no mantiene estado paralelo y no escribe en disco.

Valida intenciones del jugador antes de consumir turno contra la escena autoritativa
y las reglas de recursos (accesos inexistentes, cerraduras/requisitos incumplidos,
conjuros sin huecos o no conocidos, consumibles ausentes). Toda imposibilidad mecánica
verificable devuelve ``ok=False`` y ``consumir_turno=False``.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass

from dm_agent.esquemas.aventura import AventuraEstado
from dm_agent.esquemas.catalogo import EntradaConjuro
from dm_agent.esquemas.ficha import Ficha
from dm_agent.esquemas.guion import (
    Acceso,
    Escena,
    GuionAventura,
    Requisito,
    TipoAcceso,
    TipoRequisito,
    Visibilidad,
)
from dm_agent.esquemas.guion_validacion import ErrorGuion
from dm_agent.estado.gestor import ErrorEstado, ErrorEstadoNoEncontrado, GestorEstado
from dm_agent.herramientas.conjuros import _catalogo_conjuros
from dm_agent.memoria.contexto_guion import ConstructorContextoGuion
from dm_agent.nucleo.disclosure import ErrorDisclosure, proyectar
from dm_agent.reglas.conjuros import atributo_lanzamiento, validar_lanzamiento

_VERBOS_TRANSITO: tuple[str, ...] = (
    "salgo",
    "salir",
    "escapo",
    "escapar",
    "huyo",
    "huir",
    "cruzo",
    "cruzar",
    "atravieso",
    "atravesar",
    "entro",
    "entrar",
    "abro",
    "abrir",
    "trepo",
    "trepar",
    "subo",
    "subir",
    "bajo",
    "bajar",
    "paso",
    "pasar",
    "me meto",
    "meterme",
    "salto",
    "saltar",
    "me cuelo",
    "colarme",
    "me tiro",
    "tirarme",
    "me asomo",
    "asomarme",
    "voy por",
    "ir por",
    "uso la",
    "usar la",
    "uso el",
    "usar el",
    "fuerzo",
    "forzar",
)

_VERBOS_CONJURO: tuple[str, ...] = (
    "lanzo",
    "lanzar",
    "conjuro",
    "conjurar",
    "uso",
    "usar",
    "invoco",
    "invocar",
    "echo",
    "echar",
    "tiro",
    "tirar",
    "casteo",
    "castear",
    "empleo",
    "emplear",
)

_VERBOS_CONSUMO: tuple[str, ...] = (
    "bebo",
    "beber",
    "me bebo",
    "beberme",
    "tomo",
    "tomar",
    "me tomo",
    "tomarme",
    "consumo",
    "consumir",
    "uso mi",
    "usar mi",
    "uso la",
    "usar la",
    "uso una",
    "usar una",
)

_VERBOS_RECOLECCION: tuple[str, ...] = (
    "recojo",
    "recoger",
    "busco",
    "buscar",
    "miro",
    "mirar",
    "examino",
    "examinar",
    "cojo",
    "coger",
    "guardo",
    "guardar",
)

_SUSTANTIVOS_ACCESO: dict[str, TipoAcceso] = {
    "ventana": TipoAcceso.VENTANA,
    "ventanas": TipoAcceso.VENTANA,
    "ventanal": TipoAcceso.VENTANA,
    "ventanuco": TipoAcceso.VENTANA,
    "puerta": TipoAcceso.PUERTA,
    "puertas": TipoAcceso.PUERTA,
    "porton": TipoAcceso.PUERTA,
    "compuerta": TipoAcceso.PUERTA,
    "escalera": TipoAcceso.ESCALERA,
    "escaleras": TipoAcceso.ESCALERA,
    "escalinata": TipoAcceso.ESCALERA,
    "pasaje": TipoAcceso.PASAJE,
    "pasadizo": TipoAcceso.PASAJE,
    "tunel": TipoAcceso.PASAJE,
    "pasillo": TipoAcceso.PASAJE,
    "arco": TipoAcceso.ARCO,
    "arcada": TipoAcceso.ARCO,
}

_ETIQUETA_TIPO_ACCESO: dict[TipoAcceso, str] = {
    TipoAcceso.VENTANA: "ventana",
    TipoAcceso.PUERTA: "puerta",
    TipoAcceso.ARCO: "arco",
    TipoAcceso.ESCALERA: "escalera",
    TipoAcceso.PASAJE: "pasaje",
    TipoAcceso.SALIDA: "salida",
}


_PATRON_DIALOGO_INICIAL = re.compile(
    r"^(?:¿|(?:(?:le|les|me|se)\s+)?(?:pregunto|preguntamos|consulto|consultamos|hablo|hablamos"
    r"|digo|decimos|comento|comentamos|cuestiono|interrogo|pido\s+(?:a|al)\b|charlo"
    r"|intento\s+(?:hablar|preguntar|convencer|persuadir)|trato\s+de\s+(?:hablar|preguntar)"
    r"|susurro|grito|respondo|contesto|saludo|negocio|convenzo|persuado)\b)"
)
_PATRON_ACCION_TRAS_DIALOGO = re.compile(
    r"(?:[.;,]|\by\s+(?:luego|despues|acto\s+seguido)|\bluego|\bdespues|\bentonces)\s+"
    r"(?:abro|entro|salgo|cruzo|atravieso|fuerzo|salto|trepo|subo|bajo|paso|huyo|escapo)\b"
)


def _normalizar(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto)
    sin_tildes = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", sin_tildes.lower()).strip()


def _contiene_frase(texto_norm: str, frase: str) -> bool:
    patron = rf"(?<![a-z0-9_]){re.escape(frase)}(?![a-z0-9_])"
    return re.search(patron, texto_norm) is not None


@dataclass(frozen=True, slots=True)
class EscenaActual:
    """Vista read-only de la escena actual del guion y sus accesos efectivos."""

    escena: Escena
    capitulo_id: str
    aventura_id: str
    accesos_retorno: tuple[Acceso, ...] = ()
    flags_activas: frozenset[str] = frozenset()
    escenas_visitadas: frozenset[str] = frozenset()

    @property
    def accesos_visibles(self) -> tuple[Acceso, ...]:
        """Accesos físicamente disponibles para el jugador (excluye ``OCULTO``)."""
        todos = [*self.escena.accesos, *self.accesos_retorno]
        return tuple(a for a in todos if a.visibilidad is Visibilidad.JUGADOR)


@dataclass(frozen=True, slots=True)
class ResultadoValidacionAccion:
    """Resultado de validar una intención contra escena y ficha."""

    ok: bool
    motivo: str = ""
    codigo: str = ""
    consumir_turno: bool = True
    sugerencia: str = ""


def _envolver_escena(escena: EscenaActual | Escena) -> EscenaActual:
    if isinstance(escena, EscenaActual):
        return escena
    return EscenaActual(escena=escena, capitulo_id="", aventura_id="")


def _buscar_conjuro_en_intencion(
    texto_norm: str,
    catalogo: Mapping[str, EntradaConjuro],
) -> EntradaConjuro | None:
    tiene_verbo = any(_contiene_frase(texto_norm, verbo) for verbo in _VERBOS_CONJURO)
    es_pregunta_pura = texto_norm.endswith("?") and not tiene_verbo
    if es_pregunta_pura:
        return None
    candidatos = sorted(catalogo.values(), key=lambda c: len(c.nombre), reverse=True)
    for conjuro in candidatos:
        nombre_norm = _normalizar(conjuro.nombre)
        id_espacios = _normalizar(conjuro.id.replace("_", " "))
        menciona = _contiene_frase(texto_norm, nombre_norm) or _contiene_frase(
            texto_norm, id_espacios
        )
        if not menciona:
            continue
        if tiene_verbo or texto_norm.startswith(nombre_norm) or texto_norm.startswith(id_espacios):
            return conjuro
    return None


def _conoce_algun_truco(ficha: Ficha, catalogo: Mapping[str, EntradaConjuro]) -> bool:
    for entrada in ficha.conjuros_conocidos:
        local = entrada.rsplit(":", 1)[-1].strip().lower()
        conjuro = catalogo.get(local)
        if conjuro is not None and conjuro.coste_huecos == 0:
            return True
    return False


def _validar_conjuro(
    texto_norm: str,
    ficha: Ficha,
    catalogo: Mapping[str, EntradaConjuro],
) -> ResultadoValidacionAccion | None:
    conjuro = _buscar_conjuro_en_intencion(texto_norm, catalogo)
    if conjuro is not None:
        if ficha.hp_actual <= 0:
            return ResultadoValidacionAccion(
                ok=False,
                codigo="PERSONAJE_CAIDO",
                motivo=f"{ficha.nombre} está a 0 HP y no puede lanzar {conjuro.nombre}.",
                consumir_turno=False,
                sugerencia="Necesitas curación o estabilizarte antes de actuar.",
            )
        valido, motivo = validar_lanzamiento(ficha, conjuro)
        if not valido:
            codigo = "SIN_HUECOS_CONJURO" if "huecos" in motivo.lower() else "CONJURO_INVALIDO"
            return ResultadoValidacionAccion(
                ok=False,
                codigo=codigo,
                motivo=f"No puedes lanzar {conjuro.nombre}: {motivo}.",
                consumir_turno=False,
                sugerencia="Elige otra acción disponible; no pierdes el turno.",
            )
        return ResultadoValidacionAccion(ok=True, consumir_turno=True)

    tiene_verbo = any(_contiene_frase(texto_norm, verbo) for verbo in _VERBOS_CONJURO)
    menciona_conjuro = any(
        _contiene_frase(texto_norm, palabra) for palabra in ("conjuro", "hechizo")
    )
    if not (tiene_verbo and menciona_conjuro):
        return None

    if ficha.hp_actual <= 0:
        return ResultadoValidacionAccion(
            ok=False,
            codigo="PERSONAJE_CAIDO",
            motivo=f"{ficha.nombre} está a 0 HP y no puede lanzar conjuros.",
            consumir_turno=False,
            sugerencia="Necesitas curación o estabilizarte antes de actuar.",
        )
    if atributo_lanzamiento(ficha.clase_id or ficha.clase) is None and not ficha.conjuros_conocidos:
        return ResultadoValidacionAccion(
            ok=False,
            codigo="CONJURO_INVALIDO",
            motivo=f"{ficha.nombre} ({ficha.clase}) no tiene capacidad ni conjuros para lanzar.",
            consumir_turno=False,
            sugerencia="Realiza una acción física o usa tu equipo; no pierdes el turno.",
        )
    pide_nivel = any(
        _contiene_frase(texto_norm, tok)
        for tok in ("nivel 1", "nivel 2", "nivel 3", "hueco", "huecos")
    )
    if ficha.huecos_conjuro_actual <= 0 and (
        pide_nivel or not _conoce_algun_truco(ficha, catalogo)
    ):
        return ResultadoValidacionAccion(
            ok=False,
            codigo="SIN_HUECOS_CONJURO",
            motivo=f"{ficha.nombre} no tiene huecos de conjuro disponibles.",
            consumir_turno=False,
            sugerencia="Usa un truco/cantrip, un arma o descansa primero; no pierdes el turno.",
        )
    return ResultadoValidacionAccion(ok=True, consumir_turno=True)


def _posee_objeto_requisito(ref: str, escena: Escena, ficha: Ficha) -> bool:
    slug = ref.rsplit(":", 1)[-1].strip().lower()
    nombre_obj_escena = next((o.nombre for o in escena.objetos if o.id == ref), "")
    nombre_obj_norm = _normalizar(nombre_obj_escena)
    slug_espacios = slug.replace("_", " ")
    for item in ficha.inventario:
        if item.cantidad <= 0:
            continue
        item_local = item.id.rsplit(":", 1)[-1].strip().lower()
        cat_local = (item.catalogo_id or "").rsplit(":", 1)[-1].strip().lower()
        item_nombre_norm = _normalizar(item.nombre)
        if item.id == ref or item_local == slug or cat_local == slug:
            return True
        if nombre_obj_norm and nombre_obj_norm in item_nombre_norm:
            return True
        if slug_espacios and slug_espacios in item_nombre_norm:
            return True
    return False


def _evaluar_requisito_acceso(
    requisito: Requisito,
    acceso: Acceso,
    escena_actual: EscenaActual,
    ficha: Ficha,
) -> str | None:
    if requisito.tipo is TipoRequisito.OBJETO:
        if not _posee_objeto_requisito(requisito.ref, escena_actual.escena, ficha):
            return (
                requisito.mensaje_fallo
                or requisito.descripcion
                or f"'{acceso.nombre}' requiere '{requisito.ref}'."
            )
        return None
    if requisito.tipo is TipoRequisito.CONDICION:
        if requisito.ref in ficha.condiciones:
            return (
                requisito.mensaje_fallo
                or requisito.descripcion
                or f"La condición '{requisito.ref}' impide usar '{acceso.nombre}'."
            )
        return None
    if requisito.tipo is TipoRequisito.FLAG:
        if requisito.ref not in escena_actual.flags_activas:
            return (
                requisito.mensaje_fallo
                or requisito.descripcion
                or f"'{acceso.nombre}' aún no está desbloqueado."
            )
        return None
    if requisito.tipo is TipoRequisito.ESCENA_VISITADA:
        if requisito.ref not in escena_actual.escenas_visitadas:
            return (
                requisito.mensaje_fallo
                or requisito.descripcion
                or f"Debes visitar '{requisito.ref}' antes de usar '{acceso.nombre}'."
            )
        return None
    return None


def _requisitos_de_acceso(acceso: Acceso) -> list[Requisito]:
    requisitos: list[Requisito] = []
    if acceso.requisito is not None:
        requisitos.append(acceso.requisito)
    if acceso.cerradura is not None and acceso.cerradura.estado_inicial == "cerrada":
        requisitos.append(acceso.cerradura.requisito)
    return requisitos


def _elegir_accesos_objetivo(texto_norm: str, accesos_del_tipo: list[Acceso]) -> list[Acceso]:
    coincidentes = [
        acceso
        for acceso in accesos_del_tipo
        if _contiene_frase(texto_norm, _normalizar(acceso.nombre))
        or any(_contiene_frase(texto_norm, _normalizar(alias)) for alias in acceso.alias)
    ]
    return coincidentes or accesos_del_tipo


def _es_dialogo_social(texto_norm: str) -> bool:
    """True si la intención es hablar/preguntar a alguien o una pregunta pura (sin acción física)."""
    if _PATRON_ACCION_TRAS_DIALOGO.search(texto_norm):
        return False
    return _PATRON_DIALOGO_INICIAL.match(texto_norm) is not None


# Mirar, comprobar o preguntar no es intentar cruzar: esas frases llegan al DM.
_PATRON_INSPECCION = re.compile(
    r"^(?:(?:y|yo|luego|despues|primero|ahora|intento|quiero|voy a|me acerco (?:a|y)) )*"
    r"(?:examino|examinar|miro|mirar|observo|observar|inspecciono|inspeccionar|reviso|revisar"
    r"|estudio|estudiar|compruebo|comprobar|analizo|analizar|escucho|escuchar|palpo|palpar)\b"
)
_PATRON_CLAUSULAS = re.compile(r"[.;,!]|(?=¿)|(?<=\?)| y (?=\S)")


def _texto_de_accion(texto_norm: str) -> str:
    """El mensaje sin sus preguntas ni inspecciones."""
    acciones: list[str] = []
    for frase in re.split(r"(?<=[.;!?])|(?=¿)", texto_norm):
        if "?" in frase or frase.startswith("¿"):
            continue
        acciones += [
            clausula
            for parte in _PATRON_CLAUSULAS.split(frase)
            if (clausula := parte.strip()) and not _PATRON_INSPECCION.match(clausula)
        ]
    return " . ".join(acciones)


def _bloqueo_por_objeto_oculto(requisito: Requisito, escena: Escena) -> bool:
    """El requisito nombra un objeto que el jugador todavía no tiene a la vista."""
    if requisito.tipo is not TipoRequisito.OBJETO:
        return False
    objeto = next((o for o in escena.objetos if o.id == requisito.ref), None)
    return objeto is None or objeto.visibilidad is not Visibilidad.JUGADOR


def _motivo_sin_spoiler(acceso: Acceso) -> str:
    sujeto = (
        "La puerta está cerrada" if acceso.tipo is TipoAcceso.PUERTA else "El paso está cerrado"
    )
    return f"{sujeto} y no cede. Examina el entorno o busca otra forma de abrirlo."


def _validar_acceso_escena(
    texto_norm: str,
    escena_actual: EscenaActual,
    ficha: Ficha,
) -> ResultadoValidacionAccion | None:
    accion = _texto_de_accion(texto_norm)
    tiene_verbo_transito = any(_contiene_frase(accion, v) for v in _VERBOS_TRANSITO)
    if not tiene_verbo_transito:
        return None
    if _es_dialogo_social(texto_norm):
        return None

    tipos_mencionados: list[TipoAcceso] = []
    for palabra, tipo in _SUSTANTIVOS_ACCESO.items():
        if _contiene_frase(texto_norm, palabra) and tipo not in tipos_mencionados:
            tipos_mencionados.append(tipo)
    if not tipos_mencionados:
        return None

    if ficha.hp_actual <= 0:
        return ResultadoValidacionAccion(
            ok=False,
            codigo="PERSONAJE_CAIDO",
            motivo=f"{ficha.nombre} está a 0 HP y no puede desplazarse.",
            consumir_turno=False,
            sugerencia="Necesitas curación antes de cruzar o abrir salidas.",
        )

    accesos_visibles = escena_actual.accesos_visibles
    for tipo in tipos_mencionados:
        del_tipo = [a for a in accesos_visibles if a.tipo is tipo]
        if not del_tipo:
            disponibles = ", ".join(
                f"{a.nombre} ({_ETIQUETA_TIPO_ACCESO.get(a.tipo, str(a.tipo))})"
                for a in accesos_visibles
            )
            detalle_disp = (
                f" Salidas visibles: {disponibles}."
                if disponibles
                else " No hay salidas visibles disponibles desde aquí."
            )
            etiqueta = _ETIQUETA_TIPO_ACCESO.get(tipo, str(tipo))
            return ResultadoValidacionAccion(
                ok=False,
                codigo="ACCESO_INEXISTENTE",
                motivo=f"En '{escena_actual.escena.titulo}' no hay ninguna {etiqueta}.{detalle_disp}",
                consumir_turno=False,
                sugerencia="Elige una salida o acción acorde a la escena; no pierdes el turno.",
            )

        objetivos = _elegir_accesos_objetivo(texto_norm, del_tipo)
        errores_bloqueo: list[tuple[str, bool]] = []
        alguno_abierto = False
        for acceso in objetivos:
            bloqueos: list[tuple[str, bool]] = []
            for req in _requisitos_de_acceso(acceso):
                msg = _evaluar_requisito_acceso(req, acceso, escena_actual, ficha)
                if msg is None:
                    continue
                oculto = _bloqueo_por_objeto_oculto(req, escena_actual.escena)
                bloqueos.append((_motivo_sin_spoiler(acceso) if oculto else msg, oculto))
            if not bloqueos:
                alguno_abierto = True
                break
            errores_bloqueo.extend(bloqueos)

        if not alguno_abierto and errores_bloqueo:
            motivo, oculto = next((e for e in errores_bloqueo if e[1]), errores_bloqueo[0])
            return ResultadoValidacionAccion(
                ok=False,
                codigo="ACCESO_BLOQUEADO",
                motivo=motivo,
                consumir_turno=False,
                sugerencia=""
                if oculto
                else "Consigue o cumple el requisito indicado o intenta otra acción.",
            )

    return ResultadoValidacionAccion(ok=True, consumir_turno=True)


def _hay_pocion_a_la_vista(escena: Escena) -> bool:
    return any(
        objeto.visibilidad is Visibilidad.JUGADOR
        and objeto.recogible
        and ("pocion" in _normalizar(objeto.id) or "pocion" in _normalizar(objeto.nombre))
        for objeto in escena.objetos
    )


def _validar_consumible(
    texto_norm: str, escena: Escena, ficha: Ficha
) -> ResultadoValidacionAccion | None:
    if any(_contiene_frase(texto_norm, verbo) for verbo in _VERBOS_RECOLECCION):
        return None
    tiene_verbo_consumo = any(_contiene_frase(texto_norm, verbo) for verbo in _VERBOS_CONSUMO)
    menciona_pocion = _contiene_frase(texto_norm, "pocion") or _contiene_frase(
        texto_norm, "pociones"
    )
    if not (tiene_verbo_consumo and menciona_pocion):
        return None
    tiene_pocion = any(
        item.cantidad > 0
        and (
            "pocion" in _normalizar(item.id)
            or "pocion" in _normalizar(item.nombre)
            or item.categoria == "consumible"
        )
        for item in ficha.inventario
    )
    if not tiene_pocion and not _hay_pocion_a_la_vista(escena):
        return ResultadoValidacionAccion(
            ok=False,
            codigo="OBJETO_INEXISTENTE",
            motivo=f"{ficha.nombre} no tiene ninguna poción en el inventario ni a la vista.",
            consumir_turno=False,
            sugerencia="Elige otra acción disponible; no pierdes el turno.",
        )
    return ResultadoValidacionAccion(ok=True, consumir_turno=True)


def validar_accion_en_escena(
    escena: EscenaActual | Escena,
    ficha: Ficha,
    intencion: str,
    *,
    catalogo_conjuros: Mapping[str, EntradaConjuro] | None = None,
) -> ResultadoValidacionAccion:
    """Valida una intención contra la escena autoritativa y los recursos de la ficha.

    Solo rechaza imposibilidades físicas o mecánicas verificables (acceso inexistente,
    acceso cerrado sin requisito, conjuro no conocido o sin huecos, consumible ausente).
    Nunca bloquea decisiones de rol, observación ni desvíos narrativos.
    """
    texto_norm = _normalizar(intencion)
    if not texto_norm:
        return ResultadoValidacionAccion(ok=True, consumir_turno=True)

    catalogo = catalogo_conjuros if catalogo_conjuros is not None else _catalogo_conjuros()
    res_conjuro = _validar_conjuro(texto_norm, ficha, catalogo)
    if res_conjuro is not None:
        return res_conjuro

    escena_envuelta = _envolver_escena(escena)
    res_acceso = _validar_acceso_escena(texto_norm, escena_envuelta, ficha)
    if res_acceso is not None:
        return res_acceso

    res_consumible = _validar_consumible(texto_norm, escena_envuelta.escena, ficha)
    if res_consumible is not None:
        return res_consumible

    return ResultadoValidacionAccion(ok=True, consumir_turno=True)


class RuntimeEscena:
    """Adaptador read-only del runtime de escena sobre ``GestorEstado``."""

    def __init__(self, gestor_estado: GestorEstado, campaña_id: str) -> None:
        self.gestor = gestor_estado
        self.campaña_id = campaña_id

    def guion_activo(self) -> GuionAventura | None:
        try:
            activas = [
                a
                for a in self.gestor.listar_aventuras(self.campaña_id)
                if a.estado is AventuraEstado.ACTIVA
            ]
            if len(activas) != 1:
                return None
            return self.gestor.cargar_guion(self.campaña_id, activas[0].id)
        except (ErrorEstado, ErrorGuion):
            return None

    def escena_actual(self) -> EscenaActual | None:
        guion = self.guion_activo()
        if guion is None:
            return None
        escena_id = ""
        try:
            escena_id = self.gestor.cargar_estado_partida(self.campaña_id).escena_actual
        except ErrorEstado:
            escena_id = ""

        escena_obj: Escena | None = None
        capitulo_id = ""
        if escena_id:
            for capitulo in guion.capitulos:
                for candidata in capitulo.escenas:
                    if candidata.id == escena_id:
                        escena_obj = candidata
                        capitulo_id = capitulo.id
                        break
                if escena_obj is not None:
                    break
        else:
            for capitulo in guion.capitulos:
                if capitulo.id == guion.capitulo_inicial_id and capitulo.escenas:
                    escena_obj = min(capitulo.escenas, key=lambda e: e.orden)
                    capitulo_id = capitulo.id
                    break

        if escena_obj is None:
            return None

        retornos: list[Acceso] = []
        for capitulo in guion.capitulos:
            for origen in capitulo.escenas:
                if origen.id == escena_obj.id:
                    continue
                for acceso in origen.accesos:
                    if acceso.bidireccional and acceso.destino_escena_id == escena_obj.id:
                        retornos.append(
                            acceso.model_copy(
                                update={
                                    "destino_escena_id": origen.id,
                                    "nombre": f"{acceso.nombre} (hacia {origen.titulo})",
                                }
                            )
                        )

        return EscenaActual(
            escena=escena_obj,
            capitulo_id=capitulo_id,
            aventura_id=guion.aventura_id,
            accesos_retorno=tuple(retornos),
        )

    def ficha_activa(self, personaje_id: str | None = None) -> Ficha | None:
        pid = personaje_id
        if not pid:
            try:
                pid = self.gestor.cargar_estado_partida(self.campaña_id).personaje_activo_id
            except ErrorEstado:
                pid = None
        if not pid:
            try:
                fichas = self.gestor.listar_fichas(self.campaña_id)
                if len(fichas) == 1:
                    pid = fichas[0]
            except ErrorEstado:
                pid = None
        if not pid:
            return None
        try:
            return self.gestor.cargar_ficha(self.campaña_id, pid)
        except (ErrorEstadoNoEncontrado, ErrorEstado):
            return None

    def validar_turno(
        self, intencion: str, *, personaje_id: str | None = None
    ) -> ResultadoValidacionAccion:
        escena = self.escena_actual()
        ficha = self.ficha_activa(personaje_id)
        if escena is None or ficha is None:
            return ResultadoValidacionAccion(ok=True, consumir_turno=True)
        return validar_accion_en_escena(escena, ficha, intencion)

    def proyectar_escena_jugador(self) -> str:
        guion = self.guion_activo()
        escena = self.escena_actual()
        if guion is None or escena is None:
            return ""
        try:
            contexto = proyectar(guion, escena_actual_id=escena.escena.id, audiencia="jugador")
        except ErrorDisclosure:
            return ""
        return ConstructorContextoGuion(self.gestor).construir_bloque_jugador(contexto)

    @staticmethod
    def formatear_rechazo(validacion: ResultadoValidacionAccion) -> str:
        partes = [f"Acción no válida (no pierdes el turno): {validacion.motivo}"]
        if validacion.sugerencia:
            partes.append(validacion.sugerencia)
        return " ".join(partes)
