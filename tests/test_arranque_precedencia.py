"""W11 — precedencia única de arranque (NK11.2-bis) y proyección (escalón 8).

Los tests montan campañas reales: el bootstrap `CONTROL_BOOTSTRAP CLASE-A` es la vía
productiva que crea `M`, la sesión y el commit canónico, y a partir de ahí se ejercitan
los veredictos de `admitir_unidad` y el orden R0-03 → recovery → bitácora.

Autoridad: kernel R1-05 NK11.2, NK11.2-bis, NK8.3, NK8.4bis, NK11.4-bis, NK12.3; PLAN W11.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dm_agent.estado.clasificacion_storage import (
    FICHERO_EVENTOS,
    SUBDIR_CAMPAÑAS,
    SUBDIR_SESIONES,
)
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    EjecutorReplayReal,
    Llamador,
    bootstrap_clase_a,
)
from dm_agent.nucleo import arranque
from dm_agent.nucleo.arranque import ErrorArranque, EstadoAdmision, EstadoArranque

CAMPAÑA = "campana_w11"
TS = "2026-01-01T00:00:00+00:00"


def _campaña_fresca(raiz: Path, campaña_id: str = CAMPAÑA) -> None:
    """Campaña demostrablemente vacía (clase A): `meta.json` válido y dirs estructurales."""
    dir_campaña = raiz / SUBDIR_CAMPAÑAS / campaña_id
    (dir_campaña / "fichas").mkdir(parents=True)
    (dir_campaña / "narrativa").mkdir(parents=True)
    (dir_campaña / "meta.json").write_text(
        json.dumps({"id": campaña_id, "nombre": campaña_id}), encoding="utf-8"
    )


def _coordinador(raiz: Path, campaña_id: str = CAMPAÑA) -> CoordinadorUnidad:
    return CoordinadorUnidad(raiz, campaña_id, ejecutor_replay=EjecutorReplayReal(raiz, campaña_id))


def _bootstrap(raiz: Path, campaña_id: str = CAMPAÑA) -> str:
    _campaña_fresca(raiz, campaña_id)
    resultado = bootstrap_clase_a(_coordinador(raiz, campaña_id), timestamp=TS)
    return resultado.sesion_id


def test_campana_sana_admitida(tmp_path: Path) -> None:
    _bootstrap(tmp_path)
    admision = arranque.admitir_unidad(tmp_path, CAMPAÑA)
    assert admision.estado is EstadoAdmision.ADMITIDO, admision.motivo


def test_arrancar_ready_y_no_reescribe(tmp_path: Path) -> None:
    _bootstrap(tmp_path)
    resultado = arranque.arrancar(tmp_path, CAMPAÑA, reparar_r0_03=lambda: None)
    assert resultado.estado is EstadoArranque.READY
    # La proyección quedó CURRENT: el segundo arranque no vuelve a escribir.
    assert arranque.reparar_proyeccion(tmp_path, CAMPAÑA) is False


def test_estructura_rota_fail_closed(tmp_path: Path) -> None:
    _bootstrap(tmp_path)
    ruta_e = tmp_path / SUBDIR_CAMPAÑAS / CAMPAÑA / FICHERO_EVENTOS
    with ruta_e.open("a", encoding="utf-8") as f:
        f.write("{no es json}\n")
    admision = arranque.admitir_unidad(tmp_path, CAMPAÑA)
    assert admision.estado is EstadoAdmision.RECOVERY_REQUIRED
    assert "E estructuralmente roto" in admision.motivo


def test_m_v1_recovery_required(tmp_path: Path) -> None:
    _bootstrap(tmp_path)
    ruta_m = tmp_path / SUBDIR_CAMPAÑAS / CAMPAÑA / "estado_partida.json"
    crudo = json.loads(ruta_m.read_text(encoding="utf-8"))
    crudo["version_schema"] = 1
    ruta_m.write_text(json.dumps(crudo), encoding="utf-8")
    admision = arranque.admitir_unidad(tmp_path, CAMPAÑA)
    assert admision.estado is EstadoAdmision.RECOVERY_REQUIRED
    assert "version_schema=1" in admision.motivo


def test_prefijo_sustituido_fail_closed(tmp_path: Path) -> None:
    sesion_id = _bootstrap(tmp_path)
    ruta_s = tmp_path / SUBDIR_SESIONES / f"{sesion_id}.jsonl"
    bytes_ = bytearray(ruta_s.read_bytes())
    # Sustitución de IGUAL LONGITUD dentro del prefijo confirmado (timestamp).
    indice = bytes_.index(ord("2"))
    bytes_[indice] = ord("3")
    ruta_s.write_bytes(bytes(bytes_))
    admision = arranque.admitir_unidad(tmp_path, CAMPAÑA)
    assert admision.estado is EstadoAdmision.RECOVERY_REQUIRED
    assert "prefijo confirmado" in admision.motivo


def test_m_ausente_clase_b_delegado(tmp_path: Path) -> None:
    dir_campaña = tmp_path / SUBDIR_CAMPAÑAS / CAMPAÑA
    (dir_campaña / "fichas").mkdir(parents=True)
    # Fichero por id ⇒ autoritativo por presencia ⇒ clase B.
    (dir_campaña / "fichas" / "pj:alguien.json").write_text("{}", encoding="utf-8")
    admision = arranque.admitir_unidad(tmp_path, CAMPAÑA)
    assert admision.estado is EstadoAdmision.DELEGADO_R1_06
    assert admision.clase_storage == "B"


def test_arrancar_delegado_fail_closed_no_escribe_m(tmp_path: Path) -> None:
    """Clase B: `arrancar` falla cerrado (W4-A1=A) y no fabrica `M`.

    W4-CONTRACT §17.1: el veredicto pasa de `READY` silencioso a fatal accionable.
    """
    dir_campaña = tmp_path / SUBDIR_CAMPAÑAS / CAMPAÑA
    (dir_campaña / "fichas").mkdir(parents=True)
    (dir_campaña / "fichas" / "pj:alguien.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ErrorArranque):
        arranque.arrancar(tmp_path, CAMPAÑA, reparar_r0_03=lambda: None)
    assert not (dir_campaña / "estado_partida.json").exists()


def test_arrancar_bootstrap_requerido_una_vez(tmp_path: Path) -> None:
    _campaña_fresca(tmp_path)
    llamadas: list[str] = []
    admision = arranque.admitir_unidad(tmp_path, CAMPAÑA)
    assert admision.estado is EstadoAdmision.BOOTSTRAP_REQUERIDO

    def _bootstrap_falso() -> str:
        llamadas.append("bootstrap")
        return bootstrap_clase_a(_coordinador(tmp_path), timestamp=TS).sesion_id

    resultado = arranque.arrancar(
        tmp_path, CAMPAÑA, reparar_r0_03=lambda: None, bootstrap=_bootstrap_falso
    )
    assert resultado.estado is EstadoArranque.BOOTSTRAPPED
    assert llamadas == ["bootstrap"]


def test_arrancar_recovery_required_es_fatal(tmp_path: Path) -> None:
    _bootstrap(tmp_path)
    ruta_m = tmp_path / SUBDIR_CAMPAÑAS / CAMPAÑA / "estado_partida.json"
    crudo = json.loads(ruta_m.read_text(encoding="utf-8"))
    crudo["version_schema"] = 1
    ruta_m.write_text(json.dumps(crudo), encoding="utf-8")
    with pytest.raises(ErrorArranque):
        arranque.arrancar(tmp_path, CAMPAÑA, reparar_r0_03=lambda: None)


# -- precedencia y orden ---------------------------------------------------- #


def test_r0_03_recovery_bitacora_orden(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """El orden es R0-03 → recovery → bitácora (escalón 8), no sólo el resultado final."""
    sesion_id = _bootstrap(tmp_path)
    co = _coordinador(tmp_path)
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=sesion_id,
        sesion_objetivo_id=sesion_id,
        llamador=Llamador.EXTERNO,
    )
    co.producir_efecto(co.preparar_s_user("hola", timestamp=TS, session_id=sesion_id))
    admision = arranque.admitir_unidad(tmp_path, CAMPAÑA)
    assert admision.estado is EstadoAdmision.RECUPERAR

    orden: list[str] = []
    real_regenerar = arranque.regenerar_bitacora

    def _regenerar(*args: object, **kwargs: object) -> Path:
        orden.append("bitacora")
        return real_regenerar(*args, **kwargs)

    monkeypatch.setattr(arranque, "regenerar_bitacora", _regenerar)

    def _reparar() -> None:
        orden.append("r0-03")

    def _recuperar() -> int:
        orden.append("recovery")
        return 0

    resultado = arranque.arrancar(
        tmp_path, CAMPAÑA, reparar_r0_03=_reparar, recuperar_unidad=_recuperar
    )
    assert resultado.estado is EstadoArranque.RECOVERED
    assert orden == ["r0-03", "recovery", "bitacora"]


def test_bitacora_missing_current_stale(tmp_path: Path) -> None:
    """Escalón 8: missing ⇒ rebuild; current ⇒ 0 write; stale ⇒ rebuild (M30)."""
    _bootstrap(tmp_path)
    from dm_agent.memoria.bitacora_proyeccion import bitacora_divergente

    ruta_bitacora = tmp_path / SUBDIR_CAMPAÑAS / CAMPAÑA / "narrativa" / "bitacora.md"
    assert bitacora_divergente(CAMPAÑA, raiz_storage=tmp_path) is True
    assert arranque.reparar_proyeccion(tmp_path, CAMPAÑA) is True
    assert bitacora_divergente(CAMPAÑA, raiz_storage=tmp_path) is False
    assert arranque.reparar_proyeccion(tmp_path, CAMPAÑA) is False
    ruta_bitacora.write_bytes(b"contenido viejo\n")
    assert arranque.reparar_proyeccion(tmp_path, CAMPAÑA) is True
    assert ruta_bitacora.read_bytes() == b""


# -- F1 (closure review): escalón 3 ANTES del recovery con `U` pendiente -------- #


def _abrir_u_normal(raiz: Path, sid: str) -> None:
    """Abre una `U NORMAL` pendiente con `S.user` APPLIED (historia confirmada + cola)."""
    co = _coordinador(raiz)
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=sid,
        sesion_objetivo_id=sid,
        llamador=Llamador.EXTERNO,
    )
    co.producir_efecto(co.preparar_s_user("hola", timestamp=TS, session_id=sid))


def _sustituir_mismo_tamano(ruta: Path, frontera: int) -> None:
    """Sustituye un dígito dentro de `bytes[:frontera]`: misma longitud y JSON válido."""
    raw = bytearray(ruta.read_bytes())
    indice = bytes(raw[:frontera]).index(b"2026-01-01")
    raw[indice + 9] = ord("2")
    ruta.write_bytes(bytes(raw))


def _rutas_campaña(raiz: Path) -> tuple[Path, Path]:
    dir_c = raiz / SUBDIR_CAMPAÑAS / CAMPAÑA
    return dir_c / "estado_partida.json", dir_c / "turno_pendiente.json"


def test_pending_u_no_blanquea_prefijo_s_corrupto(tmp_path: Path) -> None:
    """F1: con `U` pendiente, el prefijo confirmado de S se verifica ANTES del recovery.

    Reproduce el hallazgo Critical: `M` confirma 92 bytes de S; se sustituyen bytes de
    igual longitud (JSON válido) dentro de S[:F]; existe `U`. La admisión debe fallar
    cerrado y no autorizar ningún recovery que commiteara y adoptara el hash corrupto.
    """
    sesion_id = _bootstrap(tmp_path)
    _abrir_u_normal(tmp_path, sesion_id)

    ruta_m, ruta_u = _rutas_campaña(tmp_path)
    m_antes = ruta_m.read_bytes()
    u_antes = ruta_u.read_bytes()
    m = json.loads(m_antes)
    frontera = int(m["sesion_bytes_confirmados"])
    ruta_s = tmp_path / SUBDIR_SESIONES / f"{sesion_id}.jsonl"
    _sustituir_mismo_tamano(ruta_s, frontera)

    ok, motivo = arranque.verificar_prefijos_si_aplica(tmp_path, CAMPAÑA)
    assert ok is False and "prefijo" in motivo

    admision = arranque.admitir_unidad(tmp_path, CAMPAÑA)
    assert admision.estado is EstadoAdmision.RECOVERY_REQUIRED
    assert "prefijo" in admision.motivo

    # Invariante post-unlink: la corrupción NO se blanquea; M y U intactos.
    assert ruta_m.read_bytes() == m_antes
    assert ruta_u.read_bytes() == u_antes
    assert ruta_u.exists()


def test_pending_u_no_blanquea_prefijo_n_corrupto(tmp_path: Path) -> None:
    """F1: el mismo gate cubre el prefijo confirmado de N (no solo S)."""
    from dm_agent.esquemas.narrativa import EntradaNarrativa

    sesion_id = _bootstrap(tmp_path)
    co = _coordinador(tmp_path)
    co.begin_unidad(
        "CONTROL_CIERRE",
        sesion_predecesora_id=sesion_id,
        sesion_objetivo_id=sesion_id,
        llamador=Llamador.EXTERNO,
    )
    for i in (1, 2):
        co.producir_efecto(
            co.preparar_n(
                EntradaNarrativa(
                    id=f"n{i}", timestamp=TS, campaña_id=CAMPAÑA, tipo="nota", contenido=f"c{i}"
                )
            )
        )
    co.cerrar_ejecucion(co.leer_unidad())
    co.commit_unidad(co.leer_unidad(), timestamp=TS)
    _abrir_u_normal(tmp_path, sesion_id)

    ruta_m, ruta_u = _rutas_campaña(tmp_path)
    m_antes = ruta_m.read_bytes()
    u_antes = ruta_u.read_bytes()
    m = json.loads(m_antes)
    frontera_n = int(m["narrativa_bytes_confirmados"])
    assert frontera_n > 0
    ruta_n = tmp_path / SUBDIR_CAMPAÑAS / CAMPAÑA / "narrativa" / "entradas.jsonl"
    _sustituir_mismo_tamano(ruta_n, frontera_n)

    admision = arranque.admitir_unidad(tmp_path, CAMPAÑA)
    assert admision.estado is EstadoAdmision.RECOVERY_REQUIRED
    assert "prefijo" in admision.motivo
    assert ruta_m.read_bytes() == m_antes and ruta_u.read_bytes() == u_antes


def test_pending_u_sana_sin_corrupcion_recupera(tmp_path: Path) -> None:
    """Control negativo F1: el fix no bloquea un recovery válido con `U` pendiente."""
    sesion_id = _bootstrap(tmp_path)
    _abrir_u_normal(tmp_path, sesion_id)
    assert arranque.verificar_prefijos_si_aplica(tmp_path, CAMPAÑA) == (True, "")
    admision = arranque.admitir_unidad(tmp_path, CAMPAÑA)
    assert admision.estado is EstadoAdmision.RECUPERAR


def test_m_v1_con_u_es_recovery_required(tmp_path: Path) -> None:
    """F1/legacy: `M` v1 con `U` pendiente no puede recuperarse (sin migración)."""
    sesion_id = _bootstrap(tmp_path)
    _abrir_u_normal(tmp_path, sesion_id)
    ruta_m, _ = _rutas_campaña(tmp_path)
    crudo = json.loads(ruta_m.read_text(encoding="utf-8"))
    crudo["version_schema"] = 1
    ruta_m.write_text(json.dumps(crudo), encoding="utf-8")
    admision = arranque.admitir_unidad(tmp_path, CAMPAÑA)
    assert admision.estado is EstadoAdmision.RECOVERY_REQUIRED
    assert "version_schema=1" in admision.motivo
