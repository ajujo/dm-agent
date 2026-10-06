"""Guarda W0/G1: el compendio declara fuente, versión, licencia y atribución.

Gate de R3-01 (Wave 0 del plan R3). Antes de materializar ningún hecho SRD
(Wave 2), el repositorio debe documentar la identidad de la fuente (SRD 5.2.1),
la licencia (CC-BY-4.0) y la atribución exigida por H2. Estas comprobaciones son
la red que impide avanzar sin ese contrato legal; **no** materializan catálogo
(eso es W1/W2) y **no** dependen de que existan entradas de clase/especie/
trasfondo.

La identidad de fuente viaja a nivel de catálogo (`Catalogo.fuente`, W1/W2): W0
solo fija aquí la evidencia documental de la que ese metadata toma su valor.
"""

from __future__ import annotations

from pathlib import Path

#: Raíz del repositorio derivada del propio fichero de test, nunca de `cwd`.
REPO = Path(__file__).resolve().parents[1]
COMPENDIO = REPO / "compendio"


def _leer_artefacto(ruta: Path) -> str:
    """Lee un artefacto de licencia exigiendo que exista y no esté vacío.

    El aserto de montaje es deliberado: sin él, un `read_text` sobre una ruta
    inexistente lanzaría `FileNotFoundError` y el fallo se leería como error de
    test, no como el gate que es. Aquí el fallo dice qué artefacto falta.
    """
    assert ruta.is_file(), f"falta el artefacto de licencia/fuente: {ruta}"
    texto = ruta.read_text(encoding="utf-8")
    assert texto.strip(), f"el artefacto de licencia/fuente no puede estar vacío: {ruta}"
    return texto


def test_license_file_exists_nonempty_and_declares_cc_by_4_0() -> None:
    """`compendio/LICENSE` es el texto legal CC-BY-4.0, no un placeholder."""
    texto = _leer_artefacto(COMPENDIO / "LICENSE")
    assert "Creative Commons Attribution 4.0" in texto
    assert "CC-BY-4.0" in texto


def test_attribution_records_source_version_and_license() -> None:
    """`compendio/ATTRIBUTION.md` identifica fuente, versión y licencia."""
    texto = _leer_artefacto(COMPENDIO / "ATTRIBUTION.md")
    assert "SRD 5.2.1" in texto
    assert "Wizards of the Coast" in texto
    assert "CC-BY-4.0" in texto


def test_srd_readme_declares_version_and_license() -> None:
    """`compendio/srd_5.2.1/README.md` declara versión y licencia de la fuente."""
    texto = _leer_artefacto(COMPENDIO / "srd_5.2.1" / "README.md")
    assert "5.2.1" in texto
    assert "CC-BY-4.0" in texto
