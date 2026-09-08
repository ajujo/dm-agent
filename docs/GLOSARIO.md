# Glosario — dm-agent (visión de producto)

> Términos de la visión validada. Ver [`VISION.md`](./VISION.md) y los ADRs
> [`decisiones/D-VISION-*`](./decisiones/D-VISION-01-producto-autonomia.md).

| Término | Definición |
|---|---|
| **Autonomía del DM** | El agente dirige el flujo completo (escena, combate, mundo, consecuencias) sin pedir confirmación mecánica; el jugador solo decide rol. |
| **El LLM orquesta, las tools deciden** | El LLM narra y orquesta, pero las reglas y resultados mecánicos se resuelven mediante tools/lógica determinista siempre que exista soporte. |
| **Guión de aventura (script)** | Documento .md extenso y detallado, estilo aventura de papel, autorizado por el DM antes de jugar: gancho, sinopsis, capítulos por escena, encuentros, NPCs, enemigos, tesoro, finales, y el timeline/evolución de la historia. El DM lo sigue fielmente. |
| **Descarrilamiento** | El jugador abandona la línea del guión. Es *difícil* (el DM guía, no rechaza); el DM adapta sobre la marcha, y solo si el desvío es estructural se regenera el script, entre sesiones. |
| **Frentes abiertos** | Hilos argumentales pendientes (incluidos los arcos del jugador) registrados como entidades; pueden desarrollarse en aventuras futuras. |
| **Escena como verdad** | La escena actual se describe completa y fiel (puertas, ventanas, cerraduras, salidas, objetos) y ese modelo de escena es la verdad contra la que se validan las acciones. La descripción es parte del estado, no texto libre. |
| **Validación bloqueante** | El agente rechaza una acción solo ante imposibilidad mecánica verificable, con explicación y nueva petición; nunca por desviarse del guión ni por rol; nunca priva de actuar. |
| **Memoria reciente** | Documento de bitácora + resumen, inyectado compacto en la siguiente sesión. |
| **Biblia de campaña** | Referencia grande de consulta (mundo, PNJ, facciones, lugares) que evoluciona, separada de los scripts de aventura, consultada bajo demanda, no inyectada entera. |
| **Campaña-contenedor** | La campaña es el contenedor persistente (personaje, mundo, facciones, PNJ, frentes, progreso); la aventura es un episodio con script propio que se archiva al terminar y deja ganchos. |
| **Núcleo "tipo Basic"** | Simplificación de D&D: sin grid ni economía de acciones completa, con turnos, hechizos clásicos simplificados, inventario concreto-ligero, 18 habilidades, salvaciones por atributo. |
| **Héroe solitario** | Encuentros balanceados para un personaje único: enemigos en pocos números o con compensaciones narrativas. |
| **Progresión semi-automática** | XP automática (encuentros + hitos); subida simplificada entre aventuras (máx. 1 nivel por aventura, tope ~10) que puede requerir elegir rasgo/conjuros. |
| **Muerte rara y advertida** | La muerte es posible, rara, advertida y narrativamente significativa; se ofrece salida narrativa salvo que el jugador elija morir; probabilidad exacta diferida. |
| **Anti-spoiler del script** | El DM consume el guión por secciones (capítulo actual + contexto), nunca el futuro; objetivo primario es el script propio, no PDFs importados. |
| **Streaming con efecto "typing"** | El texto aparece progresivamente, dando sensación de latencia menor; requisito de primera clase. |
| **Prefix-cache / prefill** | Contexto estable y cacheable entre turnos: el primer turno algo más lento, el resto fluye mejor. |
| **Objetivos de UX de latencia** | <10 s / ideal <5 s / excelente <3 s por turno: objetivos de experiencia, no requisitos duros universales. |
| **Recuperación automática** | El motor detecta incoherencia y reintenta; avisa solo si es grave; la corrección manual casi desaparece. |
| **Skills internas** | Las skills son instrucción que el agente selecciona y aplica solo; el jugador no las administra; solo un comando manual de emergencia como respaldo. |
| **Material privado de mundos** | Los settings oficiales se tratan solo como material privado aportado por el usuario (con aviso "solo con libros"), sin distribución ni inclusión de contenido protegido en el repo. |
