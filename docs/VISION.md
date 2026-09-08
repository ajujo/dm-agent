# Visión de producto — dm-agent

> **Estado:** visión validada (2026-09-07) y autoridad principal de producto.
> El roadmap derivado fue aprobado y reconciliado en `PLAN_FASES.md`,
> `BACKLOG.md` y `ARQUITECTURA.md` (2026-09-08); ver
> [D-VISION-09](./decisiones/D-VISION-09-roadmap-prioridades.md).

## Declaración de producto

dm-agent es un **Dungeon Master local, autónomo y persistente** para pasar
una tarde jugando una campaña de **D&D simplificado en solitario** (teatro
de la mente, sin tablero), **sin tener que administrar continuamente el
sistema ni corregirlo**: *tú juegas, el agente dirige*.

El DM narra y orquesta la partida, resuelve la mecánica y el mundo, y solo
te pide decisiones de rol. Cuando se dice que el agente "resuelve toda la
mecánica" se entiende así: **el LLM orquesta y narra, pero las reglas y los
resultados mecánicos se resuelven mediante tools/lógica determinista siempre
que exista soporte** (dados, HP, XP, combate, condiciones, inventario). El
LLM nunca decide una mecánica que una tool puede resolver.

## Principios rectores

1. **El LLM narra y orquesta; las tools deciden la mecánica.** Toda regla o
   resultado con soporte determinista se resuelve por tool, nunca por el
   modelo.
2. **Autonomía del DM.** El agente dirige el flujo completo (escena, combate,
   mundo, consecuencias) sin pedir confirmación mecánica al jugador.
3. **El jugador solo juega.** Sus controles son decisiones de rol: qué hace o
   dice su personaje, opciones de historia.
4. **La descripción es la verdad.** La escena actual se describe completa y
   fiel; la validación de acciones se hace contra esa descripción/estado.
5. **El guión es un documento vivo.** La aventura se autoriza como script
   fiel, pero el jugador puede descarrilarlo y el DM adapta; los arcos del
   jugador se vuelven ganchos de futuras aventuras.
6. **Recuperación automática y silenciosa.** El motor absorbe los errores;
   el jugador casi nunca corrige a mano.
7. **Local-first y persistente.** Todo corre en local; cada partida continúa
   mañana exactamente donde quedó.

## La sesión completa (walkthrough)

1. **Sesión 0 corta.** Creas el personaje asistido (5–10 min; el agente
   propone raza/clase/habilidades/equipo, tú confirmas o ajustas; la guía
   sugiere, no limita; siempre puedes hacer la creación **completa** si lo
   prefieres). El personaje persiste en la campaña y progresa entre
   aventuras; la creación queda documentada (ficha + trasfondo).
2. **Eliges aventura.** De la biblioteca de aventuras de la campaña, o creas
   una nueva; eliges género (fantasía clásica / épica / terror / exploración
   …) o delegas al DM.
3. **Autoría.** El DM escribe un **script .md extenso y detallado** estilo
   aventura de papel (gancho, sinopsis, capítulos por escena con
   localización, encuentros con NPC/enemigos/tesoro, finales posibles), **sin
   límite de tiempo**, con el **timeline de la historia y su evolución**
   codificados. Se guarda como documento aparte del motor.
4. **Juego.** El DM narra y describe la escena **completa y fiel**; tú actúas
   en lenguaje natural; el DM resuelve mecánica y mundo sin pedir
   confirmación; te muestra el estado compacto y legible (HP, tesoro,
   objetos clave, objetivo actual), no números crudos.
5. **Combate.** El agente corre el bucle entero — tira y presenta la
   iniciativa, narra y resuelve en orden de iniciativa, y en tu turno te
   pregunta. Si tu acción es **mecánicamente imposible**, te lo explica y te
   pide otra (nunca te deja sin actuar). Encuentros del script;
   refuerzos/retiradas improvisados si la historia lo pide; balance para
   **héroe solitario** (enemigos en pocos números o con compensaciones
   narrativas).
6. **Cierre.** Autosave continuo (nunca pierdes progreso); al parar a media
   aventura queda un punto de reanudación; al terminar, el agente mantiene la
   **memoria reciente** y la **biblia de campaña**, y los arcos que creaste
   quedan como **ganchos de futuras aventuras**.

## Modelo de interacción y autonomía

El agente resuelve **todo lo mecánico** (tiradas, daño, HP, XP, tesoro,
nivel) y **todo el mundo** (PNJ, escenas, consecuencias) sin pedir
confirmación. El jugador controla **solo decisiones de rol**. La
confirmación manual de mecánicas desaparece casi por completo; solo queda el
**aviso** ante consecuencias irreversibles de campaña (muerte permanente,
pactos, cambios de mundo). Ver [D-VISION-01](./decisiones/D-VISION-01-producto-autonomia.md).

## Simplificación de D&D

Núcleo simplificado "tipo Basic" (frente al Advanced): suficiente drama
táctico para una tarde, sin la carga de administrar el sistema real pero
que lo recuerde.

- **Sin grid/casillas/movimiento medido** — teatro de la mente; distancias
  narrativas.
- **Sin economía de acciones completa**; **con turnos** (sí hay orden de
  iniciativa).
- **Hechizos clásicos simplificados** (~12–20 del SRD) + **al menos un
  cantrip** que se lanza como un arma (con tirada de impacto); gestión por
  **huecos por día simples**; lanzamiento **automático** por el agente.
  La generosidad de conjuros por clase se revisará más adelante (ver
  Decisiones diferidas).
- **Inventario concreto pero ligero**: armas con tipo de daño y daño base,
  armadura con CA, consumibles (pociones, cuerda…); sin peso real (solo
  "capacidad" abstracta); **oro y compra-venta simple** en poblaciones; el
  tesoro del script se otorga y se añade solo.
- **18 habilidades SRD** con las ~10 de uso frecuente expuestas al jugador;
  **salvaciones por atributo** simplificadas; el agente **infiere** la
  habilidad/salvación de tu descripción (no necesitas nombrarla) y muestra
  el resultado breve.
- El agente muestra la **tirada y el resultado de forma breve**, no como
  panel de números.

Ver [D-VISION-02](./decisiones/D-VISION-02-simplificacion-dnd.md).

## Aventura como guión

La aventura es un **script .md fiel** que el DM sigue: estructura de aventura
de papel, consumido **por secciones** (capítulo actual + contexto, nunca el
futuro — este es el anti-spoiler real). El **descarrilamiento es difícil**
(el DM guía presentando opciones que mantienen el camino, sin rechazar) pero
posible: si el jugador sigue otra línea, el DM **adapta sobre la marcha**
manteniendo coherencia con el mundo; solo si el desvío es estructural
(cambio de objetivo/mundo) se **regenera el script**, idealmente entre
sesiones, y se comunica al jugador. Los arcos del jugador se registran como
**frentes abiertos** y pueden desarrollarse en **aventuras futuras** ("cuando
rescates al hijo del Barón, te cuento más…"). Ver
[D-VISION-03](./decisiones/D-VISION-03-aventura-guion.md).

## Validación de acciones y escena como verdad

El agente **rechaza** una acción solo ante **imposibilidad mecánica
verificable** (regla, recurso, estado) en cualquier dominio, con explicación
clara y nueva petición de acción; **nunca** rechaza por desviarte del guión
ni por elecciones de rol; y el rechazo **nunca te priva de actuar** (no
pierdes tu turno en combate). Para poder validar, el DM **describe la escena
completa y fiel** al entrar (puertas, ventanas, cerraduras, salidas,
objetos, iluminación) y mantiene un **modelo de escena** (entradas/salidas/
objetos) como **verdad de validación**; la incoherencia física tolerada es
~cero ("si no hay ventanas, no puedes salir por la ventana"). La descripción
es parte del estado, no texto libre. Esto **invierte la política de avisos
no bloqueantes (D-COMBATE-06) solo para el jugador**: las tools devuelven
`ok=False` con motivo legible y el bucle pregunta de nuevo. Ver
[D-VISION-04](./decisiones/D-VISION-04-validacion-escena-verdad.md).

## Mundo, NPCs y frentes

Los NPCs del script **evolucionan** (estado, relaciones, importancia) y el
DM **improvisa** nuevos cuando la escena lo pide; todos se persisten como
entidades. Las **facciones y localizaciones** también evolucionan. Los arcos
del jugador se registran como **frentes abiertos** (hilos para aventuras
futuras), consultables e inyectados. Es el sistema de entidades ya existente
(PNJ / lugares / pistas / objetivos / frentes) ampliado.

## Progresión

XP **automática** (encuentros + hitos), el agente la aplica y avisa
brevemente. Subida de nivel **simplificada**: añade HP, +1 de
ataque/salvaciones y a veces un hechizo nuevo, con un **árbol de ~10
rasgos** simples inspirados en los originales (elegir uno cada 3 niveles).
**Tope de campaña ~nivel 10**. Subir de nivel ocurre **solo entre aventuras**,
**máximo 1 nivel por aventura**, con ritmo creciente: 1→2 en 1 aventura,
5→6 en 2, 8→9 en 3 (aproximado). Es **semi-automática**: puede requerir
elegir un rasgo y/o nuevos conjuros; las partes mecánicas son automáticas.
Ver [D-VISION-02](./decisiones/D-VISION-02-simplificacion-dnd.md).

## Memoria y continuidad

Campaña persistente con mundo/PNJ que evolucionan, pero la memoria inyectada
por sesión es **compacta** (resumen + entidades clave), no un lore enorme.
Dos documentos por campaña, mantenidos por el agente al cierre de cada
aventura:

- **Memoria reciente** — bitácora + resumen, **inyectada compacta** en la
  siguiente sesión.
- **Biblia de campaña** — referencia grande de consulta (mundo, PNJ,
  facciones, lugares) que **evoluciona**, **separada de los scripts de
  aventura**, consultada **bajo demanda**, **no inyectada entera**.

**Campaña = contenedor persistente** (personaje, mundo, facciones, PNJ,
frentes, progreso); **aventura = episodio** con script propio que se consume
y al terminar deja ganchos/estado en la campaña; el script de aventura se
archiva. Ver [D-VISION-05](./decisiones/D-VISION-05-memoria-continuidad.md).

## Muerte

La muerte es **posible, rara, advertida y narrativamente significativa**:
el DM puede matar en un momento de **alto drama** (p. ej. 3 fallos de
salvación en un clímax), pero **te avisa y ofrece una salida narrativa**
(rescate, deuda, cambio de campaña) salvo que tú elijas morir de verdad; la
muerte nunca es silenciosa ni por un fallo menor. Existe además una
**posibilidad mínima** de muerte sin remedio por **heridas acumuladas en el
clímax** de la aventura. La **probabilidad exacta queda diferida**, incluso
en clímax. Las consecuencias de caída (captura, rescate, etc.) se mantienen.
Ver [D-VISION-06](./decisiones/D-VISION-06-muerte.md).

## Interfaz, latencia y robustez

- **v1 CLI**; **TUI ligera** (colores, formato) como mejora de comodidad
  después.
- **Autosave continuo** (nunca pierdes progreso al cerrar) + **punto de
  reanudación a media aventura**.
- **Streaming con efecto "typing"** (el texto aparece progresivamente;
  sensación de latencia menor) — requisito de primera clase.
- **Prefill / prefix-cache** (contexto estable y cacheable entre turnos: el
  primer turno algo más lento, el resto fluye mejor).
- **Objetivos de latencia** <10 s / ideal <5 s / excelente <3 s por turno:
  son **objetivos de UX, no requisitos duros universales** — dependen de la
  máquina y el modelo.
- **Recuperación automática y silenciosa**: el motor detecta incoherencia y
  reintenta; avisa solo si es grave. La corrección manual casi desaparece.
- **Skills internas al agente** (instrucción que el DM selecciona y aplica
  solo; el jugador no las administra); solo un comando manual de emergencia
  como respaldo.

Ver [D-VISION-08](./decisiones/D-VISION-08-interfaz-latencia-robustez.md).

## Mundos oficiales (privacidad y copyright)

Los settings oficiales (Reinos Olvidados, Dragonlance, Dark Sun, Ravenloft)
se tratan **únicamente como material privado aportado por el usuario**, sin
implicar **distribución ni inclusión de contenido protegido en el repo**. El
agente puede usar nombres/localizaciones oficiales solo si el usuario tiene
los libros correspondientes, y ese material vive en `compendio_privado/`
(gitignored), con un aviso de "solo con libros". Nunca se reproduce lore
protegido en el repositorio. Ver
[D-VISION-07](./decisiones/D-VISION-07-mundos-oficiales-privados.md).

## Prioridades del roadmap

La re-priorización de `PLAN_FASES.md`/`BACKLOG.md` se decidirá a partir de
este documento. Resumen de prioridades (ver
[D-VISION-09](./decisiones/D-VISION-09-roadmap-prioridades.md)):

**Máxima prioridad (falta o está mal priorizado):** autoría de aventuras con
timeline/evolución · combate autónomo + IA enemiga + balance héroe solitario
· progresión/XP + subida semi-automática · objetos reales + economía simple +
tipo de daño desde arma · hechizos simplificados + cantrip · modelo de escena
como verdad · NPCs/frentes/arcos → aventuras futuras · autosave + reanudación
+ recuperación automática · streaming + prefix-cache.

**Se mantiene:** multi-endpoint local (llama.cpp, vLLM, LM Studio, MLX +
resto incremental) · entidades · memoria narrativa/estructurada · robustez
del agent loop. Codex/cloud es opcional y nunca gate de v1: la experiencia
completa debe poder jugarse con modelos locales.

**Se recorta:** RAG anti-spoiler de PDFs importados → anti-spoiler del script
propio · TUI rica → TUI ligera después · memoria vectorial → no necesaria ·
economía compleja/peso · router de skills → interno y simplificado.

## Decisiones diferidas

- Balance clase a clase (generosidad de conjuros por clase).
- Composición exacta de la lista de hechizos.
- Probabilidad exacta de muerte sin remedio en clímax.
- Reglas de adaptación por área (D17) en detalle.

## Referencias

- ADRs de visión: `docs/decisiones/D-VISION-01…09`.
- Glosario: `docs/GLOSARIO.md`.
- Roadmap y arquitectura derivados: `BACKLOG.md`, `PLAN_FASES.md`,
  `ARQUITECTURA.md` (reestructurados tras aprobación del roadmap 2026-09-08).
