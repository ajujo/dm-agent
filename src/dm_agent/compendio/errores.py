"""Taxonomía mínima de errores del compendio (R4-W0-A).

Solo se implementa lo que la fundación de identidad/referencias necesita hoy. La
taxonomía crece por slice: los errores de loader, manifiesto, índice, visibilidad y
adaptador R3 se añaden cuando su slice los usa, no como placeholders.

Contrato (approved REFERENCE-DESIGN §11):
- base única ``ErrorCompendio`` con un ``codigo`` estructurado y estable;
- códigos *internos* para la validación estructural (este slice) y, más adelante,
  un código *externo* colapsado (``TARGET_NOT_FOUND``) para la resolución visible.

Los mensajes son deterministas y **no** se usan para decidir: los llamantes leen
``codigo``.
"""

from __future__ import annotations


class ErrorCompendio(Exception):
    """Base de la taxonomía del compendio.

    Args:
        codigo: código estable y machine-readable (p. ej. ``MALFORMADA``).
        valor: valor que provocó el fallo, para trazabilidad; no es la autoridad de decisión.
        detalle: descripción humana determinista.

    Attributes:
        codigo: el código estructurado.
        valor: el valor asociado al fallo (puede ser ``None``).
        detalle: el detalle textual.
    """

    def __init__(self, codigo: str, valor: object = None, detalle: str = "") -> None:
        self.codigo = codigo
        self.valor = valor
        self.detalle = detalle
        super().__init__(self._mensaje())

    def _mensaje(self) -> str:
        base = f"[{self.codigo}]"
        if self.detalle:
            base = f"{base} {self.detalle}"
        if self.valor is not None:
            base = f"{base}: {self.valor!r}"
        return base


class ErrorIdentidad(ErrorCompendio):
    """Identidad canónica mal formada o con un componente inválido.

    Códigos de este slice: ``MALFORMADA`` (no tiene la forma
    ``namespace:kind:local_id``) y ``COMPONENTE_INVALIDO`` (un componente no es un
    slug ASCII canónico o está vacío).
    """


class ErrorReferencia(ErrorCompendio):
    """Referencia tipada inválida.

    Causas **internas** de este slice: ``MALFORMADA``, ``SIN_CUALIFICAR`` y
    ``KIND_INCORRECTO``. El **código externo** ``TARGET_NOT_FOUND`` se emite desde la
    resolución visible (W0-C) y es observacionalmente igual para un objetivo ausente,
    privado o fuera de scope (HC-11).
    """


class ErrorEntidadDuplicada(ErrorCompendio):
    """Dos entidades con la misma identidad canónica en el mismo almacén (HC-4).

    Fail-closed: no hay *last-wins* ni precedencia por orden de carga.
    """


class ErrorManifiesto(ErrorCompendio):
    """Manifiesto ausente, ilegible o inválido (HC-7)."""


class ErrorNamespaceColision(ErrorCompendio):
    """El mismo namespace desde dos raíces, o dos namespaces sobre la misma raíz (C6)."""


class ErrorKindDirectorio(ErrorCompendio):
    """El `kind` declarado no está registrado o no coincide con la carpeta física (HC-1/C3)."""


class ErrorSchemaVersion(ErrorCompendio):
    """`schema_version` de una familia ausente o no soportada (HC-7)."""


class ErrorEntidad(ErrorCompendio):
    """Entidad canónica ausente, ilegible o inválida (HC-1/HC-5)."""


class ErrorProcedencia(ErrorCompendio):
    """Procedencia de entidad inválida (HC-9)."""
