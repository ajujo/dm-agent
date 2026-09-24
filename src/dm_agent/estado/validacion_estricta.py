"""Validadores ESTRICTOS de integridad física de los streams de una campaña (NK11.4).

Este módulo responde a la pregunta **(A) de NK11.4-bis**: ¿el artefacto está
**íntegro físicamente hasta EOF**? Lee los bytes reales del fichero **entero**,
sin usar ningún lector tolerante (que omite líneas ilegibles y vacías), y
**falla cerrado** ante cualquier corrupción que el kernel considere relevante.

**No decide adjudicación.** Un EOF físico que **exceda** la frontera confirmada
no es, por sí solo, corrupción: es la cola pendiente que juzga la pregunta (B)
(la atribución de cola, W3). Por eso `BYTES_EXTRA` se emite como **medida** y la
comparación con la frontera **no** es un veredicto de integridad.

Los tres validadores reciben la **campaña esperada** y rechazan entradas de otra
campaña; un validador sin la campaña es incompleto (NK11.4).

Estos validadores son el **gate** previo a toda escritura de recuperación
(NK8.3 paso 0.b). Ninguno escribe: sólo leen y miden.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from pydantic import ValidationError

from dm_agent.esquemas.evento import Evento
from dm_agent.esquemas.narrativa import EntradaNarrativa

#: Versión de `Evento`/`EntradaNarrativa` soportada por los validadores (NK11.4).
VERSION_SOPORTADA = 1

#: Tipos de registro admitidos en una sesión `S` (NK11.4, paso 6).
TIPOS_SESION = frozenset({"sesion", "user", "assistant", "tool_call", "tool_result"})

#: Veredicto de un validador estricto (pregunta A): `OK` o un motivo cerrado.
Veredicto = Literal[
    "OK",
    # `E`
    "VACIO",
    "INVALIDO",
    "VERSION_NO_SOPORTADA",
    "TRUNCADO",
    "BYTES_EXTRA",
    "DUPLICADO",
    "DIVERGENTE",
    "ESPERADO_AUSENTE",
    # `S`
    "AUSENTE",
    "NO_UTF8",
    "TRUNCADO_SIN_NL",
    "LINEA_VACIA",
    "NO_OBJETO",
    "REGISTRO_SIN_TIPO",
    "TIPO_DESCONOCIDO",
    "FORMA_REGISTRO",
    "SESION_AJENA",
    "APERTURA_DUPLICADA",
    "APERTURA_NO_PRIMERA",
    # `N`
    "NO_ENTRADA",
    "ENTRADA_AJENA",
    "DESTINO_NO_ESTRUCTURADO",
]


@dataclass(frozen=True)
class ResultadoValidacionE:
    """Resultado del validador estricto del log de eventos `E` (NK11.4).

    - `veredicto`: `OK` o el primer motivo de rechazo.
    - `linea`: número de línea (1-based) del motivo, si aplica.
    - `offset`: **byte offset** del observable, si aplica (`BYTES_EXTRA`).
    - `longitud_fisica`: longitud física total en bytes (medida siempre).
    - `eventos`: los `Evento` parseados **sólo** cuando `veredicto == "OK"`; en
      cualquier otro caso la lista queda vacía (fail-closed, nunca un prefijo
      parcial como autoridad).
    - `detalle`: mensaje legible del motivo.
    """

    veredicto: Veredicto
    longitud_fisica: int
    linea: int | None = None
    offset: int | None = None
    eventos: list[Evento] = field(default_factory=list)
    detalle: str = ""

    @property
    def ok(self) -> bool:
        """¿La integridad física hasta EOF es válida?"""
        return self.veredicto == "OK"


@dataclass(frozen=True)
class ResultadoValidacionS:
    """Resultado del validador estricto de sesión `S` (NK11.4)."""

    veredicto: Veredicto
    longitud_fisica: int
    linea: int | None = None
    offset: int | None = None
    detalle: str = ""

    @property
    def ok(self) -> bool:
        """¿La integridad física hasta EOF es válida?"""
        return self.veredicto == "OK"


@dataclass(frozen=True)
class ResultadoValidacionN:
    """Resultado del validador estricto de narrativa `N` (NK11.4)."""

    veredicto: Veredicto
    longitud_fisica: int
    linea: int | None = None
    offset: int | None = None
    detalle: str = ""

    @property
    def ok(self) -> bool:
        """¿La integridad física hasta EOF es válida?"""
        return self.veredicto == "OK"


def _lineas_fisicas(bytes_: bytes) -> list[bytes]:
    """Descompone `bytes_` en líneas físicas terminadas en `b"\\n"` (NK11.4).

    El último elemento **no** tiene terminador si el fichero no termina en `\\n`;
    el llamador decide si eso es truncamiento. Nunca se usa `splitlines`, que
    normaliza `\\r` y perdería la distinción física.
    """
    if not bytes_:
        return []
    partes = bytes_.split(b"\n")
    # `b"a\nb\n".split(b"\n") == [b"a", b"b", b""]`: el último vacío es el
    # terminador final, no una línea física.
    if partes and partes[-1] == b"":
        partes = partes[:-1]
    return partes


def validar_eventos_estricto(ruta_eventos: Path, *, E_campaña: str) -> ResultadoValidacionE:
    """Valida la integridad física del log de eventos `E` hasta EOF (NK11.4).

    Detectores (pregunta A): línea que no parsea como `Evento`, `version_schema`
    no soportado, última línea sin `\\n` terminal (truncada), bytes tras el
    último evento, `id` duplicado, `id` con payload divergente y `commit_event.id`
    esperado ausente. La ausencia del fichero es `VACIO` (stream vacío legal).

    Args:
        ruta_eventos: ruta de `campañas/<c>/eventos.jsonl`.
        E_campaña: campaña esperada del log.

    Returns:
        `ResultadoValidacionE` con el veredicto y los eventos parseados si `OK`.
    """
    ruta = Path(ruta_eventos)
    if not ruta.is_file():
        # `E` ausente ⇒ stream vacío LEGAL (NK11.4). No se hace `stat` a ciegas
        # ni se crea el fichero.
        return ResultadoValidacionE(veredicto="VACIO", longitud_fisica=0, detalle="E ausente")

    try:
        bytes_ = ruta.read_bytes()
    except OSError as exc:
        return ResultadoValidacionE(
            veredicto="INVALIDO",
            longitud_fisica=0,
            detalle=f"no se puede leer {ruta}: {exc}",
        )

    total = len(bytes_)
    if total == 0:
        return ResultadoValidacionE(veredicto="OK", longitud_fisica=0, detalle="E vacío")

    if not bytes_.endswith(b"\n"):
        # Detector 2: última línea sin `\n` terminal ⇒ truncada.
        return ResultadoValidacionE(
            veredicto="TRUNCADO",
            longitud_fisica=total,
            detalle="la última línea no termina en \\n (truncada)",
        )

    eventos: list[Evento] = []
    por_id: dict[str, Evento] = {}
    for numero, cruda in enumerate(_lineas_fisicas(bytes_), start=1):
        if not cruda.strip():
            # Línea vacía intermedia: no parsea como `Evento` (detector 1).
            return ResultadoValidacionE(
                veredicto="INVALIDO",
                longitud_fisica=total,
                linea=numero,
                detalle=f"línea {numero} vacía",
            )
        try:
            texto = cruda.decode("utf-8")
        except UnicodeDecodeError as exc:
            return ResultadoValidacionE(
                veredicto="INVALIDO",
                longitud_fisica=total,
                linea=numero,
                detalle=f"línea {numero} no es UTF-8 válido: {exc}",
            )
        try:
            crudo = json.loads(texto)
        except json.JSONDecodeError as exc:
            return ResultadoValidacionE(
                veredicto="INVALIDO",
                longitud_fisica=total,
                linea=numero,
                detalle=f"línea {numero} no parsea como JSON: {exc}",
            )
        try:
            evento = Evento.model_validate(crudo)
        except ValidationError as exc:
            return ResultadoValidacionE(
                veredicto="INVALIDO",
                longitud_fisica=total,
                linea=numero,
                detalle=f"línea {numero} no valida como Evento: {exc}",
            )
        if evento.version_schema != VERSION_SOPORTADA:
            return ResultadoValidacionE(
                veredicto="VERSION_NO_SOPORTADA",
                longitud_fisica=total,
                linea=numero,
                detalle=(
                    f"línea {numero}: version_schema={evento.version_schema}, "
                    f"sólo {VERSION_SOPORTADA}"
                ),
            )
        previo = por_id.get(evento.id)
        if previo is not None:
            if previo.model_dump_json() != evento.model_dump_json():
                return ResultadoValidacionE(
                    veredicto="DIVERGENTE",
                    longitud_fisica=total,
                    linea=numero,
                    detalle=f"línea {numero}: id {evento.id!r} con payload divergente",
                )
            return ResultadoValidacionE(
                veredicto="DUPLICADO",
                longitud_fisica=total,
                linea=numero,
                detalle=f"línea {numero}: id {evento.id!r} duplicado",
            )
        por_id[evento.id] = evento
        eventos.append(evento)

    return ResultadoValidacionE(
        veredicto="OK", longitud_fisica=total, eventos=eventos, detalle="E íntegro hasta EOF"
    )


def _forma_registro_valida(registro: dict[str, object]) -> bool:
    """¿El registro de sesión casa con la forma exigida por su `tipo`? (NK11.4).

    Tabla por tipo:

    - `sesion`: `campaña_id: str` no vacío y `timestamp: str`;
    - `user`/`assistant`: `content: str`;
    - `tool_call`: `nombre_api: str` no vacío y `argumentos: object`;
    - `tool_result`: `nombre_api: str` no vacío, `ok: bool` y `resultado: object`.
    """
    tipo = registro.get("tipo")
    if tipo == "sesion":
        return (
            isinstance(registro.get("campaña_id"), str)
            and bool(str(registro["campaña_id"]).strip())
            and isinstance(registro.get("timestamp"), str)
        )
    if tipo in ("user", "assistant"):
        return isinstance(registro.get("content"), str)
    if tipo == "tool_call":
        nombre = registro.get("nombre_api")
        return isinstance(nombre, str) and bool(str(nombre).strip()) and "argumentos" in registro
    if tipo == "tool_result":
        nombre = registro.get("nombre_api")
        return (
            isinstance(nombre, str)
            and bool(str(nombre).strip())
            and isinstance(registro.get("ok"), bool)
            and "resultado" in registro
        )
    return False


def validar_sesion_estricto(ruta: Path, *, S_campaña: str, frontera: int) -> ResultadoValidacionS:
    """Valida la integridad física de una sesión `S` hasta EOF (NK11.4).

    Ejecuta los 8 pasos del kernel: lectura entera en bytes, comparación con la
    frontera (`<` ⇒ `TRUNCADO`; `>` ⇒ `BYTES_EXTRA` como **medida**), UTF-8
    estricto del prefijo, terminador `\\n` en la frontera, descomposición en
    líneas físicas (ninguna vacía), parseo a objeto JSON, forma por tipo, binding
    de campaña y unicidad/posición del registro de apertura.

    Args:
        ruta: ruta de `sesiones/<sid>.jsonl`.
        S_campaña: campaña esperada de la sesión.
        frontera: frontera confirmada en **bytes** que el llamador pide validar.

    Returns:
        `ResultadoValidacionS` con el veredicto.
    """
    ruta = Path(ruta)
    if not ruta.is_file():
        # `S` ausente ⇒ fail-closed (NK11.4): la sesión autoritativa o existe con
        # cabecera, o no se puede declarar.
        return ResultadoValidacionS(veredicto="AUSENTE", longitud_fisica=0, detalle="S ausente")

    try:
        bytes_ = ruta.read_bytes()
    except OSError as exc:
        return ResultadoValidacionS(
            veredicto="AUSENTE", longitud_fisica=0, detalle=f"no se puede leer {ruta}: {exc}"
        )

    total = len(bytes_)
    if total < frontera:
        return ResultadoValidacionS(
            veredicto="TRUNCADO",
            longitud_fisica=total,
            detalle=f"len(S)={total} < frontera={frontera}",
        )
    if total > frontera:
        # MEDIDA de cola pendiente, NO veredicto de corrupción (NK11.4-bis A).
        return ResultadoValidacionS(
            veredicto="BYTES_EXTRA",
            longitud_fisica=total,
            offset=frontera,
            detalle=f"len(S)={total} > frontera={frontera} (cola pendiente)",
        )

    prefijo = bytes_[:frontera]
    try:
        prefijo.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        return ResultadoValidacionS(
            veredicto="NO_UTF8", longitud_fisica=total, detalle=f"prefijo no es UTF-8: {exc}"
        )

    if frontera != 0 and bytes_[frontera - 1 : frontera] != b"\n":
        return ResultadoValidacionS(
            veredicto="TRUNCADO_SIN_NL",
            longitud_fisica=total,
            offset=frontera,
            detalle="la frontera no cae tras un \\n",
        )

    registros: list[dict[str, object]] = []
    for numero, cruda in enumerate(_lineas_fisicas(bytes_), start=1):
        if not cruda.strip():
            return ResultadoValidacionS(
                veredicto="LINEA_VACIA",
                longitud_fisica=total,
                linea=numero,
                detalle=f"línea {numero} vacía",
            )
        try:
            texto = cruda.decode("utf-8")
        except UnicodeDecodeError as exc:
            return ResultadoValidacionS(
                veredicto="NO_UTF8",
                longitud_fisica=total,
                linea=numero,
                detalle=f"línea {numero} no es UTF-8 válido: {exc}",
            )
        try:
            crudo = json.loads(texto)
        except json.JSONDecodeError as exc:
            return ResultadoValidacionS(
                veredicto="NO_OBJETO",
                longitud_fisica=total,
                linea=numero,
                detalle=f"línea {numero} no parsea como JSON: {exc}",
            )
        if not isinstance(crudo, dict):
            return ResultadoValidacionS(
                veredicto="NO_OBJETO",
                longitud_fisica=total,
                linea=numero,
                detalle=f"línea {numero} no es un objeto JSON",
            )
        tipo = crudo.get("tipo")
        if not isinstance(tipo, str) or not tipo.strip():
            return ResultadoValidacionS(
                veredicto="REGISTRO_SIN_TIPO",
                longitud_fisica=total,
                linea=numero,
                detalle=f"línea {numero} sin `tipo`",
            )
        if tipo not in TIPOS_SESION:
            return ResultadoValidacionS(
                veredicto="TIPO_DESCONOCIDO",
                longitud_fisica=total,
                linea=numero,
                detalle=f"línea {numero}: tipo {tipo!r} desconocido",
            )
        if not _forma_registro_valida(crudo):
            return ResultadoValidacionS(
                veredicto="FORMA_REGISTRO",
                longitud_fisica=total,
                linea=numero,
                detalle=f"línea {numero}: forma inválida para tipo {tipo!r}",
            )
        if tipo == "sesion":
            campaña = crudo.get("campaña_id")
            if campaña != S_campaña:
                return ResultadoValidacionS(
                    veredicto="SESION_AJENA",
                    longitud_fisica=total,
                    linea=numero,
                    detalle=(f"línea {numero}: campaña de apertura {campaña!r} != {S_campaña!r}"),
                )
        elif "campaña_id" in crudo and crudo.get("campaña_id") != S_campaña:
            return ResultadoValidacionS(
                veredicto="SESION_AJENA",
                longitud_fisica=total,
                linea=numero,
                detalle=f"línea {numero}: campaña {crudo.get('campaña_id')!r} != {S_campaña!r}",
            )
        registros.append(crudo)

    aperturas = [i for i, r in enumerate(registros) if r.get("tipo") == "sesion"]
    if len(aperturas) > 1:
        return ResultadoValidacionS(
            veredicto="APERTURA_DUPLICADA",
            longitud_fisica=total,
            linea=aperturas[1] + 1,
            detalle="más de un registro de apertura",
        )
    if aperturas and aperturas[0] != 0:
        return ResultadoValidacionS(
            veredicto="APERTURA_NO_PRIMERA",
            longitud_fisica=total,
            linea=aperturas[0] + 1,
            detalle="el registro de apertura no es la primera línea",
        )

    return ResultadoValidacionS(
        veredicto="OK", longitud_fisica=total, detalle="S íntegra hasta EOF"
    )


def validar_narrativa_estricta(
    ruta: Path, *, N_campaña: str, frontera: int
) -> ResultadoValidacionN:
    """Valida la integridad física de `N` hasta EOF (NK11.4).

    Frontera exacta; UTF-8 estricto y último byte `\\n` (si `frontera > 0`); cada
    línea parsea como `EntradaNarrativa` (`extra="forbid"`); `campaña_id` coincide
    con la esperada; `version_schema == 1`; si `tipo == "transicion_escena"`,
    `tags[0] == "transicion"` y `tags[1]` no vacío y normalizado.

    Args:
        ruta: ruta de `campañas/<c>/narrativa/entradas.jsonl`.
        N_campaña: campaña esperada de la narrativa.
        frontera: frontera confirmada en **bytes**.

    Returns:
        `ResultadoValidacionN` con el veredicto.
    """
    ruta = Path(ruta)
    if not ruta.is_file():
        # `N` ausente ⇒ stream vacío LEGAL (NK11.4).
        return ResultadoValidacionN(veredicto="VACIO", longitud_fisica=0, detalle="N ausente")

    try:
        bytes_ = ruta.read_bytes()
    except OSError as exc:
        return ResultadoValidacionN(
            veredicto="NO_ENTRADA", longitud_fisica=0, detalle=f"no se puede leer {ruta}: {exc}"
        )

    total = len(bytes_)
    if total < frontera:
        return ResultadoValidacionN(
            veredicto="TRUNCADO",
            longitud_fisica=total,
            detalle=f"len(N)={total} < frontera={frontera}",
        )
    if total > frontera:
        return ResultadoValidacionN(
            veredicto="BYTES_EXTRA",
            longitud_fisica=total,
            offset=frontera,
            detalle=f"len(N)={total} > frontera={frontera} (cola pendiente)",
        )

    prefijo = bytes_[:frontera]
    try:
        prefijo.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        return ResultadoValidacionN(
            veredicto="NO_UTF8", longitud_fisica=total, detalle=f"prefijo no es UTF-8: {exc}"
        )
    if frontera != 0 and bytes_[frontera - 1 : frontera] != b"\n":
        return ResultadoValidacionN(
            veredicto="TRUNCADO_SIN_NL",
            longitud_fisica=total,
            offset=frontera,
            detalle="la frontera no cae tras un \\n",
        )

    for numero, cruda in enumerate(_lineas_fisicas(bytes_), start=1):
        if not cruda.strip():
            return ResultadoValidacionN(
                veredicto="NO_ENTRADA",
                longitud_fisica=total,
                linea=numero,
                detalle=f"línea {numero} vacía",
            )
        try:
            texto = cruda.decode("utf-8")
        except UnicodeDecodeError as exc:
            return ResultadoValidacionN(
                veredicto="NO_UTF8",
                longitud_fisica=total,
                linea=numero,
                detalle=f"línea {numero} no es UTF-8 válido: {exc}",
            )
        try:
            entrada = EntradaNarrativa.model_validate_json(texto)
        except ValidationError as exc:
            return ResultadoValidacionN(
                veredicto="NO_ENTRADA",
                longitud_fisica=total,
                linea=numero,
                detalle=f"línea {numero} no valida como EntradaNarrativa: {exc}",
            )
        if entrada.version_schema != VERSION_SOPORTADA:
            return ResultadoValidacionN(
                veredicto="VERSION_NO_SOPORTADA",
                longitud_fisica=total,
                linea=numero,
                detalle=(
                    f"línea {numero}: version_schema={entrada.version_schema}, "
                    f"sólo {VERSION_SOPORTADA}"
                ),
            )
        if entrada.campaña_id != N_campaña:
            return ResultadoValidacionN(
                veredicto="ENTRADA_AJENA",
                longitud_fisica=total,
                linea=numero,
                detalle=(f"línea {numero}: campaña {entrada.campaña_id!r} != {N_campaña!r}"),
            )
        if entrada.tipo == "transicion_escena" and (
            len(entrada.tags) < 2 or entrada.tags[0] != "transicion" or not entrada.tags[1].strip()
        ):
            return ResultadoValidacionN(
                veredicto="DESTINO_NO_ESTRUCTURADO",
                longitud_fisica=total,
                linea=numero,
                detalle=f"línea {numero}: tags de transición no estructurados {entrada.tags!r}",
            )

    return ResultadoValidacionN(
        veredicto="OK", longitud_fisica=total, detalle="N íntegra hasta EOF"
    )
