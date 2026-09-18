"""R1-04 §5.2, §5.3, §6.1, §6.2 — el resolver de precedencia de campaña (W3).

La campaña activa se resuelve con una precedencia estricta:

    --campaña (explícita)  >  selección persistida  >  campaña_activa legacy

y la **regla de oro** (D-5, §5.3): una fuente de mayor precedencia que **existe** pero es
**inválida** produce error temprano y accionable; **nunca** cae a una fuente inferior. Solo
la **ausencia** de la fuente superior habilita la inferior — no su invalidez. Este banco
prueba esa distinción explícitamente (T-RES-3 y T-RES-4 son los casos CORE).

El resolver es **puro**: no imprime, no escribe, no emite eventos, no crea
`seleccion_campana.json`, no repara `meta.json` y no toca `config/proyecto.json`. Devuelve
un resultado **etiquetado** (`ResultadoResolucion`, con `campaña_id` y `via`) para que el
borde de arranque (W4) sepa la vía sin releer la selección. El `None` de «ninguna» lo
convierte en error el llamador (§5.2.1), no el resolver.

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
    campaña_activa_legacy,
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
    """§6.1: el resultado lleva `(campaña_id, via)` y es inmutable.

    El `via` es lo que el borde de arranque (W4) usa para saber si se tomó el paso 3 y
    emitir el aviso legacy **sin releer** la selección. Un resultado mutable o sin `via`
    obligaría al borde a adivinar la vía, que es justo lo que F1/F2 de la ronda 10 prohíben.
    """
    resultado = ResultadoResolucion(campaña_id="x", via="explicita")

    assert resultado.campaña_id == "x"
    assert resultado.via == "explicita"
    with pytest.raises(FrozenInstanceError):
        resultado.campaña_id = "y"  # type: ignore[misc]


def test_el_via_es_un_vocabulario_cerrado(tmp_path: Path) -> None:
    """El vocabulario de `via` es exactamente §6.1, no ad hoc: {explicita, persistida, legacy, ninguna}."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    _montar_legacy(gestor, LEGACY)
    _persistir(tmp_path, OTRA_REGISTRADA)
    _registrar(gestor, OTRA_REGISTRADA)

    vias = {
        resolver_campaña(gestor, tmp_path, {}, campaña_explicita=REGISTRADA).via,  # explicita
        resolver_campaña(gestor, tmp_path, {}, campaña_explicita=None).via,  # persistida
    }
    # ninguna y legacy en raíces limpias.
    tmp_ninguna = tmp_path / "ninguna"
    tmp_ninguna.mkdir()
    vias.add(resolver_campaña(_gestor(tmp_ninguna), tmp_ninguna, {}, campaña_explicita=None).via)
    tmp_legacy = tmp_path / "solo_legacy"
    tmp_legacy.mkdir()
    _registrar(_gestor(tmp_legacy), REGISTRADA)
    vias.add(
        resolver_campaña(
            _gestor(tmp_legacy), tmp_legacy, {"campaña_activa": REGISTRADA}, campaña_explicita=None
        ).via
    )

    assert vias == {"explicita", "persistida", "legacy", "ninguna"}


# -- F1: campaña explícita -----------------------------------------------------


def test_explicita_registrada_valida_gana(tmp_path: Path) -> None:
    """F1: `--campaña <id registrada>` ⇒ via `explicita` con ese id."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)

    resultado = resolver_campaña(gestor, tmp_path, {}, campaña_explicita=REGISTRADA)

    assert resultado == ResultadoResolucion(campaña_id=REGISTRADA, via="explicita")


def test_explicita_inexistente_es_error(tmp_path: Path) -> None:
    """F1: `--campaña` a un id cuyo directorio no existe ⇒ `ErrorResolucionCampaña`."""
    gestor = _gestor(tmp_path)

    with pytest.raises(ErrorResolucionCampaña, match="no encontrada"):
        resolver_campaña(gestor, tmp_path, {}, campaña_explicita="no_existe")


def test_explicita_legacy_es_error_y_no_arranca(tmp_path: Path) -> None:
    """T-RES-8 / C-13: `--campaña <id legacy existente>` ⇒ error con «no registrada» y «migración (R1-06)».

    El paso 1 **no** tolera legacy (§5.7): a diferencia del paso 3, la vía explícita exige
    `meta.json`. La aserción es de **subcadena**, no de igualdad (H-5): el literal del árbol
    es el de `cargar_campaña` (`gestor.py:496-498`).
    """
    gestor = _gestor(tmp_path)
    _montar_legacy(gestor, LEGACY)

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        resolver_campaña(gestor, tmp_path, {}, campaña_explicita=LEGACY)

    mensaje = str(excinfo.value)
    assert "no registrada" in mensaje
    assert "migración (R1-06)" in mensaje


def test_explicita_corrupta_es_error(tmp_path: Path) -> None:
    """F1: `--campaña <id corrupta>` (dir con `meta.json` ilegible) ⇒ error, no arranca."""
    gestor = _gestor(tmp_path)
    _montar_corrupta(gestor, CORRUPTA)

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        resolver_campaña(gestor, tmp_path, {}, campaña_explicita=CORRUPTA)

    assert "meta.json" in str(excinfo.value)


def test_explicita_con_meta_ilegible_por_so_es_error(tmp_path: Path, monkeypatch) -> None:
    """F1: `meta.json` presente pero **no legible** (E/S) ⇒ `ErrorResolucionCampaña`, no `OSError`.

    SPEC §5.1 clasifica «meta.json que **no se puede leer**» como corrupta, y §5.3 exige un
    error accionable que nombre `meta.json` y la reparación pendiente (R1-05). `cargar_campaña`
    solo traduce JSON/Unicode, así que un `PermissionError`/`OSError` escaparía crudo; el
    resolver lo traduce en la capa que decide la acción.

    Se inyecta el fallo con `monkeypatch` sobre `Path.read_text` **en el módulo que lo usa**, no
    con `chmod` (que bajo root no bloquea): un fallo determinista, y sin `skip` (prohibido en
    los bancos nuevos de R1-04, regla 4 del PLAN).
    """
    gestor = _gestor(tmp_path)
    _montar_corrupta(gestor, CORRUPTA, "{}")
    original = Path.read_text

    def _read_text_que_falla(self: Path, *args, **kwargs):
        if self.name == "meta.json":
            raise PermissionError(f"meta.json sin permiso de lectura: {self}")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", _read_text_que_falla)

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        resolver_campaña(gestor, tmp_path, {}, campaña_explicita=CORRUPTA)

    mensaje = str(excinfo.value)
    assert "meta.json" in mensaje
    assert "R1-05" in mensaje


# -- F2: selección persistida --------------------------------------------------


def test_persistida_valida_gana(tmp_path: Path) -> None:
    """F2: sin explícita, con selección válida ⇒ via `persistida` con ese id."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    _persistir(tmp_path, REGISTRADA)

    resultado = resolver_campaña(gestor, tmp_path, {}, campaña_explicita=None)

    assert resultado == ResultadoResolucion(campaña_id=REGISTRADA, via="persistida")


def test_persistida_corrupta_es_error_sin_fallback(tmp_path: Path) -> None:
    """F2: selección persistida no-JSON ⇒ `ErrorSeleccionInvalida`, nunca al legacy.

    La selección **existe** aunque esté rota: su invalidez no autoriza a bajar al paso 3
    (§5.3). Se monta además una `campaña_activa` válida para probar que **no** se usa.
    """
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    _persistir_crudo(tmp_path, "{ esto no es JSON")

    with pytest.raises(ErrorSeleccionInvalida):
        resolver_campaña(gestor, tmp_path, {"campaña_activa": REGISTRADA}, campaña_explicita=None)


def test_persistida_apunta_a_inexistente_es_error(tmp_path: Path) -> None:
    """F2: selección válida que apunta a una campaña inexistente ⇒ error, no fallback."""
    gestor = _gestor(tmp_path)
    _persistir(tmp_path, "no_existe")

    with pytest.raises(ErrorResolucionCampaña, match="no encontrada"):
        resolver_campaña(gestor, tmp_path, {}, campaña_explicita=None)


def test_persistida_apunta_a_legacy_es_error(tmp_path: Path) -> None:
    """F2 / T-RES-4: selección válida que apunta a legacy ⇒ error, no fallback."""
    gestor = _gestor(tmp_path)
    _montar_legacy(gestor, LEGACY)
    _persistir(tmp_path, LEGACY)

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        resolver_campaña(gestor, tmp_path, {}, campaña_explicita=None)

    mensaje = str(excinfo.value)
    assert "no registrada" in mensaje
    assert "migración (R1-06)" in mensaje


def test_persistida_apunta_a_corrupta_es_error(tmp_path: Path) -> None:
    """F2 / T-RES-4: selección válida que apunta a corrupta ⇒ error, no fallback."""
    gestor = _gestor(tmp_path)
    _montar_corrupta(gestor, CORRUPTA)
    _persistir(tmp_path, CORRUPTA)

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        resolver_campaña(gestor, tmp_path, {}, campaña_explicita=None)

    assert "meta.json" in str(excinfo.value)


# -- F3: campaña_activa legacy -------------------------------------------------


def test_legacy_con_campana_registrada_gana(tmp_path: Path) -> None:
    """F3: sin explícita ni persistida, `campaña_activa` registrada ⇒ via `legacy`."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)

    resultado = resolver_campaña(
        gestor, tmp_path, {"campaña_activa": REGISTRADA}, campaña_explicita=None
    )

    assert resultado == ResultadoResolucion(campaña_id=REGISTRADA, via="legacy")


def test_legacy_tolera_campana_no_registrada_y_no_persiste_nada(tmp_path: Path) -> None:
    """T-RES-5 / C-10: el paso 3 tolera legacy sin `meta.json`, sin crear ni reparar nada.

    El paso 3 conserva el comportamiento previo (una campaña heredada arranca) pero **no**
    la registra, **no** escribe `seleccion_campana.json` y **no** repara `meta.json`. Se toma
    la foto del disco antes y después: tienen que ser idénticas.
    """
    gestor = _gestor(tmp_path)
    _montar_legacy(gestor, LEGACY)

    antes = _foto(tmp_path)
    resultado = resolver_campaña(
        gestor, tmp_path, {"campaña_activa": LEGACY}, campaña_explicita=None
    )
    despues = _foto(tmp_path)

    assert resultado == ResultadoResolucion(campaña_id=LEGACY, via="legacy")
    assert despues == antes, "el paso 3 no puede escribir nada (ni artefacto ni meta.json)"
    assert not gestor.ruta_meta(LEGACY).exists(), "el legacy sigue sin registrar"


# -- F4: ausencia total --------------------------------------------------------


def test_ausencia_total_devuelve_ninguna(tmp_path: Path) -> None:
    """T-RES-6 / D-6: sin explícita, sin persistida, sin `campaña_activa` ⇒ `(None, "ninguna")`.

    El resolver **no** levanta: devuelve el valor y el llamador (W4) lo convierte en error
    accionable. El default `"campana_demo"` de `bucle.py:258` **no** se reintroduce aquí.
    """
    gestor = _gestor(tmp_path)

    resultado = resolver_campaña(gestor, tmp_path, {}, campaña_explicita=None)

    assert resultado == ResultadoResolucion(campaña_id=None, via="ninguna")


def test_sin_campana_activa_no_se_inventa_un_default(tmp_path: Path) -> None:
    """§6.2: un `proyecto` sin la clave `campaña_activa` **no** produce `campana_demo`.

    Si el resolver inyectara un default, el arranque sin configuración funcionaría «por
    casualidad» con una campaña fantasma en vez de pedir `--campaña`. El valor tiene que ser
    `None`.
    """
    gestor = _gestor(tmp_path)
    _registrar(gestor, "campana_demo")

    resultado = resolver_campaña(gestor, tmp_path, {}, campaña_explicita=None)

    assert resultado.campaña_id is None
    assert resultado.via == "ninguna"


def test_campana_activa_presente_pero_no_es_id_es_error(tmp_path: Path) -> None:
    """`campaña_activa` presente con un valor que no es un id ⇒ error, no «sin legacy».

    La presencia se decide por **pertenencia de clave**. Un `null` (o un número, o una cadena
    vacía) es un `proyecto.json` malformado que `validar_proyecto` no valida; tratarlo como
    ausencia reintroduciría el «no hay nada» silencioso que D-6 prohíbe, y devolver un `int`
    rompería el `str | None` que declara `ResultadoResolucion`. Se levanta error accionable.
    """
    gestor = _gestor(tmp_path)
    raiz = tmp_path

    for valor in (None, 7, "   "):
        # Cada valor se prueba por separado; el bucle es para no triplicar el caso, no una
        # tabla de variantes disfrazada: el aserto es el mismo y el montaje no cambia.
        try:
            resolver_campaña(gestor, raiz, {"campaña_activa": valor}, campaña_explicita=None)
        except ErrorResolucionCampaña as e:
            assert "campaña_activa" in str(e)
        else:  # pragma: no cover - el else es el fallo que se está probando
            raise AssertionError(f"un valor no-id ({valor!r}) debía ser error, no ausencia")


def test_campana_activa_ausente_sigue_siendo_ninguna(tmp_path: Path) -> None:
    """Contraste: clave **ausente** ⇒ `(None, "ninguna")`; no se confunde con presente-nulo.

    Es el otro lado del aserto anterior: la frontera es la presencia de la clave, no la
    veracidad del valor.
    """
    gestor = _gestor(tmp_path)

    resultado = resolver_campaña(gestor, tmp_path, {}, campaña_explicita=None)

    assert resultado == ResultadoResolucion(campaña_id=None, via="ninguna")


def test_campana_activa_con_id_que_escapa_del_contenedor_es_error(tmp_path: Path) -> None:
    """`campaña_activa` con separadores/`.`/`..` ⇒ error, no un id que escapa de `campañas/<id>/`.

    El id se resuelve a `campañas/<id>/` en los consumidores, así que `"../evil"` describe una
    ruta fuera del contenedor. La vía legacy tolera una campaña **sin registrar**, no un id que
    no es un nombre simple: se replica la regla de `Campaña._validar_id`. Se prueba cada forma
    por separado (son montajes distintos, aunque compartan el aserto).
    """
    gestor = _gestor(tmp_path)

    for valor in ("../evil", "/abs", "a/b", ".", ".."):
        try:
            resolver_campaña(gestor, tmp_path, {"campaña_activa": valor}, campaña_explicita=None)
        except ErrorResolucionCampaña as e:
            assert "nombre simple" in str(e)
        else:  # pragma: no cover - el else es el fallo que se está probando
            raise AssertionError(f"un id con separadores ({valor!r}) debía ser error")


def test_campana_activa_con_id_simple_no_registrada_sigue_valiendo(tmp_path: Path) -> None:
    """Contraste (§6.1): un nombre simple **no registrado** sigue siendo vía legacy tolerante.

    La validación de forma no puede endurecerse hasta exigir registro: `storage/` está todo
    legacy y esa tolerancia es la excepción transitoria de §6.1.
    """
    gestor = _gestor(tmp_path)
    (gestor.ruta_campaña("campana_heredada") / "fichas").mkdir(parents=True)

    resultado = resolver_campaña(
        gestor, tmp_path, {"campaña_activa": "campana_heredada"}, campaña_explicita=None
    )

    assert resultado == ResultadoResolucion(campaña_id="campana_heredada", via="legacy")
    assert gestor.ruta_meta("campana_heredada").exists() is False


# -- T-RES-7: precedencia completa ---------------------------------------------


def test_precedencia_explicita_sobre_persistida_y_legacy(tmp_path: Path) -> None:
    """T-RES-7 (orden 1): con las tres fuentes presentes gana la explícita."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    _registrar(gestor, OTRA_REGISTRADA)
    _persistir(tmp_path, OTRA_REGISTRADA)

    resultado = resolver_campaña(
        gestor, tmp_path, {"campaña_activa": OTRA_REGISTRADA}, campaña_explicita=REGISTRADA
    )

    assert resultado == ResultadoResolucion(campaña_id=REGISTRADA, via="explicita")


def test_precedencia_persistida_sobre_legacy(tmp_path: Path) -> None:
    """T-RES-7 (orden 2): sin explícita, la persistida gana a la legacy."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    _registrar(gestor, OTRA_REGISTRADA)
    _persistir(tmp_path, OTRA_REGISTRADA)

    resultado = resolver_campaña(
        gestor, tmp_path, {"campaña_activa": REGISTRADA}, campaña_explicita=None
    )

    assert resultado == ResultadoResolucion(campaña_id=OTRA_REGISTRADA, via="persistida")


def test_precedencia_legacy_solo_cuando_falta_lo_superior(tmp_path: Path) -> None:
    """T-RES-7 (orden 3): sin explícita ni persistida, gana la legacy."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)

    resultado = resolver_campaña(
        gestor, tmp_path, {"campaña_activa": REGISTRADA}, campaña_explicita=None
    )

    assert resultado == ResultadoResolucion(campaña_id=REGISTRADA, via="legacy")


# -- la regla de oro: inválido NO es ausente -----------------------------------


def test_explicita_invalida_no_cae_a_persistida_valida(tmp_path: Path) -> None:
    """T-RES-3 (CORE): explícita inexistente + persistida válida ⇒ ERROR, no fallback.

    La fuente superior **existe** (se pidió por `--campaña`), así que su invalidez es un
    fallo; la persistida válida **no** la rescata. Este es el caso que impide que una
    configuración rota se esconda detrás de otra fuente.
    """
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    _persistir(tmp_path, REGISTRADA)

    with pytest.raises(ErrorResolucionCampaña, match="no encontrada"):
        resolver_campaña(gestor, tmp_path, {}, campaña_explicita="no_existe")


def test_explicita_invalida_no_cae_a_legacy_valido(tmp_path: Path) -> None:
    """T-RES-3 (CORE): explícita inexistente + `campaña_activa` válida ⇒ ERROR, no fallback."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)

    with pytest.raises(ErrorResolucionCampaña, match="no encontrada"):
        resolver_campaña(
            gestor, tmp_path, {"campaña_activa": REGISTRADA}, campaña_explicita="no_existe"
        )


def test_explicita_legacy_no_cae_a_persistida_ni_a_legacy(tmp_path: Path) -> None:
    """T-RES-3 (CORE): explícita legacy + persistida válida + `campaña_activa` válida ⇒ ERROR."""
    gestor = _gestor(tmp_path)
    _montar_legacy(gestor, LEGACY)
    _registrar(gestor, REGISTRADA)
    _persistir(tmp_path, REGISTRADA)

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        resolver_campaña(gestor, tmp_path, {"campaña_activa": REGISTRADA}, campaña_explicita=LEGACY)

    assert "no registrada" in str(excinfo.value)


def test_persistida_invalida_no_cae_a_legacy_valido(tmp_path: Path) -> None:
    """T-RES-4 (CORE): persistida que apunta a legacy + `campaña_activa` válida ⇒ ERROR."""
    gestor = _gestor(tmp_path)
    _montar_legacy(gestor, LEGACY)
    _registrar(gestor, REGISTRADA)
    _persistir(tmp_path, LEGACY)

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        resolver_campaña(gestor, tmp_path, {"campaña_activa": REGISTRADA}, campaña_explicita=None)

    assert "no registrada" in str(excinfo.value)


def test_explicita_valida_gana_aunque_la_persistida_este_rota(tmp_path: Path) -> None:
    """La explícita válida gana **sin** leer ni usar la persistida: una persistida rota no estorba.

    Prueba de que el paso 1 **retorna** antes de consultar el paso 2: se deja un
    `seleccion_campana.json` corrupto en disco y el resolver aún así resuelve por la
    explícita (si leyera la selección primero, lanzaría `ErrorSeleccionInvalida`).
    """
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    _persistir_crudo(tmp_path, "{ roto")

    resultado = resolver_campaña(gestor, tmp_path, {}, campaña_explicita=REGISTRADA)

    assert resultado == ResultadoResolucion(campaña_id=REGISTRADA, via="explicita")


def test_persistida_valida_gana_aunque_la_legacy_este_invalida(tmp_path: Path) -> None:
    """Persistida válida gana **sin** mirar la legacy: una `campaña_activa` rota no estorba.

    Si el resolver evaluara la legacy antes (o validara siempre la clave), una
    `campaña_activa` apuntando a algo inexistente abortaría una resolución que ya tenía
    respuesta en el paso 2.
    """
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    _persistir(tmp_path, REGISTRADA)

    resultado = resolver_campaña(
        gestor, tmp_path, {"campaña_activa": "no_existe_en_absoluto"}, campaña_explicita=None
    )

    assert resultado == ResultadoResolucion(campaña_id=REGISTRADA, via="persistida")


# -- pureza y D-12 -------------------------------------------------------------


def test_una_explicita_valida_no_persiste_todavia(tmp_path: Path) -> None:
    """D-12 no adelantado: en W3 una explícita válida **no** se persiste (eso es W4/§5.4.1).

    Tras resolver por `--campaña`, el artefacto **no** debe existir: persistirlo aquí
    introduciría el efecto de la vía explícita antes de cablear el borde y rompería la
    frontera de waves.
    """
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)

    antes = _foto(tmp_path)
    resolver_campaña(gestor, tmp_path, {}, campaña_explicita=REGISTRADA)
    despues = _foto(tmp_path)

    assert despues == antes
    assert not (tmp_path / "seleccion_campana.json").exists(), (
        "una --campaña válida no se persiste en W3 (D-12 es W4)"
    )


def test_el_resolver_no_escribe_en_ninguna_via(tmp_path: Path) -> None:
    """Pureza: ninguna de las cuatro vías escribe en disco (ni explícita, ni persistida, ni legacy).

    Se fotografía el árbol antes y después de resolver por cada vía y se exige que no cambie.
    Sin este aserto, una implementación que «arreglara» la campaña ausente o promoviera el
    legacy a persistido pasaría el resto del banco y mutaría el disco en producción.
    """
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    _montar_legacy(gestor, LEGACY)

    antes = _foto(tmp_path)
    resolver_campaña(gestor, tmp_path, {}, campaña_explicita=REGISTRADA)  # explicita
    assert _foto(tmp_path) == antes
    resolver_campaña(gestor, tmp_path, {"campaña_activa": LEGACY}, campaña_explicita=None)  # legacy
    assert _foto(tmp_path) == antes

    _persistir(tmp_path, REGISTRADA)
    antes = _foto(tmp_path)
    resolver_campaña(gestor, tmp_path, {}, campaña_explicita=None)  # persistida
    assert _foto(tmp_path) == antes


# -- validar_registrada y campaña_activa_legacy (helpers de §5.3 / §6.1) -------


def test_validar_registrada_devuelve_el_id_si_esta_registrada(tmp_path: Path) -> None:
    """§5.3: el estado «registrada» devuelve el id sin levantar."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)

    assert validar_registrada(gestor, REGISTRADA) == REGISTRADA


def test_validar_registrada_distingue_ausente_de_legacy(tmp_path: Path) -> None:
    """§5.3: «ausente» y «legacy» son errores **distintos** («no encontrada» vs «no registrada»).

    `cargar_campaña` levanta `ErrorEstadoNoEncontrado` para los dos y su mensaje dice
    «existe como directorio» incluso cuando no existe, así que la distinción exige consultar
    `existe_campaña` **antes**. Si `validar_registrada` colapsara los dos en uno, el mensaje
    «no encontrada» mentiría sobre una campaña legacy (que sí existe).
    """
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


def test_campana_activa_legacy_tolera_una_campana_no_registrada(tmp_path: Path) -> None:
    """§6.1: la vía legacy **no** exige `meta.json`: devuelve el id de una campaña heredada.

    Es la excepción transitoria: hoy `bucle.py:258` no comprueba `meta.json` y `storage/` está
    todo legacy. El paso 3 conserva esa tolerancia; exigir registro aquí rompería el arranque
    real.
    """
    gestor = _gestor(tmp_path)
    _montar_legacy(gestor, LEGACY)

    assert campaña_activa_legacy(gestor, LEGACY) == LEGACY


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
