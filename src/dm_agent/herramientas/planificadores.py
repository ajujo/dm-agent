"""Registro interno de planificadores puros reales (W7/W9, D-W9-03).

Conecta las tools mutantes reales al seam puro `RegistroPlanificadores`. **No** es un
registry público de tools ni un capability gate (W8b): es un mapa interno
`tool_name → PlanificadorTool` que produce `PlanInvocacion` **sin** ejecutar APPLY ni
escribir. La aplicación productiva la hace el coordinador por la receta sellada.

Autoridad: kernel R1-05 NK4.7-bis/NK4.7-quater/NK1.7-bis; review D-W9-03
(`IMPLEMENTATION BACKFILL`); PLAN §W7/§W9.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dm_agent.estado.combate import GestorCombateNarrativo
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.planificacion import RegistroPlanificadores
from dm_agent.herramientas.aventura import (
    crear_planificador_aventura_archivar,
    crear_planificador_aventura_crear,
    crear_planificador_aventura_pausar,
    crear_planificador_aventura_seleccionar,
)
from dm_agent.herramientas.combate import crear_planificadores_combate
from dm_agent.herramientas.condiciones import (
    crear_planificador_aplicar_condicion,
    crear_planificador_retirar_condicion,
)
from dm_agent.herramientas.conjuros import crear_planificador_lanzar_conjuro
from dm_agent.herramientas.consecuencia import crear_planificador_consecuencia
from dm_agent.herramientas.dados import crear_planificador_dados
from dm_agent.herramientas.entidades import crear_planificadores_entidades
from dm_agent.herramientas.equipo import crear_planificadores_equipo
from dm_agent.herramientas.escena import crear_planificador_escena
from dm_agent.herramientas.exploracion import (
    crear_planificador_exploracion,
    crear_planificador_tirada_habilidad,
)
from dm_agent.herramientas.ficha import (
    crear_planificador_ficha_actualizar,
    crear_planificador_ficha_guardar,
)
from dm_agent.herramientas.hp_xp import (
    crear_planificador_aplicar_curacion,
    crear_planificador_aplicar_dano,
    crear_planificador_descanso,
    crear_planificador_estabilizar,
    crear_planificador_otorgar_xp,
    crear_planificador_tirar_salvacion_muerte,
)
from dm_agent.herramientas.inventario import (
    crear_planificador_inventario_anadir,
    crear_planificador_inventario_desequipar,
    crear_planificador_inventario_equipar,
    crear_planificador_inventario_quitar,
    crear_planificador_usar_consumible_curacion,
)
from dm_agent.herramientas.narrativa import crear_planificador_narrativa_registrar
from dm_agent.herramientas.personaje import (
    crear_planificador_personaje_crear,
    crear_planificador_personaje_seleccionar,
)
from dm_agent.herramientas.progresion import crear_planificador_subir_nivel
from dm_agent.herramientas.resumen import (
    crear_planificador_resumen_entradas,
    crear_planificador_resumen_texto,
)
from dm_agent.herramientas.sesion import (
    crear_planificador_sesion_cerrar,
    crear_planificador_sesion_cerrar_texto,
)
from dm_agent.memoria.cierre_sesion import CierreSesionNarrativa
from dm_agent.memoria.entidades import GestorEntidadesNarrativas
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa
from dm_agent.memoria.resumen import ResumidorNarrativo

__all__ = ["crear_registro_planificadores"]


class _ClienteNulo:
    """Cliente LLM que falla si se le invoca (montaje de registro sin resumidor real).

    Permite registrar los planificadores de `resumen.*`/`sesion.*` en montajes que sólo
    verifican cobertura: construir el registro no llama al LLM, y un plan real con este
    cliente falla ruidosamente en vez de inventar un resumen.
    """

    def chat(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover
        raise RuntimeError(
            "planificador de resumen/sesión sin cliente LLM real: el registro se construyó "
            "sin `resumidor`/`cierre` (montaje de cobertura, no camino productivo)"
        )


def crear_registro_planificadores(
    gestor_estado: GestorEstado,
    *,
    entidades: GestorEntidadesNarrativas | None = None,
    combate: GestorCombateNarrativo | None = None,
    resumidor: ResumidorNarrativo | None = None,
    cierre: CierreSesionNarrativa | None = None,
    dir_sesiones: Path | str | None = None,
) -> RegistroPlanificadores:
    """Registra los planificadores puros de las tools mutantes reales (W7 + W9).

    El `gestor_estado` se usa **sólo para leer** estado (ficha/aventura) en el cálculo
    puro; los planificadores no escriben ni ejecutan la tool. Un `tool_name` no
    registrado sigue siendo fail-closed en `RegistroPlanificadores.obtener`.
    """
    registro = RegistroPlanificadores()
    # -- W7: cuatro tools reales -------------------------------------------------
    registro.registrar(
        "consecuencia.resolver_caida", crear_planificador_consecuencia(gestor_estado)
    )
    registro.registrar("exploracion.resolver_accion", crear_planificador_exploracion(gestor_estado))
    registro.registrar(
        "exploracion.tirada_habilidad", crear_planificador_tirada_habilidad(gestor_estado)
    )
    registro.registrar("escena.transicionar", crear_planificador_escena(gestor_estado))
    # -- W9: ficha ---------------------------------------------------------------
    registro.registrar("ficha.guardar", crear_planificador_ficha_guardar())
    registro.registrar("ficha.actualizar", crear_planificador_ficha_actualizar(gestor_estado))
    # -- W6: creación de personaje ------------------------------------------------
    registro.registrar("personaje.crear", crear_planificador_personaje_crear(gestor_estado))
    # -- W7: selección de personaje activo ----------------------------------------
    registro.registrar(
        "personaje.seleccionar", crear_planificador_personaje_seleccionar(gestor_estado)
    )
    # -- W9: hp_xp ---------------------------------------------------------------
    registro.registrar("hp_xp.aplicar_daño", crear_planificador_aplicar_dano(gestor_estado))
    registro.registrar("hp_xp.aplicar_curacion", crear_planificador_aplicar_curacion(gestor_estado))
    registro.registrar("hp_xp.otorgar_xp", crear_planificador_otorgar_xp(gestor_estado))
    registro.registrar(
        "hp_xp.tirar_salvacion_muerte",
        crear_planificador_tirar_salvacion_muerte(gestor_estado),
    )
    registro.registrar("hp_xp.estabilizar_personaje", crear_planificador_estabilizar(gestor_estado))
    registro.registrar("hp_xp.aplicar_descanso", crear_planificador_descanso(gestor_estado))
    # -- W9: inventario ----------------------------------------------------------
    registro.registrar("inventario.añadir", crear_planificador_inventario_anadir(gestor_estado))
    registro.registrar("inventario.quitar", crear_planificador_inventario_quitar(gestor_estado))
    registro.registrar("inventario.equipar", crear_planificador_inventario_equipar(gestor_estado))
    registro.registrar(
        "inventario.desequipar", crear_planificador_inventario_desequipar(gestor_estado)
    )
    registro.registrar(
        "inventario.usar_consumible_curacion",
        crear_planificador_usar_consumible_curacion(gestor_estado),
    )
    # -- W9: condiciones ---------------------------------------------------------
    registro.registrar(
        "condiciones.aplicar_condicion", crear_planificador_aplicar_condicion(gestor_estado)
    )
    registro.registrar(
        "condiciones.retirar_condicion", crear_planificador_retirar_condicion(gestor_estado)
    )
    # -- W9: aventura ------------------------------------------------------------
    registro.registrar("aventura.crear", crear_planificador_aventura_crear(gestor_estado))
    registro.registrar(
        "aventura.seleccionar", crear_planificador_aventura_seleccionar(gestor_estado)
    )
    registro.registrar("aventura.pausar", crear_planificador_aventura_pausar(gestor_estado))
    registro.registrar("aventura.archivar", crear_planificador_aventura_archivar(gestor_estado))
    # -- W9: combate -------------------------------------------------------------
    combate_gestor = combate or GestorCombateNarrativo(gestor_estado.raiz)
    for nombre, planificador in crear_planificadores_combate(combate_gestor, gestor_estado).items():
        registro.registrar(nombre, planificador)
    # -- R4: equipo, conjuros, progresión ----------------------------------------
    for nombre, planificador in crear_planificadores_equipo(gestor_estado).items():
        registro.registrar(nombre, planificador)
    registro.registrar(
        "conjuros.lanzar",
        crear_planificador_lanzar_conjuro(gestor_estado, gestor_combate=combate_gestor),
    )
    registro.registrar(
        "progresion.subir_nivel",
        crear_planificador_subir_nivel(gestor_estado),
    )
    # -- W9: entidades -----------------------------------------------------------
    ent = entidades or GestorEntidadesNarrativas(gestor_estado.raiz)
    for nombre, planificador in crear_planificadores_entidades(ent).items():
        registro.registrar(nombre, planificador)
    # -- W9: EVENT-only / APPEND · N --------------------------------------------
    registro.registrar("dados.tirar", crear_planificador_dados())
    registro.registrar("narrativa.registrar", crear_planificador_narrativa_registrar())
    # -- W9: secondary LLM (inferencia sellada en PLAN) --------------------------
    memoria = GestorMemoriaNarrativa(gestor_estado.raiz)
    resumidor_real = resumidor or ResumidorNarrativo(_ClienteNulo(), memoria)  # type: ignore[arg-type]
    cierre_real = cierre or CierreSesionNarrativa(_ClienteNulo(), memoria)  # type: ignore[arg-type]
    registro.registrar("resumen.entradas", crear_planificador_resumen_entradas(resumidor_real))
    registro.registrar("resumen.texto", crear_planificador_resumen_texto(resumidor_real))
    registro.registrar(
        "sesion.cerrar",
        crear_planificador_sesion_cerrar(cierre_real, dir_sesiones or "sesiones"),
    )
    registro.registrar("sesion.cerrar_texto", crear_planificador_sesion_cerrar_texto(cierre_real))
    return registro
