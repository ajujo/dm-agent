"""Proyección derivada `bitacora.md` (R1-05 W10, NK8.4bis / N29).

`bitacora.md` **no es fuente de verdad**: es una **PROYECCIÓN DERIVADA**,
reconstruible y no autoritativa del stream narrativo confirmado `N`
(`entradas.jsonl`) hasta la frontera `M.narrativa_bytes_confirmados`. Este módulo
es su único regenerador canónico:

- **lectura/normalización** de las fuentes autoritativas (`M` + `N`);
- **renderer PURO** (`render_bitacora`): input estructurado → bytes canónicos, sin
  escrituras, sin reloj load-bearing, sin `uuid` aleatorio, sin LLM, sin red;
- **detección** (`detectar_bitacora` / `bitacora_divergente`): ausente / current /
  divergente / ilegible, comparando bytes contra el render canónico (nunca por
  `mtime`);
- **publicación atómica** (`regenerar_bitacora`): reutiliza la primitiva durable
  W2a `actualizar_pending_atomico_durable` (`tmp + fsync + replace + fsync dir`).

Formato canónico. El renderer es el del **dueño real** (`narrativa.py::_seccion_markdown`,
NK8.4bis regla 3), no se reinventa: el texto es exactamente lo que
`GestorMemoriaNarrativa.registrar_entrada` apenda a `bitacora.md`
(`"".join(_seccion_markdown(e) + "\\n")`). Sin timestamps regenerados, sin orden
no determinista: el orden es el **orden físico** de `N[:F]`.

Fail-closed. Si la fuente autoritativa no puede validarse (`M` ausente o inválido,
campaña ajena, frontera `None`, huella de prefijo que no casa, línea que no parsea
como `EntradaNarrativa`, versión no soportada) se levanta `ErrorProyeccionBitacora`
y **no se escribe** una bitácora «best effort» (prompt W10 §21).

Boundary W11. Este módulo **no** se invoca desde el arranque, el bucle ni el
selector de campaña: expone `regenerar_bitacora` para que el escalón 8 de la
precedencia única (W11) lo enganche. No registra tool ni se expone al LLM.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum
from pathlib import Path

from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.narrativa import EntradaNarrativa
from dm_agent.estado.clasificacion_storage import FICHERO_ESTADO, SUBDIR_CAMPAÑAS
from dm_agent.estado.fronteras import ResultadoPrefijo, verificar_prefijo_confirmado
from dm_agent.estado.io import actualizar_pending_atomico_durable
from dm_agent.estado.validacion_estricta import VERSION_SOPORTADA
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa, _seccion_markdown


class ErrorProyeccionBitacora(Exception):
    """Las fuentes autoritativas no permiten regenerar la proyección (fail-closed).

    No es un error del fichero `bitacora.md` (esa es justamente la proyección
    reconstruible): es un error de la **fuente de verdad**. Cuando se levanta, no
    se ha escrito nada.
    """


class EstadoProyeccion(StrEnum):
    """Veredicto de `detectar_bitacora` (prompt W10 §7)."""

    AUSENTE = "ausente"
    CURRENT = "current"
    DIVERGENTE = "divergente"
    ILEGIBLE = "ilegible"


def _nombre_simple(campaña_id: object) -> str:
    """Exige que `campaña_id` sea un **nombre simple** de componente de ruta.

    El id se resuelve a `campañas/<id>/`; un valor con separadores escapa del
    contenedor. Se replica la regla de `Campaña._validar_id` / `resolucion_campana`
    (patrón R1-04: replicar la regla, no acoplar capas). El aislamiento de campaña
    (prompt W10 §23) empieza aquí.
    """
    if not isinstance(campaña_id, str) or not campaña_id.strip():
        raise ErrorProyeccionBitacora(
            f"`campaña_id` debe ser un id de campaña (cadena no vacía) y viene {campaña_id!r}"
        )
    partes = Path(campaña_id).parts
    if len(partes) != 1 or partes[0] != campaña_id or partes[0] in {".", ".."}:
        raise ErrorProyeccionBitacora(
            "`campaña_id` debe ser un nombre simple de campaña (sin separadores de ruta y "
            f"distinto de '.' y '..') y viene {campaña_id!r}"
        )
    return campaña_id


def _ruta_m(raiz_storage: Path | str, campaña_id: str) -> Path:
    return Path(raiz_storage) / SUBDIR_CAMPAÑAS / campaña_id / FICHERO_ESTADO


def _bytes_de_fichero(ruta: Path) -> bytes:
    """Bytes físicos de `ruta`, o `b""` si no existe (E/N: ausencia == stream vacío)."""
    try:
        return ruta.read_bytes()
    except FileNotFoundError:
        return b""


def _cargar_m(raiz_storage: Path | str, campaña_id: str) -> EstadoPartida:
    """Carga `M` estricto (NK1.9 / NK11.2 escalón 7) y comprueba binding de campaña."""
    ruta = _ruta_m(raiz_storage, campaña_id)
    try:
        texto = ruta.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise ErrorProyeccionBitacora(
            f"no existe el manifest {ruta}: sin fuente autoritativa no hay proyección "
            "(fail-closed, NK8.4bis)"
        ) from exc
    except OSError as exc:
        raise ErrorProyeccionBitacora(f"no se puede leer {ruta}: {exc} (fail-closed)") from exc
    try:
        m = EstadoPartida.model_validate_json(texto)
    except Exception as exc:  # pydantic ValidationError, JSON inválido, versión no soportada
        raise ErrorProyeccionBitacora(
            f"`{FICHERO_ESTADO}` de la campaña {campaña_id!r} no valida: {exc} (fail-closed)"
        ) from exc
    if m.campaña_id != campaña_id:
        raise ErrorProyeccionBitacora(
            f"el manifest declara campaña {m.campaña_id!r} != {campaña_id!r} solicitada "
            "(fail-closed, aislamiento de campaña)"
        )
    return m


def _parsear_confirmadas(prefijo: bytes, campaña_id: str) -> list[EntradaNarrativa]:
    """Valida ESTRICTAMENTE `N[:F]` como líneas físicas de `EntradaNarrativa`.

    La frontera confirmada cae tras un `\\n` (si no, el prefijo está truncado). Cada
    línea no vacía parsea como `EntradaNarrativa` (`extra="forbid"`), su
    `campaña_id` coincide y su `version_schema` es el soportado. Cualquier fallo
    ⇒ `ErrorProyeccionBitacora` (fail-closed, cero escrituras).
    """
    if not prefijo:
        return []
    if prefijo[-1:] != b"\n":
        raise ErrorProyeccionBitacora(
            "la frontera confirmada de `N` no cae tras un \\n: prefijo truncado (fail-closed)"
        )
    partes = prefijo.split(b"\n")
    if partes and partes[-1] == b"":
        partes = partes[:-1]
    entradas: list[EntradaNarrativa] = []
    for numero, cruda in enumerate(partes, start=1):
        if not cruda.strip():
            raise ErrorProyeccionBitacora(f"línea {numero} de `N` vacía (fail-closed, NK11.4)")
        try:
            texto = cruda.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise ErrorProyeccionBitacora(
                f"línea {numero} de `N` no es UTF-8 válido: {exc} (fail-closed)"
            ) from exc
        try:
            entrada = EntradaNarrativa.model_validate_json(texto)
        except Exception as exc:  # ValidationError
            raise ErrorProyeccionBitacora(
                f"línea {numero} de `N` no valida como EntradaNarrativa: {exc} (fail-closed)"
            ) from exc
        if entrada.version_schema != VERSION_SOPORTADA:
            raise ErrorProyeccionBitacora(
                f"línea {numero} de `N`: version_schema={entrada.version_schema}, "
                f"sólo se soporta {VERSION_SOPORTADA} (fail-closed)"
            )
        if entrada.campaña_id != campaña_id:
            raise ErrorProyeccionBitacora(
                f"línea {numero} de `N`: campaña {entrada.campaña_id!r} != {campaña_id!r} "
                "(fail-closed, aislamiento de campaña)"
            )
        entradas.append(entrada)
    return entradas


def leer_entradas_confirmadas(
    campaña_id: str, *, raiz_storage: Path | str
) -> list[EntradaNarrativa]:
    """Lee `N[:F]` confirmado y validado (fuente autoritativa de la proyección).

    `F := M.narrativa_bytes_confirmados`. Se verifica `sha256(N[:F]) ==
    M.narrativa_prefix_sha256` por **huella** (NK1.3, no por longitud) y se
    validan las líneas del prefijo. La **cola no confirmada** de `N` se ignora
    (prompt W10 §17/§22): lo físicamente presente más allá de `F` no es historia
    confirmada y no entra en la proyección.

    Args:
        campaña_id: nombre simple de campaña.
        raiz_storage: raíz de storage (donde vive `campañas/`).

    Returns:
        Las entradas confirmadas, en orden físico.

    Raises:
        ErrorProyeccionBitacora: la fuente autoritativa no puede validarse.
    """
    campaña_id = _nombre_simple(campaña_id)
    m = _cargar_m(raiz_storage, campaña_id)
    frontera = m.narrativa_bytes_confirmados
    huella = m.narrativa_prefix_sha256
    if frontera is None or huella is None:
        raise ErrorProyeccionBitacora(
            "`M.narrativa_bytes_confirmados` es None (UNKNOWN): no hay frontera confirmada "
            "de la que proyectar (fail-closed, NK1.1/NK11.2 escalón 7)"
        )
    gestor = GestorMemoriaNarrativa(raiz_storage)
    datos_n = _bytes_de_fichero(gestor.ruta_entradas(campaña_id))
    veredicto = verificar_prefijo_confirmado(datos_n, frontera, huella)
    if veredicto is not ResultadoPrefijo.OK:
        raise ErrorProyeccionBitacora(
            f"el prefijo confirmado de `N` no verifica ({veredicto.value}): "
            f"len(N)={len(datos_n)} frontera={frontera} (fail-closed, NK1.3)"
        )
    return _parsear_confirmadas(datos_n[:frontera], campaña_id)


def render_bitacora(entradas: Iterable[EntradaNarrativa]) -> bytes:
    """Renderer PURO `EntradaNarrativa confirmada → bytes canónicos de bitacora.md`.

    Mismo renderer que el writer real (`narrativa.py::_seccion_markdown`, NK8.4bis
    regla 3). Determinista: mismo input ⇒ mismos bytes. Sin escrituras, sin reloj,
    sin `uuid`, sin LLM, sin red.

    Args:
        entradas: entradas confirmadas, en orden físico.

    Returns:
        El texto canónico codificado en UTF-8.
    """
    texto = "".join(_seccion_markdown(e) + "\n" for e in entradas)
    return texto.encode("utf-8")


def _render_esperado(campaña_id: str, *, raiz_storage: Path | str) -> bytes:
    """Render canónico de la campaña a partir de sus fuentes autoritativas."""
    return render_bitacora(leer_entradas_confirmadas(campaña_id, raiz_storage=raiz_storage))


def detectar_bitacora(campaña_id: str, *, raiz_storage: Path | str) -> EstadoProyeccion:
    """Clasifica `bitacora.md` contra el render canónico (prompt W10 §7).

    Compara **bytes**, nunca `mtime`. La frontera con la autoridad es fail-closed:
    si la fuente no valida, se levanta `ErrorProyeccionBitacora` (no se responde
    «divergente» como si fuera un problema del `.md`).

    Returns:
        `AUSENTE`, `CURRENT`, `DIVERGENTE` o `ILEGIBLE`.
    """
    campaña_id = _nombre_simple(campaña_id)
    esperado = _render_esperado(campaña_id, raiz_storage=raiz_storage)
    ruta = GestorMemoriaNarrativa(raiz_storage).ruta_bitacora(campaña_id)
    try:
        actual = ruta.read_bytes()
    except FileNotFoundError:
        return EstadoProyeccion.AUSENTE
    except OSError:
        return EstadoProyeccion.ILEGIBLE
    return EstadoProyeccion.CURRENT if actual == esperado else EstadoProyeccion.DIVERGENTE


def bitacora_divergente(campaña_id: str, *, raiz_storage: Path | str) -> bool:
    """¿La proyección falta o diverge del render canónico? (M30).

    `True` para `AUSENTE`, `DIVERGENTE` e `ILEGIBLE`; `False` sólo para `CURRENT`.
    """
    return detectar_bitacora(campaña_id, raiz_storage=raiz_storage) is not EstadoProyeccion.CURRENT


def regenerar_bitacora(campaña_id: str, *, raiz_storage: Path | str) -> Path:
    """Regenera `bitacora.md` como proyección pura de `N` confirmado (NK8.4bis.4).

    Semántica: fuentes válidas → render esperado → publicación atómica. Si la
    proyección ya es idéntica al render canónico, **no escribe** (idempotencia con
    0 `replace`); en caso contrario publica con la primitiva durable W2a
    (`tmp + fsync + replace + fsync dir`, NK14).

    Nunca toca la fuente autoritativa (`eventos.jsonl`, `estado_partida.json`,
    `entradas.jsonl`), ni `U`/`TurnoPendiente`, ni commit/frontiers.

    Args:
        campaña_id: nombre simple de campaña.
        raiz_storage: raíz de storage.

    Returns:
        La ruta de `bitacora.md` (publicada o ya canónica).

    Raises:
        ErrorProyeccionBitacora: la fuente autoritativa no puede validarse
            (entonces **no** se escribe nada).
    """
    campaña_id = _nombre_simple(campaña_id)
    esperado = _render_esperado(campaña_id, raiz_storage=raiz_storage)
    ruta = GestorMemoriaNarrativa(raiz_storage).ruta_bitacora(campaña_id)
    try:
        if ruta.read_bytes() == esperado:
            return ruta
    except FileNotFoundError:
        pass
    except OSError:
        # Ilegible: se intenta republicar; el fallo real lo propaga el writer.
        pass
    actualizar_pending_atomico_durable(ruta, esperado.decode("utf-8"))
    return ruta


__all__ = [
    "ErrorProyeccionBitacora",
    "EstadoProyeccion",
    "bitacora_divergente",
    "detectar_bitacora",
    "leer_entradas_confirmadas",
    "regenerar_bitacora",
    "render_bitacora",
]
