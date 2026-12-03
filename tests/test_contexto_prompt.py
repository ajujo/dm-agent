"""Tests unitarios de `PlanContextoSystem` y estabilidad de prefijo (DM-12, F6.5.1)."""

from __future__ import annotations

import hashlib

import pytest

from dm_agent.nucleo.contexto_prompt import (
    PlanContextoSystem,
    calcular_prefix_hash,
    construir_prefijo_estable,
    validar_invariante_system_unico,
)


def test_prefix_hash_auto_calculado_y_corto() -> None:
    prefijo = "Eres el Director de Juego."
    plan = PlanContextoSystem(prefijo_estable=prefijo)

    esperado = hashlib.sha256(prefijo.encode("utf-8")).hexdigest()[:16]
    assert plan.prefix_hash == esperado
    assert len(plan.prefix_hash) == 16
    assert calcular_prefix_hash(prefijo) == esperado


def test_prefijo_estable_y_hash_inmutables_al_cambiar_bloques_dinamicos() -> None:
    skills = {"combate": "Usa iniciativa.", "exploracion": "Pide percepcion."}
    plan_t1 = PlanContextoSystem.desde_partes(
        "SYSTEM_BASE",
        skills_activas=skills,
        bloque_memoria="Memoria turno 1",
        bloque_guion="Escena 1",
        bloque_operativo="Ronda 1",
    )
    plan_t2 = PlanContextoSystem.desde_partes(
        "SYSTEM_BASE",
        skills_activas=skills,
        bloque_memoria="Memoria turno 2 (mas larga)",
        bloque_guion="Escena 2",
        bloque_operativo="Ronda 4",
    )

    assert plan_t1.prefijo_estable == plan_t2.prefijo_estable
    assert plan_t1.prefix_hash == plan_t2.prefix_hash
    assert plan_t1.render_system().startswith(plan_t1.prefijo_estable)
    assert plan_t2.render_system().startswith(plan_t2.prefijo_estable)
    assert plan_t1.render_system() != plan_t2.render_system()


def test_skills_activas_se_ordenan_de_forma_determinista() -> None:
    plan_a = PlanContextoSystem.desde_partes(
        "SYSTEM_BASE",
        skills_activas={"zeta": "regla z", "alfa": "regla a"},
    )
    plan_b = PlanContextoSystem.desde_partes(
        "SYSTEM_BASE",
        skills_activas={"alfa": "regla a", "zeta": "regla z"},
    )
    plan_tuplas = PlanContextoSystem.desde_partes(
        "SYSTEM_BASE",
        skills_activas=[("zeta", "regla z"), ("alfa", "regla a")],
    )

    assert plan_a.prefijo_estable == plan_b.prefijo_estable == plan_tuplas.prefijo_estable
    assert plan_a.prefix_hash == plan_b.prefix_hash == plan_tuplas.prefix_hash
    assert plan_a.prefijo_estable.index("[SKILL:alfa]") < plan_a.prefijo_estable.index(
        "[SKILL:zeta]"
    )


def test_construir_prefijo_estable_con_lista_de_strings_determinista() -> None:
    p1 = construir_prefijo_estable("BASE", ["skill_b", "skill_a", "  "])
    p2 = construir_prefijo_estable("BASE", ["skill_a", "skill_b"])
    assert p1 == p2
    assert p1 == "BASE\n\nskill_a\n\nskill_b"


def test_render_system_respeta_orden_canonico_y_omite_vacios() -> None:
    plan = PlanContextoSystem(
        prefijo_estable="1_PREFIJO",
        bloque_memoria="",
        bloque_guion="3_GUION",
        bloque_operativo="4_OPERATIVO",
    )
    assert plan.render_system() == "1_PREFIJO\n\n3_GUION\n\n4_OPERATIVO"

    plan_completo = PlanContextoSystem(
        prefijo_estable="1_PREFIJO",
        bloque_memoria="2_MEMORIA",
        bloque_guion="3_GUION",
        bloque_operativo="4_OPERATIVO",
    )
    assert plan_completo.render_system() == "1_PREFIJO\n\n2_MEMORIA\n\n3_GUION\n\n4_OPERATIVO"


def test_construir_mensajes_garantiza_unico_system_al_inicio() -> None:
    plan = PlanContextoSystem.desde_partes(
        "SYSTEM_BASE",
        bloque_memoria="MEMORIA",
        bloque_operativo="OPERATIVO",
    )
    historial = [
        {"role": "user", "content": "Abro la puerta."},
        {"role": "assistant", "content": "Ves un pasillo oscuro."},
    ]
    mensajes = plan.construir_mensajes(historial)

    assert len(mensajes) == 3
    assert mensajes[0]["role"] == "system"
    assert mensajes[0]["content"] == plan.render_system()
    assert mensajes[1:] == historial
    assert sum(1 for m in mensajes if m["role"] == "system") == 1


def test_construir_mensajes_rechaza_system_en_historial() -> None:
    plan = PlanContextoSystem(prefijo_estable="SYSTEM_BASE")
    with pytest.raises(ValueError, match="F6.5.1"):
        plan.construir_mensajes(
            [{"role": "user", "content": "hola"}, {"role": "system", "content": "x"}]
        )


def test_validar_invariante_system_unico_rechaza_casos_invalidos() -> None:
    with pytest.raises(ValueError, match="vacía"):
        validar_invariante_system_unico([])

    with pytest.raises(ValueError, match="F6.5.1"):
        validar_invariante_system_unico([{"role": "user", "content": "hola"}])

    with pytest.raises(ValueError, match="F6.5.1"):
        validar_invariante_system_unico(
            [
                {"role": "system", "content": "ok"},
                {"role": "system", "content": "duplicado"},
            ]
        )


def test_plan_contexto_es_inmutable() -> None:
    plan = PlanContextoSystem(prefijo_estable="BASE")
    with pytest.raises(AttributeError):
        plan.prefijo_estable = "OTRO"  # type: ignore[misc]
