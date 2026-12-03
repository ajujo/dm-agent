"""Resolución segura de variables de entorno y claves API locales.

Lee primero desde ``os.environ`` y, como fallback, desde un fichero ``.env`` en
la raíz del repositorio (ignorado por ``.gitignore``), sin modificar
``os.environ`` ni exponer valores secretos en logs o excepciones.
"""

from __future__ import annotations

import os
from pathlib import Path

_RAIZ_POR_DEFECTO = Path(__file__).resolve().parents[3]


def _quitar_comillas(valor: str) -> str:
    """Elimina un par de comillas simples o dobles envolventes si coinciden."""
    if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in {"'", '"'}:
        return valor[1:-1]
    return valor


def leer_dotenv(ruta_env: Path | None = None) -> dict[str, str]:
    """Parsea un fichero ``.env`` plano sin mutar ``os.environ``.

    Ignora líneas vacías, comentarios ``#`` y prefijos ``export ``. Si el fichero
    no existe, devuelve un diccionario vacío.
    """
    ruta = ruta_env if ruta_env is not None else (_RAIZ_POR_DEFECTO / ".env")
    if not ruta.is_file():
        return {}

    variables: dict[str, str] = {}
    for linea_raw in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea_raw.strip()
        if not linea or linea.startswith("#"):
            continue
        if linea.startswith("export "):
            linea = linea[7:].strip()
        clave, sep, valor = linea.partition("=")
        if not sep:
            continue
        clave = clave.strip()
        if not clave:
            continue
        valor_limpio = _quitar_comillas(valor.strip())
        variables[clave] = valor_limpio
    return variables


def resolver_api_key(nombre_var: str | None, *, ruta_env: Path | None = None) -> str | None:
    """Resuelve una clave API desde ``os.environ`` o fallback ``.env``.

    No sobrescribe ``os.environ``. Devuelve ``None`` si la variable no está
    definida o está vacía.
    """
    if not nombre_var:
        return None

    valor_entorno = os.environ.get(nombre_var)
    if valor_entorno is not None:
        valor_limpio = valor_entorno.strip()
        if valor_limpio:
            return valor_limpio

    variables_dotenv = leer_dotenv(ruta_env)
    valor_archivo = variables_dotenv.get(nombre_var)
    if valor_archivo is not None:
        valor_limpio = valor_archivo.strip()
        if valor_limpio:
            return valor_limpio

    return None
