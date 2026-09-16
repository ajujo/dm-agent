"""R1-03 W2 T3 — Banco RED del mutador de aventura (`MutadorAventura`).

Cuatro casos que pinan el contrato del adaptador antes de que exista:

* **T-A-1b** — `MutadorAventura(gestor, registro_eventos)` sin conmutador:
  `.aventura(...)` y `.crear(...)` lanzan `SinConmutadorDeTransicion` y no tocan disco.
* **T-A-2** — `MutadorAventura(gestor, registro_eventos, transiciones=None)` explícito
  con `registro_eventos` presente: el gate heredado de la base (`_gate_log`) no corta
  (hay registro), pero el gate nuevo de la aventura sí.
* **T-A-3** — La firma de `aventura()` no admite un `Aventura` del llamador
  (espejo de `cambiar_estado_aventura` / ADR-0009 D-1).
* **T-A-4** — `AdaptadorTransicion` no tiene `_directo_aventura`.

Rojo esperado: cada caso falla por `ImportError` del nombre `MutadorAventura`
(ó `SinConmutadorDeTransicion`) desde `dm_agent.nucleo.mutaciones`, módulo que ya
existe. El import se hace **dentro** de cada test para que el rojo sea asignable a
un caso concreto y no un fallo de colección del módulo entero.

Nota honesta sobre imports (regla 10 del orquestador, resuelve la aparente
contradicción con SPEC §11.0 «imports a nivel de módulo, sin perezas»): este
banco importa a nivel de módulo **solo lo que ya existe** (`AdaptadorTransicion`,
los esquemas, `GestorEstado`, `RegistroEventosEstado`); los dos nombres que
entran en la Wave 2 (`MutadorAventura`, `SinConmutadorDeTransicion`) se resuelven
vía el helper `_nombres_aun_ausentes()` porque un import de módulo a nivel de
módulo rompería la colección de los cuatro casos, y el comando scoped con
selección de id es lo que hace el rojo asignable.
"""

from __future__ import annotations

import inspect
import typing
from pathlib import Path

import pytest

from dm_agent.esquemas.aventura import Aventura, AventuraEstado
from dm_agent.esquemas.evento import Evento, crear_evento
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import GestorEstado, texto_aventura_persistido
from dm_agent.estado.transicion import TransicionInterrumpida
from dm_agent.nucleo.mutaciones import AdaptadorTransicion, transiciones_de_bucle

CAMP = "campana_mutador"
AV = "av-mut-1"
DIR_CAMPANAS = "campa" + chr(241) + "as"
NOMBRE_PENDIENTE = "transicion_pendiente.json"


# ---------------------------------------------------------------------------
# Helpers de montaje (espejo de `test_aventura_transicion.py`)
# ---------------------------------------------------------------------------


def _ruta_campana(tmp_path: Path, campaña_id: str = CAMP) -> Path:
    return tmp_path / DIR_CAMPANAS / campaña_id


def _inventario(tmp_path: Path, campaña_id: str = CAMP) -> list[tuple[Path, bytes]]:
    """Cada fichero de la campaña con sus bytes (huella completa del disco)."""
    raiz = _ruta_campana(tmp_path, campaña_id)
    if not raiz.is_dir():
        return []
    return sorted((p.relative_to(raiz), p.read_bytes()) for p in raiz.rglob("*") if p.is_file())


def _evento_test() -> Evento:
    """Un evento mínimo válido para pasar al mutador."""
    return crear_evento(
        tipo="aventura_creada",
        actor="dm",
        objetivo=AV,
        datos={"nombre": "Test", "estado": "borrador"},
    )


def _ruta_pendiente(tmp_path: Path, campaña_id: str = CAMP) -> Path:
    return _ruta_campana(tmp_path, campaña_id) / NOMBRE_PENDIENTE


def _bytes_meta(tmp_path: Path, aventura_id: str = AV, campaña_id: str = CAMP) -> bytes:
    ruta = _ruta_campana(tmp_path, campaña_id) / "aventuras" / aventura_id / "meta.json"
    return ruta.read_bytes()


def _evento_cambio(desde: str, hacia: str, **kwargs: object) -> Evento:
    """El evento del ciclo como lo construye el llamador (espejo de `test_aventura_transicion.py`)."""
    kwargs.setdefault("id", "ev-cambio")
    kwargs.setdefault("tool", "aventura.estado")
    return crear_evento(
        "aventura_estado_cambiado",
        actor="dm",
        datos={"desde": desde, "hacia": hacia},
        **kwargs,
    )


def _nombres_aun_ausentes():
    """Resuelve `MutadorAventura` y `SinConmutadorDeTransicion`, aún sin implementar.

    El import vive aquí (no a nivel de módulo) **para que el rojo sea asignable a
    un caso**: cada test falla por su propio `ImportError`, no por un fallo de
    colección del fichero entero. **No** es un `importorskip` ni un `skip`: no
    silencia nada; si los nombres ya existen, el import pasa y el test corre y
    aserta normalmente.
    """
    from dm_agent.nucleo.mutaciones import MutadorAventura, SinConmutadorDeTransicion

    return MutadorAventura, SinConmutadorDeTransicion


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def gestor(tmp_path: Path) -> GestorEstado:
    return GestorEstado(tmp_path)


@pytest.fixture()
def registro_eventos(tmp_path: Path) -> RegistroEventosEstado:
    return RegistroEventosEstado(tmp_path)


# ---------------------------------------------------------------------------
# T-A-1b — Sin conmutador: `.aventura()` y `.crear()` lanzan y no tocan disco
# ---------------------------------------------------------------------------


def test_ta_1b_sin_conmutador_lanza_y_no_toca_disco(
    tmp_path: Path,
    gestor: GestorEstado,
    registro_eventos: RegistroEventosEstado,
):
    """T-A-1b: `MutadorAventura(gestor, registro_eventos)` sin conmutador.

    `.aventura(...)` y `.crear(...)` lanzan `SinConmutadorDeTransicion`.
    Los tres predicados de «no toca disco»:
      (a) `aventuras/` no existe o está vacío,
      (b) `transicion_pendiente.json` no existe,
      (c) `eventos.jsonl` no gana líneas.
    """
    MutadorAventura, SinConmutadorDeTransicion = _nombres_aun_ausentes()

    mutador = MutadorAventura(gestor, registro_eventos)

    aventura = Aventura(
        id=AV,
        campaña_id=CAMP,
        nombre="Test",
        estado=AventuraEstado.BORRADOR,
    )
    eventos: list[Evento] = [_evento_test()]

    # Huella del disco antes (debe estar vacío: nada escrito todavía).
    disco_antes = _inventario(tmp_path)

    with pytest.raises(SinConmutadorDeTransicion):
        mutador.aventura(CAMP, AV, AventuraEstado.ACTIVA, eventos, tool="test")

    # (a)+(b): inventario no cambió → `aventuras/` no existe o está vacío,
    # y `transicion_pendiente.json` no existe.
    disco_despues = _inventario(tmp_path)
    assert disco_antes == disco_despues, "aventura() tocó disco sin conmutador"

    # `.crear()` también lanza y no toca disco.
    with pytest.raises(SinConmutadorDeTransicion):
        mutador.crear(aventura, eventos, tool="test")

    disco_despues2 = _inventario(tmp_path)
    assert disco_antes == disco_despues2, "crear() tocó disco sin conmutador"


# ---------------------------------------------------------------------------
# T-A-2 — Gate nuevo vs gate heredado: registro presente, conmutador ausente
# ---------------------------------------------------------------------------


def test_ta_2_gate_nuevo_corta_cuando_heredado_no(
    tmp_path: Path,
    gestor: GestorEstado,
    registro_eventos: RegistroEventosEstado,
):
    """T-A-2: `transiciones=None` explícito con `registro_eventos` presente.

    El gate heredado (`_gate_log`) mira `registro_eventos` y no corta (hay registro).
    El gate nuevo de la aventura mira `transiciones` y sí corta.
    Si el diseño fuera «el gate de la base basta», este test sería rojo por no lanzar.
    """
    MutadorAventura, SinConmutadorDeTransicion = _nombres_aun_ausentes()

    mutador = MutadorAventura(gestor, registro_eventos, transiciones=None)

    # El gate heredado NO corta (hay registro_eventos), pero el gate nuevo SÍ.
    eventos: list[Evento] = [_evento_test()]

    with pytest.raises(SinConmutadorDeTransicion):
        mutador.aventura(CAMP, AV, AventuraEstado.ACTIVA, eventos, tool="test")

    # No debe haber escrito nada en disco.
    disco = _inventario(tmp_path)
    assert disco == [], f"no debe haber ficheros en la campaña, hay: {disco}"


# ---------------------------------------------------------------------------
# T-A-3 — La firma de `aventura()` no admite un `Aventura` del llamador
# ---------------------------------------------------------------------------


def test_ta_3_aventura_no_admite_modelo_del_llamador(tmp_path: Path):
    """T-A-3: espejo de `cambiar_estado_aventura` / ADR-0009 D-1.

    El conductual es `TransicionInterrumpida` y no `TypeError`: `Aventura` es
    `BaseModel`, su coerción al enum lanza `ValueError` y el conmutador la traduce a
    `TransicionInterrumpida` (contrato espejo ya pinado en
    `tests/test_aventura_transicion.py:1682`). El negro de SPEC §11 sigue cubierto:
    el aserto estructural que lo pilla es la lista exacta y ordenada de nombres de
    parámetros, que un parámetro añadido, renombrado o sustituido la rompe antes de
    llegar al conductual.
    """
    MutadorAventura, _ = _nombres_aun_ausentes()

    # Montaje: la clase base ya existe y tiene los tres `_directo_*` de las otras
    # familias; si esto falla, el aserto estructural abajo mira una clase vacía.
    assert issubclass(MutadorAventura, AdaptadorTransicion)
    for nombre_directo in ("_directo_ficha", "_directo_combate", "_directo_entidad"):
        assert hasattr(AdaptadorTransicion, nombre_directo), (
            f"montaje roto: AdaptadorTransicion no tiene {nombre_directo}"
        )

    # Estructural: la firma resuelve los parámetros que SPEC §5.1 fija y ningún
    # PARÁMETRO puede alcanzar un `Aventura` del llamador (ni como tipo exacto ni
    # dentro de una unión: `AventuraEstado | Aventura` dejaría escribir el modelo
    # entero por la rama nueva). Las anotaciones de `mutaciones.py` son cadenas
    # (`from __future__ import annotations`), así que se resuelven con
    # `typing.get_type_hints` antes de asertar: comparar la cadena "Aventura" con
    # la clase sería un aserto sin dientes.
    sig = inspect.signature(MutadorAventura.aventura)
    assert list(sig.parameters) == [
        "self",
        "campaña_id",
        "aventura_id",
        "estado_nuevo",
        "eventos",
        "tool",
    ], f"firma de aventura() inesperada: {list(sig.parameters)}"
    assert sig.parameters["tool"].kind is inspect.Parameter.KEYWORD_ONLY
    # El aserto recorre los parámetros, no `hints.items()` (que incluiría `return`):
    # el negro del SPEC §11 entra por un parámetro `(…, aventura: Aventura, …)`, y
    # `-> Aventura` es la devolución que el conmutador relee, no un modelo inyectado.
    # Un aserto sobre `return` sería rojo por el motivo equivocado (criterio C-17).
    hints = typing.get_type_hints(MutadorAventura.aventura)
    for name in sig.parameters:
        if name == "self":  # `get_type_hints` no resuelve `self`, y no es un parámetro
            continue  # que el llamador pueda anotar.
        if Aventura in typing.get_args(hints[name]) or hints[name] is Aventura:
            pytest.fail(
                f"El parámetro {name!r} de aventura() alcanza un Aventura: "
                "la firma no debe aceptar un modelo del llamador (ADR-0009 D-1)"
            )

    # Conductual: el banco monta el conmutador de verdad (espejo de la convención
    # de montaje común de SPEC §11.0), y una aventura REAL creada por el conmutador.
    gestor = GestorEstado(tmp_path)
    registro = RegistroEventosEstado(tmp_path)
    T = transiciones_de_bucle(gestor, registro)
    mutador = MutadorAventura(gestor, registro, transiciones=T)

    creada = mutador.crear(
        Aventura(id=AV, campaña_id=CAMP, nombre="Test", estado=AventuraEstado.BORRADOR),
        [_evento_test()],
        tool="test",
    )
    # Aserto de montaje: la aventura está en disco y sus bytes son los del serializador.
    assert gestor.ruta_meta_aventura(CAMP, AV).is_file()
    assert _bytes_meta(tmp_path) == texto_aventura_persistido(creada).encode("utf-8")

    # Un valor que no es un estado NO llega al ciclo: `TransicionInterrumpida` y
    # cero escrituras (espejo de tests/test_aventura_transicion.py:1682).
    antes = _bytes_meta(tmp_path)
    with pytest.raises(TransicionInterrumpida, match="no es un estado de aventura"):
        mutador.aventura(
            CAMP,
            AV,
            Aventura(id=AV, campaña_id=CAMP, nombre="Test", estado=AventuraEstado.BORRADOR),
            [_evento_cambio("borrador", "activa")],
            tool="test",
        )
    assert _bytes_meta(tmp_path) == antes
    assert not _ruta_pendiente(tmp_path).exists()


# ---------------------------------------------------------------------------
# T-A-4 — `AdaptadorTransicion` no tiene `_directo_aventura`
# ---------------------------------------------------------------------------


def test_ta_4_no_hay_directo_aventura_en_adaptador():
    """T-A-4: no se añade `_directo_aventura` a `AdaptadorTransicion`.

    Implementarlo obligaría a llamar al escritor sin evento desde `nucleo/`,
    que no está en `AUTORIZADOS_A_ESCRIBIR`.
    """
    # T-A-4 es estructural: comprueba una ausencia en la clase base.
    # No necesita importar MutadorAventura, pero lo hace para que el rojo
    # sea consistente con los otros tres casos (mismo import fallido).
    _nombres_aun_ausentes()

    # Montaje: la clase base tiene los `_directo_*` de las otras tres familias;
    # si esto falla, el `not hasattr` abajo sería un `hasattr` sobre una clase
    # vacía y no refutaría nada.
    for nombre_directo in ("_directo_ficha", "_directo_combate", "_directo_entidad"):
        assert hasattr(AdaptadorTransicion, nombre_directo), (
            f"montaje roto: AdaptadorTransicion no tiene {nombre_directo}"
        )

    assert not hasattr(AdaptadorTransicion, "_directo_aventura"), (
        "AdaptadorTransicion no debe tener _directo_aventura: "
        "nucleo/ no está en AUTORIZADOS_A_ESCRIBIR"
    )
