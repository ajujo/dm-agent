# Registro de decisiones (ADR ligeros)

Cada archivo documenta una decisión arquitectónica cerrada: contexto, decisión,
consecuencias. Formato deliberadamente mínimo.

Las decisiones aún abiertas viven en [`../DECISIONES_ABIERTAS.md`](../DECISIONES_ABIERTAS.md).

| ADR | Decisión | Estado | Fase |
|-----|----------|--------|------|
| [ADR-0001](./0001-lengua-identificadores.md) | Lengua de identificadores | Aceptada | F1.1 |
| [ADR-0002](./0002-validacion-schemas.md) | Validación de schemas (`pydantic` v2) | Aceptada | F1.1 |
| [ADR-0003](./0003-backend-configuracion.md) | Backend de configuración | Aceptada | F1.1 |
| [ADR-0004](./0004-cliente-llm.md) | Cliente LLM (`httpx` directo) | Aceptada | F1.1 |
| [ADR-0005](./0005-persistencia-inicial.md) | Persistencia inicial | Aceptada | F1.1 |
| [ADR-0006](./0006-mutacion-validada-evento-coherente.md) | Mutación validada con evento coherente: `transicion_pendiente.json`, pendiente único con `O_EXCL`, auto-reparación en el arranque | Aceptada | R0.3 |
| [ADR-0007](./0007-contrato-regresion-baseline.md) | Contrato de regresión del baseline: suite mono-tona, universos derivados, línea base append-only, verificador no-pytest | Aceptada | R0.4 |
| [ADR-0008](./0008-campana-contenedor.md) | Campaña como contenedor versionado dentro del conmutador: 4 campos, gate de versión en el modelo, `"meta"` fuera del escalón sin eventos | Aceptada | R1.1 |
| [ADR-0009](./0009-aventura-ciclo-vida.md) | Aventura como metadato versionado con ciclo cerrado: 6 campos, 11 aristas legales de 36, `archivada` terminal, sin puntero en `Campaña`, bloqueo por meta ilegible proporcional con exención única; R1-03 cierra D-3/D-5 y añade D-9 («seleccionar» = arista `→ ACTIVA`) | Aceptada | R1.2 (R1.3) |
| [ADR-0013](./0013-licencia.md) | Licencia del proyecto | Aceptada | F1.1 |
| [ADR-0017](./0017-dnd55-narrativo-solitario.md) | D&D 5.5 narrativo en solitario / teatro de la mente | Aceptada históricamente; supersedida parcialmente por D-VISION-01/02 | F3.2 → R4–R8 |
| [ADR-0018](./0018-combate-dnd-narrativo.md) | Combate D&D narrativo: iniciativa, turnos, ataques, ventaja/desventaja y reacciones propuestas sin grid | Aceptada históricamente; supersedida parcialmente por D-VISION-01/04 | F5 → R7 |
| [ADR-0019](./0019-personaje-srd-lite.md) | Catálogo de personaje SRD-lite y frontera R3/R4: H2 4+4+4, IDs canónicos, `Ficha` v1 sin bump, sin `competencias`, caster = identidad, selección por `M.personaje_activo_id`, Markdown derivado | Aceptada | R3 |
| [ADR-0020](./0020-compendio-extensible.md) | Compendio extensible: identidad `(namespace,kind,local_id)`, capas, sin override implícito, loader FS determinista, refs tipadas, versionado por ejes, Markdown derivado, frontera R3/H3/H4/H5 | Propuesta corregida (H-COMPENDIO, post-Sol) | H-COMPENDIO |
| [D-VISION-01](./D-VISION-01-producto-autonomia.md) | Producto y autonomía: el agente dirige, el jugador juega | Aceptada (visión) | Visión |
| [D-VISION-02](./D-VISION-02-simplificacion-dnd.md) | Simplificación de D&D: núcleo "tipo Basic" y progresión | Aceptada (visión) | Visión |
| [D-VISION-03](./D-VISION-03-aventura-guion.md) | Aventura como guión: autoría, consumo y descarrilamiento | Aceptada (visión) | Visión |
| [D-VISION-04](./D-VISION-04-validacion-escena-verdad.md) | Validación de acciones y escena como verdad | Aceptada (visión) | Visión |
| [D-VISION-05](./D-VISION-05-memoria-continuidad.md) | Memoria y continuidad: dos documentos y campaña-contenedor | Aceptada (visión) | Visión |
| [D-VISION-06](./D-VISION-06-muerte.md) | Muerte: rara, advertida y narrativamente significativa | Aceptada (visión) | Visión |
| [D-VISION-07](./D-VISION-07-mundos-oficiales-privados.md) | Mundos oficiales como material privado del usuario | Aceptada (visión) | Visión |
| [D-VISION-08](./D-VISION-08-interfaz-latencia-robustez.md) | Interfaz, latencia y robustez | Aceptada (visión) | Visión |
| [D-VISION-09](./D-VISION-09-roadmap-prioridades.md) | Prioridades del roadmap | Aceptada (visión) | Visión |
