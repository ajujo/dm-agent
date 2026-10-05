"""R1-04 §5.2, §5.3, §6.1, §6.2 — el resolver de precedencia de campaña (W3).

Tras **R1-06 W6** la precedencia es:

    --campaña (explícita)  >  selección persistida  >  ERROR

El fallback legacy `campaña_activa` se **retira** de esta resolución; `campaña_activa` queda
sólo como evidencia de migración (W1), nunca como autoridad. La **regla de oro** (D-5, §5.3)
sigue: una fuente de mayor precedencia que **existe** pero es **inválida** produce error
temprano y accionable; **nunca** cae a una fuente inferior.

El resolver es **puro**: no imprime, no escribe, no emite eventos, no crea
`seleccion_campana.json`, no repara `meta.json` y no toca `config/proyecto.json`. Devuelve
un resultado **etiquetado** (`ResultadoResolucion`, con `campaña_id` y `via`) para que el
borde de arranque (W4) sepa la vía sin releer la selección. El `None` de «ninguna» lo
convierte en error el llamador (§5.2.1 / R1-06 W6), no el resolver.

Un `tmp_path` es siempre la raíz (`raiz_storage`) y la raíz del `GestorEstado`
(AGENTS.md §16: nunca `storage/`).
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from dm_agent.esquemas import Campaña
from dm_agent.esquemas.seleccion_campana import CampañaSeleccionada
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.estado.resolucion_campana import (
    ResultadoResolucion,
    resolver_campaña,
    validar_registrada,
)
from dm_agent.estado.seleccion import ErrorResolucionCampaña, ErrorSeleccionInvalida

REGISTRADA = "campana_registrada"
OTRA_REGISTRADA = "campana_otra"
LEGACY = "campana_legacy"
CORRUPTA = "campana_corrupta"


# -- montajes ------------------------------------------------------------------


def _gestor(tmp_path: Path) -> GestorEstado:
    return GestorEstado(tmp_path)


def _registrar(gestor: GestorEstado, campaña_id: str) -> Path:
    """Monta una campaña **registrada**: `meta.json` válido por el escritor sin auditoría."""
    campaña = Campaña(id=campaña_id, nombre=f"Campaña {campaña_id}")
    return gestor.escribir_meta_por_texto(campaña_id, texto_meta_persistido(campaña))


def _montar_legacy(gestor: GestorEstado, campaña_id: str) -> Path:
    """Monta una campaña **legacy**: directorio sin `meta.json` (estado real de `storage/`)."""
    (gestor.ruta_campaña(campaña_id) / "fichas").mkdir(parents=True)
    return gestor.ruta_campaña(campaña_id)


def _montar_corrupta(gestor: GestorEstado, campaña_id: str, texto: str = "{ no json") -> Path:
    """Monta una campaña **corrupta**: `meta.json` presente pero ilegible."""
    ruta = gestor.ruta_meta(campaña_id)
    ruta.parent.mkdir(parents=True)
    ruta.write_text(texto, encoding="utf-8")
    return ruta


def _persistir(raiz: Path, campaña_id: str) -> Path:
    """Escribe el artefacto de selección con un `campaña_id` dado (montaje de escenario)."""
    from dm_agent.estado.seleccion import guardar_seleccion_de_campaña

    return guardar_seleccion_de_campaña(raiz, CampañaSeleccionada(campaña_id=campaña_id))


def _persistir_crudo(raiz: Path, texto: str) -> Path:
    """Escribe un `seleccion_campana.json` con contenido arbitrario (para el caso ilegible)."""
    from dm_agent.estado.seleccion import ruta_seleccion

    ruta = ruta_seleccion(raiz)
    ruta.write_text(texto, encoding="utf-8")
    return ruta


def _foto(raiz: Path) -> dict[str, bytes]:
    """Huella de todos los ficheros del árbol (para probar cero escrituras)."""
    return {
        str(p.relative_to(raiz)): p.read_bytes() for p in sorted(raiz.rglob("*")) if p.is_file()
    }


# -- contrato del resultado ----------------------------------------------------


def test_el_resultado_es_etiquetado_y_congelado() -> None:
    """§6.1: el resultado lleva `(campaña_id, via)` y es inmutable."""
    resultado = ResultadoResolucion(campaña_id="x", via="explicita")

    assert resultado.campaña_id == "x"
    assert resultado.via == "explicita"
    with pytest.raises(FrozenInstanceError):
        resultado.campaña_id = "y"  # type: ignore[misc]


def test_el_via_es_un_vocabulario_cerrado(tmp_path: Path) -> None:
    """R1-06 W6: el vocabulario de `via` es exactamente {explicita, persistida, ninguna}.

    La vía `legacy` se **retiró**: no debe reaparecer.
    """
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    _registrar(gestor, OTRA_REGISTRADA)
    _persistir(tmp_path, OTRA_REGISTRADA)

    vias = {
        resolver_campaña(gestor, tmp_path, campaña_explicita=REGISTRADA).via,  # explicita
        resolver_campaña(gestor, tmp_path, campaña_explicita=None).via,  # persistida
    }
    tmp_ninguna = tmp_path / "ninguna"
    tmp_ninguna.mkdir()
    vias.add(resolver_campaña(_gestor(tmp_ninguna), tmp_ninguna, campaña_explicita=None).via)

    assert vias == {"explicita", "persistida", "ninguna"}


def test_el_resolver_no_acepta_proyecto() -> None:
    """R1-06 W6: el resolver ya **no** recibe `proyecto`; no hay fuente legacy que consultar.

    Es una garantía **estructural**: si reapareciera un parámetro de configuración, este test
    (o el `TypeError`) lo detectaría. La prueba behavioral de que `campaña_activa` se ignora
    está en `tests/test_retiro_fallbacks_r1_06.py` (nivel `SesionInteractiva`).
    """
    import inspect

    parametros = set(inspect.signature(resolver_campaña).parameters)
    assert "proyecto" not in parametros
    assert parametros == {"gestor", "raiz_storage", "campaña_explicita"}


# -- F1: campaña explícita -----------------------------------------------------


def test_explicita_registrada_valida_gana(tmp_path: Path) -> None:
    """F1: `--campaña <id registrada>` ⇒ via `explicita` con ese id."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)

    resultado = resolver_campaña(gestor, tmp_path, campaña_explicita=REGISTRADA)

    assert resultado == ResultadoResolucion(campaña_id=REGISTRADA, via="explicita")


def test_explicita_inexistente_es_error(tmp_path: Path) -> None:
    """F1: `--campaña` a un id cuyo directorio no existe ⇒ `ErrorResolucionCampaña`."""
    gestor = _gestor(tmp_path)

    with pytest.raises(ErrorResolucionCampaña, match="no encontrada"):
        resolver_campaña(gestor, tmp_path, campaña_explicita="no_existe")


def test_explicita_legacy_es_error_y_no_arranca(tmp_path: Path) -> None:
    """T-RES-8 / C-13: `--campaña <id legacy existente>` ⇒ error «no registrada» / «migración (R1-06)»."""
    gestor = _gestor(tmp_path)
    _montar_legacy(gestor, LEGACY)

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        resolver_campaña(gestor, tmp_path, campaña_explicita=LEGACY)

    mensaje = str(excinfo.value)
    assert "no registrada" in mensaje
    assert "migración (R1-06)" in mensaje


def test_explicita_corrupta_es_error(tmp_path: Path) -> None:
    """F1: `--campaña <id corrupta>` (dir con `meta.json` ilegible) ⇒ error, no arranca."""
    gestor = _gestor(tmp_path)
    _montar_corrupta(gestor, CORRUPTA)

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        resolver_campaña(gestor, tmp_path, campaña_explicita=CORRUPTA)

    assert "meta.json" in str(excinfo.value)


def test_explicita_con_meta_ilegible_por_so_es_error(tmp_path: Path, monkeypatch) -> None:
    """F1: `meta.json` presente pero **no legible** (E/S) ⇒ `ErrorResolucionCampaña`, no `OSError`."""
    gestor = _gestor(tmp_path)
    _montar_corrupta(gestor, CORRUPTA, "{}")
    original = Path.read_text

    def _read_text_que_falla(self: Path, *args, **kwargs):
        if self.name == "meta.json":
            raise PermissionError(f"meta.json sin permiso de lectura: {self}")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", _read_text_que_falla)

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        resolver_campaña(gestor, tmp_path, campaña_explicita=CORRUPTA)

    mensaje = str(excinfo.value)
    assert "meta.json" in mensaje
    assert "R1-05" in mensaje


# -- F2: selección persistida --------------------------------------------------


def test_persistida_valida_gana(tmp_path: Path) -> None:
    """F2: sin explícita, con selección válida ⇒ via `persistida` con ese id."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    _persistir(tmp_path, REGISTRADA)

    resultado = resolver_campaña(gestor, tmp_path, campaña_explicita=None)

    assert resultado == ResultadoResolucion(campaña_id=REGISTRADA, via="persistida")


def test_persistida_corrupta_es_error_sin_fallback(tmp_path: Path) -> None:
    """F2: selección persistida no-JSON ⇒ `ErrorSeleccionInvalida`, nunca a otra fuente."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    _persistir_crudo(tmp_path, "{ esto no es JSON")

    with pytest.raises(ErrorSeleccionInvalida):
        resolver_campaña(gestor, tmp_path, campaña_explicita=None)


def test_persistida_apunta_a_inexistente_es_error(tmp_path: Path) -> None:
    """F2: selección válida que apunta a una campaña inexistente ⇒ error, no fallback."""
    gestor = _gestor(tmp_path)
    _persistir(tmp_path, "no_existe")

    with pytest.raises(ErrorResolucionCampaña, match="no encontrada"):
        resolver_campaña(gestor, tmp_path, campaña_explicita=None)


def test_persistida_apunta_a_legacy_es_error(tmp_path: Path) -> None:
    """F2 / T-RES-4: selección válida que apunta a legacy ⇒ error, no fallback."""
    gestor = _gestor(tmp_path)
    _montar_legacy(gestor, LEGACY)
    _persistir(tmp_path, LEGACY)

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        resolver_campaña(gestor, tmp_path, campaña_explicita=None)

    mensaje = str(excinfo.value)
    assert "no registrada" in mensaje
    assert "migración (R1-06)" in mensaje


def test_persistida_apunta_a_corrupta_es_error(tmp_path: Path) -> None:
    """F2 / T-RES-4: selección válida que apunta a corrupta ⇒ error, no fallback."""
    gestor = _gestor(tmp_path)
    _montar_corrupta(gestor, CORRUPTA)
    _persistir(tmp_path, CORRUPTA)

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        resolver_campaña(gestor, tmp_path, campaña_explicita=None)

    assert "meta.json" in str(excinfo.value)


# -- F4: ausencia total --------------------------------------------------------


def test_ausencia_total_devuelve_ninguna(tmp_path: Path) -> None:
    """T-RES-6 / D-6: sin explícita y sin persistida ⇒ `(None, "ninguna")`.

    El resolver **no** levanta: devuelve el valor y el llamador (W4/W6) lo convierte en error
    accionable. No hay default ni fuente legacy.
    """
    gestor = _gestor(tmp_path)

    resultado = resolver_campaña(gestor, tmp_path, campaña_explicita=None)

    assert resultado == ResultadoResolucion(campaña_id=None, via="ninguna")


def test_sin_fuentes_no_se_inventa_un_default(tmp_path: Path) -> None:
    """§6.2: sin explícita ni persistida **no** se produce `campana_demo` aunque exista."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, "campana_demo")

    resultado = resolver_campaña(gestor, tmp_path, campaña_explicita=None)

    assert resultado.campaña_id is None
    assert resultado.via == "ninguna"


# -- la regla de oro: inválido NO es ausente -----------------------------------


def test_explicita_invalida_no_cae_a_persistida_valida(tmp_path: Path) -> None:
    """T-RES-3 (CORE): explícita inexistente + persistida válida ⇒ ERROR, no fallback."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    _persistir(tmp_path, REGISTRADA)

    with pytest.raises(ErrorResolucionCampaña, match="no encontrada"):
        resolver_campaña(gestor, tmp_path, campaña_explicita="no_existe")


def test_explicita_legacy_no_cae_a_persistida(tmp_path: Path) -> None:
    """T-RES-3 (CORE): explícita legacy + persistida válida ⇒ ERROR."""
    gestor = _gestor(tmp_path)
    _montar_legacy(gestor, LEGACY)
    _registrar(gestor, REGISTRADA)
    _persistir(tmp_path, REGISTRADA)

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        resolver_campaña(gestor, tmp_path, campaña_explicita=LEGACY)

    assert "no registrada" in str(excinfo.value)


def test_persistida_invalida_es_error(tmp_path: Path) -> None:
    """T-RES-4 (CORE): persistida que apunta a legacy ⇒ ERROR."""
    gestor = _gestor(tmp_path)
    _montar_legacy(gestor, LEGACY)
    _persistir(tmp_path, LEGACY)

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        resolver_campaña(gestor, tmp_path, campaña_explicita=None)

    assert "no registrada" in str(excinfo.value)


def test_explicita_valida_gana_aunque_la_persistida_este_rota(tmp_path: Path) -> None:
    """La explícita válida gana **sin** leer la persistida: una persistida rota no estorba."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    _persistir_crudo(tmp_path, "{ roto")

    resultado = resolver_campaña(gestor, tmp_path, campaña_explicita=REGISTRADA)

    assert resultado == ResultadoResolucion(campaña_id=REGISTRADA, via="explicita")


# -- pureza y D-12 -------------------------------------------------------------


def test_una_explicita_valida_no_persiste_todavia(tmp_path: Path) -> None:
    """D-12 no adelantado: en W3 una explícita válida **no** se persiste (eso es W4/§5.4.1)."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)

    antes = _foto(tmp_path)
    resolver_campaña(gestor, tmp_path, campaña_explicita=REGISTRADA)
    despues = _foto(tmp_path)

    assert despues == antes
    assert not (tmp_path / "seleccion_campana.json").exists(), (
        "una --campaña válida no se persiste en el resolver (eso es W4)"
    )


def test_el_resolver_no_escribe_en_ninguna_via(tmp_path: Path) -> None:
    """Pureza: ninguna vía escribe en disco (ni explícita, ni persistida, ni ninguna)."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    _montar_legacy(gestor, LEGACY)

    antes = _foto(tmp_path)
    resolver_campaña(gestor, tmp_path, campaña_explicita=REGISTRADA)  # explicita
    assert _foto(tmp_path) == antes
    resolver_campaña(gestor, tmp_path, campaña_explicita=None)  # ninguna
    assert _foto(tmp_path) == antes

    _persistir(tmp_path, REGISTRADA)
    antes = _foto(tmp_path)
    resolver_campaña(gestor, tmp_path, campaña_explicita=None)  # persistida
    assert _foto(tmp_path) == antes


# -- validar_registrada --------------------------------------------------------


def test_validar_registrada_devuelve_el_id_si_esta_registrada(tmp_path: Path) -> None:
    """§5.3: el estado «registrada» devuelve el id sin levantar."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)

    assert validar_registrada(gestor, REGISTRADA) == REGISTRADA


def test_validar_registrada_distingue_ausente_de_legacy(tmp_path: Path) -> None:
    """§5.3: «ausente» y «legacy» son errores **distintos** («no encontrada» vs «no registrada»)."""
    gestor = _gestor(tmp_path)
    _montar_legacy(gestor, LEGACY)

    with pytest.raises(ErrorResolucionCampaña, match="no encontrada") as ausente:
        validar_registrada(gestor, "no_existe")
    assert "no registrada" not in str(ausente.value)

    with pytest.raises(ErrorResolucionCampaña) as legacy:
        validar_registrada(gestor, LEGACY)
    assert "no registrada" in str(legacy.value)
    assert "no encontrada" not in str(legacy.value)


def test_validar_registrada_denuncia_corrupta_con_su_accion(tmp_path: Path) -> None:
    """§5.3: «corrupta» ⇒ error que nombra `meta.json` y la reparación pendiente (R1-05)."""
    gestor = _gestor(tmp_path)
    _montar_corrupta(gestor, CORRUPTA)

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        validar_registrada(gestor, CORRUPTA)

    mensaje = str(excinfo.value)
    assert "meta.json" in mensaje
    assert "R1-05" in mensaje


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
