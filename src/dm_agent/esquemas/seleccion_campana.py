"""Esquema `CampañaSeleccionada`: la campaña elegida, persistida entre arranques (R1-04).

El artefacto `storage/seleccion_campana.json` fija la campaña activa para que la elección
sobreviva entre arranques sin depender de `--campaña` ni del fallback legacy
`campaña_activa`. Es un modelo **nuevo** y no reusa `Campaña`: la selección no es el
contenedor de la partida, es un puntero versionado a uno de esos contenedores, y
compartir el esquema obligaría a `Campaña` a cargar campos que no le pertenecen.

Dos campos, y cada decisión de diseño es explícita (D-4):

- **Versionado con gate estricto.** `version_schema` distinto de 1 aborta nombrando la
  migración, hacia arriba y hacia abajo, con el mismo criterio que `Campaña._validar_version`:
  un 2 en disco no es "una selección un poco más nueva", es un formato que no sabemos
  interpretar, y releerlo como v1 corrompería en silencio. El gate vive en el modelo para que
  lo apliquen a la vez el lector y el escritor del artefacto, que llegan en waves posteriores
  de R1-04: W0 declara solo la forma del dato. Es un `field_validator("version_schema")` y no
  un `model_validator(mode="after")` (corrección de la revisión adversarial de W1): el gate de
  modelo **no se ejecuta** si otro campo ya falló, así que un payload con versión incorrecta
  **y** `campaña_id` inválido perdía «migración». El `field_validator` garantiza el
  comportamiento observable que la SPEC ya exigía, sin cambiar el schema ni la decisión.
- **Sin `actualizado_en`.** No hay requisito real que lo necesite; un timestamp no
  sustituye un log y no se amplía el contrato «por si acaso» (AGENTS.md §15: nada de
  campos sin escritor y lector identificables hoy).
- **`extra="forbid"`.** Un campo escrito a mano no puede colarse como parte del contrato.

El **nombre del módulo es ASCII** (`seleccion_campana.py`, sin ñ): `8b8a060` renombró
`esquemas/campaña.py → campana.py` porque en macOS el FS expone la ñ en NFD y el módulo
dejaba de importarse (SPEC N1). El **campo** JSON sigue siendo `campaña_id`; solo el
nombre del fichero Python y el del artefacto (`seleccion_campana.json`, decisión A-1)
se unifican a ASCII.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict, field_validator

from dm_agent.esquemas.comun import CadenaNoVacia

#: Versión del formato de `seleccion_campana.json`. Sube solo cuando un campo nuevo lo
#: exija, con su migración en `scripts/migraciones/` (AGENTS.md §10). R1-04 la introduce
#: en 1 y ningún ticket posterior la ha subido todavía.
VERSION_ESQUEMA_SELECCION = 1


class CampañaSeleccionada(BaseModel):
    """Puntero versionado a la campaña elegida (`storage/seleccion_campana.json`)."""

    model_config = ConfigDict(extra="forbid")

    version_schema: int = VERSION_ESQUEMA_SELECCION
    campaña_id: CadenaNoVacia

    @field_validator("campaña_id")
    @classmethod
    def _validar_campaña_id(cls, valor: str) -> str:
        """Exige que `campaña_id` sea un **nombre simple** de componente de ruta.

        No es una preferencia de saneamiento: el id se resuelve a `campañas/<id>/` al
        comprobar que la campaña está registrada, así que un id con separadores apunta
        fuera del contenedor. Se ejecuta antes de esta validación y `CampañaSeleccionada`
        con `campaña_id="../evil"` construía bien y describía `<raiz>/campañas/../evil`,
        es decir `<raiz>/evil`.

        Se **replica la regla** de `Campaña._validar_id` y no se importa el validador de
        `campana.py`: importarlo acoplaría los dos esquemas y haría que un cambio en la
        forma del id de campaña alterase, sin querer, la forma del id de la selección. El
        repo ya eligió replicar la regla cuando el validador vive en otra capa.

        Nota: el vacío no llega aquí. `CadenaNoVacia` lo rechaza antes con «no puede estar
        vacío», y separar los dos casos es lo correcto (§13.3 H-5): pedirían mensajes
        distintos y agruparlos daría un falso rojo.
        """
        partes = Path(valor).parts
        if len(partes) != 1 or partes[0] != valor or partes[0] in {".", ".."}:
            raise ValueError(
                f"`campaña_id` debe ser un nombre simple de campaña (sin separadores de ruta "
                f"y distinto de '.' y '..') y viene {valor!r}; el id es el nombre del "
                "directorio de la campaña"
            )
        return valor

    @field_validator("version_schema")
    @classmethod
    def _validar_version(cls, valor: int) -> int:
        """Rechaza cualquier `version_schema` ≠ 1, hacia arriba y hacia abajo.

        No se rechaza solo `> 1`: no sabemos interpretar un 2, así que un 2 en disco es una
        anomalía que debe abortar, no material para reinterpretar como v1. Un 0 o un
        negativo denuncian un escritor roto, no una versión antigua soportada: no hay
        formato previo del que migrar, R1-04 introduce el formato.

        **Corrección descubierta en la revisión adversarial de W1 (ronda 3): el gate era un
        `model_validator(mode="after")` y pydantic NO lo ejecuta si un validador de **campo**
        (`campaña_id`) ya falló.** Un payload con `version_schema=2` **y** un `campaña_id`
        inválido producía solo el error del id y se perdía «migración», que es justo la
        acción que la tabla de §4.6 exige para la fila «schema/version incorrecta». La SPEC
        cerró el comportamiento observable («cualquier versión ≠ 1 nombra migración») y
        prescribió el `model_validator` por precedente de `Campaña._validar_version`, pero
        ese mecanismo **no garantizaba** el comportamiento ante errores simultáneos. Un
        `field_validator` sí: corre con los demás validadores de campo y su error convive
        con el del id. No cambia la decisión de producto ni la forma del schema —mismos dos
        campos, misma versión 1, mismo mensaje—; solo hace real la garantía que la SPEC ya
        exigía. R1-01 (`Campaña`) conserva el `model_validator` y su comportamiento latente:
        queda **fuera del alcance** de R1-04.
        """
        if valor != VERSION_ESQUEMA_SELECCION:
            raise ValueError(
                f"`seleccion_campana.json` declara version_schema={valor} y este "
                f"programa solo entiende la {VERSION_ESQUEMA_SELECCION}; se requiere una "
                "migración antes de leer la selección"
            )
        return valor


def texto_seleccion_persistido(seleccion: CampañaSeleccionada) -> str:
    """Texto exacto que se persiste en `storage/seleccion_campana.json`.

    Definido junto al dueño del formato y una sola vez, como `texto_meta_persistido`: quien
    valida y quien escribe tienen que usar estos mismos bytes. Si cada ruta serializara por
    su cuenta, lo que se valida y lo que queda en disco dejarían de coincidir.

    `indent=2` es el formato de todo el repo desde F3.2.

    Args:
        seleccion: Modelo ya construido que se va a persistir.

    Returns:
        El JSON canónico del artefacto, con `indent=2`.
    """
    return seleccion.model_dump_json(indent=2)
