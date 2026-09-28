"""Binding de campaña (NK11.6) — validación **read-only**, previa a todo efecto.

Toda operación dentro de una unidad escribe **únicamente** en su `U.campaña_id`. La
autoridad del `campaña_id` es el contexto transaccional (`ctx.tx`, == `U.campaña_id`)
dentro de una unidad y el runtime resuelto por R1-04 fuera de ella. Si el llamador
aporta un `campaña_id` que **difiere** de la autoridad, el resultado es
`RECHAZO_IDENTIDAD` **antes de cualquier efecto**: cero escrituras, cero llamadas al
modelo (NK11.6 / I-CAMP).

**Fail-closed cuando la autoridad es obligatoria.** Un claim de identidad
(`campaña_id`/`sesion_id`/`aventura_id`) o una tool `INTERNAL` exigen autoridad de
campaña; si el `ctx` no la aporta, se **rechaza** — el payload nunca «completa» una
autoridad ausente ni se convierte en autoridad. Sin ningún claim y sin exigencia, la
ausencia de autoridad no afirma mismatch (call-sites legacy).

**IDs y containment.** `sesion_id`/`aventura_id` se validan como **nombre simple
canónico** reutilizando el validador del dueño de la ruta y, además, la ruta resuelta
debe quedar **contenida** en su base resuelta: un `../` no se normaliza a una ruta
aceptable ni un symlink cruza de campaña.

Este módulo **no** muta nada: sólo lee (sesión de apertura, meta de aventura) y compara.
La inyección/retirada de `campaña_id` por familia se expone como funciones **puras**.
El call-site productivo (W9) es quien decide cuándo retirar/inyectar; aquí se fija la
regla y se prueba aislada.

Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK11.6,
NK1.5-ter regla 2/3, I-CAMP) y PLAN §W8b.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dm_agent.estado.gestor import ErrorEstadoInvalido, GestorEstado, _nombre_simple_segmento
from dm_agent.persistencia.sesion import ErrorSesionInvalida, Sesion

#: Motivo normativo del rechazo de identidad (NK11.6). El texto se prefija con esta
#: etiqueta para que el borde de errores lo distinga sin inspeccionar detalles.
MOTIVO_RECHAZO_IDENTIDAD = "RECHAZO_IDENTIDAD"

#: Claves de identidad que un payload puede aportar como **claim** (nunca autoridad).
CAMPOS_IDENTIDAD: tuple[str, ...] = ("campaña_id", "sesion_id", "aventura_id")


@dataclass(frozen=True, slots=True)
class ResultadoBinding:
    """Veredicto del binding: `ok` o rechazo con motivo.

    `motivo` es un texto **sin secretos**: nombra la familia (`campaña`/`sesión`/
    `aventura`) y los dos ids comparados, nunca rutas absolutas ni contenidos.
    """

    ok: bool
    motivo: str = ""

    def mensaje(self) -> str:
        """Representación legible para `ResultadoHerramienta.errores`."""
        return self.motivo if not self.ok else "binding válido"


def _ok() -> ResultadoBinding:
    return ResultadoBinding(ok=True)


def _rechazo(detalle: str) -> ResultadoBinding:
    return ResultadoBinding(ok=False, motivo=f"{MOTIVO_RECHAZO_IDENTIDAD}: {detalle}")


def _es_nombre_simple(campo: str, valor: str) -> bool:
    """Valida un id con el criterio del dueño de la ruta (sin duplicar la regla)."""
    try:
        _nombre_simple_segmento(campo, valor)
    except ErrorEstadoInvalido:
        return False
    return True


def _es_id_canonico(campo: str, valor: object) -> bool:
    """ID canónico W8b: no vacío, sin separadores `/` ni `\\`, y nombre simple.

    Endurece **sólo** el binding (no toca `_nombre_simple_segmento`, cuya semántica es
    global): en POSIX `a\\b` es un nombre de fichero literal para `Path.parts`, pero un
    id de dominio con separador alternativo no es canónico. `""` tampoco lo es: no se
    usa como sentinel implícito de «sin aventura/sesión».
    """
    if not isinstance(valor, str) or not valor:
        return False
    if "/" in valor or "\\" in valor:
        return False
    return _es_nombre_simple(campo, valor)


def _contenida_en(ruta: Path, base: Path) -> bool:
    """True si `ruta` (ya resuelta) permanece bajo `base` (ya resuelta)."""
    try:
        ruta.relative_to(base)
    except ValueError:
        return False
    return True


def campaña_autoridad(ctx: Any, autoridad_registro: str | None = None) -> str | None:
    """Autoridad de campaña del borde de despacho (NK11.6), o `None` si no se afirma.

    Precedencia: `ctx.tx.campaña_id` (dentro de unidad) > atributos de runtime
    (`ctx.campaña_id`/`ctx.campana_id`, fuera de unidad, R1-04) > `autoridad_registro`
    (runtime resuelto que el borde fijó en el registro desde código de confianza).
    `autoridad_registro` **nunca** procede del payload. Un `ctx` sin autoridad y sin
    fallback de registro **no** autoriza: cuando el binding es obligatorio se rechaza.
    """
    if ctx is not None:
        tx = getattr(ctx, "tx", None)
        if tx is not None:
            valor = getattr(tx, "campaña_id", None)
            if isinstance(valor, str) and valor:
                return valor
        for atributo in ("campaña_id", "campana_id"):
            valor = getattr(ctx, atributo, None)
            if isinstance(valor, str) and valor:
                return valor
    if isinstance(autoridad_registro, str) and autoridad_registro:
        return autoridad_registro
    return None


def validar_campaña_solicitada(
    campaña_solicitada: Any, campaña_autoridad: str | None
) -> ResultadoBinding:
    """`campaña_id` del llamador == autoridad, o rechazo pre-efecto (NK11.6).

    Si no hay autoridad o no se aportó `campaña_id`, no se afirma mismatch en esta
    función; la obligación de autoridad la decide `validar_binding_de_despacho`. Un
    `campaña_id` que no es cadena también rechaza (fail-closed).
    """
    if campaña_solicitada is None or campaña_autoridad is None:
        return _ok()
    if not isinstance(campaña_solicitada, str) or campaña_solicitada != campaña_autoridad:
        return _rechazo(
            f"campaña del llamador {campaña_solicitada!r} != autoridad {campaña_autoridad!r}"
        )
    return _ok()


def sesion_ligada_a(campaña_id: str, sesion_id: str, dir_sesiones: Path) -> ResultadoBinding:
    """Pertenencia de una sesión a una campaña por la **relación durable** (NK1.5-ter).

    Resuelve `sesiones/<sid>.jsonl` (ruta GLOBAL, sin anidar en la campaña) y compara
    `Sesion.campaña_de_apertura()` con `campaña_id`. El id debe ser un **nombre simple
    canónico** (no vacío, sin `/` ni `\\`) y la ruta resuelta debe quedar contenida en
    `dir_sesiones`: un traversal o un symlink que escape ⇒ `RECHAZO_IDENTIDAD`. Una
    sesión de otra campaña, sin vínculo (`None`) o inválida ⇒ `RECHAZO_IDENTIDAD`.
    **Read-only**: no crea ni escribe.
    """
    if not _es_id_canonico("sesion_id", sesion_id):
        return _rechazo(
            f"sesion_id {sesion_id!r} no es un nombre simple canónico "
            f"para la campaña {campaña_id!r}"
        )
    base = Path(dir_sesiones).resolve()
    ruta = (base / f"{sesion_id}.jsonl").resolve()
    if not _contenida_en(ruta, base):
        return _rechazo(
            f"sesión {sesion_id!r} resuelve fuera de su directorio (containment) "
            f"para la campaña {campaña_id!r}"
        )
    if not ruta.is_file():
        return _rechazo(f"sesión {sesion_id!r} no encontrada para la campaña {campaña_id!r}")
    try:
        apertura = Sesion(ruta).campaña_de_apertura()
    except ErrorSesionInvalida as exc:
        return _rechazo(f"sesión {sesion_id!r} inválida: {exc}")
    if apertura != campaña_id:
        return _rechazo(
            f"sesión {sesion_id!r} pertenece a la campaña {apertura!r}, no a {campaña_id!r}"
        )
    return _ok()


def aventura_ligada_a(campaña_id: str, aventura_id: str, raiz_storage: Path) -> ResultadoBinding:
    """Pertenencia de una aventura a una campaña por la ruta canónica (NK11.6).

    El id debe ser un **nombre simple canónico** (no vacío, sin `/` ni `\\`) y la ruta
    resuelta de la meta debe quedar contenida en `campañas/<campaña_id>/aventuras/`: un
    `../`, un separador alternativo o un symlink que escape ⇒ `RECHAZO_IDENTIDAD`.
    **Read-only**: no crea la aventura, no la registra, no escribe.
    """
    if not _es_id_canonico("aventura_id", aventura_id):
        return _rechazo(
            f"aventura_id {aventura_id!r} no es un nombre simple canónico "
            f"para la campaña {campaña_id!r}"
        )
    gestor = GestorEstado(Path(raiz_storage))
    ruta = gestor.ruta_meta_aventura(campaña_id, aventura_id)
    base = ruta.parent.parent.resolve()  # campañas/<c>/aventuras
    resuelta = ruta.resolve()
    if not _contenida_en(resuelta, base):
        return _rechazo(
            f"aventura {aventura_id!r} resuelve fuera de la campaña {campaña_id!r} (containment)"
        )
    if not resuelta.is_file():
        return _rechazo(
            f"aventura {aventura_id!r} no pertenece a la campaña {campaña_id!r} "
            "(no existe su meta.json)"
        )
    return _ok()


def validar_binding_de_despacho(
    args: dict[str, Any],
    ctx: Any,
    *,
    requiere_autoridad: bool = False,
    autoridad_registro: str | None = None,
) -> ResultadoBinding:
    """Binding de campaña/sesión/aventura del borde de despacho (NK11.6), read-only.

    La autoridad sale de `ctx` (`campaña_autoridad`) o del runtime fijado en el registro
    (`autoridad_registro`). **Fail-closed**: si el binding es obligatorio
    (`requiere_autoridad`, p. ej. una tool `INTERNAL`) o el payload aporta algún claim de
    identidad y no hay autoridad, se rechaza; el claim nunca la sustituye. Con autoridad,
    se compara el claim de campaña y se verifica la pertenencia de sesión/aventura
    (exigiendo el directorio/base para resolverlas: su ausencia es fail-closed).
    """
    tiene_claim = any(campo in args for campo in CAMPOS_IDENTIDAD)
    autoridad = campaña_autoridad(ctx, autoridad_registro)
    if autoridad is None:
        if requiere_autoridad or tiene_claim:
            return _rechazo(
                "falta autoridad de campaña resuelta (ctx sin campaña): fail-closed (NK11.6/I-CAMP)"
            )
        return _ok()
    resultado = validar_campaña_solicitada(args.get("campaña_id"), autoridad)
    if not resultado.ok:
        return resultado
    sesion_id = args.get("sesion_id")
    if sesion_id is not None:
        dir_sesiones = getattr(ctx, "dir_sesiones", None)
        if dir_sesiones is None:
            return _rechazo(
                f"falta dir_sesiones para verificar la sesión {sesion_id!r} de {autoridad!r}"
            )
        resultado = sesion_ligada_a(autoridad, sesion_id, Path(dir_sesiones))
        if not resultado.ok:
            return resultado
    aventura_id = args.get("aventura_id")
    if aventura_id is not None:
        raiz_storage = getattr(ctx, "raiz_storage", None)
        if raiz_storage is None:
            return _rechazo(
                f"falta raiz_storage para verificar la aventura {aventura_id!r} de {autoridad!r}"
            )
        resultado = aventura_ligada_a(autoridad, aventura_id, Path(raiz_storage))
        if not resultado.ok:
            return resultado
    return _ok()


def retirar_campaña_id(args: dict[str, Any]) -> dict[str, Any]:
    """Copia de `args` **sin** `campaña_id` (retirada para las tools mutantes del LLM).

    Pura: no muta `args`. El `campaña_id` efectivo se inyecta desde la autoridad
    (`inyectar_campaña_id`), nunca desde el llamador (NK11.6).
    """
    copia = dict(args)
    copia.pop("campaña_id", None)
    return copia


def inyectar_campaña_id(args: dict[str, Any], campaña_id: str) -> dict[str, Any]:
    """Copia de `args` con `campaña_id` = autoridad. Pura: no muta `args`."""
    copia = dict(args)
    copia["campaña_id"] = campaña_id
    return copia


__all__ = [
    "CAMPOS_IDENTIDAD",
    "MOTIVO_RECHAZO_IDENTIDAD",
    "ResultadoBinding",
    "aventura_ligada_a",
    "campaña_autoridad",
    "inyectar_campaña_id",
    "retirar_campaña_id",
    "sesion_ligada_a",
    "validar_binding_de_despacho",
    "validar_campaña_solicitada",
]
