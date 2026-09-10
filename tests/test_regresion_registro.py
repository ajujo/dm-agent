"""Tests para scripts/_regreso/registro.py — registro append-only con carga estricta.

Qué protege: la integridad de linea_base.jsonl y retiradas.jsonl.
Qué NO protege: que el contenido sea semánticamente correcto (eso es I-6).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts._regreso.registro import LineaBaseIleal, Registro


class TestRegistroAppend:
    """El registro debe ser append-only con O_EXCL."""

    def test_apendix_crea_fichero(self, tmp_path: Path) -> None:
        ruta = tmp_path / "linea_base.jsonl"
        reg = Registro(ruta)
        reg.apendix(
            {
                "id": "test_a",
                "n_comprobaciones": 1,
                "n_aserciones": 1,
                "n_raises": 0,
                "n_llamadas_helper": 0,
                "n_parametros": 0,
            }
        )
        assert ruta.exists()
        lineas = ruta.read_text().strip().split("\n")
        assert len(lineas) == 1
        datos = json.loads(lineas[0])
        assert datos["id"] == "test_a"

    def test_apendix_no_sobrescribe(self, tmp_path: Path) -> None:
        ruta = tmp_path / "linea_base.jsonl"
        reg = Registro(ruta)
        reg.apendix(
            {
                "id": "test_a",
                "n_comprobaciones": 1,
                "n_aserciones": 1,
                "n_raises": 0,
                "n_llamadas_helper": 0,
                "n_parametros": 0,
            }
        )
        reg.apendix(
            {
                "id": "test_b",
                "n_comprobaciones": 2,
                "n_aserciones": 2,
                "n_raises": 0,
                "n_llamadas_helper": 0,
                "n_parametros": 0,
            }
        )
        lineas = ruta.read_text().strip().split("\n")
        assert len(lineas) == 2
        assert json.loads(lineas[0])["id"] == "test_a"
        assert json.loads(lineas[1])["id"] == "test_b"

    def test_apendix_fichero_existente_no_pisa(self, tmp_path: Path) -> None:
        """Si el fichero ya existe con contenido, apendix no lo sobrescribe."""
        ruta = tmp_path / "linea_base.jsonl"
        linea = json.dumps(
            {
                "id": "test_a",
                "n_comprobaciones": 1,
                "n_aserciones": 1,
                "n_raises": 0,
                "n_llamadas_helper": 0,
                "n_parametros": 0,
            }
        )
        ruta.write_text(linea + "\n")
        reg = Registro(ruta)
        reg.apendix(
            {
                "id": "test_b",
                "n_comprobaciones": 2,
                "n_aserciones": 2,
                "n_raises": 0,
                "n_llamadas_helper": 0,
                "n_parametros": 0,
            }
        )
        lineas = ruta.read_text().strip().split("\n")
        assert len(lineas) == 2
        assert json.loads(lineas[0])["id"] == "test_a"
        assert json.loads(lineas[1])["id"] == "test_b"


class TestRegistroCargaEstricta:
    """La carga debe ser estricta: cualquier error aborta con LineaBaseIleal."""

    def test_carga_linea_truncada(self, tmp_path: Path) -> None:
        ruta = tmp_path / "linea_base.jsonl"
        # Primera línea válida, segunda truncada a mitad del JSON
        l1 = json.dumps(
            {
                "id": "test_a",
                "n_comprobaciones": 1,
                "n_aserciones": 1,
                "n_raises": 0,
                "n_llamadas_helper": 0,
                "n_parametros": 0,
            }
        )
        ruta.write_text(l1 + '\n{"id": "test_b", "n_comp\n')
        reg = Registro(ruta)
        with pytest.raises(LineaBaseIleal, match="truncada|corrupta|no parsea"):
            reg.cargar()

    def test_carga_id_duplicado(self, tmp_path: Path) -> None:
        ruta = tmp_path / "linea_base.jsonl"
        linea = json.dumps(
            {
                "id": "test_a",
                "n_comprobaciones": 1,
                "n_aserciones": 1,
                "n_raises": 0,
                "n_llamadas_helper": 0,
                "n_parametros": 0,
            }
        )
        ruta.write_text(linea + "\n" + linea + "\n")
        reg = Registro(ruta)
        with pytest.raises(LineaBaseIleal, match="duplicad"):
            reg.cargar()

    def test_carga_esquema_invalido(self, tmp_path: Path) -> None:
        ruta = tmp_path / "linea_base.jsonl"
        # Falta n_comprobaciones y otras claves obligatorias
        ruta.write_text(json.dumps({"id": "test_a"}) + "\n")
        reg = Registro(ruta)
        with pytest.raises(LineaBaseIleal, match="esquema|faltan"):
            reg.cargar()

    def test_carga_numero_lineas_no_coincide(self, tmp_path: Path) -> None:
        """n(líneas no vacías) debe ser == n(entradas parseadas)."""
        ruta = tmp_path / "linea_base.jsonl"
        linea = json.dumps({"id": "test_a", "n_comprobaciones": 1})
        # Dos líneas de texto, pero la segunda es JSON inválido
        ruta.write_text(linea + "\n{invalido\n")
        reg = Registro(ruta)
        with pytest.raises(LineaBaseIleal):
            reg.cargar()

    def test_carga_fichero_ausente(self, tmp_path: Path) -> None:
        ruta = tmp_path / "no_existe.jsonl"
        reg = Registro(ruta)
        with pytest.raises(LineaBaseIleal):
            reg.cargar()

    def test_carga_valida(self, tmp_path: Path) -> None:
        ruta = tmp_path / "linea_base.jsonl"
        l1 = json.dumps(
            {
                "id": "test_a",
                "n_comprobaciones": 1,
                "n_aserciones": 1,
                "n_raises": 0,
                "n_llamadas_helper": 0,
                "n_parametros": 0,
            }
        )
        l2 = json.dumps(
            {
                "id": "test_b",
                "n_comprobaciones": 2,
                "n_aserciones": 2,
                "n_raises": 0,
                "n_llamadas_helper": 0,
                "n_parametros": 1,
            }
        )
        ruta.write_text(l1 + "\n" + l2 + "\n")
        reg = Registro(ruta)
        entradas = reg.cargar()
        assert len(entradas) == 2
        assert entradas[0]["id"] == "test_a"
        assert entradas[1]["id"] == "test_b"

    def test_carga_fichero_vacio(self, tmp_path: Path) -> None:
        ruta = tmp_path / "linea_base.jsonl"
        ruta.write_text("")
        reg = Registro(ruta)
        entradas = reg.cargar()
        assert len(entradas) == 0
