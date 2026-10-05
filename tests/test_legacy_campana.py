"""R1-06 W6 — retirada del fallback legacy `campaña_activa` en el borde de arranque.

Bajo R1-04 W7 el borde avisaba por stderr cuando el resolver ganaba por la vía `legacy`
(paso 3: `campaña_activa` de `config/proyecto.json`). **R1-06 W6 retira esa vía**: sin
`--campaña` ni selección persistida, el arranque **falla cerrado** (error accionable) y
`campaña_activa` no decide nada. `campaña_activa` sobrevive sólo como evidencia de migración
(W1), nunca como autoridad de runtime.

Este banco comprueba, a nivel de `SesionInteractiva`/`cli.main` (borde productivo real):

* `campaña_activa` **solo** (aunque apunte a una campaña registrada y existente) ⇒ no resuelve;
* `--campaña` y la selección persistida **ganan** a `campaña_activa` (que queda irrelevante);
* no se emite ningún aviso de deprecación legacy (esa vía ya no existe);
* el error de no-selección orienta a `--campaña`/selector, no a editar `proyecto.json`;
* `config/proyecto.json` queda byte-estable y no se crea selector ni `meta.json`.

Todos los casos usan `tmp_path` y un `http_client` sin red. **No se lanza ningún subproceso.**
"""

from __future__ import annotations

import functools
import json
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path

import httpx
import pytest

from dm_agent import cli
from dm_agent.esquemas import Campaña
from dm_agent.esquemas.seleccion_campana import CampañaSeleccionada
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.estado.seleccion import (
    ErrorResolucionCampaña,
    guardar_seleccion_de_campaña,
    ruta_seleccion,
)
from dm_agent.nucleo.bucle import SesionInteractiva

REGISTRADA = "campana_registrada"
OTRA_REGISTRADA = "campana_otra"
LEGACY = "campana_heredada"


class _SinRed(httpx.Client):
    """Transporte que hace visible cualquier intento de hablar con el LLM."""

    def request(self, *args, **kwargs):  # pragma: no cover - debe ser inalcanzable
        raise AssertionError("el arranque no puede hacer red")


def _escribir_config(tmp_path: Path, *, campaña_activa: str | None = LEGACY) -> Path:
    """Config mínima válida bajo `tmp_path/config`; `storage` apunta a `tmp_path`."""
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


def _arrancar(tmp_path: Path, **kwargs: object) -> SesionInteractiva:
    """Construye `SesionInteractiva` con dirs inyectados; sin red, sin config del repo."""
    return SesionInteractiva(
        config_dir=_escribir_config(
            tmp_path,
            campaña_activa=kwargs.pop("campaña_activa", LEGACY),  # type: ignore[arg-type]
        ),
        http_client=_SinRed(),
        storage_dir=tmp_path,
        **kwargs,  # type: ignore[arg-type]
    )


def _error_de_arranque(tmp_path: Path, **kwargs: object) -> tuple[str, str]:
    """Arranca capturando stderr; devuelve `(mensaje_de_error, stderr)`."""
    err = StringIO()
    with pytest.raises(ErrorResolucionCampaña) as excinfo, redirect_stderr(err):
        _arrancar(tmp_path, **kwargs)
    return str(excinfo.value), err.getvalue()


# -- 1. campaña_activa solo: NO resuelve (negro load-bearing de FB-2) ---------------


def test_campana_activa_solo_no_resuelve_aunque_la_campana_exista(tmp_path: Path) -> None:
    """`campaña_activa` apuntando a una campaña **registrada** y existente **no** resuelve.

    Es el negro central de W6: la campaña existe y es current (arrancaría si se seleccionara),
    pero sin `--campaña` ni selector el arranque falla. El resultado **no** se debe al gate de
    storage (la campaña sería admisible): se debe a que `campaña_activa` ya no es autoridad.
    """
    _registrar(tmp_path, REGISTRADA)

    mensaje, _err = _error_de_arranque(tmp_path, campaña_activa=REGISTRADA)

    assert "no hay campaña seleccionada" in mensaje
    assert "--campaña" in mensaje


def test_campana_activa_legacy_no_resuelve(tmp_path: Path) -> None:
    """`campaña_activa` apuntando a una campaña legacy tampoco resuelve."""
    _montar_legacy(tmp_path, LEGACY)

    mensaje, _err = _error_de_arranque(tmp_path, campaña_activa=LEGACY)

    assert "no hay campaña seleccionada" in mensaje


def test_no_se_emite_aviso_de_deprecacion_legacy(tmp_path: Path) -> None:
    """No hay aviso de deprecación: la vía legacy **no existe**, no se «avisa» de ella."""
    _registrar(tmp_path, REGISTRADA)

    _mensaje, err = _error_de_arranque(tmp_path, campaña_activa=REGISTRADA)

    assert "transitoria" not in err
    assert "no crea" not in err


# -- 2. explícita y persistida ganan a campaña_activa ------------------------------


def test_explicita_gana_a_campana_activa(tmp_path: Path) -> None:
    """`--campaña B` con `campaña_activa A` ⇒ se arranca B (A irrelevante)."""
    _registrar(tmp_path, REGISTRADA)
    _registrar(tmp_path, OTRA_REGISTRADA)

    ctx = _arrancar(tmp_path, campaña=OTRA_REGISTRADA, campaña_activa=REGISTRADA)

    assert ctx.campaña_id == OTRA_REGISTRADA


def test_persistida_gana_a_campana_activa(tmp_path: Path) -> None:
    """Selector persistido B con `campaña_activa A` ⇒ se arranca B."""
    _registrar(tmp_path, REGISTRADA)
    _registrar(tmp_path, OTRA_REGISTRADA)
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id=OTRA_REGISTRADA))

    ctx = _arrancar(tmp_path, campaña_activa=REGISTRADA)

    assert ctx.campaña_id == OTRA_REGISTRADA


# -- 3. UX del error y ausencia de mutaciones --------------------------------------


def test_error_no_sugiere_editar_proyecto(tmp_path: Path) -> None:
    """El error orienta a `--campaña`/selector, no a editar `proyecto.json` como autoridad."""
    _registrar(tmp_path, REGISTRADA)

    mensaje, _err = _error_de_arranque(tmp_path, campaña_activa=REGISTRADA)

    assert "--campaña" in mensaje
    assert "seleccion_campana.json" in mensaje
    assert "edita" not in mensaje.lower()


def test_config_byte_estable_y_sin_mutaciones(tmp_path: Path) -> None:
    """W6: no limpia `campaña_activa` ni crea estado. Config byte-estable; 0 selector/meta nuevos."""
    _montar_legacy(tmp_path, LEGACY)
    config = _escribir_config(tmp_path, campaña_activa=LEGACY)
    proyecto_antes = (config / "proyecto.json").read_bytes()
    meta = tmp_path / "campañas" / LEGACY / "meta.json"

    with pytest.raises(ErrorResolucionCampaña):
        SesionInteractiva(config_dir=config, http_client=_SinRed(), storage_dir=tmp_path)

    assert (config / "proyecto.json").read_bytes() == proyecto_antes
    assert not ruta_seleccion(tmp_path).exists(), "el arranque creó seleccion_campana.json"
    assert not meta.exists(), "el arranque creó/registró meta.json"


# -- 4. cli.main productivo: falla cerrado sin REPL --------------------------------


def test_cli_main_sin_seleccion_falla_sin_repl(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`cli.main([])` con solo `campaña_activa` ⇒ rc=2, mensaje accionable, sin traza ni REPL."""
    _registrar(tmp_path, REGISTRADA)
    config = _escribir_config(tmp_path, campaña_activa=REGISTRADA)
    parcial = functools.partial(
        SesionInteractiva, config_dir=config, http_client=_SinRed(), storage_dir=tmp_path
    )
    original_ctx = cli.SesionInteractiva
    original_repl = cli.repl
    cli.SesionInteractiva = parcial  # type: ignore[assignment]
    cli.repl = lambda _ctx: 0  # type: ignore[assignment]
    try:
        codigo = cli.main([])
    finally:
        cli.SesionInteractiva = original_ctx  # type: ignore[assignment]
        cli.repl = original_repl  # type: ignore[assignment]

    capturado = capsys.readouterr()
    assert codigo == 2
    assert "no hay campaña seleccionada" in capturado.out
    assert "Traceback" not in capturado.out
    assert "Traceback" not in capturado.err


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
