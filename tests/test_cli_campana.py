"""R1-04 §5.4/§5.4.1/§7 — `--campaña`, persistencia de la selección y errores sin traza (W4).

W4 cablea el resolver de W3 al arranque productivo. Tres piezas y un invariante:

* **`cli.py` gana `--campaña <id>` y nada más** (§5.4.4/A-3). Un solo flag, sin alias ASCII
  (`--campana` no existe), sin listado interactivo. El `try` de arranque se **amplía** para cubrir
  también el despacho `--nueva`/`--continuar` (§5.6.1, F3 de la ronda 8), de modo que un error de
  resolución salido de `continuar_ultima` salga como mensaje + `return 2` y **sin** traza (C-15).
* **`SesionInteractiva.__init__` resuelve, persiste y asigna** (§5.4.1/N4, §7). Tras construir el
  gestor y antes de `_reparar_arranque`: `resolver_campaña(...)` decide la campaña; si la vía es
  `"explicita"`, se **persiste** el artefacto con el escritor del dueño (§5.4.1 paso 2); si la
  escritura falla, el arranque **falla** con `ErrorResolucionCampaña` (D-11). La línea legacy
  `self.proyecto.get("campaña_activa", "campana_demo")` (`bucle.py:258`) **desaparece**: el default
  silencioso se retira aquí (§6.3, W4 es su dueño).
* **La persistencia ocurre solo en la vía explícita.** Ni la persistida, ni la legacy, ni el `None`
  de D-6 escriben el artefacto; y una explícita **inválida** no escribe nada (§5.4.1 paso 1).

Todos los casos usan `tmp_path` como `storage_dir`/`config_dir` con la config mínima que
`SesionInteractiva` exige (patrón de `tests/test_transicion_tools.py::_config_de_prueba`) y un
`http_client` sin red. **No se lanza ningún subproceso**: la verificación es por importación de
`main`/`SesionInteractiva` con los directorios inyectados.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path

import httpx
import pytest

from dm_agent import cli
from dm_agent.cli import _crear_parser
from dm_agent.esquemas import Campaña
from dm_agent.esquemas.seleccion_campana import CampañaSeleccionada
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.estado.seleccion import (
    ErrorResolucionCampaña,
    ErrorSeleccionInvalida,
    cargar_seleccion_de_campaña,
    guardar_seleccion_de_campaña,
    ruta_seleccion,
)
from dm_agent.nucleo import bucle
from dm_agent.nucleo.bucle import SesionInteractiva

REGISTRADA = "campana_registrada"
OTRA = "campana_otra"


class _SinRed(httpx.Client):
    """Transporte que hace visible cualquier intento de hablar con el LLM.

    El arranque no debe invocar al modelo; si alguien lo cambiara, el fallo sería un
    `AssertionError` en la pila y no un timeout a `127.0.0.1:1`.
    """

    def request(self, *args, **kwargs):  # pragma: no cover - debe ser inalcanzable
        raise AssertionError("el arranque no puede hacer red")


def _escribir_config(tmp_path: Path, *, campaña_activa: str | None = REGISTRADA) -> Path:
    """Config mínima válida bajo `tmp_path/config`; `storage` apunta a `tmp_path`.

    `ClienteLLM.desde_config` exige `modelos.json` **y** `perfiles.json` con forma real, así que se
    escriben los tres ficheros. `campaña_activa` es opcional: se puede omitir para ejercitar la
    ausencia total (paso 3 sin la clave).
    """
    config = tmp_path / "config"
    config.mkdir(parents=True, exist_ok=True)
    (config / "modelos.json").write_text(
        json.dumps(
            {
                "version": 1,
                "endpoints": {
                    "local_prueba": {
                        "base_url": "http://127.0.0.1:1/v1",
                        "tipo": "openai-compatible",
                        "backend": "vllm",
                    }
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (config / "perfiles.json").write_text(
        json.dumps(
            {
                "version": 1,
                "perfiles": {
                    "rapido": {
                        "endpoint": "local_prueba",
                        "modelo": "modelo-prueba",
                        "max_tokens": 256,
                        "temperatura": 0.7,
                    }
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    proyecto: dict[str, object] = {
        "nombre": "prueba",
        "perfil_por_defecto": "rapido",
        "rutas": {"storage": str(tmp_path)},
    }
    if campaña_activa is not None:
        proyecto["campaña_activa"] = campaña_activa
    (config / "proyecto.json").write_text(
        json.dumps(proyecto, ensure_ascii=False), encoding="utf-8"
    )
    return config


def _registrar(storage: Path, campaña_id: str) -> None:
    """Monta una campaña **registrada**: `meta.json` válido por el escritor del dueño."""
    gestor = GestorEstado(storage)
    campaña = Campaña(id=campaña_id, nombre=f"Campaña {campaña_id}")
    gestor.escribir_meta_por_texto(campaña_id, texto_meta_persistido(campaña))


def _montar_legacy(storage: Path, campaña_id: str) -> None:
    """Campaña **legacy**: directorio sin `meta.json` (responsabilidad de R1-06)."""
    (storage / "campañas" / campaña_id / "fichas").mkdir(parents=True, exist_ok=True)


def _montar_corrupta(storage: Path, campaña_id: str) -> None:
    """Campaña **corrupta**: `meta.json` que no se entiende (responsabilidad de R1-05)."""
    ruta = storage / "campañas" / campaña_id / "meta.json"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("{ esto no es JSON", encoding="utf-8")


def _arrancar(tmp_path: Path, **kwargs: object) -> SesionInteractiva:
    """Construye `SesionInteractiva` con dirs inyectados; sin red, sin config del repo."""
    return SesionInteractiva(
        config_dir=_escribir_config(
            tmp_path,
            campaña_activa=kwargs.pop("campaña_activa", REGISTRADA),  # type: ignore[arg-type]
        ),
        http_client=_SinRed(),
        storage_dir=tmp_path,
        **kwargs,  # type: ignore[arg-type]
    )


# -- T-CLI-1 / T-CLI-1b: contrato de argparse ---------------------------------


def test_t_cli_1_campana_sin_argumento_es_systemexit() -> None:
    """T-CLI-1: `--campaña` **exige** argumento; sin él, argparse aborta con `SystemExit`."""
    parser = _crear_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["--campaña"])


def test_t_cli_1b_no_existe_el_alias_ascii_campana() -> None:
    """T-CLI-1b (C-19): el parser **no** acepta `--campana` (el alias ASCII no es de R1-04, A-3).

    Se comprueba en las dos direcciones: el flag con tilde está registrado y el sin tilde **no**
    aparece entre las opciones, de modo que un alias colado por descuido sería rojo.
    """
    parser = _crear_parser()
    acciones = set(parser._option_string_actions)
    assert "--campaña" in acciones
    assert "--campana" not in acciones
    with pytest.raises(SystemExit):
        parser.parse_args(["--campana", "x"])


def test_campana_es_ortogonal_a_nueva_y_continuar() -> None:
    """§1.3/§5.4.4: `--campaña` no entra en el grupo mutuamente excluyente de `--nueva`/`--continuar`.

    Se comprueba que las dos combinaciones parsean sin `SystemExit`: si estuviera en el grupo,
    `--campaña` junto con `--nueva` abortaría.
    """
    parser = _crear_parser()
    assert parser.parse_args(["--campaña", "x", "--nueva"]).campaña == "x"
    assert parser.parse_args(["--campaña", "x", "--continuar"]).campaña == "x"


# -- T-CLI-2 / T-CLI-8 / T-CLI-13: explícita válida resuelve y persiste -------


def test_t_cli_2_campana_explicita_registrada_fija_el_id_y_persiste(tmp_path: Path) -> None:
    """T-CLI-2: `--campaña <registrada>` ⇒ `campaña_id == id` **y** el artefacto queda escrito.

    C-1: los **bytes** del `proyecto.json` inyectado son idénticos antes y después (el arranque no
    escribe la configuración; la fuente de verdad del operador se persiste solo en el artefacto).
    """
    _registrar(tmp_path, REGISTRADA)
    config = _escribir_config(tmp_path)
    proyecto_antes = (config / "proyecto.json").read_bytes()

    ctx = SesionInteractiva(
        config_dir=config, http_client=_SinRed(), storage_dir=tmp_path, campaña=REGISTRADA
    )

    assert ctx.campaña_id == REGISTRADA
    assert (config / "proyecto.json").read_bytes() == proyecto_antes
    artefacto = ruta_seleccion(tmp_path)
    assert artefacto.is_file()
    assert cargar_seleccion_de_campaña(tmp_path) == CampañaSeleccionada(campaña_id=REGISTRADA)


def test_t_cli_13_la_ruta_persistida_es_ascii(tmp_path: Path) -> None:
    """T-CLI-13 (A-1): el artefacto es `seleccion_campana.json` (ASCII); la variante con ñ no existe."""
    _registrar(tmp_path, REGISTRADA)
    _arrancar(tmp_path, campaña=REGISTRADA)

    assert (tmp_path / "seleccion_campana.json").is_file()
    assert not (tmp_path / "seleccion_campaña.json").exists()


def test_t_cli_8_la_persistencia_sobrevive_al_segundo_arranque(tmp_path: Path) -> None:
    """T-CLI-8: el segundo arranque sin `--campaña` resuelve por la **persistida**, no por legacy.

    La discriminación es lo que hace válida la prueba: el segundo arranque se monta con una
    `campaña_activa` **distinta** (`campana_heredada`, legacy y no registrada). Si el arranque
    ignorara el artefacto y cayera al paso 3, `campaña_id` sería `campana_heredada`; solo la
    persistida puede dar `REGISTRADA`. Sin esa diferencia, el aserto pasaría con las dos vías y no
    probaría nada sobre la persistencia.
    """
    _registrar(tmp_path, REGISTRADA)
    _montar_legacy(tmp_path, "campana_heredada")
    _arrancar(tmp_path, campaña=REGISTRADA)

    # La config del segundo arranque apunta a una campaña legacy, no a la persistida.
    ctx2 = _arrancar(tmp_path, campaña_activa="campana_heredada")

    assert ctx2.campaña_id == REGISTRADA


def test_la_via_persistida_no_reescribe_el_artefacto(tmp_path: Path) -> None:
    """La vía persistida **no** reescribe: el artefacto conserva su `mtime`/bytes.

    Si el arranque reescribiera el artefacto en cada lectura, la persistencia dejaría de ser un
    dato del operador y pasaría a ser un efecto del arranque.

    El segundo arranque usa una `campaña_activa` **distinta** (legacy `campana_heredada`) para que
    la prueba discrimine: si el arranque ignorara el artefacto y resolviera por legacy, el
    `campaña_id` sería `campana_heredada` —se aserta que **no**— y, además, la vía legacy no
    reescribiría el artefacto por casualidad, así que el aserto de `campaña_id` es el que evita que
    un arranque que ignora el artefacto pase en verde.
    """
    _registrar(tmp_path, REGISTRADA)
    _montar_legacy(tmp_path, "campana_heredada")
    _arrancar(tmp_path, campaña=REGISTRADA)
    artefacto = ruta_seleccion(tmp_path)
    mtime_antes = artefacto.stat().st_mtime_ns
    bytes_antes = artefacto.read_bytes()

    ctx = _arrancar(tmp_path, campaña_activa="campana_heredada")

    assert ctx.campaña_id == REGISTRADA
    assert artefacto.read_bytes() == bytes_antes
    assert artefacto.stat().st_mtime_ns == mtime_antes


# -- La persistencia ocurre SOLO en la vía explícita --------------------------


def test_la_via_legacy_no_persiste_el_artefacto(tmp_path: Path) -> None:
    """C-10: el fallback legacy resuelve, pero W4 **no** lo admite (W4-A1=A) ni lo persiste.

    La vía legacy resuelve el target (tolerante a no registrada) pero el storage clase B sin
    `M` no entra en gameplay: no promueve la campaña a persistida, no escribe `meta.json`.
    """
    _montar_legacy(tmp_path, "campana_heredada")
    with pytest.raises(ErrorResolucionCampaña):
        _arrancar(tmp_path, campaña_activa="campana_heredada")

    assert not ruta_seleccion(tmp_path).exists()
    assert not (tmp_path / "campañas" / "campana_heredada" / "meta.json").exists()


def test_la_ausencia_total_es_error_sin_default_campana_demo(tmp_path: Path) -> None:
    """D-6: sin `--campaña`, sin persistida y sin `campaña_activa` ⇒ error, **no** `campana_demo`.

    La línea legacy `self.campaña_id = self.proyecto.get("campaña_activa", "campana_demo")`
    desaparece en W4: una campaña sin fuente es un error accionable, no un default silencioso. El
    `campana_demo` de la config se registra como campaña real en el montaje para que un default
    cableado lo encontraría y el aserto no fuera vacuo.
    """
    _registrar(tmp_path, "campana_demo")
    config = _escribir_config(tmp_path, campaña_activa=None)

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        SesionInteractiva(config_dir=config, http_client=_SinRed(), storage_dir=tmp_path)

    assert "campaña" in str(excinfo.value).lower()
    assert not ruta_seleccion(tmp_path).exists()


def test_explicita_invalida_no_persiste_nada(tmp_path: Path) -> None:
    """§5.4.1 paso 1: una explícita **inválida** no escribe el artefacto (cero escritura)."""
    _registrar(tmp_path, REGISTRADA)

    with pytest.raises(ErrorResolucionCampaña):
        _arrancar(tmp_path, campaña="no_existe")

    assert not ruta_seleccion(tmp_path).exists()


# -- T-RES: precedencia e invalidez (sin fallback) ----------------------------


def test_explicita_inexistente_con_persistida_valida_es_error(tmp_path: Path) -> None:
    """§5.3: explícita inválida **no cae** a la persistida válida; error temprano."""
    _registrar(tmp_path, REGISTRADA)
    _registrar(tmp_path, OTRA)
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id=OTRA))

    with pytest.raises(ErrorResolucionCampaña):
        _arrancar(tmp_path, campaña="no_existe")


def test_explicita_legacy_es_error_y_no_arranca(tmp_path: Path) -> None:
    """T-RES-8: `--campaña <legacy>` ⇒ error accionable, no arranca (ni cae a la persistida)."""
    _registrar(tmp_path, REGISTRADA)
    _montar_legacy(tmp_path, "campana_heredada")
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id=REGISTRADA))

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        _arrancar(tmp_path, campaña="campana_heredada")

    assert "no registrada" in str(excinfo.value)


def test_explicita_corrupta_es_error(tmp_path: Path) -> None:
    """Explícita que apunta a una campaña corrupta (`meta.json` ilegible) ⇒ error (R1-05)."""
    _montar_corrupta(tmp_path, "campana_corrupta")

    with pytest.raises(ErrorResolucionCampaña):
        _arrancar(tmp_path, campaña="campana_corrupta")


def test_explicita_valida_gana_a_persistida_rota_y_la_reemplaza(tmp_path: Path) -> None:
    """Explicita válida + persistida **roto** ⇒ gana la explícita, y el artefacto se reescribe.

    La persistida corrupta no puede estorbar a una explícita válida (paso 1 retorna antes de leer
    el artefacto), y tras resolver bien la explícita, la persistencia del paso 2 la reemplaza por un
    artefacto válido.
    """
    _registrar(tmp_path, REGISTRADA)
    ruta_seleccion(tmp_path).write_text("{ roto", encoding="utf-8")

    ctx = _arrancar(tmp_path, campaña=REGISTRADA)

    assert ctx.campaña_id == REGISTRADA
    assert cargar_seleccion_de_campaña(tmp_path) == CampañaSeleccionada(campaña_id=REGISTRADA)


def test_persistida_apunta_a_inexistente_es_error_sin_fallback(tmp_path: Path) -> None:
    """Persistida válida que apunta a una campaña inexistente ⇒ error, **no** cae a legacy."""
    _montar_legacy(tmp_path, "campana_heredada")
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id="no_existe"))

    with pytest.raises(ErrorResolucionCampaña):
        _arrancar(tmp_path, campaña_activa="campana_heredada")


def test_persistida_corrupta_es_error_sin_fallback(tmp_path: Path) -> None:
    """Artefacto persistido no-JSON en el arranque ⇒ `ErrorSeleccionInvalida`, sin fallback a legacy."""
    _montar_legacy(tmp_path, "campana_heredada")
    ruta_seleccion(tmp_path).write_text("{ roto", encoding="utf-8")

    with pytest.raises(ErrorSeleccionInvalida):
        _arrancar(tmp_path, campaña_activa="campana_heredada")


# -- T-CLI-7: fallo de persistencia (D-11) ------------------------------------


def test_t_cli_7_fallo_de_escritura_aborta_el_arranque(tmp_path: Path, monkeypatch) -> None:
    """T-CLI-7 (D-11): si la escritura del artefacto falla, el arranque **falla**, no arranca sin persistir.

    Inyección determinista (N6): se hace fallar el **símbolo donde se usa** (`bucle.guardar_seleccion_de_campaña`)
    con `OSError`, no con `chmod` (que bajo macOS/root no bloquea de forma fiable).
    """
    _registrar(tmp_path, REGISTRADA)

    def _falla(*args, **kwargs):
        raise OSError("disco lleno (inyectado)")

    monkeypatch.setattr(bucle, "guardar_seleccion_de_campaña", _falla)

    with pytest.raises(ErrorResolucionCampaña):
        _arrancar(tmp_path, campaña=REGISTRADA)

    assert not ruta_seleccion(tmp_path).exists()


def test_el_orden_es_resolver_luego_persistir_luego_reparar(tmp_path: Path, monkeypatch) -> None:
    """§5.4.1/N4: el arranque explícito sigue el orden resolver → persistir → asignar → reparar.

    El aserto es sobre el **orden de las llamadas**, no sobre su ocurrencia: se envuelven
    `bucle.resolver_campaña`, `bucle.guardar_seleccion_de_campaña` y
    `SesionInteractiva._reparar_arranque` para apuntar cada invocación en una lista compartida. Si
    el arranque persistiera antes de resolver (persistiría un id no validado) o reparara antes de
    persistir, el orden de la lista lo delataría.
    """
    _registrar(tmp_path, REGISTRADA)
    orden: list[str] = []

    resolucion_real = bucle.resolver_campaña
    persistencia_real = bucle.guardar_seleccion_de_campaña
    reparacion_real = SesionInteractiva._reparar_arranque

    def _resolver(*args, **kwargs):
        orden.append("resolver")
        return resolucion_real(*args, **kwargs)

    def _persistir(*args, **kwargs):
        orden.append("persistir")
        return persistencia_real(*args, **kwargs)

    def _reparar(self, campaña_id):
        orden.append("reparar")
        return reparacion_real(self, campaña_id)

    monkeypatch.setattr(bucle, "resolver_campaña", _resolver)
    monkeypatch.setattr(bucle, "guardar_seleccion_de_campaña", _persistir)
    monkeypatch.setattr(SesionInteractiva, "_reparar_arranque", _reparar)

    ctx = _arrancar(tmp_path, campaña=REGISTRADA)

    assert ctx.campaña_id == REGISTRADA
    assert orden == ["resolver", "persistir", "reparar"]


def test_el_fallo_de_persistencia_no_alcanza_la_reparacion(tmp_path: Path, monkeypatch) -> None:
    """D-11: si la persistencia falla, el arranque aborta **antes** de `_reparar_arranque`.

    No basta con que el arranque levante: hay que probar que el aborto ocurre **antes** de la
    reparación, que muta estado (cierra el pendiente de la campaña). Si `_reparar_arranque`
    corriera antes del fallo de escritura, el arranque habría tocado estado antes de abortar; el
    espía lo mide.
    """
    _registrar(tmp_path, REGISTRADA)
    reparado: list[str] = []

    def _falla(*args, **kwargs):
        raise OSError("disco lleno (inyectado)")

    def _reparar(self, campaña_id):
        reparado.append(campaña_id)

    monkeypatch.setattr(bucle, "guardar_seleccion_de_campaña", _falla)
    monkeypatch.setattr(SesionInteractiva, "_reparar_arranque", _reparar)

    with pytest.raises(ErrorResolucionCampaña):
        _arrancar(tmp_path, campaña=REGISTRADA)

    assert reparado == []
    assert not ruta_seleccion(tmp_path).exists()


# -- T-CLI-6 / T-CLI-6b: errores CLI como mensaje, return 2, sin traza --------


def _main_con_dirs(tmp_path, monkeypatch, argv):
    """Ejecuta `cli.main(argv)` con `SesionInteractiva` fijado a los dirs de `tmp_path`.

    `main` no acepta `config_dir`/`storage_dir`, así que se sustituye `cli.SesionInteractiva` por un
    parcial que los inyecta: así el camino productivo de `main` (parser + `try` + despacho) se
    ejercita de verdad, sin subproceso.
    """
    config = _escribir_config(tmp_path)
    parcial = functools.partial(
        SesionInteractiva, config_dir=config, http_client=_SinRed(), storage_dir=tmp_path
    )
    monkeypatch.setattr(cli, "SesionInteractiva", parcial)
    monkeypatch.setattr(cli, "repl", lambda ctx: 0)
    return cli.main(argv)


def test_t_cli_6_campana_inexistente_devuelve_2_sin_traza(tmp_path, monkeypatch, capsys) -> None:
    """T-CLI-6 (C-15): `--campaña <inexistente>` ⇒ `main` devuelve 2, mensaje y **sin** `Traceback`."""
    _registrar(tmp_path, REGISTRADA)

    code = _main_con_dirs(tmp_path, monkeypatch, ["--campaña", "no_existe"])

    out = capsys.readouterr().out
    assert code == 2
    assert "No se pudo iniciar" in out
    assert "Traceback" not in out


def test_t_cli_6b_artefacto_no_json_devuelve_2_sin_traza(tmp_path, monkeypatch, capsys) -> None:
    """T-CLI-6b: `seleccion_campana.json` no-JSON en `storage/` ⇒ `main` devuelve 2, sin `Traceback`.

    Es la razón de capturar **también** `ErrorSeleccionInvalida`: sin ella, un artefacto malformado
    en el arranque imprimiría traza (L3 de la ronda 6).
    """
    _montar_legacy(tmp_path, "campana_heredada")
    ruta_seleccion(tmp_path).write_text("{ roto", encoding="utf-8")

    code = _main_con_dirs(tmp_path, monkeypatch, [])

    out = capsys.readouterr().out
    assert code == 2
    assert "No se pudo iniciar" in out
    assert "Traceback" not in out


def test_una_excepcion_inesperada_no_queda_absorbida(tmp_path, monkeypatch) -> None:
    """El `except` nombra las dos clases; una excepción inesperada **no** se convierte en `return 2`.

    Es la salvaguarda contra un `except Exception` laxo. La prueba va **por `cli.main([])`**, que es
    donde vive el `except`: si se montara dentro de `SesionInteractiva`, un `except Exception`
    añadido a `main` no aparecería en el test y la guarda sería vacua. `main` delega en
    `cli.SesionInteractiva`, que aquí se sustituye por una función que levanta `RuntimeError`; el
    aserto es que `main` **propaga** la excepción en vez de degradarla a un mensaje de
    configuración con `return 2`.
    """

    def _explota(*args, **kwargs):
        raise RuntimeError("fallo inesperado que NO debe capturarse")

    monkeypatch.setattr(cli, "SesionInteractiva", _explota)

    with pytest.raises(RuntimeError):
        cli.main([])
