"""Divulgación progresiva del guion: un único choke point de disclosure (R2 W4).

H1 FROZEN: la fuente canónica es `GuionAventura`. Este módulo es el **único** punto que
decide qué parte del guion puede cruzar hacia una superficie runtime (prompt del DM,
narración/datos del jugador). `proyectar` es una función **pura**: no escribe, no lee
ficheros y no muta el modelo.

Contrato (PLAN §4.5/§10, R2-A3):

* `ContextoDM` incluye capítulo/escena permitidos + `Visibilidad.DM` de la escena actual;
  excluye capítulos/escenas futuras y todo `Visibilidad.OCULTO`.
* `ContextoJugador` solo `Visibilidad.JUGADOR`.
* Entidades referenciadas (`Escena.npcs`, `Encuentro`, `Tesoro`) se proyectan **por
  entidad** (LOW-10), nunca el modelo crudo.

Invariante de referencias anidadas (W4-M01): una referencia interna (`Requisito.ref`,
`Encuentro.enemigos`, `Tesoro.objetos`, destino) solo se emite si su destino pertenece al
conjunto de entidades **proyectables** para la misma audiencia y ventana de divulgación.
No queda ningún id «colgante» hacia una entidad `OCULTO`/fuera de alcance. Si no se puede
probar que el destino es seguro, la referencia se omite (fail-safe).

El tipo que sale de aquí es `ContextoGuion` (**nuevo**, no `GuionAventura`): es lo único
que `ConstructorContextoGuion` acepta. El modelo completo nunca llega al prompt.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from dm_agent.esquemas.guion import (
    Acceso,
    Capitulo,
    Encuentro,
    Escena,
    GuionAventura,
    Iluminacion,
    NpcGuion,
    ObjetoEscena,
    Requisito,
    Tesoro,
    TipoRequisito,
    Visibilidad,
)

Audiencia = Literal["dm", "jugador"]


class ErrorDisclosure(ValueError):
    """Selección de contexto inválida o incoherente: **fail-closed**.

    Se lanza en vez de devolver el guion completo, el primer capítulo, la primera escena
    o todas las escenas. Un llamador que ignore este error no obtiene contexto, no una
    fuga.
    """


class RequisitoContexto(BaseModel):
    """Requisito proyectado (sin `mensaje_fallo`, que es runtime de tool).

    `ref` solo está presente si su destino es proyectable para la audiencia/ventana; si no,
    el `AccesoContexto` no lleva requisito (W4-M01).
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    tipo: str
    ref: str
    descripcion: str = ""


class AccesoContexto(BaseModel):
    """Acceso proyectado. Los campos internos solo se rellenan para audiencia DM.

    W4-M01: no hay campo `alias`. El alias es resolución de compatibilidad (W5) y una
    superficie de enrutamiento interno; no se expone en `ContextoDM`.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    nombre: str
    tipo: str
    visibilidad: Visibilidad
    #: DM-only: `id`, destino, requisito y cerradura son referencias internas.
    id: str | None = None
    destino_escena_id: str | None = None
    requisito: RequisitoContexto | None = None
    cerradura: RequisitoContexto | None = None


class ObjetoContexto(BaseModel):
    """Objeto de escena proyectado. `id` solo para DM."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    nombre: str
    tipo: str
    descripcion: str = ""
    visibilidad: Visibilidad
    id: str | None = None


class NpcContexto(BaseModel):
    """NPC de guion proyectado. `id` y `secreto` solo para DM."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    nombre: str
    rol: str = ""
    descripcion: str = ""
    visibilidad: Visibilidad
    id: str | None = None
    secreto: str | None = None


class EncuentroContexto(BaseModel):
    """Encuentro proyectado. `id` y `enemigos` solo para DM; `enemigos` filtrado."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    descripcion: str
    visibilidad: Visibilidad
    id: str | None = None
    enemigos: list[str] = Field(default_factory=list)


class TesoroContexto(BaseModel):
    """Tesoro proyectado. `id` y `objetos` solo para DM; `objetos` filtrado."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    nombre: str
    descripcion: str = ""
    visibilidad: Visibilidad
    id: str | None = None
    objetos: list[str] = Field(default_factory=list)


class EscenaContexto(BaseModel):
    """Escena permitida, proyectada para una audiencia."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    titulo: str
    orden: int
    descripcion: str
    visibilidad: Visibilidad
    es_actual: bool = False
    iluminacion: Iluminacion | None = None
    opciones_sugeridas: list[str] = Field(default_factory=list)
    riesgos: list[str] = Field(default_factory=list)
    efectos_de_entrada: dict[str, bool] = Field(default_factory=dict)
    accesos: list[AccesoContexto] = Field(default_factory=list)
    objetos: list[ObjetoContexto] = Field(default_factory=list)
    npcs: list[NpcContexto] = Field(default_factory=list)
    encuentros: list[EncuentroContexto] = Field(default_factory=list)
    tesoros: list[TesoroContexto] = Field(default_factory=list)


class ContextoGuion(BaseModel):
    """Proyección filtrada y acotada del guion para una audiencia.

    Es el **único** tipo que el constructor de contexto acepta. No es `GuionAventura` y no
    conserva el guion completo (minimización de contexto, §17).
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    audiencia: Audiencia
    capitulo_id: str
    capitulo_titulo: str
    capitulo_resumen: str
    escena_actual_id: str | None = None
    escenas: list[EscenaContexto] = Field(default_factory=list)


@dataclass(frozen=True)
class _CatalogoPermitido:
    """Conjunto de ids proyectables en una llamada a `proyectar` (W4-M01).

    Toda referencia anidada se emite solo si su destino está en el conjunto correspondiente;
    si no se puede probar, se omite.
    """

    escenas: frozenset[str]
    objetos: frozenset[str]
    npcs: frozenset[str]
    tesoros: frozenset[str]
    encuentros: frozenset[str]
    flags: frozenset[str]


# -- Selección de alcance ------------------------------------------------------


def _agrupar_escenas(guion: GuionAventura) -> dict[str, Capitulo]:
    indice: dict[str, Capitulo] = {}
    for capitulo in guion.capitulos:
        for escena in capitulo.escenas:
            indice[escena.id] = capitulo
    return indice


def _resolver_alcance(
    guion: GuionAventura, escena_actual_id: str
) -> tuple[Capitulo, Escena | None, int]:
    """Devuelve `(capitulo_permitido, escena_actual, max_orden)`.

    `max_orden` es el orden máximo permitido dentro del capítulo: el de la escena actual,
    o `+inf` (se usa un centinela grande) cuando no hay escena actual (capítulo inicial
    completo). **Fail-closed**: escena o capítulo inicial desconocidos ⇒ `ErrorDisclosure`.
    """
    if escena_actual_id:
        capitulo = _agrupar_escenas(guion).get(escena_actual_id)
        if capitulo is None:
            raise ErrorDisclosure(
                f"escena desconocida {escena_actual_id!r}: no pertenece a ningún capítulo del guion"
            )
        actual = next(e for e in capitulo.escenas if e.id == escena_actual_id)
        return capitulo, actual, actual.orden
    for capitulo in guion.capitulos:
        if capitulo.id == guion.capitulo_inicial_id:
            return capitulo, None, 1 << 30
    raise ErrorDisclosure(
        f"capítulo inicial desconocido {guion.capitulo_inicial_id!r}: no existe en el guion"
    )


# -- Filtros de visibilidad ----------------------------------------------------


def _visible(visibilidad: Visibilidad, audiencia: Audiencia) -> bool:
    """`OCULTO` nunca es visible (ni para el DM). `DM` solo para el DM."""
    if visibilidad is Visibilidad.OCULTO:
        return False
    if audiencia == "dm":
        return True
    return visibilidad is Visibilidad.JUGADOR


def _catalogo_permitido(
    guion: GuionAventura,
    escenas_permitidas: list[Escena],
    escenas_visibles: set[str],
    audiencia: Audiencia,
) -> _CatalogoPermitido:
    """Ids proyectables para la audiencia dentro de la ventana de divulgación (W4-M01).

    Un id solo entra si la entidad es visible **y** está referenciada por una escena
    permitida (o por un encuentro permitido, para sus enemigos). Así una referencia anidada
    nunca nombra una entidad `OCULTO` ni una definida fuera del alcance.
    """
    objetos = frozenset(
        objeto.id
        for escena in escenas_permitidas
        for objeto in escena.objetos
        if _visible(objeto.visibilidad, audiencia)
    )
    encuentros = frozenset(
        encuentro.id
        for encuentro in guion.encuentros
        if _visible(encuentro.visibilidad, audiencia)
        and any(encuentro.id == escena.encuentro_id for escena in escenas_permitidas)
    )
    refs_npc: set[str] = {ref for escena in escenas_permitidas for ref in escena.npcs}
    refs_npc.update(
        enemigo
        for encuentro in guion.encuentros
        if encuentro.id in encuentros
        for enemigo in encuentro.enemigos
    )
    npcs = frozenset(
        npc.id for npc in guion.npcs if _visible(npc.visibilidad, audiencia) and npc.id in refs_npc
    )
    tesoros = frozenset(
        tesoro.id
        for tesoro in guion.tesoros
        if _visible(tesoro.visibilidad, audiencia)
        and any(tesoro.id in escena.tesoros for escena in escenas_permitidas)
    )
    return _CatalogoPermitido(
        escenas=frozenset(escenas_visibles),
        objetos=objetos,
        npcs=npcs,
        tesoros=tesoros,
        encuentros=encuentros,
        flags=frozenset(guion.flags_declaradas),
    )


# -- Proyección por entidad (LOW-10) -------------------------------------------


def _proyectar_npc(npc: NpcGuion, audiencia: Audiencia) -> NpcContexto | None:
    if not _visible(npc.visibilidad, audiencia):
        return None
    es_dm = audiencia == "dm"
    return NpcContexto(
        nombre=npc.nombre,
        rol=npc.rol,
        descripcion=npc.descripcion,
        visibilidad=npc.visibilidad,
        id=npc.id if es_dm else None,
        secreto=(npc.secreto or None) if es_dm else None,
    )


def _proyectar_encuentro(
    encuentro: Encuentro, audiencia: Audiencia, catalogo: _CatalogoPermitido
) -> EncuentroContexto | None:
    if not _visible(encuentro.visibilidad, audiencia):
        return None
    es_dm = audiencia == "dm"
    # W4-M01: solo enemigos cuyo NPC es proyectable para esta audiencia/ventana.
    enemigos = [ref for ref in encuentro.enemigos if ref in catalogo.npcs] if es_dm else []
    return EncuentroContexto(
        descripcion=encuentro.descripcion,
        visibilidad=encuentro.visibilidad,
        id=encuentro.id if es_dm else None,
        enemigos=enemigos,
    )


def _proyectar_tesoro(
    tesoro: Tesoro, audiencia: Audiencia, catalogo: _CatalogoPermitido
) -> TesoroContexto | None:
    if not _visible(tesoro.visibilidad, audiencia):
        return None
    es_dm = audiencia == "dm"
    # W4-M01: solo objetos cuyo destino es proyectable para esta audiencia/ventana.
    objetos = [ref for ref in tesoro.objetos if ref in catalogo.objetos] if es_dm else []
    return TesoroContexto(
        nombre=tesoro.nombre,
        descripcion=tesoro.descripcion,
        visibilidad=tesoro.visibilidad,
        id=tesoro.id if es_dm else None,
        objetos=objetos,
    )


def _proyectar_requisito(
    requisito: Requisito, catalogo: _CatalogoPermitido
) -> RequisitoContexto | None:
    """Proyecta un requisito solo si su `ref` es demostrablemente seguro (W4-M01).

    `OBJETO` ⇒ objeto proyectable; `ESCENA_VISITADA` ⇒ escena en alcance; `FLAG` ⇒ flag
    declarada. `CONDICION` no referencia una entidad del guion: se conserva. Si no se puede
    probar la seguridad, se omite el requisito entero (no se deja un id colgante).
    """
    if requisito.tipo is TipoRequisito.OBJETO and requisito.ref not in catalogo.objetos:
        return None
    if requisito.tipo is TipoRequisito.ESCENA_VISITADA and requisito.ref not in catalogo.escenas:
        return None
    if requisito.tipo is TipoRequisito.FLAG and requisito.ref not in catalogo.flags:
        return None
    return RequisitoContexto(
        tipo=str(requisito.tipo.value),
        ref=requisito.ref,
        descripcion=requisito.descripcion,
    )


def _proyectar_acceso(
    acceso: Acceso, audiencia: Audiencia, catalogo: _CatalogoPermitido
) -> AccesoContexto | None:
    if not _visible(acceso.visibilidad, audiencia):
        return None
    es_dm = audiencia == "dm"
    # Un destino fuera del alcance permitido (escena futura/oculta) no se nombra.
    destino = acceso.destino_escena_id if acceso.destino_escena_id in catalogo.escenas else None
    if not es_dm:
        return AccesoContexto(
            nombre=acceso.nombre,
            tipo=str(acceso.tipo.value),
            visibilidad=acceso.visibilidad,
        )
    return AccesoContexto(
        nombre=acceso.nombre,
        tipo=str(acceso.tipo.value),
        visibilidad=acceso.visibilidad,
        id=acceso.id,
        destino_escena_id=destino,
        requisito=(
            _proyectar_requisito(acceso.requisito, catalogo)
            if acceso.requisito is not None
            else None
        ),
        cerradura=(
            _proyectar_requisito(acceso.cerradura.requisito, catalogo)
            if acceso.cerradura is not None
            else None
        ),
    )


def _proyectar_objeto(objeto: ObjetoEscena, audiencia: Audiencia) -> ObjetoContexto | None:
    if not _visible(objeto.visibilidad, audiencia):
        return None
    es_dm = audiencia == "dm"
    return ObjetoContexto(
        nombre=objeto.nombre,
        tipo=objeto.tipo,
        descripcion=objeto.descripcion,
        visibilidad=objeto.visibilidad,
        id=objeto.id if es_dm else None,
    )


def _proyectar_escena(
    escena: Escena,
    guion: GuionAventura,
    audiencia: Audiencia,
    *,
    es_actual: bool,
    catalogo: _CatalogoPermitido,
) -> EscenaContexto | None:
    if not _visible(escena.visibilidad, audiencia):
        return None

    accesos = [
        a
        for a in (_proyectar_acceso(acceso, audiencia, catalogo) for acceso in escena.accesos)
        if a is not None
    ]
    objetos = [
        o
        for o in (_proyectar_objeto(objeto, audiencia) for objeto in escena.objetos)
        if o is not None
    ]

    npcs: list[NpcContexto] = []
    encuentros: list[EncuentroContexto] = []
    tesoros: list[TesoroContexto] = []
    # LOW-10: entidades de la **escena actual**. Para escenas no actuales del capítulo se
    # omiten las referencias (evita nombrar entidades fuera de la escena permitida).
    if es_actual:
        por_id_npc = {n.id: n for n in guion.npcs}
        for ref in escena.npcs:
            npc = por_id_npc.get(ref)
            if npc is not None:
                proyectado = _proyectar_npc(npc, audiencia)
                if proyectado is not None:
                    npcs.append(proyectado)
        if escena.encuentro_id is not None:
            for encuentro in guion.encuentros:
                if encuentro.id == escena.encuentro_id:
                    proyectado_e = _proyectar_encuentro(encuentro, audiencia, catalogo)
                    if proyectado_e is not None:
                        encuentros.append(proyectado_e)
        por_id_tesoro = {t.id: t for t in guion.tesoros}
        for ref in escena.tesoros:
            tesoro = por_id_tesoro.get(ref)
            if tesoro is not None:
                proyectado_t = _proyectar_tesoro(tesoro, audiencia, catalogo)
                if proyectado_t is not None:
                    tesoros.append(proyectado_t)

    iluminacion = escena.iluminacion if _visible_iluminacion(escena, audiencia) else None
    return EscenaContexto(
        id=escena.id,
        titulo=escena.titulo,
        orden=escena.orden,
        descripcion=escena.descripcion,
        visibilidad=escena.visibilidad,
        es_actual=es_actual,
        iluminacion=iluminacion,
        opciones_sugeridas=list(escena.opciones_sugeridas),
        riesgos=list(escena.riesgos),
        efectos_de_entrada=escena.efectos_de_entrada.a_dict(),
        accesos=accesos,
        objetos=objetos,
        npcs=npcs,
        encuentros=encuentros,
        tesoros=tesoros,
    )


def _visible_iluminacion(escena: Escena, audiencia: Audiencia) -> bool:
    """La iluminación autorada no tiene visibilidad propia: sigue a la de la escena."""
    return _visible(escena.visibilidad, audiencia)


# -- Choke point ---------------------------------------------------------------


def proyectar(
    guion: GuionAventura,
    *,
    escena_actual_id: str,
    audiencia: Audiencia,
) -> ContextoGuion:
    """Proyecta el guion permitido para `escena_actual_id` y `audiencia`.

    Función pura y determinista. Fail-closed: escena/capítulo desconocidos ⇒
    `ErrorDisclosure`, nunca el guion completo. El resultado es `ContextoGuion`, no
    `GuionAventura`.
    """
    if audiencia not in ("dm", "jugador"):
        raise ErrorDisclosure(f"audiencia desconocida {audiencia!r}: solo 'dm' o 'jugador'")

    capitulo, actual, max_orden = _resolver_alcance(guion, escena_actual_id)

    escenas_permitidas = [e for e in capitulo.escenas if e.orden <= max_orden]
    escenas_visibles = {e.id for e in escenas_permitidas}
    catalogo = _catalogo_permitido(guion, escenas_permitidas, escenas_visibles, audiencia)

    escenas: list[EscenaContexto] = []
    for escena in escenas_permitidas:
        proyectada = _proyectar_escena(
            escena,
            guion,
            audiencia,
            es_actual=actual is not None and escena.id == actual.id,
            catalogo=catalogo,
        )
        if proyectada is not None:
            escenas.append(proyectada)

    return ContextoGuion(
        audiencia=audiencia,
        capitulo_id=capitulo.id,
        capitulo_titulo=capitulo.titulo,
        capitulo_resumen=capitulo.resumen,
        escena_actual_id=actual.id if actual is not None else None,
        escenas=escenas,
    )
