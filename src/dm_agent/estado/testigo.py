"""Inventario productivo y testigo de storage (NK8.5, NK11.3, NK12.3).

Este módulo contiene la **única autoridad de inventario** del kernel:

- `inventario_productivo(scope)` enumera los artefactos **productivos** del
  scope de una campaña recorriendo el `CONTRATO_DE_DIRECTORIOS` (NK12.3) del
  **disco real** (nombres reales, sin `glob` de ids esperados) y excluyendo los
  artefactos de **protocolo** mediante la regla FIJA
  `es_artefacto_protocolario_no_autoritativo(path)`. Devuelve **un solo** mapa
  canónico ordenado por `ruta_rel`.
- `verificar_testigo(c, U)` compara `current == medida_en_begin.inventario`
  **EXACTAMENTE** (N23/N33): misma longitud con distinto `sha256` ⇒ `ROTO`,
  truncado ⇒ `ROTO`, artefacto productivo nuevo no autorizado ⇒ `ROTO`.

**No hay un segundo inventario.** No existe `no_autoritativas`, ni un
`inventario_para_recovery`/`inventario_fast` con semántica divergente (G-9).

**Sólo observa.** No escribe, no repara, no borra residuos `.tmp`: un residuo de
protocolo se **excluye** del inventario por ROL, no se elimina.

No decide adjudicación: `verificar_testigo` no clasifica efectos
(`APPLIED`/`NOT_APPLIED`/`UNDECIDABLE` pertenecen a W3). La única excepción que
aplica —el crecimiento del prefijo del stream OBJETIVO por el append de ESTA
unidad— se juzga por identidad de ruta y de sesión objetivo, no por clasificación
de efecto.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from dm_agent.esquemas.unidad import EntradaInventario, TestigoStorage, TurnoPendiente
from dm_agent.estado.clasificacion_storage import (
    CONTRATO_DE_DIRECTORIOS,
    FICHERO_ESTADO,
    FICHERO_EVENTOS,
    FICHERO_TRANSICION_PENDIENTE,
    FICHERO_TURNO_PENDIENTE,
    NOMBRES_AGREGADO_ENTIDADES,
    SUBDIR_CAMPAÑAS,
    SUBDIR_SESIONES,
    clasificar_autoritatividad,
    tipo_de_directorio,
)

#: Sufijo de los temporales de publicación (`.<nombre>.<uuid>.tmp`, NK14).
_SUFIJO_TMP = ".tmp"


class ErrorInventario(Exception):
    """El inventario no se puede completar: directorio/entrada ilegible (NK8.5).

    Fail-closed: **nunca** se devuelve un mapa parcial. El llamador lo trata como
    clase B / testigo `ROTO`.
    """


def es_artefacto_protocolario_no_autoritativo(ruta_rel: str) -> bool:
    """Regla FIJA (derivada) de exclusión de artefactos de PROTOCOLO (NK8.5/NK11.3).

    Son de protocolo —y por tanto **no** productivos— por su **ROL**, nunca por
    una allowlist de nombres adivinados:

    - la `U` de esta unidad (`turno_pendiente.json`);
    - el `P` de R0-03 abierto por el protocolo (`transicion_pendiente.json`);
    - los temporales de publicación `.<nombre>.<uuid>.tmp`.

    Args:
        ruta_rel: ruta canónica relativa al storage.

    Returns:
        `True` si la entrada es un artefacto de protocolo (se excluye del
        inventario productivo).
    """
    nombre = ruta_rel.rsplit("/", 1)[-1]
    if nombre in (FICHERO_TURNO_PENDIENTE, FICHERO_TRANSICION_PENDIENTE):
        return True
    # `.{nombre}.{uuid}.tmp`: empieza por `.` y termina en `.tmp`.
    return nombre.startswith(".") and nombre.endswith(_SUFIJO_TMP)


def _sha256_bytes(datos: bytes) -> str:
    """`sha256` hex de los bytes exactos (sin normalizar encoding/newlines)."""
    return hashlib.sha256(datos).hexdigest()


def _sha256_cabecera(datos: bytes) -> str | None:
    """`sha256` de la primera línea física (cabecera), o `None` si no hay ninguna.

    La cabecera es el prefijo hasta el primer `\\n` **inclusive**, sobre bytes
    reales (nunca sobre texto normalizado).
    """
    if not datos:
        return None
    fin = datos.find(b"\n")
    if fin == -1:
        return None
    return _sha256_bytes(datos[: fin + 1])


def _kind_de_clase(clase_artefacto: str) -> str:
    """`kind` del `ArtifactRef` correspondiente a la clase de artefacto (NK1.5-ter)."""
    return {
        "fichero_por_id": "fichero_por_id",
        "agregado": "agregado",
        "stream": "eventos",
        "sesion": "sesion",
        "directorio": "directorio",
    }[clase_artefacto]


def _clase_de_fila(dir_rel: str, nombre: str) -> str | None:
    """Clase de artefacto de una entrada concreta, o `None` si no es productiva.

    Deriva la clase del tipo de directorio del contrato (NK12.3):

    - `fichero_por_id` ⇒ `fichero_por_id`;
    - `agregado` ⇒ `agregado` (los cinco nombres reales) o `fichero_por_id` (otro);
    - `stream` ⇒ `stream`;
    - `mixto` (`narrativa/`) ⇒ `stream` para `entradas.jsonl`, `fichero_por_id` para el resto;
    - `raiz` ⇒ `stream` para `eventos.jsonl`, `fichero_por_id` para el resto.
    """
    if dir_rel == "":
        if nombre == FICHERO_EVENTOS:
            return "stream"
        return "fichero_por_id"
    for fila in CONTRATO_DE_DIRECTORIOS:
        if fila.dir_rel != dir_rel:
            continue
        if fila.tipo == "fichero_por_id":
            return "fichero_por_id"
        if fila.tipo == "agregado":
            if nombre in {f"{n}.json" for n in NOMBRES_AGREGADO_ENTIDADES}:
                return "agregado"
            return "fichero_por_id"
        if fila.tipo == "stream":
            return "stream"
        if fila.tipo == "mixto":
            return "stream" if nombre == "entradas.jsonl" else "fichero_por_id"
    return None


def _id_logico(dir_rel: str, nombre: str) -> str:
    """Identidad lógica del sujeto descrito (NK8.5 `EntradaInventario.id_logico`).

    El nombre del fichero **es** el id en los directorios de fichero-por-id; en un
    agregado es el nombre sin extensión; en los streams es el nombre canónico.
    """
    if nombre == FICHERO_EVENTOS:
        return "eventos"
    if nombre == "entradas.jsonl":
        return "narrativa"
    if nombre.endswith(".json"):
        return nombre[: -len(".json")]
    return nombre


def _frontera_confirmada(clase: str, datos: bytes) -> int | None:
    """Frontera confirmada de un stream: su longitud física; `None` si no es stream."""
    if clase in ("stream",):
        return len(datos)
    return None


def _entrada_inventario(
    ruta_abs: Path, ruta_rel: str, dir_rel: str, campaña_id: str
) -> EntradaInventario:
    """Construye la `EntradaInventario` de una entrada real del disco (NK8.5).

    Los observables físicos (`bytes`, `sha256`, `sha256_cabecera`, `frontera_confirmada`)
    se derivan de **una sola** lectura de bytes, y `autoritativa`/`forma` se clasifican
    sobre esos mismos bytes con la tabla NK12.3 (`clasificar_autoritatividad`). Una
    entrada NO autoritativa **sigue en el inventario** con sus observables físicos:
    la autoritatividad cambia el observable normativo, no la política de inclusión.
    """
    clase = _clase_de_fila(dir_rel, ruta_abs.name)
    if clase is None:
        raise ErrorInventario(f"clase no decidible para {ruta_rel} (fail-closed, NK12.3)")
    try:
        datos = ruta_abs.read_bytes()
    except OSError as exc:
        raise ErrorInventario(f"entrada no legible {ruta_rel}: {exc} (NK8.5)") from exc
    autoritativa, forma = clasificar_autoritatividad(
        tipo_de_directorio(dir_rel), ruta_abs.name, datos
    )
    return EntradaInventario(
        ruta_rel=ruta_rel,
        kind=_kind_de_clase(clase),  # type: ignore[arg-type]
        id_logico=_id_logico(dir_rel, ruta_abs.name),
        campaña_id=campaña_id,
        clase_artefacto=clase,  # type: ignore[arg-type]
        existe=True,
        bytes=len(datos),
        sha256=_sha256_bytes(datos),
        sha256_cabecera=_sha256_cabecera(datos),
        frontera_confirmada=_frontera_confirmada(clase, datos),
        forma=forma,
        autoritativa=autoritativa,
    )


def inventario_productivo(raiz_storage: Path, *, scope: str) -> dict[str, EntradaInventario]:
    """Inventario PRODUCTIVO canónico del scope de una campaña (NK8.5, ÚNICA autoridad).

    Recorre el `CONTRATO_DE_DIRECTORIOS` (NK12.3) del **disco real**, expandiendo
    nombres reales (sin `glob` de ids esperados), y devuelve un mapa ordenado
    `{ruta_rel -> EntradaInventario}` con los artefactos productivos. Excluye los
    artefactos de protocolo con la regla FIJA
    `es_artefacto_protocolario_no_autoritativo`.

    Args:
        raiz_storage: raíz del storage.
        scope: `campaña_id` cuyo storage se inventaría.

    Returns:
        Mapa canónico ordenado por `ruta_rel`. **Un solo mapa.**

    Raises:
        ErrorInventario: directorio/entrada ilegible o clase no decidible
            (fail-closed, nunca un mapa parcial).
    """
    raiz = Path(raiz_storage)
    dir_campaña = raiz / SUBDIR_CAMPAÑAS / scope
    inventario: dict[str, EntradaInventario] = {}

    for fila in CONTRATO_DE_DIRECTORIOS:
        if fila.dir_rel == "":
            # La raíz de la campaña se recorre aparte: sólo los ficheros del
            # contrato de raíz son productivos; los subdirectorios se recorren en
            # sus propias filas.
            if not dir_campaña.is_dir():
                continue
            try:
                entradas = sorted(dir_campaña.iterdir())
            except OSError as exc:
                raise ErrorInventario(
                    f"directorio no legible {dir_campaña}: {exc} (fail-closed, NK8.5)"
                ) from exc
            for entrada in entradas:
                if entrada.is_dir():
                    continue
                if entrada.name not in (FICHERO_EVENTOS, FICHERO_ESTADO):
                    # Sólo `eventos.jsonl` es stream productivo en la raíz; `M` y
                    # los pendientes se inventarían/tratan aparte.
                    if entrada.name in (
                        FICHERO_ESTADO,
                        FICHERO_TURNO_PENDIENTE,
                        FICHERO_TRANSICION_PENDIENTE,
                    ):
                        continue
                    if entrada.name == "meta.json":
                        continue
                    # Cualquier otro fichero en la raíz es productivo por presencia.
                ruta_rel = f"{SUBDIR_CAMPAÑAS}/{scope}/{entrada.name}"
                if es_artefacto_protocolario_no_autoritativo(ruta_rel):
                    continue
                if entrada.name == FICHERO_ESTADO:
                    # `M` no forma parte del inventario de artifacts; tiene campo
                    # propio (`M_path`/`M_ausente`) en la medida del testigo.
                    continue
                inventario[ruta_rel] = _entrada_inventario(entrada, ruta_rel, "", scope)
            continue

        dir_abs = dir_campaña / fila.dir_rel
        if not dir_abs.is_dir():
            continue
        try:
            entradas = sorted(dir_abs.iterdir())
        except OSError as exc:
            raise ErrorInventario(
                f"directorio no legible {dir_abs}: {exc} (fail-closed, NK8.5)"
            ) from exc
        for entrada in entradas:
            if entrada.is_dir():
                # Un subdirectorio sólo es productivo si contiene artefactos
                # (p. ej. `aventuras/<aid>/meta.json`).
                if fila.dir_rel == "aventuras":
                    _inventariar_aventura(entrada, scope, inventario)
                continue
            ruta_rel = f"{SUBDIR_CAMPAÑAS}/{scope}/{fila.dir_rel}/{entrada.name}"
            if es_artefacto_protocolario_no_autoritativo(ruta_rel):
                continue
            inventario[ruta_rel] = _entrada_inventario(entrada, ruta_rel, fila.dir_rel, scope)

    # Orden canónico explícito por `ruta_rel` (determinista e independiente de
    # `os.listdir`).
    return {clave: inventario[clave] for clave in sorted(inventario)}


def _inventariar_aventura(
    dir_aventura: Path, scope: str, inventario: dict[str, EntradaInventario]
) -> None:
    """Inventaría los ficheros de `aventuras/<aid>/` (contenedor por id, NK12.3)."""
    try:
        hijos = sorted(dir_aventura.iterdir())
    except OSError as exc:
        raise ErrorInventario(
            f"directorio no legible {dir_aventura}: {exc} (fail-closed, NK8.5)"
        ) from exc
    for hijo in hijos:
        if not hijo.is_file():
            continue
        ruta_rel = f"{SUBDIR_CAMPAÑAS}/{scope}/aventuras/{dir_aventura.name}/{hijo.name}"
        if es_artefacto_protocolario_no_autoritativo(ruta_rel):
            continue
        inventario[ruta_rel] = _entrada_inventario(hijo, ruta_rel, "aventuras", scope)


def _entrada_actual(raiz_storage: Path, ruta_rel: str, scope: str) -> EntradaInventario:
    """Reconstruye la `EntradaInventario` de una ruta relativa concreta."""
    ruta_abs = Path(raiz_storage) / ruta_rel
    dir_rel = _dir_rel_de(ruta_rel, scope)
    return _entrada_inventario(ruta_abs, ruta_rel, dir_rel, scope)


def _dir_rel_de(ruta_rel: str, scope: str) -> str:
    """`dir_rel` del contrato para una ruta relativa `campañas/<scope>/<dir>/<nombre>`."""
    prefijo = f"{SUBDIR_CAMPAÑAS}/{scope}/"
    resto = ruta_rel[len(prefijo) :] if ruta_rel.startswith(prefijo) else ruta_rel
    if "/" not in resto:
        return ""
    return resto.split("/", 1)[0]


#: Campos comparados entrada a entrada (NK8.5 paso 2).
_CAMPOS_COMPARADOS = (
    "ruta_rel",
    "kind",
    "id_logico",
    "campaña_id",
    "clase_artefacto",
    "bytes",
    "sha256",
    "sha256_cabecera",
    "frontera_confirmada",
)


class ResultadoTestigo:
    """Resultado de `verificar_testigo` (NK8.5): `OK` o `ROTO` con motivo."""

    __slots__ = ("motivo", "ok")

    def __init__(self, ok: bool, motivo: str = "") -> None:
        self.ok = ok
        self.motivo = motivo

    def __repr__(self) -> str:  # pragma: no cover - representación de depuración
        return f"ResultadoTestigo(ok={self.ok!r}, motivo={self.motivo!r})"

    def __eq__(self, otro: object) -> bool:
        if not isinstance(otro, ResultadoTestigo):
            return NotImplemented
        return self.ok == otro.ok and self.motivo == otro.motivo


def verificar_testigo(raiz_storage: Path, u: TurnoPendiente) -> ResultadoTestigo:
    """Compara el inventario actual con la medida del BEGIN del testigo (NK8.5).

    Pasos del kernel:

    1. `current := inventario_productivo(scope = el mismo del BEGIN)` — **misma**
       función, misma regla fija.
    2. Comparación **EXACTA** entrada a entrada:
       - entrada productiva eliminada ⇒ `ROTO`;
       - entrada nueva: `M_path` ⇒ `ROTO`; `S_path` (sesión OBJETIVO) ⇒ válida sólo
         si la sesión objetivo coincide con `U.sesion_objetivo_id`; cualquier otra
         ruta productiva ⇒ `ROTO`;
       - diferencia de `bytes`/`sha256`/`sha256_cabecera` ⇒ `ROTO`; truncado
         (`bytes_observados < bytes`) ⇒ `ROTO`; crecimiento ⇒ `ROTO` con la única
         excepción del prefijo del stream OBJETIVO por append de ESTA unidad.

    Args:
        raiz_storage: raíz del storage.
        u: unidad pendiente cuyo `clasificacion_storage` es el testigo del BEGIN.

    Returns:
        `ResultadoTestigo(ok=True)` sólo si no hay ninguna diferencia.
    """
    testigo = u.clasificacion_storage
    if testigo is None:
        return ResultadoTestigo(False, "la unidad no tiene TestigoStorage (NK8.5)")
    return verificar_testigo_de(raiz_storage, testigo, u)


def verificar_testigo_de(
    raiz_storage: Path, testigo: TestigoStorage, u: TurnoPendiente | None = None
) -> ResultadoTestigo:
    """`verificar_testigo` sobre un `TestigoStorage` explícito (NK8.5)."""
    try:
        current = inventario_productivo(raiz_storage, scope=testigo.campaña_id)
    except ErrorInventario as exc:
        return ResultadoTestigo(False, f"inventario no medible: {exc}")

    begin = {entrada.ruta_rel: entrada for entrada in testigo.medida_en_begin.inventario}

    # Eliminados: entrada productiva del BEGIN ausente ahora.
    for ruta_rel in begin:
        if ruta_rel not in current:
            return ResultadoTestigo(False, f"artefacto productivo ausente: {ruta_rel}")

    # Nuevos: ruta productiva que no estaba en el BEGIN.
    objetivo_id = u.sesion_objetivo_id if u is not None else None
    for ruta_rel in current:
        if ruta_rel in begin:
            continue
        if ruta_rel.endswith(f"/{FICHERO_ESTADO}") or ruta_rel.endswith("/" + FICHERO_ESTADO):
            return ResultadoTestigo(False, f"M apareció tras el BEGIN: {ruta_rel}")
        if _es_ruta_sesion_objetivo(ruta_rel, objetivo_id):
            continue
        return ResultadoTestigo(False, f"artefacto productivo nuevo no autorizado: {ruta_rel}")

    # Comparación exacta de las entradas presentes en AMBOS.
    for ruta_rel, entrada_begin in begin.items():
        entrada_actual = current.get(ruta_rel)
        if entrada_actual is None:  # ya cubierto arriba
            continue
        if entrada_actual.bytes < entrada_begin.bytes:
            return ResultadoTestigo(False, f"artefacto truncado: {ruta_rel}")
        if entrada_actual.bytes > entrada_begin.bytes:
            if _es_stream_objetivo(ruta_rel, u, testigo):
                continue  # excepción ÚNICA y declarada (NK8.5)
            return ResultadoTestigo(False, f"artefacto creció: {ruta_rel}")
        for campo in _CAMPOS_COMPARADOS:
            if getattr(entrada_actual, campo) != getattr(entrada_begin, campo):
                return ResultadoTestigo(
                    False, f"divergencia en {ruta_rel}.{campo} (misma longitud, distinto valor)"
                )

    return ResultadoTestigo(True, "inventario idéntico al del BEGIN")


def _es_ruta_sesion_objetivo(ruta_rel: str, objetivo_id: str | None) -> bool:
    """¿La ruta es la sesión OBJETIVO de la unidad? (NK8.5 paso 2).

    La sesión objetivo vive en el layout GLOBAL `sesiones/<sid>.jsonl`; se compara
    por identidad de id, nunca por pertenencia de directorio.
    """
    if objetivo_id is None:
        return False
    return ruta_rel == f"{SUBDIR_SESIONES}/{objetivo_id}.jsonl"


def _es_stream_objetivo(ruta_rel: str, u: TurnoPendiente | None, testigo: TestigoStorage) -> bool:
    """¿El crecimiento pertenece al stream OBJETIVO de ESTA unidad? (NK8.5).

    Excepción única y declarada: el crecimiento del **prefijo del stream objetivo**
    (`S`/`N`/`E` del `layout`) por el append de ESTA unidad. Se decide por identidad
    **canónica EXACTA** de la ruta relativa contra `testigo.layout`, no por sufijo,
    basename ni stem: un artefacto ajeno cuya ruta sólo *termine* en la del target
    **no** recibe la excepción.
    """
    if u is None:
        return False
    objetivo_id = u.sesion_objetivo_id
    layout = testigo.layout
    if objetivo_id is not None and ruta_rel == f"{SUBDIR_SESIONES}/{objetivo_id}.jsonl":
        return True
    return any(ruta_rel == layout.get(clave) for clave in ("S_path", "N_path", "E_path"))
