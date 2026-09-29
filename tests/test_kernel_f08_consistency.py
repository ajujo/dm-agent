"""R1-05 F-08 — audit de coherencia normativa (F3 fase multi-round; F4 singular stale).

Estos tests NO ejecutan producto: leen los documentos de autoridad y fallan si una
corrección F-08 se revierte.

- **F3**: la fila H17 del kernel debe fijar `fase PRODUCIENDO` para «batch #1 completo,
  esperando la respuesta LLM #2»; `EN_ESPERA_DE_TOOL` exige un `ToolCall` pendiente
  (NK3-ter / K-A.1 fila 7). Si H17 vuelve al valor contradictorio ⇒ ROJO (sensibilidad S6).
- **F4**: ningún documento normativo (kernel/PLAN) puede reintroducir el campo singular
  `tool_batch` fuera de una nota histórica explícita («campo singular», «no existe»).
"""

from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
KERNEL = RAIZ / "doc" / "specs" / "2026-09-22-r1-05-kernel-normativo.md"
PLAN = RAIZ / "doc" / "plans" / "2026-09-23-r1-05-checkpoint-autosave-coherente.md"

#: Singular `tool_batch` (no casa `tool_batches`).
_SINGULAR = re.compile(r"\btool_batch\b")


def _kernel_line(prefix: str) -> str:
    for linea in KERNEL.read_text(encoding="utf-8").splitlines():
        if linea.startswith(prefix):
            return linea
    raise AssertionError(f"no se encontró la fila del kernel que empieza por {prefix!r}")


def test_f3_h17_fija_produciendo() -> None:
    """F3: la celda de forma durable de H17 fija `PRODUCIENDO`, no `EN_ESPERA_DE_TOOL`."""
    h17 = _kernel_line("| **H17** |")
    celdas = [c.strip() for c in h17.strip().strip("|").split("|")]
    forma = celdas[2]
    assert "fase `PRODUCIENDO`" in forma, f"H17 debe fijar fase PRODUCIENDO: {forma}"
    assert "fase `EN_ESPERA_DE_TOOL`" not in forma, (
        f"H17 no puede fijar EN_ESPERA_DE_TOOL sin ToolCall pendiente (NK3-ter/K-A.1): {forma}"
    )


def test_f3_nk3ter_y_ka1_coherentes() -> None:
    """NK3-ter y K-A.1 fila 7 son la autoridad de fase; H17 debe casar con ellas."""
    nk3ter = _kernel_line("| `NORMAL` | `PREPARANDO` |")
    assert "EN_ESPERA_DE_TOOL" in nk3ter and "PRODUCIENDO" in nk3ter
    # K-A.1 fila 7: «NORMAL en PRODUCIENDO (bucle del modelo)».
    fila7 = next(
        linea
        for linea in KERNEL.read_text(encoding="utf-8").splitlines()
        if "NORMAL` en `PRODUCIENDO` (bucle del modelo)" in linea
    )
    assert "fase_ejecucion == PRODUCIENDO" in fila7


def test_f4_sin_singular_stale_en_kernel_y_plan() -> None:
    """F4: el singular `tool_batch` solo aparece en notas históricas explícitas."""
    for ruta in (KERNEL, PLAN):
        for numero, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), start=1):
            if _SINGULAR.search(linea):
                assert "singular" in linea.lower(), (
                    f"{ruta.name}:{numero} reintroduce `tool_batch` singular stale: {linea}"
                )
