"""Coherencia escena↔capítulo de `M` v3 (R2 W6, M1.1/M1.5/M1.6).

`I-M1`: para todo `M` **current** con `escena_actual != ""`,

    M.capitulo_id == capitulo_de(guion_autoritativo(campaña, aventura_activa), escena_actual)

Si no se puede resolver el guion o la aventura activa no es única ⇒ capítulo **no
verificable** ⇒ fail-closed. `ErrorCapituloIncoherente` es la ruta de admisión tipada;
R2 no tiene ownership de repair.
"""

from __future__ import annotations

from dm_agent.esquemas.aventura import AventuraEstado
from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.guion import GuionAventura
from dm_agent.esquemas.guion_validacion import ErrorGuion
from dm_agent.estado.gestor import ErrorEstado, GestorEstado


class ErrorCapituloIncoherente(Exception):
    """Divergencia escena↔capítulo o capítulo no verificable (M1.5): fail-closed."""

    def __init__(self, escena: str, declarado: str, derivado: str | None, motivo: str = "") -> None:
        self.escena = escena
        self.declarado = declarado
        self.derivado = derivado
        detalle = motivo or (
            f"escena {escena!r}: capitulo_id declarado {declarado!r} != derivado {derivado!r}"
        )
        super().__init__(detalle)


def guion_autoritativo(gestor: GestorEstado, campaña_id: str) -> tuple[GuionAventura | None, str]:
    """Guion de la única aventura activa, o `(None, motivo)` si no es resoluble.

    Fail-closed: sin aventura activa única, sin guion legible o con binding cruzado no
    hay autoridad de script.
    """
    try:
        activas = [
            a for a in gestor.listar_aventuras(campaña_id) if a.estado is AventuraEstado.ACTIVA
        ]
        if len(activas) != 1:
            return None, f"aventura activa no única ({len(activas)})"
        return gestor.cargar_guion(campaña_id, activas[0].id), ""
    except (ErrorEstado, ErrorGuion) as exc:
        return None, f"guion no resoluble: {exc}"


def capitulo_de(guion: GuionAventura, escena_id: str) -> str | None:
    """Capítulo que contiene `escena_id`, o `None` si no está en el guion."""
    for capitulo in guion.capitulos:
        for escena in capitulo.escenas:
            if escena.id == escena_id:
                return capitulo.id
    return None


def verificar_coherencia(
    m: EstadoPartida, guion: GuionAventura | None, *, motivo_guion: str = ""
) -> None:
    """Aplica `I-M1`/M1.6 sobre un `M` admitido. Lanza `ErrorCapituloIncoherente`.

    - `escena_actual == ""`: no-current legal; `capitulo_id` debe ser `""` (M1.6).
    - `escena_actual != ""`: exige guion resoluble y capítulo derivado exacto; un
      `capitulo_id == ""` (UNKNOWN) **no** es current (fail-closed).
    """
    if m.escena_actual == "":
        if m.capitulo_id != "":
            raise ErrorCapituloIncoherente(
                "", m.capitulo_id, "", "escena_actual vacía exige capitulo_id vacío (M1.6)"
            )
        return
    if guion is None:
        raise ErrorCapituloIncoherente(
            m.escena_actual, m.capitulo_id, None, f"capítulo no verificable: {motivo_guion}"
        )
    derivado = capitulo_de(guion, m.escena_actual)
    if derivado is None:
        raise ErrorCapituloIncoherente(
            m.escena_actual,
            m.capitulo_id,
            None,
            f"escena {m.escena_actual!r} no pertenece al guion autoritativo",
        )
    if m.capitulo_id == "":
        raise ErrorCapituloIncoherente(
            m.escena_actual, "", derivado, "capitulo_id UNKNOWN no es un M current (M1.6)"
        )
    if m.capitulo_id != derivado:
        raise ErrorCapituloIncoherente(m.escena_actual, m.capitulo_id, derivado)


def verificar_coherencia_campaña(gestor: GestorEstado, m: EstadoPartida) -> None:
    """Resuelve el guion autoritativo y verifica `I-M1` para `m` (fail-closed)."""
    if m.escena_actual == "":
        verificar_coherencia(m, None)
        return
    guion, motivo = guion_autoritativo(gestor, m.campaña_id)
    verificar_coherencia(m, guion, motivo_guion=motivo)
