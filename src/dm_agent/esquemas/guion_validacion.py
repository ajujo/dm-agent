"""Validación estructural del guion estructurado (R2 W1).

`validar_guion(guion) -> list[ErrorGuion]` es **puro**: sin sistema de ficheros, sin
mutación, determinista. Comprueba forma/estructura, no gameplay: existencia y unicidad de
IDs, referencias, alcance de capítulos, orden, conexiones y requisitos **estructuralmente**
imposibles. NO evalúa si un personaje cumple una condición, si una puerta está abierta ni
ninguna mecánica R4/R6.

Los errores tipados de carga (`ErrorGuionNoEncontrado`, `ErrorGuionInvalido`) viven aquí
junto a la base `ErrorGuion` para que el llamador tenga un único vocabulario de fallo del
guion; el loader (`estado/gestor.py`) los levanta y `validar_guion` los **devuelve** como
hallazgos.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Hashable, Iterable

from dm_agent.esquemas.guion import (
    Acceso,
    Escena,
    GuionAventura,
    Requisito,
    TipoRequisito,
)


#: Error base del guion. `validar_guion` devuelve instancias de esta clase como hallazgos;
#: las dos subclases de carga son las que levanta `GestorEstado`.
class ErrorGuion(Exception):
    """Error del guion estructurado. `ruta` localiza el dato culpable (vacío si es global)."""

    def __init__(self, mensaje: str, *, ruta: str = "") -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.ruta = ruta


class ErrorGuionNoEncontrado(ErrorGuion):
    """No existe la `Aventura` registrada o el `guion_estructurado.json`."""


class ErrorGuionInvalido(ErrorGuion):
    """El guion no es JSON/esquema válido o su binding de campaña/aventura no casa."""


def _duplicados(valores: Iterable[Hashable]) -> list[str]:
    """Valores que aparecen más de una vez, ordenados y sin repetir."""
    cuenta = Counter(valores)
    return sorted(str(valor) for valor, n in cuenta.items() if n > 1)


def _escenas(guion: GuionAventura) -> list[Escena]:
    """Todas las escenas del guion, en orden de capítulo y de escena."""
    return [escena for cap in guion.capitulos for escena in cap.escenas]


def _objetos(guion: GuionAventura) -> list[str]:
    return [objeto.id for escena in _escenas(guion) for objeto in escena.objetos]


def _ids(guion: GuionAventura) -> dict[str, set[str]]:
    return {
        "capitulo": {cap.id for cap in guion.capitulos},
        "escena": {escena.id for escena in _escenas(guion)},
        "npc": {npc.id for npc in guion.npcs},
        "encuentro": {enc.id for enc in guion.encuentros},
        "tesoro": {tes.id for tes in guion.tesoros},
        "objeto": set(_objetos(guion)),
        "hito": {hito.id for hito in guion.timeline},
        "final": {fin.id for fin in guion.finales},
    }


def _validar_requisito(
    requisito: Requisito, ids: dict[str, set[str]], flags: set[str], ruta: str
) -> list[ErrorGuion]:
    """Comprueba que un requisito es **estructuralmente** posible.

    No decide si el requisito se satisface en juego: eso es runtime (R4/R6). Solo exige que
    la referencia nombrada exista en el guion (o, para `CONDICION`, que el nombre no esté
    vacío, ya garantizado por el esquema).
    """
    errores: list[ErrorGuion] = []
    if requisito.tipo is TipoRequisito.OBJETO and requisito.ref not in ids["objeto"]:
        errores.append(
            ErrorGuion(
                f"`Requisito(OBJETO).ref={requisito.ref!r}` no existe como objeto de escena: "
                "requisito estructuralmente imposible",
                ruta=ruta,
            )
        )
    elif requisito.tipo is TipoRequisito.FLAG and requisito.ref not in flags:
        errores.append(
            ErrorGuion(
                f"`Requisito(FLAG).ref={requisito.ref!r}` no está en `flags_declaradas`",
                ruta=ruta,
            )
        )
    elif requisito.tipo is TipoRequisito.ESCENA_VISITADA and requisito.ref not in ids["escena"]:
        errores.append(
            ErrorGuion(
                f"`Requisito(ESCENA_VISITADA).ref={requisito.ref!r}` no existe como escena",
                ruta=ruta,
            )
        )
    return errores


def _adyacencia(guion: GuionAventura) -> dict[str, set[str]]:
    """Grafo de escenas: `accesos` (con reverso si `bidireccional`) ∪ destinos globales.

    El índice global `aliases_destino` es context-free, así que cualquier escena alcanza sus
    destinos: es el testigo de la alcanzabilidad legacy (fixture A) sin inventar aristas. Las
    fixtures de capacidad dejan el índice vacío y la alcanzabilidad se computa solo con
    `accesos`.
    """
    escenas = _escenas(guion)
    adyacencia: dict[str, set[str]] = {escena.id: set() for escena in escenas}
    for escena in escenas:
        for acceso in escena.accesos:
            destino = acceso.destino_escena_id
            if destino is None or destino not in adyacencia:
                continue
            adyacencia[escena.id].add(destino)
            if acceso.bidireccional:
                adyacencia[destino].add(escena.id)
    alias_destinos = set(guion.aliases_destino.values()) & set(adyacencia)
    if alias_destinos:
        for destinos in adyacencia.values():
            destinos |= alias_destinos
    return adyacencia


def _escena_inicial(guion: GuionAventura) -> str | None:
    for cap in guion.capitulos:
        if cap.id == guion.capitulo_inicial_id:
            if not cap.escenas:
                return None
            return min(cap.escenas, key=lambda escena: escena.orden).id
    return None


def _alcanzables(inicio: str, adyacencia: dict[str, set[str]]) -> set[str]:
    vistos = {inicio}
    pila = [inicio]
    while pila:
        actual = pila.pop()
        for vecino in sorted(adyacencia.get(actual, ())):
            if vecino not in vistos:
                vistos.add(vecino)
                pila.append(vecino)
    return vistos


def _validar_orden(guion: GuionAventura) -> list[ErrorGuion]:
    errores: list[ErrorGuion] = []
    ordenes_cap = [cap.orden for cap in guion.capitulos]
    if len(set(ordenes_cap)) != len(ordenes_cap):
        errores.append(ErrorGuion("`orden` de capítulos duplicado", ruta="capitulos"))
    elif ordenes_cap and sorted(ordenes_cap) != list(range(len(ordenes_cap))):
        errores.append(
            ErrorGuion(
                "`orden` de capítulos debe ser contiguo desde 0",
                ruta="capitulos",
            )
        )
    for cap in guion.capitulos:
        ordenes = [escena.orden for escena in cap.escenas]
        if len(set(ordenes)) != len(ordenes):
            errores.append(
                ErrorGuion("`orden` de escenas duplicado en el capítulo", ruta=f"capitulo:{cap.id}")
            )
        elif ordenes and sorted(ordenes) != list(range(len(ordenes))):
            errores.append(
                ErrorGuion(
                    "`orden` de escenas debe ser contiguo desde 0 dentro del capítulo",
                    ruta=f"capitulo:{cap.id}",
                )
            )
    ordenes_hito = [hito.orden for hito in guion.timeline]
    if len(set(ordenes_hito)) != len(ordenes_hito):
        errores.append(ErrorGuion("`orden` de hitos duplicado", ruta="timeline"))
    return errores


def _validar_duplicados(guion: GuionAventura) -> list[ErrorGuion]:
    errores: list[ErrorGuion] = []
    ids = _ids(guion)
    por_tipo = {
        "capitulo": ids["capitulo"],
        "escena": ids["escena"],
        "npc": ids["npc"],
        "encuentro": ids["encuentro"],
        "tesoro": ids["tesoro"],
        "objeto": ids["objeto"],
        "hito": ids["hito"],
        "final": ids["final"],
    }
    colecciones = {
        "capitulo": [cap.id for cap in guion.capitulos],
        "escena": [escena.id for escena in _escenas(guion)],
        "npc": [npc.id for npc in guion.npcs],
        "encuentro": [enc.id for enc in guion.encuentros],
        "tesoro": [tes.id for tes in guion.tesoros],
        "objeto": _objetos(guion),
        "hito": [hito.id for hito in guion.timeline],
        "final": [fin.id for fin in guion.finales],
    }
    for tipo, valores in colecciones.items():
        for valor in _duplicados(valores):
            if valor in por_tipo[tipo]:
                errores.append(ErrorGuion(f"id de {tipo} duplicado: {valor!r}", ruta=tipo))
    for cap in guion.capitulos:
        for escena in cap.escenas:
            for valor in _duplicados(acceso.id for acceso in escena.accesos):
                errores.append(
                    ErrorGuion(
                        f"id de acceso duplicado en la escena: {valor!r}",
                        ruta=f"escena:{escena.id}",
                    )
                )
    return errores


def _validar_referencias(guion: GuionAventura) -> list[ErrorGuion]:
    errores: list[ErrorGuion] = []
    ids = _ids(guion)
    flags = set(guion.flags_declaradas)
    if guion.capitulo_inicial_id not in ids["capitulo"]:
        errores.append(
            ErrorGuion(
                f"`capitulo_inicial_id={guion.capitulo_inicial_id!r}` no existe",
                ruta="capitulo_inicial_id",
            )
        )
    universo = set().union(*ids.values()) | flags
    for cap in guion.capitulos:
        for escena in cap.escenas:
            ruta = f"escena:{escena.id}"
            for npc_id in escena.npcs:
                if npc_id not in ids["npc"]:
                    errores.append(
                        ErrorGuion(
                            f"`Escena.npcs` referencia NPC inexistente: {npc_id!r}", ruta=ruta
                        )
                    )
            if escena.encuentro_id is not None and escena.encuentro_id not in ids["encuentro"]:
                errores.append(
                    ErrorGuion(
                        f"`Escena.encuentro_id` referencia encuentro inexistente: "
                        f"{escena.encuentro_id!r}",
                        ruta=ruta,
                    )
                )
            for tesoro_id in escena.tesoros:
                if tesoro_id not in ids["tesoro"]:
                    errores.append(
                        ErrorGuion(
                            f"`Escena.tesoros` referencia tesoro inexistente: {tesoro_id!r}",
                            ruta=ruta,
                        )
                    )
            for acceso in escena.accesos:
                errores.extend(_validar_acceso(acceso, ids, flags, ruta))
    for tesoro in guion.tesoros:
        for objeto_id in tesoro.objetos:
            if objeto_id not in ids["objeto"]:
                errores.append(
                    ErrorGuion(
                        f"`Tesoro.objetos` referencia objeto inexistente: {objeto_id!r}",
                        ruta=f"tesoro:{tesoro.id}",
                    )
                )
    for hito in guion.timeline:
        if hito.referencia_id is not None and hito.referencia_id not in universo:
            errores.append(
                ErrorGuion(
                    f"`Hito.referencia_id` referencia desconocida: {hito.referencia_id!r}",
                    ruta=f"hito:{hito.id}",
                )
            )
    for fin in guion.finales:
        if fin.condicion is not None:
            errores.extend(_validar_requisito(fin.condicion, ids, flags, ruta=f"final:{fin.id}"))
    return errores


def _validar_acceso(
    acceso: Acceso, ids: dict[str, set[str]], flags: set[str], ruta: str
) -> list[ErrorGuion]:
    errores: list[ErrorGuion] = []
    if acceso.destino_escena_id is not None and acceso.destino_escena_id not in ids["escena"]:
        errores.append(
            ErrorGuion(
                f"`Acceso.destino_escena_id` referencia escena inexistente: "
                f"{acceso.destino_escena_id!r}",
                ruta=f"{ruta}/acceso:{acceso.id}",
            )
        )
    if acceso.requisito is not None:
        errores.extend(
            _validar_requisito(acceso.requisito, ids, flags, ruta=f"{ruta}/acceso:{acceso.id}")
        )
    if acceso.cerradura is not None:
        errores.extend(
            _validar_requisito(
                acceso.cerradura.requisito, ids, flags, ruta=f"{ruta}/acceso:{acceso.id}"
            )
        )
    return errores


def _validar_alcance(guion: GuionAventura) -> list[ErrorGuion]:
    ids_escena = {escena.id for escena in _escenas(guion)}
    if not ids_escena:
        return [ErrorGuion("el guion no declara ninguna escena", ruta="capitulos")]
    inicio = _escena_inicial(guion)
    if inicio is None:
        return [
            ErrorGuion(
                "no hay escena inicial: `capitulo_inicial_id` no resuelve a un capítulo con "
                "escenas",
                ruta="capitulo_inicial_id",
            )
        ]
    alcanzables = _alcanzables(inicio, _adyacencia(guion))
    inalcanzables = sorted(ids_escena - alcanzables)
    if inalcanzables:
        return [
            ErrorGuion(
                f"escena(s) inalcanzable(s) desde la inicial: {inalcanzables}",
                ruta="conexiones",
            )
        ]
    return []


def validar_guion(guion: GuionAventura) -> list[ErrorGuion]:
    """Valida la estructura del guion. **Puro, determinista, sin mutación.**

    Devuelve la lista de hallazgos tipados (vacía == guion válido). No lanza por contenido
    inválido: el llamador decide si falla. No toca disco ni cambia `guion`.
    """
    errores: list[ErrorGuion] = []
    errores.extend(_validar_duplicados(guion))
    errores.extend(_validar_orden(guion))
    errores.extend(_validar_referencias(guion))
    errores.extend(_validar_alcance(guion))
    return errores
