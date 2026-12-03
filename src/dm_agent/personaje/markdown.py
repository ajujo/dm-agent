"""Proyección derivada `fichas_md/<pid>.md` (R3 W8, R3-A5/R3-A6).

`fichas_md/<pid>.md` **no es fuente de verdad**: es una **PROYECCIÓN DERIVADA**,
reconstruible y no autoritativa de la `Ficha` estructurada (v1) persistida en
`campañas/<c>/fichas/<pid>.json`. Este módulo es su único regenerador canónico,
siguiendo el patrón de proyección derivada ya establecido en `memoria/`:

- **renderer PURO** (`render_ficha_markdown`): `Ficha` → texto canónico, sin
  escrituras, sin reloj, sin `uuid`, sin LLM, sin red, sin recálculo de mecánica
  (lee `hp_max`/`ca`/`bonificador_competencia` tal cual).
- **detección** (`detectar_ficha_md_divergente`): ausente/current/divergente/ilegible,
  comparando **bytes** contra el render canónico (nunca por `mtime`).
- **publicación atómica** (`regenerar_ficha_md`): reutiliza la primitiva durable
  `actualizar_pending_atomico_durable` (`tmp + fsync + replace + fsync dir`).

El `.md` **nunca** se lee para construir una `Ficha`, decidir el personaje activo
(`M.personaje_activo_id` sigue siendo la única autoridad) ni recalcular mecánica.
No hay round-trip MD→`Ficha`: la corrección es `Ficha`→Markdown.

Legacy. Una `Ficha` v1 sin IDs canónicos se renderiza igualmente: se muestra el
display libre tal cual, sin inferir IDs ni migrar la ficha. La identidad canónica,
cuando existe, se acompaña del `*_id`; el display sigue siendo el validado por R3.
"""

from __future__ import annotations

from pathlib import Path

from dm_agent.esquemas.ficha import Ficha
from dm_agent.estado.clasificacion_storage import SUBDIR_CAMPAÑAS
from dm_agent.estado.gestor import ErrorEstadoInvalido, ErrorEstadoNoEncontrado, GestorEstado
from dm_agent.estado.io import actualizar_pending_atomico_durable

#: Subdirectorio de proyecciones Markdown por campaña (contrato W8).
SUBDIR_FICHAS_MD = "fichas_md"
#: Extensión canónica de la proyección.
EXTENSION_MD = ".md"

_ORDEN_ATRIBUTOS: tuple[tuple[str, str], ...] = (
    ("fuerza", "Fuerza"),
    ("destreza", "Destreza"),
    ("constitucion", "Constitución"),
    ("inteligencia", "Inteligencia"),
    ("sabiduria", "Sabiduría"),
    ("carisma", "Carisma"),
)


class ErrorProyeccionFicha(Exception):
    """La fuente autoritativa no permite regenerar la proyección (fail-closed).

    No es un error del `.md` (esa es la proyección reconstruible): es un error de la
    `Ficha`. Cuando se levanta, no se ha escrito nada.
    """


def _nombre_simple(campo: str, valor: object) -> str:
    """Exige que `valor` sea un **nombre simple** de componente de ruta (aislamiento).

    Un id con separadores o `.`/`..` escaparía del contenedor de la campaña.
    """
    if not isinstance(valor, str) or not valor.strip():
        raise ErrorProyeccionFicha(f"`{campo}` debe ser un id (cadena no vacía) y viene {valor!r}")
    partes = Path(valor).parts
    if len(partes) != 1 or partes[0] != valor or partes[0] in {".", ".."}:
        raise ErrorProyeccionFicha(
            f"`{campo}` debe ser un nombre simple (sin separadores de ruta ni '.', '..') "
            f"y viene {valor!r}"
        )
    return valor


def ruta_ficha_md(campaña_id: str, personaje_id: str, *, raiz_storage: Path | str) -> Path:
    """Ruta canónica de la proyección: `campañas/<c>/fichas_md/<pid>.md`."""
    campaña_id = _nombre_simple("campaña_id", campaña_id)
    personaje_id = _nombre_simple("personaje_id", personaje_id)
    return (
        Path(raiz_storage)
        / SUBDIR_CAMPAÑAS
        / campaña_id
        / SUBDIR_FICHAS_MD
        / f"{personaje_id}{EXTENSION_MD}"
    )


_REEMPLAZOS_INLINE: tuple[tuple[str, str], ...] = (
    ("\\", "\\\\"),
    ("`", "\\`"),
    ("*", "\\*"),
    ("_", "\\_"),
    ("[", "\\["),
    ("]", "\\]"),
    ("#", "\\#"),
    ("|", "\\|"),
)


def _inline(texto: str) -> str:
    """Escapa texto de una sola línea para Markdown de forma determinista.

    Neutraliza backslash y signos que romperían la línea (`*`, `_`, `` ` ``, `[`, `]`,
    `#`, `|`) y convierte los saltos de línea en `<br>` para no romper la lista. No
    altera el valor almacenado en la `Ficha`: es una decisión de render.
    """
    normalizado = texto.replace("\r\n", "\n").replace("\r", "\n")
    for crudo, escapado in _REEMPLAZOS_INLINE:
        normalizado = normalizado.replace(crudo, escapado)
    return normalizado.replace("\n", "<br>")


def _code(texto: str) -> str:
    """Envuelve texto en un *code span* seguro (solo importan los backticks).

    Dentro de un code span los signos Markdown son literales; basta con neutralizar los
    backticks (delimitador mÃ¡s largo si el texto los contiene) y con colapsar saltos de
    lÃ­nea. No se altera el valor almacenado.
    """
    normalizado = texto.replace("\r\n", "\n").replace("\r", "\n").replace("\n", " ")
    if "`" in normalizado:
        return f"`` {normalizado} ``"
    return f"`{normalizado}`"


def _identidad(display: str, id_canonico: str | None) -> str:
    """Display o 'Display (id)'; legacy (sin id) conserva el display libre."""
    if id_canonico is None:
        return _inline(display)
    return f"{_inline(display)} ({_code(id_canonico)})"


def render_ficha_markdown(ficha: Ficha) -> str:
    """Renderer PURO `Ficha` → Markdown canónico (determinista, sin disco).

    Secciones: identidad (IDs si existen), atributos, estado (HP/CA/competencia),
    equipo y trasfondo (`historia`). Lee los valores tal cual; **no** recalcula
    mecánica ni inventa campos (sin competencias, hechizos, daño, peso ni progresión).
    """
    lineas: list[str] = ["# Ficha de personaje", ""]

    lineas.append("## Identidad")
    lineas.append(f"- **ID**: {_code(ficha.id)}")
    lineas.append(f"- **Nombre**: {_inline(ficha.nombre)}")
    lineas.append(f"- **Nivel**: {ficha.nivel}")
    lineas.append(f"- **Clase**: {_identidad(ficha.clase, ficha.clase_id)}")
    lineas.append(f"- **Especie**: {_identidad(ficha.raza, ficha.especie_id)}")
    trasfondo_display = ficha.trasfondo if ficha.trasfondo else "—"
    lineas.append(f"- **Trasfondo**: {_identidad(trasfondo_display, ficha.trasfondo_id)}")
    lineas.append("")

    lineas.append("## Atributos")
    lineas.append("| Atributo | Valor |")
    lineas.append("| --- | --- |")
    for campo, etiqueta in _ORDEN_ATRIBUTOS:
        lineas.append(f"| {etiqueta} | {getattr(ficha.atributos, campo)} |")
    lineas.append("")

    lineas.append("## Estado")
    lineas.append(f"- **HP**: {ficha.hp_actual} / {ficha.hp_max}")
    lineas.append(f"- **CA**: {ficha.ca}")
    lineas.append(f"- **Bonificador de competencia**: +{ficha.bonificador_competencia}")
    if ficha.oro > 0:
        lineas.append(f"- **Oro**: {ficha.oro} po")
    if ficha.huecos_conjuro_max > 0:
        lineas.append(
            f"- **Huecos de conjuro**: {ficha.huecos_conjuro_actual} / {ficha.huecos_conjuro_max}"
        )
    lineas.append("")

    if ficha.rasgos:
        lineas.append("## Rasgos")
        for rasgo in ficha.rasgos:
            lineas.append(f"- {_inline(rasgo)}")
        lineas.append("")

    lineas.append("## Equipo")
    if ficha.inventario:
        for item in ficha.inventario:
            sufijo = " (equipado)" if item.equipado else ""
            lineas.append(f"- {_inline(item.nombre)} ×{item.cantidad}{sufijo}")
    else:
        lineas.append("- Sin equipo.")
    lineas.append("")

    lineas.append("## Trasfondo")
    if ficha.historia:
        lineas.append(ficha.historia)
    else:
        lineas.append("Sin historia registrada.")
    lineas.append("")

    return "\n".join(lineas)


def _cargar_ficha(campaña_id: str, personaje_id: str, *, raiz_storage: Path | str) -> Ficha:
    """Carga la `Ficha` autoritativa; su ausencia es fail-closed."""
    gestor = GestorEstado(Path(raiz_storage))
    try:
        return gestor.cargar_ficha(campaña_id, personaje_id)
    except ErrorEstadoNoEncontrado as exc:
        raise ErrorProyeccionFicha(
            f"no existe la ficha {personaje_id!r} de la campaña {campaña_id!r}: sin fuente "
            "autoritativa no hay proyección (fail-closed)"
        ) from exc


def detectar_ficha_md_divergente(
    campaña_id: str, personaje_id: str, *, raiz_storage: Path | str
) -> bool:
    """¿La proyección falta o diverge del render canónico? (comparación por bytes).

    `True` para ausente/divergente/ilegible; `False` solo si es idéntica al render
    canónico. Nunca `mtime`. Si la `Ficha` no valida, se levanta
    `ErrorProyeccionFicha` (no se responde «divergente» como si fuera un problema del `.md`).
    """
    ficha = _cargar_ficha(campaña_id, personaje_id, raiz_storage=raiz_storage)
    esperado = render_ficha_markdown(ficha)
    ruta = ruta_ficha_md(campaña_id, personaje_id, raiz_storage=raiz_storage)
    try:
        actual = ruta.read_text(encoding="utf-8")
    except FileNotFoundError:
        return True
    except OSError:
        return True
    return actual != esperado


def regenerar_ficha_md(campaña_id: str, personaje_id: str, *, raiz_storage: Path | str) -> Path:
    """Regenera `fichas_md/<pid>.md` como proyección pura de la `Ficha` (idempotente).

    Si la proyección ya es idéntica al render canónico, **no escribe**. Si no,
    publica con la primitiva durable (`tmp + fsync + replace + fsync dir`). Nunca
    toca la `Ficha`, `M` ni `U`.
    """
    ficha = _cargar_ficha(campaña_id, personaje_id, raiz_storage=raiz_storage)
    esperado = render_ficha_markdown(ficha)
    ruta = ruta_ficha_md(campaña_id, personaje_id, raiz_storage=raiz_storage)
    try:
        if ruta.read_text(encoding="utf-8") == esperado:
            return ruta
    except FileNotFoundError:
        pass
    except OSError:
        # Ilegible: se intenta republicar; el fallo real lo propaga el writer.
        pass
    ruta.parent.mkdir(parents=True, exist_ok=True)
    actualizar_pending_atomico_durable(ruta, esperado)
    return ruta


def reparar_proyecciones_ficha(campaña_id: str, *, raiz_storage: Path | str) -> int:
    """Regenera las proyecciones `fichas_md/*.md` ausentes/divergentes de la campaña.

    Dueño de **recuperación** del artefacto derivado (R3 W8 F2): enumera las `Ficha`
    autoritativas de la campaña y regenera sólo las cuya proyección falta o diverge. Lo
    consume el owner de proyección de arranque (`arranque.reparar_proyeccion`), por lo que
    corre **después** de la recuperación R0-03, nunca antes: no proyecta candidatos, ni
    `Markdown`, ni fichas que no carguen (autoridad dudosa ⇒ se omite, sin fabricar `.md`).
    No emite eventos ni toca `Ficha`/`M`/`U`.

    Returns:
        Número de proyecciones regeneradas (`0` si todas eran `CURRENT`).
    """
    gestor = GestorEstado(Path(raiz_storage))
    regeneradas = 0
    for personaje_id in gestor.listar_fichas(campaña_id):
        try:
            if not detectar_ficha_md_divergente(
                campaña_id, personaje_id, raiz_storage=raiz_storage
            ):
                continue
            regenerar_ficha_md(campaña_id, personaje_id, raiz_storage=raiz_storage)
        except (ErrorProyeccionFicha, ErrorEstadoInvalido, ErrorEstadoNoEncontrado):
            # Ficha ilegible/inválida: no hay autoridad fiable que proyectar. Se omite
            # (la reparación de arranque no fabrica `.md` desde JSON dudoso). Un fallo del
            # *writer* no entra aquí: `regenerar_ficha_md` propaga `OSError`.
            continue
        regeneradas += 1
    return regeneradas


__all__ = [
    "ErrorProyeccionFicha",
    "SUBDIR_FICHAS_MD",
    "detectar_ficha_md_divergente",
    "regenerar_ficha_md",
    "render_ficha_markdown",
    "reparar_proyecciones_ficha",
    "ruta_ficha_md",
]
