"""Baseline congelado de R1-05 (W0a del PLAN aprobado).

Congela el punto de partida de la implementación de R1-05: al abrir la fase, el
árbol **no contiene todavía** ninguno de los símbolos del kernel canónico
(`doc/specs/2026-09-22-r1-05-kernel-normativo.md`). Este test sólo **lee y
aserta**; no ejercita producto nuevo ni toca disco.

Propósito (PLAN R1-05, W0a): dar un punto de comparación reproducible para toda la
fase. Si al implementar una wave temprana apareciera uno de estos símbolos antes de
su wave, o si el inventario cambiara por accidente, este test lo delata.

Regla de actualización: cada símbolo sale de este inventario **en la wave que lo
introduce**, y sólo entonces. No se añaden símbolos "por si acaso".

Determinismo e in-process (I-3 del repo): el escaneo es un recorrido de ficheros con
`pathlib` en el propio proceso. **No** se usa `subprocess`/`Popen` ni ningún marcador
de supresión, porque `scripts/_regreso/supresion.py` los prohíbe en `tests/**`.

Autoridad: PLAN `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`
(W0a) + kernel canónico R1-05. La SPEC v9 es histórica y no se usa.
"""

from __future__ import annotations

from pathlib import Path

import pytest

#: Raíz del paquete de producto, relativa a este fichero (`tests/`).
_SRC = Path(__file__).resolve().parents[1] / "src" / "dm_agent"

#: Símbolos del kernel R1-05 que, en la apertura de la fase (W0a), **no** existen
#: todavía en `src/`. Inventario tomado del RECON de implementación
#: (`.scratch/r1-05-plan/RECON-IMPLEMENTACION-R1-05.md` §1.2) y verificado contra el
#: árbol en el HEAD de W0a. Cada nombre se retira del inventario en la wave del PLAN
#: que lo introduce (W1a/W1b schemas, W3 validar_U/clasificadores, W4 coordinator,
#: W8b capacidad, etc.).
SIMBOLOS_R1_05_AUSENTES = (
    # W1b — `U` y efectos durables
    "TurnoPendiente",
    "turno_pendiente",
    "EfectoPersistido",
    "effect_seq",
    "fase_ejecucion",
    "FaseEjecucion",
    "replay_envelope",
    # W3 — ancla e identidad (`ConfirmedPrefix` salió en W1a, que lo introdujo)
    "NAMESPACE_R1_05",
    # W3 / W4 — validación, clasificación, recovery
    "validar_U",
    "atribuir_tail",
    # W1b / W2b — testigo de storage
    "TestigoStorage",
    "inventario_productivo",
    # W2b — clasificación de storage
    "clasificacion_storage",
    # W8a / W8b — FASE 0 y capacidad
    "validar_argumentos_herramienta",
)


def _ficheros_fuente() -> list[Path]:
    """Ficheros `.py` de `src/dm_agent/**`, ordenados y sin `__pycache__`."""
    return sorted(ruta for ruta in _SRC.rglob("*.py") if "__pycache__" not in ruta.parts)


def _buscar_en_src(simbolo: str) -> list[str]:
    """Ficheros de `src/dm_agent/**` que contienen `simbolo`, en ruta relativa.

    Sólo lectura, in-process: lee cada `.py` como texto y busca la subcadena exacta.
    No importa ni ejecuta el paquete.
    """
    coincidencias: list[str] = []
    for ruta in _ficheros_fuente():
        try:
            contenido = ruta.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if simbolo in contenido:
            coincidencias.append(str(ruta.relative_to(_SRC)))
    return coincidencias


@pytest.mark.parametrize("simbolo", SIMBOLOS_R1_05_AUSENTES)
def test_simbolo_r1_05_todavia_ausente_en_el_arbol(simbolo: str) -> None:
    """Cada símbolo del kernel R1-05 sigue ausente de `src/` al abrir la fase.

    Cuando la wave que introduce el símbolo se implemente, esta entrada se retira del
    inventario (no se "actualiza" la aserción a `True`): el test es el registro de lo
    que aún **no** existe.
    """
    encontrados = _buscar_en_src(simbolo)
    assert encontrados == [], (
        f"{simbolo!r} ya aparece en src/ antes de su wave: {encontrados}. "
        "El baseline de W0a ha dejado de describir el árbol."
    )


def test_el_paquete_de_producto_existe() -> None:
    """Guardia trivial: el inventario apunta a un árbol real (no a una ruta muerta).

    Sin esto, un `_SRC` mal resuelto haría pasar el inventario por vacío.
    """
    assert _SRC.is_dir(), f"no existe el paquete de producto en {_SRC}"
    assert (_SRC / "__init__.py").is_file()
