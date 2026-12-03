"""DM-15: fixture jugable de 20–30 min validada por el esquema, el validador y disclosure."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from dm_agent.esquemas.guion import GuionAventura, TipoAcceso
from dm_agent.esquemas.guion_validacion import validar_guion
from dm_agent.nucleo.disclosure import proyectar
from dm_agent.reglas.progresion import evaluar_balance_encuentro

REPO = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "aventura_r45"
GUION_PATH = REPO / "compendio" / "aventuras" / "la_cripta_del_vigia.json"
RECORRIDO = FIXTURES / "recorrido.md"
ENEMIGOS = FIXTURES / "enemigos.json"

ESCENAS_ESPERADAS = ["atrio_en_ruinas", "sala_del_osario", "camara_del_relicario"]


def _guion() -> GuionAventura:
    return GuionAventura.model_validate_json(GUION_PATH.read_text(encoding="utf-8"))


def _escena(guion: GuionAventura, escena_id: str) -> Any:
    for capitulo in guion.capitulos:
        for escena in capitulo.escenas:
            if escena.id == escena_id:
                return escena
    raise AssertionError(f"escena no encontrada: {escena_id}")


def _enemigos() -> list[dict[str, Any]]:
    return json.loads(ENEMIGOS.read_text(encoding="utf-8"))


def test_guion_real_es_valido_para_el_esquema_y_el_validador():
    guion = _guion()
    assert guion.aventura_id == "av_la_cripta_del_vigia"
    assert guion.campaña_id == "campana_r45"
    assert guion.titulo == "La cripta del vigía"
    assert guion.version_schema == 1
    assert guion.capitulo_inicial_id == "cap:cripta"
    assert validar_guion(guion) == []


def test_tres_escenas_ordenadas_y_sin_duplicados():
    guion = _guion()
    escenas = guion.capitulos[0].escenas
    assert [escena.id for escena in escenas] == ESCENAS_ESPERADAS
    assert [escena.orden for escena in escenas] == [0, 1, 2]


def test_atrio_tiene_npc_llave_puerta_cerrada_y_ninguna_ventana():
    guion = _guion()
    atrio = _escena(guion, "atrio_en_ruinas")
    assert atrio.iluminacion is not None
    assert atrio.iluminacion.nivel == "tenue"
    assert atrio.npcs == ["npj:bren"]
    assert [objeto.id for objeto in atrio.objetos] == ["obj:llave_bronce"]
    assert not [acceso for acceso in atrio.accesos if acceso.tipo is TipoAcceso.VENTANA]

    puerta = next(acceso for acceso in atrio.accesos if acceso.id == "acc:puerta_cripta")
    assert puerta.tipo is TipoAcceso.PUERTA
    assert puerta.destino_escena_id == "sala_del_osario"
    assert puerta.requisito is not None
    assert (puerta.requisito.tipo, puerta.requisito.ref) == ("objeto", "obj:llave_bronce")
    assert puerta.cerradura is not None
    assert puerta.cerradura.estado_inicial == "cerrada"
    assert puerta.cerradura.requisito.ref == "obj:llave_bronce"


def test_npc_bren_es_publico_y_su_secreto_es_dm_only():
    guion = _guion()
    bren = next(npc for npc in guion.npcs if npc.id == "npj:bren")
    assert bren.visibilidad.value == "jugador"
    assert bren.secreto


def test_sala_del_osario_referencia_encuentro_tesoro_y_objetos():
    guion = _guion()
    sala = _escena(guion, "sala_del_osario")
    assert sala.encuentro_id == "enc:guardian_osario"
    assert sala.tesoros == ["tes:osario"]

    encuentro = next(enc for enc in guion.encuentros if enc.id == sala.encuentro_id)
    assert encuentro.enemigos == ["enemigo:esqueleto_guardian"]

    tesoro = next(tes for tes in guion.tesoros if tes.id == "tes:osario")
    assert set(tesoro.objetos) == {
        "obj:pocion_de_curacion",
        "obj:espada_corta",
        "obj:monedas_osario",
    }
    ids_objetos = {
        objeto.id
        for capitulo in guion.capitulos
        for escena in capitulo.escenas
        for objeto in escena.objetos
    }
    assert set(tesoro.objetos) <= ids_objetos
    assert "obj:pocion_de_curacion" in {objeto.id for objeto in sala.objetos}


def test_camara_cierra_con_flag_final_y_300_xp_documentados():
    guion = _guion()
    camara = _escena(guion, "camara_del_relicario")
    assert "relicario_resuelto" in camara.flags
    assert "relicario_resuelto" in guion.flags_declaradas

    final = next(fin for fin in guion.finales if fin.id == "fin:cripta_cerrada")
    assert final.condicion is not None
    assert (final.condicion.tipo.value, final.condicion.ref) == ("flag", "relicario_resuelto")
    assert "300 XP" in final.descripcion

    recorrido = RECORRIDO.read_text(encoding="utf-8")
    assert "300 XP" in recorrido
    assert "20–30" in recorrido
    assert "moderado" in recorrido
    assert "ventana" in recorrido


def test_timeline_referencia_entidades_existentes():
    guion = _guion()
    universo = (
        {capitulo.id for capitulo in guion.capitulos}
        | {escena.id for capitulo in guion.capitulos for escena in capitulo.escenas}
        | {npc.id for npc in guion.npcs}
        | {encuentro.id for encuentro in guion.encuentros}
        | {tesoro.id for tesoro in guion.tesoros}
        | {
            objeto.id
            for capitulo in guion.capitulos
            for escena in capitulo.escenas
            for objeto in escena.objetos
        }
        | {final.id for final in guion.finales}
        | set(guion.flags_declaradas)
    )
    assert [hito.orden for hito in guion.timeline] == [0, 1, 2, 3]
    for hito in guion.timeline:
        assert hito.referencia_id is not None
        assert hito.referencia_id in universo


def test_balance_moderado_con_la_ficha_base_documentada():
    enemigos = _enemigos()
    assert len(enemigos) == 1
    assert enemigos[0]["es_jefe"] is False

    resultado = evaluar_balance_encuentro(1, 12, enemigos)
    assert resultado["tier_sugerido"] == "moderado"
    assert resultado["equilibrado"] is True
    assert resultado["violaciones"] == []
    assert resultado["enemigos_activos"] == 1
    assert resultado["hp_total_enemigos"] == 13
    assert resultado["hp_ratio"] == 13 / 12
    assert resultado["dano_ratio"] == 4 / 12


def test_disclosure_no_expone_secretos_ni_entidades_dm_al_jugador():
    guion = _guion()
    contexto = proyectar(guion, escena_actual_id="atrio_en_ruinas", audiencia="jugador")
    volcado = contexto.model_dump_json()

    bren = next(npc for npc in guion.npcs if npc.id == "npj:bren")
    assert "Bren" in volcado
    assert bren.secreto not in volcado
    assert "npj:bren" not in volcado
    assert "enc:guardian_osario" not in volcado
    assert "esqueleto_guardian" not in volcado
    assert "tes:osario" not in volcado


def test_disclosure_dm_si_expone_id_y_secreto_en_la_escena_actual():
    guion = _guion()
    contexto = proyectar(guion, escena_actual_id="atrio_en_ruinas", audiencia="dm")
    volcado = contexto.model_dump_json()

    bren = next(npc for npc in guion.npcs if npc.id == "npj:bren")
    assert "npj:bren" in volcado
    assert bren.secreto in volcado
