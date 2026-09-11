"""Registro append-only con carga estricta para la línea base de regresión.

Qué protege: integridad de linea_base.jsonl y retiradas.jsonl — una línea
truncada o un id duplicado abortan la carga, no se omiten en silencio.
Qué NO protege: que el contenido sea semánticamente correcto (eso es I-6).

No reutiliza RegistroEventosEstado: su _lineas_crudas() omite líneas ilegibles
(una virtud en log de campaña, un agujero en contrato), y su ruta está fijada
a campañas/<cid>/eventos.jsonl. Lo único que se reutiliza es el patrón
(append-only, O_EXCL, fsync, dedupe por id).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from scripts._regreso.descubrimiento import METRICAS


class LineaBaseIleal(Exception):
    """La línea base no parsea estrictamente, tiene ids duplicados o esquema inválido."""


# Claves obligatorias en cada entrada de la línea base: ``id`` + las métricas
# canónicas, derivadas de la fuente única ``descubrimiento.METRICAS`` (Data
# Clump: una sola definicion para las cinco metricas que recorren el contrato).
_CLAVES_OBLIGATORIAS: frozenset[str] = frozenset({"id", *METRICAS})


class Registro:
    """Registro JSONL append-only con carga estricta.

    Uso típico::

        reg = Registro(Path("tests/_regreso/linea_base.jsonl"))
        entradas = reg.cargar()          # lista[dict], aborta si es ilegal
        reg.apendix({"id": "mod.py::test_x", ...})  # solo añade, O_EXCL
    """

    def __init__(self, ruta: Path) -> None:
        self._ruta = ruta

    @property
    def ruta(self) -> Path:
        return self._ruta

    def apendix(self, entrada: dict[str, Any]) -> None:
        """Añade una entrada al registro. Abre con O_APPEND|O_CREAT (no O_EXCL
        para append; O_EXCL se usa solo para crear el fichero la primera vez)."""
        if not self._ruta.exists():
            # Primera creación: O_EXCL garantiza que no pisamos un fichero existente.
            fd = os.open(self._ruta, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
        with open(self._ruta, "a", encoding="utf-8") as f:
            f.write(json.dumps(entrada, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def cargar(self) -> list[dict[str, Any]]:
        """Carga estricta: json.loads por línea; cualquier error, id duplicado o
        esquema inválido aborta con LineaBaseIleal. Verifica n(líneas no vacías)
        == n(entradas parseadas)."""
        if not self._ruta.exists():
            raise LineaBaseIleal(f"La línea base no existe: {self._ruta}")

        texto = self._ruta.read_text(encoding="utf-8")
        lineas_no_vacias = [ln for ln in texto.split("\n") if ln.strip()]

        entradas: list[dict[str, Any]] = []
        ids_vistos: set[str] = set()

        for i, linea in enumerate(lineas_no_vacias, start=1):
            try:
                obj = json.loads(linea)
            except json.JSONDecodeError as e:
                raise LineaBaseIleal(
                    f"Línea {i} no parsea como JSON (truncada o corrupta): {e}"
                ) from e

            if not isinstance(obj, dict):
                raise LineaBaseIleal(
                    f"Línea {i}: se esperaba un objeto JSON, got {type(obj).__name__}"
                )

            # Esquema: claves obligatorias presentes.
            faltantes = _CLAVES_OBLIGATORIAS - obj.keys()
            if faltantes:
                raise LineaBaseIleal(
                    f"Línea {i}: esquema inválido, faltan claves: {sorted(faltantes)}"
                )

            # Id duplicado.
            eid = obj["id"]
            if not isinstance(eid, str) or not eid:
                raise LineaBaseIleal(f"Línea {i}: 'id' debe ser un string no vacío")
            if eid in ids_vistos:
                raise LineaBaseIleal(f"Línea {i}: id duplicado '{eid}'")
            ids_vistos.add(eid)

            # Tipos de métricas.
            for clave in (
                "n_comprobaciones",
                "n_aserciones",
                "n_raises",
                "n_llamadas_helper",
                "n_parametros",
            ):
                v = obj[clave]
                if not isinstance(v, int) or v < 0:
                    raise LineaBaseIleal(f"Línea {i}: '{clave}' debe ser un entero ≥ 0, got {v!r}")

            entradas.append(obj)

        # Verificación de recuento.
        if len(lineas_no_vacias) != len(entradas):
            raise LineaBaseIleal(
                f"n(líneas no vacías)={len(lineas_no_vacias)} != n(parseadas)={len(entradas)}"
            )

        return entradas
