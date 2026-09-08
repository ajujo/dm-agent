# D-VISION-07 — Mundos oficiales como material privado del usuario

- **Estado:** Aceptada (visión validada, 2026-09-07)
- **Implementación:** pendiente; ver [`../VISION.md`](../VISION.md).

## Contexto

El jugador quiere usar settings oficiales (Reinos Olvidados, Dragonlance,
Dark Sun, Ravenloft) con nombres/localizaciones oficiales y tiene material
propio. La política del repo (AGENTS.md §15) prohíbe contenido con copyright
restringido y solo permite SRD 5.1 y casero.

## Decisión

> Los settings oficiales se tratan **únicamente como material privado
> aportado por el usuario**, **sin implicar distribución ni inclusión de
> contenido protegido en el repo**.

- El agente puede usar nombres/localizaciones oficiales **solo si el usuario
  tiene los libros correspondientes**; se incluye un **aviso** de "solo con
  libros".
- Ese material vive en `compendio_privado/` (gitignored), no se distribuye.
- **Nunca** se reproduce lore protegido en el repositorio.

## Consecuencias

- Se mantiene la separación motor/contenido y la política de licencia
  (D13, D17, ARQUITECTURA §4).
- El contenido oficial es privado del usuario; el repo solo contiene SRD y
  casero.
- Se añade un aviso de "solo con libros" en la gestión de mundos.
