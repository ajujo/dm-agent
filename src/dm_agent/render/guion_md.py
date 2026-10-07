"""Render Markdown **derivado** del guion (R2 W2).

H1 FROZEN: la fuente canónica es el modelo estructurado (`GuionAventura`); este módulo
proyecta ese modelo a Markdown legible y **regenerable**. La proyección es **unidireccional**:
no existe parser Markdown→modelo, ni fallback a `.md`, ni round-trip.

Dos funciones puras (sin I/O):

* `render_guion_md(guion)`: render del guion **completo** para inspección humana/DM. Incluye
  secretos DM y contenido `OCULTO`: es el artefacto de autoría derivado, **nunca** una fuente
  de runtime ni de validación.
* `render_escena_jugador_md(escena)`: render de una escena **segura para el jugador**; solo
  emite contenido con `Visibilidad.JUGADOR` (G9). No conoce capítulos ni proyección de
  disclosure: la divulgación progresiva es W4 (`proyectar`).

Determinismo: mismo modelo ⇒ bytes idénticos. Sin timestamps, sin orden dependiente de hash,
sin acceso a disco.
"""

from __future__ import annotations

from dm_agent.esquemas.guion import (
    Acceso,
    Capitulo,
    Escena,
    Final,
    GuionAventura,
    Hito,
    Iluminacion,
    NpcGuion,
    ObjetoEscena,
    Requisito,
    Visibilidad,
)


def _texto(valor: str) -> str:
    """Normaliza saltos de línea para que el render sea byte-estable entre plataformas."""
    return valor.replace("\r\n", "\n").replace("\r", "\n")


def _si_no(valor: bool) -> str:
    return "sí" if valor else "no"


def _vis(visibilidad: Visibilidad) -> str:
    return str(visibilidad.value)


def _requisito(requisito: Requisito) -> str:
    partes = [f"{requisito.tipo.value} `{requisito.ref}`"]
    if requisito.descripcion:
        partes.append(f"— {_texto(requisito.descripcion)}")
    if requisito.mensaje_fallo:
        partes.append(f"(fallo: {_texto(requisito.mensaje_fallo)})")
    return " ".join(partes)


def _iluminacion(iluminacion: Iluminacion) -> list[str]:
    lineas = [f"- Iluminación: {iluminacion.nivel}"]
    if iluminacion.descripcion:
        lineas.append(f"  - {_texto(iluminacion.descripcion)}")
    if iluminacion.fuente:
        lineas.append(f"  - Fuente: {_texto(iluminacion.fuente)}")
    return lineas


def _acceso(acceso: Acceso) -> list[str]:
    destino = acceso.destino_escena_id if acceso.destino_escena_id is not None else "(sin destino)"
    lineas = [
        f"- `{acceso.id}` — {_texto(acceso.nombre)}",
        f"  - Tipo: {acceso.tipo.value}",
        f"  - Destino: `{destino}`",
        f"  - Visibilidad: {_vis(acceso.visibilidad)}",
        f"  - Bidireccional: {_si_no(acceso.bidireccional)}",
    ]
    if acceso.requisito is not None:
        lineas.append(f"  - Requisito: {_requisito(acceso.requisito)}")
    if acceso.cerradura is not None:
        lineas.append(
            f"  - Cerradura ({acceso.cerradura.estado_inicial}): "
            f"{_requisito(acceso.cerradura.requisito)}"
        )
    if acceso.alias:
        lineas.append(f"  - Alias: {', '.join(_texto(a) for a in acceso.alias)}")
    return lineas


def _objeto(objeto: ObjetoEscena) -> list[str]:
    lineas = [
        f"- `{objeto.id}` — {_texto(objeto.nombre)}",
        f"  - Tipo: {objeto.tipo}",
        f"  - Visibilidad: {_vis(objeto.visibilidad)}",
        f"  - Recogible: {_si_no(objeto.recogible)}",
    ]
    if objeto.descripcion:
        lineas.append(f"  - {_texto(objeto.descripcion)}")
    return lineas


def _objeto_jugador(objeto: ObjetoEscena) -> list[str]:
    """Objeto visible: solo etiqueta humana y contenido local; sin id ni refs."""
    lineas = [f"- {_texto(objeto.nombre)} (tipo: {objeto.tipo})"]
    if objeto.descripcion:
        lineas.append(f"  - {_texto(objeto.descripcion)}")
    return lineas


def _acceso_jugador(acceso: Acceso) -> list[str]:
    """Acceso visible: solo etiqueta humana y tipo físico.

    Se omiten deliberadamente `id`, `destino_escena_id`, `requisito`, `cerradura` y `alias`:
    son referencias internas cuya seguridad no se puede probar desde la `Escena` sola
    (podrían apuntar a entidades `OCULTO`/`DM` o a escenas futuras). La proyección de
    disclosure es W4.
    """
    return [f"- {_texto(acceso.nombre)} (tipo: {acceso.tipo.value})"]


def _escena_dm(escena: Escena) -> list[str]:
    lineas = [
        f"#### Escena `{escena.id}` — {_texto(escena.titulo)}",
        "",
        f"- Orden: {escena.orden}",
        f"- Visibilidad: {_vis(escena.visibilidad)}",
    ]
    lineas.extend(_iluminacion(escena.iluminacion) if escena.iluminacion is not None else [])
    lineas += [f"- Descripción: {_texto(escena.descripcion)}"]
    if escena.flags:
        lineas.append(f"- Flags: {', '.join(_texto(f) for f in escena.flags)}")
    if escena.npcs:
        lineas.append(f"- NPCs: {', '.join(_texto(n) for n in escena.npcs)}")
    if escena.encuentro_id is not None:
        lineas.append(f"- Encuentro: `{escena.encuentro_id}`")
    if escena.tesoros:
        lineas.append(f"- Tesoros: {', '.join(_texto(t) for t in escena.tesoros)}")
    lineas.append("")

    if escena.opciones_sugeridas:
        lineas.append("##### Opciones sugeridas")
        lineas += [f"- {_texto(opcion)}" for opcion in escena.opciones_sugeridas]
        lineas.append("")
    if escena.riesgos:
        lineas.append("##### Riesgos")
        lineas += [f"- {_texto(riesgo)}" for riesgo in escena.riesgos]
        lineas.append("")
    efectos = escena.efectos_de_entrada.a_dict()
    if efectos:
        lineas.append("##### Efectos de entrada")
        lineas += [f"- {clave}: {_si_no(valor)}" for clave, valor in efectos.items()]
        lineas.append("")
    if escena.objetos:
        lineas.append("##### Objetos")
        for objeto in escena.objetos:
            lineas.extend(_objeto(objeto))
        lineas.append("")
    if escena.accesos:
        lineas.append("##### Accesos")
        for acceso in escena.accesos:
            lineas.extend(_acceso(acceso))
        lineas.append("")
    return lineas


def _escena_jugador(escena: Escena) -> list[str]:
    """Render seguro para jugador; `[]` si la propia escena no es `JUGADOR`.

    Conservador por diseño: solo emite contenido **localmente** demostrable `JUGADOR`.
    Toda referencia interna (`Acceso.requisito`/`cerradura`/`alias`/`destino_escena_id`, ids
    internos) se omite porque su seguridad depende de otra entidad o escena y eso es W4.
    """
    if escena.visibilidad is not Visibilidad.JUGADOR:
        return []
    lineas = [f"## {_texto(escena.titulo)}", "", _texto(escena.descripcion), ""]
    lineas.extend(_iluminacion(escena.iluminacion) if escena.iluminacion is not None else [])
    if escena.opciones_sugeridas:
        lineas.append("### Opciones sugeridas")
        lineas += [f"- {_texto(opcion)}" for opcion in escena.opciones_sugeridas]
        lineas.append("")
    if escena.riesgos:
        lineas.append("### Riesgos")
        lineas += [f"- {_texto(riesgo)}" for riesgo in escena.riesgos]
        lineas.append("")
    visibles = [o for o in escena.objetos if o.visibilidad is Visibilidad.JUGADOR]
    if visibles:
        lineas.append("### Objetos")
        for objeto in visibles:
            lineas.extend(_objeto_jugador(objeto))
        lineas.append("")
    accesos = [a for a in escena.accesos if a.visibilidad is Visibilidad.JUGADOR]
    if accesos:
        lineas.append("### Accesos")
        for acceso in accesos:
            lineas.extend(_acceso_jugador(acceso))
        lineas.append("")
    return lineas


def _capitulo(capitulo: Capitulo) -> list[str]:
    lineas = [
        f"### Capítulo `{capitulo.id}` — {_texto(capitulo.titulo)}",
        "",
        f"- Orden: {capitulo.orden}",
        f"- Visibilidad: {_vis(capitulo.visibilidad)}",
        f"- Resumen: {_texto(capitulo.resumen)}",
        "",
    ]
    for escena in capitulo.escenas:
        lineas.extend(_escena_dm(escena))
    return lineas


def _npc(npc: NpcGuion) -> list[str]:
    lineas = [
        f"### NPC `{npc.id}` — {_texto(npc.nombre)}",
        "",
        f"- Visibilidad: {_vis(npc.visibilidad)}",
    ]
    if npc.rol:
        lineas.append(f"- Rol: {_texto(npc.rol)}")
    if npc.descripcion:
        lineas.append(f"- Descripción: {_texto(npc.descripcion)}")
    if npc.secreto:
        lineas.append(f"- Secreto: {_texto(npc.secreto)}")
    lineas.append("")
    return lineas


def _hito(hito: Hito) -> list[str]:
    linea = f"- `{hito.id}` (orden {hito.orden}, {_texto(hito.tipo)})"
    if hito.descripcion:
        linea += f": {_texto(hito.descripcion)}"
    if hito.referencia_id is not None:
        linea += f" [ref: `{hito.referencia_id}`]"
    return [linea]


def _final(final: Final) -> list[str]:
    lineas = [
        f"### Final `{final.id}` — {_texto(final.titulo)}",
        "",
        f"- Visibilidad: {_vis(final.visibilidad)}",
        f"- Descripción: {_texto(final.descripcion)}",
    ]
    if final.condicion is not None:
        lineas.append(f"- Condición: {_requisito(final.condicion)}")
    lineas.append("")
    return lineas


def render_guion_md(guion: GuionAventura) -> str:
    """Proyecta el guion completo a Markdown legible (DM/autoría). **Función pura.**

    Incluye secretos DM y contenido `OCULTO` porque es la proyección legible del script
    completo (H1). No es fuente del runtime, ni del loader, ni de validación.
    """
    lineas: list[str] = [f"# Guion: {_texto(guion.titulo)}", ""]
    lineas += [
        "## Metadatos",
        "",
        f"- Aventura: `{guion.aventura_id}`",
        f"- Campaña: `{guion.campaña_id}`",
        f"- Versión de esquema: {guion.version_schema}",
        f"- Capítulo inicial: `{guion.capitulo_inicial_id}`",
        "",
    ]
    if guion.flags_declaradas:
        lineas += ["## Flags declaradas", ""]
        lineas += [f"- `{_texto(flag)}`" for flag in guion.flags_declaradas]
        lineas.append("")
    if guion.aliases_destino:
        lineas += ["## Alias de destino", ""]
        lineas += [
            f"- `{_texto(alias)}` → `{destino}`" for alias, destino in guion.aliases_destino.items()
        ]
        lineas.append("")
    if guion.capitulos:
        lineas += ["## Capítulos", ""]
        for capitulo in guion.capitulos:
            lineas.extend(_capitulo(capitulo))
    if guion.npcs:
        lineas += ["## NPCs", ""]
        for npc in guion.npcs:
            lineas.extend(_npc(npc))
    if guion.encuentros:
        lineas += ["## Encuentros", ""]
        for encuentro in guion.encuentros:
            lineas += [
                f"### Encuentro `{encuentro.id}`",
                "",
                f"- Visibilidad: {_vis(encuentro.visibilidad)}",
                f"- {_texto(encuentro.descripcion)}",
            ]
            if encuentro.enemigos:
                lineas.append(f"- Enemigos: {', '.join(_texto(e) for e in encuentro.enemigos)}")
            lineas.append("")
    if guion.tesoros:
        lineas += ["## Tesoros", ""]
        for tesoro in guion.tesoros:
            lineas += [
                f"### Tesoro `{tesoro.id}` — {_texto(tesoro.nombre)}",
                "",
                f"- Visibilidad: {_vis(tesoro.visibilidad)}",
            ]
            if tesoro.descripcion:
                lineas.append(f"- Descripción: {_texto(tesoro.descripcion)}")
            if tesoro.objetos:
                lineas.append(f"- Objetos: {', '.join(_texto(o) for o in tesoro.objetos)}")
            lineas.append("")
    if guion.timeline:
        lineas += ["## Timeline", ""]
        for hito in guion.timeline:
            lineas.extend(_hito(hito))
        lineas.append("")
    if guion.finales:
        lineas += ["## Finales", ""]
        for final in guion.finales:
            lineas.extend(_final(final))
    return "\n".join(lineas).rstrip() + "\n"


def render_escena_jugador_md(escena: Escena) -> str:
    """Proyecta una escena a Markdown **seguro para jugador**. **Función pura.**

    Solo emite contenido con `Visibilidad.JUGADOR` (G9/AS-8): si la escena no es
    `JUGADOR`, devuelve `""`; los accesos/objetos no visibles se omiten. No conoce
    capítulos ni disclosure: la divulgación progresiva es W4 (`proyectar`).
    """
    lineas = _escena_jugador(escena)
    if not lineas:
        return ""
    return "\n".join(lineas).rstrip() + "\n"
