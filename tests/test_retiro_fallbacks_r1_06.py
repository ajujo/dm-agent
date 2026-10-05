"""R1-06 W6 — retirada de fallbacks legacy (FB-1 `Sesion.ultima`, FB-2 `campaña_activa`).

Focal de W6. Cubre, a nivel de producto:

* **FB-2** retirada de la resolución runtime: sin `--campaña` ni selector persistido el arranque
  falla cerrado; `campaña_activa` no decide nada y sobrevive sólo como **evidencia de migración**.
* **FB-1** retirada de la continuación: la autoridad de sesión es `M.sesion_id` (R1-05 §14.4);
  `Sesion.ultima` (por `mtime`) no se consulta.
* El admin (`migrar-storage --campaña`) sigue alcanzando L3 sin depender del resolver runtime.
* Runtime read-only: 0 escrituras de migración; `config/proyecto.json` byte-estable.

Todos los casos usan `tmp_path`; nunca `./storage` real. Sin subprocesos.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
import pytest

from dm_agent import cli
from dm_agent.esquemas import Campaña
from dm_agent.esquemas.seleccion_campana import CampañaSeleccionada
from dm_agent.estado import migracion as mig
from dm_agent.estado import migracion_deteccion as md
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.estado.seleccion import (
    ErrorResolucionCampaña,
    ErrorSeleccionInvalida,
    guardar_seleccion_de_campaña,
    ruta_seleccion,
)
from dm_agent.nucleo.bucle import SesionInteractiva
from dm_agent.persistencia.sesion import _bytes_apertura
from tests import _r1_06_harness as h06
from tests._r1_05_harness import w6 as h6

A = "campana_a"
B = "campana_b"


class _SinRed(httpx.Client):
    def request(self, *args, **kwargs):  # pragma: no cover - inalcanzable
        raise AssertionError("el arranque no puede hacer red")


def _escribir_config(raiz: Path, *, campana_activa: str | None = None) -> Path:
    config = raiz / "config"
    config.mkdir(parents=True, exist_ok=True)
    (config / "modelos.json").write_text(
        json.dumps(
            {
                "version": 1,
                "endpoints": {
                    "l": {
                        "base_url": "http://127.0.0.1:1/v1",
                        "tipo": "openai-compatible",
                        "backend": "vllm",
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    (config / "perfiles.json").write_text(
        json.dumps(
            {
                "version": 1,
                "perfiles": {"rapido": {"endpoint": "l", "modelo": "m", "max_tokens": 8}},
            }
        ),
        encoding="utf-8",
    )
    proyecto: dict[str, object] = {
        "nombre": "p",
        "perfil_por_defecto": "rapido",
        "rutas": {"storage": str(raiz)},
    }
    if campana_activa is not None:
        proyecto["campaña_activa"] = campana_activa
    (config / "proyecto.json").write_text(json.dumps(proyecto), encoding="utf-8")
    return config


def _registrar(raiz: Path, cid: str) -> None:
    gestor = GestorEstado(raiz)
    gestor.escribir_meta_por_texto(cid, texto_meta_persistido(Campaña(id=cid, nombre=cid)))


def _arrancar(raiz: Path, **kwargs: object) -> SesionInteractiva:
    return SesionInteractiva(
        config_dir=_escribir_config(raiz, campana_activa=kwargs.pop("campaña_activa", None)),  # type: ignore[arg-type]
        http_client=_SinRed(),
        storage_dir=raiz,
        **kwargs,  # type: ignore[arg-type]
    )


def _firma(raiz: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(raiz)): p.read_bytes() for p in sorted(raiz.rglob("*")) if p.is_file()
    }


def _montar_current(
    raiz: Path, cid: str = A, cabecera_campaña: str | None = None, sesion_id: str = "s-aut"
) -> str:
    """Estado CURRENT coherente (M v2 + sesión) con `M.sesion_id=sesion_id` (harness W6)."""
    cabecera = _bytes_apertura(cabecera_campaña or cid, h6.TIMESTAMP)
    h6.montar_campaña(raiz, campaña_id=cid, sesion_id=sesion_id, cabecera=cabecera)
    _registrar(raiz, cid)
    return sesion_id


# ---------------------------------------------------------------------------
# FB-2 — resolución runtime
# ---------------------------------------------------------------------------


def test_fb2_campana_activa_no_decide_el_arranque(tmp_path: Path) -> None:
    """`campaña_activa` sola (campaña registrada y current) **no** resuelve: error accionable.

    Es el negro load-bearing de FB-2: el resultado no se debe al gate de storage (la campaña
    sería admisible), sino a que `campaña_activa` ya no es autoridad.
    """
    _montar_current(tmp_path, A)

    with pytest.raises(ErrorResolucionCampaña, match="no hay campaña seleccionada"):
        _arrancar(tmp_path, campaña_activa=A)


def test_fb2_selector_gana_a_campana_activa(tmp_path: Path) -> None:
    """El selector persistido gana a `campaña_activa` (que queda irrelevante)."""
    _montar_current(tmp_path, A)
    _montar_current(tmp_path, B, sesion_id="s-b")
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id=A))

    ctx = _arrancar(tmp_path, campaña_activa=B)

    assert ctx.campaña_id == A


def test_fb2_explicita_gana_a_todo(tmp_path: Path) -> None:
    """`--campaña` explícita gana a selector y a `campaña_activa`."""
    _montar_current(tmp_path, A)
    _montar_current(tmp_path, B, sesion_id="s-b")
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id=A))

    ctx = _arrancar(tmp_path, campaña=B, campaña_activa=A)

    assert ctx.campaña_id == B


def test_fb2_sin_fuentes_es_error(tmp_path: Path) -> None:
    """Sin `--campaña`, sin selector y sin `campaña_activa` ⇒ error, no default."""
    with pytest.raises(ErrorResolucionCampaña, match="no hay campaña seleccionada"):
        _arrancar(tmp_path)


def test_fb2_explicita_invalida_no_cae_a_campana_activa(tmp_path: Path) -> None:
    """Una `--campaña` inválida **no** cae a `campaña_activa`."""
    _montar_current(tmp_path, A)

    with pytest.raises(ErrorResolucionCampaña):
        _arrancar(tmp_path, campaña="no_existe", campaña_activa=A)


def test_fb2_selector_invalido_no_cae_a_campana_activa(tmp_path: Path, monkeypatch) -> None:
    """Un selector ilegible **no** cae a `campaña_activa`."""
    _montar_current(tmp_path, A)
    ruta = tmp_path / "seleccion_campana.json"
    ruta.write_text("{ roto", encoding="utf-8")

    with pytest.raises(ErrorSeleccionInvalida):
        _arrancar(tmp_path, campaña_activa=A)


def test_fb2_runtime_readonly_y_config_byte_estable(tmp_path: Path) -> None:
    """El arranque que falla por falta de selección no escribe nada ni toca `proyecto.json`."""
    _registrar(tmp_path, A)
    config = _escribir_config(tmp_path, campana_activa=A)
    proyecto_antes = (config / "proyecto.json").read_bytes()
    antes = _firma(tmp_path)

    with pytest.raises(ErrorResolucionCampaña):
        _arrancar(tmp_path, campaña_activa=A)

    assert _firma(tmp_path) == antes
    assert (config / "proyecto.json").read_bytes() == proyecto_antes
    assert not ruta_seleccion(tmp_path).exists()
    assert not (tmp_path / "campañas" / A / "estado_partida.json").exists()
    assert not (tmp_path / "campañas" / A / "migracion").exists()


# ---------------------------------------------------------------------------
# FB-2 — sólo input de migración (evidencia), nunca autoridad
# ---------------------------------------------------------------------------


def test_fb2_es_evidencia_de_migracion_no_autoridad(tmp_path: Path) -> None:
    """`campaña_activa` se surfacea como evidencia de migración; no elige target."""
    h06.crear_campana_legacy(tmp_path, A)

    diagnostico = md.diagnosticar_storage(tmp_path, A, campaña_activa=B)

    assert diagnostico.campaña_activa_legacy == B  # evidencia observada
    # No cambia la clase declarada por el storage ni convierte A en current.
    assert not (tmp_path / "campañas" / A / "meta.json").exists()


def test_migracion_explicita_alcanza_l3_no_registrada(tmp_path: Path) -> None:
    """El admin migra una L3 por identidad explícita, sin pasar por el resolver runtime."""
    h06.crear_campana_legacy(tmp_path, A)

    resultado = mig.migrar_campaña_legacy(tmp_path, A)

    assert resultado.ya_registrada is False
    assert (tmp_path / "campañas" / A / "meta.json").is_file()


def test_legacy_input_no_sobreescribe_target_admin_explicito(tmp_path: Path) -> None:
    """`campaña_activa=A` no redirige un `migrar-storage --campaña B` explícito."""
    h06.crear_campana_legacy(tmp_path, A)
    h06.crear_campana_legacy(tmp_path, B)
    _escribir_config(tmp_path, campana_activa=A)  # presente, pero el admin no la consulta

    codigo = cli.main(["migrar-storage", "--storage", str(tmp_path), "--campaña", B])

    assert codigo == 0
    assert (tmp_path / "campañas" / B / "meta.json").is_file()
    assert not (tmp_path / "campañas" / A / "meta.json").exists()


# ---------------------------------------------------------------------------
# FB-1 — autoridad de sesión = M.sesion_id
# ---------------------------------------------------------------------------


def test_fb1_continuar_usa_m_sesion_id_no_mtime(tmp_path: Path) -> None:
    """`continuar_ultima` abre `M.sesion_id`, no la sesión de mayor `mtime`."""
    sid = _montar_current(tmp_path, A, sesion_id="s-vieja")
    # Ruido con mtime posterior y campaña distinta: si se usara mtime, el binding la rechazaría.
    ruido = tmp_path / "sesiones" / "zzz-nueva.jsonl"
    ruido.write_bytes(_bytes_apertura(B, h6.TIMESTAMP))
    os.utime(ruido, (4_000_000_000, 4_000_000_000))

    ctx = _arrancar(tmp_path, campaña=A)
    mensaje = ctx.continuar_ultima()

    assert ctx.sesion is not None and ctx.sesion.id == sid
    assert "Continuando sesión" in mensaje


def test_fb1_sesion_autoritativa_de_otra_campana_fail_closed(tmp_path: Path) -> None:
    """Una sesión autoritativa que declara otra campaña no se abre (fail-closed)."""
    _montar_current(tmp_path, A, cabecera_campaña=B)

    with pytest.raises(ErrorResolucionCampaña):
        _arrancar(tmp_path, campaña=A)


def test_fb1_sesion_autoritativa_ausente_fail_closed(tmp_path: Path) -> None:
    """Si el fichero de la sesión autoritativa falta, el arranque falla cerrado."""
    _montar_current(tmp_path, A, sesion_id="s-aut")
    (tmp_path / "sesiones" / "s-aut.jsonl").unlink()

    with pytest.raises(ErrorResolucionCampaña):
        _arrancar(tmp_path, campaña=A)


def test_fb1_continuar_sin_resultado_no_muta(tmp_path: Path) -> None:
    """`--continuar` sobre una sesión de otra campaña no muta el `.jsonl`."""
    sid = _montar_current(tmp_path, A, cabecera_campaña=B, sesion_id="s-otra")
    ruta = tmp_path / "sesiones" / f"{sid}.jsonl"
    antes = ruta.read_bytes()

    with pytest.raises(ErrorResolucionCampaña):
        _arrancar(tmp_path, campaña=A)

    assert ruta.read_bytes() == antes


def test_nueva_sesion_con_autoridad_moderna(tmp_path: Path) -> None:
    """`--nueva` (sesión nueva) funciona con selección moderna, sin `Sesion.ultima`."""
    _montar_current(tmp_path, A)

    ctx = _arrancar(tmp_path, campaña=A)
    mensaje = ctx.nueva_sesion()

    assert ctx.campaña_id == A
    assert ctx.sesion is not None
    assert "Sesión nueva" in mensaje


def test_continuar_con_autoridad_moderna(tmp_path: Path) -> None:
    """`--continuar` con autoridad moderna abre `M.sesion_id` sin error ni aviso."""
    sid = _montar_current(tmp_path, A)

    ctx = _arrancar(tmp_path, campaña=A)
    mensaje = ctx.continuar_ultima()

    assert ctx.sesion is not None and ctx.sesion.id == sid
    assert "Continuando sesión" in mensaje


# ---------------------------------------------------------------------------
# Guardas de retirada (FB-1: ningún camino de selección usa Sesion.ultima)
# ---------------------------------------------------------------------------


def test_guard_bucle_no_usa_sesion_ultima() -> None:
    """Guard: `nucleo/bucle.py` (dueño de la continuación) no llama a `Sesion.ultima`."""
    import ast

    raiz = Path(__file__).resolve().parents[1] / "src" / "dm_agent"
    arbol = ast.parse((raiz / "nucleo" / "bucle.py").read_text(encoding="utf-8"))
    usos = [
        nodo.attr
        for nodo in ast.walk(arbol)
        if isinstance(nodo, ast.Attribute) and nodo.attr == "ultima"
    ]
    assert usos == [], f"bucle.py vuelve a usar `.ultima` como autoridad: {usos}"


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
