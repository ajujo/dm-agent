"""Conformidad R1-06 (G1-G13) — matriz criterio → test de la suite R1-06.

Wave W7 del PLAN aprobado (`doc/plans/2026-10-01-r1-06-recuperacion-migracion-storage-legacy.md`,
§9): «Test-gap mapping (G1-G13 → owner)». Este módulo es **sólo la matriz de conformidad**: no
re-ejecuta los tests referenciados (la suite completa ya los ejecuta). Su carga útil es doble:

1. ``test_matriz_cubre_exactamente_g1_a_g13`` — el conjunto de criterios es exactamente G1-G13.
2. ``test_cada_criterio_apunta_a_un_test_existente`` — cada nodeid referenciado existe de verdad
   en el árbol (fichero + función), de modo que renombrar o borrar un test rompe la conformidad
   en vez de dejar una referencia muerta.

G3 (reconciliación L4/L5) quedó **BLOCKED** en la primera conformance W7 por el finding W7-F1.
Tras la corrección del owner W2/W5 (commit ``038c186``) referencia el primitive W3 **y** la
integración productiva (`test_w7f1_l4_fresh_cli_transforma_m_v2`), por lo que ya no hay criterio
sin camino productivo.

Base: ``038c1860869a275517bd0b03a5f9aac41f0f2b12``. Evidencia:
``.scratch/r1-06-impl/w7/CONFORMANCE-MATRIX-R1-06-FINAL.md``.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Criterio:
    """Un criterio Gx de R1-06 y los nodeids de la suite que lo cubren."""

    descripcion: str
    tests: tuple[str, ...]


# Matriz G1-G13 -> nodeid(s). Nodeids en formato ``ruta::funcion`` (sin parámetros).
CONFORMIDAD: dict[str, Criterio] = {
    "G1": Criterio(
        "registro L3: `eventos.jsonl` inmutable + `meta.json` adoptado",
        (
            "tests/test_migracion_r1_06.py::test_w2a_l3_adoption_happy",
            "tests/test_migracion_r1_06.py::test_w2a_zero_event_bytes_size_sha256",
            "tests/test_migracion_r1_06.py::test_w2a_zero_event_absent_stays_absent",
        ),
    ),
    "G2": Criterio(
        "backup reusable: manifest VERIFIED + restore a temp + ENOSPC",
        (
            "tests/test_backup_r1_06.py::test_restore_a_temp_reproduce_y_reverifica",
            "tests/test_backup_r1_06.py::test_enospc_falla_cerrado_y_source_intacto",
        ),
    ),
    "G3": Criterio(
        "reconciliación L4/L5 por evidencia + fail-closed (primitivo + integración producto)",
        (
            "tests/test_migracion_transforms_r1_06.py::test_v1_happy_publishes_form",
            "tests/test_migracion_transforms_r1_06.py::test_frontera_unknown_blocks_candidate",
            "tests/test_migracion_transforms_r1_06.py::test_l3_no_m_recovery_required",
            "tests/test_migracion_r1_06.py::test_w7f1_l4_fresh_cli_transforma_m_v2",
        ),
    ),
    "G4": Criterio(
        "reconciliación clase B: `M` reconciliado o fail-closed (sin `M` vacío)",
        (
            "tests/test_arranque_reconciliacion_r1_06.py::test_l3_insuficiente_migration_required_sin_writes",
            "tests/test_arranque_reconciliacion_r1_06.py::test_meta_adoptado_m_ausente_no_fabrica_m",
        ),
    ),
    "G5": Criterio(
        "E2E recuperación producto: kill → continue exacto",
        (
            "tests/test_e2e_crash_matrix.py::test_w13_n1_normal_s_pre_effect",
            "tests/test_migracion_interrumpida_r1_06.py::test_hardkill_post_backup_resume_completa",
        ),
    ),
    "G6": Criterio(
        "retirada `Sesion.ultima`: sin `mtime` en current",
        ("tests/test_retiro_fallbacks_r1_06.py::test_fb1_continuar_usa_m_sesion_id_no_mtime",),
    ),
    "G7": Criterio(
        "retirada `campaña_activa`: selector S1 gana; legacy no sobreescribe",
        (
            "tests/test_retiro_fallbacks_r1_06.py::test_fb2_campana_activa_no_decide_el_arranque",
            "tests/test_migracion_r1_06.py::test_w2c_campana_activa_no_autoridad",
        ),
    ),
    "G8": Criterio(
        "migración interrumpida: resume exactly-once + mixed-schema",
        (
            "tests/test_migracion_interrumpida_r1_06.py::test_hardkill_post_backup_resume_completa",
            "tests/test_migracion_interrumpida_r1_06.py::test_matriz_tabla_fase_artefacto",
            "tests/test_migracion_interrumpida_r1_06.py::test_w7f1_hardkill_publicacion_m_legacy_resume",
        ),
    ),
    "G9": Criterio(
        "aislamiento cross-campaña + selector aislado",
        (
            "tests/test_migracion_r1_06.py::test_w2c_selector_isolation_migrate_a_keeps_b",
            "tests/test_migracion_interrumpida_r1_06.py::test_aislamiento_migrar_a_no_toca_b",
        ),
    ),
    "G10": Criterio(
        "consumo/restore backups: verificado/restaurable",
        (
            "tests/test_backup_r1_06.py::test_verificar_backup_marca_verificado_y_es_idempotente",
            "tests/test_backup_r1_06.py::test_restore_verification_es_load_bearing",
        ),
    ),
    "G11": Criterio(
        "marcador/versión migrada: idempotencia multi-fichero",
        (
            "tests/test_migracion_r1_06.py::test_w2a_idempotent_retry",
            "tests/test_migracion_interrumpida_r1_06.py::test_resume_idempotente_bytes_estables",
        ),
    ),
    "G12": Criterio(
        "`meta.json` corrupto: reparación/fail-closed",
        (
            "tests/test_migracion_r1_06.py::test_w2a_conflicting_meta_fail_closed",
            "tests/test_migracion_transforms_r1_06.py::test_corrupt_m_no_overwrite",
        ),
    ),
    "G13": Criterio(
        "política/UX reanudación: entry point + mensaje + acción",
        (
            "tests/test_migracion_r1_06.py::test_w2b_cli_reaches_unregistered_legacy",
            "tests/test_arranque_reconciliacion_r1_06.py::test_cli_target_legacy_no_registrado_returns_2_sin_traceback",
        ),
    ),
}

_ESPERADOS = {f"G{i}" for i in range(1, 14)}


def _nombres_de_funciones(ruta: Path) -> set[str]:
    """Devuelve los nombres de funciones de nivel superior definidos en ``ruta``."""
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    nombres: set[str] = set()
    for nodo in arbol.body:
        if isinstance(nodo, ast.FunctionDef | ast.AsyncFunctionDef):
            nombres.add(nodo.name)
    return nombres


def _existe_nodeid(nodeid: str, cache: dict[Path, set[str]]) -> bool:
    """True si ``ruta::func`` referencia un test existente en el árbol."""
    ruta_txt, _, funcion = nodeid.partition("::")
    if not funcion:
        return False
    funcion = funcion.split("[", 1)[0]
    ruta = RAIZ / ruta_txt
    if ruta not in cache:
        if not ruta.is_file():
            cache[ruta] = set()
        else:
            cache[ruta] = _nombres_de_funciones(ruta)
    return funcion in cache[ruta]


def test_matriz_cubre_exactamente_g1_a_g13() -> None:
    """Los criterios de la matriz son exactamente los G1-G13 del PLAN §9."""
    assert set(CONFORMIDAD) == _ESPERADOS


@pytest.mark.parametrize("criterio", sorted(CONFORMIDAD))
def test_cada_criterio_tiene_descripcion_y_tests(criterio: str) -> None:
    """Ningún criterio queda sin descripción ni sin al menos un test."""
    entrada = CONFORMIDAD[criterio]
    assert entrada.descripcion.strip(), f"{criterio} sin descripción"
    assert entrada.tests, f"{criterio} sin tests referenciados"


@pytest.mark.parametrize("criterio", sorted(CONFORMIDAD))
def test_cada_criterio_apunta_a_un_test_existente(criterio: str) -> None:
    """Cada nodeid referenciado existe (fichero + función) en el árbol real."""
    cache: dict[Path, set[str]] = {}
    faltantes = [
        nodeid for nodeid in CONFORMIDAD[criterio].tests if not _existe_nodeid(nodeid, cache)
    ]
    assert not faltantes, f"{criterio} apunta a tests inexistentes: {faltantes}"


def test_ningun_nodeid_referenciado_es_duplicado_dentro_de_un_criterio() -> None:
    """Un criterio no lista dos veces el mismo test."""
    for criterio, entrada in CONFORMIDAD.items():
        assert len(set(entrada.tests)) == len(entrada.tests), f"{criterio} duplica nodeids"


def test_g3_tiene_integracion_productiva_y_primitivo() -> None:
    """G3 (W7-F1) exige primitive W3 **y** camino productivo, no sólo el primitive."""
    tests = CONFORMIDAD["G3"].tests
    assert any("migracion_transforms" in n for n in tests), "G3 sin primitive W3"
    assert any("migracion_r1_06" in n for n in tests), "G3 sin integración productiva"
