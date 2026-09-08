# D-VISION-04 — Validación de acciones y escena como verdad

- **Estado:** Aceptada (visión validada, 2026-09-07)
- **Implementación:** pendiente; ver [`../VISION.md`](../VISION.md).

## Contexto

El jugador quiere que el DM **rechace** acciones imposibles y pida otra
("no te pasa nunca"), pero sin que un rechazo le prive de actuar, y sin que
el DM permita imposibles porque no describió la escena fielmente (ej. "salgo
por la ventana" cuando no hay ventanas).

## Decisión

> Rechazo solo ante **imposibilidad mecánica verificable**, con la
> **descripción fiel de la escena como verdad** de validación.

- El agente rechaza una acción **solo** ante imposibilidad mecánica
  verificable (regla, recurso, estado) en cualquier dominio, con explicación
  clara y **nueva petición de acción**.
- **Nunca** rechaza por desviarte del guión ni por elecciones de rol (eso se
  adapta; ver D-VISION-03).
- El rechazo **nunca priva de actuar**: en combate no se pierde el turno por
  una acción inválida.
- El DM **describe la escena completa y fiel** al entrar (puertas, ventanas,
  cerraduras, salidas, objetos, iluminación) y mantiene un **modelo de
  escena** (entradas/salidas/objetos) como **verdad de validación**. La
  incoherencia física tolerada es ~cero. La descripción es **parte del
  estado**, no texto libre.
- **Invierte la política de avisos no bloqueantes (D-COMBATE-06) solo para el
  jugador**: las tools devuelven `ok=False` con motivo legible y el bucle
  pregunta de nuevo.

## Consecuencias

- Requiere un **estado de escena autoritativo** (modelo de escena) junto al
  estado mecánico.
- Cambia la capa de validación de acciones del agent loop (ver D-VISION-01):
  `ok=False` + motivo + re-petición.
- La libertad narrativa (no bloquear por desviarse ni por rol) se preserva.
