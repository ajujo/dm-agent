# D-VISION-01 — Producto y autonomía: el agente dirige, el jugador juega

- **Estado:** Aceptada (visión validada, 2026-09-07)
- **Implementación:** pendiente; ver [`../VISION.md`](../VISION.md).

## Contexto

La visión de producto es un **Dungeon Master local, autónomo y persistente**
para una tarde de D&D simplificado en solitario, "sin administrar ni
corregir el sistema". El diseño actual asumía que el humano administra el
motor (confirmar reacciones, `/tool` manual, avisos que el LLM debe narrar),
lo que choca con esa visión.

## Decisión

> El agente **dirige el flujo completo**; el jugador **solo juega**.

- El agente resuelve **todo lo mecánico** (tiradas, daño, HP, XP, tesoro,
  nivel) y **todo el mundo** (PNJ, escenas, consecuencias) **sin pedir
  confirmación**.
- El jugador controla **solo decisiones de rol** (qué hace/dice su
  personaje, opciones de historia).
- La confirmación manual de mecánicas **desaparece casi por completo**; solo
  queda el **aviso** ante consecuencias irreversibles de campaña (muerte
  permanente, pactos, cambios de mundo).
- **Matización mecánica:** cuando se dice que el agente "resuelve toda la
  mecánica", el **LLM orquesta y narra**, pero las reglas y los resultados
  mecánicos se resuelven **mediante tools/lógica determinista siempre que
  exista soporte** (dados, HP, XP, combate, condiciones, inventario). El LLM
  nunca decide una mecánica que una tool puede resolver.

## Consecuencias

- Se elimina la administración manual del jugador: confirmar reacciones
  (D-COMBATE-04), `/tool` como muleta, avisos que el LLM debe narrar. Las
  tools siguen; cambia la capa de validación de acciones (ver
  [D-VISION-04](D-VISION-04-validacion-escena-verdad.md)).
- El bloque F6.x de robustez cambia de naturaleza: ya no es "corregir al
  modelo para que llame tools", sino "el motor valida y el bucle pide
  re-intento al jugador".
- El flujo de aprobación de reglas del usuario (D17: elegir A/B/C) pasa a
  **interno del agente**: el DM decide la adaptación, no el jugador.
