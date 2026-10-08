"""Tests focales R1-06 W4: reconciliación legacy clase B + integración de arranque.

Cubren el gate de arranque: clasificación W1 + decisión read-only W4 + handoff
administrativo W2 y frontera W5. El invariante load-bearing es **STARTUP MUST NOT MAKE
HISTORY UP**: el arranque no fabrica `M`, no registra, no reescribe `meta`/`M`, no crea
sesión y no migra por debajo de una `U`.

Todo sobre `tmp_path`; nunca sobre `./storage` real.

Autoridad: PLAN R1-06 §7.2/§8-W4; ADJUDICACION D2/D6; W4-CONTRACT.
"""

from __future__ import annotations

import functools
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from dm_agent import cli
from dm_agent.estado import migracion as mig
from dm_agent.estado.clasificacion_storage import SUBDIR_CAMPAÑAS, SUBDIR_SESIONES
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    EjecutorReplayReal,
    bootstrap_clase_a,
)
from dm_agent.nucleo import arranque, bucle
from dm_agent.nucleo.bucle import ErrorResolucionCampaña, SesionInteractiva
from tests import _r1_06_harness as h

TS = "2026-01-01T00:00:00+00:00"


# -- helpers ---------------------------------------------------------------- #


def _sha(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _firma(raiz: Path) -> list[tuple[str, int, str]]:
    return [
        (p.relative_to(raiz).as_posix(), p.stat().st_size, _sha(p))
        for p in sorted(raiz.rglob("*"))
        if p.is_file()
    ]


def _meta_valida(raiz: Path, cid: str) -> None:
    dir_c = raiz / SUBDIR_CAMPAÑAS / cid
    dir_c.mkdir(parents=True, exist_ok=True)
    (dir_c / "meta.json").write_text(json.dumps({"id": cid, "nombre": cid}), encoding="utf-8")


def _campana_legacy_l3(raiz: Path, cid: str) -> Path:
    return h.crear_campana_legacy(raiz, cid)


def _m_v1(cid: str) -> dict[str, Any]:
    return {
        "id": "m1",
        "campaña_id": cid,
        "personaje_activo_id": None,
        "fase_actual": "exploracion",
        "escena_actual": "",
        "turno": 0,
        "sesion_id": None,
        "version_schema": 1,
    }


def _escribir_m_v1(raiz: Path, cid: str) -> Path:
    ruta = raiz / SUBDIR_CAMPAÑAS / cid / "estado_partida.json"
    ruta.write_text(json.dumps(_m_v1(cid)), encoding="utf-8")
    return ruta


def _escribir_m_v2_nulo(raiz: Path, cid: str) -> Path:
    """`M` v2 en disco con las 7 fronteras a `null` (firma del migrador `001` = L5).

    Se escribe v2 **crudo** (el modelo ya exige v3): sigue siendo una entrada legal de
    `002`, que lo representa como v3 con `capitulo_id=""` sin fabricar capítulo (M1.7).
    """
    import json

    payload = {"id": "m1", "campaña_id": cid, "fase_actual": "exploracion", "version_schema": 2}
    ruta = raiz / SUBDIR_CAMPAÑAS / cid / "estado_partida.json"
    ruta.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return ruta


def _bootstrap_corriente(raiz: Path, cid: str) -> str:
    """Campaña CURRENT válida (clase A bootstrapeada)."""
    _meta_valida(raiz, cid)
    co = CoordinadorUnidad(raiz, cid, ejecutor_replay=EjecutorReplayReal(raiz, cid))
    return bootstrap_clase_a(co, timestamp=TS).sesion_id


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
                "perfiles": {
                    "rapido": {"endpoint": "l", "modelo": "m", "max_tokens": 64, "temperatura": 0.7}
                },
            }
        ),
        encoding="utf-8",
    )
    proyecto: dict[str, Any] = {
        "nombre": "p",
        "perfil_por_defecto": "rapido",
        "rutas": {"storage": str(raiz)},
    }
    if campana_activa is not None:
        proyecto["campaña_activa"] = campana_activa
    (config / "proyecto.json").write_text(json.dumps(proyecto), encoding="utf-8")
    return config


# -- unidad: reconciliar_arranque ------------------------------------------- #


def test_l3_insuficiente_migration_required_sin_writes(tmp_path: Path) -> None:
    _campana_legacy_l3(tmp_path, "a")
    antes = _firma(tmp_path)
    adm = arranque.admitir_unidad(tmp_path, "a")
    assert adm.estado is arranque.EstadoAdmision.DELEGADO_R1_06
    rec = arranque.reconciliar_arranque(tmp_path, "a", adm)
    assert rec.estado is arranque.EstadoReconciliacion.MIGRATION_REQUIRED
    assert rec.mutado is False
    assert "migrar-storage" in rec.motivo
    assert _firma(tmp_path) == antes
    dir_c = tmp_path / SUBDIR_CAMPAÑAS / "a"
    assert not (dir_c / "meta.json").exists()
    assert not (dir_c / "estado_partida.json").exists()


def test_l4_con_meta_recovery_required_sin_writes(tmp_path: Path) -> None:
    _campana_legacy_l3(tmp_path, "a")
    _meta_valida(tmp_path, "a")
    ruta_m = _escribir_m_v1(tmp_path, "a")
    m_antes = ruta_m.read_bytes()
    antes = _firma(tmp_path)
    adm = arranque.admitir_unidad(tmp_path, "a")
    assert adm.estado is arranque.EstadoAdmision.RECOVERY_REQUIRED
    rec = arranque.reconciliar_arranque(tmp_path, "a", adm)
    assert rec.estado is arranque.EstadoReconciliacion.RECOVERY_REQUIRED
    assert rec.mutado is False
    assert "migrar-storage" in rec.motivo
    assert ruta_m.read_bytes() == m_antes  # 0 reescritura de M
    assert _firma(tmp_path) == antes


def test_l4_sin_meta_migration_required(tmp_path: Path) -> None:
    _campana_legacy_l3(tmp_path, "a")
    _escribir_m_v1(tmp_path, "a")
    antes = _firma(tmp_path)
    adm = arranque.admitir_unidad(tmp_path, "a")
    rec = arranque.reconciliar_arranque(tmp_path, "a", adm)
    assert rec.estado is arranque.EstadoReconciliacion.MIGRATION_REQUIRED
    assert rec.mutado is False
    assert _firma(tmp_path) == antes


def test_l5_recovery_required_sin_writes(tmp_path: Path) -> None:
    _campana_legacy_l3(tmp_path, "a")
    _meta_valida(tmp_path, "a")
    ruta_m = _escribir_m_v2_nulo(tmp_path, "a")
    m_antes = ruta_m.read_bytes()
    antes = _firma(tmp_path)
    adm = arranque.admitir_unidad(tmp_path, "a")
    assert adm.estado is arranque.EstadoAdmision.RECOVERY_REQUIRED
    rec = arranque.reconciliar_arranque(tmp_path, "a", adm)
    assert rec.estado is arranque.EstadoReconciliacion.RECOVERY_REQUIRED
    assert rec.mutado is False
    assert ruta_m.read_bytes() == m_antes
    assert _firma(tmp_path) == antes


def test_meta_corrupto_corrupt_sin_writes(tmp_path: Path) -> None:
    _campana_legacy_l3(tmp_path, "a")
    (tmp_path / SUBDIR_CAMPAÑAS / "a" / "meta.json").write_text("{no-es-json", encoding="utf-8")
    antes = _firma(tmp_path)
    adm = arranque.admitir_unidad(tmp_path, "a")
    rec = arranque.reconciliar_arranque(tmp_path, "a", adm)
    assert rec.estado is arranque.EstadoReconciliacion.CORRUPT
    assert rec.mutado is False
    assert _firma(tmp_path) == antes


def test_registrado_sin_m_migration_required_sin_writes(tmp_path: Path) -> None:
    """Post-W2/W3 (meta current + historia, sin M): clase B ⇒ MIGRATION_REQUIRED, 0 writes."""
    _campana_legacy_l3(tmp_path, "a")
    _meta_valida(tmp_path, "a")
    antes = _firma(tmp_path)
    adm = arranque.admitir_unidad(tmp_path, "a")
    assert adm.estado is arranque.EstadoAdmision.DELEGADO_R1_06
    rec = arranque.reconciliar_arranque(tmp_path, "a", adm)
    assert rec.estado is arranque.EstadoReconciliacion.MIGRATION_REQUIRED
    assert rec.mutado is False
    assert _firma(tmp_path) == antes


def test_backup_presente_delegate_w5(tmp_path: Path) -> None:
    """Handoff W2→W3 (meta + backup + sin M) visto mixed por W1 ⇒ W5, 0 writes."""
    h.crear_campana_legacy(tmp_path, "a")
    mig.migrar_campaña_legacy(tmp_path, "a")
    # La adopción deja meta + backup; W1 lo clasifica interrupted/mixed (L-1 de W2, owner W5).
    antes = _firma(tmp_path)
    adm = arranque.admitir_unidad(tmp_path, "a")
    rec = arranque.reconciliar_arranque(tmp_path, "a", adm)
    assert rec.estado is arranque.EstadoReconciliacion.DELEGATE_W5
    assert rec.mutado is False
    assert _firma(tmp_path) == antes


def test_pending_u_recovery_required_sin_migracion(tmp_path: Path) -> None:
    _campana_legacy_l3(tmp_path, "a")
    ruta_u = tmp_path / SUBDIR_CAMPAÑAS / "a" / "turno_pendiente.json"
    ruta_u.write_text("{}", encoding="utf-8")
    u_antes = ruta_u.read_bytes()
    antes = _firma(tmp_path)
    adm = arranque.admitir_unidad(tmp_path, "a")
    rec = arranque.reconciliar_arranque(tmp_path, "a", adm)
    assert rec.estado is arranque.EstadoReconciliacion.RECOVERY_REQUIRED
    assert rec.mutado is False
    assert "U" in rec.motivo
    assert ruta_u.read_bytes() == u_antes  # U no se toca
    assert _firma(tmp_path) == antes


def test_retry_idempotente(tmp_path: Path) -> None:
    _campana_legacy_l3(tmp_path, "a")
    adm = arranque.admitir_unidad(tmp_path, "a")
    rec1 = arranque.reconciliar_arranque(tmp_path, "a", adm)
    antes = _firma(tmp_path)
    rec2 = arranque.reconciliar_arranque(tmp_path, "a", adm)
    assert rec1.estado is rec2.estado
    assert _firma(tmp_path) == antes
    backups = tmp_path / "_backups" / "a"
    assert not backups.exists()  # 0 segunda migración/backup


# -- arrancar / bucle ------------------------------------------------------- #


def test_arrancar_current_ready_byte_stable(tmp_path: Path) -> None:
    """CURRENT arranca sin migration diagnostics; byte-stable salvo la proyección normal.

    §25: el único artefacto que el arranque normal ya estaba autorizado a producir es
    `narrativa/bitacora.md` (escalón 8). Cualquier otro cambio en el árbol sería una
    reescritura no autorizada de `meta`/`M`/`eventos`.
    """
    _bootstrap_corriente(tmp_path, "current")
    ruta_m = tmp_path / SUBDIR_CAMPAÑAS / "current" / "estado_partida.json"
    m_antes = ruta_m.read_bytes()
    antes = {r: (s, h) for r, s, h in _firma(tmp_path)}
    resultado = arranque.arrancar(tmp_path, "current", reparar_r0_03=lambda: None)
    assert resultado.estado is arranque.EstadoArranque.READY
    assert ruta_m.read_bytes() == m_antes
    despues = {r: (s, h) for r, s, h in _firma(tmp_path)}
    assert set(despues) - set(antes) == {"campañas/current/narrativa/bitacora.md"}
    assert all(despues[r] == antes[r] for r in antes)


def test_arrancar_l3_fail_closed_no_fabrica_m(tmp_path: Path) -> None:
    """Clase B (L3): `arrancar` NO admite gameplay (W4-A1=A) y **no** fabrica `M`.

    Con 13 campos load-bearing UNKNOWN, el DoD W4 manda fail-closed. `arrancar` debe
    levantar `ErrorArranque` accionable, sin escribir ni crear `M`.
    """
    _campana_legacy_l3(tmp_path, "a")
    antes = _firma(tmp_path)
    with pytest.raises(arranque.ErrorArranque) as exc:
        arranque.arrancar(tmp_path, "a", reparar_r0_03=lambda: None)
    assert "migrar-storage" in str(exc.value)
    assert _firma(tmp_path) == antes
    assert not (tmp_path / SUBDIR_CAMPAÑAS / "a" / "estado_partida.json").exists()


def test_bucle_target_registrado_sin_m_fail_closed_sin_sesion(tmp_path: Path) -> None:
    """Target explícito registrado sin `M`: la meta NO basta para admisión; W4 fail-closed.

    El gate corre en el constructor, antes de `Sesion.crear`. `MIGRATION_REQUIRED` aborta
    el arranque: 0 sesión, 0 mutación. El registro (`meta.json`) no fabrica un `M` current.
    """
    _campana_legacy_l3(tmp_path, "a")
    _meta_valida(tmp_path, "a")
    config = _escribir_config(tmp_path, campana_activa="a")
    antes_campana = _firma(tmp_path / SUBDIR_CAMPAÑAS / "a")
    from tests.test_arranque_producto_e2e import _EndpointExplosivo

    with pytest.raises(ErrorResolucionCampaña) as exc:
        SesionInteractiva(
            config_dir=config,
            http_client=_EndpointExplosivo(),
            storage_dir=tmp_path,
            campaña="a",
        )
    assert "MIGRATION_REQUIRED" in str(exc.value)
    assert _firma(tmp_path / SUBDIR_CAMPAÑAS / "a") == antes_campana
    assert not (tmp_path / SUBDIR_CAMPAÑAS / "a" / "estado_partida.json").exists()
    dir_ses = tmp_path / SUBDIR_SESIONES
    assert not dir_ses.exists() or not list(dir_ses.glob("*.jsonl"))


def test_seleccion_moderna_resuelve_target_pero_w4_no_admite(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R1-06 W6: la **selección moderna** (selector persistido) resuelve el target; W4 no lo admite.

    Separación load-bearing (W4-A1=A): target resolution (R1-04, ya **sin** FB-2 tras W6) ≠
    storage admission (W4). Una campaña **registrada** (`meta.json`) con historia pero sin `M`
    load-bearing es clase B: el selector la resuelve, pero el gate W4 produce
    `MIGRATION_REQUIRED` y el arranque falla cerrado.
    """
    _campana_legacy_l3(tmp_path, "a")
    _meta_valida(tmp_path, "a")
    _persistir_selector(tmp_path, "a")
    config = _escribir_config(tmp_path, campana_activa=None)
    antes = _firma(tmp_path)
    from tests.test_arranque_producto_e2e import _EndpointExplosivo

    resueltos: list[tuple[str | None, str]] = []
    real_resolver = bucle.resolver_campaña

    def _spy(*args: Any, **kwargs: Any) -> Any:
        resultado = real_resolver(*args, **kwargs)
        resueltos.append((resultado.campaña_id, resultado.via))
        return resultado

    monkeypatch.setattr(bucle, "resolver_campaña", _spy)
    with pytest.raises(ErrorResolucionCampaña):
        SesionInteractiva(config_dir=config, http_client=_EndpointExplosivo(), storage_dir=tmp_path)
    assert resueltos == [("a", "persistida")]  # TARGET RESOLVED: MODERN AUTHORITY
    assert _firma(tmp_path) == antes  # GAMEPLAY ADMITTED: NO
    assert not (tmp_path / SUBDIR_CAMPAÑAS / "a" / "estado_partida.json").exists()


def test_target_explicito_a_unsafe_no_redirige_a_b_current(tmp_path: Path) -> None:
    _bootstrap_corriente(tmp_path, "b")
    _campana_legacy_l3(tmp_path, "a")
    b_firma = _firma(tmp_path / SUBDIR_CAMPAÑAS / "b")
    config = _escribir_config(tmp_path, campana_activa="b")
    from tests.test_arranque_producto_e2e import _EndpointExplosivo

    with pytest.raises(ErrorResolucionCampaña):
        SesionInteractiva(
            config_dir=config,
            http_client=_EndpointExplosivo(),
            storage_dir=tmp_path,
            campaña="a",
        )
    assert _firma(tmp_path / SUBDIR_CAMPAÑAS / "b") == b_firma  # B intacta


def test_cli_target_legacy_no_registrado_returns_2_sin_traceback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Target explícito legacy (sin `meta.json`): fallo accionable, exit 2, sin traza."""
    _campana_legacy_l3(tmp_path, "a")
    config = _escribir_config(tmp_path, campana_activa="a")
    from tests.test_arranque_producto_e2e import _EndpointExplosivo

    parcial = functools.partial(
        SesionInteractiva, config_dir=config, http_client=_EndpointExplosivo(), storage_dir=tmp_path
    )
    monkeypatch.setattr(cli, "SesionInteractiva", parcial)
    monkeypatch.setattr(cli, "repl", lambda ctx: 0)

    codigo = cli.main(["--campaña", "a"])
    salida = capsys.readouterr().out
    assert codigo == 2
    assert "No se pudo iniciar dm-agent" in salida
    assert "R1-06" in salida
    assert "Traceback" not in salida


def test_admitir_unidad_sigue_read_only_y_sin_cambios(tmp_path: Path) -> None:
    """`admitir_unidad` no se modificó: sigue devolviendo DELEGADO sin escribir."""
    _campana_legacy_l3(tmp_path, "a")
    antes = _firma(tmp_path)
    adm = arranque.admitir_unidad(tmp_path, "a")
    assert adm.estado is arranque.EstadoAdmision.DELEGADO_R1_06
    assert _firma(tmp_path) == antes


def test_meta_adoptado_m_ausente_no_fabrica_m(tmp_path: Path) -> None:
    """Post-W2 (meta + backup + sin M): W5-owned; 0 fabricación de M."""
    _campana_legacy_l3(tmp_path, "a")
    mig.migrar_campaña_legacy(tmp_path, "a")
    dir_c = tmp_path / SUBDIR_CAMPAÑAS / "a"
    assert (dir_c / "meta.json").is_file()
    antes = _firma(tmp_path)
    adm = arranque.admitir_unidad(tmp_path, "a")
    rec = arranque.reconciliar_arranque(tmp_path, "a", adm)
    assert rec.estado is arranque.EstadoReconciliacion.DELEGATE_W5
    assert not (dir_c / "estado_partida.json").exists()
    assert _firma(tmp_path) == antes


def test_no_gameplay_before_gate_sin_u_sin_sesion(tmp_path: Path) -> None:
    """Startup explícito de storage registrado sin `M`: 0 `U`, 0 sesión, 0 gameplay.

    El gate lo aborta por `MIGRATION_REQUIRED` (blocking), no por otra razón: se comprueba
    explícitamente que no hay creación de sesión.
    """
    _campana_legacy_l3(tmp_path, "a")
    _meta_valida(tmp_path, "a")
    config = _escribir_config(tmp_path, campana_activa="a")
    from tests.test_arranque_producto_e2e import _EndpointExplosivo

    with pytest.raises(ErrorResolucionCampaña) as exc:
        SesionInteractiva(
            config_dir=config,
            http_client=_EndpointExplosivo(),
            storage_dir=tmp_path,
            campaña="a",
        )
    assert "MIGRATION_REQUIRED" in str(exc.value)
    dir_c = tmp_path / SUBDIR_CAMPAÑAS / "a"
    assert not (dir_c / "turno_pendiente.json").exists()
    assert not (dir_c / "estado_partida.json").exists()
    dir_ses = tmp_path / SUBDIR_SESIONES
    assert not dir_ses.exists() or not list(dir_ses.glob("*.jsonl"))


# -- --nueva / --continuar / selector persistido ----------------------------- #


def _persistir_selector(raiz: Path, cid: str) -> None:
    from dm_agent.esquemas.seleccion_campana import CampañaSeleccionada
    from dm_agent.estado.seleccion import guardar_seleccion_de_campaña

    guardar_seleccion_de_campaña(raiz, CampañaSeleccionada(campaña_id=cid))


def test_cli_nueva_no_crea_sesion_si_el_gate_falla(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--nueva` no salta el gate: un target corrupto falla antes de crear sesión."""
    _campana_legacy_l3(tmp_path, "a")
    (tmp_path / SUBDIR_CAMPAÑAS / "a" / "meta.json").write_text("{no-es-json", encoding="utf-8")
    config = _escribir_config(tmp_path, campana_activa="a")
    from tests.test_arranque_producto_e2e import _EndpointExplosivo

    parcial = functools.partial(
        SesionInteractiva, config_dir=config, http_client=_EndpointExplosivo(), storage_dir=tmp_path
    )
    monkeypatch.setattr(cli, "SesionInteractiva", parcial)
    monkeypatch.setattr(cli, "repl", lambda ctx: 0)

    codigo = cli.main(["--nueva"])
    assert codigo == 2
    assert "No se pudo iniciar dm-agent" in capsys.readouterr().out
    dir_ses = tmp_path / SUBDIR_SESIONES
    assert not dir_ses.exists() or not list(dir_ses.glob("*.jsonl"))


def test_cli_continuar_no_salta_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--continuar` no salta el gate: un target corrupto falla antes de `continuar_ultima`."""
    _campana_legacy_l3(tmp_path, "a")
    (tmp_path / SUBDIR_CAMPAÑAS / "a" / "meta.json").write_text("{no-es-json", encoding="utf-8")
    config = _escribir_config(tmp_path, campana_activa="a")
    from tests.test_arranque_producto_e2e import _EndpointExplosivo

    parcial = functools.partial(
        SesionInteractiva, config_dir=config, http_client=_EndpointExplosivo(), storage_dir=tmp_path
    )
    monkeypatch.setattr(cli, "SesionInteractiva", parcial)
    monkeypatch.setattr(cli, "repl", lambda ctx: 0)

    codigo = cli.main(["--continuar"])
    assert codigo == 2
    assert "No se pudo iniciar dm-agent" in capsys.readouterr().out


def test_selector_persistido_resuelve_pero_w4_no_admite(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """El selector persistido resuelve el target, pero W4 no lo admite ni fabrica `M`.

    Selección correcta (S1 persistida) y admisión bloqueada (`MIGRATION_REQUIRED`) son
    operaciones distintas; no se convierte el target en current ni se cae a un fallback.
    """
    _campana_legacy_l3(tmp_path, "a")
    _meta_valida(tmp_path, "a")
    _persistir_selector(tmp_path, "a")
    antes = _firma(tmp_path / SUBDIR_CAMPAÑAS / "a")
    config = _escribir_config(tmp_path)
    from tests.test_arranque_producto_e2e import _EndpointExplosivo

    resueltos: list[tuple[str | None, str]] = []
    real_resolver = bucle.resolver_campaña

    def _spy(*args: Any, **kwargs: Any) -> Any:
        resultado = real_resolver(*args, **kwargs)
        resueltos.append((resultado.campaña_id, resultado.via))
        return resultado

    monkeypatch.setattr(bucle, "resolver_campaña", _spy)
    with pytest.raises(ErrorResolucionCampaña):
        SesionInteractiva(config_dir=config, http_client=_EndpointExplosivo(), storage_dir=tmp_path)
    assert resueltos == [("a", "persistida")]  # selección correcta, sin fallback
    dir_c = tmp_path / SUBDIR_CAMPAÑAS / "a"
    assert not (dir_c / "estado_partida.json").exists()
    assert _firma(tmp_path / SUBDIR_CAMPAÑAS / "a") == antes  # meta/M intactos
