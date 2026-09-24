"""Clasificación de storage para el bootstrap (NK12.3).

`M` ausente **no** autoriza nada por sí solo: la admisión distingue dos clases
**disjuntas**:

- **A. DEMOSTRABLEMENTE VACÍO (nuevo)**: `es_storage_nuevo_bootstrapeable` == True;
- **B. LEGADO / PRE-EXISTENTE**: `NOT A`.

Sólo **A** puede bootstrapear. La clasificación se deriva del **disco**, por
entradas de directorio reales (no por una lista de rutas conocidas), sin `mtime`
y sin `glob` de ids esperados.

Este módulo **sólo observa**: no escribe, no repara, no borra.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

#: Raíz compartida de sesiones (layout REAL: hermana de `campañas/`, NK1.5-ter).
SUBDIR_SESIONES = "sesiones"

#: Raíz de campañas.
SUBDIR_CAMPAÑAS = "campañas"

#: Fichero de estado confirmado `M` (layout REAL, NK1.1).
FICHERO_ESTADO = "estado_partida.json"

#: Artefactos de protocolo R1-05 en la raíz de la campaña (NK8.5/NK11.3).
FICHERO_TURNO_PENDIENTE = "turno_pendiente.json"
FICHERO_TRANSICION_PENDIENTE = "transicion_pendiente.json"

#: Stream de eventos `E`.
FICHERO_EVENTOS = "eventos.jsonl"

#: Los **cinco** nombres reales de agregado de entidades (NK12.3). Cualquier otro
#: nombre bajo `entidades/` es autoritativo por presencia.
NOMBRES_AGREGADO_ENTIDADES = frozenset({"pnj", "lugares", "pistas", "objetivos", "frentes"})

#: Tipo de cada directorio del contrato (NK12.3).
TipoDirectorio = Literal["fichero_por_id", "agregado", "stream", "mixto", "raiz"]

#: Clase de sesión (NK12.3).
ClaseSesion = Literal["SIN_HISTORIA", "HISTORIA", "INDETERMINADA"]

#: Valores normativos de `EntradaInventario.forma` (NK8.5): la forma exacta de una
#: entrada **NO autoritativa**. Vocabulario CERRADO; `None` para entradas autoritativas.
FORMA_LISTA_VACIA = "lista_vacia"
FORMA_STREAM_0_BYTES = "stream_0_bytes"
FORMA_DIRECTORIO_SIN_ENTRADAS = "directorio_sin_entradas"


@dataclass(frozen=True)
class FilaContrato:
    """Una fila del contrato de directorios (NK12.3)."""

    dir_rel: str
    tipo: TipoDirectorio


#: **Constante ÚNICA** del contrato de directorios (NK12.3). Cada fila declara el
#: directorio relativo a la raíz de la campaña (o `""` para la propia raíz) y el
#: tipo que determina cómo se clasifican sus entradas.
CONTRATO_DE_DIRECTORIOS: tuple[FilaContrato, ...] = (
    FilaContrato(dir_rel="fichas", tipo="fichero_por_id"),
    FilaContrato(dir_rel="combates", tipo="fichero_por_id"),
    FilaContrato(dir_rel="snapshots", tipo="fichero_por_id"),
    FilaContrato(dir_rel="entidades", tipo="agregado"),
    FilaContrato(dir_rel="aventuras", tipo="fichero_por_id"),
    FilaContrato(dir_rel="narrativa", tipo="mixto"),
    FilaContrato(dir_rel="", tipo="raiz"),
)


def _leer_primera_linea_fisica(ruta: Path) -> bytes:
    """Devuelve la primera línea física (con su `\\n`) o `b""` si no hay ninguna.

    Se lee en binario para no normalizar finales de línea: la completitud se mide
    sobre los bytes reales (un `\\r` suelto no es el terminador que escribe el
    producto).
    """
    with ruta.open("rb") as f:
        return f.readline()


def clase_sesion(raiz_storage: Path, sid: str) -> ClaseSesion:
    """Clasifica una sesión `sesiones/<sid>.jsonl` por su contenido productivo (NK12.3).

    Pasos S0-S5 del kernel:

    - S0: no existe ⇒ `SIN_HISTORIA`;
    - S1: existe con 0 bytes / 0 líneas físicas ⇒ `SIN_HISTORIA`;
    - S2: cabecera válida `{"tipo":"sesion","campaña_id":x}` ⇒ `HISTORIA` (de esta
      u otra campaña);
    - S3: primera línea no-`sesion` con sesión no vacía ⇒ `HISTORIA` (histórico
      legítimo sin cabecera);
    - S4/S5: corrupto / no interpretable ⇒ `INDETERMINADA` (fail-closed).

    Args:
        raiz_storage: raíz del storage (donde vive `sesiones/`).
        sid: identificador de la sesión.

    Returns:
        `SIN_HISTORIA`, `HISTORIA` o `INDETERMINADA`.
    """
    ruta = Path(raiz_storage) / SUBDIR_SESIONES / f"{sid}.jsonl"
    if not ruta.is_file():
        return "SIN_HISTORIA"  # S0
    try:
        cruda = _leer_primera_linea_fisica(ruta)
    except OSError:
        return "INDETERMINADA"  # S5: no legible ⇒ fail-closed
    if cruda == b"":
        return "SIN_HISTORIA"  # S1
    if not cruda.endswith(b"\n"):
        return "INDETERMINADA"  # S4: primera línea truncada
    try:
        texto = cruda.decode("utf-8")
    except UnicodeDecodeError:
        return "INDETERMINADA"  # S4: no-UTF-8
    if not texto.strip():
        # Línea completa en blanco: no hay registro ⇒ sin historia estructural.
        return "SIN_HISTORIA"
    try:
        registro = json.loads(texto)
    except json.JSONDecodeError:
        return "INDETERMINADA"  # S4: no-JSON
    if not isinstance(registro, dict):
        return "INDETERMINADA"  # S4
    tipo = registro.get("tipo")
    if tipo == "sesion":
        campaña = registro.get("campaña_id")
        if isinstance(campaña, str) and campaña.strip():
            return "HISTORIA"  # S2
        return "INDETERMINADA"  # S4: cabecera sin campaña_id válido
    # S3: primera línea no-`sesion` (p. ej. `user`) con sesión no vacía.
    return "HISTORIA"


def campaña_de_apertura(raiz_storage: Path, sid: str) -> str | None:
    """Campaña declarada por la cabecera de apertura, o `None` (NK12.3).

    `None` cuando la primera línea no es `{"tipo":"sesion",…}` (sesión histórica)
    o cuando la sesión no existe / está vacía.
    """
    ruta = Path(raiz_storage) / SUBDIR_SESIONES / f"{sid}.jsonl"
    if not ruta.is_file():
        return None
    try:
        cruda = _leer_primera_linea_fisica(ruta)
    except OSError:
        return None
    if not cruda.endswith(b"\n"):
        return None
    try:
        registro = json.loads(cruda.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(registro, dict) or registro.get("tipo") != "sesion":
        return None
    campaña = registro.get("campaña_id")
    return campaña if isinstance(campaña, str) and campaña.strip() else None


def _entradas_sesiones(raiz_storage: Path) -> list[Path]:
    """Entradas `*.jsonl` de `sesiones/`, ordenadas (nombres reales del disco)."""
    dir_sesiones = Path(raiz_storage) / SUBDIR_SESIONES
    if not dir_sesiones.is_dir():
        return []
    return sorted(p for p in dir_sesiones.iterdir() if p.is_file())


def _sid_de(ruta: Path) -> str:
    """Id lógico de una sesión a partir de su nombre real `<sid>.jsonl`."""
    return ruta.name[: -len(".jsonl")]


def tipo_de_directorio(dir_rel: str) -> TipoDirectorio:
    """Tipo del directorio `dir_rel` según `CONTRATO_DE_DIRECTORIOS` (NK12.3).

    `""` es la raíz de la campaña. Un `dir_rel` fuera del contrato es
    `fichero_por_id` por defecto (fail-closed: presencia ⇒ autoritativo).
    """
    for fila in CONTRATO_DE_DIRECTORIOS:
        if fila.dir_rel == dir_rel:
            return fila.tipo
    return "fichero_por_id"


def _entrada_autoritativa_por_tipo(tipo: TipoDirectorio, ruta: Path) -> bool:
    """¿Esta entrada es autoritativa por presencia, según el TIPO del directorio? (NK12.3).

    Delega en `clasificar_autoritatividad` (ÚNICA autoridad de la tabla NK12.3) leyendo
    los bytes del artefacto. Se conserva como envoltorio de conveniencia para el
    predicado P7 de `es_storage_nuevo_bootstrapeable`.
    """
    if not ruta.is_file():
        return True  # fail-closed
    try:
        datos = ruta.read_bytes()
    except OSError:
        return True  # fail-closed: ilegible ⇒ autoritativo
    autoritativa, _ = clasificar_autoritatividad(tipo, ruta.name, datos)
    return autoritativa


def _es_lista_vacia_bytes(datos: bytes) -> bool:
    """¿Los bytes deserializan exactamente a `[]`? (misma regla, sin releer disco)."""
    try:
        return json.loads(datos.decode("utf-8")) == []
    except (UnicodeDecodeError, json.JSONDecodeError):
        return False


def clasificar_autoritatividad(
    tipo: TipoDirectorio, nombre: str, datos: bytes
) -> tuple[bool, str | None]:
    """Clasifica una entrada por la tabla de artefactos de NK12.3 (ÚNICA autoridad).

    Devuelve `(autoritativa, forma)` sobre los **bytes ya leídos** del artefacto (la
    misma observación que produce `bytes`/`sha256`/`sha256_cabecera`, para no releer
    disco ni observar dos versiones distintas). Regla por clase:

    - `fichero_por_id` ⇒ autoritativa por presencia (aunque sea 0 bytes, `{}` o malformado);
    - `agregado` ⇒ autoritativa salvo la forma válida vacía `[]` de los cinco nombres
      reales (⇒ `lista_vacia`); cualquier otro nombre ⇒ autoritativa por presencia;
    - `stream` ⇒ autoritativa salvo 0 bytes exactos (⇒ `stream_0_bytes`);
    - `mixto` (`narrativa/`) ⇒ `stream` para `entradas.jsonl`, autoritativa para el resto;
    - `raiz` ⇒ `stream` para `eventos.jsonl`, autoritativa para el resto.

    Args:
        tipo: tipo de directorio del contrato.
        nombre: nombre real del fichero.
        datos: bytes exactos del artefacto.

    Returns:
        `(autoritativa, forma)`; `forma` es `None` si la entrada es autoritativa.
    """
    if tipo == "agregado" and nombre in {f"{n}.json" for n in NOMBRES_AGREGADO_ENTIDADES}:
        if _es_lista_vacia_bytes(datos):
            return False, FORMA_LISTA_VACIA
        return True, None
    if tipo == "stream":
        if datos == b"":
            return False, FORMA_STREAM_0_BYTES
        return True, None
    if tipo == "mixto" and nombre == "entradas.jsonl":
        if datos == b"":
            return False, FORMA_STREAM_0_BYTES
        return True, None
    if tipo == "raiz" and nombre == FICHERO_EVENTOS:
        if datos == b"":
            return False, FORMA_STREAM_0_BYTES
        return True, None
    return True, None


def es_storage_nuevo_bootstrapeable(raiz_storage: Path, campaña_id: str) -> bool:
    """¿El storage de `campaña_id` es DEMOSTRABLEMENTE VACÍO (clase A)? (NK12.3).

    Conjunción P1-P8. Cualquier entrada autoritativa, o cualquier ambigüedad ⇒
    `False` (clase B, fail-closed). No consulta `mtime` ni el orden de directorio.

    Args:
        raiz_storage: raíz del storage.
        campaña_id: campaña objetivo.

    Returns:
        `True` sólo si puede **probarse** que no hubo juego previo.
    """
    raiz = Path(raiz_storage)
    dir_campaña = raiz / SUBDIR_CAMPAÑAS / campaña_id

    # P1-P3: artefactos de protocolo/estado ausentes.
    if (dir_campaña / FICHERO_ESTADO).exists():
        return False
    if (dir_campaña / FICHERO_TURNO_PENDIENTE).exists():
        return False
    if (dir_campaña / FICHERO_TRANSICION_PENDIENTE).exists():
        return False

    # P4/P5: E/N ausentes o con EXACTAMENTE 0 bytes.
    eventos = dir_campaña / FICHERO_EVENTOS
    if eventos.exists() and eventos.stat().st_size != 0:
        return False
    narrativa = dir_campaña / "narrativa" / "entradas.jsonl"
    if narrativa.exists() and narrativa.stat().st_size != 0:
        return False

    # P6': frescura de sesiones por CAMPAÑA OBJETIVO.
    try:
        for ruta in _entradas_sesiones(raiz):
            clase = clase_sesion(raiz, _sid_de(ruta))
            if clase == "INDETERMINADA":
                return False
            if clase == "HISTORIA":
                apertura = campaña_de_apertura(raiz, _sid_de(ruta))
                if apertura is None or apertura == campaña_id:
                    # Histórica sin cabecera (campaña no demostrable) o de ESTA
                    # campaña ⇒ bloquea. Sólo una HISTORIA de OTRA campaña no bloquea.
                    return False
    except OSError:
        return False

    # P7: ninguna entrada del inventario de entradas es autoritativa.
    if _hay_entrada_autoritativa(dir_campaña):
        return False

    # P8: la campaña está registrada y su meta.json es válido (contrato R1-01).
    return _meta_valido(raiz, campaña_id)


def _hay_entrada_autoritativa(dir_campaña: Path) -> bool:
    """¿Existe alguna entrada autoritativa bajo el contrato? (P7, NK12.3)."""
    if not dir_campaña.is_dir():
        return False
    for fila in CONTRATO_DE_DIRECTORIOS:
        objetivo = dir_campaña / fila.dir_rel if fila.dir_rel else dir_campaña
        if not objetivo.is_dir():
            continue
        if fila.dir_rel == "narrativa":
            # `bitacora.md` es proyección derivada, no estado productivo (NK8.4bis).
            candidatas = [p for p in objetivo.iterdir() if p.name != "bitacora.md"]
        else:
            candidatas = list(objetivo.iterdir())
        for entrada in candidatas:
            if entrada.is_dir():
                # Un subdirectorio sólo es productivo si contiene artefactos
                # (`aventuras/<aid>/meta.json`); los demás son estructurales.
                if fila.dir_rel == "aventuras" and any(
                    hijo.is_file() for hijo in entrada.iterdir()
                ):
                    return True
                continue
            if fila.dir_rel == "" and entrada.name in (
                FICHERO_TURNO_PENDIENTE,
                FICHERO_TRANSICION_PENDIENTE,
            ):
                continue  # ya comprobados en P2/P3
            if entrada.name == FICHERO_ESTADO:
                continue  # ya comprobado en P1
            if fila.dir_rel == "" and entrada.name == "meta.json":
                continue  # registro de la campaña: PERMITIDO en clase A (NK12.3)
            if not _entrada_autoritativa_por_tipo(fila.tipo, entrada):
                continue
            return True
    return False


def _meta_valido(raiz_storage: Path, campaña_id: str) -> bool:
    """¿La campaña está registrada y su `meta.json` es válido? (P8, NK12.3).

    Se valida contra el contrato de R1-01 (`Campaña`), que incluye el gate de
    `version_schema` y la coherencia `id == nombre del directorio`.
    """
    from dm_agent.esquemas.campana import Campaña

    meta = Path(raiz_storage) / SUBDIR_CAMPAÑAS / campaña_id / "meta.json"
    if not meta.is_file():
        return False
    try:
        contenido = json.loads(meta.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return False
    try:
        campaña = Campaña.model_validate(contenido)
    except ValueError:
        return False
    return campaña.id == campaña_id
